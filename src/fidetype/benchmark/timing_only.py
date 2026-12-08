"""Structure-preserving control for event-locked recordings and paired top-1 accuracy."""
from __future__ import annotations

import numpy as np


def noise_samples(recording: int, start: int, stop: int, channels: int, *, seed: int = 0) -> np.ndarray:
    """Read rows [start, stop) of a fixed synthetic recording, independent of request order."""
    if min(recording, start, seed) < 0 or stop < start or channels < 1:
        raise ValueError("invalid recording dimensions or seed")
    block_size = 4096
    result = np.empty((stop - start, channels), dtype=np.float32)
    for block in range(start // block_size, (stop + block_size - 1) // block_size):
        offset = block * block_size
        rng = np.random.default_rng([seed, recording, block])
        data = rng.standard_normal((block_size, channels), dtype=np.float32)
        lo, hi = max(offset, start), min(stop, offset + block_size)
        result[lo-start:hi-start] = data[lo-offset:hi-offset]
    return result


def paired_accuracy(counts: list[tuple[int, int, int]]) -> dict:
    """One row per cluster: (eligible events, real correct, timing-only correct)."""
    rows = np.asarray(counts)
    if (rows.ndim != 2 or rows.shape[1] != 3 or rows.dtype.kind not in "iu"
            or (rows < 0).any() or (rows[:, 1:] > rows[:, :1]).any()):
        raise ValueError("invalid paired cluster counts")
    rows = rows[rows[:, 0] > 0]
    if not len(rows):
        raise ValueError("no eligible paired events")
    n, real, timing = map(int, rows.sum(axis=0))
    interval = ambiguous = None
    if len(rows) >= 2:
        rng = np.random.default_rng(0)
        indices = rng.integers(len(rows), size=(2000, len(rows)))
        totals = rows[indices].sum(axis=1).astype(np.float64)
        interval = np.percentile((totals[:, 1] - totals[:, 2]) / totals[:, 0], [2.5, 97.5]).tolist()
        ambiguous = interval[0] <= 0
    return dict(n=n, clusters=len(rows), real_correct=real, timing_only_correct=timing,
                real_accuracy=real/n, timing_only_accuracy=timing/n, difference=(real-timing)/n,
                paired_cluster_ci95=interval, timing_ambiguous=ambiguous)
