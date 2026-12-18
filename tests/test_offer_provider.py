"""Generated decisions, fake HTTPS transport, and the live typing path."""
import json
import threading
from contextlib import closing

import pytest

import fidetype.trust as ft
from fidetype.trust.offer_gate import OfferGate
from fidetype.trust.offer_provider import HostedRanker, OfferRanking, display_order
from fidetype.trust.offer_provider_controls import check_evidence, measure
from fidetype.typing_ui.feedback import FeedbackWriter, export_calibration, read_records
from fidetype.typing_ui.feedback_join import join, stream_source
from fidetype.typing_ui.session import CheckItems, TypingSession
from test_trust_dropin import nbest_data


class Reverse:
    identity = "generated-reverse-v1"

    def rank(self, choices, request):
        return list(reversed(range(len(choices))))


@pytest.fixture(scope="module")
def calibrated():
    xs, truths = nbest_data(300, 0)
    for i, candidates in enumerate(xs):
        if abs(candidates[0][1] - candidates[1][1]) < 1:
            truths[i] = candidates[1][0]
    batches = {k: [[("one", 0), ("two", 0)]] * 30 for k in ("lag", "sequence_shuffle")}
    guard = ft.calibrate(xs, truths, null_inputs=batches, null_trials=30)
    guard.set_offer_gate(OfferGate("margin", 0.001))
    provider = Reverse()
    report = measure(guard, provider, xs, null_inputs=batches, truths=truths, allow_hosted=True)
    check_evidence(guard, provider, report)
    x = next(x for x in xs if len(guard._decide_quiet(x).choices) == 2)
    return guard, report, x


def test_named_controls(calibrated):
    guard, report, _ = calibrated
    assert set(report["nulls"]) == {"uniform", "lag", "sequence_shuffle"}
    assert all(row == [30, 0, 0] for row in report["nulls"].values())
    assert report["real"]["ranked"] == report["real"]["eligible"] > 0
    assert report["real"]["commits"] == guard.sheet.ltt_commits > 0
    assert report["labelled_offers"]["n"] == report["real"]["offers"]
    for updates in ({"nulls": {}}, {"provider": "another"}, {"guard": "another"},
                    {"real": dict(report["real"], ranked=0)},
                    {"nulls": dict(report["nulls"], lag=[30, 0, 30])}):
        ranking = OfferRanking(Reverse(), {**report, **updates})
        ranking.bind(guard)
        assert not ranking.active


def grant(ranking):
    ranking.grant(provider_identity=ranking.provider.identity, check_free=True, allow_disclosure=True)
    return ranking


@pytest.mark.parametrize("order", [[False, True], [1, 1], [1], [1, 2], {"action": "COMMIT"}, ["red", "blue"]])
def test_reject_invalid_permutation(order):
    assert display_order(dict(type="trust_decision", action="OFFER", is_final=True, shown=["red", "blue"]), order) is None


def test_exclusions_and_redacted_replay(calibrated):
    guard, report, x = calibrated
    base = guard.decide(x).event
    ranking = grant(OfferRanking(Reverse(), report))
    ranking.bind(guard)
    for kwargs in ({"action": "COMMIT"}, {"action": "COMMIT", "complete": False}, {"action": "ASK"},
                   {"action": "ABSTAIN"}, {"action": "OFFER_WORDS"}, {"is_final": False}, {"online": {"explore": True}},
                   {"profile": "intent"}, {"shown": ["red", "  blue"]}, {"shown": ["red", "red"]},
                   {"shown": ["red", "z" * 4097]}):
        assert ranking.begin({**base, **kwargs}, guard, seq=0) is None
    assert ranking.begin(guard.decide([("one", 0), ("two", 0)]).event, guard, seq=1) is None
    ui = TypingSession()
    private = {**base, "offer_display_order": [1, 0]}
    del private["shown"]
    assert ui.add_decision(private).text_hidden
    entry = ui.add_decision({**base, "shown": ["", "red", "blue"], "offer_display_order": [2, 1, 0]})
    assert entry.display_order is None
    assert ui.act("accept", entry.id, choice=1).text == "blue"


