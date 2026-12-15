"""GPU queue runner (tools/gpu_queue, P8-08): fake jobs on CPU (tiny scripts that exit with a given code)."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("gpu_queue", ROOT / "tools" / "gpu_queue" / "gpu_queue.py")
gq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gq)

PY = sys.executable

FAKE_JOB = r"""
import sys, time, pathlib
code, sleep = int(sys.argv[1]), float(sys.argv[2])
marker = sys.argv[3] if len(sys.argv) > 3 else ""
time.sleep(sleep)
if marker:
    pathlib.Path(marker).write_text("x", encoding="utf-8")
print("fake job exit", code, flush=True)
sys.exit(code)
"""

FAKE_LAUNCHER = r"""
import subprocess, sys, os
args = sys.argv[1:]
flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0
p = subprocess.Popen([sys.executable, *args], creationflags=flags, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"2026-01-01T00:00:00 launched all pid {p.pid} breakaway=False", flush=True)
"""


@pytest.fixture
def env(tmp_path):
    (tmp_path / "fake_job.py").write_text(FAKE_JOB, encoding="utf-8")
    (tmp_path / "fake_launcher.py").write_text(FAKE_LAUNCHER, encoding="utf-8")
    return tmp_path


def job(tmp, jid, code=0, sleep=0.0, approved=True, done=True, **kw):
    marker = str(tmp / f"{jid}.DONE")
    argv = [PY, str(tmp / "fake_job.py"), str(code), str(sleep)] + ([marker] if done else [])
    j = {"id": jid, "approved": approved, "command": argv, "cwd": str(tmp), "log": str(tmp / f"{jid}.log")}
    if done:
        j["done_marker"] = marker
    j.update(kw)
    return j


class PlentyProbe:
    """Fake disk / RAM readings with plenty of room, so that the resource guards never block these tests."""

    def disk_free_gb(self, path):
        return 1000.0

    def ram_gb(self):
        return 30.0, 32.0


def make(tmp, jobs, repo=None, guard=(), resources=None):
    q = tmp / "queue.json"
    body = {"guard_pid_files": list(guard), "jobs": jobs}
    if resources is not None:
        body["resources"] = resources
    q.write_text(json.dumps(body), encoding="utf-8")
    return lambda: gq.Runner(q, tmp / "state", repo or tmp, PY, out=io.StringIO(), probe=PlentyProbe())


@pytest.mark.skipif(os.name != "nt", reason="requires Windows sharing semantics")
def test_json_retry_on_held_watchdog(tmp_path, capsys):
    import threading

    path = tmp_path / "watchdog.json"
    path.write_bytes(b"{}")
    data = {"low": ["generated"], "count": 2}
    with path.open("rb") as reader:
        release = threading.Timer(0.25, reader.close)
        release.start()
        try:
            gq.write_json(path, data)
        finally:
            release.join()
    expected = (json.dumps(data, indent=2, sort_keys=True) + "\n").replace("\n", os.linesep)
    assert path.read_bytes() == expected.encode("utf-8")
    assert ": retry 1 " in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [path]


def test_terminal_save_recovers_state_and_exit_on_next_tick(env, monkeypatch):
    new = make(env, [job(env, "a", approved=False)])
    runner = new()
    runner.save()
    stale = new()
    state_path = runner.state_dir / "state.json"
    prior = state_path.read_bytes()
    run = runner.state_dir / "runs" / "generated"
    exit_path = run / "exit.json"
    gq.write_json(exit_path, {"code": 0})
    runner.state["current"] = {"id": "a", "run_dir": str(run)}
    runner.jstate("a").update(status=gq.RUNNING, attempts=1)
    error = PermissionError("generated sharing failure")
    original = os.replace

    def held(src, dst):
        if dst in (state_path, exit_path):
            raise error
        original(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", held)
        for path, payload in ((state_path, runner.state), (exit_path, {"code": 5, "source": "process"})):
            with pytest.raises(PermissionError) as caught:
                gq.write_json(path, payload, timeout_s=0)
            assert caught.value is error and gq.read_run_json(path) == payload
    assert state_path.read_bytes() == prior and gq.read_json(exit_path) == {"code": 0}
    # This runner was opened before the failed saves. Refresh while locked.
    assert stale.tick() == 0
    restored = new()
    assert restored.status_of("a") == "data_stop"
    assert restored.jstate("a")["attempts"] == 1 and restored.state["current"] is None
    assert not state_path.with_name("state.json.pending").exists()


@pytest.mark.skipif(os.name != "nt", reason="requires Windows sharing semantics")
def test_pause_precedes_held_telemetry(env, monkeypatch):
    class LowDisk(PlentyProbe):
        def disk_free_gb(self, path):
            return 0

    pause = env / "pause"
    receipt = env / "watchdog.json"
    receipt.write_bytes(b"{}")
    publish = gq.replace_retry

    def observe(src, dest, **kwargs):
        if dest == receipt:
            assert pause.is_file()  # While the independent reader still holds telemetry.
        return publish(src, dest, **kwargs)

    monkeypatch.setattr(gq, "replace_retry", observe)
    with receipt.open("rb") as reader:
        assert gq.watch_once(env, {"pause_file": str(pause)}, LowDisk(), {}, state_dir=env)
        assert pause.is_file() and reader.read() == b"{}"


@pytest.mark.skipif(os.name != "nt", reason="requires Windows sharing semantics and non-child exit code")
@pytest.mark.parametrize("mode", ["foreground", "detached"])
def test_held_supervisor_pid_keeps_watchdog_and_exit(env, monkeypatch, mode):
    from contextlib import ExitStack

    run = env / "run"
    spec = job(env, "generated", code=5, sleep=0.4, done=False, mode=mode, pause_file=str(env / "pause"))
    if mode == "detached":
        spec["command"] = [PY, str(env / "fake_launcher.py"), *spec["command"][1:]]
    gq.write_json(run / "job.json", spec)
    pid_file = run / "sup.json"
    spawn, publish, watch = gq.hidden_popen, gq.replace_retry, gq.start_watchdog
    observers = []
    with ExitStack() as stack:
        def held_launch(*args, **kwargs):
            stack.enter_context(pid_file.open("rb"))
            return spawn(*args, **kwargs)

        def observed_watch(*args):
            stop = watch(*args)
            observers.append(stop)
            return stop

        def observed_replace(src, dest, **kwargs):
            if dest == pid_file and pid_file.exists():
                assert len(observers) == 1 and not observers[0].is_set()
            return publish(src, dest, **kwargs)

        monkeypatch.setattr(gq, "hidden_popen", held_launch)
        monkeypatch.setattr(gq, "start_watchdog", observed_watch)
        monkeypatch.setattr(gq, "replace_retry", observed_replace)
        assert gq.supervise(run) == 0
        assert observers[0].is_set() and "job_pid" in gq.read_run_json(pid_file)
        assert "job_pid" not in gq.read_json(pid_file)
        assert gq.read_run_json(run / "exit.json")["code"] == 5


def wait_end(r: "gq.Runner", timeout=20.0):
    cur = r.state["current"]
    assert cur, "no current job"
    run = Path(cur["run_dir"])
    t0 = time.time()
    while not (run / "exit.json").exists():
        assert time.time() - t0 < timeout, "the job did not end"
        time.sleep(0.05)
    while gq.is_alive(cur["supervisor_pid"], cur["supervisor_ident"]) and time.time() - t0 < timeout:
        time.sleep(0.05)


def status(r, jid):
    return r.status_of(jid)


def actions(tmp):
    p = tmp / "state" / "actions.log"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def test_timeout_s_validation(env, monkeypatch):
    monkeypatch.setattr(gq, "IS_WIN", True)
    for value in [0, -1, True, None, "600", float("nan"), float("inf")]:
        assert gq.validate_queue({"jobs": [job(env, "a", timeout_s=value)]})
    assert not gq.validate_queue({"jobs": [job(env, "a", timeout_s=600)]})
    assert gq.validate_queue({"jobs": [job(env, "a", timeout_s=600, mode="detached")]})


def test_timeout_rejected_on_unsupported_host(env, monkeypatch):
    monkeypatch.setattr(gq, "IS_WIN", False)
    item = job(env, "a")
    assert not gq.validate_queue({"jobs": [item]})
    item.update(timeout_s=600)
    assert any("requires Windows" in error for error in gq.validate_queue({"jobs": [item]}))
    # A saved run spec can reach _supervise directly, bypassing queue validation.
    run = env / "saved"
    gq.write_json(run / "job.json", dict(item, mode="foreground", pause_file=str(env / "cancel")))
    assert gq.main(["_supervise", str(run)]) == 0
    assert gq.read_json(run / "exit.json")["source"] == "bounded-error"
    assert "requires Windows" in Path(item["log"]).read_text()
    assert not Path(item["done_marker"]).exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job supervision")
@pytest.mark.parametrize("end", ["timed_out", "cancelled", "watchdog", "done", "supervisor_lost"])
def test_bounded_job_tree(env, end, monkeypatch):
    # Every level writes its own PID. The grandchild acknowledges real execution before cancellation.
    script = env / "generated tree.py"
    script.write_text("""
