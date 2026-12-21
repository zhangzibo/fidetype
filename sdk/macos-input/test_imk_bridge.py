import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from imk_bridge import InputBridge


class Client:
    def __init__(self):
        self.calls = []

    def insertText_replacementRange_(self, text, selection):
        self.calls.append((text, selection))


@pytest.fixture
def host(monkeypatch):
    monkeypatch.setitem(sys.modules, "Foundation", SimpleNamespace(
        NSMakeRange=lambda location, length: (location, length), NSNotFound=987))
    bridge = InputBridge()
    client = Client()
    return bridge, client, bridge.activate(client)


def bind(bridge, focus, session="s", check=lambda client, token: True):
    return bridge.bind(focus, stream="guard", session=session, field_is_eligible=check)


def item(seq, stream="guard", **changes):
    event = dict(type="trust_decision", session="s", seq=seq, utterance=seq,
                 action="COMMIT", is_final=True, shown=["one two"])
    event.update(changes)
    return stream, event


def test_order_extent_and_source(host):
    bridge, client, focus = host
    deliver = bind(bridge, focus)
    deliver([item(20, stream="other"), item(20, session="other"), item(0, action="OFFER"),
             item(1, is_final=False), item(2, utterance=1, n_words_committed=1, complete=False),
             item(2), item(3, utterance=1), item(4, shown=["a  b"]), item(5, profile="motor"),
             item(6, action="ABSTAIN"), item(7, shown=["a\x00b"])])
    assert client.calls == [("one", (987, 987)), ("a  b", (987, 987))]
    rows = deliver.audit_snapshot()
    assert [(entry.decision["seq"], entry.typed) for entry in rows] == [(2, "one"), (4, "a  b")]


@pytest.mark.parametrize("denial", [False, None, 1, RuntimeError()])
def test_field_denial_revokes(host, denial):
    bridge, client, focus = host
    state = True

    def check(target, token):
        assert target is client and token is focus
        if isinstance(state, Exception):
            raise state
        return state

    deliver = bind(bridge, focus, check=check)
    state = denial
    deliver([item(0)])
    with pytest.raises(ValueError):
        bind(bridge, focus, "next", check)
    state = True
    deliver([item(1)])
    assert client.calls == []


def test_same_client_new_field_and_session(host):
    bridge, client, focus = host
    old = bind(bridge, focus)
    current = bridge.activate(client)
    with pytest.raises(ValueError):
        bind(bridge, focus, "next")
    with pytest.raises(ValueError):
        bind(bridge, current)
    fresh = bind(bridge, current, "next")
    old([item(0)])
    with ThreadPoolExecutor(1) as pool:
        pool.submit(fresh, [item(0, session="next")]).result()
    fresh([item(0, session="next")])
    bridge.deactivate()
    fresh([item(1, session="next")])
    assert len(client.calls) == 1


@pytest.mark.parametrize("during_bind", [True, False])
def test_focus_change_inside_check(host, during_bind):
    bridge, client, focus = host
    move = during_bind

    def check(*_):
        if move:
            bridge.activate(Client())
        return True

    if during_bind:
        with pytest.raises(ValueError):
            bind(bridge, focus, check=check)
    else:
        deliver = bind(bridge, focus, check=check)
        move = True
        deliver([item(0)])
    assert client.calls == []


def test_nested_delivery_and_ambiguous_failure(host):
    bridge, client, focus = host
    deliver = bind(bridge, focus)

    def insert(text, selection):
        entry, = deliver.audit_snapshot()
        assert entry.status == "uncertain" and entry.typed == text
        deliver([item(1, shown=["nested"])])
        client.calls.append((text, selection))
        raise RuntimeError("ambiguous completion")

    client.insertText_replacementRange_ = insert
    with pytest.raises(RuntimeError):
        deliver([item(0)])
    client.insertText_replacementRange_ = Client.insertText_replacementRange_.__get__(client)
    deliver([item(0), item(2, shown=["later"])])
    assert client.calls == [("one two", (987, 987)), ("later", (987, 987))]
    assert [(a.typed, a.status) for a in deliver.audit_snapshot()] == [
        ("one two", "uncertain"), ("later", "uncertain")]


class ReentrantClient(Client):
    on_lookup = None

    @property
    def insertText_replacementRange_(self):
        if self.on_lookup:
            self.on_lookup()
        return super().insertText_replacementRange_


@pytest.mark.parametrize("replace_focus", [False, True])
def test_activation_cannot_override_focus_change_during_lookup(host, replace_focus):
    bridge, old_client, old_focus = host
    old = bind(bridge, old_focus)
    proxy = ReentrantClient()
    replacement = Client()
    tokens = []

    def change_focus():
        bridge.deactivate()
        if replace_focus:
            tokens.append(bridge.activate(replacement))

    proxy.on_lookup = change_focus
    with pytest.raises(ValueError, match="focus changed"):
        bridge.activate(proxy)
    old([item(0)])
    with pytest.raises(ValueError):
        bind(bridge, old_focus, "next")
    if replace_focus:
        bind(bridge, tokens[0], "new")([item(0, session="new")])
        assert len(replacement.calls) == 1
    assert proxy.calls == old_client.calls == []


