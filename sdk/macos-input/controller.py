"""Optional PyObjC controller for an application-owned input method."""

from functools import cache
from threading import current_thread, main_thread


class _FocusedClient:
    """Gate native selector lookup. InputBridge checks again before invoking it."""

    def __init__(self, client):
        self.client = client
        # InputBridge.activate checks selector availability before a binding exists.
        self.check = lambda: True

    @property
    def insertText_replacementRange_(self):
        check = self.check
        if check is None:
            return None
        try:
            if check() and self.check is check:
                selector = self.client.insertText_replacementRange_
                if callable(selector):
                    return selector
        except Exception:
            if self.check is check:
                self.check = None
            raise
        if self.check is check:
            self.check = None
        return None


@cache
def controller_class():
    """Load and register the controller once, during main-thread host setup."""
    if current_thread() is not main_thread():
        raise RuntimeError("register the input controller on the main thread")
    from InputMethodKit import IMKInputController
    from objc import python_method, super

    from imk_bridge import InputBridge

    active = None

    class FidetypeInputController(IMKInputController):
        _bridge = None
        _closed = False
        _field = None
        _target = None
        _generation = None

        @python_method
        def _revoke_field(self):
            if current_thread() is not main_thread():
                raise RuntimeError("focus changes require the main thread")
            if self._bridge is not None:
                self._bridge.deactivate()
            self._field = None
            self._proxy = None
            self._generation = object()

        @python_method
        def field_blurred(self, focus):
            """Revoke only the widget that reported blur."""
            if focus is not None and self._field is focus:
                self._revoke_field()

        def activateServer_(self, sender):
            nonlocal active
            self._revoke_field()
            if self._closed:
                return
            if active is not None and active is not self:
                active._revoke_field()
            active = self
            self._target = None
            generation = self._generation
            super().activateServer_(sender)
            target = self.client()
            if active is self and self._generation is generation:
                self._target = target

        def deactivateServer_(self, sender):
            nonlocal active
            self._revoke_field()
            self._target = None
            if active is self:
                active = None
            super().deactivateServer_(sender)

        def inputControllerWillClose(self):
            nonlocal active
            self._revoke_field()
            self._closed = True
            self._target = None
            if active is self:
                active = None
            super().inputControllerWillClose()

        @python_method
        def field_focused(self, client):
            """Called by the host's widget observer. Return a fresh, unbound token."""
            if current_thread() is not main_thread():
                raise RuntimeError("focus changes require the main thread")
            if active is not self or client is None or client is not self._target:
                raise ValueError("active client required")
            # IMK client lookup can fail or dispatch a queued delivery synchronously.
            self._revoke_field()
            generation = self._generation
            if self.client() is not client or self._generation is not generation:
                raise ValueError("active client required")
            if self._bridge is None:
                self._bridge = InputBridge()
            proxy = _FocusedClient(client)
            self._field = self._bridge.activate(proxy)
            self._proxy = proxy
            return self._field

        @python_method
        def bind_field(self, focus, *, stream, session, field_is_eligible):
            if (current_thread() is not main_thread() or active is not self
                    or focus is None or self._field is not focus):
                raise ValueError("current field token required")

            proxy = self._proxy
            client = proxy.client

            def check():
                # Host checks can synchronously replace the client or revoke focus.
                try:
                    return (active is self and focus is self._field and self.client() is client
                            and field_is_eligible(client, focus) is True
                            and self.client() is client and active is self and focus is self._field)
                except Exception:
                    return False

            def eligible(target, token):
                return target is proxy and token is focus and proxy.check is check and check()

            proxy.check = check
            return self._bridge.bind(focus, stream=stream, session=session, field_is_eligible=eligible)

    return FidetypeInputController
