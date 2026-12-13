"""Pointer dwell and decoder scores on the real local typing page with generated decisions."""

import json
import os
import subprocess
import sys
import time
import urllib.request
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
def headless_page(tmp_path, url):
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
    proc = subprocess.Popen([*args, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = tmp_path / "DevToolsActivePort"

        def port_number():
            if proc.poll() is not None:
                pytest.fail("Headless browser exited before opening its debugging port")
            try:
                return port_file.read_text().splitlines()[0]
            except (OSError, IndexError):
                return None

        # A cold Chromium process can take longer to start on a shared CI runner.
        port = wait_for(port_number, timeout=30)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
            target = next(t for t in json.load(response) if t["type"] == "page")
        with ws.connect(target["webSocketDebuggerUrl"]) as client:
            def command(method, **params):
                client.send(json.dumps({"id": 1, "method": method, "params": params}))
                while True:
                    reply = json.loads(client.recv(timeout=5))
                    if reply.get("id") == 1:
                        assert "error" not in reply, reply
                        return reply["result"]

            yield command
    finally:
        proc.terminate()
        proc.wait(timeout=10)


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
