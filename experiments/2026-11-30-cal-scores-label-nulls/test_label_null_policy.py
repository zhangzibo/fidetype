"""Generated labels only. Do not load the experiment's environment or files."""

import ast
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def control():
    # The runner configures threads at import. Load just the control definitions.
    source = Path(__file__).with_name("run.py")
    names = {"within_group_support", "check_b2t_fallback", "GuardData", "fnum",
             "null_labels", "derangement", "group_control", "shuffled_groups", "nw_fixed_share"}
    body = [n for n in ast.parse(source.read_bytes()).body
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    scope = dict(np=np, math=math)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), scope)
    return SimpleNamespace(**scope)


def test_support_uses_only_committable_labels_and_keeps_groups_distinct(control):
    # Empty, singleton, constant, 19/1, 20/1 (total/right), and balanced six.
    groups = [(0, 0), (1, 1), (30, 0), (19, 1), (20, 1), (6, 3)]
    rows = [(g, i < n, i < k) for g, (n, k) in enumerate(groups) for i in range(n + 1)]
    users, comm, right = map(np.array, zip(*rows))
    report = control.within_group_support(users, comm, right)
    assert report == dict(minimum_labelings=20, no_committable=1, below_minimum=3,
                          meets_minimum=2, scope="pooled only; no individual p-values or verdicts")


def test_control_keeps_small_groups_in_both_sides_of_rank(control):
    users = np.array([0, 1, 1, 2, 2, 2, 2, 2, 2])
    comm = np.ones(len(users), bool)
    right = np.array([True, False, True] * 3)
    calls = []

    def generated(kind, rng, floor, groups=None):
        if kind == "NW":
            np.testing.assert_array_equal(np.bincount(users if groups is None else groups), [1, 2, 6])
            calls.append(groups is None)
        return {"commits": 1}

    guard = SimpleNamespace(users=users, comm=comm, right=right, gsum=1,
                            null_run=generated, rng=lambda seed, code: np.random.default_rng(seed))
    control.group_control.__globals__.update(
        NULL_CODE={"NW": 2, "NP": 3}, SEEDS=(1, 2), CTL_NP=2, CTL_GROUPINGS=3,
        CTL_TAG=7, R2_P=0.01, CTL_P=0.01, CTL_R2_MAX=0.05, mwu_greater=lambda a, b: 1.0)
    result = control.group_control(guard, 0)
    assert calls == [True] * 2 + [False] * 6
    assert result["within_group_support"]["below_minimum"] == 3
    assert result["p_identity"] == 1.0
    assert not result["group_identity_effect"]


def make_guard(control, **changes):
    gid = "S-B2T-ours-crc"
    items = dict(score=[0.9, 0.7, 0.2, "-inf"], wrong=[False, True, True, True],
                 g=["a", "a", "b", "b"], fallback_kind="loss", fallback=[0.0] * 4)
    items.update(changes)
    control.GuardData.__init__.__globals__.update(
        GUARDS={gid: ("generated", "fixture", "crc")}, load_items=lambda _: items,
        step_fn=lambda _: lambda *args: (0.5, 2))
    return control.GuardData(gid)


@pytest.mark.parametrize("kind", ["NX", "NW", "NP"])
def test_fixed_fallback_matches_recomputation(control, kind):
    guard = make_guard(control)
    lab = control.null_labels(kind, guard.right, guard.comm, guard.users, np.random.default_rng(7))
    wrong, loss = guard.relabel(lab)
    np.testing.assert_array_equal(wrong, np.where(guard.comm, ~lab, guard.w))
    np.testing.assert_array_equal(loss, np.zeros(4))
    np.testing.assert_array_equal(loss, guard.f_loss)


@pytest.mark.parametrize("changes", [
    {"offer_words": True}, {"fallback": [0, 0, 0, 1]}, {"fallback": [0] * 3},
    {"fallback": [0, np.nan, 0, 0]},
])
def test_inconsistent_fixed_loss_refused(control, changes):
    with pytest.raises(ValueError, match="fixed fallback"):
        make_guard(control, **changes)


def test_offer_flag_follows_new_wrong_label(control):
    guard = make_guard(control, fallback_kind="offer_words_flag", fallback=[True, True, False, True])
    _, loss = guard.relabel(np.array([False, True, False, False]))
    np.testing.assert_array_equal(guard.f_loss, [0, 1, 0, 1])
    np.testing.assert_array_equal(loss, [1, 0, 0, 1])
