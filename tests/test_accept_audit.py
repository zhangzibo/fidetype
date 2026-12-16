"""Tests of check items on the typing page and the accept audit (fidetype.typing_ui.accept_audit). CPU only."""

from __future__ import annotations

import json
import random
import re
import threading
from pathlib import Path

import pytest

from fidetype.typing_ui import accept_audit as A
from fidetype.typing_ui import feedback as F
from fidetype.typing_ui.__main__ import _parser
from fidetype.typing_ui.__main__ import main as ui_main
from fidetype.typing_ui.session import CheckItems, TypingSession


class Clock:
    """A fake session clock; the source clock of the decisions is the same clock."""

    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _commit(text: str, seq: int, t0: float | None = None, t1: float | None = None, **kw) -> dict:
    ev = {"type": "trust_decision", "is_final": True, "action": "COMMIT", "shown": [text], "p_top1": 0.9,
          "score_semantics": "calibrated_prob", "session": "s", "seq": seq, "utterance": seq, "complete": True}
    if t0 is not None:
        ev["input"] = {"kind": "hypothesis", "t_start": t0, "t_end": t1}
    ev.update(kw)
    return ev


def _decide(s: TypingSession, clock: Clock, text: str, seq: int, *, gap: float = 1.0, dur: float = 2.0,
            latency: float = 0.1, start: float | None = None, **kw):
    """One utterance: the segment starts ``gap`` s after now (or at ``start``), lasts ``dur`` s, and the decision
    arrives ``latency`` s after its end."""
    t0 = clock.t + gap if start is None else start
    t1 = t0 + dur
    clock.t = max(clock.t, t1 + latency)
    return s.add_decision(_commit(text, seq, t0, t1, **kw))


def test_check_items_are_off_by_default():
    assert CheckItems().rate == 0.0 and not CheckItems().on
    assert _parser().parse_args([]).check_rate == 0.0
    for s in (TypingSession(), TypingSession(check_items=CheckItems())):
        for i in range(200):
            s.add_decision(_commit("hello there", i))
        assert s.check is None and s.checks_done == 0
        assert all(e.check is None for e in s.entries)
        assert s.state()["check"] == {"on": False, "rate": 0.0, "prompt": None, "id": None, "done": 0, "skipped": 0,
                                      "dropped": 0}
    with pytest.raises(ValueError):
        CheckItems(rate=1.5)
    with pytest.raises(ValueError):
        CheckItems(rate=0.1, min_lead_s=-1)


def test_rate_mode_attaches_the_prompt_to_the_next_decision_after_it():
    c = Clock()
    s = TypingSession(check_items=CheckItems(rate=1.0, sentences=["please open the window"], seed=3), clock=c)
    a = _decide(s, c, "hi", 0)
    assert a.check is None and s.state()["check"]["prompt"] == "please open the window"
    b = _decide(s, c, "please open the window", 1)
    assert b.check["prompt"] == "please open the window" and b.check["link"] == "sure" and s.check is None
    assert b.check["lead_s"] == pytest.approx(1.1)
    assert s.skip_check() is False
    _decide(s, c, "x", 2)
    assert s.skip_check() is True and s.checks_skipped == 1 and s.check is None


@pytest.mark.parametrize("checks", [None, CheckItems(rate=1, seed=7)], ids=["manual", "rate-enabled"])
def test_lsl_replay_with_timely_decision_has_uncertain_check_link(monkeypatch, checks):
    from fidetype.live.sources import SyntheticSource
    from fidetype.typing_ui.sources import LiveSource

    clock = Clock()
    session = TypingSession(check_items=checks, clock=clock)

    def open_inlet(args):
        # A prompt may arrive after source setup, even with random prompts off.
        session.start_check("open the door")
        clock.t += 60
        return SyntheticSource(1, seed=7, speed=0)

    monkeypatch.setattr("fidetype.live.__main__._open_source", open_inlet)
    LiveSource(["--source", "lsl", "--stream-name", "local-amplifier"]).run(session, threading.Event())
    entry, = session.entries
    assert entry.check["lead_s"] >= CheckItems.min_lead_s
    assert entry.check["link"] == "uncertain"


