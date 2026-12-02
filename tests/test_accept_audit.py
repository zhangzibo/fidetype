"""Tests of check items on the typing page and the accept audit (fidetype.typing_ui.accept_audit). CPU only."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from fidetype.typing_ui import accept_audit as A
from fidetype.typing_ui import feedback as F
from fidetype.typing_ui.__main__ import _parser
from fidetype.typing_ui.session import CheckItems, TypingSession


def _commit(text: str, seq: int) -> dict:
    return {"type": "trust_decision", "is_final": True, "action": "COMMIT", "shown": [text], "p_top1": 0.9,
            "score_semantics": "calibrated_prob", "session": "s", "seq": seq, "utterance": seq, "complete": True}


def test_check_items_are_off_by_default():
    assert CheckItems().rate == 0.0 and not CheckItems().on
    assert _parser().parse_args([]).check_rate == 0.0
    for s in (TypingSession(), TypingSession(check_items=CheckItems())):
        for i in range(200):
            s.add_decision(_commit("hello there", i))
        assert s.check is None and s.checks_done == 0
        assert all(e.check is None for e in s.entries)
        assert s.state()["check"] == {"on": False, "rate": 0.0, "prompt": None, "id": None, "done": 0, "skipped": 0}
    with pytest.raises(ValueError):
        CheckItems(rate=1.5)


def test_rate_mode_attaches_the_prompt_to_the_next_decision():
    s = TypingSession(check_items=CheckItems(rate=1.0, sentences=["please open the window"], seed=3))
    a = s.add_decision(_commit("hi", 0))
    assert a.check is None and s.state()["check"]["prompt"] == "please open the window"
    b = s.add_decision(_commit("please open the window", 1))
    assert b.check["prompt"] == "please open the window" and s.check is None  # a new roll waits for the next one
    assert s.skip_check() is False
    s.add_decision(_commit("x", 2))
    assert s.skip_check() is True and s.checks_skipped == 1 and s.check is None


def test_check_items_are_recorded_with_their_truth(tmp_path):
    from fidetype.trust import label_sources as L

    assert F.PROMPTED_TRUTH in L.LABEL_SOURCES and F.PROMPTED_TRUTH == L.PROMPTED_TRUTH.name
    path = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(path, fsync=False)
    s = TypingSession(feedback=w)
    s.start_check("please  open the window")
    e = s.add_decision(_commit("please open the widow", 0))
    s.act("accept", e.id)  # a missed error
    d = s.add_decision(_commit("i am fine", 1))
    w.close()
    recs = list(F.read_records(path))
    mine = [r for r in recs if r["entry"] == e.id]
    assert len(mine) == 2
    for r in mine:
        assert r["check"]["truth"] == "please open the window" and r["check"]["source"] == "prompted-truth"
        assert r["check"]["truth_wrong"] == 1
    assert mine[-1]["label"]["source"] == "user-feedback" and mine[-1]["label"]["wrong"] == 0
    assert all("check" not in r for r in recs if r["entry"] == d.id)
    rows = F.export_calibration(path, include_unknown=True)
    chk = rows[0]
    assert chk["text"] == "please open the window" and chk["label_source"] == "prompted-truth"
    assert chk["truth_wrong"] == 1 and chk["check_item"] and chk["reliability"] == "high"
    assert rows[1]["check_item"] is None and rows[1]["truth_wrong"] is None
    assert [r["check_item"] is not None for r in F.export_calibration(path, check_items="only")] == [True]
    assert all(r["check_item"] is None for r in F.export_calibration(path, check_items="exclude",
                                                                     include_unknown=True))


def _simulate(path: Path, *, n: int, m: float, rate: float, seed: int, p_wrong: float = 0.2) -> None:
    """The page with check items and a user who accepts a wrong commit with probability ``m``."""
    rng = random.Random(seed)
    w = F.FeedbackWriter(path, fsync=False)
    s = TypingSession(feedback=w, check_items=CheckItems(rate=rate, sentences=["call my sister", "open the door"],
                                                         seed=seed + 1))
    for i in range(n):
        chk = s.check
        intended = chk["prompt"] if chk else rng.choice(["i am hungry", "turn on the light"])
        wrong = rng.random() < p_wrong
        e = s.add_decision(_commit(intended + " x" if wrong else intended, i))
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
    assert rep["has_audit_data"] and rep["miss"]["delta"] == 0.05 and "copy" in rep["warning"]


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


def test_export_refuses_accepts_without_an_audit(tmp_path, capsys):
    plain = tmp_path / "plain.jsonl"
    w = F.FeedbackWriter(plain, fsync=False)
    s = TypingSession(feedback=w)
    s.act("accept", s.add_decision(_commit("hello", 0)).id)
    w.close()
    with pytest.raises(F.AcceptAuditError):
        F.export_calibration(plain, min_reliability="low")
    with pytest.raises(F.AcceptAuditError, match="no audit data"):
        F.export_calibration(plain, min_reliability="low", accept_audit=True)
    with pytest.raises(F.AcceptAuditError):
        F.export_calibration(plain, min_reliability="low", accept_audit={"schema": "made-up", "has_audit_data": 1})
    out = tmp_path / "o.jsonl"
    assert F.main(["export", str(plain), "--min-reliability", "low", "--out", str(out)]) == 2
    assert F.main(["export", str(plain), "--min-reliability", "low", "--accept-audit", "--out", str(out)]) == 2
    assert "refused" in capsys.readouterr().err and not out.exists()
    # audit rows (for bounds) keep accepts, but calibrate_args refuses them
    with pytest.raises(F.AcceptAuditError):
        F.calibrate_args(F.export_calibration(plain, audit=True))
    # with check items the export works and every row carries the audit-corrected bound
    good = tmp_path / "good.jsonl"
    _simulate(good, n=200, m=0.2, rate=0.3, seed=9)
    assert F.main(["export", str(good), "--min-reliability", "low", "--accept-audit", "--out", str(out)]) == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    aud = rows[0]["export"]["accept_audit"]
    assert aud["schema"] == A.AUDIT_SCHEMA and 0 < aud["upper"] <= 1 and aud["check_items_used"] > 0
    assert any(r["reliability"] == "low" for r in rows)
    assert "accept audit" in capsys.readouterr().err
    inputs, texts = F.calibrate_args(rows)
    assert len(inputs) == len(texts) > 0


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
