"""Generated frames only. The two inlets never load liblsl or open sockets."""

import json
from copy import deepcopy

import numpy as np
import pytest

from fidetype.adapters import lsl
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.types import Candidate, NBest

from parity import Fault, Reception, compare


CONFIG = FrozenTrustConfig(frame_temperature=1.3).with_policy(commit_p=0.7)
KEYS = [("a", 7), ("b", 7), ("a", 21)]


def trial(key, p):
    meta = {"session.id": key[0], "fidetype.trial_index": key[1]}
    rows = np.log([[0.1, p, 0.9 - p], [0.2, 0.4, 0.4], [0.1, p, 0.9 - p]])
    s = NeuralTextStream(rows, [0.04, 0.08, 0.12], ["_", "x", "y"], meta=meta, frame_period=0.04)
    header = dict(type="header", meta=dict(meta), spec_version=s.version, vocab=s.vocab.copy(),
                  vocab_type=s.vocab_type, blank_id=s.blank_id, source=s.source, frame_period=s.frame_period)
    frames = [dict(type="frame", t=float(t), log_probs=row.tolist()) for t, row in zip(s.frame_times, s.log_probs)]
    return s, [header, *frames, {"type": "end"}]


def toy(stream):
    scores = stream.log_probs[:, 1:].sum(axis=0)
    return NBest([Candidate(k, float(v), float(v), 0.0, (0.9,)) for k, v in zip("xy", scores)])


def scripted(events, fault=""):
    h = deepcopy(events[0])
    h.pop("type")
    if fault == "swap":
        h["meta"]["session.id"] = "other"
    native = {"nts_header": json.dumps(h)}
    info = lsl.LSLStreamInfo("toy", "NTS", 3, 25, "double64", "s", "u", "host",
                             channel_labels=h["vocab"], fidetype={**native, "events_source_id": "s.events"})
    marks = lsl.LSLStreamInfo("toy.events", "Markers", 1, 0, "string", "s.events", "v", "host",
                              fidetype={**native, "frames_source_id": "s"})
    if fault == "crossed":
        marks.source_id = "other.events"
    rows = [e["log_probs"][:] for e in events[1:-1]]
    stamps = [10 + e["t"] for e in events[1:-1]]
    if fault == "value":
        rows[0][1] += 1e-10
    if fault == "time":
        stamps[1] += 0.001
    if fault == "precision":
        info.channel_format = "float32"
    frames = [(rows[:1], stamps[:1]), (rows[1:], stamps[1:])]
    # NTSOutlet stamps the end at the last frame. Also exercise a later end held until drain.
    end = ([[json.dumps(events[-1])]], [10.13 if fault == "held" else stamps[-1]])
    markers = [end]
    if fault == "missing":
        markers = []
    if fault == "early":
        markers = [(end[0], [10.06])]
    if fault == "duplicate":
        markers.append((end[0], [10.14]))
    if fault == "lost":
        frames.append("lost")
    if fault == "dropped":
        # A duplicate from an earlier time is discarded even though every expected row arrived.
        frames.append(([rows[0]], [stamps[0]]))
    if fault == "bad":
        markers.insert(0, ([["{"]], [10.01]))
    if fault in ("trailing", "short_budget"):
        frames.extend([([], []), ([rows[-1]], [10.16])])
    if fault == "segment":
        markers.insert(0, ([['{"type":"segment_end"}']], [10.06]))
    src = lsl.LSLEventSource(lsl.ScriptedInlet(info, frames), lsl.ScriptedInlet(marks, markers),
                             clock=lambda: 11.0, mapping=lsl.LSLMapping(merge_window_s=0.05))
    polls = 2 if fault == "short_budget" else max(len(frames), len(markers)) + 1
    return Reception(src, polls, lambda: all(not r.inlet.script for r in src.readers))


def sample():
    return zip(*(trial(k, p) for k, p in zip(KEYS, (0.83, 0.09, 0.45))))


@pytest.mark.parametrize("timing", ["", "held"])
def test_fresh_three_way_decode_and_keyed_alignment(timing):
    streams, files = sample()
    seen = []

    def factory():
        def decode(stream):
            seen.append((stream.meta["session.id"], stream.meta["fidetype.trial_index"]))
            return toy(stream)
        return decode

    report = compare(KEYS, reversed(streams), files[1:] + files[:1], CONFIG, factory,
                     lambda events: scripted(events, timing))
    assert report == {"pass": True, "trials": 3, "faults": {},
                      "counts": {"completed": 3, "lsl_batch": 3, "local_batch": 3, "lsl_local": 3}}
    assert seen == [k for k in KEYS for _ in range(3)]


