"""Exact conditional group test for the synthetic design in plan.md."""

import json
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import comb, lcm, prod
from pathlib import Path
from runpy import run_path as _run_path

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]


ITEMS = frozenset(range(1, 11))
ROSTER = (frozenset((1, 2)), frozenset((3, 4, 5)), frozenset(range(6, 11)))
SIZES = (2, 3, 5)
ERRORS = 4
SCREEN_MIN = 20
ODDS = 8
L = lcm(*SIZES)
N = comb(10, ERRORS)
M = comb(10, 2) * comb(8, 3)


def ratio(numerator, denominator):
    # Retain counts even when the fraction could be reduced.
    return {"numerator": numerator, "denominator": denominator}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def assignments():
    for pair in combinations(ITEMS, 2):
        a = frozenset(pair)
        remaining = ITEMS - a
        for triple in combinations(remaining, 3):
            b = frozenset(triple)
            yield a, b, remaining - b


def counts(groups, errors):
    return tuple(len(group & errors) for group in groups)


def score(k):
    return sum((L // n) * (10 * x - 4 * n) ** 2 for n, x in zip(SIZES, k))


def reject(extreme):
    return 20 * extreme <= M


def analyze(checks):
    checks["enumeration"] = False
    require(ITEMS == set(range(1, 11)) and len(ITEMS) == sum(SIZES), "invalid item roster")
    # Every placement visits this same immutable list, without sampling or filtering.
    groups = tuple(assignments())
    require(len(groups) == len(set(groups)) == M, "missing or repeated grouping")
    require(groups.count(ROSTER) == 1, "observed grouping must occur once")
    for g in groups:
        require(tuple(map(len, g)) == SIZES and frozenset.union(*g) == ITEMS,
                "grouping changes the roster or sizes")
    placements = tuple(map(frozenset, combinations(ITEMS, ERRORS)))
    require(len(placements) == len(set(placements)) == N, "missing or repeated placement")
    require(all(len(e) == ERRORS and e <= ITEMS for e in placements), "invalid error flags")
    checks["enumeration"] = True

    checks["screen"] = False
    observed = Counter(counts(ROSTER, e) for e in placements)
    maxima = [max(comb(n, k[i]) for k in observed) for i, n in enumerate(SIZES)]
    require(max(maxima) < SCREEN_MIN, "individual support reached the screen minimum")
    checks["screen"] = True

    checks["frequencies"] = False
    expected = {
        k: prod(comb(n, x) for n, x in zip(SIZES, k))
        for k in product(*(range(n + 1) for n in SIZES)) if sum(k) == ERRORS
    }
    require(observed == expected and sum(expected.values()) == N, "placement frequencies disagree")
    expected_weight = sum(freq * ODDS ** k[0] for k, freq in expected.items())
    weight = sum(ODDS ** len(e & ROSTER[0]) for e in placements)
    require(weight == expected_weight, "alternative denominator disagrees")
    checks["frequencies"] = True

    checks["scale"] = False
    # These triples cover every possible observed and reassigned score.
    for k in expected:
        t = sum(n * (Fraction(x, n) - Fraction(ERRORS, len(ITEMS))) ** 2 for n, x in zip(SIZES, k))
        require(score(k) == 100 * L * t, "integer and rational statistics disagree")
    checks["scale"] = True

    checks["tails"] = False
    histogram = Counter()
    for k, freq in expected.items():
        histogram[score(k)] += freq
    tails = {}
    rejected = rejected_weight = 0
    for errors in placements:
        k = counts(ROSTER, errors)
        s = score(k)
        extreme = sum(score(counts(g, errors)) >= s for g in groups)
        upper = sum(freq for value, freq in histogram.items() if value >= s)
        require(extreme * N == M * upper, "inner and outer tails disagree")
        row = tails.setdefault(s, dict(score=s, extreme_count=extreme, placement_count=0,
                                       alternative_weight=0, reject=reject(extreme)))
        require(row["extreme_count"] == extreme, "unequal tails for tied scores")
        w = ODDS ** k[0]
        row["placement_count"] += 1
        row["alternative_weight"] += w
        if reject(extreme):
            rejected += 1
            rejected_weight += w
    rows = [tails[s] for s in sorted(tails)]
    extremes = [r["extreme_count"] for r in rows]
    require(extremes[0] == M and all(a > b for a, b in zip(extremes, extremes[1:])),
            "tails must decrease strictly from one")
    minimum = extremes[-1]
    checks["tails"] = True

    checks["rates"] = False
    for field, numerator, denominator in (("placement_count", rejected, N),
                                           ("alternative_weight", rejected_weight, weight)):
        require(0 <= numerator <= denominator and denominator > 0, "invalid rejection rate")
        require(sum(r[field] for r in rows) == denominator, "histogram denominator disagrees")
        require(sum(r[field] for r in rows if 20 * r["extreme_count"] <= M) == numerator,
                "histogram numerator disagrees")
    require(20 * rejected <= N, "type I error exceeds alpha")
    require((rejected > 0) == (20 * minimum <= M), "rejection and minimum p disagree")
    checks["rates"] = True

    if 20 * minimum > M:
        verdict = "no-resolution"
    elif rejected_weight * N <= rejected * weight:
        verdict = "resolution-only"
    elif 5 * rejected_weight < 4 * weight:
        verdict = "limited-power"
    else:
        verdict = "high-power"
    return dict(placements=N, assignments_per_placement=M, max_support=maxima, tails=rows,
                min_p=ratio(minimum, M), type_i=ratio(rejected, N), power=ratio(rejected_weight, weight),
                verdict=verdict, reason=None)


def main():
    design = dict(sizes=SIZES, errors=ERRORS, screen_min=SCREEN_MIN, alpha=ratio(1, 20),
                  odds_ratio=ODDS, target_power=ratio(4, 5), score_scale=100 * L)
    checks = dict.fromkeys(("enumeration", "screen", "frequencies", "scale", "tails", "rates"))
    try:
        result = analyze(checks)
        require(all(checks.values()), "incomplete checks")
    except Exception as exc:
        result = dict.fromkeys(("placements", "assignments_per_placement", "max_support", "tails",
                                "min_p", "type_i", "power"))
        result.update(verdict="inconclusive", reason=f"{type(exc).__name__}: {exc}")
    output = Path(__file__).parent / "results" / "summary.json"
    output.parent.mkdir(exist_ok=True)
    with _staged(output) as _tmp:
        _tmp.write_text(json.dumps(dict(design=design, checks=checks, **result), indent=2) + "\n", encoding="utf-8")
    return int(result["verdict"] == "inconclusive")


if __name__ == "__main__":
    raise SystemExit(main())