def test_guard_authorizes_after_provider_without_deciding_twice(calibrated, monkeypatch):
    guard, report, x = calibrated
    steps = []

    class Ranker(Reverse):
        def rank(self, choices, request):
            steps.append("rank")
            return [1, 0]

    ranking = grant(OfferRanking(Ranker(), report))
    ranking.bind(guard)
    result = guard.decide(x)
    original = json.dumps(result.event, sort_keys=True)
    monkeypatch.setattr(guard, "_final_gated", lambda *args: pytest.fail("decision repeated"))

    def veto(evidence, event, proposal):
        assert event is result.event and proposal == [1, 0]
        assert json.loads(evidence.decision) == event
        steps.append("guard")
        return event

    monkeypatch.setattr(guard, "authorize_offer_display", veto)
    req = ranking.begin(result.event, guard, seq=result.seq)
    assert req.done.wait(1)
    assert ranking.finish(req, result.event, force=True) is result.event
    assert steps == ["rank", "guard"]
    assert json.dumps(result.event, sort_keys=True) == original


def test_changed_nested_evidence_blocks_send_and_final_display(calibrated):
    guard, report, x = calibrated
    entered, resume = threading.Event(), threading.Event()
    sent = []

    class Delayed(Reverse):
        def rank(self, choices, request):
            entered.set()
            assert resume.wait(1)
            request.send(lambda: sent.append(choices))
            return [1, 0]

    ranking = grant(OfferRanking(Delayed(), report, clock=lambda: 0))
    ranking.bind(guard)
    result = guard.decide(x)
    event = result.event
    event["input"] = {"hypothesis_id": "generated"}
    original = json.loads(json.dumps(event))
    req = ranking.begin(event, guard, seq=result.seq)
    assert entered.wait(1)
    event["input"]["hypothesis_id"] = "replaced"
    resume.set()
    assert req.done.wait(1)
    # A replaced private identifier may be masked. Do not disclose either value.
    del original["input"]["hypothesis_id"]
    assert ranking.finish(req, event, force=True) == original and not sent

    result = guard.decide(x)
    event = result.event
    original = json.loads(json.dumps(event))
    req = ranking.begin(event, guard, seq=result.seq)
    assert req.done.wait(1) and len(sent) == 1
    event["guard_risk"] = -1
    event["action"] = "COMMIT"
    assert ranking.finish(req, event, force=True) == original


def test_revoked_redacted_offer_never_restores_text(calibrated):
    guard, report, x = calibrated
    ranking = grant(OfferRanking(Reverse(), report))
    ranking.bind(guard)
    result = guard.decide(x)
    req = ranking.begin(result.event, guard, seq=result.seq)
    assert req.done.wait(1)
    ranking.revoke()
    result.event.pop("shown")
    result.event.pop("reason")
    redacted = dict(result.event)
    result.event["action"] = "ASK"
    released = ranking.finish(req, result.event, force=True)
    assert released == redacted


def test_offer_must_be_issued_under_measured_configuration(calibrated):
    guard, report, x = calibrated
    calls = []

    class Counted(Reverse):
        def rank(self, choices, request):
            calls.append(choices)
            return super().rank(choices, request)

    ranking = grant(OfferRanking(Counted(), report))
    ranking.bind(guard)
    gates = guard.offer_gates
    try:
        guard.set_offer_gate(None)
        foreign = guard.decide(x)
        assert foreign.action == "offer" and guard.guard_id != report["guard"]
    finally:
        guard.set_offer_gate(gates)
    assert ranking.begin(dict(foreign.event), guard, seq=foreign.seq) is None
    assert not calls
    current = guard.decide(x)
    req = ranking.begin(current.event, guard, seq=current.seq)
    assert req.done.wait(1) and calls == [current.choices]
    assert ranking.finish(req, current.event, force=True)["offer_display_order"] == [1, 0]


