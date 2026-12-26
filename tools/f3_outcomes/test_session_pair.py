"""Generated counts only. Run the isolated frozen functions without trainer imports."""
import ast
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes import session_pair as pair  # noqa: E402

EXP = ROOT / "experiments"
PLAN_B = EXP / "2026-11-28-f3-emg-vs-scratch-seeds"
spec = importlib.util.spec_from_file_location("rules", PLAN_B / "emg_seeds_rules.py")
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)


def isolated(path, name, **env):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == name]
    assert len(tree.body) == 1
    exec(compile(tree, path.name, "exec"), dict(np=np, **env), env)
    return SimpleNamespace(**{name: env[name]})


def inputs(arm="E0", budget=12, size=100, differences=(0, 0, 0, 0, 0)):
    roster = [(1000-i, size) for i in range(50)]
    a, r = [], []
    for seed, diff in enumerate(differences, 60):
        for i, (uid, n) in enumerate(roster):
            row = pair.Row(arm, budget, seed, i, uid, n, 5)
            a.append(row)
            r.append(row._replace(arm="R", edits=5 + diff))
    return dict(arm=arm, budget=budget, transfer=a, baseline=r, roster=roster, rules=rules)


def test_frozen_plan_b_and_original_secondary_exact_match():
    e1 = isolated(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py", "bootstrap_delta")
    f3s = isolated(EXP / "2026-11-25-f3-small-data-falcon/f3s.py", "win", e1=e1)
    historical = isolated(PLAN_B / "emgseeds.py", "compare", f3s=f3s, RU=rules)
    rng = np.random.default_rng(22)
    ref = rng.integers(1, 80, size=50).tolist()
    case = inputs("E", 24)
    case["roster"] = [(1000-i, n) for i, n in enumerate(ref)]
    runs = {}
    for kind, arm in (("transfer", "E"), ("baseline", "R")):
        rows = []
        for seed in range(60, 65):
            edits = rng.integers(0, 38, size=50).tolist()
            runs[arm, 24, seed] = dict(test_ref=ref, test_edits_final=edits,
                                      test_cer_final=sum(edits) / sum(ref))
            rows.extend(pair.Row(arm, 24, seed, i, 1000-i, ref[i], e, attempt=seed % 3)
                        for i, e in enumerate(edits))
        case[kind] = rows
    cfg = dict(bootstrap_n=10000, bootstrap_seed=0, seed_ci_min=4)
    expected = historical.compare("E", "R", runs, list(range(60, 65)), 24, cfg)
    del expected["untrained_seeds"], expected["unstable"]
    assert pair.compare(**case) == dict(expected, budget=24)


@pytest.mark.parametrize("diff,decision,secondary", [
    ((1, 1, 1, 1, 1), "WIN", True),
    ((1, 1, 1, 1, 0), "WIN", False),
    ((-1, -1, -1, -1, 0), "NEG", False),
    ((2, 2, 2, 0, 0), "NULL", False),
    ((3, 3, 3, 0, 0), "INC", False),
    ((-3, -3, -3, 0, 0), "INC", False),
])
def test_sign_threshold_strict_equivalence_and_secondary(diff, decision, secondary):
    out = pair.compare(**inputs(budget=3, differences=diff))
    assert out["verdict"] == decision and out["secondary_p1554_rule"] is secondary
    assert out["d_seeds"] == [d / 100 for d in diff]


@pytest.mark.parametrize("strong", [3, 4])
def test_secondary_needs_four_strictly_positive_intervals(strong):
    case = inputs()
    # The weaker seeds improve on just one sentence. Resamples can miss it.
    case["baseline"] = [row._replace(edits=6) if row.seed < 60 + strong or row.index == 0 else row
                        for row in case["baseline"]]
    out = pair.compare(**case)
    assert out["verdict"] == "WIN" and out["n_d_positive"] == 5
    assert sum(p["ci95"][0] > 0 for p in out["per_seed"]) == strong
    assert out["secondary_p1554_rule"] is (strong == 4)


def test_worst_case_resampled_sum_boundary():
    limit = 2**53 // 50
    case = inputs(size=limit)
    case["baseline"] = [row._replace(edits=limit) for row in case["baseline"]]
    case["transfer"] = [row._replace(edits=0) for row in case["transfer"]]
    assert pair.compare(**case)["ci95"] == [1., 1.]
    for bad in (inputs(size=limit + 1), inputs(size=True), inputs(size=0)):
        with pytest.raises(ValueError):
            pair.compare(**bad)


@pytest.mark.parametrize("fields", [
    dict(arm="E"), dict(budget=24), dict(seed=63), dict(seed=64.), dict(index=48),
    dict(index=49.), dict(uid=952), dict(ref=99), dict(ref=100.), dict(edits=-1),
    dict(edits=True), dict(edits=0.), dict(edits=2**53 // 50 + 1),
    dict(attempt=1), dict(attempt=True), dict(control="C1"), dict(draw=0),
])
def test_wrong_last_row_rejected_before_bootstrap(fields):
    case = inputs()
    rows = case["baseline"]
    rows[-1] = rows[-1]._replace(**fields)
    case["rules"] = None  # any inference would fail this test
    with pytest.raises(ValueError):
        pair.compare(**case)


def test_joint_permutation_and_duplicate_or_partial_roster_rejected():
    case = inputs()
    for rows in (case["transfer"], case["baseline"]):
        rows[0], rows[1] = rows[1]._replace(index=0), rows[0]._replace(index=1)
    with pytest.raises(ValueError):
        pair.compare(**case)
    for field in ("transfer", "baseline", "roster"):
        case = inputs()
        case[field].pop()
        with pytest.raises(ValueError):
            pair.compare(**case)
    case = inputs()
    case["roster"][0] = case["roster"][1]
    with pytest.raises(ValueError):
        pair.compare(**case)


@pytest.mark.parametrize("arm,budget", [("R", 12), ("E0", 12.), ("E", 6)])
def test_outside_registered_scope(arm, budget):
    with pytest.raises(ValueError):
        pair.compare(**inputs(arm, budget))
