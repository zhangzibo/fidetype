"""Opt-in approval on a private, foreground classic Windows console.

Use a trusted desktop and host with exclusive console access. Keep the agent
and backend processes off this console. Standard streams must be redirected.
Shared shells, hidden consoles, Windows Terminal pseudoconsoles and other OSes
are unsupported. This cannot protect against a compromised host or desktop.
Use the default monotonic firewall clock and pass confirm=terminal_confirm
to Firewall or make_proxy. No console opens on import or by default.

For a human demo select Windows Console Host as the default terminal and run
python -I -B tools/ghost/confirm_demo.py --interactive from the repository root.
"""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import ctypes
import json
import math
import os
import secrets
import struct
import sys
from threading import Lock, Thread
from time import monotonic, sleep

from fidetype.ghost.io.firewall import Approval, Challenge, CONFIRM_TIMEOUT

_busy = Lock()
# Win32 INPUT_RECORD with its KEY_EVENT_RECORD union member.
_KEY = struct.Struct("<H2xiHHHHI")
_LIMIT = 64


def _require(ok):
    if not ok:
        raise OSError("operator console unavailable")


class _Console:
    def __init__(self, kernel, user, reader, writer):
        self.kernel, self.user = kernel, user
        self.reader, self.writer = reader, writer
        self.display: tuple[int, ...] | None = None

    def screen(self):
        # CONSOLE_SCREEN_BUFFER_INFO contains eleven consecutive 16-bit fields.
        info = (ctypes.c_short * 11)()
        _require(self.kernel.GetConsoleScreenBufferInfo(self.writer, ctypes.byref(info)))
        width, height, x, y, _, left, top, right, bottom, _, _ = info
        # Console wrapping occurs at the buffer edge. Reject horizontal clipping.
        _require(left == 0 and right + 1 == width > 0 and 0 <= top <= bottom < height)
        return width, height, x, y, top, bottom

    def check(self):
        pid = ctypes.c_uint32()
        window = self.kernel.GetConsoleWindow()
        _require(window and self.user.IsWindowVisible(window)
                 and self.user.GetForegroundWindow() == window
                 and self.kernel.GetConsoleProcessList(ctypes.byref(pid), 1) == 1
                 and pid.value == os.getpid())
        if self.display is not None:
            _require(self.screen() == self.display)

    def flush(self):
        self.check()
        _require(self.kernel.FlushConsoleInputBuffer(self.reader))

    def show(self, text):
        self.check()
        width, height, _, _, top, bottom = self.screen()
        # Each printable ASCII character uses one cell. Reserve a row for
        # every CRLF and every automatic wrap, including an exact-width line.
        rows = sum(1 + len(line) // width for line in text.split("\r\n"))
        _require(rows <= bottom - top + 1)
        written = ctypes.c_uint32()
        _require(self.kernel.WriteConsoleW(self.writer, text, len(text), ctypes.byref(written), None)
                 and written.value == len(text))
        self.display = self.screen()
        new_width, new_height, x, y, top, bottom = self.display
        _require((new_width, new_height) == (width, height) and x == 0
                 and top + rows - 1 <= y <= bottom)
        # Never flush away a focus change or accept typing during the write.
        _require(not self.keys())

    def keys(self):
        # Peek at the entire bounded queue. A blocking line reader could
        # outlive the challenge and consume input for a later request.
        self.check()
        buf = ctypes.create_string_buffer(_KEY.size * _LIMIT)
        count = ctypes.c_uint32()
        _require(self.kernel.PeekConsoleInputW(self.reader, buf, _LIMIT, ctypes.byref(count))
                 and count.value < _LIMIT)
        chars = []
        for kind, down, repeat, _, _, char, _ in _KEY.iter_unpack(buf.raw[:count.value * _KEY.size]):
            # The same union slot holds bSetFocus for FOCUS_EVENT.
            _require(kind != 0x0004 and (kind != 0x0010 or down))  # resize or lost focus
            if kind == 1 and down:  # KEY_EVENT
                _require(repeat == 1)
                chars.append(chr(char))
        return "".join(chars)


@contextmanager
def _console():
    if sys.platform != "win32":
        raise OSError("unsupported console")
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel.GetConsoleWindow.restype = user.GetForegroundWindow.restype = ctypes.c_void_p
    user.IsWindowVisible.argtypes = [ctypes.c_void_p]
    mode = ctypes.c_uint32()
    for fd in (0, 1, 2):
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
        _require(not kernel.GetConsoleMode(handle, ctypes.byref(mode)))
    with ExitStack() as stack:
        handles = []
        for device in ("CONIN$", "CONOUT$"):
            fd = os.open(device, os.O_RDWR | os.O_BINARY | os.O_NOINHERIT)
            stack.callback(os.close, fd)
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(fd))
            _require(fd > 2 and kernel.GetConsoleMode(handle, ctypes.byref(mode)))
            handles.append(handle)
        _require(mode.value & 3 == 3)  # processed output, wrap at end of line
        console = _Console(kernel, user, *handles)
        console.check()
        try:
            yield console
        finally:
            console.flush()


def _ask(text: str, start: float, deadline: float) -> bool:
    with _console() as console:
        console.flush()  # discard typeahead before the prompt starts
        code = f"{secrets.randbelow(100_000_000):08d}"
        if not start <= monotonic() < deadline:
            return False
        console.show(f"\r\nReview one action (JSON)\r\n{text}\r\n"
                     f"To approve type {code} and press Enter. Any other key declines.\r\n")
        expected = code + "\r"
        while start <= monotonic() < deadline:
            keys = console.keys()
            if not expected.startswith(keys):
                return False
            if keys == expected:
                console.check()
                return True
            sleep(.05)
    return False


def terminal_confirm(challenge: Challenge) -> Approval | None:
    """Accept exactly one freshly typed code and Enter before expiry."""
    try:
        start = monotonic()
        if not math.isfinite(challenge.expires_at) or challenge.expires_at <= start:
            return None
        deadline = min(challenge.expires_at, start + CONFIRM_TIMEOUT)
        action = dict(tool=challenge.name, argument=challenge.argument, risk=challenge.risk)
        if any(type(v) is not str or len(v) > 256 for v in action.values()):
            return None
        text = json.dumps(action, ensure_ascii=True)
        # Reject oversized displays and surrogate pairs that JSON would
        # silently combine into a different string on a round trip.
        if len(text) > 320 or json.loads(text) != action:
            return None
        # Classic console selection can stall even a write. Keep the console
        # reserved until cleanup finishes, but never hold the caller past expiry.
        accepted = False

        def ask():
            nonlocal accepted
            if not _busy.acquire(blocking=False):
                return
            try:
                accepted = _ask(text, start, deadline)
            except Exception:
                return
            finally:
                _busy.release()

        worker = Thread(target=ask, daemon=True)
        worker.start()
        worker.join(max(0., deadline - monotonic()))
        if not worker.is_alive() and accepted and start <= monotonic() < deadline:
            return Approval(challenge, approved=True)
    except Exception:
        # Terminal errors and typed data never reach the caller.
        return None
    return None
