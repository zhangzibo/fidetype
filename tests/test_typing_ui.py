"""Tests of the typing page (fidetype.typing_ui) and of the full / prefix commit mark (fidetype.commits)."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype import commits as C
from fidetype.typing_ui import sources as S
from fidetype.typing_ui.server import TypingServer, page_html
from fidetype.typing_ui.session import ActionError, TypingSession


@pytest.fixture(scope="module")
def guard():
    """The demo prefix guard (calibrated on made-up n-best lists, about 4 s)."""
    return S.demo_guard()


@pytest.fixture(scope="module")
def decided(guard):
    """Decisions of the demo guard: (input, result) pairs that cover full, prefix and offer."""
    rng = np.random.default_rng(11)
    out = []
    for _ in range(80):
        x = S.demo_nbest(str(rng.choice(S.DEMO_PHRASES)), rng)
        out.append((x, guard.decide(x)))
    out.append(([("", 0.0)], guard.decide([("", 0.0)])))
    return out


def _first(decided, pred):
    for x, r in decided:
        if pred(r):
            return x, r
    raise AssertionError("no such decision in the sample")


def _ev(**kw):
    base = {"type": "trust_decision", "is_final": True, "action": "COMMIT", "p_top1": 0.9,
            "score_semantics": "calibrated_prob", "shown": ["i need help"]}
    base.update(kw)
    return base


# --- fidetype.commits ---------------------------------------------------------------------------


def test_commit_extent_of_events():
    assert C.commit_extent(_ev()) == C.FULL  # no key: a full commit (the meaning before prefix commits)
    assert C.commit_extent(_ev(complete=True)) == C.FULL
    assert C.commit_extent(_ev(complete=False, shown=["i need"])) == C.PREFIX
    assert C.commit_extent(_ev(n_words_committed=2, n_words_top1=3)) == C.PREFIX
    assert C.commit_extent(_ev(n_words_committed=3, n_words_top1=3)) == C.FULL
    assert C.commit_extent(_ev(is_final=False)) is None  # a preview is never a commit (TD-1)
    assert C.commit_extent(_ev(action="OFFER")) is None
    assert C.commit_extent(_ev(profile="intent")) is None
    assert C.commit_extent({"type": "hypothesis", "nbest": []}) is None
    assert C.is_prefix_commit(_ev(complete=False)) and not C.is_full_commit(_ev(complete=False))
    assert C.describe_commit(_ev(complete=False, n_words_committed=2, n_words_top1=3)) == \
        "prefix commit (2 of 3 words)"
    assert C.describe_commit(_ev()) == "full commit" and C.describe_commit(_ev(action="ABSTAIN")) == "no commit"


def test_stream_commit_events_are_commits():
    from fidetype.trust.stream_commit import STREAM_EVENT_SCHEMA

    assert C.STREAM_EVENT_SCHEMA == STREAM_EVENT_SCHEMA
    ev = {"schema": STREAM_EVENT_SCHEMA, "config_id": "c", "utterance_id": "u", "seq": 0, "words_added": 2,
          "n_words_committed": 2, "complete": False}
    assert C.commit_extent(ev) == C.PREFIX and C.describe_commit(ev) == "prefix commit (2 words)"
    assert C.commit_extent({**ev, "complete": True}) == C.FULL
    assert C.commit_extent({k: v for k, v in ev.items() if k != "complete"}) == C.PREFIX  # unknown: not full
    m = C.mark_complete({k: v for k, v in ev.items() if k != "complete"})
    assert m["complete"] is False
    assert C.mark_complete({**ev, "complete": True})["complete"] is True


def test_commit_unit_and_bad_marks_fail_safe():
    assert C.commit_extent(_ev(commit_unit="prefix")) == C.PREFIX  # a prefix guard without counts
    assert C.mark_complete(_ev(commit_unit="prefix"))["complete"] is False
    assert C.commit_extent(_ev(commit_unit="word")) == C.PREFIX  # an unknown unit
    assert C.commit_extent(_ev(commit_unit="sentence")) == C.FULL
    assert C.commit_extent(_ev(commit_unit="prefix", n_words_committed=4, n_words_top1=4)) == C.FULL
    assert C.commit_extent(_ev(complete="true")) == C.PREFIX  # not a boolean: do not claim the sentence
    assert C.commit_extent(SimpleNamespace(text="i need", complete=None)) == C.PREFIX
    s = TypingSession()
    assert s.add_decision(_ev(commit_unit="prefix", shown=["turn on"])).kind == "prefix"



def test_commit_extent_counts_that_are_not_valid_word_counts_fail_safe():
    for bad in ("5", 5.5, True, False, float("nan"), float("inf"), float("-inf"), -1, -2.0, [5], {"n": 5}):
        assert C.commit_extent(_ev(n_words_committed=5, n_words_top1=bad)) == C.PREFIX, bad
        assert C.commit_extent(_ev(n_words_committed=bad, n_words_top1=5)) == C.PREFIX, bad
        assert C.commit_extent(_ev(n_words_committed=bad, n_words_top1=5, commit_unit="sentence")) == C.PREFIX, bad
        assert C.commit_extent(_ev(n_words_top1=bad)) == C.PREFIX, bad  # one count alone
        assert C.commit_extent(_ev(n_words_committed=5, n_words_top1=bad, complete=True)) == C.FULL, bad
        assert C.mark_complete(_ev(n_words_committed=5, n_words_top1=bad))["complete"] is False, bad
    # missing or None counts are absent: the next rule applies
    assert C.commit_extent(_ev(n_words_committed=None, n_words_top1=None)) == C.FULL
    assert C.commit_extent(_ev(n_words_committed=5, n_words_top1=None, commit_unit="prefix")) == C.PREFIX
    # whole floats compare exactly; zero is a valid count
    assert C.commit_extent(_ev(n_words_committed=5.0, n_words_top1=5)) == C.FULL
    assert C.commit_extent(_ev(n_words_committed=1e299, n_words_top1=1e300)) == C.PREFIX
    assert C.commit_extent(_ev(n_words_committed=1e300, n_words_top1=1e300)) == C.FULL
    assert C.commit_extent(_ev(n_words_committed=-0.0, n_words_top1=0)) == C.FULL
    assert C.commit_extent(_ev(n_words_committed=np.int64(3), n_words_top1=np.int64(5))) == C.PREFIX
    assert C.commit_extent(_ev(n_words_committed=np.float64(5.0), n_words_top1=5)) == C.FULL
    assert C.commit_extent(_ev(n_words_committed=np.bool_(True), n_words_top1=5)) == C.PREFIX


def test_invalid_word_counts_never_raise_and_are_withheld():
    from fidetype.aac_bridge import committed_segment

    ev = {"type": "trust_decision", "action": "COMMIT", "is_final": True, "shown": ["a b c"],
          "n_words_committed": float("inf"), "n_words_top1": 3}
    assert C.commit_extent(ev) == C.PREFIX
    assert C.describe_commit(ev) == "prefix commit (word count not valid)"
    assert committed_segment(ev) is None  # no OverflowError, and no words sent
    for bad in ("2", 2.5, -1, True, float("nan"), float("-inf"), [2]):
        for k, m in ((bad, 3), (2, bad)):
            e = {**ev, "n_words_committed": k, "n_words_top1": m}
            assert C.has_invalid_word_count(e), (k, m)
            assert C.describe_commit(e) == "prefix commit (word count not valid)", (k, m)
            assert committed_segment(e) is None, (k, m)
            assert committed_segment({**e, "complete": True}) is None, (k, m)
    assert not C.has_invalid_word_count({**ev, "n_words_committed": None, "n_words_top1": None})
    assert not C.has_invalid_word_count({**ev, "n_words_committed": 2.0, "n_words_top1": 3})
    assert C.describe_commit({**ev, "n_words_committed": 2, "n_words_top1": 3}) == "prefix commit (2 of 3 words)"
    assert C.describe_commit({**ev, "n_words_committed": 0, "n_words_top1": 3}) == "prefix commit (0 of 3 words)"
    seg = committed_segment({**ev, "n_words_committed": 2, "n_words_top1": 3})
    assert seg is not None and seg.text == "a b" and seg.partial and seg.n_words_top1 == 3
    s = TypingSession()
    e = s.add_decision(_ev(n_words_committed="2", n_words_top1=3, shown=["turn on the light"]))
    assert e.kind == "abstain" and not e.committed and not e.text


def test_session_shows_only_the_committed_words_of_a_prefix_commit():
    s = TypingSession()
    sh = ["turn on the light"]
    # a prefix commit with a valid count smaller than the words of shown[0]: only those words
    e = s.add_decision(_ev(shown=sh, n_words_committed=2, n_words_top1=4, complete=False))
    assert e.kind == "prefix" and e.committed == "turn on" and e.text == "turn on"
    assert e.n_words_committed == 2 and e.n_words_top1 == 4 and "first 2 of 4 words" in e.label()
    # a whole float count is valid too
    e = s.add_decision(_ev(shown=sh, n_words_committed=3.0, n_words_top1=4))
    assert e.kind == "prefix" and e.text == "turn on the"
    # the count is the guard's word: even with complete=True, never more words than it committed
    e = s.add_decision(_ev(shown=sh, n_words_committed=1, n_words_top1=1, complete=True))
    assert e.kind == "prefix" and e.text == "turn" and e.n_words_committed == 1
    assert e.n_words_top1 == 4 and "first 1 of 4 words" in e.label()
    # count 0: nothing typed
    e = s.add_decision(_ev(shown=sh, n_words_committed=0, n_words_top1=4, complete=False))
    assert e.kind == "abstain" and not e.committed and not e.text
    assert e.n_words_committed is None and e.n_words_top1 is None  # the record matches: nothing committed
    # count >= the words of shown[0]: the whole text; the extent comes from commit_extent
    e = s.add_decision(_ev(shown=sh, n_words_committed=4, n_words_top1=4))
    assert e.kind == "full" and e.text == "turn on the light" and e.n_words_committed == 4
    e = s.add_decision(_ev(shown=sh, n_words_committed=6, n_words_top1=6))
    assert e.kind == "full" and e.text == "turn on the light" and e.n_words_committed == 4
    e = s.add_decision(_ev(shown=sh, n_words_committed=4, n_words_top1=6, complete=False))
    assert e.kind == "prefix" and e.text == "turn on the light"
    # complete=True without counts: the whole text
    e = s.add_decision(_ev(shown=sh, complete=True))
    assert e.kind == "full" and e.text == "turn on the light" and e.n_words_committed == 4
    # an invalid count still withholds
    e = s.add_decision(_ev(shown=sh, n_words_committed=2.5, n_words_top1=4, complete=True))
    assert e.kind == "abstain" and not e.text and e.n_words_committed is None


def test_mark_complete_adds_the_key_only_to_commits():
    m = C.mark_complete(_ev())
    assert m["complete"] is True and m["n_words_committed"] == 3
    p = C.mark_complete(_ev(complete=False, shown=["i need"], n_words_committed=2, n_words_top1=3))
    assert p["complete"] is False and p["n_words_committed"] == 2
    o = _ev(action="OFFER", shown=["a", "b"])
    assert C.mark_complete(o) == o and "complete" not in C.mark_complete(o)
    src = _ev()
    C.mark_complete(src)
    assert "complete" not in src  # a copy; the input does not change


def test_commit_extent_of_trust_results(decided):
    _, full = _first(decided, lambda r: r.action == "commit" and r.complete)
    _, pre = _first(decided, lambda r: r.action == "commit" and r.complete is False)
    _, off = _first(decided, lambda r: r.action != "commit")
    assert C.commit_extent(full) == C.FULL and C.commit_extent(pre) == C.PREFIX and C.commit_extent(off) is None
    # the event of the result carries the same mark after mark_complete
    assert C.mark_complete(pre.event)["complete"] is False
    assert C.mark_complete(full.event)["complete"] is True
    assert C.describe_commit(pre).startswith("prefix commit (")
    # streaming prefix results (text + complete) and live decisions
    assert C.commit_extent(SimpleNamespace(text="i need", complete=False)) == C.PREFIX
    assert C.commit_extent(SimpleNamespace(text=None, complete=None)) is None


def test_live_decision_reports_prefix_commits(guard):
    from fidetype.live.runner import LiveDecision, print_decision

    ev = C.mark_complete(_ev(complete=False, shown=["turn on the"], n_words_committed=3, n_words_top1=4))
    d = LiveDecision(0, 0.0, 1.0, 5, "commit", "turn on the", ("turn on the",), 0.6, "r", 1.0, 1.0, [], ev, 1.0,
                     False)
    assert d.as_dict()["complete"] is False and C.is_prefix_commit(d)
    import io

    buf = io.StringIO()
    print_decision(d, buf)
    assert "partial: prefix commit (3 of 4 words)" in buf.getvalue()
    off = LiveDecision(1, 0.0, 1.0, 5, "offer", None, ("a", "b"), 0.3, "r", 1.0, 1.0)
    assert "complete" not in off.as_dict() and C.commit_extent(off) is None


def test_collector_guard_processor_marks_every_commit(guard, decided):
    from fidetype.collector.processors import GuardProcessor

    proc = GuardProcessor("g", lambda m: None, guard=guard)
    header = {"type": "header", "spec_version": "1.0", "vocab": ["_", "a"], "vocab_type": "char", "blank_id": 0,
              "source": "test", "meta": {}}
    items = [("s", header)]
    for i, (x, _) in enumerate(decided[:40]):
        items.append(("s", {"type": "hypothesis", "id": f"h{i}", "is_final": True, "score_semantics": "none",
                            "nbest": [{"text": t, "score": s} for t, s in x]}))
        items.append(("s", {"type": "segment_end"}))
    out = [ev for _, ev in proc.process(items) if ev.get("type") == "trust_decision"]
    commits = [ev for ev in out if ev["action"] == "COMMIT"]
    assert commits and all(isinstance(ev.get("complete"), bool) for ev in commits)
    assert all("complete" not in ev for ev in out if ev["action"] != "COMMIT")
    n_prefix = sum(ev["complete"] is False for ev in commits)
    assert proc.counts["prefix_commits"] == n_prefix > 0
    for ev in commits:
        if ev["complete"] is False:
            assert ev["n_words_committed"] < ev["n_words_top1"]


# --- the session --------------------------------------------------------------------------------


def test_session_kinds_and_text():
    s = TypingSession()
    s.add_decision(_ev(is_final=False, action="OFFER", shown=["i need", "i am"]))
    assert s.candidates == ["i need", "i am"] and not s.entries  # previews are never entries (TD-1)
    full = s.add_decision(_ev(shown=["yes please"]))
    pre = s.add_decision(_ev(shown=["turn on the"], complete=False, n_words_committed=3, n_words_top1=4))
    off = s.add_decision(_ev(action="OFFER", shown=["call my wife", " ", "call my son"]))
    ab = s.add_decision(_ev(action="ABSTAIN", shown=[]))
    s.add_decision(_ev(profile="intent", action="COMMIT"))
    assert s.candidates == []  # a final decision clears the guesses
    assert [e.kind for e in s.entries] == ["full", "prefix", "offer", "abstain"]
    assert off.choices == ["call my wife", "call my son"]  # the blank choice is dropped (TD-12)
    assert pre.partial and pre.needs_user and off.needs_user and not full.needs_user and not ab.needs_user
    assert "first 3 of 4 words" in pre.label()
    assert s.text() == "yes please turn on the"  # offers and abstentions type nothing
    c = s.counts()
    assert c == {"full": 1, "prefix": 1, "offer": 1, "abstain": 1, "waiting": 2, "skipped": 1}


def test_session_actions():
    s = TypingSession()
    full = s.add_decision(_ev(shown=["yes please"]))
    pre = s.add_decision(_ev(shown=["turn on the"], complete=False, n_words_committed=3, n_words_top1=4))
    off = s.add_decision(_ev(action="OFFER", shown=["call my wife", "call my son"]))
    ab = s.add_decision(_ev(action="ABSTAIN"))
    s.act("accept", pre.id)
    assert not pre.partial and pre.state == "accepted"
    s.act("restore", pre.id)
    assert pre.partial
    s.act("correct", pre.id, text="turn on the  light ")
    assert pre.text == "turn on the light" and pre.state == "corrected" and pre.committed == "turn on the"
    s.act("accept", off.id, choice=1)
    assert off.text == "call my son"
    s.act("delete", full.id)
    s.act("correct", ab.id, text="hello")
    assert s.text() == "turn on the light call my son hello"
    s.act("restore", full.id)
    assert s.text().startswith("yes please ")
    for bad in (dict(op="accept", entry_id=off.id, choice=5), dict(op="accept", entry_id=ab.id),
                dict(op="correct", entry_id=full.id, text="  "), dict(op="jump", entry_id=full.id),
                dict(op="delete", entry_id=99), dict(op="delete", entry_id="0")):
        with pytest.raises(ActionError):
            s.act(**bad)
    assert [a["op"] for a in s.actions] == ["accept", "restore", "correct", "accept", "delete", "correct", "restore"]
    assert all("text" not in a for a in s.actions)  # the action log holds no text


def test_session_privacy_log_and_wait():
    s = TypingSession()
    e = s.add_decision({k: v for k, v in _ev().items() if k != "shown"})
    assert e.kind == "full" and e.text_hidden and s.text() == ""
    v = s.version
    t0 = time.monotonic()
    assert s.wait_state(v, 0.05)["version"] == v and time.monotonic() - t0 >= 0.04
    threading.Timer(0.05, lambda: s.add_decision(_ev())).start()
    assert s.wait_state(v, 5.0)["version"] > v


# --- sources ------------------------------------------------------------------------------------


def test_demo_source_shows_every_kind(guard):
    s = TypingSession()
    src = S.DemoSource(utterances=12, speed=0)
    src.guard = guard
    src.run(s, threading.Event())
    kinds = {e.kind for e in s.entries}
    assert len(s.entries) == 12 and {"full", "prefix", "offer", "abstain"} <= kinds
    assert s.source["status"] == "finished"
    for e in s.entries:
        if e.kind == "prefix":
            assert e.n_words_committed < e.n_words_top1
        if e.kind == "full":
            assert e.reason.startswith("commit")


def test_decision_log_source(tmp_path):
    p = tmp_path / "d.jsonl"
    lines = [_ev(is_final=False, action="OFFER", shown=["x"]), _ev(), "not json",
             _ev(complete=False, shown=["i need"], n_words_committed=2, n_words_top1=3), {"type": "header"}]
    p.write_text("\n".join(x if isinstance(x, str) else json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    s = TypingSession()
    src = S.DecisionLogSource(p, speed=0)
    src.run(s, threading.Event())
    assert [e.kind for e in s.entries] == ["full", "prefix"] and src.bad_lines == 1


def test_decision_log_source_follows_new_lines(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_text(json.dumps(_ev()) + "\n", encoding="utf-8")
    s, stop = TypingSession(), threading.Event()
    t = threading.Thread(target=S.DecisionLogSource(p, speed=0, follow=True, poll_s=0.02).run, args=(s, stop))
    t.start()
    try:
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(_ev(action="ABSTAIN"))[:20])
            f.flush()
            time.sleep(0.15)
            assert len(s.entries) == 1  # half a line is not read
            f.write(json.dumps(_ev(action="ABSTAIN"))[20:] + "\n")
        deadline = time.monotonic() + 5
        while len(s.entries) < 2 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert [e.kind for e in s.entries] == ["full", "abstain"]
    finally:
        stop.set()
        t.join(5)


def test_stream_source_through_a_guard(tmp_path, guard, decided):
    from fidetype.writer import StreamWriter

    p = tmp_path / "s.nts.jsonl"
    with StreamWriter(p, source="test", vocab=["_", "a"]) as w:
        for i, (x, _) in enumerate(decided[:10]):
            w.hypothesis(list(x), is_final=False, t_start=float(i), t_end=float(i) + 0.5)
            w.hypothesis(list(x), is_final=True, t_start=float(i), t_end=float(i) + 0.9)
            w.segment_end(float(i) + 1.0)
    s = TypingSession()
    S.StreamSource(p, guard, speed=0).run(s, threading.Event())
    assert len(s.entries) == 10 and s.source["status"] == "finished"
    want = [r for _, r in decided[:10]]
    assert [e.kind for e in s.entries] == [
        ("full" if r.complete else "prefix") if r.action == "commit" else ("offer" if r.choices else "abstain")
        for r in want]
    assert all(e.reason for e in s.entries)  # the plain-words reason of the guard


def test_live_source_synthetic():
    s = TypingSession()
    S.LiveSource(["--source", "synthetic", "--utterances", "2", "--speed", "0"]).run(s, threading.Event())
    assert s.source["status"] == "finished" and len(s.entries) == 2


# --- the server ---------------------------------------------------------------------------------


def _req(url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    h = {"Content-Type": "application/json"} if body is not None else {}
    h.update(headers or {})
    r = urllib.request.Request(url, data=data, headers=h, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_server_routes(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in (
        _ev(shown=["yes please"]), _ev(complete=False, shown=["turn on the"], n_words_committed=3, n_words_top1=4),
        _ev(action="OFFER", shown=["call my wife", "call my son"]))) + "\n", encoding="utf-8")
    sess = TypingSession()
    srv = TypingServer(sess, S.DecisionLogSource(p, speed=0), port=0, long_poll_s=0.2).start()
    try:
        deadline = time.monotonic() + 5
        while sess.source["status"] != "finished" and time.monotonic() < deadline:
            time.sleep(0.02)
        code, body = _req(srv.url)
        assert code == 200 and b"<title>Fidetype typing page</title>" in body
        code, body = _req(srv.url + "api/state")
        st = json.loads(body)
        assert code == 200 and [e["kind"] for e in st["entries"]] == ["full", "prefix", "offer"]
        assert st["entries"][1]["partial"] is True and st["source"]["pausable"] is True
        code, body = _req(srv.url + "api/action", {"op": "accept", "id": 2, "choice": 0})
        assert code == 200 and json.loads(body)["entry"]["text"] == "call my wife"
        code, body = _req(srv.url + "api/action", {"op": "accept", "id": 2, "choice": 7})
        assert code == 400 and "choice" in json.loads(body)["error"]
        code, _ = _req(srv.url + "api/action", {"op": "delete", "id": 0}, {"Origin": "http://evil.example"})
        assert code == 403
        code, _ = _req(srv.url + "api/state", headers={"Host": "evil.example"})
        assert code == 403  # DNS rebinding
        code, body = _req(srv.url + "api/text")
        assert body.decode() == "yes please turn on the call my wife\n"
        code, _ = _req(srv.url + "api/control", {"op": "pause"})
        assert code == 200 and sess.paused
        code, _ = _req(srv.url + "api/control", {"op": "resume"})
        assert not sess.paused
        code, body = _req(srv.url + "api/log")
        assert [a["op"] for a in json.loads(body)["actions"]] == ["accept"]
        code, _ = _req(srv.url + "api/control", {"op": "clear"})
        assert sess.entries == []
        assert _req(srv.url + "nope")[0] == 404
    finally:
        srv.stop()


def _raw(srv, data: bytes, timeout: float = 5.0) -> bytes:
    """Send raw bytes to the server and read until it closes the connection (or the timeout)."""
    import socket

    host, port = srv.httpd.server_address[:2]
    if host in ("0.0.0.0", "::"):
        host = "127.0.0.1"
    with socket.create_connection((host, port), timeout=timeout) as c:
        c.sendall(data)
        out = b""
        try:
            while True:
                chunk = c.recv(65536)
                if not chunk:
                    break
                out += chunk
        except TimeoutError:
            pass
    return out


def _get(srv, host_header):
    port = srv.httpd.server_address[1]
    raw = _raw(srv, f"GET /api/text HTTP/1.1\r\nHost: {host_header}\r\nConnection: close\r\n\r\n".encode())
    return int(raw.split(b" ", 2)[1]) if raw else None, port


@pytest.mark.parametrize("bind", ["127.0.0.2", "0.0.0.0"])
def test_host_header_is_checked_on_every_bind_address(bind):
    """DNS rebinding: before the fix, a server not bound to 127.0.0.1 / localhost / ::1 accepted any Host."""
    import socket

    if bind == "127.0.0.2":
        try:
            with socket.socket() as t:
                t.bind((bind, 0))
        except OSError:
            pytest.skip("this system has no 127.0.0.2 (macOS has only 127.0.0.1 on lo0 by default)")
    sess = TypingSession()
    sess.add_decision(_ev(shown=["secret words"]))
    srv = TypingServer(sess, port=0, host=bind, allowed_hosts=["my-box.lan"]).start()
    try:
        port = srv.httpd.server_address[1]
        assert _get(srv, f"evil.example:{port}")[0] == 403
        assert _get(srv, "evil.example")[0] == 403
        assert _get(srv, f"127.0.0.1:{port}")[0] == 200
        assert _get(srv, f"localhost:{port}")[0] == 200
        assert _get(srv, f"My-Box.lan:{port}")[0] == 200  # allowed_hosts (case does not matter)
        if bind == "127.0.0.2":
            assert _get(srv, f"127.0.0.2:{port}")[0] == 200  # the bound address
        else:
            assert _get(srv, f"{socket.gethostname()}:{port}")[0] == 200  # this computer's own name
            assert _get(srv, f"0.0.0.0:{port}")[0] == 403
        raw = _raw(srv, b"GET /api/text HTTP/1.1\r\nConnection: close\r\n\r\n")  # no Host header
        assert raw.startswith(b"HTTP/1.1 403")
    finally:
        srv.stop()


def test_bad_post_bodies_get_400_and_close_the_connection():
    sess = TypingSession()
    sess.add_decision(_ev(shown=["yes please"]))
    srv = TypingServer(sess, port=0).start()
    try:
        port = srv.httpd.server_address[1]
        h = f"Host: 127.0.0.1:{port}\r\n"
        # a Content-Length that is not a number: before the fix, ValueError and a dropped connection
        raw = _raw(srv, f"POST /api/action HTTP/1.1\r\n{h}Content-Type: application/json\r\n"
                        f"Content-Length: abc\r\n\r\n{{}}".encode())
        assert raw.startswith(b"HTTP/1.1 400") and b"Connection: close" in raw
        # a refused body (415) must not be parsed as the next request (request smuggling over keep-alive)
        inner = f"POST /api/control HTTP/1.1\r\n{h}Content-Type: application/json\r\nContent-Length: 15\r\n\r\n" \
                '{"op":"clear"}\n'
        raw = _raw(srv, f"POST /api/action HTTP/1.1\r\n{h}Content-Type: text/plain\r\n"
                        f"Content-Length: {len(inner)}\r\n\r\n{inner}".encode())
        assert raw.startswith(b"HTTP/1.1 415") and raw.count(b"HTTP/1.1 ") == 1
        assert sess.text() == "yes please"  # the hidden "clear" was not run
        for cl in ("-5", "0", str(10 ** 9)):
            raw = _raw(srv, f"POST /api/action HTTP/1.1\r\n{h}Content-Type: application/json\r\n"
                            f"Content-Length: {cl}\r\n\r\n".encode(), timeout=3)
            assert raw.startswith(b"HTTP/1.1 400"), cl
        # a refused origin and an unknown path also close the connection (their bodies are not read)
        body = '{"op":"clear"}'
        raw = _raw(srv, f"POST /nope HTTP/1.1\r\n{h}Content-Type: application/json\r\n"
                        f"Content-Length: {len(body)}\r\n\r\n{body}".encode())
        assert raw.startswith(b"HTTP/1.1 404") and raw.count(b"HTTP/1.1 ") == 1
        # a good request still works
        assert _req(srv.url + "api/control", {"op": "clear"})[0] == 200 and sess.text() == ""
    finally:
        srv.stop()


def test_blank_committed_text_types_nothing():
    """TD-9: a COMMIT whose shown[0] is blank types nothing (before the fix the next string was typed)."""
    s = TypingSession()
    e = s.add_decision(_ev(shown=["  ", "turn off the alarm"]))
    assert e.kind == "abstain" and e.committed is None and s.text() == ""
    for shown in ([""], [], [None, "x"], "turn off", [3]):
        e = s.add_decision(_ev(shown=shown))
        assert e.kind == "abstain" and s.text() == "", shown
    e = s.add_decision(_ev(shown=["  call   home ", "x"]))
    assert e.kind == "full" and e.committed == "call home" and s.text() == "call home"


def _browser():
    import os
    import shutil

    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        b = shutil.which(name)
        if b:
            return b
    for b in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",  # macOS (GitHub runners have it)
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if os.path.exists(b):
            return b
    return None


def test_page_javascript_in_a_headless_browser():
    """The page script in a real browser (headless Edge or Chrome over the DevTools protocol, driven by Node).

    It renders the four kinds, types nothing for a blank COMMIT, and sends the user's choice, delete,
    correction and the keyboard undo to the server. Skipped without Node 22+ or a Chromium browser, except
    when FIDETYPE_REQUIRE_BROWSER=1 or FIDETYPE_REQUIRE_WCAG_SCAN=1 (the typing-wcag CI job): then a missing
    tool or a browser that does not start fails the test (maturity check beta.ui.keyboard).
    """
    import os
    import shutil
    import subprocess

    required = "1" in (os.environ.get("FIDETYPE_REQUIRE_BROWSER"), os.environ.get("FIDETYPE_REQUIRE_WCAG_SCAN"))

    def unavailable(why):
        if required:
            pytest.fail(f"FIDETYPE_REQUIRE_BROWSER=1 or FIDETYPE_REQUIRE_WCAG_SCAN=1 but {why}")
        pytest.skip(why)

    node, browser = shutil.which("node"), _browser()
    if not node or not browser:
        unavailable("needs node and a Chromium browser (Edge or Chrome)")
    ver = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    if int(ver.split(".")[0] or 0) < 22:
        unavailable(f"needs Node 22 or later (built-in WebSocket), found {ver}")
    s = TypingSession()
    s.add_decision(_ev(shown=["yes please"]))
    s.add_decision(_ev(shown=["turn on the"], complete=False, n_words_committed=3, n_words_top1=4))
    s.add_decision(_ev(action="OFFER", shown=["call my wife", "call my son"]))
    s.add_decision(_ev(shown=["  ", "turn off the alarm"]))  # a blank commit: types nothing
    srv = TypingServer(s, port=0, long_poll_s=0.5).start()
    try:
        script = Path(__file__).resolve().parent / "js" / "typing_page_cdp.mjs"
        r = subprocess.run([node, str(script), browser, srv.url], capture_output=True, text=True, timeout=120)
    finally:
        srv.stop()
    out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {"ok": False, "error": r.stderr}
    if out.get("startup"):
        unavailable(f"the browser did not start here: {out.get('error')}")  # an environment limit, not the page
    assert out["ok"], out.get("error")
    st = out["steps"]
    loaded = st["loaded"]
    assert [c["cls"] for c in loaded["cards"]] == ["card abstain", "card offer", "card prefix", "card full"]
    assert loaded["text"].startswith("yes please turn on the") and "alarm" not in loaded["text"]
    assert "partial" in loaded["text"] and loaded["conn"] == "Connected" and loaded["error"] == ""
    assert "Accept as it is" in loaded["cards"][2]["buttons"] and "1. call my wife" in loaded["cards"][1]["buttons"]
    assert st["chosen"]["text"].endswith("call my wife")
    assert not st["deleted"]["text"].startswith("yes please") and "deleted" in st["deleted"]["cards"][3]["cls"]
    assert st["corrected"]["text"] == "turn on the light call my wife"
    assert st["undone"]["text"] == "yes please turn on the light call my wife"
    assert s.text() == "yes please turn on the light call my wife"
    assert [a["op"] for a in s.actions] == ["accept", "delete", "correct", "restore"]


def test_page_wcag_scan():
    """WCAG 2.2 level AA scan (axe-core, pinned in tests/js/axe) of the page in a headless browser.

    States: empty; full, prefix, offer and abstain shown; the correction form open (also with an error
    message); after accept and delete; phone width; each in light and dark mode. Any violation fails.
    Skipped without Node 22+, a Chromium browser or the installed axe-core, except when
    FIDETYPE_REQUIRE_WCAG_SCAN=1 (the CI job): then a missing tool fails the test.
    """
    import os
    import shutil
    import subprocess

    required = os.environ.get("FIDETYPE_REQUIRE_WCAG_SCAN") == "1"

    def unavailable(why):
        if required:
            pytest.fail(f"FIDETYPE_REQUIRE_WCAG_SCAN=1 but {why}")
        pytest.skip(why)

    node, browser = shutil.which("node"), _browser()
    if not node or not browser:
        unavailable("needs node and a Chromium browser (Edge or Chrome)")
    ver = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    if int(ver.split(".")[0] or 0) < 22:
        unavailable(f"needs Node 22 or later (built-in WebSocket), found {ver}")
    js = Path(__file__).resolve().parent / "js"
    if not (js / "axe" / "node_modules" / "axe-core" / "axe.min.js").exists():
        unavailable("axe-core is not installed (npm ci --ignore-scripts --prefix tests/js/axe)")
    empty = TypingSession()
    full = TypingSession()
    full.set_source(name="replay", status="running", detail="Replaying a test file.")
    full.add_decision(_ev(shown=["yes please"]), reason="p_top1 0.90 is above the commit threshold")
    full.add_decision(_ev(shown=["turn on the"], complete=False, n_words_committed=3, n_words_top1=4))
    full.add_decision(_ev(action="OFFER", shown=["call my wife", "call my son"]))
    full.add_decision(_ev(action="ABSTAIN", shown=["turn off the alarm"]), reason="p_top1 is below the threshold")
    full.set_candidates(["what time is it", "what time it is"])
    servers = [TypingServer(s, port=0, long_poll_s=0.5).start() for s in (empty, full)]
    try:
        r = subprocess.run([node, str(js / "typing_page_axe.mjs"), browser, servers[0].url, servers[1].url],
                           capture_output=True, text=True, timeout=180)
    finally:
        for srv in servers:
            srv.stop()
    out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {"ok": False, "error": r.stderr}
    if out.get("startup") or out.get("missing"):
        unavailable(f"the scan could not start here: {out.get('error')}")
    assert "error" not in out, out["error"]
    assert len(out["states"]) == 11, sorted(out["states"])
    found = {name: st["violations"] for name, st in out["states"].items() if st["violations"]}
    assert out["ok"] and not found, json.dumps(found, indent=1)


def test_page_is_offline_and_accessible():
    html = page_html().decode("utf-8")
    # no external files: every src/href is local or a fragment
    for url in re.findall(r'(?:src|href)="([^"]*)"', html):
        assert url.startswith("#"), url
    assert "https://" not in html and "http://" not in html
    assert 'name="viewport"' in html and 'lang="en"' in html
    assert 'aria-live="polite"' in html and 'role="alert"' in html and 'role="status"' in html
    assert "prefers-color-scheme: dark" in html and "max-width: 30rem" in html


def test_cli(tmp_path, capsys):
    from fidetype.cli import COMMANDS
    from fidetype.typing_ui.__main__ import main

    assert "ui" in COMMANDS
    assert main(["--decisions", str(tmp_path / "missing.jsonl"), "--no-browser"]) == 2
    assert main(["--stream", str(tmp_path / "s.jsonl"), "--no-browser"]) == 2  # needs --guard
    p = tmp_path / "d.jsonl"
    p.write_text(json.dumps(_ev()) + "\n", encoding="utf-8")
    assert main(["--decisions", str(p), "--no-browser", "--port", "0", "--duration", "0.3", "--speed", "0"]) == 0
    assert "typing page: http://127.0.0.1:" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0


def test_demo_feedback_commands_join_scores_from_each_run(tmp_path, monkeypatch, capsys, guard):
    from fidetype.cli import main
    from fidetype.typing_ui import feedback, feedback_join

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(S, "demo_guard", lambda: guard)
    completed = []

    def use_page(url):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            status, body = _req(url + "api/state")
            state = json.loads(body)
            if state["source"]["status"] == "finished":
                break
            time.sleep(0.03)
        else:
            pytest.fail("demo did not finish")
        for entry in state["entries"]:
            status, _ = _req(url + "api/action", {"op": "correct", "id": entry["id"], "text": "generated correction"})
            assert status == 200
        completed.append(len(state["entries"]))

    monkeypatch.setattr("webbrowser.open", use_page)
    args = ["ui", "--port", "0", "--duration", "0", "--speed", "0", "--utterances", "12"]
    assert main(args) == 0 and completed == [12]
    assert list(tmp_path.iterdir()) == []
    # Leave room for the feedback filename itself under the classic Windows path limit.
    name_length = min(249, 248 - len(str(tmp_path))) if os.name == "nt" else 249
    feedback_name = "f" * (name_length - len(".jsonl")) + ".jsonl"
    for _ in range(2):
        assert main([*args, "--save-feedback", feedback_name]) == 0
    assert completed == [12, 12, 12]
    streams = sorted(tmp_path.glob("*.demo.nts.jsonl"))
    stderr = capsys.readouterr().err
    assert len(streams) == 2 and all(str(p) in stderr for p in streams)
    assert all(len(p.name) <= 32 for p in streams)
    assert feedback.main(["export", feedback_name, "--out", "labels.jsonl"]) == 0
    assert feedback_join.main(["labels.jsonl", "--stream", str(streams[0]), "--stream", str(streams[1]),
                               "--out", "joined.jsonl", "--report", "report.json"]) == 0
    report = json.loads(Path("report.json").read_text(encoding="utf-8"))
    assert report["joined_by_key"] == {"hash": 24} and not report["refused"]
    scores = {}
    for path in streams:
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert events[0]["meta"]["fidetype.synthetic"] is True and events[-1]["type"] == "end"
        assert "generated correction" not in path.read_text(encoding="utf-8")
        sid = events[0]["meta"]["stream.id"]
        scores.update({(sid, e["id"]): e["nbest"] for e in events if e["type"] == "hypothesis"})
    assert len(scores) == 24
    assert any(len({c["score"] for c in x}) > 1 for x in scores.values())
    for line in Path("joined.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        ref = row["ref"]["input"]
        assert row["text"] == "generated correction"
        assert row["decoder_input"] == scores.pop((ref["stream_id"], ref["hypothesis_id"]))
    assert not scores


@pytest.mark.parametrize("save,output,warn", [(True, False, True), (True, True, False), (False, False, False)])
def test_live_feedback_warning(tmp_path, monkeypatch, capsys, save, output, warn):
    from fidetype.cli import main

    monkeypatch.chdir(tmp_path)
    page_warnings = []

    def read_warning(url):
        status, body = _req(url + "api/state")
        assert status == 200
        page_warnings.append(json.loads(body)["feedback"].get("warnings", []))

    monkeypatch.setattr("webbrowser.open", read_warning)
    args = ["ui", "--port", "0", "--duration", "0.2"]
    if save:
        args += ["--save-feedback", "live.feedback.jsonl"]
    args += ["--live", "--source", "synthetic", "--utterances", "1", "--speed", "0"]
    if output:
        args += ["--out=live.nts.jsonl"]
    assert main(args) == 0
    stderr = capsys.readouterr().err
    assert ("--out my.nts.jsonl after --live" in stderr) is warn
    assert len(page_warnings) == 1 and any("--out my.nts.jsonl after --live" in w for w in page_warnings[0]) is warn
    assert Path("live.feedback.jsonl").exists() is save
    assert Path("live.nts.jsonl").exists() is output
    assert not list(tmp_path.glob("*.demo.nts.jsonl"))


@pytest.mark.parametrize("save", [False, True])
def test_collector_exporter_to_typing_page(tmp_path, monkeypatch, save):
    pytest.importorskip("websockets.sync.client")
    from fidetype.cli import main
    from fidetype.collector.exporters import StandaloneWebSocketExporter
    from fidetype.typing_ui.feedback import read_records

    monkeypatch.chdir(tmp_path)
    exporter = StandaloneWebSocketExporter("page", lambda message: None, port=0)
    observed = []

    def wait_state(url, ready):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, body = _req(url + "api/state")
            assert status == 200
            state = json.loads(body)
            if ready(state):
                return state
            time.sleep(0.02)
        pytest.fail("Timed out waiting for the collector decisions on the typing page")

    def use_page(url):
        preview = wait_state(url, lambda s: s["candidates"] == ["preview"])
        events = [
            _ev(shown=["first"]),
            _ev(shown=["two words withheld"], n_words_committed=2, n_words_top1=3, complete=False),
            _ev(action="OFFER", shown=["blue", "green"], p_top1=0.55),
            _ev(action="OFFER", shown=["skip this"]),
            _ev(action="ABSTAIN", shown=[]),
        ]
        exporter.export([("generated", dict(event, session="generated", seq=i, utterance=i))
                         for i, event in enumerate(events, 1)])
        before = wait_state(url, lambda s: len(s["entries"]) == 5)
        offer_id = before["entries"][2]["id"]
        assert _req(url + "api/action", {"op": "accept", "id": offer_id, "choice": 1})[0] == 200
        assert _req(url + "api/action", {"op": "delete", "id": before["entries"][3]["id"]})[0] == 200
        assert _req(url + "api/action", {"op": "correct", "id": before["entries"][0]["id"],
                                         "text": "corrected"})[0] == 200
        observed.append((preview, before, _req(url + "api/text")[1].decode().strip()))

    monkeypatch.setattr("webbrowser.open", use_page)
    exporter.start()
    try:
        # Publish before subscription to exercise the collector's retained history.
        exporter.export([("generated", _ev(is_final=False, shown=["preview"]))])
        args = ["ui", "--collector", str(exporter.port), "--port", "0", "--duration", "0"]
        if save:
            args += ["--save-feedback", "feedback.jsonl"]
        assert main(args) == 0
    finally:
        exporter.stop()

    (preview, before, text), = observed
    assert preview["entries"] == [] and preview["text"] == ""
    assert before["source"]["name"] == "collector" and not before["source"]["pausable"]
    assert [e["kind"] for e in before["entries"]] == ["full", "prefix", "offer", "offer", "abstain"]
    assert before["entries"][2]["choices"] == ["blue", "green"] and before["entries"][2]["p_top1"] == 0.55
    assert before["text"] == "first two words" and text == "corrected two words green"
    assert before["feedback"]["saving"] is save
    if save:
        records = list(read_records(tmp_path / "feedback.jsonl", strict=True))
        assert [r["action"] for r in records] == ["none"] * 5 + ["chose_offer", "deleted", "corrected"]
        assert records[-1]["decision"]["session"] == "generated" and records[-1]["final_text"] == "corrected"
    else:
        assert list(tmp_path.iterdir()) == []


def test_collector_cli_default_and_source_selection():
    from fidetype.cli import main
    from fidetype.typing_ui.__main__ import _parser, make_source

    source = make_source(_parser().parse_args(["--collector"]), None)
    assert source.url == "ws://127.0.0.1:8765/decisions"
    assert main(["ui", "--collector", "0"]) == 2
    assert main(["ui", "--collector", "--live"]) == 2
    assert main(["ui", "--collector", "--stream", "generated.jsonl"]) == 2


def test_docs_page_is_linked():
    root = Path(__file__).resolve().parents[1]
    page = root / "docs" / "typing-ui.md"
    if not page.exists():
        pytest.skip("docs not in this checkout")
    assert "typing-ui.md" in (root / "docs" / "README.md").read_text(encoding="utf-8")


# --- the full / prefix mark at the source (TrustGuard, TrustResult, top-level exports) -----------


@pytest.fixture(scope="module")
def sentence_guard():
    """A sentence guard (default commit unit) on the demo's made-up n-best lists."""
    import fidetype.trust as ft

    rng = np.random.default_rng(3)
    texts = [str(rng.choice(S.DEMO_PHRASES)) for _ in range(300)]
    xs = [S.demo_nbest(t, rng) for t in texts]
    nulls = [S._demo_noise(rng) for _ in range(60)]
    return ft.calibrate(xs, texts, null_inputs=nulls, null_trials=60, decoder_name="typing-ui-sentence",
                        modality="emg", confidence="learned")


