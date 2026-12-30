"""CPU-only admission and queue contract tests. No active queue, data or subprocesses."""
import importlib.util
import os
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("amd_job", Path(__file__).with_name("job.py"))
j = importlib.util.module_from_spec(spec)
spec.loader.exec_module(j)
q = SimpleNamespace(**runpy.run_path(str(j.ROOT / j.SUPERVISOR)))
PIN = "a" * 64


@pytest.mark.parametrize("kind", j.KINDS)
def test_template(kind, monkeypatch):
    monkeypatch.setitem(q.validate_queue.__globals__, "IS_WIN", True)
    row = j.job(kind, PIN)
    assert q.validate_queue({"jobs": [row]}) == []
    assert not row["approved"] and not row["auto_restart"]
    assert row["timeout_s"] == 3300 and row["command"][-2:] == [kind, PIN]
    assert Path(row["command"][0]) == j.ROOT / ".venv/Scripts/python.exe"
    assert row["mode"] == "foreground" and len(row["gate_files"]) == len(set(row["gate_files"]))
    assert j.manifest(kind, {"items": 44}) != j.manifest(kind, {"items": 43})


def test_no_manually_started_payload(monkeypatch):
    monkeypatch.setattr(j, "in_job", lambda: False)
    with pytest.raises(ValueError):
        j.admitted(None, j.job("graph", PIN))


@pytest.mark.parametrize("fault", ["none", "prior", "retry", "interpreter", "wrong_job", "supervisor",
                                   "changed_command", "timeout", "path", "dead", "missing_identity",
                                   "redirect", "wrong_parent", "reused", "orphan", "old_only",
                                   "pending_smoke", "retried_smoke", "false_exit", "bool_attempts"])
def test_receipts(fault, monkeypatch):
    row = j.job("graph", PIN)
    state = dict(current=dict(id=row["id"], supervisor_pid=5, supervisor_ident=4),
                 jobs={"p2-18-30dec26a": dict(status="done", attempts=1, last_exit=0),
                       "p2-18-92bdb1e1": dict(status="failed", attempts=1, last_exit=None),
                       row["id"]: dict(attempts=1)})
    spec = dict(row, cwd=str(j.ROOT), state_dir=str(j.STATE))
    for k in ("log", "pause_file", "output_dir"):
        spec[k] = str(Path(spec[k]).expanduser())
    sup = dict(pid=5, job_pid=os.getpid(), job_ident=9)
    if fault in ("redirect", "orphan"):
        sup["pid"] = 7
        sup["job_pid"] = os.getppid()
    parents = {sup["job_pid"]: 0 if fault == "wrong_parent" else sup["pid"],
               7: 1 if fault == "orphan" else 5}
    monkeypatch.setattr(j, "parent_pid", parents.get)
    mock = SimpleNamespace(is_alive=lambda pid, ident: fault != "dead",
                           proc_identity=lambda pid: 11 if fault == "reused" else 4 if pid == 5 else 6)
    if fault in ("none", "redirect"):
        j.ownership(mock, row, state, spec, sup)
        return
    if fault == "old_only":
        state["jobs"]["p2-18-92bdb1e1"] = state["jobs"].pop("p2-18-30dec26a")
    if fault == "pending_smoke":
        state["jobs"][j.SMOKE]["status"] = "running"
    if fault == "retried_smoke":
        state["jobs"][j.SMOKE]["attempts"] = 2
    if fault == "false_exit":
        state["jobs"][j.SMOKE]["last_exit"] = False
    if fault == "bool_attempts":
        state["jobs"][j.SMOKE]["attempts"] = True
    if fault == "prior":
        state["jobs"][j.SMOKE]["last_exit"] = 5
    if fault == "retry":
        state["jobs"][row["id"]]["attempts"] += 1
    if fault == "interpreter":
        sup["job_pid"] = -1
    if fault == "wrong_job":
        state["current"]["id"] = "other"
    if fault == "supervisor":
        sup["pid"] += 1
    if fault == "changed_command":
        spec["command"] = row["command"][:-1] + ["b" * 64]
    if fault == "timeout":
        spec["timeout_s"] += 1
    if fault == "path":
        spec["output_dir"] = "other"
    if fault == "missing_identity":
        sup["job_ident"] = None
    with pytest.raises(ValueError):
        j.ownership(mock, row, state, spec, sup)


@pytest.mark.parametrize("fault", ["none", "prior_output", "disk", "cpu", "changed", "drift", "stop",
                                   "failed", "exception", "release"])
def test_supervision(tmp_path, monkeypatch, fault):
    output = tmp_path / "fresh"
    stop = tmp_path / "STOP"
    if fault == "prior_output":
        output.mkdir()
    row = dict(j.job("bf16", PIN), output_dir=str(output), pause_file=str(stop))
    monkeypatch.setattr(j, "job", lambda *_: row)
    monkeypatch.setattr(j, "admitted", lambda *_: {})
    mock = SimpleNamespace(check_start_resources=lambda *a, **k: fault == "disk", PROBE=None)
    values = iter(["changed" if fault == "changed" else PIN, "drift" if fault == "drift" else PIN])
    monkeypatch.setattr(j, "manifest", lambda *_: next(values))
    calls = []

    def claim(op, *args):
        calls.append(op)
        if op == fault:
            raise OSError("reservation failed")
        return "a1234567"

    def run(kind, out, pin, left):
        assert kind == "bf16" and out == output and pin == PIN and 0 < left() < 3300
        calls.append("worker")
        if fault == "stop":
            stop.touch()
            assert left() == 0
        if fault == "exception":
            raise RuntimeError("worker failure")
        return fault != "failed"

    monkeypatch.setattr(j, "claim", claim)
    if fault in ("none", "failed"):
        assert j.supervise(mock, "bf16", PIN, dict, run) == (0 if fault == "none" else 5)
    else:
        with pytest.raises((ValueError, OSError, RuntimeError)):
            j.supervise(mock, "bf16", PIN, dict, run)
    assert (output / "DONE").exists() == (fault == "none")
    if fault in ("prior_output", "disk"):
        assert not calls
    elif fault == "cpu":
        assert calls == ["cpu"]
    elif fault == "changed":
        assert calls == ["cpu", "release"]
    else:
        assert calls == ["cpu", "worker", "release"]
