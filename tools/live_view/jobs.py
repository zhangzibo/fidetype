"""Job registry for the live training viewer. Standard library only. READ ONLY on every job folder.

A job is a folder with a runner log. The registry finds, with no per-job code:
- REGISTERED jobs: ``~/bci-data/derived/<name>/viewer.json``, written ONCE by the job at start
  (tools/live_view/register.py). It gives the name, kind, logs, pid file, total steps / runs and stages.
- GPU QUEUE jobs: ``<queue state>/runs/<run>/viewer.json``, written once by tools/gpu_queue/gpu_queue.py when it
  starts a job (job id, queue log, supervisor pid + process start time, job folder). The queue ``state.json`` is
  NEVER read (the queue runner replaces it by rename).
- UNREGISTERED jobs (fallback): any ``~/bci-data/derived/<name>/`` with a live ``run.pid`` / ``pid.txt`` (pid alive
  and its process started before the pid file was written: no pid reuse), or with a ``run.log`` / ``train.log`` /
  ``metrics.jsonl`` changed in the last ``RECENT_DAYS`` days. The loss curve then comes from the generic parser.
- the known job folders in ``KNOWN`` (E2 = p15-49, F3 = p15-54), the ``pid_file`` folders of
  ``tools/gpu_queue/queue.json`` (the repo file, only read), and M4-13 trainer runs in ``~/bci-data/runs/m4-13-*``.

A job is alive: its pid file (or its GPU queue supervisor) names a live process and no DONE / FAILED marker exists.
The active job ("on the GPU now") is the alive GPU job whose log changed last. The check only opens the process
for "query limited information" (no signal, no wait, no lock).

SAFETY RULE (measured 2026-11-28 on this machine): on Windows, os.replace(tmp, target) FAILS with
"Access is denied" while any other process holds target open for reading, even with FILE_SHARE_DELETE.
train.py writes latest.pt that way, and the E2 runner writes every JSON file (gpu_clock.json, DONE.json,
result.json, ...) that way. One read at the wrong moment would crash the job. So while a job is live, the viewer
OPENS only the files in SAFE_WHILE_LIVE (append-only logs, files written in place) and finished-run
final.pt files. Every other file of a live job is only stat()-ed (attribute-only handles do not block a
rename; measured: 0 failures in about 50,000 replaces under 2.8 M stat calls). tools/gpu_queue state files are
never read (the queue runner also writes them with os.replace). viewer.json files are written once (never
replaced), and the logs that a viewer.json names are append-only by the rule of register.py, so both are opened.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import logparse as LP  # noqa: E402

HOME = Path(os.environ.get("USERPROFILE") or Path.home())
BCI = Path(os.environ.get("FIDETYPE_BCI_DATA") or HOME / "bci-data").expanduser().absolute()
DERIVED = BCI / "derived"
RUNS = BCI / "runs"
LIVE = DERIVED / "live-view"  # the ONLY folder the viewer writes to
QUEUE = REPO / "tools" / "gpu_queue" / "queue.json"
QUEUE_STATE = Path(os.environ.get("FIDETYPE_GPU_QUEUE_STATE") or (DERIVED / "gpu-queue"))
REG_FILE = "viewer.json"
LOG_SUFFIXES = (".log", ".jsonl", ".out", ".txt")
PID_SLACK_S = 5.0  # a pid file is written after its process starts (by the launcher or the job itself)
RECENT_DAYS = 14
LIVE_LOG_AGE_S = 180  # a log written in the last 3 min also counts as a live job (a fresh launch)
SAFE_WHILE_LIVE = {"run.log", "train.log", "metrics.jsonl", "status.json", "run.pid", "pid.txt", "launcher.log",
                   "run.out", "DONE", "FAILED", "best.pt", REG_FILE}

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


def _read_proc(path: str) -> str:
    """Read a small /proc file with os.open / os.read (not open(): no job file is involved)."""
    fd = os.open(path, os.O_RDONLY)
    try:
        chunks = []
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks).decode("ascii", "replace")
    finally:
        os.close(fd)


def posix_start(pid: int) -> tuple[int, float] | None:
    """(identity, start time as epoch seconds) of a running, non-zombie process on Linux / macOS, else None.

    Linux: the start time in clock ticks after boot (/proc/<pid>/stat field 22). Other systems: ``ps -o lstart``
    (whole seconds). The identity is 0 when the start time cannot be read (no pid-reuse check then). The same
    function is in tools/gpu_queue/gpu_queue.py (its supervisor_ident on POSIX): keep the two the same.
    """
    try:
        os.kill(int(pid), 0)  # signal 0: an existence check only, no signal is sent
    except PermissionError:
        pass  # the process exists, it belongs to another user
    except (OSError, ValueError, OverflowError):
        return None
    try:
        rest = _read_proc(f"/proc/{int(pid)}/stat").rsplit(")", 1)[1].split()
        if rest[0] in ("Z", "X"):
            return None  # zombie: ended, not yet reaped
        ticks = int(rest[19])
        btime = 0.0
        for line in _read_proc("/proc/stat").splitlines():
            if line.startswith("btime "):
                btime = float(line.split()[1])
        return ticks, btime + ticks / float(os.sysconf("SC_CLK_TCK"))
    except (OSError, IndexError, ValueError):
        pass
    try:
        r = subprocess.run(["ps", "-o", "stat=", "-o", "lstart=", "-p", str(int(pid))], capture_output=True,
                           text=True, timeout=10, env={**os.environ, "LC_ALL": "C"})
        if r.returncode != 0 and not r.stdout.strip():
            return None  # ps found no such process (it ended after the kill check)
        stat, lstart = r.stdout.strip().split(None, 1)
        if stat.startswith("Z"):
            return None
        t = time.mktime(time.strptime(" ".join(lstart.split()), "%a %b %d %H:%M:%S %Y"))
        return int(t), float(t)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0, 0.0


def proc_info(pid: int) -> dict | None:
    """{'alive', 'image', 'created'} of a pid, or None if no such process. Opens the process for query only."""
    if sys.platform != "win32":
        st = posix_start(pid)
        if st is None:
            return None
        return {"alive": True, "image": "", "created": st[0], "created_epoch": st[1]}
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
        return {"alive": alive, "image": image, "created": created,
                "created_epoch": (created / 1e7 - 11644473600.0) if created else 0.0}
    finally:
        _k32.CloseHandle(h)


def pid_alive(pid_file: Path) -> tuple[bool, int | None]:
    """(alive, pid) of the pid in a pid file. Alive = the process runs, is python, and started before the pid
    file was last written (+ PID_SLACK_S): a process that started later reuses an old pid and does not count."""
    pf = Path(pid_file)
    try:
        mtime = pf.stat().st_mtime
        pid = int(pf.read_text(encoding="utf-8").split()[0])
    except (OSError, ValueError, IndexError):
        return False, None
    info = proc_info(pid)
    ok = bool(info and info["alive"] and ("python" in info["image"].lower() or not info["image"]))
    if ok and info.get("created_epoch") and info["created_epoch"] > mtime + PID_SLACK_S:
        ok = False  # pid reuse: this process is newer than the pid file
    return ok, pid


def ident_alive(pid, ident) -> bool:
    """True if pid runs and its process start time (Windows FILETIME, as tools/gpu_queue stores it) is ident."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    info = proc_info(pid)
    if not (info and info["alive"]):
        return False
    return ident is None or not info["created"] or int(ident) == int(info["created"])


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


