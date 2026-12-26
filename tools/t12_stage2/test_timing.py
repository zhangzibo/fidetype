"""Generated fit diagnostics. All device synchronization outside CPU is simulated."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import optimizer as o
from test_optimizer import CMU, KEYS, ROW, decoder, env, events, tiny  # noqa: F401


@pytest.mark.parametrize("steps,ends,median", [(7, [7], 4.), (25, [25], 4.),
                                               (26, [25, 26], 2.), (58, [25, 50, 58], 1.5)])
def test_synchronized_final_partial(monkeypatch, steps, ends, median):
    calls = []
    ticks = iter([0, 4 * min(steps, 25), 100 + 2 * min(steps - 25, 25), 158])

    def clock():
        calls.append("clock")
        return next(ticks)

    monkeypatch.setattr(o.timing, "time", NS(perf_counter=clock))
    fake = NS(device=lambda dev: NS(type="cuda"), cuda=NS(synchronize=calls.append))
    attempt = o.timing.Attempt("day", (0, 8, 0, 1), .0001, steps)
    attempt.start(fake, "device")
    for _ in range(steps):
        attempt.completed(1.)
    row = attempt.snapshot("done")
    assert calls == ["device", "clock"] * (len(ends) + 1)
    assert [w["end_step"] for w in row["windows"]] == ends
    assert [w["steps"] for w in row["windows"]] == [b - a for a, b in zip([0] + ends[:-1], ends, strict=True)]
    assert row["timed_steps"] == row["completed_steps"] == row["requested_steps"] == steps
    assert row["s_per_step_median"] == median


def test_observer_latency_only_counts_toward_wall_time(monkeypatch):
    now = 0
    monkeypatch.setattr(o.timing, "time", NS(perf_counter=lambda: now))

    def slow(snapshot):
        nonlocal now
        now += 25

    for observer in (None, slow):
        attempt = o.timing.Attempt("day", (0, 8, 0, 1), .0001, 58, observe=observer)
        attempt.start(torch, "cpu")
        for _ in range(58):
            now += 1
            attempt.completed(1.)
        row = attempt.snapshot("done")
        assert row["s_per_step_median"] == 1.
        assert [w["s_per_step"] for w in row["windows"]] == [1., 1., 1.]
    assert now == 2 * 58 + 3 * 25


@pytest.mark.parametrize("exception", [InterruptedError, KeyboardInterrupt, RuntimeError])
def test_terminal_observer_failure_preserves_original(tiny, env, exception):
    primary = exception("injected stop")
    secondary = OSError("observer unavailable")
    status = "error" if exception is RuntimeError else "paused"

    def stop():
        raise primary

    def observe(row):
        if row["status"] == status:
            raise secondary

    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, observe=observe, **dict(env.kw, stop=stop))
    with pytest.raises(exception) as caught:
        run.begin(ROW, events(8, (0,))[:24])
    assert caught.value is primary and primary.timing_error is secondary
    assert len(env.logs) == 1 and env.logs[0]["status"] == status
    assert env.logs[0]["completed_steps"] == 0


def test_terminal_observer_failure_without_fit_error_propagates(tiny, env):
    def observe(row):
        if row["status"] == "empty":
            raise OSError("observer unavailable")

    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, observe=observe, **env.kw)
    with pytest.raises(OSError, match="observer unavailable"):
        run.begin(ROW, events(8)[:24])
    assert len(env.logs) == 1 and env.logs[0]["status"] == "empty"


def test_day_and_night_snapshots_are_independent(tiny, env, monkeypatch):
    seen = []
    # A zero-cost observer ends and restarts adjacent windows at the same instant.
    ticks = iter([0, 100, 100, 150, 150, 175, 175, 250,
                  500, 525, 525, 550, 550, 575, 575, 600, 600, 625, 625, 650])
    monkeypatch.setattr(o.timing, "time", NS(perf_counter=lambda: next(ticks)))
    run = o.ReplayOptimizer(tiny, "FB", 1, CMU, .0001, observe=seen.append, **env.kw)
    rows = events(8, (0,))
    live, day, _ = run.begin(ROW, rows[:24])
    night = run.finish(rows[24:], live=live)
    assert not day.broken and not night.broken
    a, b = env.logs
    assert a["attempt_id"] != b["attempt_id"]
    for log, mode, tag, steps in ((a, "day", 1, 100), (b, "nightly", 2, 150)):
        assert log["mode"] == mode and log["seed"] == (1, 8, 0, tag)
        assert log["day_index"] == 8 and log["device"] == "cpu"
        assert log["gru_backend"] == "native" and log["feed"] == "sync"
        assert log["window_steps"] == 25
        assert log["requested_steps"] == log["timed_steps"] == log["completed_steps"] == steps
        group = [r for r in seen if r["attempt_id"] == log["attempt_id"]]
        assert [r["status"] for r in group] == ["starting"] + ["running"] * (steps // 25) + ["done"]
        assert [r["completed_steps"] for r in group[:-1]] == list(range(0, steps + 1, 25))
        assert group[-1] == log
        group[1]["windows"][0]["steps"] = -1
        assert group[-1]["windows"][0]["steps"] == log["windows"][0]["steps"] == 25
    assert (a["s_per_step_median"], b["s_per_step_median"]) == (2., 1.)


@pytest.mark.parametrize("failure,status", [(None, "broken"), (InterruptedError, "paused"),
                                            (RuntimeError, "error")])
def test_abandoned_tail_is_counted_not_timed(tiny, env, monkeypatch, failure, status):
    seen = []
    ctc = torch.nn.functional.ctc_loss
    calls = 0

    def fail(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 29:
            if failure:
                raise failure("injected")
            return torch.tensor(float("nan"))
        return ctc(*args, **kwargs)

    monkeypatch.setattr(torch.nn.functional, "ctc_loss", fail)
    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, observe=seen.append, **env.kw)
    rows = events(8, (0,))[:24]
    if failure:
        with pytest.raises(failure, match="injected"):
            run.begin(ROW, rows)
    else:
        assert run.begin(ROW, rows)[1].broken
    log, = env.logs
    assert log == seen[-1] and log["status"] == status
    assert (log["requested_steps"], log["completed_steps"], log["timed_steps"]) == (100, 28, 25)
    window, = log["windows"]
    assert window["end_step"] == 25 and log["s_per_step_median"] == window["s_per_step"]


def test_failed_boundary_does_not_invent_a_window(tiny, env, monkeypatch):
    def clock():
        if ticks:
            return ticks.pop(0)
        raise RuntimeError("clock unavailable")

    ticks = [0., 50.]
    monkeypatch.setattr(o.timing, "time", NS(perf_counter=clock))
    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, **env.kw)
    with pytest.raises(RuntimeError, match="clock unavailable"):
        run.begin(ROW, events(8, (0,))[:24])
    log, = env.logs
    assert log["status"] == "error" and log["completed_steps"] == 50
    assert log["timed_steps"] == 25 and log["s_per_step_median"] == 2.


def test_s7_repeated_seed_and_setup_interruption(tiny, env):
    seen = []
    pauses = iter((True, False, True))
    env.kw["stop"] = lambda: next(pauses)
    fit = o.s7_fit_day(tiny, ROW, dict.fromkeys(KEYS, 48), observe=seen.append, **env.kw)
    for _ in range(2):
        with pytest.raises(InterruptedError):
            fit({KEYS[0]: (2,)}, lr=.0001, steps=100, seed=(0, 7, 0, 1))

    def interrupt(key):
        raise KeyboardInterrupt

    fit = o.s7_fit_day(tiny, ROW, dict.fromkeys(KEYS, 48), observe=seen.append, **dict(env.kw, signal=interrupt))
    with pytest.raises(KeyboardInterrupt):
        fit({KEYS[0]: (2,)}, lr=.0001, steps=100, seed=(0, 7, 0, 1))
    assert len({r["attempt_id"] for r in env.logs}) == 3
    assert env.logs == [r for r in seen if r["status"] == "paused"]
    assert [r["timed_steps"] for r in env.logs] == [0, 25, 0]
    assert all(r["seed"] == (0, 7, 0, 1) and r["lr"] == .0001 for r in env.logs)
    assert env.logs[0]["s_per_step_median"] is None and not env.logs[2]["windows"]
