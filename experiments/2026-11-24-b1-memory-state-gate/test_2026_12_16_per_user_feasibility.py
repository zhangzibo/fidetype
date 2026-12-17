"""B1 aggregate counts, independent-binomial sensitivity and generated donor cells."""

import json
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import binom

from fidetype.trust.precision_bound import min_commits_needed, precision_pvalue


def read(name):
    return json.loads((Path(__file__).parent / "results" / name).read_text(encoding="utf-8"))


def test_published_support_and_denominators():
    g, s = read("gate.json"), read("summary.json")
    n = s["n_subjects"]
    assert n == g["n_subjects"] == 30 and g["n_sessions"] == 99
    assert n - (99 - 3 * n) == 21 and 4 * n == 120
    assert g["n_subjects_no_order_list_F10"] == 0
    total, order = g["n_cal_lists_total"], g["n_cal_order_lists_total"]
    assert (total, order, total - order) == (620, 196, 424)
    arm = g["gates"]["neural"]
    assert arm["n_order_words"] == 12 * order == 2352
    assert arm["n_cert_words"] == 12 * (total - order) == 5088
    assert arm["b_order"] == 594 / 2352 and arm["tau_plus"] == arm["b_order"] + 0.10
    assert arm["g_plus"]["cert_counts"] == {"commits": 126, "wrong": 74, "n": 5088}
    assert (total - order) // 111 == 3 and arm["n_cert_words"] // 302 == 16
    metric = s["neural"]["g_plus"]
    assert (metric["words"], metric["flags"], metric["wrong"], metric["n_subjects_with_flags"]) == (
        7200, 208, 130, 12)
    assert [round(x * 100, 2) for x in metric["boot"]["flag_rate"]] == [1.06, 5.44]
    assert [round(x * 100, 2) for x in metric["boot"]["wrong_rate"]] == [56.4, 70.75]
    assert s["n1"]["n_g_plus_certified"] == 14 and len(s["n1"]["runs"]) == 20
    assert round(s["n4"]["g_plus"]["precision"], 4) == 0.3443
    assert s["outcome"] == "C"


@pytest.mark.parametrize("target,expected", [
    (0.20, (2, 88, 4, 235)), (0.35, (3, 111, 6, 302)), (0.50, (4, 115, 9, 313)),
    (0.60, (5, 105, 12, 293)), (0.80, (11, 63, 26, 170)),
])
def test_fixed_threshold_first_crossings(target, expected):
    n = np.arange(1, 401)
    actual = []
    for delta in (0.1, 0.1 / 30):
        h = binom.isf(delta, n, target) + 1
        assert np.all(binom.sf(h - 1, n, target) <= delta)
        assert np.all(binom.sf(h - 2, n, target) > delta)
        power = binom.sf(h - 1, n, target + 0.1)
        minimum = min_commits_needed(target, delta)
        assert minimum == n[h <= n][0]
        actual.extend([minimum, n[power >= 0.8][0]])
    assert tuple(actual) == expected


def test_unit_sensitivity_by_integer_tails():
    for m, h, percent in [(1, 2, 0), (8, 6, 8.85), (14, 8, 25.86), (170, 68, 91.78)]:
        def probability(successes, numerator):
            return Fraction(sum(comb(m, j) * numerator**j * (20 - numerator)**(m - j)
                                for j in range(successes, m + 1)), 20**m)

        assert probability(h, 7) <= Fraction(1, 10) < probability(h - 1, 7)
        if h <= m:
            assert precision_pvalue(m - h, m, 0.65) <= 0.1
        assert round(float(probability(h, 9)) * 100, 2) == percent
    assert round(100 * (1 - 0.9**30), 2) == 95.76


def test_totals_do_not_identify_donors():
    lists = [20] * 14 + [21] * 12 + [22] * 4
    order = [n // 3 for n in lists]
    assert sum(lists) == 620 and sum(order) == 196
    paired = [18] * 14 + [21] * 14 + [24] * 2
    singletons = list(range(11, 25)) + list(range(14, 29)) + [34]
    for hits, eligible in [(paired, 30), (singletons, 0)]:
        assert len(hits) == len(lists) == 30 and sum(hits) == 594
        cells = Counter((n, Fraction(k, 12 * o)) for n, o, k in zip(lists, order, hits))
        assert sum(v for v in cells.values() if v >= 2) == eligible
