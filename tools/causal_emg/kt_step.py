"""One generated KT update under kt-plan.md. No loop or recovery.

Supply an authenticated seed-0 kt_model, make_optim state and the matching
kt_sampler.WindowSampler for one role. The caller verifies provenance and
progress, guards time and resources and retains the last verified boundary.
Only a returned Update advances the completed count. On ANY exception stop
and discard the live model and optimizer, even if a step appears to have
finished. Checks after an in-place mutation do not roll it back.
"""
import math

import numpy as np

from tools.e1_c2 import kt_labels, kt_sampler


def lr_at(k):
    """E1a lr_at on the 30,000-step horizon, before update k."""
    if type(k) is not int or not 0 <= k < 30_000:
        raise ValueError("invalid KT step")
    if k < 2000:
        return 0.001 * (k + 1) / 2000
    phase = (k - 2000) / 28_000
    return 1e-6 + 0.5 * (0.001 - 1e-6) * (1 + math.cos(math.pi * phase))


def make_optim(model):
    """E1a AdamW groups in named parameter order."""
    import torch

    decay, exempt = [], []
    for name, p in model.named_parameters():
        (exempt if p.ndim < 2 or "norm" in name else decay).append(p)
    return torch.optim.AdamW([dict(params=decay, weight_decay=0.01),
                              dict(params=exempt, weight_decay=0.0)], lr=0.001)


def _batch(b, k):
    n, t = kt_sampler.BATCH, kt_sampler.WINDOW
    if (type(b) is not dict or b.keys() != {"step", "x", "targets", "target_lengths"}
            or type(b["step"]) is not np.int64 or b["step"] != k):
        raise ValueError("wrong KT draw")
    x, y, lengths = b["x"], b["targets"], b["target_lengths"]
    if (any(type(a) is not np.ndarray for a in (x, y, lengths))
            or x.dtype != np.float32 or x.shape != (n, t, 32, 12) or not np.isfinite(x).all()
            or lengths.dtype != np.int64 or lengths.shape != (n,) or np.any((lengths < 0) | (lengths > t))
            or y.dtype != np.int64 or y.shape != (lengths.sum(),) or np.any((y < 1) | (y > 97))):
        raise ValueError("invalid KT batch")
    for row in np.split(y, lengths.cumsum()[:-1]):
        if len(row) + np.count_nonzero(row[1:] == row[:-1]) > t:
            raise ValueError("infeasible KT target")
    return x, y, lengths


def _state(opt, groups, k, lr):
    # Shared AdamW checks cover parameter order, settings, finite parameters
    # and moments, nonnegative second moments and exact per-parameter counters.
    from tools.f3_outcomes.session_step import _progress

    _progress(opt, groups, k, lr)
    spans = []
    for group in groups:
        for p in group["params"]:
            for tensor in (p, *opt.state.get(p, {}).values()):
                storage = tensor.untyped_storage()
                start = storage.data_ptr()
                spans.append((start, start + storage.nbytes()))
    spans.sort()
    if any(end > start for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("shared KT optimizer storage")


def step(model, opt, sampler, k):
    """Apply one batch_at(k), returning step count, loss, rate and pre-clip norm."""
    import torch
    from tools.f3_outcomes.session_step import Update

    rate = lr_at(k)
    if (torch.version.cuda or torch.version.hip or torch.is_autocast_enabled("cpu")
            or not torch.is_grad_enabled() or model.rate_hz != 100 or model.tokens != kt_labels.VOCAB
            or any(p.device.type != "cpu" for p in model.parameters())):
        raise ValueError("expected KT CPU training configuration")
    groups = make_optim(model).param_groups
    _state(opt, groups, k, lr_at(k - 1) if k else 0.001)
    x, y, lengths = _batch(sampler.batch_at(k), k)
    n, t = x.shape[:2]
    model.train()
    opt.zero_grad(set_to_none=True)
    for group in opt.param_groups:
        group["lr"] = rate
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(k)
        lp = model(torch.from_numpy(x))
    if lp.shape != (n, t, 98) or lp.dtype != torch.float32 or not torch.isfinite(lp).all():
        raise FloatingPointError("invalid KT emissions")
    # Empty rows stay in the mean and contribute their all-blank loss.
    loss = torch.nn.functional.ctc_loss(
        lp.transpose(0, 1), torch.from_numpy(y), torch.full((n,), t, dtype=torch.long),
        torch.from_numpy(lengths), blank=0, reduction="mean", zero_infinity=False)
    if loss.ndim or loss.dtype != torch.float32 or not torch.isfinite(loss) or loss < 0:
        raise FloatingPointError("invalid KT loss")
    loss.backward()
    params = list(model.parameters())
    if any(p.grad is None or not torch.isfinite(p.grad).all() for p in params):
        raise FloatingPointError("invalid KT gradient")
    norm = torch.nn.utils.clip_grad_norm_(params, 1., error_if_nonfinite=True)
    clipped = torch.nn.utils.get_total_norm([p.grad for p in params], error_if_nonfinite=True)
    if not torch.isfinite(norm) or clipped > 1.000001:
        raise FloatingPointError("invalid KT clipping")
    before = [p.detach().clone() for p in params]
    opt.step()
    _state(opt, groups, k + 1, rate)
    if all(torch.equal(p, old) for p, old in zip(params, before)):
        raise RuntimeError("KT update changed no parameters")
    return Update(k + 1, loss.item(), rate, norm.item())
