"""Draft T12 v2 normalization for one verified role. Only public split metadata is read from disk.

Before iteration the caller must authenticate source bytes, SDK identities,
session mapping, original unpadded lengths and feature order (tx1 then
spikePow, 20 ms bins). Independently verify file and block chronology,
physical disjointness, and permission for every target and raw history row.
Unknown boundaries or access must stop upstream. Registry aliases alone
cannot establish these facts. The first 20 fit trials share startup stats,
including current and sometimes later fit bins, as in v2 prep.py.
"""
from itertools import groupby

import numpy as np

from . import selection


def _raw(read, unit, group):
    result = read(unit)
    if not isinstance(result, tuple) or len(result) != 4:
        raise ValueError("invalid raw T12 trial record")
    key, session, bins, x = result
    if (type(key) is not str or key != unit or type(session) is not str or session != group
            or type(bins) is not int or bins <= 0 or type(x) is not np.ndarray
            or x.dtype != np.float32 or x.shape != (bins, 512) or not np.isfinite(x).all()):
        raise ValueError("invalid raw T12 trial")
    return x


def _moments(x):
    y = x.astype(np.float64)
    return y.sum(0), (y ** 2).sum(0), len(y)


def _normalize(x, history):
    # Re-sum in file order. Rolling subtraction can change near-zero variances.
    totals, squares, counts = zip(*history)
    n = sum(counts)
    mu = sum(totals) / n
    sd = np.sqrt(np.maximum(sum(squares) / n - mu ** 2, 0.0))
    sd[sd < 1e-6] = 1.0
    return np.clip((x - mu) / sd, -10.0, 10.0).astype(np.float16)


def iter_features(role, windows, *, read):
    """Yield full_track (unit, group, bins, float16 array) in target order.

    Supply all selection.Trial windows for fit, selection or cal. read(unit)
    must return a four-tuple with a raw float32 array stable until
    the next call. History-only rows provide moments and never become targets.
    """
    verified = selection.verify_windows(role, windows)
    for group, trials in groupby(verified, key=lambda r: r.group):
        history = {}
        startup = {}
        for trial in trials:
            if not history:
                for key in trial.history:
                    x = _raw(read, key, group)
                    history[key] = _moments(x)
                    if role == "fit":
                        startup[key] = x.copy(order="K")
            if tuple(history) != trial.history:
                raise ValueError("unexpected normalization history")
            x = startup.pop(trial.unit) if startup else _raw(read, trial.unit, group)
            z = _normalize(x, history.values())
            if trial.unit not in history:
                del history[trial.history[0]]
                history[trial.unit] = _moments(x)
            del x
            yield trial.unit, group, len(z), z
