r"""GPU queue runner (P8-08): start the next approved GPU job when the one before it ends. Python stdlib only.

One-shot commands (a scheduler or the orchestrator runs ``tick`` about every 30 min):

  python tools/gpu_queue/gpu_queue.py validate          check the queue file, change nothing
  python tools/gpu_queue/gpu_queue.py status [--json]   show the state and the next action, change nothing
  python tools/gpu_queue/gpu_queue.py tick [--dry-run]  detect the end of the current job, act on its exit code,
                                                        start the next approved job if the rules allow it
  python tools/gpu_queue/gpu_queue.py requeue ID --note TEXT
                                                        a human clears a stop state of job ID (for example after
                                                        the gate file is committed); the next tick may start it
  python tools/gpu_queue/gpu_queue.py prune ID          checkpoint pruning of job ID as its "prune" config says
                                                        (dry run unless the config has "dry_run": false)

Rules (see README.md):
  * Only jobs with ``"approved": true`` run, in queue order. A job that is not approved blocks the jobs after it.
  * Never more than one job at a time. Guard pid files (other GPU runs) must not point at a live process.
  * Resource guards (``"resources"`` in the queue file): a job starts only with enough free space on its output
    disk and on the system disk and enough available RAM. While it runs, a watchdog in the supervisor checks the
    same values about every 60 s; below a second floor it writes the job's pause file (the job stops at its next
    checkpoint). The watchdog never kills a process. Blocks and pause requests go to ``status.log``.
  * Exit code 0 (and the ``done_marker`` file, if the job names one) -> done; the next job may start.
  * Exit code 4 -> ``waiting_at_gate``; 2 -> ``refused``; 3 -> ``paused``; 5 -> ``data_stop``; another code ->
    ``failed`` (the ``fail_marker`` file exists) or ``killed``; the job ended with no exit code -> ``killed``.
    A verified watchdog pause can opt into recovery after consecutive healthy ticks.
    Otherwise these stop the queue, except that a ``killed`` job (also after a machine restart) goes back to
    ``pending`` at most ``max_auto_restarts`` times (default 1); the job resumes from its checkpoint. A second
    failure stops the queue. The runner never commits anything.
  * A job starts only when the ``gate_files`` of every job before it are committed and on origin/main, and its own
    gate files that exist on disk are committed too.

Launched processes get no visible window (CREATE_NO_WINDOW). A hidden supervisor process (``_supervise``) runs the
job command, waits for the job process and writes its exit code to ``<state>/runs/<run>/exit.json``. For a
detached launcher (``"mode": "detached"``, which prints ``... pid N``) the supervisor opens a handle to pid N and
waits on it, so the real exit code of the detached run is kept.

State (local, never committed): ``--state-dir`` or env ``FIDETYPE_GPU_QUEUE_STATE`` or
``~/bci-data/derived/gpu-queue``. Files: ``state.json``, ``actions.log`` (one JSON line per action), ``status.log``
(one text line per guard event, for the orchestrator), ``runs/``. Logs rotate by size.

Live training viewer (tools/live_view): at each start the runner writes ``runs/<run>/viewer.json`` ONCE (job id,
job log, supervisor pid and process start time, job folder = the folder of ``pid_file`` or ``done_marker``). The
viewer finds every queue job from these files and never reads ``state.json``. A failed write never stops a start.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import fnmatch
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
# The isolated supervisor also works without an installed fidetype package.
replace_retry = runpy.run_path(str(ROOT / "src/fidetype/utils/atomic.py"))["replace_retry"]
recovery = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("watchdog_resume.py"))))
DEFAULT_QUEUE = Path(__file__).resolve().with_name("queue.json")
DEFAULT_STATE = Path.home() / "bci-data" / "derived" / "gpu-queue"
LOCK_STALE_S = 600

PENDING, RUNNING, DONE = "pending", "running", "done"
EXIT_STATUS = {2: "refused", 3: "paused", 4: "waiting_at_gate", 5: "data_stop"}
STOP_STATES = {"waiting_at_gate", "refused", "paused", "data_stop", "failed", "killed", "ended_without_done",
               "launch_error", "timed_out", "cancelled"}
JOB_KEYS = {"id", "approved", "command", "cwd", "log", "mode", "done_marker", "fail_marker", "pid_file",
            "gate_files", "note", "output_dir", "output_dirs", "pause_file", "prune", "auto_restart", "timeout_s",
            recovery.KEY}

GIB = 1 << 30  # "GB" in this file = 2^30 bytes, as Windows Explorer shows it
#: Resource guard defaults. The queue file can override each key in its "resources" object.
DEFAULT_RESOURCES = {
    "start_out_disk_floor_gb": 150,     # free space on the job's output disk before a start
    "start_system_disk_floor_gb": 100,  # free space on the system disk (pagefile, crash dumps) before a start
    "start_ram_floor_gb": 8,            # available RAM before a start: the larger of this ...
    "start_ram_floor_frac": 0.25,       # ... and this fraction of the total RAM
    "watch_out_disk_floor_gb": 75,      # while a job runs: below this, request a pause
    "watch_system_disk_floor_gb": 50,
    "watch_ram_floor_gb": 4,            # while a job runs: the larger of this ...
    "watch_ram_floor_frac": 0.125,      # ... and this fraction of the total RAM
    "watch_ram_consecutive": 3,         # RAM must be low on this many checks in a row (short peaks are normal)
    "watch_interval_s": 60,
    "system_drive": None,               # None: %SystemDrive%\ on Windows, / elsewhere
    "log_max_mb": 100,                  # size-based rotation of actions.log, status.log and the job logs
    "log_backups": 5,
    "max_auto_restarts": 1,             # automatic restarts of a killed job (no clean exit code)
}
DEFAULT_PRUNE = {"enabled": False, "dir": None, "pattern": None, "keep_last": 3,
                 "keep_patterns": ["*best*", "*selected*"], "keep_list": None, "dry_run": True,
                 "min_age_s": 600, "interval_s": 900}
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


def _windows_external_process(pid_file: Path) -> tuple[int, int] | None:
    """Read the PID and the file timestamp together; refuse a PID reused since that file was written."""
    try:
        with pid_file.open(encoding="utf-8") as f:
            pid = int(f.read().strip())
            written_ns = os.fstat(f.fileno()).st_mtime_ns
    except (OSError, ValueError):
        return None
    if not 0 < pid <= 0xFFFFFFFF:
        return None
    ident = proc_identity(pid)
    if not ident:
        return None
    # Windows process creation time is in 100 ns units since 1601.
    started_ns = (ident - 116444736000000000) * 100
    return (pid, ident) if started_ns < written_ns else None


def wait_pid(pid: int, on_open: Callable[[int | None], None]) -> tuple[int | None, int | None]:
    """Wait for a process that is not our child. Returns (exit code or None, identity or None)."""
    if IS_WIN:
        h = _open(pid, SYNCHRONIZE | QUERY_LIMITED)
        if h is None:
            return None, None
        try:
            ident = _ctime(h)
            on_open(ident)
            _k32.WaitForSingleObject(h, INFINITE)
            code = wintypes.DWORD()
            if not _k32.GetExitCodeProcess(h, ctypes.byref(code)):
                return None, ident
            return int(code.value), ident
        finally:
            _k32.CloseHandle(h)
    on_open(proc_identity(pid))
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


def read_run_json(p: Path, default=None):
    """A fully written pending record survives a sharing timeout on its destination."""
    try:
        return json.loads(p.with_name(p.name + ".pending").read_bytes())
    except FileNotFoundError:
        return read_json(p, default)


def write_json(p: Path, obj, *, timeout_s: float = 60.0) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    f = tempfile.NamedTemporaryFile(dir=p.parent, mode="w", encoding="utf-8", delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(json.dumps(obj, indent=2, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        if p.name in ("state.json", "sup.json", "exit.json"):
            # One writer per record (queue lock or supervisor). A failed final
            # rename must not hide an already launched job or its terminal outcome.
            pending = p.with_name(p.name + ".pending")
            replace_retry(tmp, pending, timeout_s=timeout_s)
            replace_retry(pending, p, timeout_s=timeout_s)
        else:
            replace_retry(tmp, p, timeout_s=timeout_s)
    finally:
        tmp.unlink(missing_ok=True)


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
# Resource guards: disk and RAM readings, log rotation, status file, start checks, watchdog, checkpoint pruning
# ---------------------------------------------------------------------------------------------------------------

def resources_cfg(q: dict | None) -> dict:
    cfg = dict(DEFAULT_RESOURCES)
    cfg.update((q or {}).get("resources") or {})
    return cfg


def system_drive(cfg: dict) -> Path:
    if cfg.get("system_drive"):
        return Path(cfg["system_drive"])
    if IS_WIN:
        return Path(os.environ.get("SystemDrive", "C:") + "\\")
    return Path("/")


def existing_anchor(path: Path) -> Path | None:
    """The path itself or its nearest existing parent, after junctions and links are resolved (a folder that a job
    creates later is on the disk of its parent)."""
    p = Path(os.path.realpath(str(path)))
    for q in (p, *p.parents):
        if q.exists():
            return q
    return None


def _macos_ram_gb() -> tuple[float, float] | None:
    """Estimate available physical RAM from a single vm_stat snapshot."""
    try:
        snapshot = subprocess.check_output(["/usr/bin/vm_stat"], timeout=3, stderr=subprocess.DEVNULL)
        memsize = subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], timeout=3,
                                          stderr=subprocess.DEVNULL).strip()
        page = re.match(rb"Mach Virtual Memory Statistics: \(page size of ([0-9]+) bytes\)\r?\n", snapshot)
        if page is None or not memsize.isdigit():
            return None
        page_size, total = int(page[1]), int(memsize)
        counts = re.findall(rb"^Pages (free|inactive):[ \t]+([0-9]+)\.\r?$", snapshot, re.MULTILINE)
        pages = dict(counts)
        if len(counts) != 2 or len(pages) != 2:
            return None
        available = (int(pages[b"free"]) + int(pages[b"inactive"])) * page_size
        if page_size <= 0 or total <= 0 or available > total:
            return None
        return available / GIB, total / GIB
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


class Probe:
    """Real disk and RAM readings. Tests replace it with a fake that returns fixed values."""

    def disk_free_gb(self, path: Path) -> float | None:
        a = existing_anchor(Path(path))
        if a is None:
            return None
        try:
            return shutil.disk_usage(str(a if a.is_dir() else a.parent)).free / GIB
        except OSError:
            return None

    def ram_gb(self) -> tuple[float, float] | None:
        """(available, total) RAM in GB, or None if it cannot be read."""
        if sys.platform == "darwin":
            return _macos_ram_gb()
        if IS_WIN:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MEMORYSTATUSEX()
            m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if not _k32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return None
            return m.ullAvailPhys / GIB, m.ullTotalPhys / GIB
        try:
            info = {}
            for line in _read_proc("/proc/meminfo").splitlines():
                k, _, v = line.partition(":")
                info[k.strip()] = float(v.split()[0]) * 1024
            return info["MemAvailable"] / GIB, info["MemTotal"] / GIB
        except (OSError, KeyError, ValueError, IndexError):
            return None


PROBE = Probe()


def drive_name(path: Path) -> str:
    a = existing_anchor(Path(path))
    if a is None:
        return str(path)
    return (a.drive + "\\") if a.drive else str(a)


def rotate(p: Path, max_bytes: int, backups: int) -> bool:
    """Size-based rotation: p -> p.1 -> p.2 ... (at most ``backups`` old files). Never fails: on an error (for
    example another process holds the file open on Windows) the file stays as it is."""
    p = Path(p)
    try:
        if p.stat().st_size < max_bytes:
            return False
    except OSError:
        return False
    try:
        if backups <= 0:
            p.unlink()
            return True
        p.with_name(f"{p.name}.{backups}").unlink(missing_ok=True)
        for i in range(backups - 1, 0, -1):
            src = p.with_name(f"{p.name}.{i}")
            if src.exists():
                os.replace(src, p.with_name(f"{p.name}.{i + 1}"))
        os.replace(p, p.with_name(f"{p.name}.1"))
        return True
    except OSError:
        return False


def _append(p: Path, text: str, cfg: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    rotate(p, int(float(cfg["log_max_mb"]) * 1024 * 1024), int(cfg["log_backups"]))
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(text)


def append_action(state_dir: Path, cfg: dict, action: str, **kw) -> dict:
    rec = {"time": now(), "action": action, **kw}
    _append(Path(state_dir) / "actions.log", json.dumps(rec, sort_keys=True) + "\n", cfg)
    return rec


def status_line(state_dir: Path, cfg: dict, level: str, job: str | None, msg: str) -> None:
    """One text line in ``status.log`` for the orchestrator: '<time> <LEVEL> <job>: <message>'."""
    _append(Path(state_dir) / "status.log", f"{now()} {level} {job or '-'}: {msg}\n", cfg)


def ram_floor(cfg: dict, total: float, prefix: str) -> float:
    return max(float(cfg[f"{prefix}_ram_floor_gb"]), float(cfg[f"{prefix}_ram_floor_frac"]) * total)


def check_disks(cfg: dict, out_dir: Path, probe, prefix: str, *, extra_dirs=(), readings=None) -> list[tuple[str, str]]:
    """[(code, message)] of each disk below its floor (prefix 'start' or 'watch'). An unreadable disk counts as
    below the floor."""
    bad = []
    disks = [("out_disk", path) for path in dict.fromkeys((out_dir, *extra_dirs))]
    disks.append(("system_disk", system_drive(cfg)))
    for code, path in disks:
        floor = float(cfg[f"{prefix}_{code}_floor_gb"])
        free = probe.disk_free_gb(path)
        if readings is not None:
            value = None if free is None else round(free, 2)
            if code == "out_disk":
                readings.setdefault("output_free_gb", {})[str(path)] = value
            readings.setdefault(f"{code}_free_gb", value)
        if free is None:
            bad.append((code, f"cannot read the free space of {path}"))
        elif free < floor:
            what = "output disk" if code == "out_disk" else "system disk"
            where = f"{drive_name(path)} ({path})" if extra_dirs and code == "out_disk" else drive_name(path)
            bad.append((code, f"free space on the {what} {where} is {free:.1f} GB < {floor:g} GB"))
    return bad


def check_start_resources(cfg: dict, out_dir: Path, probe, *, extra_dirs=()) -> list[tuple[str, str]]:
    """[(code, message)] of each failed pre-start check (disks and RAM); [] if a start may go ahead."""
    bad = check_disks(cfg, out_dir, probe, "start", extra_dirs=extra_dirs)
    r = probe.ram_gb()
    if r is None:
        bad.append(("ram", "cannot read the available RAM"))
    else:
        avail, total = r
        floor = ram_floor(cfg, total, "start")
        if avail < floor:
            bad.append(("ram", f"available RAM is {avail:.1f} GB < {floor:.1f} GB "
                               f"(max of {float(cfg['start_ram_floor_gb']):g} GB and "
                               f"{float(cfg['start_ram_floor_frac']):.0%} of {total:.1f} GB)"))
    return bad


def watch_once(run: Path, spec: dict, probe, wst: dict, state_dir: Path | None = None,
               *, still_current: Callable[[], bool] | None = None) -> list[tuple[str, str]]:
    """One watchdog check of a running job. Below a watch floor it writes the job's pause file (once) and records
    the event; it never kills or signals a process. ``wst`` keeps the count of low RAM readings between calls.
    Returns the low readings [(code, message)]."""
    cfg = dict(DEFAULT_RESOURCES)
    cfg.update(spec.get("resources") or {})
    state_dir = Path(state_dir or spec.get("state_dir") or Path(run).parent.parent)
    out_dir = Path(spec.get("output_dir") or state_dir)
    reading = {"time": now()}
    disks = check_disks(cfg, out_dir, probe, "watch", extra_dirs=tuple(map(Path, spec.get("output_dirs", ()))),
                        readings=reading)
    low = [(c, m) for c, m in disks if not m.startswith("cannot read")]
    r = probe.ram_gb()
    if r is not None:
        avail, total = r
        floor = ram_floor(cfg, total, "watch")
        reading.update(ram_avail_gb=round(avail, 2), ram_total_gb=round(total, 2))
        wst["ram_low"] = int(wst.get("ram_low", 0)) + 1 if avail < floor else 0
        if wst["ram_low"] >= int(cfg["watch_ram_consecutive"]):
            low.append(("ram", f"available RAM is {avail:.1f} GB < {floor:.1f} GB on {wst['ram_low']} checks"))
    if low:
        request_resource_pause(low, spec, cfg, wst, state_dir, still_current, run)
    try:
        write_json(Path(run) / "watchdog.json", {**reading, "low": [m for _, m in low]}, timeout_s=0.1)
    except OSError:
        pass  # This diagnostic must never prevent a pause or stall the next resource check.
    return low


def request_resource_pause(low, spec, cfg, wst, state_dir, still_current, run):
    jid = spec.get("id")
    why = "; ".join(m for _, m in low)
    pf = Path(spec["pause_file"]) if spec.get("pause_file") else None
    if pf is None:
        if not wst.get("low_noted"):
            wst["low_noted"] = True
            append_action(state_dir, cfg, "watchdog_low", job=jid, why=why, pause_file=None)
            status_line(state_dir, cfg, "LOW", jid, f"{why}; the job has no pause file: a human must act")
        return
    if not pf.exists() and (still_current is None or still_current()):
        try:
            recovery.write_pause(run, spec, f"{now()} gpu-queue watchdog: {why}\n")
        except FileExistsError:
            return  # Another observer or the operator already requested the pause.
        except (OSError, ValueError) as ex:
            append_action(state_dir, cfg, "watchdog_error", job=jid, why=f"cannot write {pf}: {ex!r}")
            status_line(state_dir, cfg, "ERROR", jid, f"{why}; cannot write the pause file {pf}: {ex!r}")
            return
        wst["pause_requested"] = now()
        append_action(state_dir, cfg, "watchdog_pause", job=jid, why=why, pause_file=str(pf))
        action = ("the supervisor cancels this bounded run" if "timeout_s" in spec else
                  "the job stops at its next checkpoint, exit 3 = paused")
        status_line(state_dir, cfg, "PAUSE_REQUEST", jid, f"{why}; wrote {pf} ({action})")


# -- checkpoint pruning (only for jobs whose config opts in) -------------------------------------------------------

def _broad(pattern: str) -> bool:
    """True for a pattern with no literal part besides dots ('*', '*.*', '?*'): too broad to prune."""
    return not re.sub(r"[*?.\[\]!]", "", pattern)


def prune_errors(pc: dict | None) -> list[str]:
    if pc is None:
        return []
    if not isinstance(pc, dict):
        return ["'prune' must be an object"]
    errs = []
    extra = set(pc) - set(DEFAULT_PRUNE)
    if extra:
        errs.append(f"'prune': unknown keys {sorted(extra)}")
    if not isinstance(pc.get("enabled", False), bool):
        errs.append("'prune.enabled' must be true or false")
    if not isinstance(pc.get("dry_run", True), bool):
        errs.append("'prune.dry_run' must be true or false")
    if pc.get("enabled"):
        pat = pc.get("pattern")
        if (not isinstance(pat, str) or not pat.strip() or "\0" in pat
                or "/" in pat or "\\" in pat or _broad(pat)):
            errs.append("'prune.pattern' must be a file-name pattern with a literal part, for example 'ckpt_*.pt'")
        folder = pc.get("dir")
        if not isinstance(folder, str) or not folder.strip() or "\0" in folder:
            errs.append("'prune.dir' (the checkpoint folder) is required")
    kl = pc.get("keep_last", 3)
    if not isinstance(kl, int) or isinstance(kl, bool) or kl < 1:
        errs.append("'prune.keep_last' must be an integer >= 1")
    kp = pc.get("keep_patterns", [])
    if not isinstance(kp, list) or not all(isinstance(x, str) for x in kp):
        errs.append("'prune.keep_patterns' must be a list of patterns")
    return errs


def _keep_list(path: Path) -> set[str]:
    """File names that the job marks as selected / best: a JSON list, an object with a 'keep' list, or one name
    per line. Raises ValueError if the file exists and cannot be read (then nothing is pruned)."""
    if not path.exists():
        return set()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as ex:
        raise ValueError(f"cannot read the keep list {path}: {ex!r}")
    s = text.strip()
    if s.startswith("[") or s.startswith("{"):
        try:
            d = json.loads(s)
        except ValueError as ex:
            raise ValueError(f"the keep list {path} is not valid JSON: {ex}")
        names = d.get("keep") if isinstance(d, dict) else d
        if not isinstance(names, list):
            raise ValueError(f"the keep list {path} has no list of names")
        return {Path(str(n)).name for n in names}
    return {Path(ln.strip()).name for ln in s.splitlines() if ln.strip()}


def prune_plan(pc: dict | None, out_dir: Path | None, now_t: float | None = None) -> dict:
    """What a prune pass would delete. Rules: the job opts in; only regular files (no folders, no links) directly
    in the checkpoint folder whose names match the job's pattern; the folder is the job output folder or under it;
    keep the newest ``keep_last`` files, files younger than ``min_age_s``, files that match ``keep_patterns``
    (case does not matter) and the files named in the job's keep list."""
    cfg = dict(DEFAULT_PRUNE)
    cfg.update(pc or {})
    plan = {"enabled": bool(cfg["enabled"]), "dry_run": bool(cfg["dry_run"]), "delete": [], "keep": [],
            "error": None}
    errs = prune_errors(pc)
    if not cfg["enabled"]:
        plan["error"] = "pruning is off for this job (no opt-in)"
        return plan
    if errs:
        plan["error"] = "; ".join(errs)
        return plan
    if out_dir is None:
        plan["error"] = "the job has no output folder"
        return plan
    base = Path(os.path.realpath(str(out_dir)))
    d = Path(os.path.realpath(str(resolve(cfg["dir"], base))))
    if d != base and base not in d.parents:
        plan["error"] = f"the checkpoint folder {d} is not in the job output folder {base}"
        return plan
    plan["dir"] = str(d)
    if not d.is_dir():
        plan["error"] = f"no checkpoint folder {d}"
        return plan
    try:
        keep_names = _keep_list(resolve(cfg["keep_list"], d)) if cfg.get("keep_list") else set()
    except ValueError as ex:
        plan["error"] = str(ex)
        return plan
    now_t = time.time() if now_t is None else now_t
    files = []
    for e in os.scandir(d):
        if not fnmatch.fnmatchcase(e.name, cfg["pattern"]):
            continue
        if e.is_symlink() or not e.is_file(follow_symlinks=False):
            continue
        files.append((e.stat(follow_symlinks=False).st_mtime, e.name))
    files.sort(reverse=True)  # newest first
    kp = [p.lower() for p in cfg["keep_patterns"]]
    for i, (mt, name) in enumerate(files):
        why = ("newest" if i < int(cfg["keep_last"]) else
               "selected" if name in keep_names else
               "marked" if any(fnmatch.fnmatchcase(name.lower(), p) for p in kp) else
               "young" if now_t - mt < float(cfg["min_age_s"]) else None)
        (plan["keep"] if why else plan["delete"]).append({"name": name, "why": why} if why else name)
    return plan


