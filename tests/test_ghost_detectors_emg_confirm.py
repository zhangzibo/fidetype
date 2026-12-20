"""EMG confirm detector (src/fidetype/ghost/detectors/emg_confirm.py), synthetic data only."""

import numpy as np
import pytest

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector, shift_features

FS = 2000.0
CH = ("A-000", "A-001", "A-002", "A-003")
S = 1000  # 0.5 s at 2 kHz


def _synth(n: int, rng: np.random.Generator, rate: float = 0.3, scale: float = 1.0):
    """Confirm = a burst on channels 0-1; other activity = a burst on channels 2-3; rest = noise."""
    kind = rng.choice(3, size=n, p=[rate, (1 - rate) / 2, (1 - rate) / 2])  # 0 confirm, 1 other, 2 rest
    x = rng.normal(0, 5, (n, len(CH), S))
    env = np.exp(-((np.arange(S) / FS - 0.25) ** 2) / (2 * 0.06**2))
    burst = rng.normal(0, 30, (n, len(CH), S)) * env
    x[kind == 0, :2] += burst[kind == 0, :2]
    x[kind == 1, 2:] += burst[kind == 1, 2:]
    return scale * x, kind == 0


def _fitted(seed: int = 0) -> EmgConfirmDetector:
    rng = np.random.default_rng(seed)
    xf, yf = _synth(300, rng)
    xc, yc = _synth(200, rng)
    return EmgConfirmDetector(CH, FS).fit(xf, yf, xc, yc)


def _auc(s, y):
    s, y = np.asarray(s), np.asarray(y, bool)
    r = np.argsort(np.argsort(s)) + 1
    return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


def _epoch(x, fs=FS, ch=CH):
    return Epoch(data=x, fs=fs, channels=ch, t0=10.0, t1=10.5, marker=None)


def test_satisfies_protocol() -> None:
    det = _fitted()
    assert isinstance(det, Detector)
    assert det.state == "confirm"
    assert det.sources == ("emg",)
    assert det.window == (-0.2, 0.3)
    assert det.calibration_id.startswith("emgconfirm-")


def test_probabilities_in_unit_interval_and_separable() -> None:
    det = _fitted()
    xt, yt = _synth(300, np.random.default_rng(9))
    p = det.predict_proba(xt)
    assert np.all((p >= 0) & (p <= 1))
    assert _auc(p, yt) > 0.95


def test_detection_thresholds_from_calibration() -> None:
    det = _fitted()
    assert set(det.thresholds) == {0.8, 0.9}
    assert det.thresholds[0.9] <= det.thresholds[0.8]
    xt, yt = _synth(600, np.random.default_rng(3))
    hit = det.confirms(det.predict_proba(xt), 0.8)
    assert 0.6 <= hit[yt].mean() <= 1.0
    assert hit[~yt].mean() < 0.1


def test_emit_gives_valid_state_event() -> None:
    det = _fitted()
    x, _ = _synth(1, np.random.default_rng(1))
    ev = emit(det, _epoch(x[0]), t_emit=10.6)
    assert isinstance(ev, StateEvent)
    assert ev.state == "confirm" and ev.sources == ("emg",)
    assert 0.0 <= ev.p <= 1.0
    assert StateEvent.from_dict(ev.to_dict()) == ev


def test_channel_selection_by_name_and_case() -> None:
    det = _fitted()
    x, _ = _synth(1, np.random.default_rng(2))
    rev = tuple(reversed(CH))
    p1, _ = det.predict(_epoch(x[0]))
    p2, _ = det.predict(_epoch(x[0][::-1], ch=tuple(c.lower() for c in rev)))
    assert p1 == pytest.approx(p2)
    with pytest.raises(ValueError):
        det.predict(_epoch(x[0][:3], ch=CH[:3]))


def test_one_class_rejected() -> None:
    rng = np.random.default_rng(0)
    x, _ = _synth(100, rng)
    det = EmgConfirmDetector(CH, FS)
    with pytest.raises(ValueError):
        det.fit_lda(det.features(x), np.zeros(100, bool))
    det.fit_lda(det.features(x), np.arange(100) % 2 == 0)
    with pytest.raises(ValueError):
        det.calibrate(det.features(x), np.ones(100, bool))


def test_fs_mismatch_rejected() -> None:
    det = _fitted()
    x, _ = _synth(1, np.random.default_rng(4))
    with pytest.raises(ValueError):
        det.predict(_epoch(x[0], fs=1000.0))
    with pytest.raises(ValueError):
        EmgConfirmDetector(CH, 500.0)  # 450 Hz band edge above Nyquist


