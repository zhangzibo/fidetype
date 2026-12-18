"""Start the live viewer: the server and the snapshot worker, hidden and detached (no console window).

    python tools/live_view/start.py [--port 8765] [--every 15] [--no-worker]

Use a Python environment with torch for snapshots. The viewer uses its pythonw.exe when available.
Both processes write their pids to ~/bci-data/derived/live-view/
(serve.pid, worker.pid). Stop them with tools/live_view/stop.py. Then open http://127.0.0.1:8765.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jobs as J  # noqa: E402

PY = sys.executable
_windowless = Path(PY).with_name("pythonw.exe")
PYW = str(_windowless) if _windowless.is_file() else PY
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def spawn(args: list[str], log: Path) -> int:
    base = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS
    fh = open(log, "ab")
    for flags in (base | CREATE_BREAKAWAY_FROM_JOB, base):
        try:
            p = subprocess.Popen(args, creationflags=flags, stdin=subprocess.DEVNULL, stdout=fh, stderr=fh,
                                 env=dict(os.environ, FIDETYPE_BCI_DATA=str(J.BCI)), cwd=str(J.LIVE), close_fds=True)
            return p.pid
        except OSError:
            continue
    raise RuntimeError("could not start " + " ".join(args))


def running(name: str) -> int | None:
    try:
        pid = int((J.LIVE / f"{name}.pid").read_text(encoding="utf-8").split()[0])
    except (OSError, ValueError, IndexError):
        return None
    info = J.proc_info(pid)
    return pid if info and info["alive"] and "python" in info["image"].lower() else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--every", type=float, default=15.0)
    ap.add_argument("--no-worker", action="store_true")
    a = ap.parse_args()
    J.LIVE.mkdir(parents=True, exist_ok=True)
    if running("serve"):
        print(f"server already runs (pid {running('serve')})")
    else:
        spawn([PYW, str(HERE / "serve.py"), "--port", str(a.port)], J.LIVE / "serve.log")
    if not a.no_worker:
        if running("worker"):
            print(f"worker already runs (pid {running('worker')})")
        else:
            spawn([PYW, str(HERE / "worker.py"), "--every", str(a.every), "--python", PY], J.LIVE / "worker.log")
    url = f"http://127.0.0.1:{a.port}/api/jobs"
    for _ in range(30):
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    print(f"live viewer: http://127.0.0.1:{a.port}  (server pid {running('serve')}, "
                          f"worker pid {running('worker')})")
                    return
        except OSError:
            time.sleep(0.5)
    print(f"the server did not answer. See {J.LIVE / 'serve.log'}")


if __name__ == "__main__":
    main()
