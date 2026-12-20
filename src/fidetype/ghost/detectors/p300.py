"""P300 "surprise" detector for the ghost layer (card C3, P21-08).

State ``"surprise"``: the EEG window after an event holds a P300 (oddball)
response. The detector satisfies :class:`fidetype.ghost.contract.Detector`.

Method (numpy only, our own code, Apache-2.0):

1. Per epoch and channel, subtract the window mean. Each epoch is processed
   alone, so the same code runs online on one window.
2. Bin means over ``n_bins`` equal time bins (default 16 bins of 50 ms over
   0-0.8 s). Features = ``n_bins * n_channels``.
3. Standardise with the fit-split mean and SD, then shrinkage LDA
   (Ledoit-Wolf covariance of the class-centred fit data).
4. Platt scaling of the LDA score, fitted on a **separate calibration split**.
5. Abstain threshold on the confidence ``max(p, 1 - p)``, chosen on the same
   calibration split: the smallest grid value at which the kept calibration
   predictions reach ``target_accuracy``.

The fit split only sets the LDA. The calibration split only sets the Platt
parameters and the abstain threshold. See
``experiments/2026-12-19-ghost-p300/prereg.md``.
"""

from __future__ import annotations

import hashlib
import io
import warnings
from typing import Sequence

import numpy as np

from fidetype.ghost.contract import Epoch

MODEL = "fidetype-ghost-p300-lda"
MODEL_VERSION = "1"
ABSTAIN_GRID = tuple(round(0.50 + 0.01 * i, 2) for i in range(50))  # 0.50 .. 0.99


def _norm(name: str) -> str:
    """Channel name key: case-insensitive, without a leading ``EEG_``."""
    n = str(name).strip()
    if n.upper().startswith("EEG_"):
        n = n[4:]
    return n.upper()


def bin_features(data: np.ndarray, fs: float, window: tuple[float, float], n_bins: int) -> np.ndarray:
    """Features of epochs ``(n, C, S)`` (or one epoch ``(C, S)``): ``(n, n_bins * C)``, channel-major.

    The time axis is taken to start at ``window[0]``. Bin edges are placed by time,
    so a window one sample shorter or longer still works.
    """
    x = np.asarray(data, dtype=np.float64)
    if x.ndim == 2:
        x = x[None]
    if x.ndim != 3:
        raise ValueError("data must be (C, S) or (n, C, S)")
    n, C, S = x.shape
    want = (window[1] - window[0]) * fs
    if S < 0.9 * want:
        raise ValueError(f"epoch has {S} samples; window needs about {want:.0f}")
    if S < int(round(want)):
        warnings.warn(
            f"epoch has {S} samples, fewer than the {int(round(want))} the window needs; "
            "bins span the shorter epoch and shift in time relative to training",
            RuntimeWarning,
            stacklevel=2,
        )
    x = x - x.mean(axis=2, keepdims=True)
    edges = np.linspace(0, min(S, int(round(want))), n_bins + 1).round().astype(int)
    cs = np.concatenate([np.zeros((n, C, 1)), np.cumsum(x, axis=2)], axis=2)
    sums = cs[:, :, edges[1:]] - cs[:, :, edges[:-1]]
    width = np.maximum(np.diff(edges), 1)
    return (sums / width).reshape(n, C * n_bins)