def test_sentence_guard_commit_event_is_marked_full(sentence_guard):
    rng = np.random.default_rng(5)
    rs = [sentence_guard.decide(S.demo_nbest(str(rng.choice(S.DEMO_PHRASES)), rng)) for _ in range(60)]
    commits = [r for r in rs if r.action == "commit"]
    assert commits, "the sentence guard committed nothing in the sample"
    for r in commits:
        assert r.event["complete"] is True
        assert r.event["n_words_committed"] == len(r.text.split())
        assert r.extent == "full" and not r.is_prefix
    for r in rs:
        if r.action != "commit":
            assert "complete" not in r.event and r.extent is None and not r.is_prefix


def test_trust_result_is_prefix_and_extent(decided):
    _, full = _first(decided, lambda r: r.action == "commit" and r.complete)
    _, pre = _first(decided, lambda r: r.action == "commit" and r.complete is False)
    _, off = _first(decided, lambda r: r.action != "commit")
    assert (full.is_prefix, full.extent) == (False, "full")
    assert (pre.is_prefix, pre.extent) == (True, "prefix")
    assert (off.is_prefix, off.extent) == (False, None)
    for r in (full, pre, off):
        assert r.extent == C.commit_extent(r)


def test_commit_helpers_are_top_level_exports():
    import fidetype

    for name in ("commit_extent", "is_prefix_commit", "mark_complete"):
        assert name in fidetype.__all__
        assert getattr(fidetype, name) is getattr(C, name)


