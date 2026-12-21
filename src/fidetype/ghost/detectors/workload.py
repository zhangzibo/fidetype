"""Workload detector for the ghost layer (card C5, P21-10).

State ``"workload"``: the sliding EEG window (default 4 s) comes from a period of
high mental workload. The detector satisfies :class:`fidetype.ghost.contract.Detector`.

Read the C5 result before you use it. On STEW its signal is mostly eye and
muscle artefact (C5 FAIL). The STEW label is task (SIMKAP) vs rest, not a graded
workload level, so ``p`` is a task-vs-rest probability (a workload proxy).
Posterior alpha also drops during any visual task, whatever the workload. See
``wiki/questions/ghost-workload-results.md``.

A saved ``needs_baseline=True`` model keeps the baseline of the person it was
last set for. Use ``to_bytes(include_baseline=False)`` to save it without that
person's baseline; the loaded copy then needs :meth:`WorkloadDetector.set_baseline`.

Method (numpy + scipy only, our own code, Apache-2.0), fixed by
``experiments/2026-12-20-ghost-workload/prereg.md``:

1. Per window, alone (so the same code runs online): subtract the channel mean,
   linear detrend.
2. Artefact features (14): blink count, VEOG range, HEOG range and HEOG max
   slope from VEOG = mean(AF3, AF4) and HEOG = F8 - F7 (0.5-8 Hz band-pass);
   delta power of AF3, AF4, F7, F8; 30-45 Hz power of AF3, AF4, F7, F8, T7, T8.
3. EEG band power: ln Welch power in delta / theta / alpha / beta.
   ``feature_set="full"`` adds all 14 channels x 4 bands; ``"strict"`` adds
   theta / alpha / beta of F3, FC5, P7, O1, O2, P8, FC6, F4;
   ``"artefact"`` adds nothing (the control model).
4. Normalisation: by default the fit-split mean and SD only. Optional per-user
   baseline (``needs_baseline=True``): features are first z-scored with the
   mean and SD of the user's own unlabelled windows (:meth:`set_baseline`).
   Such a detector refuses to predict until the baseline is set. The flag is
   part of :meth:`to_bytes` and so of ``calibration_id``. The baseline needs at
   least ``min_baseline_rows`` windows (default 60), and its SD is floored at
   max(SD, 0.1 x fit-split SD, 1e-3) per feature. The C5 runs used the default
   fit-split path, so this does not change any C5 number.
5. L2 logistic regression (lambda 0.1, class-balanced) on the fit split.
6. Platt scaling and the abstain band (``abstain_fraction`` quantile of
   ``|logit p - logit tau|``) on a **separate calibration split** only.
"""

from __future__ import annotations

import hashlib
import io
import warnings
from typing import Any, Sequence

import numpy as np
from scipy import signal  # type: ignore[import]  # no stubs in the pinned checker

from fidetype.ghost.contract import Epoch
from fidetype.ghost.detectors import _baseline
from fidetype.ghost.detectors._baseline import BASELINE_SD_ABS, BASELINE_SD_REL  # noqa: F401  (re-export)
from fidetype.ghost.detectors.errp import _logit, _sigmoid, logistic_fit, logistic_score, platt_fit

MODEL = "fidetype-ghost-workload-logreg"
MODEL_VERSION = "1"