def _mtime(p: Path) -> float | None:
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def _rel_inside(folder: Path, rel) -> Path | None:
    """folder / rel if rel is a relative path that stays inside folder, else None."""
    if not isinstance(rel, str) or not rel:
        return None
    s = rel.replace("\\", "/")
    if s.startswith("/") or (len(s) > 1 and s[1] == ":") or ".." in s.split("/"):
        return None
    return folder / s


def read_registration(folder: Path) -> dict | None:
    """The checked viewer.json of a job folder, or None. Written once by the job (register.py): safe to open."""
    f = Path(folder)
    if not (f / REG_FILE).exists():
        return None
    d = LP.read_json(f / REG_FILE)
    if not isinstance(d, dict) or d.get("schema") != 1:
        return None
    logs = d.get("logs") if isinstance(d.get("logs"), dict) else {}

    def log(rel):
        p = _rel_inside(f, rel)
        return p if (p is not None and p.name.lower().endswith(LOG_SUFFIXES)) else None
    stages = []
    for st in d.get("stages") or []:
        if isinstance(st, dict) and isinstance(st.get("key"), str):
            stages.append({"key": st["key"][:60], "label": str(st.get("label") or st["key"])[:120],
                           "desc": str(st.get("desc") or "")[:300]})
    pid = _rel_inside(f, d.get("pid_file")) if d.get("pid_file") else None

    def pos_int(v):
        return int(v) if isinstance(v, (int, float)) and v > 0 else None
    return {"name": str(d.get("name") or f.name)[:200], "kind": d.get("kind") if d.get("kind") in
            ("e2", "f3", "m413", "generic") else None, "run_log": log(logs.get("run")),
            "curve_log": log(logs.get("curve")), "extra_logs": [x for x in map(log, logs.get("extra") or []) if x],
            "pid_file": pid, "total_steps": pos_int(d.get("total_steps")), "total_runs": pos_int(d.get("total_runs")),
            "stages": stages or None, "gpu": d.get("gpu") is not False, "task": d.get("task"),
            "note": d.get("note"), "created": d.get("created")}


