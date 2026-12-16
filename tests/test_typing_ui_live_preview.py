"""Open-segment guesses from the synthetic live decoder on the local typing page."""

import json
import threading
from contextlib import closing

from fidetype.live.sources import Chunk, SyntheticSource
from fidetype.typing_ui.feedback import FeedbackWriter
from fidetype.typing_ui.server import TypingServer
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.sources import LiveSource
from test_typing_ui_dwell import headless_page, wait_for


def _evaluate(command, expression):
    result = command("Runtime.evaluate", expression=expression, returnByValue=True)
    assert "exceptionDetails" not in result, result
    return result["result"].get("value")


def test_live_guesses_on_page_before_final_decision(tmp_path, monkeypatch):
    ready = threading.Event()
    start = SyntheticSource.start

    def start_after_browser(source):
        # Browser startup alone can take 30 s. The page checks bound setup
        # and the finally block releases this thread even on setup failure.
        ready.wait()
        start(source)

    monkeypatch.setattr(SyntheticSource, "start", start_after_browser)
    feedback = tmp_path / "actions.jsonl"
    frames = tmp_path / "frames.jsonl"
    source = LiveSource(["--source", "synthetic", "--seed", "7", "--utterances", "1",
                         "--speed", "1", "--out", str(frames)])
    with closing(FeedbackWriter(feedback)) as writer:
        session = TypingSession(feedback=writer)
        server = TypingServer(session, source, port=0, long_poll_s=0.1).start()
        try:
            with headless_page(tmp_path / "browser", server.url) as command:
                def js(expression):
                    return _evaluate(command, expression)

                wait_for(lambda: js("document.querySelector('#conn')?.textContent === 'Connected'"))
                js("""
                    window.guesses = []; window.updates = []; window.spoken = [];
                    speechSynthesis.speak = u => spoken.push(u.text);
                    new MutationObserver(() => {
                        const item = document.querySelector('#cand-list li[aria-label]');
                        if (item && guesses.at(-1) !== item.textContent) guesses.push(item.textContent);
                    }).observe(document.querySelector('#cand-list'), {childList:true});
                    new MutationObserver(() => {
                        const msg = document.querySelector('#live-guess').textContent;
                        if (msg) updates.push([performance.now(), msg]);
                    }).observe(document.querySelector('#live-guess'), {childList:true});
                """)
                ready.set()
                wait_for(lambda: server.source_error or js("guesses.length >= 2"))
                assert not server.source_error, server.source_error
                assert "not typed" in js("document.querySelector('#cand-h').textContent")
                assert js("document.querySelector('#text').textContent") == "Nothing typed yet."
                assert not js("document.querySelector('#entries .card, [data-focus^=speak-]') !== null")
                assert writer.written == 0 and not session.actions
                wait_for(lambda: js("document.querySelector('#source').textContent.includes('finished')"))
                assert js("document.querySelector('#cand-list').textContent") == "No guesses now."
                assert js("document.querySelector('#live-guess').textContent") == ""
                assert js("spoken") == []
                updates = js("updates")
                assert 1 <= len(updates) < len(js("guesses"))
                assert all(msg.startswith("Decoder guess, not typed: ") for _, msg in updates)
                assert all(b[0] - a[0] >= 1950 for a, b in zip(updates, updates[1:]))
            assert not server.source_error
            records = [json.loads(line) for line in feedback.read_text(encoding="utf-8").splitlines()]
            assert len(records) == 1 and records[0]["shown"]["guesses"] == []
            events = [json.loads(line) for line in frames.read_text(encoding="utf-8").splitlines()]
            assert [e["is_final"] for e in events if e["type"] == "hypothesis"] == [True]
        finally:
            ready.set()
            server.stop()


def test_signal_loss_discards_preview_before_reconnect(tmp_path, monkeypatch):
    feedback = tmp_path / "actions.jsonl"
    with closing(FeedbackWriter(feedback)) as writer:
        session = TypingSession(feedback=writer)
        poll = SyntheticSource.poll
        phase = []

        def interrupted(source, timeout):
            if not phase and session.candidates:
                assert not session.entries and writer.written == 0
                phase.append("lost")
                return Chunk(source.x[:0], source._frame[:0], [], lost=True)
            chunk = poll(source, timeout)
            if phase == ["lost"]:
                assert not session.candidates and not session.entries
                phase.append("reconnected")
                chunk.gap = {"t_start": float(chunk.times[0]) - 0.01, "t_end": float(chunk.times[0])}
            return chunk

        monkeypatch.setattr(SyntheticSource, "poll", interrupted)
        LiveSource(["--source", "synthetic", "--speed", "0", "--utterances", "2", "--seed", "7"]).run(
            session, threading.Event())
        assert phase == ["lost", "reconnected"]
        assert not session.candidates and len(session.entries) == writer.written == 1
        assert json.loads(feedback.read_text(encoding="utf-8"))["shown"]["guesses"] == []


def test_preview_keeps_native_click_and_correction_input(tmp_path):
    session = TypingSession()
    server = TypingServer(session, port=0, long_poll_s=0.1).start()
    try:
        session.set_source("live", "running")
        session.add_decision({"type": "trust_decision", "action": "COMMIT", "is_final": True,
                              "shown": ["first generated sentence"]})
        with headless_page(tmp_path / "browser", server.url) as command:
            def js(expression):
                return _evaluate(command, expression)

            command("Page.bringToFront")
            wait_for(lambda: js("!!document.querySelector('[data-focus=correct-0]')"))
            x, y = js("""(() => {
                const button = document.querySelector('[data-focus=correct-0]');
                button.scrollIntoView({block:'center'});
                const r = button.getBoundingClientRect();
                return [r.x + r.width / 2, r.y + r.height / 2];
            })()""")
            command("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
            session.set_candidates(["first guess"])
            wait_for(lambda: js("document.querySelector('#cand-list').textContent === 'first guess'"))
            command("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)
            wait_for(lambda: js("document.activeElement.id === 'fix-0'"))
            js("window.editor = document.activeElement")
            command("Input.insertText", text=" generated edit")
            session.set_candidates(["second guess"])
            wait_for(lambda: js("document.querySelector('#cand-list').textContent === 'second guess'"))
            assert js("editor === document.activeElement && editor.value.endsWith(' generated edit')")
            command("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", windowsVirtualKeyCode=13,
                    text="\r")
            command("Input.dispatchKeyEvent", type="keyUp", key="Enter", code="Enter", windowsVirtualKeyCode=13)
            wait_for(lambda: js("document.querySelector('#text').textContent.includes(' generated edit')"))
    finally:
        server.stop()