def test_decide_input_ref_replaces_the_input_reference(guard):
    """``TrustGuard.decide(input_ref=...)`` points the decision's ``input`` at the caller's own record."""
    rng = np.random.default_rng(13)
    x = S.demo_nbest(str(rng.choice(S.DEMO_PHRASES)), rng)
    plain = guard.decide(x)
    ref = {"hypothesis_id": "h7", "hypothesis_sha256": "0" * 64, "stream_id": "s1"}
    r = guard.decide(x, input_ref=ref)
    assert r.action == plain.action and r.text == plain.text  # audit data only: the decision does not change
    inp = r.event["input"]
    for k, v in ref.items():
        assert inp[k] == v
    for k, v in (plain.event.get("input") or {}).items():  # keys not in input_ref stay
        if k not in ref:
            assert inp[k] == v
    assert guard.audit_log[-1]["input"] == inp  # the audit record carries the same reference


def test_decide_input_ref_cannot_set_guard_owned_keys(guard):
    """``research_only`` (read by exporters and the AAC bridge to drop research-only data) and ``kind`` stay the guard's."""
    from fidetype.trust.dropin import INPUT_REF_RESERVED

    rng = np.random.default_rng(17)
    x = S.demo_nbest(str(rng.choice(S.DEMO_PHRASES)), rng)
    n = len(guard.audit_log)
    assert {"research_only", "kind"} <= INPUT_REF_RESERVED
    for bad in ({"research_only": False}, {"kind": "frames"}, {"hypothesis_id": "h1", "research_only": True}):
        with pytest.raises(ValueError, match="owns"):
            guard.decide(x, input_ref=bad)
    with pytest.raises(TypeError):
        guard.decide(x, input_ref=[("hypothesis_id", "h1")])
    assert len(guard.audit_log) == n  # refused before any decision: nothing is logged
    # a research_only flag that the decision already has survives an input_ref merge
    from fidetype.trust.dropin import _apply_input_ref

    r = guard.decide(x)
    r.event["input"] = {**r.event["input"], "research_only": True}
    _apply_input_ref(r, {"hypothesis_id": "h9", "stream_id": "s2"})
    assert r.event["input"]["research_only"] is True and r.event["input"]["hypothesis_id"] == "h9"
