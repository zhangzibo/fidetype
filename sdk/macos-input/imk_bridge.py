"""Synchronous Collector delivery inside an application-owned input method."""

import threading

from fidetype.collector.exporters import OsTextExporter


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

    def deactivate(self):
        """Revoke the focus and every callback issued for it."""
        if threading.current_thread() is not self._owner:
            raise RuntimeError("focus changes require the host thread")
        self._client = self._focus = self._binding = None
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
        if (not all(isinstance(value, str) and value for value in (stream, session))
                or session in self._sessions or not callable(field_is_eligible)):
            raise ValueError("fresh authorized session required")

        def eligible():
            try:
                allowed = field_is_eligible(self._client, focus) is True
            except Exception:
                allowed = False
            if not allowed and self._binding is permit:
                self._binding = None
            return allowed and self._binding is permit

        if not eligible():
            raise ValueError("eligible focused field required")
        self._sessions.add(session)

        def insert(text, event):
            if self._binding is not permit or "\x00" in text:
                return
            # Proxy method resolution can synchronously change the focused field.
            insert_text = self._client.insertText_replacementRange_
            if self._binding is permit and eligible():
                insert_text(text, self._selection)

        sink = OsTextExporter("imk", lambda _: None, backend="windows-tsf",
                              separator="", on_type=insert)

        def deliver(items):
            if (threading.current_thread() is not self._owner or self._delivering
                    or self._binding is not permit):
                return
            self._delivering = True
            try:
                for source, event in items:
                    if self._binding is not permit:
                        return
                    if source == stream and event.get("session") == session:
                        sink.deliver([(source, event)])
            finally:
                self._delivering = False

        return deliver
