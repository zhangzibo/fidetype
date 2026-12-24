"""Generated packet boundaries and terminal faults, without recordings or I/O."""

import sys
from itertools import cycle
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg import replay
    from tools.causal_emg.streaming import StreamingDecoder
finally:
    sys.path.pop(0)


def _case(source="kt-semg"):
    channels = replay.PROFILES[source].N_CHANNELS
    rng = np.random.default_rng(12)
    opts = dict(source=source, sample_rate_hz=2000)
    training = rng.normal(size=(6 * 40, channels))
    decoder = replay.fit_source([(training, (1, 1, 27))], steps=2, **opts)
    return decoder, rng.normal(size=(13 * 40, channels)), opts


@pytest.mark.parametrize("source", ["kt-semg", "toronto-semg"])
@pytest.mark.parametrize("sizes", [(1,), (40,), (39, 2, 82, 17, 5), (520,)])
def test_online_matches_replay_at_each_boundary(source, sizes):
    decoder, x, opts = _case(source)
    ref = replay.replay(decoder, x, **opts)
    stream = StreamingDecoder(decoder, **opts)
    rows = []
    pos = 0
    for size in cycle(sizes):
        packet = x[pos : pos + size].copy()
        stream.push(packet, start_sample=pos, emit=lambda t, row: rows.append((t, row)))
        packet.fill(np.nan)  # The caller may reuse packet memory immediately.
        pos += len(packet)
        assert len(rows) == pos // 40
        assert len(stream._context) == min(2, pos // 40)
        assert len(stream._pending) == pos % 40
        if pos == len(x):
            break
    stream.finish()
    times, scores = zip(*rows)
    np.testing.assert_array_equal(times, ref.frame_times)
    np.testing.assert_array_equal(np.stack(scores), ref.log_probs, strict=True)
    with pytest.raises(RuntimeError):
        stream.push(x, start_sample=pos, emit=lambda *_: None)
    with pytest.raises(RuntimeError):
        stream.finish()


@pytest.mark.parametrize("bad", [39, 41, 40.0, True, np.timedelta64(40, "ns")])
def test_invalid_sample_index_is_terminal(bad):
    decoder, x, opts = _case()
    stream = StreamingDecoder(decoder, **opts)
    stream.push(x[:40], start_sample=0, emit=lambda *_: None)
    with pytest.raises(ValueError, match="contiguous"):
        stream.push(x[40:], start_sample=bad, emit=lambda *_: pytest.fail())
    with pytest.raises(RuntimeError):
        stream.push(x[40:], start_sample=40, emit=lambda *_: None)
    with pytest.raises(RuntimeError):
        stream.finish()


@pytest.mark.parametrize("end", [0, 1, 79, 121])
def test_incomplete_finish_is_terminal(end):
    decoder, x, opts = _case()
    stream = StreamingDecoder(decoder, **opts)
    rows = []
    if end:
        stream.push(x[:end], start_sample=0, emit=lambda t, _: rows.append(t))
    with pytest.raises(ValueError, match="incomplete"):
        stream.finish()
    assert len(rows) == end // 40
    with pytest.raises(RuntimeError):
        stream.finish()


@pytest.mark.parametrize("fault", ["nonfinite", "callback", "decoder", "range"])
def test_late_failure_never_completes_example(fault):
    decoder, x, opts = _case()
    ref = replay.replay(decoder, x, **opts)
    stream = StreamingDecoder(decoder, **opts)
    rows = []
    if fault == "nonfinite":
        x[85, 0] = np.nan

    def receive(t, row):
        rows.append((t, row))
        if len(rows) == 2:
            if fault == "callback":
                raise ValueError("callback failure")
            if fault == "decoder":
                decoder.offset[0] = np.nan
            if fault == "range":
                decoder.offset[0] = -1e100

    with pytest.raises(ValueError, match="nonfinite|callback failure|invalid frame"):
        stream.push(x, start_sample=0, emit=receive)
    assert [t for t, _ in rows] == [0.02, 0.04]
    np.testing.assert_array_equal([row for _, row in rows], ref.log_probs[:2])
    with pytest.raises(RuntimeError):
        stream.finish()


def test_fixed_profile_and_no_metadata():
    decoder, x, opts = _case()
    for change in (dict(source="toronto-semg"), dict(source="unknown"), dict(sample_rate_hz=1000)):
        with pytest.raises(ValueError):
            StreamingDecoder(decoder, **(opts | change))
    stream = StreamingDecoder(decoder, **opts)
    with pytest.raises(TypeError):
        stream.push(x, start_sample=0, emit=lambda *_: None, meta={})
    stream.push(x[:40], start_sample=0, emit=lambda *_: None)
    with pytest.raises(ValueError):
        stream.push(x[40:, :16], start_sample=40, emit=lambda *_: pytest.fail())
    with pytest.raises(RuntimeError):
        stream.finish()
