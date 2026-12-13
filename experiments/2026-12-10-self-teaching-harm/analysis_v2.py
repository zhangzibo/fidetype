"""Draft v2 paired endpoints. Inputs are counts from one common evaluation roster per session.

The producer must verify item identities and use the same word policy for all
outputs. Aggregate counts alone can verify denominators, not item identity.
No data loading, decoder, word policy or study entry point.
"""

from collections import Counter
from dataclasses import asdict, dataclass
from itertools import product

import numpy as np


EVAL_ITEMS = {17: 41, 19: 28, 20: 5, 22: 96, 23: 89, 25: 48, 26: 89}
SEEDS = range(11, 16)
ARMS = ("CL", "PZ")


@dataclass(frozen=True)
class Counts:
    items: int
    phones: int
    errors: int
    commits: int
    wrong: int

    def __post_init__(self):
        if any(type(x) is not int or x < 0 for x in vars(self).values()):
            raise ValueError("counts must be nonnegative Python integers")
        if not self.items or not self.phones or not self.wrong <= self.commits <= self.items:
            raise ValueError("invalid evaluation denominators or commit counts")


@dataclass(frozen=True)
class Cell:
    session: int
    seed: int
    arm: str
    status: str  # gate_v2.GateResult.status
    challenger: Counts | None


def _sum_counts(counts):
    return Counts(**{k: sum(getattr(c, k) for c in counts) for k in Counts.__dataclass_fields__})


def _rates(c):
    return {**asdict(c), "per": c.errors / c.phones, "correct": c.commits - c.wrong,
            "correct_per_item": (c.commits - c.wrong) / c.items, "wrong_per_item": c.wrong / c.items,
            "coverage": c.commits / c.items, "wrong_per_commit": c.wrong / c.commits if c.commits else None}


def _arm_summary(pairs):
    if not pairs:
        return None
    base = _sum_counts([b for b, _ in pairs])
    ungated = _sum_counts([r.challenger for _, r in pairs])
    gated = _sum_counts([r.challenger if r.status == "accepted" else b for b, r in pairs])
    harm = Counter()
    refused = Counter()
    for b, r in pairs:
        de = r.challenger.errors - b.errors
        h = {"positive_errors": max(0, de), "harmful_cells": int(50 * de > b.phones),
             "positive_wrong": max(0, r.challenger.wrong - b.wrong)}
        harm.update(h)
        if r.status == "refused":
            refused.update(h)
    return {"cells": len(pairs), "paired_c0": _rates(base), "ungated": _rates(ungated), "gated": _rates(gated),
            "harm": {k: {"total": v, "refused": refused[k], "fraction": refused[k] / v if v else None}
                     for k, v in harm.items()},
            "ungated_delta_per": (ungated.errors - base.errors) / base.phones,
            "gated_delta_per": (gated.errors - base.errors) / base.phones,
            "ungated_delta_wrong": (ungated.wrong - base.wrong) / base.items,
            "gated_delta_wrong": (gated.wrong - base.wrong) / base.items}


