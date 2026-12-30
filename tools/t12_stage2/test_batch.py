"""Generated schedule, actual checkpoints, external attempt records and no training."""
from copy import copy, deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch as m
from test_budget import H, account, journal
from test_outcome import case, labels
from test_recovery import both, build, decoder, inputs, matrix, opt, sources, tiny
from test_schedule import forbidden, reopen

_fit = opt._fit


def seven_rows(tiny):
    base = deepcopy(tiny)
    for key in ("day_W", "day_b"):
        setattr(base, key, torch.nn.Parameter(getattr(tiny, key)[:7].detach().clone()))
    return base


@pytest.fixture
def grid(sources, build, tiny, monkeypatch):
    data = case(sources)
    for key in ("runs", "ledgers", "anchors"):
        del data[key]
    row, _ = inputs(7, 1)
    reference, make = build()
    # The reduced decoder fixture already has 24 slots. Give S7 only the
    # original seven, and exercise the actual paired grid with generated scores.
    base = seven_rows(tiny)

    def calibrate(*args, decode_fn, **kwargs):
        guard = make().b.start
        return m.s7.TrustGuard(guard.config, guard._codec, guard.sheet, decode_fn, guard.audit_text)

    def decode(lp):
        return [{"text": {2: "unit", 3: "two"}.get(int(lp[0].argmax()), "")}]

    def fit(labels, *, lr, **kwargs):
        return lambda k: matrix(2 if k != keys[-1] or lr == .0003 else 3)

    monkeypatch.setattr(m.s7, "calibrate", calibrate)
    keys = m.s.items(7, row)
    trials = tuple(m.s7.Trial(k, 48, "unit", (2,), matrix(2 if 24 <= i < 69 else 4))
                   for i, k in enumerate(keys))
    screens, selections = [], []
    route = m.s7.RegisteredRoute(decode)
    start, summary = m.s7.tune(row, trials, data["cmu"], decode, fit, base=base, route=route,
                               screen_sink=screens.append, selection_sink=selections.append)
    screen, = screens
    selected, = selections
    assert screen.flags == (False,)*24 + (True,)*45 + (False,)
    assert summary["lr"] == .0003 and summary["nightly_steps"] == 150
    pin = reference.pins
    digest = selected.pin(base=pin.base, assets=pin.assets, status=data["status"], metrics=data["metrics"])
    order = tuple(json.loads(sources["config"])["execution_order"])
    pins = tuple(replace(pin, name=name, grid=digest, lr=summary["lr"]) for name in order)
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
        return m.recovery.replay.Replay(run, user, start, **sources)

    args = dict(data, grid=summary, selection=selected, route=route, s7_session=row, receipt=screen,
                read_clock=lambda: (tuple(clock), len(clock)),
                read_checkpoints=lambda: (tuple(receipts), len(receipts)))
    with m.Batch(account(), pins, **args) as batch:
        def attempt(*, change=None, **overrides):
            def create(pin, launch):
                replay = fresh(pin, launch)
                if change:
                    change(replay.b)
                return replay

            kw = dict(elapsed=lambda a: H, record_clock=clock.append, retain=receipts.append,
                      fresh=create, predict=both)
            return batch.attempt(**dict(kw, **overrides))
        yield batch, attempt, order, clock, receipts, records, observations, pins, args


def terminal_report(batch):
    # Observe the real reporting path without evaluating the evidence twice.
    primary = m.secondary.outcome
    with patch.object(m.secondary, "evaluate", wraps=m.secondary.evaluate) as supplement, \
            patch.object(primary, "evaluate", wraps=primary.evaluate) as table:
        report = batch.evaluate()
    assert supplement.call_count == table.call_count == 1
    payload = json.dumps(report, allow_nan=False)
    assert all(key not in payload for key in ('"events"', '"truth"', '"top1"', '"offered"', '"unit"',
                                               '"two"', '"ledger_id"', '"attempt_id"', '"trained_on"'))
    return report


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
    report = terminal_report(batch)
    assert tuple(report["runs"]) == order[:count] and tuple(report["unrun"]) == order[count:]
    assert "attempt_id" not in json.dumps(report)
    for name, run in report["runs"].items():
        summary = run["secondary"]
        assert summary["all"]["n_items"] == run["p2b"]["items"] == 16
        assert summary["last_third"]["n_items"] == 5
        assert summary["all"]["commits"] == run["p2b"]["commits"]
        assert summary["all"]["live"]["wer"] == summary["all"]["live"]["per"] == 0
        assert sum(summary["labels_by_phase_source"].values()) == 16 * 70
        if name.startswith("F-"):
            assert summary["last_third"]["learning_view"]["wer"] is None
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
    report = terminal_report(batch)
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

    def lost_ack(event):
        clock.append(event)
        if event.action == "interrupt":
            raise OSError("lost acknowledgement")

    with pytest.raises(OSError, match="lost acknowledgement"):
        attempt(elapsed=lambda a: 8*H + 1 if a == "interrupt" else H,
                record_clock=lost_ack, predict=pause_after_s8)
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


