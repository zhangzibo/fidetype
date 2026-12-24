"""Generated typing-page feedback only. Exercise the command as a separate process."""

from __future__ import annotations

import json
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from fidetype.typing_ui.feedback import FeedbackWriter
from fidetype.typing_ui.session import TypingSession


class Clock:
    t = 123456.0

    def __call__(self) -> float:
        return self.t


def _check(session: TypingSession, clock: Clock, lead: float | None, *, mapped: bool = False) -> int:
    session.start_check("generated private prompt")
    event: dict[str, Any] = {
        "action": "COMMIT", "is_final": True, "shown": ["generated private guess"], "session": "private-id",
    }
    if lead is not None:
        start = clock() + lead
        clock.t = start + 1
        event["input"] = {"t_start": start, "t_end": clock()}
    entry = session.add_decision(event, input_clock=None if mapped else clock)
    assert entry is not None and entry.check is not None
    return entry.id


def _cli(path: Path, *, invalid: bool = False) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).with_name("check_timing.py")), str(path)],
        capture_output=True, text=True, check=False, timeout=15,
    )
    if invalid:
        assert (result.returncode, result.stdout, result.stderr) == (2, "", "Invalid or unreadable feedback.\n")
        return {}
    assert result.returncode == 0 and result.stderr == ""
    assert "private" not in result.stdout and "123456" not in result.stdout
    return json.loads(result.stdout)


def test_writer_edits_signed_leads_and_uncertain_links(tmp_path: Path) -> None:
    path = tmp_path / "private.jsonl"
    clock = Clock()
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(feedback=writer, clock=clock)
        key = _check(session, clock, 0.75)
        session.act("accept", key)
        session.act("correct", key, text="generated private edit")
        session.act("delete", key)
        session.act("restore", key)
        _check(session, clock, 0.49999)  # stored as 0.5, still uncertain
        clock.t = 123460.0004
        _check(session, clock, -0.0004, mapped=True)  # legacy eligibility uses the rounded prompt
        _check(session, clock, None)
        session.untrusted_checks("generated private source")
        _check(session, clock, 3.25)
        assert session.feedback_lost == 0
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        # Entry zero in a different page session is a separate decision.
        page = TypingSession(feedback=writer, clock=clock)
        entry = page.add_decision({"action": "OFFER", "shown": ["private offer"], "is_final": True})
        assert entry is not None
        page.act("accept", entry.id, choice=0)
        assert page.feedback_lost == 0
    before = path.read_bytes()
    assert _cli(path) == {
        "decisions": 6, "checks": 5, "sure": 1, "uncertain": 4, "missing_lead": 1,
        "lead_ms": {"min": -0.4, "p50": 500, "p95": 3250, "max": 3250},
    }
    assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


def test_nearest_rank_with_reordered_edits(tmp_path: Path) -> None:
    path = tmp_path / "private.jsonl"
    clock = Clock()
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(feedback=writer, clock=clock)
        for lead in range(1, 21):
            key = _check(session, clock, lead)
            session.act("accept", key)
        assert session.feedback_lost == 0
    lines = path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(reversed(lines)) + lines[0])
    assert _cli(path) == {
        "decisions": 20, "checks": 20, "sure": 20, "uncertain": 0, "missing_lead": 0,
        "lead_ms": {"min": 1000, "p50": 10000, "p95": 19000, "max": 20000},
    }


@pytest.mark.parametrize("missing", [0, 1])
def test_each_page_requires_contiguous_entries(tmp_path: Path, missing: int) -> None:
    path = tmp_path / "private.jsonl"
    clock = Clock()
    for leads in ((1.0, 2.0, 3.0), (1.0, 2.0)):
        with closing(FeedbackWriter(path, fsync=False)) as writer:
            session = TypingSession(feedback=writer, clock=clock)
            for lead in leads:
                _check(session, clock, lead)
            assert session.feedback_lost == 0
    assert _cli(path)["lead_ms"]["p50"] == 2000
    lines = path.read_bytes().splitlines(keepends=True)
    # The intact page still contains the missing ID. Removing entry 1 would halve the median.
    del lines[missing]
    path.write_bytes(b"".join(lines))
    _cli(path, invalid=True)


def test_sparse_entry_id(history: Path) -> None:
    row = json.loads(history.read_bytes().splitlines()[0])
    row["entry"] = 10**100
    history.write_text(json.dumps(row), encoding="utf-8")
    _cli(history, invalid=True)


