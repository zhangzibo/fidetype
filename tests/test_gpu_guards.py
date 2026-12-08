"""GPU queue resource guards (tools/gpu_queue): start checks, watchdog pause requests, checkpoint pruning, log
rotation and the restart cap. CPU only; disk and RAM readings come from a fake probe (one test uses the real disk
with an impossible floor, so that the supervisor's own watchdog thread requests the pause)."""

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
_spec = importlib.util.spec_from_file_location("gpu_queue_g", ROOT / "tools" / "gpu_queue" / "gpu_queue.py")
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
sys.exit(code)
"""

# Polls for its pause file like the E2-pattern runners; ends by itself after 30 s (no test kills a process).
PAUSABLE_JOB = r"""
import sys, time, pathlib
pause = pathlib.Path(sys.argv[1])
if len(sys.argv) == 3:
    import os
    time.sleep(0.05)  # Model a worker publishing its PID after initialization, beyond a Windows clock tick.
    pathlib.Path(sys.argv[2]).write_text(str(os.getpid()))
t0 = time.time()
while time.time() - t0 < 30:
    if pause.exists():
        print("pause / stop: exit", flush=True)
        sys.exit(3)
    time.sleep(0.1)
sys.exit(0)
"""


class FakeProbe:
    """Disk free space per drive key ('out' or 'sys') and RAM (available, total), in GB."""

    def __init__(self, out=1000.0, sys_=1000.0, ram=(30.0, 32.0), sys_root=None):
        self.out, self.sys, self.ram = out, sys_, ram
        self.sys_root = sys_root

    def disk_free_gb(self, path):
        if self.sys_root is not None and Path(path) == Path(self.sys_root):
            return self.sys
        return self.out

    def ram_gb(self):
        return self.ram


@pytest.fixture
def env(tmp_path):
    (tmp_path / "fake_job.py").write_text(FAKE_JOB, encoding="utf-8")
    (tmp_path / "pausable.py").write_text(PAUSABLE_JOB, encoding="utf-8")
    (tmp_path / "sysdrive").mkdir()
    (tmp_path / "out").mkdir()
    return tmp_path


def job(tmp, jid, code=0, done=True, **kw):
    marker = str(tmp / "out" / f"{jid}.DONE")
    argv = [PY, str(tmp / "fake_job.py"), str(code), "0"] + ([marker] if done else [])
    j = {"id": jid, "approved": True, "command": argv, "cwd": str(tmp), "log": str(tmp / f"{jid}.log"),
         "output_dir": str(tmp / "out")}
    if done:
        j["done_marker"] = marker
    j.update(kw)
    return j


def make(tmp, jobs, probe, guard=(), **res):
    q = tmp / "queue.json"
    resources = {"system_drive": str(tmp / "sysdrive"), **res}
    q.write_text(json.dumps({"guard_pid_files": list(guard), "resources": resources, "jobs": jobs}),
                 encoding="utf-8")
    probe.sys_root = tmp / "sysdrive"
    return lambda: gq.Runner(q, tmp / "state", tmp, PY, out=io.StringIO(), probe=probe)


def status_lines(tmp):
    p = tmp / "state" / "status.log"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def actions(tmp):
    p = tmp / "state" / "actions.log"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def wait_end(r, timeout=20.0):
    cur = r.state["current"]
    run = Path(cur["run_dir"])
    t0 = time.time()
    while not (run / "exit.json").exists():
        assert time.time() - t0 < timeout, "the job did not end"
        time.sleep(0.05)
    while gq.is_alive(cur["supervisor_pid"], cur["supervisor_ident"]) and time.time() - t0 < timeout:
        time.sleep(0.05)


# ---------------------------------------------------------------------------------------------------------------
# Start checks
# ---------------------------------------------------------------------------------------------------------------

def test_defaults_are_the_agreed_values():
    d = gq.DEFAULT_RESOURCES
    assert (d["start_out_disk_floor_gb"], d["start_system_disk_floor_gb"]) == (150, 100)
    assert (d["start_ram_floor_gb"], d["start_ram_floor_frac"]) == (8, 0.25)
    assert (d["watch_out_disk_floor_gb"], d["watch_system_disk_floor_gb"]) == (75, 50)
    assert d["watch_interval_s"] == 60 and d["max_auto_restarts"] == 1
    assert (d["log_max_mb"], d["log_backups"]) == (100, 5)
    assert gq.DEFAULT_PRUNE["keep_last"] == 3 and gq.DEFAULT_PRUNE["dry_run"] is True
    assert gq.DEFAULT_PRUNE["enabled"] is False
    q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
    for k, v in q["resources"].items():
        assert d[k] == v, k  # the repo queue file states the defaults


@pytest.mark.parametrize("probe,code", [
    (FakeProbe(out=149.9), "output disk"),
    (FakeProbe(sys_=99.9), "system disk"),
    (FakeProbe(ram=(7.9, 31.2)), "available RAM"),        # floor = max(8, 7.8) = 8
    (FakeProbe(ram=(15.9, 64.0)), "available RAM"),       # floor = max(8, 16) = 16
    (FakeProbe(ram=None), "cannot read the available RAM"),
    (FakeProbe(out=None), "cannot read the free space"),
])
def test_start_check_blocks_and_writes_status_line(env, probe, code):
    new = make(env, [job(env, "a")], probe)
    r = new()
    assert r.tick() == 0
    assert r.status_of("a") == "pending" and r.state["current"] is None
    assert not (env / "a.log").exists()  # never launched
    lines = status_lines(env)
    assert len(lines) == 1 and " BLOCKED a: " in lines[0] and code in lines[0]
    assert [a["action"] for a in actions(env)] == ["wait"] and code in actions(env)[0]["why"]


def test_start_checks_pass_at_the_floors(env):
    probe = FakeProbe(out=150.0, sys_=100.0, ram=(16.0, 64.0))
    r = make(env, [job(env, "a")], probe)()
    assert r.tick(dry_run=True) == 0
    assert "would start a" in r.out.getvalue()


@pytest.fixture
def macos_probe(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    probe = gq.Probe()
    monkeypatch.setattr(probe, "disk_free_gb", lambda path: 1000.0)

    def install(snapshot, memsize):
        def read(argv, *, timeout, stderr):
            assert timeout > 0
            if argv == ["/usr/bin/vm_stat"]:
                return snapshot
            assert argv == ["/usr/sbin/sysctl", "-n", "hw.memsize"]
            if isinstance(memsize, Exception):
                raise memsize
            return memsize
        monkeypatch.setattr(subprocess, "check_output", read)
        return probe
    return install


@pytest.mark.parametrize("page_size,total_gib,available_gib,admit", [
    (4096, 16, 8, True), (4096, 16, 7, False),
    (16384, 64, 16, True), (16384, 64, 15, False),
])
def test_macos_ram_admission(env, macos_probe, page_size, total_gib, available_gib, admit):
    pages = available_gib * gq.GIB // page_size
    snapshot = (f"Mach Virtual Memory Statistics: (page size of {page_size} bytes)\n"
                f"Pages free:       1.\nPages active: 1000000.\nPages inactive: {pages - 1}.\n"
                "Pages speculative: 40000.\nPages purgeable: 30000.\n").encode()
    probe = macos_probe(snapshot, f"{total_gib * gq.GIB}\n".encode())
    assert probe.ram_gb() == (available_gib, total_gib)
    runner = make(env, [job(env, "a")], probe)()
    assert runner.tick(dry_run=True) == 0
    assert ("would start a" if admit else "available RAM is") in runner.out.getvalue()


@pytest.mark.parametrize("counts,memsize", [
    (b"Pages inactive: 0.\n", b"4096"),
    (b"Pages free: 1.\nPages inactive: 2.\n", b"4096"),
    (b"Pages free: 0.\nPages inactive: 0.\n", b"unknown"),
    (b"Pages free: 0.\nPages inactive: 0.\n", subprocess.TimeoutExpired("sysctl", 3)),
])
def test_unreadable_macos_ram_blocks_start(env, macos_probe, counts, memsize):
    probe = macos_probe(b"Mach Virtual Memory Statistics: (page size of 4096 bytes)\n" + counts, memsize)
    runner = make(env, [job(env, "a")], probe)()
    assert runner.tick(dry_run=True) == 0
    assert "cannot read the available RAM" in runner.out.getvalue()


def test_blocked_reason_logged_once_although_numbers_change(env):
    probe = FakeProbe(out=120.0)
    new = make(env, [job(env, "a")], probe)
    new().tick()
    probe.out = 110.0
    new().tick()
    assert len(status_lines(env)) == 1
    probe.out, probe.ram = 110.0, (2.0, 32.0)  # a new reason: logged again
    new().tick()
    assert len(status_lines(env)) == 2 and "available RAM" in status_lines(env)[-1]


def test_other_gpu_job_blocks_with_status_line(env):
    g = env / "other.pid"
    g.write_text(str(os.getpid()), encoding="utf-8")  # a live process stands for another GPU run
    r = make(env, [job(env, "a")], FakeProbe(), guard=[str(g)])()
    r.tick()
    assert r.status_of("a") == "pending"
    assert " BLOCKED a: " in status_lines(env)[0] and "one GPU job at a time" in status_lines(env)[0]


def test_real_probe_reads_this_machine():
    p = gq.Probe()
    assert p.disk_free_gb(Path(__file__)) > 0
    assert p.disk_free_gb(Path(__file__).parent / "no" / "such" / "folder") > 0  # nearest existing parent
    ram = p.ram_gb()
    if sys.platform in ("win32", "linux"):
        assert ram is not None and 0 < ram[0] <= ram[1]
    elif sys.platform == "darwin":
        assert ram is not None and 0 <= ram[0] <= ram[1] and ram[1] > 0


# ---------------------------------------------------------------------------------------------------------------
# Watchdog
# ---------------------------------------------------------------------------------------------------------------

def spec_for(env, **res):
    return {"id": "a", "state_dir": str(env / "state"), "output_dir": str(env / "out"),
            "pause_file": str(env / "out" / "pause"),
            "resources": {**gq.DEFAULT_RESOURCES, "system_drive": str(env / "sysdrive"), **res}}


@pytest.mark.parametrize("probe,code", [(FakeProbe(out=74.9), "output disk"), (FakeProbe(sys_=49.9), "system disk")])
def test_watchdog_low_disk_writes_pause_file_once(env, probe, code):
    probe.sys_root = env / "sysdrive"
    run = env / "state" / "runs" / "a-1"
    run.mkdir(parents=True)
    spec, wst = spec_for(env), {}
    low = gq.watch_once(run, spec, probe, wst)
    assert low and code in low[0][1]
    assert (env / "out" / "pause").exists()
    assert [a["action"] for a in actions(env)] == ["watchdog_pause"]
    assert " PAUSE_REQUEST a: " in status_lines(env)[0] and code in status_lines(env)[0]
    gq.watch_once(run, spec, probe, wst)  # still low: no second record, the file stays
    assert len(actions(env)) == 1 and len(status_lines(env)) == 1
    assert json.loads((run / "watchdog.json").read_text(encoding="utf-8"))["low"]


def test_watchdog_above_floor_does_nothing(env):
    probe = FakeProbe(out=75.0, sys_=50.0, ram=(4.0, 32.0), sys_root=env / "sysdrive")
    run = env / "state" / "runs" / "a-1"
    run.mkdir(parents=True)
    wst = {}
    for _ in range(5):
        assert gq.watch_once(run, spec_for(env), probe, wst) == []
    assert not (env / "out" / "pause").exists() and not status_lines(env)


def test_watchdog_ram_needs_consecutive_low_readings(env):
    probe = FakeProbe(ram=(3.0, 32.0), sys_root=env / "sysdrive")  # watch floor max(4, 4.0) = 4
    run = env / "state" / "runs" / "a-1"
    run.mkdir(parents=True)
    spec, wst = spec_for(env), {}
    assert gq.watch_once(run, spec, probe, wst) == []
    assert gq.watch_once(run, spec, probe, wst) == []
    probe.ram = (10.0, 32.0)  # recovery resets the count
    assert gq.watch_once(run, spec, probe, wst) == []
    probe.ram = (3.0, 32.0)
    assert gq.watch_once(run, spec, probe, wst) == []
    assert gq.watch_once(run, spec, probe, wst) == []
    assert not (env / "out" / "pause").exists()
    low = gq.watch_once(run, spec, probe, wst)
    assert low and low[0][0] == "ram" and (env / "out" / "pause").exists()


def test_watchdog_without_pause_file_only_records(env):
    probe = FakeProbe(out=10.0, sys_root=env / "sysdrive")
    run = env / "state" / "runs" / "a-1"
    run.mkdir(parents=True)
    spec, wst = {**spec_for(env), "pause_file": None}, {}
    gq.watch_once(run, spec, probe, wst)
    gq.watch_once(run, spec, probe, wst)
    assert not (env / "out" / "pause").exists()
    assert len(status_lines(env)) == 1 and " LOW a: " in status_lines(env)[0]


def test_supervisor_watchdog_pauses_a_running_job_end_to_end(env):
    """The real supervisor process and its watchdog thread (real disk reading, impossible floor): the watchdog
    writes the pause file, the job exits 3 at its 'checkpoint', the queue records 'paused'. Nothing is killed."""
    pause = env / "out" / "pause"
    j = {"id": "a", "approved": True, "command": [PY, str(env / "pausable.py"), str(pause)], "cwd": str(env),
         "log": str(env / "a.log"), "output_dir": str(env / "out")}
    q = env / "queue.json"
    q.write_text(json.dumps({"resources": {"start_out_disk_floor_gb": 0, "start_system_disk_floor_gb": 0,
                                           "start_ram_floor_gb": 0, "start_ram_floor_frac": 0,
                                           "watch_out_disk_floor_gb": 1e12, "watch_interval_s": 0.2},
                             "jobs": [j]}), encoding="utf-8")
    new = lambda: gq.Runner(q, env / "state", env, PY, out=io.StringIO(), probe=FakeProbe())  # noqa: E731
    r = new()
    r.tick()
    assert r.status_of("a") == "running"
    wait_end(r)
    r = new()
    r.tick()
    assert r.status_of("a") == "paused" and r.state["jobs"]["a"]["last_exit"] == 3
    assert pause.exists() and "gpu-queue watchdog" in pause.read_text(encoding="utf-8")
    lv = [x.split(" ")[1] for x in status_lines(env)]
    assert "PAUSE_REQUEST" in lv and "STOPPED" in lv and "RESTART" not in lv  # exit 3 is clean: no restart


# ---------------------------------------------------------------------------------------------------------------
# Attaching the watchdog to an existing external job
# ---------------------------------------------------------------------------------------------------------------

def test_attach_refuses_unsupported_host_before_sampling(env, monkeypatch):
    pid_file = env / "worker.pid"
    pid_file.write_text(str(os.getpid()))
    make(env, [], FakeProbe(), guard=["worker.pid"])
    monkeypatch.setattr(gq, "IS_WIN", False)
    monkeypatch.setattr(gq, "_windows_external_process", lambda _: pytest.fail("ambiguous PID identity consulted"))
    assert gq.main(["--repo", str(env), "--queue", str(env / "queue.json"), "--state-dir", str(env / "state"),
                    "attach", "--pid-file", "worker.pid", "--pause-file", "pause"]) == 2
    assert not (env / "pause").exists() and not (env / "state").exists()


@pytest.mark.skipif(os.name != "nt", reason="attach uses Windows process creation time")
def test_attach_cli_requests_existing_job_pause(env, monkeypatch):
    pid_file = env / "worker.pid"
    pause = env / "out" / "pause"
    probe = FakeProbe(out=70)
    new = make(env, [job(env, "pending")], probe, guard=["worker.pid"])
    monkeypatch.setattr(gq, "PROBE", probe)
    args = ["--repo", str(env), "--queue", str(env / "queue.json"), "--state-dir", str(env / "state"),
            "attach", "--pid-file", "worker.pid", "--pause-file", "out/pause", "--output-dir", "out"]
    with subprocess.Popen([PY, "-IB", str(env / "pausable.py"), str(pause), str(pid_file)]) as worker:
        deadline = time.monotonic() + 5
        while not new().busy() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert new().busy()  # ordinary queue admission already guards this process
        assert gq.main(args) == 0
        assert worker.wait(timeout=5) == 3
    assert "output disk" in pause.read_text()
    assert not (env / "state/state.json").exists() and not (env / "pending.DONE").exists()
    assert gq.main(args) == 2  # the PID file still exists after the external job ends


@pytest.mark.skipif(os.name != "nt", reason="attach uses Windows process creation time")
def test_attach_consecutive_ram_and_existing_marker(env, monkeypatch):
    pid_file = env / "worker.pid"
    pid_file.write_text(str(os.getpid()))
    probe = FakeProbe()
    ram = iter([2, 2, 20, 2, 2, 2])
    monkeypatch.setattr(probe, "ram_gb", lambda: (next(ram), 32))
    delays = []
    monkeypatch.setattr(gq.time, "sleep", delays.append)
    r = make(env, [], probe, guard=["worker.pid"], watch_interval_s=7)()
    assert r.attach("worker.pid", "pause", None) == 0
    assert delays == [7] * 5
    pause = env / "pause"
    assert "3 checks" in pause.read_text()
    pause.write_text("operator marker")
    assert r.attach("worker.pid", "pause", None) == 0
    assert pause.read_text() == "operator marker"


@pytest.mark.skipif(os.name != "nt", reason="attach uses Windows process creation time")
def test_attach_refuses_unregistered_stale_and_replaced_pid(env, monkeypatch):
    pid_file = env / "worker.pid"
    pid_file.write_text(str(os.getpid()))
    probe = FakeProbe(out=1)
    assert make(env, [], probe)().attach("worker.pid", "pause", None) == 2
    r = make(env, [], probe, guard=["worker.pid"])()
    os.utime(pid_file, (1, 1))  # this live PID belongs to a process newer than the file
    assert r.attach("worker.pid", "pause", None) == 2
    pid_file.write_text(str(os.getpid()))

    def replace_during_sample(path):
        pid_file.write_text("0")
        return 1

    monkeypatch.setattr(probe, "disk_free_gb", replace_during_sample)
    assert r.attach("worker.pid", "pause", None) == 0
    assert not (env / "pause").exists()


# ---------------------------------------------------------------------------------------------------------------
# Checkpoint pruning
# ---------------------------------------------------------------------------------------------------------------

def ckpt_dir(env):
    d = env / "out" / "ckpt"
    d.mkdir()
    old = time.time() - 7200
    names = [f"ckpt_{i:03d}.pt" for i in range(1, 8)] + ["ckpt_best.pt", "other.pt", "ckpt_005.tmp", "notes.txt"]
    for i, n in enumerate(names):
        (d / n).write_text(n, encoding="utf-8")
        os.utime(d / n, (old + i, old + i))
    (d / "ckpt_dir.pt").mkdir()  # a folder that matches the pattern: never touched
    return d


def prune_cfg(**kw):
    return {"enabled": True, "dir": "ckpt", "pattern": "ckpt_*.pt", **kw}


def test_prune_dry_run_deletes_nothing(env):
    d = ckpt_dir(env)
    before = sorted(os.listdir(d))
    plan = gq.prune_apply(prune_cfg(), env / "out")  # dry_run is the default
    assert plan["error"] is None and plan["dry_run"] is True and plan["deleted"] == []
    assert sorted(os.listdir(d)) == before
    # newest 3 by mtime: ckpt_best.pt (written last), 007, 006
    assert set(plan["delete"]) == {"ckpt_001.pt", "ckpt_002.pt", "ckpt_003.pt", "ckpt_004.pt", "ckpt_005.pt"}


def test_prune_never_deletes_non_matching_or_selected_files(env):
    d = ckpt_dir(env)
    (d / "keep.json").write_text(json.dumps({"keep": ["ckpt_002.pt"]}), encoding="utf-8")
    os.utime(d / "ckpt_best.pt", (time.time() - 99999, time.time() - 99999))  # old, but marked "best"
    plan = gq.prune_apply(prune_cfg(dry_run=False, keep_list="keep.json", keep_patterns=["*best*"]), env / "out")
    assert plan["error"] is None
    assert sorted(plan["deleted"]) == ["ckpt_001.pt", "ckpt_003.pt", "ckpt_004.pt"]
    left = set(os.listdir(d))
    for n in ("ckpt_002.pt", "ckpt_best.pt", "ckpt_005.pt", "ckpt_006.pt", "ckpt_007.pt",  # selected / newest 3
              "other.pt", "ckpt_005.tmp", "notes.txt", "keep.json", "ckpt_dir.pt"):          # not matching
        assert n in left, n
    kept = {k["name"]: k["why"] for k in plan["keep"]}
    assert kept["ckpt_002.pt"] == "selected" and kept["ckpt_best.pt"] == "marked"


def test_prune_keeps_young_files(env):
    d = ckpt_dir(env)
    t = time.time()
    os.utime(d / "ckpt_001.pt", (t - 300, t - 300))  # the newest
    os.utime(d / "ckpt_002.pt", (t - 400, t - 400))  # younger than min_age_s (600 s): may still be written
    plan = gq.prune_plan(prune_cfg(keep_last=1), env / "out")
    kept = {k["name"]: k["why"] for k in plan["keep"]}
    assert kept["ckpt_001.pt"] == "newest" and kept["ckpt_002.pt"] == "young"
    assert "ckpt_003.pt" in plan["delete"]


@pytest.mark.parametrize("cfg,needle", [
    (None, "no opt-in"),
    ({"enabled": False, "dir": "ckpt", "pattern": "ckpt_*.pt"}, "no opt-in"),
    (prune_cfg(pattern="*"), "literal part"),
    (prune_cfg(pattern="*.*"), "literal part"),
    (prune_cfg(pattern="sub/ckpt_*.pt"), "literal part"),
    (prune_cfg(dir=".."), "not in the job output folder"),
    (prune_cfg(keep_last=0), "keep_last"),
    (prune_cfg(keep_list="bad.json"), "not valid JSON"),
])
def test_prune_refuses_unsafe_configs(env, cfg, needle):
    d = ckpt_dir(env)
    (d / "bad.json").write_text("[not json", encoding="utf-8")
    before = sorted(os.listdir(d))
    if cfg is not None:
        cfg = {**cfg, "dry_run": False}
    plan = gq.prune_apply(cfg, env / "out")
    assert plan["error"] and needle in plan["error"] and plan["deleted"] == []
    assert sorted(os.listdir(d)) == before


def test_prune_cli_and_validation(env):
    ckpt_dir(env)
    r = make(env, [job(env, "a", prune=prune_cfg())], FakeProbe())()
    assert r.prune("a") == 0
    assert "dry run" in r.out.getvalue() and "delete? ckpt_001.pt" in r.out.getvalue()
    assert (env / "out" / "ckpt" / "ckpt_001.pt").exists()
    r2 = make(env, [job(env, "b")], FakeProbe())()
    assert r2.prune("b") == 2  # no opt-in
    errs = gq.validate_queue({"jobs": [job(env, "c", prune={"enabled": True, "pattern": "*", "bogus": 1})],
                              "resources": {"start_ram_floor_gb": -1, "nope": 1}})
    t = "\n".join(errs)
    assert "literal part" in t and "prune.dir" in t and "unknown keys" in t and "nope" in t and ">= 0" in t


def test_watchdog_prune_records_only_opted_in_jobs(env):
    ckpt_dir(env)
    cfg = dict(gq.DEFAULT_RESOURCES)
    assert gq.prune_and_record({"id": "a", "output_dir": str(env / "out")}, env / "state", cfg, {}) is None
    last = {}
    spec = {"id": "a", "output_dir": str(env / "out"), "prune": prune_cfg()}
    gq.prune_and_record(spec, env / "state", cfg, last)
    gq.prune_and_record(spec, env / "state", cfg, last)  # same plan: recorded once
    assert [a["action"] for a in actions(env)] == ["prune_dry_run"]
    assert (env / "out" / "ckpt" / "ckpt_001.pt").exists()


# ---------------------------------------------------------------------------------------------------------------
# Log rotation
# ---------------------------------------------------------------------------------------------------------------

def test_rotate_keeps_at_most_n_backups(tmp_path):
    p = tmp_path / "x.log"
    for i in range(6):
        p.write_text("y" * 200 + str(i), encoding="utf-8")
        assert gq.rotate(p, 100, 2)
    assert not p.exists()
    assert sorted(x.name for x in tmp_path.iterdir()) == ["x.log.1", "x.log.2"]
    assert (tmp_path / "x.log.1").read_text(encoding="utf-8").endswith("5")
    p.write_text("small", encoding="utf-8")
    assert not gq.rotate(p, 100, 2)


def test_actions_and_status_logs_rotate(env):
    probe = FakeProbe(out=1.0)
    new = make(env, [job(env, "a")], probe, log_max_mb=0.0001, log_backups=2)  # about 100 bytes
    for i in range(6):  # alternate the reasons (disk, RAM), so that each tick logs
        probe.out, probe.ram = (1.0, (30.0, 32.0)) if i % 2 else (1000.0, (1.0, 32.0))
        new().tick()
    names = {x.name for x in (env / "state").iterdir()}
    assert {"actions.log.1", "status.log.1"} <= names and "actions.log.3" not in names


# ---------------------------------------------------------------------------------------------------------------
# Crash and restart policy
# ---------------------------------------------------------------------------------------------------------------

def dead_current(r, env, jid, attempts=1):
    """State as after a machine restart: the job was current, its supervisor and job are gone, no exit code."""
    run = env / "state" / "runs" / f"{jid}-x{attempts}"
    run.mkdir(parents=True)
    r.state["current"] = {"id": jid, "run_dir": str(run), "supervisor_pid": 0, "supervisor_ident": None,
                          "started": "t"}
    r.state["jobs"][jid] = {"status": "running", "attempts": attempts}
    r.save()


def test_restart_once_then_stop(env):
    new = make(env, [job(env, "a", 7, done=False), job(env, "b")], FakeProbe())
    r = new()
    dead_current(r, env, "a")
    r = new()
    r.tick()  # killed -> automatic restart 1 of 1 -> started again in the same tick
    assert r.status_of("a") == "running" and r.state["jobs"]["a"]["auto_restarts"] == 1
    assert r.state["jobs"]["a"]["attempts"] == 2
    wait_end(r)  # the restarted job exits 7 (no fail marker): killed again
    for _ in range(3):
        r = new()
        r.tick()
    assert r.status_of("a") == "killed" and r.state["jobs"]["a"]["attempts"] == 2  # no third start
    assert r.status_of("b") == "pending"
    lv = [x.split(" ")[1] for x in status_lines(env)]
    assert lv.count("RESTART") == 1 and lv.count("STOPPED") == 1
    assert "killed again" in [x for x in status_lines(env) if " STOPPED " in x][0]
    assert r.requeue("a", "fixed") == 0 and r.state["jobs"]["a"]["auto_restarts"] == 0  # requeue resets the cap


def test_restart_waits_for_start_checks(env):
    probe = FakeProbe(out=10.0)
    new = make(env, [job(env, "a")], probe)
    r = new()
    dead_current(r, env, "a")
    r = new()
    r.tick()
    assert r.status_of("a") == "pending" and r.state["current"] is None  # restart pending, blocked by disk
    lv = [x.split(" ")[1] for x in status_lines(env)]
    assert lv == ["RESTART", "BLOCKED"]


@pytest.mark.parametrize("kw,fail_marker", [({"auto_restart": False}, False), ({}, True)])
def test_no_restart_when_off_or_job_declared_failure(env, kw, fail_marker):
    j = job(env, "a", 7, done=False, **kw)
    if fail_marker:
        (env / "out" / "FAILED").write_text("x", encoding="utf-8")
        j["fail_marker"] = str(env / "out" / "FAILED")
    new = make(env, [j], FakeProbe())
    r = new()
    dead_current(r, env, "a")
    r = new()
    r.tick()
    assert r.status_of("a") == ("failed" if fail_marker else "killed") and r.state["current"] is None
    assert not (env / "a.log").exists()
    assert "RESTART" not in "".join(status_lines(env))
