import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from fidetype.collector.exporters import committed_text

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from engine_bridge import attach


class Engine:
    def __init__(self):
        self.handlers = {}
        self.writes = []
        self.has_id = True

    def get_property(self, key):
        assert key == "has-focus-id"
        return self.has_id

    def connect(self, signal, fn):
        self.handlers[signal] = fn
        return signal

    def disconnect(self, signal):
        del self.handlers[signal]

    def emit(self, signal, *args):
        self.handlers[signal](self, *args)

    def commit_text(self, text):
        self.writes.append(text)


@pytest.fixture
def host(monkeypatch):
    def require(namespace, version):
        assert (namespace, version) == ("IBus", "1.0")
    api = SimpleNamespace(Engine=Engine, InputPurpose=SimpleNamespace(FREE_FORM=0),
                          Text=SimpleNamespace(new_from_string=lambda text: ("native", text)))
    monkeypatch.setitem(sys.modules, "gi", SimpleNamespace(require_version=require))
    monkeypatch.setitem(sys.modules, "gi.repository", SimpleNamespace(IBus=api))
    engine = Engine()
    bridge = attach(engine)
    yield engine, bridge
    bridge.close()


def focus(e):
    e.emit("enable")
    e.emit("focus-in-id", "/ctx", "gtk4-im:fixture")
    e.emit("set-content-type", 0, 0)


def bind(b, session="s", check=lambda ctx: ctx == "/ctx"):
    return b.bind(context="/ctx", stream="guard", session=session, field_is_plain=check)


def row(i=0, **kwargs):
    return {"type": "trust_decision", "session": "s", "utterance": i, "seq": i,
            "is_final": True, "action": "COMMIT", "shown": ["a b"], **kwargs}


def test_focus_and_content_required(host):
    e, b = host
    e.has_id = False
    with pytest.raises(ValueError):
        attach(e)
    for signal in [("enable",), ("set-content-type", 0, 0), ("focus-in-id", "/ctx", "fake"),
                   ("set-content-type", 0, 0), ("focus-in-id", "/ctx", "gtk4-im:fixture"),
                   ("set-content-type", 8, 0), ("set-content-type", 9, 0),
                   ("set-content-type", 0, 1 << 11), ("set-content-type", 123, 0)]:
        e.emit(*signal)
        with pytest.raises(ValueError):
            bind(b)


@pytest.mark.parametrize("signal", [("focus-out-id", "/ctx"), ("focus-in-id", "/ctx", "gtk4-im:fixture"),
                                    ("focus-in",), ("disable",), ("reset",), ("set-content-type", 0, 1)])
def test_stale_delivery_after_rearming(host, signal):
    e, b = host
    focus(e)
    stale = bind(b)
    e.emit(*signal)
    focus(e)
    with pytest.raises(ValueError):
        bind(b)
    current = bind(b, "next")
    stale([("guard", row())])
    current([("guard", row()), ("other", row(session="next")), ("guard", row(session="next"))])
    assert e.writes == [("native", "a b")]
    assert not stale.audit_snapshot() and len(current.audit_snapshot()) == 1
    e.emit("destroy")
    assert not current.audit_snapshot() and not b._audit.snapshot()
    current([("guard", row(1, session="next"))])
    assert not e.handlers and len(e.writes) == 1


def test_host_field_and_thread_checks(host):
    e, b = host
    focus(e)
    states = iter([True, None, True])
    deliver = bind(b, check=lambda _: next(states))
    with ThreadPoolExecutor(1) as pool:
        pool.submit(deliver, [("guard", row())]).result()
    deliver([("guard", row(i)) for i in range(3)])
    assert e.writes == [("native", "a b")]


def test_native_failure_is_consumed(host):
    e, b = host
    focus(e)
    deliver = bind(b)
    def ambiguous(text):
        entry, = deliver.audit_snapshot()
        assert entry.typed == text[1] and entry.status == "uncertain"
        e.writes.append(text)
        raise RuntimeError("ambiguous")
    e.commit_text = ambiguous
    with pytest.raises(RuntimeError):
        deliver([("guard", row())])
    deliver([("guard", row())])
    assert len(e.writes) == 1
    entry, = deliver.audit_snapshot()
    assert entry.status == "uncertain" and entry.decision == row()


