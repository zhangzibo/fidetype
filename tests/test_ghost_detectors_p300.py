"""P300 surprise detector (src/fidetype/ghost/detectors/p300.py), synthetic data only."""

import numpy as np
import pytest

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.detectors.p300 import P300Detector, bin_features, choose_abstain, platt_fit

FS = 256.0
CH = ("Fz", "Cz", "Pz", "Oz")
S = 205  # 0.8 s at 256 Hz


def _synth(n: int, rng: np.random.Generator, rate: float = 0.2, amp: float = 4.0):
    y = rng.random(n) < rate
    t = np.arange(S) / FS
    bump = np.exp(-((t - 0.35) ** 2) / (2 * 0.06**2))  # P300-like bump
    gain = np.array([0.5, 0.8, 1.0, 0.4])
    x = rng.normal(0, 5, (n, len(CH), S)) + rng.normal(0, 20, (n, len(CH), 1))  # noise + DC offsets
    x += amp * y[:, None, None] * gain[None, :, None] * bump[None, None, :]
    return x, y


def _fitted(seed: int = 0) -> P300Detector:
    rng = np.random.default_rng(seed)
    xf, yf = _synth(600, rng)
    xc, yc = _synth(300, rng)
    return P300Detector(CH, FS).fit(xf, yf, xc, yc)


def _auc(s, y):
    s, y = np.asarray(s), np.asarray(y, bool)
    r = np.argsort(np.argsort(s)) + 1
    return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


def test_satisfies_protocol() -> None:
    det = _fitted()
    assert isinstance(det, Detector)
    assert det.state == "surprise"
    assert det.sources == ("eeg",)
    assert det.window == (0.0, 0.8)
    assert det.calibration_id.startswith("p300-")


def test_probabilities_in_unit_interval_and_separable() -> None:
    det = _fitted()
    rng = np.random.default_rng(9)
    xt, yt = _synth(400, rng)
    p = det.predict_proba(xt)
    assert np.all((p >= 0) & (p <= 1))
    assert _auc(p, yt) > 0.8
    # extreme input still gives a probability
    p_big = det.predict_proba(xt * 1e6)
    assert np.all((p_big >= 0) & (p_big <= 1))


def test_emit_gives_valid_state_event_and_selects_channels_by_name() -> None:
    det = _fitted()
    rng = np.random.default_rng(3)
    x, _ = _synth(1, rng)
    # epoch with extra channels, other order, EEG_ prefix
    names = ("EEG_Oz", "EEG_T7", "EEG_Pz", "EEG_Cz", "EEG_Fz")
    data = np.vstack([x[0, 3], rng.normal(0, 5, S), x[0, 2], x[0, 1], x[0, 0]])
    ep = Epoch(data=data, fs=FS, channels=names, t0=5.0, t1=5.8, marker="ai_action")
    ev = emit(det, ep, t_emit=5.81)
    assert isinstance(ev, StateEvent)
    assert ev.state == "surprise" and ev.sources == ("eeg",)
    assert 0.0 <= ev.p <= 1.0
    assert StateEvent.from_dict(ev.to_dict()) == ev
    p_direct = det.predict_proba(x)[0]
    assert ev.p == pytest.approx(p_direct)


def test_predict_rejects_wrong_fs_or_missing_channel() -> None:
    det = _fitted()
    with pytest.raises(ValueError):
        det.predict(Epoch(data=np.zeros((4, S)), fs=500.0, channels=CH, t0=0, t1=0.8))
    with pytest.raises(ValueError):
        det.predict(Epoch(data=np.zeros((3, S)), fs=FS, channels=CH[:3], t0=0, t1=0.8))


def test_calibration_split_isolation() -> None:
    rng = np.random.default_rng(1)
    xf, yf = _synth(600, rng)
    xc, yc = _synth(300, rng)
    xc2, yc2 = _synth(300, rng, rate=0.4)
    a = P300Detector(CH, FS).fit(xf, yf, xc, yc)
    b = P300Detector(CH, FS).fit(xf, yf, xc2, yc2)
    # LDA depends only on the fit split
    np.testing.assert_array_equal(a.w, b.w)
    assert a.b == b.b
    # Platt + abstain depend only on the calibration split
    c = P300Detector(CH, FS)
    c.fit_lda(c.features(xf), yf)
    feats_c = c.features(xc)
    c.calibrate(feats_c, yc)
    assert c.platt == a.platt and c.abstain_conf == a.abstain_conf
    assert a.platt != b.platt
    # changing the fit split changes the LDA but calibrate() never sees fit data
    d = P300Detector(CH, FS)
    d.fit_lda(d.features(xf[::-1]), yf[::-1])
    np.testing.assert_allclose(d.w, a.w, rtol=1e-8, atol=1e-10)


def test_abstain_rule() -> None:
    p = np.array([0.05, 0.1, 0.45, 0.55, 0.9, 0.95])
    y = np.array([0, 0, 1, 0, 1, 1], bool)
    # the two middle cases are wrong; above 0.55 confidence all are right
    assert choose_abstain(p, y, 0.95) == 0.56
    assert choose_abstain(np.full(4, 0.5), np.array([0, 1, 0, 1], bool), 0.95) == 1.0
    det = _fitted()
    p_t = np.array([0.5, 0.99, 0.01])
    ab = det.abstains(p_t)
    assert ab[0] == (det.abstain_conf > 0.5)


def test_platt_recovers_logistic() -> None:
    rng = np.random.default_rng(2)
    s = rng.normal(0, 2, 20000)
    y = rng.random(len(s)) < 1 / (1 + np.exp(-(1.5 * s - 1.0)))
    a, b = platt_fit(s, y)
    assert a == pytest.approx(1.5, abs=0.1) and b == pytest.approx(-1.0, abs=0.1)


def test_bin_features_shape_and_demean() -> None:
    x = np.ones((3, 2, S)) * 7.0
    f = bin_features(x, FS, (0.0, 0.8), 16)
    assert f.shape == (3, 32)
    np.testing.assert_allclose(f, 0.0, atol=1e-12)
    with pytest.raises(ValueError):
        bin_features(np.zeros((2, 50)), FS, (0.0, 0.8), 16)


def test_unfitted_raises() -> None:
    det = P300Detector(CH, FS)
    with pytest.raises(RuntimeError):
        det.predict(Epoch(data=np.zeros((4, S)), fs=FS, channels=CH, t0=0, t1=0.8))


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_non_finite_input_abstains(bad) -> None:
    det = _fitted()
    x = np.zeros((4, S))
    x[1, 50] = bad
    assert det.predict(Epoch(data=x, fs=FS, channels=CH, t0=0, t1=0.8)) == (0.5, True)


def test_short_epoch_warns() -> None:
    with pytest.warns(RuntimeWarning, match="fewer than"):
        bin_features(np.zeros((2, S - 5)), FS, (0.0, 0.8), 16)