def test_reject_off_grid_lead_before_converting_to_ms(tmp_path: Path) -> None:
    path = tmp_path / "private.jsonl"
    clock = Clock()
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        _check(TypingSession(feedback=writer, clock=clock), clock, 0.123456789)
    assert _cli(path)["lead_ms"]["p50"] == 123.5
    row = json.loads(path.read_bytes())
    row["check"]["lead_s"] = 0.123456789
    path.write_text(json.dumps(row), encoding="utf-8")
    _cli(path, invalid=True)


@pytest.mark.parametrize("has_check", [True, False])
def test_no_measured_leads(tmp_path: Path, has_check: bool) -> None:
    path = tmp_path / "private.jsonl"
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(feedback=writer, clock=Clock())
        if has_check:
            session.start_check("private prompt")
        session.add_decision({"action": "ABSTAIN", "is_final": True})
    count = int(has_check)
    assert _cli(path) == {
        "decisions": 1, "checks": count, "sure": 0, "uncertain": count, "missing_lead": count,
        "lead_ms": dict.fromkeys(("min", "p50", "p95", "max")),
    }


@pytest.fixture
def history(tmp_path: Path) -> Path:
    path = tmp_path / "private.jsonl"
    clock = Clock()
    with closing(FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(feedback=writer, clock=clock)
        key = _check(session, clock, 1.0)
        session.act("correct", key, text="private correction")
        assert session.feedback_lost == 0
    return path


@pytest.mark.parametrize(("field", "value"), [
    ("schema", "private version"), ("page_session", ""), ("entry", False), ("rev", True), ("rev", 2),
    ("decision", []), ("decision.received", float("inf")), ("decision.input.t_start", 123455),
    ("action", "private"), ("label", {}), ("shown", None), ("check", None), ("check.link", "private"),
    ("check.link", "uncertain"), ("check.lead_s", 0.6), ("check.id", "private changed id"),
])
def test_bad_or_conflicting_revision(history: Path, field: str, value: Any) -> None:
    rows = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines()]
    target = rows[-1]
    *parents, name = field.split(".")
    for parent in parents:
        target = target[parent]
    target[name] = value
    history.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    _cli(history, invalid=True)


@pytest.mark.parametrize("lead", [None, False, "private", float("nan"), float("inf"), 1e308, -1.0, 0.56789])
def test_invalid_lead_even_without_edits(history: Path, lead: Any) -> None:
    row = json.loads(history.read_text(encoding="utf-8").splitlines()[0])
    row["check"]["lead_s"] = lead
    history.write_text(json.dumps(row) + "\n", encoding="utf-8")
    _cli(history, invalid=True)


def test_ambiguous_identity_or_missing_timing(history: Path) -> None:
    original = history.read_bytes()
    row = json.loads(original.splitlines()[0])
    for conflict in (dict(row, entry=1), dict(row, t=0)):
        history.write_bytes(original + json.dumps(conflict).encode() + b"\n")
        _cli(history, invalid=True)
    del row["check"]["lead_s"]
    history.write_text(json.dumps(row), encoding="utf-8")
    _cli(history, invalid=True)


def test_check_cannot_disappear_on_edit(history: Path) -> None:
    initial, edited = map(json.loads, history.read_bytes().splitlines())
    del edited["check"]
    history.write_text(json.dumps(initial) + "\n" + json.dumps(edited), encoding="utf-8")
    _cli(history, invalid=True)


@pytest.mark.parametrize("field", ["decision", "final_text", "input", "link"])
def test_malformed_single_record(history: Path, field: str) -> None:
    row = json.loads(history.read_bytes().splitlines()[0])
    if field == "decision":
        row["decision"]["action"] = "ABSTAIN"
    elif field == "final_text":
        row["final_text"] = "unexpected private text"
    elif field == "input":
        row["decision"]["input"] = None
    else:
        row["check"]["link"] = "private"
    history.write_text(json.dumps(row), encoding="utf-8")
    _cli(history, invalid=True)


def test_private_errors_and_truncated_or_duplicate_json(history: Path) -> None:
    _cli(history.with_suffix(".missing"), invalid=True)
    raw = history.read_bytes()
    for bad in (b"", raw + b'{"private":', raw + b"\xff", raw.replace(b'"rev":0', b'"rev":0,"rev":0')):
        history.write_bytes(bad)
        _cli(history, invalid=True)
    managed = history.with_suffix(".ftfeedback")
    managed.write_bytes(raw)
    _cli(managed, invalid=True)
