"""Generated T12 supervisor checks for an uncertain clock write.

Use Clock in place of reconcile.Clock, with one exclusive writer. On sink
or confirmation failure stop work. Have the independent supervisor fence
the write, establish whether it landed, and confirm the reservation's
final elapsed ns including shutdown. It must separately bind these facts
to the proposed head (entry plus prior journal plus offered event).

Before settle, the supervisor must account for the launch in both feeds.
Keep a durable close/interrupt unchanged. Otherwise retain only the missing
interrupt, including an authenticated open first if the open itself was
lost. Never reconstruct a missing finish from a checkpoint. A lost stop
decision requires external review. No retries, writes or work in settle.

Keep this instance and any Batch/Job alive. Existing checkpoint, evidence
and cap checks still apply. This is not process recovery, meter custody,
proof of durable storage or permission to resume.
"""
from dataclasses import replace

if __package__:
    from . import reconcile
else:
    import reconcile

require = reconcile.s.require


class Clock(reconcile.Clock):
    def __init__(self, entry, config, *, entry_sha256, read_clock, read_meter, retain):
        self._pending = None

        def offer(event):
            # Called only after the existing admission check. Keep this
            # exact prefix even if readback observes a different successor.
            self._pending = self._events, event
            retain(event)

        super().__init__(entry, config, entry_sha256=entry_sha256, read_clock=read_clock,
                         read_meter=read_meter, retain=offer)
        self._blocked = False

    def state(self):
        require(not self._blocked, "unresolved clock write")
        return super().state()

    def record_clock(self, event):
        try:
            super().record_clock(event)
            self._pending = None
        finally:
            # Also block the scheduler's fallback on ambiguous readback.
            self._blocked = self._pending is not None

    def _check_history(self, expected, state):
        self._blocked = False  # allow Batch to reread the closed clock and checkpoint history
        try:
            require(self._batch._history() == (expected, state), "changed batch history")
        finally:
            self._blocked = True

    def settle(self, *, proposed_sha256, recorded, final_ns):
        """Verify independent resolution and the exact externally closed journal."""
        require(self._blocked, "no unresolved clock write")
        prior, event = self._pending
        offered = prior + (event,)
        require(type(proposed_sha256) is str and proposed_sha256 == reconcile.head(self._entry, offered)
                and type(recorded) is bool and type(final_ns) is int and final_ns >= event.elapsed_ns,
                "invalid clock confirmation")
        require(recorded or event.action not in reconcile.budget.STOPS, "missing stop decision")

        expected = offered if recorded or event.action == "open" else prior
        if recorded and event.action in ("close", "interrupt"):
            require(final_ns == event.elapsed_ns, "changed terminal charge")
        else:
            expected += (replace(event, seq=len(expected)+1, action="interrupt", part=None, elapsed_ns=final_ns),)

        state = super().state()  # includes independent count, latest head and every cumulative charge
        require(self._events == expected and state.open_launch is None, "unconfirmed shutdown")
        batch = self._batch
        if batch is not None and batch._job is None and batch._runs and event.action == "open":
            # Between arms only the authenticated open and shutdown can
            # extend the accepted prefix. Nothing ran in this reservation.
            require(batch._clock == prior and batch._offered is None
                    and state.pending == batch._order[len(batch._runs):], "unexpected batch prefix")
            self._check_history(expected, state)
            batch._clock = expected
        elif (batch is not None and batch._job is not None
              and expected[-1].action == "interrupt" and state.pending[:1] == (batch.next_name,)):
            # Only an unfinished arm can settle this way. A recorded finish
            # still needs the normal Job and Batch completion checks.
            job = batch._job
            # Retry opens come from the supervisor before Job.attempt. Only
            # accept one directly after this job's reconciled interruption.
            if event.action == "open":
                matches = job._pending_clock is None and prior and prior[-1].action == "interrupt"
            else:
                matches = job._pending_clock == event
            require(job._clock == prior and matches, "different pending clock write")
            self._check_history(expected, state)
            if state.stop == "cap":
                # Batch._settle_interrupt closes only after its next history check.
                job._clock, job._pending_clock = expected[:-1], expected[-1]
            else:
                # The next reservation must extend this exact closed prefix.
                job._clock, job._pending_clock = expected, None
        self._pending = None
        self._blocked = False
        return state
