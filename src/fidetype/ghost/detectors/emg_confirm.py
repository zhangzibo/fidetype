"""EMG "confirm" detector for the ghost layer (card C4, P21-09).

State ``"confirm"``: the wrist / forearm sEMG window holds one deliberate
confirm gesture. The trust guard uses it as an explicit confirm channel, so the
key number is the false-confirm rate at a fixed detection rate. The detector
satisfies :class:`fidetype.ghost.contract.Detector`.

Method (numpy + scipy only, our own code, Apache-2.0):

1. Per window, alone (so the same code runs online): zero-phase Butterworth
   band-pass (default 20-450 Hz, order 4) and an optional notch (default 60 Hz).
2. Divide each channel by a label-free **baseline** (median RMS of the channel
   over plain blocks of the user's session, :meth:`set_baseline`). Default: 1.
   A detector fitted on baseline-normalised features must be built with
   ``needs_baseline=True``. It then refuses to predict until
   :meth:`set_baseline` has run, so raw-uV input can not give meaningless p.
   The flag is part of :meth:`to_bytes` and so of ``calibration_id``.
3. Per channel, in ``n_sub`` equal sub-windows: log RMS, log MAV (mean absolute
   value), log WL (waveform length per sample). Feature layout ``(C, 3, n_sub)``
   flattened.
4. Standardise with the fit-split mean and SD, then shrinkage LDA (Ledoit-Wolf
   covariance of the class-centred fit data).
5. Platt scaling of the LDA score, fitted on a **separate calibration split**.
6. On the same calibration split: the abstain threshold on ``max(p, 1 - p)``
   and the detection thresholds ``tau_d`` (the ``1 - d`` quantile of the
   calibration confirm windows' p) for each rate in ``detection_rates``.

Because the features are logs of quantities that scale linearly with the
signal, dividing channel ``c`` by ``b_c`` subtracts ``log b_c`` from each of
that channel's features (see :func:`shift_features`).

See ``experiments/2026-12-19-ghost-emg-confirm/prereg.md``.
"""

from __future__ import annotations

import hashlib
import io
from typing import Sequence

import numpy as np
from scipy import signal  # type: ignore[import]  # no stubs in the pinned checker

from fidetype.ghost.contract import Epoch
from fidetype.ghost.detectors.p300 import choose_abstain, ledoit_wolf, platt_fit

MODEL = "fidetype-ghost-emg-confirm-lda"
MODEL_VERSION = "1"
N_FEAT = 3  # log RMS, log MAV, log WL
EPS = 1e-9


def _norm(name: str) -> str:
    """Channel name key: case-insensitive, without a leading ``EMG_``."""
    n = str(name).strip()
    if n.upper().startswith("EMG_"):
        n = n[4:]
    return n.upper()


def shift_features(F: np.ndarray, log_baseline: np.ndarray, n_sub: int) -> np.ndarray:
    """Apply a per-channel baseline to features made with baseline 1.

    ``F`` is ``(n, C * 3 * n_sub)``; ``log_baseline`` is ``(C,)`` = ``log b``.
    Returns the features the detector would compute on ``data / b``.
    """
    F = np.asarray(F, dtype=np.float64)
    lb = np.asarray(log_baseline, dtype=np.float64)
    return F - np.repeat(lb, N_FEAT * n_sub)[None, :]


