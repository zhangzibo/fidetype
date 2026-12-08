"""Generated signals and labels only."""

import numpy as np

from fidetype.live.onset import LinearOnsetDetector, match_onsets
from activity_gate import GatedDetector, PeakFeatures, PeakRun, segment_errors, select, train


def detector():
    rng = np.random.default_rng(12)
    return LinearOnsetDetector(2000, 4, rng.normal(size=80), 0, np.zeros(4), np.ones(4),
                               theta=-100, lag_s=-.0086, context=20)


def test_peak_features_match_streaming_and_reset():
    raw = np.random.default_rng(63).normal(size=(6000, 4))
    t = np.arange(len(raw)) / 2000
    reference = np.asarray(detector().process(raw, t))
    extractor = PeakFeatures(detector())
    times, feats = extractor.process(raw, t)
    assert len(times) > 20
    np.testing.assert_array_equal(times, reference)
    extractor.reset()
    blocks = [extractor.process(raw[i:i+37], t[i:i+37]) for i in range(0, len(t), 37)]
    np.testing.assert_array_equal(np.concatenate([v[0] for v in blocks]), times)
    np.testing.assert_allclose(np.concatenate([v[1] for v in blocks]), feats, atol=1e-10)
    gate = GatedDetector(detector(), np.zeros(extractor.width), 0, 0)
    for _ in range(2):
        np.testing.assert_array_equal(gate.process(raw, t), reference)
        gate.reset()


def test_fit_and_rematch_at_selection():
    peaks = np.arange(1., 11.)
    truth = peaks[::2]
    features = np.asarray([[2 + i / 30 if i % 2 == 0 else -2 - i / 30] for i in range(10)])
    w, b, thresholds = train([PeakRun(truth, peaks, features)])
    cutoff = select([PeakRun(truth, peaks, features)], w, b, thresholds)
    assert match_onsets(truth, peaks[features @ w + b >= cutoff], 0.05)["f1"] == 1
    # Removing the nearer peak can make a previously unmatched one a true positive.
    run = PeakRun(np.array([1.]), np.array([1., 1.04]), np.array([[0.], [1.]]))
    assert select([run], np.ones(1), 0, [0, 1]) == 1


def test_cer_counts_silent_bursts_and_insertions():
    out = segment_errors(["ab", "a", ""], [None, "aaa", "xx"])
    assert out == dict(segments=3, empty=1, edits=6, chars=3, mean_cer=5/3, corpus_cer=2)
