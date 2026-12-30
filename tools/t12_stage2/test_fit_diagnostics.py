"""Generated callback and checkpoint histories only. No tensor, file or measured clock."""
from dataclasses import replace
from itertools import count
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_diagnostics as m
import optimizer as opt
from test_budget import account, config, journal  # noqa: F401


F, FB = "F-U1-s0", "FB-U1-s0"
LR = .0003


@pytest.fixture
def trace(monkeypatch, config):
    """Use the real optimizer._fit and timing.Attempt, replacing the numerical step."""
    records, observations, ids, rows, saved = [], [], [], [], []
    ticks = count()
    monkeypatch.setattr(m.timing, "_clock", lambda *_: float(next(ticks)**2))

    def launch(name, days, *, start=8, finished=False, lost_tick=False):
        rows.append((0, "open"))
        if not saved:
            rows.extend((0, action, p) for p in m.budget.PREP for action in ("start", "finish"))
        rows.append((0, "start", name))
        number = sum(r[1] == "open" for r in rows)
        for d in range(start, start+days):
            rows.append((1, "tick"))
            saved.append(m.schedule.Checkpoint(name, number, len(rows), d, "generated", "ledger", 2*(d-7), "head"))
        if lost_tick:
            rows.append((1, "tick"))
        if finished:
            rows.extend(((1, "finish", name), (1, "close")))
        else:
            rows.append((1, "interrupt"))

        def fit(d, mode, status="done", steps=None, fault=None, losses=None):
            def simulate(*args, **kw):
                attempt = args[-1]
                attempt.start(None, "cpu")
                for i in range(args[5] if steps is None else steps):
                    loss = float(i+1) if losses is None else losses[i]
                    if not math.isfinite(loss):
                        return opt.Version(None)
                    attempt.completed(loss)
                if status == "paused":
                    raise InterruptedError
                if status == "error":
                    raise RuntimeError
                return opt.Version(None if status == "broken" else object())

            monkeypatch.setattr(opt, "_optimize", simulate)
            key = (d, "generated", 0)
            example = opt.labels.Example(key, 48, key, (2,))
            data = opt.labels.Fit(() if status == "empty" else (example,), ())
            initial = opt.Version(None if status == "inherited_broken" else object())

            def observe(row):
                if row["status"] in ("starting", "empty", "inherited_broken"):
                    ids.append((name, number, row["attempt_id"]))
                if row["status"] == "done" and fault == "before observer":
                    raise InterruptedError
                observations.append(row)
                if row["status"] == "done" and fault == "after observer":
                    raise InterruptedError

            def record(row):
                if fault == "before record":
                    raise InterruptedError
                records.append((name, number, row))
                if fault == "after record":
                    raise InterruptedError

            try:
                opt._fit(initial, data, d, mode, int(name[-1]), LR, torch=None, feed=None, signal=None,
                         stop=None, observe=observe, record=record)
            except (InterruptedError, RuntimeError):
                if fault:
                    raise
                assert status in ("paused", "error")
            assert records[-1][-1]["status"] == status
        return fit

    def evidence():
        return dict(entry=account(), config=config, lr=LR, clock=(journal(*rows), len(rows)),
                    checkpoints=(tuple(saved), len(saved)), attempts=tuple(ids),
                    records=tuple(records), observations=tuple(observations))

    launch(F, 16, finished=True)
    return launch, evidence


@pytest.fixture
def interrupted(trace):
    launch, evidence = trace
    fit = launch(FB, 1)
    fit(8, "day")
    fit(8, "nightly")
    fit(9, "day", "paused", 28)
    return evidence()


def test_same_seed_after_restore_and_terminal_grid_prefix(trace, interrupted):
    launch, evidence = trace
    assert m.check(**interrupted) is None
    fit = launch(FB, 15, start=9, finished=True)
    for d in range(9, 24):
        fit(d, "day")
        fit(d, "nightly")
    args = evidence()
    paused, retry = [r for _, _, r in args["records"][2:4]]
    assert paused["seed"] == retry["seed"] and paused["attempt_id"] != retry["attempt_id"]
    assert (paused["completed_steps"], paused["timed_steps"]) == (28, 25)
    assert len(args["records"]) == 33 and m.check(**args) is None


@pytest.mark.parametrize("lost_tick", [True, False])
def test_unretained_pair_is_repeated_without_inheriting_lost_night(trace, lost_tick):
    launch, evidence = trace
    assert m.check(**evidence()) is None  # F has no fits
    fit = launch(FB, 0, lost_tick=lost_tick)
    fit(8, "day", "empty")
    fit(8, "nightly", "broken", 31)
    fit = launch(FB, 2)
    fit(8, "day", "empty")
    fit(8, "nightly", "broken", 31)
    fit(9, "day", "inherited_broken")
    fit(9, "nightly")
    assert m.check(**evidence()) is None


