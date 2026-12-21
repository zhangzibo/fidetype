"""Mattered detector for the ghost layer (roadmap G2.2): state ``"mattered"``.

``p`` is a calibrated probability that the person will later **remember** the item
shown at the marker (subsequent-memory effect, "Dm"). The detector satisfies
:class:`fidetype.ghost.contract.Detector`.

Read the G2.2.3 result before you use it
(``wiki/questions/ghost-mattered-results.md``; public data, OpenNeuro ds009147,
CC0, silent words, 38 people, person-level splits). The pre-registered verdict
is **FAIL**: study-phase EEG did not add the required 0.02 AUC to a model of
artefact features plus word and list-position features (gain +0.017, 95 % CI
+0.003 to +0.031). The gain is small but above zero, and it is larger than a
conditional null (p 0.001). This detector (model A+E, artefact + EEG features,
no word features) reached a mean per-person AUC of 0.58 (95 % CI 0.55-0.61)
with ECE 0.054 on new people, so the pre-registered "usable" flag is true
**with a whole-session baseline only**. That baseline was the mean and SD over
all 120 silent study epochs of the person (about 12 minutes, including the
scored epochs and later ones). It uses no labels, but the per-person SD
scaling carries the gain. Post-hoc reviewer checks on the same features: mean
centring only gives AUC 0.52; a baseline from the first 30 epochs only (an
online-like case) gives A+E 0.50 (chance). So this detector is **not usable
online yet**; how many unlabelled epochs it needs is open (roadmap G2.2.5).
Its scores are weak (most between 0.2 and 0.5): treat ``p`` as a small shift
in the odds that an item is later remembered, not as a decision. Its EEG part
did not add measurably to its artefact part alone (+0.024, CI -0.009 to
+0.056).

Method (numpy + scipy only, our own code, Apache-2.0), fixed by
``experiments/2026-12-21-ghost-mattered/prereg.md``:

1. Epoch: marker-locked, (-1.0, 2.5) s around item onset. Every filter runs on
   the epoch alone (the same code runs online).
2. Re-reference to m = mean(TP9, TP10); TP9 and TP10 are then dropped. Fp1 is
   used if the epoch has it; otherwise the recording reference is taken to be
   Fp1 (as in OpenNeuro ds009147) and Fp1 - m = -m. With
   ``reference_is_fp1=False`` the detector requires a stored Fp1 channel.
3. Artefact features (18): blink count, VEOG range, HEOG (F8 - F7) range and
   max slope (0.5-8 Hz band-pass; VEOG = mean(Fp1, Fp2)), VEOG ERP means in
   5 windows, VEOG 1-4 Hz power, 30-55 Hz power of Fp1, Fp2, F7, F8, FT9,
   FT10, T7, T8.
4. EEG block: per channel, ERP means (20 Hz low-pass, baseline -0.2-0 s) in
   0.3-0.5, 0.5-0.8, 0.8-1.1, 1.1-1.5, 1.5-1.9 s, and ln Welch power in theta
   (4-8), alpha (8-13), beta (13-30 Hz) over 0.3-1.5 s. ``feature_set="full"``
   uses 28 channels (224 features), ``"strict"`` 22 channels (176, no F7, F8,
   FT9, FT10, T7, T8), ``"artefact"`` none (the control model).
5. Per-user baseline (default ``needs_baseline=True``): features are first
   z-scored with the mean and SD of the user's own unlabelled epochs
   (:meth:`MatteredDetector.set_baseline`). The detector refuses to predict
   until the baseline is set. The flag is part of :meth:`to_bytes` and so of
   ``calibration_id``. The baseline needs at least ``min_baseline_rows`` epochs
   (default 60), and its SD is floored at max(SD, 0.1 x fit-split SD, 1e-3)
   per feature (added after the G2.2.3 run; the run used SD + 1e-9).
6. L2 logistic regression (lambda 0.1, class-balanced) on the fit split.
7. Platt scaling, threshold tau (base rate of fit + calibration rows) and the
   abstain band (``abstain_fraction`` quantile of ``|logit p - logit tau|``) on
   a **separate calibration split** only.

No weights ship with this module.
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

MODEL = "fidetype-ghost-mattered-logreg"
MODEL_VERSION = "1"

#: Stored channel order of OpenNeuro ds009147 (online reference Fp1, not stored).
DS009147_CHANNELS: tuple[str, ...] = (
    "Fz", "F3", "F7", "FT9", "FC5", "FC1", "C3", "T7", "TP9", "CP5", "CP1", "Pz", "P3", "P7", "O1", "Oz",
    "O2", "P4", "P8", "TP10", "CP6", "CP2", "Cz", "C4", "T8", "FT10", "FC6", "FC2", "F4", "F8", "Fp2",
)
REFERENCE: tuple[str, ...] = ("TP9", "TP10")
#: EEG block channels (prereg section 3b), in feature order.
EEG_CHANNELS: tuple[str, ...] = (
    "Fz", "F3", "F7", "FT9", "FC5", "FC1", "C3", "T7", "CP5", "CP1", "Pz", "P3", "P7", "O1", "Oz", "O2",
    "P4", "P8", "CP6", "CP2", "Cz", "C4", "T8", "FT10", "FC6", "FC2", "F4", "F8",
)
NON_STRICT: tuple[str, ...] = ("F7", "F8", "FT9", "FT10", "T7", "T8")
STRICT_CHANNELS: tuple[str, ...] = tuple(c for c in EEG_CHANNELS if c not in NON_STRICT)
EMG_CHANNELS: tuple[str, ...] = ("FP1", "FP2", "F7", "F8", "FT9", "FT10", "T7", "T8")
ERP_WINDOWS: tuple[tuple[float, float], ...] = ((0.3, 0.5), (0.5, 0.8), (0.8, 1.1), (1.1, 1.5), (1.5, 1.9))
BANDS: dict[str, tuple[float, float]] = {"theta": (4.0, 8.0), "alpha": (8.0, 13.0), "beta": (13.0, 30.0)}
FEATURE_SETS: tuple[str, ...] = ("artefact", "full", "strict")
N_ARTEFACT = 18
N_PER_CHANNEL = len(ERP_WINDOWS) + len(BANDS)
BLINK_UV = 40.0
EPS_POW = 1e-12
# Floor of the per-user baseline SD: max(SD, BASELINE_SD_REL x population SD, BASELINE_SD_ABS);
# BASELINE_SD_REL and BASELINE_SD_ABS come from ``fidetype.ghost.detectors._baseline``.
EPS_AMP = 1e-6


def _norm(name: str) -> str:
    return str(name).strip().upper()


def artefact_names() -> list[str]:
    return (["blink_count", "veog_range", "heog_range", "heog_slope"]
            + [f"veog_erp_{a:g}-{b:g}" for a, b in ERP_WINDOWS] + ["veog_delta"]
            + [f"emg_{c}" for c in EMG_CHANNELS])


def eeg_names(channels: Sequence[str] = EEG_CHANNELS) -> list[str]:
    return [f"{c}_{k}" for c in channels for k in [f"erp_{a:g}-{b:g}" for a, b in ERP_WINDOWS] + list(BANDS)]


def _welch_power(x: np.ndarray, fs: float, lo: float, hi: float) -> np.ndarray:
    nper = int(round(0.5 * fs))
    f, pxx = signal.welch(x, fs=fs, window="hann", nperseg=nper, noverlap=nper // 2, detrend="linear", axis=-1)
    m = (f >= lo) & (f < hi)
    return np.log(pxx[..., m].sum(axis=-1) * (f[1] - f[0]) + EPS_POW)


def epoch_features(x: np.ndarray, fs: float, channels: Sequence[str], t0: float = -1.0,
                   reference_is_fp1: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Raw features of epochs ``(n, C, S)`` that start at ``t0`` s from the marker.

    Returns ``(A, E, maxabs)``: artefact features ``(n, 18)``, EEG block ``(n, 224)``
    (channel-major over :data:`EEG_CHANNELS`, 8 features each) and the max absolute
    ERP-path amplitude on :data:`STRICT_CHANNELS` in [-0.2, 2.0) s ``(n,)``.
    """
    x = np.asarray(x, dtype=np.float64)
    names = [_norm(c) for c in channels]
    idx = {c: i for i, c in enumerate(names)}

    def ch(c: str) -> np.ndarray:
        return x[:, idx[c]]

    def sl(a: float, b: float) -> slice:
        return slice(int(round((a - t0) * fs)), int(round((b - t0) * fs)))

    if x.shape[2] < int(round((2.5 - t0) * fs)) - 1 or t0 > -0.2:
        raise ValueError("epochs must cover [-0.2, 2.5) s with t0 <= -0.2")
    m = 0.5 * (ch("TP9") + ch("TP10"))
    rows = [_norm(c) for c in EEG_CHANNELS] + ["FP2"]
    if "FP1" in idx:
        fp1 = ch("FP1") - m
    elif reference_is_fp1:
        fp1 = -m  # Fp1 is the recording reference (zero), so Fp1 - m = -m
    else:
        raise ValueError("epochs lack Fp1 and reference_is_fp1 is False")
    y = np.stack([ch(c) - m for c in rows] + [fp1], axis=1)
    y = y - y.mean(axis=2, keepdims=True)
    order = {c: i for i, c in enumerate(rows + ["FP1"])}
    sos_lp = signal.butter(4, 20.0, btype="low", fs=fs, output="sos")
    erp = signal.sosfiltfilt(sos_lp, y, axis=2)
    erp = erp - erp[:, :, sl(-0.2, 0.0)].mean(axis=2, keepdims=True)
    erp_m = np.stack([erp[:, :, sl(a, b)].mean(axis=2) for a, b in ERP_WINDOWS], axis=2)  # (n, 30, 5)
    seg = y[:, :, sl(0.3, 1.5)]
    bp = np.stack([_welch_power(seg, fs, lo, hi) for lo, hi in BANDS.values()], axis=2)  # (n, 30, 3)

    sos_eog = signal.butter(2, (0.5, 8.0), btype="bandpass", fs=fs, output="sos")
    veog_raw = 0.5 * (y[:, order["FP2"]] + y[:, order["FP1"]])
    w = sl(-0.2, 2.0)
    veog = signal.sosfiltfilt(sos_eog, veog_raw, axis=1)[:, w]
    heog = signal.sosfiltfilt(sos_eog, y[:, order["F8"]] - y[:, order["F7"]], axis=1)[:, w]
    n = x.shape[0]
    A = np.empty((n, N_ARTEFACT))
    dist = int(round(0.3 * fs))
    for i in range(n):
        med = float(np.median(veog[i]))
        peaks, _ = signal.find_peaks(veog[i], height=med + BLINK_UV, prominence=BLINK_UV, distance=dist)
        A[i, 0] = np.log1p(len(peaks))
    A[:, 1] = np.log(np.ptp(veog, axis=1) + EPS_AMP)
    A[:, 2] = np.log(np.ptp(heog, axis=1) + EPS_AMP)
    A[:, 3] = np.log(np.max(np.abs(np.diff(heog, axis=1)), axis=1) * fs + EPS_AMP)
    A[:, 4:9] = 0.5 * (erp_m[:, order["FP2"]] + erp_m[:, order["FP1"]])
    A[:, 9] = _welch_power(veog_raw[:, sl(0.3, 1.5)], fs, 1.0, 4.0)
    emg_seg = y[:, [order[c] for c in EMG_CHANNELS], sl(0.0, 2.0)]
    A[:, 10:18] = _welch_power(emg_seg, fs, 30.0, 55.0)

    ne = len(EEG_CHANNELS)
    E = np.concatenate([erp_m[:, :ne], bp[:, :ne]], axis=2).reshape(n, ne * N_PER_CHANNEL)
    strict = [order[_norm(c)] for c in STRICT_CHANNELS]
    maxabs = np.max(np.abs(erp[:, strict][:, :, w]), axis=(1, 2))
    return A, E, maxabs


