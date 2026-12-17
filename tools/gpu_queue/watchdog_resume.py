"""Opt-in recovery for cooperative, checkpoint-resuming jobs.

Runner hooks (under the normal tick lock except the watchdog writer):
validate the job with policy_error, call prepare before saving job.json,
and use write_pause for a resource pause. Call arm with the supervisor exit source.
For a real tick halted on that paused job, call advance once. On True,
call start immediately under the lock. Never call advance for status or dry runs.
The unchanged job command must already resume its own checkpoint.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import stat
import tempfile


KEY = "watchdog_resume_checks"
STATE = "watchdog_resume"
RECEIPT = "watchdog-pause.json"


def policy_error(job):
    if KEY not in job:
        return None
    if type(job[KEY]) is not int or job[KEY] < 2:
        return f"{KEY} must be an integer of at least 2"
    if "timeout_s" in job or not job.get("pause_file") or not job.get("output_dir"):
        return f"{KEY} requires a cooperative job with explicit pause_file and output_dir"
    return None


def _fingerprint(job, resources):
    return hashlib.sha256(json.dumps([job, resources], sort_keys=True).encode()).hexdigest()


def prepare(spec, job):
    if KEY in job and not policy_error(job) and job.get("approved") is True:
        spec[STATE] = _fingerprint(job, spec["resources"])


def _identity(st):
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or not st.st_ino:
        raise ValueError("not a unique regular pause file")
    return [st.st_dev, st.st_ino]


def write_pause(run, spec, text):
    """Exclusive creation. A missing or partial receipt leaves a manual pause."""
    path = Path(spec["pause_file"])
    if STATE not in spec:
        with path.open("x", encoding="utf-8") as marker:
            marker.write(text)
        return
    payload = (text.rstrip() + " " + secrets.token_hex(24) + "\n").encode()
    with path.open("xb") as marker:
        marker.write(payload)
        marker.flush()
        identity = _identity(os.fstat(marker.fileno()))
    receipt = {"job": spec["id"], "run": str(run), "policy": spec[STATE],
               "path": str(path), "identity": identity, "mtime": path.lstat().st_mtime_ns,
               "payload": payload.decode()}
    try:
        with (Path(run) / RECEIPT).open("x", encoding="utf-8") as out:
            json.dump(receipt, out)
    except FileExistsError as exc:
        raise OSError("duplicate watchdog receipt, manual recovery required") from exc


def arm(js, run, source):
    """Bind the recovery counter to this attempt only."""
    js.pop(STATE, None)
    if (source == "process" and js.get("status") == "paused" and js.get("last_exit") == 3
            and (Path(run) / RECEIPT).is_file()):
        js[STATE] = {"run": str(run), "checks": 0}


def _verify(stream, receipt):
    info = os.fstat(stream.fileno())
    if not isinstance(receipt["payload"], str) or not receipt["payload"]:
        raise ValueError("invalid watchdog receipt")
    data = receipt["payload"].encode()
    if (_identity(info) != receipt["identity"] or info.st_mtime_ns != receipt["mtime"]
            or stream.read(len(data) + 1) != data):
        raise ValueError("watchdog pause changed")


def _remove_windows(path, receipt):
    # Deny concurrent writes and renames. Delete by the verified handle, never by name.
    import ctypes
    from ctypes import wintypes as w
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    create.restype = w.HANDLE
    # GENERIC_READ | DELETE, share read, OPEN_EXISTING, OPEN_REPARSE_POINT
    handle = create(str(path), 0x80010000, 1, None, 3, 0x00200000, None)
    if handle == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        kernel.CloseHandle(w.HANDLE(handle))
        raise
    with os.fdopen(fd, "rb") as stream:
        _verify(stream, receipt)
        delete = w.BOOL(True)
        # FileDispositionInfo
        if not kernel.SetFileInformationByHandle(w.HANDLE(handle), 4, ctypes.byref(delete), ctypes.sizeof(delete)):
            raise ctypes.WinError(ctypes.get_last_error())


def _remove(path, receipt):
    if os.name == "nt":
        _remove_windows(path, receipt)
    else:
        # Isolate the directory entry before final verification. On a race,
        # restore a foreign file without overwriting any newer operator pause.
        folder = Path(tempfile.mkdtemp(dir=path.parent, prefix=".watchdog-"))
        held = folder / "pause"
        try:
            path.rename(held)
            try:
                _check_marker(held, receipt)
            except (OSError, ValueError):
                os.link(held, path, follow_symlinks=False)
                held.unlink()
                raise
            held.unlink()
        finally:
            if not os.path.lexists(held):
                folder.rmdir()


def _check_marker(path, receipt):
    if _identity(path.lstat()) != receipt["identity"]:
        raise ValueError("pause file replaced")
    with path.open("rb") as stream:
        _verify(stream, receipt)


class _Probe:
    """Treat invalid readings as unreadable during recovery."""

    def __init__(self, probe):
        self.probe = probe

    def disk_free_gb(self, path):
        value = self.probe.disk_free_gb(path)
        return value if value is not None and math.isfinite(value) and value >= 0 else None

    def ram_gb(self):
        pair = self.probe.ram_gb()
        if pair is not None:
            free, total = pair
            if 0 <= free <= total and total > 0 and math.isfinite(total):
                return pair
        return None


def _admission(runner, jid, *, final=False):
    # Reuse the full current start policy, including extra output disks,
    # approval, gates and PID guards, without publishing a pending state.
    for key, value in runner.res.items():
        if key.startswith("start_") and "_floor_" in key and not 0 <= float(value) < math.inf:
            raise ValueError(f"invalid resource floor {key}")
    preview = copy.copy(runner)
    preview.state = copy.deepcopy(runner.state)
    preview.state["jobs"][jid]["status"] = "pending"
    if final:
        # The real start must check for new markers as well as fresh resources.
        preview.state["jobs"][jid].pop(STATE)
    preview.probe = _Probe(runner.probe)
    action, first, why = preview.next_action()
    return None if action == "start" and first["id"] == jid else why


def _guard(runner, job, record):
    run = Path(record["run"])
    receipt = json.loads((run / RECEIPT).read_text(encoding="utf-8"))
    path = runner.pause_file(job)
    if (KEY not in job or policy_error(job) or job.get("approved") is not True
            or receipt["policy"] != _fingerprint(job, runner.res)
            or receipt["job"] != job["id"] or receipt["run"] != str(run)
            or receipt["path"] != str(path)):
        raise ValueError("watchdog policy, run or job changed")
    _check_marker(path, receipt)
    for marker in (path.with_name("stop"), runner.output_dir(job) / "stop",
                   runner.path(job.get("done_marker"), job), runner.path(job.get("fail_marker"), job)):
        if marker is not None:
            try:
                marker.lstat()
            except FileNotFoundError:
                continue
            raise ValueError(f"blocking marker {marker}")
    return path, receipt


def advance(runner, job):
    """Authorize one immediate launch. Keep the durable pause until start saves running."""
    jid = job["id"]
    js = runner.state["jobs"].get(jid, {})
    if runner.state.get("current") or js.get("status") != "paused" or js.get("last_exit") != 3 or STATE not in js:
        return False
    record = js[STATE]
    try:
        path, receipt = _guard(runner, job, record)
        if type(record["checks"]) is not int or not 0 <= record["checks"] < job[KEY]:
            raise ValueError("invalid recovery counter")
        reason = _admission(runner, jid)
        count = 0 if reason is not None else record["checks"] + 1
        record["checks"] = count
        runner.log("watchdog_recovery_check", job=jid, checks=count, required=job[KEY], reason=reason)
        if count < job[KEY]:
            runner.save()
            return False
        runner.log("watchdog_resume_request", job=jid, run=record["run"], pause_file=str(path))
        _guard(runner, job, record)
        _remove(path, receipt)
        runner.log("watchdog_requeued", job=jid, run=record["run"])
        runner.status_line("REQUEUE", jid, "watchdog pause removed, checking final admission")
        if receipt["policy"] != _fingerprint(job, runner.res):
            raise ValueError("watchdog policy changed during recovery")
        reason = _admission(runner, jid, final=True)
        if reason is not None:
            raise ValueError(f"final admission failed: {reason}")
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        js.pop(STATE, None)
        runner.save()
        runner.log("watchdog_resume_blocked", job=jid, why=str(exc))
        runner.status_line("HALT", jid, "manual recovery required")
        return False
    # No pending state on disk, even if the runner exits before launch.
    js.pop(STATE)
    js["status"] = "pending"
    return True
