"""P3-04: collector pipeline integration test and latency budget; P3-02 segmenter and guard; P3-03 os_text stub;
P7-05: the collector consumer against the conformance kit.

The integration tests run a real collector from a TOML file (``fidetype.collector.bench``):
receiver (WebSocket, file; LSL if pylsl is installed) -> validate -> segment -> guard (per-user profile,
online ACI) -> exporters (NTS stream file, decision log, os_text stub, WebSocket /decisions). The outputs
must reach producer level NTS Trust-ready with ``nts-conform``, and the p95 added latency of the gated
profiles must stay below the budget (50 ms) times ``FIDETYPE_LATENCY_TOLERANCE`` (default 1.0).
P2-13: the gate mode (``strict`` locally, ``ci`` on CI runners: median strict, p95 best of 3 runs) is
:func:`fidetype.collector.latency.gate_mode`; see docs/collector.md.
"""

from __future__ import annotations

import json
import os
import string
from pathlib import Path

import numpy as np
import pytest

from fidetype.collector import bench as B
from fidetype.collector.config import ConfigError, parse
from fidetype.collector.consume import consume, kit_validator
from fidetype.collector.consume import main as consume_main
from fidetype.collector.exporters import OsTextExporter, committed_text
from fidetype.collector import latency as L
from fidetype.collector.latency import BUDGET_MS, LatencyRecorder, quantiles, trigger_stamps
from fidetype.collector.processors import GuardProcessor, SegmenterProcessor, decision_errors, strip_binding_keys
from fidetype.collector.receivers import FileReceiver, status

ws = pytest.importorskip("websockets")

#: CI tolerance of the latency gate (docs/collector.md, "Latency budget"). 1.0 = the budget itself.
TOLERANCE = float(os.environ.get("FIDETYPE_LATENCY_TOLERANCE", "1.0"))
VOCAB = ["_"] + list(string.ascii_lowercase) + [" "]


def _log(_m: str) -> None:
    pass


def _frame(t: float, top: int, V: int = len(VOCAB)) -> dict:
    row = np.full(V, -6.0)
    row[top] = 0.0
    row -= np.log(np.exp(row).sum())
    return {"type": "frame", "t": t, "log_probs": [float(v) for v in row]}


def _header(**kw) -> dict:
    return {"type": "header", "spec_version": "1.0", "vocab": VOCAB, "vocab_type": "char", "blank_id": 0,
            "source": "test", "meta": {}, **kw}


# --- segmenter ------------------------------------------------------------------------------------


def test_segmenter_cuts_on_blank_run_pause_length_and_end():
    seg = SegmenterProcessor("seg", _log, blank_frames=3, pause_s=0.5, max_frames=10)
    items = [("s", _header())]
    t = 0.0
    for top in [1, 0, 2, 0, 0, 0, 0, 3]:  # a, blank, b, 4 blanks (cut after 3), c
        items.append(("s", {**_frame(t, top), "ws_t_recv": 100.0 + t}))
        t += 0.02
    items.append(("s", _frame(t + 1.0, 4)))  # a pause > 0.5 s: cut before this frame
    items += [("s", _frame(t + 1.02 + 0.02 * i, 5)) for i in range(10)]  # 11 frames since the cut: length cut
    items.append(("s", {"type": "end"}))
    out = [ev for _, ev in seg.process(items)]
    ends = [ev for ev in out if ev["type"] == "segment_end"]
    reasons = [e["reason"] for e in ends]
    assert reasons[0] == "segmenter: 3 blank frames" and ends[0]["t"] == pytest.approx(0.1)
    assert ends[0]["ws_t_recv"] == pytest.approx(100.1)  # the stamps of the frame that caused the cut
    assert reasons[1].startswith("segmenter: pause") and ends[1]["t"] == pytest.approx(0.14)
    assert reasons[2] == "segmenter: 10 frames"
    assert reasons[3] == "segmenter: end of stream" and out[-1]["type"] == "end"
    assert seg.stats()["added_boundaries"] == 4