def prune_apply(pc: dict | None, out_dir: Path | None, now_t: float | None = None) -> dict:
    """Make the plan; delete its files only if the config has ``"dry_run": false``. Each file is checked again
    right before it is deleted (the pattern, a regular file, not on the keep list)."""
    plan = prune_plan(pc, out_dir, now_t)
    plan["deleted"] = []
    if plan["error"] or plan["dry_run"] or not plan["delete"]:
        return plan
    cfg = dict(DEFAULT_PRUNE)
    cfg.update(pc or {})
    d = Path(plan["dir"])
    keep = {k["name"] for k in plan["keep"]}
    for name in plan["delete"]:
        f = d / name
        if (name in keep or not fnmatch.fnmatchcase(name, cfg["pattern"]) or f.is_symlink() or not f.is_file()):
            continue
        try:
            f.unlink()
            plan["deleted"].append(name)
        except OSError:
            pass
    return plan


def prune_and_record(spec: dict, state_dir: Path, cfg: dict, last: dict) -> dict | None:
    """One prune pass for a running job (from the watchdog). Records a pass only when it deletes files or when the
    dry-run list changes."""
    pc = spec.get("prune")
    if not (isinstance(pc, dict) and pc.get("enabled")):
        return None
    out = Path(spec["output_dir"]) if spec.get("output_dir") else None
    plan = prune_apply(pc, out)
    jid = spec.get("id")
    key = json.dumps([plan["error"], plan["delete"], plan["deleted"]])
    if key == last.get("key"):
        return plan
    last["key"] = key
    if plan["error"]:
        append_action(state_dir, cfg, "prune_error", job=jid, why=plan["error"])
        status_line(state_dir, cfg, "PRUNE", jid, f"no pruning: {plan['error']}")
    elif plan["deleted"]:
        append_action(state_dir, cfg, "prune", job=jid, deleted=plan["deleted"], dir=plan["dir"])
        status_line(state_dir, cfg, "PRUNE", jid, f"deleted {len(plan['deleted'])} old checkpoints in {plan['dir']}")
    elif plan["delete"]:
        append_action(state_dir, cfg, "prune_dry_run", job=jid, would_delete=plan["delete"], dir=plan["dir"])
        status_line(state_dir, cfg, "PRUNE", jid, f"dry run: would delete {len(plan['delete'])} files in "
                                                  f"{plan['dir']}")
    return plan


