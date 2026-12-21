"""Synchronous Collector delivery inside an application-owned input method."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import threading

from fidetype.collector.exporters import OsTextExporter


def _load_audit():
    # Bundles ship the shared, platform-neutral helper next to this module.
    # In a checkout use its source directly, without changing the host import path.
    source = Path(__file__).resolve().with_name("fidetype_field_audit.py")
    if not source.is_file():
        source = source.parent.parent / "linux-ibus" / source.name
    spec = spec_from_file_location("fidetype_field_audit", source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.FieldAudit


FieldAudit = _load_audit()


class InputBridge:
    def __init__(self):
        # Load Foundation only in a host that opts into this bridge.
        from Foundation import NSMakeRange, NSNotFound

        self._selection = NSMakeRange(NSNotFound, NSNotFound)
        self._owner = threading.current_thread()
        self._client = None
        self._focus = None
        self._binding = None
        self._sessions = set()
        self._delivering = False
        self._audit = FieldAudit()

    def deactivate(self):
        """Revoke the focus and every callback issued for it."""
        if threading.current_thread() is not self._owner:
            raise RuntimeError("focus changes require the host thread")
        self._client = self._focus = self._binding = None
        self._audit.clear()
        # A second blur during client selector lookup must also be observable.
        self._generation = object()

    def activate(self, client):
        """Start a new focus, including moves between fields of one client."""
        self.deactivate()
        generation = self._generation
        if not callable(getattr(client, "insertText_replacementRange_", None)):
            raise ValueError("an input method client is required")
        if self._generation is not generation:
            raise ValueError("focus changed during activation")
        self._client = client
        self._focus = object()
        return self._focus

    def bind(self, focus, *, stream, session, field_is_eligible):
        if (threading.current_thread() is not self._owner or focus is None
                or focus is not self._focus):
            raise ValueError("current focus required")
        self._binding = permit = object()
        self._audit.clear()
        if (not all(type(value) is str and value for value in (stream, session))
                or session in self._sessions or not callable(field_is_eligible)):
            raise ValueError("fresh authorized session required")

        def active():
            return threading.current_thread() is self._owner and self._binding is permit

        def revoke():
            if self._binding is permit:
                self._binding = None
                self._audit.clear()

        def eligible():
            try:
                allowed = field_is_eligible(self._client, focus) is True
            except Exception:
                allowed = False
            if not allowed:
                revoke()
            return allowed and active()

        if not eligible():
            raise ValueError("eligible focused field required")
        self._sessions.add(session)

        def insert(text, event):
            if self._binding is not permit or "\x00" in text:
                return

            def resolve():
                # Proxy method resolution can synchronously change the focused field.
                try:
                    insert_text = self._client.insertText_replacementRange_
                except Exception:
                    revoke()
                    raise
                if not callable(insert_text):
                    revoke()
                    return None
                if active() and eligible():
                    return insert_text, (text, self._selection)
                return None

            self._audit.invoke(stream, text, event, resolve)

        sink = OsTextExporter("imk", lambda _: None, backend="windows-tsf",
                              separator="", on_type=insert)

        def deliver(items, *, _check_visit=None):
            if not active() or self._delivering:
                return
            self._delivering = True
            try:
                for source, event in self._audit.submissions(items, active, revoke, _check_visit):
                    if source == stream and event.get("session") == session:
                        sink.deliver([(source, event)])
            finally:
                self._delivering = False

        deliver.audit_snapshot = lambda: self._audit.snapshot() if active() else ()
        return deliver