def test_selection_requires_independent_pins_and_matching_evidence(grid):
    *_, pins, args = grid
    for field, other in (("base", "9"*64), ("assets", "8"*64), ("grid", "7"*64), ("lr", .0001)):
        changed = tuple(replace(p, **{field: other}) for p in pins)
        with pytest.raises(ValueError, match="S7 selection"):
            m.Batch(account(), changed, **args)

    receipt, summary = args["receipt"], args["grid"]
    altered = deepcopy(summary)
    altered["by_lr"][0]["edits"] += 1  # same winner
    for change in (dict(grid=altered), dict(grid=dict(summary, lr=.0001)),
                   dict(grid=dict(summary, nightly_steps=300)),
                   dict(selection=replace(args["selection"], model="4"*64)),
                   dict(s7_session=replace(args["s7_session"], archive="5"*64)),
                   dict(receipt=replace(receipt, flags=receipt.flags[::-1])),
                   dict(metrics=[dict(args["metrics"][0], train_loss=.5), *args["metrics"][1:]]),
                   dict(cmu=dict(args["cmu"], extra=["AA"]))):
        with pytest.raises(ValueError, match="S7 selection"):
            m.Batch(account(), pins, **dict(args, **change))


def test_private_selection_follows_tie_and_detects_input_drift(grid, tiny):
    *_, args = grid
    row = args["s7_session"]
    base = seven_rows(tiny)
    trials = tuple(m.s7.Trial(k, 48, "unit", (2,), matrix(2)) for k in m.s.items(7, row))
    selections = []

    def tune(fit):
        return m.s7.tune(row, trials, args["cmu"], args["route"].decode, fit,
                         base=base, route=args["route"], selection_sink=selections.append)[1]

    summary = tune(lambda *a, **kw: None)
    assert summary["lr"] == .0001 and summary["nightly_steps"] == 150
    assert selections[0].grid == m.s7._digest(summary)
    assert set(summary) == {"lr", "nightly_steps", "start_commits", "by_lr"}
    trials[0].lp[1, [1, 2]] = trials[0].lp[1, [2, 1]]
    assert tune(lambda *a, **kw: None) == summary
    assert selections[0].trials != selections[1].trials

    def mutate(*a, **kw):
        with torch.no_grad():
            base.day_b[0].add_(1)

    with pytest.raises(ValueError, match="changed S7 inputs"):
        tune(mutate)
    assert len(selections) == 2


def test_reject_substitutions_before_start(grid):
    batch, attempt, order, clock, receipts, records, *_ = grid

    def wrong_guard(b):
        b.up.guard.config = replace(b.up.guard.config, policy={"commit_p": .8})

    def wrong_route(b):
        b.start._user_decode = type(b.start._user_decode)(forbidden)

    def wrong_base(b):
        with torch.no_grad():
            b.live.model.out.bias.add_(1)

    def wrong_extension(b):
        with torch.no_grad():
            b.live.model.day_b[8].zero_()

    for change in (wrong_base, wrong_extension, wrong_guard, wrong_route,
                   lambda b: setattr(b.run, "lr", .0001),
                   lambda b: setattr(b.run.labels, "cmu", {})):
        with pytest.raises(ValueError, match="replay inputs|replay extension"):
            attempt(change=change, elapsed=lambda a: 1, predict=forbidden)
        assert clock[-1].action == "interrupt" and clock[-2].part != order[0]
        assert not receipts and not records and batch.next_name == order[0]
        reopen(clock)
    # The external publication callback must not be able to swap the checked state.
    made = []

    def mutate(event):
        clock.append(event)
        if event.action == "start":
            wrong_base(made[0])

    with pytest.raises(ValueError, match="replay inputs"):
        attempt(change=made.append, elapsed=lambda a: 1, record_clock=mutate, predict=forbidden)
    assert not receipts and not records
    reopen(clock)
    attempt()
    reopen(clock)
    with pytest.raises(ValueError, match="replay inputs"):
        attempt(change=wrong_base, predict=forbidden)
    assert len(receipts) == 16 and not records and batch.next_name == order[1]
    assert clock[-1].action == "interrupt" and clock[-2].action == "open"


