"""Receiver-side timing at the calibrated collector guard, using generated logits."""

import json

import pytest

from fidetype.adapters import lsl
from fidetype.collector import Collector, ConfigError, parse
from fidetype.collector import bench
from fidetype.trust.personal import UserProfile


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    folder = tmp_path_factory.mktemp("frame-clock")
    guard = bench.implant_guard(n=40)
    guard.save(folder / "guard.json")
    UserProfile.new("synthetic", guard, salt="clock-test").save(folder / "profile.json")
    return folder


def config(folder, receiver, guard_options):
    return parse({"receivers": {"in": receiver},
                  "processors": {"guard": {"type": "guard", **guard_options}},
                  "exporters": {"out": {"type": "jsonl", "path": "decisions.jsonl"}},
                  "pipelines": {"main": {"receivers": ["in"], "processors": ["guard"], "exporters": ["out"]}}},
                 base_dir=folder)


def events():
    stream, _ = bench.stream_events("implant-logits", 1)
    header, rows = stream[0], stream[1:5]
    # The same transport carries several segments. Clock values need only increase within each segment.
    out = [header]
    for indices in ([0, 1, 2, 3], [3, 2, 1, 0], [0, 2, 1, 3], [0, 1, 1, 2], [0, 1, 2, 3]):
        out.extend(rows[i] for i in indices)
        out.append({"type": "segment_end"})
    out.extend([{"type": "frame", "log_probs": rows[0]["log_probs"]}, {"type": "end"}])
    return out


def decisions(folder):
    return [json.loads(line) for line in (folder / "decisions.jsonl").read_text().splitlines()]


def assert_reports(records):
    expected = [None, "frame_order_reversed", "frame_order", "frame_duplicate", None, "frame_times_not_finite"]
    assert [d["integrity"]["code"] for d in records] == expected
    assert [d["integrity"]["n_frames"] for d in records] == [4, 4, 4, 4, 4, 1]
    assert all(d["action"] == "ABSTAIN" for d, code in zip(records, expected) if code)


@pytest.mark.parametrize("stamps", [None, [2.125, 2.137, 2.193, 2.201]])
def test_ctc_adapter_npz_clock_reaches_guard(tmp_path, models, monkeypatch, stamps):
    from fidetype.adapters.ctc_logits import CTCVocab, DecoderInfo, from_array
    from fidetype.trust.dropin import TrustGuard

    header, *rows = events()[:5]
    stream = from_array([row["log_probs"] for row in rows], CTCVocab(tuple(header["vocab"]), 0),
                        DecoderInfo("intracortical", "generated", "1"), frame_period=0.02, frame_times=stamps)
    stream.to_npz(tmp_path / "input.npz")
    calls = []
    decide = TrustGuard.decide

    def observed(guard, x, **kwargs):
        calls.append(list(kwargs["frame_times"]))
        return decide(guard, x, **kwargs)

    monkeypatch.setattr(TrustGuard, "decide", observed)
    receiver = {"type": "file", "paths": ["input.npz"], "batch": 2}
    Collector(config(tmp_path, receiver, {"guard": str(models / "guard.json"), "check_frame_times": True})).run()
    expected = [0.02, 0.04, 0.06, 0.08] if stamps is None else stamps
    assert len(calls) == 1 and calls[0] == pytest.approx(expected)
    assert decisions(tmp_path)[0]["integrity"]["ok"]


@pytest.mark.parametrize("model,online", [("guard", None), ("profile", None), ("profile", "bandit")])
def test_file_guard_checks_delivered_rows(tmp_path, models, model, online):
    receiver = {"type": "file", "paths": ["input.jsonl"], "batch": 2}
    (tmp_path / "input.jsonl").write_text("".join(json.dumps(ev) + "\n" for ev in events()))
    opts = {model: str(models / (model + ".json"))}
    if online:
        opts.update(online=online, online_options={"explore": 1.0, "seed": 7})
    Collector(config(tmp_path, receiver, opts)).run()
    legacy = decisions(tmp_path)
    assert all("integrity" not in d for d in legacy)
    col = Collector(config(tmp_path, receiver, {**opts, "check_frame_times": True}))
    col.run()
    records = decisions(tmp_path)
    assert_reports(records)
    for i in (0, 4):
        for key in ("action", "shown", "config_id"):
            assert records[i].get(key) == legacy[i].get(key)
    proc = col.pipelines[0].processors[0]
    assert len(proc.results) == 2
    if online:
        assert len(proc.tickets) == 2 and proc.online.n_decisions == 2
    if model == "profile":
        before = proc.personal.drift_summary()
        proc.feedback(records[1]["session"], 1, "synthetic label")
        assert proc.personal.drift_summary() == before


def test_websocket_guard_uses_payload_times(tmp_path, models):
    from fidetype.adapters.ws import WSProducer

    col = Collector(config(tmp_path, {"type": "websocket", "listen": "127.0.0.1:0"},
                           {"guard": str(models / "guard.json"), "check_frame_times": True}))
    stream = events()
    col.start()
    try:
        port = col.receiver("in").port
        producer = WSProducer(f"ws://127.0.0.1:{port}/nts", stream[0], stream_id="clock", batch=3).connect()
        try:
            for ev in stream[1:]:
                producer.send(ev)
        finally:
            producer.close()
        col.run(max_streams=1, duration_s=5)
    finally:
        col.stop()
    assert_reports(decisions(tmp_path))


