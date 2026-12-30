"""Generated receipt histories only. No elapsed clock, replay or training."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile as m
from test_budget import H, account, config, journal  # noqa: F401


@pytest.fixture(scope="module")
def e2():
    return m.s._source("e2.py")


def bind(config, events=(), offsets=(), *, rented=False, retain=None):
    entry = account(rented)
    data = SimpleNamespace(events=events, count=len(events), pin=m.head(entry, events),
                           totals=tuple(entry.used_ns + t for t in offsets))
    clock = m.Clock(entry, config, entry_sha256=m.head(entry), read_clock=lambda: (data.events, data.count),
                    read_meter=lambda: (data.pin, data.totals), retain=retain)
    return clock, data


def base(per=.30):
    return dict(status=dict(status="early_stopped", epoch=21, best_per=.2, best_epoch=1, bad=20),
                metrics=[dict(epoch=i, val_per=.2 if i == 1 else per, train_loss=1, val_loss=1)
                         for i in range(1, 22)])


def screen(n):
    counts = (24, 24, 22)
    row = m.s.Session("fixture", counts, ("a"*64, "b"*64, "c"*64), "d"*64, tuple(tuple(range(i)) for i in counts))
    return dict(s7_session=row, receipt=m.outcome.s7.ScreenReceipt(m.s.items(7, row), tuple(i < n for i in range(70))))


START = ((0, "open"), (1, "start", "base"))
BASE = START + ((2, "finish", "base"),)
GUARD = BASE + ((3, "start", "guard"), (4, "finish", "guard"))
GRID = GUARD + ((5, "start", "grid"), (6, "finish", "grid"))


def test_same_total_changed_entry(config):
    entry = account()
    changed = replace(entry, launch_ns=(entry.used_ns - 31, 19, 12))
    m.budget.reconcile(changed, config, (), expected_events=0)
    with pytest.raises(ValueError, match="T15 entry"):
        m.Clock(changed, config, entry_sha256=m.head(entry), read_clock=None, read_meter=None, retain=None)


@pytest.mark.parametrize("fault", ["substitute", "rewind", "count", "charge", "missing", "float", "pin"])
def test_independent_feeds(config, fault):
    events = journal(*BASE, (8*H, "close"))
    clock, data = bind(config, events, (0, 1, 2, 8*H))
    if fault == "substitute":
        data.events = journal(*BASE, (8*H, "interrupt"))
    elif fault == "rewind":
        clock.state()
        data.events, data.count, data.pin, data.totals = (), 0, m.head(account()), ()
    elif fault == "count":
        data.count -= 1
    elif fault == "charge":
        data.totals = (data.totals[0], data.totals[0], *data.totals[2:])
    elif fault == "missing":
        data.totals = data.totals[:-1]
    elif fault == "float":
        data.totals = (*data.totals[:-1], float(data.totals[-1]))
    else:
        data.pin = None
    with pytest.raises(ValueError):
        clock.state()


def test_confirm_each_write(config):
    events = journal(*START)
    seen = []

    def publish(event):
        seen.append(event)
        if event.seq == 1:
            data.events, data.count = events[:1], 1
            data.pin, data.totals = m.head(account(), events[:1]), (account().used_ns,)

    clock, data = bind(config, retain=publish)
    clock.record_clock(events[0])
    with pytest.raises(ValueError):
        clock.record_clock(events[0])
    with pytest.raises(ValueError, match="unconfirmed"):
        clock.record_clock(events[1])
    assert tuple(seen) == events and clock.read_clock() == (events[:1], 1)


@pytest.mark.parametrize("rows,reason,evidence", [
    (START + ((2, "base stop", "base"),), "base stop", base(.31)),
    (BASE + ((3, "start", "guard"), (4, "calibration refusal", "guard")), "calibration refusal", base()),
    (BASE + ((3, "start", "guard"), (4, "S7 commit floor", "guard")), "S7 commit floor", {**base(), **screen(44)}),
    (START[:1], "cap before base", {}),
    (BASE, "cap before screen", base()),
    (GUARD, "cap", {**base(), **screen(45)}),
])
def test_prep_decisions(config, e2, rows, reason, evidence):
    # Shutdown can cross the limit after a registered refusal.
    clock, _ = bind(config, journal(*rows, (8*H, "close")), (*range(len(rows)), 8*H))
    report = clock.evaluate(e2=e2, **evidence)
    assert report["stop"] == reason and not report["runs"]
    assert report["unrun"] == json.loads(config)["execution_order"]
    if not reason.startswith("cap"):
        assert report["outcome"]["label"] == report["amendment_2"]["outcome_amendment_2"]["label"] == "N"


def test_contradictory_or_unfinished(config, e2):
    clock, _ = bind(config, journal(*BASE, (8*H, "close")), (0, 1, 2, 8*H))
    for wrong in ({}, base(.31), {**base(), **screen(45)}):
        with pytest.raises(ValueError):
            clock.evaluate(e2=e2, **wrong)
    for end in ("tick", "interrupt"):
        clock, _ = bind(config, journal(*START, (8*H, end)), (0, 1, 8*H))
        with pytest.raises(ValueError, match="unfinished"):
            clock.evaluate(e2=e2)


@pytest.mark.parametrize("rented", [False, True])
def test_resumed_grid_cap_real_batch(config, e2, rented):
    events = journal(*GRID[:-1], (H, "tick"), (2*H, "interrupt"), (0, "open"),
                     (H, "start", "grid"), (5*H, "finish", "grid"), (6*H, "close"), rented=rented)
    offsets = (*range(6), H, 2*H, 2*H, 3*H, 7*H, 8*H)

    def publish(event):
        data.events += (event,)
        data.count += 1
        data.pin = m.head(account(rented), data.events)
        data.totals += (account(rented).used_ns + 8*H,)

    # Local reaches the cap on shutdown. Rented reaches it at the first
    # arm boundary, so the scheduler publishes only a tick and close.
    if rented:
        events, offsets = events[:-1], offsets[:-1]
    clock, data = bind(config, events, offsets, rented=rented, retain=publish)
    s7 = m.batch.s7
    evidence, route = screen(45), s7.RegisteredRoute(lambda *_: pytest.fail("unexpected decode"))
    grid = dict(lr=.0003, nightly_steps=150, start_commits=45)
    inputs = s7._inputs(evidence["s7_session"], evidence["receipt"], {})
    selection = s7.Selection(s7._digest(grid), "1"*64, "2"*64, inputs, "3"*64, route.identity)
    pin = selection.pin(base="4"*64, assets="5"*64, **base())
    order = json.loads(config)["execution_order"]
    pins = tuple(m.batch.recovery.Pins(name, grid["lr"], pin, "4"*64, "5"*64) for name in order)
    with clock.batch(pins, e2=e2, **base(), **evidence, cmu={}, grid=grid, selection=selection,
                     route=route, roster=((evidence["s7_session"], ()),)*16, read_checkpoints=lambda: ((), 0)) as jobs:
        if rented:
            def blocked(*args):
                pytest.fail("no replay at the cap")
            jobs.attempt(elapsed=lambda _: 6*H, record_clock=clock.record_clock, retain=blocked,
                         fresh=blocked, predict=blocked)
            assert [e.action for e in data.events[-2:]] == ["tick", "close"]
        assert clock.state().used_ns == (30 if rented else 90)*H
        report = clock.evaluate()
        assert report["stop"] == "cap" and report["unrun"] == order and not report["runs"]
        with pytest.raises(ValueError):
            clock.batch(pins)
        data.totals = data.totals[:-1]
        with pytest.raises(ValueError):
            clock.evaluate()


def test_interrupted_arm_no_credit_without_evidence(config):
    order = tuple(json.loads(config)["execution_order"])
    events = journal(*GRID, (7, "start", order[0]), (3*H, "interrupt"), (0, "open"),
                     (5*H-1, "start", order[0]), (5*H+7, "finish", order[0]), (5*H+10, "close"))
    clock, _ = bind(config, events, (*range(8), 3*H, 3*H, 8*H-1, 8*H+7, 8*H+10))
    assert clock.state().outcome() == (True, order[1:])
    with pytest.raises(ValueError, match="batch evidence"):
        clock.evaluate()
