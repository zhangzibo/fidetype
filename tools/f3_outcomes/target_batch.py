"""P15-67 section 4. Generated H2 training batches only, after stage zero.

Upstream authenticates admission, feature bytes and clocks, the injected F3,
E1 and controls helpers, and the pending slot from session_prefix (including
conditional draws and retries). Keep inputs fixed. Never pass a test reader.
The caller owns the prior, clock, optimizer and resume checks.
"""

from typing import NamedTuple

import numpy as np

from . import h2_admission as h2
from .session_recovery import rng_state


class _Pool(NamedTuple):
    budget: int
    bins: tuple
    labels: tuple
    minimum: tuple
    mean: np.ndarray
    std: np.ndarray


def prepare(sessions, budget, read_train, read_bins, *, metadata_sha256, prefix_sha256, f3):
    """Prepare one budget. Independently pin h2.metadata_digest and the
    h2.reference_digest of just these 5*b training pairs in session/row order
    from the verified stage-zero roster, before calling either reader.
    read_train(key) returns (observed key, raw cue). read_bins(key, lo, hi)
    returns (observed key, uint8 counts) for that half-open 20 ms interval.
    """
    if type(budget) is not int or budget not in (3, 12, 24):
        raise ValueError("invalid target budget")
    by_date, lengths = h2._layout(sessions, h2.Pins(metadata_sha256, prefix_sha256))
    keys = h2._pool(by_date, budget)
    spans = []
    for session in sessions:
        ts = session.timestamps
        limit = int(np.searchsorted(ts, session.trials[budget].start))
        for trial in session.trials[:budget]:
            lo = int(np.searchsorted(ts, trial.start))
            hi = lo + lengths[trial.key] // 2
            if hi > limit or lengths[trial.key] > 24_000:
                raise ValueError("overlapping or oversized training trial")
            spans.append((lo, hi))
    targets = h2._references(keys, read_train, prefix_sha256)
    labels = tuple(targets[k] for k in keys)
    minimum = tuple(len(y) + sum(a == c for a, c in zip(y, y[1:])) for y in labels)
    if any(m > lengths[k] for k, m in zip(keys, minimum)):
        raise ValueError("infeasible CTC assignment")
    if sum(map(len, labels)) >= sum(lengths[k] for k in keys):
        raise ValueError("undefined blank prior")

    bins = []
    for key, (lo, hi) in zip(keys, spans, strict=True):
        observed, x = read_bins(key, lo, hi)
        if (not h2._key(observed) or observed != key or type(x) is not np.ndarray
                or x.dtype != np.uint8 or x.shape != (hi - lo, 192)):
            raise ValueError("unexpected H2 training bins")
        bins.append(x.copy())
        bins[-1].flags.writeable = False
    mean, std = f3.norm_stats([(i // budget, x) for i, x in enumerate(bins)], 5, 192, 0.1)
    for a in (mean, std):
        if a.shape != (5, 192) or a.dtype != np.float32 or not np.isfinite(a).all():
            raise ValueError("invalid H2 training moments")
        a.flags.writeable = False
    if (std < 0.1).any():
        raise ValueError("invalid H2 training scale")
    return _Pool(budget, tuple(bins), labels, minimum, mean, std)


def pack(pool, pending, step, *, e1, controls):
    """Draw one whole-trial stage-2 batch. Return raw padded frames and separate moments."""
    if (type(pool) is not _Pool or type(pending) is not dict
            or pending.keys() != {"arm", "budget", "seed", "j", "attempt"}):
        raise ValueError("expected training pool and pending attempt")
    pending = pending.copy()
    b, seed, j, attempt = (pending[k] for k in ("budget", "seed", "j", "attempt"))
    if (type(b) is not int or b != pool.budget or type(pending["arm"]) is not str
            or pending["arm"] not in controls.ARMS or type(seed) is not int or seed not in range(60, 65)
            or (j is not None and (type(j) is not int or j not in range(3)))
            or type(attempt) is not int or attempt not in range(3)
            or type(step) is not int or not 0 <= step < controls.STEPS[b]):
        raise ValueError("invalid target slot or step")

    ids = list(range(5 * b))
    order = ids if j is None else controls.assignment(b, seed, j)
    if (any(type(i) is not int for i in order) or sorted(order) != ids
            or (j is not None and any(i == k for i, k in enumerate(order)))):
        raise ValueError("invalid C2 assignment")
    lengths = {i: 2 * len(x) for i, x in enumerate(pool.bins)}
    if any(pool.minimum[k] > lengths[i] for i, k in enumerate(order)):
        raise ValueError("infeasible CTC assignment")

    rng = np.random.default_rng(0)
    rng.bit_generator.state = rng_state(pending, step)
    aug_seed = int(rng.integers(2 ** 62))
    drop_seed = int(rng.integers(2 ** 62))
    batch = e1.pack_batch(ids, lengths, 24_000, rng)
    items = [(np.repeat(pool.bins[i], 2, axis=0), pool.labels[order[i]], i // b) for i in batch]
    return dict(e1.collate(items), mean=pool.mean.copy(), std=pool.std.copy(),
                aug_seed=aug_seed, drop_seed=drop_seed, pending=pending, step=step)
