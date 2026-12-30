"""Generated reservations and faulting memory sinks. No model or replay."""
from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clock_recovery import Clock, reconcile as m
from test_budget import H, account, config, journal  # noqa: F401
from test_reconcile import BASE, GRID, START, base, e2, screen  # noqa: F401


class Feed:
    def __init__(self, config, rows, fail, recorded):
        self.rows, self.fail, self.recorded = journal(*rows), fail, recorded
        self.offers = []
        self.offset = 0
        self.clock = Clock(account(), config, entry_sha256=m.head(account()),
                           read_clock=lambda: (self.rows, len(self.rows)),
                           read_meter=self.meter, retain=self.write)

    def meter(self):
        if self.fail == "readback" and self.offers:
            return None, ()
        base, totals = account().used_ns, []
        for row in self.rows:
            totals.append(base + row.elapsed_ns)
            if row.action in ("interrupt", "close"):
                base = totals[-1]
        return m.head(account(), self.rows), (*totals[:-1], totals[-1] + self.offset) if totals else ()

    def write(self, row):
        self.offers.append(row)
        if row.action == self.fail:
            self.pin = m.head(account(), self.rows + (row,))
            if self.recorded:
                self.rows += (row,)
            raise InterruptedError
        self.rows += (row,)

    def shutdown(self, ns):
        self.rows += (replace(self.rows[-1], seq=len(self.rows)+1, elapsed_ns=ns, action="interrupt", part=None),)

    def settle(self, ns):
        return self.clock.settle(proposed_sha256=self.pin, recorded=self.recorded, final_ns=ns)


@pytest.mark.parametrize("recorded", [False, True])
@pytest.mark.parametrize("part,rows", [("base", START), ("grid", GRID[:-1])])
def test_no_inferred_finish(config, recorded, part, rows):
    feed = Feed(config, rows, "finish", recorded)
    event = journal(*rows, (H, "finish", part))[-1]
    with pytest.raises(InterruptedError):
        feed.clock.record_clock(event)
    with pytest.raises(ValueError):
        feed.settle(2*H)  # no shutdown yet
    feed.shutdown(2*H)
    with pytest.raises(ValueError):
        feed.clock.record_clock(event)
    with pytest.raises(ValueError):
        feed.clock.evaluate()
    state = feed.settle(2*H)
    assert state.used_ns == account().used_ns + 2*H and feed.offers == [event]
    if not recorded and part == "base":
        assert state.stop == "partial base"
        with pytest.raises(ValueError):
            state.outcome()
    else:
        successor = "guard" if part == "base" else state.pending[0]
        assert state.next_part == (successor if recorded else part)
    with pytest.raises(ValueError):
        feed.settle(2*H)


@pytest.mark.parametrize("recorded", [False, True])
def test_uncertain_open_requires_full_charge(config, recorded):
    feed = Feed(config, (), "open", recorded)
    event, = journal(*START[:1])
    with pytest.raises(InterruptedError):
        feed.clock.record_clock(event)
    with pytest.raises(ValueError):
        feed.settle(8*H)
    feed.rows = (event,)  # independently confirmed reservation
    feed.shutdown(8*H)
    assert feed.settle(8*H).stop == "cap" and feed.offers == [event]


@pytest.mark.parametrize("fault", ["pin", "bool", "absent", "float", "short", "stale", "meter",
                                   "extra", "substitute", "recorded"])
def test_refuse_ambiguous_settlement(config, fault):
    feed = Feed(config, BASE, "tick", False)
    event = journal(*BASE, (H, "tick"))[-1]
    with pytest.raises(InterruptedError):
        feed.clock.record_clock(event)
    final = dict(absent=None, float=float(2*H), short=H-1, stale=2*H+1).get(fault, 2*H)
    if fault == "pin":
        feed.pin = m.head(account(), feed.rows)
    if fault == "bool":
        feed.recorded = 0
    if fault == "recorded":
        feed.recorded = True
    if fault == "meter":
        feed.offset = 1
    if fault == "substitute":
        feed.rows += (replace(event, elapsed_ns=H+1),)
    feed.shutdown(H-1 if fault == "short" else 2*H)
    if fault == "extra":
        feed.rows += (replace(feed.rows[0], seq=len(feed.rows)+1, launch=2),)
    with pytest.raises(ValueError):
        feed.settle(final)
    with pytest.raises(ValueError, match="unresolved"):
        feed.clock.state()