def watchdog_loop(run: Path, spec: dict, stop: threading.Event, probe=None) -> None:
    cfg = dict(DEFAULT_RESOURCES)
    cfg.update(spec.get("resources") or {})
    state_dir = Path(spec.get("state_dir") or Path(run).parent.parent)
    probe = probe or PROBE
    wst, last_prune = {}, {}
    pc = spec.get("prune") or {}
    prune_every = float(pc.get("interval_s", DEFAULT_PRUNE["interval_s"]))
    t_prune = time.monotonic()
    while not stop.wait(float(cfg["watch_interval_s"])):
        try:
            watch_once(run, spec, probe, wst, state_dir)
            if time.monotonic() - t_prune >= prune_every:
                t_prune = time.monotonic()
                prune_and_record(spec, state_dir, cfg, last_prune)
        except Exception as ex:  # the watchdog must never end the supervisor
            try:
                append_action(state_dir, cfg, "watchdog_error", job=spec.get("id"), why=repr(ex))
            except OSError:
                pass


def start_watchdog(run: Path, spec: dict) -> threading.Event:
    stop = threading.Event()
    threading.Thread(target=watchdog_loop, args=(run, spec, stop), daemon=True, name="gpu-queue-watchdog").start()
    return stop


# ---------------------------------------------------------------------------------------------------------------
# Queue
# ---------------------------------------------------------------------------------------------------------------

