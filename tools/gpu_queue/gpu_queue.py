r"""GPU queue runner (P8-08): start the next approved GPU job when the one before it ends. Python stdlib only.

One-shot commands (a scheduler or the orchestrator runs ``tick`` about every 30 min):

  python tools/gpu_queue/gpu_queue.py validate          check the queue file, change nothing
  python tools/gpu_queue/gpu_queue.py status [--json]   show the state and the next action, change nothing
  python tools/gpu_queue/gpu_queue.py tick [--dry-run]  detect the end of the current job, act on its exit code,
                                                        start the next approved job if the rules allow it
  python tools/gpu_queue/gpu_queue.py requeue ID --note TEXT
                                                        a human clears a stop state of job ID (for example after
                                                        the gate file is committed); the next tick may start it

Rules (see README.md):
  * Only jobs with ``"approved": true`` run, in queue order. A job that is not approved blocks the jobs after it.
  * Never more than one job at a time. Guard pid files (other GPU runs) must not point at a live process.
  * Exit code 0 (and the ``done_marker`` file, if the job names one) -> done; the next job may start.
  * Exit code 4 -> ``waiting_at_gate``; 2 -> ``refused``; 3 -> ``paused``; 5 -> ``data_stop``; another code ->
    ``failed`` (the ``fail_marker`` file exists) or ``killed``; the job ended with no exit code -> ``killed``.
    All of these stop the queue. The runner never retries, never restarts and never commits anything.
  * A job starts only when the ``gate_files`` of every job before it are committed and on origin/main, and its own
    gate files that exist on disk are committed too.

Launched processes get no visible window (CREATE_NO_WINDOW). A hidden supervisor process (``_supervise``) runs the
job command, waits for the job process and writes its exit code to ``<state>/runs/<run>/exit.json``. For a
detached launcher (``"mode": "detached"``, which prints ``... pid N``) the supervisor opens a handle to pid N and
waits on it, so the real exit code of the detached run is kept.

State (local, never committed): ``--state-dir`` or env ``FIDETYPE_GPU_QUEUE_STATE`` or
``~/bci-data/derived/gpu-queue``. Files: ``state.json``, ``actions.log`` (one JSON line per action), ``runs/``.

Live training viewer (tools/live_view): at each start the runner writes ``runs/<run>/viewer.json`` ONCE (job id,
job log, supervisor pid and process start time, job folder = the folder of ``pid_file`` or ``done_marker``). The
viewer finds every queue job from these files and never reads ``state.json``. A failed write never stops a start.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = Path(__file__).resolve().with_name("queue.json")
DEFAULT_STATE = Path.home() / "bci-data" / "derived" / "gpu-queue"
LOCK_STALE_S = 600

PENDING, RUNNING, DONE = "pending", "running", "done"
EXIT_STATUS = {2: "refused", 3: "paused", 4: "waiting_at_gate", 5: "data_stop"}
STOP_STATES = {"waiting_at_gate", "refused", "paused", "data_stop", "failed", "killed", "ended_without_done",
               "launch_error"}
JOB_KEYS = {"id", "approved", "command", "cwd", "log", "mode", "done_marker", "fail_marker", "pid_file",
            "gate_files", "note"}
PID_RE = re.compile(r"\bpid\s+(\d+)\b")

IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
NORMAL_PRIORITY_CLASS = 0x00000020  # GPU jobs run at Normal priority, whatever the caller's priority is


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------------------------------------------------------
# Processes (Windows: kernel32 through ctypes; other systems: os.kill / waitpid fallbacks)
# ---------------------------------------------------------------------------------------------------------------

if IS_WIN:
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    _k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    _k32.WaitForSingleObject.restype = wintypes.DWORD
    _k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    SYNCHRONIZE = 0x00100000
    QUERY_LIMITED = 0x1000
    STILL_ACTIVE = 259
    INFINITE = 0xFFFFFFFF


def _open(pid: int, access: int):
    h = _k32.OpenProcess(access, False, int(pid))
    return h or None


def _ctime(h) -> int:
    ft = [wintypes.FILETIME() for _ in range(4)]
    if not _k32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
        return 0
    return (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime


def proc_identity(pid: int) -> int | None:
    """A value that names this process instance (creation time on Windows), or None if pid is not running."""
    if not pid:
        return None
    if IS_WIN:
        h = _open(pid, QUERY_LIMITED)
        if h is None:
            return None
        try:
            code = wintypes.DWORD()
            if not _k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value != STILL_ACTIVE:
                return None
            return _ctime(h)
        finally:
            _k32.CloseHandle(h)
    st = posix_start(pid)
    return None if st is None else st[0]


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
    (whole seconds). The identity is 0 when the start time cannot be read (no pid-reuse check then).
    tools/live_view/jobs.py has the same function: keep the two the same.
    """
    try:
        os.kill(int(pid), 0)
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


