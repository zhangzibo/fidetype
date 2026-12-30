"""Generated in-memory packets only. No split, recording or weight files."""
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.adapters.toronto_semg import RhdRecording
from fidetype.conformance import check
from fidetype.eval.metrics import ctc_greedy_decode

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import replay, toronto, toronto_eval as ev, toronto_stream as ts  # noqa: E402
from tools.causal_emg import test_causal_toronto_eval as toy  # noqa: E402

KEY = ev.Key("generated", "toy", "synthetic")
PROFILE = dict(source="toronto-semg", sample_rate_hz=2000)


@pytest.fixture
def fitted():
    return replay.fit_source(replay._generated(16, 10), steps=2, seed=7, **PROFILE)


def recording(n=327):
    x = np.random.default_rng(n).normal(size=(16, n)).astype(np.float32)
    return RhdRecording(2000., [f"ch{i}" for i in range(16)], x, np.arange(-50, n-50, dtype=np.int64),
                        (2, 0), 0, (1., 500.))


def run(decoder, rec, packets, **overrides):
    args = dict(key=KEY, read_recording=lambda k: (k, rec),
                expected_sha256=ev.recording_digest(KEY, rec), packets=packets)
    return ts.stream(decoder, **(args | overrides))


@pytest.mark.parametrize("n,cuts", [(40, [1, 39]), (79, [40, 41]), (320, []),
                                    (327, [1, 39, 41, 150, 319, 323]), (327, list(range(1, 327)))])
def test_fitted_parity(fitted, n, cuts, monkeypatch):
    rec = recording(n)
    monkeypatch.setattr(toronto, "labels", lambda *a: pytest.fail("label access"))
    monkeypatch.setattr(ev, "roster", lambda: pytest.fail("test split access"))
    pin = ev.Pin(KEY, ev.recording_digest(KEY, rec), "0"*64)
    sealed = ev._seal(fitted, pin, lambda k: (k, rec))
    ref = replay.replay(fitted, toronto.samples(rec), **PROFILE)
    monkeypatch.setattr(replay, "replay", lambda *a, **kw: pytest.fail("offline shortcut"))
    out = run(fitted, rec, zip([0, *cuts], [*cuts, n]))
    stream = out.stream
    assert check(stream).passes("trust-ready")
    assert (out.n_samples, ctc_greedy_decode(stream)) == sealed
    assert out.discarded_samples == n % 40 and stream.n_frames == n // 40
    assert stream.source == ref.source == "generated-toronto-semg"
    assert stream.meta == ref.meta and stream.vocab == ref.vocab and stream.blank_id == ref.blank_id
    assert stream.latency == 0 and stream.frame_period == .02
    np.testing.assert_array_equal(stream.frame_times, ref.frame_times, strict=True)
    np.testing.assert_array_equal(stream.log_probs, ref.log_probs, strict=True)


def test_literal_decode():
    out = run(toy.decoder(), toy.recording(), [(0, 77), (77, 327)])
    assert ctc_greedy_decode(out.stream) == "  aa "


def test_no_future_context_and_reset(fitted, monkeypatch):
    rec = recording()
    emitted = []
    original = ts.StreamingDecoder.push

    def push(self, x, *, start_sample, emit):
        def observe(t, row):
            emitted.append(t)
            emit(t, row)
        original(self, x, start_sample=start_sample, emit=observe)

    def packets():
        yield 0, 79
        assert emitted == [.02]
        yield 79, 327

    monkeypatch.setattr(ts.StreamingDecoder, "push", push)
    first = run(fitted, rec, packets()).stream
    rec.amplifier_uv[:, 80:] *= 3
    changed = run(fitted, rec, [(0, 327)]).stream
    np.testing.assert_array_equal(first.log_probs[:2], changed.log_probs[:2])
    assert not np.array_equal(first.log_probs[2:], changed.log_probs[2:])
    again = run(fitted, recording(), [(0, 320), (320, 327)]).stream
    np.testing.assert_array_equal(first.log_probs, again.log_probs)


@pytest.mark.parametrize("packets", [[], [(1, 327)], [(0, 80), (81, 327)], [(0, 80), (79, 327)],
                                     [(0, 320)], [(0, 328)], [(0, 320), (320, 320), (320, 327)],
                                     [(False, 327)], [(0, 327.)], [(0, 327), (326, 327)], [{0, 327}]])
def test_packet_faults(fitted, packets):
    with pytest.raises(ValueError, match="rejected"):
        run(fitted, recording(), packets)


@pytest.mark.parametrize("fault", ["key", "head", "tail", "counter", "channel", "nan", "decoder"])
def test_reject_before_push(fitted, monkeypatch, fault):
    rec = recording()
    digest = ev.recording_digest(KEY, rec)
    observed = KEY
    if fault == "key":
        observed = KEY._replace(participant="other")
    elif fault in ("head", "tail"):
        rec.amplifier_uv[0, 0 if fault == "head" else -1] += 1
    elif fault == "channel":
        rec.channel_names.reverse()
    elif fault == "decoder":
        fitted.kernel[0, 0] = np.inf
    else:
        if fault == "counter":
            rec.timestamps[-1] += 1
        else:
            rec.amplifier_uv[0, -1] = np.nan
        digest = ev.recording_digest(KEY, rec)  # matching digest cannot repair invalid samples
    monkeypatch.setattr(ts.StreamingDecoder, "push", lambda *a, **kw: pytest.fail("early push"))
    with pytest.raises(ValueError):
        run(fitted, rec, [(0, 327)], read_recording=lambda k: (observed, rec), expected_sha256=digest)


@pytest.mark.parametrize("fault", ["pin", "reader", "packet", "clock", "row", "finish", "sdk"])
def test_failure_withholds_stream_and_details(fitted, monkeypatch, fault):
    def fail(*args, **kwargs):
        raise RuntimeError("sensitive marker")

    def late():
        yield 0, 327
        fail()

    kwargs = {}
    if fault == "pin":
        kwargs.update(expected_sha256="", read_recording=lambda k: pytest.fail("reader"))
    if fault == "reader":
        kwargs["read_recording"] = fail
    if fault == "clock":
        push = ts.StreamingDecoder.push
        monkeypatch.setattr(ts.StreamingDecoder, "push", lambda self, x, start_sample, emit:
                            push(self, x, start_sample=start_sample, emit=lambda t, row: emit(t+.01, row)))
    if fault == "row":
        score = ts.StreamingDecoder._score
        monkeypatch.setattr(ts.StreamingDecoder, "_score", lambda self, x: score(self, x) + 1.)
    if fault == "finish":
        monkeypatch.setattr(ts.StreamingDecoder, "finish", fail)
    if fault == "sdk":
        monkeypatch.setattr(ts, "check", fail)
    with pytest.raises(ValueError) as err:
        run(fitted, recording(), late() if fault == "packet" else [(0, 327)], **kwargs)
    assert str(err.value) == "generated Toronto stream rejected"
    assert err.value.__cause__ is err.value.__context__ is None
