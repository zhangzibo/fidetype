r"""Start the P15-70 (Plan B) run (emgseeds.py all) fully detached, with no visible window.

Same pattern as the P15-54 launcher: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and, when Windows
allows it, CREATE_BREAKAWAY_FROM_JOB. Never use Start-Process -WindowStyle Hidden.

Run (repo root): C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-emg-vs-scratch-seeds\launch.py
CPU dry run (scratch folder, never the result folder): ... launch.py smoke --out <scratch folder>
Exit code 4 of emgseeds.py (see run.log) = waiting for a commit of results/session_roles.json: commit + push it, then
run this again. Re-running resumes from the latest checkpoints (finished runs are skipped). Remove the pause / stop
file first. A FAILED marker of an earlier launch is renamed to FAILED.prev. emgseeds.py keeps the machine awake.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(r"C:\Users\zhang\bci-data\derived\f3-emg-seeds")
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def parse(args: list[str]) -> tuple[str, Path] | None:
    """[] -> ('all', OUT); ['smoke', '--out', DIR] -> ('smoke', DIR). Anything else -> None."""
    if not args:
        return "all", OUT
    if len(args) == 3 and args[0] == "smoke" and args[1] == "--out":
        out = Path(args[2]).resolve()
        return ("smoke", out) if out != OUT.resolve() else None
    return None


def main(argv: list[str] | None = None) -> int:
    p = parse(sys.argv[1:] if argv is None else argv)
    if p is None:
        print("usage: launch.py   |   launch.py smoke --out <scratch folder>", file=sys.stderr)
        return 2
    stage, out = p
    out.mkdir(parents=True, exist_ok=True)
    for f in ("pause", "stop"):
        if (out / f).exists():
            print(f"{out / f} exists: remove it first", file=sys.stderr)
            return 2
    if (out / "DONE").exists():
        print(f"{out / 'DONE'} exists: the run is finished", file=sys.stderr)
        return 2
    pid = out / "run.pid"
    if pid.exists():
        old = pid.read_text(encoding="utf-8").strip()
        r = subprocess.run(["tasklist", "/FI", f"PID eq {old}", "/NH"], capture_output=True, text=True)
        if old and old in r.stdout and "python" in r.stdout.lower():
            print(f"pid {old} is still running: stop it first (README)", file=sys.stderr)
            return 2
    if (out / "FAILED").exists():
        os.replace(out / "FAILED", out / "FAILED.prev")
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "emgseeds.py"), stage] + ([] if stage == "all" else ["--out", str(out)])
    fh_out = open(out / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=fh_out, stderr=subprocess.STDOUT, close_fds=True)
    try:
        proc = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:  # the caller's job does not allow breakaway
        proc = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    pid.write_text(str(proc.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched {stage} pid {proc.pid} breakaway={breakaway}\n"
    with open(out / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
