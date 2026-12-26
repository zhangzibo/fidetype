"""One P15-67 §3 source update. No loop, checkpoint I/O or run authority.

Supply the admitted SessionSampler, initialized SessionCRT, session_input.make_optim
optimizer and frozen P11-01 train.lr_at. On resume authenticate their state,
step and RNG externally. Gate each call with the source clock. Only a returned
result advances progress. Stop and discard live state on any exception, since
a failed postcondition may follow an in-place update.
"""

from typing import NamedTuple

import numpy as np
import torch
from torch.nn import functional as F

from . import session_sampler as sampling
from .session_input import SessionCRT, make_optim


class Update(NamedTuple):
    step: int  # completed count, also the next zero-based sampler index
    loss: float
    lr: float
    grad_norm: float  # before clipping


class _Schedule:
    warmup, steps, lr, lr_min = 2_000, 150_000, 0.001, 1e-6


def _batch(b, step):
    n, t = sampling.BATCH, sampling.WINDOW
    if type(b) is not dict or type(b.get("step")) is not np.int64 or b["step"] != step:
        raise ValueError("wrong source draw")
    for name, dtype, shape in (("x", np.float16, (n, t, 32, 12)), ("session_index", np.int64, (n,)),
                               ("target_lengths", np.int64, (n,)), ("targets", np.int64, None)):
        a = b.get(name)
        if type(a) is not np.ndarray or a.dtype != dtype or (shape is not None and a.shape != shape):
            raise ValueError("invalid source batch")
    ids, y, lengths = b["session_index"], b["targets"], b["target_lengths"]
    if (not np.isfinite(b["x"]).all() or np.any((ids < 0) | (ids >= 1036))
            or np.any((lengths < 0) | (lengths > t)) or y.shape != (int(lengths.sum()),)
            or np.any((y < 1) | (y >= 98))):
        raise ValueError("invalid source features, routing or targets")
    # Empty windows are legal. Adjacent repeats count only within a row.
    for row in np.split(y, lengths.cumsum()[:-1]):
        if len(row) + np.count_nonzero(row[1:] == row[:-1]) > t:
            raise ValueError("infeasible source CTC target")


def _progress(opt, groups, step, lr):
    if type(opt) is not torch.optim.AdamW or len(opt.param_groups) != len(groups):
        raise ValueError("expected source AdamW")
    checks = []
    for got, expected in zip(opt.param_groups, groups):
        expected["lr"] = lr
        if (got.keys() != expected.keys()
                or any(type(got[k]) is not type(v) or got[k] != v
                       for k, v in expected.items() if k != "params")
                or list(map(id, got["params"])) != list(map(id, expected["params"]))):
            raise ValueError("source optimizer group drift")
        for p in expected["params"]:
            if p.dtype != torch.float32 or not p.requires_grad:
                raise ValueError("expected trainable float32 parameters")
            checks.append(torch.isfinite(p).all())
            if not step:
                continue
            s = opt.state.get(p)
            if (type(s) is not dict or s.keys() != {"step", "exp_avg", "exp_avg_sq"}
                    or not torch.is_tensor(s["step"]) or s["step"].ndim != 0
                    or s["step"].dtype != torch.float32 or s["step"].item() != step):
                raise ValueError("inconsistent AdamW progress")
            for m in (s["exp_avg"], s["exp_avg_sq"]):
                if (not torch.is_tensor(m) or m.dtype != p.dtype or m.device != p.device
                        or m.shape != p.shape):
                    raise ValueError("invalid AdamW moment")
                checks.append(torch.isfinite(m).all())
            checks.append((s["exp_avg_sq"] >= 0).all())
    if len(opt.state) != (sum(len(g["params"]) for g in groups) if step else 0):
        raise ValueError("unexpected AdamW state")
    if not torch.stack(checks).all():
        raise FloatingPointError("nonfinite parameters or invalid AdamW moments")


def source_step(model, opt, sampler, step, *, lr_at):
    """Consume exactly batch_at(step) and return aggregate progress after AdamW."""
    if type(step) is not int or not 0 <= step < 30_000 or type(model) is not SessionCRT:
        raise ValueError("expected SessionCRT and registered source index")
    device = model.session.weight.device
    if not torch.is_grad_enabled() or torch.is_autocast_enabled(device.type):
        raise ValueError("expected float32 autograd")
    groups = make_optim(model).param_groups  # canonical order and stacked-bias exemption
    _progress(opt, groups, step, lr_at(step - 1, _Schedule) if step else _Schedule.lr)
    lr = lr_at(step, _Schedule)
    if type(lr) is not float or not _Schedule.lr / _Schedule.warmup <= lr <= _Schedule.lr:
        raise ValueError("invalid source learning rate")
    b = sampler.batch_at(step)
    _batch(b, step)
    model.train()
    opt.zero_grad(set_to_none=True)
    for group in opt.param_groups:
        group["lr"] = lr
    lp = model(torch.from_numpy(b["x"]).to(device),
               torch.from_numpy(b["session_index"]).to(device), step=step)
    n, t = sampling.BATCH, sampling.WINDOW
    if lp.shape != (n, t, 98) or lp.dtype != torch.float32 or not torch.isfinite(lp).all():
        raise FloatingPointError("invalid source emissions")
    loss = F.ctc_loss(lp.transpose(0, 1), torch.from_numpy(b["targets"]).to(device),
                      torch.full((n,), t, dtype=torch.long, device="cpu"),
                      torch.from_numpy(b["target_lengths"]), blank=0, reduction="mean", zero_infinity=True)
    if not torch.isfinite(loss):
        raise FloatingPointError("nonfinite source loss")
    loss.backward()
    params = list(model.parameters())
    if any(p.grad is None for p in params):
        raise RuntimeError("missing source gradient")
    norm = torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
    before = [p.detach().clone() for p in params]
    opt.step()
    _progress(opt, groups, step + 1, lr)
    if all(torch.equal(p, old) for p, old in zip(params, before)):
        raise RuntimeError("no source parameter changed")
    return Update(step + 1, loss.item(), lr, norm.item())
