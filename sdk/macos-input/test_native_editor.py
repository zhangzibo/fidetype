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
        entry, = deliver.audit_snapshot()
        assert entry.decision == item(1, "fresh")[1] and entry.typed == "fresh"
        assert entry.stream == "guard" and entry.status == "uncertain"
    finally:
        bridge.deactivate()

    # A fresh sequence and utterance would pass the exporter's duplicate filter.
    assert deliver.audit_snapshot() == ()
    deliver([item(2, "stale")])
    assert editor.string() == "left fresh right"
    assert editor.window() is None

    focus = bridge.activate(editor)
    try:
        current = bridge.bind(focus, stream="guard", session="new", field_is_eligible=eligible)
        prefix = item(2, "next withheld")
        prefix[1].update(session="new", n_words_committed=1, n_words_top1=2, complete=False)
        editor.setSelectedRange_(NSMakeRange(5, 5))
        current([prefix, prefix])
        assert editor.string() == "left next right"
        entry, = current.audit_snapshot()
        assert entry.decision == prefix[1] and entry.typed == "next" and entry.status == "uncertain"
        assert deliver.audit_snapshot() == ()
    finally:
        bridge.deactivate()
