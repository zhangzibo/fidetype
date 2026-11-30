r"""Pause and resume a long GPU job safely. Python standard library only (ctypes on Windows).

  python tools/gpu_queue/pause.py status   [--job ID]            is the job running? pids, priority, last log line
  python tools/gpu_queue/pause.py pause    [--job ID] [--timeout S]
                                                                  write the pause file, wait until the job exits
  python tools/gpu_queue/pause.py resume   [--job ID] [--remove-stop]
                                                                  remove the pause file, start the job launcher,
                                                                  wait for the start line, set Normal priority
  python tools/gpu_queue/pause.py priority [--job ID]             set Normal priority on a running job (no restart)
  python tools/gpu_queue/pause.py list                            the known jobs

The known jobs are in ``pause_jobs.json`` next to this file (``--jobs`` or env ``FIDETYPE_GPU_PAUSE_JOBS`` selects
another file). A job names its output folder, its pid file, its append-only log, its launcher and two log
patterns (the start line and the "paused" line). With one job in the file, ``--job`` is optional.

Safety: the tool opens only the job's log (append-only) and its pid file. It writes or removes only the
``pause`` file (and the ``stop`` file with ``--remove-stop``). Other files in the folder are only stat()-ed:
the jobs replace them with os.replace, and on Windows an open handle makes that replace fail. The tool never
kills or signals a process. It only waits on the job processes and changes their priority class.

Why the priority step: some trainers set BelowNormal priority on themselves at import (the M4-13 trainer does).
A launcher flag cannot prevent that. So ``resume`` waits for the start line (the imports are done then) and sets
NORMAL_PRIORITY_CLASS on the job process and all its child processes.

Exit codes: 0 ok; 1 timeout or error; 2 refused (wrong state, nothing changed).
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_JOBS = HERE / "pause_jobs.json"
JOBS_ENV = "FIDETYPE_GPU_PAUSE_JOBS"
IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000

#: Exit codes of the job runners (E2 and the runners built on the same pattern).
JOB_EXIT_MEANING = {0: "done", 2: "refused", 3: "paused (pause / stop file)", 4: "waiting at a gate",
                    5: "data stop"}

PRIORITY_NAMES = {0x40: "idle", 0x4000: "below_normal", 0x20: "normal", 0x8000: "above_normal", 0x80: "high",
                  0x100: "realtime"}
NORMAL_PRIORITY_CLASS = 0x00000020


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def say(msg: str) -> None:
    print(f"{now()} {msg}", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Processes (Windows: kernel32 through ctypes)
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
    _k32.GetPriorityClass.argtypes = (wintypes.HANDLE,)
    _k32.GetPriorityClass.restype = wintypes.DWORD
    _k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    _k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _k32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    _k32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    _k32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    SYNCHRONIZE = 0x00100000
    QUERY_LIMITED = 0x1000
    SET_INFORMATION = 0x0200
    STILL_ACTIVE = 259
    TH32CS_SNAPPROCESS = 0x2
    INVALID_HANDLE = wintypes.HANDLE(-1).value


def _open(pid: int, access: int):
    return _k32.OpenProcess(access, False, int(pid)) or None


def _ctime(h) -> int:
    ft = [wintypes.FILETIME() for _ in range(4)]
    if not _k32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
        return 0
    return (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime


def _alive_handle(h) -> bool:
    code = wintypes.DWORD()
    return bool(_k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == STILL_ACTIVE


def proc_info(pid: int) -> dict | None:
    """{pid, ctime, priority} of a running process, or None. Opens the process for 'query limited' only."""
    if not pid:
        return None
    if not IS_WIN:
        try:
            os.kill(pid, 0)
        except OSError:
            return None
        return {"pid": pid, "ctime": 0, "priority": "unknown"}
    h = _open(pid, QUERY_LIMITED)
    if h is None:
        return None
    try:
        if not _alive_handle(h):
            return None
        pc = int(_k32.GetPriorityClass(h))
        return {"pid": pid, "ctime": _ctime(h), "priority": PRIORITY_NAMES.get(pc, hex(pc))}
    finally:
        _k32.CloseHandle(h)


def snapshot() -> dict[int, tuple[int, str]]:
    """{pid: (parent pid, exe name)} of all processes (Windows); {} elsewhere."""
    if not IS_WIN:
        return {}
    snap = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE:
        return {}
    out: dict[int, tuple[int, str]] = {}
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = _k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[int(e.th32ProcessID)] = (int(e.th32ParentProcessID), e.szExeFile)
            ok = _k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        _k32.CloseHandle(snap)
    return out


def process_tree(root: int) -> list[dict]:
    """The root process and all its descendants that run now: [{pid, exe, ctime, priority}, ...].

    A child counts only if it started after its parent (a parent pid can be reused by an unrelated process)."""
    info = proc_info(root)
    if info is None:
        return []
    snap = snapshot()
    info["exe"] = snap.get(root, (0, "?"))[1]
    out, queue = [info], [info]
    while queue:
        parent = queue.pop()
        for pid, (ppid, exe) in snap.items():
            if ppid != parent["pid"] or pid == parent["pid"] or any(o["pid"] == pid for o in out):
                continue
            ci = proc_info(pid)
            if ci is None or (parent["ctime"] and ci["ctime"] and ci["ctime"] < parent["ctime"]):
                continue
            ci["exe"] = exe
            out.append(ci)
            queue.append(ci)
    return out


def set_normal_priority(pids: list[int]) -> dict[int, str]:
    """Set NORMAL_PRIORITY_CLASS on each pid. Returns {pid: priority after the change, or 'error ...'}."""
    res: dict[int, str] = {}
    for pid in pids:
        if not IS_WIN:
            res[pid] = "not supported on this system"
            continue
        h = _open(pid, SET_INFORMATION | QUERY_LIMITED)
        if h is None:
            res[pid] = f"error: cannot open (winerror {ctypes.get_last_error()})"
            continue
        try:
            if not _k32.SetPriorityClass(h, NORMAL_PRIORITY_CLASS):
                res[pid] = f"error: SetPriorityClass failed (winerror {ctypes.get_last_error()})"
            else:
                pc = int(_k32.GetPriorityClass(h))
                res[pid] = PRIORITY_NAMES.get(pc, hex(pc))
        finally:
            _k32.CloseHandle(h)
    return res


class Waiter:
    """Synchronize handles to a set of processes, opened before the pause file is written (so that the exit code
    of the root process can be read after it ends, and a reused pid is never mistaken for the job)."""

    def __init__(self, pids: list[int]) -> None:
        self.handles: dict = {}
        for pid in pids:
            h = _open(pid, SYNCHRONIZE | QUERY_LIMITED) if IS_WIN else (pid if proc_info(pid) else None)
            if h is not None:
                self.handles[pid] = h

    def running(self) -> list[int]:
        if not IS_WIN:
            return [p for p in self.handles if proc_info(p)]
        return [pid for pid, h in self.handles.items() if _k32.WaitForSingleObject(h, 0) != 0]

    def exit_code(self, pid: int) -> int | None:
        h = self.handles.get(pid)
        if h is None or not IS_WIN:
            return None
        code = wintypes.DWORD()
        if not _k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value == STILL_ACTIVE:
            return None
        return int(code.value)

    def close(self) -> None:
        if IS_WIN:
            for h in self.handles.values():
                _k32.CloseHandle(h)
        self.handles = {}


# ---------------------------------------------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------------------------------------------

class Job:
    def __init__(self, d: dict, base: Path) -> None:
        self.id = d["id"]
        self.name = d.get("name", self.id)
        self.dir = self._path(d["dir"], base)
        self.pid_file = self.dir / d.get("pid_file", "run.pid")
        self.log = self.dir / d.get("log", "run.log")
        self.pause_file = self.dir / d.get("pause_file", "pause")
        self.stop_file = self.dir / d.get("stop_file", "stop")
        self.done_marker = self.dir / d.get("done_marker", "DONE")
        self.launcher = [str(a) for a in d["launcher"]]
        self.cwd = self._path(d.get("cwd", "."), base)
        self.start_re = re.compile(d.get("start_pattern", r"\bstart\b"))
        self.paused_re = re.compile(d.get("paused_pattern", r"pause / stop: exit"))
        self.pause_timeout_s = float(d.get("pause_timeout_s", 900))
        self.start_timeout_s = float(d.get("start_timeout_s", 300))
        self.poll_s = float(d.get("poll_s", 5))
        self.note = d.get("note", "")

    @staticmethod
    def _path(p: str, base: Path) -> Path:
        q = Path(os.path.expanduser(str(p)))
        return q if q.is_absolute() else (base / q)

    def pid(self) -> int | None:
        try:
            s = self.pid_file.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return int(s) if s.isdigit() else None

    def tree(self) -> list[dict]:
        pid = self.pid()
        return process_tree(pid) if pid else []

    def log_size(self) -> int:
        try:
            return self.log.stat().st_size
        except OSError:
            return 0

    def last_line(self) -> str:
        return (self.log_lines(max(0, self.log_size() - 8192))[-1:] or [""])[0]

    def log_lines(self, offset: int) -> list[str]:
        """Non-empty lines of the log from byte ``offset`` (the log is append-only)."""
        try:
            with open(self.log, "rb") as fh:
                fh.seek(offset)
                data = fh.read()
        except OSError:
            return []
        lines = data.decode("utf-8", "replace").splitlines()
        if offset and lines and not data.startswith(b"\n"):
            prev = b""
            try:
                with open(self.log, "rb") as fh:
                    fh.seek(offset - 1)
                    prev = fh.read(1)
            except OSError:
                pass
            if prev not in (b"\n", b""):
                lines = lines[1:]  # a partial first line
        return [s for s in lines if s.strip()]


def load_jobs(path: Path) -> dict[str, Job]:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    jobs = [Job(d, REPO) for d in cfg.get("jobs", [])]
    return {j.id: j for j in jobs}


def pick(jobs: dict[str, Job], jid: str | None) -> Job:
    if jid:
        if jid not in jobs:
            raise SystemExit(f"unknown job {jid!r}; known: {', '.join(jobs) or 'none'}")
        return jobs[jid]
    if len(jobs) == 1:
        return next(iter(jobs.values()))
    raise SystemExit(f"several jobs are known ({', '.join(jobs)}): use --job ID")


def fmt_tree(tree: list[dict]) -> str:
    return ", ".join(f"{p['pid']} {p.get('exe', '?')} {p['priority']}" for p in tree) or "none"


# ---------------------------------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------------------------------

def cmd_status(job: Job) -> int:
    tree = job.tree()
    flags = [n for n, f in (("pause", job.pause_file), ("stop", job.stop_file), ("DONE", job.done_marker))
             if f.exists()]
    print(f"job       {job.id}: {job.name}")
    print(f"folder    {job.dir}")
    print(f"running   {'yes' if tree else 'no'} (pid file: {job.pid() or 'none'})")
    print(f"processes {fmt_tree(tree)}")
    print(f"files     {', '.join(flags) or 'no pause / stop / DONE file'}")
    if tree and job.pause_file.exists():
        print("state     pausing: the job exits at its next safe point")
    print(f"last log  {job.last_line() or '(no log)'}")
    return 0


def cmd_pause(job: Job, timeout_s: float | None) -> int:
    tree = job.tree()
    if not tree:
        say(f"refused: {job.id} is not running (pid file: {job.pid() or 'none'}). Nothing changed.")
        return 2
    timeout_s = job.pause_timeout_s if timeout_s is None else timeout_s
    pids = [p["pid"] for p in tree]
    waiter = Waiter(pids)
    try:
        if job.pause_file.exists():
            say(f"the pause file exists already: {job.pause_file}")
        else:
            job.pause_file.write_text(f"{now()} pause.py\n", encoding="utf-8")
            say(f"wrote {job.pause_file}")
        say(f"waiting for pids {pids} to exit (timeout {timeout_s:.0f} s; the job stops at its next safe point)")
        t0, last_report, last_line = time.monotonic(), time.monotonic(), ""
        while True:
            left = waiter.running()
            if not left:
                break
            if time.monotonic() - t0 > timeout_s:
                say(f"TIMEOUT after {timeout_s:.0f} s: pids {left} still run. The pause file stays, so the job "
                    f"still stops at its next safe point. Check later: pause.py status --job {job.id}. "
                    f"Last log line: {job.last_line()}")
                return 1
            if time.monotonic() - last_report >= 60:
                line = job.last_line()
                if line != last_line:
                    say(f"still running ({time.monotonic() - t0:.0f} s): {line}")
                    last_line = line
                last_report = time.monotonic()
            time.sleep(job.poll_s)
        code = waiter.exit_code(pids[0])
        meaning = JOB_EXIT_MEANING.get(code, "unexpected") if code is not None else "unknown"
        say(f"stopped after {time.monotonic() - t0:.0f} s; exit code {code} ({meaning})")
        say(f"last log line: {job.last_line()}")
        if code != 3:
            say("WARNING: exit code is not 3 (paused). Read the log before you resume.")
        say(f"resume with: python tools/gpu_queue/pause.py resume --job {job.id}")
        return 0 if code == 3 else 1
    finally:
        waiter.close()


def cmd_priority(job: Job) -> int:
    tree = job.tree()
    if not tree:
        say(f"refused: {job.id} is not running")
        return 2
    res = set_normal_priority([p["pid"] for p in tree])
    say("priority: " + ", ".join(f"{pid} {v}" for pid, v in res.items()))
    return 0 if all(v == "normal" for v in res.values()) else 1


def cmd_resume(job: Job, remove_stop: bool) -> int:
    tree = job.tree()
    if tree:
        if job.pause_file.exists() or job.stop_file.exists():
            say(f"refused: {job.id} still runs and a pause / stop file exists, so it is stopping now. Wait for "
                f"it to exit (pause.py status), then resume. Nothing changed.")
            return 2
        say(f"{job.id} runs already ({fmt_tree(tree)}); only the priority is set")
        return cmd_priority(job)
    if job.done_marker.exists():
        say(f"refused: {job.done_marker} exists (the job is finished). Nothing changed.")
        return 2
    if job.stop_file.exists():
        if not remove_stop:
            say(f"refused: {job.stop_file} exists. Somebody stopped the job on purpose. Use --remove-stop if "
                f"you are sure. Nothing changed.")
            return 2
        job.stop_file.unlink()
        say(f"removed {job.stop_file}")
    if job.pause_file.exists():
        job.pause_file.unlink()
        say(f"removed {job.pause_file}")
    offset = job.log_size()
    flags = CREATE_NO_WINDOW if IS_WIN else 0
    say(f"start: {' '.join(job.launcher)}")
    try:
        r = subprocess.run(job.launcher, cwd=job.cwd, capture_output=True, text=True, timeout=180,
                           stdin=subprocess.DEVNULL, creationflags=flags)
    except subprocess.TimeoutExpired:
        say("ERROR: the launcher did not end in 180 s")
        return 1
    for s in (r.stdout + r.stderr).strip().splitlines():
        say(f"launcher: {s}")
    if r.returncode != 0:
        say(f"ERROR: the launcher exited with code {r.returncode}")
        return 2 if r.returncode == 2 else 1
    m = re.search(r"\bpid (\d+)", r.stdout)
    pid = int(m.group(1)) if m else job.pid()
    waiter = Waiter([pid] if pid else [])
    try:
        t0 = time.monotonic()
        while True:
            hits = [s for s in job.log_lines(offset) if job.start_re.search(s)]
            if hits:
                say(f"start line: {hits[0]}")
                break
            if pid and not waiter.running():
                say(f"ERROR: pid {pid} ended before the start line; exit code {waiter.exit_code(pid)}. "
                    f"Last log line: {job.last_line()}")
                return 1
            if time.monotonic() - t0 > job.start_timeout_s:
                say(f"TIMEOUT: no start line in {job.start_timeout_s:.0f} s; the job may still start. "
                    f"Set the priority later with: pause.py priority --job {job.id}")
                return 1
            time.sleep(min(job.poll_s, 2.0))
    finally:
        waiter.close()
    time.sleep(1.0)  # the start line comes after the imports; one more second for child processes to appear
    return cmd_priority(job)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "pause", "resume", "priority", "list"])
    ap.add_argument("--job", help="job id (optional when the jobs file has one job)")
    ap.add_argument("--jobs", default=os.environ.get(JOBS_ENV, str(DEFAULT_JOBS)), help="jobs file")
    ap.add_argument("--timeout", type=float, help="pause: seconds to wait (default: the job's pause_timeout_s)")
    ap.add_argument("--remove-stop", action="store_true", help="resume: also remove a stop file")
    a = ap.parse_args(argv)
    jobs = load_jobs(Path(a.jobs))
    if a.command == "list":
        for j in jobs.values():
            print(f"{j.id:12s} {j.name}  ({j.dir})")
        return 0
    job = pick(jobs, a.job)
    if a.command == "status":
        return cmd_status(job)
    if a.command == "pause":
        return cmd_pause(job, a.timeout)
    if a.command == "priority":
        return cmd_priority(job)
    return cmd_resume(job, a.remove_stop)


if __name__ == "__main__":
    raise SystemExit(main())
