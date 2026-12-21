"""Explicit, synchronous Collector attachment for an application-owned IBus.Engine."""

import threading

from fidetype.collector.exporters import OsTextExporter
from fidetype_field_audit import FieldAudit


def attach(engine):
    """Attach before the engine receives its first enable and focus signals."""
    import gi

    gi.require_version("IBus", "1.0")
    from gi.repository import IBus

    if not isinstance(engine, IBus.Engine) or not engine.get_property("has-focus-id"):
        raise ValueError("an IBus engine with context-identified focus is required")
    return EngineBridge(engine, IBus)


class EngineBridge:
    def __init__(self, engine, ibus):
        self._engine = engine
        self._ibus = ibus
        self._owner = threading.current_thread()
        self._enabled = False
        self._context = None
        self._plain = None
        self._permit = None
        self._audit = FieldAudit()
        self._delivering = False
        self._sessions = set()
        self._handlers = []
        try:
            for signal, callback in (
                ("enable", self._enable), ("disable", self._disable), ("destroy", self.close),
                ("focus-in-id", self._focus), ("focus-out-id", self._blur),
                ("focus-in", self._blur), ("focus-out", self._blur), ("reset", self._blur),
                ("set-content-type", self._content),
            ):
                self._handlers.append(engine.connect(signal, callback))
        except Exception:
            self.close()
            raise

    def _enable(self, *_):
        self._enabled = True

    def _disable(self, *_):
        self._enabled = False
        self._blur()

    def _blur(self, *_):
        self._audit.clear()
        self._context = None
        self._plain = None
        self._permit = object()

    def _focus(self, engine, path, client):
        self._blur()
        if path and client and not client.startswith("fake"):
            self._context = path

    def _content(self, engine, purpose, hints):
        self._audit.clear()
        self._permit = object()
        self._plain = self._ordinary_content(purpose, hints)

    def _ordinary_content(self, purpose, hints):
        return (isinstance(purpose, int) and not isinstance(purpose, bool)
                and purpose == self._ibus.InputPurpose.FREE_FORM
                and isinstance(hints, int) and not isinstance(hints, bool) and hints == 0)

    def bind(self, *, context, stream, session, field_is_plain, read_field_content=None):
        """Return a delivery callback for one freshly authorized trusted source."""
        if (threading.current_thread() is not self._owner or not self._enabled or self._plain is False
                or not context
                or context != self._context or not all(type(s) is str and s for s in (stream, session))
                or session in self._sessions or not callable(field_is_plain)):
            raise ValueError("fresh focused session required")

        def content_confirmed():
            if self._plain is not None:
                return self._plain
            if not callable(read_field_content):
                return False
            try:
                pair = read_field_content(context)
                return isinstance(pair, tuple) and len(pair) == 2 and self._ordinary_content(*pair)
            except Exception:
                return False

        generation = self._permit
        if not content_confirmed() or generation is not self._permit:
            raise ValueError("current field content required")
        self._sessions.add(session)
        self._audit.clear()
        permit = self._permit = object()

        def active():
            return threading.current_thread() is self._owner and self._permit is permit

        def revoke():
            if self._permit is permit:
                self._permit = None
                self._audit.clear()

        def insert(text, event):
            if not active() or event.get("session") != session or "\x00" in text:
                return

            def resolve():
                try:
                    plain = content_confirmed() and active() and field_is_plain(context)
                except Exception:
                    plain = False
                if not active():
                    return None
                if plain is not True:
                    revoke()
                    return None
                try:
                    commit = self._engine.commit_text
                except Exception:
                    revoke()
                    raise
                if not callable(commit):
                    revoke()
                    return None
                if not active():
                    return None
                native = self._ibus.Text.new_from_string(text)
                return (commit, (native,)) if active() else None

            self._audit.invoke(stream, text, event, resolve)

        # Only the field audit retains text. The exporter owns replay protection.
        sink = OsTextExporter("ibus", lambda _: None, backend="windows-tsf", separator="", on_type=insert)

        def deliver(items):
            if not active() or self._delivering:
                return
            self._delivering = True
            try:
                for sid, event in self._audit.submissions(items, active, revoke):
                    if sid == stream and event.get("session") == session:
                        sink.deliver([(sid, event)])
            finally:
                self._delivering = False

        deliver.audit_snapshot = lambda: self._audit.snapshot() if active() else ()
        return deliver

    def close(self, *_):
        self._disable()
        for handler in self._handlers:
            self._engine.disconnect(handler)
        self._handlers.clear()