def test_segmenter_keeps_source_boundaries_and_resets_on_gap():
    seg = SegmenterProcessor("seg", _log, blank_frames=2)
    items = [("s", _header()), ("s", _frame(0.0, 1)), ("s", _frame(0.02, 0)), status("s", "gap"),
             ("s", _frame(0.04, 0)), ("s", _frame(0.06, 1)), ("s", {"type": "segment_end", "t": 0.06}),
             ("s", _frame(0.08, 0)), ("s", _frame(0.1, 0))]
    out = [ev for _, ev in seg.process(items)]
    assert [e.get("reason") for e in out if e["type"] == "segment_end"] == [None]  # blanks only: no cut
    assert seg.stats()["source_boundaries"] == 1


def test_strip_binding_keys():
    ev = {"type": "header", "ws": {"binding": "nts-ws/0.1"}, "ws_seq": 1, "ws_t_recv": 2.0, "vocab": ["a"]}
    assert strip_binding_keys(ev) == {"type": "header", "vocab": ["a"]}
    plain = {"type": "frame", "t": 0.0}
    assert strip_binding_keys(plain) is plain


# --- guard processor ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def implant_profile(tmp_path_factory) -> Path:
    return B.write_profile("implant-speech", tmp_path_factory.mktemp("prof") / "profile.json")


def _nbest_stream(texts: list[str], gap_after: int | None = None) -> list:
    rng = np.random.default_rng(0)
    items = [("u", {**_header(), "ws": {"binding": "nts-ws/0.1"}})]
    for i, t in enumerate(texts):
        items.append(("u", {**_frame(0.1 * i, 1), "ws_seq": i}))
        items.append(("u", {"type": "hypothesis", "id": f"h{i}", "is_final": True, "score_semantics": "none",
                            "nbest": B.implant_nbest(t, rng)}))
        if gap_after == i:
            items.append(status("u", "gap", "test"))
        items.append(("u", {"type": "segment_end", "t": 0.1 * i}))
    items += [("u", {"type": "end"}), status("u", "closed")]
    return items


@pytest.mark.parametrize("online", [None, "aci"])
def test_guard_processor_profile_decisions_are_valid(implant_profile, online):
    g = GuardProcessor("guard", _log, profile_path=implant_profile, online=online, passthrough=True)
    texts = ["yes please", "thank you", "i need help", "good morning"]
    out = g.process(_nbest_stream(texts, gap_after=1))
    decs = [ev for _, ev in out if ev["type"] == "trust_decision"]
    # utterance 1 is cut by the gap: no decision for it, and the next segment_end only closes the skip
    assert [d["utterance"] for d in decs] == [0, 2, 3] and [d["seq"] for d in decs] == [0, 1, 2]
    for d in decs:
        assert d["spec_version"] == "1.0" and d["is_final"] is True and d["session"] == "u"
        assert d["config_id"] == g.config_id
        assert decision_errors(d) == []
    passed = [ev for _, ev in out if ev["type"] != "trust_decision"]
    assert passed[0]["type"] == "header" and not any(k == "ws" or k.startswith("ws_") for e in passed for k in e)
    st = g.stats()
    assert st["profile"] is True and st["online"] == online and st["aborted_segments"] == 1
    for d in decs:  # the feedback path (online controller and the profile's drift tests)
        g.feedback("u", d["utterance"], texts[d["utterance"]])
    assert g.personal.monitor is not None


def test_guard_processor_refuses_a_wrong_vocabulary(tmp_path):
    prof = B.write_profile("emg-key", tmp_path / "p.json")
    g = GuardProcessor("guard", _log, profile_path=prof)
    items = [("k", _header(vocab_type="key", blank_id=None)), ("k", _frame(0.0, 1)),
             ("k", {"type": "segment_end"})]
    assert g.process(items) == [] and g.stats()["unusable_segments"] == 1


