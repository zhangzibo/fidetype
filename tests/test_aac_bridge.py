"""AAC bridge: only committed text reaches the AAC app (fidetype.aac_bridge, docs/aac-bridge.md).

CPU only, loopback HTTP. These tests use the bridge's default output.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from fidetype.aac_bridge import (AACServer, BridgeState, DecisionFileSource, DecisionsWebSocketSource, RemoteRefused,
                                 committed_segment)
from fidetype.aac_bridge.__main__ import main as bridge_main

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def td(action: str = "COMMIT", text: str | None = "yes please", is_final: object = True, **kw: object) -> dict:
    ev: dict = {"type": "trust_decision", "action": action, "is_final": is_final}
    if is_final is None:
        del ev["is_final"]
    if text is not None:
        ev["shown"] = [text] if isinstance(text, str) else text
    ev.update(kw)
    return ev


FULL = td(text="yes please", complete=True, n_words_committed=2, n_words_top1=2)
PREFIX = td(text="i need", complete=False, n_words_committed=2, n_words_top1=4, commit_unit="prefix")
OFFER = td("OFFER", text=["more water please", "open the window"])
OFFER_WORDS = td("OFFER_WORDS", text=["more", "water"])
ASK = td("ASK", text=["yes", "no"])
ABSTAIN = td("ABSTAIN", text=None)
PREVIEW = td(text="call my sister", is_final=False, complete=True)

#: A log with every kind of decision; only FULL, PREFIX and the last full commit go out.
MIXED = [PREVIEW, FULL, OFFER, PREFIX, ABSTAIN, OFFER_WORDS, ASK,
         td(text="good morning", complete=True), {"type": "intent_decision", "action": "COMMIT", "is_final": True}]
EXPECTED = [("yes please", False), ("i need", True), ("good morning", False)]


def wait_for(cond, timeout: float = 10.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return cond()


def request(server: AACServer, path: str, method: str = "GET", headers: dict | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    try:
        conn.request(method, path, headers=headers or {})
        r = conn.getresponse()
        body = r.read()
        return r.status, dict(r.getheaders()), (json.loads(body) if body else None)
    finally:
        conn.close()


class FakeAACApp:
    """Polls the bridge like an AAC app (``/segments?after=N``) and keeps every text it receives."""

    def __init__(self, server: AACServer) -> None:
        self.server = server
        self.after = 0
        self.received: list[tuple[str, bool]] = []
        self.shown: list[str] = []

    def poll(self, wait: float = 0.2) -> None:
        status, _, body = request(self.server, f"/segments?after={self.after}&wait={wait}")
        assert status == 200
        for s in body["segments"]:
            self.received.append((s["text"], s["partial"]))
            self.shown.append(s["shown"])
            self.after = s["seq"]


@pytest.fixture
def served():
    state = BridgeState()
    server = AACServer(state, port=0).start()
    yield state, server
    server.stop()


# ---------------------------------------------------------------------------
# the filter
# ---------------------------------------------------------------------------


def test_full_and_prefix_commits_give_segments():
    s = committed_segment(FULL)
    assert (s.text, s.partial, s.n_words) == ("yes please", False, 2)
    p = committed_segment(PREFIX)
    assert (p.text, p.partial, p.n_words, p.n_words_top1) == ("i need", True, 2, 4)
    assert p.shown() == "i need …" and s.shown() == "yes please"


@pytest.mark.parametrize("ev", [OFFER, OFFER_WORDS, ASK, ABSTAIN, PREVIEW, td(is_final=None), td(is_final="true"),
                                td(text="   "), td(text=[]), td(text=[3]), td(profile="intent"),
                                td(n_words_committed=0), {"type": "intent_decision", "action": "COMMIT"},
                                "COMMIT yes", None, [FULL]])
def test_nothing_but_a_final_text_commit_gives_a_segment(ev):
    assert committed_segment(ev) is None


def test_never_more_words_than_committed():
    # a malformed producer: shown[0] longer than the committed count -> cut, and marked partial
    s = committed_segment(td(text="i need more water", complete=True, n_words_committed=2, n_words_top1=4))
    assert (s.text, s.partial) == ("i need", True)


def test_unclear_mark_is_read_as_partial():
    assert committed_segment(td(text="i need", complete="yes")).partial is True
    assert committed_segment(td(text="i need", commit_unit="prefix")).partial is True  # no counts: may be partial
    assert committed_segment(td(text="i need")).partial is False  # an old log: a full commit


def test_research_only_gate():
    st = BridgeState(refuse_research_only=True)
    assert st.offer(td(input={"research_only": True})) is None
    assert st.offer(td(input={"research_only": False})) is not None
    assert st.offer(td()) is not None  # unknown licence passes by default
    st2 = BridgeState(refuse_research_only=True, unknown_licence="refuse")
    assert st2.offer(td()) is None
    assert st.counts["research_only_refused"] == 1 and st2.counts["licence_unknown_refused"] == 1


def test_a_partial_segment_is_never_completed():
    st = BridgeState()
    st.offer(PREFIX)
    st.offer(td(text="more water", complete=True))
    segs = st.since(0)["segments"]
    assert [(s["text"], s["partial"]) for s in segs] == [("i need", True), ("more water", False)]
    assert st.latest()["text"] == "more water"


# ---------------------------------------------------------------------------
# fake AAC app over HTTP
# ---------------------------------------------------------------------------


def test_fake_aac_app_receives_exactly_the_committed_text(tmp_path, served):
    state, server = served
    log = tmp_path / "run.decisions.jsonl"
    log.write_text("".join(json.dumps(e) + "\n" for e in MIXED) + "not json\n", encoding="utf-8")
    app = FakeAACApp(server)
    app.poll(0)
    assert app.received == []
    assert request(server, "/text")[2] == {"schema": "fidetype.aac-bridge/0.1", "seq": 0, "text": "",
                                           "partial": False, "shown": "", "n_words": 0}
    DecisionFileSource(log).run(state, threading.Event())
    app.poll(0)
    assert app.received == EXPECTED
    assert app.shown == ["yes please", "i need …", "good morning"]
    for leaked in ("call my sister", "more water please", "open the window", "more", "yes", "no"):
        assert leaked not in {t for t, _ in app.received}
    latest = request(server, "/text")[2]
    assert (latest["text"], latest["partial"], latest["seq"]) == ("good morning", False, 3)
    h = request(server, "/healthz")[2]
    assert h["counts"]["sent_full"] == 2 and h["counts"]["sent_partial"] == 1
    assert h["counts"]["not_committed"] == 5 and h["counts"]["bad_input"] == 1
    assert "good morning" not in json.dumps(h)  # no text in the health answer


def test_nothing_is_sent_for_offers_and_abstentions(tmp_path, served):
    state, server = served
    log = tmp_path / "d.jsonl"
    log.write_text("".join(json.dumps(e) + "\n" for e in [OFFER, ABSTAIN, ASK, OFFER_WORDS, PREVIEW] * 3),
                   encoding="utf-8")
    DecisionFileSource(log).run(state, threading.Event())
    app = FakeAACApp(server)
    app.poll(0)
    assert app.received == [] and request(server, "/text")[2]["text"] == ""


def test_grid_history_from_decision_file(tmp_path):
    state = BridgeState(refuse_research_only=True)
    server = AACServer(state, port=0).start()
    origin = {"Origin": "https://grid.asterics.eu"}
    try:
        status, _, empty = request(server, "/history", headers=origin)
        assert status == 200 and empty["shown"] == "" and empty["seq"] == 0
        events = [td(text="oldest", complete=True), FULL, *MIXED,
                  td(text="this far extra", n_words_committed=2, complete=True),
                  td(text="private", complete=True, input={"research_only": True}),
                  td(text="withheld", n_words_committed="2")]
        path = tmp_path / "generated.decisions.jsonl"
        path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
        DecisionFileSource(path).run(state, threading.Event())
        status, headers, history = request(server, "/history", headers=origin)
        assert status == 200 and headers["Access-Control-Allow-Origin"] == origin["Origin"]
        assert history["seq"] == 6
        assert history["shown"] == "yes please • yes please • i need … • good morning • this far …"
        assert request(server, "/history", headers=origin)[2] == history
        latest = request(server, "/text")[2]
        assert latest["text"] == "this far" and latest["shown"] == "this far …" and latest["partial"] is True
        assert request(server, "/history", headers={"Origin": "https://example.invalid"})[0] == 403
    finally:
        server.stop()


def test_follow_mode_sends_new_commits_as_they_arrive(tmp_path, served):
    state, server = served
    log = tmp_path / "live.decisions.jsonl"
    log.write_text(json.dumps(FULL) + "\n", encoding="utf-8")
    stop = threading.Event()
    src = DecisionFileSource(log, follow=True, new_only=True, poll_s=0.02)
    th = threading.Thread(target=src.run, args=(state, stop), daemon=True)
    th.start()
    try:
        assert wait_for(lambda: state.source_status == "following")
        app = FakeAACApp(server)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(OFFER) + "\n" + json.dumps(PREFIX))  # the last line has no newline yet
            fh.flush()
            time.sleep(0.2)
            app.poll(0)
            assert app.received == []  # new_only skipped FULL; an unfinished line is not read
            fh.write("\n")
        assert wait_for(lambda: state.seq == 1)
        app.poll(0)
        assert app.received == [("i need", True)]
    finally:
        stop.set()
        th.join(5)


# ---------------------------------------------------------------------------
# WebSocket source: reconnect, resume, duplicates, gaps, server restart
# ---------------------------------------------------------------------------


class ScriptedDecisionsServer:
    """A fake ``/decisions`` server: each connection runs the next script ``(welcome, messages, close)``."""

    def __init__(self, scripts: list) -> None:
        from websockets.sync.server import serve

        from fidetype.adapters import ws as W

        self.scripts = list(scripts)
        self.subscribes: list[dict] = []
        self._server = serve(self._handler, "127.0.0.1", 0, subprotocols=[W.SUBPROTOCOL])
        self.port = self._server.socket.getsockname()[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def _handler(self, conn) -> None:
        req = json.loads(conn.recv(timeout=5))
        self.subscribes.append(req)
        welcome, messages, close = self.scripts.pop(0) if self.scripts else ({"seq": 0}, [], False)
        conn.send(json.dumps({"type": "ws_welcome", "binding": "nts-ws/0.1", "role": "decisions", **welcome}))
        for m in messages:
            conn.send(json.dumps(m))
        if close:
            conn.close()
        else:
            try:
                conn.recv(timeout=30)
            except Exception:  # noqa: BLE001 - client went away
                pass

    def stop(self) -> None:
        self._server.shutdown()
        self._thread.join(5)


def seq(ev: dict, n: int) -> dict:
    return {**ev, "ws_seq": n}


def run_ws(state: BridgeState, src: DecisionsWebSocketSource):
    stop = threading.Event()
    th = threading.Thread(target=src.run, args=(state, stop), daemon=True)
    th.start()
    return stop, th


def test_ws_reconnects_and_resumes_without_duplicates():
    pytest.importorskip("websockets")
    srv = ScriptedDecisionsServer([
        ({"seq": 2}, [seq(FULL, 1), seq(OFFER, 2)], True),                    # connection lost after 2
        ({"seq": 4}, [seq(OFFER, 2), seq(PREFIX, 3), seq(ABSTAIN, 4)], False),  # 2 again (duplicate)
    ])
    state = BridgeState()
    src = DecisionsWebSocketSource(f"ws://127.0.0.1:{srv.port}/decisions", backoff_s=(0.05, 0.2))
    stop, th = run_ws(state, src)
    try:
        assert wait_for(lambda: state.counts["decisions"] >= 4)
        assert [s.text for s in state.segments] == ["yes please", "i need"]
        assert [s.partial for s in state.segments] == [False, True]
        assert srv.subscribes[0]["from_seq"] == 1 and srv.subscribes[1]["from_seq"] == 3
        assert src.connects == 2 and src.duplicates == 1
    finally:
        stop.set()
        th.join(5)
        srv.stop()


def test_ws_gap_asks_again_from_the_missing_decision():
    pytest.importorskip("websockets")
    srv = ScriptedDecisionsServer([
        ({"seq": 3}, [seq(FULL, 1), seq(PREFIX, 3)], False),   # 2 is missing
        ({"seq": 3}, [seq(OFFER, 2), seq(PREFIX, 3)], False),
    ])
    state = BridgeState()
    src = DecisionsWebSocketSource(f"ws://127.0.0.1:{srv.port}/decisions", backoff_s=(0.05, 0.2))
    stop, th = run_ws(state, src)
    try:
        assert wait_for(lambda: state.counts["decisions"] >= 3)
        assert srv.subscribes[1]["from_seq"] == 2
        assert [(s.text, s.partial) for s in state.segments] == [("yes please", False), ("i need", True)]
    finally:
        stop.set()
        th.join(5)
        srv.stop()


def test_ws_server_restart_reads_the_new_run():
    pytest.importorskip("websockets")
    srv = ScriptedDecisionsServer([
        ({"seq": 2}, [seq(FULL, 1), seq(PREFIX, 2)], True),
        ({"seq": 1}, [], False),                                              # restarted: seq 1 < 2
        ({"seq": 1}, [seq(td(text="good morning", complete=True), 1)], False),
    ])
    state = BridgeState()
    src = DecisionsWebSocketSource(f"ws://127.0.0.1:{srv.port}/decisions", backoff_s=(0.05, 0.2))
    stop, th = run_ws(state, src)
    try:
        assert wait_for(lambda: state.seq == 3)
        assert [s.text for s in state.segments] == ["yes please", "i need", "good morning"]
        assert [r.get("from_seq") for r in srv.subscribes] == [1, 3, 1] and src.restarts == 1
    finally:
        stop.set()
        th.join(5)
        srv.stop()


def test_ws_with_the_collector_decisions_server():
    pytest.importorskip("websockets")
    from fidetype.collector.exporters import StandaloneWebSocketExporter

    exp = StandaloneWebSocketExporter("ws", lambda m: None, port=0)
    exp.start()
    try:
        for ev in MIXED:
            if ev.get("type") == "trust_decision":
                exp.hub.publish(ev)
        state = BridgeState()
        src = DecisionsWebSocketSource(f"ws://127.0.0.1:{exp.port}/decisions", backoff_s=(0.05, 0.2))
        stop, th = run_ws(state, src)
        try:
            assert wait_for(lambda: state.counts["decisions"] == 8)
            assert [(s.text, s.partial) for s in state.segments] == EXPECTED
        finally:
            stop.set()
            th.join(5)
    finally:
        exp.stop()


# ---------------------------------------------------------------------------
# local only by default
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.20", "example.org"])
def test_server_refuses_non_loopback_by_default(host):
    with pytest.raises(RemoteRefused):
        AACServer(BridgeState(), host=host, port=0)


def test_ws_source_refuses_non_loopback_by_default():
    with pytest.raises(RemoteRefused):
        DecisionsWebSocketSource("ws://192.168.1.20:8766/decisions")
    DecisionsWebSocketSource("ws://192.168.1.20:8766/decisions", allow_remote=True)  # explicit opt-in: accepted
    DecisionsWebSocketSource("ws://localhost:8766/decisions")
    with pytest.raises(ValueError):
        DecisionsWebSocketSource("http://127.0.0.1:8766/decisions")


def test_cli_refuses_non_loopback(tmp_path, capsys):
    log = tmp_path / "d.jsonl"
    log.write_text("", encoding="utf-8")
    assert bridge_main(["--decisions", str(log), "--host", "0.0.0.0", "--port", "0"]) == 2
    assert bridge_main(["--ws", "ws://10.1.2.3:8766/decisions", "--port", "0"]) == 2
    assert "refused" in capsys.readouterr().err


def test_remote_configuration_requires_both_token_and_tls(tmp_path, monkeypatch):
    args = ["--decisions", str(tmp_path / "generated.jsonl"), "--allow-remote", "--port", "0"]
    assert bridge_main(args) == 2
    name = "FIDETYPE_TEST_AAC_READER"
    monkeypatch.delenv(name, raising=False)
    assert bridge_main([*args, "--serve-token-env", name]) == 2
    monkeypatch.setenv(name, secrets.token_urlsafe())
    assert bridge_main([*args, "--serve-token-env", name]) == 2
    with pytest.raises(ValueError, match="bearer token"):
        AACServer(BridgeState(), host="0.0.0.0", allow_remote=True)


def test_authenticated_second_device_cli_on_loopback(tmp_path):
    openssl = shutil.which("openssl")
    if not openssl:
        pytest.skip("OpenSSL CLI required to make a temporary loopback test certificate")
    cert, key = tmp_path / "test-cert.pem", tmp_path / "test-key.pem"
    subprocess.run([openssl, "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    ctx = ssl.create_default_context(cafile=str(cert))
    decisions = tmp_path / "generated.jsonl"
    decisions.write_text("\n".join(json.dumps(ev) for ev in MIXED) + "\n", encoding="utf-8")
    token, wrong = secrets.token_urlsafe(), secrets.token_urlsafe()
    auth = {"Authorization": "Bearer " + token}
    log = tmp_path / "cli.log"
    with log.open("wb") as output:
        proc = subprocess.Popen([sys.executable, "-I", "-B", "-m", "fidetype", "aac-bridge",
                                 "--decisions", str(decisions), "--allow-remote", "--port", "0",
                                 "--serve-token-env", "FIDETYPE_TEST_AAC_READER", "--tls-cert", str(cert),
                                 "--tls-key", str(key)], env={**os.environ, "FIDETYPE_TEST_AAC_READER": token},
                                stdout=output, stderr=output)
        try:
            def started():
                return proc.poll() is not None or b"still serving" in log.read_bytes()

            assert wait_for(started, timeout=60) and proc.poll() is None
            match = re.search(rb"serving https://127\.0\.0\.1:(\d+)/text", log.read_bytes())
            assert match
            port = int(match[1])

            def read(path, headers=None, method="GET"):
                conn = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=3)
                try:
                    conn.request(method, path, headers=headers or {})
                    response = conn.getresponse()
                    return response.status, dict(response.getheaders()), response.read()
                finally:
                    conn.close()

            for path in ("/text", "/history", "/segments", "/healthz"):
                for headers in ({}, {"Authorization": "Bearer " + wrong}):
                    status, reply, body = read(path, headers)
                    assert status == 401 and reply["WWW-Authenticate"] == "Bearer"
                    assert json.loads(body) == {"error": "bearer token required"}
            assert read("/text", method="HEAD")[0] == 401
            assert read("/text", {**auth, "Host": "unlisted.invalid"})[0] == 403
            assert read("/text", {**auth, "Origin": "https://unlisted.invalid"})[0] == 403
            origin = {"Origin": "https://grid.asterics.eu"}
            status, reply, body = read("/text", {**origin, "Access-Control-Request-Method": "GET",
                                                "Access-Control-Request-Headers": "Authorization"}, "OPTIONS")
            assert status == 204 and not body and "Authorization" in reply["Access-Control-Allow-Headers"]
            status, reply, body = read("/segments", {**auth, **origin})
            assert status == 200 and reply["Access-Control-Allow-Origin"] == origin["Origin"]
            assert [(s["text"], s["partial"]) for s in json.loads(body)["segments"]] == EXPECTED
        finally:
            proc.terminate()
            proc.wait(timeout=10)
    assert token.encode() not in log.read_bytes() and wrong.encode() not in log.read_bytes()


def test_host_and_origin_checks(served):
    state, server = served
    state.offer(FULL)
    assert request(server, "/text", headers={"Host": "evil.example"})[0] == 403  # DNS rebinding
    assert request(server, "/text", headers={"Origin": "https://evil.example"})[0] == 403
    status, headers, body = request(server, "/text", headers={"Origin": "https://grid.asterics.eu"})
    assert status == 200 and headers["Access-Control-Allow-Origin"] == "https://grid.asterics.eu"
    assert body["text"] == "yes please"
    status, headers, _ = request(server, "/text", "OPTIONS", {
        "Origin": "https://grid.asterics.eu", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Private-Network": "true"})
    assert status == 204 and headers["Access-Control-Allow-Private-Network"] == "true"
    assert request(server, "/text", "OPTIONS", {"Origin": "https://evil.example"})[0] == 403
    assert request(server, "/text", "POST")[0] == 405  # read-only
    assert request(server, "/nope")[0] == 404
    assert request(server, "/segments?after=x")[0] == 400


def test_allow_origin_option():
    server = AACServer(BridgeState(), port=0, origins=["http://localhost:9095/"]).start()
    try:
        assert request(server, "/text", headers={"Origin": "http://localhost:9095"})[0] == 200
        assert request(server, "/text", headers={"Origin": "https://grid.asterics.eu"})[0] == 403
    finally:
        server.stop()


# ---------------------------------------------------------------------------
# one command: replay -> trust guard -> bridge process -> fake AAC app
# ---------------------------------------------------------------------------


def test_demo_end_to_end_in_separate_processes():
    env = {**os.environ, "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1"}
    r = subprocess.run([sys.executable, str(ROOT / "examples" / "aac-bridge" / "demo.py"), "--check",
                        "--interval", "0", "--utterances", "15", "--port", "0"],
                       capture_output=True, text=True, timeout=240, env=env, cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS" in r.stdout and "not sent" in r.stdout and "partial" in r.stdout
