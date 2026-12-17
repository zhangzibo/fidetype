"""A1 published aggregates and generated ranks only. No runner or recordings."""

import json
from fractions import Fraction
from itertools import product
from math import ceil, sqrt
from pathlib import Path


RESULTS = Path(__file__).parent / "results"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def rank(n):
    return ceil(Fraction(9 * (n + 1), 10))


def test_published_endpoints():
    summary = read("summary.json")
    assert summary["alpha"] == 0.10 and summary["outcome"] == "B"
    assert (1154 + 200 + 300, 1154 * 10 * 4) == (1654, 46160)
    assert rank(3000) == 2701
    for name, hits, early, late in [("sub-01", 3385, 1664, 1711), ("sub-02", 3559, 1736, 1784)]:
        gate = read("gate_" + name + ".json")["gate"]
        assert gate["alpha"] == summary["alpha"]
        assert gate["n_cal"] == 300 * 10
        assert (gate["ltt"]["n_order"], gate["ltt"]["n_test"]) == (1000, 2000)
        row = summary["subjects"][name]
        assert row["verdict"]["V2"] and row["real"]["abstain_rate"] == 1
        assert row["real"]["offer_coverage"] is None
        for data, n, count in [(row["real"], 4000, hits), (row["R1"]["early"], 2000, early),
                               (row["R1"]["late"], 2000, late)]:
            assert data["units"] == n
            assert Fraction(str(data["coverage"])) * n == count
        assert 3600 - hits in (215, 41)
        assert hits - 4000 < 0 < hits
    # Two decompositions match the same hypothetical calibration and observed
    # test rates, but disagree in both off-diagonal cells.
    for hits in (3385, 3559):
        base = Fraction(rank(3000), 3000)
        change = Fraction(hits, 4000) - base
        for partition, schedule in product(range(2), repeat=2):
            by_concept = base + partition * change
            by_schedule = base + schedule * change
            assert (by_concept == by_schedule) == (partition == schedule)


def extrema(hits, images, units):
    full, rest = divmod(hits, units)
    low = [units] * full + ([rest] if rest else [])
    low += [0] * (images - len(low))
    base, extra = divmod(hits, images)
    high = [base + 1] * extra + [base] * (images - extra)
    return low, high


def numerator(counts, units):
    return sum(h * (units - h) for h in counts)


def test_thinning_bounds():
    # Exhaust the feasible placements on a small bank.
    by_hits = {}
    for counts in product(range(5), repeat=4):
        by_hits.setdefault(sum(counts), []).append(numerator(counts, 4))
    for h, values in by_hits.items():
        assert [numerator(c, 4) for c in extrema(h, 4, 4)] == [min(values), max(values)]
    for h, expected in [(3385, [0.217, 2.549]), (3559, [0.109, 2.210])]:
        placements = extrema(h, 200, 20)
        for c in placements:
            assert len(c) == 200 and max(c) <= 20
            assert sum(Fraction(v, 20) for v in c) / 200 == Fraction(h, 4000)
        assert [round(sqrt(numerator(c, 20)) / 40, 3) for c in placements] == expected


def covered(scores, q):
    return sum(v <= q + 1e-12 for v in scores)


def test_half_split_unidentified_from_total():
    assert rank(100) == 91 and rank(2000) == 1801
    for name, h in [("sub-01", 3385), ("sub-02", 3559)]:
        q = read("gate_" + name + ".json")["gate"]["conf_q"]
        for cal_hits, new_hits in [(1801, 0), (h - 2000, 2000)]:
            test_hits = h - cal_hits
            cal = [q - 0.002] * cal_hits + [q + 0.001] * (2000 - cal_hits)
            test = [q - 0.001] * test_hits + [q + 0.002] * (2000 - test_hits)
            assert covered(cal + test, q) == h
            assert covered(test, sorted(cal)[rank(len(cal)) - 1]) == new_hits


def test_leave_one_image_out_rank_envelope():
    n, size = 4000, 20
    k = rank(n - size)
    assert (k, k + size - 1) == (3583, 3602)
    # A score at rank r has r-1 lower scores. Remove up to 19 of those.
    for r in range(1, n + 1):
        least_removed = max(0, size - 1 - (n - r))
        most_removed = min(size - 1, r - 1)
        assert (r - 1 - least_removed < k) == (r <= k)
        assert (r - 1 - most_removed < k) == (r <= k + size - 1)
    # Both ends can occur with separated scores, depending on image membership.
    for middle_hits in (0, size - 1):
        # Positions k+1 through k+19 share a block with either an earlier
        # score (all covered) or a later score (none covered).
        middle = list(range(k + 1, k + size))
        block = [k if middle_hits else k + size] + middle
        retained = [r for r in range(1, n + 1) if r not in block]
        assert covered(middle, retained[k - 1]) == middle_hits
