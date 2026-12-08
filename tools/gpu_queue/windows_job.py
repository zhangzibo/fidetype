"""Launch a foreground command atomically inside a private kill-on-close Windows Job."""

from __future__ import annotations

import ctypes as c
import msvcrt
import os
import subprocess
import time
from contextlib import contextmanager, ExitStack
from ctypes import wintypes as w

kernel = c.WinDLL("kernel32", use_last_error=True)
size = c.c_size_t
ptr = c.c_void_p


def api(name, result, *args):
    fn = getattr(kernel, name)
    fn.argtypes, fn.restype = args, result
    return fn


def checked(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value


class BasicLimits(c.Structure):
    _fields_ = [("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
                ("min_ws", size), ("max_ws", size), ("process_limit", w.DWORD),
                ("affinity", size), ("priority", w.DWORD), ("scheduling", w.DWORD)]


class ExtendedLimits(c.Structure):
    _fields_ = [("basic", BasicLimits), ("io_counters", c.c_uint64 * 6), ("memory_limits", size * 4)]


class Accounting(c.Structure):
    _fields_ = [("times", c.c_int64 * 4), ("faults", w.DWORD), ("total", w.DWORD),
                ("active", w.DWORD), ("terminated", w.DWORD)]


class StartupInfoEx(c.Structure):
    _fields_ = [("cb", w.DWORD), ("reserved", ptr), ("desktop", ptr), ("title", ptr),
                ("geometry", w.DWORD * 7), ("flags", w.DWORD), ("show", w.WORD),
                ("reserved_size", w.WORD), ("reserved_data", ptr), ("stdin", w.HANDLE),
                ("stdout", w.HANDLE), ("stderr", w.HANDLE), ("attributes", ptr)]


class ProcessInfo(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]

    def poll(self):
        status = wait(self.process, 0)
        if status == 258:  # WAIT_TIMEOUT
            return None
        if status != 0:
            raise c.WinError(c.get_last_error())
        code = w.DWORD()
        checked(exit_code(self.process, c.byref(code)))
        return code.value


create_job = api("CreateJobObjectW", w.HANDLE, ptr, w.LPCWSTR)
set_info = api("SetInformationJobObject", w.BOOL, w.HANDLE, c.c_int, ptr, w.DWORD)
query_info = api("QueryInformationJobObject", w.BOOL, w.HANDLE, c.c_int, ptr, w.DWORD, ptr)
terminate = api("TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
close = api("CloseHandle", w.BOOL, w.HANDLE)
init_attrs = api("InitializeProcThreadAttributeList", w.BOOL, ptr, w.DWORD, w.DWORD, c.POINTER(size))
update_attr = api("UpdateProcThreadAttribute", w.BOOL, ptr, w.DWORD, size, ptr, size, ptr, ptr)
delete_attrs = api("DeleteProcThreadAttributeList", None, ptr)
create_process = api("CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, ptr, ptr, w.BOOL, w.DWORD,
                     ptr, w.LPCWSTR, c.POINTER(StartupInfoEx), c.POINTER(ProcessInfo))
exit_code = api("GetExitCodeProcess", w.BOOL, w.HANDLE, c.POINTER(w.DWORD))
wait = api("WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)


@contextmanager
def launch(command, cwd, out):
    """Limit inherited handles to stdio and assign the job before any payload instruction runs."""
    with ExitStack() as lifetime:
        job = checked(create_job(None, None))
        lifetime.callback(close, job)
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        checked(set_info(job, 9, c.byref(limits), c.sizeof(limits)))
        proc = ProcessInfo()
        with ExitStack() as startup:
            null = startup.enter_context(open(os.devnull, "rb"))
            handles = []
            for stream in (null, out):
                fd = os.dup(stream.fileno())
                startup.callback(os.close, fd)
                handle = msvcrt.get_osfhandle(fd)
                os.set_handle_inheritable(handle, True)
                handles.append(handle)
            n = size()
            init_attrs(None, 2, 0, c.byref(n))  # size query returns ERROR_INSUFFICIENT_BUFFER
            attrs = c.create_string_buffer(n.value)
            checked(init_attrs(attrs, 2, 0, c.byref(n)))
            startup.callback(delete_attrs, attrs)
            stdio = (w.HANDLE * 2)(*handles)
            jobs = (w.HANDLE * 1)(job)
            for key, values in ((0x20002, stdio), (0x2000D, jobs)):  # HANDLE_LIST, JOB_LIST
                checked(update_attr(attrs, 0, key, values, c.sizeof(values), None, None))
            si = StartupInfoEx()
            si.cb, si.flags = c.sizeof(si), 0x100  # STARTF_USESTDHANDLES
            si.stdin, si.stdout = handles
            si.stderr = si.stdout
            si.attributes = c.addressof(attrs)
            args = c.create_unicode_buffer(subprocess.list2cmdline(command))
            flags = 0x80000 | 0x08000000 | 0x20  # extended startup info, no window, Normal priority
            checked(create_process(None, args, None, None, True, flags, None, cwd, c.byref(si), c.byref(proc)))
            startup.callback(close, proc.thread)
            lifetime.callback(close, proc.process)
        try:
            yield proc
        finally:
            checked(terminate(job, 1))
            accounting = Accounting()
            while True:
                checked(query_info(job, 1, c.byref(accounting), c.sizeof(accounting), None))
                if accounting.active == 0:
                    break
                time.sleep(0.01)