@pytest.mark.parametrize("revoked", [False, True])
@pytest.mark.parametrize("partial", [False, True])
def test_metadata_removal_with_visible_choices(calibrated, revoked, partial):
    guard, report, x = calibrated
    ranking = grant(OfferRanking(Reverse(), report))
    ranking.bind(guard)
    result = guard.decide(x)
    event = result.event
    event["input"] = {"kind": "hypothesis", "source": {"id": "generated", "part": 1}}
    event["private_label"] = "generated-label"
    req = ranking.begin(event, guard, seq=result.seq)
    assert req.done.wait(1)
    if revoked:
        ranking.revoke()
    if partial:
        del event["input"]["source"]["id"]
    else:
        del event["input"]
    expected = json.loads(json.dumps(event))
    event["private_label"] = "[redacted]"
    del expected["private_label"]
    event["action"] = "ASK"
    assert ranking.finish(req, event, force=True) == expected


def test_fake_https_and_revocation(calibrated, monkeypatch):
    guard, report, x = calibrated
    provider = HostedRanker("https://rank.invalid/sort", "model-rev")
    calls = []
    connected, release = threading.Event(), threading.Event()

    class HTTPS:
        def __init__(self, host, port, timeout):
            assert host == "rank.invalid" and port is None and 0 < timeout <= 0.25

        def connect(self):
            connected.set()
            assert release.wait(2)

        def request(self, method, path, body, headers):
            assert (method, path, headers) == ("POST", "/sort", {"Content-Type": "application/json"})
            calls.append(json.loads(body))

        def getresponse(self):
            from types import SimpleNamespace
            return SimpleNamespace(status=200, read=lambda n: b'{"choices":[{"message":{"content":"[1,0]"}}]}')

        def close(self):
            pass

    monkeypatch.setattr("http.client.HTTPSConnection", HTTPS)
    # Use the same generated controls for this mock adapter; separate model identity.
    ranking = OfferRanking(provider, dict(report, provider=provider.identity))
    ranking.bind(guard)
    session = TypingSession(offer_ranking=ranking)
    event = guard.decide(x).event
    assert ranking.begin(event, guard, seq=0) is None
    ranking.grant(provider_identity=provider.identity, check_free=True)
    assert ranking.begin(event, guard, seq=0) is None
    ranking.grant(provider_identity="another", check_free=True, allow_disclosure=True)
    assert ranking.begin(event, guard, seq=0) is None
    ranking.grant(provider_identity=provider.identity, check_free=False, allow_disclosure=True)
    assert ranking.begin(event, guard, seq=0) is None
    grant(ranking)
    with pytest.raises((AttributeError, TypeError)):
        provider.host = "two.invalid"
    with pytest.raises(AttributeError):
        provider.model = "different"
    with pytest.raises(AttributeError):
        ranking.provider = HostedRanker("https://two.invalid/sort", "different")
    req = ranking.begin(event, guard, seq=0)
    assert connected.wait(1)
    session.start_check("generated check")
    release.set()
    assert req.done.wait(1) and ranking.finish(req, event, force=True) == event and not calls

    ranking = grant(OfferRanking(provider, dict(report, provider=provider.identity)))
    ranking.bind(guard)
    req = ranking.begin(event, guard, seq=0)
    assert req.done.wait(1)
    assert ranking.finish(req, event, force=True)["offer_display_order"] == [1, 0]
    assert ranking.begin(event, guard, seq=0) is None
    assert len(calls) == 1
    assert calls[0] == {"model": "model-rev", "messages": [
        {"role": "system", "content": provider.instruction},
        {"role": "user", "content": json.dumps(list(enumerate(event["shown"])), ensure_ascii=False)}]}
    TypingSession(check_items=CheckItems(rate=0.1), offer_ranking=ranking)
    assert ranking.begin(guard.decide(x).event, guard, seq=1) is None


