"""Generated events, a mock focus API, and one private message-only Windows edit."""

import ctypes
import json
import os
import sys
import threading
from ctypes import wintypes as w

import pytest

from fidetype.aac_bridge import BridgeState, DecisionFileSource
from fidetype.aac_bridge.__main__ import main
from fidetype.aac_bridge import windows_text as win


def commit(number=0, **changes):
    event = dict(type="trust_decision", action="COMMIT", is_final=True, complete=True,
                 shown=["café +{F1}"], session="generated", utterance=number)
    event.update(changes)
    return event


class FakeEdit:
    def __init__(self):
        self.insertions = []
        self.ok = True
        self.closed = False

    def insert(self, text):
        self.insertions.append(text)
        return self.ok

    def close(self):
        self.closed = True


def test_only_committed_literal_text_once_per_utterance():
    edit = FakeEdit()
    log = []
    sink = win.WindowsText(edit, log.append)
    state = BridgeState(refuse_research_only=True, on_commit=sink.offer)
    for changes in [dict(action=a) for a in ("OFFER", "ASK", "ABSTAIN", "OFFER_WORDS")] + [
        dict(is_final=False), dict(profile="control"), dict(input={"research_only": True}),
        dict(n_words_committed=0), dict(n_words_committed=-1), dict(shown=[]),
    ]:
        state.offer(commit(**changes))
    assert not edit.insertions
    for event in [commit(), commit(), commit(1), commit(2, shown=["go\t🚲 uncommitted"], n_words_committed=2),
                  commit(3, shown=["bad\0char"]), commit(4, shown=["bad\x1bchar"]), commit(5, shown=["\ud800"]),
                  commit(6, session=None), commit(7, session=None, input={"hypothesis_sha256": "a"*64}),
                  commit(8, session=None, input={"hypothesis_sha256": "a"*64})]:
        state.offer(event)
    assert edit.insertions == ["café +{F1}", " café +{F1}", " go 🚲", " café +{F1}"]
    assert not any("café" in line or "bad" in line for line in log)


def test_delivery_failure_never_retries_and_http_keeps_new_commits():
    edit = FakeEdit()
    sink = win.WindowsText(edit, lambda _: None)
    state = BridgeState(on_commit=sink.offer)
    edit.ok = False  # Timeout could mean delivery occurred.
    state.offer(commit())
    edit.ok = True
    state.offer(commit())
    state.offer(commit(1))
    assert edit.insertions == ["café +{F1}"]
    assert edit.closed
    assert state.latest()["seq"] == 3


def test_native_dispatch_addresses_only_selected_control_even_if_focus_moves():
    edit = object.__new__(win._WindowsEdit)
    edit.target = (101, 102)
    edit.tag = "generated"
    focus = [(101, 102)]
    edit.focused_edit = lambda: focus[0]
    tag = [1]
    edit.get_prop = lambda hwnd, name: tag[0]
    calls = []

    def send(hwnd, msg, undo, buf, flags, timeout, result):
        focus[0] = (201, 202)
        calls.append((hwnd, msg, buf.value))
        return 1

    edit.send = send
    assert edit.insert("go")
    assert not edit.insert("other app")
    focus[0] = (101, 103)
    assert not edit.insert("other control")
    focus[0] = (101, 102)
    tag[0] = None  # The original field was destroyed; a recycled handle is insufficient.
    assert not edit.insert("new control")
    assert calls == [(102, 0xC2, "go")]


