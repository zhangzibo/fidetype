r"""Register a GPU job with the live training viewer: write ``viewer.json`` ONCE in the job folder at start.

Rule for every GPU runner (see tools/live_view/README.md): call ``register(...)`` in the launcher (or at the top of
the runner) BEFORE the training starts. The file is written once and never again, so a later read by the viewer
can never collide with a save of the job (on Windows, os.replace fails while another process holds the target
open). A second call for the same folder does nothing (a resume keeps the first file).

Python (standard library only; a launcher that runs with ``-I`` loads it by path)::

    import importlib.util
    spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
    reg = importlib.util.module_from_spec(spec); spec.loader.exec_module(reg)
    reg.register(OUT, "My experiment (P15-xx)", kind="f3", total_runs=40,
                 stages=[("prep", "Prepare the data", "Read the recordings.")])

PowerShell from the repository root, with FIDETYPE_BCI_DATA set::

    $job = Join-Path $env:FIDETYPE_BCI_DATA "derived\my-job"
    .\.venv\Scripts\python.exe -I tools/live_view/register.py "$job" --name "My job" --kind generic `
        --curve-log metrics.jsonl --total-steps 30000

Fields of viewer.json (schema 1): ``name``, ``kind`` (e2 | f3 | m413 | generic), ``logs`` (``run``: the main
text log, ``curve``: a log with step / loss records, ``extra``: more append-only logs; all paths relative to the
job folder), ``pid_file`` (relative), ``total_steps``, ``total_runs``, ``stages`` ([{key, label, desc}]), ``gpu``,
``task``, ``note``, ``created``. Every log named here MUST be append-only (the viewer opens it while the job runs).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

SCHEMA = 1
FILE = "viewer.json"
KINDS = ("e2", "f3", "m413", "generic")
LOG_SUFFIXES = (".log", ".jsonl", ".out", ".txt")


def _rel(p: str | None, what: str, suffixes: tuple[str, ...] | None = LOG_SUFFIXES) -> str | None:
    """A relative path inside the job folder (no '..', no drive), with an append-only log suffix."""
    if p is None:
        return None
    s = str(p).replace("\\", "/")
    if not s or s.startswith("/") or re.match(r"^[A-Za-z]:", s) or ".." in s.split("/"):
        raise ValueError(f"{what}: {p!r} must be a relative path inside the job folder")
    if suffixes and not s.lower().endswith(suffixes):
        raise ValueError(f"{what}: {p!r} must be an append-only log ({', '.join(suffixes)})")
    return s


def _stages(stages) -> list[dict] | None:
    if stages is None:
        return None
    out = []
    for s in stages:
        if isinstance(s, dict):
            key, label, desc = s.get("key"), s.get("label"), s.get("desc", "")
        else:
            key, label, desc = (list(s) + ["", ""])[:3]
        if not key or not isinstance(key, str):
            raise ValueError(f"stage {s!r}: a key is required")
        out.append({"key": key, "label": str(label or key), "desc": str(desc or "")})
    return out


def build(name: str, kind: str = "generic", run_log: str | None = "run.log", curve_log: str | None = None,
          extra_logs: list[str] | None = None, pid_file: str | None = "run.pid", total_steps: int | None = None,
          total_runs: int | None = None, stages=None, gpu: bool = True, task: str | None = None,
          note: str | None = None) -> dict:
    """The viewer.json content (checked). Raises ValueError on a bad field."""
    if not isinstance(name, str) or not name.strip() or len(name) > 200:
        raise ValueError("name: 1-200 characters")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    logs = {"run": _rel(run_log, "run_log"), "curve": _rel(curve_log, "curve_log"),
            "extra": [_rel(x, "extra_logs") for x in (extra_logs or [])]}
    return {"schema": SCHEMA, "name": name.strip(), "kind": kind, "logs": logs,
            "pid_file": _rel(pid_file, "pid_file", (".pid", ".txt")),
            "total_steps": int(total_steps) if total_steps else None,
            "total_runs": int(total_runs) if total_runs else None,
            "stages": _stages(stages), "gpu": bool(gpu), "task": task, "note": (note or None) and str(note)[:500],
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "source": "register"}


def write_once(path: Path, obj: dict) -> bool:
    """Write JSON to path only if it does not exist. The full file appears at once (temp file + rename that
    never replaces). True if written, False if the file was there already."""
    path = Path(path)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    try:
        if os.name == "nt":
            os.rename(tmp, path)  # fails if path exists: never replaces
        else:
            os.link(tmp, path)  # fails if path exists
        return True
    except FileExistsError:
        return False
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def register(folder: Path | str, name: str, **kw) -> Path | None:
    """Write <folder>/viewer.json once. Returns its path if written now, None if it exists (or on a disk error:
    the viewer must never stop a GPU job). Bad fields raise ValueError (a coding error: fix the launcher)."""
    obj = build(name, **kw)
    p = Path(folder) / FILE
    try:
        return p if write_once(p, obj) else None
    except OSError as ex:
        print(f"live viewer: could not write {p}: {ex!r} (the job goes on)", file=sys.stderr)
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="write viewer.json once in a job folder (live training viewer)")
    ap.add_argument("folder")
    ap.add_argument("--name", required=True)
    ap.add_argument("--kind", default="generic", choices=KINDS)
    ap.add_argument("--run-log", default="run.log")
    ap.add_argument("--curve-log", default=None)
    ap.add_argument("--extra-log", action="append", default=[])
    ap.add_argument("--pid-file", default="run.pid")
    ap.add_argument("--total-steps", type=int, default=None)
    ap.add_argument("--total-runs", type=int, default=None)
    ap.add_argument("--no-gpu", action="store_true")
    ap.add_argument("--task", default=None)
    a = ap.parse_args(argv)
    p = register(a.folder, a.name, kind=a.kind, run_log=a.run_log, curve_log=a.curve_log, extra_logs=a.extra_log,
                 pid_file=a.pid_file, total_steps=a.total_steps, total_runs=a.total_runs, gpu=not a.no_gpu,
                 task=a.task)
    print(f"wrote {p}" if p else f"{Path(a.folder) / FILE} exists: nothing written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
