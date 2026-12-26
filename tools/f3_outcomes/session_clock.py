"""P15-67 §6 active time. No I/O, checkpoint authentication or run authority.

Open Clock(now_ns) at reservation start or pass state= from the latest
independently pinned checkpoint. Use one clock across slots and retries.
The caller verifies source completion before start_target and supplies a
monotonic integer clock. Each run wraps ONE synchronous operation, including
device synchronization. Record its result even if it crossed a limit.

Inspect signal after run or snapshot. Admission raises RuntimeError if a
signal is pending, including one first detected at that boundary. On 'save',
atomically persist the full checkpoint with the clock snapshot and call
saved(state) only after successful publication. On cap,
pause, stop or error, persist elapsed time and mark unfinished work before
leaving. Exit 3 for pause/stop. Resume rebases time, excluding downtime.
Reconciling any uncheckpointed active time after a crash is external.
"""

HOUR = 3600 * 10**9
SAVE_NS = 600 * 10**9
_NEW = object()


def validate_clock(state):
    if (type(state) is not dict or any(type(k) is not str for k in state)
            or state.keys() != {"source_ns", "total_ns", "phase"}
            or type(state["source_ns"]) is not int or type(state["total_ns"]) is not int
            or not 0 <= state["source_ns"] <= state["total_ns"]
            or type(state["phase"]) is not str or state["phase"] not in ("source", "target")
            or (state["phase"] == "source" and state["source_ns"] != state["total_ns"])):
        raise ValueError("invalid session clock")


class Clock:
    def __init__(self, now_ns, *, state=_NEW):
        if state is _NEW:
            state = dict(source_ns=0, total_ns=0, phase="source")
        validate_clock(state)
        self._state = state.copy()
        self._saved = state["total_ns"]
        self._now = now_ns
        self._last = 0
        self._busy = False
        self._request = None
        self._charge(initial=True)

    def _charge(self, *, initial=False):
        # A broken time source leaves no trustworthy end-of-operation charge.
        if self._last is None:
            raise ValueError("unresolved clock failure")
        last, self._last = self._last, None
        now = self._now()
        if type(now) is not int or now < last:
            raise ValueError("invalid or decreasing active clock")
        self._last = now
        delta = 0 if initial else now - last
        self._state["total_ns"] += delta
        if self._state["phase"] == "source":
            self._state["source_ns"] += delta

    @property
    def capped(self):
        return self._state["source_ns"] >= 8 * HOUR or self._state["total_ns"] >= 24 * HOUR

    @property
    def signal(self):
        """At the latest boundary. A terminal signal closes this interval."""
        if self._last is None:
            raise ValueError("unresolved clock failure")
        if self._request:
            return self._request
        if self.capped:
            return "cap"
        if self._state["total_ns"] - self._saved >= SAVE_NS:
            return "save"
        return None

    @property
    def exit_code(self):
        return 3 if self.signal in ("pause", "stop") else None

    def snapshot(self):
        if self._busy:
            raise RuntimeError("operation in progress")
        if self.signal in (None, "save"):
            self._charge()
        return self._state.copy()

    def saved(self, state):
        """Only after durable publication. Failed writes leave the save due."""
        validate_clock(state)
        if self._busy or state != self._state:
            raise ValueError("checkpoint clock mismatch")
        self._saved = state["total_ns"]

    def request(self, reason):
        if type(reason) is not str or reason not in ("pause", "stop"):
            raise ValueError("invalid stop request")
        if not self._busy:
            self.snapshot()
        if not self._request:
            self._request = reason

    def _admit(self, phase):
        if type(phase) is not str or phase != self._state["phase"]:
            raise ValueError("wrong clock phase")
        self.snapshot()
        if self.signal:
            raise RuntimeError(self.signal)

    def start_target(self, *, source_complete):
        if source_complete is not True:
            raise ValueError("incomplete source gate")
        self._admit("source")
        self._state["phase"] = "target"

    def run(self, kind, work, *, phase):
        """Wrap slot setup (also for retries), one step or one evaluation."""
        if (type(kind) is not str or kind not in ("step", "slot", "evaluation")
                or (kind != "step" and phase != "target") or not callable(work)):
            raise ValueError("invalid operation")
        self._admit(phase)
        self._busy = True
        try:
            return work()
        except BaseException:
            self._request = "error"
            raise
        finally:
            self._busy = False
            self._charge()