#: Emotiv EPOC channel order (STEW).
EPOC_CHANNELS: tuple[str, ...] = ("AF3", "F7", "F3", "FC5", "T7", "P7", "O1", "O2", "P8", "T8", "FC6", "F4", "F8", "AF4")
BANDS: dict[str, tuple[float, float]] = {
    "delta": (1.0, 4.0), "theta": (4.0, 8.0), "alpha": (8.0, 13.0), "beta": (13.0, 30.0), "high": (30.0, 45.0),
}
EEG_BANDS: tuple[str, ...] = ("delta", "theta", "alpha", "beta")
FRONTAL: tuple[str, ...] = ("AF3", "AF4", "F7", "F8")
EMG_CHANNELS: tuple[str, ...] = ("AF3", "AF4", "F7", "F8", "T7", "T8")
STRICT_CHANNELS: tuple[str, ...] = ("F3", "FC5", "P7", "O1", "O2", "P8", "FC6", "F4")
STRICT_BANDS: tuple[str, ...] = ("theta", "alpha", "beta")
FEATURE_SETS: tuple[str, ...] = ("artefact", "full", "strict")
N_ARTEFACT = 14
EPS_POW = 1e-12
# Floor of the per-user baseline SD: max(SD, BASELINE_SD_REL x population SD, BASELINE_SD_ABS);
# BASELINE_SD_REL and BASELINE_SD_ABS come from ``fidetype.ghost.detectors._baseline``.
EPS_AMP = 1e-6


def _norm(name: str) -> str:
    return str(name).strip().upper()


def _prep(x: np.ndarray) -> np.ndarray:
    """``(n, C, S)``: subtract the channel mean, then linear detrend per channel."""
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean(axis=2, keepdims=True)
    return signal.detrend(x, axis=2, type="linear")