def test_focus_loss_inside_host_field_check(host):
    e, b = host
    focus(e)

    def check(ctx):
        e.emit("focus-out-id", ctx)
        return True

    bind(b, check=check)([("guard", row())])
    assert e.writes == []
    assert not b._audit.snapshot()


@pytest.mark.parametrize("previous", [0, 8])
def test_new_context_without_content_notification(host, previous):
    e, b = host
    focus(e)
    stale = bind(b)
    e.emit("set-content-type", previous, 0)
    e.emit("focus-in-id", "/next", "gtk4-im:fixture")
    options = dict(context="/next", stream="guard", session="next", field_is_plain=lambda _: True)
    with pytest.raises(ValueError):
        b.bind(**options)
    fields = {"/next": (0, 0)}
    current = b.bind(**options, read_field_content=fields.get)
    stale([("guard", row())])
    current([("guard", row(session="next"))])
    fields["/next"] = (0, 1 << 11)
    current([("guard", row(1, session="next"))])
    fields["/next"] = (0, 0)
    current([("guard", row(2, session="next"))])
    assert e.writes == [("native", "a b")]


@pytest.mark.parametrize("content", [None, (False, False), (9, 0), (0, 1), (999, 0)])
def test_unknown_or_sensitive_fallback(host, content):
    e, b = host
    focus(e)
    e.emit("focus-in-id", "/ctx", "gtk4-im:fixture")
    options = dict(context="/ctx", stream="guard", session="s", field_is_plain=lambda _: True)
    with pytest.raises(ValueError):
        b.bind(**options, read_field_content=lambda _: content)
    e.emit("set-content-type", 8, 0)
    with pytest.raises(ValueError):
        b.bind(**options, read_field_content=lambda _: (0, 0))


def test_fake_client_prefix(host):
    e, b = host
    focus(e)
    old = bind(b)
    e.emit("focus-in-id", "/ctx", "fake-client")
    e.emit("set-content-type", 0, 0)
    with pytest.raises(ValueError):
        bind(b, "next")
    old([("guard", row())])
    assert e.writes == []


def test_reentrant_field_check_drops_nested_delivery(host):
    e, b = host
    focus(e)
    def check(_):
        deliver([("guard", row(1, shown=["nested"]))])
        return True
    deliver = bind(b, check=check)
    deliver([("guard", row()), ("guard", row(2, shown=["later"]))])
    assert e.writes == [("native", "a b"), ("native", "later")]


def test_exporter_commit_extent_and_order(host):
    e, b = host
    focus(e)
    deliver = bind(b)
    vectors = json.loads((HERE.parent / "typescript/test/commit-extent-vectors.json").read_bytes())
    expected = []
    for i, vector in enumerate(vectors["vectors"]):
        event = dict(vector["event"], seq=i, utterance=i, session="s")
        text = committed_text(event)
        if text is not None:
            expected.append(("native", text))
        deliver([("guard", event), ("guard", event)])
    assert e.writes == expected and expected
    assert [entry.typed for entry in deliver.audit_snapshot()] == [text for _, text in expected]
    e.writes.clear()
    deliver([("guard", row(100, action="ABSTAIN")), ("guard", row(101, utterance=100)),
             ("guard", row(102, is_final=False)), ("guard", row(103, n_words_committed=1, complete=False))])
    assert e.writes == [("native", "a")]


