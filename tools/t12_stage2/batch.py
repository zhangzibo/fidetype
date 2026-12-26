"""Generated replay grid only. No launcher, measured clock or input loader.

Keep one Batch context across attempts. The caller authenticates the preparation
evidence and pins. pins.grid is the independently retained Selection.pin for
the reviewed S7 grid, base checkpoint and assets manifest. Supply the actual
grid returned by tune and the independently retained RegisteredRoute.
read_clock and read_checkpoints each return the complete
ordered tuple and its independent count. Open a reservation externally before
each attempt, retaining interrupted charges. fresh(pins, launch) binds new
callbacks including external fit records and timing observers for that launch.
Only evaluate() can produce a table, after final clock reconciliation.
"""
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace

if __package__:
    from . import budget, outcome, recovery, s7, schedule, stage2 as s
else:
    import budget
    import outcome
    import recovery
    import s7
    import schedule
    import stage2 as s


class Batch:
    def __init__(self, entry, pins, *, config, e2, status, metrics, s7_session, receipt, roster, cmu,
                 grid, selection, route, read_clock, read_checkpoints):
        order = budget.reconcile(entry, config, (), expected_events=0).pending
        s.require(type(pins) is tuple and len(pins) == len(order) == 24
                  and all(type(p) is recovery.Pins and type(p.lr) is float and p == replace(pins[0], name=name)
                          for p, name in zip(pins, order)), "expected registered grid pins")
        s.check_terminal(status, metrics)
        s.require(type(s7_session) is s.Session and type(receipt) is outcome.s7.ScreenReceipt,
                  "expected S7 session and receipt")
        keys = s.items(7, s7_session)
        s.require(len(set(keys)) == len(keys) and type(receipt.keys) is tuple and receipt.keys == keys
                  and all(type(k) is tuple and type(k[0]) is type(k[2]) is int and type(k[1]) is str
                          for k in receipt.keys)
                  and type(receipt.flags) is tuple, "wrong S7 screen")
        s.pre_replay(receipt.flags, len(keys))
        pin = pins[0]
        s.require(type(selection) is s7.Selection and type(grid) is dict
                  and type(route) is s7.RegisteredRoute and route.identity == selection.route_id
                  and selection.pin(base=pin.base, assets=pin.assets, status=status, metrics=metrics) == pin.grid
                  and selection.inputs == s7._inputs(s7_session, receipt, cmu)
                  and selection.grid == s7._digest(grid) and grid["lr"] == pin.lr
                  and grid["nightly_steps"] == 150 and grid["start_commits"] == sum(receipt.flags),
                  "unverified S7 selection")
        self._selection, self._route = selection, route
        roster = tuple((row, tuple(checks)) for row, checks in roster)
        s.require(len(roster) == 16, "incomplete replay roster")
        self._evidence = deepcopy(dict(config=config, e2=e2, status=status, metrics=metrics, cmu=cmu,
                                       s7_session=s7_session, receipt=receipt, roster=roster))
        self._entry, self._pins, self._order = entry, pins, order
        self._read_clock, self._read_checkpoints = read_clock, read_checkpoints
        self._clock = self._receipts = ()
        self._offered = self._job = self._initial = None
        self._runs, self._ledgers, self._anchors = {}, {}, {}
        self._stack = ExitStack()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._stack.close()

    @property
    def next_name(self):
        """First unfinished arm. Check the returned Budget for a stop before opening again."""
        remaining = self._order[len(self._runs):]
        return remaining[0] if remaining else None

    def _history(self):
        events, count = self._read_clock()
        state = budget.reconcile(self._entry, self._evidence["config"], events, expected_events=count)
        s.require(events[:len(self._clock)] == self._clock
                  and tuple(e.part for e in events if e.action == "finish")[:3] == budget.PREP,
                  "missing preparation or changed clock")
        receipts, n = self._read_checkpoints()
        s.require(type(receipts) is tuple and type(n) is int and len(receipts) == n
                  and all(type(r) is schedule.Checkpoint for r in receipts)
                  and (receipts == self._receipts or
                       self._offered is not None and receipts == self._receipts + (self._offered,)),
                  "missing or changed checkpoint history")
        if len(receipts) > len(self._receipts):
            self._receipts += (self._offered,)
        self._offered = None
        return events, state

    def _close_job(self, events):
        self._clock = events
        self._stack.close()
        self._job = None

    def _settle_interrupt(self, events, state):
        # A lost interrupt acknowledgement can leave no budget for a retry.
        # A retained finish still needs Job.attempt to collect the completed run.
        pending = self._job._pending_clock if self._job else None
        if (pending is not None and pending.action == "interrupt" and state.stop == "cap"
                and state.open_launch is None and state.pending == self._order[len(self._runs):]
                and events == self._job._clock + (pending,)):
            self._close_job(events)
            return True
        return False

    def attempt(self, *, elapsed, record_clock, retain, fresh, predict):
        """Advance the next registered arm. Propagate interruptions and retry in this context."""
        events, state = self._history()
        if self._settle_interrupt(events, state):
            return state
        name = self.next_name
        s.require(name is not None, "grid already complete")
        pins = self._pins[len(self._runs)]
        if self._job is None:
            s.require(state.open_launch is not None and state.pending[:1] == (name,),
                      "expected open reservation for next arm")
            self._job = self._stack.enter_context(schedule.Job(self._entry, self._evidence["config"], pins))

        def publish(receipt):
            self._offered = receipt
            retain(replace(receipt))
            self._receipts += (receipt,)
            self._offered = None

        # Job checks the clock first. Validate the exact object it will use
        # before publishing a start, including on the first arm and on resume.
        prepared = None

        def checked():
            b, selected = prepared.b, self._selection
            s.require(b.name == name and b.run.lr == pins.lr and b.live is b.run.live
                      and not b.live.trained_on and not b.live.broken
                      and b.run.labels.cmu == self._evidence["cmu"]
                      and s7._weights(b.live.model, replay=True) == selected.model
                      and all(s7._digest(g.to_dict()) == selected.guard for g in (b.start, b.up.guard)),
                      "changed replay inputs")
            for guard in (b.start, b.up.guard):
                self._route.check(guard)
            return prepared

        def prepare(launch):
            nonlocal prepared
            prepared = fresh(pins, launch)
            checked()
            s.require(self._initial is None or recovery._initial(prepared.b) == self._initial,
                      "changed initial model or guard")

        latest = self._receipts[-1] if self._receipts and self._receipts[-1].name == name else None
        run, closed = self._job.attempt(
            events, expected_events=len(events), resume=latest, elapsed=elapsed, record_clock=record_clock,
            prepare=prepare,
            retain=publish, fresh=checked, inputs=lambda d: self._evidence["roster"][d-8], predict=predict,
            read_clock=self._read_clock, read_checkpoint=lambda: latest)
        events, state = self._history()
        pending = self._order[len(self._runs) + int(run is not None):]
        s.require(events == self._job._clock and state == closed and state.open_launch is None
                  and state.pending == pending, "inconsistent replay clock")
        if run is not None:
            self._accept(run, pins)
        self._close_job(events)
        return closed

    def _accept(self, run, pins):
        receipts = self._receipts[16*len(self._runs):]
        s.require(run.pins == pins and len(run.days) == 16 and run.replay.b.run.phase == "done"
                  and tuple(r.day for r in receipts) == tuple(range(8, 24)), "incomplete or mismatched run")
        entries = run.replay.b.loop.ledger.entries
        seq = 0
        for day, receipt in zip(run.days, receipts, strict=True):
            seq += 2 * len(day.selection["proposals"])
            tick = self._job._clock[receipt.tick - 1]
            s.require(day.run_name == receipt.name == pins.name and receipt.seq == seq
                      and tick.action == "tick" and tick.launch == receipt.launch
                      and receipt.ledger_id == entries[0]["body"]["ledger_id"]
                      and receipt.head == entries[seq]["hash"], "wrong session anchor")
        last = receipts[-1]
        anchor = dict(ledger_id=last.ledger_id, seq=last.seq, hash=last.head)
        run._boundary(anchor)
        self._initial = run._initial
        self._runs[pins.name] = run.days
        self._ledgers[pins.name] = entries
        self._anchors[pins.name] = anchor

    def evaluate(self):
        events, state = self._history()
        capped, pending = state.outcome()
        self._settle_interrupt(events, state)
        # Preparation itself can exhaust the budget before the first Job.
        prep_only = capped and not self._clock and self._job is None and all(
            e.part is None or e.part in budget.PREP for e in events)
        s.require(pending == self._order[len(self._runs):] and state.stop in (None, "cap")
                  and (prep_only or events == (self._job._clock if self._job else self._clock)),
                  "unverified replay suffix")
        self._clock = events
        report = outcome.evaluate_with_screen(self._runs, ledgers=self._ledgers, anchors=self._anchors,
                                              capped=capped, **self._evidence)
        s.require(tuple(report["unrun"]) == pending and tuple(report["runs"]) == tuple(self._runs),
                  "outcome does not match clock")
        return report