def is_alive(pid: int | None, ident: int | None = None) -> bool:
    """True if pid runs and (when ident is given) is the same process instance as before (no pid reuse)."""
    if not pid:
        return False
    cur = proc_identity(int(pid))
    if cur is None:
        return False
    return ident is None or int(ident) == cur


def wait_pid(pid: int) -> tuple[int | None, int | None]:
    """Wait for a process that is not our child. Returns (exit code or None, identity or None)."""
    if IS_WIN:
        h = _open(pid, SYNCHRONIZE | QUERY_LIMITED)
        if h is None:
            return None, None
        try:
            ident = _ctime(h)
            _k32.WaitForSingleObject(h, INFINITE)
            code = wintypes.DWORD()
            if not _k32.GetExitCodeProcess(h, ctypes.byref(code)):
                return None, ident
            return int(code.value), ident
        finally:
            _k32.CloseHandle(h)
    while is_alive(pid):  # no exit code for a non-child on POSIX
        time.sleep(0.5)
    return None, None


def hidden_popen(cmd: list[str], cwd: str, out, detach: bool) -> subprocess.Popen:
    """Start cmd with no visible window and Normal priority. detach: also a new process group and (if allowed)
    breakaway from job."""
    kw = dict(cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, close_fds=True)
    if not IS_WIN:
        return subprocess.Popen(cmd, start_new_session=detach, **kw)
    flags = CREATE_NO_WINDOW | NORMAL_PRIORITY_CLASS | (CREATE_NEW_PROCESS_GROUP if detach else 0)
    if detach:
        try:
            return subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        except OSError:  # the caller's job does not allow breakaway
            pass
    return subprocess.Popen(cmd, creationflags=flags, **kw)


# ---------------------------------------------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------------------------------------------