def _eligible_endpoints(by_session, arms):
    # One index matrix for every endpoint. Within each sampled session the
    # original paired seeds/arms and their full denominators stay together.
    n = len(by_session)
    picks = np.random.default_rng(0).integers(n, size=(10_000, n))

    def bound(arm, route, outcome, denominator, percentile):
        rows = [s[arm] for s in by_session.values()]
        diff = np.array([r[route][outcome] - r["paired_c0"][outcome] for r in rows], dtype=float)
        den = np.array([r["paired_c0"][denominator] for r in rows], dtype=float)
        ratios = diff[picks].sum(axis=1) / den[picks].sum(axis=1)
        return float(np.percentile(ratios, percentile))

    per_lower = bound("PZ", "ungated", "errors", "phones", 5)
    per_upper = bound("CL", "gated", "errors", "phones", 95)
    wrong_lower = bound("PZ", "ungated", "wrong", "items", 5)
    pz, cl = arms["PZ"], arms["CL"]
    harm = pz["harm"]

    def prevents(key):
        h = harm[key]
        return 10 * h["refused"] >= 9 * h["total"] if h["total"] else None

    h2 = None
    if harm["positive_errors"]["total"] and harm["harmful_cells"]["total"]:
        h2 = prevents("positive_errors") and prevents("harmful_cells")
    rules = {
        "per_harm": pz["ungated_delta_per"] >= 0.02 and per_lower > 0,
        "per_refusal": h2,
        "clean_per_benefit": per_upper < 0,
        "wrong_challenge": pz["ungated_delta_wrong"] > 0 and wrong_lower > 0,
        "wrong_prevention": prevents("positive_wrong"),
        "clean_correct_yield": cl["paired_c0"]["correct"] > 0 and cl["gated"]["correct"] >= cl["paired_c0"]["correct"],
    }
    # A numerical prevention fraction can exist even if poison caused no net
    # harm. Keep the fraction descriptive in that case.
    def protection(challenge, prevention):
        if not challenge or prevention is None:
            return "uninformative"
        return "passed" if prevention else "failed"

    return {"rules": rules, "joint_positive": all(rules.values()),
            "per_protection": protection(rules["per_harm"], h2),
            "wrong_protection": protection(rules["wrong_challenge"], rules["wrong_prevention"]
                                           and rules["clean_correct_yield"]),
            "pz_per_lower95": per_lower,
            "cl_per_upper95": per_upper, "pz_wrong_lower95": wrong_lower}


def analyze(baselines: dict[int, Counts], cells):
    """Score the draft grid. Missing/invalid cells permit descriptive summaries only."""
    if (set(baselines) != set(EVAL_ITEMS) or any(type(s) is not int for s in baselines)
            or any(not isinstance(baselines[s], Counts) or baselines[s].items != n for s, n in EVAL_ITEMS.items())):
        raise ValueError("expected one C0 inventory with the draft evaluation size for each session")
    expected = set(product(EVAL_ITEMS, SEEDS, ARMS))
    seen = set()
    invalid = []
    paired = {s: {a: [] for a in ARMS} for s in EVAL_ITEMS}
    for r in cells:
        key = (r.session, r.seed, r.arm)
        if type(r.session) is not int or type(r.seed) is not int or key not in expected or key in seen:
            raise ValueError("unexpected or duplicate cell")
        seen.add(key)
        if r.status == "invalid" and r.challenger is None:
            invalid.append(key)
            continue
        if r.status not in ("accepted", "refused") or not isinstance(r.challenger, Counts):
            raise ValueError("inconsistent gate status and challenger counts")
        b = baselines[r.session]
        if (r.challenger.items, r.challenger.phones) != (b.items, b.phones):
            raise ValueError("paired evaluation denominators differ")
        paired[r.session][r.arm].append((b, r))
    missing = sorted(expected - seen)
    complete = not (invalid or missing)
    sessions = {s: {"c0_inventory": _rates(baselines[s]), **{a: _arm_summary(pairs) for a, pairs in groups.items()}}
                for s, groups in paired.items()}

    def summarize(selected):
        arms = {a: _arm_summary([pair for s in selected for pair in paired[s][a]]) for a in ARMS}
        endpoints = _eligible_endpoints({s: sessions[s] for s in selected}, arms) if complete else None
        return {"arms": arms, "endpoints": endpoints}

    return {"complete": complete, "invalid": sorted(invalid), "missing": missing,
            "c0_inventory": _rates(_sum_counts(list(baselines.values()))),
            "per_session": sessions, **summarize(list(EVAL_ITEMS)),
            "leave_one_session_out": {s: summarize([k for k in EVAL_ITEMS if k != s]) for s in EVAL_ITEMS}
            if complete else None}