def test_wrong_links_are_refused_or_marked_uncertain():
    """A decision whose segment started before the prompt is free use; a near or untimed one is uncertain."""
    c = Clock()
    s = TypingSession(check_items=CheckItems(rate=0.0001, seed=1), clock=c)
    _decide(s, c, "warm up", 0)  # learns the clock offset (latency 0.1)
    # the user is in the middle of a sentence when the prompt appears
    t_seg = c.t + 0.5
    c.t = t_seg + 1.0
    s.start_check("open the door")
    e = _decide(s, c, "i am hungry", 1, start=t_seg)
    assert e.check is None and s.check is not None  # free use; the check item still waits
    e2 = _decide(s, c, "open the door", 2)
    assert e2.check["link"] == "sure" and s.check is None
    # a segment that starts just after the prompt (inside min_lead_s): uncertain
    s.start_check("open the door")
    e3 = _decide(s, c, "open the door", 3, gap=0.2)
    assert e3.check["link"] == "uncertain"
    # a decision without input times: uncertain
    s.start_check("open the door")
    e4 = s.add_decision(_commit("open the door", 4))
    assert e4.check["link"] == "uncertain" and e4.check["lead_s"] is None


def test_uncertain_links_count_as_missed_wrong_commits(tmp_path):
    """A wrong link that the user 'corrects' to what they meant would look like a caught error (m too low)."""
    p = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(p, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, check_items=CheckItems(rate=0.0001, seed=1), clock=c)
    _decide(s, c, "warm up", 0)
    for i in range(1, 4):
        s.start_check("open the door")
        e = _decide(s, c, "i am hungry x", i, gap=0.1)  # free use, linked uncertain
        s.act("correct", e.id, text="i am hungry")  # the user corrects it to what they meant
    w.close()
    inp = A.audit_inputs(p)
    assert inp["counts"]["uncertain_link"] == 3 and inp["counts"]["answered"] == 0
    assert inp["audit_truth_wrong"] == [1, 1, 1] and inp["audit_feedback_wrong"] == [None, None, None]
    m = A.miss_rate_on_accepts(inp["audit_truth_wrong"], inp["audit_feedback_wrong"])
    assert m["missed"] == 3 and m["estimate"] == 1.0  # not 0.0: the corrections do not count as caught errors
    assert not A.accept_audit(p)["has_audit_data"]
    rows = F.export_calibration(p, check_items="only", include_unknown=True)
    assert [r["check_link"] for r in rows] == ["uncertain"] * 3


