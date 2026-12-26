"""P15-67 section 4. Final training gate for one generated target attempt.

Upstream authenticates the immutable target_batch.prepare pool, chronological
loss evidence, frozen helpers, pending retry or conditional slot and clock.
Run before evaluation. No test reader, retry selection or execution authority.
"""

import math

import numpy as np

from .target_batch import _Pool
from .target_step import _STEPS, _slot


def _prior(pool, pending, draw, controls, f3):
    b, j = pending["budget"], pending["j"]
    n = 5 * b
    if (type(pool) is not _Pool or type(pool.budget) is not int or pool.budget != b
            or any(type(v) is not tuple or len(v) != n for v in (pool.bins, pool.labels, pool.minimum))):
        raise ValueError("expected complete budget prefix")
    ids = list(range(n))
    order = ids if j is None else controls.assignment(b, pending["seed"], j)
    if (type(draw) is not list or any(type(i) is not int for i in draw)
            or draw != order or sorted(draw) != ids or (j is not None and any(i == k for i, k in enumerate(draw)))):
        raise ValueError("wrong training assignment")

    # Only the labels move. Keep the destination trials' twice-held lengths.
    targets, lengths = [], []
    for x, k in zip(pool.bins, draw, strict=True):
        y = pool.labels[k]
        if (type(x) is not np.ndarray or x.ndim != 2 or x.shape[1] != 192
                or x.dtype != np.uint8 or not 0 < len(x) <= 12_000
                or type(y) is not tuple or not y or any(type(t) is not int or not 1 <= t < 98 for t in y)):
            raise ValueError("invalid training trial")
        minimum = len(y) + sum(a == c for a, c in zip(y, y[1:]))
        if minimum != pool.minimum[k] or minimum > 2 * len(x):
            raise ValueError("infeasible training assignment")
        targets.append(y)
        lengths.append(2 * len(x))
    if sum(map(len, targets)) >= sum(lengths):
        raise ValueError("undefined blank prior")
    prior = f3.prior_loss(targets, lengths)
    if type(prior) is not float or not math.isfinite(prior) or prior < 0:
        raise ValueError("invalid training prior")
    return prior


def target_gate(pool, pending, *, state, controls, f3):
    """Return session_report result fields. Supply the pending, draw, step and
    losses fields from the final recovery state. Each scheduled step contributes
    a Python float or an explicit None skip, in order, as returned by target_step.
    """
    if (not _slot(pending) or type(state) is not dict or not _slot(state.get("pending"))
            or state["pending"] != pending or "draw" not in state):
        raise ValueError("wrong training attempt")
    step, losses = state.get("step"), state.get("losses")
    if (type(step) is not int or step != _STEPS[pending["budget"]]
            or type(losses) is not list or len(losses) != step
            or any(v is not None and (type(v) is not float or not math.isfinite(v) or v < 0) for v in losses)):
        raise ValueError("expected full scheduled loss history")

    # Slice before excluding skips, including when the last 100 all skipped.
    recent = [v for v in losses[-100:] if v is not None]
    with np.errstate(over="ignore"):
        final = float(np.mean(recent)) if recent else None
    if final is not None and not math.isfinite(final):
        raise ValueError("nonfinite training mean")
    prior = _prior(pool, pending, state["draw"], controls, f3)
    trained = f3.trained_rule(final, prior, {"trained_margin": 1.0})
    return dict(pending, steps=step, n_train=5 * pending["budget"], label_deranged=pending["j"] is not None,
                prior_loss=prior, final_train_loss=final, trained=trained)
