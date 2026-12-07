"""Optional literal text output to one selected Windows edit control."""

from __future__ import annotations

import ctypes
import re
import sys
import threading
import unicodedata
import uuid
from ctypes import wintypes as w
from typing import Any, Callable, Mapping

from fidetype.aac_bridge.core import Segment


class _GUIThreadInfo(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND),
                ("capture", w.HWND), ("menuOwner", w.HWND), ("moveSize", w.HWND),
                ("caret", w.HWND), ("caretRect", w.RECT)]


class _WindowsEdit:
    """Pin both the foreground window and the exact editable child. Never set focus."""

    def __init__(self, pid: int) -> None:
        if sys.platform != "win32" or not 0 < pid <= 0xffffffff:
            raise ValueError("Windows text output needs Windows and a positive Windows process ID")
        self.pid = pid
        api = ctypes.WinDLL("user32", use_last_error=True)

        def bind(name, result, *args):
            fn = getattr(api, name)
            fn.restype, fn.argtypes = result, args
            return fn

        self.foreground = bind("GetForegroundWindow", w.HWND)
        self.thread_info = bind("GetGUIThreadInfo", w.BOOL, w.DWORD, ctypes.POINTER(_GUIThreadInfo))
        self.owner = bind("GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
        self.root = bind("GetAncestor", w.HWND, w.HWND, w.UINT)
        self.class_name = bind("GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
        self.style = bind("GetWindowLongW", w.LONG, w.HWND, ctypes.c_int)
        self.visible = bind("IsWindowVisible", w.BOOL, w.HWND)
        self.enabled = bind("IsWindowEnabled", w.BOOL, w.HWND)
        self.unicode = bind("IsWindowUnicode", w.BOOL, w.HWND)
        self.set_prop = bind("SetPropW", w.BOOL, w.HWND, w.LPCWSTR, w.HANDLE)
        self.get_prop = bind("GetPropW", w.HANDLE, w.HWND, w.LPCWSTR)
        self.remove_prop = bind("RemovePropW", w.HANDLE, w.HWND, w.LPCWSTR)
        self.send = bind("SendMessageTimeoutW", ctypes.c_ssize_t, w.HWND, w.UINT, ctypes.c_size_t,
                         ctypes.c_void_p, w.UINT, w.UINT, ctypes.POINTER(ctypes.c_size_t))
        self.tag = "Fidetype-AAC-" + uuid.uuid4().hex
        self.target = None

    def focused_edit(self):
        window = self.foreground()
        info = _GUIThreadInfo()
        info.cbSize = ctypes.sizeof(info)
        if not window or not self.thread_info(0, ctypes.byref(info)) or info.active != window:
            return None
        field = info.focus
        if not field or info.flags & ~1 or self.root(field, 2) != window:
            return None
        for hwnd in (window, field):
            pid = w.DWORD()
            if not self.owner(hwnd, ctypes.byref(pid)) or pid.value != self.pid:
                return None
            if not self.enabled(hwnd) or not self.visible(hwnd):
                return None
        name = ctypes.create_unicode_buffer(64)
        if not self.class_name(field, name, len(name)) or name.value.lower() not in {
                "edit", "richedit20w", "richedit50w"}:
            return None
        # ES_PASSWORD and ES_READONLY. Fail closed on a failed style read.
        style = self.style(field, -16)
        if not style or style & (0x20 | 0x800) or not self.unicode(field):
            return None
        return window, field

    def capture(self) -> None:
        target = self.focused_edit()
        if target is None or not self.set_prop(target[1], self.tag, 1):
            raise ValueError("cannot select a writable Windows edit field in the requested foreground app")
        self.target = target
        if not self.matches():
            self.close()
            raise ValueError("the selected Windows text field changed during selection")

    def matches(self) -> bool:
        return (self.target is not None and self.focused_edit() == self.target
                and self.get_prop(self.target[1], self.tag) == 1)

    def insert(self, text: str) -> bool:
        if not self.matches():
            return False
        # EM_REPLACESEL addresses the pinned field even if another app gains
        # focus between this check and delivery. Never inject a global key.
        buf = ctypes.create_unicode_buffer(text)
        return bool(self.send(self.target[1], 0x00C2, 1, buf, 0x23, 500, None))

    def close(self) -> None:
        if self.target and self.get_prop(self.target[1], self.tag) == 1:
            self.remove_prop(self.target[1], self.tag)
        self.target = None


class WindowsText:
    def __init__(self, edit: _WindowsEdit, log: Callable[[str], None]) -> None:
        self.edit = edit
        self.log = log
        self.lock = threading.Lock()
        self.active = True
        self.sent = False
        self.seen: set[tuple] = set()
        self.warned_identity = False

    def offer(self, event: Mapping[str, Any], segment: Segment) -> None:
        with self.lock:
            if not self.active:
                return
            key = self._identity(event)
            if key is None:
                if not self.warned_identity:
                    self.log("Windows text skipped a commit without a stable input or utterance identity")
                    self.warned_identity = True
                return
            if key in self.seen:
                return
            self.seen.add(key)
            if any(unicodedata.category(c) in {"Cc", "Cs"} for c in segment.text):
                self.log("Windows text skipped an invalid text character")
                return
            try:
                delivered = self.edit.insert((" " if self.sent else "") + segment.text)
            except OSError:
                delivered = False
            if not delivered:
                self.active = False
                self.edit.close()
                self.log("Windows text stopped: target changed or delivery failed. Restart to select again.")
                return
            self.sent = True

    @staticmethod
    def _identity(event: Mapping[str, Any]) -> tuple | None:
        session, utterance = event.get("session"), event.get("utterance")
        if isinstance(session, str) and session and type(utterance) is int and utterance >= 0:
            return ("utterance", session, utterance)
        # A linked input record can identify a commit without session numbering.
        source = event.get("input")
        if isinstance(source, Mapping):
            digest = source.get("hypothesis_sha256")
            if isinstance(digest, str) and re.fullmatch("[a-fA-F0-9]{64}", digest):
                stream = source.get("stream_id")
                return ("hypothesis", stream if isinstance(stream, str) else "", digest.lower())
        return None

    def close(self) -> None:
        with self.lock:
            self.active = False
            self.edit.close()


def select_target(pid: int, log: Callable[[str], None]) -> WindowsText:
    import time

    edit = _WindowsEdit(pid)
    log(f"Focus the intended text field in process {pid} within five seconds. Ctrl+C cancels.")
    time.sleep(5)
    edit.capture()
    log("Windows text armed for the selected field")
    return WindowsText(edit, log)
