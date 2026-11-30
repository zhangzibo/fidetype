"""tools/gpu_queue/pause.py: pause / resume / status on a FAKE job (CPU only, a few seconds).

The fake job copies the E2 pattern: the launcher refuses while a pause / stop file exists, starts the job
detached and writes run.pid; the job sets BelowNormal priority on itself (like the M4-13 trainer at import),
writes a start line, then polls for the pause file and exits with code 3. It also ends by itself after 60 s,
so no test ever kills a process.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("gpu_pause", ROOT / "tools" / "gpu_queue" / "pause.py")
gp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gp)

win_only = pytest.mark.skipif(sys.platform != "win32", reason="process tree and priority classes are Windows only")

FAKE_JOB = r"""
import ctypes, os, pathlib, sys, time
out = pathlib.Path(sys.argv[1])
if os.name == "nt":
    k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)  # BelowNormal, as the trainer does at import
def log(msg):
    with open(out / "run.log", "a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + " " + msg + "\n")
time.sleep(0.5)
log(f"start stage=all device=cpu pid={os.getpid()}")
t0 = time.time()
while time.time() - t0 < 60:
    if (out / "pause").exists() or (out / "stop").exists():
        time.sleep(0.5)  # "the next safe point"
        log("pause / stop: exit (resume with the same command)")
        sys.exit(3)
    log("step")
    time.sleep(0.2)
log("done")
"""

FAKE_LAUNCHER = r"""
import subprocess, sys, os, pathlib
out = pathlib.Path(sys.argv[1]); job = sys.argv[2]
for f in ("pause", "stop"):
    if (out / f).exists():
        print(f"{out / f} exists: remove it first", file=sys.stderr); sys.exit(2)
flags = (0x08000000 | 0x00000200 | 0x00004000) if os.name == "nt" else 0  # BelowNormal start, as before the fix
p = subprocess.Popen([sys.executable, "-u", job, str(out)], creationflags=flags, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
(out / "run.pid").write_text(str(p.pid), encoding="utf-8")
print(f"launched pid {p.pid} breakaway=False", flush=True)
"""


@pytest.fixture
def fake(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (tmp_path / "fake_job.py").write_text(FAKE_JOB, encoding="utf-8")
    (tmp_path / "fake_launch.py").write_text(FAKE_LAUNCHER, encoding="utf-8")
    cfg = {"jobs": [{"id": "fake", "dir": str(out), "cwd": str(tmp_path),
                     "launcher": [sys.executable, str(tmp_path / "fake_launch.py"), str(out),
                                  str(tmp_path / "fake_job.py")],
                     "start_pattern": " start stage=", "pause_timeout_s": 30, "start_timeout_s": 30,
                     "poll_s": 0.2}]}
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    yield path, out
    # Let a still-running fake job end by itself (never kill): the pause file makes it exit within a second.
    if gp.load_jobs(path)["fake"].tree():
        (out / "pause").write_text("cleanup", encoding="utf-8")
        t0 = time.time()
        while gp.load_jobs(path)["fake"].tree() and time.time() - t0 < 20:
            time.sleep(0.2)


def run(path, *args):
    return gp.main([*args, "--jobs", str(path)])


def test_status_and_refusals_when_not_running(fake, capsys):
    path, out = fake
    assert run(path, "status") == 0
    assert "running   no" in capsys.readouterr().out
    assert run(path, "pause") == 2  # nothing to pause
    assert not (out / "pause").exists()
    (out / "stop").write_text("x")
    assert run(path, "resume") == 2  # a stop file needs --remove-stop
    assert (out / "stop").exists()
    (out / "DONE").write_text("x")
    assert run(path, "resume", "--remove-stop") == 2  # finished job
    assert (out / "stop").exists()


def test_unknown_job_and_list(fake, capsys):
    path, _ = fake
    with pytest.raises(SystemExit):
        run(path, "status", "--job", "nope")
    assert run(path, "list") == 0
    assert "fake" in capsys.readouterr().out


def test_log_lines_skip_partial_first_line(tmp_path):
    job = gp.Job({"id": "x", "dir": str(tmp_path), "launcher": ["x"]}, tmp_path)
    (tmp_path / "run.log").write_text("aaaa\nbbbb\ncccc\n", encoding="utf-8")
    assert job.log_lines(2) == ["bbbb", "cccc"]
    assert job.log_lines(5) == ["bbbb", "cccc"]
    assert job.last_line() == "cccc"


@win_only
def test_resume_pause_resume_cycle(fake, capsys):
    path, out = fake
    (out / "pause").write_text("old pause")
    # resume: removes the pause file, starts the launcher, waits for the start line, sets Normal priority
    assert run(path, "resume") == 0
    o = capsys.readouterr().out
    assert "removed" in o and "start line:" in o and "start stage=all" in o
    job = gp.load_jobs(path)["fake"]
    tree = job.tree()
    assert len(tree) >= 1
    assert all(p["priority"] == "normal" for p in tree), tree
    assert not (out / "pause").exists()
    # resume again while it runs: no second launch, only the priority
    assert run(path, "resume") == 0
    assert "runs already" in capsys.readouterr().out
    # status while running
    assert run(path, "status") == 0
    assert "running   yes" in capsys.readouterr().out
    # pause: writes the file, waits for the exit, reports exit code 3 and the last log line
    assert run(path, "pause") == 0
    o = capsys.readouterr().out
    assert "exit code 3 (paused" in o and "pause / stop: exit" in o
    assert (out / "pause").exists() and not job.tree()
    # the launcher itself refuses while the pause file exists; resume removes it and starts again
    assert run(path, "resume") == 0
    assert "start line:" in capsys.readouterr().out
    assert all(p["priority"] == "normal" for p in job.tree())


@win_only
def test_pause_timeout_keeps_pause_file(fake, capsys):
    path, out = fake
    assert run(path, "resume") == 0
    capsys.readouterr()
    cfg = json.loads(path.read_text())
    cfg["jobs"][0]["poll_s"] = 0.05
    path.write_text(json.dumps(cfg))
    assert run(path, "pause", "--timeout", "0") == 1
    o = capsys.readouterr().out
    assert "TIMEOUT" in o
    assert (out / "pause").exists()  # the job still stops at its next safe point
    # resume refuses while the job is still stopping
    assert run(path, "resume") == 2
