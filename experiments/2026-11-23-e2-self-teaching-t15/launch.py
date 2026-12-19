r"""Start the P15-49 run (e2.py all) fully detached, with no visible window.

Same pattern as the P15-50 / P15-08 launchers: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and,
when Windows allows it, CREATE_BREAKAWAY_FROM_JOB. Never use Start-Process -WindowStyle Hidden.

Run (repo root): C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-23-e2-self-teaching-t15\launch.py
Exit code 4 of e2.py (see run.log) = waiting for the results/grid.json commit: commit + push it, then run this again.
Re-running resumes from the latest checkpoints (finished parts are skipped). Remove the pause / stop file first.
A FAILED marker of an earlier launch is renamed to FAILED.prev. e2.py keeps the machine awake while it runs.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/p15-49"
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020  # Normal priority, whatever the caller's priority is


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for f in ("pause", "stop"):
        if (OUT / f).exists():
            print(f"{OUT / f} exists: remove it first", file=sys.stderr)
            return 2
    if (OUT / "DONE").exists():
        print(f"{OUT / 'DONE'} exists: the run is finished", file=sys.stderr)
        return 2
    pid = OUT / "run.pid"
    if pid.exists():
        old = pid.read_text(encoding="utf-8").strip()
        r = subprocess.run(["tasklist", "/FI", f"PID eq {old}", "/NH"], capture_output=True, text=True)
        if old and old in r.stdout and "python" in r.stdout.lower():
            print(f"pid {old} is still running: stop it first (README)", file=sys.stderr)
            return 2
    if (OUT / "FAILED").exists():
        os.replace(OUT / "FAILED", OUT / "FAILED.prev")
    cmd = [str(GPU_PY), "-u", str(HERE / "e2.py"), "all"]
    out = open(OUT / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | NORMAL_PRIORITY_CLASS
    kw = dict(cwd=ROOT, env=dict(os.environ, FIDETYPE_BCI_DATA=str(DATA_ROOT)), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:  # the caller's job does not allow breakaway
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    pid.write_text(str(p.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched pid {p.pid} breakaway={breakaway}\n"
    with open(OUT / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
