"""Exercise the installed typing page with browser key events and the accessibility tree.

Set FIDETYPE_TEST_DESKTOP_UI to the installed fidetype executable, the Windows
package's python.exe, the Unix ui launcher or Typing Page.command. By default
use the test interpreter's installed CLI.
"""

import json
import os
import re
import subprocess
import sysconfig
import urllib.request
from pathlib import Path

from test_typing_ui import _ev
from test_typing_ui_dwell import headless_page, wait_for


def test_desktop_keyboard_switch_and_withheld_output(tmp_path):
    launcher = Path(os.environ.get("FIDETYPE_TEST_DESKTOP_UI") or
                    Path(sysconfig.get_path("scripts")) / ("fidetype.exe" if os.name == "nt" else "fidetype"))
    command = [str(launcher)]
    if launcher.stem.lower() == "fidetype":
        command.append("ui")
    elif launcher.name.lower() == "python.exe":
        command.extend(["-I", "-m", "fidetype", "ui"])
    withheld = "WITHHELD_CANARY"
    decisions = tmp_path / "generated.jsonl"
    events = [_ev(shown=["start"]), _ev(action="OFFER", shown=["first", "second"]),
              _ev(action="ABSTAIN", shown=[withheld])]
    decisions.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    feedback = tmp_path / "feedback.jsonl"
    console = tmp_path / "launcher.log"
    command += ["--decisions", str(decisions), "--save-feedback", str(feedback), "--speed", "0",
                "--port", "0", "--no-browser", "--duration", "60"]
    with console.open("wb") as log, subprocess.Popen(command, cwd=tmp_path, stdout=log, stderr=log) as process:
        def page_url():
            content = console.read_text(encoding="utf-8", errors="replace")
            assert process.poll() is None, content
            return re.search(r"typing page: (http://127\.0\.0\.1:\d+)", content)

        url = wait_for(page_url, timeout=60).group(1)

        def get(route):
            with urllib.request.urlopen(url + "/api/" + route, timeout=2) as response:
                return response.read().decode()

        with headless_page(tmp_path / "profile", url) as cdp:
            cdp("Page.bringToFront")

            def js(expression):
                reply = cdp("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
                assert "exceptionDetails" not in reply, reply
                return reply["result"].get("value")

            def key(value, code, vk, text=None):
                params = dict(key=value, code=code, windowsVirtualKeyCode=vk)
                cdp("Input.dispatchKeyEvent", type="keyDown", **params, **({"text": text} if text else {}))
                cdp("Input.dispatchKeyEvent", type="keyUp", **params)

            def tab_to(focus):
                for _ in range(70):
                    if js("document.activeElement.dataset.focus") == focus:
                        return
                    key("Tab", "Tab", 9)
                raise AssertionError(f"cannot reach {focus} by tabbing")

            def ax():
                nodes = cdp("Accessibility.getFullAXTree")["nodes"]
                assert withheld not in json.dumps(nodes)
                return {(n["role"]["value"], n.get("name", {}).get("value")) for n in nodes if not n["ignored"]}

            wait_for(lambda: js("document.querySelectorAll('.card').length === 3"))
            assert get("text").strip() == "start"
            assert withheld not in get("state") and withheld not in js("document.body.innerText")
            assert ("button", "Type it myself") in ax()
            # A switch mapped to Tab and Space traverses controls and makes exactly one choice.
            tab_to("choice-1-1")
            assert ("button", "2. second") in ax()
            key(" ", "Space", 32, " ")
            wait_for(lambda: get("text").strip() == "start second")
            tab_to("correct-2")
            key("Enter", "Enter", 13, "\r")
            wait_for(lambda: js("document.activeElement.id === 'fix-2'"))
            assert ("textbox", "Your text for this part") in ax()
            assert js("document.activeElement.value") == ""
            for char in "ready":
                key(char, "Key" + char.upper(), ord(char.upper()), char)
            tab_to("save-2")
            assert ("button", "Save") in ax()
            # Keep the real POST and journal write. Deliver its reply after the
            # user has reached another field so focus races are reproducible.
            js("""(() => {
                const fetch = window.fetch.bind(window);
                window.fetch = async function(url, init) {
                    const reply = await fetch(url, init);
                    if (init && init.method === 'POST' && String(url) === 'api/action') {
                        window.fetch = fetch;
                        await new Promise(resolve => { window.releaseSave = resolve; });
                    }
                    return reply;
                };
            })()""")
            key(" ", "Space", 32, " ")
            wait_for(lambda: get("text").strip() == "start second ready")
            wait_for(lambda: js("typeof window.releaseSave === 'function'"))
            tab_to("correct-0")
            key("Enter", "Enter", 13, "\r")
            wait_for(lambda: js("document.activeElement.id === 'fix-0'"))
            assert js("document.activeElement.value") == "start"
            js("window.releaseSave()")
            wait_for(lambda: js("!document.getElementById('fix-2')"))
            js("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))")
            assert js("document.activeElement.id") == "fix-0"
            key("End", "End", 35)
            key("s", "KeyS", 83, "s")
            assert js("document.activeElement.value") == "starts"
            tab_to("save-0")
            key("Enter", "Enter", 13, "\r")
            wait_for(lambda: get("text").strip() == "starts second ready")
            assert [a["op"] for a in json.loads(get("log"))["actions"]] == ["accept", "correct", "correct"]
            assert withheld not in get("state") and withheld not in js("document.body.innerText")
            ax()
            recorded = feedback.read_text(encoding="utf-8")
            assert withheld not in recorded
            edits = [json.loads(line) for line in recorded.splitlines()]
            assert [(r["action"], r["final_text"]) for r in edits if r["rev"] and r["action"] in
                    {"typed_myself", "corrected"}] == [("typed_myself", "ready"), ("corrected", "starts")]
        assert process.wait(timeout=65) == 0
