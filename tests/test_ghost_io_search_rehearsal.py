from __future__ import annotations

import json
import runpy
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[1] / "tools/ghost/search_rehearsal.py"
api = runpy.run_path(str(TOOL))
schedule = api["schedule"]
score = api["score"]
shortlist = api["shortlist"]
Response = api["Response"]


def test_balance_and_order():
    plan = schedule(3, 6)
    assert plan == schedule(3, 6) and plan != schedule(4, 6)
    for arm in api["ARMS"]:
        for day in range(1, 7):
            block = [row for row in plan if row.arm == arm and row.day == day]
            assert len(block) == 11 and {row.target for row in block} == {*range(10), None}
        for days in ((1, 2, 3), (4, 5, 6)):
            assert {row.number for row in plan if row.arm == arm and row.day in days} == set(range(1, 34))
    with pytest.raises(ValueError):
        schedule(3, 2)


def test_shortlist_and_fallback():
    scores = (0.1,) * 7 + (0.9, 0.9, 1.0)
    assert shortlist("fixed", scores) == ((0, 1), False)
    for arm in ("gaze", "combined"):
        assert shortlist(arm, scores) == ((9, 7), False)
        assert shortlist(arm, None) == ((0, 1), True)
        for bad in ((), (float("nan"),) * 10, (2.0,) * 10):
            with pytest.raises(ValueError):
                shortlist(arm, bad)


def scripted():
    return [Response(i.day, i.number, i.arm, (0, 1), i.arm == "combined", "left", 900, 900)
            for i in schedule(17, 3)]


def test_all_assignments_count_and_grid_has_a_time_cost():
    rows = scripted()
    for j, item in enumerate(schedule(17, 3)):
        if item.arm != "gaze":
            continue
        if item.target == 0:
            rows[j] = replace(rows[j], decision_ms=901, elapsed_ms=901)
        if item.target in (1, 2, 3):
            rows[j] = replace(rows[j], decision=("grid", "timeout", "cancel")[item.target - 1],
                              elapsed_ms=2000)
    result = score(17, 3, 900, rows)
    gaze = result["conditions"]["gaze"]
    assert gaze["late"] == gaze["cancel"] == gaze["grid"] == gaze["timeout"] == 3
    assert gaze["correct"] == 0 and gaze["wrong"] == 21
    assert gaze["elapsed_ms"] == 33 * 900 + 3 + 9 * 1100
    combined = result["conditions"]["combined"]
    assert combined["assigned"] == combined["fallback"] == 33
    assert combined["correct"] == combined["absent"] == 3 and combined["wrong"] == 30
    assert result["combined_minus_per_100"] == {"fixed": 0.0, "gaze": 100 * 3 / 33}


def test_incomplete_or_inconsistent_logs_are_rejected():
    rows = scripted()
    for bad in (rows[:-1], rows + rows[:1], rows[::-1], rows[1:2] + rows[1:]):
        with pytest.raises(ValueError):
            score(17, 3, 900, bad)
    for change in (dict(shown=(0, 0)), dict(shown=(2, 10)), dict(decision_ms=-1),
                   dict(elapsed_ms=899), dict(arm="other"), dict(decision="auto"),
                   dict(decision="timeout", decision_ms=899), dict(shown=(2, 1), fallback=True)):
        with pytest.raises(ValueError):
            score(17, 3, 900, [replace(rows[0], **change), *rows[1:]])


def test_cli_emits_synthetic_summary_only():
    out = subprocess.check_output([sys.executable, "-I", "-B", str(TOOL)], text=True)
    summary = json.loads(out)
    assert summary["synthetic"] is True
    assert len(summary["conditions"]) == 3
    assert all(arm["assigned"] == 33 for arm in summary["conditions"].values())
    assert all(key not in out for key in ("target", "shown", "seed", "number"))
