"""Offline replay checks on generated arrays only."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from fidetype.conformance import check
from fidetype.eval.metrics import ctc_greedy_ids
from fidetype.streams.vocab import BLANK_ID, VOCAB

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import replay as r  # noqa: E402


@pytest.mark.parametrize(("source", "channels"), [("kt-semg", 32), ("toronto-semg", 16)])
def test_block_clock_prefix_and_independent_examples(source, channels):
    kw = dict(source=source, sample_rate_hz=2000)
    decoder = r.fit_source(r._generated(channels, 1), steps=2, **kw)
    raw = np.random.default_rng(3).integers(-20000, 20000, (200, channels), dtype=np.int16)
    original = raw.copy()
    expected = np.sqrt(np.mean(raw.astype(float).reshape(5, 40, channels)**2, axis=1))
    np.testing.assert_allclose(r.rms_frames(raw, **kw), expected)
    out = r.replay(decoder, raw, **kw)
    assert out.vocab == list(VOCAB) and out.blank_id == BLANK_ID
    assert out.log_probs.shape == (5, 28)
    np.testing.assert_allclose(out.probs.sum(axis=1), 1, atol=1e-6)
    np.testing.assert_array_equal(out.frame_times, [0.02, 0.04, 0.06, 0.08, 0.10])
    assert out.frame_period == 0.02
    for end in range(1, 5):
        prefix = r.replay(decoder, raw[:40 * end], **kw)
        np.testing.assert_allclose(prefix.log_probs, out.log_probs[:end], atol=1e-6)
    r.replay(decoder, raw[::-1], **kw)
    np.testing.assert_array_equal(out.log_probs, r.replay(decoder, raw, **kw).log_probs)
    np.testing.assert_array_equal(raw, original)

    report = check(out)
    assert report.passes("trust-ready") and not report.passes("provenance")
    assert out.source == f"generated-{source}"
    assert out.latency == out.meta["decoder.lookahead_s"] == 0.0
    assert out.meta["decoder.causal"] is True and out.meta["calibration.applied"] is False
    assert out.meta["device.channel_count"] == channels
    assert set(out.meta) == {"device.modality", "device.channel_count", "decoder.name", "decoder.causal",
                             "decoder.lookahead_s", "language", "data.derived", "calibration.applied"}


def test_silence_and_unknown_amplitude_scale():
    raw = np.zeros((80, 16))
    raw[39, :3] = [-1e200, 1e-200, 1]
    x = r.rms_frames(raw, source="toronto-semg", sample_rate_hz=2000)
    np.testing.assert_allclose(x[0], np.abs(raw[39]) / np.sqrt(40), atol=0)
    assert not x[1].any()


def test_sdk_reordering_including_blank_repeats_and_space(monkeypatch):
    vocab = tuple(reversed(VOCAB))
    monkeypatch.setattr(r, "VOCAB", vocab)
    monkeypatch.setattr(r, "BLANK_ID", vocab.index(r.model.TOKENS[0]))
    kw = dict(source="kt-semg", sample_rate_hz=2000)
    raw = np.ones((200, 32))
    labels = (1, 1, 27)
    decoder = r.fit_source([(raw, labels)], steps=1, **kw)
    scores = np.eye(28)[[1, 1, 0, 1, 27]] * 20 + 10000
    monkeypatch.setattr(decoder, "logits", lambda x: scores)
    stream = r.replay(decoder, raw, **kw)
    assert ctc_greedy_ids(stream) == [vocab.index(r.model.TOKENS[i]) for i in labels]


def test_refuse_wrong_source_or_clock_and_incomplete_samples():
    kw = dict(source="toronto-semg", sample_rate_hz=2000)
    good = np.ones((80, 16))
    wrong = np.ones((80, 32))
    for bad in (good[:0], good[:-1], wrong, good[:, 0], good.T, good * np.nan,
                good * np.inf, good.astype(complex), good.astype(bool)):
        with pytest.raises(ValueError):
            r.rms_frames(bad, **kw)
    with pytest.raises(ValueError):
        r.rms_frames(good, source="unknown", sample_rate_hz=2000)
    for rate in (1000, np.timedelta64(2000, "ms"), np.nan):
        with pytest.raises(ValueError):
            r.rms_frames(good, source="toronto-semg", sample_rate_hz=rate)
    with pytest.raises(ValueError):
        r.fit_source([(good, (1,)), (wrong, (2,))], steps=1, **kw)
    decoder = r.fit_source([(good, (1,))], steps=1, **kw)
    with pytest.raises(ValueError):
        r.replay(decoder, wrong, source="kt-semg", sample_rate_hz=2000)


@pytest.mark.parametrize("bad", [(), (0,), (-1,), (True,), (28,), (1.5,), (1, 1)])
def test_never_trim_or_skip_invalid_targets(bad):
    raw = np.zeros((80, 16))
    with pytest.raises(ValueError):
        r.fit_source([(raw, (27,)), (raw, bad)], source="toronto-semg", sample_rate_hz=2000, steps=1)


def test_reject_missing_or_invalid_frame_scores(monkeypatch):
    raw = np.ones((80, 16))
    kw = dict(source="toronto-semg", sample_rate_hz=2000)
    decoder = r.fit_source([(raw, (1,))], steps=1, **kw)
    for scores in (np.zeros((1, 28)), np.full((2, 28), np.nan), np.eye(2, 28) * 1e100):
        monkeypatch.setattr(decoder, "logits", lambda x, z=scores: z)
        with pytest.raises(ValueError):
            r.replay(decoder, raw, **kw)


def test_isolated_demo_cli():
    result = subprocess.run([sys.executable, "-I", "-B", str(Path(r.__file__)), "--demo"],
                            check=True, capture_output=True, timeout=30)
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report == r.demo()
    assert report["input"] == "generated" and report["lookahead_s"] == 0
    assert set(report["sources"]) == {"kt-semg", "toronto-semg"}
    for row in report["sources"].values():
        assert row["probe_examples"] == row["trust_ready_streams"] == 4
        assert row["frames"] == 24 and row["reference_characters"] == 12
        assert row["cer"] == row["character_edits"] / 12
        assert all(type(value) in (int, float) for value in row.values())
