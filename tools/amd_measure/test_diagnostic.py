"""Synthetic admission and durable marker checks. No device, dataset or live queue."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import runpy
from types import SimpleNamespace as NS

import pytest


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


j = load("job")
w = load("worker")
q = NS(**runpy.run_path(str(j.ROOT / j.SUPERVISOR)))
PIN = "a" * 64


def test_diagnostic_separate_and_bounded():
    row = j.job("tiny", j.manifest("tiny", None))
    assert row["timeout_s"] == 300 and row["mode"] == "foreground"
    assert not row["approved"] and not row["auto_restart"]
    assert row["id"] == j.job("tiny", PIN)["id"] == j.TINY_ID
    assert j.queue_path(row) != j.LOCAL_QUEUE
    assert row["command"][-2] == "tiny"
    assert "tools/amd_measure/tiny_gru.py" in row["gate_files"]
    assert "tools/amd_measure/recovery.md" in row["gate_files"]
    assert "experiments/2026-11-28-training-speed-bench/config.json" in row["gate_files"]
    with pytest.raises(ValueError):
        j.manifest("tiny", {"items": 1})


@pytest.mark.parametrize("fault", [None, "prior", "bf16", "enabled", "stale", "retry", "guard",
                                   "deferred", "reordered", "timeout", "approval", "extra"])
def test_recovery_preserves_private_pair(monkeypatch, fault):
    monkeypatch.setitem(q.validate_queue.__globals__, "IS_WIN", True)
    row = j.job("tiny", j.manifest("tiny", None))
    graph, bf16 = (j.job(kind, PIN) for kind in j.KINDS)
    base = dict(jobs=[dict(graph, id="p15-62")], guard_pid_files=["existing.pid"])
    original = deepcopy(base)
    original["jobs"][:0] = [graph, bf16]
    state = dict(jobs={graph["id"]: dict(status="failed", attempts=1, last_exit=None)})
    proposed = deepcopy(original)
    proposed["jobs"].insert(0, dict(row, approved=True))
    fake = NS(validate_queue=q.validate_queue, git_committed=lambda *_: (True, ""),
              read_json={j.LOCAL_QUEUE: original, j.queue_path(row): proposed}.__getitem__)
    if fault == "prior":
        state["jobs"][graph["id"]]["status"] = "done"
    if fault == "bf16":
        state["jobs"][bf16["id"]] = dict(status="pending")
    if fault == "enabled":
        graph["approved"] = True
    if fault == "stale":
        row["command"][-1] = PIN
    if fault == "retry":
        state["jobs"][graph["id"]]["attempts"] = 2
    if fault == "guard":
        proposed["guard_pid_files"].clear()
    if fault == "deferred":
        proposed["jobs"][-1]["approved"] = True
    if fault == "reordered":
        proposed["jobs"][:2] = reversed(proposed["jobs"][:2])
    if fault == "timeout":
        proposed["jobs"][0]["timeout_s"] = 301
    if fault == "approval":
        proposed["jobs"][0]["approved"] = False
    if fault == "extra":
        state["jobs"]["amd-tiny-other"] = dict(status="failed")
    if fault:
        with pytest.raises(ValueError):
            j.probe_queue(fake, base, row, state)
    else:
        assert j.probe_queue(fake, base, row, state) == proposed


@pytest.mark.parametrize("free,floor,ok", [(16, 8, True), (15.99, 8, False), (16, 17, False),
                                          (float("nan"), 8, False), (40, 8, False)])
def test_diagnostic_gib(free, floor, ok):
    fake = NS(PROBE=NS(ram_gb=lambda: (free, 31)), ram_floor=q.ram_floor)
    cfg = dict(q.DEFAULT_RESOURCES, watch_ram_floor_gb=floor)
    if ok:
        j.diagnostic_ram(fake, cfg)
    else:
        with pytest.raises(ValueError):
            j.diagnostic_ram(fake, cfg)


@pytest.mark.parametrize("fault", [None, "skip", "duplicate", "exception", "stop", "manifest",
                                   "tamper", "false", "stale"])
def test_durable_receipts(tmp_path, monkeypatch, fault):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    out = tmp_path / "bci-data/derived/amd-tiny-v1"
    folder = out / "worker"
    out.mkdir(parents=True)
    (out / "manifest.sha256").write_bytes(("b"*64 if fault == "stale" else PIN).encode())
    for key in w.MASKS + w.THREADS:
        monkeypatch.setenv(key, "-1" if key in w.MASKS else "1")

    def run(stage):
        for name in w.TINY_STAGES[1:]:
            if fault == "skip" and name == "device":
                continue
            with stage(name):
                assert (folder / (name + ".start")).is_file()
                assert not (folder / (name + ".end")).exists()
                if fault == "exception" and name == "capture":
                    raise RuntimeError("discard")
            if fault == "duplicate":
                with stage(name):
                    pass
        return fault != "false"

    def exchange(job, request, remaining):
        raw = w._perform(request, remaining)
        if fault == "tamper":
            (folder / "eager.end").write_bytes(b"wrong")
        if fault == "manifest":
            return w._encode(dict(request, status="complete", manifest="b"*64))
        return raw

    monkeypatch.setattr(w, "_job", lambda _: object())
    monkeypatch.setattr(w, "_load", lambda _: NS(run=run))
    monkeypatch.setattr(w, "_exchange", exchange)
    args = ("tiny", out, PIN, lambda: 0 if fault == "stop" else 290)
    if fault:
        with pytest.raises((ValueError, RuntimeError, w.Stopped)):
            w.run_tiny(*args)
        assert not (folder / "result.json").exists()
        if fault == "exception":
            assert (folder / "capture.start").exists()
            assert not (folder / "capture.end").exists()
    else:
        assert w.run_tiny(*args)
        assert len(list(folder.iterdir())) == 15
        assert w._decode((folder / "result.json").read_bytes()) == dict(
            phase="tiny", status="complete", manifest=PIN)
        with pytest.raises(FileExistsError):
            w.run_tiny(*args)


@pytest.mark.parametrize("change", [None, "id", "run_dir", "supervisor_pid", "supervisor_ident", "started"])
def test_watchdog_tick_preserves_run_identity(change):
    initial = dict(id=j.TINY_ID, run_dir="synthetic", supervisor_pid=77, supervisor_ident=8, started="T")
    current = dict(initial, watch={"ram_low": 0})
    if change:
        current[change] = "changed"
    result = dict(status="running", attempts=1)
    state = dict(current=current, jobs={j.TINY_ID: result})

    def finish(act):
        assert act
        state["current"] = None
        result.update(status="done", last_exit=0)

    runner = NS(load_state=lambda: state, check_current=finish)
    if change:
        with pytest.raises(ValueError):
            j.reconcile_tiny(runner, initial)
        assert result["status"] == "running"
    else:
        j.reconcile_tiny(runner, initial)
        assert result["status"] == "done"
        j.reconcile_tiny(runner, initial)  # Another tick already collected this exit.
        result["last_exit"] = None
        with pytest.raises(ValueError):
            j.reconcile_tiny(runner, initial)