def read_json(p: Path, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json(p: Path, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def write_once_json(p: Path, obj) -> bool:
    """Write JSON only if p does not exist; the full file appears at once (temp file + a rename that never
    replaces). For files that other processes read while a job runs (the live viewer's viewer.json)."""
    p = Path(p)
    if p.exists():
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        if IS_WIN:
            os.rename(tmp, p)  # fails if p exists
        else:
            os.link(tmp, p)  # fails if p exists
        return True
    except FileExistsError:
        return False
    finally:
        tmp.unlink(missing_ok=True)


def resolve(path: str | None, base: Path) -> Path | None:
    if not path:
        return None
    p = Path(os.path.expandvars(os.path.expanduser(path)))
    return p if p.is_absolute() else (base / p)


# ---------------------------------------------------------------------------------------------------------------
# Queue
# ---------------------------------------------------------------------------------------------------------------

def validate_queue(q: dict) -> list[str]:
    errs = []
    if not isinstance(q, dict) or not isinstance(q.get("jobs"), list):
        return ["the queue must be an object with a list 'jobs'"]
    seen = set()
    for i, j in enumerate(q["jobs"]):
        where = f"jobs[{i}]"
        if not isinstance(j, dict):
            errs.append(f"{where}: not an object")
            continue
        jid = j.get("id")
        if not isinstance(jid, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", jid or ""):
            errs.append(f"{where}: 'id' must be letters, digits, '.', '_' or '-'")
        elif jid in seen:
            errs.append(f"{where}: duplicate id {jid!r}")
        seen.add(jid)
        if not isinstance(j.get("approved"), bool):
            errs.append(f"{where}: 'approved' must be true or false")
        cmd = j.get("command")
        if not (isinstance(cmd, list) and cmd and all(isinstance(c, str) and c for c in cmd)):
            errs.append(f"{where}: 'command' must be a non-empty list of strings (no shell)")
        if j.get("mode", "foreground") not in ("foreground", "detached"):
            errs.append(f"{where}: 'mode' must be 'foreground' or 'detached'")
        if not isinstance(j.get("log"), str) or not j.get("log"):
            errs.append(f"{where}: 'log' (path of the job log) is required")
        if not isinstance(j.get("gate_files", []), list):
            errs.append(f"{where}: 'gate_files' must be a list")
        extra = set(j) - JOB_KEYS
        if extra:
            errs.append(f"{where}: unknown keys {sorted(extra)}")
    g = q.get("guard_pid_files", [])
    if not isinstance(g, list) or not all(isinstance(x, str) for x in g):
        errs.append("'guard_pid_files' must be a list of paths")
    return errs


# ---------------------------------------------------------------------------------------------------------------
# Git gate check (read-only: the runner never commits)
# ---------------------------------------------------------------------------------------------------------------

def git_committed(repo: Path, rel: str) -> tuple[bool, str]:
    """True if rel is tracked, has no local change and is the same on origin/main (local ref, no fetch)."""
    def git(*a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True,
                              creationflags=CREATE_NO_WINDOW if IS_WIN else 0)
    rel = Path(rel).as_posix()
    if not (repo / rel).exists():
        return False, "missing on disk"
    if git("ls-files", "--error-unmatch", "--", rel).returncode != 0:
        return False, "not tracked"
    if git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        return False, "local change not committed"
    if git("cat-file", "-e", f"origin/main:{rel}").returncode != 0:
        return False, "not on origin/main (push it)"
    if git("diff", "--quiet", "HEAD", "origin/main", "--", rel).returncode != 0:
        return False, "differs from origin/main (push it)"
    return True, "committed"


# ---------------------------------------------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------------------------------------------

class Runner:
    def __init__(self, queue_path: Path, state_dir: Path, repo: Path = ROOT, python: str = sys.executable,
                 out=None):
        self.queue_path = Path(queue_path)
        self.state_dir = Path(state_dir)
        self.repo = Path(repo)
        self.python = python
        self.out = out or sys.stdout
        self.queue = read_json(self.queue_path)
        if self.queue is None:
            raise SystemExit(f"queue file not found: {self.queue_path}")
        errs = validate_queue(self.queue)
        if errs:
            raise SystemExit("queue file errors:\n  " + "\n  ".join(errs))
        self.state = read_json(self.state_dir / "state.json", None) or {"version": 1, "jobs": {}, "current": None}

    # -- helpers -------------------------------------------------------------------------------------------------
    def say(self, msg: str) -> None:
        print(msg, file=self.out)

    def log(self, action: str, **kw) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        rec = {"time": now(), "action": action, **kw}
        with open(self.state_dir / "actions.log", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        self.say(f"{rec['time']} {action} " + " ".join(f"{k}={v}" for k, v in kw.items()))

    def save(self) -> None:
        write_json(self.state_dir / "state.json", self.state)

    def jobs(self) -> list[dict]:
        return self.queue["jobs"]

    def job(self, jid: str) -> dict | None:
        return next((j for j in self.jobs() if j["id"] == jid), None)

    def jstate(self, jid: str) -> dict:
        return self.state["jobs"].setdefault(jid, {"status": PENDING, "attempts": 0})

    def status_of(self, jid: str) -> str:
        return self.state["jobs"].get(jid, {}).get("status", PENDING)

    def path(self, p: str | None, j: dict | None = None) -> Path | None:
        base = resolve(j.get("cwd"), self.repo) if j and j.get("cwd") else self.repo
        return resolve(p, base)

    # -- end of the current job ----------------------------------------------------------------------------------
    def check_current(self, act: bool) -> str | None:
        """Returns None if no job runs, 'running' if it runs, else the new status of the ended job."""
        cur = self.state.get("current")
        if not cur:
            return None
        run = Path(cur["run_dir"])
        ex = read_json(run / "exit.json")
        sup = read_json(run / "sup.json", {})
        if ex is None:
            if is_alive(cur.get("supervisor_pid"), cur.get("supervisor_ident")):
                return RUNNING
            if sup.get("job_pid") and is_alive(sup["job_pid"], sup.get("job_ident")):
                return RUNNING  # the supervisor is gone, the detached job still runs: no exit code at its end
            ex = {"code": None, "source": "none", "why": "no exit code (supervisor and job are gone)"}
        j = self.job(cur["id"]) or {}
        code = ex.get("code")
        done_m = self.path(j.get("done_marker"), j)
        fail_m = self.path(j.get("fail_marker"), j)
        if code == 0 or (code is None and done_m is not None and done_m.exists()):
            new = DONE if (done_m is None or done_m.exists()) else "ended_without_done"
        elif code in EXIT_STATUS:
            new = EXIT_STATUS[code]
        elif code is None and ex.get("source") == "launcher-no-pid":
            new = "launch_error"
        else:
            new = "failed" if (fail_m is not None and fail_m.exists()) else "killed"
        if act:
            js = self.jstate(cur["id"])
            js.update(status=new, last_exit=code, ended=ex.get("ended", now()))
            self.state["current"] = None
            self.log("ended", job=cur["id"], status=new, exit=code, source=ex.get("source"))
            self.save()
        return new

    # -- choice of the next job ----------------------------------------------------------------------------------
    def next_action(self) -> tuple[str, dict | None, str]:
        """('start', job, why) | ('wait', job or None, why) | ('halt', job, why) | ('idle', None, why)."""
        if self.state.get("current"):
            return "wait", self.job(self.state["current"]["id"]), "a job runs"
        before: list[dict] = []
        for j in self.jobs():
            st = self.status_of(j["id"])
            if st == DONE:
                before.append(j)
                continue
            if st in STOP_STATES:
                return "halt", j, f"job {j['id']} is '{st}': a human must act, then run 'requeue {j['id']}'"
            if not j["approved"]:
                return "wait", j, f"next job {j['id']} is not approved"
            for b in before:
                for g in b.get("gate_files", []):
                    ok, why = git_committed(self.repo, g)
                    if not ok:
                        return "wait", j, f"gate file {g} of {b['id']}: {why}"
            for g in j.get("gate_files", []):
                if (self.repo / g).exists():
                    ok, why = git_committed(self.repo, g)
                    if not ok:
                        return "wait", j, f"own gate file {g}: {why}"
            busy = self.busy()
            if busy:
                return "wait", j, busy
            return "start", j, "approved, rules pass"
        return "idle", None, "no job left in the queue"

    def busy(self) -> str | None:
        """Never more than one GPU job: a live pid in a guard pid file or a job pid file blocks a start."""
        files = list(self.queue.get("guard_pid_files", [])) + [j["pid_file"] for j in self.jobs() if j.get("pid_file")]
        for f in files:
            p = resolve(f, self.repo)
            try:
                pid = int(p.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                continue
            if is_alive(pid):
                return f"pid {pid} in {p} still runs (one GPU job at a time)"
        return None

    # -- start -----------------------------------------------------------------------------------------------------
    def start(self, j: dict) -> None:
        js = self.jstate(j["id"])
        js["attempts"] = int(js.get("attempts", 0)) + 1
        run = self.state_dir / "runs" / f"{j['id']}-{time.strftime('%Y%m%d-%H%M%S')}-{js['attempts']}"
        run.mkdir(parents=True, exist_ok=True)
        cwd = self.path(j.get("cwd") or ".")
        spec = {"id": j["id"], "command": j["command"], "cwd": str(cwd), "log": str(self.path(j["log"], j)),
                "mode": j.get("mode", "foreground")}
        write_json(run / "job.json", spec)
        sup_out = open(run / "supervisor.out", "ab")
        try:
            p = hidden_popen([self.python, "-I", str(Path(__file__).resolve()), "_supervise", str(run)],
                             str(self.state_dir), sup_out, detach=True)
        finally:
            sup_out.close()
        ident = proc_identity(p.pid)
        self.register_viewer(j, run, spec, p.pid, ident)
        self.state["current"] = {"id": j["id"], "run_dir": str(run), "supervisor_pid": p.pid,
                                 "supervisor_ident": ident, "started": now()}
        js.update(status=RUNNING, started=now())
        self.state["last_note"] = None
        self.log("started", job=j["id"], supervisor_pid=p.pid, run=run.name)
        self.save()

    def register_viewer(self, j: dict, run: Path, spec: dict, sup_pid: int, sup_ident: int | None) -> None:
        """runs/<run>/viewer.json for the live viewer (written once; a failure never stops the start)."""
        folder = None
        for key in ("pid_file", "done_marker", "fail_marker"):
            f = self.path(j.get(key), j)
            if f is not None:
                folder = f.parent
                break
        try:
            write_once_json(run / "viewer.json", {
                "schema": 1, "source": "gpu-queue", "name": j["id"], "kind": "queue", "log": spec["log"],
                "mode": spec["mode"], "supervisor_pid": sup_pid, "supervisor_ident": sup_ident,
                "job_folder": str(folder) if folder is not None else None, "gpu": True,
                "note": (j.get("note") or "")[:300] or None, "created": now()})
        except OSError as ex:
            self.say(f"live viewer: could not write {run / 'viewer.json'}: {ex!r} (the job starts anyway)")

    # -- commands --------------------------------------------------------------------------------------------------
    def tick(self, dry_run: bool = False) -> int:
        if not dry_run:
            self.state_dir.mkdir(parents=True, exist_ok=True)
        lock = self.state_dir / "tick.lock"
        if not dry_run and not take_lock(lock):
            self.say(f"another tick holds {lock}: nothing done")
            return 1
        try:
            ended = self.check_current(act=not dry_run)
            if ended == RUNNING:
                self.say(f"running: {self.state['current']['id']}")
                return 0
            if dry_run and ended:
                self.say(f"would mark {self.state['current']['id']} as '{ended}'")
                if ended != DONE:
                    return 0
                self.state["jobs"].setdefault(self.state["current"]["id"], {})["status"] = DONE
                self.state["current"] = None
            act, j, why = self.next_action()
            if act == "start":
                if dry_run:
                    self.say(f"would start {j['id']}: {why}")
                else:
                    self.start(j)
            else:
                key = f"{act}|{j['id'] if j else ''}|{why}"
                if not dry_run and act in ("halt", "wait") and self.state.get("last_note") != key:
                    self.log(act, job=j["id"] if j else None, why=why)  # log a wait / halt once, not every tick
                    self.state["last_note"] = key
                    self.save()
                else:
                    self.say(f"{act}: {why}")
            return 0
        finally:
            if not dry_run:
                lock.unlink(missing_ok=True)

    def status(self, as_json: bool = False) -> int:
        ended = self.check_current(act=False)
        act, j, why = (("wait", None, "a job runs") if ended == RUNNING else
                       ("check", None, "the current job ended: the next tick records it") if ended else
                       self.next_action())
        rows = [{"id": x["id"], "approved": x["approved"], "status": self.status_of(x["id"]),
                 **{k: v for k, v in self.state["jobs"].get(x["id"], {}).items() if k != "status"}}
                for x in self.jobs()]
        cur = self.state.get("current")
        if as_json:
            self.say(json.dumps({"jobs": rows, "current": cur, "current_end": ended,
                                 "next": {"action": act, "job": j["id"] if j else None, "why": why}}, indent=2))
            return 0
        for r in rows:
            self.say(f"  {r['id']:<28} approved={str(r['approved']).lower():<5} {r['status']:<20} "
                     f"exit={r.get('last_exit', '-')} attempts={r.get('attempts', 0)}")
        if cur:
            self.say(f"current: {cur['id']} since {cur['started']} (supervisor pid {cur['supervisor_pid']})"
                     + (f", ended -> {ended}" if ended and ended != RUNNING else ""))
        self.say(f"next: {act}" + (f" {j['id']}" if j else "") + f" ({why})")
        return 0

    def requeue(self, jid: str, note: str) -> int:
        st = self.status_of(jid)
        if self.job(jid) is None:
            self.say(f"no job {jid!r} in the queue")
            return 2
        if st not in STOP_STATES:
            self.say(f"job {jid} is '{st}': only a stop state can be requeued")
            return 2
        self.jstate(jid)["status"] = PENDING
        self.log("requeued", job=jid, previous=st, note=note)
        self.save()
        return 0


def take_lock(lock: Path) -> bool:
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {now()}".encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE_S:
                    lock.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            return False
    return False


# ---------------------------------------------------------------------------------------------------------------
# Supervisor (runs hidden and detached; one per job run)
# ---------------------------------------------------------------------------------------------------------------

def supervise(run: Path) -> int:
    spec = read_json(run / "job.json")
    log = Path(spec["log"])
    log.parent.mkdir(parents=True, exist_ok=True)
    write_json(run / "sup.json", {"pid": os.getpid(), "started": now()})
    with open(log, "ab") as out:
        out.write(f"\n[gpu-queue {now()}] start {spec['id']} mode={spec['mode']}: {spec['command']}\n".encode())
        out.flush()
        try:
            p = hidden_popen(spec["command"], spec["cwd"], out, detach=False)
        except OSError as ex:
            write_json(run / "exit.json", {"code": None, "source": "launcher-no-pid", "why": repr(ex), "ended": now()})
            return 0
        if spec["mode"] == "foreground":
            write_json(run / "sup.json", {"pid": os.getpid(), "job_pid": p.pid, "job_ident": proc_identity(p.pid)})
            code, src = p.wait(), "process"
        else:
            out.flush()
            lcode = p.wait()
            out.flush()
            text = log.read_bytes()[-4000:].decode("utf-8", "replace")
            m = list(PID_RE.finditer(text))
            if lcode != 0 or not m:
                ex = {"code": lcode if lcode != 0 else None, "source": "launcher" if lcode else "launcher-no-pid",
                      "ended": now()}
                write_json(run / "exit.json", ex)
                return 0
            pid = int(m[-1].group(1))
            write_json(run / "sup.json", {"pid": os.getpid(), "job_pid": pid, "job_ident": proc_identity(pid)})
            code, _ = wait_pid(pid)
            src = "process" if code is not None else "none"
        out.write(f"[gpu-queue {now()}] end {spec['id']} exit={code}\n".encode())
    write_json(run / "exit.json", {"code": code, "source": src, "ended": now()})
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GPU queue runner (one job at a time, approved jobs only)")
    ap.add_argument("--queue", default=str(DEFAULT_QUEUE))
    ap.add_argument("--state-dir", default=os.environ.get("FIDETYPE_GPU_QUEUE_STATE", str(DEFAULT_STATE)))
    ap.add_argument("--repo", default=str(ROOT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    t = sub.add_parser("tick")
    t.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("requeue")
    r.add_argument("id")
    r.add_argument("--note", required=True)
    sv = sub.add_parser("_supervise")
    sv.add_argument("run_dir")
    a = ap.parse_args(argv)
    if a.cmd == "_supervise":
        return supervise(Path(a.run_dir))
    if a.cmd == "validate":
        q = read_json(Path(a.queue))
        errs = ["file not found"] if q is None else validate_queue(q)
        print("ok" if not errs else "\n".join(errs))
        return 0 if not errs else 2
    rn = Runner(Path(a.queue), Path(a.state_dir), Path(a.repo))
    if a.cmd == "status":
        return rn.status(a.json)
    if a.cmd == "tick":
        return rn.tick(a.dry_run)
    return rn.requeue(a.id, a.note)


if __name__ == "__main__":
    raise SystemExit(main())
