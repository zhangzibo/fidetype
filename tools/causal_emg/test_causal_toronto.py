"""Only generated, in-memory SDK recordings and observed event tuples."""
from dataclasses import replace
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.adapters.toronto_semg import RhdRecording
from fidetype.conformance import check
from fidetype.streams.vocab import VOCAB

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import replay, toronto  # noqa: E402


def recording(n=256, start=19):
    adc = np.arange(16 * n).reshape(16, n) % 37 - 18
    return RhdRecording(2000., [f"channel-{i}" for i in range(16)],
                        np.float32(.195) * adc.astype(np.float32),
                        np.arange(n, dtype=np.int64) + start, (3, 0), 0, (7.7, 500.))


def test_owned_complete_microvolts_and_original_counters():
    r = recording(start=-10)
    original = r.amplifier_uv.copy()
    r.amplifier_uv.flags.writeable = False
    x = toronto.samples(r)
    assert x.shape == (240, 16) and x.dtype == np.float32
    assert x.flags.c_contiguous and x.flags.owndata and not np.shares_memory(x, r.amplifier_uv)
    np.testing.assert_array_equal(x, original[:, :240].T)
    x.fill(0)
    np.testing.assert_array_equal(r.amplifier_uv, original)
    np.testing.assert_array_equal(r.timestamps, np.arange(-10, 246))


def test_sdk_type_rate_and_channels():
    r = recording()
    with pytest.raises(ValueError):
        toronto.samples(vars(r))
    for rate in (1000, np.nan, True, "2000", np.timedelta64(2000, "ms")):
        with pytest.raises(ValueError):
            toronto.samples(replace(r, sample_rate=rate))
    for names in (r.channel_names[:-1], tuple(r.channel_names), ["same"] * 16,
                  *([bad] + r.channel_names[1:] for bad in ("", None, " ", "CHANNEL-1", "\ufffd"))):
        with pytest.raises(ValueError):
            toronto.samples(replace(r, channel_names=names))


def test_matrix_and_discarded_samples_must_be_valid():
    r = recording()
    x = r.amplifier_uv
    for bad in (x.T, x[1:], x[0], x[:, :39], x.astype(float), x.astype(np.int16),
                x.astype(complex), np.ma.array(x)):
        with pytest.raises(ValueError):
            toronto.samples(replace(r, amplifier_uv=bad))
    for pos, value in ((0, np.nan), (-1, np.inf), (-2, -np.inf)):
        bad = x.copy()
        bad[0, pos] = value
        with pytest.raises(ValueError):
            toronto.samples(replace(r, amplifier_uv=bad))


def test_counter_continuity_including_suffix_and_wrap():
    r = recording()
    t = r.timestamps
    for bad in (t[:-1], t[:, None], t.astype(float), t.astype(np.int32), np.ma.array(t),
                t[::-1], t + np.int64(np.iinfo(np.int64).max - 100)):
        with pytest.raises(ValueError, match="counter"):
            toronto.samples(replace(r, timestamps=bad))
    for pos in (1, 127, 240, 255):
        for jump in (-1, 1):
            bad = t.copy()
            bad[pos] += jump
            with pytest.raises(ValueError, match="counter"):
                toronto.samples(replace(r, timestamps=bad))


def test_complete_blocks_and_all_nonblank_ids():
    r = recording(1280)
    assert toronto.samples(r).shape == (1280, 16)
    events = tuple((i * 20000, c) for i, c in enumerate("abcdefghijklmnopqrstuvwxyz "))
    assert toronto.labels(events, r.n_samples) == tuple(range(1, 28))


def test_half_open_clock_and_ctc_capacity():
    assert toronto.labels(((0, " "), (1, " "), (119999, "z")), 256) == (27, 27, 26)
    assert toronto.labels(((19999, "a"),), 40) == (1,)
    for t in (120000, 127999):
        with pytest.raises(ValueError, match="suffix"):
            toronto.labels(((t, "a"),), 256)
    for t in (-1, 128000):
        with pytest.raises(ValueError, match="out-of-recording"):
            toronto.labels(((t, "a"),), 256)
    events = tuple((i * 20000, c) for i, c in enumerate(" " * 5 + "b" * 10))
    assert toronto.labels(events, 1120) == (27,) * 5 + (2,) * 10
    with pytest.raises(ValueError, match="CTC"):
        toronto.labels(events, 1119)


def test_reject_malformed_ambiguous_and_unsupported_events():
    for n in (0, 39, 256., True, np.timedelta64(256, "us")):
        with pytest.raises(ValueError):
            toronto.labels(((0, "a"),), n)
    for events in ((), [(0, "a")], ([0, "a"],), ((0,),), ((1, "a"), (1, "b")),
                   ((2, "a"), (1, "b")), ((0., "a"),), ((True, " "),), ((None, " "),)):
        with pytest.raises(ValueError):
            toronto.labels(events, 256)
    for char in ("", "A", "ab", "\t", "!", "<blank>", None, b"a"):
        with pytest.raises(ValueError):
            toronto.labels(((0, char),), 256)


def test_generated_fit_and_independent_replay():
    profile = dict(source="toronto-semg", sample_rate_hz=2000)
    train = recording()
    events = ((0, " "), (17001, "a"), (60000, "a"), (119999, "z"))
    target = toronto.labels(events, train.n_samples)
    assert target == (27, 1, 1, 26)
    decoder = replay.fit_source([(toronto.samples(train), target)], steps=2, **profile)
    probe = recording(384, start=123)
    probe.amplifier_uv *= -0.5
    stream = replay.replay(decoder, toronto.samples(probe), **profile)
    assert check(stream).passes("trust-ready")
    assert stream.vocab == list(VOCAB) and stream.blank_id == 0
    assert stream.log_probs.shape == (9, 28)
    np.testing.assert_allclose(stream.probs.sum(axis=1), 1, atol=1e-6)
    np.testing.assert_allclose(stream.frame_times, np.arange(1, 10) * .02)
    assert stream.meta["decoder.causal"] and stream.meta["decoder.lookahead_s"] == 0
