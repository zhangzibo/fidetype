"""Generated inputs only. Never open a recording, decoder or keyboard."""
from http.client import HTTPConnection
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
from types import SimpleNamespace
from urllib.parse import urlsplit

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("replay_words", Path(__file__).with_name("replay_words.py"))
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)


def result(action, *texts):
    commit = action == "commit"
    count = len(texts[0].split()) if commit else None
    event = dict(type="trust_decision", is_final=True, complete=commit, n_words_committed=count,
                 action={"commit": "COMMIT", "offer": "OFFER", "withhold": "ABSTAIN"}[action],
                 shown=["private-audit"])
    return SimpleNamespace(action=action, event=event, complete=commit, n_words_committed=count,
                           text=texts[0] if commit else "private-top", choices=texts)


class Generated:
    def __init__(self):
        self.model = SimpleNamespace(
            manifest=SimpleNamespace(input={"bin_s": .02}),
            decode_array=self.decode, guard=self.policy, decide=self.decide)
        self.guard = SimpleNamespace(config_id="generated")
        self.readout = object()
        self.inputs = []
        self.results = iter([
            result("offer", "blue moon", "long blue arc"),
            result("offer", "blue private-null", "long night"),
            result("commit", "small star"), result("withhold", "private-null"),
            result("withhold", "private-hidden"), result("commit", "private-null"),
        ])

    def sessions(self):
        yield [SimpleNamespace(session="private-session", truth="private-reference",
                               x=np.full((n, 3), i + 1, dtype=np.float32))
               for i, n in enumerate((50, 100, 25))]
        pytest.fail("read another session")

    def policy(self, decode_fn, audit_text):
        assert decode_fn is self.readout and audit_text is False
        return self.guard

    def decode(self, signal, *, session):
        self.inputs.append((signal.copy(), session))
        return len(self.inputs)

    def decide(self, stream, *, guard):
        assert guard is self.guard and stream == len(self.inputs)
        return next(self.results)


def test_pairing_visibility_and_binary_contrast():
    replay = Generated()
    rows = page.prepare(replay, 3)
    assert len(replay.inputs) == 6
    for i, item in enumerate(next(replay.sessions())):
        (signal, day), (zero, other) = replay.inputs[i * 2:i * 2 + 2]
        assert day == other == item.session
        assert signal.dtype == zero.dtype == item.x.dtype
        np.testing.assert_array_equal(signal, item.x)
        np.testing.assert_array_equal(zero, np.zeros_like(item.x))
    assert [r["seconds"] for r in rows] == [1, 2, .5]
    assert [r["action"] for r in rows] == ["OFFER", "COMMIT", "ABSTAIN"]
    assert [r["control"] for r in rows] == ["OFFER", "ABSTAIN", "COMMIT"]
    assert [[t["match"] for t in line] for line in rows[0]["choices"]] == [[True, False], [True, False, False]]
    assert rows[1]["choices"] == [[dict(word="small", match=None), dict(word="star", match=None)]]
    assert rows[2]["choices"] == []
    assert b"private-" not in page._document(rows, "test")


@pytest.mark.parametrize("field,value", [
    ("n_words_committed", 1), ("n_words_committed", True), ("n_words_top1", 3),
    ("complete", False), ("is_final", False), ("action", "ABSTAIN"),
])
def test_no_preview_or_partial_text(field, value):
    decision = result("commit", "two tokens")
    decision.event[field] = value
    with pytest.raises(ValueError):
        page._visible(decision)


def test_check_is_aggregate_only(monkeypatch, capsys):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(page.os, "environ", page.os.environ.copy())
    monkeypatch.setitem(sys.modules, "paired_t12", SimpleNamespace(load_replay=lambda root: Generated()))
    monkeypatch.setattr(page, "server", lambda rows: pytest.fail("unexpected listener"))
    page.main(["--check", "--limit", "1"])
    assert json.loads(capsys.readouterr().out) == {"action": {"OFFER": 1}, "control": {"OFFER": 1}}


