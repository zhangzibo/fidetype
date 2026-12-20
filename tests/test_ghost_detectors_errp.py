"""ErrP detector (card C2) on synthetic epochs. Fast; no real data needed."""

from __future__ import annotations

import numpy as np
import pytest

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.detectors import ErrPDetector
from fidetype.ghost.detectors.errp import DEFAULT_CHANNELS, DEFAULT_REFERENCE

FS = 512.0
CHANNELS = list(DEFAULT_CHANNELS) + list(DEFAULT_REFERENCE) + ["Fp1"]


def _make(n: int, rate: float, seed: int, amp: float = 6.0) -> tuple[list[Epoch], np.ndarray]:
    rng = np.random.default_rng(seed)
    t = np.arange(int(0.8 * FS)) / FS
    bump = np.exp(-0.5 * ((t - 0.30) / 0.05) ** 2) - 0.7 * np.exp(-0.5 * ((t - 0.45) / 0.06) ** 2)
    gain = np.array([0.6, 0.8, 1.0, 0.8, 0.6, 0.9, 0.6, 0.5, 0.0, 0.0, 0.1])
    y = (rng.random(n) < rate).astype(int)
    y[:2] = [0, 1]
    epochs = []
    for i in range(n):
        x = rng.normal(0.0, 5.0, (len(CHANNELS), t.size)) + 2000.0 * rng.normal(size=(len(CHANNELS), 1))
        x += 3.0 * rng.normal(size=(1, t.size))  # common-mode noise
        if y[i]:
            x += amp * gain[:, None] * bump[None, :]
        epochs.append(Epoch(data=x, fs=FS, channels=CHANNELS, t0=10.0 + 3 * i, t1=10.8 + 3 * i, marker="ai_action"))
    return epochs, y