def eeg_columns(feature_set: str) -> np.ndarray:
    """Column indices of the EEG block used by ``feature_set``."""
    if feature_set == "artefact":
        return np.zeros(0, dtype=int)
    if feature_set == "full":
        chans = EEG_CHANNELS
    elif feature_set == "strict":
        chans = STRICT_CHANNELS
    else:
        raise ValueError(f"feature_set must be one of {FEATURE_SETS}")
    return np.array([EEG_CHANNELS.index(c) * N_PER_CHANNEL + k for c in chans for k in range(N_PER_CHANNEL)], dtype=int)


class MatteredDetector:
    """Marker-locked "mattered" (later-remembered) detector. Fit with :meth:`fit` before :meth:`predict`."""

    state = "mattered"
    sources: tuple[str, ...] = ("eeg",)
    model = MODEL
    model_version = MODEL_VERSION

    def __init__(self, channels: Sequence[str] = DS009147_CHANNELS, fs: float = 500.0,
                 window: tuple[float, float] = (-1.0, 2.5), feature_set: str = "full", lam: float = 0.1,
                 abstain_fraction: float = 0.2, needs_baseline: bool = True, min_baseline_rows: int = 60,
                 reference_is_fp1: bool = True) -> None:
        if feature_set not in FEATURE_SETS:
            raise ValueError(f"feature_set must be one of {FEATURE_SETS}")
        self.channels: tuple[str, ...] = tuple(channels)
        names = {_norm(c) for c in self.channels}
        need = set(REFERENCE) | {"FP2"} | {_norm(c) for c in EEG_CHANNELS}
        self.reference_is_fp1 = bool(reference_is_fp1)
        if not self.reference_is_fp1:
            need.add("FP1")
        missing = sorted(need - names)
        if missing:
            raise ValueError(f"channels must include {missing}")
        self.fs = float(fs)
        if not 55.0 < self.fs / 2:
            raise ValueError("fs must be above 110 Hz (55 Hz band edge below Nyquist)")
        self.window = (float(window[0]), float(window[1]))
        if self.window[0] > -0.2 or self.window[1] < 2.5:
            raise ValueError("window must cover [-0.2, 2.5) s")
        self.feature_set = feature_set
        self.lam = float(lam)
        self.abstain_fraction = float(abstain_fraction)
        self.needs_baseline = bool(needs_baseline)
        self.min_baseline_rows = _baseline.check_min_rows(min_baseline_rows)
        #: Raw-feature SD over the fit rows (``needs_baseline`` only); floors the baseline SD.
        self.population_sd: np.ndarray | None = None
        self._cols = eeg_columns(feature_set)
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
        self._n_fit = 0
        self._n_fit_pos = 0.0

    # --- features ----------------------------------------------------------------
    @property
    def n_samples(self) -> int:
        return int(round((self.window[1] - self.window[0]) * self.fs))

    @property
    def n_features(self) -> int:
        return N_ARTEFACT + len(self._cols)

    def _as3d(self, data: np.ndarray) -> np.ndarray:
        x = np.asarray(data, dtype=np.float64)
        if x.ndim == 2:
            x = x[None]
        if x.ndim != 3 or x.shape[1] != len(self.channels):
            raise ValueError("data must be (C, S) or (n, C, S) with C = len(channels)")
        if x.shape[2] < self.n_samples - 1:
            raise ValueError(f"epoch has {x.shape[2]} samples; needs {self.n_samples}")
        return x[:, :, : self.n_samples]  # a longer epoch is cropped to the detector window

    def raw_features(self, data: np.ndarray) -> np.ndarray:
        """Features without normalisation ``(n, 18 + n_eeg)``. ``data`` is in this detector's channel order."""
        A, E, _ = epoch_features(self._as3d(data), self.fs, self.channels, t0=self.window[0],
                                 reference_is_fp1=self.reference_is_fp1)
        return np.concatenate([A, E[:, self._cols]], axis=1)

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

    def set_baseline(self, epochs: np.ndarray | None = None, features: np.ndarray | None = None) -> "MatteredDetector":
        """Set the label-free per-user baseline: mean and SD of each feature over the user's epochs.

        Give raw ``epochs`` ``(n, C, S)`` or their :meth:`raw_features`. Uses no labels.
        Only for a detector built with ``needs_baseline=True``. Needs at least
        ``min_baseline_rows`` rows (default 60); fewer raise ``ValueError``. The SD is
        floored when used (:meth:`baseline_sd_effective`).
        """
        if not self.needs_baseline:
            raise ValueError("set_baseline needs a detector built with needs_baseline=True")
        if features is not None:
            F = np.asarray(features, dtype=np.float64)
        elif epochs is not None:
            F = self.raw_features(epochs)
        else:
            raise ValueError("set_baseline needs epochs or features")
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
                     population_sd: np.ndarray | None = None) -> "MatteredDetector":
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
        self._n_fit, self._n_fit_pos = int(len(y)), float(y.sum())
        return self

    def calibrate_features(self, X_cal: np.ndarray, y_cal: np.ndarray) -> "MatteredDetector":
        """Platt scaling, tau and abstain band from calibration-split rows only. Never refits the classifier."""
        y_cal = np.asarray(y_cal).astype(int)
        if len(y_cal) == 0 or y_cal.min() == y_cal.max():
            raise ValueError("calibration split needs both classes")
        s = self.score_features(X_cal)
        self.platt = platt_fit(s, y_cal)
        p = _sigmoid(np.clip(self.platt[0] * s + self.platt[1], -40.0, 40.0))
        self.tau = float((self._n_fit_pos + y_cal.sum()) / (self._n_fit + len(y_cal)))
        self.delta = float(np.quantile(np.abs(_logit(p) - _logit(self.tau)), self.abstain_fraction)) \
            if self.abstain_fraction > 0 else 0.0
        self.calibration_id = self._hash()
        return self

    def fit(self, data: np.ndarray, y: np.ndarray, cal_data: np.ndarray, cal_y: np.ndarray) -> "MatteredDetector":
        """Fit on epochs ``(n, C, S)`` and calibrate on a separate split.

        With ``needs_baseline=True``, the one baseline set by :meth:`set_baseline` is
        applied to all rows, so use this for one person only. For a pooled
        multi-person fit, use :meth:`fit_features` and :meth:`calibrate_features`
        with rows normalised per person.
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
        """Return (calibrated probability that the item will be remembered, abstain).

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
                float(self.needs_baseline), float(self._n_fit), self._n_fit_pos]),
            channels=np.array(self.channels), feature_set=np.array(self.feature_set),
        )
        arrays.update(self._baseline_extra())
        if not self.reference_is_fp1:  # key only off the default, so default bytes stay as before
            arrays["ref_fp1"] = np.array(False)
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
    def from_bytes(cls, data: bytes) -> "MatteredDetector":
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
                needs_baseline=bool(m[5]),
                reference_is_fp1=bool(z["ref_fp1"]) if "ref_fp1" in z.files else True)
        d.w, d.b, d.mu, d.sd = z["w"], float(z["b"]), z["mu"], z["sd"]
        d.platt = (float(z["platt"][0]), float(z["platt"][1]))
        d.tau, d.delta = float(z["tau"]), float(z["delta"])
        d._n_fit, d._n_fit_pos = int(m[6]), float(m[7])
        if "min_rows" in z.files:
            d.min_baseline_rows = _baseline.check_min_rows(int(z["min_rows"]))
        if "psd" in z.files and z["psd"].size:
            d.population_sd = _baseline.check_population_sd(z["psd"], len(z["mu"]))
        if z["bmu"].size:
            d.baseline_mu, d.baseline_sd = z["bmu"], z["bsd"]
        d.calibration_id = d._hash()
        return d

    def _hash(self) -> str:
        return "mattered-" + hashlib.sha256(self.to_bytes()).hexdigest()[:16]


__all__ = ["MatteredDetector", "DS009147_CHANNELS", "EEG_CHANNELS", "STRICT_CHANNELS", "MODEL", "MODEL_VERSION",
           "epoch_features", "eeg_columns", "artefact_names", "eeg_names"]
