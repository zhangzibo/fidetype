r"""Start the Plan A run (f3su.py all) fully detached, with no visible window.

Same pattern as the P15-54 launcher: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and, when Windows
allows it, CREATE_BREAKAWAY_FROM_JOB. Never use Start-Process -WindowStyle Hidden.

Run (repo root):        C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-same-user-pretraining\launch.py
CPU dry run (detached): ... launch.py smoke --out <scratch folder> [more f3su.py smoke options]
  (the child gets CUDA_VISIBLE_DEVICES=-1 and HIP_VISIBLE_DEVICES=-1, and --device cpu; an empty value does not
  hide the GPU on this machine)
Exit code 4 of f3su.py (see run.log) = waiting for a commit of results/session_roles.json or results/pretrain.json:
commit + push it, then run this again. Re-running resumes from the latest checkpoints (finished parts are skipped).
Remove the pause / stop file first. A FAILED marker of an earlier launch is renamed to FAILED.prev.
The launcher refuses to start while a pid of tools/gpu_queue/queue.json 'guard_pid_files' (another GPU job) is alive.
Before the start it writes viewer.json once in the output folder (tools/live_view/register.py), so the live
training viewer shows the run with its stage plan; a failed write never stops the launch.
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
OUT = DATA_ROOT / "derived/f3-same-user"
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020  # the GPU run gets Normal priority, whatever the caller's priority is
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000  # CPU smoke runs stay below the GPU job
VIEWER_STAGES = [
    ("prep", "Prepare the data", "Read the H2 trial tables and build the session roles of tracks F and O."),
    ("gate", "Check committed files", "The job goes on only if results/session_roles.json is committed."),
    ("pretrain", "Pretraining", "P and PD pretraining on the earlier sessions of each track (4 runs)."),
    ("gate1", "Check committed files", "The job goes on only if results/pretrain.json is committed."),
    ("F", "Track F runs", "R, P, PD and their deranged runs at 3 and 12 sentences per session, 5 seeds (cap 8 GPU h)."),
    ("O", "Track O runs", "The same run types at 3, 12 and 24 sentences per session, 5 seeds."),
    ("summary", "Summary", "Compute the outcome and write the results."),
]
VIEWER_RUNS = 154  # 4 pretraining runs + 60 track-F + 90 track-O target runs (C2 extras and re-seeds come on top)


def register_viewer(out: Path, stage: str) -> None:
    """Write viewer.json once in out for the live training viewer. Never stops the launch."""
    try:
        spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
        reg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reg)
        reg.register(out, "Plan A: same-user pretraining with controls" + (" - smoke" if stage != "all" else ""),
                     kind="f3", run_log="run.log", extra_logs=["launcher.log", "run.out"], pid_file="run.pid",
                     total_runs=VIEWER_RUNS if stage == "all" else None, stages=VIEWER_STAGES,
                     note="154 planned runs; the C2 rule can add 2 more deranged runs per slot.")
    except Exception as ex:  # noqa: BLE001
        print(f"live viewer registration skipped: {ex!r}", file=sys.stderr)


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
    try:
        q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
        return [Path(os.path.expanduser(p)) for p in q.get("guard_pid_files", [])]
    except Exception:  # noqa: BLE001
        return []


def main(argv: list[str] | None = None) -> int:
    """argv: [] -> 'all' (the GPU run); ['smoke', '--out', DIR, ...] -> a detached CPU dry run into DIR."""
    args = sys.argv[1:] if argv is None else list(argv)
    stage = args[0] if args else "all"
    extra = args[1:]
    if stage not in ("all", "smoke") or (stage == "all" and extra):
        print("usage: launch.py | launch.py smoke --out DIR [options]", file=sys.stderr)
        return 2
    out = OUT
    env = dict(os.environ)
    env["FIDETYPE_BCI_DATA"] = str(DATA_ROOT)
    if stage == "smoke":
        if "--out" not in extra:
            print("smoke needs --out DIR (never the result folder)", file=sys.stderr)
            return 2
        out = Path(extra[extra.index("--out") + 1]).resolve()
        if out == OUT.resolve():
            print("smoke never runs in the result folder", file=sys.stderr)
            return 2
        env["CUDA_VISIBLE_DEVICES"] = "-1"
        env["HIP_VISIBLE_DEVICES"] = "-1"
        extra = extra + ["--device", "cpu"]
    else:
        for g in guard_files():
            if g.resolve() != (out / "run.pid").resolve() and alive(g):
                print(f"another GPU job runs (pid file {g}): wait for it", file=sys.stderr)
                return 2
    out.mkdir(parents=True, exist_ok=True)
    for f in ("pause", "stop"):
        if (out / f).exists():
            print(f"{out / f} exists: remove it first", file=sys.stderr)
            return 2
    if (out / "DONE").exists():
        print(f"{out / 'DONE'} exists: the run is finished", file=sys.stderr)
        return 2
    pid = out / "run.pid"
    old = alive(pid)
    if old:
        print(f"pid {old} is still running: stop it first (README)", file=sys.stderr)
        return 2
    if (out / "FAILED").exists():
        os.replace(out / "FAILED", out / "FAILED.prev")
    register_viewer(out, stage)
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "f3su.py"), stage] + extra
    fh = open(out / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | (
        NORMAL_PRIORITY_CLASS if stage == "all" else BELOW_NORMAL_PRIORITY_CLASS)
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, close_fds=True, env=env)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:  # the caller's job does not allow breakaway
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    pid.write_text(str(p.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched {stage} pid {p.pid} breakaway={breakaway}\n"
    with open(out / "launcher.log", "a", encoding="utf-8") as lf:
        lf.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