def test_loopback_route_and_script_escaping(capsys):
    rows = page.prepare(Generated(), 3)
    rows[0]["choices"][0][0]["word"] = "</script><img/src=x>"
    listener, url = page.server(rows)
    target = urlsplit(url)
    assert target.hostname == "127.0.0.1" and len(target.path) > 32
    with listener:
        worker = Thread(target=listener.serve_forever, args=(.01,))
        worker.start()
        try:
            for path, headers in [("/", {}), (target.path + "x", {}), (target.path, {"Host": "other"}),
                                  (target.path, {"Sec-Fetch-Site": "cross-site"}), (target.path, {})]:
                client = HTTPConnection(target.hostname, target.port, timeout=3)
                try:
                    client.request("GET", path, headers=headers)
                    reply = client.getresponse()
                    payload = reply.read()
                    if path == target.path and not headers:
                        assert reply.status == 200 and reply.getheader("Cache-Control") == "no-store"
                        assert reply.getheader("Referrer-Policy") == "no-referrer"
                        assert "default-src 'none'" in reply.getheader("Content-Security-Policy")
                        assert b"<img" not in payload and b"private-" not in payload
                        assert b"\\u003c/script>" in payload
                    else:
                        assert reply.status == 404 and b"blue" not in payload
                finally:
                    client.close()
        finally:
            listener.shutdown()
            worker.join(3)
    assert not worker.is_alive() and capsys.readouterr().err == ""


def test_offline_player_clock_and_word_cards():
    # Drive the actual inline player with a deterministic animation clock.
    html = page._document(page.prepare(Generated(), 3), "test").decode()
    script = html.split('<script nonce="test">')[1].split("</script>")[0]
    data = html.split('id="attempts" nonce="test">')[1].split("</script>")[0]
    harness = r"""
const assert = require("node:assert/strict");
const {script, data} = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
class Element {
  children = [];
  append(x) { this.children.push(x); }
  prepend(x) { this.children.unshift(x); }
  replaceChildren() { this.children = []; }
  remove() {}
}
const ids = {};
const get = id => ids[id] ??= new Element();
get("attempts").textContent = data;
let now = 0, frame, visibility;
require("node:vm").runInNewContext(script, {
  document: {getElementById:get, createElement:()=>new Element(), hidden:true,
             addEventListener:(name, fn)=>visibility=fn},
  window:{history:{replaceState(){}}}, performance:{now:()=>now},
  requestAnimationFrame:fn=>frame=fn, cancelAnimationFrame:()=>frame=null,
});
const cards = () => get("history").children;
const advance = ms => { now += ms; if (frame) frame(); };
get("play").onclick(); advance(999);
assert.equal(cards().length, 0);
get("play").onclick(); advance(5000); assert.equal(cards().length, 0);
get("play").onclick(); advance(1);
assert.equal(cards().length, 1);
const texts = node => [node.textContent, ...node.children.flatMap(texts)];
assert.equal(texts(cards()[0]).filter(t=>t === "? OFFER").length, 5);
assert.equal(texts(cards()[0]).filter(t=>t === "Zero match").length, 2);
get("rate").value = "2"; get("rate").onchange(); advance(999);
assert.equal(cards().length, 1); advance(1);
assert.equal(texts(cards()[0]).filter(t=>t === "✓ COMMIT").length, 2);
visibility(); advance(1000); assert.equal(cards().length, 2);
get("play").onclick(); advance(250);
assert.equal(cards().length, 3);
assert.equal(cards()[0].className, "ABSTAIN");
assert.ok(texts(cards()[0]).includes("No words released."));
assert.equal(get("play").textContent, "Play again");
get("reset").onclick(); assert.equal(cards().length, 0);
"""
    subprocess.run(["node", "-e", harness], input=json.dumps(dict(script=script, data=data)),
                   check=True, text=True, timeout=10)
