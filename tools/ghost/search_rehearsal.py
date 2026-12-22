"""Offline rehearsal for a future two-slot search test. No capture or actions.

Running this module prints one simulated summary. The pure functions operate on
ordinals only. A real study requires a separate protocol and measured timing.
"""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass

ARMS = ("fixed", "gaze", "combined")
SLOTS = (0, 1)


@dataclass(frozen=True)
class Assignment:
    day: int
    number: int
    arm: str
    target: int | None  # Flash index, held by the scorer only.


@dataclass(frozen=True)
class Response:
    day: int
    number: int
    arm: str
    shown: tuple[int, int]
    fallback: bool
    decision: str  # left, right, grid, cancel or timeout
    decision_ms: int
    elapsed_ms: int  # Includes any return to the grid.


def schedule(seed: int, days: int) -> list[Assignment]:
    """Counterbalance block order in triples of days and cue order within blocks."""
    if type(seed) is not int or type(days) is not int or days < 3 or days % 3:
        raise ValueError("Use an integer seed and complete triples of days")
    rng = random.Random(seed)
    plan = []
    for start in range(0, days, 3):
        arms = list(ARMS)
        rng.shuffle(arms)
        offsets = [0, 1, 2]
        rng.shuffle(offsets)
        for day, offset in enumerate(offsets, start + 1):
            number = 0
            for arm in arms[offset:] + arms[:offset]:
                targets = [*range(10), None]
                rng.shuffle(targets)
                for target in targets:
                    number += 1
                    plan.append(Assignment(day, number, arm, target))
    return plan


def shortlist(arm: str, scores: tuple[float, ...] | None) -> tuple[tuple[int, int], bool]:
    """The ranker never receives a target. None represents missing or vetoed input."""
    if arm not in ARMS:
        raise ValueError("Unknown condition")
    if arm == "fixed" or scores is None:
        return SLOTS, arm != "fixed"
    if len(scores) != 10 or any(type(x) not in (float, int) or not math.isfinite(x)
                                or not 0 <= x <= 1 for x in scores):
        raise ValueError("Expected ten finite scores between zero and one")
    i, j = sorted(range(10), key=scores.__getitem__, reverse=True)[:2]
    return (i, j), False


def score(seed: int, days: int, deadline_ms: int, responses: list[Response]) -> dict:
    """Count every assigned inquiry. Refuse incomplete or inconsistent logs."""
    if type(deadline_ms) is not int or deadline_ms <= 0:
        raise ValueError("Invalid deadline")
    plan = schedule(seed, days)
    totals = {a: dict(assigned=0, absent=0, correct=0, wrong=0, late=0, grid=0,
                      cancel=0, timeout=0, fallback=0, elapsed_ms=0) for a in ARMS}
    by_day = {d: dict.fromkeys(ARMS, 0) for d in range(1, days + 1)}
    for item, row in zip(plan, responses, strict=True):
        if (type(row.day) is not int or type(row.number) is not int
                or (item.day, item.number, item.arm) != (row.day, row.number, row.arm)
                or type(row.fallback) is not bool or type(row.shown) is not tuple
                or len(row.shown) != 2 or row.shown[0] == row.shown[1]
                or any(type(i) is not int or i not in range(10) for i in row.shown)
                or (row.fallback or item.arm == "fixed") and row.shown != SLOTS
                or item.arm == "fixed" and row.fallback
                or type(row.decision_ms) is not int or type(row.elapsed_ms) is not int
                or not 0 <= row.decision_ms <= row.elapsed_ms
                or row.decision not in ("left", "right", "grid", "cancel", "timeout")
                or row.decision == "timeout" and row.decision_ms < deadline_ms):
            raise ValueError("Inconsistent search response")
        result = totals[item.arm]
        result["assigned"] += 1
        result["elapsed_ms"] += row.elapsed_ms
        result["absent"] += int(item.target is None)
        result["fallback"] += int(row.fallback)
        if row.decision in ("left", "right"):
            chosen = row.shown[0 if row.decision == "left" else 1]
            if chosen != item.target:
                result["wrong"] += 1
            elif row.decision_ms <= deadline_ms:
                result["correct"] += 1
                by_day[item.day][item.arm] += 1
            else:
                result["late"] += 1
        else:
            result[row.decision] += 1
    for result in totals.values():
        result["correct_per_100"] = 100 * result["correct"] / result["assigned"]
        result["mean_elapsed_ms"] = result["elapsed_ms"] / result["assigned"]
    differences = {other: 100 * sum(d["combined"] - d[other] for d in by_day.values())
                   / totals["combined"]["assigned"] for other in ("fixed", "gaze")}
    return dict(days=days, deadline_ms=deadline_ms, conditions=totals,
                combined_minus_per_100=differences)


def rehearse() -> dict:
    """Exercise the full schedule with arbitrary scores and scripted responses."""
    rng = random.Random(813)
    responses = []
    for item in schedule(721, 3):
        scores = None if item.number % 5 == 0 else tuple(rng.random() for _ in range(10))
        shown, fallback = shortlist(item.arm, scores)
        decision = rng.choice(("left", "right", "cancel", "timeout", "grid"))
        delay = 3000 if decision == "timeout" else rng.randrange(300, 3300)
        elapsed = delay + (1200 if decision == "grid" else 0)
        responses.append(Response(item.day, item.number, item.arm, shown, fallback,
                                  decision, delay, elapsed))
    return {"synthetic": True, **score(721, 3, 3000, responses)}


if __name__ == "__main__":
    print(json.dumps(rehearse(), sort_keys=True, allow_nan=False))
