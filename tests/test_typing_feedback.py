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


def _imports(mod) -> set[str]:
    tree = ast.parse(inspect.getsource(mod))
    mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    return mods


def test_no_network_path(fb):
    from fidetype.typing_ui import server as SRV, session as SES

    w, s, path = fb
    net = {"socket", "http", "urllib", "requests", "ssl", "asyncio", "websockets", "smtplib", "ftplib"}
    for mod in (F, SES):
        assert not {m.split(".")[0] for m in _imports(mod)} & net, mod.__name__
    # the server listens on a local socket; it must not open an outgoing connection
    assert not _imports(SRV) & {"http.client", "urllib.request", "requests", "smtplib", "ssl", "websockets", "ftplib"}
    calls = {n.attr for n in ast.walk(ast.parse(inspect.getsource(SRV))) if isinstance(n, ast.Attribute)}
    assert not calls & {"connect", "connect_ex", "create_connection", "urlopen", "sendto", "Request"}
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
    # default: accepts (truth = the guard's own text) are left out of the calibration set
    rows = F.export_calibration(path)
    assert [r["text"] for r in rows] == ["yes thanks", "call mum"]
    high = F.export_calibration(path, min_reliability="high")
    assert [r["text"] for r in high] == ["yes thanks"]
    assert [r["feedback_wrong"] for r in rows] == [1, 0]
    assert rows[0]["decoder_output"] == ["yes please"] and rows[0]["label_source"] == "user-feedback"
    with pytest.raises(F.AcceptAuditError):
        F.export_calibration(path, min_reliability="low")  # accepts never go to a calibration
    low = F.export_calibration(path, min_reliability="low", unaudited_accepts=True)
    assert [r["text"] for r in low] == ["i need water", "yes thanks", "call mum"]
    allr = F.export_calibration(path, include_unknown=True)
    assert len(allr) == 4 and allr[3]["text"] is None and allr[3]["feedback_wrong"] is None
    assert allr[0]["feedback_wrong"] is None  # the accept is below the cut: unknown
    silent = F.export_calibration(path, silent_as_accept=True, min_reliability="low", unaudited_accepts=True)
    assert silent[3]["text"] == "hello" and silent[3]["channel"] == "silent"
    with pytest.raises(ValueError, match="silent_as_accept"):
        F.export_calibration(path, silent_as_accept=True)
    inputs, texts = F.calibrate_args(low)
    assert inputs[1] == ["yes please"] and texts == ["i need water", "yes thanks", "call mum"]
    committed, wrong = F.feedback_labels(path)
    assert wrong == [0, 1, 0, None]
    bound = L.wrong_commit_bound(wrong, source=F.USER_FEEDBACK)
    assert bound["n"] == 4 and bound["k"] == 2 and bound["missing"] == 1
    # the CLI output is a valid input of label_sources compare
    out = tmp_path / "calib.jsonl"
    assert F.main(["export", str(path), "--out", str(out), "--audit"]) == 0
    c2, ta, fbw = L._read_labels(str(out))
    assert c2 == committed and fbw == wrong and ta == [None] * 4


def test_cli_default_drops_accepts_and_warns(fb, tmp_path, capsys):
    w, s, path = fb
    a = s.add_decision(_commit("i need water", 0))
    b = s.add_decision(_commit("yes please", 1))
    s.act("accept", a.id)
    s.act("correct", b.id, text="yes thanks")
    out = tmp_path / "c.jsonl"
    assert F.main(["export", str(path), "--out", str(out)]) == 0
    assert [json.loads(x)["text"] for x in out.read_text(encoding="utf-8").splitlines()] == ["yes thanks"]
    assert "selection bias" in capsys.readouterr().err
    assert F.main(["export", str(path), "--out", str(out), "--min-reliability", "low"]) == 2  # accepts refused
    assert "refused" in capsys.readouterr().err
    assert F.main(["summary", str(path)]) == 0
    summ = json.loads(capsys.readouterr().out)
    assert summ["rows"] == 1 and summ["decisions"] == 2 and "selection bias" in summ["warning"]
    assert inspect.signature(F.export_calibration).parameters["min_reliability"].default == "medium"