@pytest.mark.parametrize("status", ["done", "broken"])
def test_empty_night_after_nonempty_day(trace, status):
    launch, evidence = trace
    fit = launch(FB, 1)
    fit(8, "day", status)
    fit(8, "nightly", "empty")
    with pytest.raises(ValueError):
        m.check(**evidence())


@pytest.mark.parametrize("status", ["done", "broken"])
@pytest.mark.parametrize("resume", [False, True])
def test_retained_pool_cannot_disappear(trace, status, resume):
    launch, evidence = trace
    fit = launch(FB, 1 if resume else 2)
    fit(8, "day", "empty")
    fit(8, "nightly", status)
    if resume:
        fit = launch(FB, 1, start=9)
    fit(9, "day", "inherited_broken" if status == "broken" else "empty")
    fit(9, "nightly", "empty")
    with pytest.raises(ValueError):
        m.check(**evidence())


def test_shuffled_day_need_not_supply_a_pool_example(trace):
    from test_labels import CMU, ROW, obs

    launch, evidence = trace
    for name in (FB, "F-U1-s1", "FB-U1-s1"):
        fit = launch(name, 16, finished=True)
        if not name.startswith("F-"):
            for d in range(8, 24):
                fit(d, "day", "empty")
                fit(d, "nightly")
    fit = launch("SH-U1-s0", 4)
    labels = opt.labels.ReplayLabels("SH", 0, CMU)
    for d in range(8, 12):
        rows = [replace(r, feedback=None) for r in obs(d)]
        if d == 11:
            # Only a permutation fits a one-phone target into the longer input.
            rows[0] = replace(rows[0], bins=35, feedback="unit two")
            rows[1] = replace(rows[1], bins=32, feedback="unit")
        assert bool(labels.begin(ROW, rows[:24]).examples) is (d == 11)
        assert not labels.finish(rows[24:]).examples
        fit(d, "day", "done" if d == 11 else "empty")
        fit(d, "nightly", "empty")
    assert m.check(**evidence()) is None


@pytest.mark.parametrize("status,steps", [("paused", 28), ("error", 28), ("broken", 28), ("done", 100)])
def test_impossible_drop_in_cumulative_loss(trace, status, steps):
    launch, evidence = trace
    launch(FB, 0)(8, "day", status, steps)
    args = evidence()
    m.check(**args)
    args["observations"][1]["mean_loss"] = 1000.
    with pytest.raises(ValueError):
        m.check(**args)


def test_roundoff_after_zero_loss_step(trace):
    launch, evidence = trace
    launch(FB, 0)(8, "day", "paused", 26, losses=[.3]*25 + [0.])
    args = evidence()
    _, first, tail = args["observations"]
    assert first["mean_loss"] > tail["mean_loss"]
    assert math.isclose(first["mean_loss"]*25, tail["mean_loss"]*26)
    m.check(**args)


@pytest.mark.parametrize("completed", [0, 24, 25, 28, 99])
@pytest.mark.parametrize("failure", [float("nan"), float("inf")])
def test_failed_step_does_not_enter_loss_mean(trace, completed, failure):
    launch, evidence = trace
    launch(FB, 0)(8, "day", "broken", losses=[1.]*completed + [failure])
    args = evidence()
    row = args["records"][0][-1]
    assert row["completed_steps"] == completed
    assert row["mean_loss"] == (1. if completed else None)
    m.check(**args)
    row["mean_loss"] = args["observations"][-1]["mean_loss"] = failure
    with pytest.raises(ValueError):
        m.check(**args)


@pytest.mark.parametrize("steps", [0, 1, 24, 25, 26, 99, 100])
def test_partial_or_failed_exit(trace, steps):
    launch, evidence = trace
    launch(FB, 0)(8, "day", "error", steps)
    assert m.check(**evidence()) is None


def test_sync_failure_counts_work_without_an_invented_window(trace, monkeypatch):
    launch, evidence = trace
    ticks = iter([0., 50., 50.])

    def clock(*args):
        if (t := next(ticks, None)) is None:
            raise RuntimeError
        return t

    monkeypatch.setattr(m.timing, "_clock", clock)
    launch(FB, 0)(8, "day", "error", 100)
    args = evidence()
    assert args["records"][0][-1]["completed_steps"] == 50
    assert args["records"][0][-1]["timed_steps"] == 25
    assert m.check(**args) is None


def test_generic_final_short_window_is_not_a_replay_recipe(monkeypatch):
    ticks = iter([0., 50., 100., 124.])
    monkeypatch.setattr(m.timing, "_clock", lambda *_: next(ticks))
    attempt = m.timing.Attempt("day", (0, 8, 0, 1), LR, 58)
    attempt.start(None, "cpu")
    for _ in range(58):
        attempt.completed(1.)
    row = attempt.snapshot("done")
    info = dict(attempt.info)
    del info["device"]
    assert row["windows"][-1]["steps"] == 8 and row["s_per_step_median"] == 2.5
    m._snapshot(row, info, "done", "cpu")
    with pytest.raises(ValueError):
        m._attempt(row, (), row["attempt_id"], FB, 8, False, LR, "cpu")


