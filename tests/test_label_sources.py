"""Tests of fidetype.trust.label_sources (P5-48): the wrong-commit bound under two label sources.

Pins: the label rules, the bound (= cp_upper), the comparison table, the audit-corrected bound (valid in a
simulation where feedback misses errors), the card field, and that ``fidetype.trust`` does not import the module.
"""

from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
import pytest

from fidetype.trust import label_sources as LS
from fidetype.utils.binomial import cp_upper


def test_not_imported_by_trust_package():
    code = ("import sys, fidetype.trust; "
            "print('fidetype.trust.label_sources' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "False"


def test_labels_from_truth_and_feedback():
    assert LS.labels_from_truth([True, True, False], ["a  b", "x", "q"], [" a b", "y", "z"]) == [0, 1, 0]
    fb = LS.labels_from_feedback([True, True, True, True, False, True, True],
                                 ["accept", "correction", None, True, "reject", 0.0, "silent"])
    assert fb == [0, 1, None, 1, 0, 0, 0]
    with pytest.raises(ValueError):
        LS.labels_from_feedback([True], ["maybe"])
    with pytest.raises(ValueError):
        LS.labels_from_truth([True], ["a", "b"], ["a"])


def test_bound_is_cp_upper_and_missing_counts_as_wrong():
    b = LS.wrong_commit_bound([1, 0, 0, None, 0], delta=0.1, source="user-feedback")
    assert b["k"] == 2 and b["missing"] == 1 and b["n"] == 5
    assert b["upper"] == pytest.approx(cp_upper(2, 5, 0.1))
    assert b["label_source"]["name"] == "user-feedback"
    with pytest.raises(ValueError):
        LS.wrong_commit_bound([0], delta=0.0)


def test_compare_table_and_difference():
    truth = [1, 1, 0, 0, 1, 0, 0, 0]
    fb = [1, 0, 0, 1, 0, 0, 0, 0]
    com = [True, True, True, True, True, False, False, True]
    r = LS.compare_label_sources(truth, fb, committed=com, delta=0.1)
    assert r["table"] == {"both": 1, "a_only": 2, "b_only": 1, "neither": 2, "counted": "commits"}
    assert r["a"]["k"] == 3 and r["b"]["k"] == 2
    assert r["difference"]["rate"] == pytest.approx((2 - 3) / 8)
    assert r["difference"]["upper"] == pytest.approx(cp_upper(2, 8, 0.1) - cp_upper(3, 8, 0.1))
    assert 0 < r["exact_test_p"] <= 1
    same = LS.compare_label_sources(truth, truth)
    assert same["exact_test_p"] == 1.0 and same["difference"]["upper"] == 0.0


def test_audit_corrected_bound_basic():
    r = LS.audit_corrected_bound([0] * 100, [0] * 20, [0] * 20, delta=0.1)
    assert r["vacuous"] and r["upper"] == 1.0  # no wrong commit in the audit: m unknown
    r = LS.audit_corrected_bound([1] * 10 + [0] * 290, [1] * 30 + [0] * 70, [1] * 30 + [0] * 70, delta=0.1)
    assert r["miss"]["missed"] == 0
    assert r["upper"] == pytest.approx(cp_upper(10, 300, 0.05) / (1 - cp_upper(0, 30, 0.05)))


def test_feedback_bound_undercovers_and_corrected_bound_covers():
    # synthetic: true wrong-commit rate 0.15 among items, the user notices half of the errors
    rng = np.random.default_rng(0)
    p_true, p_notice, n, a, reps, delta = 0.15, 0.5, 400, 200, 300, 0.1
    cov_fb = cov_tr = cov_cor = 0
    for _ in range(reps):
        wrong = (rng.random(n) < p_true).astype(int)
        notice = rng.random(n) < p_notice
        fb = (wrong & notice).astype(int)
        cov_tr += LS.wrong_commit_bound(list(wrong), delta=delta)["upper"] >= p_true
        cov_fb += LS.wrong_commit_bound(list(fb), delta=delta)["upper"] >= p_true
        aud = rng.choice(n, a, replace=False)
        cor = LS.audit_corrected_bound(list(fb), list(wrong[aud]), list(fb[aud]), delta=delta)
        cov_cor += cor["upper"] >= p_true
    assert cov_tr / reps >= 0.85
    assert cov_fb / reps < 0.2
    assert cov_cor / reps >= 0.9


def test_card_field():
    card = {"schema": "x", "real": {"n": 3}}
    assert LS.label_source_of(card) == {**LS.BENCHMARK_DEFAULT.to_dict(), "stated": False}
    c2 = LS.with_label_source(card, "user-feedback")
    assert c2["real"] == card["real"] and "label_source" not in card
    assert LS.label_source_of(c2)["name"] == "user-feedback" and LS.label_source_of(c2)["stated"]
    with pytest.raises(ValueError):
        LS.with_label_source(card, "guess")


def test_cli(tmp_path):
    rows = [{"committed": True, "truth_wrong": 1, "feedback_wrong": 0},
            {"committed": True, "truth_wrong": 0, "feedback_wrong": 0},
            {"committed": False, "truth_wrong": 0, "feedback_wrong": 0}]
    (tmp_path / "l.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert LS.main(["compare", str(tmp_path / "l.jsonl"), "--out", str(tmp_path / "r.json")]) == 0
    r = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert r["a"]["k"] == 1 and r["b"]["k"] == 0 and r["table"]["a_only"] == 1
    (tmp_path / "card.json").write_text(json.dumps({"schema": "s"}), encoding="utf-8")
    assert LS.main(["stamp", str(tmp_path / "card.json"), "--out", str(tmp_path / "c2.json")]) == 0
    c2 = json.loads((tmp_path / "c2.json").read_text(encoding="utf-8"))
    assert c2["label_source"]["name"] == "prompted-truth" and c2["schema"] == "s"
