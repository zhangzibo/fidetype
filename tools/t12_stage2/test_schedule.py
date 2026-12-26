"""One generated replay at a time. No measurements or fitting."""
from dataclasses import replace
from pathlib import Path
import sys

import pytest
from fidetype.trust.provenance import verify

pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import schedule as m
from test_budget import H, account, journal
from test_recovery import both, build, decoder, inputs, sources, tiny


def prepared():
    parts = (*m.budget.PREP, "F-U1-s0")
    return list(journal((0, "open"), *((0, action, part) for part in parts for action in ("start", "finish"))))


def reopen(clock):
    last = clock[-1]
    clock.append(m.budget.Receipt(last.seq + 1, last.launch + 1, last.platform, last.rented, 0, "open"))


def forbidden(*args):
    pytest.fail("unexpected work")


@pytest.fixture
def case(build, sources):
    original, fresh = build("FB")
    clock, receipts = prepared(), []
    with m.Job(account(), sources["config"], original.pins) as job:
        def attempt(**overrides):
            args = dict(events=tuple(clock), expected_events=len(clock), resume=receipts[-1] if receipts else None,
                        elapsed=lambda action: H, record_clock=clock.append, retain=receipts.append,
                        fresh=fresh, inputs=inputs, predict=both,
                        read_clock=lambda: (tuple(clock), len(clock)),
                        read_checkpoint=lambda: receipts[-1] if receipts else None)
            return job.attempt(**dict(args, **overrides))
        yield attempt, original, clock, receipts


def test_interrupted_continuity_and_fresh_admission(case, sources):
    attempt, original, clock, receipts = case
    seen = []
    stop_key = inputs(10)[1][70].key

    def stream(day):
        seen.append(day)
        return inputs(day)

    def pause(version, key):
        if key == stop_key:
            raise InterruptedError
        return both(version, key)

    with pytest.raises(InterruptedError):
        attempt(inputs=stream, predict=pause, elapsed=lambda a: 4*H if a == "interrupt" else H)
    assert seen == [8, 9, 10] and [r.day for r in receipts] == [8, 9]
    assert clock[-1].action == "interrupt" and clock[-1].elapsed_ns == 4*H
    with pytest.raises(ValueError):
        attempt(fresh=forbidden)
    reopen(clock)
    run, state = attempt(inputs=stream, elapsed=lambda a: 4*H-1 if a == "start" else 4*H+1)
    assert seen[3:] == list(range(10, 24))
    assert [(e.launch, e.part) for e in clock if e.action == "start" and e.part == run.pins.name] == [
        (1, run.pins.name), (2, run.pins.name)]
    assert [r.day for r in receipts] == list(range(8, 24))
    for r in receipts:
        tick = clock[r.tick-1]
        assert r.name == run.pins.name and tick.action == "tick" and tick.launch == r.launch == 1 + (r.day >= 10)
    assert state.used_ns == state.cap_ns + 1 and state.outcome() == (True, state.pending)
    assert state.pending[0] == "F-U1-s1"
    assert state == m.budget.reconcile(account(), sources["config"], tuple(clock), expected_events=len(clock))
    for d in range(8, 24):
        original.day(*inputs(d), both)
    assert run.days == original.days
    ledger = run.replay.b.loop.ledger
    assert ledger.anchor()["hash"] == receipts[-1].head

    # Independent genesis and salts give different links. Verify each chain before comparison.
    def decisions(log):
        assert verify(log.entries).ok
        return [{k: v for k, v in e["body"].items() if k != "proposal_hash"} for e in log.entries[1:]]

    assert decisions(ledger) == decisions(original.replay.b.loop.ledger)


def test_uninterrupted(case):
    attempt, _, clock, receipts = case
    run, state = attempt()
    assert len(run.days) == len(receipts) == 16
    assert state.next_part == "F-U1-s1" and state.open_launch is None
    assert [e.action for e in clock[-2:]] == ["finish", "close"]


