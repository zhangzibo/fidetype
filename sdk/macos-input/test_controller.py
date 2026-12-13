"""Generated lifecycle callbacks with the real bridge and Collector exporter."""

import builtins
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import controller_class


class Client:
    def __init__(self):
        self.writes = []

    def insertText_replacementRange_(self, text, selection):
        self.writes.append((text, selection))


class FrameworkController:
    def __init__(self):
        self.target = Client()
        self.callbacks = []

    def client(self):
        return self.target

    def activateServer_(self, sender):
        self.callbacks.append("activate")

    def deactivateServer_(self, sender):
        self.callbacks.append("deactivate")

    def inputControllerWillClose(self):
        self.callbacks.append("close")


@pytest.fixture
def controller(monkeypatch):
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(super=builtins.super, python_method=lambda f: f))
    monkeypatch.setitem(sys.modules, "InputMethodKit", SimpleNamespace(IMKInputController=FrameworkController))
    monkeypatch.setitem(sys.modules, "Foundation", SimpleNamespace(NSMakeRange=lambda a, b: (a, b), NSNotFound=999))
    controller_class.cache_clear()
    cls = controller_class()
    assert controller_class() is cls
    yield cls()
    controller_class.cache_clear()


def bind(ctrl, token, check=lambda *_: True, session="generated"):
    return ctrl.bind_field(token, stream="guard", session=session, field_is_eligible=check)


def item(seq, **changes):
    event = dict(type="trust_decision", session="generated", seq=seq, utterance=seq,
                 is_final=True, action="COMMIT", shown=["one two"])
    return "guard", event | changes


def test_callbacks_and_ordered_prefix(controller):
    ctrl = controller
    client = ctrl.target
    with pytest.raises(ValueError):
        ctrl.field_focused(client)
    ctrl.activateServer_(object())
    with pytest.raises(ValueError):
        bind(ctrl, None)
    first = ctrl.field_focused(client)
    send = bind(ctrl, first)
    send([item(0, is_final=False), item(1, action="OFFER"), item(2, session="other"),
          item(2, complete=False, n_words_committed=1), item(2)])
    assert client.writes == [("one", (999, 999))]
    second = ctrl.field_focused(client)
    with pytest.raises(ValueError):
        bind(ctrl, first, session="next")
    with pytest.raises(ValueError):
        bind(ctrl, second)
    send([item(3)])
    fresh = bind(ctrl, second, session="next")
    ctrl.deactivateServer_(object())
    fresh([item(3, session="next")])
    ctrl.inputControllerWillClose()
    ctrl.activateServer_(object())
    with pytest.raises(ValueError):
        ctrl.field_focused(client)
    assert ctrl.callbacks == ["activate", "deactivate", "close"]
    assert client.writes == [("one", (999, 999))]


@pytest.mark.parametrize("loss", ["blur", "replacement", "deactivate", "close", "another controller",
                                  "sensitive", "unknown", "exception", "replacement during check"])
def test_focus_loss_revokes_delivery(controller, loss):
    ctrl = controller
    client = ctrl.target
    ctrl.activateServer_(object())
    focus = ctrl.field_focused(client)
    allowed = True

    def check(target, token):
        assert target is client and token is focus
        if allowed:
            return True
        if loss == "exception":
            raise RuntimeError("field inaccessible")
        if loss == "replacement during check":
            ctrl.target = Client()
            return True
        return None if loss == "unknown" else False

    send = bind(ctrl, focus, check)
    if loss == "blur":
        ctrl.field_blurred(focus)
    elif loss == "replacement":
        ctrl.target = Client()
    elif loss == "deactivate":
        ctrl.deactivateServer_(object())
    elif loss == "close":
        ctrl.inputControllerWillClose()
    elif loss == "another controller":
        type(ctrl)().activateServer_(object())
    else:
        allowed = False
    send([item(0)])
    assert ctrl.target.writes == []
    ctrl.target = client
    allowed = True
    send([item(1)])
    assert client.writes == []


def test_focus_change_inside_consent_check(controller):
    ctrl = controller
    ctrl.activateServer_(object())
    token = ctrl.field_focused(ctrl.target)
    with pytest.raises(ValueError):
        bind(ctrl, token, lambda *_: None)

    def moved(*_):
        ctrl.field_focused(ctrl.target)
        return True

    with pytest.raises(ValueError):
        bind(ctrl, token, moved)
    assert ctrl.target.writes == []


def test_late_old_close_preserves_new_controller(controller):
    old = controller
    old.activateServer_(object())
    stale = bind(old, old.field_focused(old.target))
    new = type(old)()
    new.activateServer_(object())
    fresh = bind(new, new.field_focused(new.target), session="next")
    old.inputControllerWillClose()
    stale([item(0)])
    fresh([item(0, session="next")])
    assert old.target.writes == []
    assert new.target.writes == [("one two", (999, 999))]


@pytest.mark.parametrize("replaced", [True, False])
def test_unavailable_selector_cannot_resume_after_restoration(controller, replaced):
    class Proxy(Client):
        unavailable = False
        failed_lookups = 0

        @property
        def insertText_replacementRange_(self):
            if self.unavailable:
                self.failed_lookups += 1
                raise RuntimeError("unavailable selector")
            return super().insertText_replacementRange_

    ctrl = controller
    old = ctrl.target = Proxy()
    ctrl.activateServer_(None)
    token = ctrl.field_focused(old)
    send = bind(ctrl, token)
    old.unavailable = True
    if replaced:
        ctrl.target = Client()
        send([item(0)])
        assert old.failed_lookups == 0
    else:
        with pytest.raises(RuntimeError, match="unavailable selector"):
            send([item(0)])
        assert old.failed_lookups == 1
    old.unavailable = False
    ctrl.target = old
    send([item(1)])
    assert not old.writes
    bind(ctrl, token, session="fresh")([item(0, session="fresh")])
    assert old.writes == [("one two", (999, 999))]


def test_replacement_during_selector_lookup_revokes_before_insert(controller):
    ctrl = controller

    class Proxy(Client):
        replace = False

        @property
        def insertText_replacementRange_(self):
            if self.replace:
                ctrl.target = Client()
            return super().insertText_replacementRange_

    original = ctrl.target = Proxy()
    ctrl.activateServer_(None)
    send = bind(ctrl, ctrl.field_focused(original))
    original.replace = True
    send([item(0)])
    assert ctrl.target is not original
    original.replace = False
    ctrl.target = original
    send([item(1)])
    assert not original.writes


def test_late_focus_and_blur_preserve_current_consent(controller):
    ctrl = controller
    old = ctrl.target
    ctrl.activateServer_(None)
    old_focus = ctrl.field_focused(old)
    ctrl.target = Client()
    ctrl.activateServer_(None)
    first_widget = ctrl.field_focused(ctrl.target)
    current = ctrl.field_focused(ctrl.target)
    send = bind(ctrl, current)
    send([item(0)])
    with pytest.raises(ValueError):
        ctrl.field_focused(old)
    ctrl.field_blurred(old_focus)
    ctrl.field_blurred(first_widget)
    send([item(1)])
    ctrl.field_blurred(current)
    send([item(2)])
    assert ctrl.target.writes == [("one two", (999, 999))] * 2
    assert not old.writes
