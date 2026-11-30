"""Snapshot worker loop for the live viewer (standard library only; the snapshot itself runs in a child process).

Every ``--every`` minutes (default 15) it starts ``snapshot.py --job <active job>`` as a child process at IDLE
priority with no window and waits for it. The loop is single-threaded, so a snapshot never overlaps the next one:
if a snapshot is still running at the next tick, that tick is skipped. A lock file stops a second worker.
Once per job it also builds the layer diagram (``--model-only``) of up to two other jobs that have none yet.

The child imports torch; this loop does not, so the worker holds little memory between snapshots.
Status: ``~/bci-data/derived/live-view/worker_status.json``. Stop: ``tools/live_view/stop.py`` (or create the file
``~/bci-data/derived/live-view/worker.stop``).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jobs as J  # noqa: E402
import logparse as LP  # noqa: E402

IDLE_PRIORITY_CLASS = 0x00000040
CREATE_NO_WINDOW = 0x08000000
DEFAULT_PY = r"C:\venvs\fidetype-rocm\Scripts\python.exe"


def save_status(d: dict) -> None:
    p = J.LIVE / "worker_status.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, default=str), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.25)


def child(py: str, args: list[str], timeout_s: float) -> dict:
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    flags = (IDLE_PRIORITY_CLASS | CREATE_NO_WINDOW) if sys.platform == "win32" else 0
    t0 = time.time()
    try:
        p = subprocess.run([py, str(HERE / "snapshot.py"), *args], capture_output=True, text=True, env=env,
                           creationflags=flags, timeout=timeout_s, cwd=str(J.LIVE))
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "wall_s": round(time.time() - t0, 1)}
    out = {"ok": p.returncode == 0, "code": p.returncode, "wall_s": round(time.time() - t0, 1)}
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("{")]
    if lines:
        try:
            out["result"] = json.loads(lines[-1])
        except ValueError:
            pass
    if p.returncode != 0:
        out["stderr"] = p.stderr[-1500:]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=float, default=15.0, help="minutes between snapshots (default 15)")
    ap.add_argument("--python", default=DEFAULT_PY, help="interpreter with torch for snapshot.py")
    ap.add_argument("--first-delay", type=float, default=20.0, help="seconds before the first snapshot")
    a = ap.parse_args()
    J.LIVE.mkdir(parents=True, exist_ok=True)
    lock = J.LIVE / "worker.lock"
    stop = J.LIVE / "worker.stop"
    if lock.exists():
        try:
            pid = int(lock.read_text(encoding="utf-8").split()[0])
            info = J.proc_info(pid)
            if info and info["alive"] and pid != os.getpid():
                raise SystemExit(f"another worker runs (pid {pid})")
        except (ValueError, IndexError, OSError):
            pass
    lock.write_text(str(os.getpid()), encoding="utf-8")
    (J.LIVE / "worker.pid").write_text(str(os.getpid()), encoding="utf-8")
    try:
        stop.unlink()
    except OSError:
        pass
    status = {"pid": os.getpid(), "started": time.time(), "every_min": a.every, "runs": 0, "history": []}
    model_done: set[str] = set()
    next_t = time.time() + a.first_delay
    status["next"] = next_t
    save_status(status)
    try:
        while True:
            if stop.exists():
                break
            if time.time() < next_t:
                time.sleep(2.0)
                continue
            jobs = J.discover()
            act = J.active_job(jobs)
            status.update(active=act, last_start=time.time(), state="running snapshot")
            save_status(status)
            res = None
            if act:
                res = child(a.python, ["--job", act], timeout_s=1800)
                model_done.add(act)
            # layer diagrams for up to two other jobs with checkpoints and no model.json yet
            extra = []
            for jid, j in jobs.items():
                if len(extra) >= 2:
                    break
                if jid == act or jid in model_done or (J.LIVE / jid / "model.json").exists():
                    continue
                model_done.add(jid)
                if J.checkpoints(j):
                    extra.append({"job": jid, **child(a.python, ["--job", jid, "--model-only"], timeout_s=900)})
            status["runs"] += 1
            entry = {"time": time.time(), "job": act, "snapshot": res, "model_only": extra}
            status["history"] = (status["history"] + [entry])[-30:]
            status["last"] = entry
            status["last_end"] = time.time()
            next_t = max(time.time() + 60, (status["last_start"] + a.every * 60))
            status.update(next=next_t, state="waiting")
            save_status(status)
    finally:
        status.update(state="stopped", stopped=time.time())
        save_status(status)
        for p in (lock, J.LIVE / "worker.pid"):
            try:
                p.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    main()
