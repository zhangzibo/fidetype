"""Final identity across reconnect, replacement, revision and repeated text."""

from fidetype.collector.bench import emg_key_guard, stream_events
from fidetype.collector.processors import GuardProcessor
from fidetype.collector.receivers import status


def test_guard_keeps_session_cursor_and_discards_cut_content():
    guard = GuardProcessor("guard", lambda _: None, guard=emg_key_guard())
    header = stream_events("emg-key", 1)[0][0]
    hypothesis = {"type": "hypothesis", "is_final": True, "nbest": [{"text": "repeat", "score": 0.0}]}
    end = {"type": "segment_end", "t": 1.0}
    seen = []

    def push(sid, *events):
        seen.extend((key, ev["seq"], ev["utterance"]) for key, ev in guard.process([(sid, e) for e in events]))

    push("a", header, hypothesis, end, hypothesis)
    guard.process([status("a", "lost")])  # second utterance cut before its boundary
    push("b", header, hypothesis, end)
    push("a", header, hypothesis, end)
    guard.process([status("a", "replaced")])
    push("a", header, hypothesis, end, header, hypothesis, end)
    guard.process([status("a", "closed")])
    push("a", header, hypothesis, end)
    assert seen == [("a", 0, 0), ("b", 0, 0), ("a", 1, 2), ("a", 2, 3), ("a", 3, 4), ("a", 4, 5)]
    assert not guard._cut_before_first and len(guard.cursors) == 2


def test_inactive_cuts_without_final_are_bounded():
    guard = GuardProcessor("guard", lambda _: None, guard=emg_key_guard())
    header = stream_events("emg-key", 1)[0][0]
    final = {"type": "hypothesis", "is_final": True, "nbest": [{"text": "unused", "score": 0.0}]}
    for i in range(4100):
        sid = str(i)
        assert not guard.process([(sid, header), (sid, final), status(sid, "lost")])
    assert not guard.cursors and not guard.streams and len(guard._cut_before_first) == 4096