def test_feedback_after_same_session_reopens(tmp_path, models, monkeypatch):
    stream = events()
    rows = stream[1:5]
    payload = [*rows, {"type": "end"}, stream[0], *rows[::-1], {"type": "end"}]
    info = lsl.LSLStreamInfo("events", "Markers", 1, 0, "string", "id", "uid", "host",
                             fidetype={"nts_header": json.dumps(stream[0])})

    def open_source(*args, mapping, **kwargs):
        chunk = ([[json.dumps(ev)] for ev in payload], list(range(1, len(payload) + 1)))
        return lsl.LSLEventSource(lsl.ScriptedInlet(info, [chunk]), mapping=mapping, clock=lambda: 20.)

    monkeypatch.setattr(lsl, "pylsl_available", lambda: True)
    monkeypatch.setattr(lsl, "open_source", open_source)
    col = Collector(config(tmp_path, {"type": "lsl", "stream_name": "events", "stream_id": "device",
                                      "stop_at_end": False},
                           {"profile": str(models / "profile.json"), "online": "bandit",
                            "online_options": {"explore": 1.0, "seed": 2}, "check_frame_times": True}))
    col.run(max_streams=2, duration_s=5)
    first, second = decisions(tmp_path)
    assert (first["session"], first["utterance"], first["integrity"]["ok"]) == ("device", 0, True)
    assert (second["session"], second["utterance"], second["integrity"]["code"]) == ("device", 1, "frame_order_reversed")
    proc = col.pipelines[0].processors[0]
    key = ("device", 0)
    proc.feedback("device", 1, "ignored")
    assert set(proc.tickets) == set(proc.results) == {key}
    proc.feedback(*key, "delayed")
    assert not proc.tickets and not proc.results


def test_lsl_guard_checks_embedded_time_before_decision(tmp_path, models, monkeypatch):
    stream = events()
    info = lsl.LSLStreamInfo("events", "Markers", 1, 0, "string", "id", "uid", "host",
                             fidetype={"nts_header": json.dumps(stream[0])})
    samples = [[json.dumps(ev)] for ev in stream[1:]]
    stamps = [10.0 + i * 0.01 for i in range(len(samples))]
    monkeypatch.setattr(lsl, "pylsl_available", lambda: True)

    def open_source(*args, mapping, **kwargs):
        assert (mapping.clock, mapping.out_of_order) == ("sender", "error")
        inlet = lsl.ScriptedInlet(info, [(samples, stamps)])
        return lsl.LSLEventSource(inlet, mapping=mapping, clock=lambda: 11.)

    monkeypatch.setattr(lsl, "open_source", open_source)
    rec = {"type": "lsl", "stream_name": "events"}
    opts = {"guard": str(models / "guard.json"), "check_frame_times": True}
    Collector(config(tmp_path, rec, opts)).run(duration_s=5)
    assert_reports(decisions(tmp_path))
    for key, bad in (("clock", "receiver"), ("out_of_order", "drop"), ("out_of_order", "clamp")):
        with pytest.raises(ConfigError, match="check_frame_times"):
            config(tmp_path, {**rec, key: bad}, opts)
    stamps[-2] = stamps[-4]  # last frame: no following frame could carry a dropped-sample flag
    with pytest.raises(ValueError, match="does not increase"):
        Collector(config(tmp_path, rec, opts)).run(duration_s=5)
    assert decisions(tmp_path) == []


@pytest.mark.parametrize("duplicate_last", [False, True])
def test_numeric_lsl_inlet_clock(tmp_path, models, monkeypatch, duplicate_last):
    from fidetype.trust.dropin import TrustGuard

    stream = events()
    header = stream[0]
    rows = [ev["log_probs"] for ev in stream[1:5]]
    stamps = [101.25, 101.271, 101.288, 101.311]
    if duplicate_last:
        stamps[-1] = stamps[-2]
    info = lsl.LSLStreamInfo("frames", "NTS", len(header["vocab"]), 50, "float32", "f", "u", "host",
                             fidetype={"nts_header": json.dumps(header)})
    markers = lsl.LSLStreamInfo("events", "Markers", 1, 0, "string", "e", "v", "host")

    def open_source(*args, mapping, **kwargs):
        inlet = lsl.ScriptedInlet(info, [(rows[:2], stamps[:2]), (rows[2:], stamps[2:])], time_correction=5.)
        end = lsl.ScriptedInlet(markers, [([], []), ([['{"type":"end"}']], [101.32])])
        return lsl.LSLEventSource(inlet, end, mapping=mapping, clock=lambda: 102.)

    calls = []
    decide = TrustGuard.decide

    def observed(guard, x, **kwargs):
        calls.append(kwargs["frame_times"])
        return decide(guard, x, **kwargs)

    monkeypatch.setattr(lsl, "pylsl_available", lambda: True)
    monkeypatch.setattr(lsl, "open_source", open_source)
    monkeypatch.setattr(TrustGuard, "decide", observed)
    col = Collector(config(tmp_path, {"type": "lsl", "stream_name": "frames", "merge_window_s": 0},
                           {"guard": str(models / "guard.json"), "check_frame_times": True}))
    if duplicate_last:
        with pytest.raises(ValueError, match="does not increase"):
            col.run(duration_s=5)
        assert calls == [] and decisions(tmp_path) == []
    else:
        col.run(duration_s=5)
        assert calls == [stamps]
        assert decisions(tmp_path)[0]["integrity"]["ok"] is True
