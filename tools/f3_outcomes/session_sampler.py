"""P15-67 source batches, before normalization and augmentation (plan sections 2-3)."""

import numpy as np


WINDOW, JITTER, BATCH = 400, 6, 64
VOCAB = ["<blank>", *map(chr, range(32, 127)), "\u232b", "\u23ce"]


def _check_array(a, dtype, shape):
    if (not isinstance(a, np.ndarray) or np.ma.isMaskedArray(a)
            or a.dtype != dtype or a.shape != shape):
        raise ValueError("invalid P11-01 array")


class SessionSampler:
    """Use the trusted ordered dict from controls.session_layers(index, splits).

    Supply immutable, authenticated P11-01 arrays via store.feat(name) and
    store.lab(name), with store.meta and store.vocab from the same preparation.
    No cache construction or mixed-split statistics. Only admitted names are
    queried. The caller owns split authentication and must keep features fixed.
    """

    def __init__(self, store, layers):
        if type(layers) is not dict or len(layers) != 1036:
            raise ValueError("expected the generic layer mapping")
        names = list(layers)
        if any(type(s) is not str or not s for s in names) or names != sorted(names):
            raise ValueError("expected the ordered generic roster")
        masses = []
        for i, pair in enumerate(layers.values()):
            if (type(pair) is not tuple or len(pair) != 2
                    or any(type(v) is not int for v in pair)
                    or pair[0] != i or pair[1] <= 0):
                raise ValueError("invalid session layer or mass")
            masses.append(pair[1])

        if list(store.vocab) != VOCAB:
            raise ValueError("source vocabulary drift")
        # Check the entire roster before requesting any payload.
        roster = []
        for name, mass in zip(names, masses):
            n = mass + WINDOW + 2 * JITTER
            row = store.meta.get(name, {})
            count = row.get("n_keys")
            if (row.get("session") != name or type(row.get("n_frames")) is not int
                    or row["n_frames"] != n or type(count) is not int or count < 0):
                raise ValueError("session metadata mismatch")
            roster.append((name, n, count))

        self._sessions = []
        for name, n, count in roster:
            f = store.feat(name)
            _check_array(f, np.float16, (n, 32, 12))
            for start in range(0, n, 8192):
                if not np.isfinite(f[start:start + 8192]).all():
                    raise ValueError("nonfinite source feature")
            lab = store.lab(name)
            frames, tokens = lab["key_frame"], lab["key_tok"]
            _check_array(frames, np.int64, (count,))
            _check_array(tokens, np.int16, (count,))
            if (np.any(frames[1:] < frames[:-1]) or np.any(frames < 0)
                    or np.any(frames >= n) or np.any(tokens < 1) or np.any(tokens >= 98)):
                raise ValueError("invalid source labels")
            self._sessions.append((f, frames.copy(), tokens.copy()))
        weights = np.array(masses, np.float64)
        self._p = weights / weights.sum()

    def batch_at(self, k: int) -> dict:
        """P11-01 batch plus session_index, an int64 layer per row in draw order."""
        if type(k) is not int or not 0 <= k < 30_000:
            raise ValueError("invalid source step")
        rng = np.random.default_rng([0, k])
        indices = rng.choice(len(self._sessions), size=BATCH, p=self._p)
        x = np.empty((BATCH, WINDOW, 32, 12), np.float16)
        targets = []
        for b, i in enumerate(indices):
            f, frames, tokens = self._sessions[i]
            o = int(rng.integers(JITTER, len(f) - WINDOW - JITTER + 1))
            j = int(rng.integers(-JITTER, JITTER + 1))
            x[b, :, :16] = f[o:o + WINDOW, :16]
            x[b, :, 16:] = f[o + j:o + j + WINDOW, 16:]
            lo, hi = np.searchsorted(frames, [o, o + WINDOW])
            t = tokens[lo:hi]
            if len(t) + np.count_nonzero(t[1:] == t[:-1]) > WINDOW:
                raise ValueError("infeasible source CTC window")
            targets.append(t)
        if not np.isfinite(x).all():
            raise ValueError("nonfinite sampled features")
        return {"x": x, "targets": np.concatenate(targets).astype(np.int64),
                "target_lengths": np.array([len(t) for t in targets], np.int64),
                "step": np.int64(k), "session_index": indices.astype(np.int64)}
