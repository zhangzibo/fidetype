"""Private generated E2 clock bridge. No metering, persistence or permission.

An independent supervisor verifies T15 terminal receipts and every launch,
then pins head(entry). read_clock returns the journal and independent count.
read_meter returns the latest independent head(entry, events) and a tuple
of cumulative shared active ns at those same boundaries, including T15.
Never derive trusted inputs from the journal being checked. Bind both feeds
to the same study. Include setup, reserved CPU work and shutdown, never
downtime. An interrupted reservation needs an external final charge and
interrupt receipt. Neither fit windows nor checkpoints supply that charge.

Use record_clock for prep and as Batch.attempt's clock sink. Only proceed
after confirmed publication. The caller supplies boundary elapsed readings,
retains separate fit diagnostics and checkpoints, and resolves uncertain
writes. Keep one clock and one batch across retries. Call evaluate with
prep evidence for a pre-grid stop, or without arguments after batch work.
"""
from dataclasses import astuple
from hashlib import sha256
import json

if __package__:
    from . import batch, budget, outcome, stage2 as s
else:
    import batch
    import budget
    import outcome
    import stage2 as s


def head(entry, events=()):
    """Private commitment, including T15 launch breakdown and T12 event identities."""
    rows = ["e2-clock-v1", astuple(entry), [astuple(e) for e in events]]
    return sha256(json.dumps(rows, separators=(",", ":")).encode("ascii")).hexdigest()


class Clock:
    def __init__(self, entry, config, *, entry_sha256, read_clock, read_meter, retain):
        budget.reconcile(entry, config, (), expected_events=0)
        s.require(type(entry_sha256) is str and entry_sha256 == head(entry), "changed T15 entry")
        self._entry, self._config = entry, config
        self._read, self._meter, self._retain = read_clock, read_meter, retain
        self._events = ()
        self._batch = None

    def state(self):
        events, count = self._read()
        state = budget.reconcile(self._entry, self._config, events, expected_events=count)
        pin, totals = self._meter()
        s.require(events[:len(self._events)] == self._events and type(pin) is str
                  and pin == head(self._entry, events) and type(totals) is tuple and len(totals) == count,
                  "changed or incomplete shared clock")
        # Compare every admission, even when a later shutdown total agrees.
        base = self._entry.used_ns
        for event, total in zip(events, totals):
            s.require(type(total) is int and total == base + event.elapsed_ns, "meter mismatch")
            if event.action in ("close", "interrupt"):
                base = total
        self._events = events
        return state

    def read_clock(self):
        self.state()
        return self._events, len(self._events)

    def record_clock(self, event):
        events, count = self.read_clock()
        candidate = events + (event,)
        budget.reconcile(self._entry, self._config, candidate, expected_events=count + 1)
        self._retain(event)
        confirmed, _ = self.read_clock()
        s.require(confirmed == candidate, "unconfirmed clock publication")

    def batch(self, pins, **evidence):
        """Use the existing Batch context manager and its own checkpoint checks."""
        events, _ = self.read_clock()
        s.require(self._batch is None and any(e.action == "finish" and e.part == "grid" for e in events),
                  "expected completed preparation and one batch")
        self._batch = batch.Batch(self._entry, pins, config=self._config, read_clock=self.read_clock, **evidence)
        return self._batch

    def evaluate(self, *, e2=None, status=None, metrics=None, s7_session=None, receipt=None):
        state = self.state()
        capped, pending = state.outcome()
        finished = tuple(e.part for e in self._events if e.action == "finish")
        reason = state.stop
        if "grid" in finished:
            s.require(self._batch is not None and e2 is status is metrics is s7_session is receipt is None,
                      "expected original batch evidence")
            report = self._batch.evaluate()
        else:
            # Batch requires a successful selection. A cap or registered
            # stop earlier in prep must use the original E2 stop table.
            args = dict(config=self._config, e2=e2, runs={}, ledgers={}, anchors={}, roster=(), cmu={},
                        status=status, metrics=metrics, capped=capped)
            if capped and "guard" not in finished:
                reason = "cap before screen" if "base" in finished else "cap before base"
            if "guard" in finished or reason == "S7 commit floor":
                report = outcome.evaluate_with_screen(s7_session=s7_session, receipt=receipt, **args)
            else:
                s.require(s7_session is receipt is None, "unexpected screen")
                report = outcome.evaluate(calibration_refused=reason == "calibration refusal", **args)

        s.require(report["stop"] == reason and tuple(report["unrun"]) == pending
                  and tuple(report["runs"]) == finished[len(budget.PREP):], "clock and outcome disagree")
        return report
