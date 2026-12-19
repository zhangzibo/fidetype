r"""Start the P15-70 (Plan B) run (emgseeds.py all) fully detached, with no visible window.

Same pattern as the P15-54 launcher: CREATE_NO_WINDOW (hidden console), CREATE_NEW_PROCESS_GROUP and, when Windows
allows it, CREATE_BREAKAWAY_FROM_JOB. Never use Start-Process -WindowStyle Hidden.

Run (repo root): C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-emg-vs-scratch-seeds\launch.py
CPU dry run (scratch folder, never the result folder): ... launch.py smoke --out <scratch folder>
Exit code 4 of emgseeds.py (see run.log) = waiting for a commit of results/session_roles.json: commit + push it, then
run this again. Re-running resumes from the latest checkpoints (finished runs are skipped). Remove the pause / stop
file first. A FAILED marker of an earlier launch is renamed to FAILED.prev. emgseeds.py keeps the machine awake.
Before the start it writes viewer.json once in the output folder (tools/live_view/register.py), so the live
training viewer shows the run with its stage plan; a failed write never stops the launch.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/f3-emg-seeds"
GPU_PY = Path(r"C:\venvs\fidetype-rocm\Scripts\python.exe")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020  # the GPU run gets Normal priority, whatever the caller's priority is
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000  # CPU smoke runs stay below the GPU job
VIEWER_STAGES = [
    ("prep", "Prepare the data", "Read the H2 trial tables and build the session groups."),
    ("gate", "Check committed files", "The job goes on only if results/session_roles.json is committed."),
    ("F", "Group F runs", "E vs R at 12 sentences per session, 12 seeds (cap 6 GPU h)."),
    ("O", "Group O runs", "The same arms on the other group, 8 seeds."),
    ("summary", "Summary", "Compute the outcome and write the results."),
]
VIEWER_RUNS = 100  # plan slots (C2 extras come on top)


def register_viewer(out: Path, stage: str) -> None:
    """Write viewer.json once in out for the live training viewer. Never stops the launch."""
    try:
        spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
        reg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reg)
        reg.register(out, "Plan B: E vs R at 12 sentences per session (P15-70)" + (" - smoke" if stage != "all" else ""),
                     kind="f3", run_log="run.log", extra_logs=["launcher.log", "run.out"], pid_file="run.pid",
                     total_runs=VIEWER_RUNS if stage == "all" else None, stages=VIEWER_STAGES, task="P15-70",
                     note="100 planned runs; the C2 rule can add 2 more deranged runs per slot.")
    except Exception as ex:  # noqa: BLE001
        print(f"live viewer registration skipped: {ex!r}", file=sys.stderr)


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
    register_viewer(out, stage)
    cmd = [str(GPU_PY), "-I", "-u", str(HERE / "emgseeds.py"), stage] + ([] if stage == "all" else ["--out", str(out)])
    fh_out = open(out / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | (
        NORMAL_PRIORITY_CLASS if stage == "all" else BELOW_NORMAL_PRIORITY_CLASS)
    kw = dict(cwd=ROOT, env=dict(os.environ, FIDETYPE_BCI_DATA=str(DATA_ROOT)), stdin=subprocess.DEVNULL, stdout=fh_out, stderr=subprocess.STDOUT, close_fds=True)
    if stage != "all":  # CPU smoke: hide the GPU (an empty value does not hide it on this ROCm build; -1 does)
        kw["env"] = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1")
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
