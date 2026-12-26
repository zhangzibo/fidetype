"""P15-67 §4. One generated target update, without a trainer or I/O.

Supply the frozen f3s helpers (including e1 and R8), session_target model,
R8.make_optim(model, 0.01, 0.001) and target_batch.pack output. Bind pending,
step and cumulative skipped independently to the admitted attempt. The caller
authenticates initialization, training pool, assignment, statistics and resume
state, gates the clock and appends loss (None on a skip) to the step history.
Discard live state on exceptions. No prior, evaluation or retry decisions here.
"""

from typing import NamedTuple

import numpy as np

from .session_recovery import rng_state

_STEPS = {3: 500, 12: 800, 24: 1100}


class Update(NamedTuple):
    step: int
    skipped: int
    loss: float | None
    lr: float


def _slot(p):
    return (type(p) is dict and all(type(k) is str for k in p)
            and p.keys() == {"arm", "budget", "seed", "j", "attempt"}
            and type(p["arm"]) is str and p["arm"] in ("R", "E0", "E")
            and type(p["budget"]) is int and p["budget"] in _STEPS
            and type(p["seed"]) is int and p["seed"] in range(60, 65)
            and (p["j"] is None or type(p["j"]) is int and p["j"] in range(3))
            and type(p["attempt"]) is int and p["attempt"] in range(3))


def _check(b, pending, step, skipped):
    if (not _slot(pending) or type(step) is not int or not 0 <= step < _STEPS[pending["budget"]]
            or type(skipped) is not int or not 0 <= skipped <= step
            or type(b) is not dict or not _slot(b.get("pending")) or b["pending"] != pending
            or type(b.get("step")) is not int or b["step"] != step):
        raise ValueError("wrong target attempt or progress")
    rng = np.random.default_rng(0)
    rng.bit_generator.state = rng_state(pending, step)
    for key in ("aug_seed", "drop_seed"):
        if type(b.get(key)) is not int or b[key] != int(rng.integers(2 ** 62)):
            raise ValueError("wrong stage-2 seeds")

    for key in ("x", "mean", "std", "sess", "lengths", "targets", "target_lengths"):
        dtype = np.float32 if key in ("x", "mean", "std") else np.int64
        if type(b.get(key)) is not np.ndarray or b[key].dtype != dtype:
            raise ValueError("invalid collated array")
    x, ids, lengths = b["x"], b["sess"], b["lengths"]
    y, sizes = b["targets"], b["target_lengths"]
    if (x.ndim != 3 or x.shape[2] != 192 or not 0 < x.shape[0] * x.shape[1] <= 24000
            or any(a.shape != (len(x),) for a in (ids, lengths, sizes))
            or np.any((ids < 0) | (ids >= 5)) or np.bincount(ids).max() > pending["budget"]
            or lengths.max() != x.shape[1] or np.any(lengths % 2)
            or np.any((sizes < 1) | (sizes > lengths)) or y.shape != (int(sizes.sum()),)
            or np.any((y < 1) | (y >= 98))):
        raise ValueError("invalid target packing or labels")
    if (any(a.shape != (5, 192) or not np.isfinite(a).all() for a in (b["mean"], b["std"]))
            or np.any(b["std"] < 0.1) or not np.isfinite(x).all()
            or not np.array_equal(x[:, ::2], x[:, 1::2])):
        raise ValueError("invalid training statistics or held frames")
    for row, n, tokens in zip(x, lengths, np.split(y, sizes.cumsum()[:-1])):
        if row[n:].any() or len(tokens) + np.count_nonzero(tokens[1:] == tokens[:-1]) > n:
            raise ValueError("invalid padding or infeasible CTC trial")


def target_step(model, opt, batch, *, pending, step, skipped, f3):
    """Return the next scheduled step and cumulative skips, even on nonfinite loss."""
    import torch
    from .session_step import _progress

    b = batch
    _check(b, pending, step, skipped)
    if (type(model) is not f3.Net or torch.version.cuda or torch.version.hip
            or torch.get_default_device().type != "cpu" or torch.get_default_dtype() != torch.float32
            or not torch.is_grad_enabled() or torch.is_autocast_enabled("cpu")):
        raise ValueError("expected CPU float32 target autograd")

    e1 = f3.e1
    total = _STEPS[pending["budget"]]
    lr = e1.lr_at(step, total, 0.001, 1e-6, 100)
    previous = e1.lr_at(step - 1, total, 0.001, 1e-6, 100) if step else 0.001
    # Use the target groups even for the stacked adapter bias. Adam counts
    # only successful updates, while the learning rate follows scheduled steps.
    groups = f3.R8.make_optim(model, 0.01, 0.001).param_groups
    _progress(opt, groups, step - skipped, previous)
    model.train()
    for group in opt.param_groups:
        group["lr"] = lr
    gen = torch.Generator().manual_seed(b["aug_seed"])
    torch.manual_seed(b["drop_seed"])
    sess, lengths = torch.from_numpy(b["sess"]), torch.from_numpy(b["lengths"])
    x = f3.normalise(torch.from_numpy(b["x"]), sess, torch.from_numpy(b["mean"]), torch.from_numpy(b["std"]))
    aug = e1.FTCfg(noise_sd=0.3, offset_sd=0.2, time_masks=2, time_mask_max=20)
    lp = model(e1.augment_w(x, lengths, aug, gen), "h2", sess)
    loss = torch.nn.functional.ctc_loss(lp.transpose(0, 1), torch.from_numpy(b["targets"]),
                                        lengths, torch.from_numpy(b["target_lengths"]),
                                        blank=0, reduction="mean", zero_infinity=True)
    opt.zero_grad(set_to_none=True)
    if loss is None or not torch.isfinite(loss):
        return Update(step + 1, skipped + 1, None, lr)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    opt.step()
    _progress(opt, groups, step + 1 - skipped, lr)
    return Update(step + 1, skipped, loss.item(), lr)