def test_silent_as_accept_only_for_full_commits(fb):
    w, s, path = fb
    s.add_decision(_commit("more water", 0, complete=False, n_top1=4))
    s.add_decision(_commit("hello there", 1))
    rows = F.export_calibration(path, silent_as_accept=True, min_reliability="low", include_unknown=True,
                                unaudited_accepts=True)
    pre, full = rows
    assert pre["kind"] == "prefix" and pre["text"] is None and pre["feedback_wrong"] is None
    assert full["kind"] == "full" and full["text"] == "hello there" and full["feedback_wrong"] == 0
    assert [r["kind"] for r in F.export_calibration(path, silent_as_accept=True, min_reliability="low",
                                                    unaudited_accepts=True)] == ["full"]


def test_feedback_labels_refuses_default_export_rows(fb):
    w, s, path = fb
    a = s.add_decision(_commit("i need water", 0))
    b = s.add_decision(_commit("yes please", 1))
    s.add_decision(_commit("hello", 2))
    s.act("delete", a.id)
    s.act("correct", b.id, text="yes thanks")
    with pytest.raises(ValueError, match="too optimistic"):
        F.feedback_labels(F.export_calibration(path))
    with pytest.raises(ValueError):
        F.feedback_labels([{"committed": True, "feedback_wrong": 0}])
    assert F.feedback_labels(path) == ([True, True, True], [1, 1, None])
    assert F.feedback_labels(list(F.read_records(path))) == ([True, True, True], [1, 1, None])
    assert F.feedback_labels(F.export_calibration(path, include_unknown=True))[1] == [1, 1, None]
    assert F.feedback_labels(F.export_calibration(path, audit=True))[1] == [1, 1, None]


def test_audit_mode_keeps_untouched_commits_as_unknown(fb):
    w, s, path = fb
    a = s.add_decision(_commit("i need water", 0))
    s.add_decision(_commit("hello", 1))
    s.add_decision(_abstain(2))
    s.act("accept", a.id)
    rows = F.export_calibration(path, audit=True)
    assert [(r["action"], r["text"], r["feedback_wrong"]) for r in rows] == \
        [("accepted", "i need water", 0), ("none", None, None), ("none", None, 0)]
    assert all(r["export"]["audit"] for r in rows)
    summ = F.summary(F.export_calibration(path), rows)
    assert summ["commits_without_action"] == 1 and summ["decisions"] == 3


