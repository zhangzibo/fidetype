"""Generic P11-01 normalization after P15-67 admission, entirely in memory.

The caller authenticates the controls.session_layers mapping and the source
of each observed Moments record. Supply the float64 sums of float32 frames
and their float64 squares from session_features, before float16 storage.
These summaries alone cannot prove provenance or detect requantization.
No feature, label, excluded-session or normalization cache reader is needed.
"""

from pathlib import PurePath
from typing import Callable, NamedTuple

import numpy as np

# P11-01 logs nonnegative float32 power plus LOG_EPS. Allow one outward
# float32 ULP for scalar/vector log rounding, then work in float64.
_LO = float(np.nextafter(np.log(np.float32(1e-6)), np.float32(-np.inf)))
_HI = float(np.nextafter(np.log(np.finfo(np.float32).max), np.float32(np.inf)))


class Moments(NamedTuple):
    session: str
    n_frames: int
    feat_sum: np.ndarray
    feat_sq: np.ndarray


class Normalization(NamedTuple):
    mean: np.ndarray
    std: np.ndarray
    n_frames: int


def _roster(layers):
    if type(layers) is not dict or len(layers) != 1036:
        raise ValueError("expected admitted generic layers")
    markers = {}
    previous = ""
    for i, (name, pair) in enumerate(layers.items()):
        if (type(name) is not str or name <= previous
                or type(pair) is not tuple or len(pair) != 2
                or any(type(v) is not int for v in pair) or pair[0] != i or pair[1] <= 0):
            raise ValueError("invalid layer order or sampler mass")
        marker = PurePath(name + ".done.json")
        if marker.name != name + ".done.json" or marker in markers:
            raise ValueError("invalid or duplicate recording stem")
        markers[marker] = (name, pair[1] + 412)  # restore 400 frames + two 6-frame margins
        previous = name
    if sum(n for _, n in markers.values()) > 2**53:
        raise ValueError("inexact float64 frame denominator")
    # cmd_index sorts marker paths, which can differ from sorting bare stems.
    return [markers[k] for k in sorted(markers)]


def _check(row, name, n):
    if (type(row) is not Moments or type(row.session) is not str or row.session != name
            or type(row.n_frames) is not int or row.n_frames != n):
        raise ValueError("unexpected session or frame count")
    s, q = row.feat_sum, row.feat_sq
    for a in (s, q):
        if (type(a) is not np.ndarray or a.dtype != np.float64 or a.shape != (32, 12)
                or not np.isfinite(a).all()):
            raise ValueError("invalid P11-01 moment array")
    if (q < 0).any():
        raise ValueError("negative sum of squares")
    # Cauchy bound with roundoff for the two levels of float64 addition:
    # frames within a prep block, then the block totals within this session.
    block = (262144 - 64) // 20 + 1
    tol = 4 * np.finfo(np.float64).eps * (min(n, block) + (n + block - 1) // block)
    if (np.abs(s) > np.sqrt(q) * np.sqrt(n) * (1 + tol)).any():
        raise ValueError("impossible negative variance")
    # Sum (x - lo)(hi - x) >= 0, keeping accumulation roundoff separate.
    if (q > (_LO + _HI) * s + n * (tol * _HI**2 - _LO * _HI)).any():
        raise ValueError("impossible log-power moments")


def normalization(layers: dict, read: Callable[[str], Moments]) -> Normalization:
    """Read each admitted session once and reproduce prep.cmd_index statistics."""
    s1 = np.zeros((32, 12), np.float64)
    s2 = np.zeros_like(s1)
    total = 0
    roster = _roster(layers)
    try:
        with np.errstate(over="raise", invalid="raise"):
            for name, n in roster:
                row = read(name)
                _check(row, name, n)
                s1 += row.feat_sum
                s2 += row.feat_sq
                total += n
            mean = s1 / total
            std = np.sqrt(np.maximum(s2 / total - mean ** 2, 1e-8))
            mean, std = mean.astype(np.float32), std.astype(np.float32)
    except FloatingPointError:
        raise ValueError("nonfinite normalization") from None
    if not np.isfinite(mean).all() or not np.isfinite(std).all():
        raise ValueError("nonfinite normalization")
    return Normalization(mean, std, total)
