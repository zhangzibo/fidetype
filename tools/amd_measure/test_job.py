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
    monkeypatch.setattr(j, "admitted", lambda *_: q.DEFAULT_RESOURCES)
    mock = SimpleNamespace(check_start_resources=lambda *a, **k: fault == "disk",
                           PROBE=SimpleNamespace(ram_gb=lambda: (16, 32)), ram_floor=q.ram_floor)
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


@pytest.mark.parametrize("kind", ["graph", "bf16"])
@pytest.mark.parametrize("fault", ["none", "uncommitted", "pid", "memory", "deferred", "unapproved", "timeout",
                                   "both", "order", "stale", "predecessor", "other", "old_attempt"])
def test_private_order(monkeypatch, tmp_path, kind, fault):
    import copy
    monkeypatch.setitem(q.validate_queue.__globals__, "IS_WIN", True)
    base = dict(jobs=[dict(j.job("graph", "b" * 64), id="previous", approved=True),
                      dict(j.job("graph", "c" * 64), id="p15-62")],
                guard_pid_files=["prior.pid"], resources=dict(start_ram_floor_gb=8))
    state = {"jobs": {"previous": {"status": "done"}}}
    local = copy.deepcopy(base)
    pair = [dict(j.job(k, PIN), approved=k == kind) for k in ("graph", "bf16")]
    local["jobs"][1:1] = pair
    state["jobs"][pair[0]["id"]] = dict(status="done", last_exit=0, attempts=1)
    monkeypatch.setattr(Path, "expanduser", lambda path: tmp_path / path.name)
    (tmp_path / "DONE").touch()
    stub = SimpleNamespace(validate_queue=q.validate_queue, read_json=lambda _: local,
                           git_committed=lambda *_: (fault != "uncommitted", ""))
    if fault == "pid":
        local["guard_pid_files"].clear()
    if fault == "memory":
        local["resources"]["start_ram_floor_gb"] = 1
    if fault == "deferred":
        local["jobs"][-1]["approved"] = True
    if fault == "unapproved":
        pair[1 if kind == "bf16" else 0]["approved"] = False
    if fault == "timeout":
        pair[1]["timeout_s"] += 1
    if fault == "both":
        for row in pair:
            row["approved"] = True
    if fault == "order":
        local["jobs"][1:3] = reversed(pair)
    if fault == "stale":
        pair[0]["command"][-1] = "d" * 64
    if fault == "predecessor":
        state["jobs"]["previous"]["status"] = "pending"
    if fault == "other":
        local["jobs"].append(dict(pair[0], id="unexpected"))
    if fault == "old_attempt":
        state["jobs"]["p15-62"] = dict(status="failed", attempts=1)
    if fault == "none":
        assert j.probe_queue(stub, base, j.job(kind, PIN), state) == local
    else:
        with pytest.raises(ValueError):
            j.probe_queue(stub, base, j.job(kind, PIN), state)


@pytest.mark.parametrize("fault", ["missing_done", "failed", "retried", "running", "false_exit"])
def test_bf16_requires_finished_graph(monkeypatch, tmp_path, fault):
    monkeypatch.setitem(q.validate_queue.__globals__, "IS_WIN", True)
    base = dict(jobs=[dict(j.job("graph", "c" * 64), id="p15-62")])
    graph = j.job("graph", PIN)
    bf16 = j.job("bf16", PIN)
    local = dict(jobs=[graph, dict(bf16, approved=True), *base["jobs"]])
    earlier = dict(status="done", attempts=1, last_exit=0)
    if fault == "retried":
        earlier["attempts"] = 2
    if fault == "false_exit":
        earlier["last_exit"] = False
    if fault in ("running", "failed"):
        earlier["status"] = fault
    monkeypatch.setattr(Path, "expanduser", lambda path: tmp_path / path.name)
    if fault != "missing_done":
        (tmp_path / "DONE").touch()
    stub = SimpleNamespace(validate_queue=q.validate_queue, read_json=lambda _: local,
                           git_committed=lambda *_: (True, ""))
    with pytest.raises(ValueError):
        j.probe_queue(stub, base, bf16, {"jobs": {graph["id"]: earlier}})


@pytest.mark.parametrize("alternate", ["amd-graph-", "amd-bf16-"])
def test_changed_pin_cannot_restart(monkeypatch, alternate):
    monkeypatch.setitem(q.validate_queue.__globals__, "IS_WIN", True)
    base = dict(jobs=[dict(j.job("graph", "c" * 64), id="p15-62")])
    graph = j.job("graph", PIN)
    local = dict(jobs=[dict(graph, approved=True), j.job("bf16", PIN), *base["jobs"]])
    state = {"jobs": {alternate + "0" * 12: {"attempts": 1, "status": "failed"}}}
    stub = SimpleNamespace(validate_queue=q.validate_queue, read_json=lambda _: local,
                           git_committed=lambda *_: (True, ""))
    with pytest.raises(ValueError):
        j.probe_queue(stub, base, graph, state)


