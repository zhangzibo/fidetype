"""Tests for tools/session/claims.py (no real jobs; temp state file)."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claims  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    p = tmp_path / "claims.json"
    monkeypatch.setenv("FIDETYPE_CLAIMS", str(p))
    monkeypatch.setenv("FIDETYPE_CPU_BUDGET", "12")
    monkeypatch.setattr(claims, "ram_gb", lambda: (40.0, 64.0))
    return p


def run(*a):
    return claims.main(list(a))


def test_cpu_budget_refuses_overbooking(env, capsys):
    assert run("cpu", "--owner", "claude", "--threads", "8", "--hours", "1") == 0
    assert run("cpu", "--owner", "codex", "--threads", "8", "--hours", "1") == 3
    assert run("cpu", "--owner", "codex", "--threads", "4", "--hours", "1") == 0
    assert run("cpu", "--owner", "codex", "--threads", "1", "--hours", "1") == 3


def test_release_frees_capacity_and_checks_owner(env, capsys):
    run("cpu", "--owner", "claude", "--threads", "12", "--hours", "1")
    cid = capsys.readouterr().out.strip()
    assert run("release", cid, "--owner", "codex") == 3
    assert run("release", cid, "--owner", "claude") == 0
    assert run("cpu", "--owner", "codex", "--threads", "12", "--hours", "1") == 0


def test_task_claim_blocks_other_owner_and_renews_same(env, capsys):
    assert run("task", "F7.2.9", "--owner", "claude", "--hours", "2") == 0
    first = capsys.readouterr().out.strip()
    assert run("task", "F7.2.9", "--owner", "codex", "--hours", "2") == 3
    assert run("task", "F7.2.9", "--owner", "claude", "--hours", "5") == 0
    assert capsys.readouterr().out.strip() == first
    assert len(json.loads(env.read_text())) == 1


def test_expired_and_dead_pid_claims_are_pruned(env, capsys, monkeypatch):
    run("cpu", "--owner", "claude", "--threads", "12", "--hours", "1", "--pid", str(os.getpid()))
    data = json.loads(env.read_text())
    data[0]["pid"] = 999999  # pretend the job exited
    env.write_text(json.dumps(data))
    monkeypatch.setattr(claims, "pid_alive", lambda pid: pid == os.getpid())
    assert run("cpu", "--owner", "codex", "--threads", "12", "--hours", "1") == 0
    data = json.loads(env.read_text())
    data[0]["expires"] = "2000-01-01T00:00:00Z"
    env.write_text(json.dumps(data))
    assert run("status") == 0
    assert json.loads(env.read_text()) == []


def test_ram_floor_refuses(env, monkeypatch):
    monkeypatch.setattr(claims, "ram_gb", lambda: (18.0, 64.0))  # floor 16 GB
    assert run("cpu", "--owner", "claude", "--threads", "2", "--hours", "1", "--ram-gb", "4") == 3
    assert run("cpu", "--owner", "claude", "--threads", "2", "--hours", "1", "--ram-gb", "1") == 0


@pytest.mark.parametrize("reading", [None, (float("nan"), 64), (48, 32), (40, float("inf")), (0, 0)])
def test_unknown_memory_blocks_new_cpu_only(env, monkeypatch, reading):
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "1") == 0
    existing = json.loads(env.read_text())
    monkeypatch.setattr(claims, "ram_gb", lambda: reading)
    assert run("cpu", "--owner", "codex", "--threads", "1", "--hours", "1") == 3
    assert json.loads(env.read_text()) == existing
    assert run("task", "example", "--owner", "codex", "--hours", "1") == 0
    assert run("release", existing[0]["id"], "--owner", "claude") == 0


def test_attach_cannot_succeed_after_reservation_expires(env):
    assert run("cpu", "--owner", "codex", "--threads", "1", "--hours", "1") == 0
    initial = json.loads(env.read_text())
    cid = initial[0]["id"]
    initial[0]["expires"] = "2000-01-01T00:00:00Z"
    env.write_text(json.dumps(initial))
    assert run("attach", cid, "--owner", "codex", "--pid", str(os.getpid())) == 3
    assert run("renew", cid, "--owner", "codex", "--hours", "1") == 3
    assert run("release", cid, "--owner", "codex") == 0
    assert json.loads(env.read_text()) == []


def test_dead_pid_request_refused(env, monkeypatch):
    monkeypatch.setattr(claims, "pid_alive", lambda pid: False)
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "1", "--pid", "123") == 3


def test_real_pid_alive_self():
    assert claims.pid_alive(os.getpid())
    assert not claims.pid_alive(0)


def test_validation_exit_2(env):
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "nan") == 2
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "1e9") == 2
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "1", "--ram-gb", "-5") == 2
    assert run("cpu", "--owner", "claude", "--threads", "0", "--hours", "1") == 2
    assert run("task", "  ", "--owner", "claude", "--hours", "1") == 2


def test_refused_leaves_state_unchanged(env):
    run("cpu", "--owner", "claude", "--threads", "12", "--hours", "1")
    before = env.read_text()
    assert run("cpu", "--owner", "codex", "--threads", "1", "--hours", "1") == 3
    assert env.read_text() == before


def test_renew_and_attach(env, capsys, monkeypatch):
    run("cpu", "--owner", "claude", "--threads", "2", "--hours", "1")
    cid = capsys.readouterr().out.strip()
    assert run("renew", cid, "--owner", "claude", "--hours", "-1") == 2
    assert run("renew", cid, "--owner", "claude", "--hours", "5") == 0
    monkeypatch.setattr(claims, "pid_alive", lambda pid: pid == 4242)
    assert run("attach", cid, "--owner", "claude", "--pid", "999") == 3
    assert run("attach", cid, "--owner", "claude", "--pid", "4242") == 0
    assert json.loads(env.read_text())[0]["pid"] == 4242


def test_task_ids_normalised(env):
    assert run("task", "f7.2.9 ", "--owner", "claude", "--hours", "1") == 0
    assert run("task", "F7.2.9", "--owner", "codex", "--hours", "1") == 3


def test_corrupt_state_refuses_and_is_moved(env):
    env.write_text("{not json")
    assert run("task", "X", "--owner", "claude", "--hours", "1") == 3
    assert not env.exists()
    assert list(env.parent.glob("claims.json.corrupt-*"))
    assert run("task", "X", "--owner", "claude", "--hours", "1") == 0


def test_recent_ram_is_booked(env, monkeypatch):
    monkeypatch.setattr(claims, "ram_gb", lambda: (30.0, 64.0))  # floor 16 GB
    assert run("cpu", "--owner", "claude", "--threads", "1", "--hours", "1", "--ram-gb", "10") == 0
    assert run("cpu", "--owner", "codex", "--threads", "1", "--hours", "1", "--ram-gb", "10") == 3


def test_os_lock_freed_when_holder_dies(env):
    import subprocess
    import time as _t
    code = ("import sys,time;sys.path.insert(0,%r);import claims,pathlib;"
            "l=claims.Locked(pathlib.Path(%r)).__enter__();print('held',flush=True);time.sleep(60)"
            % (str(Path(claims.__file__).parent), str(env)))
    p = subprocess.Popen([sys.executable, "-I", "-c", code], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "held"
    p.kill()
    p.wait()
    t0 = _t.monotonic()
    assert run("task", "Y", "--owner", "claude", "--hours", "1") == 0
    assert _t.monotonic() - t0 < 5