def test_blur_during_insertion_lookup(host):
    bridge, _, _ = host
    proxy = ReentrantClient()
    focus = bridge.activate(proxy)
    checks = []

    def check(client, token):
        checks.append((client, token))
        return True

    deliver = bind(bridge, focus, check=check)
    proxy.on_lookup = bridge.deactivate
    deliver([item(0), item(1)])
    proxy.on_lookup = None
    deliver([item(2)])
    assert checks == [(proxy, focus)]
    assert proxy.calls == []
    assert not bridge._audit.snapshot()
    with pytest.raises(ValueError):
        bind(bridge, focus, "next")


@pytest.mark.parametrize("reply, status", [(True, "accepted"), (False, "failed"),
                                           (None, "uncertain"), (1, "uncertain")])
def test_audit_tracks_explicit_reply_and_original_decision(host, reply, status):
    bridge, client, focus = host
    record = item(2, shown=["one two withheld"], n_words_committed=2, n_words_top1=3,
                  complete=False, input={"evidence": ["private", 0.5]}, extra={"valid": True})
    source, event = record
    original = json.loads(json.dumps(event))

    def insert(text, selection):
        client.calls.append((text, selection))
        assert deliver.audit_snapshot()[0].status == "uncertain"
        event["shown"].clear()
        return reply

    def eligible(*_):
        if client.insertText_replacementRange_ is insert:
            event["input"]["evidence"].clear()
        return True

    deliver = bind(bridge, focus, check=eligible)
    client.insertText_replacementRange_ = insert
    deliver([record, record])
    entry, = deliver.audit_snapshot()
    assert entry.stream == source and entry.status == status
    assert client.calls == [(entry.typed, (987, 987))] and entry.typed == "one two"
    assert entry.decision == original
    entry.decision["input"].clear()
    assert deliver.audit_snapshot()[0].decision == original
    with pytest.raises(AttributeError):
        entry.status = "changed"
    assert "private" not in repr(entry)
    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(deliver.audit_snapshot).result() == ()
    bridge.deactivate()
    assert deliver.audit_snapshot() == bridge._audit.snapshot() == ()


@pytest.mark.parametrize("bound", ["MAX_ENTRIES", "MAX_BYTES"])
def test_audit_limits_withhold_without_eviction(host, monkeypatch, bound):
    bridge, client, focus = host
    deliver = bind(bridge, focus)
    deliver([item(0)])
    saved = deliver.audit_snapshot()
    monkeypatch.setattr(bridge._audit, bound, 1)
    with pytest.raises(RuntimeError, match="field audit unavailable"):
        deliver([item(1)])
    assert deliver.audit_snapshot() == saved
    assert len(client.calls) == 1


def test_callback_teardown_never_restores_records(host):
    bridge, client, focus = host
    deliver = bind(bridge, focus)

    def insert(text, selection):
        client.calls.append(text)
        bridge.deactivate()
        return True

    client.insertText_replacementRange_ = insert
    deliver([item(0), item(1)])
    assert client.calls == ["one two"]
    assert not deliver.audit_snapshot() and not bridge._audit.snapshot()


def test_selector_lookup_cannot_expand_the_next_prefix(host):
    bridge, _, _ = host
    client = ReentrantClient()
    deliver = bind(bridge, bridge.activate(client))
    later = item(1, n_words_committed=1, shown=["safe withheld"])
    client.on_lookup = lambda: later[1].update(n_words_committed=2)
    deliver(iter([item(0), later]))
    assert [text for text, _ in client.calls] == ["one two", "safe"]
    assert deliver.audit_snapshot()[1].decision["n_words_committed"] == 1


def test_live_iterable_revokes_before_next_commit(host):
    bridge, client, focus = host
    allowed = True
    send = bind(bridge, focus, check=lambda *_: allowed)

    def events():
        nonlocal allowed
        for seq, allowed in enumerate([True, False, True]):
            yield item(seq)

    send(events())
    allowed = True
    send([item(3)])
    assert client.calls == [("one two", (987, 987))]
    assert send.audit_snapshot() == bridge._audit.snapshot() == ()


def test_selector_failure_does_not_revoke_replacement(host):
    bridge, replacement, _ = host
    client = ReentrantClient()
    send = bind(bridge, bridge.activate(client))
    send([item(0)])
    current = []

    def replace():
        current.append(bind(bridge, bridge.activate(replacement), "new"))
        raise RuntimeError("lookup failed")

    client.on_lookup = replace
    with pytest.raises(RuntimeError, match="lookup failed"):
        send([item(1)])
    current[0]([item(2, session="new")])
    assert not send.audit_snapshot()
    assert current[0].audit_snapshot()[0].decision == item(2, session="new")[1]
