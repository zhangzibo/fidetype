"""Generated lifecycle callbacks with the real bridge and Collector exporter."""

import builtins
from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import controller_class
from widget_host import WidgetHost, WidgetState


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


def test_selector_failure_immediately_erases_audit(controller):
    class Proxy(Client):
        unavailable = False

        @property
        def insertText_replacementRange_(self):
            if self.unavailable:
                raise RuntimeError("selector unavailable")
            return super().insertText_replacementRange_

    client = controller.target = Proxy()
    controller.activateServer_(None)
    send = bind(controller, controller.field_focused(client))
    send([item(0)])
    assert len(send.audit_snapshot()) == 1
    client.unavailable = True
    with pytest.raises(RuntimeError, match="selector unavailable"):
        send([item(1)])
    assert send.audit_snapshot() == controller._bridge._audit.snapshot() == ()
    client.unavailable = False
    send([item(2)])
    assert len(client.writes) == 1


@pytest.fixture
def editor(controller):
    controller.activateServer_(None)
    view = SimpleNamespace(state=WidgetState(
        client=controller.target, widget=object(), visit=object(), ordinary_text=True,
        editable=True, secure=False, sensitive=False, consent=False,
    ))

    def read():
        if isinstance(view.state, Exception):
            raise view.state
        return view.state

    view.host = WidgetHost(controller, read)
    view.token = view.host.focused(view.state.visit)
    return view


def authorize(view):
    view.state = replace(view.state, consent=True)
    return view.host.opt_in(view.token, stream="guard", session="generated")


def test_host_requires_explicit_consent_for_each_visit(editor):
    host = editor.host
    with pytest.raises(ValueError):
        host.opt_in(editor.token, stream="guard", session="generated")
    editor.state = replace(editor.state, consent=True)
    with pytest.raises(ValueError):
        host.opt_in(editor.token, stream="guard", session="generated")
    assert not editor.state.client.writes


@pytest.mark.parametrize("change", [
    dict(widget=object()), dict(client=Client()), dict(visit=object()), dict(widget=None),
    dict(ordinary_text=False), dict(editable=False), dict(secure=True), dict(sensitive=True),
    dict(secure=None), dict(sensitive=0), dict(ordinary_text=1), dict(editable=None),
    dict(consent=False), dict(consent=None), dict(consent=1), None, RuntimeError(),
])
def test_host_revokes_on_loss_even_before_a_noncommit(editor, change):
    send = authorize(editor)
    original = editor.state
    editor.state = replace(original, **change) if isinstance(change, dict) else change
    send([item(0, action="OFFER")])
    editor.state = original
    send([item(1)])
    assert not original.client.writes


@pytest.mark.parametrize("flag", ["secure", "sensitive"])
def test_host_denies_sensitive_focus_and_revokes_previous(editor, flag):
    send = authorize(editor)
    original = editor.state
    editor.state = replace(original, visit=object(), **{flag: True})
    assert editor.host.focused(editor.state.visit) is None
    editor.state = original
    send([item(0)])
    assert not original.client.writes


def test_host_duplicate_binding_revokes_queued_delivery(editor):
    send = authorize(editor)
    with pytest.raises(ValueError):
        editor.host.opt_in(editor.token, stream="alternate", session="fresh")
    send([item(0)])
    assert not editor.state.client.writes


def test_host_late_events_and_same_widget_refocus(editor):
    host = editor.host
    old = authorize(editor)
    prior = editor.state
    editor.state = replace(prior, visit=object(), consent=False)
    token = host.focused(editor.state.visit)
    editor.state = replace(editor.state, consent=True)
    send = host.opt_in(token, stream="guard", session="fresh")
    assert host.focused(prior.visit) is None
    host.revoke(editor.token)
    with pytest.raises(ValueError):
        host.opt_in(editor.token, stream="guard", session="late")
    old([item(0)])
    send([item(0), item(1, session="fresh", complete=False, n_words_committed=1)])
    host.revoke(token)
    send([item(2, session="fresh")])
    assert prior.client.writes == [("one", (999, 999))]


def test_host_immediate_consent_notification(editor):
    send = authorize(editor)
    assert send.audit_snapshot() == ()
    original = editor.state
    editor.state = replace(original, consent=False)
    assert not editor.host.changed(editor.token)
    editor.state = original
    send([item(0)])
    assert not original.client.writes


def test_host_consent_lost_mid_batch(editor):
    send = authorize(editor)
    original = editor.state

    def batch():
        yield item(0)
        assert send.audit_snapshot()[0].decision == item(0)[1]
        editor.state = replace(original, consent=False)
        yield item(1, is_final=False)
        editor.state = original
        yield item(2)

    send(batch())
    editor.state = original
    send([item(3)])
    assert original.client.writes == [("one two", (999, 999))]
    assert not send.audit_snapshot()


