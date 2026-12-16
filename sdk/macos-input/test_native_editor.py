"""Opt-in PyObjC check with a private, windowless text view."""

import os
from pathlib import Path
import sys

import pytest


@pytest.mark.skipif(sys.platform != "darwin", reason="requires macOS AppKit")
@pytest.mark.skipif(os.environ.get("FIDETYPE_TEST_MACOS_EDITOR") != "1",
                    reason="set FIDETYPE_TEST_MACOS_EDITOR=1 to exercise AppKit")
def test_native_selection_and_deactivation(monkeypatch):
    from Foundation import NSMakeRange, NSMakeRect, NSThread

    assert NSThread.isMainThread()
    from AppKit import NSApplication, NSTextView

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent))
    from imk_bridge import InputBridge

    # Initialize AppKit without running or activating the application.
    NSApplication.sharedApplication()
    editor = NSTextView.alloc().initWithFrame_(NSMakeRect(0, 0, 320, 80))
    assert editor.window() is None
    assert editor.respondsToSelector_(b"insertText:replacementRange:")
    editor.setString_("left old right")
    editor.setSelectedRange_(NSMakeRange(5, 3))
    assert tuple(editor.selectedRange()) == (5, 3)

    def item(seq, text):
        return "guard", dict(type="trust_decision", session="private", seq=seq,
                             utterance=seq, action="COMMIT", is_final=True, shown=[text])

    bridge = InputBridge()
    focus = bridge.activate(editor)

    def eligible(client, token):
        return client is editor and token is focus and editor.window() is None and bool(editor.isEditable())

    try:
        deliver = bridge.bind(focus, stream="guard", session="private", field_is_eligible=eligible)
        deliver([item(1, "fresh")])
        assert editor.string() == "left fresh right"
    finally:
        bridge.deactivate()

    # A fresh sequence and utterance would pass the exporter's duplicate filter.
    deliver([item(2, "stale")])
    assert editor.string() == "left fresh right"
    assert editor.window() is None