def test_nan_and_flat_channel_abstain() -> None:
    det = _fitted()
    x, _ = _synth(1, np.random.default_rng(5))
    bad = x[0].copy()
    bad[1, 10] = np.nan
    assert det.predict(_epoch(bad)) == (0.5, True)
    flat = x[0].copy()
    flat[2] = 0.0
    assert det.predict(_epoch(flat)) == (0.5, True)
    assert det.predict(_epoch(np.zeros((len(CH), S)))) == (0.5, True)


def test_unfitted_raises() -> None:
    det = EmgConfirmDetector(CH, FS)
    with pytest.raises(RuntimeError):
        det.predict(_epoch(np.ones((len(CH), S))))


def test_baseline_is_a_feature_shift_and_restores_scale() -> None:
    det = EmgConfirmDetector(CH, FS)
    rng = np.random.default_rng(6)
    x, _ = _synth(20, rng)
    b = np.array([1.0, 2.0, 0.5, 4.0])
    direct = det.raw_features(x / b[None, :, None])
    assert np.allclose(shift_features(det.raw_features(x), np.log(b), det.n_sub), direct, atol=1e-6)
    # a detector fitted at scale 1 still works on data 10x larger once the baseline is set
    fitted = _fitted()
    rest, _ = _synth(200, np.random.default_rng(7), rate=0.0)
    fitted.set_baseline(rest)
    xt, yt = _synth(300, np.random.default_rng(8))
    p_ref = fitted.predict_proba(xt)
    fitted.set_baseline(rest * 10)
    p_big = fitted.predict_proba(xt * 10)
    assert np.allclose(p_ref, p_big, atol=1e-6)
    with pytest.raises(ValueError):
        fitted.set_baseline(rms=np.zeros((5, len(CH))))


def test_calibration_id_tracks_parameters() -> None:
    a, b = _fitted(0), _fitted(1)
    assert a.calibration_id != b.calibration_id
    cid = a.calibration_id
    a.set_baseline(rms=np.full((3, len(CH)), 2.0))
    assert a.calibration_id != cid


def test_needs_baseline_refuses_predict_until_set() -> None:
    rng = np.random.default_rng(4)
    xf, yf = _synth(300, rng)
    xc, yc = _synth(200, rng)
    det = EmgConfirmDetector(CH, FS, needs_baseline=True).fit(xf, yf, xc, yc)
    x, _ = _synth(1, np.random.default_rng(5))
    with pytest.raises(RuntimeError, match="set_baseline"):
        det.predict(_epoch(x[0]))
    with pytest.raises(RuntimeError, match="set_baseline"):
        det.predict(_epoch(np.zeros((len(CH), S))))  # the flat-input guard does not bypass the check
    with pytest.raises(RuntimeError, match="set_baseline"):
        det.predict_proba(x)
    plain = _fitted(4)
    assert det.calibration_id != plain.calibration_id  # the flag is part of the identity
    det.set_baseline(rms=np.ones((1, len(CH))))
    p, _ = det.predict(_epoch(x[0]))
    assert 0.0 <= p <= 1.0


def test_calibration_id_stable_across_save_and_load() -> None:
    a = _fitted(0)
    assert _fitted(0).calibration_id == a.calibration_id  # same fit, same id
    b = EmgConfirmDetector.from_bytes(a.to_bytes())
    assert b.calibration_id == a.calibration_id
    assert b.to_bytes() == a.to_bytes()
    xt, _ = _synth(20, np.random.default_rng(6))
    np.testing.assert_array_equal(a.predict_proba(xt), b.predict_proba(xt))
    c = EmgConfirmDetector(CH, FS, needs_baseline=True)
    c.__dict__.update({k: v for k, v in a.__dict__.items() if k not in ("needs_baseline", "calibration_id")})
    c.set_baseline(rms=np.full((2, len(CH)), 3.0))
    d = EmgConfirmDetector.from_bytes(c.to_bytes())
    assert d.needs_baseline and d.baseline_set and d.calibration_id == c.calibration_id


def test_thresholds_come_only_from_calibration_rows() -> None:
    rng = np.random.default_rng(7)
    xf, yf = _synth(300, rng)
    xc, yc = _synth(200, rng)
    xc2, yc2 = _synth(200, np.random.default_rng(8))
    a = EmgConfirmDetector(CH, FS).fit(xf, yf, xc, yc)
    b = EmgConfirmDetector(CH, FS).fit(xf, yf, xc2, yc2)
    np.testing.assert_array_equal(a.w, b.w)  # same fit rows, same LDA
    assert a.thresholds != b.thresholds  # thresholds follow the calibration rows
    p = a.proba_features(a.features(xc))
    for dr, t in a.thresholds.items():
        assert t == pytest.approx(float(np.quantile(p[yc], 1.0 - dr)))