def test_private_audit_snapshot_precedes_host_checks(host):
    e, b = host
    focus(e)
    event = row(4, shown=["one two withheld"], n_words_committed=2, complete=False,
                input={"ids": [1, 2]}, extra={"label": "private", "values": [None, True, 0.25]})
    original = json.loads(json.dumps(event))

    def check(_):
        event["input"]["ids"].clear()
        event["shown"][0] = "modified"
        return True

    deliver = bind(b, check=check)
    deliver([("guard", row(0, action="ABSTAIN")), ("guard", row(1, action="OFFER")),
             ("guard", row(2, is_final=False)), ("guard", row(3, shown=["x\0y"])),
             ("guard", event), ("guard", event)])
    entry, = deliver.audit_snapshot()
    assert entry.stream == "guard" and entry.status == "uncertain"
    assert e.writes == [("native", entry.typed)] == [("native", "one two")]
    assert entry.decision == original
    assert "one two" not in repr(entry) and "private" not in repr(entry)
    entry.decision["input"].clear()
    with pytest.raises(AttributeError):
        entry.typed = "modified"
    assert deliver.audit_snapshot()[0].decision == original
    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(deliver.audit_snapshot).result() == ()
    e.emit("reset")
    assert deliver.audit_snapshot() == () and b._audit.snapshot() == ()


@pytest.mark.parametrize("metadata", [object(), {1: "lossy"}, float("nan"), "\ud800"])
def test_unrecordable_decision_cannot_dispatch_or_replay(host, metadata):
    e, b = host
    focus(e)
    send = bind(b)
    with pytest.raises(RuntimeError, match="field audit unavailable"):
        send([("guard", row(private=metadata))])
    send([("guard", row()), ("guard", row(1, utterance=0))])
    assert not e.writes and not send.audit_snapshot()


def test_callback_rebind_cannot_reenter_or_repopulate_audit(host):
    e, b = host
    focus(e)
    send = bind(b)
    fresh = []

    def commit(text):
        e.writes.append(text)
        e.emit("focus-out-id", "/ctx")
        focus(e)
        fresh.append(bind(b, "new"))
        fresh[0]([("guard", row(session="new"))])
        return True

    e.commit_text = commit
    send([("guard", row()), ("guard", row(1))])
    assert e.writes == [("native", "a b")]
    assert send.audit_snapshot() == fresh[0].audit_snapshot() == ()


def test_native_conversion_can_revoke_focus(host, monkeypatch):
    e, b = host
    focus(e)
    deliver = bind(b)
    monkeypatch.setattr(b._ibus.Text, "new_from_string", lambda text: e.emit("disable"))
    deliver([("guard", row())])
    assert not e.writes and not b._audit.snapshot()


@pytest.mark.parametrize("hook", ["eligibility", "commit"])
def test_hooks_cannot_expand_later_prefix_or_change_a_hold(host, hook):
    e, b = host
    focus(e)
    shared = {"evidence": [{"source": "original"}]}
    batch = [("guard", row(i, shown=["safe withheld"], input=shared, n_words_committed=1,
                           action="OFFER" if i == 2 else "COMMIT")) for i in range(3)]
    originals = [json.loads(json.dumps(event)) for _, event in batch]

    def mutate():
        for _, event in batch:
            event["shown"][0] = "expanded text"
            event.update(n_words_committed=2, action="COMMIT")
        shared["evidence"][0].clear()
        batch[:] = [("guard", row(10, shown=["injected"]))] * 3

    def check(_):
        if hook == "eligibility":
            mutate()
        return True

    def commit(text):
        if hook == "commit":
            mutate()
        e.writes.append(text)

    e.commit_text = commit
    send = bind(b, check=check)
    send(batch)
    assert e.writes == [("native", "safe"), ("native", "safe")]
    assert [(a.typed, a.decision) for a in send.audit_snapshot()] == [
        ("safe", originals[0]), ("safe", originals[1])]


def test_live_iterable_checks_consent_before_advancing(host):
    e, bridge = host
    focus(e)
    allowed = True
    send = bind(bridge, check=lambda _: allowed)

    def events():
        nonlocal allowed
        for seq, allowed in enumerate([True, False, True]):
            yield "guard", row(seq)

    send(events())
    allowed = True
    send([("guard", row(3))])
    assert e.writes == [("native", "a b")]
    assert send.audit_snapshot() == bridge._audit.snapshot() == ()
