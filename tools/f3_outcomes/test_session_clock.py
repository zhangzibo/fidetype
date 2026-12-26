"""Synthetic integer clocks only. No device, sleeping or filesystem fixtures."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes.session_clock import Clock, validate_clock  # noqa: E402

HOUR = 3_600_000_000_000
TEN_MINUTES = 600_000_000_000


class Time:
    def __init__(self, start=0):
        self.t = start

    def __call__(self):
        return self.t

    def advance(self, ns):
        self.t += ns


def stamp(source=0, total=None, phase="source"):
    return dict(source_ns=source, total_ns=source if total is None else total, phase=phase)


@pytest.mark.parametrize("bad", [
    None, [], {}, {**stamp(), "extra": 0}, dict(source_ns=0, total_ns=0),
    stamp(7 * HOUR, 8 * HOUR, "source"),
    stamp(-1, 0), stamp(2, 1), stamp(0, -1), stamp(True, 1), stamp(0, False),
    stamp(0.0), stamp(0, 1.0), stamp(0, 0, "other"), stamp(0, 0, None),
    type("Dict", (dict,), {})(stamp()), stamp(0, 0, type("Phase", (str,), {})("source")),
])
def test_bad_snapshot(bad):
    with pytest.raises(ValueError):
        validate_clock(bad)
    with pytest.raises(ValueError):
        Clock(Time(), state=bad)


@pytest.mark.parametrize("phase,kind", [
    ("source", "step"), ("target", "slot"), ("target", "step"), ("target", "evaluation"),
])
@pytest.mark.parametrize("elapsed", [0, 1, 6])
def test_cap_boundary_and_resume(phase, kind, elapsed):
    source = phase == "source"
    limit = (8 if source else 24) * HOUR
    before = stamp(limit - 1 if source else HOUR, limit - 1, phase)
    now = Time(45)
    c = Clock(now, state=before)

    def work():
        now.advance(elapsed)
        return 42

    assert c.run(kind, work, phase=phase) == 42
    if elapsed == 0:  # Cross in setup between calls, before the next admission.
        assert c.signal is None
        now.advance(1)
    with pytest.raises(RuntimeError, match="cap"):
        c.run(kind, pytest.fail, phase=phase)
    end = limit + max(0, elapsed - 1)
    assert c.signal == "cap" and c.capped
    assert c.snapshot() == stamp(end if source else HOUR, end, phase)
    now.advance(HOUR)
    resumed = Clock(Time(1), state=c.snapshot())
    assert resumed.snapshot() == c.snapshot()
    with pytest.raises(RuntimeError, match="cap"):
        resumed.run(kind, pytest.fail, phase=phase)
    if source:
        with pytest.raises(RuntimeError, match="cap"):
            resumed.start_target(source_complete=True)


def test_source_gate_and_target_retries_share_one_clock():
    now = Time()
    c = Clock(now)
    now.advance(1)
    c.run("step", lambda: now.advance(4), phase="source")
    for incomplete in (False, None, 1):
        with pytest.raises(ValueError):
            c.start_target(source_complete=incomplete)
    for kind in ("evaluation", "slot", "unknown"):
        with pytest.raises(ValueError):
            c.run(kind, pytest.fail, phase="source")
    with pytest.raises(ValueError):
        c.run("step", pytest.fail, phase="target")
    now.advance(5)
    c.start_target(source_complete=True)
    with pytest.raises(ValueError):
        c.start_target(source_complete=True)
    with pytest.raises(ValueError):
        c.run("step", pytest.fail, phase="source")
    for _ in range(3):
        for kind, ns in (("slot", 2), ("step", 3), ("evaluation", 5)):
            c.run(kind, lambda: now.advance(ns), phase="target")
    assert c.snapshot() == stamp(10, 40, "target")


def test_cap_during_source_verification_blocks_transition():
    now = Time()
    c = Clock(now, state=stamp(8 * HOUR - 1))
    now.advance(1)
    with pytest.raises(RuntimeError, match="cap"):
        c.start_target(source_complete=True)
    assert c.snapshot() == stamp(8 * HOUR)


def test_ten_minutes_requires_durable_save_then_counts_save_time():
    now = Time(50)
    c = Clock(now)
    now.advance(TEN_MINUTES - 1)
    c.run("step", lambda: now.advance(1), phase="source")
    assert c.signal == "save" and c.exit_code is None
    state = c.snapshot()
    assert state == stamp(TEN_MINUTES)
    state["total_ns"] += 1
    with pytest.raises(ValueError):
        c.saved(state)
    with pytest.raises(RuntimeError, match="save"):
        c.run("step", pytest.fail, phase="source")
    state = c.snapshot()
    now.advance(7)
    c.saved(state)
    assert c.signal is None
    assert c.snapshot() == stamp(TEN_MINUTES + 7)
    now.advance(TEN_MINUTES - 7)
    with pytest.raises(RuntimeError, match="save"):
        c.start_target(source_complete=True)
    assert c.snapshot() == stamp(2 * TEN_MINUTES)


@pytest.mark.parametrize("reason", ["pause", "stop"])
@pytest.mark.parametrize("during", [False, True])
def test_exit_three_finishes_only_current_operation_and_rebases_resume(reason, during):
    now = Time(99)
    c = Clock(now, state=stamp(5, 12, "target"))

    def request():
        now.advance(6)
        c.request(reason)
        if during:
            now.advance(4)

    if during:
        c.run("evaluation", request, phase="target")
    else:
        request()
    end = 22 if during else 18
    assert c.signal == reason and c.exit_code == 3
    now.advance(50 * HOUR)
    with pytest.raises(RuntimeError):
        c.run("slot", pytest.fail, phase="target")
    state = c.snapshot()
    assert state == stamp(5, end, "target")
    c = Clock(now, state=state)
    state.clear()
    assert c.signal is c.exit_code is None
    c.run("slot", lambda: now.advance(3), phase="target")
    assert c.snapshot() == stamp(5, end + 3, "target")


def test_exception_charged_and_no_partial_or_nested_admission():
    now = Time()
    c = Clock(now)

    def fail():
        now.advance(15)
        c.request("pause")
        with pytest.raises(RuntimeError):
            c.snapshot()
        with pytest.raises(RuntimeError):
            c.run("step", pytest.fail, phase="source")
        raise ArithmeticError

    with pytest.raises(ArithmeticError):
        c.run("step", fail, phase="source")
    assert c.signal == "error" and c.snapshot() == stamp(15)
    with pytest.raises(RuntimeError):
        c.run("step", pytest.fail, phase="source")


def test_pause_during_crossing_cannot_clear_the_cap():
    now = Time()
    c = Clock(now, state=stamp(HOUR, 24 * HOUR - 1, "target"))

    def finish():
        c.request("pause")
        now.advance(3)

    c.run("evaluation", finish, phase="target")
    assert c.capped and c.exit_code == 3
    assert c.snapshot() == stamp(HOUR, 24 * HOUR + 2, "target")
    assert Clock(now, state=c.snapshot()).signal == "cap"


@pytest.mark.parametrize("value", [False, -1, 1.0, 99])
def test_bad_time_fails_closed_even_if_clock_recovers(value):
    now = Time(100)
    c = Clock(now)
    with pytest.raises(ValueError):
        c.run("step", lambda: setattr(now, "t", value), phase="source")
    now.t = 101
    with pytest.raises(ValueError):
        c.snapshot()
    with pytest.raises(ValueError):
        c.run("step", pytest.fail, phase="source")
