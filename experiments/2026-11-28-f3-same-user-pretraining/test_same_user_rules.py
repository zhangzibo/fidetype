"""CPU tests for same_user_rules.py (no data, no GPU): session roles, the N-seed verdict, and the outcome table.
The table test enumerates every input combination and checks that each maps to exactly one named label, and that
every named label is reachable (no dead row, no fallback label)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import same_user_rules as O  # noqa: E402

#: H2 held-in calibration trial counts (P15-54 results/session_roles.json, commit 83da5d1).
COUNTS = {"20220518": 30, "20220523": 48, "20220525": 36, "20220601": 48, "20220603": 48, "20220606": 47,
          "20220608": 25, "20220613": 48, "20220615": 36, "20220622": 48, "20220901": 30, "20220929": 24,
          "20221006": 24, "20221018": 24, "20221025": 23, "20221027": 24, "20221101": 24, "20221103": 24,
          "20221208": 24, "20221215": 12, "20230228": 24}


def test_roles_time_ordered():
    r = O.roles(COUNTS)
    assert r["F"]["test"] == ["20221027", "20221101", "20221103", "20221208", "20230228"]
    assert r["F"]["source"] == ["20220518", "20220523", "20220525", "20220601", "20220603", "20220606", "20220608",
                                "20220613", "20220615", "20220622", "20220901", "20220929", "20221006", "20221018",
                                "20221025"]
    assert sum(COUNTS[d] for d in r["F"]["source"]) == 539
    assert r["O"]["test"] == list(O.P1554_TEST)
    assert r["O"]["source"] == ["20220518", "20220523", "20220525", "20220601"]
    assert sum(COUNTS[d] for d in r["O"]["source"]) == 162
    assert r["unused"] == ["20221215"]
    for t in ("F", "O"):  # strictly earlier: no source session on or after the first test session
        assert max(r[t]["source"]) < min(r[t]["test"])
        assert not set(r[t]["source"]) & set(r[t]["test"])
    assert not set(r["F"]["test"]) & set(O.P1554_TEST)  # track F is fresh


def test_seeds_needed():
    assert [O.seeds_needed(n) for n in (3, 5, 8, 10, 12)] == [3, 4, 6, 7, 9]


def test_verdict_cases():
    assert O.verdict([0.1] * 5, 0.05, 0.15) == "WIN"
    assert O.verdict([0.1, 0.1, 0.1, -0.01, -0.01], 0.01, 0.1) == "INC"  # CI above 0, only 3 of 5 positive
    assert O.verdict([-0.1] * 5, -0.15, -0.05) == "NEG"
    assert O.verdict([0.0] * 5, -0.02, 0.02) == "NULL"
    assert O.verdict([0.01] * 5, 0.005, 0.025) == "WIN"  # WIN is tested before NULL
    assert O.verdict([0.05, -0.05] * 2 + [0.0], -0.04, 0.04) == "INC"


def test_hier_ci():
    rng = np.random.default_rng(1)
    ref = rng.integers(20, 60, 50)
    e = rng.integers(0, 20, (5, 50))
    same = O.hier_ci(e, e, ref, n=2000)
    assert same["mean"] == 0 and same["lo"] == 0 and same["hi"] == 0
    better = O.hier_ci(e, e + 5, ref, n=2000)  # B makes 5 more edits on every sentence: A is better
    assert better["lo"] > 0 and all(d > 0 for d in better["d_seeds"])
    assert O.verdict(better["d_seeds"], better["lo"], better["hi"]) == "WIN"
    with pytest.raises(ValueError):
        O.hier_ci(e, e[:4], ref)


def test_arm_label_total():
    seen = set()
    for v in O.VERDICTS:
        for c2 in O.C2_STATES:
            for c1 in (True, False):
                for u in (True, False):
                    lab = O.arm_label(v, c2, c1, u)
                    assert lab in O.ARM_LABELS
                    seen.add(lab)
    assert seen == set(O.ARM_LABELS)
    assert O.arm_label("NEG", "fail", True, False) == "neg"  # every arm's negative transfer gets a label
    assert O.arm_label("NEG", "not_run", True, False) == "neg"


def test_p_table_total_and_every_label_reachable():
    seen = {}
    n = 0
    for args in O.all_p_inputs():
        lab = O.p_cell_label(*args)
        assert lab in O.P_LABELS, (args, lab)
        seen.setdefault(lab, args)
        n += 1
    assert n == 4 * 2 * 2 * 4 * 2 * 2
    assert set(seen) == set(O.P_LABELS)


def test_p_table_rows():
    f = O.p_cell_label
    assert f("WIN", "pass", True, "WIN", "pass", False) == "P-own-labels"
    assert f("WIN", "pass", True, "WIN", "fail", False) == "P-own-labels-source-carried"
    assert f("WIN", "pass", True, "NULL", "pass", False) == "P-no-label-need"
    assert f("WIN", "pass", True, "INC", "fail", False) == "P-no-label-need-source-carried"
    assert f("WIN", "fail", True, "WIN", "pass", False) == "P-invalid-win"
    assert f("WIN", "pass", False, "WIN", "pass", False) == "P-invalid-win"
    assert f("NEG", "pass", True, "NEG", "pass", False) == "P-neg"
    assert f("NULL", "pass", True, "NULL", "pass", False) == "P-null"
    assert f("NULL", "fail", True, "NULL", "pass", False) == "P-null-noread"
    assert f("INC", "pass", True, "INC", "pass", False) == "P-inconclusive"
    assert f("INC", "fail", True, "INC", "pass", False) == "P-inconclusive-noread"
    assert f("WIN", "pass", True, "WIN", "pass", True) == "P-unstable"
    with pytest.raises(ValueError):
        f("WIN", "not_run", True, "WIN", "pass", False)


def test_track_o_and_outcome():
    valid, neg = "P-own-labels", "P-neg"
    assert O.track_o_label({"3": "P-null", "12": valid, "24": "P-no-label-need"}) == "O-win"
    assert O.track_o_label({"3": neg, "12": neg, "24": valid}) == "O-neg"
    assert O.track_o_label({"3": neg, "12": valid, "24": "P-null"}) == "O-mixed"
    assert O.track_o_label({"3": "P-unstable", "12": valid, "24": valid}) == "O-unstable"
    cells = {("F", 3): "P-invalid-win", ("F", 12): valid, ("O", 3): "P-null", ("O", 12): valid, ("O", 24): valid}
    out = O.outcome(cells)
    assert out == {"primary": valid, "HA2": "P-invalid-win", "HA3": "O-win", "agree": True}
    cells[("O", 24)] = "P-null"
    assert O.outcome(cells)["agree"] is False
    # every combination of track-O cell labels maps to one O label
    from itertools import product
    for combo in product(O.P_LABELS, repeat=3):
        assert O.track_o_label(dict(zip(("3", "12", "24"), combo))) in O.O_LABELS