def warn_missing_guards(q: dict) -> None:
    """Report incomplete declarations on stderr without changing admission or JSON output."""
    for job in q["jobs"]:
        if not job["approved"]:
            continue
        missing = [key for key in ("output_dir", "pause_file") if not job.get(key)]
        # The bounded comparison and fixed-name checkpoint pair have no rotating series.
        if job["id"] not in ("p2-67-plan-b-resume-01", "p19-09-gaddy-f1g"):
            prune = job.get("prune") or {}
            if not prune.get("enabled"):
                missing.append("prune")
            elif "keep_last" not in prune:
                missing.append("prune.keep_last")
        if missing:
            print(f"warning: approved job {job['id']} missing guard declarations: {', '.join(missing)}",
                  file=sys.stderr)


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
        if "timeout_s" in j:
            if not IS_WIN:
                errs.append(f"{where}: 'timeout_s' requires Windows Job supervision")
            timeout = j["timeout_s"]
            if type(timeout) not in (int, float) or not 0 < timeout <= sys.float_info.max:
                errs.append(f"{where}: 'timeout_s' must be a finite positive number")
            if j.get("mode", "foreground") != "foreground":
                errs.append(f"{where}: 'timeout_s' requires foreground mode")
        if not isinstance(j.get("auto_restart", True), bool):
            errs.append(f"{where}: 'auto_restart' must be true or false")
        if error := recovery.policy_error(j):
            errs.append(f"{where}: {error}")
        for k in ("output_dir", "pause_file"):
            if k in j and not (isinstance(j[k], str) and j[k].strip() and "\0" not in j[k]):
                errs.append(f"{where}: '{k}' must be a path")
        if "output_dirs" in j:
            paths = j["output_dirs"]
            if not (isinstance(paths, list) and paths and
                    all(isinstance(p, str) and p.strip() and "\0" not in p for p in paths)):
                errs.append(f"{where}: 'output_dirs' must be a non-empty list of paths")
        errs += [f"{where}: {e}" for e in prune_errors(j.get("prune"))]
    g = q.get("guard_pid_files", [])
    if not isinstance(g, list) or not all(isinstance(x, str) for x in g):
        errs.append("'guard_pid_files' must be a list of paths")
    res = q.get("resources", {})
    if not isinstance(res, dict):
        errs.append("'resources' must be an object")
    else:
        for k, v in res.items():
            if k not in DEFAULT_RESOURCES:
                errs.append(f"'resources': unknown key {k!r}")
            elif k == "system_drive":
                if v is not None and not isinstance(v, str):
                    errs.append("'resources.system_drive' must be a path or null")
            elif isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                errs.append(f"'resources.{k}' must be a number >= 0")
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
                 out=None, probe=None):
        self.queue_path = Path(queue_path)
        self.state_dir = Path(state_dir)
        self.repo = Path(repo)
        self.python = python
        self.out = out or sys.stdout
        self.probe = probe or PROBE
        self._wait_key: str | None = None
        self.queue = read_json(self.queue_path)
        if self.queue is None:
            raise SystemExit(f"queue file not found: {self.queue_path}")
        errs = validate_queue(self.queue)
        if errs:
            raise SystemExit("queue file errors:\n  " + "\n  ".join(errs))
        warn_missing_guards(self.queue)
        self.state = self.load_state()
        self.res = resources_cfg(self.queue)

    # -- helpers -------------------------------------------------------------------------------------------------
    def say(self, msg: str) -> None:
        print(msg, file=self.out)

    def log(self, action: str, **kw) -> None:
        rec = append_action(self.state_dir, self.res, action, **kw)
        self.say(f"{rec['time']} {action} " + " ".join(f"{k}={v}" for k, v in kw.items()))

    def status_line(self, level: str, job: str | None, msg: str) -> None:
        status_line(self.state_dir, self.res, level, job, msg)

    def output_dir(self, j: dict) -> Path:
        """The folder where the job writes its outputs: 'output_dir', else the folder of pid_file / done_marker /
        fail_marker, else the folder of the job log. Its disk is the 'output disk' of the guards."""
        if j.get("output_dir"):
            return self.path(j["output_dir"], j)
        for key in ("pid_file", "done_marker", "fail_marker"):
            f = self.path(j.get(key), j)
            if f is not None:
                return f.parent
        return self.path(j["log"], j).parent

    def extra_output_dirs(self, j: dict) -> list[Path]:
        return [self.path(p, j) for p in j.get("output_dirs", [])]

    def pause_file(self, j: dict) -> Path:
        return self.path(j["pause_file"], j) if j.get("pause_file") else self.output_dir(j) / "pause"

    def save(self) -> None:
        write_json(self.state_dir / "state.json", self.state)

    def load_state(self) -> dict:
        return read_run_json(self.state_dir / "state.json", {"version": 1, "jobs": {}, "current": None})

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
        ex = read_run_json(run / "exit.json")
        sup = read_run_json(run / "sup.json", {})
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
        if ex.get("source") in ("timed_out", "cancelled"):
            new = ex["source"]
        elif ex.get("source") == "bounded-error":
            new = "launch_error"
        elif ex.get("source") == "none" and "timeout_s" in read_json(run / "job.json", {}):
            new = "failed"  # An interrupted bounded comparison has no verified exit.
        elif code == 0 or (code is None and done_m is not None and done_m.exists()):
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
            recovery.arm(js, run, ex.get("source"))
            self.state["current"] = None
            self.log("ended", job=cur["id"], status=new, exit=code, source=ex.get("source"))
            if new == DONE:
                js["auto_restarts"] = 0
                self.status_line("ENDED", cur["id"], "done")
            elif new == "killed":
                self.restart_policy(cur["id"], j, js, code)
            elif recovery.STATE in js:
                self.log("watchdog_recovery_armed", job=cur["id"], run=str(run))
                self.status_line("PAUSED", cur["id"], "checking watchdog receipt and start conditions")
            else:
                self.status_line("STOPPED", cur["id"], f"ended as '{new}' (exit {code}): a human must act, "
                                                       f"then run 'requeue {cur['id']}'")
            self.save()
        return new

    def restart_policy(self, jid: str, j: dict, js: dict, code) -> None:
        """A killed job (no clean exit code; also after a machine restart) goes back to pending at most
        max_auto_restarts times. The job resumes from its checkpoint. The next failure stops the queue."""
        cap = int(self.res["max_auto_restarts"]) if j.get("auto_restart", True) else 0
        n = int(js.get("auto_restarts", 0))
        if n < cap:
            js.update(status=PENDING, auto_restarts=n + 1)
            self.log("auto_restart", job=jid, exit=code, restart=n + 1, cap=cap)
            self.status_line("RESTART", jid, f"killed (exit {code}): automatic restart {n + 1} of {cap} from its "
                                             f"checkpoint at the next tick (after the start checks pass)")
        else:
            why = (f"killed again (exit {code}) after {n} automatic restart(s)" if n else
                   f"killed (exit {code}); automatic restart is off")
            self.status_line("STOPPED", jid, f"{why}: a human must act, then run 'requeue {jid}'")

    # -- choice of the next job ----------------------------------------------------------------------------------
    def next_action(self) -> tuple[str, dict | None, str]:
        """('start', job, why) | ('wait', job or None, why) | ('halt', job, why) | ('idle', None, why)."""
        self._wait_key = None
        if self.state.get("current"):
            return "wait", self.job(self.state["current"]["id"]), "a job runs"
        before: list[dict] = []
        for j in self.jobs():
            st = self.status_of(j["id"])
            if st == DONE:
                before.append(j)
                continue
            if st in STOP_STATES:
                if st == "paused" and recovery.STATE in self.state["jobs"][j["id"]]:
                    return "halt", j, f"job {j['id']} is paused for watchdog recovery checks"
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
                self._wait_key = "blocked|gpu_busy"
                return "wait", j, busy
            bad = check_start_resources(self.res, self.output_dir(j), self.probe, extra_dirs=self.extra_output_dirs(j))
            if bad:
                self._wait_key = "blocked|" + ",".join(c for c, _ in bad)  # the reason, not the changing numbers
                return "wait", j, "start checks failed: " + "; ".join(m for _, m in bad)
            # The helper's private admission preview still has the verified pause.
            # On real admission, also catch a new operator pause after requeue.
            if recovery.KEY in j and recovery.STATE not in self.state["jobs"].get(j["id"], {}):
                pause = self.pause_file(j)
                for marker in (pause, pause.with_name("stop"), self.output_dir(j) / "stop",
                               self.path(j.get("done_marker"), j), self.path(j.get("fail_marker"), j)):
                    if marker is None:
                        continue
                    try:
                        marker.lstat()
                    except FileNotFoundError:
                        continue
                    except OSError as exc:
                        return "wait", j, f"cannot check marker {marker}: {exc}"
                    return "wait", j, f"blocking marker {marker}"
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

    def attach(self, pid_path: str, pause_path: str, output_path: str | None) -> int:
        """Run the resource watchdog in the foreground for one existing guarded process."""
        if not IS_WIN:
            self.say("attach requires Windows process creation timestamps")
            return 2
        pid_file = self.path(pid_path)
        guards = [self.path(p) for p in self.queue.get("guard_pid_files", [])]
        if pid_file not in guards:
            self.say("attach requires a PID file listed in guard_pid_files")
            return 2
        target = _windows_external_process(pid_file)
        if target is None:
            self.say("attach could not verify a live process matching the PID file")
            return 2
        pause = self.path(pause_path)
        output = self.path(output_path) if output_path else pid_file.parent
        if not output.is_dir() or not pause.parent.is_dir() or pause == pid_file:
            self.say("attach needs an existing output and pause directory and a separate pause file")
            return 2
        interval = self.res["watch_interval_s"]
        if not 0 < interval <= threading.TIMEOUT_MAX:
            self.say("attach requires a positive, finite watchdog interval")
            return 2
        pid, ident = target
        jid = f"external-{pid}-{ident}"
        run = self.state_dir / "external" / f"{jid}-{os.getpid()}"
        spec = {"id": jid, "resources": self.res, "pause_file": str(pause), "output_dir": str(output)}
        wst = {}

        def still_current():
            return _windows_external_process(pid_file) == target

        self.say(f"watching {jid}; stop the observer with Ctrl+C")
        try:
            while still_current() and not pause.exists():
                watch_once(run, spec, self.probe, wst, self.state_dir, still_current=still_current)
                if pause.exists() or not still_current():
                    break
                time.sleep(interval)
        except KeyboardInterrupt:
            return 130
        return 0

    # -- start -----------------------------------------------------------------------------------------------------
    def start(self, j: dict) -> None:
        js = self.jstate(j["id"])
        js["attempts"] = int(js.get("attempts", 0)) + 1
        run = self.state_dir / "runs" / f"{j['id']}-{time.strftime('%Y%m%d-%H%M%S')}-{js['attempts']}"
        run.mkdir(parents=True, exist_ok=True)
        cwd = self.path(j.get("cwd") or ".")
        spec = {"id": j["id"], "command": j["command"], "cwd": str(cwd), "log": str(self.path(j["log"], j)),
                "mode": j.get("mode", "foreground"), "state_dir": str(self.state_dir),
                "output_dir": str(self.output_dir(j)), "pause_file": str(self.pause_file(j)),
                "resources": self.res, "prune": j.get("prune")}
        if j.get("output_dirs"):
            spec["output_dirs"] = [str(p) for p in self.extra_output_dirs(j)]
        if "timeout_s" in j:
            spec["timeout_s"] = j["timeout_s"]
        recovery.prepare(spec, j)
        write_json(run / "job.json", spec)
        rotate(Path(spec["log"]), int(float(self.res["log_max_mb"]) * 1024 * 1024), int(self.res["log_backups"]))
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
        self.status_line("STARTED", j["id"], f"attempt {js['attempts']}, run {run.name}")
        self.save()

    def watch_current(self) -> None:
        """Backup watchdog check at each tick (the supervisor checks about every 60 s). Same floors, same pause
        file; it never kills a process."""
        cur = self.state["current"]
        run = Path(cur["run_dir"])
        spec = read_json(run / "job.json", {}) or {}
        if not spec.get("pause_file"):
            return  # a run started by an older runner: no guard data
        wst = cur.setdefault("watch", {})
        watch_once(run, spec, self.probe, wst, self.state_dir)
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
            if not dry_run:
                self.state = self.load_state()
            ended = self.check_current(act=not dry_run)
            if ended == RUNNING:
                self.say(f"running: {self.state['current']['id']}")
                if not dry_run:
                    try:
                        self.watch_current()
                    except Exception as ex:  # a guard error never breaks the tick
                        self.log("watchdog_error", job=self.state["current"]["id"], why=repr(ex))
                return 0
            if dry_run and ended:
                self.say(f"would mark {self.state['current']['id']} as '{ended}'")
                if ended != DONE:
                    return 0
                self.state["jobs"].setdefault(self.state["current"]["id"], {})["status"] = DONE
                self.state["current"] = None
            act, j, why = self.next_action()
            if (not dry_run and act == "halt" and j is not None
                    and recovery.STATE in self.state["jobs"].get(j["id"], {})):
                if recovery.advance(self, j):
                    self.start(j)
                    return 0
                act, j, why = self.next_action()
            if act == "start":
                if dry_run:
                    self.say(f"would start {j['id']}: {why}")
                else:
                    self.start(j)
            else:
                key = f"{act}|{j['id'] if j else ''}|{self._wait_key or why}"
                if not dry_run and act in ("halt", "wait") and self.state.get("last_note") != key:
                    self.log(act, job=j["id"] if j else None, why=why)  # log a wait / halt once, not every tick
                    level = "HALT" if act == "halt" else ("BLOCKED" if self._wait_key else "WAIT")
                    self.status_line(level, j["id"] if j else None, why)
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
        ram = self.probe.ram_gb()
        sysd = system_drive(self.res)
        res = {"system_disk": str(sysd), "system_disk_free_gb": self.probe.disk_free_gb(sysd),
               "ram_avail_gb": ram[0] if ram else None, "ram_total_gb": ram[1] if ram else None,
               "floors": {k: v for k, v in self.res.items() if "floor" in k}}
        if as_json:
            self.say(json.dumps({"jobs": rows, "current": cur, "current_end": ended, "resources": res,
                                 "next": {"action": act, "job": j["id"] if j else None, "why": why}}, indent=2))
            return 0
        for r in rows:
            self.say(f"  {r['id']:<28} approved={str(r['approved']).lower():<5} {r['status']:<20} "
                     f"exit={r.get('last_exit', '-')} attempts={r.get('attempts', 0)}")
        if cur:
            self.say(f"current: {cur['id']} since {cur['started']} (supervisor pid {cur['supervisor_pid']})"
                     + (f", ended -> {ended}" if ended and ended != RUNNING else ""))
        self.say(f"next: {act}" + (f" {j['id']}" if j else "") + f" ({why})")
        fmt = (lambda v: "?" if v is None else f"{v:.1f} GB")
        self.say(f"resources: system disk {sysd} free {fmt(res['system_disk_free_gb'])}, RAM available "
                 f"{fmt(res['ram_avail_gb'])} of {fmt(res['ram_total_gb'])}")
        return 0

    def prune(self, jid: str) -> int:
        """Checkpoint pruning of one job as its config says (dry run unless "dry_run": false)."""
        j = self.job(jid)
        if j is None:
            self.say(f"no job {jid!r} in the queue")
            return 2
        plan = prune_apply(j.get("prune"), self.output_dir(j))
        if plan["error"]:
            self.say(f"no pruning: {plan['error']}")
            return 2
        mode = "dry run" if plan["dry_run"] else "applied"
        self.say(f"prune {jid} ({mode}) in {plan['dir']}")
        for k in plan["keep"]:
            self.say(f"  keep    {k['name']} ({k['why']})")
        for n in plan["delete"]:
            self.say(f"  {'deleted' if n in plan['deleted'] else 'delete?'} {n}")
        if plan["deleted"] or plan["delete"]:
            self.log("prune" if plan["deleted"] else "prune_dry_run", job=jid, dir=plan["dir"],
                     deleted=plan["deleted"], would_delete=plan["delete"] if plan["dry_run"] else [])
        return 0

    def requeue(self, jid: str, note: str) -> int:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        lock = self.state_dir / "tick.lock"
        if not take_lock(lock):
            self.say(f"another writer holds {lock}: nothing done")
            return 1
        try:
            self.state = self.load_state()
            return self._requeue(jid, note)
        finally:
            lock.unlink(missing_ok=True)

    def _requeue(self, jid: str, note: str) -> int:
        st = self.status_of(jid)
        if self.job(jid) is None:
            self.say(f"no job {jid!r} in the queue")
            return 2
        if st not in STOP_STATES:
            self.say(f"job {jid} is '{st}': only a stop state can be requeued")
            return 2
        self.jstate(jid).pop(recovery.STATE, None)
        self.jstate(jid).update(status=PENDING, auto_restarts=0)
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