@pytest.mark.parametrize("published", [False, True])
def test_start_publication_error(case, sources, published):
    attempt, _, clock, _ = case

    def record(event):
        if published or event.action != "start":
            clock.append(event)
        if event.action == "start":
            raise InterruptedError

    with pytest.raises(InterruptedError):
        attempt(record_clock=record, fresh=forbidden, elapsed=lambda a: 3*H if a == "interrupt" else H)
    assert clock[-1].action == "interrupt" and (clock[-2].action == "start") is published
    state = m.budget.reconcile(account(), sources["config"], tuple(clock), expected_events=len(clock))
    assert state.used_ns == account().used_ns + 3*H and state.open_launch is None


def test_uncertain_clock_needs_external_shutdown(case):
    attempt, _, clock, _ = case

    def record(event):
        clock.append(event)
        raise InterruptedError

    with pytest.raises(ValueError, match="incomplete clock history"):
        attempt(record_clock=record, read_clock=lambda: (tuple(clock[:-1]), len(clock)), fresh=forbidden)
    assert clock[-1].action == "start"
    with pytest.raises(ValueError):
        attempt(elapsed=forbidden)
    clock.append(replace(clock[-1], seq=len(clock)+1, action="interrupt", part=None, elapsed_ns=7*H))
    reopen(clock)
    run, state = attempt(fresh=forbidden)
    assert run is None and state.used_ns == state.cap_ns


def test_retained_checkpoint_wins_after_lost_ack(case):
    attempt, _, clock, receipts = case

    def retain(receipt):
        receipts.append(receipt)
        if receipt.day == 9:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        attempt(retain=retain)
    reopen(clock)
    with pytest.raises(ValueError, match="checkpoint receipt"):
        attempt(resume=receipts[0], read_checkpoint=None, elapsed=forbidden)
    with pytest.raises(ValueError, match="checkpoint receipt"):
        attempt(resume=receipts[0], elapsed=forbidden)
    seen = []

    def stop(day):
        seen.append(day)
        raise InterruptedError

    with pytest.raises(InterruptedError):
        attempt(inputs=stop)
    assert seen == [10] and [r.day for r in receipts] == [8, 9]


@pytest.mark.parametrize("failure", ["after", "before", "elapsed"])
def test_recover_terminal_after_close_error(case, failure):
    attempt, _, clock, receipts = case

    def record(event):
        if failure == "after" or event.action != "close":
            clock.append(event)
        if event.action == "close":
            raise InterruptedError

    def elapsed(action):
        if action == "close" and failure == "elapsed":
            raise InterruptedError
        return 3*H if action == "close" else H

    with pytest.raises(InterruptedError):
        attempt(record_clock=record, elapsed=elapsed)
    if failure != "after":
        assert clock[-1].action == "finish"
        with pytest.raises(ValueError):
            attempt(elapsed=forbidden)
        clock.append(replace(clock[-1], seq=len(clock)+1, action="close", part=None, elapsed_ns=4*H))
    before = tuple(clock)
    run, state = attempt(elapsed=forbidden, record_clock=forbidden, fresh=forbidden, inputs=forbidden)
    assert tuple(clock) == before and state.open_launch is None and state.next_part == "F-U1-s1"
    assert state.used_ns == account().used_ns + (3 if failure == "after" else 4)*H
    assert len(run.days) == len(receipts) == 16
    assert run.replay.b.loop.ledger.anchor()["hash"] == receipts[-1].head


def test_finish_interrupted_after_last_publication(case):
    attempt, _, clock, receipts = case

    def elapsed(action):
        if action == "finish":
            raise KeyboardInterrupt
        return H

    with pytest.raises(KeyboardInterrupt):
        attempt(elapsed=elapsed)
    assert receipts[-1].day == 23 and clock[-1].action == "interrupt"
    reopen(clock)
    run, state = attempt(inputs=forbidden, predict=forbidden, retain=forbidden)
    assert len(run.days) == 16 and state.next_part == "F-U1-s1"
    assert [e.action for e in clock[-3:]] == ["start", "finish", "close"]