def test_audit_link_shares_and_bound_at_the_lead_cutoff(tmp_path, capsys):
    from fidetype.trust.label_sources import audit_corrected_bound

    path = tmp_path / "generated.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    clock = Clock()
    session = TypingSession(feedback=writer, clock=clock)
    # A shared generated clock and zero transport delay make the mapped lead exact.
    # Rounding the prompt to milliseconds used to misclassify both sides of the cutoff.
    for seq, (fraction, lead, expected) in enumerate([
        (0.0006, 0.5001, "sure"), (0.0007, 0.5001, "sure"),
        (0.0004, 0.49999, "uncertain"),
    ]):
        clock.t = 1000 + 10 * seq + fraction
        session.start_check("generated prompt")
        start = clock() + lead
        clock.t = start + 2
        entry = session.add_decision(_commit("other generated words", seq, start, clock()), input_clock=clock)
        assert entry.check["link"] == expected
        session.act("correct", entry.id, text="generated prompt")

    session.start_check("another generated prompt")
    event = _commit("", 3, action="ABSTAIN")
    session.add_decision(event)
    for seq in range(4, 100):
        session.add_decision(_commit("", seq, action="ABSTAIN"))
    writer.close()
    assert A.main([str(path)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["check_links"] == {
        "total": 4, "uncertain": 2, "uncertain_share": 0.5,
        "committed": 3, "uncertain_committed": 1, "uncertain_committed_share": 1 / 3,
    }
    assert report["miss"]["missed"] == 1 and report["miss"]["wrong_in_audit"] == 3
    assert report["bound"]["n"] == 96 and not report["bound"]["vacuous"]
    # Even if the ambiguous correction hid a missed error, its assignment covers that case.
    for truth, answer in [(0, 0), (1, 1), (1, 0)]:
        oracle = audit_corrected_bound([0] * 96, [1, 1, truth], [1, 1, answer], delta=report["delta"])
        assert report["miss"]["upper"] >= oracle["miss"]["upper"]
        assert report["bound"]["upper"] >= oracle["upper"]


def test_audit_preserves_recorded_link_when_reloading_old_feedback(tmp_path):
    path = tmp_path / "old.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    clock = Clock()
    session = TypingSession(feedback=writer, clock=clock)
    session.start_check("generated prompt")
    _decide(session, clock, "other words", 0)
    writer.close()
    row = json.loads(path.read_text(encoding="utf-8"))
    row["check"]["lead_s"] = 0.75
    for recorded in ("uncertain", None):
        row["check"].pop("link", None)
        if recorded:
            row["check"]["link"] = recorded
        assert A.accept_audit([row])["check_links"]["uncertain_committed_share"] == 1
    empty = A.accept_audit([])["check_links"]
    assert empty["uncertain_share"] is None and empty["uncertain_committed_share"] is None


def test_first_delayed_decision_cannot_promote_a_borderline_link(tmp_path):
    path = tmp_path / "generated.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    clock = Clock(1000.0006)
    session = TypingSession(clock=clock, feedback=writer)
    session.start_check("generated prompt")
    start = clock() - 0.001
    entry = _decide(session, clock, "prior intent", 0, start=start, dur=1, latency=0.5012)
    assert entry.check["link"] == "uncertain"
    session.act("correct", entry.id, text="prior intent corrected")
    for seq in range(1, 10):
        session.start_check("generated prompt")
        entry = _decide(session, clock, "other generated words", seq)
        assert entry.check["link"] == "sure"
        session.act("correct", entry.id, text="generated prompt")
    for seq in range(10, 130):
        session.act("accept", _decide(session, clock, "ordinary generated words", seq).id)
    writer.close()
    audit = A.accept_audit(path)
    assert audit["miss"]["missed"] == 1 and audit["miss"]["wrong_in_audit"] == 10
    assert audit["label_agreement"]["compared"] == 9
    assert audit["bound"]["upper"] == pytest.approx(0.04069645, abs=1e-8)


def test_clear_and_pause_drop_the_waiting_check():
    c = Clock()
    s = TypingSession(check_items=CheckItems(rate=0.0001, seed=1), clock=c)
    s.start_check("open the door")
    s.clear()
    assert s.check is None and s.checks_dropped == 1
    s.start_check("open the door")
    s.set_paused(True)
    assert s.check is None and s.checks_dropped == 2
    s.set_paused(False)
    assert [a["why"] for a in s.actions if a["op"] == "drop_check"] == ["clear", "pause"]
    assert s.state()["check"]["dropped"] == 2


def test_check_items_need_a_source_that_can_react(tmp_path, capsys):
    from fidetype.typing_ui import sources as S
    from fidetype.typing_ui.server import TypingServer

    log = tmp_path / "d.jsonl"
    log.write_text(json.dumps(_commit("hi", 0)) + "\n", encoding="utf-8")
    for argv in (["--check-rate", "0.1"], ["--check-rate", "0.1", "--decisions", str(log)],
                 ["--check-rate", "0.1", "--live", "--source", "synthetic"],
                 ["--check-rate", "0.1", "--live", "--source", "file", "--path", str(log)]):
        assert ui_main(["--no-browser", "--duration", "0", *argv]) == 2
        assert "react" in capsys.readouterr().err
    assert not S.DemoSource().reacts_to_prompts and not S.DecisionLogSource(log).reacts_to_prompts
    assert not S.StreamSource(log, None).reacts_to_prompts
    assert S.LiveSource(["--source", "lsl"]).reacts_to_prompts
    assert S.LiveSource(["--source", "brainflow"]).reacts_to_prompts
    assert not S.LiveSource([]).reacts_to_prompts  # synthetic by default
    c = Clock()
    s = TypingSession(check_items=CheckItems(rate=0.5, seed=1), clock=c)
    with pytest.raises(ValueError, match="react"):
        TypingServer(s, S.DemoSource(), port=0)
    srv = TypingServer(s, S.DemoSource(), port=0, check_test_override=True)  # tests only: every link uncertain
    try:
        s.start_check("open the door")
        assert _decide(s, c, "open the door", 0).check["link"] == "uncertain"  # would be sure without the override
    finally:
        srv.httpd.server_close()


def test_check_items_are_recorded_with_their_truth(tmp_path):
    from fidetype.trust import label_sources as L

    assert F.PROMPTED_TRUTH in L.LABEL_SOURCES and F.PROMPTED_TRUTH == L.PROMPTED_TRUTH.name
    path = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(path, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, clock=c)
    s.start_check("please  open the window")
    e = _decide(s, c, "please open the widow", 0)
    s.act("accept", e.id)  # a missed error
    d = _decide(s, c, "i am fine", 1)
    w.close()
    recs = list(F.read_records(path))
    mine = [r for r in recs if r["entry"] == e.id]
    assert len(mine) == 2
    for r in mine:
        assert r["check"]["truth"] == "please open the window" and r["check"]["source"] == "prompted-truth"
        assert r["check"]["truth_wrong"] == 1 and r["check"]["link"] == "sure"
    assert mine[-1]["label"]["source"] == "user-feedback" and mine[-1]["label"]["wrong"] == 0
    assert all("check" not in r for r in recs if r["entry"] == d.id)
    rows = F.export_calibration(path, include_unknown=True)
    chk = rows[0]
    assert chk["text"] == "please open the window" and chk["label_source"] == "prompted-truth"
    assert chk["truth_wrong"] == 1 and chk["check_item"] and chk["reliability"] == "high"
    assert chk["check_link"] == "sure"
    assert rows[1]["check_item"] is None and rows[1]["truth_wrong"] is None and rows[1]["check_link"] is None
    assert [r["check_item"] is not None for r in F.export_calibration(path, check_items="only")] == [True]
    assert all(r["check_item"] is None for r in F.export_calibration(path, check_items="exclude",
                                                                     include_unknown=True))


def _simulate(path: Path, *, n: int, m: float, rate: float, seed: int, p_wrong: float = 0.2) -> None:
    """The page with check items and a user who accepts a wrong commit with probability ``m``."""
    rng = random.Random(seed)
    w = F.FeedbackWriter(path, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, check_items=CheckItems(rate=rate, sentences=["call my sister", "open the door"],
                                                         seed=seed + 1), clock=c)
    for i in range(n):
        chk = s.check
        intended = chk["prompt"] if chk else rng.choice(["i am hungry", "turn on the light"])
        wrong = rng.random() < p_wrong
        e = _decide(s, c, intended + " x" if wrong else intended, i)
        if wrong:
            s.act("accept", e.id) if rng.random() < m else s.act("correct", e.id, text=intended)
        elif rng.random() < 0.8:
            s.act("accept", e.id)
        # else: left alone (no label)
    w.close()


def test_audit_inputs_are_exactly_the_label_sources_inputs(tmp_path):
    from fidetype.trust import label_sources as L

    p = tmp_path / "fb.jsonl"
    _simulate(p, n=300, m=0.3, rate=0.3, seed=5)
    inp = A.audit_inputs(p)
    rep = A.accept_audit(p, delta=0.1)
    assert rep["bound"] == L.audit_corrected_bound(inp["feedback_wrong"], inp["audit_truth_wrong"],
                                                   inp["audit_feedback_wrong"], delta=0.1)
    assert set(inp["audit_truth_wrong"]) <= {0, 1} and None not in inp["audit_feedback_wrong"]
    assert len(inp["feedback_wrong"]) + rep["counts"]["check_items"] == 300
    assert rep["counts"]["uncertain_link"] == 0 and rep["counts"]["answered"] == rep["counts"]["used"]
    assert rep["has_audit_data"] and rep["miss"]["delta"] == 0.05 and "copy" in rep["warning"]


def test_delta_split_is_exact(tmp_path):
    """Deterministic: miss bound at delta/2, feedback bound at delta/2 (a delta-for-delta/2 slip fails here)."""
    from fidetype.utils.binomial import cp_upper

    p = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(p, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, clock=c)
    seq = 0
    for i in range(10):  # 10 wrong check commits: 2 accepted (missed), 8 corrected
        s.start_check("open the door")
        e = _decide(s, c, "open the dor", seq)
        seq += 1
        s.act("accept", e.id) if i < 2 else s.act("correct", e.id, text="open the door")
    for i in range(40):  # free use: 4 deleted, 36 accepted
        e = _decide(s, c, "i am hungry", seq)
        seq += 1
        s.act("delete", e.id) if i < 4 else s.act("accept", e.id)
    w.close()
    d = 0.1
    rep = A.accept_audit(p, delta=d)
    mu, fu = cp_upper(2, 10, d / 2), cp_upper(4, 40, d / 2)
    assert rep["miss"]["missed"] == 2 and rep["miss"]["wrong_in_audit"] == 10
    assert rep["miss"]["upper"] == mu and rep["miss"]["upper"] != cp_upper(2, 10, d)
    assert rep["bound"]["feedback_upper"] == fu and fu != cp_upper(4, 40, d)
    assert rep["bound"]["upper"] == pytest.approx(min(1.0, fu / (1.0 - mu)), abs=1e-15)
    assert rep["informative"] and rep["counts"]["answered_wrong"] == 10


def test_unanswered_wrong_commits(tmp_path):
    """Without silent_as_accept unanswered items are dropped; with it, None on a wrong prefix commit is a miss."""
    p = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(p, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, clock=c)
    s.start_check("open the door")
    _decide(s, c, "open the dor", 0)  # wrong full commit, left alone
    s.start_check("call my sister")
    _decide(s, c, "call me", 1, complete=False, n_words_committed=2, n_words_top1=3)  # wrong prefix, left alone
    s.start_check("open the door")
    e = _decide(s, c, "open the dor", 2)
    s.act("correct", e.id, text="open the door")  # answered, caught
    w.close()
    plain = A.audit_inputs(p)
    assert plain["counts"]["unanswered"] == 2 and plain["counts"]["used"] == 1
    assert plain["audit_truth_wrong"] == [1] and plain["audit_feedback_wrong"] == [1]
    sil = A.audit_inputs(p, silent_as_accept=True)
    assert sil["counts"]["unanswered"] == 0 and sil["counts"]["used"] == 3 and sil["counts"]["answered_wrong"] == 1
    assert sil["audit_truth_wrong"] == [1, 1, 1] and sil["audit_feedback_wrong"] == [0, None, 1]
    m = A.miss_rate_on_accepts(sil["audit_truth_wrong"], sil["audit_feedback_wrong"])
    assert m["missed"] == 2  # the silent full commit (accept) and the prefix (None) both count as misses


def test_text_hidden_check_commits_count_as_misses(tmp_path):
    p = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(p, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, clock=c)
    s.start_check("open the door")
    ev = _commit("x", 0, c.t + 1, c.t + 3)
    del ev["shown"]
    c.t += 3.1
    e = s.add_decision(ev)
    assert e.text_hidden and e.check["link"] == "sure"
    w.close()
    inp = A.audit_inputs(p)
    assert inp["counts"]["text_hidden"] == 1 and inp["audit_truth_wrong"] == [1]
    assert inp["audit_feedback_wrong"] == [None]


def _escape_file(tmp_path: Path) -> Path:
    plain = tmp_path / "plain.jsonl"
    w = F.FeedbackWriter(plain, fsync=False)
    s = TypingSession(feedback=w)
    s.act("accept", s.add_decision(_commit("hello", 0)).id)
    w.close()
    return plain


def test_export_refuses_accepts_without_an_audit(tmp_path, capsys):
    plain = _escape_file(tmp_path)
    with pytest.raises(F.AcceptAuditError, match="never go to a guard calibration"):
        F.export_calibration(plain, min_reliability="low")
    out = tmp_path / "o.jsonl"
    assert F.main(["export", str(plain), "--min-reliability", "low", "--out", str(out)]) == 2
    assert "refused" in capsys.readouterr().err and not out.exists()
    # one answered wrong check item: the audit is not informative (a measurement; it unlocks nothing either way)
    one = tmp_path / "one.jsonl"
    w = F.FeedbackWriter(one, fsync=False)
    c = Clock()
    s = TypingSession(feedback=w, clock=c)
    s.start_check("open the door")
    s.act("correct", _decide(s, c, "open the dor", 0).id, text="open the door")
    for i in range(1, 30):
        s.act("accept", _decide(s, c, "i am hungry", i).id)
    w.close()
    rep = A.accept_audit(one)
    assert rep["has_audit_data"] and not rep["informative"] and "at least 5" in rep["problem"]
    # audit rows (for bounds) keep accepts, but calibrate_args refuses them
    with pytest.raises(F.AcceptAuditError):
        F.calibrate_args(F.export_calibration(plain, audit=True))


def test_page_computes_accept_reliability_from_the_action(tmp_path):
    """A decoder cannot promote an accept by attaching its own feedback label."""
    path = tmp_path / "page.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    try:
        page = TypingSession(feedback=writer)
        event = _commit("open the door", 0, label={"reliability": "high"}, reliability="high")
        page.act("accept", page.add_decision(event).id)
    finally:
        writer.close()

    assert F.export_calibration(path) == []
    row, = F.export_calibration(path, audit=True)
    assert row["action"] == "accepted" and row["reliability"] == "low"
    with pytest.raises(F.AcceptAuditError):
        F.calibrate_args([row])


@pytest.mark.parametrize("level", ["medium", "high"])
@pytest.mark.parametrize("action,channel,answer", [
    ("accepted", "explicit-accept", "accept"),
    ("none", "silent", "silent"),
    ("accepted", None, None),
    (None, "explicit-accept", None),
    (None, "silent", None),
    (None, None, "accept"),
    (None, None, "silent"),
    ("none", None, None),
])
def test_elevated_accept_stays_out_of_export_and_join(tmp_path, action, channel, answer, level):
    from fidetype.typing_ui import feedback_join as J

    record, = F.current_records(F.read_records(_escape_file(tmp_path)))
    record["action"] = action
    record["label"].update(reliability=level, channel=channel, answer=answer)
    assert F.export_calibration([record]) == []
    assert F.export_calibration([record], min_reliability="high") == []
    unknown, = F.export_calibration([record], include_unknown=True)
    assert unknown["text"] is None and unknown["feedback_wrong"] is None
    audit, = F.export_calibration([record], audit=True)
    assert audit["reliability"] == "low" and audit["text"] == "hello"
    assert record["label"]["reliability"] == level

    # An export can also be edited after the cut. Check both consumers before lookup.
    edited = dict(audit, reliability=level)
    store = tmp_path / "empty.jsonl"
    store.write_text("", encoding="utf-8")
    for row in (edited, dict(edited, reliability=None)):
        with pytest.raises(F.AcceptAuditError):
            F.calibrate_args([row])
        with pytest.raises(F.AcceptAuditError):
            J.join([row], J.nbest_store_source(store))

    research = F.export_calibration([record], min_reliability="low", unaudited_accepts=True)
    assert research[0]["reliability"] == "low"
    assert F.calibrate_args(research)[1] == ["hello"]


def test_prompted_truth_survives_elevated_accept(tmp_path):
    path = tmp_path / "prompt.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    try:
        clock = Clock()
        page = TypingSession(feedback=writer, clock=clock)
        page.start_check("open the door")
        page.act("accept", _decide(page, clock, "open the floor", 0).id)
    finally:
        writer.close()
    record, = F.current_records(F.read_records(path))
    record["label"]["reliability"] = "high"
    row, = F.export_calibration([record])
    assert row["label_source"] == F.PROMPTED_TRUTH and row["reliability"] == "high"
    assert row["feedback_wrong"] is None and row["truth_wrong"] == 1
    assert F.calibrate_args([row])[1] == ["open the door"]
    for edited in (dict(row, text="open the floor"), dict(row, check_item=None, prompt=None)):
        with pytest.raises(F.AcceptAuditError):
            F.calibrate_args([edited])


def test_silent_accept_alone_cannot_supply_calibration_text(tmp_path):
    """A silent accept has no explicit accept action. Both gates must still reject it."""
    from fidetype.typing_ui import feedback_join as J

    path = tmp_path / "silent.jsonl"
    writer = F.FeedbackWriter(path, fsync=False)
    try:
        page = TypingSession(feedback=writer)
        page.add_decision(_commit("open the door", 0))
    finally:
        writer.close()

    assert F.export_calibration(path) == []
    rows = F.export_calibration(path, audit=True, silent_as_accept=True)
    row, = rows
    assert row["action"] == "none" and row["channel"] == "silent"
    assert row["text"] == "open the door" and row["reliability"] == "low"
    assert row["export"]["unaudited_accepts"] is False
    with pytest.raises(F.AcceptAuditError):
        F.calibrate_args(rows, lookup=lambda _: pytest.fail("lookup ran before the accept check"))
    store = tmp_path / "store.jsonl"
    store.write_text("", encoding="utf-8")
    with pytest.raises(F.AcceptAuditError):
        J.join(rows, J.nbest_store_source(store))


def test_passed_audit_does_not_add_accepts_to_calibration(tmp_path, capsys):
    """D-19: a passed (informative) accept audit never lets accepts into a guard calibration."""
    from fidetype.typing_ui import feedback_join as J

    good = tmp_path / "good.jsonl"
    _simulate(good, n=600, m=0.1, rate=0.3, seed=9)
    rep = A.accept_audit(good)
    assert rep["informative"] and rep["problem"] is None and 0 < rep["bound"]["upper"] < 1
    assert not hasattr(A, "audit_summary") and not hasattr(A, "check_summary")
    # the export: no way to pass the audit, and low (accepts kept) is refused
    with pytest.raises(F.AcceptAuditError, match="never go to a guard calibration"):
        F.export_calibration(good, min_reliability="low")
    with pytest.raises(F.AcceptAuditError):
        F.export_calibration(good, min_reliability="low", silent_as_accept=True)
    with pytest.raises(TypeError):
        F.export_calibration(good, min_reliability="low", accept_audit=rep)  # the argument is gone
    out = tmp_path / "o.jsonl"
    assert F.main(["export", str(good), "--min-reliability", "low", "--out", str(out)]) == 2
    with pytest.raises(SystemExit):
        F.main(["export", str(good), "--min-reliability", "low", "--accept-audit", "--out", str(out)])
    assert not out.exists()
    capsys.readouterr()
    # the default export has no accept rows; the calibration set is the same with or without the passed audit
    rows = F.export_calibration(good)
    assert rows and not any(r["reliability"] == "low" for r in rows)
    assert all("accept_audit" not in r["export"] for r in rows)
    inputs, texts = F.calibrate_args(rows)
    assert len(texts) == sum(r["text"] is not None for r in rows)
    # rows that keep accepts (audit export) with an old-style audit summary on each row are refused
    aud = {"schema": A.AUDIT_SCHEMA, "delta": rep["delta"], "upper": rep["bound"]["upper"], "min_wrong": 5}
    forged = [{**r, "export": {**r["export"], "accept_audit": aud}} for r in F.export_calibration(good, audit=True)]
    assert any(r["reliability"] == "low" and r["text"] for r in forged)
    assert F.accept_rows_problem(forged) is not None
    with pytest.raises(F.AcceptAuditError, match="never go to a guard calibration"):
        F.calibrate_args(forged)
    store = tmp_path / "store.jsonl"
    store.write_text("", encoding="utf-8")
    with pytest.raises(F.AcceptAuditError):
        J.join(forged, J.nbest_store_source(store))


def test_app_and_cli_cannot_set_unaudited_accepts(tmp_path, capsys):
    """D-19: unaudited_accepts is a Python-only test and research switch. No CLI, page or app path sets it."""
    import inspect

    import fidetype

    # (1) no source file of the package outside the definition (feedback.py) sets or passes the switch
    root = Path(fidetype.__file__).parent
    sets = re.compile(r"unaudited_accepts\s*=(?!=)|unaudited_accepts['\"]\s*[:\]]|setattr\(.*unaudited")
    users = sorted(str(f.relative_to(root)) for f in root.rglob("*.py")
                   if f.name != "feedback.py" and sets.search(f.read_text(encoding="utf-8")))
    assert users == [], users
    # (2) the command lines have no option for it
    src = inspect.getsource(F.main) + inspect.getsource(F._run_command)
    assert not sets.search(src) and "mark_unaudited=False" in src and "mark_unaudited=True" not in src
    opts = [o for a in _parser()._actions for o in a.option_strings]  # fidetype ui
    assert not any("unaudited" in o or "accept-audit" in o for o in opts)
    for bad in (["--unaudited-accepts"], ["--accept-audit"]):
        with pytest.raises(SystemExit):
            F.main(["export", str(tmp_path / "x.jsonl"), *bad])
    capsys.readouterr()
    # (3) every export the CLI can make leaves the switch off on every row
    good = tmp_path / "good.jsonl"
    _simulate(good, n=200, m=0.1, rate=0.3, seed=3)
    out = tmp_path / "o.jsonl"
    for args in ([], ["--include-unknown"], ["--audit"], ["--audit", "--silent-as-accept"],
                 ["--check-items", "only"], ["--min-reliability", "high"]):
        assert F.main(["export", str(good), "--out", str(out), *args]) == 0, args
        rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
        assert rows and all(r["export"]["unaudited_accepts"] is False for r in rows), args
    for lvl in ("medium", "low"):
        assert F.main(["summary", str(good), "--min-reliability", lvl]) == 0
    capsys.readouterr()
    # (4) no CLI entry honours the switch: only feedback.py and feedback_join.py call the gate that honours it,
    # no other module calls feedback_join.join, feedback.main never calibrates or joins, and feedback_join.main
    # refuses marked rows before join()
    from fidetype.typing_ui import feedback_join as J

    gate = re.compile(r"\b(accept_rows_problem|calibrate_args)\(")
    callers = sorted(f.relative_to(root).as_posix() for f in root.rglob("*.py")
                     if gate.search(f.read_text(encoding="utf-8")))
    assert callers == ["typing_ui/feedback.py", "typing_ui/feedback_join.py"], callers
    joiners = sorted(f.relative_to(root).as_posix() for f in root.rglob("*.py")
                     if f.name != "feedback_join.py"
                     and re.search(r"\bJ\.join\(|feedback_join\.join\(|feedback_join import[^\n]*\bjoin\b",
                                   f.read_text(encoding="utf-8")))
    assert joiners == [], joiners
    assert not gate.search(src) and "feedback_join" not in src and not re.search(r"(?<![.\w])join\(", src)
    jsrc = inspect.getsource(J.main)
    assert "unaudited_accepts=" not in jsrc
    assert 0 <= jsrc.index("_cli_refused_rows(rows)") < jsrc.index("join(rows")
    with pytest.raises(SystemExit):
        J.main(["--help"])
    assert "unaudited" not in capsys.readouterr().out
    marked = tmp_path / "marked.jsonl"
    marked.write_text("".join(json.dumps(r) + "\n" for r in F.export_calibration(
        _escape_file(tmp_path), min_reliability="low", unaudited_accepts=True)), encoding="utf-8")
    store = tmp_path / "store.jsonl"
    store.write_text("", encoding="utf-8")
    assert J.main([str(marked), "--nbest-store", str(store)]) == 2
    assert "unaudited_accepts" in capsys.readouterr().err


@pytest.mark.parametrize("flag", [1, "true", "false", [True], {"enabled": True}, False, None])
def test_research_opt_in_requires_boolean_true(tmp_path, flag):
    plain = _escape_file(tmp_path)
    with pytest.raises(F.AcceptAuditError):
        F.export_calibration(plain, min_reliability="low", unaudited_accepts=flag)
    assert F.export_calibration(plain, unaudited_accepts=flag) == []
    row, = F.export_calibration(plain, audit=True, unaudited_accepts=flag)
    assert row["export"]["unaudited_accepts"] is False
    # Hand-edited export flags must obey the same rule as the Python argument.
    row["export"]["unaudited_accepts"] = flag
    with pytest.raises(F.AcceptAuditError):
        F.calibrate_args([row])


def test_escape_is_recorded_in_the_rows(tmp_path):
    plain = _escape_file(tmp_path)
    rows = F.export_calibration(plain, min_reliability="low", unaudited_accepts=True)
    assert rows and all(r["export"]["unaudited_accepts"] is True and "accept_audit" not in r["export"]
                        for r in rows)
    assert F.accept_rows_problem(rows) is None
    assert len(F.calibrate_args(rows)[0]) == 1
    stripped = [{**r, "export": {**r["export"], "unaudited_accepts": False}} for r in rows]
    with pytest.raises(F.AcceptAuditError, match="never go to a guard calibration"):
        F.calibrate_args(stripped)


def test_join_applies_the_accept_gate(tmp_path, capsys):
    from fidetype.typing_ui import feedback_join as J

    plain = _escape_file(tmp_path)
    store = tmp_path / "store.jsonl"
    store.write_text("", encoding="utf-8")
    bad = F.export_calibration(plain, audit=True)  # accepts kept for bounds, no accept audit
    assert any(r["reliability"] == "low" and r["text"] for r in bad)
    with pytest.raises(F.AcceptAuditError):
        J.join(bad, J.nbest_store_source(store))
    rows_file = tmp_path / "rows.jsonl"
    rows_file.write_text("".join(json.dumps(r) + "\n" for r in bad), encoding="utf-8")
    assert J.main([str(rows_file), "--nbest-store", str(store)]) == 2
    assert "refused" in capsys.readouterr().err
    ok = F.export_calibration(plain, min_reliability="low", unaudited_accepts=True)  # the recorded escape
    assert J.join(ok, J.nbest_store_source(store)).report["rows"] == len(ok)


def test_join_cli_refuses_unaudited_rows(tmp_path, capsys):
    """D-19: the feedback_join command line refuses rows marked unaudited_accepts, also in a hand-edited file."""
    from fidetype.typing_ui import feedback_join as J

    plain = _escape_file(tmp_path)
    store = tmp_path / "store.jsonl"
    store.write_text("", encoding="utf-8")
    ok = F.export_calibration(plain, min_reliability="low", unaudited_accepts=True)
    assert J.join(ok, J.nbest_store_source(store)).report["rows"] == len(ok)  # the Python API honours it
    # a hand-edited file: the switch set by hand on one row of a CLI export (--audit)
    edited = F.export_calibration(plain, audit=True)
    edited[0] = {**edited[0], "export": {**edited[0]["export"], "unaudited_accepts": True}}
    for data in (ok, edited):
        f = tmp_path / "rows.jsonl"
        f.write_text("".join(json.dumps(r) + "\n" for r in data), encoding="utf-8")
        out = tmp_path / "joined.jsonl"
        assert J.main([str(f), "--nbest-store", str(store), "--out", str(out)]) == 2
        err = capsys.readouterr().err
        assert "refused" in err and "unaudited_accepts" in err and "Python API" in err
        assert not out.exists()


def test_estimator_covers_the_known_miss_rate():
    """Many seeds, fixed RNG: the exact upper bound covers the true miss rate (target 1 - delta/2 = 0.95)."""
    import tempfile

    m, delta, reps, cover, cover_b = 0.3, 0.1, 150, 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        for seed in range(reps):
            p = Path(tmp) / f"{seed}.jsonl"
            _simulate(p, n=250, m=m, rate=0.4, seed=1000 + seed)
            rep = A.accept_audit(p, delta=delta, silent_as_accept=True)
            cover += rep["miss"]["upper"] >= m
            cover_b += rep["bound"]["upper"] >= 0.2  # the true wrong-commit rate
    assert cover / reps >= 0.93  # 0.95 minus Monte Carlo slack at 150 seeds
    assert cover_b / reps >= 0.9


def test_page_shows_the_check_sentence_and_can_skip_it():
    import urllib.request

    from fidetype.typing_ui.server import TypingServer

    s = TypingSession(check_items=CheckItems(rate=0.5, seed=1))
    s.start_check("open the door")
    srv = TypingServer(s, port=0).start()
    try:
        st = json.loads(urllib.request.urlopen(srv.url + "api/state", timeout=5).read())
        assert st["check"]["prompt"] == "open the door" and st["check"]["on"]
        req = urllib.request.Request(srv.url + "api/control", data=b'{"op": "skip_check"}', method="POST",
                                     headers={"Content-Type": "application/json"})
        assert json.loads(urllib.request.urlopen(req, timeout=5).read())["ok"]
        assert s.check is None and s.checks_skipped == 1
        assert b'id="check-prompt"' in urllib.request.urlopen(srv.url, timeout=5).read()
    finally:
        srv.stop()
