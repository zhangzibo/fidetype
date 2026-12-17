"""Check the post-hoc note using only three published aggregate JSON files."""

import json
from fractions import Fraction
from math import comb, factorial, isclose
from pathlib import Path


HERE = Path(__file__).resolve().parent


def aggregate(folder):
    return json.loads((folder / "results/results.json").read_text(encoding="utf-8"))


def test_public_counts_and_support():
    b17 = aggregate(HERE.parent / "2026-11-21-p11-17-emg-calibration-ci")
    p18 = aggregate(HERE.parent / "2026-11-21-p11-18-emg-above-alpha")
    p20 = aggregate(HERE)
    assert b17["x4"]["n_eval"] == p18["x4"]["n_eval"] == p20["x5"]["n_eval"] == 1221
    boot = b17["draws"]
    parts = [r for r in p18["draws"] if r["arm"] == "P"] + p20["draws_P41_80"]
    assert [r["name"] for r in boot] == [f"k{i:02}" for i in range(1, 41)]
    assert [r["name"] for r in parts] == [f"P{i:02}" for i in range(1, 81)]
    for rows, failures, at_limit in [(boot, 9, 3), (parts[:40], 3, 3), (parts[40:], 5, 3)]:
        assert all(r["status"] == "guard" for r in rows)
        assert sum(20 * r["n_wrong"] > 1221 for r in rows) == failures
        assert sum(r["n_wrong"] == 62 for r in rows) == at_limit
        assert all((r["safe_status"] == "above-alpha") == (r["n_wrong"] >= 62) for r in rows)
    assert [sum(r["n_wrong"] == 61 for r in rows) for rows in (boot, parts)] == [0, 2]
    assert isclose(sum(r["seconds"] for r in boot), 8730.4)
    counts = [r["distinct_per_part"] for r in boot]
    assert [(min(v), max(v), sum(v)) for v in zip(*counts)] == [
        (179, 203, 7697), (277, 301, 11592), (275, 301, 11595)]
    assert sum(r["distinct_per_part"][2] for r in boot if r["n_wrong"] >= 62) == 2612
    assert factorial(459) * 10**197 < 459**459


def fisher(x, n, y=8):
    """One-sided exact tail, conditioning on x+y exceedances in n+80 draws."""
    return Fraction(sum(comb(n, i) * comb(80, x+y-i) for i in range(x, min(n, x+y)+1)),
                    comb(n+80, x+y))


def chance(k, q, n=40):
    return sum(comb(n, j) * q**j * (1-q)**(n-j) for j in range(k, n+1))


def test_exact_decision_boundary():
    assert round(fisher(9, 40), 6) == Fraction("0.060391")
    assert [round(float(fisher(9+j, 80)), 6) for j in (7, 8, 9)] == [
        0.059948, 0.040027, 0.026139]
    for y, minimum in [(7, 7), (8, 8), (9, 9)]:
        for j in range(41):
            assert (20 * fisher(9+j, 80, y) < 1) == (j >= minimum)
    assert 20 * fisher(9, 40) > 1 > 20 * fisher(10, 40)


def test_conditional_probabilities():
    for q, expected in [(0.10, 0.041902), (0.15, 0.244067), (0.20, 0.562854),
                        (0.225, 0.706351), (0.25, 0.818046), (0.30, 0.944717)]:
        assert round(chance(8, q), 6) == expected
    assert chance(8, 0.24537) < 0.8 < chance(8, 0.24538)
    assert round(chance(10, 0.225), 6) == 0.411877
    # Invert the two inclusive binomial tails for the historical 9/40.
    assert chance(9, 0.10839) < 0.025 < chance(9, 0.10840)
    assert chance(10, 0.38451) < 0.975 < chance(10, 0.38452)
    assert 0.062 < chance(8, 0.10839) < chance(8, 0.10840) < 0.063
    assert 0.996 < chance(8, 0.38451) < chance(8, 0.38452) < 0.997
