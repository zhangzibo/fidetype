"""Generated T12 rehearsal only. One registered replay per Job, one launch per attempt.

Use Job as a context manager across retries. The caller authenticates the entry,
pins, complete clock journal and count, and independently retained latest checkpoint
(None before the first completed day). Supply an already opened reservation.
elapsed(action) gives cumulative simulated nanoseconds, including the final tail
at interrupt or close. The two sinks must retain their receipts before returning.
On uncertain writes, read_clock supplies the authenticated journal and count,
and read_checkpoint supplies the independently retained latest checkpoint.
If the clock cannot be read, settle shutdown externally before retrying.
No measured clock, path selection, launch, fit timing or authorization here.
"""
from dataclasses import dataclass, replace
from tempfile import TemporaryDirectory

if __package__:
    from . import budget, recovery, stage2 as s
else:
    import budget
    import recovery
    import stage2 as s


@dataclass(frozen=True, repr=False)
class Checkpoint:
    name: str
    launch: int
    tick: int
    day: int
    digest: str
    ledger_id: str
    seq: int
    head: str

    def __post_init__(self):
        s.require(all(type(x) is int and x > 0 for x in (self.launch, self.tick, self.day, self.seq))
                  and 8 <= self.day <= 23 and all(type(x) is str and x for x in
                                                 (self.name, self.digest, self.ledger_id, self.head)),
                  "invalid checkpoint receipt")


class Job:
    def __init__(self, entry, config, pins: recovery.Pins):
        s.require(type(pins) is recovery.Pins and type(pins.name) is str, "expected run pins")
        self._entry, self._config, self._pins = entry, config, pins
        self._clock, self._last = (), None
        self._pending_clock = self._pending_checkpoint = self._terminal = None
        self._capped_close = False
        self._scratch = TemporaryDirectory()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._scratch.cleanup()

    def attempt(self, events: tuple[budget.Receipt, ...], *, expected_events: int, resume: Checkpoint | None,
                elapsed, record_clock, retain, fresh, inputs, predict, read_clock=None, read_checkpoint=None,
                prepare=None):
        """Return completed Sessions and closed Budget, or (None, Budget) at the cap.

        inputs(day) supplies just that day's row and checks. Retry unfinished
        work with a new open. After a lost close, supply the closed journal
        and final checkpoint to collect the result without another start.
        Optional prepare(launch) runs between the preliminary and final
        admission checks. Both sample elapsed("start") on the same clock.
        """
        name = self._pins.name
        state = budget.reconcile(self._entry, self._config, events, expected_events=expected_events)
        prefix = len(self._clock)
        s.require(events[:prefix] == self._clock, "expected new reservation for this replay")
        # A failed clock sink may have committed the proposed event. Only a
        # trusted history can distinguish that event from an external shutdown.
        pending = self._pending_clock
        if pending is not None:
            s.require(len(events) > prefix and events[prefix].elapsed_ns >= pending.elapsed_ns
                      and (events[prefix] == pending or events[prefix].action in ("interrupt", "close")),
                      "unresolved clock publication")
            prefix += 1
        if self._pending_checkpoint is not None:
            # An independently supplied matching receipt proves publication.
            # Falling back to the older day needs an authoritative readback.
            latest = read_checkpoint() if read_checkpoint is not None else resume
            s.require((latest is None or type(latest) is Checkpoint)
                      and (latest == self._pending_checkpoint or read_checkpoint is not None and latest == self._last),
                      "unresolved checkpoint receipt")
            self._last, self._pending_checkpoint = latest, None
        s.require((resume is None or type(resume) is Checkpoint) and resume == self._last,
                  "missing or stale checkpoint receipt")
        capped = self._capped_close and state.stop == "cap" and state.pending[:1] == (name,)
        finished = self._terminal is not None and any(e.action == "finish" and e.part == name for e in events[:prefix])
        if capped or finished:
            s.require(state.open_launch is None and events[-1].launch == self._clock[-1].launch
                      and all(e.part is None for e in events[prefix:]),
                      "missing terminal shutdown")
            self._clock, self._pending_clock = events, None
            return self._terminal, state
        s.require(state.open_launch is not None and state.pending[:1] == (name,)
                  and (state.next_part == name or state.stop == "cap")
                  and (not self._clock or state.open_launch > self._clock[-1].launch)
                  and all(e.part != name for e in events[prefix:]), "expected new reservation for this replay")
        self._pending_clock = self._terminal = None
        self._clock = events
        launch = state.open_launch

        def emit(action):
            seq = len(self._clock) + 1
            event = budget.Receipt(seq, launch, self._entry.platform, self._entry.rented, elapsed(action),
                                   action, name if action in ("start", "finish") else None)

            def check(candidate):
                return budget.reconcile(self._entry, self._config, self._clock + (candidate,), expected_events=seq)

            # At the exact admission instant retain a tick instead of a blocked start.
            if action == "start":
                tick = replace(event, action="tick", part=None)
                blocked = check(tick).stop == "cap"
                if not blocked and prepare is not None:
                    prepare(launch)
                    now = elapsed("start")
                    s.require(type(now) is int and now >= tick.elapsed_ns, "regressing preparation clock")
                    event = replace(event, elapsed_ns=now)
                    tick = replace(tick, elapsed_ns=now)
                    blocked = check(tick).stop == "cap"
                if blocked:
                    event = tick
            checked = check(event)
            self._pending_clock = event
            record_clock(replace(event))
            self._clock += (event,)
            self._pending_clock = None
            return checked

        directory = self._scratch.name
        run = None
        try:
            if emit("start").active == name:
                if resume is None:
                    run = recovery.Sessions(fresh(), self._pins)
                else:
                    anchor = dict(ledger_id=resume.ledger_id, seq=resume.seq, hash=resume.head)
                    run = recovery.restore(directory, digest=resume.digest, anchor=anchor,
                                           pins=self._pins, fresh=fresh)
                    s.require(len(run.days) == resume.day - 7, "wrong recovery day")
                for day in range(8 + len(run.days), 24):
                    run.day(*inputs(day), predict)
                    digest = run.save(directory)
                    anchor = run.replay.b.loop.ledger.anchor()
                    emit("tick")
                    receipt = Checkpoint(name, launch, len(self._clock), day, digest,
                                         anchor["ledger_id"], anchor["seq"], anchor["hash"])
                    self._pending_checkpoint = receipt
                    retain(replace(receipt))
                    self._last, self._pending_checkpoint = receipt, None
                self._terminal = run
                emit("finish")
        except (Exception, KeyboardInterrupt):
            if self._pending_clock is not None:
                if read_clock is None:
                    raise
                retained, count = read_clock()
                budget.reconcile(self._entry, self._config, retained, expected_events=count)
                s.require(retained in (self._clock, self._clock + (self._pending_clock,)),
                          "unresolved clock publication")
                self._clock, self._pending_clock = retained, None
            emit("interrupt")
            raise
        # A blocked start has no finish receipt or replay object to recover.
        self._capped_close = run is None
        closed = emit("close")
        self._capped_close = False
        return run, closed
