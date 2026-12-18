"""Generated signals and synthetic LDA parameters. No asset or recording access."""
from pathlib import Path
import runpy

import numpy as np
import pytest

from fidetype.adapters import kt_semg as kt
from fidetype.live.model import KeyWindowModel
from fidetype.live.onset import EnvelopeDetector, LinearOnsetDetector

api = runpy.run_path(str(Path(__file__).with_name("decode.py")))
decode = api["decode"]
check_split = api["check_split"]
FS, C = kt.SAMPLE_RATE_HZ, kt.N_CHANNELS


def model():
    d = 2 * C
    rng = np.random.default_rng(23)
    lda = kt.LdaKeyDecoder(means=rng.normal(0, 0.01, (32, d)), precision=np.eye(d),
                           log_prior=np.full(32, -np.log(32)), mu=np.zeros(d), scale=np.ones(d))
    card = dict(sample_rate=FS, channels=C, training={"model_runs": ["run1", "run3"]},
                window=dict(pre_s=kt.WINDOW_PRE_S, post_s=kt.WINDOW_POST_S, n_sub=2))
    return KeyWindowModel(lda, card, scaler_prior=(np.zeros(d), np.ones(d)))


def signal():
    rng = np.random.default_rng(81)
    x = rng.normal(0, 0.001, (6400, C)).astype(np.float32)
    for i in (700, 1800, 3200, 4800, 5900):
        x[i:i+60] += rng.normal(size=(60, C))
    return x


def linear():
    return LinearOnsetDetector(FS, C, np.r_[np.zeros(C), np.ones(C) / C], 0,
                               np.zeros(C), np.ones(C), context=2, theta=-3, delay_s=0.05)


def envelope():
    return EnvelopeDetector(FS, C, warmup_s=0.2)


@pytest.mark.parametrize("make", [linear, envelope])
def test_actual_detector_lda_and_causal_scaler(make):
    x, m, det = signal(), model(), make()
    original = x.copy()
    times, lp = decode(x, m, det, chunk_samples=137)
    assert len(times) >= 3 and np.all(np.diff(times) > 0)
    assert lp.shape == (len(times), len(kt.KEY_VOCAB))
    np.testing.assert_allclose(np.exp(lp).sum(axis=1), 1)
    # Independent single-block reference, whole-array index lookup as in live.
    clock = np.arange(len(x)) / FS
    peaks = make().process(x, clock)
    expected = [p for p in peaks if m.pre_s <= p <= clock[-101]]  # 100 ticks of post-delay
    np.testing.assert_array_equal(times, expected)
    indices = np.searchsorted(clock, times)
    features = kt.window_features(x, indices / FS)
    expected_lp = m.lda.predict_log_proba(m.new_scaler().update_transform(features))
    np.testing.assert_allclose(lp, expected_lp, atol=1e-12)
    np.testing.assert_array_equal(x, original)
    # Consecutive calls with the same detector must start from fresh state.
    t2, lp2 = decode(x, m, det, chunk_samples=19)
    np.testing.assert_array_equal(t2, times)
    np.testing.assert_allclose(lp2, lp, atol=1e-12)


@pytest.mark.parametrize("make", [linear, envelope])
def test_no_future_or_cross_run_statistics(make):
    x, m, det = signal(), model(), make()
    t, lp = decode(x[:4000], m, det, chunk_samples=311)
    assert len(t) > 1
    x[4000:] *= 500
    later, rows = decode(x, m, det, chunk_samples=len(x))
    np.testing.assert_array_equal(later[:len(t)], t)
    np.testing.assert_allclose(rows[:len(t)], lp, atol=1e-12)
    for n in (0, 20, 5000):
        empty, probs = decode(np.zeros((n, C)), m, det)
        assert empty.shape == (0,) and probs.shape == (0, 32)


