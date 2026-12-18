"""Pointer dwell and decoder scores on the real local typing page with generated decisions."""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager

import pytest

from fidetype.typing_ui.server import TypingServer
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.sources import DecisionLogSource
from test_typing_ui import _browser, _ev


def wait_for(check, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.03)
    pytest.fail("Timed out waiting for " + str(check))


@contextmanager
def headless_page(tmp_path, url, *, init_script=None):
    ws = pytest.importorskip("websockets.sync.client")
    browser = _browser()
    if not browser:
        if os.environ.get("FIDETYPE_REQUIRE_BROWSER") == "1":
            pytest.fail("A Chromium browser is required")
        pytest.skip("needs headless Chromium")
    args = [browser, "--headless=new", "--disable-gpu", "--disable-background-networking",
            "--no-first-run", "--no-default-browser-check", "--disable-sync",
            "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1,EXCLUDE localhost",
            "--remote-debugging-port=0", f"--user-data-dir={tmp_path}"]
    if sys.platform.startswith("linux"):
        args.append("--no-sandbox")
    proc = subprocess.Popen([*args, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = tmp_path / "DevToolsActivePort"

        def browser_endpoint():
            if proc.poll() is not None:
                pytest.fail("Headless browser exited before opening its debugging port")
            try:
                port, path = port_file.read_text().splitlines()[:2]
            except (OSError, ValueError):
                return None
            if port.isdigit() and path.startswith("/devtools/browser/"):
                return f"ws://127.0.0.1:{port}{path}"

        # The debugging port can appear before the requested blank tab.
        startup = time.monotonic() + 30
        endpoint = wait_for(browser_endpoint, timeout=30)
        with ws.connect(endpoint, proxy=None, open_timeout=max(0, startup - time.monotonic())) as client:
            session = None
            loaded = set()
            request_id = 0

            def receive(deadline):
                reply = json.loads(client.recv(timeout=max(0, deadline - time.monotonic())))
                if reply.get("sessionId") == session and reply.get("method") == "Page.lifecycleEvent":
                    event = reply["params"]
                    if event["name"] == "load":
                        loaded.add(event["loaderId"])
                return reply

            def command(method, **params):
                nonlocal request_id
                request_id += 1
                msg = {"id": request_id, "method": method, "params": params}
                if session is not None:
                    msg["sessionId"] = session
                client.send(json.dumps(msg))
                deadline = startup if startup is not None else time.monotonic() + 5
                while True:
                    reply = receive(deadline)
                    if reply.get("id") == request_id:
                        assert "error" not in reply, reply
                        return reply["result"]

            # Wait for the tab we launched instead of starting a second renderer
            # while the first is still initializing. Keep one startup deadline.
            def blank_tab():
                targets = command("Target.getTargets")["targetInfos"]
                return next((t["targetId"] for t in targets
                             if t["type"] == "page" and t["url"] == "about:blank"), None)

            target = wait_for(blank_tab, timeout=max(0, startup - time.monotonic()))
            session = command("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
            command("Page.enable")
            command("Page.setLifecycleEventsEnabled", enabled=True)
            if init_script is not None:
                command("Page.addScriptToEvaluateOnNewDocument", source=init_script)
            nav = command("Page.navigate", url=url)
            assert "errorText" not in nav, nav
            # The load event may arrive before the navigate reply. Ignore the
            # initial blank document and any other loader on the same target.
            while nav["loaderId"] not in loaded:
                receive(startup)
            startup = None
            yield command
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def test_startup_uses_the_requested_blank_tab(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock

    ws = pytest.importorskip("websockets.sync.client")
    monkeypatch.setattr(sys.modules[__name__], "_browser", lambda: "generated")
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    (tmp_path / "DevToolsActivePort").write_text("1234\n/devtools/browser/generated\n")
    client = Mock()
    monkeypatch.setattr(ws, "connect", lambda *args, **kwargs: nullcontext(client))
    targets = iter([[{"type": "worker", "url": "about:blank", "targetId": "worker"}],
                    [{"type": "page", "url": "about:blank", "targetId": "initial"}]])
    replies = []

    def send(raw):
        msg = json.loads(raw)
        method = msg["method"]
        result = {}
        if method == "Target.getTargets":
            result = {"targetInfos": next(targets)}
        elif method == "Target.attachToTarget":
            assert msg["params"]["targetId"] == "initial"
            result = {"sessionId": "session"}
        elif method == "Page.navigate":
            result = {"loaderId": "new"}
            replies.append({"sessionId": "session", "method": "Page.lifecycleEvent",
                            "params": {"name": "load", "loaderId": "new"}})
        else:
            assert method in ("Page.enable", "Page.setLifecycleEventsEnabled")
        replies.append({"id": msg["id"], "result": result})

    client.send.side_effect = send
    client.recv.side_effect = lambda timeout: json.dumps(replies.pop(0))
    with headless_page(tmp_path, "http://127.0.0.1:1234"):
        assert not replies
    process.terminate.assert_called_once()


def test_pointer_dwell_and_decoder_scores_in_headless_browser(tmp_path):
    session = TypingSession()
    session.add_decision(_ev(action="ABSTAIN", shown=["WITHHELD_SENTINEL"], p_top1=None))
    session.add_decision(_ev(shown=["generated"], p_top1=0))
    session.add_decision(_ev(action="OFFER", shown=["one", "two"], p_top1=0.625))
    decision_file = tmp_path / "generated.jsonl"
    decision_file.touch()
    server = TypingServer(session, DecisionLogSource(decision_file, follow=True), port=0, long_poll_s=0.25).start()
    try:
        with headless_page(tmp_path, server.url) as command:
            command("Page.bringToFront")
            command("Emulation.setDeviceMetricsOverride", width=1024, height=3000, deviceScaleFactor=1, mobile=False)
            def js(expression):
                reply = command("Runtime.evaluate", expression=expression, returnByValue=True)
                assert "exceptionDetails" not in reply, reply
                return reply["result"].get("value")

            def move(x, y):
                command("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)

            def point_at(selector):
                xy = js(f"""(() => {{
                    const target = document.querySelector({json.dumps(selector)});
                    target.scrollIntoView({{block:'center'}});
                    const box = target.getBoundingClientRect();
                    return [box.x + box.width / 2, box.y + box.height / 2];
                }})()""")
                move(*xy)
                return xy

            wait_for(lambda: js("document.querySelectorAll('.decoder-score').length === 3"))
            assert js("[...document.querySelectorAll('.decoder-score')].map(e=>e.textContent)") == [
                "Decoder score (top choice) 0.625", "Decoder score (top choice) 0",
                "Decoder score (top choice) unavailable"]
            assert not js("document.body.textContent.includes('WITHHELD_SENTINEL')")
            assert js("document.querySelector('#dwell').getAttribute('aria-pressed')") == "false"
            choice = '[data-focus="choice-2-1"]'
            point_at(choice)
            time.sleep(1.15)
            assert session.text() == "generated" and not session.actions

            # Enable with the keyboard. Move away before the first dwell completes.
            js("document.getElementById('dwell').focus()")
            command("Input.dispatchKeyEvent", type="keyDown", key=" ", code="Space", windowsVirtualKeyCode=32, text=" ")
            command("Input.dispatchKeyEvent", type="keyUp", key=" ", code="Space", windowsVirtualKeyCode=32)
            assert js("document.querySelector('#dwell').getAttribute('aria-pressed')") == "true"
            point_at("#pause")
            wait_for(lambda: js("document.querySelector('#pause').classList.contains('dwell-pending')"))
            session.set_candidates(["fixture update"])
            wait_for(lambda: session.paused)
            wait_for(lambda: js("document.querySelector('#pause').textContent === 'Resume'"))
            move(1, 1)
            point_at("#pause")
            wait_for(lambda: js("document.querySelector('#pause').classList.contains('dwell-pending')"))
            session.set_paused(False)  # The pending Resume is now a different action at the same position.
            time.sleep(1.15)
            assert not session.paused
            move(1, 1)
            point_at(choice)
            wait_for(lambda: js("!!document.querySelector('.dwell-pending')"))
            time.sleep(0.2)
            move(1, 1)
            time.sleep(1.1)
            assert not session.actions

            # Replace the pending action with a different card under the pointer.
            x, y = point_at(choice)
            wait_for(lambda: js("!!document.querySelector('.dwell-pending')"))
            session.add_decision(_ev(action="OFFER", shown=["red", "blue"]))
            wait_for(lambda: js("!!document.querySelector('#card-3')"))
            move(x + 1, y)
            time.sleep(1.15)
            assert not session.actions

            # An unrelated refresh may rebuild the same card. Activate it once, after the full interval.
            move(1, 1)
            start = time.monotonic()
            x, y = point_at('[data-focus="choice-3-1"]')
            wait_for(lambda: js("!!document.querySelector('.dwell-pending')"))
            session.set_source(detail="Fixture active")
            wait_for(lambda: session.text() == "generated blue")
            assert time.monotonic() - start >= 0.95
            move(x + 1, y)
            time.sleep(1.15)
            assert [a["op"] for a in session.actions] == ["accept"]
            # A native click while the timer is armed must act only once.
            move(1, 1)
            x, y = point_at('[data-focus="undo-3"]')
            for kind in ("mousePressed", "mouseReleased"):
                command("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
            wait_for(lambda: session.text() == "generated")
            time.sleep(1.15)
            assert [a["op"] for a in session.actions] == ["accept", "restore"]
            point_at("#dwell")
            wait_for(lambda: js("document.querySelector('#dwell').getAttribute('aria-pressed')") == "false")
            point_at('[data-focus="choice-3-1"]')
            time.sleep(1.15)
            assert session.text() == "generated"
    finally:
        server.stop()