def test_failed_readback_and_lost_stop(config):
    event = journal(*START, (H, "base stop", "base"))[-1]
    feed = Feed(config, START, "base stop", False)
    with pytest.raises(InterruptedError):
        feed.clock.record_clock(event)
    feed.shutdown(2*H)
    with pytest.raises(ValueError, match="missing stop"):
        feed.settle(2*H)
    feed = Feed(config, START, "readback", True)
    with pytest.raises(ValueError):
        feed.clock.record_clock(event)
    feed.pin = m.head(account(), feed.rows)
    feed.fail = None
    feed.shutdown(2*H)
    assert feed.settle(2*H).stop == "base stop"


def forbidden(*args):
    pytest.fail("unexpected work")


@pytest.mark.parametrize("recorded", [False, True])
@pytest.mark.parametrize("action", ["close", "start", "interrupt"])
def test_job_sink_failure(config, recorded, action):
    feed = Feed(config, GRID, action, recorded)
    clock = feed.clock
    name = clock.state().pending[0]
    pins = m.batch.recovery.Pins(name, .0003, "1"*64, "2"*64, "3"*64)

    def prepare(_):
        if action == "interrupt":
            raise InterruptedError

    with m.batch.schedule.Job(account(), config, pins) as job:
        def attempt(elapsed):
            events, n = clock.read_clock()
            return job.attempt(events, expected_events=n, resume=None, elapsed=elapsed,
                               read_clock=clock.read_clock, record_clock=clock.record_clock,
                               prepare=prepare, fresh=forbidden, inputs=forbidden, retain=forbidden, predict=forbidden)

        with pytest.raises((InterruptedError, ValueError)):
            attempt(lambda _: 8*H if action == "close" else H)
        assert feed.offers[-1].action == action
        with pytest.raises(ValueError, match="unresolved"):
            clock.read_clock()
        if action == "start" or not recorded:
            feed.shutdown(8*H if action == "close" else 2*H)
        final = feed.rows[-1].elapsed_ns
        if recorded and action != "start":
            with pytest.raises(ValueError):
                feed.settle(final+1)
        state = feed.settle(final)
        assert state.used_ns == account().used_ns + final and state.pending[0] == name
        if action == "close":
            # Job can collect the closed terminal without a single new write.
            before = tuple(feed.offers)
            assert attempt(forbidden) == (None, state)
            assert tuple(feed.offers) == before and state.stop == "cap"
        else:
            assert state.next_part == name
            with pytest.raises(ValueError):
                attempt(forbidden)  # an interrupted reservation cannot be reused


def live_batch(feed, e2, read_checkpoints):
    clock, s7 = feed.clock, m.batch.s7
    order = clock.state().pending
    route = s7.RegisteredRoute(forbidden)
    evidence = screen(45)
    row = evidence["s7_session"]
    grid = dict(lr=.0003, nightly_steps=150, start_commits=45)
    selection = s7.Selection(s7._digest(grid), "1"*64, "2"*64, s7._inputs(row, evidence["receipt"], {}),
                             "3"*64, route.identity)
    pin = selection.pin(base="4"*64, assets="5"*64, **base())
    pins = tuple(m.batch.recovery.Pins(name, grid["lr"], pin, "4"*64, "5"*64) for name in order)
    return clock.batch(pins, e2=e2, **base(), **evidence, cmu={}, grid=grid, selection=selection,
                       route=route, roster=((row, ()),)*16, read_checkpoints=read_checkpoints)


def interrupted(*args):
    raise InterruptedError


