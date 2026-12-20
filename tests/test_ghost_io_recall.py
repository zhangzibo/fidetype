"""Generated exercises only. No participant sessions, hardware or model weights."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import Mock

import pytest

APP = Path(__file__).resolve().parents[1] / "apps" / "ghost-recall"
sys.path.insert(0, str(APP))
try:
    import quiz
    import recall
    import simulate
finally:
    sys.path.pop(0)


def test_blind_plants_and_questions():
    for seed in range(12):
        day = recall.script(seed, seed)
        assert len(day.moments) * recall.STEP == 3600
        assert Counter(q.kind for q in day.targets) == dict.fromkeys(recall.KINDS, 4)
        times = sorted(q.marker_seconds for q in day.targets)
        assert times[0] >= 0 and times[-1] < 3600
        assert all(b - a >= 180 for a, b in zip(times, times[1:]))
        assert len({q.slot for q in day.search_questions}) == 10
        assert len(set(day.targets) & set(day.search_questions)) == 6
        assert len({q.answer for q in day.targets}) == 12
        for q in day.targets:
            m = day.moments[q.slot]
            assert q.answer in m.snippet
            assert q.answer not in q.prompt and q.answer not in m.cue
            assert q.kind not in m.text and "target" not in m.text
    assert recall.script(1) == recall.script(1)
    assert recall.script(1).targets != recall.script(2).targets


def test_hotkeys_and_rankings_ignore_abstentions_and_target_truth():
    day = recall.script(2)
    moments = []
    for m in day.moments:
        signals = {name: recall.Signal(m.slot / 360, 1.) for name in recall.STATES}
        if m.slot == 359:
            signals = {name: recall.Signal(1., 1., True) for name in recall.STATES}
        moments.append(replace(m, dwell=(360 - m.slot) / 36, signals=signals))
    manual = {100, 101}
    for k in (12, 24, 48):
        for arm in recall.ARMS:
            keep = recall.select(moments, arm, manual, 19, k)
            assert manual <= set(keep)
            assert len(set(keep)) == len(keep) == (360 if arm == "a" else k)
            assert tuple(sorted(keep)) == keep
            if arm == "b":
                assert set(keep) == manual | set(range(k - 2))
            if arm == "c":
                assert set(keep) == manual | set(range(359 - (k - 2), 359))
    assert recall.select(moments, "r", manual, 19) == recall.select(moments, "r", manual, 19)
    assert recall.select(moments, "r", manual, 19) != recall.select(moments, "r", manual, 20)
    with pytest.raises(ValueError):
        recall.select(moments, "c", range(25), 2)
    assert recall.ghost(moments[359]) is None
    signals = dict(zip(recall.STATES, [recall.Signal(1, .25), recall.Signal(0, .75), recall.Signal(1, 1, True)]))
    assert recall.ghost(replace(moments[0], signals=signals)) == .25


def test_nulls_and_non_hotkey_denominators():
    day = recall.script(4)
    manual = {q.slot for q in day.targets}
    data = recall.coverage(day, manual, manual)
    assert data["coverage"] == 1 and data["non_hotkey_coverage"] is None
    manual.add(next(i for i in range(360) if i not in manual))
    nulls = recall.controls(day, manual, 4)
    assert nulls["sensitivity"]["12"] is None
    assert nulls["sensitivity"]["48"] == dict.fromkeys(recall.ARMS, 1.)
    assert nulls["shifted"] == [1.] * 100
    assert recall.select(day.moments, "uniform", [], 11) == tuple(range(7, 360, 15))
    original = recall.select(day.moments, "c", [], 11)
    shifted = recall.select(day.moments, "c", [], 11, shift=30)
    assert set(shifted) == {(i + 30) % 360 for i in original}


def test_order_time_limits_privacy_and_judge(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []

    def plugin(task, prompt, payload):
        calls.append(task)
        if task == "judge":
            assert prompt == quiz.JUDGE
            assert len(session.responses) == 23
        else:
            assert set(payload) <= {"records", "query"}
            assert len(payload["records"]) == 360
        return quiz.simulation_model(task, prompt, payload)

    day = recall.script(21)
    now = 7199.
    session = quiz.Quiz(day, "a", [day.targets[0].slot], 21, lambda: now, plugin)
    with pytest.raises(RuntimeError):
        session.review()
    now = 7200
    assert len(session.review()) == 24 and calls == ["summary"]
    with pytest.raises(RuntimeError):
        session.start()
    now = 24 * 3600
    session.start()
    assert session.stage == "free"
    with pytest.raises(RuntimeError):
        session.cues()
    with pytest.raises(RuntimeError):
        session.search("anything")
    with pytest.raises(RuntimeError):
        session.submit("early")
    now += 300
    session.submit(day.moments[day.targets[0].slot].text)
    for q in day.targets:
        assert session.question == q.prompt
        assert session.cues() == [m.cue for m in day.moments]
        with pytest.raises(RuntimeError):
            session.search(q.prompt)
        now += 4
        session.submit(q.answer)
    with pytest.raises(RuntimeError):
        session.score()
    for i, q in enumerate(day.search_questions):
        assert session.question == q.prompt
        assert any(q.answer in line for line in session.search(q.prompt))
        now += 120 if i == 0 else i
        if i == 0:
            with pytest.raises(RuntimeError):
                session.search(q.prompt)
        session.submit(q.answer)
    assert session.stage == "done"
    assert "judge" not in calls
    score = session.score()
    assert score["in_test_window"] and score["free_accuracy"] == 1 / 12
    assert score["cued_accuracy"] == score["non_hotkey_cued_accuracy"] == 1
    assert score["search_accuracy"] == .9 and score["median_correct_seconds"] == 5
    assert len(session.audit) == 7
    marks = [ok for _, ok in session.audit]
    marks[1] = not marks[1]
    assert session.agreement(marks)["disagreements"] == 1
    assert not list(tmp_path.iterdir())


def test_search_sees_only_kept_records_and_late_tests_are_flagged():
    day = recall.script(3)
    now = 14400
    requests = []

    def plugin(task, prompt, payload):
        requests.append(payload)
        return list(range(5))

    session = quiz.Quiz(day, "c", [], 3, lambda: now, plugin)
    assert len(session.review()) == 24 and not requests
    now = 28 * 3600 + 1
    session.start()
    assert not session.in_window
    now += 300
    for _ in range(13):
        session.submit("")
    session.search("test")
    assert requests == [{"query": "test", "records": [day.moments[i].text for i in session.kept]}]
    for _ in range(10):
        session.submit("")
    assert session.score()["median_correct_seconds"] is None


@pytest.mark.parametrize("phase,start,end", [("review", 2, 4), ("quiz", 20, 28)])
def test_inclusive_windows(phase, start, end):
    assert quiz.window(phase, start * 3600 - .01) == "early"
    assert quiz.window(phase, start * 3600) == "open"
    assert quiz.window(phase, end * 3600) == "open"
    assert quiz.window(phase, end * 3600 + .01) == "missed"


@pytest.mark.parametrize("miss", ["review", "quiz", None])
def test_overnight_controller_with_virtual_clocks(monkeypatch, miss):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    cls = runpy.run_path(str(APP / "app.py"))["Practice"]
    ui = cls.__new__(cls)
    for name in ("root", "action", "heading", "instruction", "clock", "clear", "display", "question"):
        setattr(ui, name, Mock())
    ui.real_time = True
    ui.day, ui.arm, ui.manual, ui.seed = recall.script(1), "b", set(), 1
    ui.model = quiz.simulation_model
    wall, counter = 20000., 100.
    monkeypatch.setitem(cls.start.__globals__, "time", lambda: wall)
    monkeypatch.setitem(cls.start.__globals__, "monotonic", lambda: counter)
    ui.slot = -1
    ui.start()
    assert ui.session_end == wall + 3600
    counter += 3600
    wall += 3600
    ui.tick()
    for phase, hour in (("review", 3), ("quiz", 24)):
        assert ui.stage == "waiting" and ui.next_phase == phase
        ui.begin_phase()
        assert ui.stage == "waiting"
        wall = ui.session_end + hour * 3600
        assert ui.check_window() == "open"
        if phase == miss:
            # A stale enabled button after sleep must not reveal any records.
            wall = ui.session_end + quiz.WINDOWS[phase][1] + 1
            ui.begin_phase()
            assert ui.result == {"missed": phase, "scored": False}
            assert ui.stage == "done" and not ui.question.called
            return
        ui.begin_phase()
        if phase == "review":
            assert ui.stage == "review"
            counter += 299
            ui.tick()
            assert ui.stage == "review"
            counter += 1
            ui.tick()
    assert ui.quiz.stage == "free" and ui.quiz.in_window
    ui.question.assert_called_once()


def test_pilot_schedule_and_analysis():
    plan, reserve = simulate.schedule(12)
    assert Counter(arm for arm, _ in plan) == dict.fromkeys(recall.ARMS, 2)
    assert len({i for _, i in plan} | set(reserve)) == 12
    assert simulate._paired([1] * 8)["p_one_sided"] == 1 / 256
    report = simulate.pilot(12)
    assert len(report["shifted_coverage"]) == 100
    assert all(row["sessions"] == 2 for row in report["arms"].values())
    for comparison in report["coverage_c_minus_control"].values():
        assert comparison["p_one_sided"] <= comparison["holm"] <= 1


def test_full_simulated_day_command_only_aggregates(tmp_path):
    cmd = [sys.executable, "-I", "-B", str(APP / "app.py"), "--simulate", "--seed", "42"]
    output = subprocess.run(cmd, cwd=tmp_path, capture_output=True, check=True).stdout
    result = json.loads(output)
    assert "SIMULATION ONLY" in result["mode"] and "stub" in result["model"]
    assert (result["minutes"], result["candidates"], result["targets"]) == (60, 360, 12)
    assert result["arms"]["a"]["search_accuracy"] == 1
    for arm in recall.ARMS:
        record = result["arms"][arm]
        assert record["kept"] == (360 if arm == "a" else 24)
        assert record["hotkeys"] == 6 and record["non_hotkey_targets"] == 11
        assert record["stored_mb"] == 0 and record["estimated_record_mb"] > 0
        assert record["selection"]["hits"] >= 1
        assert record["median_correct_seconds"] is not None
    for q in recall.script(42).targets:
        assert q.answer.encode() not in output and q.prompt.encode() not in output
    assert not list(tmp_path.iterdir())
