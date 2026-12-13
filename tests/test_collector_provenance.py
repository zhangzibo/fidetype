"""Standalone provenance through the collector CLI with generated JSON Lines."""

import json
import subprocess
import sys

import pytest

from fidetype.collector.__main__ import main
from fidetype.trust.provenance import audit_report, read_entries, verify


def config():
    return {"service": {"log": "quiet"},
            "receivers": {"r": {"type": "file", "paths": ["in.jsonl"]}},
            "processors": {"stamp": {"type": "provenance", "path": "audit.jsonl"}},
            "exporters": {"e": {"type": "jsonl", "path": "out.jsonl"}},
            "pipelines": {"main": {"receivers": ["r"], "processors": ["stamp"], "exporters": ["e"]}}}


def test_file_to_stdout_profile_links_and_control_input_tick(tmp_path):
    cfg = config()
    cfg["exporters"]["e"] = {"type": "stdout", "types": ["intent_decision", "control_decision", "trust_decision"]}
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    digest = "a" * 64
    control = {"type": "control_decision", "is_final": True, "action": "ABSTAIN", "tick": 99,
               "input": {"tick": 7, "sha256": digest, "private": "synthetic-private-marker"}}
    intent = {"type": "intent_decision", "is_final": True, "action": "OFFER"}
    events = [dict(intent, is_final=False), intent, control, dict(control, input={"tick": False}),
              dict(control, type="trust_decision", profile="control")]
    (tmp_path / "in.jsonl").write_text("".join(json.dumps(ev) + "\n" for ev in events))
    run = subprocess.run([sys.executable, "-I", "-B", "-m", "fidetype.cli", "collector", "--config", str(path)],
                         cwd=tmp_path, capture_output=True, text=True, check=True, timeout=20)
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    ledger = tmp_path / "audit.jsonl"
    entries = read_entries(ledger)
    assert verify(entries).ok and "synthetic-private-marker" not in ledger.read_text()
    decisions = [e for e in entries if e["kind"] == "decision"]
    assert rows[0] == events[0] and len(rows) == 5 and len(decisions) == 4
    for ev, entry in zip(rows[1:], decisions):
        assert (ev["collector_ledger_decision_id"], ev["collector_ledger_entry_hash"]) == (
            entry["body"]["decision_id"], entry["hash"])
    contexts = {e["body"]["context_id"]: e["body"]["context"]["profile"] for e in entries if e["kind"] == "context"}
    assert [contexts[e["body"]["context_id"]] for e in decisions] == ["intent", "control", "control", "control"]
    assert [e["body"]["input"] for e in decisions] == [{}, {"tick": 7, "sha256": digest}, {},
                                                      {"tick": 7, "sha256": digest}]


