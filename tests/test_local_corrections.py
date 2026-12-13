import json
import runpy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from fidetype import local_corrections as sdk
from fidetype.conformance.profiles.fep0001 import td_format_errors


def enable(sink, **changes):
    scope = dict(session="session", destination="dialog", purpose="local review",
                 retention_seconds=60, consent=True)
    return sink.enable(**(scope | changes))


@pytest.fixture
def active():
    sink = sdk.LocalCorrections()
    grant = enable(sink)
    yield sink, grant
    sink.revoke(grant)


def decision(**changes):
    return dict(type="trust_decision", action="COMMIT", is_final=True, shown=["A B"],
                p_top1=None, score_semantics="none") | changes


def test_private_delivery_and_explicit_submission(active, monkeypatch, capsys):
    sink, g = active
    tokens = iter(["0"*32, "0"*32, "1"*32])
    monkeypatch.setattr(sdk.secrets, "token_hex", lambda n: next(tokens))
    ev = decision()
    ordinary = json.dumps(ev)
    a = sink.delivered(g, "first", ev, "A B")
    assert sink.delivered(g, "first", ev, "A B") == a
    b = sink.delivered(g, "second", ev, "A B")
    assert a != b
    with pytest.raises(sdk.CorrectionError, match="occurrence_conflict"):
        sink.delivered(g, "first", decision(shown=["C"]), "C")
    with pytest.raises(sdk.CorrectionError):
        sink.submit(g, a, "x", confirmed=True)
    assert sink.present(g, a) == "A B"
    with pytest.raises(sdk.CorrectionError):
        sink.submit(g, a, "x", confirmed=False)
    assert sink.read(g, a) is None
    replacement = "  Ω\t🌲\n"
    assert sink.submit(g, a, replacement, confirmed=True)
    line = sink.read(g, a)
    assert line.endswith(b"\n") and line.count(b"\n") == 1
    assert sdk.decode_correction(line) == (a, replacement)
    retry = json.dumps(dict(reversed(list(json.loads(line).items())))).encode()
    assert not sink.receive(g, retry)
    with pytest.raises(sdk.CorrectionError, match="replacement_conflict"):
        sink.submit(g, a, "different", confirmed=True)
    assert sink.read(g, a) == line and sink.read(g, b) is None
    assert ordinary == json.dumps(ev)
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("changes", [
    {"action": "OFFER"}, {"action": "ABSTAIN"}, {"is_final": False}, {"is_final": None},
    {"type": "control_decision"}, {"profile": "intent"}, {"complete": False}, {"complete": None},
    {"commit_unit": "prefix"}, {"n_words_committed": 1}, {"complete": True, "n_words_top1": 3},
    {"n_words_committed": False}, {"shown": ["A"]}, {"session": "elsewhere"},
])
def test_only_delivered_full_text(active, changes):
    sink, g = active
    assert sink.delivered(g, "first", decision(**changes), "A B") is None


@pytest.mark.parametrize("changes,valid_format,bindable", [
    ({}, True, True),  # An omitted version uses the 0.1 decision format.
    ({"spec_version": "0.1"}, True, True),
    ({"spec_version": "1.0"}, True, True),
    ({"spec_version": "1.0", "complete": False}, True, False),
    ({"spec_version": "2.0"}, False, False),
    ({"spec_version": "1.0", "shown": ["A B", 3]}, False, False),
    ({"score_semantics": None}, False, False),
])
def test_binding_requires_valid_format_even_on_replay(active, changes, valid_format, bindable):
    sink, g = active
    original = sink.delivered(g, "existing", decision(), "A B")
    assert original is not None
    event = decision(**changes)
    assert (not td_format_errors(event)) is valid_format
    assert (sink.delivered(g, "new", event, "A B") is not None) is bindable
    assert sink.delivered(g, "existing", event, "A B") == (original if bindable else None)


def check_creation_and_replay(active, fields, accepted):
    sink, grant = active
    original = sink.delivered(grant, "existing", decision(), "A B")
    assert original is not None
    event = decision(spec_version="1.0", **fields)
    assert (sink.delivered(grant, "new", event, "A B") is not None) is accepted
    assert sink.delivered(grant, "existing", event, "A B") == (original if accepted else None)
    assert ("new" in sink._by_occurrence) is accepted


@pytest.fixture(scope="module")
def current_schema():
    root = Path(__file__).resolve().parents[1]
    checker = root / "tools/proto/jsonschema_lite.py"
    if not checker.is_file():
        pytest.skip("schema parity check requires the repository's tools/proto")
    schema = json.loads((root / "spec/schemas/nts-v1.schema.json").read_bytes())
    return runpy.run_path(str(checker))["Validator"](schema)


@pytest.mark.parametrize("fields,valid", [
    ({"set_size": 2**53}, False), ({"seq": 2**53}, False), ({"utterance": 2**53}, False),
    ({"set_size": 2**53-1, "seq": 2**53-1, "utterance": 2**53-1}, True),
    ({"ws_seq": 0}, False), ({"ws_seq": 2**53}, False), ({"ws_seq": 1}, True),
    ({"lsl_clamped": -1}, False), ({"lsl_dropped_before": 2**53}, False),
    ({"ws": []}, False), ({"lsl": None}, False), ({"ws_t_sent": "now"}, False),
    ({"ws_t_recv": False}, False), ({"lsl_t": []}, False), ({"t_source": None}, False),
])
def test_current_schema_on_creation_and_replay(active, current_schema, fields, valid):
    assert (not current_schema.errors(decision(spec_version="1.0", **fields))) is valid
    check_creation_and_replay(active, fields, valid)


