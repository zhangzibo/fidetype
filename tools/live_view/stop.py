"""Stop the live viewer (server and snapshot worker). Touches only the viewer's own processes.

    C:\\venvs\\fidetype-rocm\\Scripts\\python.exe tools\\live_view\\stop.py

It reads serve.pid / worker.pid in ~/bci-data/derived/live-view/, checks that each pid is a python process
whose command line runs tools/live_view, and ends only those. The worker first gets a stop file (it exits at
its next 2 s check, or after the current snapshot). It never reads or touches a training job's pid file.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jobs as J  # noqa: E402


def cmdline(pid: int) -> str:
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                             capture_output=True, text=True, timeout=30)
        return out.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ours(pid: int, script: str) -> bool:
    info = J.proc_info(pid)
    if not (info and info["alive"] and "python" in info["image"].lower()):
        return False
    return f"live_view\\{script}" in cmdline(pid).replace("/", "\\")


def main() -> None:
    (J.LIVE / "worker.stop").write_text("stop", encoding="utf-8")
    for name, script in (("worker", "worker.py"), ("serve", "serve.py")):
        try:
            pid = int((J.LIVE / f"{name}.pid").read_text(encoding="utf-8").split()[0])
        except (OSError, ValueError, IndexError):
            print(f"{name}: no pid file")
            continue
        if not ours(pid, script):
            print(f"{name}: pid {pid} is not a running live_view {script}; nothing to stop")
            continue
        if name == "worker":
            for _ in range(10):  # graceful: the loop checks the stop file every 2 s
                time.sleep(1)
                if not ours(pid, script):
                    break
        if ours(pid, script):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        print(f"{name}: stopped (pid {pid})")
        try:
            (J.LIVE / f"{name}.pid").unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