def test_delayed_windows_and_edges():
    x, m, det = signal(), model(), envelope()
    # Inject detector output only in this boundary test. The first peak lacks
    # history, the next waits across chunks, and the last lacks future samples.
    def process(samples, times):
        if times[0] == 0:
            return [0.02, 0.1997]
        return [0.38] if times[0] == 0.2 else []

    det.process = process
    t, lp = decode(x[:800], m, det, chunk_samples=400)
    np.testing.assert_array_equal(t, [0.1997])
    f = kt.window_features(x[:800], [400 / FS])
    np.testing.assert_allclose(lp, m.log_proba(m.new_scaler().update_transform(f)))
    with pytest.raises(TypeError):
        decode(x, m, det, key_times=[0.4])
    with pytest.raises(TypeError):
        decode(x, m, det, labels=[1])


@pytest.mark.parametrize("chunk", [19, 411])
@pytest.mark.parametrize("onset,center", [(0.155, 310), (0.15525, 311)])
def test_exact_post_tick(chunk, onset, center):
    x, m, det = signal(), model(), envelope()
    det.process = lambda samples, clock: [onset] if clock[0] <= center / FS <= clock[-1] else []
    # The 100-tick delay expires on tick 410 or 411, not one sample later.
    due = center + 100
    assert decode(x[:due], m, det, chunk_samples=chunk)[0].size == 0
    t, lp = decode(x[:due + 1], m, det, chunk_samples=chunk)
    np.testing.assert_array_equal(t, [onset])
    f = kt.window_features(x[center - 300:due], [0.15])
    np.testing.assert_allclose(lp, m.log_proba(m.new_scaler().update_transform(f)))


def test_bad_signal_or_clock():
    m, det = model(), linear()
    for x in (np.zeros(C), np.zeros((50, 31)), np.full((50, C), np.nan)):
        with pytest.raises(ValueError):
            decode(x, m, det)
    with pytest.raises(ValueError):
        decode(signal(), m, det, chunk_samples=0)
    with pytest.raises(ValueError):
        decode(signal(), m, EnvelopeDetector(1000, C))
    m.card["vocab"] = kt.KEY_VOCAB[::-1]
    with pytest.raises(ValueError):
        decode(signal(), m, det)
    del m.card["vocab"]
    m.card["sample_rate"] = 1000
    with pytest.raises(ValueError):
        decode(signal(), m, det)


@pytest.mark.parametrize("peaks", [[np.nan], [np.inf], [0.2, 0.2], [0.3, 0.2]])
def test_invalid_detector_output(peaks):
    det = envelope()
    det.process = lambda samples, times: peaks
    with pytest.raises(ValueError, match="detection"):
        decode(signal(), model(), det)


def test_invalid_posterior():
    m = model()
    m.log_proba = lambda features: np.zeros((1, 32))
    with pytest.raises(ValueError, match="posterior"):
        decode(signal(), m, linear())


def test_split_leakage():
    m = model()
    ids = [f"run{i}" for i in range(1, 30)]
    roles = dict(train=ids[:20], cal=ids[20:23], test=ids[23:],
                 detector_fit=["run1", "run2"], detector_tune=["run21"])
    check_split(m, **roles)
    m.card["training"]["signal_preset"] = "raw"
    check_split(m, **roles)
    for change in (dict(detector_fit=["run21"]), dict(detector_tune=["run24"]),
                   dict(test=ids[24:]), dict(cal=["run1", "run22", "run23"])):
        with pytest.raises(ValueError):
            check_split(m, **(roles | change))
    for fitted in ([], ["run3", "run24"], ["run21"]):
        m.card["training"]["model_runs"] = fitted
        with pytest.raises(ValueError):
            check_split(m, **roles)
    for replacement in ("run21", "run20 ", "run020", "run30"):
        m.card["training"]["model_runs"] = [replacement]
        bad = dict(roles, train=ids[:19] + [replacement], detector_fit=[replacement],
                   cal=(["run20", "run22", "run23"] if replacement == "run21" else roles["cal"]))
        with pytest.raises(ValueError, match="partitions"):
            check_split(m, **bad)


def test_reject_explicit_nonraw_preset():
    m = model()
    m.card["training"]["signal_preset"] = "wrist-semg"
    ids = [f"run{i}" for i in range(1, 30)]
    with pytest.raises(ValueError, match="raw"):
        check_split(m, train=ids[:20], cal=ids[20:23], test=ids[23:],
                    detector_fit=[], detector_tune=["run21"])
    with pytest.raises(ValueError, match="raw"):
        decode(signal(), m, linear())