def test_live_selection_and_feedback(calibrated, tmp_path, monkeypatch):
    from fidetype.live.sources import SyntheticSource
    from fidetype.typing_ui.sources import LiveSource

    guard, report, x = calibrated
    frozen = tmp_path / "guard.json"
    guard.save(frozen)
    frames = tmp_path / "frames.jsonl"
    feedback = tmp_path / "feedback.jsonl"
    ranking = grant(OfferRanking(Reverse(), report))
    poll = SyntheticSource.poll

    def poll_after_response(source, timeout):
        if ranking.pending:
            assert ranking.pending.done.wait(1)
        return poll(source, timeout)

    monkeypatch.setattr(SyntheticSource, "poll", poll_after_response)
    monkeypatch.setattr("fidetype.live.runner.nbest_of_frames",
                        lambda lp, times: [{"text": s, "score": score} for s, score in x])
    with closing(FeedbackWriter(feedback)) as writer:
        ui = TypingSession(feedback=writer, offer_ranking=ranking)
        LiveSource(["--source", "synthetic", "--speed", "0", "--utterances", "1", "--guard", str(frozen),
                    "--out", str(frames)]).run(ui, threading.Event())
        assert len(ui.entries) == 1 and ui.text() == ""
        entry = ui.entries[0]
        assert entry.display_order == [1, 0]
        ui.act("accept", entry.id, choice=entry.display_order[0])
        assert ui.text() == entry.choices[1]
    decisions = [json.loads(s) for s in (tmp_path / "frames.decisions.jsonl").read_text().splitlines()]
    assert len(decisions) == 1 and decisions[0]["shown"] == entry.choices
    assert decisions[0]["offer_display_order"] == [1, 0]
    assert list(read_records(feedback))[-1]["choice"] == 1
    assert join(export_calibration(feedback, min_reliability="medium"), stream_source(frames)).texts == [entry.choices[1]]


def test_deadline_and_boundary_release(calibrated, monkeypatch):
    from types import SimpleNamespace
    from fidetype.live.model import load_model
    from fidetype.live.publish import EventTee
    from fidetype.live.runner import LiveDecoder, make_writer
    from fidetype.live.sources import SyntheticSource

    guard, report, x = calibrated
    started, release = threading.Event(), threading.Event()
    now = [0.0]

    class Delayed(Reverse):
        def rank(self, choices, req):
            started.set()
            release.wait(2)
            return super().rank(choices, req)

    ranking = grant(OfferRanking(Delayed(), report, clock=lambda: now[0]))
    src = SyntheticSource(2, seed=7, speed=0)
    model = load_model("builtin:synthetic-keys")
    # Only a publisher sees both channels in emission order.
    records = []
    stream = EventTee([SimpleNamespace(event=records.append)])
    writer = make_writer(stream, model, src.info, guard, "synthetic")
    seen = []
    dec = LiveDecoder(model, guard, src, writer=writer, offer_ranking=ranking, on_decision=seen.append)
    monkeypatch.setattr("fidetype.live.runner.nbest_of_frames",
                        lambda lp, times: [{"text": s, "score": score} for s, score in x])
    original = src.poll
    polls = []

    def poll(timeout):
        if ranking.pending:
            assert started.wait(1) and timeout <= 0.25
            polls.append(timeout)
            if len(polls) == 1:
                now[0] += 1
        return original(timeout)

    monkeypatch.setattr(src, "poll", poll)
    try:
        dec.run(poll_timeout=0.5)
        assert len(seen) == dec.stats.decisions == 2
        assert polls and all("offer_display_order" not in d.event for d in seen)
        assert sum(rec["type"] == "trust_decision" for rec in records) == len(seen)
        for i, rec in enumerate(records):
            if rec["type"] == "trust_decision":
                assert records[i-1]["type"] == "hypothesis" and records[i+1]["type"] == "segment_end"
    finally:
        release.set()
        writer.close()