class EmgConfirmDetector:
    """sEMG confirm-gesture detector, state ``"confirm"``. Fit with :meth:`fit` before :meth:`predict`."""

    state = "confirm"
    sources: tuple[str, ...] = ("emg",)
    model = MODEL
    model_version = MODEL_VERSION

    def __init__(self, channels: Sequence[str], fs: float, window: tuple[float, float] = (-0.2, 0.3),
                 n_sub: int = 4, band: tuple[float, float] = (20.0, 450.0), notch_hz: float | None = 60.0,
                 target_accuracy: float = 0.95, detection_rates: Sequence[float] = (0.8, 0.9),
                 needs_baseline: bool = False) -> None:
        if not channels:
            raise ValueError("channels must name at least one channel")
        self.channels: tuple[str, ...] = tuple(channels)
        self.fs = float(fs)
        self.window = (float(window[0]), float(window[1]))
        if self.window[1] <= self.window[0]:
            raise ValueError("window end must be after window start")
        self.n_sub = int(n_sub)
        self.band = (float(band[0]), float(band[1]))
        if not (0 < self.band[0] < self.band[1] < self.fs / 2):
            raise ValueError(f"band {self.band} must lie inside (0, fs/2 = {self.fs / 2})")
        self.notch_hz = None if notch_hz is None else float(notch_hz)
        self.target_accuracy = float(target_accuracy)
        self.detection_rates = tuple(float(d) for d in detection_rates)
        self._sos = signal.butter(4, self.band, "bandpass", fs=self.fs, output="sos")
        if self.notch_hz is not None and self.notch_hz < self.fs / 2:
            b, a = signal.iirnotch(self.notch_hz, 30.0, fs=self.fs)
            self._sos = np.vstack([self._sos, signal.tf2sos(b, a)])
        self.baseline = np.ones(len(self.channels))
        self.needs_baseline = bool(needs_baseline)
        self.baseline_set = False
        self.calibration_id = "unfitted"
        self.w: np.ndarray | None = None
        self.b = 0.0
        self.mu: np.ndarray | None = None
        self.sd: np.ndarray | None = None
        self.platt = (1.0, 0.0)
        self.abstain_conf = 1.0
        self.thresholds: dict[float, float] = {}

    # --- signal and features ---------------------------------------------------
    @property
    def n_samples(self) -> int:
        return int(round((self.window[1] - self.window[0]) * self.fs))

    def _as3d(self, data: np.ndarray) -> np.ndarray:
        x = np.asarray(data, dtype=np.float64)
        if x.ndim == 2:
            x = x[None]
        if x.ndim != 3:
            raise ValueError("data must be (C, S) or (n, C, S)")
        if x.shape[2] < 0.9 * self.n_samples:
            raise ValueError(f"window has {x.shape[2]} samples; needs about {self.n_samples}")
        return x

    def filter(self, data: np.ndarray) -> np.ndarray:
        """Band-pass (and notch) each window alone, zero phase. ``(n, C, S)`` -> same."""
        x = self._as3d(data)
        x = x - x.mean(axis=2, keepdims=True)
        return signal.sosfiltfilt(self._sos, x, axis=2)

    def window_rms(self, data: np.ndarray) -> np.ndarray:
        """RMS per window and channel after filtering, without baseline: ``(n, C)``."""
        y = self.filter(data)
        return np.sqrt(np.mean(y * y, axis=2))

    def raw_features(self, data: np.ndarray) -> np.ndarray:
        """Features with baseline 1: ``(n, C * 3 * n_sub)``."""
        y = self.filter(data)
        n, C, S = y.shape
        edges = np.linspace(0, S, self.n_sub + 1).round().astype(int)
        out = np.empty((n, C, N_FEAT, self.n_sub))
        for k in range(self.n_sub):
            seg = y[:, :, edges[k]:edges[k + 1]]
            out[:, :, 0, k] = np.log(np.sqrt(np.mean(seg * seg, axis=2)) + EPS)
            out[:, :, 1, k] = np.log(np.mean(np.abs(seg), axis=2) + EPS)
            out[:, :, 2, k] = np.log(np.mean(np.abs(np.diff(seg, axis=2)), axis=2) + EPS)
        return out.reshape(n, C * N_FEAT * self.n_sub)

    def features(self, data: np.ndarray) -> np.ndarray:
        """Features of windows ``(n, C, S)`` in this detector's channel order, with the baseline applied."""
        return shift_features(self.raw_features(data), np.log(self.baseline), self.n_sub)

    def set_baseline(self, blocks: np.ndarray | None = None, rms: np.ndarray | None = None) -> "EmgConfirmDetector":
        """Set the label-free per-channel baseline (median RMS over plain session blocks).

        Give either raw ``blocks`` ``(n, C, S)`` or their precomputed ``rms`` ``(n, C)``
        from :meth:`window_rms`. Uses no labels and no event times.
        """
        if rms is None:
            if blocks is None:
                raise ValueError("set_baseline needs blocks or rms")
            r = self.window_rms(blocks)
        else:
            r = np.asarray(rms, dtype=np.float64)
        if r.ndim != 2 or r.shape[1] != len(self.channels) or len(r) == 0:
            raise ValueError("baseline needs (n, C) RMS values with C = len(channels)")
        b = np.median(r, axis=0)
        if not np.all(np.isfinite(b)) or np.any(b <= 0):
            raise ValueError("baseline must be finite and positive on every channel")
        self.baseline = b
        self.baseline_set = True
        if self.w is not None:
            self.calibration_id = self._hash()
        return self

    # --- scores ------------------------------------------------------------------
    def score_features(self, X: np.ndarray) -> np.ndarray:
        """LDA score of feature rows (higher = more confirm-like)."""
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        return ((np.asarray(X, dtype=np.float64) - self.mu) / self.sd) @ self.w + self.b

    def proba_from_score(self, s: np.ndarray) -> np.ndarray:
        a, b = self.platt
        return 1 / (1 + np.exp(-np.clip(a * np.asarray(s, dtype=np.float64) + b, -40, 40)))

    def proba_features(self, X: np.ndarray) -> np.ndarray:
        return self.proba_from_score(self.score_features(X))

    def _check_baseline(self) -> None:
        if self.needs_baseline and not self.baseline_set:
            raise RuntimeError("detector needs baseline-normalised input: call set_baseline() before predicting")

    def predict_proba(self, data: np.ndarray) -> np.ndarray:
        self._check_baseline()
        return self.proba_features(self.features(data))

    def abstains(self, p: np.ndarray) -> np.ndarray:
        p = np.asarray(p, dtype=np.float64)
        return np.maximum(p, 1 - p) < self.abstain_conf

    def confirms(self, p: np.ndarray, detection_rate: float = 0.8) -> np.ndarray:
        """True where p reaches the calibration threshold for ``detection_rate``."""
        return np.asarray(p, dtype=np.float64) >= self.thresholds[float(detection_rate)]

    # --- fitting -----------------------------------------------------------------
    def fit_lda(self, X: np.ndarray, y: np.ndarray) -> "EmgConfirmDetector":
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

    def calibrate(self, X_cal: np.ndarray, y_cal: np.ndarray) -> "EmgConfirmDetector":
        """Platt scaling, abstain threshold and detection thresholds, from calibration-split rows only."""
        y_cal = np.asarray(y_cal, dtype=bool)
        if y_cal.all() or not y_cal.any():
            raise ValueError("calibration split needs both classes")
        s = self.score_features(X_cal)
        self.platt = platt_fit(s, y_cal)
        p = self.proba_from_score(s)
        self.abstain_conf = choose_abstain(p, y_cal, self.target_accuracy)
        self.thresholds = {d: float(np.quantile(p[y_cal], 1.0 - d)) for d in self.detection_rates}
        self.calibration_id = self._hash()
        return self

    def fit(self, data: np.ndarray, y: np.ndarray, cal_data: np.ndarray, cal_y: np.ndarray) -> "EmgConfirmDetector":
        """Fit on windows ``(n, C, S)`` with labels ``y``; calibrate on the separate split ``cal_data, cal_y``."""
        self.fit_lda(self.features(data), y)
        return self.calibrate(self.features(cal_data), cal_y)

    # --- contract ----------------------------------------------------------------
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
        """Return (calibrated probability of a confirm gesture in the window, abstain).

        Non-finite input (NaN or inf on a used channel) or a flat channel (SD 0,
        for example a lost electrode) returns (0.5, True): the detector abstains
        and consumers must not act on it.

        Raises ``RuntimeError`` if the detector ``needs_baseline`` and no
        baseline has been set.
        """
        if self.w is None:
            raise RuntimeError("detector is not fitted")
        self._check_baseline()
        x = self._select(epoch)
        if not np.all(np.isfinite(x)) or np.any(np.std(x, axis=1) == 0):
            return 0.5, True
        p = float(self.predict_proba(x[None])[0])
        if p != p:  # defensive: non-finite score
            return 0.5, True
        return p, bool(self.abstains(np.array([p]))[0])

    # --- identity ----------------------------------------------------------------
    def to_bytes(self) -> bytes:
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        buf = io.BytesIO()
        rates = sorted(self.thresholds)
        np.savez(buf, w=self.w, b=np.float64(self.b), mu=self.mu, sd=self.sd,
                 platt=np.array(self.platt), abstain=np.float64(self.abstain_conf),
                 rates=np.array(rates), thresholds=np.array([self.thresholds[r] for r in rates]),
                 baseline=self.baseline,
                 meta=np.array([self.fs, self.window[0], self.window[1], self.n_sub, self.band[0], self.band[1],
                                -1.0 if self.notch_hz is None else self.notch_hz]),
                 channels=np.array(self.channels),
                 flags=np.array([self.needs_baseline, self.baseline_set]),
                 detection_rates=np.array(self.detection_rates), target=np.float64(self.target_accuracy))
        return buf.getvalue()

    @classmethod
    def from_bytes(cls, data: bytes) -> "EmgConfirmDetector":
        """Rebuild a fitted detector from :meth:`to_bytes`. The result has the same ``calibration_id``."""
        z = np.load(io.BytesIO(data), allow_pickle=False)
        m = z["meta"]
        notch = None if m[6] < 0 else float(m[6])
        flags = z["flags"].astype(bool)
        d = cls([str(c) for c in z["channels"]], float(m[0]), window=(float(m[1]), float(m[2])), n_sub=int(m[3]),
                band=(float(m[4]), float(m[5])), notch_hz=notch, target_accuracy=float(z["target"]),
                detection_rates=[float(r) for r in z["detection_rates"]], needs_baseline=bool(flags[0]))
        d.w, d.b, d.mu, d.sd = z["w"], float(z["b"]), z["mu"], z["sd"]
        d.platt = (float(z["platt"][0]), float(z["platt"][1]))
        d.abstain_conf = float(z["abstain"])
        d.thresholds = {float(r): float(t) for r, t in zip(z["rates"], z["thresholds"])}
        d.baseline = z["baseline"]
        d.baseline_set = bool(flags[1])
        d.calibration_id = d._hash()
        return d

    def _hash(self) -> str:
        return "emgconfirm-" + hashlib.sha256(self.to_bytes()).hexdigest()[:16]


__all__ = ["EmgConfirmDetector", "shift_features", "MODEL", "MODEL_VERSION"]
