"""Tests of the opt-in feedback capture of the typing page (fidetype.typing_ui.feedback)."""

from __future__ import annotations

import ast
import inspect
import json
import urllib.request
from pathlib import Path

import pytest

from fidetype.typing_ui import feedback as F
from fidetype.typing_ui.server import TypingServer
from fidetype.typing_ui.session import TypingSession


def _commit(text: str, seq: int, *, complete: bool = True, n_top1: int | None = None) -> dict:
    ev = {"type": "trust_decision", "is_final": True, "action": "COMMIT", "shown": [text], "p_top1": 0.97,
          "score_semantics": "calibrated_prob", "session": "s1", "seq": seq, "utterance": seq, "complete": complete,
          "input": {"kind": "frames", "frame_range": [seq * 10, seq * 10 + 10]}}
    if not complete:
        ev.update(n_words_committed=len(text.split()), n_words_top1=n_top1)
    return ev


def _offer(choices: list[str], seq: int) -> dict:
    return {"type": "trust_decision", "is_final": True, "action": "OFFER", "shown": choices, "p_top1": 0.5,
            "score_semantics": "calibrated_prob", "session": "s1", "seq": seq, "utterance": seq}


def _abstain(seq: int) -> dict:
    return {"type": "trust_decision", "is_final": True, "action": "ABSTAIN", "shown": [], "p_top1": 0.2,
            "score_semantics": "calibrated_prob", "session": "s1", "seq": seq, "utterance": seq}


@pytest.fixture()
def fb(tmp_path):
    w = F.FeedbackWriter(tmp_path / "fb.jsonl", fsync=False)
    yield w, TypingSession(feedback=w), tmp_path / "fb.jsonl"
    w.close()


def _current(path: Path) -> dict[int, dict]:
    return {r["entry"]: r for r in F.current_records(F.read_records(path))}


def test_label_source_names_match_trust_vocabulary():
    from fidetype.trust import label_sources as L

    assert F.USER_FEEDBACK in L.LABEL_SOURCES
    for action, (answer, _ch, _rel) in F.LABEL_MAP.items():
        if answer is not None:
            assert answer in L.REJECT_ANSWERS | L.ACCEPT_ANSWERS, action


def test_every_action_maps_to_the_right_label(fb):
    w, s, path = fb
    s.set_candidates(["i need water", "i need waiter"])
    full = s.add_decision(_commit("i need water", 0))
    full2 = s.add_decision(_commit("yes please", 1))
    full3 = s.add_decision(_commit("go home", 2))
    pre = s.add_decision(_commit("more water", 3, complete=False, n_top1=4))
    pre2 = s.add_decision(_commit("i want", 4, complete=False, n_top1=3))
    off = s.add_decision(_offer(["call mum", "call tom"], 5))
    ab = s.add_decision(_abstain(6))
    untouched = s.add_decision(_commit("hello", 7))
    s.act("accept", full.id)
    s.act("correct", full2.id, text="yes  thanks")
    s.act("delete", full3.id)
    s.act("correct", pre.id, text="more water please")     # finishes the sentence: the prefix is right
    s.act("correct", pre2.id, text="you want tea")          # the prefix is wrong
    s.act("accept", off.id, choice=1)
    s.act("correct", ab.id, text="open the door")
    cur = _current(path)
    exp = {  # entry: (action, truth, wrong, source, reliability)
        full.id: ("accepted", "i need water", 0, "user-feedback", "low"),
        full2.id: ("corrected", "yes thanks", 1, "user-feedback", "high"),
        full3.id: ("deleted", None, 1, "user-feedback", "high"),
        pre.id: ("corrected", "more water please", 0, "user-feedback", "high"),
        pre2.id: ("corrected", "you want tea", 1, "user-feedback", "high"),
        off.id: ("chose_offer", "call tom", 0, "user-feedback", "medium"),
        ab.id: ("typed_myself", "open the door", 0, "user-feedback", "high"),
        untouched.id: ("none", None, None, None, "none"),
    }
    for eid, (action, truth, wrong, src, rel) in exp.items():
        r = cur[eid]
        lab = r["label"]
        assert (r["action"], lab["truth"], lab["wrong"], lab["source"], lab["reliability"]) == \
            (action, truth, wrong, src, rel), eid
    assert cur[off.id]["choice"] == 1
    assert cur[full.id]["shown"]["guesses"] == ["i need water", "i need waiter"]
    assert cur[full.id]["decision"]["seq"] == 0 and cur[full.id]["decision"]["kind"] == "full"
    assert cur[pre.id]["decision"]["kind"] == "prefix"
    assert cur[full.id]["decision"]["input"]["frame_range"] == [0, 10]
    assert s.state()["feedback"]["saving"] is True


