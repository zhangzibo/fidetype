"""Published rank counts and generated examples only. No experiment imports."""

import json
from fractions import Fraction
from itertools import combinations
from math import comb, exp
from pathlib import Path

from fidetype.trust.precision_bound import min_commits_needed, precision_pvalue
from fidetype.utils.binomial import cp_upper

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE / "results" / name).read_text(encoding="utf-8"))


def survives(rank, k, size=200):
    return Fraction(comb(size - rank, k - 1), comb(size - 1, k - 1))


def test_exact_gallery_probability_and_ties():
    # Enumerate every rival subset on a small gallery. Index 0 is the strongest rival.
    for k in range(2, 9):
        draws = list(combinations(range(7), k - 1))
        for rank in range(1, 9):
            p = survives(rank, k, 8)
            for tied in range(9 - rank):
                wins = sum(Fraction(1, 1 + sum(i < rank - 1 + tied for i in rivals))
                           for rivals in draws if min(rivals) >= rank - 1)
                rate = wins / len(draws)
                assert p / k <= rate <= p
                if tied == 0:
                    assert rate == p
                if tied == 8 - rank:
                    assert rate == p / k


def test_rank_bounds_from_summary():
    rows = read("summary.json")["subjects"]
    bins = [range(1, 2), range(2, 6), range(6, 201)]
    for subject, metric, counts, expected in [
        ("sub-01", "unit_acc", (490, 909, 2601), (34.5182, 98.2520, 31.1072, 85.4147)),
        ("sub-02", "unit_acc", (560, 941, 2499), (37.0521, 98.3121, 33.5211, 85.9102)),
        ("sub-01", "avg80", (34, 66, 100), (49.3367, 98.5779, 44.3835, 88.0827)),
        ("sub-02", "avg80", (48, 57, 95), (51.9271, 98.6633, 47.6493, 88.8075)),
    ]:
        n = 4000 if metric == "unit_acc" else 200
        acc = rows[subject][metric]
        assert sum(counts) == n
        assert Fraction(str(acc["top1"])) * n == counts[0]
        assert Fraction(str(acc["top5"])) * n == sum(counts[:2])
        limits = []
        for k in (2, 10):
            for extreme, endpoint in [(min, -1), (max, 0)]:
                best = [extreme(survives(r, k) for r in group) for group in bins]
                assert best == [survives(group[endpoint], k) for group in bins]
                rate = sum(w * p for w, p in zip(counts, best)) / n
                limits.append(round(float(rate * 100), 4))
        assert tuple(limits) == expected
        assert limits[0] < 90 < limits[1] and limits[3] < 90


def test_original_gate_and_nulls():
    for subject, row in read("summary.json")["subjects"].items():
        gate = read(f"gate_{subject}.json")["gate"]
        assert gate["commit_p"] is None and gate["conf_q"] > 0.99
        assert gate["alpha"] == gate["delta"] == 0.10
        assert gate["ltt"]["n_order"] == 1000 and gate["ltt"]["n_test"] == 2000
        assert gate["ltt"]["n_tested"] == 1 and not gate["ltt"]["feasible"]
        assert set(row["nulls"]) == {"N1", "N2", "N3"}
        for control in row["nulls"].values():
            assert control["units"] == 4000 and control["commits"] == 0
        for k in (2, 10):
            assert 1 - 1 / k < gate["conf_q"] and k <= gate["max_offer"]


def test_calibration_and_test_commit_minima():
    assert min_commits_needed(0.9, 0.1) == 22
    for wrong, minimum in [(0, 22), (1, 38)]:
        assert precision_pvalue(wrong, minimum - 1, 0.1) > 0.1 >= precision_pvalue(wrong, minimum, 0.1)
    assert precision_pvalue(5, 100, 0.1) <= 0.1 < precision_pvalue(6, 100, 0.1)
    assert cp_upper(0, 13, 0.05) > 0.2 >= cp_upper(0, 14, 0.05)
    for width, allowed in [(4, 20), (20, 3), (80, -1)]:
        commits = 200 * (80 // width) // 20
        assert max((w for w in range(commits // 10 + 1)
                    if cp_upper(w, commits, 0.05) <= 0.2), default=-1) == allowed


def test_same_ranks_can_reverse_selective_error():
    # Truth is column zero. The first item wins and the second loses in both cases.
    def selected_errors(gaps):
        return [gap < 0 for gap in gaps if 1 / (1 + exp(-abs(gap) / 0.05)) >= 0.90]

    assert selected_errors([0.20, -0.01]) == [False]
    assert selected_errors([0.01, -0.20]) == [True]
