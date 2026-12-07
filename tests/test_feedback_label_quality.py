"""Generated typing-page feedback with known prompts, through both local export and audit commands."""

import json
from contextlib import closing

import pytest

from fidetype.typing_ui import accept_audit, feedback
from fidetype.typing_ui.session import TypingSession


def test_agreement_on_generated_page_feedback(tmp_path):
    path = tmp_path / "feedback.jsonl"
    prompt = "blue square"
    now = 1000.0
    with closing(feedback.FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(feedback=writer, clock=lambda: now)

        def decide(text, *, check=True, timed=True, **fields):
            nonlocal now
            if check:
                session.start_check(prompt)
            event = {"type": "trust_decision", "is_final": True, "action": "COMMIT", "complete": True, **fields}
            if text is not None:
                event["shown"] = [text]
            if timed:
                event["input"] = {"t_start": now + 1, "t_end": now + 2}
            now += 3
            return session.add_decision(event).id

        session.act("delete", decide("free use", check=False))
        session.act("accept", decide(prompt))
        session.act("correct", decide("red square"), text=prompt)
        session.act("correct", decide("blue", complete=False, n_words_committed=1, n_words_top1=2), text=prompt)
        session.act("accept", decide("red square"))  # missed error
        session.act("delete", decide(prompt))  # false rejection
        decide("red square")  # no answer
        session.act("delete", decide(prompt, timed=False))  # uncertain link
        decide(None)  # hidden committed text
        decide("red square", action="OFFER")

    rows_path = tmp_path / "audit-rows.jsonl"
    assert feedback.main(["export", str(path), "--audit", "--out", str(rows_path)]) == 0
    rows = [json.loads(line) for line in rows_path.read_text(encoding="utf8").splitlines()]
    assert len(rows) == 10
    pairs = [(row["truth_wrong"], row["feedback_wrong"]) for row in rows
             if row["check_item"] and row["committed"] and row["check_link"] == "sure"]
    assert pairs == [(0, 0), (1, 1), (0, 0), (1, 0), (0, 1), (1, None), (None, None)]

    report_path = tmp_path / "report.json"
    for options in ([], ["--silent-as-accept"]):
        assert accept_audit.main([str(path), "--out", str(report_path), *options]) == 0
        report = json.loads(report_path.read_text(encoding="utf8"))
        assert report["counts"]["check_commits"] == 8
        assert report["label_agreement"] == {"agreed": 3, "compared": 5, "unknown": 3, "fraction": 0.6}


@pytest.mark.parametrize("silent", [False, True])
def test_agreement_undefined_after_undo(tmp_path, silent):
    path = tmp_path / "feedback.jsonl"
    with closing(feedback.FeedbackWriter(path, fsync=False)) as writer:
        now = 10.0
        session = TypingSession(feedback=writer, clock=lambda: now)
        session.start_check("blue square")
        now = 13.0
        entry = session.add_decision({"type": "trust_decision", "action": "COMMIT", "is_final": True,
                                      "shown": ["blue square"], "input": {"t_start": 11, "t_end": 12}})
        assert entry.check["link"] == "sure"
        session.act("accept", entry.id)
        session.act("restore", entry.id)
    quality = accept_audit.accept_audit(path, silent_as_accept=silent)["label_agreement"]
    assert quality == {"agreed": 0, "compared": 0, "unknown": 1, "fraction": None}
