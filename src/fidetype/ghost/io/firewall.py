"""Single-flight local tool calls. Only the host supplies tools, previews and events."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import math
from threading import Lock
from time import monotonic
from uuid import uuid4

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.action_gate import Decision, THRESHOLDS, route
from fidetype.ghost.io.events import dumps, loads

WINDOW = 0.8
MAX_DELAY = 0.25
CONFIRM_TIMEOUT = 30.0


@dataclass(frozen=True, slots=True, repr=False, eq=False)
class Challenge:
    """Host-only prompt for one exact call. expires_at uses the firewall clock."""

    name: str
    argument: str
    risk: str
    binding: str
    expires_at: float


@dataclass(frozen=True, slots=True, repr=False)
class Approval:
    """Return Approval(challenge, approved=True) only on an explicit human yes."""

    challenge: Challenge
    approved: bool


@dataclass(frozen=True)
class Result:
    decision: Decision
    value: object = field(default=None, repr=False)
    confirmed: bool = False


def _time(clock):
    value = clock()
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid local clock")
    return value


class Firewall:
    """Expose only call() to the agent. All callbacks run synchronously on the host.

    preview(name, argument) returns True once the exact call is visible. The host
    then marks the preview and obtains an event from read_event(call_id, t0).
    Use one clock for the marker, event and dispatch. Optional confirm(challenge)
    asks the human independently of the agent. Return Approval with that exact
    challenge, or None to decline. The host must bound its synchronous wait.
    Only the host sees the challenge. A confirmed call keeps decision "confirm".
    """

    def __init__(
        self,
        tools: Mapping[str, tuple[str, Callable[[str], object]]],
        preview: Callable[[str, str], bool],
        read_event: Callable[[str, float], StateEvent | None],
        *,
        clock: Callable[[], float] = monotonic,
        confirm: Callable[[Challenge], Approval | None] | None = None,
    ):
        self._tools = {}
        for name, (risk, tool) in tools.items():
            if (type(name) is not str or not name or type(risk) is not str
                    or risk not in THRESHOLDS or not callable(tool)):
                raise ValueError("invalid tool registration")
            self._tools[name] = (risk, tool)
        self._preview = preview
        self._read_event = read_event
        self._clock = clock
        self._confirm = confirm
        self._busy = Lock()

    def _approved(self, name: str, argument: str, risk: str, now: float) -> bool:
        if self._confirm is None:
            return False
        try:
            # Human response time starts only after the event has passed its
            # own freshness check. A reply is valid only on this call stack.
            expires = now + CONFIRM_TIMEOUT
            if not now < expires:
                return False
            binding = uuid4().hex
            prompt = Challenge(name, argument, risk, binding, expires)
            answer = self._confirm(prompt)
            return (type(answer) is Approval and answer.challenge is prompt
                    and answer.approved is True
                    and prompt.name is name and prompt.argument is argument
                    and prompt.risk is risk and prompt.binding is binding
                    and prompt.expires_at is expires
                    and now <= _time(self._clock) < expires)
        except Exception:
            return False

    def _decide(self, name: str, argument: str, risk: str) -> Result:
        fallback = Result("block" if risk == "irreversible" else "confirm")
        try:
            if self._preview(name, argument) is not True:
                return fallback
            call_id = uuid4().hex
            start = _time(self._clock)
            event = self._read_event(call_id, start)
            if (type(event) is not StateEvent or event.sources != ("eeg",)
                    or not isinstance(event.provenance, Mapping)):
                return fallback
            # Validate without coercing flags or numbers. Snapshot the mutable
            # provenance before checking the binding and routing the same event.
            event = loads(dumps(event))
            if (event.provenance.get("call_id") != call_id or event.t0 != start
                    or event.t1 != start + WINDOW):
                return fallback
            decision = route(event, risk)
            now = _time(self._clock)
            # A late emission must not make an old window fresh again.
            if not event.t_emit <= now <= event.t1 + MAX_DELAY:
                return fallback
            # route() also returns "confirm" on signal faults. Those holds
            # must never open the host confirmation channel.
            if decision == "confirm" and not event.abstain and event.provenance.get("quality") == "good":
                return Result(decision, confirmed=self._approved(name, argument, risk, now))
            return Result(decision)
        except Exception:
            # A failed preview, clock, provider or invalid event cannot authorize a call.
            return fallback

    def call(self, name: str, argument: str) -> Result:
        """Decide once for this immutable pair. A hold has no resume or retry token."""
        if type(name) is not str or type(argument) is not str or name not in self._tools:
            return Result("block")
        if not self._busy.acquire(blocking=False):
            return Result("block")
        try:
            risk, tool = self._tools[name]
            result = self._decide(name, argument, risk)
            if result.decision != "do" and not result.confirmed:
                return result
            # Never retry a tool exception. The tool may already have acted.
            return Result(result.decision, tool(argument), result.confirmed)
        finally:
            self._busy.release()
