"""Generated schedule, actual checkpoints, external attempt records and no training."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch as m
from test_budget import H, account, journal
from test_outcome import case, labels
from test_recovery import both, build, decoder, inputs, opt, sources, tiny
from test_schedule import forbidden, reopen

_fit = opt._fit


@pytest.fixture
def grid(sources, build, tiny, monkeypatch):
    data = case(sources)
    for key in ("runs", "ledgers", "anchors"):
        del data[key]
    row, _ = inputs(7, 1)
    screen = m.outcome.s7.ScreenReceipt(m.s.items(7, row), (True,)*45 + (False,)*25)
    reference, make = build()
    order = tuple(json.loads(sources["config"])["execution_order"])
    pins = tuple(replace(reference.pins, name=name) for name in order)
    clock = list(journal((0, "open"), *((0, action, part) for part in m.budget.PREP
                                        for action in ("start", "finish"))))
    receipts, records, observations = [], [], []

    # Exercise the real fit envelope. Replace only the numerical work.
    def simulate(start, examples, touched, d, night, *args, **kwargs):
        if d == 9 and not night and not any(r["status"] == "paused" for _, _, r in records):
            raise InterruptedError
        return opt.Version(deepcopy(start.model), touched)

    monkeypatch.setattr(opt, "_fit", _fit)
    monkeypatch.setattr(opt, "_optimize", simulate)

    def fresh(pin, launch):
        arm, user, seed = pin.name.split("-")
        run = opt.ReplayOptimizer(tiny, arm, int(seed[1:]), data["cmu"], pin.lr, torch=torch,
                                  signal=forbidden, stop=lambda: False, observe=observations.append,
                                  record=lambda r: records.append((pin.name, launch, r)))
        return m.recovery.replay.Replay(run, user, make().b.start, **sources)

    args = dict(data, s7_session=row, receipt=screen, read_clock=lambda: (tuple(clock), len(clock)),
                read_checkpoints=lambda: (tuple(receipts), len(receipts)))
    with m.Batch(account(), pins, **args) as batch:
        def attempt(**overrides):
            kw = dict(elapsed=lambda a: H, record_clock=clock.append, retain=receipts.append,
                      fresh=fresh, predict=both)
            return batch.attempt(**dict(kw, **overrides))
        yield batch, attempt, order, clock, receipts, records, observations, pins, args


@pytest.mark.parametrize("count", [4, 24])
def test_registered_grid(grid, count):
    batch, attempt, order, clock, receipts, records, observations, _, _ = grid
    for i, name in enumerate(order[:count]):
        assert batch.next_name == name
        if i:
            reopen(clock)
        if i == 1:
            with pytest.raises(InterruptedError):
                attempt(elapsed=lambda a: 2*H if a == "interrupt" else H)
            assert clock[-1].action == "interrupt" and receipts[-1].day == 8
            with pytest.raises(ValueError, match="unfinished budget"):
                batch.evaluate()
            reopen(clock)
            last = receipts.pop()
            with pytest.raises(ValueError, match="checkpoint"):
                attempt(fresh=forbidden)
            receipts.append(last)
        cost = 1 if count == 24 else (3*H + 1 if i == 3 else H)
        state = attempt(elapsed=lambda a: min(H, cost) if a == "start" else cost)
        assert state.pending == order[i+1:]
        assert [r.day for r in receipts if r.name == name] == list(range(8, 24))

    assert all(clock[r.tick-1].action == "tick" and clock[r.tick-1].launch == r.launch for r in receipts)
    assert len({r["attempt_id"] for _, _, r in records}) == len(records)
    retry = [(launch, r) for name, launch, r in records
             if name == order[1] and r["day_index"] == 9 and r["mode"] == "day"]
    assert [(launch, r["status"]) for launch, r in retry] == [(2, "paused"), (3, "done")]
    assert retry[0][1]["seed"] == retry[1][1]["seed"]
    assert [r for r in observations if r["status"] != "starting"] == [r for _, _, r in records]
    report = batch.evaluate()
    assert tuple(report["runs"]) == order[:count] and tuple(report["unrun"]) == order[count:]
    assert "attempt_id" not in json.dumps(report)
    if count == 24:
        assert batch.next_name is report["stop"] is None and labels(report) == ("B", "B")
    else:
        assert state.used_ns == 90*H + 1 and report["stop"] == "cap"
        assert labels(report) == ("not_determined",)*2 and report["rules"]["P5"] is None
        last = receipts[-1]
        for field, value in (("head", "a"*64), ("day", 22), ("digest", "0"*64), ("tick", 1)):
            receipts[-1] = replace(last, **{field: value})
            with pytest.raises(ValueError, match="checkpoint"):
                batch.evaluate()
        receipts.pop()
        with pytest.raises(ValueError, match="checkpoint"):
            batch.evaluate()
        receipts.append(last)
        clock[-1] = replace(clock[-1], elapsed_ns=clock[-1].elapsed_ns + 1)
        with pytest.raises(ValueError, match="clock"):
            batch.evaluate()


@pytest.mark.parametrize("stage", ["grid", "admission", "partial"])
def test_no_partial_credit_at_cap(grid, stage):
    batch, attempt, order, clock, receipts, _, _, pins, args = grid
    for wrong in (pins[::-1], pins[:-1], (*pins[:-1], replace(pins[-1], base="9"*64))):
        with pytest.raises(ValueError, match="grid pins"):
            m.Batch(account(), wrong, **args)
    if stage == "grid":
        clock.append(replace(clock[-1], seq=len(clock)+1, elapsed_ns=8*H, action="close", part=None))
    elif stage == "admission":
        assert attempt(elapsed=lambda a: 8*H, fresh=forbidden).stop == "cap"
    else:
        def lost_ack(receipt):
            receipts.append(receipt)
            raise InterruptedError

        with pytest.raises(InterruptedError):
            attempt(elapsed=lambda a: 8*H if a == "interrupt" else H, retain=lost_ack)
        assert clock[-1].action == "interrupt" and [r.day for r in receipts] == [8]
    with pytest.raises(ValueError):
        attempt(fresh=forbidden)
    report = batch.evaluate()
    assert not report["runs"] and tuple(report["unrun"]) == order
    assert labels(report) == ("N", "N")
    if stage == "grid":
        clock.pop()
        with pytest.raises(ValueError, match="clock"):
            attempt(fresh=forbidden, record_clock=forbidden)
    if stage != "admission":
        return
    # A reconciled finish outside this batch cannot stand in for an audited replay.
    clock[-2:] = [replace(clock[-2], elapsed_ns=1, action="start", part=order[0]),
                  replace(clock[-1], action="finish", part=order[0]),
                  replace(clock[-1], seq=len(clock)+1)]
    with pytest.raises(ValueError):
        batch.evaluate()


@pytest.mark.parametrize("retry", [False, True])
def test_retained_interrupt_at_cap(grid, retry):
    batch, attempt, order, clock, receipts, *_ = grid

    def pause(version, key):
        if key[0] == 9:
            raise InterruptedError
        return both(version, key)

    def lost_ack(event):
        clock.append(event)
        if event.action == "interrupt":
            raise OSError("lost acknowledgement")

    with pytest.raises(OSError, match="lost acknowledgement"):
        attempt(elapsed=lambda a: 8*H + 1 if a == "interrupt" else H,
                record_clock=lost_ack, predict=pause)
    assert [r.day for r in receipts] == [8] and clock[-1].action == "interrupt"
    terminal = tuple(clock)
    clock[-1] = replace(terminal[-1], elapsed_ns=8*H)
    with pytest.raises(ValueError, match="suffix"):
        batch.evaluate()
    clock[-1] = terminal[-1]
    if retry:
        state = attempt(elapsed=forbidden, record_clock=forbidden, fresh=forbidden, retain=forbidden)
        assert state.outcome() == (True, order) and state.used_ns == 90*H + 1
    report = batch.evaluate()
    assert report["stop"] == "cap" and not report["runs"] and tuple(report["unrun"]) == order
    assert tuple(clock) == terminal
    clock.pop()
    with pytest.raises(ValueError, match="clock"):
        batch.evaluate()


def test_s7_partition_requires_builtin_string(grid):
    *_, pins, args = grid
    receipt = args["receipt"]
    (day, part, i), *rest = receipt.keys
    changed = replace(receipt, keys=((day, np.str_(part), i), *rest))
    assert changed == receipt
    with pytest.raises(ValueError, match="S7 screen"):
        m.Batch(account(), pins, **dict(args, receipt=changed))