def queue_registrations() -> dict[str, dict]:
    """GPU queue job id -> the newest viewer.json that gpu_queue.py wrote in ``<state>/runs/<run>/`` (written
    once at the start of that run). Recent runs only (RECENT_DAYS) or a live supervisor. state.json is never read."""
    out: dict[str, dict] = {}
    now = time.time()
    try:
        runs = [e for e in os.scandir(QUEUE_STATE / "runs") if e.is_dir()]
    except OSError:
        return out
    for e in runs:
        rp = Path(e.path) / REG_FILE
        mt = _mtime(rp)
        if mt is None:
            continue
        d = LP.read_json(rp)
        if not isinstance(d, dict) or d.get("schema") != 1 or not isinstance(d.get("name"), str):
            continue
        alive = ident_alive(d.get("supervisor_pid"), d.get("supervisor_ident"))
        if now - mt > RECENT_DAYS * 86400 and not alive:
            continue
        log = d.get("log")
        rec = {"id": d["name"][:80], "run_dir": Path(e.path), "mtime": mt, "alive": alive,
               "supervisor_pid": d.get("supervisor_pid"), "supervisor_ident": d.get("supervisor_ident"),
               "log": Path(log) if isinstance(log, str) and log.lower().endswith(LOG_SUFFIXES) else None,
               "job_folder": Path(d["job_folder"]) if isinstance(d.get("job_folder"), str) else None,
               "note": d.get("note"), "gpu": d.get("gpu") is not False}
        if rec["id"] not in out or mt > out[rec["id"]]["mtime"]:
            out[rec["id"]] = rec
    return out


def _new_job(jid: str, folder: Path, kind: str, label: str, source: str) -> dict:
    return {"id": jid, "folder": folder, "kind": kind, "label": label, "source": source,
            "run_log": folder / "run.log", "curve_log": None, "extra_logs": [], "pid_files": [folder / "run.pid"],
            "queue": None, "gpu": True, "total_steps": None, "total_runs": None, "stages": None,
            "registered": False, "task": None}


def _apply_registration(job: dict, reg: dict | None) -> None:
    if not reg:
        return
    job.update(registered=True, label=reg["name"], gpu=reg["gpu"], task=reg["task"])
    if reg["kind"]:
        job["kind"] = reg["kind"]
    for k in ("run_log", "curve_log", "total_steps", "total_runs", "stages"):
        if reg[k] is not None:
            job[k] = reg[k]
    job["extra_logs"] = list(reg["extra_logs"])
    if reg["pid_file"] is not None:
        job["pid_files"] = [reg["pid_file"]]
    job["source"] = "registered"


def _attach_queue(job: dict, q: dict) -> None:
    job["queue"] = q
    if q["log"] is not None and q["log"] not in job["extra_logs"] and q["log"] != job["run_log"]:
        job["extra_logs"].append(q["log"])
    if "(GPU queue)" not in job["label"]:
        job["label"] = f"{job['label']} (GPU queue: {q['id']})" if job["label"] != q["id"] else f"{q['id']} (GPU queue)"


def _has_live_pid(folder: Path) -> bool:
    return any(pid_alive(folder / n)[0] for n in ("run.pid", "pid.txt") if (folder / n).exists())