def test_native_selection_checks_pid_field_and_edit_style():
    edit = object.__new__(win._WindowsEdit)
    edit.pid = 42
    edit.tag = "test-marker"
    edit.target = None
    edit.foreground = lambda: 100
    def thread_info(_, ptr):
        info = ctypes.cast(ptr, ctypes.POINTER(win._GUIThreadInfo)).contents
        info.active, info.focus = 100, 200
        return 1
    edit.thread_info = thread_info
    edit.root = lambda field, kind: 100
    pids = {100: 42, 200: 42}
    def owner(hwnd, ptr):
        ctypes.cast(ptr, ctypes.POINTER(w.DWORD)).contents.value = pids[hwnd]
        return 1
    edit.owner = owner
    edit.enabled = edit.visible = edit.unicode = lambda _: True
    name = ["Edit"]
    def class_name(_, buf, length):
        buf.value = name[0]
        return len(buf.value)
    edit.class_name = class_name
    style = [0x50000000]
    edit.style = lambda *_: style[0]
    edit.set_prop = edit.get_prop = lambda *_: 1
    edit.capture()
    assert edit.target == (100, 200)
    for field_style in (0, 0x20, 0x800):
        style[0] = field_style
        assert not edit.matches()
    style[0] = 0x50000000
    for hwnd in pids:
        pids[hwnd] = 99
        assert not edit.matches()
        pids[hwnd] = 42
    name[0] = "BrowserContainer"
    assert not edit.matches()


@pytest.mark.parametrize("existing", [True, False])
def test_live_cli_with_selected_mock_field(tmp_path, monkeypatch, existing):
    path = tmp_path / "generated.jsonl"
    if existing:
        path.write_text(json.dumps(commit(0, shown=["past"])) + "\n", encoding="utf8")
    edit = FakeEdit()
    selected = []
    def select(pid, log):
        selected.append(pid)
        return win.WindowsText(edit, log)

    monkeypatch.setattr(win, "select_target", select)
    original = DecisionFileSource.run

    def run(source, state, stop):
        # Feed the real file tailer after it selects its initial offset.
        hooked_status = state.set_source_status
        def status(value):
            hooked_status(value)
            if value == ("following" if existing else "waiting for the file"):
                with path.open("a", encoding="utf8") as f:
                    for event in (commit(1), commit(1), commit(2, complete=False, n_words_committed=1)):
                        f.write(json.dumps(event) + "\n")
        state.set_source_status = status
        state.listeners.append(lambda seg: stop.set() if seg.seq == 3 else None)
        timer = threading.Timer(2, stop.set)
        timer.start()
        try:
            original(source, state, stop)
        finally:
            timer.cancel()
    monkeypatch.setattr(DecisionFileSource, "run", run)
    assert main(["--decisions", str(path), "--follow", "--windows-text", "42", "--exit-when-done", "--port", "0"]) == 0
    assert selected == [42]
    assert edit.closed and edit.insertions == ["café +{F1}", " café"]


def test_default_and_refused_modes_do_not_select_field(tmp_path, monkeypatch):
    def unexpected(*args):
        pytest.fail("selection attempted")
    monkeypatch.setattr(win, "select_target", unexpected)
    path = tmp_path / "generated.jsonl"
    path.write_text(json.dumps(commit()), encoding="utf8")
    args = ["--decisions", str(path), "--exit-when-done", "--port", "0"]
    assert main(args) == 0
    assert main(args + ["--windows-text", "1"]) == 2


@pytest.mark.skipif(sys.platform != "win32", reason="Windows message-only edit control")
def test_literal_unicode_in_own_hidden_message_only_edit():
    edit = win._WindowsEdit(os.getpid())
    api = ctypes.WinDLL("user32", use_last_error=True)
    create = api.CreateWindowExW
    create.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
                       ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    create.restype = w.HWND
    api.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    api.DestroyWindow.argtypes = [w.HWND]
    hwnd = create(0, "Edit", "", 0x80, 0, 0, 600, 32, -3, None, None, None)  # ES_AUTOHSCROLL, HWND_MESSAGE
    assert hwnd
    try:
        # The handle comes only from CreateWindowExW above. No real foreground query or input.
        edit.target = (hwnd, hwnd)
        edit.matches = lambda: True
        assert edit.insert("literal ^{TAB} café 🚲")
        buf = ctypes.create_unicode_buffer(80)
        assert api.GetWindowTextW(hwnd, buf, len(buf))
        assert buf.value == "literal ^{TAB} café 🚲"
    finally:
        api.DestroyWindow(hwnd)
