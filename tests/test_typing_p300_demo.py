import json
import threading

import pytest

from fidetype.typing_ui.__main__ import _parser, main, make_source
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.sources import DemoSource


def test_bundled_p300_replay():
    source = make_source(_parser().parse_args(["--p300-demo", "--speed", "0"]), None)
    rows = [json.loads(s) for s in source.path.read_text(encoding="utf-8").splitlines()]
    for i, row in enumerate(rows):
        assert row == {"type": "trust_decision", "is_final": True, "action": ["COMMIT", "OFFER"][i],
                       "seq": i, "utterance": i, "p_top1": None, "score_semantics": "none"}
    assert "https://creativecommons.org/licenses/by/4.0/" in source.path.with_name("NOTICE.md").read_text(
        encoding="utf-8")
    session = TypingSession()
    source.run(session, threading.Event())
    state = session.state()
    assert [e["action"] for e in state["entries"]] == ["COMMIT", "OFFER"]
    assert all(e["text_hidden"] and e["p_top1"] is None for e in state["entries"])
    assert state["text"] == "" and state["source"]["status"] == "finished"
    assert "CC BY 4.0" in state["source"]["detail"]


def test_p300_source_selection():
    assert isinstance(make_source(_parser().parse_args([]), None), DemoSource)
    with pytest.raises(SystemExit):
        _parser().parse_args(["--p300-demo", "--decisions", "other.jsonl"])
    assert main(["--p300-demo", "--live"]) == 2
    assert main(["--p300-demo", "--check-rate", "1"]) == 2
