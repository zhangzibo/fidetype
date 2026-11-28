"""Job registry for the live training viewer. Standard library only. READ ONLY on every job folder.

A job is a folder with a runner log. The registry finds:
- the known job folders in ``KNOWN`` (E2 = p15-49, F3 = p15-54),
- the job folders named by ``tools/gpu_queue/queue.json`` (its ``pid_file`` folders; the file is only read),
- any ``~/bci-data/derived/<name>/run.log`` changed in the last ``RECENT_DAYS`` days,
- M4-13 trainer runs in ``~/bci-data/runs/m4-13-*`` (``train.log``).

The active job: its pid file names a live process and no DONE / FAILED marker exists. The check only opens the
process for "query limited information" (no signal, no wait, no lock).

SAFETY RULE (measured 2026-11-28 on this machine): on Windows, os.replace(tmp, target) FAILS with
"Access is denied" while any other process holds target open for reading, even with FILE_SHARE_DELETE.
train.py writes latest.pt that way, and the E2 runner writes every JSON file (gpu_clock.json, DONE.json,
result.json, ...) that way. One read at the wrong moment would crash the job. So while a job is live, the viewer
OPENS only the files in SAFE_WHILE_LIVE (append-only logs, files written in place) and finished-run
final.pt files. Every other file of a live job is only stat()-ed (attribute-only handles do not block a
rename; measured: 0 failures in about 50,000 replaces under 2.8 M stat calls). tools/gpu_queue state files are
never read (the queue runner also writes them with os.replace).
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import logparse as LP  # noqa: E402

HOME = Path(os.environ.get("USERPROFILE") or Path.home())
BCI = HOME / "bci-data"
DERIVED = BCI / "derived"
RUNS = BCI / "runs"
LIVE = DERIVED / "live-view"  # the ONLY folder the viewer writes to
QUEUE = REPO / "tools" / "gpu_queue" / "queue.json"
RECENT_DAYS = 14
LIVE_LOG_AGE_S = 180  # a log written in the last 3 min also counts as a live job (a fresh launch)
SAFE_WHILE_LIVE = {"run.log", "train.log", "metrics.jsonl", "status.json", "run.pid", "pid.txt", "launcher.log",
                   "run.out", "DONE", "FAILED", "best.pt"}

KNOWN = {
    "p15-49": {"label": "E2 self-teaching on T15 (P15-49)", "kind": "e2"},
    "p15-54": {"label": "F3 small data on FALCON H2 (P15-54)", "kind": "f3"},
}


# ---------------------------------------------------------------------------
# processes (Windows; read only)
# ---------------------------------------------------------------------------

if sys.platform == "win32":
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    _k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    _k32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD))
    _QUERY_LIMITED = 0x1000
    _STILL_ACTIVE = 259


def proc_info(pid: int) -> dict | None:
    """{'alive', 'image', 'created'} of a pid, or None if no such process. Opens the process for query only."""
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
        except OSError:
            return None
        return {"alive": True, "image": "", "created": 0}
    h = _k32.OpenProcess(_QUERY_LIMITED, False, int(pid))
    if not h:
        return None
    try:
        code = wintypes.DWORD()
        alive = bool(_k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == _STILL_ACTIVE
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        image = buf.value if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
        ft = [wintypes.FILETIME() for _ in range(4)]
        created = 0
        if _k32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
            created = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime
        return {"alive": alive, "image": image, "created": created}
    finally:
        _k32.CloseHandle(h)


def pid_alive(pid_file: Path) -> tuple[bool, int | None]:
    try:
        pid = int(Path(pid_file).read_text(encoding="utf-8").split()[0])
    except (OSError, ValueError, IndexError):
        return False, None
    info = proc_info(pid)
    ok = bool(info and info["alive"] and ("python" in info["image"].lower() or not info["image"]))
    return ok, pid


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------


def _queue_folders() -> dict[str, str]:
    out = {}
    q = LP.read_json(QUEUE, {}) or {}
    for j in q.get("jobs", []):
        pf = j.get("pid_file")
        if not pf:
            continue
        p = Path(os.path.expanduser(pf.replace("~", str(HOME), 1) if pf.startswith("~") else pf))
        out[p.parent.name] = j.get("id", p.parent.name)
    for pf in q.get("guard_pid_files", []):
        p = Path(pf.replace("~", str(HOME), 1) if pf.startswith("~") else pf)
        out.setdefault(p.parent.name, p.parent.name)
    return out


def discover() -> dict[str, dict]:
    """id -> {'id', 'folder', 'kind', 'label', 'source'} (no file content is parsed here except small heads)."""
    jobs: dict[str, dict] = {}
    now = time.time()
    for name, meta in KNOWN.items():
        f = DERIVED / name
        if f.is_dir():
            jobs[name] = {"id": name, "folder": f, "kind": meta["kind"], "label": meta["label"], "source": "known"}
    for name, qid in _queue_folders().items():
        f = DERIVED / name
        if name in jobs or not LP.safe_id(name):
            continue
        if f.is_dir() and (f / "run.log").exists():
            jobs[name] = {"id": name, "folder": f, "kind": LP.detect_kind(f), "label": f"{qid} (GPU queue)",
                          "source": "queue"}
    try:
        entries = list(os.scandir(DERIVED))
    except OSError:
        entries = []
    for e in entries:
        if not e.is_dir() or e.name in jobs or e.name in ("live-view", "gpu-queue") or not LP.safe_id(e.name):
            continue
        rl = Path(e.path) / "run.log"
        try:
            if now - rl.stat().st_mtime > RECENT_DAYS * 86400:
                continue
        except OSError:
            continue
        f = Path(e.path)
        jobs[e.name] = {"id": e.name, "folder": f, "kind": LP.detect_kind(f), "label": e.name, "source": "recent"}
    try:
        runs = [e for e in os.scandir(RUNS) if e.is_dir() and e.name.startswith("m4-13-")]
    except OSError:
        runs = []
    for e in runs:
        tl = Path(e.path) / "train.log"
        jid = f"runs.{e.name}"
        if tl.exists() and LP.safe_id(jid):
            jobs[jid] = {"id": jid, "folder": Path(e.path), "kind": "m413", "label": f"M4-13 trainer run {e.name}",
                         "source": "runs"}
    return jobs


def job_alive(job: dict) -> tuple[bool, int | None]:
    f = job["folder"]
    if job["kind"] == "m413":
        st = LP.read_json(f / "status.json", {}) or {}
        ok, pid = pid_alive(f / "pid.txt")
        return ok and st.get("status") == "running", pid
    if (f / "DONE").exists() or (f / "FAILED").exists():
        return False, None
    return pid_alive(f / "run.pid")


def is_live(job: dict) -> bool:
    """Live for the safety rule: the process runs, or a log of the job changed in the last LIVE_LOG_AGE_S."""
    if job_alive(job)[0]:
        return True
    now = time.time()
    logs = [job["folder"] / "run.log", job["folder"] / "train.log"]
    tf = trainer_folder(job) if job["kind"] == "e2" else None
    if tf is not None:
        logs.append(tf / "train.log")
    for p in logs:
        try:
            if now - p.stat().st_mtime < LIVE_LOG_AGE_S:
                return True
        except OSError:
            pass
    return False


def safe_to_open(job: dict, path: Path, live: bool | None = None) -> bool:
    """True if the viewer may open path of job for reading now (see the SAFETY RULE above)."""
    live = is_live(job) if live is None else live
    if not live:
        return True
    p = Path(path)
    if p.name in SAFE_WHILE_LIVE:
        return True
    if p.name == "final.pt" and (p.parent / "DONE.json").exists():
        try:
            return time.time() - p.stat().st_mtime > 600
        except OSError:
            return False
    return False


def active_job(jobs: dict[str, dict]) -> str | None:
    """The live job; if several, the one whose log changed last."""
    live = [jid for jid, j in jobs.items() if job_alive(j)[0]]
    if not live:
        return None

    def mtime(jid):
        j = jobs[jid]
        for n in ("run.log", "train.log"):
            try:
                return (j["folder"] / n).stat().st_mtime
            except OSError:
                pass
        return 0.0
    return max(live, key=mtime)


def trainer_folder(job: dict) -> Path | None:
    """The M4-13 trainer run folder of a job (E2: base/<run>; m413: the folder itself)."""
    f = job["folder"]
    if job["kind"] == "m413":
        return f
    if job["kind"] == "e2":
        b = f / "base"
        try:
            subs = [Path(e.path) for e in os.scandir(b) if e.is_dir() and e.name.startswith("m4-13-")]
        except OSError:
            subs = []
        return LP.newest([s / "train.log" for s in subs]).parent if subs else None
    return None


def checkpoints(job: dict, live: bool | None = None) -> list[Path]:
    """Checkpoint files of a job that are safe to open now, newest first (stat only, no read). While the job is
    live, latest.pt is left out (train.py replaces it by rename; see the SAFETY RULE)."""
    live = is_live(job) if live is None else live
    out: list[Path] = []
    tf = trainer_folder(job)
    if tf is not None:
        out += [tf / "best.pt"] if live else [tf / "latest.pt", tf / "best.pt"]
    if job["kind"] in ("f3", "generic"):
        f = job["folder"]
        try:
            for e in os.scandir(f):
                if e.is_dir():
                    for sub in (Path(e.path) / "final.pt",):
                        out.append(sub)
                    try:
                        for e2 in os.scandir(e.path):
                            if e2.is_dir():
                                out.append(Path(e2.path) / "final.pt")
                    except OSError:
                        pass
        except OSError:
            pass
    ex = []
    out = [p for p in out if safe_to_open(job, p, live)]
    for p in out:
        try:
            ex.append((p.stat().st_mtime, p))
        except OSError:
            pass
    return [p for _, p in sorted(ex, key=lambda x: -x[0])]