@pytest.mark.parametrize("empty", [[], (), iter(())])
def test_empty_submission_revokes_audit_and_delivery(editor, empty):
    send = authorize(editor)
    send([item(0)])
    assert len(send.audit_snapshot()) == 1
    original = editor.state
    editor.state = replace(original, consent=False)
    send(empty)
    assert not send.audit_snapshot()
    editor.state = original
    send([item(1)])
    assert len(original.client.writes) == 1


def test_mapped_hold_cannot_hide_lost_consent(editor):
    send = authorize(editor)
    original = editor.state

    def change(seq):
        editor.state = replace(original, consent=seq != 1)
        return item(seq, is_final=seq != 1)

    send(map(change, range(3)))
    editor.state = original
    send([item(3)])
    assert original.client.writes == [("one two", (999, 999))]
    assert not send.audit_snapshot()


def test_eligibility_hook_cannot_dispatch_nested_output(editor):
    send = authorize(editor)
    callbacks = [lambda: send([item(0, shown=["nested"])])]

    def read():
        if callbacks:
            callbacks.pop()()
        return editor.state

    editor.host._read_state = read
    send([item(1)])
    assert editor.state.client.writes == [("one two", (999, 999))]
    entry, = send.audit_snapshot()
    assert entry.decision == item(1)[1]


@pytest.mark.parametrize("hook", ["policy", "insertion"])
def test_widget_detaches_batch_before_host_code(editor, hook):
    send = authorize(editor)
    client = editor.state.client
    events = [item(i, shown=["safe withheld"], n_words_committed=1, complete=False,
                   input={"tags": ["original"]}, action="ABSTAIN" if i == 2 else "COMMIT")
              for i in range(3)]
    batch = list(events)

    def mutate():
        for _, event in events:
            event["shown"][0] = "more words"
            event.update(n_words_committed=2, complete=True, action="COMMIT")
            event["input"]["tags"].clear()
        batch[:] = [item(10, shown=["injected"])] * 3

    def read():
        if hook == "policy":
            mutate()
        return editor.state

    def insert(text, selection):
        if hook == "insertion":
            mutate()
        client.writes.append(text)

    editor.host._read_state = read
    client.insertText_replacementRange_ = insert
    send(batch)
    assert client.writes == ["safe", "safe"]
    assert [(a.typed, a.decision) for a in send.audit_snapshot()] == [
        ("safe", item(i, shown=["safe withheld"], n_words_committed=1, complete=False,
                      input={"tags": ["original"]})[1]) for i in range(2)]


def test_host_move_during_selector_lookup(controller):
    class MovingClient(Client):
        move = False

        @property
        def insertText_replacementRange_(self):
            nonlocal state
            if self.move:
                state = replace(state, widget=object())
            return super().insertText_replacementRange_

    client = controller.target = MovingClient()
    controller.activateServer_(None)
    state = WidgetState(client, object(), object(), True, True, False, False, True)
    host = WidgetHost(controller, lambda: state)
    token = host.focused(state.visit)
    send = host.opt_in(token, stream="guard", session="generated")
    client.move = True
    send([item(0)])
    assert not client.writes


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


@pytest.mark.parametrize("lookup", ["mismatch", "error", "queued delivery", "nested focus"])
def test_same_client_focus_revokes_before_imk_lookup(controller, lookup):
    ctrl = controller
    client = ctrl.target
    ctrl.activateServer_(None)
    old = ctrl.field_focused(client)
    stale = bind(ctrl, old)
    original = ctrl.client
    nested = []

    def resolve():
        ctrl.client = original
        if lookup == "mismatch":
            return Client()
        if lookup == "error":
            raise RuntimeError("client unavailable")
        if lookup == "nested focus":
            nested.append(ctrl.field_focused(client))
        else:
            stale([item(0)])
        return client

    ctrl.client = resolve
    if lookup == "queued delivery":
        current = ctrl.field_focused(client)
    else:
        with pytest.raises(RuntimeError if lookup == "error" else ValueError):
            ctrl.field_focused(client)
    stale([item(1)])
    assert not client.writes
    with pytest.raises(ValueError):
        bind(ctrl, old, session="retry")
    if lookup == "nested focus":
        current = nested[0]
    elif lookup != "queued delivery":
        current = ctrl.field_focused(client)
    bind(ctrl, current, session="fresh")([item(2, session="fresh")])
    assert client.writes == [("one two", (999, 999))]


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