def test_guard_config_rules(tmp_path):
    base = {"receivers": {"in": {"type": "file", "paths": ["x.jsonl"]}},
            "exporters": {"out": {"type": "os_text"}},
            "pipelines": {"main": {"receivers": ["in"], "processors": ["g"], "exporters": ["out"]}}}

    def cfg(procs, order=None):
        d = json.loads(json.dumps(base))
        d["processors"] = procs
        d["pipelines"]["main"]["processors"] = order or list(procs)
        return d

    with pytest.raises(ConfigError, match="exactly one of 'guard'"):
        parse(cfg({"g": {"type": "guard"}}))
    with pytest.raises(ConfigError, match="exactly one of 'guard'"):
        parse(cfg({"g": {"type": "guard", "guard": "a.json", "profile": "b.json"}}))
    with pytest.raises(ConfigError, match="online"):
        parse(cfg({"g": {"type": "guard", "guard": "a.json", "online": "magic"}}))
    with pytest.raises(ConfigError, match="segment"):
        parse(cfg({"g": {"type": "guard", "guard": "a.json"}, "s": {"type": "segment", "max_frames": 5}}))
    with pytest.raises(ConfigError, match="at least one of"):
        parse(cfg({"g": {"type": "segment"}}))
    with pytest.raises(ConfigError, match="at most one trust step"):
        parse(cfg({"g": {"type": "guard", "guard": "a.json"}, "t": {"type": "trust", "config": "c.json"}}))
    with pytest.raises(ConfigError, match="redact"):
        parse(cfg({"r": {"type": "redact"}, "g": {"type": "guard", "guard": "a.json"}}))
    with pytest.raises(ConfigError, match="backend"):
        d = cfg({"g": {"type": "segment", "max_frames": 5}})
        d["exporters"]["out"]["backend"] = "windows-tsf"
        parse(d)
    with pytest.raises(ConfigError, match="latency"):
        d = cfg({"g": {"type": "segment", "max_frames": 5}})
        d["service"] = {"latency": "yes"}
        parse(d)
    ok = cfg({"s": {"type": "segment", "blank_frames": 4}, "g": {"type": "guard", "profile": "p.json",
                                                                  "online": "aci", "passthrough": True}})
    assert parse(ok).processors["g"].type == "guard"


# --- os_text stub -----------------------------------------------------------------------------------


