"""KT draft, generated training batches only. No fitting or held inputs.

Pass the unmodified result of kt_session.prepare in independently verified
chronological training order. Admission, exclusions and pin custody stay
upstream. For the timing control use its own prepared pool in matching order.
The caller owns dropout seeding. Neither timestamps nor session IDs leave
the sampler. Flatten the last two feature axes channel-first at the stem.
"""

import numpy as np

from .kt_session import Training


WINDOW, BATCH = 400, 64


class WindowSampler:
    """P11-01 WindowSampler with seed and jitter zero, without augmentation."""

    def __init__(self, training: Training):
        if type(training) is not Training:
            raise ValueError("expected prepared KT training sessions")
        lengths = training.lengths
        if len(lengths) != 15 or min(lengths) < WINDOW + 1:
            raise ValueError("expected 15 sessions of at least 401 frames")
        self._training = training
        self._lengths = lengths
        # The reference weights by n-W, although all n-W+1 starts are legal.
        weights = np.asarray(lengths, dtype=np.float64) - WINDOW
        self._p = weights / weights.sum()

    def batch_at(self, k: int) -> dict:
        """Return normalized float32 x and packed int64 CTC targets in draw order."""
        if type(k) is not int or not 0 <= k < 30_000:
            raise ValueError("invalid KT step")
        rng = np.random.default_rng([0, k])
        indices = rng.choice(len(self._lengths), size=BATCH, p=self._p)
        x = np.empty((BATCH, WINDOW, 32, 12), dtype=np.float32)
        targets = []
        lengths = np.empty(BATCH, dtype=np.int64)
        for row, index in enumerate(indices):
            i = int(index)
            start = int(rng.integers(0, self._lengths[i] - WINDOW + 1))
            stop = start + WINDOW
            ids = self._training.targets(i, start, stop)  # checks repeats for this exact window
            if any(type(t) is not int or not 1 <= t <= 97 for t in ids):
                raise ValueError("invalid KT target")
            frames = self._training.frames(i, start, stop)
            if (frames.shape != x[row].shape or frames.dtype != np.float32
                    or not np.isfinite(frames).all()):
                raise ValueError("invalid KT features")
            x[row] = frames
            targets.extend(ids)
            lengths[row] = len(ids)
        return {"x": x, "targets": np.asarray(targets, dtype=np.int64),
                "target_lengths": lengths, "step": np.int64(k)}
