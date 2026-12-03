"""Start run.py fully detached and hidden (pattern: experiments/2026-11-23-p14-60-ship-direction-gate/launch.py).

    <venv>\\Scripts\\python.exe experiments/2026-11-29-p14-65-willett-hw-v2/launch.py select export lp
    <venv>\\Scripts\\python.exe experiments/2026-11-29-p14-65-willett-hw-v2/launch.py A   # built-in chain
    <venv>\\Scripts\\python.exe experiments/2026-11-29-p14-65-willett-hw-v2/launch.py lm B  # LM chain

<venv> is the Python environment that starts this launcher (``sys.executable``; override: env var
FIDETYPE_VENV_PYTHON). <bci-data> is env var FIDETYPE_BCI_DATA, else the folder ``bci-data`` in the user home.

Process tree: this launcher (exits at once) -> a hidden driver (``--drive``) ->
``python -m fidetype.utils.isolation run --class background --threads 2 -- <python> -I run.py <stages>``
(below-normal priority). CPU only: HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES are -1.

Check: tail <bci-data>/derived/p14-65/run-<stages>.log; done when DONE-<stages> exists there.
Stop: create <bci-data>/derived/p14-65/STOP (exit within 2 s). Resume: delete STOP, run the same
command again (finished stages and items are skipped).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OWN = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data"))) / "derived" / "p14-65"
VENV = Path(os.environ.get("FIDETYPE_VENV_PYTHON", sys.executable))  # the <venv> python that starts this launcher
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def drive(stages: list[str]) -> int:
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", HIP_VISIBLE_DEVICES="-1",
               CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2")
    cmd = [str(VENV), "-m", "fidetype.utils.isolation", "run", "--class", "background", "--threads", "2", "--",
           str(VENV), "-I", str(HERE / "run.py"), *stages]
    with open(OWN / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} driver start {cmd}\n")
    rc = subprocess.call(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL)
    with open(OWN / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} driver exit {rc} for {stages}\n")
    return rc


def main() -> int:
    if sys.argv[1:2] == ["--drive"]:
        return drive(sys.argv[2:])
    stages = sys.argv[1:]
    OWN.mkdir(parents=True, exist_ok=True)
    out = open(OWN / f"run-{'-'.join(stages)[:40]}.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    cmd = [str(VENV), str(HERE / "launch.py"), "--drive", *stages]
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | (CREATE_BREAKAWAY_FROM_JOB if os.name == "nt" else 0), **kw)
    except OSError:
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched driver pid {p.pid} cmd={cmd}\n"
    with open(OWN / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