def ledoit_wolf(Z: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf shrinkage covariance of centred rows ``Z`` (n, p)."""
    n, p = Z.shape
    S = Z.T @ Z / n
    mu = np.trace(S) / p
    d2 = float(np.sum((S - mu * np.eye(p)) ** 2))
    b2 = float(np.sum(np.sum(Z * Z, axis=1) ** 2)) / n**2 - float(np.sum(S * S)) / n
    lam = 0.0 if d2 <= 0 else min(max(b2 / d2, 0.0), 1.0)
    return (1 - lam) * S + lam * mu * np.eye(p)


def platt_fit(s: np.ndarray, y: np.ndarray, iters: int = 100, ridge: float = 1e-6) -> tuple[float, float]:
    """Fit ``p = sigmoid(a * s + b)`` by Newton steps. Returns ``(a, b)``."""
    s = np.asarray(s, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    X = np.column_stack([s, np.ones_like(s)])
    w = np.zeros(2)
    for _ in range(iters):
        z = np.clip(X @ w, -40, 40)
        p = 1 / (1 + np.exp(-z))
        g = X.T @ (p - y) + ridge * w
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(2)
        step = np.linalg.solve(H, g)
        w = w - step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(w[0]), float(w[1])


def choose_abstain(p: np.ndarray, y: np.ndarray, target_accuracy: float,
                   grid: Sequence[float] = ABSTAIN_GRID) -> float:
    """Smallest confidence threshold in ``grid`` whose kept predictions reach ``target_accuracy``; else 1.0."""
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=bool)
    conf = np.maximum(p, 1 - p)
    correct = (p >= 0.5) == y
    for c in grid:
        keep = conf >= c
        if keep.any() and correct[keep].mean() >= target_accuracy:
            return float(c)
    return 1.0


class P300Detector:
    """Single-trial P300 detector, state ``"surprise"``. Fit with :meth:`fit` before :meth:`predict`."""

    state = "surprise"
    sources: tuple[str, ...] = ("eeg",)
    model = MODEL
    model_version = MODEL_VERSION

    def __init__(self, channels: Sequence[str], fs: float, window: tuple[float, float] = (0.0, 0.8),
                 n_bins: int = 16, target_accuracy: float = 0.95) -> None:
        if not channels:
            raise ValueError("channels must name at least one channel")
        self.channels: tuple[str, ...] = tuple(channels)
        self.fs = float(fs)
        self.window = (float(window[0]), float(window[1]))
        self.n_bins = int(n_bins)
        self.target_accuracy = float(target_accuracy)
        self.calibration_id = "unfitted"
        self.w: np.ndarray | None = None
        self.b = 0.0
        self.mu: np.ndarray | None = None
        self.sd: np.ndarray | None = None
        self.platt = (1.0, 0.0)
        self.abstain_conf = 1.0

    # --- features and scores ---------------------------------------------------
    def features(self, data: np.ndarray) -> np.ndarray:
        """Features of epochs ``(n, C, S)`` in this detector's channel order."""
        return bin_features(data, self.fs, self.window, self.n_bins)

    def score_features(self, X: np.ndarray) -> np.ndarray:
        """LDA score of feature rows (higher = more P300-like)."""
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        return ((np.asarray(X, dtype=np.float64) - self.mu) / self.sd) @ self.w + self.b

    def score(self, data: np.ndarray) -> np.ndarray:
        return self.score_features(self.features(data))

    def proba_from_score(self, s: np.ndarray) -> np.ndarray:
        a, b = self.platt
        return 1 / (1 + np.exp(-np.clip(a * np.asarray(s, dtype=np.float64) + b, -40, 40)))

    def predict_proba(self, data: np.ndarray) -> np.ndarray:
        return self.proba_from_score(self.score(data))

    def abstains(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, dtype=np.float64)
        return np.maximum(p, 1 - p) < self.abstain_conf

    # --- fitting ---------------------------------------------------------------
    def fit_lda(self, X: np.ndarray, y: np.ndarray) -> "P300Detector":
        """Fit the LDA on fit-split feature rows only."""
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=bool)
        if X.ndim != 2 or len(X) != len(y) or y.all() or not y.any():
            raise ValueError("fit split needs (n, D) features with both classes")
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        Z = (X - self.mu) / self.sd
        m1, m0 = Z[y].mean(0), Z[~y].mean(0)
        R = Z - np.where(y[:, None], m1, m0)
        self.w = np.linalg.solve(ledoit_wolf(R), m1 - m0)
        self.b = -float(self.w @ (m1 + m0)) / 2
        return self

    def calibrate(self, X_cal: np.ndarray, y_cal: np.ndarray) -> "P300Detector":
        """Fit Platt scaling and the abstain threshold on calibration-split feature rows only."""
        y_cal = np.asarray(y_cal, dtype=bool)
        if y_cal.all() or not y_cal.any():
            raise ValueError("calibration split needs both classes")
        s = self.score_features(X_cal)
        self.platt = platt_fit(s, y_cal)
        self.abstain_conf = choose_abstain(self.proba_from_score(s), y_cal, self.target_accuracy)
        self.calibration_id = self._hash()
        return self

    def fit(self, data: np.ndarray, y: np.ndarray, cal_data: np.ndarray, cal_y: np.ndarray) -> "P300Detector":
        """Fit on epochs ``(n, C, S)`` with labels ``y``; calibrate on the separate split ``cal_data, cal_y``."""
        self.fit_lda(self.features(data), y)
        return self.calibrate(self.features(cal_data), cal_y)

    # --- contract --------------------------------------------------------------
    def _select(self, epoch: Epoch) -> np.ndarray:
        if abs(float(epoch.fs) - self.fs) > 0.01 * self.fs:
            raise ValueError(f"epoch fs {epoch.fs} != detector fs {self.fs}")
        data = np.asarray(epoch.data, dtype=np.float64)
        names = [_norm(c) for c in epoch.channels]
        if data.ndim != 2 or data.shape[0] != len(names):
            raise ValueError("epoch.data must be (n_channels, n_samples) matching epoch.channels")
        idx = []
        for c in self.channels:
            k = _norm(c)
            if k not in names:
                raise ValueError(f"epoch lacks channel {c!r}")
            idx.append(names.index(k))
        return data[idx]

    def predict(self, epoch: Epoch) -> tuple[float, bool]:
        """Return (calibrated probability of a P300 in the window, abstain).

        Non-finite input (NaN or inf on a used channel) returns (0.5, True): the
        detector abstains and consumers must not act on it.
        """
        if self.w is None:
            raise RuntimeError("detector is not fitted")
        x = self._select(epoch)
        if not np.all(np.isfinite(x)):
            return 0.5, True
        p = float(self.predict_proba(x[None])[0])
        if p != p:  # defensive: non-finite score
            return 0.5, True
        return p, bool(self.abstains(np.array([p]))[0])

    # --- identity --------------------------------------------------------------
    def to_bytes(self) -> bytes:
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        buf = io.BytesIO()
        np.savez(buf, w=self.w, b=np.float64(self.b), mu=self.mu, sd=self.sd,
                 platt=np.array(self.platt), abstain=np.float64(self.abstain_conf),
                 meta=np.array([self.fs, self.window[0], self.window[1], self.n_bins]),
                 channels=np.array(self.channels))
        return buf.getvalue()

    def _hash(self) -> str:
        return "p300-" + hashlib.sha256(self.to_bytes()).hexdigest()[:16]


__all__ = ["P300Detector", "bin_features", "ledoit_wolf", "platt_fit", "choose_abstain", "MODEL", "MODEL_VERSION"]
