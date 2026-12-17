"""Tests of the SDK surface (M7-01): fidetype top-level API, writer, CLI, demo."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import fidetype
from fidetype import cli, demo
from fidetype.streams.simulator import NoisyDecoderSimulator, SimConfig
from fidetype.writer import hypothesis_event

ROOT = Path(__file__).resolve().parents[1]


def _sim(text: str = "hello world", seed: int = 0):
    return NoisyDecoderSimulator(SimConfig(target_cer=0.1, frame_rate_hz=25.0), seed=seed).simulate(text).stream


def test_public_names_resolve():
    for name in fidetype.__all__:
        assert getattr(fidetype, name) is not None, name
    assert fidetype.TrustLayer is fidetype.StreamingTrustLayer
    with pytest.raises(AttributeError):
        fidetype.no_such_name  # noqa: B018


def test_import_is_lazy():
    code = "import sys, fidetype; print('fidetype.trust.streaming' in sys.modules, 'fidetype.conformance' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["False", "False"]


def test_make_write_read_validate(tmp_path):
    st = _sim()
    meta = fidetype.stream_meta(modality="eeg", decoder_name="t", decoder_version="1")
    s = fidetype.make_stream(st.log_probs, frame_times=st.frame_times, frame_period=0.04, source="t", meta=meta)
    for ext in (".jsonl", ".npz"):
        p = fidetype.write_stream(s, tmp_path / f"s{ext}")
        back = fidetype.read_stream(p)
        np.testing.assert_allclose(back.log_probs, s.log_probs, atol=1e-5)
        assert fidetype.validate(p).passes("trust-ready")
    full = fidetype.stream_meta(modality="eeg", decoder_name="t", decoder_version="1", weights_sha256="0" * 64,
                                stream_id="auto", adapter_name="a", adapter_version="1")
    s2 = fidetype.make_stream(st.log_probs, frame_period=0.04, source="t", meta=full)
    assert fidetype.validate(s2).level == "provenance"
    with pytest.raises(fidetype.StreamRejected):
        fidetype.validate(fidetype.make_stream(st.log_probs, source="t"), level="trust-ready")


def _sparse_file(tmp_path, *frames):
    path = tmp_path / "generated.jsonl"
    header = dict(type="header", spec_version="1.0", vocab=["", "a"], vocab_type="char",
                  blank_id=0, source="generated", meta={})
    rows = [dict(type="frame", t=i, **fields) for i, fields in enumerate(frames)]
    path.write_text("".join(json.dumps(e) + "\n" for e in [header, *rows, {"type": "end"}]), encoding="utf-8")
    return path


@pytest.mark.parametrize("full_width", [True, False])
def test_sparse_precision_at_float32_boundary(tmp_path, full_width):
    from fidetype.conformance.io import load_stream

    top, rest = -1.2049728042259362, -0.35767494383873244
    frame = dict(top_ids=[1, 0] if full_width else [1],
                 top_log_probs=[top, None] if full_width else [top], rest_log_prob=rest)
    path = _sparse_file(tmp_path, frame)
    assert fidetype.validate(path, level="core").passes("core")
    for stream in (fidetype.read_stream(path), load_stream(path).stream):
        stream.validate()
        assert stream.log_probs.dtype == np.float32
        assert fidetype.validate(stream, level="core").passes("core")
        out = fidetype.write_stream(stream, tmp_path / "copy.jsonl")
        wire = json.loads(out.read_text(encoding="utf-8").splitlines()[1])
        assert wire["top_log_probs"][wire["top_ids"].index(1)] == top
        assert wire["rest_log_prob"] == rest
        assert np.array_equal(fidetype.read_stream(out).log_probs, stream.log_probs)
        with pytest.raises(ValueError, match="NPZ"):
            fidetype.write_stream(stream, tmp_path / "copy.npz")
        stream.log_probs[0, 1] = -2
        with pytest.raises(ValueError, match="log-sum-exp"):
            stream.validate()
        assert not fidetype.validate(stream).passes("core")
        with pytest.raises(ValueError, match="log-sum-exp"):
            fidetype.write_stream(stream, out)
    frame["top_log_probs"][0] -= 1e-8
    with pytest.raises(fidetype.StreamRejected):
        fidetype.read_stream(_sparse_file(tmp_path, frame))


def test_sparse_precision_at_jsonl_boundary(tmp_path):
    half = float(np.log(0.5))
    partial = dict(top_ids=[1], top_log_probs=[-3.913022955428146], rest_log_prob=-0.021202657317519465)
    path = _sparse_file(tmp_path, dict(top_ids=[1, 0], top_log_probs=[half, None], rest_log_prob=half),
                        partial, dict(log_probs=[half, half]))
    stream = fidetype.read_stream(path)
    out = fidetype.write_stream(stream, tmp_path / "copy.jsonl")
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert rows[2] == dict(type="frame", t=1, **partial)
    assert rows[3]["log_probs"] == [round(half, 6)] * 2
    assert fidetype.validate(out, level="core").passes("core")
    assert np.array_equal(fidetype.read_stream(out).log_probs[:2], stream.log_probs[:2])


def test_full_sparse_file_preserves_rest_and_all_rest(tmp_path):
    from fidetype.conformance.io import load_stream

    half = float(np.log(0.5))
    path = _sparse_file(tmp_path,
                        dict(log_probs=[0, None]),
                        dict(top_ids=[1, 0], top_log_probs=[half, None], rest_log_prob=half),
                        dict(top_ids=[0], top_log_probs=[half], rest_log_prob=half),
                        dict(top_ids=[0, 1], top_log_probs=[None, None], rest_log_prob=0))
    expected = np.array([[0, -np.inf], [-np.inf, half], [half, half], [-np.inf, -np.inf]], dtype=np.float32)
    assert fidetype.validate(path, level="core").passes("core")
    stream = fidetype.read_stream(path)
    for item in (stream, load_stream(path).stream):
        item.validate()
        assert fidetype.validate(item, level="core").passes("core")
        assert np.array_equal(item.log_probs, expected)

    out = fidetype.write_stream(stream, tmp_path / "copy.jsonl")
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()][1:-1]
    assert [i for i, row in enumerate(rows) if "rest_log_prob" in row] == [1, 3]
    assert rows[1]["rest_log_prob"] == half and rows[3]["rest_log_prob"] == 0
    assert "log_probs" not in rows[1] and "log_probs" not in rows[3]
    assert np.allclose(fidetype.read_stream(out).log_probs, expected)
    npz = tmp_path / "existing.npz"
    npz.write_bytes(b"unchanged")
    with pytest.raises(ValueError, match="sparse rest mass"):
        fidetype.write_stream(stream, npz)
    assert npz.read_bytes() == b"unchanged"


@pytest.mark.parametrize("fields", [
    dict(log_probs=[None, -0.7], top_ids=[0, 1], top_log_probs=[None, None], rest_log_prob=0),
    dict(log_probs=[None, None]),
    dict(top_ids=[0, 1], top_log_probs=[None, 0], rest_log_prob=0),
])
def test_full_sparse_file_never_excuses_invalid_mass(tmp_path, fields):
    path = _sparse_file(tmp_path, dict(top_ids=[0, 1], top_log_probs=[None, None], rest_log_prob=0), fields)
    assert not fidetype.validate(path).passes("core")
    with pytest.raises(fidetype.StreamRejected, match="NTS-NORM"):
        fidetype.read_stream(path)


def test_make_stream_normalize_logits():
    s = fidetype.make_stream(np.random.default_rng(0).normal(size=(5, len(fidetype.VOCAB))), normalize=True)
    np.testing.assert_allclose(np.exp(s.log_probs).sum(axis=1), 1.0, atol=1e-5)


def test_writer_preserves_dense_normalization_at_precision_limits(tmp_path):
    path = tmp_path / "frames.jsonl"
    near = -np.log(2) + 0.0009999
    with fidetype.open_stream(path, "w", source="generated", vocab=["_", "a"]) as writer:
        with pytest.raises(ValueError, match="does not sum"):
            writer.frame(0, [0.0010001, -np.inf])
        writer.frame(0, [near, near])
        writer.frame(1, [0.001, -np.inf])
        writer.frame(2, [-0.001, -np.inf])
        writer.frame(3, probs=[0.5, 0.5])

    frames = [e["log_probs"] for e in fidetype.open_stream(path) if e["type"] == "frame"]
    assert frames[0] == [near, near]
    assert frames[1][1] is frames[2][1] is None
    assert frames[3] == [round(-np.log(2), 6)] * 2
    assert fidetype.validate(path, level="core").passes("core")
    stream = fidetype.read_stream(path)
    stream.validate()
    np.testing.assert_allclose(stream.log_probs[1:3, 0], [0.001, -0.001], atol=5e-7, rtol=0)


def test_writer_checks_serialized_frame_times(tmp_path):
    path = tmp_path / "frames.jsonl"
    with fidetype.open_stream(path, "w", source="generated", vocab=["_", "a"]) as w:
        w.frame(1.0000000001, probs=[1, 0])
        with pytest.raises(ValueError, match="increase strictly"):
            w.frame(1.0000000004, probs=[1, 0])
        assert w.n_frames == 1
        w.frame(1.0000000006, probs=[0, 1])
    assert path.read_text().splitlines()[1:3] == [
        '{"type": "frame", "t": 1.0, "log_probs": [0.0, null]}',
        '{"type": "frame", "t": 1.000000001, "log_probs": [null, 0.0]}',
    ]
    assert fidetype.validate(path).passes("core")


class _CallbackSink(io.StringIO):
    on_write = None
    on_flush = None

    def write(self, line):
        callback, self.on_write = self.on_write, None
        if callback:
            callback()
        return super().write(line)

    def flush(self):
        callback, self.on_flush = self.on_flush, None
        if callback:
            callback()
        super().flush()


@pytest.mark.parametrize("kwargs", [
    {"spec_version": "1.1"}, {"blank_id": True}, {"latency": -1},
    {"frame_period": 0}, {"extra_header": {"clock_domain": "unknown-clock"}},
])
def test_invalid_header_preserves_destination(tmp_path, kwargs):
    path = tmp_path / "generated.jsonl"
    path.write_bytes(b"existing")
    with pytest.raises(ValueError):
        fidetype.StreamWriter(path, source="generated", vocab=["_", "a"], **kwargs)
    assert path.read_bytes() == b"existing"


@pytest.mark.parametrize("suffix", [".npz", ".jsonl"])
def test_sdk_version_round_trip(tmp_path, suffix):
    path = tmp_path / ("generated" + suffix)
    stream = fidetype.make_stream([[0.]], vocab=["_"], spec_version="1.0")
    fidetype.write_stream(stream, path)
    assert fidetype.read_stream(path).version == "1.0"


@pytest.mark.parametrize("kwargs", [{"blank_id": True}, {"source": ""}, {"latency": -1}])
def test_sdk_batch_header_checks_before_coercion(kwargs):
    with pytest.raises(ValueError):
        fidetype.make_stream([[0., -np.inf]], vocab=["_", "a"], **kwargs)


def test_sdk_newer_minor_reader_preserves_unknown_values(tmp_path):
    path = tmp_path / "future.jsonl"
    header = dict(type="header", spec_version="1.3", vocab=["_"], vocab_type="future",
                  blank_id=0, meta={"custom.counter": 7})
    events = [header, dict(type="future.event"), dict(type="frame", t=1, log_probs=[0]), dict(type="end")]
    path.write_text("\n".join(map(json.dumps, events)), encoding="utf8")
    assert list(fidetype.open_stream(path)) == events
    assert fidetype.read_stream(path).vocab_type == "future"


def test_writer_version_and_decision(tmp_path):
    sink = io.StringIO()
    with fidetype.open_stream(sink, "w", source="generated", vocab=["_"], spec_version="1.0") as w:
        decision = dict(type="trust_decision", action="ABSTAIN", p_top1=None,
                        is_final=True, score_semantics="none")
        for bad in (decision, dict(decision, spec_version="1.0")):
            with pytest.raises(ValueError, match="TD-4"):
                w.event(bad)
    header, end = map(json.loads, sink.getvalue().splitlines())
    assert header["spec_version"] == "1.0"
    assert end == {"type": "end"}
    path = tmp_path / "generated.jsonl"
    for rows in ([header, decision, end], [header, header, decision]):
        path.write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
        with pytest.raises(ValueError, match="TD-4"):
            list(fidetype.open_stream(path))
    path.write_text("\n".join(map(json.dumps, [header, end, decision])), encoding="utf8")
    assert list(fidetype.open_stream(path)) == [header, end]
    path.write_text(json.dumps(decision), encoding="utf8")
    assert list(fidetype.open_stream(path)) == [decision]


def test_writer_raw_clock_segments_and_reset():
    from fidetype.conformance.profiles.fep0001 import segment_errors

    sink = io.StringIO()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_", "a"]) as w:
        header = json.loads(sink.getvalue())
        assert header["spec_version"] == "0.1"
        w.event(dict(type="frame", t=2, top_ids=[0, 1], top_log_probs=[None, None], rest_log_prob=0))
        assert w.n_frames == 1
        with pytest.raises(ValueError, match="strictly"):
            w.frame(2, [0, -np.inf])
        with pytest.raises(ValueError, match="SEG-4"):
            w.segment_end(1)
        w.segment_end(2)
        w.event(dict(type="segment_end", t=1))  # Empty segment has no last frame.
        w.frame(3, [0, -np.inf])
        with pytest.raises(ValueError, match="strictly"):
            w.event(dict(type="frame", t=3, log_probs=[0, None]))
        assert w.n_frames == 2
        w.hypothesis(["a"], id="same", is_final=True)
        w.event(dict(header, vocab=["_"], spec_version="1.0"))
        assert (w.n_frames, w.V, w.spec_version) == (0, 1, "1.0")
        w.frame(0, [0])
        w.hypothesis(["b"], id="same", is_final=True)
    events = [dict(json.loads(line), _line=i) for i, line in enumerate(sink.getvalue().splitlines(), 1)]
    assert not segment_errors(events)


@pytest.mark.parametrize("event", [
    dict(type="header", spec_version="1.0"),
    dict(type="frame", t=2, log_probs=[0, 0]),
    dict(type="frame", t=True, log_probs=[0, None]),
    dict(type="frame", t=2, log_probs=[0, None], t_decoded=2, t_emitted=1),
    dict(type="frame", t=2, top_ids=[0, 0], top_log_probs=[0, None]),
    dict(type="segment_end", reason=1),
    dict(type="signal_quality", t=1, value=0, unit="invalid"),
    dict(type="pointer", t=1, mode="absolute", dims=1, values=[0], absent=1),
    dict(type="decision", score=True),
    dict(type="hypothesis", id="h1", is_final=True, nbest=[]),
])
def test_invalid_raw_event_never_delivered(event):
    sink = io.StringIO()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_", "a"]) as w:
        before = sink.getvalue()
        with pytest.raises(ValueError):
            w.event(event)
        assert sink.getvalue() == before and w.n_frames == 0
        assert w.hypothesis(["a"], is_final=True) == "h1"


def test_raw_frame_delivery_and_boundary_guards():
    sink = _CallbackSink()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_"]) as w:
        header = json.loads(sink.getvalue())
        frame = dict(type="frame", t=1, log_probs=[0])

        def refuse():
            for event in (header, frame, {"type": "segment_end"}):
                with pytest.raises(ValueError, match="reentrant"):
                    w.event(event)
            raise OSError("rejected")

        sink.on_write = refuse
        with pytest.raises(OSError):
            w.event(frame)
        assert w.n_frames == 0
        def fail_flush():
            raise OSError("flush")

        sink.on_flush = fail_flush
        with pytest.raises(OSError):
            w.event(frame)
        assert w.n_frames == 1
        with pytest.raises(ValueError, match="strictly"):
            w.frame(1, [0])


def test_profile_headers_and_event_order():
    sink = _CallbackSink()
    declaration = dict(vocab_id="intent.test", vocab_version="1", intents=[
        dict(id="intent.rest", risk="safe", role="null"), dict(id="intent.next", risk="safe")])
    intent = dict(type="intent", id="i", t=1, is_final=True, score_semantics="calibrated_prob",
                  candidates=[dict(intent="intent.next", score=0.9)])
    control = dict(type="control", t=1, tick=0, values=[1, 2], std=[1, 1])
    with fidetype.StreamWriter(sink, source="generated", vocab=["_"], spec_version="1.0") as w:
        header = json.loads(sink.getvalue())
        for ev in (intent, control, dict(header, intent_declaration={}),
                   dict(header, control_declaration={}), dict(type="control_enable", t=1, enabled=1)):
            with pytest.raises(ValueError):
                w.event(ev)
        w.event(dict(header, intent_declaration=declaration))
        with pytest.raises(ValueError):
            w.event(dict(intent, candidates=[dict(intent="unknown", score=0.9)]))
        w.event(intent)
        with pytest.raises(ValueError, match="already used"):
            w.event(intent)
        w.event(dict(header, intent_declaration=declaration))
        w.event(intent)
        ctl = dict(dims=2, quantity="velocity", units="mm/s", frame="workspace", rate_hz=50,
                   uncertainty="std", axes=["x", "y"], max_speed=400, latency_s=0.1, window_s=0.2)
        w.event(dict(header, control_declaration=ctl))

        def refuse():
            with pytest.raises(ValueError, match="reentrant"):
                w.event(dict(control, t=2, tick=1))
            raise OSError("rejected")

        sink.on_write = refuse
        with pytest.raises(OSError):
            w.event(control)
        w.event(control)
        for ev in (dict(control, t=2), dict(control, tick=1)):
            with pytest.raises(ValueError, match="increase"):
                w.event(ev)
        w.event(dict(control, t=2, tick=1))
        w.event(dict(header, control_declaration=ctl))
        w.event(control)


def test_hypothesis_score_range():
    sink = io.StringIO()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_"]) as w:
        with pytest.raises(ValueError):
            w.hypothesis(["a"], is_final=True, score_semantics="power")
        w.hypothesis([("a", 2)], is_final=True, score_semantics="power", score_range=(0, 3))
    assert json.loads(sink.getvalue().splitlines()[1])["score_range"] == [0, 3]


def test_writer_rejects_reentrant_frames_and_recovers():
    sink = _CallbackSink()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_", "a"]) as w:
        def nested():
            for t in (1.0000000004, 2):
                with pytest.raises(ValueError, match="reentrant"):
                    w.frame(t, probs=[1, 0])

        sink.on_write = nested
        w.frame(1.0000000001, probs=[1, 0])
        # Propagate a nested failure before the sink accepts the outer line.
        sink.on_write = lambda: w.frame(3, probs=[1, 0])
        with pytest.raises(ValueError, match="reentrant"):
            w.frame(1.5, probs=[0, 1])
        assert w.n_frames == 1
        with pytest.raises(ValueError, match="increase strictly"):
            w.frame(1, probs=[1, 0])
        w.frame(1.5, probs=[0, 1])
        assert w.n_frames == 2
    assert [json.loads(line)["t"] for line in sink.getvalue().splitlines()[1:-1]] == [1, 1.5]


@pytest.mark.parametrize("raw", [False, True])
def test_writer_rejects_end_while_sink_write_is_pending(raw):
    sink = _CallbackSink()
    w = fidetype.StreamWriter(sink, source="generated")
    end = (lambda: w.event({"type": "end"})) if raw else w.end
    sink.on_write = end
    with pytest.raises(ValueError, match="reentrant"):
        w.hypothesis(["a"], is_final=True)

    def nested():
        w.segment_end()
        # Returning from the inner write must leave the outer guard active.
        with pytest.raises(ValueError, match="reentrant"):
            end()

    sink.on_write = nested
    assert w.hypothesis(["a"], is_final=True) == "h1"
    end()
    assert [json.loads(line)["type"] for line in sink.getvalue().splitlines()] == [
        "header", "segment_end", "hypothesis", "end"
    ]


def test_writer_counts_accepted_frame_before_flush():
    sink = _CallbackSink()
    with fidetype.StreamWriter(sink, source="generated", vocab=["_", "a"]) as w:
        def fail_flush():
            assert w.n_frames == 1
            raise OSError("flush failed")

        sink.on_flush = fail_flush
        with pytest.raises(OSError, match="flush failed"):
            w.frame(1, probs=[1, 0])
        with pytest.raises(ValueError, match="increase strictly"):
            w.frame(1, probs=[1, 0])
        w.frame(2, probs=[0, 1])
        assert w.n_frames == 2
    assert [json.loads(line)["t"] for line in sink.getvalue().splitlines()[1:-1]] == [1, 2]


def test_writer_skips_reserved_hypothesis_ids():
    sink = io.StringIO()
    with fidetype.StreamWriter(sink, source="generated") as w:
        assert w.hypothesis(["a"], is_final=True, id="h2") == "h2"
        assert w.hypothesis(["b"], is_final=True) == "h3"
        with pytest.raises(ValueError, match="already used"):
            w.hypothesis(["c"], is_final=True, id="h2")
        assert w.hypothesis(["d"], is_final=True) == "h4"
    assert [json.loads(line)["id"] for line in sink.getvalue().splitlines()[1:-1]] == ["h2", "h3", "h4"]


def test_writer_shares_ids_and_end_with_raw_events():
    sink = io.StringIO()
    with fidetype.StreamWriter(sink, source="generated") as w:
        w.event(hypothesis_event(["a"], is_final=True, id="h3"))
        w.event(hypothesis_event(["b"], is_final=True, id="h4"))
        assert w.hypothesis(["c"], is_final=True) == "h5"
        with pytest.raises(ValueError, match="already used"):
            w.event(hypothesis_event(["d"], is_final=True, id="h5"))
        w.event({"type": "end"})
        with pytest.raises(ValueError, match="ended"):
            w.segment_end()
    assert len(sink.getvalue().splitlines()) == 5


@pytest.mark.parametrize("failure", ["on_write", "on_flush"])
def test_writer_hypothesis_reservation_during_sink_failure(failure):
    sink = _CallbackSink()
    w = fidetype.StreamWriter(sink, source="generated")
    record = hypothesis_event(["a"], is_final=True, id="h1")

    def fail():
        with pytest.raises(ValueError, match="already used"):
            w.write_hypothesis(record)
        with pytest.raises(ValueError, match="already used"):
            w.event(record)
        raise OSError("sink failure")

    setattr(sink, failure, fail)
    with pytest.raises(OSError, match="sink failure"):
        w.hypothesis(["a"], is_final=True)
    if failure == "on_write":
        assert w.write_hypothesis(record) == "h1"
    with pytest.raises(ValueError, match="already used"):
        w.write_hypothesis(record)
    assert w.hypothesis(["b"], is_final=True) == "h2"
    w.end()
    assert [json.loads(line)["id"] for line in sink.getvalue().splitlines()[1:-1]] == ["h1", "h2"]


@pytest.mark.parametrize("failure", ["on_write", "on_flush"])
def test_writer_end_blocks_callbacks_and_retries_only_before_delivery(failure):
    sink = _CallbackSink()
    w = fidetype.StreamWriter(sink, source="generated")

    def fail():
        w.end()
        with pytest.raises(ValueError, match="ended"):
            w.segment_end()
        with pytest.raises(ValueError, match="ended"):
            w.hypothesis(["late"], is_final=True)
        raise OSError("sink failure")

    setattr(sink, failure, fail)
    with pytest.raises(OSError, match="sink failure"):
        w.end()
    if failure == "on_write":
        assert w.hypothesis(["retry"], is_final=True) == "h1"
    else:
        with pytest.raises(ValueError, match="ended"):
            w.segment_end()
    w.end()
    w.close()
    types = [json.loads(line)["type"] for line in sink.getvalue().splitlines()]
    assert types == (["header", "hypothesis", "end"] if failure == "on_write" else ["header", "end"])


def test_writer_checks_signal_quality_units(tmp_path):
    path = tmp_path / "quality.jsonl"
    with fidetype.open_stream(path, "w", source="generated", vocab=["_", "a"]) as w:
        w.frame(0, probs=[1, 0])
        for unit in ("db", "", None, ["index"]):
            with pytest.raises(ValueError, match="unit"):
                w.signal_quality(0, 0.5, unit)
        w.signal_quality(0, 0.5)
        w.signal_quality(1, -3, "snr_db")
        w.signal_quality(2, 500, "impedance_ohm")
        w.signal_quality(3, 2, "other")
    assert len(path.read_text().splitlines()) == 7
    assert fidetype.validate(path).passes("core")


def test_stream_writer_live_and_checks(tmp_path):
    st = _sim()
    meta = fidetype.stream_meta(modality="eeg", decoder_name="t", decoder_version="1")
    p = tmp_path / "live.jsonl"
    with fidetype.open_stream(p, "w", source="t", meta=meta, frame_period=0.04) as w:
        for t, row in zip(st.frame_times, st.log_probs):
            w.frame(t, row)
        with pytest.raises(ValueError):
            w.frame(0.0, st.log_probs[0])                # time goes back
        with pytest.raises(ValueError):
            w.frame(99.0, np.zeros(len(fidetype.VOCAB)))  # does not sum to 1
        w.frame(99.0, logits=np.zeros(len(fidetype.VOCAB)))
        w.segment_end(99.0)
    events = list(fidetype.open_stream(p))
    assert events[0]["type"] == "header" and events[-1]["type"] == "end"
    assert fidetype.validate(p).passes("core")


_HEADER = {"type": "header", "spec_version": "1.0", "vocab": ["_", "a"], "vocab_type": "char",
           "blank_id": 0, "source": "generated", "meta": {}}
_FRAME = {"type": "frame", "t": 0, "log_probs": [0, None]}
_END = {"type": "end"}


def _jsonl(*events):
    return b"".join(json.dumps(event).encode() + b"\r\n" for event in events)


@pytest.mark.parametrize("suffix", [_jsonl(dict(_FRAME, t=1)), b"{", b"\xff", b'{"type":"frame","t":NaN}'])
def test_gen7_ignore_suffix_before_parsing(tmp_path, suffix):
    from fidetype.conformance.io import read_jsonl

    path = tmp_path / "generated.jsonl"
    path.write_bytes(_jsonl(_HEADER, _FRAME, _END) + b" \t\n" + suffix + b"\n" + _jsonl(_END))
    assert list(fidetype.open_stream(path)) == [_HEADER, _FRAME, _END]
    assert fidetype.read_stream(path).frame_times.tolist() == [0]
    raw = read_jsonl(path)
    assert raw.has_end and raw.lines_after_end == 2
    report = fidetype.validate(path)
    assert report.passes("core")
    assert any(r.check_id == "NTS-JSONL-END" and r.outcome == "warn" for r in report.results)


@pytest.mark.parametrize("suffix, count", [(b"", 0), (b"\xff\n", 1)])
def test_gen7_unicode_blank_suffix_advisory(tmp_path, suffix, count):
    from fidetype.conformance.io import load_stream, read_jsonl

    path = tmp_path / "generated.jsonl"
    blanks = "\u00a0\n\t\u2003\u3000\r\n".encode("utf-8")
    path.write_bytes(_jsonl(_HEADER) + blanks + _jsonl(_FRAME, _END) + blanks + suffix)
    assert list(fidetype.open_stream(path)) == [_HEADER, _FRAME, _END]
    assert read_jsonl(path).lines_after_end == count
    assert ("NTS-JSONL-END" in load_stream(path).warnings) == bool(count)


def test_gen7_header_transition_distinct_clocks_and_vocabularies(tmp_path):
    first = [_HEADER, _FRAME]
    second = [dict(_HEADER, vocab=["_", "a", "b"]), dict(_FRAME, log_probs=[None, None, 0]), _END]
    path = tmp_path / "generated.jsonl"
    for events in (first, second):
        path.write_bytes(_jsonl(*events))
        assert fidetype.validate(path).passes("core")
        assert fidetype.read_stream(path).log_probs.shape == (1, len(events[0]["vocab"]))

    path.write_bytes(_jsonl(*first, *second))
    assert list(fidetype.open_stream(path)) == first + second
    # The single-stream loader cannot return both vocabularies and clock origins.
    with pytest.raises(fidetype.StreamRejected):
        fidetype.read_stream(path)


def test_gen7_optional_end_and_nested_type(tmp_path):
    path = tmp_path / "generated.ndjson"
    header = dict(_HEADER, meta={"custom.note": {"type": "end"}})
    path.write_bytes(_jsonl(header, _FRAME).rstrip())
    assert list(fidetype.open_stream(path)) == [header, _FRAME]
    assert fidetype.read_stream(path).frame_times.tolist() == [0]


@pytest.mark.parametrize("bad", [b"{", b"\xff", b'{"type":"frame","t":NaN}'])
def test_gen7_malformed_before_end_still_rejected(tmp_path, bad):
    path = tmp_path / "generated.jsonl"
    path.write_bytes(_jsonl(_HEADER, _FRAME) + bad + b"\n" + _jsonl(_END))
    with pytest.raises((fidetype.StreamEventError, UnicodeDecodeError)):
        list(fidetype.open_stream(path))
    with pytest.raises(fidetype.StreamRejected):
        fidetype.read_stream(path)


def test_gen7_file_replay_and_explicit_stream_restart(tmp_path):
    def layer():
        return fidetype.StreamingTrustLayer(demo.load_config(), streaming=fidetype.StreamingConfig(max_attempts=1))

    hyp = {"type": "hypothesis", "id": "h", "is_final": True, "score_semantics": "none",
           "nbest": [{"text": "a", "score": -1.0}]}
    second = [dict(_HEADER, source="second"), hyp, _END]
    events = [_HEADER, _END, *second]
    path = tmp_path / "generated.jsonl"
    path.write_bytes(_jsonl(*events))
    assert list(fidetype.open_stream(path)) == [_HEADER, _END]
    assert fidetype.replay(path, layer()) == []

    # A header before end still starts a new stream on the event route.
    path.write_bytes(_jsonl(_HEADER, *second))
    assert list(fidetype.open_stream(path)) == [_HEADER, *second]
    assert sum(d.final for d in fidetype.replay(path, layer())) == 1

    # Direct callers can deliberately reuse the layer for another stream.
    direct = layer()
    assert sum(d.final for event in events for d in direct.push(event)) == 1
    assert sum(d.final for d in fidetype.replay(events, layer())) == 1


@pytest.mark.parametrize("field,value", [
    ("revision_of", 3), ("revision_of", False),
    ("spans", None), ("spans", {}), ("spans", ()), ("spans", [1]),
    ("spans", [{}, {"char_start": -1}]), ("spans", [{"char_end": 1.0}]),
    ("spans", [{"char_start": 2**53}]), ("spans", [{"char_end": 2**53}]),
    ("spans", [{"char_start": True}]), ("spans", [{"t_start": "0"}]),
    ("spans", [{"t_end": None}]), ("spans", [{"score": False}]),
    ("spans", [{"score": float("nan")}]), ("spans", [{"t_end": float("inf")}]),
])
def test_writer_rejects_invalid_hypothesis_before_write(field, value):
    buf = io.StringIO()
    writer = fidetype.StreamWriter(buf, vocab=[], blank_id=None, source="generated")
    header = buf.getvalue()
    args = dict(id="h1", is_final=True, score_semantics="none",
                nbest=[{"text": "a", "score": 0.0}, {"text": "b", "score": -1.0}])
    if field == "revision_of":
        args[field] = value
    else:
        args["nbest"][1][field] = value
    record = {"type": "hypothesis", **args}
    with pytest.raises(ValueError, match=field):
        hypothesis_event(**args)
    with pytest.raises(ValueError, match=field):
        writer.hypothesis(**args)
    for write in (writer.write_hypothesis, writer.event):
        with pytest.raises(ValueError, match=field):
            write(record)
    assert buf.getvalue() == header
    assert writer.hypothesis(["corrected"], is_final=True) == "h1"


@pytest.mark.parametrize("offset", [0, 2**53 - 1])
def test_writer_preserves_span_offset_boundaries(offset):
    spans = [{"char_start": offset, "char_end": offset}]
    args = dict(id="h1", is_final=True, score_semantics="none",
                nbest=[{"text": "a", "score": 0.0, "spans": spans}])
    expected = json.dumps({"type": "hypothesis", **args})
    record = hypothesis_event(**args)
    assert json.dumps(record) == expected
    for method in ("hypothesis", "write_hypothesis", "event"):
        buf = io.StringIO()
        writer = fidetype.StreamWriter(buf, vocab=[], blank_id=None, source="generated")
        if method == "hypothesis":
            writer.hypothesis(**args)
        else:
            getattr(writer, method)(record)
        assert buf.getvalue().splitlines()[1:] == [expected]


def test_writer_preserves_hypothesis_bytes_with_spans():
    buf = io.StringIO()
    writer = fidetype.StreamWriter(buf, vocab=[], blank_id=None, source="generated")
    spans = [{}, {"char_start": 0, "char_end": 1, "t_start": 0, "t_end": 0.5,
                  "score": -1, "extension": "kept"}]
    expected = {"type": "hypothesis", "id": "h2", "is_final": True, "score_semantics": "none",
                "nbest": [{"text": "a", "score": 0.0, "spans": spans}], "revision_of": "h1"}
    line = json.dumps(expected)
    record = hypothesis_event(expected["nbest"], id="h2", is_final=True, revision_of="h1")
    assert json.dumps(record) == line
    writer.write_hypothesis(record)
    writer.event(dict(expected, id="h3", revision_of=None))
    assert buf.getvalue().splitlines()[1:] == [line, json.dumps(dict(expected, id="h3", revision_of=None))]


def test_hypothesis_route_with_writer():
    buf = io.StringIO()
    w = fidetype.StreamWriter(buf, source="t", meta={})
    w.hypothesis([("the boy found a red box", 0.9), "the boy found a red fox"], is_final=True,
                 score_semantics="uncalibrated_prob")
    w.end()
    layer = fidetype.StreamingTrustLayer(demo.load_config(), streaming=fidetype.StreamingConfig(max_attempts=1))
    finals = [d for line in buf.getvalue().splitlines() for d in layer.push(json.loads(line)) if d.final]
    assert len(finals) == 1 and finals[0].action in tuple(fidetype.Action)


# The same hypothesis-only stream in the Python, TypeScript and Rust writer tests (Python bytes; same events and key order, HDR-12).
EMPTY_VOCAB_LINES = [
    '{"type": "header", "spec_version": "0.1", "vocab": [], "vocab_type": "char", "blank_id": null, "source": "t", "clock_domain": "trial", "meta": {}}',
    '{"type": "hypothesis", "id": "u1", "is_final": true, "score_semantics": "none", "nbest": [{"text": "hello", "score": -1.5}], "t_start": 0.5, "t_end": 1.25}',
    '{"type": "segment_end", "t": 1.25, "unit": "utterance"}',
    '{"type": "end"}',
]


def test_writer_empty_vocab_hypothesis_only(tmp_path):
    buf = io.StringIO()
    w = fidetype.StreamWriter(buf, vocab=[], blank_id=None, source="t", extra_header={"clock_domain": "trial"})
    w.hypothesis([("hello", -1.5)], is_final=True, id="u1", t_start=0.5, t_end=1.25)
    w.segment_end(1.25, unit="utterance")
    for bad in (lambda: w.frame(0.0, []), lambda: w.frame(0.0, probs=[]), lambda: w.frame(0.0, logits=[]),
                lambda: w.event({"type": "frame", "t": 0.0, "log_probs": []}),
                lambda: w.event({"type": "frame", "t": 0.0, "top_ids": [], "top_log_probs": [], "rest_log_prob": 0.0})):
        with pytest.raises(ValueError, match="HDR-12"):
            bad()
    with pytest.raises(ValueError, match="unit"):
        w.segment_end(unit="sentence")
    w.end()
    assert buf.getvalue().splitlines() == EMPTY_VOCAB_LINES
    p = tmp_path / "h.jsonl"
    p.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    assert fidetype.validate(p).passes("core")


def test_writer_empty_vocab_refusals():
    with pytest.raises(ValueError, match="blank_id must be null"):
        fidetype.StreamWriter(io.StringIO(), vocab=[], source="t")  # default blank_id 0
    with pytest.raises(ValueError, match="unique"):
        fidetype.StreamWriter(io.StringIO(), vocab=["a", "a"], blank_id=None, source="t")
    with pytest.raises(ValueError, match="extra_header must not set 'vocab'"):
        fidetype.StreamWriter(io.StringIO(), vocab=[], blank_id=None, source="t", extra_header={"vocab": ["a"]})


def test_frozen_config_roundtrip(tmp_path):
    cfg = demo.load_config()
    cfg.save(tmp_path / "c.json")
    assert fidetype.FrozenTrustConfig.load(tmp_path / "c.json").config_id == cfg.config_id


def test_cli_dispatch(capsys, tmp_path):
    assert cli.main([]) == 0
    assert "validate" in capsys.readouterr().out
    assert cli.main(["version"]) == 0
    assert fidetype.__version__ in capsys.readouterr().out
    assert cli.main(["nope"]) == 2
    assert cli.main(["trust", "--help"]) == 0
    capsys.readouterr()
    from fidetype.demo.__main__ import _write_streams

    files = _write_streams(tmp_path)
    cfg, nosig = files[-1], tmp_path / "demo-04-no-signal.jsonl"
    assert cli.main(["validate", str(nosig)]) == 0
    capsys.readouterr()
    assert cli.main(["trust", "--config", str(cfg), "--decoder", "demo", "--max-attempts", "1", str(nosig)]) == 0
    decisions = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.strip()]
    assert decisions[-1]["is_final"] and decisions[-1]["action"] == "ABSTAIN"


def test_demo_guard_catches_no_signal():
    utts = list(demo.iter_session(partial_every_frames=None))
    assert len(utts) == len(demo.SESSION)
    for u in utts:
        if u["condition"] == "no-signal":
            assert u["final"]["action"] == "ABSTAIN"
            assert u["baseline"]["outcome"] == "commit-wrong"
    tot = demo.run_totals(5)
    for cond in ("no-signal", "shuffled"):
        assert tot[cond]["trust_wrong_commit_rate"] == 0.0
        assert tot[cond]["always_commit_wrong_commit_rate"] == 1.0


def test_demo_terminal_and_page(tmp_path, capsys):
    from fidetype.demo.__main__ import main

    html, log = tmp_path / "d.html", tmp_path / "d.json"
    assert main(["--fast", "--totals", "3", "--no-color", "--html", str(html), "--json", str(log)]) == 0
    out = capsys.readouterr().out
    assert "FINAL ABSTAIN" in out
    page = html.read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>") or page.lower().startswith("<!doctype html>")
    assert "http://" not in page and "https://" not in page.split("<script>")[-1]
    assert json.loads(log.read_text(encoding="utf-8"))["schema"] == demo.LOG_SCHEMA


@pytest.mark.parametrize("script", ["emit_ctc_stream.py", "hypothesis_stream.py", "streaming_trust.py"])
def test_examples_run(script, tmp_path):
    args = [sys.executable, str(ROOT / "examples" / script)]
    if script == "emit_ctc_stream.py":
        args.append(str(tmp_path))
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
