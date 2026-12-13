"""Generated event streams only."""

from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event

import pytest

from fidetype import FrozenTrustConfig, TrustLayer, open_stream, validate
from fidetype.conformance.profiles.fep0001 import read_events, score_errors
from fidetype.inprocess import InProcessStream, StreamLost


def header():
    return dict(type="header", spec_version="1.0", vocab_type="char", vocab=["", "x"], blank_id=0)


def hypothesis(uid, final=False):
    return dict(type="hypothesis", id=uid, is_final=final, score_semantics="none",
                nbest=[{"text": "x", "score": 0.0}])


def decisions(events):
    layer = TrustLayer(FrozenTrustConfig())
    return [(d.seq, d.utterance, d.final, d.action, d.shown) for ev in events for d in layer.push(ev)]


def test_bounded_file_parity(tmp_path):
    rows = [header(), dict(type="frame", t=0, log_probs=[None, 0]),
            dict(type="frame", t=1, top_ids=[1], top_log_probs=[0], rest_log_prob=None),
            hypothesis("a"), hypothesis("b", True), dict(type="segment_end", t=1), dict(type="end")]
    file = tmp_path / "generated.jsonl"
    file.write_text("".join(json.dumps(e) + "\n" for e in rows), encoding="utf8")
    validate(file, level="core")
    pipe = InProcessStream(capacity=1)

    def produce():
        with pipe.writer():
            for ev in rows[:-1]:
                pipe.send(ev)

    with ThreadPoolExecutor(1) as pool:
        done = pool.submit(produce)
        with pipe.reader():
            received = list(pipe)
        done.result(timeout=2)
    assert received == list(open_stream(file)) == rows
    reference = decisions(open_stream(file))
    assert reference and reference[-1][2]
    assert decisions(received) == reference
    with pytest.raises(ValueError, match="ended"):
        pipe.send(header())


def test_detached_and_explicit_end():
    pipe = InProcessStream()
    first = header()
    pipe.send(first)
    first["vocab"].clear()
    next(pipe)["vocab"].clear()
    with pipe.writer():
        pipe.send(dict(type="frame", t=0, log_probs=[None, 0]))
        pipe.send(dict(type="end"))
    assert [event["type"] for event in pipe] == ["frame", "end"]


@pytest.mark.parametrize("score, valid", [(10**308, True), (10**309, False)])
def test_score_matches_file_profile(tmp_path, score, valid):
    event = hypothesis("a")
    event["nbest"][0]["score"] = score
    event["extension"] = [{"1": "first", "01": "second"}]
    rows = [header(), event, {"type": "end"}]
    file = tmp_path / "score.jsonl"
    file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")
    records, errors = read_events(file)
    assert not errors
    assert (not score_errors(records)) == valid

    pipe = InProcessStream(capacity=1)
    started = Event()

    def consume():
        with pipe.reader():
            first = next(pipe)
            started.set()
            return [first, *pipe]

    with ThreadPoolExecutor(1) as pool:
        reader = pool.submit(consume)
        try:
            pipe.send(rows[0])
            assert started.wait(2)
            if valid:
                with pipe.writer():
                    pipe.send(event)
                assert reader.result(timeout=2) == list(open_stream(file))
            else:
                with pytest.raises(ValueError, match="^invalid in-process stream event$"):
                    pipe.send(event)
                with pytest.raises(StreamLost):
                    reader.result(timeout=2)
        finally:
            pipe.cancel()


@pytest.mark.parametrize("bad", [
    {"type": "extension", 1: "value"},
    {"type": "extension", "nested": [{"fields": {1: "first", "1": "second"}}]},
    {"type": "extension", "nested": ({None: "value"},)},
    '{"type":"end"}',
    dict(type="trust_decision"), dict(type="fidetype.text_correction", replacement="private"),
    dict(type="ws_status", status="closed"), dict(type="frame", t=0, log_probs=[None, 0]),
    dict(type="segment_end", t=-1), dict(type="segment_end", reason=2),
    dict(type="frame", t=1, top_ids=[0, 1], top_log_probs=[None, 0], rest_log_prob=0),
    dict(type="hypothesis", id="b", is_final=False, score_semantics="none", nbest=[{"text": "x"}]),
    dict(type="signal_quality", t=1, unit="index", value=3), dict(type="other", value=float("nan")),
    dict(type="pointer", t=1, dims=1, mode="absolute", values=[2]),
])
def test_invalid_input_cuts_without_end(bad):
    pipe = InProcessStream()
    pipe.send(header())
    pipe.send(dict(type="frame", t=0, log_probs=[None, 0]))
    with pytest.raises(ValueError, match="^invalid in-process stream event$"):
        pipe.send(bad)
    with pytest.raises(StreamLost):
        next(pipe)


def test_limits_and_order():
    for bad in (dict(type="end"), {**header(), "spec_version": "2.0"}):
        with pytest.raises(ValueError):
            InProcessStream().send(bad)
    for uid in ("a", "b"):
        pipe = InProcessStream(max_ids=1)
        pipe.send(header())
        pipe.send(hypothesis("a"))
        with pytest.raises(ValueError):
            pipe.send(hypothesis(uid))
    with pytest.raises(ValueError):
        InProcessStream(max_event_bytes=5).send(header())
    with pytest.raises(ValueError):
        InProcessStream(capacity=0)


def test_new_header_resets_clock_and_ids_before_end():
    pipe = InProcessStream(max_ids=1)
    with pipe.writer():
        for t in (10, 0):
            pipe.send(header())
            pipe.send(dict(type="frame", t=t, log_probs=[None, 0]))
            pipe.send(hypothesis("same"))
    assert [e["type"] for e in pipe] == ["header", "frame", "hypothesis"] * 2 + ["end"]


def test_reader_exit_wakes_full_writer():
    pipe = InProcessStream(capacity=1)
    pipe.send(header())
    entered = Event()

    def blocked():
        entered.set()
        pipe.send(dict(type="end"))

    with ThreadPoolExecutor(1) as pool:
        with pipe.reader():
            future = pool.submit(blocked)
            assert entered.wait(2) and not future.done()
        with pytest.raises(StreamLost):
            future.result(timeout=2)


def test_producer_loss_wakes_reader_without_finalizing():
    pipe = InProcessStream()
    layer = TrustLayer(FrozenTrustConfig())
    started = Event()

    def consume():
        made = []
        with pipe.reader():
            try:
                for ev in pipe:
                    made.extend(layer.push(ev))
                    if ev["type"] == "hypothesis":
                        started.set()
            except StreamLost:
                layer.abort_utterance()
        return made

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(consume)
        with pytest.raises(RuntimeError, match="producer failed"):
            with pipe.writer():
                pipe.send(header())
                pipe.send(hypothesis("a"))
                assert started.wait(2)
                raise RuntimeError("producer failed")
        decisions_seen = future.result(timeout=2)
    assert decisions_seen and all(not d.final for d in decisions_seen)
    assert layer.end_of_utterance() == []