def pause_after_s8(version, key):
    if key[0] == 9:
        raise InterruptedError
    return both(version, key)


def test_registered_route_is_independent(grid):
    _, attempt, _, clock, receipts, _, _, pins, args = grid
    selected, route = args["selection"], args["route"]
    other = replace(route, decode=forbidden)
    assert other.identity != route.identity
    with pytest.raises(ValueError, match="S7 selection"):
        m.Batch(account(), pins, **dict(args, route=other))
    swapped = replace(selected, route_id=other.identity)
    with pytest.raises(ValueError, match="S7 selection"):
        m.Batch(account(), pins, **dict(args, route=other, selection=swapped))

    def change(b):
        tap = route.tap_type(forbidden)
        for parent, key in ((b, "start"), (b.up, "guard")):
            g = getattr(parent, key)
            setattr(parent, key, m.s7.TrustGuard(g.config, g._codec, g.sheet, tap, g.audit_text))

    with pytest.raises(ValueError, match="guard route"):
        attempt(change=change, predict=forbidden)
    assert clock[-1].action == "interrupt" and clock[-2].action != "start" and not receipts


@pytest.mark.parametrize("resume", [False, True])
def test_cap_during_preparation(grid, resume):
    batch, attempt, order, clock, receipts, *_ = grid
    if resume:
        with pytest.raises(InterruptedError):
            attempt(predict=pause_after_s8)
        reopen(clock)
    prior = tuple(receipts)
    left = (7 if resume else 8)*H
    now = left-1

    def prepare(b):
        nonlocal now
        now = left

    state = attempt(change=prepare, elapsed=lambda action: now, predict=forbidden)
    assert [e.action for e in clock[-2:]] == ["tick", "close"]
    assert clock[-2].elapsed_ns == left and tuple(receipts) == prior
    assert state.outcome() == (True, order) and not batch.evaluate()["runs"]


def test_start_charges_preparation(grid):
    _, attempt, _, clock, receipts, *_ = grid
    now = H

    def prepare(b):
        nonlocal now
        now = 2*H

    with pytest.raises(InterruptedError):
        attempt(change=prepare, elapsed=lambda action: now, predict=pause_after_s8)
    assert clock[-3].action == "start" and clock[-3].elapsed_ns == 2*H
    assert [r.day for r in receipts] == [8]


@pytest.mark.parametrize("case", ["hidden", "dropout", "batch_first", "_layer", "_nocommit_layer"])
def test_effective_replay_identity(grid, case):
    batch, attempt, order, clock, receipts, *_ = grid
    if case == "batch_first":
        with pytest.raises(InterruptedError):
            attempt(predict=pause_after_s8)
        reopen(clock)
    prior = tuple(receipts)

    def substitute(b):
        if case == "dropout":
            b.live.model.drop.train()
        elif case == "batch_first":
            b.live.model.grus[0].batch_first = False
        elif case in ("_layer", "_nocommit_layer"):
            g = b.up.guard
            before = m.s7._digest(g.to_dict())
            if case == "_nocommit_layer":
                g._nocommit_layer = copy(g._layer)
            getattr(g, case).incremental = forbidden
            assert m.s7._digest(g.to_dict()) == before
        else:
            g = b.up.guard
            other = m.s7.TrustGuard(g.config, g._codec, g.sheet, forbidden, g.audit_text)
            other._user_decode = g._user_decode
            b.up.guard = other

    with pytest.raises(ValueError, match="route|architecture|evaluation"):
        attempt(change=substitute, predict=forbidden)
    assert tuple(receipts) == prior and batch.next_name == order[0]
    assert clock[-1].action == "interrupt" and clock[-2].action != "start"
