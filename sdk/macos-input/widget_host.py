"""Opt-in editor callbacks for one application-owned input controller."""

from dataclasses import dataclass
from threading import current_thread, main_thread


@dataclass(frozen=True)
class WidgetState:
    """One synchronous editor observation. Use a new visit object on every focus."""

    client: object
    widget: object
    visit: object
    ordinary_text: bool
    editable: bool
    secure: bool
    sensitive: bool
    consent: bool


def _main_thread():
    if current_thread() is not main_thread():
        raise RuntimeError("widget changes require the main thread")


class WidgetHost:
    def __init__(self, controller, read_state):
        self._controller = controller
        self._read_state = read_state
        self._focus = None
        self._bound = False

    def revoke(self, focus):
        """Handle blur, opt-out, disconnect or loss of eligibility for this visit."""
        _main_thread()
        if focus is not None and self._focus is focus:
            self._focus = self._state = None
            self._bound = False
            self._controller.field_blurred(focus)

    def _read(self):
        try:
            state = self._read_state()
        except Exception:
            return None
        if (type(state) is WidgetState and state.client is not None
                and state.widget is not None and state.visit is not None
                and state.ordinary_text is True and state.editable is True
                and state.secure is False and state.sensitive is False):
            return state
        return None

    def focused(self, visit):
        """Check the notified visit against the editor before issuing a token."""
        _main_thread()
        previous = self._focus
        state = self._read()
        if previous is not self._focus:
            return None
        if state is None:
            self.revoke(previous)
            return None
        if state.visit is not visit:
            if previous is not None:
                self._validate(previous, state)
            return None
        self.revoke(previous)
        token = self._controller.field_focused(state.client)
        self._focus, self._state = token, state
        return token if self.changed(token) else None

    def changed(self, focus):
        """Recheck editor state on policy, focus and consent notifications."""
        _main_thread()
        if focus is None or focus is not self._focus:
            return False
        return self._validate(focus, self._read())

    def _validate(self, focus, state):
        expected = self._state
        if (focus is self._focus and state is not None and state.client is expected.client
                and state.widget is expected.widget and state.visit is expected.visit
                and (not self._bound or state.consent is True)):
            return True
        self.revoke(focus)
        return False

    def opt_in(self, focus, *, stream, session):
        """Bind once after an explicit user action for this focus token."""
        _main_thread()
        if focus is None or focus is not self._focus:
            raise ValueError("fresh widget focus required")
        if self._bound:
            self.revoke(focus)
            raise ValueError("fresh widget focus required")
        self._bound = True

        def eligible(client, token):
            return (token is focus and self._focus is focus and client is self._state.client
                    and self.changed(focus))

        try:
            send = self._controller.bind_field(
                focus, stream=stream, session=session, field_is_eligible=eligible
            )
        except Exception:
            self.revoke(focus)
            raise

        def deliver(items):
            def checked_items():
                for item in items:
                    if not self.changed(focus):
                        return
                    yield item

            if current_thread() is main_thread() and self.changed(focus):
                send(checked_items())

        return deliver