@pytest.mark.parametrize("fault,reason", [
    ("swap", "identity"), ("value", "frame_value"), ("time", "frame_time"),
    ("precision", "binding"), ("missing", "missing_end"), ("early", "early_end"),
    ("duplicate", "after_end"), ("lost", "lost"), ("bad", "bad_markers"),
    ("trailing", "after_end"), ("segment", "unexpected_event"),
    ("crossed", "binding"), ("short_budget", "incomplete_transport"),
    ("dropped", "dropped_out_of_order"),
])
def test_transport_faults(fault, reason):
    streams, files = sample()
    sources = []

    def broken(events):
        rx = scripted(events, fault)
        sources.append(rx.source)
        return rx

    report = compare(KEYS, streams, files, CONFIG, lambda: toy, broken)
    assert not report["pass"] and report["faults"] == {reason: 3}
    assert len(sources) == 3 and all(r.inlet.closed for src in sources for r in src.readers)


def test_manifest_and_local_end():
    streams, files = sample()
    for keys, batch, events, code in [
        ([], [], [], "manifest"), (KEYS * 2, streams, files, "manifest"),
        (KEYS, streams * 2, files, "duplicate_batch"), (KEYS, streams, files * 2, "duplicate_file"),
        (KEYS, streams, files[:-1], "coverage"), (KEYS, streams[:-1], files, "coverage"),
    ]:
        assert compare(keys, batch, events, CONFIG, lambda: toy, scripted) == {"pass": False, "faults": {code: 1}}
    files[0].pop()
    report = compare(KEYS, streams, files, CONFIG, lambda: toy, scripted)
    assert report["faults"] == {"missing_end": 1} and report["counts"]["completed"] == 2


@pytest.mark.parametrize("different,matching", [(0, "lsl_local"), (1, "lsl_batch"), (2, "local_batch")])
def test_changed_decoder(different, matching):
    stream, events = trial(KEYS[0], 0.83)
    decoders = [toy] * 3
    decoders[different] = lambda s: NBest([Candidate("x", 1.0), Candidate("y", 0.0)])
    report = compare(KEYS[:1], [stream], [events], CONFIG, iter(decoders).__next__, scripted)
    assert not report["pass"] and report["counts"] == {matching: 1, "completed": 1}
    assert len(report["faults"]) == 2


def test_exception_text_stays_private():
    def fail(stream):
        raise ValueError("private sentinel")
    report = compare(KEYS, *sample(), CONFIG, lambda: fail, scripted)
    assert report["faults"] == {"batch": 3}
    assert "sentinel" not in json.dumps(report)


@pytest.mark.parametrize("args", [(), ("private sentinel",), (["private sentinel"],),
                                  ("lost", "private sentinel")])
def test_callback_fault_arguments_are_private(args):
    def manifest():
        yield KEYS[0]
        raise Fault(*args)

    def transport(events):
        raise Fault(*args)

    invalid = compare(manifest(), *sample(), CONFIG, lambda: toy, scripted)
    failed = compare(KEYS, *sample(), CONFIG, lambda: toy, transport)
    assert invalid == {"pass": False, "faults": {"invalid_input": 1}}
    assert failed == {"pass": False, "trials": 3, "counts": {}, "faults": {"transport": 3}}
    assert "sentinel" not in json.dumps([invalid, failed])


@pytest.mark.parametrize("timeout", [float("inf"), -float("inf"), float("nan"), -0.1, True, "1"])
def test_invalid_timeout_closes_before_polling(timeout):
    stream, events = trial(KEYS[0], 0.83)
    rx = scripted(events)
    rx.timeout = timeout
    readers = rx.source.readers
    remaining = [len(r.inlet.script) for r in readers]
    report = compare(KEYS[:1], [stream], [events], CONFIG, lambda: toy, lambda _: rx)
    assert not report["pass"] and report["faults"] == {"timeout": 1}
    assert [len(r.inlet.script) for r in readers] == remaining
    assert all(r.inlet.closed for r in readers)


@pytest.mark.parametrize("result", [False, (False, "not done"), 1, "done", None])
def test_completion_requires_boolean_true(result):
    stream, events = trial(KEYS[0], 0.83)
    rx = scripted(events)
    rx.exhausted = lambda: result
    report = compare(KEYS[:1], [stream], [events], CONFIG, lambda: toy, lambda _: rx)
    assert not report["pass"] and report["faults"] == {"incomplete_transport": 1}
    assert all(r.inlet.closed for r in rx.source.readers)


def test_matching_decisions_do_not_hide_wrong_batch_frames():
    streams, files = sample()
    streams[0].log_probs[0, 0] -= 0.001  # toy ignores this channel
    report = compare(KEYS, streams, files, CONFIG, lambda: toy, scripted)
    assert not report["pass"] and report["faults"] == {"frame_value": 1}
