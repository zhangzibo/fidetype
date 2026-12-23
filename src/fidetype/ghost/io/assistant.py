"""Select four items from a completed twenty-item batch for a local review.

This is retrospective triage. A suggestion never approves or executes an action.
The caller supplies a trusted, normalized replay clock and item bindings.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.events import dumps, loads

BATCH = 20
SCHEDULE = (2, 7, 12, 17)
BUDGET = len(SCHEDULE)


@dataclass(frozen=True, slots=True)
class Suggestion:
    index: int
    reason: Literal["scheduled", "error"]
    pause: bool = False
    reminder: int | None = None


def _usable(events: Sequence[StateEvent], index: int) -> dict[str, float]:
    """A second report of a state makes that state ambiguous, even on abstention."""
    values: dict[str, float] = {}
    seen: set[str] = set()
    for event in events:
        if type(event) is not StateEvent or type(event.state) is not str:
            continue
        state = event.state
        if state not in ("error", "attention", "mattered"):
            continue
        if state in seen:
            values.pop(state, None)
            continue
        seen.add(state)
        # The serializer converts sources to a list and provenance to a dict.
        # Reject ambiguous input (including repeated keys) before conversion.
        if type(event.sources) is not tuple or type(event.provenance) is not dict:
            continue
        try:
            # Validate v1 types before coercion and snapshot the mutable provenance.
            e = loads(dumps(event))
        except (TypeError, ValueError, OverflowError):
            continue
        if (e.abstain or e.provenance != {"quality": "good", "marker": "review_item", "item": str(index)}
                or not (index == e.t0 < e.t1 <= e.t_emit < index + 1)):
            continue
        values[state] = e.p
    return values


def plan(windows: Sequence[Sequence[StateEvent]], *, adaptive: bool) -> tuple[Suggestion, ...]:
    """Rank only validated error scores. Fill missing slots by a fixed schedule.

    Index i occupies [i, i+1) on the replay clock. All four checks are presented
    chronologically. A low attention estimate offers a break. A strong memory
    cue may resurface once at the next selected item. These display preferences
    have no bearing on selection or authorization.
    """
    if type(adaptive) is not bool or len(windows) != BATCH:
        raise ValueError("expected a mode and twenty review windows")
    if not adaptive:
        return tuple(Suggestion(i, "scheduled") for i in SCHEDULE)

    scores = [_usable(events, i) for i, events in enumerate(windows)]
    ranked = sorted((i for i, row in enumerate(scores) if "error" in row),
                    key=lambda i: (-scores[i]["error"], i))
    chosen = set(ranked[:BUDGET])
    for i in (*SCHEDULE, *range(BATCH)):
        if len(chosen) == BUDGET:
            break
        chosen.add(i)

    result = []
    cue = None
    for i, row in enumerate(scores):
        if i in chosen:
            result.append(Suggestion(i, "error" if "error" in row else "scheduled",
                                     row.get("attention", 1.) <= .35, cue))
            cue = None
        if row.get("mattered", 0.) >= .75:
            cue = i
    return tuple(result)