def band_powers(x: np.ndarray, fs: float) -> np.ndarray:
    """ln band power of preprocessed windows ``(n, C, S)`` -> ``(n, C, 5)`` in ``BANDS`` order."""
    nper = min(int(round(2 * fs)), x.shape[2])
    f, pxx = signal.welch(x, fs=fs, window="hann", nperseg=nper, noverlap=nper // 2, detrend="linear", axis=2)
    df = f[1] - f[0]
    out = np.empty(x.shape[:2] + (len(BANDS),))
    for k, (lo, hi) in enumerate(BANDS.values()):
        m = (f >= lo) & (f < hi)
        out[:, :, k] = np.log(pxx[:, :, m].sum(axis=2) * df + EPS_POW)
    return out


def artefact_features(x: np.ndarray, fs: float, idx: dict[str, int], bp: np.ndarray) -> np.ndarray:
    """14 artefact features of preprocessed windows ``(n, C, S)`` (prereg section 3a)."""
    sos = signal.butter(2, (0.5, 8.0), "bandpass", fs=fs, output="sos")
    veog = signal.sosfiltfilt(sos, 0.5 * (x[:, idx["AF3"]] + x[:, idx["AF4"]]), axis=1)
    heog = signal.sosfiltfilt(sos, x[:, idx["F8"]] - x[:, idx["F7"]], axis=1)
    n = x.shape[0]
    dist = int(round(0.3 * fs))
    out = np.empty((n, N_ARTEFACT))
    for i in range(n):
        v = veog[i]
        med = float(np.median(v))
        thr = med + 4.0 * 1.4826 * float(np.median(np.abs(v - med)))
        # The floor at 0 only matters on near-flat windows (median + 4 MAD <= 0); kept as frozen in the run.
        peaks, _ = signal.find_peaks(v, height=thr, prominence=max(thr, 0.0), distance=dist)
        out[i, 0] = np.log1p(len(peaks))
    out[:, 1] = np.log(np.ptp(veog, axis=1) + EPS_AMP)
    out[:, 2] = np.log(np.ptp(heog, axis=1) + EPS_AMP)
    out[:, 3] = np.log(np.max(np.abs(np.diff(heog, axis=1)), axis=1) * fs + EPS_AMP)
    bk = list(BANDS)
    for j, c in enumerate(FRONTAL):
        out[:, 4 + j] = bp[:, idx[c], bk.index("delta")]
    for j, c in enumerate(EMG_CHANNELS):
        out[:, 8 + j] = bp[:, idx[c], bk.index("high")]
    return out


def eeg_features(bp: np.ndarray, idx: dict[str, int], channels: Sequence[str], feature_set: str) -> np.ndarray:
    """Band-power block for ``feature_set`` from ``bp`` ``(n, C, 5)``."""
    bk = list(BANDS)
    if feature_set == "artefact":
        return np.empty((bp.shape[0], 0))
    if feature_set == "full":
        chans, bands = [_norm(c) for c in channels], EEG_BANDS
    elif feature_set == "strict":
        chans, bands = list(STRICT_CHANNELS), STRICT_BANDS
    else:
        raise ValueError(f"feature_set must be one of {FEATURE_SETS}")
    cols = [bp[:, idx[c], bk.index(b)] for c in chans for b in bands]
    return np.stack(cols, axis=1)


class WorkloadDetector:
    """Sliding-window workload detector, state ``"workload"``. Fit with :meth:`fit` before :meth:`predict`."""

    state = "workload"
    sources: tuple[str, ...] = ("eeg",)
    model = MODEL
    model_version = MODEL_VERSION

    def __init__(self, channels: Sequence[str] = EPOC_CHANNELS, fs: float = 128.0, window: tuple[float, float] = (0.0, 4.0),
                 feature_set: str = "full", lam: float = 0.1, abstain_fraction: float = 0.2,
                 needs_baseline: bool = False, min_baseline_rows: int = 60) -> None:
        self.channels: tuple[str, ...] = tuple(channels)
        names = [_norm(c) for c in self.channels]
        need = set(FRONTAL) | set(EMG_CHANNELS) | (set(STRICT_CHANNELS) if feature_set == "strict" else set())
        missing = sorted(need - set(names))
        if missing:
            raise ValueError(f"channels must include {missing}")
        if feature_set not in FEATURE_SETS:
            raise ValueError(f"feature_set must be one of {FEATURE_SETS}")
        self.fs = float(fs)
        if not BANDS["high"][1] < self.fs / 2:
            raise ValueError("fs must be above 90 Hz (45 Hz band edge below Nyquist)")
        self.window = (float(window[0]), float(window[1]))
        if self.window[1] - self.window[0] < 2.0:
            raise ValueError("window must be at least 2 s (Welch segment)")
        self.feature_set = feature_set
        self.lam = float(lam)
        self.abstain_fraction = float(abstain_fraction)
        self.needs_baseline = bool(needs_baseline)
        self.min_baseline_rows = _baseline.check_min_rows(min_baseline_rows)
        #: Raw-feature SD over the fit rows (``needs_baseline`` only); floors the baseline SD.
        self.population_sd: np.ndarray | None = None
        self._idx = {c: i for i, c in enumerate(names)}
        self.baseline_mu: np.ndarray | None = None
        self.baseline_sd: np.ndarray | None = None
        self.calibration_id = "unfitted"
        self.w: np.ndarray | None = None
        self.b = 0.0
        self.mu: np.ndarray | None = None
        self.sd: np.ndarray | None = None
        self.platt = (1.0, 0.0)
        self.tau = 0.5
        self.delta = 0.0

    # --- features ----------------------------------------------------------------
    @property
    def n_samples(self) -> int:
        return int(round((self.window[1] - self.window[0]) * self.fs))

    @property
    def n_features(self) -> int:
        n_eeg = {"artefact": 0, "full": len(self.channels) * len(EEG_BANDS),
                 "strict": len(STRICT_CHANNELS) * len(STRICT_BANDS)}[self.feature_set]
        return N_ARTEFACT + n_eeg

    def _as3d(self, data: np.ndarray) -> np.ndarray:
        x = np.asarray(data, dtype=np.float64)
        if x.ndim == 2:
            x = x[None]
        if x.ndim != 3 or x.shape[1] != len(self.channels):
            raise ValueError("data must be (C, S) or (n, C, S) with C = len(channels)")
        if x.shape[2] < 0.9 * self.n_samples:
            raise ValueError(f"window has {x.shape[2]} samples; needs about {self.n_samples}")
        return x[:, :, : self.n_samples]  # a longer window is cropped to the detector window

    def raw_features(self, data: np.ndarray) -> np.ndarray:
        """Features without any normalisation: ``(n, 14 + n_eeg)``. ``data`` is in this detector's channel order."""
        x = _prep(self._as3d(data))
        bp = band_powers(x, self.fs)
        return np.concatenate([artefact_features(x, self.fs, self._idx, bp),
                               eeg_features(bp, self._idx, self.channels, self.feature_set)], axis=1)

    def features(self, data: np.ndarray) -> np.ndarray:
        """Raw features; with ``needs_baseline=True``, z-scored by the per-user baseline."""
        F = self.raw_features(data)
        if self.needs_baseline:
            self._check_baseline()
            F = self._apply_baseline(F)
        return F

    def baseline_sd_effective(self) -> np.ndarray:
        """Baseline SD after the floor: max(SD, 0.1 x population SD, 1e-3) per feature.

        The floor keeps a feature that is flat in the user's baseline (for example no
        blink in any baseline window) from blowing up to a huge z-score later.
        """
        if self.baseline_sd is None:
            raise RuntimeError("no baseline is set")
        return _baseline.floored_sd(self.baseline_sd, self.population_sd)

    @staticmethod
    def apply_baseline(F: np.ndarray, mu: np.ndarray, sd: np.ndarray,
                       population_sd: np.ndarray | None = None) -> np.ndarray:
        """(F - mu) / max(sd, 0.1 x population_sd, 1e-3): the per-user step this detector applies."""
        return _baseline.apply_baseline(F, mu, sd, population_sd)

    @staticmethod
    def normalise_per_person(F: np.ndarray, groups: np.ndarray, population_sd: np.ndarray | None = None,
                             base: np.ndarray | None = None) -> np.ndarray:
        """Per-person z-score of pooled raw feature rows with the floored SD (no labels).

        Use it to prepare multi-person rows for :meth:`fit_features` /
        :meth:`calibrate_features`, so training uses the same path as
        :meth:`set_baseline` online. ``base`` selects the rows that set each
        person's mean and SD. Pass the same ``population_sd`` to :meth:`fit_features`.
        """
        return _baseline.normalise_per_person(F, groups, population_sd, base)

    def _apply_baseline(self, F: np.ndarray) -> np.ndarray:
        assert self.baseline_mu is not None and self.baseline_sd is not None
        return _baseline.apply_baseline(F, self.baseline_mu, self.baseline_sd, self.population_sd)

    def set_baseline(self, windows: np.ndarray | None = None, features: np.ndarray | None = None) -> "WorkloadDetector":
        """Set the label-free per-user baseline: mean and SD of each feature over the user's windows.

        Give raw ``windows`` ``(n, C, S)`` or their :meth:`raw_features`. Uses no labels.
        Only for a detector built with ``needs_baseline=True``. Needs at least
        ``min_baseline_rows`` rows (default 60); fewer raise ``ValueError``. The SD is
        floored when used (:meth:`baseline_sd_effective`).
        """
        if not self.needs_baseline:
            raise ValueError("set_baseline needs a detector built with needs_baseline=True")
        if features is not None:
            F = np.asarray(features, dtype=np.float64)
        elif windows is not None:
            F = self.raw_features(windows)
        else:
            raise ValueError("set_baseline needs windows or features")
        if F.ndim == 2 and len(F) < self.min_baseline_rows:
            raise ValueError(f"baseline needs at least {self.min_baseline_rows} rows (got {len(F)})")
        if F.ndim != 2 or F.shape[1] != self.n_features or len(F) < 2 or not np.all(np.isfinite(F)):
            raise ValueError("baseline needs at least 2 finite feature rows of the right width")
        self.baseline_mu = F.mean(axis=0)
        self.baseline_sd = F.std(axis=0) + 1e-9
        if self.w is not None:
            self.calibration_id = self._hash()
        return self

    def _check_baseline(self) -> None:
        if self.needs_baseline and self.baseline_mu is None:
            raise RuntimeError("detector needs a per-user baseline: call set_baseline() before predicting")

    # --- scores ------------------------------------------------------------------
    def score_features(self, X: np.ndarray) -> np.ndarray:
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        return logistic_score((np.asarray(X, dtype=np.float64) - self.mu) / self.sd, self.w, self.b)

    def proba_features(self, X: np.ndarray) -> np.ndarray:
        a, c = self.platt
        return _sigmoid(np.clip(a * self.score_features(X) + c, -40.0, 40.0))

    def abstains(self, p: np.ndarray) -> np.ndarray:
        return np.abs(_logit(np.asarray(p, dtype=np.float64)) - _logit(self.tau)) < self.delta

    def predict_proba(self, data: np.ndarray) -> np.ndarray:
        self._check_baseline()
        return self.proba_features(self.features(data))

    # --- fitting -----------------------------------------------------------------
    def fit_features(self, X: np.ndarray, y: np.ndarray,
                     population_sd: np.ndarray | None = None) -> "WorkloadDetector":
        """Fit standardisation and logistic regression on fit-split feature rows only.

        With ``needs_baseline=True``, each row must already be z-scored by its own
        person's baseline. ``population_sd`` (raw-feature SD over the fit rows,
        before the per-person step) sets the floor of later baselines (see
        :meth:`baseline_sd_effective`). Without it the floor is 1e-3 only. (The per-person
        step is the one :meth:`set_baseline` applies online.)
        """
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y).astype(int)
        if X.ndim != 2 or len(X) != len(y) or len(y) == 0 or y.min() == y.max():
            raise ValueError("fit split needs (n, D) features with both classes")
        self.population_sd = _baseline.check_population_sd(population_sd, X.shape[1])
        if self.needs_baseline and self.population_sd is None:
            warnings.warn("fit_features without population_sd: the baseline SD floor is 1e-3 only",
                          UserWarning, stacklevel=2)
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        self.w, self.b = logistic_fit((X - self.mu) / self.sd, y, lam=self.lam, balanced=True)
        return self

    def calibrate_features(self, X_cal: np.ndarray, y_cal: np.ndarray) -> "WorkloadDetector":
        """Platt scaling and abstain band from calibration-split rows only. Never refits the classifier."""
        y_cal = np.asarray(y_cal).astype(int)
        if len(y_cal) == 0 or y_cal.min() == y_cal.max():
            raise ValueError("calibration split needs both classes")
        s = self.score_features(X_cal)
        self.platt = platt_fit(s, y_cal)
        p = _sigmoid(np.clip(self.platt[0] * s + self.platt[1], -40.0, 40.0))
        self.tau = 0.5
        self.delta = float(np.quantile(np.abs(_logit(p) - _logit(self.tau)), self.abstain_fraction)) \
            if self.abstain_fraction > 0 else 0.0
        self.calibration_id = self._hash()
        return self

    def fit(self, data: np.ndarray, y: np.ndarray, cal_data: np.ndarray, cal_y: np.ndarray) -> "WorkloadDetector":
        """Fit on windows ``(n, C, S)`` and calibrate on a separate split.

        With ``needs_baseline=True``, the one baseline set by :meth:`set_baseline` is
        applied to all rows of both splits, so use this for one person only. For a
        pooled multi-person fit with per-user baselines, use :meth:`fit_features`
        and :meth:`calibrate_features` with rows normalised per person.
        """
        if not self.needs_baseline:
            self.fit_features(self.features(data), y)
            return self.calibrate_features(self.features(cal_data), cal_y)
        self._check_baseline()
        raw = self.raw_features(data)
        psd = raw.std(axis=0)
        self.population_sd = psd  # the floor of the baseline used just below
        self.fit_features(self._apply_baseline(raw), y, population_sd=psd)
        return self.calibrate_features(self.features(cal_data), cal_y)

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
            if _norm(c) not in names:
                raise ValueError(f"epoch lacks channel {c!r}")
            idx.append(names.index(_norm(c)))
        return data[idx]

    def predict(self, epoch: Epoch) -> tuple[float, bool]:
        """Return (calibrated probability of high workload, abstain).

        The epoch must start at ``window[0]``; samples after ``n_samples`` are cropped
        (only the first ``n_samples`` are used). Non-finite input or a flat channel
        returns (0.5, True). Raises ``RuntimeError``
        if the detector is not fitted, or ``needs_baseline`` and no baseline is set.
        """
        if self.w is None:
            raise RuntimeError("detector is not fitted")
        self._check_baseline()
        x = self._select(epoch)
        if not np.all(np.isfinite(x)) or np.any(np.std(x, axis=1) == 0):
            return 0.5, True
        p = float(self.predict_proba(x[None])[0])
        if p != p:
            return 0.5, True
        return p, bool(self.abstains(np.array([p]))[0])

    # --- identity ----------------------------------------------------------------
    def to_bytes(self, include_baseline: bool = True) -> bytes:
        """Serialise the fitted detector. ``include_baseline=False`` leaves out the per-user baseline
        (the person's feature means and SDs), so a loaded copy needs :meth:`set_baseline` again."""
        if self.w is None or self.mu is None or self.sd is None:
            raise RuntimeError("detector is not fitted")
        buf = io.BytesIO()
        empty = np.zeros(0)
        bmu, bsd = empty, empty
        if include_baseline and self.baseline_mu is not None and self.baseline_sd is not None:
            bmu, bsd = self.baseline_mu, self.baseline_sd
        arrays: dict[str, Any] = dict(
            w=self.w, b=np.float64(self.b), mu=self.mu, sd=self.sd, platt=np.array(self.platt),
            tau=np.float64(self.tau), delta=np.float64(self.delta), bmu=bmu, bsd=bsd,
            meta=np.array([self.fs, self.window[0], self.window[1], self.lam, self.abstain_fraction,
                float(self.needs_baseline)]),
            channels=np.array(self.channels), feature_set=np.array(self.feature_set),
        )
        arrays.update(self._baseline_extra())
        np.savez(buf, **arrays)
        return buf.getvalue()

    def _baseline_extra(self) -> dict[str, np.ndarray]:
        # Only detectors with needs_baseline=True carry these keys, so the bytes (and
        # calibration_id) of a detector without a baseline are unchanged.
        if not self.needs_baseline:
            return {}
        psd = self.population_sd if self.population_sd is not None else np.zeros(0)
        return {"psd": psd, "min_rows": np.array(self.min_baseline_rows, dtype=np.int64)}

    @classmethod
    def from_bytes(cls, data: bytes) -> "WorkloadDetector":
        """Rebuild a fitted detector from :meth:`to_bytes`.

        The result has the same ``calibration_id`` when the bytes hold the same baseline state.
        Behaviour change: a ``needs_baseline=True`` detector saved by the version before the
        baseline floor (no ``min_rows`` / ``psd`` keys) loads with the default minimum rows
        and no population SD, and gets a **new** ``calibration_id``. Its baseline SD is
        floored at 1e-3 only.
        """
        z = np.load(io.BytesIO(data), allow_pickle=False)
        m = z["meta"]
        d = cls([str(c) for c in z["channels"]], float(m[0]), window=(float(m[1]), float(m[2])),
                feature_set=str(z["feature_set"]), lam=float(m[3]), abstain_fraction=float(m[4]),
                needs_baseline=bool(m[5]))
        d.w, d.b, d.mu, d.sd = z["w"], float(z["b"]), z["mu"], z["sd"]
        d.platt = (float(z["platt"][0]), float(z["platt"][1]))
        d.tau, d.delta = float(z["tau"]), float(z["delta"])
        if "min_rows" in z.files:
            d.min_baseline_rows = _baseline.check_min_rows(int(z["min_rows"]))
        if "psd" in z.files and z["psd"].size:
            d.population_sd = _baseline.check_population_sd(z["psd"], len(z["mu"]))
        if z["bmu"].size:
            d.baseline_mu, d.baseline_sd = z["bmu"], z["bsd"]
        d.calibration_id = d._hash()
        return d

    def _hash(self) -> str:
        return "workload-" + hashlib.sha256(self.to_bytes()).hexdigest()[:16]


__all__ = ["WorkloadDetector", "EPOC_CHANNELS", "BANDS", "MODEL", "MODEL_VERSION",
           "band_powers", "artefact_features", "eeg_features"]
