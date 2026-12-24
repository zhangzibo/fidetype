"""Read-only Windows process gate for the bounded AMD smoke operator."""
import ctypes as c
from ctypes import wintypes as w
import os
import sys
import time


class Process(c.Structure):
    _fields_ = [(key, w.DWORD) for key in ("size", "ref", "pid")] + [
        ("heap", c.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
        ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD), ("name", w.WCHAR * 260)]


class Thread(c.Structure):
    _fields_ = [(key, w.DWORD) for key in ("size", "ref", "tid", "owner")] + [
        ("priority", w.LONG), ("delta", w.LONG), ("flags", w.DWORD)]


def _entries(snapshot, record, first, following):
    row = record()
    row.size = c.sizeof(row)
    if not first(snapshot, c.byref(row)):
        raise OSError("empty or unavailable Windows snapshot")
    while True:
        if row.size < c.sizeof(row):
            raise OSError("short Windows record")
        yield row
        row.size = c.sizeof(row)
        c.set_last_error(0)
        if not following(snapshot, c.byref(row)):
            if c.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                raise OSError("incomplete Windows snapshot")
            break


def snapshot():
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    handle = kernel.CreateToolhelp32Snapshot(2 | 4, 0)  # process + thread lists
    if not handle or handle == w.HANDLE(-1).value:
        raise OSError("cannot enumerate Windows processes")
    snap = w.HANDLE(handle)
    try:
        rows = {}
        for p in _entries(snap, Process, kernel.Process32FirstW, kernel.Process32NextW):
            if p.name.lower().startswith(("python", "pypy")):
                if not p.pid or p.pid in rows:
                    raise OSError("ambiguous Python identity")
                rows[p.pid] = (p.parent, p.threads, p.name.lower())
        owners = {t.owner for t in _entries(snap, Thread, kernel.Thread32First, kernel.Thread32Next)}
        return rows, owners
    finally:
        kernel.CloseHandle(snap)


def _redirector(pid):
    """Match the executable of the venv shim, not just its process name."""
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = w.HANDLE
    handle = kernel.OpenProcess(0x1000, False, w.DWORD(pid))  # QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    h = w.HANDLE(handle)
    try:
        buf = c.create_unicode_buffer(32768)
        size = w.DWORD(len(buf))
        if not kernel.QueryFullProcessImageNameW(h, 0, buf, c.byref(size)):
            return False
        return os.path.normcase(buf.value) == os.path.normcase(sys.executable)
    finally:
        kernel.CloseHandle(h)


def inactive(sample, pid, parent, redirected):
    """Only the operator, its authenticated parent and venv redirectors may run."""
    rows, owners = sample
    if pid not in rows or pid not in owners or not rows[pid][1]:
        raise ValueError("cannot verify current Python process")
    allowed = {pid}
    if parent is not None:
        direct = rows[pid][0]
        if (parent == pid or parent not in rows or parent not in owners or not rows[parent][1]
                or parent not in (direct, rows.get(direct, (None,))[0])):
            raise ValueError("cannot verify Python parent")
        allowed.add(parent)
    if redirected:
        for worker in tuple(allowed):
            shim = rows[worker][0]
            if (shim in allowed or shim not in rows or shim not in owners or not rows[shim][1]
                    or rows[shim][2] != "python.exe" or not _redirector(shim)):
                raise ValueError("cannot verify venv redirector")
            allowed.add(shim)
    idle = set()
    for other, (ppid, count, name) in rows.items():
        if other in allowed:
            continue
        if count != 0 or other in owners:
            raise ValueError("other Python worker")
        idle.add((other, ppid, name))
    return idle


def no_python(parent=None):
    """Ignore only stable zero-thread records, never low CPU usage or access denial."""
    args = os.getpid(), parent, sys.executable.lower() != sys._base_executable.lower()
    first = inactive(snapshot(), *args)
    time.sleep(0.25)
    if inactive(snapshot(), *args) != first:
        raise ValueError("Python roster changed")
    return len(first)
