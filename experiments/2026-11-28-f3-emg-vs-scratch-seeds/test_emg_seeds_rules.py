"""CPU tests for emg_seeds_rules.py (no data, no GPU): session roles, the N-seed verdict, and the outcome table.
The table test enumerates every input combination and checks that each maps to exactly one named label and that
every named label is reachable (no dead row, no fallback label)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import emg_seeds_rules as O  # noqa: E402

COUNTS = {"20220518": 30, "20220523": 48, "20220525": 36, "20220601": 48, "20220603": 48, "20220606": 47,
          "20220608": 25, "20220613": 48, "20220615": 36, "20220622": 48, "20220901": 30, "20220929": 24,
          "20221006": 24, "20221018": 24, "20221025": 23, "20221027": 24, "20221101": 24, "20221103": 24,
          "20221208": 24, "20221215": 12, "20230228": 24}


def test_roles():
    r = O.roles(COUNTS)
    assert r["F"]["test"] == ["20220901", "20220929", "20221006", "20221018", "20221025"]
    assert not set(r["F"]["test"]) & (set(O.P1554_TEST) | set(O.SAME_USER_F_TEST))
    assert r["O"]["test"] == list(O.P1554_TEST)
    assert len(r["F"]["seeds"]) == 12 and len(r["O"]["seeds"]) == 8
    assert not set(r["F"]["seeds"]) & {0, 1, 2, 10, 20, 21, 22, 23, 24}  # no P15-54 seed is reused


def test_verdict_and_ci():
    assert [O.seeds_needed(n) for n in (8, 12)] == [6, 9]
    assert O.verdict([0.05] * 9 + [-0.01] * 3, 0.01, 0.08) == "WIN"
    assert O.verdict([0.05] * 8 + [-0.01] * 4, 0.01, 0.08) == "INC"
    assert O.verdict([0.0] * 12, -0.01, 0.01) == "NULL"
    assert O.verdict([-0.05] * 12, -0.08, -0.02) == "NEG"
    rng = np.random.default_rng(2)
    ref = rng.integers(20, 60, 50)
    e = rng.integers(0, 20, (12, 50))
    c = O.hier_ci(e + 4, e, ref, n=2000)  # A makes 4 more edits per sentence: A is worse
    assert c["hi"] < 0 and O.verdict(c["d_seeds"], c["lo"], c["hi"]) == "NEG"


def test_p1554_rule():
    assert O.p1554_rule([{"d": 0.1, "lo": 0.01}] * 2 + [{"d": 0.1, "lo": -0.01}])
    assert not O.p1554_rule([{"d": 0.088, "lo": 0.01}] * 2 + [{"d": -0.027, "lo": -0.1}])  # P15-54 E vs R at 12


def test_e_table_total_and_every_label_reachable():
    seen = set()
    n = 0
    for args in O.all_e_inputs():
        lab = O.e_label(*args)
        assert lab in O.E_LABELS, (args, lab)
        seen.add(lab)
        n += 1
    assert n == 4 * 2 * 2 * 4 * 2
    assert seen == set(O.E_LABELS)


def test_e_table_rows():
    f = O.e_label
    assert f("WIN", "pass", True, "WIN", False) == "E-trunk"
    assert f("WIN", "pass", True, "NULL", False) == "E-head"
    assert f("WIN", "pass", True, "NEG", False) == "E-head"
    assert f("WIN", "fail", True, "WIN", False) == "E-invalid-win"
    assert f("WIN", "pass", False, "WIN", False) == "E-invalid-win"
    assert f("NEG", "fail", True, "NULL", False) == "E-neg"
    assert f("NULL", "pass", True, "NULL", False) == "E-null"
    assert f("NULL", "fail", True, "NULL", False) == "E-null-noread"
    assert f("INC", "pass", True, "INC", False) == "E-inconclusive"
    assert f("INC", "fail", True, "INC", False) == "E-inconclusive-noread"
    assert f("WIN", "pass", True, "WIN", True) == "E-unstable"
    with pytest.raises(ValueError):
        f("WIN", "not_run", True, "WIN", False)


def test_e0_and_r_labels_total():
    seen = {O.arm_label(v, "not_run", True, u) for v in O.VERDICTS for u in (True, False)}
    assert seen == {"unstable", "neg", "win-no-control", "null-no-control", "inconclusive-no-control"}
    assert {O.reads_label(s) for s in O.C2_STATES} == {"R-reads", "R-no-read", "R-not-tested"}
    out = O.outcome("E-head", "E-null", "pass", "pass", "null-no-control", "neg")
    assert out["agree"] is False and out["reads_R"]["F"] == "R-reads" and out["E0"]["O"] == "neg"


def test_same_rules_as_sister_plan():
    p = HERE.parent / "2026-11-28-f3-same-user-pretraining" / "same_user_rules.py"
    spec = importlib.util.spec_from_file_location("sister_outcome", p)
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    assert (S.SESOI, S.SEED_FRACTION, S.VERDICTS, S.ARM_LABELS) == (O.SESOI, O.SEED_FRACTION, O.VERDICTS,
                                                                   O.ARM_LABELS)
    rng = np.random.default_rng(3)
    for _ in range(50):
        d = rng.normal(0, 0.05, int(rng.integers(3, 13))).tolist()
        lo, hi = sorted(rng.normal(0, 0.05, 2))
        assert S.verdict(d, lo, hi) == O.verdict(d, lo, hi)
    for v in O.VERDICTS:
        for c2 in O.C2_STATES:
            for c1 in (True, False):
                for u in (True, False):
                    assert S.arm_label(v, c2, c1, u) == O.arm_label(v, c2, c1, u)