def discover() -> dict[str, dict]:
    """id -> job dict (see _new_job). No file content is parsed here except viewer.json files and small heads."""
    jobs: dict[str, dict] = {}
    now = time.time()
    for name, meta in KNOWN.items():
        f = DERIVED / name
        if f.is_dir():
            jobs[name] = _new_job(name, f, meta["kind"], meta["label"], "known")
    for name, qid in _queue_folders().items():
        f = DERIVED / name
        if name in jobs or not LP.safe_id(name):
            continue
        if f.is_dir() and ((f / "run.log").exists() or (f / REG_FILE).exists()):
            jobs[name] = _new_job(name, f, LP.detect_kind(f), f"{qid} (GPU queue)", "queue")
    try:
        entries = list(os.scandir(DERIVED))
    except OSError:
        entries = []
    for e in entries:
        if not e.is_dir() or e.name in ("live-view", "gpu-queue") or not LP.safe_id(e.name):
            continue
        f = Path(e.path)
        if e.name not in jobs:
            reg_t = _mtime(f / REG_FILE)
            log_t = max([t for t in (_mtime(f / n) for n in ("run.log", "train.log", "metrics.jsonl")) if t] or [0])
            recent = (reg_t is not None or log_t) and max(reg_t or 0, log_t) > now - RECENT_DAYS * 86400
            if not recent and not _has_live_pid(f):
                continue
            jobs[e.name] = _new_job(e.name, f, LP.detect_kind(f), e.name, "found")
            if (f / "pid.txt").exists() and not (f / "run.pid").exists():
                jobs[e.name]["pid_files"] = [f / "pid.txt"]
        _apply_registration(jobs[e.name], read_registration(f))
    try:
        runs = [e for e in os.scandir(RUNS) if e.is_dir() and e.name.startswith("m4-13-")]
    except OSError:
        runs = []
    for e in runs:
        tl = Path(e.path) / "train.log"
        jid = f"runs.{e.name}"
        if tl.exists() and LP.safe_id(jid):
            jobs[jid] = _new_job(jid, Path(e.path), "m413", f"M4-13 trainer run {e.name}", "runs")
            jobs[jid]["pid_files"] = [Path(e.path) / "pid.txt"]
    for qid, q in queue_registrations().items():
        jf = q["job_folder"]
        name = jf.name if jf is not None else None
        if name and name in jobs and jobs[name]["folder"] == jf:
            _attach_queue(jobs[name], q)
            continue
        if name and jf.parent == DERIVED and LP.safe_id(name) and jf.is_dir():
            jobs[name] = _new_job(name, jf, LP.detect_kind(jf), qid, "queue")
            _apply_registration(jobs[name], read_registration(jf))
            _attach_queue(jobs[name], q)
            continue
        jid = f"queue.{qid}"
        if not LP.safe_id(jid):
            continue
        j = _new_job(jid, q["run_dir"], "generic", qid, "queue")
        j.update(run_log=q["log"] or (q["run_dir"] / "none.log"), pid_files=[], gpu=q["gpu"])
        _attach_queue(j, q)
        jobs[jid] = j
    return jobs


def job_logs(job: dict) -> list[Path]:
    """Every log path of a job (stat-ed for times; all are append-only logs)."""
    f = job["folder"]
    out = [job.get("run_log") or f / "run.log", f / "train.log"]
    if job.get("curve_log"):
        out.append(job["curve_log"])
    out += list(job.get("extra_logs") or [])
    tf = trainer_folder(job) if job["kind"] == "e2" else None
    if tf is not None:
        out.append(tf / "train.log")
    return out


def last_write(job: dict) -> float | None:
    ts = [t for t in (_mtime(p) for p in job_logs(job)) if t]
    return max(ts) if ts else None


def job_alive(job: dict) -> tuple[bool, int | None]:
    f = job["folder"]
    if job["kind"] == "m413":
        st = LP.read_json(f / "status.json", {}) or {}
        ok, pid = pid_alive(f / "pid.txt")
        return ok and st.get("status") == "running", pid
    if (f / "DONE").exists() or (f / "FAILED").exists():
        return False, None
    for pf in job.get("pid_files", [f / "run.pid"]):
        ok, pid = pid_alive(pf)
        if ok:
            return True, pid
    q = job.get("queue")
    if q and ident_alive(q.get("supervisor_pid"), q.get("supervisor_ident")):
        return True, q.get("supervisor_pid")
    return False, None


def job_state(job: dict, active: str | None) -> str:
    """'gpu' (on the GPU now), 'running', 'done', 'failed' or 'stopped'. Stat / process query only."""
    f = job["folder"]
    if job["id"] == active:
        return "gpu"
    if job_alive(job)[0]:
        return "running"
    if (f / "DONE").exists():
        return "done"
    if job["kind"] == "m413" and (LP.read_json(f / "status.json", {}) or {}).get("status") == "done":
        return "done"
    if (f / "FAILED").exists():
        return "failed"
    return "stopped"


def is_live(job: dict) -> bool:
    """Live for the safety rule: the process runs, or a log of the job changed in the last LIVE_LOG_AGE_S."""
    if job_alive(job)[0]:
        return True
    now = time.time()
    for p in job_logs(job):
        t = _mtime(p)
        if t is not None and now - t < LIVE_LOG_AGE_S:
            return True
    return False


def safe_to_open(job: dict, path: Path, live: bool | None = None) -> bool:
    """True if the viewer may open path of job for reading now (see the SAFETY RULE above)."""
    live = is_live(job) if live is None else live
    if not live:
        return True
    p = Path(path)
    if p.name in SAFE_WHILE_LIVE or p in job_logs(job):
        return True
    if p.name == "final.pt" and (p.parent / "DONE.json").exists():
        try:
            return time.time() - p.stat().st_mtime > 600
        except OSError:
            return False
    return False


def active_job(jobs: dict[str, dict]) -> str | None:
    """The alive GPU job ("on the GPU now"); if several, the one whose log changed last. A job registered with
    gpu false is never the active job."""
    live = [jid for jid, j in jobs.items() if j.get("gpu", True) and job_alive(j)[0]]
    if not live:
        return None
    return max(live, key=lambda jid: last_write(jobs[jid]) or 0.0)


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
