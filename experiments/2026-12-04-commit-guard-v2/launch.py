r"""Start the commit guard v2 job (cg2.py all) fully detached, with no visible window.

Copied and changed from experiments/2026-11-29-commit-guard-safety/launch.py (same pattern: CREATE_NO_WINDOW,
CREATE_NEW_PROCESS_GROUP and, when Windows allows it, CREATE_BREAKAWAY_FROM_JOB; NORMAL_PRIORITY_CLASS). Start it only
through tools/gpu_queue (AGENTS.md); never by hand.

Run (repo root): <gpu-python> -I experiments\2026-12-04-commit-guard-v2\launch.py
<bci-data> = env var FIDETYPE_BCI_DATA, else the folder ``bci-data`` in the user home. <gpu-python> = env var
FIDETYPE_GPU_PYTHON, else the interpreter that runs this launcher.

Check: tail <bci-data>/derived/p15-cg2/run.log; done when DONE exists there (FAULT = hash fault, label X).
Stop: create <bci-data>/derived/p15-cg2/pause (the job stops at the next safe point, exit 3).
Resume: delete the pause file and run the same command (finished runs are skipped; a run resumes from its last
session checkpoint).
Exit codes of cg2.py (see run.log): 0 done or cap, 2 refused, 3 paused, 4 waiting at the gate (runner or library cap
not committed and pushed), 5 data stop (futility stop: DONE; or a hash fault: FAULT, no DONE).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OUT = DATA / "derived" / "p15-cg2"
GPU_PY = Path(os.environ.get("FIDETYPE_GPU_PYTHON", sys.executable))
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020
VIEWER_STAGES = [
    ("gate", "Check the commit", "The job starts only when the runner and the library cap are pushed."),
    ("hashes", "Hash checks", "SHA-256 of the frozen guard files and the base decoder."),
    ("runs", "Runs", "Per seed (2, 3): F-U1, FB-U1, harm stage, HX0-U1, HX-U1, HT-U1 (cap 15 GPU h)."),
    ("summary", "Summary", "Core label, harm labels, sensitivity grid."),
]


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


def register_viewer(out: Path) -> None:
    """Write viewer.json once in out for the live training viewer. Never stops the launch."""
    try:
        spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
        reg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reg)
        reg.register(out, "Commit guard v2 (first-word commits, harm test)", kind="generic", run_log="run.log",
                     extra_logs=["launcher.log", "run.out"], pid_file="run.pid", total_runs=10, stages=VIEWER_STAGES,
                     note="10 planned runs + 2 harm stages; futility stop after FB-U1-s2 if it has < 300 commits.")
    except Exception as ex:  # noqa: BLE001
        print(f"live viewer registration skipped: {ex!r}", file=sys.stderr)


def preflight(out: Path = OUT) -> tuple[int, str]:
    """(0, "") if the run may be launched, else (exit code, why)."""
    for f in ("pause", "stop"):
        if (out / f).exists():
            return 2, f"{out / f} exists: remove it first"
    for f in ("DONE", "FAULT"):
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
    register_viewer(OUT)
    cmd = [str(GPU_PY), "-u", str(HERE / "cg2.py"), "all", "--out", str(OUT)]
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
