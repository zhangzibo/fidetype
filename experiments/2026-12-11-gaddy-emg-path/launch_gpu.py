r"""Start the P19-09 GPU front-end job (gpu_frontend.py) fully detached, with no visible window.

Same pattern as experiments/2026-12-04-commit-guard-v2/launch.py (CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP and,
when Windows allows it, CREATE_BREAKAWAY_FROM_JOB; NORMAL_PRIORITY_CLASS). Start it only through tools/gpu_queue
(job ``p19-09-gaddy-f1g``, AGENTS.md); never by hand.

Run (repo root): <gpu-python> -I experiments\2026-12-11-gaddy-emg-path\launch_gpu.py
<bci-data> = env var FIDETYPE_BCI_DATA, else ``~/bci-data``. <gpu-python> = env var FIDETYPE_GPU_PYTHON, else the
interpreter that runs this launcher.

Check:  tail <bci-data>/derived/2026-12-11-gaddy-emg-path/gpu-f1g/run.log (and metrics.jsonl); DONE when finished.
Stop:   create <bci-data>/derived/2026-12-11-gaddy-emg-path/gpu-f1g/pause (checkpoint at the end of the current
        epoch, exit 3).
Resume: delete the pause file, then `gpu_queue.py requeue p19-09-gaddy-f1g --note ...` (resumes from ckpt.pt in
        <bci-data>/runs/gaddy-emg-f1g/; the 5.5 h cap counts the time of all attempts).
Exit codes of gpu_frontend.py: 0 done or cap (DONE), 1 error (FAILED), 2 refused (also: the pre-registration hash
does not match its sidecar), 3 paused. The launcher refuses when FIDETYPE_BCI_DATA and ~/bci-data are different
folders (the queue entry watches ~/bci-data).
Pause / status by hand: tools/gpu_queue/pause.py status --job p19-09-gaddy-f1g (for a queue-started run, resume
with gpu_queue.py requeue, not pause.py resume).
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
CFG = json.loads((HERE / "config-gpu.json").read_text(encoding="utf-8"))
OUT = DATA / CFG["out"]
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


def register_viewer(out: Path) -> None:
    """Write viewer.json once in out for the live training viewer. Never stops the launch."""
    try:
        spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
        reg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reg)
        reg.register(out, "Gaddy silent-speech EMG: GPU front end F1g", kind="generic", run_log="run.log",
                     extra_logs=["launcher.log", "run.out"], pid_file="run.pid", total_runs=1,
                     note=f"{CFG['train']['epochs']} planned epochs, cap {CFG['budget']['cap_hours']} h.")
    except Exception as ex:  # noqa: BLE001
        print(f"live viewer registration skipped: {ex!r}", file=sys.stderr)


QUEUE_DATA = Path.home() / "bci-data"  # the queue entry's paths (pid_file, done_marker, ...) use ~/bci-data


def data_root_check(data: Path = DATA, queue_data: Path = QUEUE_DATA) -> tuple[int, str]:
    """The job writes under FIDETYPE_BCI_DATA; the queue watches ~/bci-data. Both must be the same folder."""
    try:
        same = data.resolve() == queue_data.resolve()
    except OSError as ex:
        return 2, f"cannot resolve the data roots: {ex!r}"
    if not same:
        return 2, f"FIDETYPE_BCI_DATA ({data}) is not the queue's data root ({queue_data}): unset it or fix the queue entry"
    return 0, ""


def preflight(out: Path = OUT) -> tuple[int, str]:
    """(0, "") if the run may be launched, else (exit code, why)."""
    code, why = data_root_check()
    if code:
        return code, why
    for f in ("pause", "stop"):
        if (out / f).exists():
            return 2, f"{out / f} exists: remove it first"
    if (out / "DONE").exists():
        return 2, f"{out / 'DONE'} exists: the run is finished (see run.log)"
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
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "gpu_frontend.py")]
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
