"""Shared claims for CPU capacity and work items, so two agent CLIs (Claude, Codex) never
double-book the machine or do the same task twice.

Standard library only. State lives outside the repo (default ``~/bci-data/locks/claims.json``,
or the environment variable ``FIDETYPE_CLAIMS``). GPU jobs do not use this file: they go
through ``tools/gpu_queue`` (one GPU job at a time).

Commands (exit 0 = granted / ok; any other exit = do NOT start: 3 refused, 2 usage error,
1 tool error):

  claims.py status [--json]
  claims.py cpu   --owner claude --threads 8 --hours 4 --note "F6.2.10 run" [--pid N] [--ram-gb 6]
  claims.py task  F7.2.9 --owner claude --hours 48 --note "real-intent replay"
  claims.py attach ID --owner claude --pid N    # add the job pid after launch
  claims.py release ID --owner claude
  claims.py renew ID --owner claude --hours 4

Rules:
- A claim is live until it is released, its expiry passes, or its pid (if given) has exited.
  Dead claims are pruned on every call.
- CPU: the sum of live CPU threads plus the request must be <= the thread budget
  (default: logical CPUs minus 4, at least 1). Available RAM must stay above the floor
  (default: max(8 GB, 25 % of total)) after the requested ``--ram-gb``.
  Refuse new CPU jobs if available memory cannot be measured.
- Task: one live claim per task id (ids are stripped and upper-cased). A second owner is refused;
  the same owner renews. The owner is the whole CLI: it does not separate subagents of one CLI.
- Order for a job: claim (no pid) -> start the job only if exit 0 -> attach the pid -> release at the end.
- Hours are capped at 72; renew to extend. A claim without a pid lives until it expires.
  A missing claim cannot be attached or renewed. Releasing it is idempotent.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

OWNERS = ("claude", "codex", "human")
LOCK_WAIT_S = 30.0
MAX_HOURS = 72.0  # longest claim; renew to extend
RAM_BOOK_S = 900  # RAM asked by a claim counts as used for this long after it starts


def state_path() -> Path:
    env = os.environ.get("FIDETYPE_CLAIMS")
    return Path(env) if env else Path.home() / "bci-data" / "locks" / "claims.json"


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5  # access denied: the process exists
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def ram_gb() -> tuple[float, float] | None:
    """(available, total) physical RAM in GB, or None."""
    if os.name == "nt":
        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return m.ullAvailPhys / 1e9, m.ullTotalPhys / 1e9
    try:
        info = dict(line.split(":", 1) for line in open("/proc/meminfo"))
        kb = lambda k: float(info[k].split()[0]) * 1024 / 1e9  # noqa: E731
        return kb("MemAvailable"), kb("MemTotal")
    except (OSError, KeyError, ValueError):
        return None


def thread_budget() -> int:
    env = os.environ.get("FIDETYPE_CPU_BUDGET")
    if env:
        return max(1, int(env))
    return max(1, (os.cpu_count() or 4) - 4)


class Locked:
    """OS lock on a lock file that is never deleted. The OS frees it when the holder dies,
    so there is no stale-lock clean-up and no pid-reuse risk."""

    def __init__(self, path: Path):
        self.lock = path.with_name(path.name + ".lock")
        self.fd = None

    def __enter__(self):
        self.lock.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.lock, os.O_RDWR | os.O_CREAT)
        t0 = time.monotonic()
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(self.fd, 0, 0)
                    msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.monotonic() - t0 > LOCK_WAIT_S:
                    os.close(self.fd)
                    print(f"claims: refused: lock busy ({self.lock}); try again later", file=sys.stderr)
                    raise SystemExit(3)
                time.sleep(0.1)

    def __exit__(self, *exc):
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(self.fd, 0, 0)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)


class Corrupt(Exception):
    pass


def valid(c) -> bool:
    try:
        parse(c["expires"])
        if c["kind"] == "cpu":
            return int(c["threads"]) > 0
        return c["kind"] == "task" and isinstance(c["task"], str)
    except (KeyError, TypeError, ValueError):
        return False


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "[]")
        if not isinstance(data, list):
            raise ValueError("not a list")
    except ValueError as e:
        bad = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
        os.replace(path, bad)
        raise Corrupt(f"state file was unreadable ({e}); moved to {bad}")
    return [c for c in data if isinstance(c, dict) and valid(c)]


def save(path: Path, claims: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(claims, indent=2) + "\n", encoding="utf-8")
    for i in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.1)


def live(c: dict, t: datetime) -> bool:
    if parse(c["expires"]) <= t:
        return False
    pid = c.get("pid")
    return not (pid and not pid_alive(int(pid)))


def prune(claims: list[dict], t: datetime) -> list[dict]:
    return [c for c in claims if live(c, t)]


def fmt(c: dict) -> str:
    what = f"cpu {c['threads']} thr" if c["kind"] == "cpu" else f"task {c['task']}"
    pid = f" pid {c['pid']}" if c.get("pid") else ""
    return f"{c['id']}  {c['owner']:<6} {what:<18} until {c['expires']}{pid}  {c.get('note', '')}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    for name in ("cpu", "task"):
        p = sub.add_parser(name)
        if name == "task":
            p.add_argument("task")
        else:
            p.add_argument("--threads", type=int, required=True)
            p.add_argument("--ram-gb", type=float, default=0.0)
        p.add_argument("--owner", required=True, choices=OWNERS)
        p.add_argument("--hours", type=float, required=True)
        p.add_argument("--pid", type=int, default=0)
        p.add_argument("--note", default="")
    for name in ("release", "renew", "attach"):
        p = sub.add_parser(name)
        p.add_argument("id")
        p.add_argument("--owner", required=True, choices=OWNERS)
        if name == "renew":
            p.add_argument("--hours", type=float, required=True)
        if name == "attach":
            p.add_argument("--pid", type=int, required=True)
    a = ap.parse_args(argv)

    hours = getattr(a, "hours", None)
    if hours is not None and not (math.isfinite(hours) and 0 < hours <= MAX_HOURS):
        print(f"claims: --hours must be in (0, {MAX_HOURS}]", file=sys.stderr)
        return 2
    if getattr(a, "threads", 1) <= 0 or not (math.isfinite(getattr(a, "ram_gb", 0.0))
                                            and getattr(a, "ram_gb", 0.0) >= 0):
        print("claims: --threads must be > 0 and --ram-gb >= 0", file=sys.stderr)
        return 2
    if hasattr(a, "task"):
        a.task = a.task.strip().upper()
        if not a.task:
            print("claims: empty task id", file=sys.stderr)
            return 2

    path = state_path()
    with Locked(path):
        t = now()
        try:
            claims = prune(load(path), t)
        except Corrupt as e:
            print(f"claims: refused: {e}", file=sys.stderr)
            return 3

        if a.cmd == "status":
            used = sum(c["threads"] for c in claims if c["kind"] == "cpu")
            r = ram_gb()
            if a.json:
                print(json.dumps({"claims": claims, "cpu_threads_used": used,
                                  "cpu_thread_budget": thread_budget(),
                                  "ram_available_gb": r and round(r[0], 2)}, indent=2))
            else:
                print(f"CPU threads claimed {used} / budget {thread_budget()}"
                      + (f"; RAM available {r[0]:.1f} of {r[1]:.1f} GB" if r else ""))
                for c in claims:
                    print(fmt(c))
            save(path, claims)
            return 0

        if a.cmd in ("cpu", "task"):
            if a.pid and not pid_alive(a.pid):
                print(f"claims: refused: pid {a.pid} is not running", file=sys.stderr)
                save(path, claims)
                return 3
            exp = iso(t + timedelta(hours=a.hours))
            if a.cmd == "task":
                same = [c for c in claims if c["kind"] == "task" and c["task"] == a.task]
                other = [c for c in same if c["owner"] != a.owner]
                if other:
                    print(f"claims: refused: task {a.task} is held: {fmt(other[0])}", file=sys.stderr)
                    save(path, claims)
                    return 3
                if same:  # same owner: renew
                    same[0]["expires"] = exp
                    same[0]["note"] = a.note or same[0].get("note", "")
                    save(path, claims)
                    print(same[0]["id"])
                    return 0
                c = {"kind": "task", "task": a.task}
            else:
                used = sum(c["threads"] for c in claims if c["kind"] == "cpu")
                if used + a.threads > thread_budget():
                    print(f"claims: refused: CPU threads {used} claimed + {a.threads} asked > budget "
                          f"{thread_budget()}", file=sys.stderr)
                    for c in claims:
                        if c["kind"] == "cpu":
                            print("  " + fmt(c), file=sys.stderr)
                    save(path, claims)
                    return 3
                r = ram_gb()
                if r is None or not (0 <= r[0] <= r[1] and 0 < r[1] < math.inf):
                    print("claims: refused: available RAM unknown", file=sys.stderr)
                    save(path, claims)
                    return 3
                floor = max(8.0, 0.25 * r[1])
                booked = sum(float(c.get("ram_gb") or 0) for c in claims if c["kind"] == "cpu"
                             and (t - parse(c["started"])).total_seconds() < RAM_BOOK_S)
                if r[0] - booked - a.ram_gb < floor:
                    print(f"claims: refused: RAM available {r[0]:.1f} GB - {booked:.1f} GB booked by "
                          f"recent claims - {a.ram_gb:.1f} GB asked "
                          f"< floor {floor:.1f} GB", file=sys.stderr)
                    save(path, claims)
                    return 3
                c = {"kind": "cpu", "threads": a.threads, "ram_gb": a.ram_gb}
            c.update({"id": uuid.uuid4().hex[:8], "owner": a.owner, "pid": a.pid or None,
                      "started": iso(t), "expires": exp, "note": a.note})
            claims.append(c)
            save(path, claims)
            print(c["id"])
            return 0

        match = [c for c in claims if c["id"] == a.id]
        if not match:
            print(f"claims: no live claim {a.id}", file=sys.stderr)
            save(path, claims)
            return 0 if a.cmd == "release" else 3
        if match[0]["owner"] != a.owner:
            print(f"claims: refused: {a.id} belongs to {match[0]['owner']}", file=sys.stderr)
            save(path, claims)
            return 3
        if a.cmd == "release":
            claims = [c for c in claims if c["id"] != a.id]
        elif a.cmd == "attach":
            if not pid_alive(a.pid):
                print(f"claims: pid {a.pid} is not running; claim left without pid", file=sys.stderr)
                save(path, claims)
                return 3
            match[0]["pid"] = a.pid
        else:
            match[0]["expires"] = iso(t + timedelta(hours=a.hours))
        save(path, claims)
        return 0


if __name__ == "__main__":
    sys.exit(main())