def test_cli_records_only_final_observations(tmp_path):
    cfg = config()
    cfg["processors"]["redact"] = {"type": "redact", "mode": "drop"}
    cfg["pipelines"]["main"]["processors"].insert(0, "redact")
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    argv = ["--config", str(path)]
    assert main(argv + ["--check"]) == 0
    ledger = tmp_path / "audit.jsonl"
    assert not ledger.exists()
    marker = "synthetic-private-marker"
    final = {"type": "trust_decision", "action": "COMMIT", "is_final": True,
             "input": {"hypothesis_sha256": "f" * 64, "frame_range": [2, 5], "extra": marker},
             "session": marker, "reason": marker, "shown": [marker], "p_top1": 0.875,
             "ledger_decision_id": "upstream", "config_id": "tcfg-" + "a" * 16}
    events = [dict(final, is_final=False), final, {"type": "trust_decision", "action": "ABSTAIN", "is_final": True}]
    (tmp_path / "in.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    for run in (1, 2):
        assert main(argv) == 0
        entries = read_entries(ledger)
        assert verify(entries).ok
        records = [e for e in entries if e["kind"] == "decision"]
        assert len(records) == 2 * run
        assert marker not in ledger.read_text()
        rows = [json.loads(s) for s in (tmp_path / "out.jsonl").read_text().splitlines()][-3:]
        assert "collector_ledger_entry_hash" not in rows[0]
        assert rows[1]["ledger_decision_id"] == "upstream" and "shown" not in rows[1]
        assert rows[1]["collector_ledger_decision_id"] == records[-2]["body"]["decision_id"]
        assert [r["collector_ledger_entry_hash"] for r in rows[1:]] == [e["hash"] for e in records[-2:]]
        assert rows[2]["ledger_decision_id"] == records[-1]["body"]["decision_id"]
        body = records[-2]["body"]
        assert body["action"] == "COMMIT" and body["scores"] == {"p_top1": 0.875}
        assert body["input"] == {"hypothesis_sha256": "f" * 64, "frame_range": [2, 5]}
        assert records[-1]["body"]["input"] == {}
        contexts = {e["body"]["context_id"]: e["body"]["context"] for e in entries if e["kind"] == "context"}
        assert contexts[body["context_id"]]["trust_config"] == {"id": final["config_id"]}
        assert "trust_config" not in contexts[records[-1]["body"]["context_id"]]


def test_trust_and_stamper_write_distinct_linked_records(tmp_path):
    from fidetype.trust.frozen import FrozenTrustConfig

    FrozenTrustConfig(name="generated").save(tmp_path / "trust.json")
    cfg = config()
    cfg["processors"]["trust"] = {"type": "trust", "config": "trust.json", "decoder": "greedy",
                                  "ledger": {"path": "trust-ledger.jsonl", "text_mode": "omit"}}
    cfg["pipelines"]["main"]["processors"].insert(0, "trust")
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    events = [{"type": "header", "spec_version": "0.1", "vocab": ["<blank>", "a"],
               "vocab_type": "char", "blank_id": 0, "source": "generated", "frame_period": 0.04},
              {"type": "frame", "t": 0.0, "log_probs": [-0.01, -4.61]}, {"type": "end"}]
    (tmp_path / "in.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    assert main(["--config", str(path)]) == 0
    rows = map(json.loads, (tmp_path / "out.jsonl").read_text().splitlines())
    final, = [ev for ev in rows if ev["is_final"]]
    trust = read_entries(tmp_path / "trust-ledger.jsonl")
    observed = read_entries(tmp_path / "audit.jsonl")
    assert verify(trust).ok and verify(observed).ok
    assert final["ledger_decision_id"] == trust[-1]["body"]["decision_id"]
    assert final["collector_ledger_entry_hash"] == observed[-1]["hash"]
    assert observed[-1]["body"]["action"] == final["action"]


def test_processor_records_before_exporter_licence_gate(tmp_path):
    cfg = config()
    cfg["exporters"]["e"]["refuse_research_only"] = True
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    event = {"type": "trust_decision", "action": "ABSTAIN", "is_final": True, "input": {"research_only": True}}
    (tmp_path / "in.jsonl").write_text(json.dumps(event) + "\n")
    assert main(["--config", str(path)]) == 0
    assert read_entries(tmp_path / "audit.jsonl")[-1]["body"]["input"] == {"research_only": True}
    assert not (tmp_path / "out.jsonl").exists()


def test_new_minor_unknown_action_passes_through(tmp_path):
    cfg = config()
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    event = {"type": "trust_decision", "spec_version": "1.1", "is_final": True, "action": "CONFIRM"}
    (tmp_path / "in.jsonl").write_text(json.dumps(event) + "\n")
    assert main(["--config", str(path)]) == 0
    assert json.loads((tmp_path / "out.jsonl").read_text())["action"] == "CONFIRM"
    body = read_entries(tmp_path / "audit.jsonl")[-1]["body"]
    assert body["action"] == "unknown" and len(body["unknown_action_sha256"]) == 64
    assert "unknown 1" in audit_report(tmp_path / "audit.jsonl")


@pytest.mark.parametrize("invalid", ["before_guard", "shared_export", "session_export", "compressed", "shared_ledger",
                                     "hard_link"])
def test_cli_rejects_invalid_provenance_pipeline(tmp_path, capsys, invalid):
    cfg = config()
    if invalid == "before_guard":
        cfg["processors"]["g"] = {"type": "guard", "guard": "generated.json"}
        cfg["pipelines"]["main"]["processors"].append("g")
    elif invalid == "shared_export":
        cfg["processors"]["stamp"]["path"] = "./out.jsonl"
    elif invalid == "session_export":
        cfg["exporters"]["e"]["path"] = "{session}.jsonl"
    elif invalid == "compressed":
        cfg["processors"]["stamp"]["path"] = "audit.jsonl.gz/"
    elif invalid == "hard_link":
        (tmp_path / "out.jsonl").touch()
        (tmp_path / "audit.jsonl").hardlink_to(tmp_path / "out.jsonl")
    else:
        cfg["processors"]["copy"] = dict(cfg["processors"]["stamp"])
        cfg["pipelines"]["main"]["processors"].append("copy")
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    assert main(["--config", str(path), "--check"]) == 2
    error = capsys.readouterr().err
    if invalid == "before_guard":
        assert "after the trust step" in error
    elif invalid == "compressed":
        assert "uncompressed" in error
    else:
        assert "separate provenance ledger" in error
    if invalid == "hard_link":
        assert (tmp_path / "audit.jsonl").read_bytes() == b""
    else:
        assert not (tmp_path / "audit.jsonl").exists()
