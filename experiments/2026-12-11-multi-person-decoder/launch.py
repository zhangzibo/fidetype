r"""Start the P19-05 job (mpd.py all) fully detached, with no visible window.

Copied and changed from experiments/2026-12-04-commit-guard-v2/launch.py (same pattern: CREATE_NO_WINDOW,
CREATE_NEW_PROCESS_GROUP and, when Windows allows it, CREATE_BREAKAWAY_FROM_JOB; NORMAL_PRIORITY_CLASS). Start it only
through tools/gpu_queue (AGENTS.md); never by hand. The queue entry stays "approved": false until the owner's final OK.

Run (repo root): <gpu-python> -I experiments\2026-12-11-multi-person-decoder\launch.py
<bci-data> = env var FIDETYPE_BCI_DATA, else the folder ``bci-data`` in the user home. <gpu-python> = env var
FIDETYPE_GPU_PYTHON, else the interpreter that runs this launcher.

Check: tail <bci-data>/derived/p19-05-multi-person/run.log; done when DONE exists there.
Stop: create <bci-data>/derived/p19-05-multi-person/pause (the job stops at the next step and writes latest.pt; exit 3).
Resume: delete the pause file and requeue (finished units are skipped; the current unit resumes from latest.pt).
Exit codes of mpd.py: 0 done, 2 refused, 3 paused / stopped, 4 waiting at the pilot gate (commit and push
results/pilot.json, then requeue), 5 data stop (FAULT = hash or input fault, label X; BUDGET_STOP = budget gate).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OUT = DATA / "derived" / "p19-05-multi-person"
GPU_PY = Path(os.environ.get("FIDETYPE_GPU_PYTHON", sys.executable))
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020


def alive(pid_file: Path) -> str | None:
    """The pid in pid_file if a python process with that pid runs, else None."""
    if not pid_file.exists():
        return None
    old = pid_file.read_text(encoding="utf-8").strip()
    if not old:
        return None
    r = subprocess.run(["tasklist", "/FI", f"PID eq {old}", "/NH"], capture_output=True, text=True)
    return old if old in r.stdout and "python" in r.stdout.lower() else None


def guard_files() -> list[Path]:
    """The queue's guard pid files (other GPU jobs)."""
    try:
        q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
        return [Path(os.path.expanduser(p)) for p in q.get("guard_pid_files", [])]
    except Exception:  # noqa: BLE001
        return []


def preflight(out: Path = OUT) -> tuple[int, str]:
    """(0, "") if the run may be launched, else (exit code, why)."""
    for f in ("pause", "stop"):
        if (out / f).exists():
            return 2, f"{out / f} exists: remove it first"
    for f in ("DONE", "FAULT", "BUDGET_STOP"):
        if (out / f).exists():
            return 2, f"{out / f} exists: the run is finished or stopped (see run.log)"
    pid = alive(out / "run.pid")
    if pid:
        return 2, f"pid {pid} is still running: stop it first"
    for g in guard_files():
        p = alive(g)
        if p:
            return 2, f"another GPU job runs (pid {p}, {g})"
    return 0, ""


def main(argv: list[str] | None = None) -> int:
    code, why = preflight()
    if code:
        print(why, file=sys.stderr)
        return code
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "FAILED").exists():
        os.replace(OUT / "FAILED", OUT / "FAILED.prev")
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "mpd.py"), "all"]
    out = open(OUT / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | NORMAL_PRIORITY_CLASS
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:  # the caller's job does not allow breakaway
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    (OUT / "run.pid").write_text(str(p.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched pid {p.pid} breakaway={breakaway}\n"
    with open(OUT / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
