"""CPU output-layer proposal for v2. Takes feature/phoneme pairs in stream order."""

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import torch
import torch.nn.functional as F


@dataclass(frozen=True)
class Proposal:
    # A caller can evaluate a challenger only when both tensors are present.
    candidate: tuple[torch.Tensor, torch.Tensor] | None
    failure: str | None
    steps_completed: int
    dropped: int
    mean_loss: float | None


def _finite(*tensors):
    return all(bool(torch.isfinite(t).all()) for t in tensors)


def propose(weight: torch.Tensor, bias: torch.Tensor,
            trials: Iterable[tuple[torch.Tensor, np.ndarray | None]],
            seed: tuple[int, int, int]) -> Proposal:
    """Seed is (replicate, session, arm index). None denotes an unknown phoneme label.

    Counts on failure cover only the visited prefix. No partial candidate is returned.
    The caller owns the incumbent and records the cell identifiers.
    """
    losses = []
    dropped = 0

    def failed(stage):
        return Proposal(None, stage, len(losses), dropped, None)

    if weight.device.type != "cpu" or bias.device.type != "cpu":
        raise ValueError("CPU weights and bias required")
    if weight.ndim != 2 or bias.shape != (weight.shape[0],):
        raise ValueError("incompatible weight and bias shapes")
    if not _finite(weight, bias):
        return failed("initial_parameters")
    w = weight.detach().clone().requires_grad_(True)
    b = bias.detach().clone().requires_grad_(True)
    opt = torch.optim.AdamW([{"params": [w], "weight_decay": 1e-3},
                             {"params": [b], "weight_decay": 0.0}], lr=3e-4)
    rng = torch.Generator(device="cpu").manual_seed(int(np.random.default_rng(list(seed)).integers(2**31)))
    views = 8
    for features, target in trials:
        if features.device.type != "cpu" or features.ndim != 2 or features.shape[1] != w.shape[1]:
            raise ValueError("expected time by feature CPU input")
        h = features.detach()
        if not _finite(h):
            return failed("features")
        if target is None or len(target) == 0:
            dropped += 1
            continue
        ph = np.asarray(target)
        if ph.ndim != 1 or ph.dtype.kind not in "iu" or np.any(ph <= 0) or np.any(ph >= w.shape[0]):
            raise ValueError("expected valid nonblank phoneme IDs")
        if len(ph) + np.count_nonzero(ph[1:] == ph[:-1]) > h.shape[0]:
            dropped += 1
            continue
        keep = (torch.rand((views,) + h.shape, generator=rng) >= 0.4).float() / 0.6
        logits = (h.unsqueeze(0) * keep) @ w.T + b
        if not _finite(logits):
            return failed("logits")
        lp = logits.log_softmax(-1)
        if not _finite(lp):
            return failed("log_probs")
        lengths = torch.full((views,), len(ph), dtype=torch.long)
        raw = F.ctc_loss(lp.transpose(0, 1), torch.from_numpy(np.tile(ph.astype(np.int64, copy=False), views)),
                         torch.full((views,), h.shape[0], dtype=torch.long), lengths,
                         blank=0, reduction="none", zero_infinity=False)
        if not _finite(raw):
            return failed("view_loss")
        loss = (raw / lengths).mean()
        if not _finite(loss):
            return failed("mean_view_loss")
        opt.zero_grad()
        loss.backward()
        if not _finite(w.grad, b.grad):
            return failed("gradients")
        norm = torch.nn.utils.clip_grad_norm_([w, b], 10.0)
        if not _finite(norm):
            return failed("clip_norm")
        if not _finite(w.grad, b.grad):
            return failed("clipped_gradients")
        opt.step()
        if not _finite(w, b):
            return failed("updated_parameters")
        if not all(_finite(*state.values()) for state in opt.state.values()):
            return failed("optimizer_state")
        losses.append(float(loss.detach()))
    if not losses:
        return failed("no_eligible_steps")
    return Proposal((w.detach(), b.detach()), None, len(losses), dropped, float(np.mean(losses)))