@pytest.mark.parametrize("collect", [False, True])
@pytest.mark.parametrize("action,recorded,tail", [
    ("interrupt", False, 0), ("interrupt", True, 0), ("interrupt", False, 1),
    ("tick", False, 0), ("tick", True, 0),
])
def test_batch_interrupted_at_cap(config, e2, action, recorded, tail, collect):
    feed = Feed(config, GRID, action, recorded)
    clock = feed.clock
    order = clock.state().pending

    count = 0
    with live_batch(feed, e2, lambda: ((), count)) as jobs:
        if action == "tick":
            with pytest.raises(ValueError, match="unresolved"):
                jobs.attempt(elapsed=lambda _: 8*H, record_clock=clock.record_clock,
                             retain=forbidden, fresh=forbidden, predict=forbidden)
        else:
            with pytest.raises(InterruptedError):
                jobs.attempt(elapsed=lambda a: H if a == "start" else 8*H-tail,
                             record_clock=clock.record_clock, retain=forbidden, fresh=interrupted, predict=forbidden)
        if action == "tick" or not recorded:
            feed.shutdown(8*H)
        with pytest.raises(ValueError, match="unresolved"):
            clock.evaluate()
        closed = feed.rows
        pending = jobs._job._pending_clock
        jobs._job._pending_clock = replace(pending, elapsed_ns=pending.elapsed_ns-1)
        with pytest.raises(ValueError, match="different pending"):
            feed.settle(8*H)
        jobs._job._pending_clock = pending
        count = 1
        with pytest.raises(ValueError, match="checkpoint history"):
            feed.settle(8*H)
        with pytest.raises(ValueError, match="unresolved"):
            clock.state()
        count = 0
        assert feed.settle(8*H).outcome() == (True, order)
        count = 1
        with pytest.raises(ValueError, match="checkpoint history"):
            clock.evaluate()
        count = 0
        if collect:
            state = jobs.attempt(elapsed=forbidden, record_clock=forbidden, retain=forbidden,
                                 fresh=forbidden, predict=forbidden)
            assert state.outcome() == (True, order)
        report = clock.evaluate()
        assert report["stop"] == "cap" and tuple(report["unrun"]) == order and not report["runs"]
        assert jobs.next_name == order[0] and clock.evaluate() == report
        assert clock.state().used_ns == account().used_ns + 8*H and feed.rows == closed
        assert [e.action for e in feed.offers] == [action]


@pytest.mark.parametrize("writes", [(False,), (True,), (False, True, False), (True, False, True)])
def test_uncertain_retry_opens_at_cap(config, e2, writes):
    feed = Feed(config, GRID, "open", False)
    clock = feed.clock
    order = clock.state().pending
    count = 0
    with live_batch(feed, e2, lambda: ((), count)) as jobs:
        with pytest.raises(InterruptedError):
            jobs.attempt(elapsed=lambda _: H, record_clock=clock.record_clock,
                         retain=forbidden, fresh=interrupted, predict=forbidden)
        assert jobs._job._pending_clock is None and feed.rows[-1].action == "interrupt"
        for i, recorded in enumerate(writes, 1):
            feed.recorded = recorded
            opening = replace(feed.rows[0], seq=len(feed.rows)+1, launch=i+1)
            with pytest.raises(InterruptedError):
                clock.record_clock(opening)
            if not recorded:
                feed.rows += (opening,)
            duration = H if i < len(writes) else (8-i)*H
            feed.shutdown(duration)
            closed = feed.rows
            jobs._job._pending_clock = opening
            with pytest.raises(ValueError, match="different pending"):
                feed.settle(duration)
            jobs._job._pending_clock = None
            if i == len(writes):
                count = 1
                with pytest.raises(ValueError, match="checkpoint history"):
                    feed.settle(duration)
                count = 0
            state = feed.settle(duration)
            assert state.used_ns == account().used_ns + i*H + duration
            assert state.pending == order and jobs.next_name == order[0]
            with pytest.raises(ValueError, match="no unresolved"):
                feed.settle(duration)
            assert feed.rows == closed
        assert state.outcome() == (True, order)
        report = clock.evaluate()
        assert report["stop"] == "cap" and tuple(report["unrun"]) == order and not report["runs"]
        assert clock.evaluate() == report and feed.rows == closed
        assert [e.action for e in feed.offers] == ["interrupt"] + ["open"]*len(writes)


