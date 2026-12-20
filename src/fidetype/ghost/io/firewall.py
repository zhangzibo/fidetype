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


@dataclass(frozen=True)
class Result:
    decision: Decision
    value: object = field(default=None, repr=False)


def _time(clock):
    value = clock()
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid local clock")
    return value


class Firewall:
    """Expose only call() to the agent. All callbacks run synchronously on the host.

    preview(name, argument) returns True once the exact call is visible. The host
    then marks the preview and obtains an event from read_event(call_id, t0).
    Use one clock for the marker, event and dispatch.
    """

    def __init__(
        self,
        tools: Mapping[str, tuple[str, Callable[[str], object]]],
        preview: Callable[[str, str], bool],
        read_event: Callable[[str, float], StateEvent | None],
        *,
        clock: Callable[[], float] = monotonic,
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
        self._busy = Lock()

    def _decide(self, name, argument, risk) -> Decision:
        fallback: Decision = "block" if risk == "irreversible" else "confirm"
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
            return decision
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
            decision = self._decide(name, argument, risk)
            # Never retry a tool exception. The tool may already have acted.
            return Result(decision, tool(argument) if decision == "do" else None)
        finally:
            self._busy.release()
