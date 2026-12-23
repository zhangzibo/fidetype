"""Descriptive checks for synthetic commit flags under the draft in plan.md.

One call covers one simulated participant, one decoder tier and one fixed
candidate setting. No decoder, score fitting, threshold search or verdict.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True, slots=True)
class SyntheticTrial:
    """One trial and its same-duration noise control, each before and after gating.

    Use numeric keys. A block must identify a unique block across sessions.
    The four decisions share the trial key, activity and exposure by construction.
    """

    participant: int
    block: int
    trial: int
    activity: Literal["intended", "unintended", "instructed_inner"]
    duration_ms: int
    baseline: bool
    gated: bool
    noise_baseline: bool
    noise_gated: bool


ACTIVITIES = ("intended", "unintended", "instructed_inner")


def _by_block(rows: Iterable[SyntheticTrial]) -> dict:
    groups = {activity: defaultdict(list) for activity in ACTIVITIES}
    participant = None
    seen = set()
    for row in rows:
        if type(row) is not SyntheticTrial:
            raise TypeError("expected a SyntheticTrial")
        keys = (row.participant, row.block, row.trial)
        if any(type(key) is not int or key < 0 for key in keys):
            raise ValueError("keys must be nonnegative integers")
        if participant is None:
            participant = row.participant
        if row.participant != participant:
            raise ValueError("score one participant at a time")
        if keys in seen:
            raise ValueError("duplicate trial within a block")
        seen.add(keys)
        if type(row.activity) is not str or row.activity not in groups:
            raise ValueError("unknown activity")
        if type(row.duration_ms) is not int or row.duration_ms <= 0:
            raise ValueError("duration_ms must be a positive integer")
        flags = (row.baseline, row.gated, row.noise_baseline, row.noise_gated)
        if any(type(flag) is not bool for flag in flags):
            raise TypeError("all four commit flags must be bool")
        groups[row.activity][row.block].append(row)
    if not seen:
        raise ValueError("no synthetic trials")
    return groups


def _counts(rows: list[SyntheticTrial]) -> list[int]:
    return [
        len(rows),
        sum(r.duration_ms for r in rows),
        sum(r.baseline for r in rows),
        sum(r.gated for r in rows),
        sum(r.noise_baseline for r in rows),
        sum(r.noise_gated for r in rows),
        sum(r.baseline and not r.gated for r in rows),
        sum(not r.baseline and r.gated for r in rows),
    ]


def _summarize(blocks: dict, rng: np.random.Generator, draws: int, level: float) -> dict:
    counts = np.array([_counts(blocks[key]) for key in sorted(blocks)], dtype=float)
    n = len(blocks)
    # Row zero holds the observed totals. Each remaining row resamples n
    # whole blocks. Apply identical multiplicities to all four decisions.
    weights = rng.multinomial(n, np.full(n, 1 / n), size=draws)
    totals = np.vstack((counts.sum(axis=0), weights @ counts))
    trials, ms, base, gated, noise_base, noise_gated, lost, gained = totals.T
    tail = (1 - level) / 2

    def estimate(numerator, denominator):
        if denominator[0] == 0:
            return {"point": None, "interval": None}
        interval = None
        if n >= 2 and np.all(denominator[1:] > 0):
            values = numerator[1:] / denominator[1:]
            interval = np.quantile(values, [tail, 1 - tail], method="linear").tolist()
        return {"point": float(numerator[0] / denominator[0]), "interval": interval}

    measures = {
        "baseline": base,
        "gated": gated,
        "noise_baseline": noise_base,
        "noise_gated": noise_gated,
        "baseline_minus_gated": base - gated,
        "baseline_minus_noise": base - noise_base,
        "gated_minus_noise": gated - noise_gated,
        "lost": lost,
        "gained": gained,
    }
    return {
        "blocks": n,
        "trials": int(trials[0]),
        "duration_ms": int(ms[0]),
        "counts": {name: int(values[0]) for name, values in measures.items()},
        "per_trial": {name: estimate(values, trials) for name, values in measures.items()},
        "per_minute": {name: estimate(values * 60_000, ms) for name, values in measures.items()},
        "fraction_of_baseline_lost": estimate(lost, base),
        "gated_to_baseline_ratio": estimate(gated, base),
    }


def score_synthetic(
    rows: Iterable[SyntheticTrial], *, draws: int, level: float, seed: int
) -> dict:
    """Compute rates and paired percentile intervals within each activity.

    Each draw samples blocks containing that activity with replacement.
    Rates use total commits divided by total exposure in that draw. Absent
    activities and undefined ratios return None. A single block gives point
    estimates only. A ratio interval requires a denominator in every draw.
    """
    if type(draws) is not int or draws < 2:
        raise ValueError("draws must be an integer of at least two")
    if type(level) not in (int, float) or not 0 < level < 1:
        raise ValueError("level must be between zero and one")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    groups = _by_block(rows)
    streams = np.random.SeedSequence(seed).spawn(len(ACTIVITIES))
    return {
        "draws": draws,
        "level": level,
        "seed": seed,
        "activities": {
            name: _summarize(blocks, np.random.default_rng(stream), draws, level)
            if blocks else None
            for (name, blocks), stream in zip(groups.items(), streams, strict=True)
        },
    }