def supervise_bounded(run: Path, spec: dict, out):
    """timeout_s bounds a foreground command. Creating its queue pause_file cancels the whole run.

    Keep that file separate from payload-internal checkpoint markers. Windows owns all descendants
    in a kill-on-close Job. Bounded jobs require Windows.
    Both outcomes halt the queue for a human. Jobs without timeout_s retain cooperative pauses.
    """
    if not IS_WIN:
        out.write(b"[gpu-queue] timeout_s requires Windows Job supervision\n")
        return None, "bounded-error"
    deadline = time.monotonic() + spec["timeout_s"]
    cancel = Path(spec["pause_file"])
    if cancel.exists():
        return None, "cancelled"
    # -I omits the script directory. Load only this trusted sibling by absolute path.
    launch = runpy.run_path(str(Path(__file__).with_name("windows_job.py")))["launch"]
    try:
        with launch(spec["command"], spec["cwd"], out) as proc:
            # A live bounded process may never wait out a file-sharing retry.
            # Fail closed through the kill-on-close Job if its receipt cannot be published.
            write_json(run / "sup.json", {"pid": os.getpid(), "job_pid": proc.pid,
                                          "job_ident": proc_identity(proc.pid)}, timeout_s=0)
            stop = start_watchdog(run, spec)
            try:
                while True:
                    if cancel.exists():
                        return None, "cancelled"
                    left = deadline - time.monotonic()
                    if left <= 0:
                        return None, "timed_out"
                    code = proc.poll()
                    if code is not None:
                        return code, "process"
                    time.sleep(min(left, 0.05))
            finally:
                stop.set()
    except OSError as ex:
        out.write(f"[gpu-queue {now()}] bounded supervision error: {ex!r}\n".encode())
        return None, "bounded-error"


