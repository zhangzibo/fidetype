r"""Start the conv training-speed bench (bench.py) fully detached, with no visible window.

Same pattern as the GRU bench / P15-54 launchers: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and,
when Windows allows it, CREATE_BREAKAWAY_FROM_JOB. Never use Start-Process -WindowStyle Hidden.

Run (repo root, only after the user approves the GPU run and no other GPU job runs):
  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\launch.py
Output folder: <bci-data>\derived\conv-speed-bench (run.log, curve.jsonl, results.json, DONE).
bench.py itself refuses (exit 2) while E2 (derived/p15-49/run.pid) or any job of tools/gpu_queue/queue.json is alive.
A re-launch skips the finished variants. Remove a pause / stop file first. A FAILED marker is renamed FAILED.prev.
A named run keeps the earlier results:  launch.py --run NAME [--only A_base,A_repeat,C_dwfast] [--cap-min 15]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/conv-speed-bench"
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="launch.py")
    ap.add_argument("--run", default=None)
    ap.add_argument("--only", default=None)
    ap.add_argument("--cap-min", default=None, type=float)
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit:
        return 2
    assert OUT.name == "conv-speed-bench", OUT
    out_dir, extra = OUT, []
    if a.run:
        if not a.run.replace("-", "").replace("_", "").isalnum():
            print(f"bad run name {a.run!r}", file=sys.stderr)
            return 2
        out_dir = OUT / "runs" / a.run
        extra += ["--run", a.run]
    if a.only:
        extra += ["--only", a.only]
    if a.cap_min is not None:
        extra += ["--cap-min", str(a.cap_min)]
    return start(out_dir, extra)


def start(out_dir: Path, extra: list[str]) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in ("pause", "stop"):
        if (out_dir / f).exists():
            print(f"{out_dir / f} exists: remove it first", file=sys.stderr)
            return 2
    if (out_dir / "DONE").exists():
        print(f"{out_dir / 'DONE'} exists: the bench is finished", file=sys.stderr)
        return 2
    pid = out_dir / "run.pid"
    if pid.exists():
        old = pid.read_text(encoding="utf-8").strip()
        r = subprocess.run(["tasklist", "/FI", f"PID eq {old}", "/NH"], capture_output=True, text=True)
        if old and old in r.stdout and "python" in r.stdout.lower():
            print(f"pid {old} is still running: stop it first (README)", file=sys.stderr)
            return 2
    if (out_dir / "FAILED").exists():
        os.replace(out_dir / "FAILED", out_dir / "FAILED.prev")
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "bench.py")] + extra
    out = open(out_dir / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    kw = dict(cwd=ROOT, env=dict(os.environ, FIDETYPE_BCI_DATA=str(DATA_ROOT)), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:  # the caller's job does not allow breakaway
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    pid.write_text(str(p.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched conv bench pid {p.pid} breakaway={breakaway} args={extra}\n"
    with open(out_dir / "launcher.log", "a", encoding="utf-8") as fh:
        fh.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
