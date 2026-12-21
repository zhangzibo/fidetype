"""Error-related potential (ErrP) detector: state ``"error"`` (ghost layer, card C2).

The person watches a machine act. About 200-500 ms after a wrong action, EEG at
fronto-central sites (FCz, Cz) shows an error-related potential. This detector turns
one post-action window into a calibrated probability that the action was an error,
plus an abstain flag.

Pipeline (numpy / scipy only, CPU):

1. Pick channels, subtract the reference mean (default P9/P10), linear detrend,
   zero-phase Butterworth low-pass (10 Hz), keep every k-th sample (64 Hz).
2. Features. ``"xdawn-ts"`` (default): xDAWN spatial filters, ERP super-trial
   covariance, Riemannian tangent space. ``"xdawn-lda"``: xDAWN-filtered samples.
3. Classifier. Logistic regression (L2, class-balanced) for ``"xdawn-ts"``;
   Ledoit-Wolf shrinkage LDA for ``"xdawn-lda"``.
4. Calibration, fitted on a separate calibration split only. ``"beta"`` (default):
   beta calibration, logit(p) = a ln sigmoid(s) - b ln(1 - sigmoid(s)) + c with
   a, b >= 0 (Kull et al. 2017); it contains Platt scaling as the case a = b.
   ``"platt"``: Platt scaling (the map of the C2 benchmark). Card C2b chose
   ``"beta"`` as the default because it reduced overconfidence at high p.
   Abstain band in logit space, chosen on the calibration split only.

No weights ship with this module. A detector must be fitted on the user's own
(or licence-clean) data before use.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from scipy import linalg, optimize, signal  # type: ignore[import]  # no stubs in the pinned checker

from fidetype.ghost.contract import Epoch

__all__ = ["ErrPDetector", "logistic_fit", "logistic_score", "platt_fit", "platt_apply"]

DEFAULT_CHANNELS: tuple[str, ...] = ("Fz", "FC1", "FCz", "FC2", "C1", "Cz", "C2", "CPz")
DEFAULT_REFERENCE: tuple[str, ...] = ("P9", "P10")


# --------------------------------------------------------------------------- helpers


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 0.5 * (1.0 + np.tanh(0.5 * z))


def _logit(p: np.ndarray | float, eps: float = 1e-9) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p) - np.log1p(-p)


def logistic_fit(
    x: np.ndarray, y: np.ndarray, lam: float = 1.0, balanced: bool = True
) -> tuple[np.ndarray, float]:
    """L2 logistic regression on the mean (weighted) loss. Returns (w, b). b is not penalized."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n, d = x.shape
    if balanced:
        n1 = max(y.sum(), 1.0)
        n0 = max(n - y.sum(), 1.0)
        sw = np.where(y > 0.5, n / (2.0 * n1), n / (2.0 * n0))
    else:
        sw = np.ones(n)
    sw = sw / sw.sum()

    def f(theta: np.ndarray) -> tuple[float, np.ndarray]:
        w, b = theta[:d], theta[d]
        z = x @ w + b
        # log(1 + exp(-s z)) with s = 2y - 1, stable
        s = 2.0 * y - 1.0
        loss = np.logaddexp(0.0, -s * z)
        g_z = -s * _sigmoid(-s * z)
        val = float(sw @ loss) + 0.5 * lam * float(w @ w)
        gw = x.T @ (sw * g_z) + lam * w
        gb = float(sw @ g_z)
        return val, np.concatenate([gw, [gb]])

    res = optimize.minimize(f, np.zeros(d + 1), jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    return res.x[:d].copy(), float(res.x[d])


def logistic_score(x: np.ndarray, w: np.ndarray, b: float) -> np.ndarray:
    return np.asarray(x, dtype=float) @ w + b


def platt_fit(scores: np.ndarray, y: np.ndarray, lam: float = 1e-3) -> tuple[float, float]:
    """Platt scaling: p = sigmoid(a * score + c), fitted by unweighted MLE."""
    w, c = logistic_fit(np.asarray(scores, dtype=float)[:, None], y, lam=lam, balanced=False)
    return float(w[0]), float(c)


def platt_apply(scores: np.ndarray, a: float, c: float) -> np.ndarray:
    return _sigmoid(a * np.asarray(scores, dtype=float) + c)


def _beta_feats(scores: np.ndarray) -> np.ndarray:
    s = np.asarray(scores, dtype=float)
    return np.stack([-np.logaddexp(0.0, -s), np.logaddexp(0.0, s)], axis=1)  # ln sig(s), -ln(1 - sig(s))


def _beta_fit(scores: np.ndarray, y: np.ndarray, lam: float = 1e-3) -> tuple[float, float, float]:
    """Beta calibration (a, b, c) by unweighted L2 MLE (a, b penalized); a, b >= 0.

    A negative coefficient is removed and the rest refitted (Kull et al. 2017). If both
    are negative, the map falls back to Platt scaling, written as a = b = slope.
    The fallback keeps the Platt slope as fitted, also when it is negative (scores that
    rank errors below correct trials); it is not clamped, so such a map is decreasing.
    """
    f = _beta_feats(scores)
    w, c = logistic_fit(f, y, lam=lam, balanced=False)
    a, b = float(w[0]), float(w[1])
    if a < 0 <= b:
        w1, c = logistic_fit(f[:, 1:2], y, lam=lam, balanced=False)
        a, b = 0.0, float(w1[0])
    elif b < 0 <= a:
        w1, c = logistic_fit(f[:, 0:1], y, lam=lam, balanced=False)
        a, b = float(w1[0]), 0.0
    if a < 0 or b < 0:
        s, c = platt_fit(scores, y, lam=lam)
        a = b = s
    return a, b, float(c)


def _beta_apply(scores: np.ndarray, a: float, b: float, c: float) -> np.ndarray:
    f = _beta_feats(scores)
    return _sigmoid(a * f[:, 0] + b * f[:, 1] + c)


def _shrunk_cov(x: np.ndarray, shrink: float = 0.01) -> np.ndarray:
    """Sample covariance of (n_ch, n_t) with trace-scaled diagonal loading."""
    x = x - x.mean(axis=1, keepdims=True)
    c = x @ x.T / max(x.shape[1] - 1, 1)
    n = c.shape[0]
    return (1.0 - shrink) * c + shrink * np.trace(c) / n * np.eye(n)


def _powm(c: np.ndarray, p: float) -> np.ndarray:
    ev, u = linalg.eigh(c)
    ev = np.maximum(ev, 1e-12)
    return (u * ev**p) @ u.T


def _logm(c: np.ndarray) -> np.ndarray:
    ev, u = linalg.eigh(c)
    ev = np.maximum(ev, 1e-12)
    return (u * np.log(ev)) @ u.T


def _expm(c: np.ndarray) -> np.ndarray:
    ev, u = linalg.eigh(c)
    return (u * np.exp(ev)) @ u.T


def _riemann_mean(covs: np.ndarray, tol: float = 1e-8, maxiter: int = 50) -> np.ndarray:
    """Affine-invariant Riemannian mean (fixed-point iteration from the Euclidean mean)."""
    m = covs.mean(axis=0)
    for _ in range(maxiter):
        m_h = _powm(m, 0.5)
        m_ih = _powm(m, -0.5)
        t = np.mean([_logm(m_ih @ c @ m_ih) for c in covs], axis=0)
        m = m_h @ _expm(t) @ m_h
        if np.linalg.norm(t) < tol:
            break
    return m


def _tangent(covs: np.ndarray, ref: np.ndarray) -> np.ndarray:
    r_ih = _powm(ref, -0.5)
    n = ref.shape[0]
    iu = np.triu_indices(n)
    coef = np.where(iu[0] == iu[1], 1.0, np.sqrt(2.0))
    return np.stack([_logm(r_ih @ c @ r_ih)[iu] * coef for c in covs])


def _ledoit_wolf(x: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf shrunk covariance of rows x (n, d)."""
    n, d = x.shape
    xc = x - x.mean(axis=0)
    s = xc.T @ xc / n
    mu = np.trace(s) / d
    f = mu * np.eye(d)
    d2 = np.sum((s - f) ** 2)
    # sum_k ||x_k x_k^T - S||_F^2 = sum_k (|x_k|^4 - 2 x_k^T S x_k) + n ||S||_F^2
    sq = np.einsum("ij,ij->i", xc, xc)
    quad = np.einsum("ij,jk,ik->i", xc, s, xc)
    b2 = float(np.sum(sq**2 - 2.0 * quad) + n * np.sum(s**2)) / n**2
    shrink = min(b2, d2) / d2 if d2 > 0 else 1.0
    return shrink * f + (1.0 - shrink) * s


@dataclass
class _Fitted:
    filters: np.ndarray  # (n_ch, 2 * nf)
    prototypes: np.ndarray  # (2 * nf, n_t)
    ts_ref: np.ndarray | None
    mu: np.ndarray
    sd: np.ndarray
    w: np.ndarray
    b: float


# --------------------------------------------------------------------------- detector


class ErrPDetector:
    """Detector for state ``"error"`` that satisfies ``fidetype.ghost.contract.Detector``.

    ``fit(train_epochs, train_labels, calib_epochs, calib_labels)`` trains the
    classifier on the train split only, then fits the calibration map (``calibration``:
    ``"beta"`` by default, or ``"platt"``), the decision
    threshold check and the abstain band on the calibration split only.
    Labels: 1 = error, 0 = correct.
    """

    state = "error"
    sources: tuple[str, ...] = ("eeg",)
    model_version = "0.1.0"

    def __init__(
        self,
        channels: Sequence[str] = DEFAULT_CHANNELS,
        reference: Sequence[str] = DEFAULT_REFERENCE,
        window: tuple[float, float] = (0.0, 0.8),
        features: str = "xdawn-ts",
        n_filters: int = 2,
        lowpass_hz: float = 10.0,
        target_fs: float = 64.0,
        lam: float = 1.0,
        abstain_fraction: float = 0.20,
        sources: tuple[str, ...] = ("eeg",),
        calibration: str = "beta",
    ) -> None:
        if features not in ("xdawn-ts", "xdawn-lda"):
            raise ValueError(f"unknown features {features!r}")
        if calibration not in ("beta", "platt"):
            raise ValueError(f"unknown calibration {calibration!r}; use 'beta' or 'platt'")
        self.calibration = calibration
        self.pick = tuple(channels)
        self.reference = tuple(reference)
        # What the pipeline must deliver: picked channels plus reference channels.
        self.channels: tuple[str, ...] = self.pick + tuple(r for r in self.reference if r not in self.pick)
        self.window = (float(window[0]), float(window[1]))
        self.features = features
        self.n_filters = int(n_filters)
        self.lowpass_hz = float(lowpass_hz)
        self.target_fs = float(target_fs)
        self.lam = float(lam)
        self.abstain_fraction = float(abstain_fraction)
        self.sources = tuple(sources)
        self.model = f"errp-{features}"
        self.calibration_id = "uncalibrated"
        self._fit: _Fitted | None = None
        # Calibration map parameters: (a, c) for "platt", (a, b, c) for "beta".
        self._cal: tuple[float, ...] | None = None
        # Map kind used at calibration time; prediction dispatches on this, not on self.calibration.
        self._cal_kind: str | None = None
        self.tau: float | None = None
        self.delta: float | None = None
        # Sampling rate of the epochs the classifier was fitted on (None if fitted from arrays without fs).
        self.fit_fs: float | None = None

    # ----------------------------------------------------------------- preprocessing

    def preprocess(self, data: np.ndarray, fs: float, channel_names: Sequence[str]) -> np.ndarray:
        """(n_ch_in, n_t) raw microvolts -> (n_pick, n_t_out) filtered, decimated."""
        names = list(channel_names)
        try:
            idx = [names.index(c) for c in self.pick]
            ridx = [names.index(c) for c in self.reference]
        except ValueError as exc:
            raise ValueError(f"epoch lacks a required channel: {exc}") from None
        x = np.asarray(data, dtype=float)[idx]
        if ridx:
            x = x - np.asarray(data, dtype=float)[ridx].mean(axis=0, keepdims=True)
        x = signal.detrend(x, axis=1, type="linear")
        sos = signal.butter(4, self.lowpass_hz, btype="low", fs=fs, output="sos")
        x = signal.sosfiltfilt(sos, x, axis=1)
        step = max(int(round(fs / self.target_fs)), 1)
        return x[:, ::step]

    def _prep_many(self, epochs: Sequence[Epoch]) -> np.ndarray:
        return np.stack([self.preprocess(e.data, e.fs, e.channels) for e in epochs])

    def _check_fs(self, epochs: Sequence[Epoch]) -> None:
        """Raise ValueError if an epoch's fs differs (by more than 1 %) from the fitted fs."""
        if self.fit_fs is None:
            return
        for e in epochs:
            if abs(float(e.fs) - self.fit_fs) > 0.01 * self.fit_fs:
                raise ValueError(f"epoch fs {e.fs} != detector fit fs {self.fit_fs}")

    def _finite(self, epoch: Epoch) -> bool:
        """True if every channel the detector reads (pick + reference) is finite."""
        names = list(epoch.channels)
        data = np.asarray(epoch.data, dtype=float)
        try:
            idx = [names.index(c) for c in self.channels]
        except ValueError as exc:
            raise ValueError(f"epoch lacks a required channel: {exc}") from None
        return bool(np.all(np.isfinite(data[idx])))

    # ----------------------------------------------------------------- features

    def _xdawn(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n_ch = x.shape[1]
        noise = np.mean([_shrunk_cov(e, 0.0) for e in x], axis=0)
        noise = noise + 1e-6 * np.trace(noise) / n_ch * np.eye(n_ch)
        filters, protos = [], []
        for cls in (0, 1):
            p = x[y == cls].mean(axis=0)
            sig = p @ p.T
            ev, v = linalg.eigh(sig, noise)
            v = v[:, np.argsort(ev)[::-1][: self.n_filters]]
            filters.append(v)
            protos.append(v.T @ p)
        return np.concatenate(filters, axis=1), np.concatenate(protos, axis=0)

    def _feat(self, x: np.ndarray, filters: np.ndarray, protos: np.ndarray, ts_ref: np.ndarray | None) -> np.ndarray:
        z = np.einsum("cf,nct->nft", filters, x)
        if self.features == "xdawn-lda":
            return z.reshape(len(z), -1)
        covs = np.stack([_shrunk_cov(np.concatenate([protos, zi], axis=0)) for zi in z])
        assert ts_ref is not None
        return _tangent(covs, ts_ref)

    def _scores(self, x: np.ndarray) -> np.ndarray:
        f = self._fit
        if f is None:
            raise RuntimeError("detector is not fitted")
        feat = (self._feat(x, f.filters, f.prototypes, f.ts_ref) - f.mu) / f.sd
        return feat @ f.w + f.b

    # ----------------------------------------------------------------- fitting

    def fit_classifier(self, train_epochs: Sequence[Epoch], train_labels: Sequence[int]) -> "ErrPDetector":
        fss = {float(e.fs) for e in train_epochs}
        if len(fss) != 1:
            raise ValueError(f"train epochs need one sampling rate, got {sorted(fss)}")
        x = self._prep_many(train_epochs)
        return self.fit_classifier_arrays(x, np.asarray(train_labels, dtype=int), fs=fss.pop())

    def fit_classifier_arrays(self, x: np.ndarray, y: np.ndarray, fs: float | None = None) -> "ErrPDetector":
        """Fit on preprocessed arrays. Pass ``fs`` (raw epoch rate) to enable the fs check at predict time."""
        y = np.asarray(y, dtype=int)
        if set(np.unique(y)) != {0, 1}:
            raise ValueError("train labels need both classes (0 = correct, 1 = error)")
        filters, protos = self._xdawn(x, y)
        ts_ref = None
        if self.features == "xdawn-ts":
            z = np.einsum("cf,nct->nft", filters, x)
            covs = np.stack([_shrunk_cov(np.concatenate([protos, zi], axis=0)) for zi in z])
            ts_ref = _riemann_mean(covs)
        feat = self._feat(x, filters, protos, ts_ref)
        mu = feat.mean(axis=0)
        sd = feat.std(axis=0) + 1e-12
        fz = (feat - mu) / sd
        if self.features == "xdawn-ts":
            w, b = logistic_fit(fz, y, lam=self.lam, balanced=True)
        else:
            cov = _ledoit_wolf(fz)
            m1, m0 = fz[y == 1].mean(axis=0), fz[y == 0].mean(axis=0)
            w = linalg.solve(cov, m1 - m0, assume_a="pos")
            b = float(-w @ (m1 + m0) / 2.0)
        self._fit = _Fitted(filters, protos, ts_ref, mu, sd, w, b)
        self.base_rate_train = float(y.mean())
        self.n_train = int(len(y))
        self.fit_fs = None if fs is None else float(fs)
        self._cal = None
        self._cal_kind = None
        self.calibration_id = "uncalibrated"
        return self

    def calibrate(self, calib_epochs: Sequence[Epoch], calib_labels: Sequence[int]) -> "ErrPDetector":
        self._check_fs(calib_epochs)
        x = self._prep_many(calib_epochs)
        return self.calibrate_arrays(x, np.asarray(calib_labels, dtype=int))

    def calibrate_arrays(self, x: np.ndarray, y: np.ndarray) -> "ErrPDetector":
        """Calibration map, threshold and abstain band from the calibration split only."""
        y = np.asarray(y, dtype=int)
        if set(np.unique(y)) != {0, 1}:
            raise ValueError("calibration split needs both classes (0 = correct, 1 = error)")
        s = self._scores(x)
        if self.calibration not in ("beta", "platt"):
            raise ValueError(f"unknown calibration {self.calibration!r}; use 'beta' or 'platt'")
        self._cal_kind = self.calibration
        if self._cal_kind == "platt":
            self._cal = platt_fit(s, y)
            prefix = "errp-cal-"  # unchanged from C2, so Platt ids stay reproducible
        else:
            self._cal = _beta_fit(s, y)
            prefix = "errp-cal-beta-"
        n_tot = self.n_train + len(y)
        self.tau = float((self.base_rate_train * self.n_train + y.sum()) / n_tot)
        p = self._apply_cal(s)
        dist = np.abs(_logit(p) - _logit(self.tau))
        self.delta = float(np.quantile(dist, self.abstain_fraction)) if self.abstain_fraction > 0 else 0.0
        blob = np.concatenate([list(self._cal), [self.tau, self.delta, len(y), float(y.sum())], s]).tobytes()
        self.calibration_id = prefix + hashlib.sha256(blob).hexdigest()[:16]
        return self

    def _apply_cal(self, s: np.ndarray) -> np.ndarray:
        if self._cal is None or self._cal_kind is None:
            raise RuntimeError("detector is not calibrated; call fit() or calibrate()")
        if self._cal_kind == "platt":
            return platt_apply(s, self._cal[0], self._cal[1])
        return _beta_apply(s, self._cal[0], self._cal[1], self._cal[2])

    def fit(
        self,
        train_epochs: Sequence[Epoch],
        train_labels: Sequence[int],
        calib_epochs: Sequence[Epoch],
        calib_labels: Sequence[int],
    ) -> "ErrPDetector":
        self.fit_classifier(train_epochs, train_labels)
        return self.calibrate(calib_epochs, calib_labels)

    # ----------------------------------------------------------------- inference

    def predict_arrays(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if self._cal is None or self.tau is None or self.delta is None:
            raise RuntimeError("detector is not calibrated; call fit() or calibrate()")
        p = self._apply_cal(self._scores(x))
        abstain = np.abs(_logit(p) - _logit(self.tau)) < self.delta
        return p, abstain

    def predict_proba_batch(self, epochs: Sequence[Epoch]) -> tuple[np.ndarray, np.ndarray]:
        """Batch predict. Epochs with non-finite input get (0.5, abstain=True)."""
        self._check_fs(epochs)
        ok = np.array([self._finite(e) for e in epochs], dtype=bool)
        p = np.full(len(epochs), 0.5)
        ab = np.ones(len(epochs), dtype=bool)
        if ok.any():
            p_ok, ab_ok = self.predict_arrays(self._prep_many([e for e, k in zip(epochs, ok) if k]))
            p[ok], ab[ok] = p_ok, ab_ok
        elif self._cal is None or self.tau is None or self.delta is None:
            raise RuntimeError("detector is not calibrated; call fit() or calibrate()")
        return p, ab

    def predict(self, epoch: Epoch) -> tuple[float, bool]:
        """Return (calibrated probability of error, abstain).

        Non-finite input (NaN or inf on a channel the detector reads) returns (0.5, True):
        the detector abstains and consumers must not act on it.
        """
        if self._fit is None or self._cal is None:
            raise RuntimeError("detector is not calibrated; call fit() or calibrate()")
        self._check_fs([epoch])
        if not self._finite(epoch):
            return 0.5, True
        p, ab = self.predict_arrays(self.preprocess(epoch.data, epoch.fs, epoch.channels)[None])
        return float(p[0]), bool(ab[0])

    def decide(self, p: float) -> bool:
        """Hard decision at the balanced threshold tau (only meaningful when not abstaining)."""
        if self.tau is None:
            raise RuntimeError("detector is not calibrated")
        return p >= self.tau
