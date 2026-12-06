"""Generated completed-job fixtures for the offline audit. No recording or training is needed."""

import json
import pickle
import sys
import zipfile
from pathlib import Path

import pytest
from fidetype.trust.provenance import ProvenanceLedger, verify

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_ledger_anchors as audit  # noqa: E402


def save_state(path, state):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("state/data.pkl", pickle.dumps(state, protocol=2))


@pytest.fixture
def job(tmp_path):
    names = json.loads((audit.HERE / "config.json").read_bytes())["runs"]
    sessions = [f"S{n:02d}" for n in range(9, 45)]
    (tmp_path / "DONE").write_text("2026-12-05T12:00:00", encoding="utf-8")
    (tmp_path / "summary.json").write_text(json.dumps({"status": "done", "runs_done": names, "runs_not_run": []}))
    for name in names:
        run = tmp_path / "runs" / name
        checkpoint = run / "ckpt-036"
        checkpoint.mkdir(parents=True)
        (run / "LATEST").write_text(checkpoint.name)
        (run / "result.json").write_text(json.dumps({"run": name, "sessions": sessions}))
        ledger = ProvenanceLedger(run / "ledger.jsonl")
        ledger.append("note", {})
        ledger.append("note", {})
        save_state(checkpoint / "state.pt", {"done": sessions, "anchor": ledger.anchor()})
    return tmp_path


def test_audit_and_valid_truncated_prefix(job, capsys):
    original = {p: p.read_bytes() for p in job.rglob("*") if p.is_file()}
    assert audit.main([str(job)]) == 0
    assert json.loads(capsys.readouterr().out) == {"runs": 10, "verified": 10, "failed": 0, "verified_entries": 30}
    assert {p: p.read_bytes() for p in job.rglob("*") if p.is_file()} == original
    ledger = job / "runs" / "F-U1-s0" / "ledger.jsonl"
    ledger.write_bytes(b"".join(ledger.read_bytes().splitlines(keepends=True)[:-1]))
    assert verify(ledger).ok
    assert audit.main([str(job)]) == 1
    assert json.loads(capsys.readouterr().out) == {"runs": 10, "verified": 9, "failed": 1, "verified_entries": 27}


@pytest.mark.parametrize("damage", ["missing_anchor", "other_id", "other_seq", "old_checkpoint", "cut_sessions"])
def test_requires_final_checkpoint_and_complete_anchor(job, damage):
    run = job / "runs" / "F-U1-s0"
    path = run / "ckpt-036" / "state.pt"
    anchor = audit.checkpoint_anchor(path)
    if damage == "old_checkpoint":
        (run / "LATEST").write_text("ckpt-035")
    elif damage == "cut_sessions":
        result = json.loads((run / "result.json").read_bytes())
        result["sessions"].pop()
        (run / "result.json").write_text(json.dumps(result))
    elif damage == "missing_anchor":
        save_state(path, {"rows": [{"anchor": anchor}], "done": []})
    else:
        anchor.update({"ledger_id": "other"} if damage == "other_id" else {"seq": 1})
        save_state(path, {"done": [], "anchor": anchor})
    assert audit.audit(job)["failed"] == 1


def test_incomplete_job_refused_before_checkpoint_read(job, monkeypatch, capsys):
    (job / "DONE").unlink()
    monkeypatch.setattr(audit, "checkpoint_anchor", lambda path: pytest.fail("opened an unfinished job"))
    assert audit.main([str(job)]) == 1
    assert "error" in json.loads(capsys.readouterr().out)
