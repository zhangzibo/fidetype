"""An opt-in Collector consumer for a Windows application's own TSF context.

Call deliver or replay on the owning STA inside a writable TSF edit callback.
Pointers and edit cookies are borrowed for that call only.
"""
from __future__ import annotations

import ctypes
import json
import sys
import threading
from uuid import UUID

from fidetype.collector.exporters import OsTextExporter


def insert_at_selection(context: int, edit_cookie: int, text: str, *, before_insert=None) -> None:
    """Insert via ITfInsertAtSelection on the caller's borrowed ITfContext."""
    if sys.platform != "win32":
        raise OSError("Windows TSF requires Windows")
    if (type(context) is not int or not 0 < context < 1 << (8 * ctypes.sizeof(ctypes.c_void_p))
            or type(edit_cookie) is not int or not 0 <= edit_cookie <= 0xffffffff):
        raise ValueError("a live ITfContext pointer and its current write cookie are required")
    pointer = ctypes.c_void_p
    hresult = ctypes.c_long
    interface = pointer()
    iid = (ctypes.c_ubyte * 16).from_buffer_copy(UUID("55ce16ba-3014-41c1-9ceb-fade1446ac6c").bytes_le)

    def method(obj, slot, result, *args):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(pointer))).contents
        return ctypes.WINFUNCTYPE(result, pointer, *args)(table[slot])

    def check(hr):
        if hr < 0:
            raise OSError(f"TSF insertion failed (HRESULT 0x{hr & 0xffffffff:08x})")

    check(method(context, 0, hresult, pointer, ctypes.POINTER(pointer))(context, iid, ctypes.byref(interface)))
    try:
        # cch is a count of UTF-16 code units, including surrogate pairs.
        cch = len(text.encode("utf-16-le")) // 2
        insert = method(interface, 3, hresult, ctypes.c_uint32, ctypes.c_uint32,
                        ctypes.c_wchar_p, ctypes.c_long, pointer)
        result = pointer()
        # COM interface lookup may have reentered the host.
        if before_insert is not None:
            before_insert()
        check(insert(interface, edit_cookie, 0, text, cch, ctypes.byref(result)))
        if result:
            method(result, 2, ctypes.c_ulong)(result)
    finally:
        method(interface, 2, ctypes.c_ulong)(interface)


class DocumentConsumer:
    """One document and one replay lifetime. The app owns the TSF edit session."""

    def __init__(self, *, separator=" ", audit_path=None, decision_tracker=None,
                 field_is_eligible=None):
        if field_is_eligible is not None and not callable(field_is_eligible):
            raise TypeError("field_is_eligible must be callable")
        self._owner = threading.current_thread()
        self._eligible = field_is_eligible
        self._revoked = False
        self._target = None
        self._tracker = decision_tracker
        self.exporter = OsTextExporter("document", lambda _: None, backend="windows-tsf",
                                       separator=separator, path=audit_path, on_type=self._insert)

    def __enter__(self):
        self._check_active()
        self.exporter.start()
        return self

    def __exit__(self, *exc):
        self.deactivate()
        self.exporter.stop()

    def deactivate(self):
        """Permanently revoke pending delivery on blur, opt-out or disconnect."""
        self._revoked = True

    def _check_active(self):
        if self._revoked or threading.current_thread() is not self._owner:
            raise PermissionError("delivery requires an active consumer on its owning thread")

    def _check_field(self):
        self._check_active()
        if self._eligible is not None:
            try:
                allowed = self._eligible(self._target[0])
            except BaseException:
                self.deactivate()
                raise
            if allowed is not True:
                self.deactivate()
                raise PermissionError("document field is no longer eligible")
            self._check_active()

    def _insert(self, text, event):
        self._check_field()
        insert_at_selection(*self._target, text, before_insert=self._check_field)

    def deliver(self, items, context: int, edit_cookie: int) -> None:
        """Deliver Collector (source, decision) items while this write cookie is valid."""
        if self._tracker is not None:
            items = self._tracked_items(items)
        self._deliver(items, context, edit_cookie)

    def _tracked_items(self, items):
        for source, event in items:
            if event.get("type") == "trust_decision":
                line = json.dumps(event, ensure_ascii=True, allow_nan=False)
                event = self._tracked_event(line, event)
            yield source, event

    def _tracked_event(self, line, event):
        permitted = self._tracker.Push(line).ForwardableText
        shown = event.get("shown")
        if permitted is not None and isinstance(shown, list) and shown and permitted == shown[0]:
            return event
        # Preserve sequence and finality for the existing TSF duplicate checks.
        # A vetoed record cannot insert or create a typed-output audit row.
        return {**event, "shown": []}

    def _deliver(self, items, context, edit_cookie):
        self._check_active()
        if self._target is not None:
            raise RuntimeError("reentrant document delivery")
        self._target = (context, edit_cookie)
        try:
            self._check_field()
            self.exporter.deliver(items)
        finally:
            self._target = None

    def replay(self, lines, context: int, edit_cookie: int) -> None:
        """Read the Collector's complete, ordered trust_decision JSON Lines stream."""
        self._deliver(self._replay_items(lines), context, edit_cookie)

    def _replay_items(self, lines):
        for line in lines:
            record = json.loads(line)
            if not isinstance(record, dict) or record.get("type") != "trust_decision":
                raise ValueError("expected an ordered trust_decision log, including non-commits")
            if self._tracker is not None:
                record = self._tracked_event(line, record)
            yield "decisions", record
