r"""Start the commit-guard follow-up of E2 (cg.py all) fully detached, with no visible window.

Same pattern as the E2 launcher: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and, when Windows allows
it, CREATE_BREAKAWAY_FROM_JOB; the GPU run gets NORMAL_PRIORITY_CLASS. Never use Start-Process -WindowStyle Hidden.

Run (repo root): C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\launch.py

The launcher refuses (exit 4) until E2 has written <bci-data>\derived\p15-49\DONE. It checks only that
the file exists: it never opens a file in the E2 folder (so it also never reads the E2 pid file; DONE means E2 ended).
Other GPU jobs in tools/gpu_queue/queue.json 'guard_pid_files' outside the E2 folder block the start (exit 2).
Exit codes of cg.py (see run.log): 0 done or cap, 2 refused, 3 paused (pause / stop file), 4 waiting at the gate
(E2 not DONE, or the runner not committed and pushed), 5 data stop (futility stop, or the E2 replica fault).
Re-running resumes from the latest checkpoints (finished parts are skipped). Remove the pause / stop file first.
A FAILED marker of an earlier launch is renamed to FAILED.prev.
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
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/p15-cg"
E2_OUT = DATA_ROOT / "derived/p15-49"
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020  # the GPU run gets Normal priority, whatever the caller's priority is
VIEWER_STAGES = [
    ("gate", "Check E2 and the commit", "The job starts only after E2 wrote DONE and the runner is pushed."),
    ("guard", "Start guard", "Learned prefix guard (+ sentence shadow) on S0-S7 val + S8 with the E2 base decoder."),
    ("replay", "Replay runs", "F, FB, SH with U1 and F, FB with U2, seeds 0 and 1 (10 runs, cap 30 GPU h)."),
    ("summary", "Summary", "H-nv, H-bound, H-id and the outcome."),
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


def inside(p: Path, folder: Path) -> bool:
    p, folder = Path(os.path.expanduser(str(p))).resolve(), folder.resolve()
    return p == folder or folder in p.parents


def guard_files(e2_out: Path = E2_OUT) -> list[Path]:
    """The queue's guard pid files, without the files in the E2 folder (E2 is covered by its DONE file)."""
    try:
        q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
        files = [Path(os.path.expanduser(p)) for p in q.get("guard_pid_files", [])]
    except Exception:  # noqa: BLE001
        return []
    return [p for p in files if not inside(p, e2_out) and not inside(p, E2_OUT)]  # never the real E2 folder


def register_viewer(out: Path) -> None:
    """Write viewer.json once in out for the live training viewer. Never stops the launch."""
    try:
        spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
        reg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reg)
        reg.register(out, "Commit-guard follow-up of E2 (prefix commits)", kind="generic", run_log="run.log",
                     extra_logs=["launcher.log", "run.out"], pid_file="run.pid", total_runs=10, stages=VIEWER_STAGES,
                     note="10 planned runs; futility stop after FB-U1-s0 if it has < 225 commits.")
    except Exception as ex:  # noqa: BLE001
        print(f"live viewer registration skipped: {ex!r}", file=sys.stderr)


def preflight(out: Path = OUT, e2_out: Path = E2_OUT) -> tuple[int, str]:
    """(0, "") if the run may be launched, else (exit code, why). Existence checks only in the E2 folder."""
    if not (e2_out / "DONE").exists():
        return 4, f"{e2_out / 'DONE'} does not exist: E2 still runs or has not finished (wait)"
    for f in ("pause", "stop"):
        if (out / f).exists():
            return 2, f"{out / f} exists: remove it first"
    for f in ("DONE", "FAULT", "PRE_REPLAY_STOP"):  # PRE_REPLAY_STOP: amendment 2 (gap 442)
        if (out / f).exists():
            return 2, f"{out / f} exists: the run is finished or stopped (see run.log)"
    pid = alive(out / "run.pid")
    if pid:
        return 2, f"pid {pid} is still running: stop it first (README)"
    for g in guard_files(e2_out):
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
    cmd = [str(GPU_PY), "-u", str(HERE / "cg.py"), "all"]
    out = open(OUT / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | NORMAL_PRIORITY_CLASS
    kw = dict(cwd=ROOT, env=dict(os.environ, FIDETYPE_BCI_DATA=str(DATA_ROOT)), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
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