def test_fresh_reservation_after_uncertain_interrupt_and_open(config, e2):
    feed = Feed(config, GRID, "interrupt", True)
    clock = feed.clock
    order = clock.state().pending
    with live_batch(feed, e2, lambda: ((), 0)) as jobs:
        with pytest.raises(InterruptedError):
            jobs.attempt(elapsed=lambda _: H, record_clock=clock.record_clock,
                         retain=forbidden, fresh=interrupted, predict=forbidden)
        assert feed.settle(H).next_part == order[0]
        feed.fail = "open"
        with pytest.raises(InterruptedError):
            clock.record_clock(replace(feed.rows[0], seq=len(feed.rows)+1, launch=2))
        feed.shutdown(2*H)
        assert feed.settle(2*H).next_part == order[0]
        feed.fail = None
        clock.record_clock(replace(feed.rows[0], seq=len(feed.rows)+1, launch=3))
        state = jobs.attempt(elapsed=lambda _: 5*H, record_clock=clock.record_clock,
                             retain=forbidden, fresh=forbidden, predict=forbidden)
        assert state.used_ns == state.cap_ns and state.outcome() == (True, order)
        assert not clock.evaluate()["runs"]
        assert [e.action for e in feed.offers] == ["interrupt", "open", "open", "tick", "close"]


@pytest.mark.parametrize("writes", [(False,), (True,), (False, True, False)])
def test_open_after_accepted_arm(config, e2, monkeypatch, writes):
    feed = Feed(config, GRID, "open", False)
    clock = feed.clock
    first, *remaining = clock.state().pending
    prefix = journal(*GRID, (7, "start", first), *((8+i, "tick") for i in range(16)),
                     (24, "finish", first), (H, "close"))
    entries = [{"body": {"ledger_id": "fixture"}}] + [{"hash": str(i)} for i in range(1, 33)]
    ticks = (e for e in prefix if e.action == "tick")
    receipts = tuple(m.batch.schedule.Checkpoint(first, 1, e.seq, i+8, "digest", "fixture", 2*i+2, str(2*i+2))
                     for i, e in enumerate(ticks))
    days = tuple(SimpleNamespace(run_name=first, selection={"proposals": (None,)}) for _ in receipts)
    loop = SimpleNamespace(ledger=SimpleNamespace(entries=entries))
    body = SimpleNamespace(run=SimpleNamespace(phase="done"), loop=loop)

    # Exercise Batch acceptance, checkpoint history and both suffix checks.
    # Only generated metadata stands in for replay and statistical scoring.
    def report(runs, *, ledgers, anchors, capped, **kwargs):
        assert capped and runs == {first: days} and ledgers == {first: entries}
        assert anchors == {first: dict(ledger_id="fixture", seq=32, hash="32")}
        return dict(stop="cap", runs={first: {}}, unrun=remaining)

    monkeypatch.setattr(m.batch.secondary, "evaluate", report)
    retained = receipts
    with live_batch(feed, e2, lambda: (retained, len(retained))) as jobs:
        feed.rows = prefix
        jobs._receipts = receipts
        jobs._job = SimpleNamespace(_clock=prefix)
        run = SimpleNamespace(pins=jobs._pins[0], days=days, replay=SimpleNamespace(b=body),
                              _boundary=lambda _: None, _initial="fixture")
        jobs._accept(run, run.pins)
        jobs._close_job(prefix)
        assert jobs._job is None and jobs.next_name == remaining[0]
        for i, recorded in enumerate(writes, 1):
            feed.recorded = recorded
            prior = feed.rows
            event = replace(prefix[0], seq=len(feed.rows)+1, launch=i+1)
            with pytest.raises(InterruptedError):
                clock.record_clock(event)
            if not recorded:
                feed.rows += (event,)
            duration = H if i < len(writes) else (8-i)*H
            feed.shutdown(duration)
            jobs._clock = prior[:-1]
            with pytest.raises(ValueError, match="batch prefix"):
                feed.settle(duration)
            jobs._clock = prior
            retained = (*receipts[:-1], replace(receipts[-1], head="changed"))
            with pytest.raises(ValueError, match="checkpoint history"):
                feed.settle(duration)
            assert jobs._clock == prior
            with pytest.raises(ValueError, match="unresolved"):
                clock.evaluate()
            retained = receipts
            state = feed.settle(duration)
            assert state.used_ns == account().used_ns + i*H + duration
            assert state.pending == tuple(remaining) and jobs._job is None
            assert jobs._clock == feed.rows and jobs.next_name == remaining[0]
        closed = feed.rows
        result = clock.evaluate()
        assert tuple(result["runs"]) == (first,) and result["unrun"] == remaining
        assert clock.evaluate() == result and feed.rows == closed and jobs._receipts == receipts
        assert [e.action for e in feed.offers] == ["open"]*len(writes)