def test_cli_refuses_disclosure_without_session_consent(monkeypatch):
    from fidetype.typing_ui.__main__ import main

    monkeypatch.setattr("http.client.HTTPSConnection", lambda *a: pytest.fail("unexpected connection"))
    args = ["--rank-offers", "--offer-controls", "unused", "--offer-endpoint", "https://rank.invalid/sort",
            "--offer-model", "rev"]
    assert main(args + ["--live", "--source", "synthetic"]) == 2
    assert main(args + ["--send-offer-text", "--decisions", "unused"]) == 2


def test_custom_provider_grant_and_response_binding(calibrated):
    from fidetype.trust.offer_provider import RankDeadline

    guard, report, x = calibrated
    calls = []

    class Custom(Reverse):
        def rank(self, choices, capability):
            assert type(choices) is tuple and type(capability) is RankDeadline
            assert set(capability.__slots__) == {"check", "send"}
            capability.send(lambda: calls.append(choices))
            return super().rank(choices, capability)

    provider = Custom()
    with pytest.raises(ValueError, match="explicit authorization"):
        measure(guard, provider, [])
    ranking = OfferRanking(provider, report)
    ranking.bind(guard)
    first, second = guard.decide(x), guard.decide(x)
    ranking.grant(provider_identity=provider.identity, check_free=True)
    assert ranking.begin(first.event, guard, seq=first.seq) is None and not calls
    grant(ranking)
    req = ranking.begin(first.event, guard, seq=first.seq)
    assert req.done.wait(1)
    assert ranking.finish(req, second.event, force=True) is second.event
    assert ranking.finish(req, first.event, force=True)["offer_display_order"] == [1, 0]
    assert ranking.begin(first.event, guard, seq=first.seq + 1) is None
    assert ranking.begin(dict(first.event, seq=first.seq + 1), guard, seq=first.seq + 1) is None
    req = ranking.begin(second.event, guard, seq=second.seq)
    assert req.done.wait(1)
    assert ranking.finish(req, second.event, force=True)["offer_display_order"] == [1, 0]
    assert ranking.begin(first.event, guard, seq=second.seq + 1) is None
    assert len(calls) == 2


def test_local_model(calibrated, tmp_path):
    from fidetype.lm.ngram import CharNgramLM
    from fidetype.trust.offer_provider import LocalRanker

    path = tmp_path / "model.npz"
    CharNgramLM(order=2).train(["green grass", "green grass", "blue sky"]).save(path)
    provider = LocalRanker(path)
    guard, report, x = calibrated
    ranking = OfferRanking(provider, dict(report, provider=provider.identity))
    ranking.grant(provider_identity=provider.identity, check_free=True)
    ranking.bind(guard)
    event = guard.decide(x).event
    req = ranking.begin(event, guard, seq=0)
    assert req.done.wait(1)
    assert sorted(ranking.finish(req, event, force=True)["offer_display_order"]) == [0, 1]


def test_displayed_button_uses_original_id(tmp_path):
    from fidetype.typing_ui.server import TypingServer
    from test_typing_ui_dwell import headless_page, wait_for

    ui = TypingSession()
    ui.add_decision(dict(type="trust_decision", action="OFFER", is_final=True,
                         shown=["red", "blue"], offer_display_order=[1, 0], p_top1=0.67))
    server = TypingServer(ui, port=0, long_poll_s=0.1).start()
    try:
        with headless_page(tmp_path / "browser", server.url) as command:
            def button(expression):
                js = "document.querySelector('[data-focus=choice-0-0]')?." + expression
                return command("Runtime.evaluate", expression=js, returnByValue=True)["result"].get("value")

            wait_for(lambda: button("textContent") == "1. blue")
            assert ui.text() == ""
            button("click()")
            wait_for(lambda: ui.text() == "blue")
            assert ui.entries[0].choice == 1
    finally:
        server.stop()