@pytest.mark.parametrize("fields,valid", [
    ({"t_decoded": "late"}, False), ({"t_signal_start": True}, False),
    ({"t_signal_end": float("nan")}, False), ({"t_emitted": float("inf")}, False),
    ({"t_decoded": 2, "t_emitted": 1}, False), ({"t_signal_start": 2, "t_emitted": 1}, False),
    (dict.fromkeys(("t_signal_start", "t_signal_end", "t_decoded", "t_emitted"), 0), True),
    ({"t_signal_start": -1, "t_emitted": 1}, True),
])
def test_optional_timing_on_creation_and_replay(active, fields, valid):
    check_creation_and_replay(active, fields, valid)


@pytest.mark.parametrize("operation", ["read", "allocate"])
def test_expiry_during_private_operation(active, monkeypatch, operation):
    sink, g = active
    target = sink.delivered(g, "old", decision(), "A B")
    sink.present(g, target)
    sink.submit(g, target, "C", confirmed=True)
    now = sink._deadline - 1
    monkeypatch.setattr(sdk.time, "monotonic", lambda: now)

    def expire_after(fn):
        def wrapped(*args):
            nonlocal now
            value = fn(*args)
            now = sink._deadline
            return value
        return wrapped

    with pytest.raises(sdk.CorrectionError, match="^inactive_grant$"):
        if operation == "read":
            monkeypatch.setattr(sdk, "encode_correction", expire_after(sdk.encode_correction))
            sink.read(g, target)
        else:
            monkeypatch.setattr(sdk.secrets, "token_hex", expire_after(sdk.secrets.token_hex))
            sink.delivered(g, "new", decision(), "A B")
    assert sink._grant is None
    assert not (sink._labels or sink._segments or sink._presented or sink._by_occurrence)


@pytest.mark.parametrize("value", ["", "\ud800", "🌲"*1025, None, 1])
def test_invalid_replacement(value):
    with pytest.raises(sdk.CorrectionError, match="^invalid_replacement$"):
        sdk.encode_correction("a"*32, value)


def test_wire_limits_and_rejection():
    target = "a"*32
    line = sdk.encode_correction(target, "🌲"*1024)
    assert sdk.decode_correction(line[:-1] + b"\r\n") == (target, "🌲"*1024)
    good = sdk.encode_correction(target, "x")
    for bad in (good+good, good+b"\n", good.replace(b'"x"', b'"\\udc00"'),
                good.replace(b'"x"', b'"\xff"'), good.replace(b'"x"', b'false'),
                good.replace(b'"x"', b'"x","replacement":"x"'), good.replace(b'{', b'{"extra":1,'),
                good.replace(b'text_correction', b'other'), good.replace(target.encode(), b'A'*32)):
        with pytest.raises(sdk.CorrectionError) as exc:
            sdk.decode_correction(bad)
        assert target not in str(exc.value) and exc.value.__context__ is None


def test_revocation_and_changed_scope(active):
    sink, g = active
    a = sink.delivered(g, "receipt", decision(), "A B")
    line = sdk.encode_correction(a, "x")
    with pytest.raises(sdk.CorrectionError):
        sink.receive(replace(g), line)
    assert sink.receive(g, line)
    new = enable(sink, destination="review")
    try:
        sink.revoke(g)
        with pytest.raises(sdk.CorrectionError, match="inactive_grant"):
            sink.read(g, a)
        with pytest.raises(sdk.CorrectionError, match="unknown_target"):
            sink.receive(new, line)
    finally:
        sink.revoke(new)
    with pytest.raises(sdk.CorrectionError):
        sink.receive(new, line)


def test_expiry_before_timer_runs(active, monkeypatch):
    sink, g = active
    a = sink.delivered(g, "receipt", decision(), "A B")
    line = sdk.encode_correction(a, "x")
    sink.receive(g, line)
    monkeypatch.setattr(sdk.time, "monotonic", lambda: sink._deadline)
    with pytest.raises(sdk.CorrectionError, match="inactive_grant"):
        sink.receive(g, line)
    assert not (sink._labels or sink._segments or sink._presented or sink._by_occurrence)


def test_concurrent_private_retry_applies_once(active):
    sink, grant = active
    target = sink.delivered(grant, "receipt", decision(), "A B")
    line = sdk.encode_correction(target, "C")
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(lambda _: sink.receive(grant, line), range(12))) == 1


def test_scheduled_expiry_purges_idle_sink(monkeypatch):
    callbacks = []

    class Timer:
        def __init__(self, seconds, callback, args):
            assert seconds == 60
            callbacks.append(lambda: callback(*args))

        def start(self):
            pass

        def cancel(self):
            pass

    monkeypatch.setattr(sdk.threading, "Timer", Timer)
    sink = sdk.LocalCorrections()
    enable(sink)
    grant = enable(sink)
    callbacks[0]()  # A late expiry from the old grant cannot erase the new one.
    target = sink.delivered(grant, "receipt", decision(), "A B")
    sink.present(grant, target)
    sink.submit(grant, target, "C", confirmed=True)
    callbacks[1]()
    assert not (sink._labels or sink._segments or sink._presented or sink._by_occurrence)
    with pytest.raises(sdk.CorrectionError, match="inactive_grant"):
        sink.present(grant, target)


def test_starts_disabled_and_needs_finite_explicit_consent():
    sink = sdk.LocalCorrections()
    with pytest.raises(sdk.CorrectionError):
        sink.delivered(None, "r", decision(), "A B")
    for changes in ({"consent": 1}, {"purpose": ""}, {"retention_seconds": float("inf")},
                    {"retention_seconds": float("nan")}, {"retention_seconds": 0}):
        with pytest.raises(sdk.CorrectionError, match="invalid_grant"):
            enable(sink, **changes)