def test_undo_removes_the_label(fb):
    w, s, path = fb
    e = s.add_decision(_commit("i need water", 0))
    s.act("correct", e.id, text="i need help")
    assert _current(path)[e.id]["label"]["wrong"] == 1
    s.act("restore", e.id)
    r = _current(path)[e.id]
    assert r["action"] == "undone" and r["rev"] == 2
    assert r["label"]["truth"] is None and r["label"]["wrong"] is None and r["label"]["source"] is None
    assert F.export_calibration(path) == []
    # the old lines stay (append only), the current label is the newest one
    assert len(list(F.read_records(path))) == 3


def test_nothing_is_written_without_the_flag(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    s = TypingSession()
    e = s.add_decision(_commit("i need water", 0))
    s.act("correct", e.id, text="i need help")
    assert s.state()["feedback"] == {"saving": False}
    assert list(tmp_path.iterdir()) == []
    from fidetype.typing_ui.__main__ import _parser

    assert _parser().parse_args([]).save_feedback is None


def test_no_network_path(fb):
    w, s, path = fb
    tree = ast.parse(inspect.getsource(F))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not mods & {"socket", "http", "urllib", "requests", "ssl", "asyncio", "websockets", "smtplib"}
    # the server never serves the file or the user's corrections through the action log
    e = s.add_decision(_commit("i need water", 0))
    srv = TypingServer(s, port=0).start()
    try:
        s.act("correct", e.id, text="secret words")
        for route in ("/api/log", "/feedback", "/" + path.name):
            try:
                body = urllib.request.urlopen(srv.url.rstrip("/") + route, timeout=5).read().decode()
            except urllib.error.HTTPError as err:
                assert err.code == 404
                continue
            assert "secret words" not in body
        st = json.loads(urllib.request.urlopen(srv.url + "api/state", timeout=5).read())
        assert st["feedback"]["file"] == path.name and str(path.parent) not in json.dumps(st["feedback"])
    finally:
        srv.stop()


def test_round_trip_through_the_exporter(fb, tmp_path):
    from fidetype.trust import label_sources as L

    w, s, path = fb
    a = s.add_decision(_commit("i need water", 0))
    b = s.add_decision(_commit("yes please", 1))
    c = s.add_decision(_offer(["call mum", "call tom"], 2))
    d = s.add_decision(_commit("hello", 3))
    s.act("accept", a.id)
    s.act("correct", b.id, text="yes thanks")
    s.act("accept", c.id, choice=0)
    w.close()
    with open(path, "ab") as f:
        f.write(b'{"schema": "fidetype.typing-feedback/0.1", "entry": 9')  # a torn last line is skipped
    rows = F.export_calibration(path)
    assert [r["text"] for r in rows] == ["i need water", "yes thanks", "call mum"]
    assert [r["feedback_wrong"] for r in rows] == [0, 1, 0]
    assert rows[1]["decoder_output"] == ["yes please"] and rows[1]["label_source"] == "user-feedback"
    assert [r["text"] for r in F.export_calibration(path, min_reliability="medium")] == ["yes thanks", "call mum"]
    allr = F.export_calibration(path, include_unknown=True)
    assert len(allr) == 4 and allr[3]["text"] is None and allr[3]["feedback_wrong"] is None
    silent = F.export_calibration(path, silent_as_accept=True)
    assert silent[3]["text"] == "hello" and silent[3]["channel"] == "silent"
    inputs, texts = F.calibrate_args(rows)
    assert inputs[1] == ["yes please"] and texts == ["i need water", "yes thanks", "call mum"]
    committed, wrong = F.feedback_labels(allr)
    bound = L.wrong_commit_bound(wrong, source=F.USER_FEEDBACK)
    assert bound["n"] == 4 and bound["k"] == 2 and bound["missing"] == 1
    # the CLI output is a valid input of label_sources compare
    out = tmp_path / "calib.jsonl"
    assert F.main(["export", str(path), "--out", str(out), "--include-unknown"]) == 0
    c2, ta, fbw = L._read_labels(str(out))
    assert c2 == committed and fbw == wrong and ta == [None] * 4