def _auc(p: np.ndarray, y: np.ndarray) -> float:
    pos, neg = p[y == 1], p[y == 0]
    return float(((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()))


@pytest.fixture(scope="module")
def data():
    return _make(160, 0.3, 0), _make(80, 0.3, 1), _make(120, 0.3, 2)


@pytest.fixture(scope="module")
def fitted(data):
    (tr, ytr), (ca, yca), _ = data
    return ErrPDetector().fit(tr, ytr, ca, yca)


def test_protocol_conformance():
    det = ErrPDetector()
    assert isinstance(det, Detector)
    assert det.state == "error"
    assert det.sources == ("eeg",)
    assert det.window == (0.0, 0.8)
    assert "FCz" in det.channels and "Cz" in det.channels
    assert set(DEFAULT_REFERENCE) <= set(det.channels)


def test_predict_before_fit_raises(data):
    _, _, (te, _) = data
    with pytest.raises(RuntimeError):
        ErrPDetector().predict(te[0])


@pytest.mark.parametrize("features", ["xdawn-ts", "xdawn-lda"])
def test_probabilities_valid_and_informative(data, features):
    (tr, ytr), (ca, yca), (te, yte) = data
    det = ErrPDetector(features=features).fit(tr, ytr, ca, yca)
    p, ab = det.predict_proba_batch(te)
    assert p.shape == (len(te),) and ab.dtype == bool
    assert np.all((p >= 0.0) & (p <= 1.0)) and np.all(np.isfinite(p))
    assert _auc(p, yte) > 0.8
    single = [det.predict(e) for e in te[:5]]
    assert np.allclose([s[0] for s in single], p[:5])
    assert all(isinstance(s[1], bool) for s in single)


def test_emit_makes_valid_state_event(fitted, data):
    _, _, (te, _) = data
    ev = emit(fitted, te[0], t_emit=te[0].t1 + 0.01, provenance={"dataset": "synthetic"})
    assert isinstance(ev, StateEvent)
    assert ev.state == "error" and ev.sources == ("eeg",)
    assert ev.calibration_id.startswith("errp-cal-")
    assert ev.model == "errp-xdawn-ts"
    assert StateEvent.from_dict(ev.to_dict()) == ev


def test_calibration_uses_only_calibration_split(data):
    (tr, ytr), (ca, yca), (te, _) = data
    a = ErrPDetector().fit(tr, ytr, ca, yca)
    # Same train split, different calibration split: classifier identical, calibration differs.
    (ca2, yca2) = _make(80, 0.3, 7)
    b = ErrPDetector().fit(tr, ytr, ca2, yca2)
    assert np.array_equal(a._fit.w, b._fit.w) and a._fit.b == b._fit.b
    assert a._platt != b._platt and a.calibration_id != b.calibration_id

    # calibrate() scores the calibration epochs only and never refits the classifier.
    c = ErrPDetector().fit_classifier(tr, ytr)
    w_before = c._fit.w.copy()
    seen = []
    orig = c._scores
    c._scores = lambda x: (seen.append(len(x)), orig(x))[1]  # type: ignore[method-assign]
    c.calibrate(ca, yca)
    assert seen == [len(ca)]
    assert np.array_equal(c._fit.w, w_before)


def test_abstain_band_from_calibration(fitted, data):
    _, (ca, _), (te, _) = data
    _, ab_cal = fitted.predict_proba_batch(ca)
    assert abs(ab_cal.mean() - 0.20) <= 0.05
    assert 0.0 < fitted.tau < 1.0 and fitted.delta >= 0.0
    no_abstain = ErrPDetector(abstain_fraction=0.0)
    (tr, ytr), (ca2, yca2), _ = data
    no_abstain.fit(tr, ytr, ca2, yca2)
    assert not no_abstain.predict_proba_batch(te)[1].any()


def test_missing_channel_raises(fitted):
    ep = Epoch(data=np.zeros((2, 410)), fs=FS, channels=["Fz", "Cz"], t0=0.0, t1=0.8)
    with pytest.raises(ValueError):
        fitted.predict(ep)


def test_single_class_train_rejected(data):
    (tr, ytr), (ca, yca), _ = data
    with pytest.raises(ValueError):
        ErrPDetector().fit(tr[:10], np.zeros(10, dtype=int), ca, yca)


def test_single_class_calibration_rejected(data):
    (tr, ytr), (ca, _), _ = data
    with pytest.raises(ValueError, match="calibration split needs both classes"):
        ErrPDetector().fit(tr, ytr, ca[:20], np.zeros(20, dtype=int))


def test_wrong_fs_rejected(fitted, data):
    _, _, (te, _) = data
    assert fitted.fit_fs == FS
    e = te[0]
    bad = Epoch(data=e.data, fs=520.0, channels=e.channels, t0=e.t0, t1=e.t1, marker=e.marker)
    with pytest.raises(ValueError, match="fs"):
        fitted.predict(bad)
    with pytest.raises(ValueError, match="fs"):
        fitted.predict_proba_batch([bad])


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_non_finite_input_abstains(fitted, data, bad):
    _, _, (te, _) = data
    e = te[0]
    x = e.data.copy()
    x[CHANNELS.index("FCz"), 100] = bad
    ep = Epoch(data=x, fs=e.fs, channels=e.channels, t0=e.t0, t1=e.t1, marker=e.marker)
    assert fitted.predict(ep) == (0.5, True)
    p, ab = fitted.predict_proba_batch([ep, te[1]])
    assert p[0] == 0.5 and ab[0]
    assert p[1] == pytest.approx(fitted.predict(te[1])[0])
    # NaN on a channel the detector does not read is ignored.
    x2 = e.data.copy()
    x2[CHANNELS.index("Fp1"), :] = np.nan
    ep2 = Epoch(data=x2, fs=e.fs, channels=e.channels, t0=e.t0, t1=e.t1, marker=e.marker)
    assert fitted.predict(ep2) == pytest.approx(fitted.predict(e))