def supervise(run: Path) -> int:
    spec = read_json(run / "job.json")
    log = Path(spec["log"])
    log.parent.mkdir(parents=True, exist_ok=True)
    write_json(run / "sup.json", {"pid": os.getpid(), "started": now()})
    with open(log, "ab") as out:
        out.write(f"\n[gpu-queue {now()}] start {spec['id']} mode={spec['mode']}: {spec['command']}\n".encode())
        out.flush()
        if "timeout_s" in spec:
            code, src = supervise_bounded(run, spec, out)
            out.write(f"[gpu-queue {now()}] end {spec['id']} exit={code} source={src}\n".encode())
            out.flush()
            write_json(run / "exit.json", {"code": code, "source": src, "ended": now()})
            return 0
        try:
            p = hidden_popen(spec["command"], spec["cwd"], out, detach=False)
        except OSError as ex:
            write_json(run / "exit.json", {"code": None, "source": "launcher-no-pid", "why": repr(ex), "ended": now()})
            return 0
        pid = p.pid
        if spec["mode"] != "foreground":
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

        def publish_pid(ident):
            try:
                write_json(run / "sup.json", {"pid": os.getpid(), "job_pid": pid, "job_ident": ident},
                           timeout_s=0.1)
            except OSError as ex:
                # The worker is already running. Keep its watchdog and collect its true exit.
                print(f"[gpu-queue {now()}] PID receipt publication failed: {ex!r}", file=sys.stderr, flush=True)

        stop = start_watchdog(run, spec) if spec.get("pause_file") else threading.Event()
        try:
            if spec["mode"] == "foreground":
                publish_pid(proc_identity(pid))
                code, src = p.wait(), "process"
            else:
                # On Windows retain the process handle before publishing the PID: the child can exit during a retry.
                code, _ = wait_pid(pid, publish_pid)
                src = "process" if code is not None else "none"
        finally:
            stop.set()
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
    att = sub.add_parser("attach", help="watch one already running external job")
    att.add_argument("--pid-file", required=True, help="entry from guard_pid_files")
    att.add_argument("--pause-file", required=True, help="cooperative pause marker used by this job")
    att.add_argument("--output-dir", help="output disk to monitor (default: PID file directory)")
    r = sub.add_parser("requeue")
    r.add_argument("id")
    r.add_argument("--note", required=True)
    pr = sub.add_parser("prune")
    pr.add_argument("id")
    sv = sub.add_parser("_supervise")
    sv.add_argument("run_dir")
    a = ap.parse_args(argv)
    if a.cmd == "_supervise":
        return supervise(Path(a.run_dir))
    if a.cmd == "validate":
        q = read_json(Path(a.queue))
        errs = ["file not found"] if q is None else validate_queue(q)
        if not errs:
            warn_missing_guards(q)
        print("ok" if not errs else "\n".join(errs))
        return 0 if not errs else 2
    rn = Runner(Path(a.queue), Path(a.state_dir), Path(a.repo))
    if a.cmd == "status":
        return rn.status(a.json)
    if a.cmd == "attach":
        return rn.attach(a.pid_file, a.pause_file, a.output_dir)
    if a.cmd == "tick":
        return rn.tick(a.dry_run)
    if a.cmd == "prune":
        return rn.prune(a.id)
    return rn.requeue(a.id, a.note)


if __name__ == "__main__":
    raise SystemExit(main())