def test_dispatch_binds_actual_queue_and_process(monkeypatch):
    current = dict(supervisor_pid=12, supervisor_ident=22, run_dir="fixture")
    config = dict(guard_pid_files=["prior.pid"], jobs=[j.job("graph", PIN)])
    mock = SimpleNamespace(is_alive=lambda *_: True, proc_identity=lambda _: 15)
    monkeypatch.setattr(j, "parent_pid", lambda _: 9)
    proof = j.dispatch_receipt(mock, config, current, 9)
    assert proof == j.dispatch_receipt(mock, config, current, 9)
    assert proof != j.dispatch_receipt(mock, dict(config, guard_pid_files=[]), current, 9)
    assert proof != j.dispatch_receipt(mock, config, dict(current, run_dir="other"), 9)
    with pytest.raises(ValueError):
        j.dispatch_receipt(mock, config, current, 10)


@pytest.mark.parametrize("reading", [None, (), (float("nan"), 32), (12, float("inf")), (True, 32),
                                      (-1, 32), (33, 32), (0, 0), (0.01, 31.16), (7.99, 32), (15, 64)])
def test_refuse_missing_invalid_or_low_memory(reading):
    stub = SimpleNamespace(PROBE=SimpleNamespace(ram_gb=lambda: reading), ram_floor=q.ram_floor)
    assert j.memory_stop_reason(stub, q.DEFAULT_RESOURCES)


def test_stricter_floor_and_inclusive_boundary():
    stub = SimpleNamespace(PROBE=SimpleNamespace(ram_gb=lambda: (8, 32)), ram_floor=q.ram_floor)
    assert j.memory_stop_reason(stub, q.DEFAULT_RESOURCES) is None
    for field in ("start_ram_floor_gb", "watch_ram_floor_gb"):
        assert j.memory_stop_reason(stub, dict(q.DEFAULT_RESOURCES, **{field: 9}))


@pytest.mark.parametrize("kind", ["graph", "bf16"])
@pytest.mark.parametrize("fault", ["low", "missing", "exception"])
def test_one_bad_sample_latches_until_exit(tmp_path, monkeypatch, capsys, kind, fault):
    output = tmp_path / "fresh"
    item = dict(j.job(kind, PIN), output_dir=str(output), pause_file=str(tmp_path / "pause"))
    monkeypatch.setattr(j, "job", lambda *_: item)
    monkeypatch.setattr(j, "admitted", lambda *_: q.DEFAULT_RESOURCES)
    monkeypatch.setattr(j, "manifest", lambda *_: PIN)
    calls = []
    monkeypatch.setattr(j, "claim", lambda op, *args: calls.append(op) or "1234abcd")
    healthy = True

    def memory():
        if healthy:
            return 16, 32
        if fault == "exception":
            raise OSError("private detail")
        return None if fault == "missing" else (0.01, 31.16)

    stub = SimpleNamespace(check_start_resources=lambda *_a, **_kw: [], ram_floor=q.ram_floor,
                           PROBE=SimpleNamespace(ram_gb=memory))

    def simulate(_kind, _out, _pin, left):
        nonlocal healthy
        assert left() > 0
        healthy = False
        assert left() == 0
        healthy = True
        assert left() == 0
        return False

    assert j.supervise(stub, kind, PIN, dict, simulate) == 5
    assert calls == ["cpu", "release"]
    assert not (output / "DONE").exists()
    err = capsys.readouterr().err
    assert "AMD probe stopped" in err and "private detail" not in err


@pytest.mark.parametrize("bad", [(33, 32), (float("nan"), 32), (16, 0), None, (8, True)])
def test_invalid_second_sample_blocks_actual_queue_gate(tmp_path, monkeypatch, bad):
    output = tmp_path / "fresh"
    item = dict(j.job("graph", PIN), output_dir=str(output), pause_file=str(tmp_path / "pause"))
    monkeypatch.setattr(j, "job", lambda *_: item)
    monkeypatch.setattr(j, "admitted", lambda *_: q.DEFAULT_RESOURCES)
    values = iter([(16, 32), bad, (16, 32)])
    fake = SimpleNamespace(disk_free_gb=lambda _: 1000, ram_gb=lambda: next(values))
    monkeypatch.setattr(q, "PROBE", fake)
    monkeypatch.setattr(j, "claim", lambda *_: pytest.fail("unexpected reservation"))
    with pytest.raises(ValueError):
        j.supervise(q, "graph", PIN, dict, lambda *_: pytest.fail("unexpected worker"))
    assert not output.exists()
    assert next(values) == (16, 32)
