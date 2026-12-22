"""Offline forecast of a slow or missed Go response from a pre-stimulus window.

The probability q describes a future task outcome. It is not a live attention state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple, Self

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import signal  # type: ignore[import]

from . import errp


CHANNELS = ("eog_up", "eog_down", "eog_left", "eog_right", "left_ear", "right_ear",
            "Fz", "FCz", "Cz", "CPz", "Pz", "POz", "O1", "O2")
_Float = NDArray[np.float64]
_WINDOW = (len(CHANNELS), 8192)
_BATCH = 32


def _numeric(x: ArrayLike) -> _Float:
    a = np.asarray(x)
    if np.ma.isMaskedArray(x) or a.dtype.kind not in "iuf":
        raise ValueError("expected real numeric input")
    return np.asarray(a, dtype=np.float64)


def _finite(*values: ArrayLike) -> None:
    if not all(np.isfinite(v).all() for v in values):
        raise ValueError("nonfinite signal, feature, model parameter or score")


def _block(data: _Float) -> _Float:
    _finite(data)
    if np.any(np.all(data == data[..., :1], axis=-1)):
        raise ValueError("constant physical channel")
    # Reference at 2048 Hz. Keep adjacent groups of eight inside their own half.
    leads = np.empty((len(data), 10, 8192), dtype=np.float64)
    np.subtract(data[:, :4:2], data[:, 1:4:2], out=leads[:, :2])
    if np.any(np.all(leads[:, :2] == leads[:, :2, :1], axis=-1)):
        raise ValueError("constant bipolar EOG")
    np.subtract(data[:, 6:], data[:, 4:6].mean(axis=1, keepdims=True), out=leads[:, 2:])
    traces = leads.reshape(-1, 10, 2, 512, 8).mean(axis=-1).swapaxes(1, 2)
    _finite(traces)
    eyes = traces[:, :, :2]
    diff = np.diff(eyes, axis=-1)
    stats = np.stack((eyes.std(axis=-1, ddof=0), np.ptp(eyes, axis=-1),
                      np.sqrt(np.mean(diff ** 2, axis=-1)),
                      np.quantile(np.abs(diff), 0.95, axis=-1, method="linear")), axis=-1)

    # A string window selects the periodic Hann. Bins are 0.5 Hz apart.
    _, psd = signal.periodogram(traces, fs=256.0, window="hann", nfft=512,
                                detrend="linear", return_onesided=True, scaling="density", axis=-1)

    def power(start: int, stop: int) -> _Float:
        return np.asarray(np.log(0.5 * psd[..., start:stop].sum(axis=-1) + 1e-12), dtype=np.float64)

    theta, alpha = power(8, 16), power(16, 26)
    eye_power = np.stack((power(1, 8), theta, alpha), axis=-1)[:, :, :2]
    scalp = np.stack((power(2, 8), theta, alpha, power(26, 60)), axis=-1)[:, :, 2:]
    eye = np.concatenate((np.log(stats + 1e-6), eye_power), axis=-1)
    result = np.concatenate((eye.reshape(-1, 28), scalp.reshape(-1, 64)), axis=1)
    _finite(result)
    return result


def features(data: _Float) -> _Float:
    """Map (n, 14, 8192) microvolt windows in CHANNELS order to E then S.

    Supply exactly [onset - 8397, onset - 205) at 2048 Hz. Invalid windows
    raise instead of changing the set of rows for either model.
    """
    if data.ndim != 3 or data.shape[1:] != _WINDOW:
        raise ValueError("expected shape (n, 14, 8192)")
    out = np.empty((len(data), 92), dtype=np.float64)
    for start in range(0, len(data), _BATCH):
        batch = slice(start, start + _BATCH)
        out[batch] = _block(_numeric(data[batch]))
    return out


def _matrix(x: ArrayLike, width: int | None = None) -> _Float:
    matrix = _numeric(x)
    if matrix.ndim != 2 or matrix.shape[1] not in (28, 92) or (
            width is not None and matrix.shape[1] != width):
        raise ValueError("expected matching E (28) or E+S (92) feature matrices")
    _finite(matrix)
    return matrix


def _labels(y: ArrayLike, n: int) -> _Float:
    labels = _numeric(y)
    if labels.shape != (n,) or not np.array_equal(np.unique(labels), [0, 1]):
        raise ValueError("expected one binary label per row and both classes")
    return labels


def _calibrate(scores: _Float, a: float, c: float) -> _Float:
    _finite(scores, a, c, a * scores + c)
    q = errp.platt_apply(scores, a, c)
    _finite(q)
    return q


class LapseForecast(NamedTuple):
    q: float
    abstain: bool


@dataclass(frozen=True, slots=True, repr=False, eq=False)
class AttentionDetector:
    """Offline only. Flag a lapse at q >= threshold and report abstention separately."""

    _center: _Float
    _scale: _Float
    _w: _Float
    _b: float
    _a: float
    _c: float
    threshold: float
    abstain_band: float

    @classmethod
    def fit(cls, x_fit: ArrayLike, y_fit: ArrayLike, x_cal: ArrayLike, y_cal: ArrayLike) -> Self:
        """Fit on ordered training rows and calibrate on disjoint people."""
        train = _matrix(x_fit)
        cal = _matrix(x_cal, train.shape[1])
        y = _labels(y_fit, len(train))
        yc = _labels(y_cal, len(cal))
        center = train.mean(axis=0)
        scale = np.maximum(train.std(axis=0, ddof=0), 1e-6)
        z, zc = (train - center) / scale, (cal - center) / scale
        _finite(center, scale, z, zc)
        w, b = errp.logistic_fit(z, y, lam=0.1, balanced=True)
        _finite(w, b, errp.logistic_score(z, w, b))
        scores = errp.logistic_score(zc, w, b)
        _finite(scores)
        a, c = errp.platt_fit(scores, yc, lam=0.001)
        q = _calibrate(scores, a, c)
        threshold = float(y.mean())
        band = float(np.quantile(np.abs(q - threshold), 0.20, method="linear"))
        _finite(threshold, band)
        return cls(center, scale, w, b, a, c, threshold, band)

    def probabilities(self, x: ArrayLike) -> _Float:
        """Return lapse risk for every row, including rows inside the abstention band."""
        z = (_matrix(x, len(self._center)) - self._center) / self._scale
        _finite(z)
        return _calibrate(errp.logistic_score(z, self._w, self._b), self._a, self._c)

    def forecast(self, window: _Float) -> LapseForecast:
        """Forecast one raw window. Both arms require the full physical channel set."""
        if window.shape != _WINDOW:
            raise ValueError("expected one (14, 8192) window")
        x = features(window[None, ...])[:, :len(self._center)]
        q = float(self.probabilities(x)[0])
        return LapseForecast(q, abs(q - self.threshold) < self.abstain_band)
