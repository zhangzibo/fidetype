"""Pure T12 clock checks. No authorization, persistence or job control.

The caller authenticates the fixed entry, the complete ordered journal
and its independent event count. Record open before work, then check and
retain each start at the actual boundary before executing that part.
Elapsed nanoseconds are cumulative within a reservation, including setup,
CPU decoding and shutdown. Use a trusted final duration even after a crash.
A last checkpoint is never evidence of the end of a reservation.

Use finish for a completed part, or its registered stop reason instead.
Close the launch with close or, after a crash, interrupt. A partial base
requires quarantine and separate review before any restart.
Checkpoint identity, stage evidence and permission to resume are external.
"""
from dataclasses import dataclass
from hashlib import sha1
import json

if __package__:
    from . import stage2 as s
else:
    import stage2 as s


SECOND = 10**9
HOUR = 3600 * SECOND
PREP = ("base", "guard", "grid")
STOPS = {"base stop": "base", "calibration refusal": "guard", "S7 commit floor": "guard"}


@dataclass(frozen=True)
class Entry:
    """Original T15 account on one fixed platform, including interrupted launches."""
    platform: str
    rented: bool
    completed: tuple[str, ...]
    used_ns: int
    launch_ns: tuple[int, ...]


@dataclass(frozen=True)
class Receipt:
    """One-based T12 event and launch numbers. Only part events carry a name."""
    seq: int
    launch: int
    platform: str
    rented: bool
    elapsed_ns: int
    action: str
    part: str | None = None


@dataclass(frozen=True)
class Budget:
    used_ns: int
    cap_ns: int
    open_launch: int | None
    active: str | None
    next_part: str | None
    stop: str | None
    pending: tuple[str, ...]  # unfinished replay suffix, including any active replay

    def outcome(self) -> tuple[bool, tuple[str, ...]]:
        """Return capped and the expected unrun suffix only after final accounting."""
        s.require(self.open_launch is None and self.stop != "partial base"
                  and self.next_part is None, "unfinished budget")
        return self.stop == "cap", self.pending


def _duration(ns):
    return type(ns) is int and ns >= 0


def reconcile(entry: Entry, config: bytes, events: tuple[Receipt, ...], *, expected_events: int) -> Budget:
    """Validate the full history, including a proposed boundary if supplied.

    Only a successful start receipt passes the clock check. next_part is a
    preview at the last observation. A tick can record time without a start.
    """
    s.require(type(config) is bytes
              and sha1(f"blob {len(config)}\0".encode() + config).hexdigest() == s.PINS["config.json"],
              "E2 config pin mismatch")
    order = tuple(json.loads(config)["execution_order"])
    schedule = PREP + order
    s.require(type(entry) is Entry and type(entry.platform) is str and entry.platform.strip()
              and type(entry.rented) is bool and type(entry.completed) is tuple
              and all(type(name) is str and name in order for name in entry.completed)
              and _duration(entry.used_ns) and type(entry.launch_ns) is tuple and entry.launch_ns
              and all(map(_duration, entry.launch_ns)) and sum(entry.launch_ns) == entry.used_ns,
              "unreconciled T15 account")
    cap = (30 if entry.rented else 90) * HOUR
    s.require(entry.used_ns <= cap - 8 * HOUR, "insufficient budget")
    s.check_start(entry.completed, entry.used_ns / SECOND, rented=entry.rented)
    s.require(type(events) is tuple and type(expected_events) is int and len(events) == expected_events,
              "incomplete clock history")

    used, launch, elapsed, index = entry.used_ns, 0, 0, 0
    opened = False
    active = stop = None
    for seq, event in enumerate(events, 1):
        s.require(type(event) is Receipt and type(event.seq) is int and event.seq == seq
                  and type(event.launch) is int and type(event.action) is str
                  and type(event.platform) is str and event.platform == entry.platform
                  and event.rented is entry.rented and _duration(event.elapsed_ns), "invalid clock receipt")
        action, part = event.action, event.part
        if action == "open":
            s.require(not opened and event.launch == launch + 1 and event.elapsed_ns == 0 and part is None,
                      "unreconciled launch")
            s.require(stop is None and index < len(schedule) and used < cap, "launch blocked")
            launch, elapsed, opened = event.launch, 0, True
            continue

        s.require(opened and event.launch == launch and event.elapsed_ns >= elapsed,
                  "missing launch or regressing clock")
        used += event.elapsed_ns - elapsed
        elapsed = event.elapsed_ns
        if action in ("tick", "close", "interrupt"):
            s.require(part is None, "unexpected part")
            if action != "tick":
                s.require(active is None or action == "interrupt", "unfinished part")
                if active == "base":
                    stop = "partial base"
                # No completion credit. A new attempt must pass a new start check.
                opened, active = False, None
        elif action == "start":
            s.require(stop is None and active is None and index < len(schedule)
                      and type(part) is str and part == schedule[index], "unexpected start")
            s.require(used < cap, "cap reached")
            active = part
        else:
            s.require(active is not None and type(part) is str and part == active, "no matching start")
            if action == "finish":
                index += 1  # an admitted part may finish even at or beyond the cap
            else:
                s.require(STOPS.get(action) == active, "unexpected stop")
                stop = action
            active = None

    if stop is None and active is None and index < len(schedule) and used >= cap:
        stop = "cap"
    next_part = schedule[index] if stop is None and active is None and index < len(schedule) else None
    return Budget(used, cap, launch if opened else None, active, next_part, stop,
                  order[max(0, index - len(PREP)):])
