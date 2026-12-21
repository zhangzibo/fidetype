"""An opt-in Collector consumer for a Windows application's own TSF context.

Call deliver or replay on the owning STA inside a writable TSF edit callback.
Pointers and edit cookies are borrowed for that call only.
"""
from __future__ import annotations

import ctypes
import json
import sys
import threading
from typing import NamedTuple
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


class AuditEntry(NamedTuple):
    """An immutable output attempt. Do not log or forward the contents."""

    stream: str
    typed: str
    decision_json: bytes
    status: str

    @property
    def decision(self) -> dict:
        """Decode a separate copy so callers cannot change the retained record."""
        return json.loads(self.decision_json)

    def __repr__(self):
        return f"<AuditEntry status={self.status!r}>"


class DocumentConsumer:
    """One document and one replay lifetime. The app owns the TSF edit session.

    Keep the full decision and exact insertion in memory until deactivation.
    A failed TSF call may have changed the document, so keep it unconfirmed.
    Only an explicit audit_path persists successful insertions.

    Submit at most 1024 items per call, with a 4 MiB preparation budget
    measured by Python object sizes. Split longer logs across ordered calls
    on this consumer. The document audit has separate lifetime limits.
    """

    _MAX_AUDIT_ROWS = 128
    _MAX_AUDIT_BYTES = 1 << 20
    _MAX_BATCH_ROWS = 1024
    _MAX_BATCH_BYTES = 4 << 20

    def __init__(self, *, separator=" ", audit_path=None, decision_tracker=None,
                 field_is_eligible=None):
        if field_is_eligible is not None and not callable(field_is_eligible):
            raise TypeError("field_is_eligible must be callable")
        self._owner = threading.current_thread()
        self._eligible = field_is_eligible
        self._revoked = False
        self._target = None
        self._source = None
        self._tracker = decision_tracker
        # Revocation may come from another thread. Never hold this across COM.
        self._audit_lock = threading.Lock()
        self._audit: list[AuditEntry] = []
        self._audit_bytes = 0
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
        with self._audit_lock:
            self._revoked = True
            self._audit.clear()
            self._audit_bytes = 0

    def audit_snapshot(self) -> tuple[AuditEntry, ...]:
        """Return private attempts on the active document's owning thread only.

        An attempt is uncertain until TSF accepts it. The host must discard
        any copies it holds when the field loses consent.
        """
        if threading.current_thread() is not self._owner:
            return ()
        with self._audit_lock:
            return () if self._revoked else tuple(self._audit)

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
        if len(self._audit) >= self._MAX_AUDIT_ROWS:
            raise BufferError("document audit is full")
        if type(self._source) is not str or type(text) is not str or "\x00" in text:
            raise ValueError("unrecordable document output")
        decision = json.dumps(event, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        total = self._audit_bytes + len(decision) + len(text.encode("utf-8")) + len(self._source.encode("utf-8"))
        if total > self._MAX_AUDIT_BYTES:
            raise BufferError("document audit is full")
        if json.loads(decision) != event:
            raise ValueError("document decision cannot be recorded losslessly")
        pending = AuditEntry(self._source, text, decision, "uncertain")
        confirmed = pending._replace(status="accepted")
        with self._audit_lock:
            self._check_active()
            self._audit.append(pending)
            self._audit_bytes = total

        def ready():
            # Interface lookup and the final consent check can reenter the host.
            self._check_field()
            if not self._audit or self._audit[-1] is not pending:
                raise RuntimeError("document audit unavailable")

        insert_at_selection(*self._target, text, before_insert=ready)
        # A synchronous editor callback may already have revoked and cleared it.
        with self._audit_lock:
            if not self._revoked:
                self._audit[-1] = confirmed

    def deliver(self, items, context: int, edit_cookie: int) -> None:
        """Deliver Collector (source, decision) items while this write cookie is valid."""
        self._deliver(items, context, edit_cookie, replay=False)

    def _live_items(self, items):
        # Both iter() and next() may change focus. After each yield the caller
        # copies that item before we check consent again and advance the source.
        self._check_field()
        iterator = iter(items)
        while True:
            self._check_field()
            try:
                item = next(iterator)
            except StopIteration:
                return
            yield item

    def _freeze_batch(self, items, replay):
        """Freeze concrete batches before callbacks and live items as they arrive."""
        remaining = self._MAX_BATCH_BYTES

        def freeze(value):
            # Charge each container and leaf before copying it, including repeated
            # references. Do not invoke user-defined copy or serialization hooks.
            nonlocal remaining
            kind = type(value)
            if kind not in (dict, list, str, int, float, bool, type(None), bytes, bytearray):
                raise ValueError("unsupported document record")
            remaining -= sys.getsizeof(value)
            if remaining < 0:
                raise BufferError("document batch is too large")
            if kind is dict:
                return {freeze(k): freeze(v) for k, v in value.items()}
            if kind is list:
                return [freeze(v) for v in value]
            return bytes(value) if kind is bytearray else value

        batch = []
        for index, item in enumerate(items):
            self._check_active()
            if index >= self._MAX_BATCH_ROWS:
                raise BufferError("document batch is too large")
            if replay:
                if type(item) not in (str, bytes, bytearray):
                    raise ValueError("expected a decision log line")
                batch.append(("decisions", freeze(item)))
            else:
                source, event = item
                if type(event) is not dict:
                    raise ValueError("expected a Collector event")
                if event.get("type") == "trust_decision":
                    batch.append((freeze(source), freeze(event)))
        return batch

    def _tracked_event(self, line, event):
        permitted = self._tracker.Push(line).ForwardableText
        shown = event.get("shown")
        if permitted is not None and isinstance(shown, list) and shown and permitted == shown[0]:
            return event
        # Preserve sequence and finality for the existing TSF duplicate checks.
        # A vetoed record cannot insert or create a typed-output audit row.
        return {**event, "shown": []}

    def _deliver(self, items, context, edit_cookie, *, replay):
        self._check_active()
        if self._target is not None:
            raise RuntimeError("reentrant document delivery")
        self._target = (context, edit_cookie)
        # A rejected concrete batch must not call the host at all. A live
        # source can change focus as soon as iteration starts.
        live = type(items) is not list and type(items) is not tuple
        batch = None
        try:
            batch = self._freeze_batch(self._live_items(items) if live else items, replay)
            self._check_field()
            for source, record in batch:
                self._check_active()
                event = json.loads(record) if replay else record
                if replay and (not isinstance(event, dict) or event.get("type") != "trust_decision"):
                    raise ValueError("expected an ordered trust_decision log, including non-commits")
                if self._tracker is not None:
                    line = record if replay else json.dumps(event, ensure_ascii=True, allow_nan=False)
                    event = self._tracked_event(line, event)
                self._source = source
                self.exporter.deliver([(source, event)])
        except BaseException:
            # An exception can bypass the next eligibility check. Check while
            # the context is still borrowed and preserve the original failure.
            if (live or batch is not None) and not self._revoked:
                try:
                    self._check_field()
                except BaseException:
                    self.deactivate()
            raise
        finally:
            self._source = None
            self._target = None

    def replay(self, lines, context: int, edit_cookie: int) -> None:
        """Read an ordered batch of trust_decision JSON Lines, including non-commits."""
        self._deliver(lines, context, edit_cookie, replay=True)