def test_mark_full_commit_as_right(fb):
    w, s, path = fb
    e = s.add_decision(_commit("i need water", 0))
    s.act("accept", e.id)
    assert e.state == "accepted" and e.text == "i need water" and "right" in e.label()
    lab = _current(path)[e.id]["label"]
    assert (lab["truth"], lab["wrong"], lab["channel"]) == ("i need water", 0, "explicit-accept")
    html = (Path(F.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
    assert "Mark as right" in html and 'e.state === "accepted") {' in html  # an accepted full commit gets Undo


def test_action_sequences(fb):
    w, s, path = fb
    a = s.add_decision(_commit("i need water", 0))
    b = s.add_decision(_commit("go home", 1))
    c = s.add_decision(_commit("yes please", 2))
    s.act("accept", a.id)
    s.act("correct", a.id, text="i need help")        # correct after accept
    s.act("correct", b.id, text="go out")
    s.act("accept", b.id)                              # accept after correct: back to the guard's text
    s.act("correct", c.id, text="yes thanks")
    s.act("delete", c.id)                              # delete after correct
    cur = _current(path)
    got = {k: (cur[k]["action"], cur[k]["rev"], cur[k]["label"]["truth"], cur[k]["label"]["wrong"],
               cur[k]["label"]["reliability"]) for k in (a.id, b.id, c.id)}
    assert got == {a.id: ("corrected", 2, "i need help", 1, "high"),
                   b.id: ("accepted", 2, "go home", 0, "low"),
                   c.id: ("deleted", 2, None, 1, "high")}
    assert cur[b.id]["final_text"] == "go home" and cur[c.id]["final_text"] == ""


@pytest.mark.parametrize("committed, complete, edit, expected, wrong", [
    ("i need water", True, "I need water", "I need water", 1),
    ("i need water", True, "i need water.", "i need water.", 1),
    ("i need water", True, "  i  need water ", "i need water", 0),
    ("i need", False, "I need water", "I need water", 1),
    ("i need", False, "i need, please", "i need, please", 1),
    ("i need", False, "i need Water.", "i need Water.", 0),
])
def test_correction_exact_match_on_committed_words(fb, committed, complete, edit, expected, wrong):
    w, s, path = fb
    entry = s.add_decision(_commit(committed, 0, complete=complete, n_top1=3))
    s.act("correct", entry.id, text=edit)
    assert s.text() == expected
    w.close()
    label = _current(path)[entry.id]["label"]
    assert (label["answer"], label["truth"], label["wrong"]) == ("correction", expected, wrong)
    for audit in (False, True):
        row, = F.export_calibration(path, audit=audit)
        assert row["committed_text"] == committed
        assert (row["action"], row["text"], row["feedback_wrong"]) == ("corrected", expected, wrong)
    assert F.feedback_labels(path) == ([True], [wrong])


def test_rev_ties_and_bad_ids(tmp_path):
    base = {"schema": F.RECORD_SCHEMA, "page_session": "p", "decision": {"kind": "full"},
            "shown": {"committed": "a b"}, "label": {}}
    lines = [dict(base, entry=0, rev=0, action="none"),
             dict(base, entry=0, rev=1, action="accepted"),
             dict(base, entry=0, rev=1, action="deleted"),      # a tie: the later line wins
             dict(base, entry="x", rev=0, action="none"),
             dict(base, entry=1, rev="2", action="none"),
             dict(base, entry=2, rev=None, action="none"),
             dict(base, entry=3, rev=-1, action="none"),
             dict(base, entry=True, rev=0, action="none"),
             dict(base, entry=4.5, rev=0, action="none")]
    path = tmp_path / "f.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    recs = list(F.read_records(path))
    assert len(recs) == 3
    cur = F.current_records(recs)
    assert len(cur) == 1 and cur[0]["action"] == "deleted"
    assert len(F.current_records(lines)) == 1      # the same rules on records that did not come from a file
    F.export_calibration(path, audit=True)          # no crash


def test_torn_line_recovery_across_runs(tmp_path):
    path = tmp_path / "fb.jsonl"
    w1 = F.FeedbackWriter(path, fsync=False)
    s1 = TypingSession(feedback=w1)
    s1.add_decision(_commit("i need water", 0))
    w1.close()
    with open(path, "ab") as f:
        f.write(b'{"schema": "fidetype.typing-feedback/0.1", "entry": 9')   # a crash in the middle of a line
    w2 = F.FeedbackWriter(path, fsync=False)
    s2 = TypingSession(feedback=w2)
    e = s2.add_decision(_commit("go home", 0))
    s2.act("correct", e.id, text="go out")
    w2.close()
    recs = list(F.read_records(path))
    assert [r["page_session"] for r in recs] == [w1.page_session, w2.page_session, w2.page_session]
    assert F.current_records(recs)[1]["label"]["truth"] == "go out"


def test_short_writes_are_continued(tmp_path, monkeypatch):
    path = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(path, fsync=False)
    real = F.os.write
    monkeypatch.setattr(F.os, "write", lambda fd, data: real(fd, bytes(data[:7])))
    s = TypingSession(feedback=w)
    s.add_decision(_commit("i need water", 0))
    s.add_decision(_commit("go home", 1))
    w.close()
    assert [r["shown"]["committed"] for r in F.read_records(path)] == ["i need water", "go home"]


def test_write_errors_stay_visible(tmp_path, monkeypatch):
    path = tmp_path / "fb.jsonl"
    w = F.FeedbackWriter(path, fsync=False)
    s = TypingSession(feedback=w)
    real = F.os.write
    calls = {"n": 0}

    def flaky(fd, data):
        calls["n"] += 1
        if calls["n"] == 1:
            real(fd, bytes(data[:5]))      # part of the line reaches the file, then the disk fails
            raise OSError(28, "No space left on device")
        return real(fd, data)

    monkeypatch.setattr(F.os, "write", flaky)
    s.add_decision(_commit("i need water", 0))
    s.add_decision(_commit("go home", 1))
    st = s.state()["feedback"]
    assert st["lost"] == 1 and "No space" in st["error"] and st["written"] == 1
    w.close()
    assert [r["shown"]["committed"] for r in F.read_records(path)] == ["go home"]  # no glued line


def test_non_json_values_do_not_stop_the_session(fb):
    w, s, path = fb
    ev = _commit("i need water", 0)
    ev["input"] = {"kind": "frames", "odd": object(), "tags": {"a"}}
    v = s.version
    e = s.add_decision(ev)
    assert e is not None and s.version == v + 1
    assert _current(path)[e.id]["decision"]["input"]["tags"] == ["a"]

    class Broken:
        path = "x.jsonl"

        def on_decision(self, *a):
            raise TypeError("not JSON serializable")

    s2 = TypingSession(feedback=Broken())
    v2 = s2.version
    assert s2.add_decision(_commit("go home", 0)) is not None and s2.version == v2 + 1
    assert s2.state()["feedback"]["lost"] == 1


@pytest.mark.skipif(F.os.name == "nt", reason="POSIX open flags")
def test_file_safety_flags(tmp_path, monkeypatch):
    seen = {}
    real = F.os.open

    def spy(p, flags, mode=0o777):
        seen["flags"], seen["mode"] = flags, mode
        return real(p, flags & ~0x40000000, mode)

    monkeypatch.setattr(F.os, "O_NOFOLLOW", 0x40000000, raising=False)
    monkeypatch.setattr(F.os, "open", spy)
    F.FeedbackWriter(tmp_path / "a.jsonl", fsync=False).close()
    assert seen["flags"] & 0x40000000 and seen["mode"] == 0o600
    assert F._readable_by_others_warning(Path("f.jsonl"), 0o100644, 10, posix=True)
    assert F._readable_by_others_warning(Path("f.jsonl"), 0o100600, 10, posix=True) is None
    assert F._readable_by_others_warning(Path("f.jsonl"), 0o100666, 10, posix=False) is None
    assert F._readable_by_others_warning(Path("f.jsonl"), 0o100644, 0, posix=True) is None


@pytest.mark.skipif(F.os.name != "nt", reason="Windows native file handles and directory junctions")
@pytest.mark.parametrize("name", ["feedback.jsonl", "feedback.ftfeedback"])
def test_windows_feedback_destination(tmp_path, name):
    import _winapi

    path = tmp_path / name
    options = {"retention_days": 7} if name.endswith(".ftfeedback") else {}
    writer = F.FeedbackWriter(path, **options)
    try:
        assert any("only your account" in warning for warning in writer.warnings)
        TypingSession(feedback=writer).add_decision(_commit("generated", 0))
    finally:
        writer.close()
    assert [row["shown"]["committed"] for row in F.read_records(path)] == ["generated"]

    target = tmp_path / "directory"
    target.mkdir()
    junction = tmp_path / ("junction-" + name)
    _winapi.CreateJunction(str(target), str(junction))
    with pytest.raises((OSError, ValueError)):
        F.FeedbackWriter(junction, **options)
    assert list(target.iterdir()) == []


@pytest.mark.skipif(F.os.name != "nt", reason="Windows file symbolic links")
def test_windows_feedback_file_link(tmp_path):
    target = tmp_path / "original.jsonl"
    target.write_bytes(b"generated\n")
    link = tmp_path / "feedback.jsonl"
    try:
        link.symlink_to(target)
    except OSError as exc:
        if exc.winerror == 1314:
            pytest.skip("Windows account lacks the file symlink privilege")
        raise
    with pytest.raises((OSError, ValueError)):
        F.FeedbackWriter(link, fsync=False)
    assert target.read_bytes() == b"generated\n"


@pytest.mark.skipif(F.os.name != "posix", reason="POSIX file modes and symbolic links")
def test_posix_symlink_refused_and_world_readable_warned(tmp_path):
    target = tmp_path / "t.jsonl"
    target.write_text("", encoding="utf-8")
    link = tmp_path / "l.jsonl"
    link.symlink_to(target)
    with pytest.raises(OSError):
        F.FeedbackWriter(link, fsync=False)
    p = tmp_path / "old.jsonl"
    p.write_text("\n", encoding="utf-8")
    p.chmod(0o644)
    w = F.FeedbackWriter(p, fsync=False)
    assert w.warnings and "chmod 600" in w.warnings[0]
    w.close()


def _docs_python_example() -> str:
    md = (Path(__file__).resolve().parents[1] / "docs" / "typing-ui.md").read_text(encoding="utf-8")
    sec = md[md.index("### Export to a calibration set"):]
    return sec[sec.index("```python") + len("```python"):].split("```", 1)[0]


def test_docs_example_runs_and_calibrate_accepts_the_rows(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    w = F.FeedbackWriter(tmp_path / "my.feedback.jsonl", fsync=False)
    s = TypingSession(feedback=w)
    pairs = [("i need water", "i need waiter"), ("yes thanks", "yes please"), ("call mum", "call tom")] * 8
    from fidetype.typing_ui.feedback_join import hypothesis_sha256

    stream = [{"type": "header", "spec_version": "0.1", "vocab": [], "source": "test", "meta": {}}]
    for i, (right, guess) in enumerate(pairs):
        s.set_candidates([right, guess])
        hyp = {"type": "hypothesis", "id": f"h{i}", "is_final": True, "score_semantics": "none",
               "nbest": [{"text": guess, "score": -0.1 * (i % 5)}, {"text": right, "score": -1.0 - 0.2 * (i % 3)}]}
        stream.append(hyp)
        ev = _commit(guess, i)
        ev["input"] = {"kind": "hypothesis", "hypothesis_id": f"h{i}", "hypothesis_sha256": hypothesis_sha256(hyp)}
        e = s.add_decision(ev)
        s.act("correct", e.id, text=right)
    s.add_decision(_commit("hello", 99))
    w.close()
    (tmp_path / "my.nts.jsonl").write_text("".join(json.dumps(x) + "\n" for x in stream), encoding="utf-8")
    rows = F.export_calibration("my.feedback.jsonl")
    inputs, texts = F.calibrate_args(rows)
    assert len(inputs) == 24 and texts[0] == "i need water"
    from fidetype.trust import calibrate

    guard = calibrate(inputs, texts, input_kind="nbest", null_inputs=[["the cat"], ["a dog"]] * 5, null_trials=20)
    assert guard.config_id.startswith("tcfg-")
    # the docs example, with the stream file and the null outputs that the user supplies
    ns = {"my_null_outputs": [[("the cat", 0.0), ("a dog", -0.1)]] * 10}
    exec(compile(_docs_python_example(), "docs/typing-ui.md", "exec"), ns)
    assert ns["guard"].config_id.startswith("tcfg-")
    assert ns["lookup"].report()["join_rate"] == 1.0 and len(ns["inputs"]) == 24
