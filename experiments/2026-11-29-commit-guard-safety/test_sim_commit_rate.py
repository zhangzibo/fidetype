"""CPU tests of sim_commit_rate.py (synthetic data only; no GPU, no recording).

Run: set HIP_VISIBLE_DEVICES=-1 and CUDA_VISIBLE_DEVICES=-1, then
     python -m pytest -q experiments/2026-11-29-commit-guard-safety/test_sim_commit_rate.py
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_commit_rate as S  # noqa: E402

SMALL = (120, 150, 90, 200)


def _tuning(seed=0, acc=0.6, n=279):
    rng = np.random.default_rng([seed, 8])
    mu = S.mu_for_accuracy(acc) + 0.3
    return [S.make_item(rng, mu) for _ in range(n)]


def test_prefix_loss_is_monotone_in_the_threshold():
    """A lower threshold commits a longer prefix; a wrong prefix stays wrong (the LTT / ACI monotonicity)."""
    rng = np.random.default_rng(1)
    items = [S.make_item(rng, S.mu_for_accuracy(0.6)) for _ in range(300)]
    prev = -1
    for lam in sorted(S.GRID, reverse=True):
        loss = 0
        for it in items:
            k = S.longest_prefix(it["pscore"], lam)
            loss += int(k > 0 and not bool(it["right"][k - 1]))
        assert loss >= prev
        prev = loss


def test_45_item_block_certifies_only_zero_wrong_commits():
    """0.95 ** 45 = 0.099 <= 0.1, but one wrong commit in 45 gives p 0.33 > 0.1 (why n_check 45 is so strict)."""
    assert S.binomial_upper_pvalue(0, 45, 0.05) == 1.0
    from fidetype.trust.risk_control import binomial_pvalue

    assert binomial_pvalue(0 / 45, 45, 0.05) <= 0.1
    assert binomial_pvalue(1 / 45, 45, 0.05) > 0.1


def test_e2_rule_with_all_minus_inf_scores_gives_the_degenerate_threshold_zero():
    """If no check item reaches commit_p, every check score is -inf, the risk is 0 at every grid value and the block
    LTT walks to the bottom of the grid: lambda_session = 0.0 (it certifies nothing)."""
    rng = np.random.default_rng(2)
    items = [S.make_item(rng, S.mu_for_accuracy(0.3)) for _ in range(45)]
    for it in items:
        it["sent"] = 0.01  # below commit_p 0.3 -> -inf on the E2 path
    assert S.ltt(items, "sentence", True) == 0.0


def test_rules_are_deterministic_and_the_aci_identity_holds():
    stream = S.make_stream(0, 0.6, sizes=SMALL)
    tun = _tuning()
    for rule in S.RULES:
        a = S.run_rule(rule, stream, tun, 0.9, 0.82, 0)
        b = S.run_rule(rule, stream, tun, 0.9, 0.82, 0)
        assert a == b
        assert a["aci_identity_holds"]
        assert 0 <= a["wrong"] <= a["commits"] <= a["phase_c_items"]
        assert a["observed_wrong"] <= a["wrong"]


def test_prefix_rule_commits_more_than_the_e2_rule_on_the_same_stream():
    stream = S.make_stream(1, 0.6, sizes=SMALL)
    tun = _tuning(1)
    e2 = S.run_rule("e2", stream, tun, 0.9, 0.82, 1)
    pre = S.run_rule("prefix45", stream, tun, 0.9, 0.82, 1)
    assert pre["commits"] > e2["commits"]


def test_cp_upper_matches_known_values():
    assert math.isclose(S.cp_upper(0, 45), 1 - 0.05 ** (1 / 45), rel_tol=1e-6)
    assert S.cp_upper(10, 400) < 0.05 < S.cp_upper(14, 400)


def test_check_truth_known_is_the_default_and_pessimistic_masks_only():
    """Amendment 1: "known" (prompted block) is the default and gives the plan.md section 4 path; "pessimistic"
    only turns right prefixes into wrong ones, so the block LTT threshold can only rise."""
    stream = S.make_stream(0, 0.6, sizes=SMALL)
    tun = _tuning()
    assert S.run_rule("prefix45", stream, tun, 0.9, 0.82, 0) == S.run_rule("prefix45", stream, tun, 0.9, 0.82, 0,
                                                                            "known")
    import pytest

    with pytest.raises(ValueError):
        S.run_rule("prefix45", stream, tun, 0.9, 0.82, 0, "other")
    block = stream[0][S.N_A:S.N_A + S.N_B]
    masked = S.mask_block(block, np.random.default_rng(0))
    for a, b in zip(block, masked):
        assert not (b["right"] & ~a["right"]).any()  # never a wrong prefix made right
        if a["right"][-1]:
            assert (b["right"] == a["right"]).all()  # a right top-1 is accepted: truth known
    assert sum(not b["right"].any() for b in masked) > sum(not a["right"].any() for a in block)
    lam_k, lam_p = S.ltt(block, "prefix", False), S.ltt(masked, "prefix", False)
    assert lam_p >= lam_k