@pytest.mark.parametrize("field,value", [
    ("completed_steps", 99), ("timed_steps", 75), ("requested_steps", 101), ("day_index", 9),
    ("mode", "nightly"), ("window_steps", 50), ("seed", (False, 8, 0, 1)), ("seed", (1, 8, 0, 1)),
    ("lr", .0001), ("gru_backend", "hybrid"), ("feed", "async"), ("device", None),
    ("mean_loss", float("inf")), ("mean_loss", -1.), ("s_per_step_median", 0.), ("status", "empty"), ("extra", 0)])
def test_even_matching_corrupt_terminals_refused(interrupted, field, value):
    r = interrupted["records"][0][-1]
    r[field] = value
    interrupted["observations"][5][field] = value
    with pytest.raises(ValueError):
        m.check(**interrupted)


@pytest.mark.parametrize("field,value", [("steps", True), ("end_step", 26), ("s_per_step", -1.),
                                         ("s_per_step", float("nan")), ("s_per_step", .125)])
def test_observer_window_tamper(interrupted, field, value):
    interrupted["observations"][1]["windows"][0][field] = value
    with pytest.raises(ValueError):
        m.check(**interrupted)


def test_unconfirmed_writes_and_stale_or_reordered_evidence(interrupted):
    a = interrupted
    logs, seen, ids = a["records"], a["observations"], a["attempts"]
    cp, n = a["checkpoints"]
    bad = replace(cp[-1], launch=1)
    for delta in (dict(records=logs[:-1]), dict(observations=seen[:-1]),
                  dict(records=logs[:-1], observations=seen[:-3]), dict(observations=seen[1:]),
                  dict(observations=seen[:1]+seen[2:]), dict(observations=seen+seen[-1:]),
                  dict(attempts=ids[::-1]), dict(attempts=ids[:-1]), dict(records=logs[::-1]),
                  dict(records=((F, 1, logs[0][-1]), *logs[1:])), dict(checkpoints=(cp[:-1], n)),
                  dict(checkpoints=((*cp[:-1], bad), n)), dict(clock=(a["clock"][0][:-1], a["clock"][1]-1))):
        with pytest.raises(ValueError):
            m.check(**dict(a, **delta))


def test_retry_id_must_be_new(trace, interrupted):
    launch, evidence = trace
    launch(FB, 0, start=9)(9, "day", "paused", 28)
    args = evidence()
    m.check(**args)
    uid = interrupted["attempts"][-1][-1]
    args["records"][-1][-1]["attempt_id"] = uid
    for obs in args["observations"][-3:]:
        obs["attempt_id"] = uid
    args["attempts"] = (*args["attempts"][:-1], (FB, 3, uid))
    with pytest.raises(ValueError):
        m.check(**args)


@pytest.mark.parametrize("days,lost", [(1, False), (0, True)])
def test_no_checkpoint_or_tick_credit_for_partial_fit(trace, days, lost):
    launch, evidence = trace
    fit = launch(FB, days, lost_tick=lost)
    fit(8, "day", "done")
    fit(8, "nightly", "paused", 24)
    with pytest.raises(ValueError):
        m.check(**evidence())


@pytest.mark.parametrize("fault", ["before record", "after record", "before observer", "after observer"])
def test_terminal_publication_interrupt(trace, fault):
    launch, evidence = trace
    with pytest.raises(InterruptedError):
        launch(FB, 0)(8, "day", fault=fault)
    if fault == "after observer":
        # Both copies survived. The day was not checkpointed and starts over.
        m.check(**evidence())
        launch(FB, 0)(8, "day", "paused", 0)
        m.check(**evidence())
    else:
        with pytest.raises(ValueError):
            m.check(**evidence())


def test_missing_retry_and_false_launch_bindings(trace, interrupted):
    launch, evidence = trace
    launch(FB, 0, start=9)(9, "day", "paused", 1)
    args = evidence()
    for number in (1, 2, 4):
        name, _, row = args["records"][-1]
        bad = (*args["records"][:-1], (name, number, row))
        with pytest.raises(ValueError):
            m.check(**dict(args, records=bad))
    with pytest.raises(ValueError):
        m.check(**dict(args, records=interrupted["records"], observations=interrupted["observations"]))


def test_no_restart_after_day_23(trace):
    launch, evidence = trace
    fit = launch(FB, 16)
    for d in range(8, 24):
        fit(d, "day", "empty")
        fit(d, "nightly", "empty")
    retry = launch(FB, 0, start=24, finished=True)
    m.check(**evidence())
    retry(23, "day", "empty")
    with pytest.raises(ValueError):
        m.check(**evidence())