def test_os_text_types_only_final_commits(tmp_path):
    ex = OsTextExporter("typing", _log, path=tmp_path / "typed.jsonl")
    ex.start()
    base = {"type": "trust_decision", "spec_version": "1.0", "session": "s", "utterance": 0}
    items = [("s", {**base, "seq": 0, "is_final": False, "action": "COMMIT", "shown": ["provisional"]}),
             ("s", {**base, "seq": 1, "is_final": True, "action": "OFFER", "shown": ["a", "b"]}),
             ("s", {**base, "seq": 2, "is_final": True, "action": "COMMIT", "shown": ["  "]}),
             ("s", {**base, "seq": 3, "is_final": True, "action": "COMMIT", "shown": ["hello"]}),
             ("s", {**base, "seq": 4, "is_final": True, "action": "COMMIT", "shown": ["world"]}),
             ("s", {"type": "frame", "t": 0.0})]
    ex.export(items)
    ex.stop()
    assert ex.typed == ["hello", "world"] and ex.stats()["not_committed"] == 3
    lines = [json.loads(x) for x in (tmp_path / "typed.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["typed"] for x in lines] == ["hello", " world"] and lines[1]["decision"]["seq"] == 4
    assert committed_text({"type": "trust_decision", "is_final": True, "action": "COMMIT", "profile": "intent",
                           "shown": ["x"]}) is None
    with pytest.raises(ValueError, match="not implemented"):
        OsTextExporter("x", _log, backend="windows-tsf")


# --- latency helpers --------------------------------------------------------------------------------


def test_latency_recorder_and_trigger_stamps():
    assert quantiles([])["p95"] is None
    q = quantiles([1.0] * 99 + [100.0])
    assert q["n"] == 100 and q["p50"] == 1.0 and q["max"] == 100.0
    items = [("s", {"type": "frame", "ws_t_recv": 1.0, "ws_t_sent": 0.9}),
             ("s", {"type": "segment_end", "ws_t_recv": 2.0, "ws_t_sent": 1.95}),
             ("s", {"type": "frame", "ws_t_recv": 3.0})]
    assert trigger_stamps(items) == (2.0, 1.95)
    assert trigger_stamps(items[2:]) == (3.0, None)
    assert trigger_stamps([("s", {"type": "frame"})]) == (None, None)
    rec = LatencyRecorder(maxlen=3)
    for v in (0.001, 0.002, 0.003, 0.004):
        rec.add("added", v)
    s = rec.summary()
    assert s["stages"]["added"]["n"] == 3 and s["within_budget"] is True


# --- the latency gate (P2-13) ----------------------------------------------------------------------


def _summary(added: list[float], pipeline: list[float] | None = None, receive: list[float] | None = None) -> dict:
    rec = LatencyRecorder()
    for v in added:
        rec.add("added", v / 1000.0)
    for v in pipeline if pipeline is not None else [min(a, 1.0) for a in added]:
        rec.add("pipeline", v / 1000.0)
    for v in receive if receive is not None else [max(0.0, a - 1.0) for a in added]:
        rec.add("receive", v / 1000.0)
    return rec.summary()


QUIET = [1.0] * 12
STALL = [1.0] * 11 + [118.0]  # CI run 44913077810: one receive stall of 117 ms in 12 steps (p95 54 ms)
SLOW_CODE = [60.0] * 12  # a slow guard: every step is over the budget


def test_gate_mode_from_environment():
    assert L.gate_mode({}) == "strict"
    assert L.gate_mode({"GITHUB_ACTIONS": "true"}) == "ci"
    assert L.gate_mode({"CI": "1"}) == "ci" and L.gate_mode({"CI": "false"}) == "strict"
    assert L.gate_mode({"GITHUB_ACTIONS": "true", "FIDETYPE_LATENCY_GATE": "strict"}) == "strict"
    assert L.gate_mode({"FIDETYPE_LATENCY_GATE": "CI"}) == "ci"
    with pytest.raises(ValueError, match="FIDETYPE_LATENCY_GATE"):
        L.gate_mode({"FIDETYPE_LATENCY_GATE": "loose"})
    assert L.gate_attempts("strict") == 1 and L.gate_attempts("ci") == L.CI_ATTEMPTS == 3


def test_gate_check_separates_receive_stall_from_our_processing():
    c = L.gate_check(_summary(STALL), 50.0)
    assert c["median_ok"] and not c["tail_ok"] and c["tail_stage"] == "receive"
    assert c["added_p95"] > 50.0 and c["pipeline_p95"] == 1.0
    slow = L.gate_check(_summary(SLOW_CODE, pipeline=SLOW_CODE, receive=[0.1] * 12), 50.0)
    assert not slow["median_ok"] and slow["tail_stage"] == "pipeline"
    assert L.gate_check(_summary(QUIET), 50.0)["tail_ok"]
    assert not L.gate_check({"stages": {}}, 50.0)["median_ok"]  # no decision step: no pass


def test_strict_gate_is_the_p3_04_rule():
    """Local default: one run, no repeat; one stall fails (a quiet machine must meet the budget as measured)."""
    stall = L.gate_check(_summary(STALL), 50.0)
    assert L.gate_verdict([L.gate_check(_summary(QUIET), 50.0)], "strict")[0] is True
    ok, why = L.gate_verdict([stall], "strict")
    assert not ok and "tail in receive" in why
    assert not L.gate_needs_repeat([stall], "strict")
    with pytest.raises(ValueError):
        L.gate_verdict([stall, stall], "strict")


def test_ci_gate_repeats_only_tail_failures_and_takes_the_best_run():
    stall, quiet = L.gate_check(_summary(STALL), 50.0), L.gate_check(_summary(QUIET), 50.0)
    slow = L.gate_check(_summary(SLOW_CODE, pipeline=SLOW_CODE), 50.0)
    assert L.gate_needs_repeat([stall], "ci") and L.gate_needs_repeat([stall, stall], "ci")
    assert not L.gate_needs_repeat([stall, stall, stall], "ci")  # at most 3 runs
    assert not L.gate_needs_repeat([quiet], "ci") and not L.gate_needs_repeat([slow], "ci")
    assert L.gate_verdict([stall, quiet], "ci")[0] is True
    ok, why = L.gate_verdict([stall, stall, stall], "ci")  # the tail repeats: a real tail of our code
    assert not ok and "all 3 runs" in why
    ok, why = L.gate_verdict([slow], "ci")  # a slow median is never repeated away
    assert not ok and "median rule" in why
    assert L.gate_verdict([stall, slow], "ci")[0] is False
    with pytest.raises(ValueError):
        L.gate_verdict([stall] * 4, "ci")


def test_run_gated_repeats_in_fresh_folders(tmp_path, monkeypatch):
    """The bench repeat loop: a tail-only failure gives a new run in ``attempt-<k>``; a pass stops the loop."""
    seq = iter([_summary(STALL), _summary(STALL), _summary(QUIET)])
    calls = []

    def fake_run(profile, receiver, out_dir, **kw):
        calls.append(Path(out_dir))
        return B.BenchResult(profile, receiver, Path(out_dir), {"latency_ms": next(seq)})

    monkeypatch.setattr(B, "run", fake_run)
    res, gate = B.run_gated("emg-key", "websocket", tmp_path, mode="ci", tolerance=1.0)
    assert gate["ok"] and len(gate["attempts"]) == 3 and res.report["gate"] is gate
    assert calls == [tmp_path, tmp_path / "attempt-2", tmp_path / "attempt-3"]
    assert "run 3 of 3" in gate["reason"] and "run 1:" in B.format_gate(gate)
    seq = iter([_summary(STALL)])
    calls.clear()
    res, gate = B.run_gated("emg-key", "websocket", tmp_path, mode="strict", tolerance=4.0)
    assert len(calls) == 1 and gate["limit_ms"] == 200.0 and gate["ok"]  # 118 ms tail < 50 x 4


# --- NPZ input and the consumer (P7-05) ---------------------------------------------------------


def test_file_receiver_reads_npz_and_refuses_pickles():
    kit = Path(__file__).resolve().parents[1] / "spec" / "conformance" / "kit" / "v0.1"
    r = FileReceiver("f", [kit / "k03-frames.npz", kit / "k05-npz-pickled.npz"], _log)
    r.start()
    items = []
    while not r.done:
        items += r.poll(0.0)
    evs0 = [ev for sid, ev in items if sid == "f-0"]
    assert evs0[0]["type"] == "header" and evs0[-2]["type"] == "end" and evs0[-1]["status"] == "closed"
    assert sum(ev["type"] == "frame" for ev in evs0) > 0
    evs1 = [ev for sid, ev in items if sid == "f-1"]
    assert evs1[0]["status"] == "lost" and evs1[-1]["status"] == "closed"


def test_collector_consumer_reaches_trust_ready_on_the_kit_for_text():
    from fidetype.conformance.nts_conform import _impl_validator, run_kit

    rep = run_kit(validator=_impl_validator("fidetype.collector.consume:kit_validator"),
                  name="collector", claim=["text"])
    lv = rep["level"]
    assert lv["levels"]["trust-ready"] is True, lv
    wrong = {e["id"] for e in rep["entries"] if not e["ok"]}
    # out of scope (documented): intent / control profiles and the LSL / WebSocket captures
    assert wrong <= {"K19", "K21", "K23", "K25", "K26", "K28", "K29", "K31"}, wrong


def test_consume_cli_exit_codes(capsys):
    kit = Path(__file__).resolve().parents[1] / "spec" / "conformance" / "kit"
    assert consume_main([str(kit / "v0.1" / "k01-text-stream.jsonl"), "--level", "provenance", "-q"]) == 0
    assert consume_main([str(kit / "v0.1" / "k33-core-only.jsonl"), "--level", "trust-ready"]) == 1
    assert "reject" in capsys.readouterr().out
    assert consume_main([str(kit / "missing.jsonl")]) == 2
    assert consume(kit / "fep-0003" / "k19-intent-stream.jsonl", "fep-0003") == []  # P7-07
    assert consume(kit / "fep-0003" / "k19-intent-stream.jsonl", "fep-0009")[0].startswith("profile fep-0009")
    assert consume(kit / "fep-0002" / "k26-lsl-capture.json", "v0.1")[0].startswith("wire form .json")
    with pytest.raises(ValueError):
        kit_validator(kit / "fep-0001" / "k17-commit-empty-shown.jsonl", "fep-0001")


def test_consume_whole_kit_all_profiles_and_bindings():
    """P7-07: the collector consumer gives the expected verdict on all kit entries (text, intent, control, LSL, WS)."""
    from fidetype.conformance import nts_conform as NC

    rep = NC.run_kit(validator=NC._impl_validator("fidetype.collector.consume:kit_validator"),
                     bindings=["nts-lsl/0.1", "nts-ws/0.1"])
    assert rep["ok"] and rep["passed"] == rep["total"] == 36, [e for e in rep["entries"] if not e["ok"]]
    lv = rep["level"]
    assert lv["level"] == "trust-ready" and lv["profiles"] == ["text", "intent", "control"]
    assert lv["bindings"] == {"nts-lsl/0.1": True, "nts-ws/0.1": True} and lv["bindings_missing"] == []


def test_validate_runs_intent_and_control_rules():
    """P7-07: the validate processor uses the FEP-0003 / FEP-0005 rule functions on events and decisions."""
    from fidetype.collector.processors import ValidateProcessor
    from fidetype.conformance.kit import kit_dir
    from fidetype.conformance.profiles.fep0001 import read_events

    def run(rel: str):
        evs, _ = read_events(kit_dir() / rel)
        v = ValidateProcessor("v", _log)
        out = v.process([("s", {k: x for k, x in e.items() if k != "_line"}) for e in evs])
        return v.counts, out

    c, _ = run("fep-0003/k19-intent-stream.jsonl")
    assert c["invalid_events"] == c["invalid_headers"] == 0
    c, out = run("fep-0003/k20-intent-undeclared.jsonl")  # intent event without a declaration (rule 1)
    assert c["invalid_events"] == 1 and any(ev.get("status") == "gap" for _, ev in out)
    c, _ = run("fep-0003/k22-intent-irreversible-direct.jsonl")  # irreversible COMMIT without confirmation
    assert c["invalid_decisions"] == 1
    c, _ = run("fep-0005/k24-control-dims.jsonl")
    assert c["invalid_events"] >= 1
    c, _ = run("fep-0005/k25-control-decision-log.jsonl")
    assert c["invalid_decisions"] == 0


def test_trigger_stamps_use_the_lsl_receive_stamp():
    """P3-07: ``_fidetype_t_recv`` (LSL receiver) is a receive stamp, as ``ws_t_recv``."""
    items = [("s", {"type": "frame", "t": 0.0, "_fidetype_t_recv": 5.0}),
             ("s", {"type": "segment_end", "_fidetype_t_recv": 7.0})]
    assert trigger_stamps(items) == (7.0, None)
    assert strip_binding_keys(items[1][1]) == {"type": "segment_end"}


# --- integration runs (P3-04) -----------------------------------------------------------------------


def _check_run(r: dict, gated: bool) -> None:
    """The output checks of one run; ``gated``: the latency gate of :func:`B.run_gated` passed."""
    assert r["producer_errors"] == []
    assert r["stop_reason"] in ("max_streams", "input done")  # LSL: stop_at_end ends the receiver
    conf = r["conformance"]
    assert conf["producer_level"] == "trust-ready", conf
    assert all(t["verdict"] != "fail" for t in conf["targets"]), conf
    assert r["decisions"] >= r["segments"] - 1  # one decision per segment (a noisy segment can split or merge)
    assert r["typed_only_commits"] is True and r["typed"] == r["committed"]
    lat = r["latency_ms"]
    added = lat["stages"]["added"]
    assert added["n"] >= r["segments"] - 1
    for k in ("processor.check", "processor.seg", "processor.guard", "exporter.nts", "exporter.log",
              "exporter.typing", "pipeline"):
        assert lat["stages"][k]["n"] > 0, k
    if gated:
        g = r["gate"]
        assert g["ok"], (f"{r['profile']}/{r['receiver']}: latency gate {g['mode']} (budget {BUDGET_MS} ms x "
                         f"tolerance {TOLERANCE}): {g['reason']}; runs: {g['attempts']}")


def _gated(profile: str, receiver: str, tmp_path: Path, **kw) -> dict:
    return B.run_gated(profile, receiver, tmp_path, tolerance=TOLERANCE, **kw)[0].report


@pytest.mark.parametrize("profile", B.GATED_PROFILES)
def test_pipeline_websocket_at_50_hz_within_budget(tmp_path, profile):
    r = _gated(profile, "websocket", tmp_path, n_utterances=8)
    _check_run(r, gated=True)
    assert r["latency_ms"]["stages"]["e2e"]["n"] > 0 and r["latency_ms"]["stages"]["receive"]["n"] > 0
    metrics = json.loads((tmp_path / f"{profile}-websocket" / "metrics.json").read_text(encoding="utf-8"))
    assert "latency_ms" in metrics["pipelines"]["main"]


def test_pipeline_file_input(tmp_path):
    r = _gated("implant-speech", "file", tmp_path, n_utterances=6)
    _check_run(r, gated=True)
    files = B.stream_files(tmp_path / "implant-speech-file")
    assert len(files) == 1  # P5-17: one file per stream ({session} path)
    stream = files[0].read_text(encoding="utf-8")
    assert "ws_" not in stream and "segmenter: 6 blank frames" in stream


@pytest.mark.parametrize("profile", ["emg-key", "implant-speech"])
def test_pipeline_lsl_input(tmp_path, profile):
    """LSL input at the receiver default merge window (0.05 s): the producer heartbeat (LSL-C7, P3-10) keeps the
    merge wait out of the budget."""
    from fidetype.adapters.lsl import pylsl_available

    if not pylsl_available():
        pytest.skip("pylsl is not installed (extra 'lsl')")
    r = _gated(profile, "lsl", tmp_path, n_utterances=6)
    _check_run(r, gated=True)


def test_pipeline_logits_matches_offline_guard(tmp_path):
    """Replay exactly the segments that the configured collector recorded, including its trailing segment."""
    from fidetype.trust.personal import UserProfile

    result, _ = B.run_gated("implant-logits", "file", tmp_path, tolerance=TOLERANCE)
    _check_run(result.report, gated=True)
    online = UserProfile.load(result.workdir / "profile.json").load_guard().online("aci")
    stream, = B.stream_files(result.workdir)
    decisions = [json.loads(line) for line in (result.workdir / "out/decisions.jsonl").read_bytes().splitlines()]
    rows = []
    count = 0
    for line in stream.read_bytes().splitlines():
        event = json.loads(line)
        if event["type"] == "frame":
            rows.append(event["log_probs"])
        elif event["type"] in ("segment_end", "end") and rows:
            reference, _ = online.decide(np.asarray(rows))
            actual = decisions[count]
            assert actual["utterance"] == count
            for field in ("action", "reason", "shown", "complete", "n_words_committed", "set_size",
                          "guard_risk", "p_top1", "input", "config_id", "t_signal_end"):
                assert actual.get(field) == reference.event.get(field), field
            rows.clear()
            count += 1
    assert count == len(decisions) and {d["action"] for d in decisions} == {"COMMIT", "ABSTAIN"}