def test_missing_prior_arm_or_unreported_attempt(case):
    attempt, _, clock, _ = case
    history = tuple(clock[:-2])
    interrupted = (*clock, replace(clock[-2], seq=len(clock)+1, part="FB-U1-s0"),
                   replace(clock[-1], seq=len(clock)+2, action="interrupt", part=None),
                   replace(clock[0], seq=len(clock)+3, launch=2))
    for events in (history, interrupted):
        with pytest.raises(ValueError, match="new reservation"):
            attempt(events=events, expected_events=len(events), elapsed=forbidden, fresh=forbidden)


def test_setup_reaches_cap(case):
    attempt, _, clock, receipts = case
    run, state = attempt(elapsed=lambda a: 8*H, fresh=forbidden, inputs=forbidden)
    assert run is None and not receipts and state.stop == "cap" and state.pending[0] == "FB-U1-s0"
    assert [e.action for e in clock[-2:]] == ["tick", "close"]


@pytest.mark.parametrize("failure", ["before", "after", "elapsed"])
def test_capped_close_recovery(case, failure):
    attempt, _, clock, receipts = case

    def elapsed(action):
        if action == "close" and failure == "elapsed":
            raise InterruptedError
        return 8*H + (action == "close")

    def record(event):
        if event.action != "close" or failure == "after":
            clock.append(event)
        if event.action == "close":
            raise InterruptedError

    idle = dict(fresh=forbidden, inputs=forbidden, predict=forbidden, retain=forbidden)
    with pytest.raises(InterruptedError):
        attempt(elapsed=elapsed, record_clock=record, **idle)
    idle.update(elapsed=forbidden, record_clock=forbidden)
    if failure != "after":
        with pytest.raises(ValueError):
            attempt(**idle)
        clock.append(replace(clock[-1], seq=len(clock)+1, action="close", elapsed_ns=8*H+2))
    closed = tuple(clock)
    assert [e.action for e in closed[-2:]] == ["tick", "close"]
    foreign = (*closed[:-2], replace(closed[-2], elapsed_ns=8*H-1), closed[-1])
    with pytest.raises(ValueError):
        attempt(events=foreign, **idle)
    run, state = attempt(**idle)
    assert run is None and not receipts and tuple(clock) == closed
    assert state.used_ns == account().used_ns + closed[-1].elapsed_ns
    assert state.outcome() == (True, state.pending) and state.pending[0] == "FB-U1-s0"


def test_partial_first_day_and_capped_retry(case):
    attempt, _, clock, receipts = case

    def pause(*args):
        raise InterruptedError

    with pytest.raises(InterruptedError):
        attempt(predict=pause, elapsed=lambda a: 7*H if a == "interrupt" else H)
    assert not receipts
    reopen(clock)
    run, state = attempt(fresh=forbidden)
    assert run is None and state.used_ns == state.cap_ns and state.stop == "cap"


def test_resume_requires_latest_receipt_and_clock(case):
    attempt, _, clock, receipts = case

    def retain(r):
        if r.day == 10:
            raise InterruptedError
        receipts.append(r)

    with pytest.raises(InterruptedError):
        attempt(retain=retain)
    assert len(receipts) == 2 and clock[-1].action == "interrupt"
    reopen(clock)
    last = receipts[-1]
    for wrong in (None, receipts[0], vars(last), replace(last, launch=2), replace(last, day=10),
                  replace(last, name="F-U1-s0"), replace(last, tick=last.tick-1),
                  replace(last, digest=receipts[0].digest), replace(last, head=receipts[0].head)):
        with pytest.raises(ValueError, match="checkpoint receipt"):
            attempt(resume=wrong, fresh=forbidden)
    for bad in (dict(launch=True), dict(day=9.), dict(tick=float(last.tick)), dict(seq=True)):
        with pytest.raises(ValueError):
            replace(last, **bad)
    with pytest.raises(ValueError):
        attempt(expected_events=len(clock)+1, fresh=forbidden)
    changed = (*clock[:-2], replace(clock[-2], elapsed_ns=2*H), clock[-1])
    with pytest.raises(ValueError):
        attempt(events=changed, fresh=forbidden)
    with pytest.raises(InterruptedError):
        attempt(retain=retain)
    assert len(receipts) == 2  # the unpublished S10 must be retried