import os, pathlib, subprocess, sys, time
depth = int(sys.argv[1])
pending = pathlib.Path(f"pid-{depth}.tmp")
pending.write_text(str(os.getpid()))
pending.replace(f"level-{depth}")
if depth:
    child = subprocess.Popen([sys.executable, "-IB", __file__, str(depth - 1), sys.argv[2]])
    raise SystemExit(child.wait())
print("generated grandchild", flush=True)
time.sleep(0 if sys.argv[2] == "done" else 15)
""", encoding="utf-8")
    cancel = env / "queue-cancel"
    item = job(env, "tree", timeout_s=2 if end == "timed_out" else 10,
               pause_file=str(cancel), done=False)
    item["command"] = [PY, "-IB", str(script), "2", end]
    resources = {"watch_out_disk_floor_gb": 1001} if end == "watchdog" else {}
    new = make(env, [item], resources=resources)
    if end == "supervisor_lost":
        # Keep the native handle for this generated supervisor, so the simulated crash cannot target a reused PID.
        supervisors = []
        popen = gq.hidden_popen

        def observe(*args, **kwargs):
            proc = popen(*args, **kwargs)
            supervisors.append(proc)
            return proc

        monkeypatch.setattr(gq, "hidden_popen", observe)
    r = new()
    r.tick()
    deadline = time.monotonic() + 5
    while not (env / "level-0").exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert (env / "level-0").is_file(), (env / "tree.log").read_text()
    if end == "cancelled":
        cancel.touch()
    elif end == "watchdog":
        r.tick()  # The real backup watchdog writes the cancel marker from the fake low disk reading.
        assert cancel.is_file()
        end = "cancelled"
    run = Path(r.state["current"]["run_dir"])
    assert gq.read_json(run / "job.json")["timeout_s"] == item["timeout_s"]
    pids = [int((env / f"level-{level}").read_text()) for level in range(3)]
    if end == "supervisor_lost":
        supervisor, = supervisors
        supervisor.terminate()
        supervisor.wait(timeout=5)
        deadline = time.monotonic() + 5
        while any(gq.is_alive(pid) for pid in pids) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not (run / "exit.json").exists()
        end = "failed"
    else:
        wait_end(r)
        assert gq.read_json(run / "exit.json")["source"] == ("process" if end == "done" else end)
    assert all(not gq.is_alive(pid) for pid in pids)
    r = new()
    r.tick()
    r.tick()
    assert status(r, "tree") == end
    assert r.jstate("tree")["attempts"] == 1


@pytest.mark.skipif(os.name != "nt", reason="Windows Job supervision")
def test_timeout_with_existing_pause_file_does_not_start(env):
    cancel = env / "cancel"
    cancel.touch()
    new = make(env, [job(env, "a", timeout_s=600, pause_file=str(cancel))])
    r = new()
    r.tick()
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "a") == "cancelled"
    assert not (env / "a.DONE").exists()


def test_exit0_done_then_next_starts(env):
    new = make(env, [job(env, "a", 0), job(env, "b", 0)])
    r = new()
    assert r.tick() == 0 and status(r, "a") == "running"
    wait_end(r)
    r = new()
    r.tick()  # records a as done and starts b
    assert status(r, "a") == "done" and status(r, "b") == "running"
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "b") == "done" and r.state["current"] is None
    assert (env / "a.log").read_text(encoding="utf-8").count("fake job exit 0") == 1
    acts = [a["action"] for a in actions(env)]
    assert acts == ["started", "ended", "started", "ended"]


@pytest.mark.parametrize("code,expect", [(4, "waiting_at_gate"), (2, "refused"), (3, "paused"), (5, "data_stop"),
                                         (7, "killed")])
def test_stop_codes_halt_the_queue_and_never_retry(env, code, expect):
    # automatic restart of 'killed' off here (tests/test_gpu_guards.py covers the restart cap)
    new = make(env, [job(env, "a", code, done=False), job(env, "b", 0)], resources={"max_auto_restarts": 0})
    r = new()
    r.tick()
    wait_end(r)
    for _ in range(3):  # later ticks never retry a and never start b
        r = new()
        r.tick()
    assert status(r, "a") == expect and r.state["jobs"]["a"]["last_exit"] == code
    assert r.state["jobs"]["a"]["attempts"] == 1
    assert status(r, "b") == "pending" and r.state["current"] is None
    halts = [a for a in actions(env) if a["action"] == "halt"]
    assert len(halts) == 1  # logged once, not on every tick


def test_unknown_code_with_fail_marker_is_failed(env):
    fm = env / "FAILED"
    fm.write_text("x", encoding="utf-8")
    new = make(env, [job(env, "a", 1, done=False, fail_marker=str(fm))])
    r = new()
    r.tick()
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "a") == "failed"


def test_exit0_without_done_marker_stops(env):
    j = job(env, "a", 0, done=False)
    j["done_marker"] = str(env / "never")
    new = make(env, [j, job(env, "b", 0)])
    r = new()
    r.tick()
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "a") == "ended_without_done" and status(r, "b") == "pending"


def _wait_for_job_pid(path, timeout=10.0):
    # On Windows an open can race replacement of the initial supervisor record.
    deadline = time.monotonic() + timeout
    while True:
        try:
            record = gq.read_json(path, {})
        except PermissionError:
            if os.name != "nt" or time.monotonic() >= deadline:
                raise
        else:
            if "job_pid" in record:
                return record["job_pid"]
            assert time.monotonic() < deadline, "supervisor did not publish job_pid"
        time.sleep(0.05)


@pytest.mark.skipif(os.name != "nt", reason="Windows supervisor record replacement")
def test_wait_for_job_pid_retries_transient_denial(monkeypatch):
    reads = iter([{}, {"pid": 1}, PermissionError(), {"pid": 1, "job_pid": 2}])

    def read(path, default):
        result = next(reads)
        if isinstance(result, PermissionError):
            raise result
        return result

    monkeypatch.setattr(gq, "read_json", read)
    assert _wait_for_job_pid(Path("sup.json")) == 2


def test_wait_for_job_pid_preserves_denial_at_timeout(monkeypatch):
    def denied(path, default):
        raise PermissionError("simulated denial")

    monkeypatch.setattr(gq, "read_json", denied)
    with pytest.raises(PermissionError, match="simulated denial"):
        _wait_for_job_pid(Path("sup.json"), timeout=0)


def test_killed_job_is_marked_killed_and_not_restarted(env):
    # automatic restart off here (tests/test_gpu_guards.py covers the restart cap)
    new = make(env, [job(env, "a", 0, sleep=30, done=False), job(env, "b", 0)],
               resources={"max_auto_restarts": 0})
    r = new()
    r.tick()
    run = Path(r.state["current"]["run_dir"])
    pid = _wait_for_job_pid(run / "sup.json")
    r = new()
    r.tick()
    assert status(r, "a") == "running"  # still runs: nothing done
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        os.kill(pid, 9)
    wait_end(r)
    for _ in range(2):
        r = new()
        r.tick()
    assert status(r, "a") == "killed" and status(r, "b") == "pending" and r.state["current"] is None
    assert r.state["jobs"]["a"]["attempts"] == 1


def test_supervisor_gone_without_exit_code_is_killed(env):
    new = make(env, [job(env, "a", 0), job(env, "b", 0)], resources={"max_auto_restarts": 0})
    r = new()
    run = env / "state" / "runs" / "a-x"
    run.mkdir(parents=True)
    r.state["current"] = {"id": "a", "run_dir": str(run), "supervisor_pid": 0, "supervisor_ident": None,
                          "started": "t"}
    r.state["jobs"]["a"] = {"status": "running", "attempts": 1}
    r.save()
    r = new()
    r.tick()
    assert status(r, "a") == "killed" and status(r, "b") == "pending"


def test_not_approved_never_runs_and_blocks_later_jobs(env):
    new = make(env, [job(env, "a", 0, approved=False), job(env, "b", 0)])
    for _ in range(2):
        r = new()
        r.tick()
    assert status(r, "a") == "pending" and status(r, "b") == "pending" and r.state["current"] is None
    assert not (env / "a.log").exists() and not (env / "b.log").exists()


def test_guard_pid_file_blocks_a_second_gpu_job(env):
    g = env / "other.pid"
    g.write_text(str(os.getpid()), encoding="utf-8")  # a live process stands for another GPU run
    new = make(env, [job(env, "a", 0)], guard=[str(g)])
    r = new()
    r.tick()
    assert status(r, "a") == "pending" and r.state["current"] is None
    g.write_text("0", encoding="utf-8")
    r = new()
    r.tick()
    assert status(r, "a") == "running"
    wait_end(r)


@pytest.mark.skipif(os.name != "nt", reason="POSIX gives no exit code of a process that is not our child (the "
                    "detached job is the launcher's child); the supervisor then records code None")
def test_detached_launcher_exit_code_is_kept(env):
    j = job(env, "a", 4, sleep=0.5, done=False)
    j["command"] = [PY, str(env / "fake_launcher.py")] + j["command"][1:]
    j["mode"] = "detached"
    new = make(env, [j, job(env, "b", 0)])
    r = new()
    r.tick()
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "a") == "waiting_at_gate" and r.state["jobs"]["a"]["last_exit"] == 4
    assert status(r, "b") == "pending"


def test_requeue_after_gate_relaunches_once(env):
    new = make(env, [job(env, "a", 4, done=False)])
    r = new()
    r.tick()
    wait_end(r)
    r = new()
    r.tick()
    assert status(r, "a") == "waiting_at_gate"
    assert r.requeue("a", "gate file committed") == 0
    assert new().requeue("a", "again") == 2  # pending is not a stop state
    r = new()
    r.tick()
    assert status(r, "a") == "running" and r.state["jobs"]["a"]["attempts"] == 2
    wait_end(r)


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)


def test_gate_files_must_be_committed_and_pushed(env):
    repo = env / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "you@example.com")
    git(repo, "config", "user.name", "test")
    (repo / "README").write_text("x", encoding="utf-8")
    git(repo, "add", "README")
    git(repo, "commit", "-qm", "init")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    gate = "results/selection.json"
    new = make(env, [job(env, "a", 0, gate_files=[gate]), job(env, "b", 0)], repo=repo)
    r = new()
    r.tick()
    wait_end(r)
    (repo / "results").mkdir()
    (repo / gate).write_text("{}", encoding="utf-8")  # written, not committed
    r = new()
    r.tick()
    assert status(r, "a") == "done" and status(r, "b") == "pending"
    git(repo, "add", gate)
    git(repo, "commit", "-qm", "gate")
    r = new()
    r.tick()
    assert status(r, "b") == "pending"  # committed, not on origin/main
    assert "origin/main" in [a for a in actions(env) if a["action"] == "wait"][-1]["why"]
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    r = new()
    r.tick()
    assert status(r, "b") == "running"
    wait_end(r)


def test_dry_run_and_status_change_nothing(env):
    new = make(env, [job(env, "a", 0)])
    r = new()
    assert r.tick(dry_run=True) == 0
    assert "would start a" in r.out.getvalue()
    assert r.status(as_json=True) == 0
    assert not (env / "state" / "state.json").exists() and not (env / "a.log").exists()


def test_lock_blocks_a_second_tick(env):
    new = make(env, [job(env, "a", 0)])
    (env / "state").mkdir()
    (env / "state" / "tick.lock").write_text("1", encoding="utf-8")
    r = new()
    assert r.tick() == 1 and r.state["current"] is None


def test_validate_rejects_bad_queues():
    assert gq.validate_queue({"jobs": []}) == []
    errs = gq.validate_queue({"jobs": [{"id": "a", "approved": "yes", "command": "python x.py", "log": "l"},
                                       {"id": "a", "approved": True, "command": ["x"], "log": "l", "bad": 1}]})
    text = "\n".join(errs)
    assert "approved" in text and "command" in text and "duplicate" in text and "unknown keys" in text


@pytest.mark.parametrize("windows", [True, False])
def test_repo_queue_file_has_expected_host_support(monkeypatch, windows):
    q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(gq, "IS_WIN", windows)
    resume_job = next(i for i, job in enumerate(q["jobs"]) if job["id"] == "p2-67-plan-b-resume-01")
    expected = [] if windows else [f"jobs[{resume_job}]: 'timeout_s' requires Windows Job supervision"]
    assert gq.validate_queue(q) == expected


def test_start_writes_viewer_json_once_for_the_live_viewer(env):
    jf = env / "derived" / "fakejob"
    jf.mkdir(parents=True)
    new = make(env, [job(env, "a", 0, sleep=0.3, pid_file=str(jf / "run.pid"), note="fake job")])
    r = new()
    r.tick()
    cur = r.state["current"]
    vj = Path(cur["run_dir"]) / "viewer.json"
    d = json.loads(vj.read_text(encoding="utf-8"))
    assert d["schema"] == 1 and d["source"] == "gpu-queue" and d["name"] == "a" and d["kind"] == "queue"
    assert d["supervisor_pid"] == cur["supervisor_pid"] and d["supervisor_ident"] == cur["supervisor_ident"]
    assert Path(d["job_folder"]) == jf and Path(d["log"]) == env / "a.log" and d["note"] == "fake job"
    assert not list(vj.parent.glob("viewer.json.*.tmp"))
    wait_end(r)
    assert not gq.write_once_json(vj, {"x": 1})  # written once: never replaced
    assert json.loads(vj.read_text(encoding="utf-8"))["name"] == "a"
    r = new()
    r.tick()
    assert status(r, "a") == "done"
