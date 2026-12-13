"""Generated decision streams delivered to an in-memory application callback."""

from threading import Thread

import pytest

from fidetype.collector.bci_hid import BciHidExporter


def decision(**changes):
    return dict({"type": "trust_decision", "session": "session", "profile": "intent",
                 "seq": 0, "unit": 0, "intent": "intent.next", "role": "action",
                 "is_final": True, "action": "COMMIT", "risk_class": "safe",
                 "score_semantics": "calibrated_prob", "p_top1": 0.95, "threshold": 0.9,
                 "reason": "threshold", "config_id": "config", "vocab_id": "vocab"}, **changes)


def binding(sink):
    return BciHidExporter("switch", lambda _: None, stream="local", session="session",
                          config_id="config", vocab_id="vocab", sink=sink)


def test_press_release_and_original_event_are_one_delivery():
    calls = []
    exporter = binding(lambda reports, event: calls.append((reports, event)))
    first = decision(input={"kind": "frames"})
    second = decision(seq=1, unit=1, intent="intent.previous")
    exporter.deliver([("local", first), ("local", second)])
    release = bytes.fromhex("02 00 00 00 00")
    assert calls == [((bytes.fromhex("02 02 00 00 00"), release), first),
                     ((bytes.fromhex("02 04 00 00 00"), release), second)]
    calls[0][1]["input"].clear()
    assert first["input"] == {"kind": "frames"}
    assert exporter.stats()["exported"] == 2


@pytest.mark.parametrize("changes", [
    {"action": "OFFER"}, {"action": "ABSTAIN"}, {"action": "ASK"}, {"is_final": False},
    {"is_final": 1}, {"type": "intent"}, {"profile": "text"}, {"profile": "control"},
    {"intent": "intent.select"}, {"intent": "intent.confirm"}, {"intent": []},
    {"risk_class": "irreversible"}, {"risk_class": "irreversible", "confirmation_of": 0},
    {"risk_class": "undoable"}, {"risk_class": "other"}, {"confirm_required": True},
    {"confirmed_via": "feedback"}, {"confirmation_of": 0}, {"role": "null"}, {"undo_of": 0},
    {"threshold": None}, {"threshold": 0.99}, {"score_semantics": "unknown"},
    {"p_top1": float("nan")}, {"shown": []}, {"utterance": 0}, {"seq": True},
    {"unit": 2**53}, {"config_id": "other"}, {"vocab_id": "other"}, {"session": "other"},
])
def test_refused_decision(changes):
    exporter = binding(lambda *_: pytest.fail("unexpected delivery"))
    exporter.deliver([("local", decision(**changes))])


@pytest.mark.parametrize("intent", ["intent.next", "intent.previous"])
@pytest.mark.parametrize("semantics", ["none", "power", "strength", "future", None, []])
def test_ineligible_input_consumes_final_unit(intent, semantics):
    seen = []
    exporter = binding(lambda _, event: seen.append(event))
    refused = decision(intent=intent, spec_version="1.1", p_top1=0.9,
                       input={"score_semantics": semantics})
    retry = dict(refused, seq=1, input={"score_semantics": "calibrated_prob"})
    eligible = dict(retry, seq=2, unit=1)
    exporter.deliver([("local", refused), ("local", retry), ("local", eligible)])
    assert seen == [eligible]


@pytest.mark.parametrize("changes", [
    {"set_size": 2**53}, {"set_size": -1}, {"set_size": True},
    {"t_decoded": "1"}, {"t_signal_start": None}, {"t_signal_end": True},
    {"t_emitted": float("inf")}, {"t_decoded": float("nan")},
    {"t_decoded": 1.0, "t_emitted": 0.5}, {"t_signal_start": 1, "t_emitted": 0},
])
def test_invalid_common_fields_consume_final_unit(changes):
    exporter = binding(lambda *_: pytest.fail("unexpected delivery"))
    exporter.deliver([("local", decision(spec_version="1.0", **changes)),
                      ("local", decision(seq=1))])


@pytest.mark.parametrize("size", [0, 2**53 - 1])
def test_legal_common_boundaries(size):
    seen = []
    exporter = binding(lambda _, event: seen.append(event))
    event = decision(spec_version="1.0", set_size=size, seq=size, unit=size,
                     t_signal_start=0, t_signal_end=0, t_decoded=0.0, t_emitted=0)
    exporter.deliver([("local", event)])
    assert seen == [event]


def test_order_and_binding_lifetime():
    seen = []
    exporter = binding(lambda _, event: seen.append(event["seq"]))
    exporter.deliver([("other", decision()), ("local", decision(is_final=False)),
                      ("local", decision(seq=1, action="OFFER", offered=["intent.next"])),
                      ("local", decision(seq=2)), ("local", decision(seq=3, unit=1)),
                      ("local", decision(seq=5, profile="text")),
                      ("local", decision(seq=4, unit=2))])
    assert seen == [3]
    exporter.start()
    exporter.deliver([("local", decision(seq=6, unit=3))])
    assert seen == [3]


def test_licence_refusal_consumes_unit():
    exporter = binding(lambda *_: pytest.fail("unexpected delivery")).refuse_research_only()
    exporter.deliver([("local", decision()), ("local", decision(seq=1, input={"research_only": False}))])
    assert exporter.stats()["licence_unknown_refused"] == 1


def test_provisional_then_final_and_late_unit():
    seen = []
    exporter = binding(lambda _, event: seen.append(event["seq"]))
    exporter.deliver([("local", decision(seq=1, unit=1, is_final=False)),
                      ("local", decision(seq=2, unit=0)),
                      ("local", decision(seq=3, unit=1)),
                      ("local", decision(seq=4, unit=1))])
    assert seen == [3]


def test_unreadable_bound_event_stops_delivery():
    exporter = binding(lambda *_: pytest.fail("unexpected delivery"))
    exporter.deliver([("local", None), ("local", decision())])


def test_stop_in_callback_cancels_batch_and_nested_delivery():
    seen = []

    def sink(_, event):
        seen.append(event["seq"])
        exporter.deliver([("local", decision(seq=3, unit=3))])
        exporter.stop()

    exporter = binding(sink)
    batch = [("local", decision()), ("local", decision(seq=1, unit=1))]
    other = Thread(target=exporter.deliver, args=(batch,))
    other.start()
    other.join()
    assert seen == []
    exporter.deliver(batch)
    assert seen == [0]


def test_sink_failure_revokes_binding():
    def fail(*_):
        raise RuntimeError("synthetic failure")

    exporter = binding(fail)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        exporter.deliver([("local", decision())])
    exporter.deliver([("local", decision(seq=1, unit=1))])
    assert exporter.stats()["exported"] == 0
