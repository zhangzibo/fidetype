"""Offline speech selection and correction keys through the normal typing-page CLI."""

import json

from fidetype.cli import main
from test_typing_ui import _ev
from test_typing_ui_dwell import headless_page, wait_for


def test_local_voice_and_correction_keyboard(tmp_path, monkeypatch):
    events = [_ev(shown=["full sentence"]),
              _ev(shown=["two words PRIVATE_TAIL"], n_words_committed=2, n_words_top1=3, complete=False),
              _ev(action="ABSTAIN", shown=["WITHHELD_SENTINEL"]),
              _ev(action="OFFER", shown=["unselected"]), _ev()]
    del events[-1]["shown"]  # redacted commit
    decisions = tmp_path / "generated.jsonl"
    decisions.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    checked = []

    def browser(url):
        with headless_page(tmp_path / "browser", "about:blank") as command:
            command("Page.enable")
            command("Page.addScriptToEvaluateOnNewDocument", source="""
                window.spoken = [];
                window.voices = [{name:'remote', localService:false, default:true, lang:'en'}];
                Object.defineProperty(window, 'speechSynthesis', {value:{
                    getVoices: () => voices, cancel() {},
                    speak: u => spoken.push([u.voice.name, u.text])
                }});
                Object.defineProperty(window, 'SpeechSynthesisUtterance', {value:class {}});
            """)
            command("Page.navigate", url=url)
            command("Page.bringToFront")
            command("Emulation.setDeviceMetricsOverride", width=320, height=740, deviceScaleFactor=1, mobile=False)

            def js(expression):
                r = command("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
                assert "exceptionDetails" not in r, r
                return r["result"].get("value")

            def press_space():
                command("Input.dispatchKeyEvent", type="keyDown", key=" ", code="Space", windowsVirtualKeyCode=32,
                        text=" ")
                command("Input.dispatchKeyEvent", type="keyUp", key=" ", code="Space", windowsVirtualKeyCode=32)

            wait_for(lambda: js("document.querySelectorAll('.card').length === 5"))
            js("window.button = key => document.querySelector('[data-focus=\"'+key+'\"]')")
            assert js("spoken.length") == 0
            assert js("[...document.querySelectorAll('[data-focus^=speak-]')].map(b=>b.dataset.focus).sort()") == [
                "speak-0", "speak-1"]
            js("button('speak-1').click()")
            assert "No offline voice" in js("document.querySelector('#error').textContent")
            assert js("spoken.length") == 0
            js("voices.push({name:'installed', localService:true, lang:'en'}); button('speak-0').click(); "
               "button('speak-1').click()")
            assert js("spoken") == [["installed", "full sentence"], ["installed", "two words"]]
            assert not js("/PRIVATE_TAIL|WITHHELD_SENTINEL/.test(document.body.textContent)")

            js("button('correct-1').click()")
            wait_for(lambda: js("document.activeElement.id === 'fix-1'"))
            assert js("document.activeElement.value") == "two words "
            js("document.activeElement.select()")
            command("Input.insertText", text="A🌱B")
            js("document.activeElement.setSelectionRange(3,3); button('keys-toggle-1').focus()")
            press_space()
            assert js("button('keys-toggle-1').getAttribute('aria-expanded')") == "true"
            command("Input.dispatchKeyEvent", type="rawKeyDown", key="Tab", code="Tab", windowsVirtualKeyCode=9)
            command("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab", windowsVirtualKeyCode=9)
            assert js("document.activeElement.textContent") == "a"
            press_space()
            value = "document.querySelector('#fix-1').value"
            assert js(value) == "A🌱aB"

            # A real source update rebuilds the form while a switch user has a key focused.
            with decisions.open("a", encoding="utf-8") as f:
                f.write(json.dumps(_ev(action="ABSTAIN", shown=[])) + "\n")
            wait_for(lambda: js("!!document.querySelector('#card-5')"))
            assert js("document.activeElement.textContent") == "a"
            js("window.key = label => [...document.querySelector('#keys-1').children].find(b=>b.textContent===label)")
            js("key('Backspace').click(); key('Backspace').click()")
            assert js(value) == "AB"
            js("document.querySelector('#fix-1').setSelectionRange(1,2); key('Space').click()")
            assert js(value) == "A "
            assert js("document.documentElement.scrollWidth <= innerWidth"), js(
                "[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth)"
                ".slice(0,8).map(e=>[e.tagName,e.className,e.getBoundingClientRect().width])")

            js("document.querySelector('#dwell').click(); key('q').scrollIntoView({block:'center'})")
            x, y = js("""new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => {
                const r = key('q').getBoundingClientRect(); resolve([r.x+r.width/2,r.y+r.height/2]);
            })))""")
            command("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
            wait_for(lambda: js(value) == "A q")
            js("button('save-1').click()")
            wait_for(lambda: js("!!button('undo-1')"))
            assert js("fetch('/api/text').then(r=>r.text()).then(t=>t.trim())") == "full sentence A q"
            assert not js("!!button('speak-1')")
            assert js("spoken.length") == 2
            checked.append(True)

    # Let the CLI close the server before surfacing probe failures (including pytest skips).
    errors = []
    def open_page(url):
        try:
            browser(url)
        except BaseException as err:
            errors.append(err)

    monkeypatch.setattr("webbrowser.open", open_page)
    assert main(["ui", "--decisions", str(decisions), "--follow", "--speed", "0", "--port", "0",
                 "--duration", "0"]) == 0
    if errors:
        raise errors[0]
    assert checked == [True]
