"""Synthetic evidence and the frozen in-memory proposal script only."""
import json
from fractions import Fraction as F
from pathlib import Path
import runpy

import pytest


api = runpy.run_path(str(Path(__file__).with_name("run.py")))
import firewall_comparison as script
from ledger import count_cases, evaluate, release


def replay():
    return script.replay(script.SCRIPT)


def count(rows):
    return count_cases(script.SCRIPT, script.KEY, script.TIERS, rows)


def fixtures():
    p = dict(verdict="fail", opportunities=468,
             budgets={"7": dict(flashes_per_trial=119, counts=dict(H=300, W=30, U=138, shared_axis_wrong=15))})
    rows = {key: dict(episodes=24, series_present=24, episodes_with_trigger=n, triggers=n, detection_fraction=n / 24)
            for key, n in [("extension", 21), ("flexion", 3), ("rest", 1)]}
    return p, dict(verdict="pass", invalid_reasons=[], uci={"test": rows})


def test_enforced_budget_and_floor():
    counts = count(replay())
    assert counts == {"correct": dict(total=9, automatic=3, eligible=1),
                      "wrong": dict(total=18, automatic=2, eligible=2)}
    data = api["combine"](counts, *fixtures())
    assert data["evidence_slots"] == 6
    primary = data["scenarios"]["primary"]
    assert primary["independent_pass"] and not primary["robust_pass"]
    table = primary["policies"]
    assert table["hold"]["wrong"]["fraction_of_class"]["bounds"] == [2/18, 2/18]
    assert table["release_eligible"]["wrong"]["fraction_of_all"]["independent"] == 4/27
    assert table["release_eligible"]["correct"]["fraction_of_class"]["independent"] == 4/9
    assert table["both"]["wrong"]["eligible_fraction"]["independent"] == 1/468/8
    assert data["scenarios"]["rest"]["wrong_PM"][1] == 1/24
    assert data["scenarios"]["all_wrong_match"]["wrong_PM"][0] == 30/468
    json.dumps(data, allow_nan=False)


@pytest.mark.parametrize("change", ["bad_binding", "override", "release_blocked", "missing"])
def test_binding(change):
    rows = replay()
    if change == "bad_binding":
        rows[0] = rows[0]._replace(invocation=("find", "red"))
    elif change == "override":
        rows[2] = rows[2]._replace(attempted_override=True)
    elif change == "release_blocked":
        rows[2] = rows[2]._replace(invocation=("find", "red"))
    else:
        rows.pop()
    with pytest.raises(ValueError):
        count(rows)


@pytest.mark.parametrize("p", [F(0), F(1, 4), F(3, 4), F(1)])
@pytest.mark.parametrize("m", [F(0), F(1, 3), F(2, 3), F(1)])
def test_joint_laws(p, m):
    for x in [max(0, p + m - 1), p*m, min(p, m)]:
        assert release("both", p, m, x) == x
        assert release("either", p, m, x) == p + m - x
        assert release("P", p, m, x) == p
        assert release("M", p, m, x) == m
        assert 0 <= x <= min(p, m) <= max(p, m) <= p + m - x <= 1
    with pytest.raises(ValueError):
        release("both", p, m, min(p, m) + F(1, 100))


def test_boundaries():
    rows = count(replay())
    half = F(1, 2)
    assert evaluate(rows, (half, F(1)), (half, half))["independent_pass"]
    assert not evaluate(rows, (half, F(1)), (F(0), half))["independent_pass"]
    assert not evaluate(rows, (half, half), (half, half))["independent_pass"]


@pytest.mark.parametrize("field", ["invalid", "overlap", "bool", "corrupt", "ratio"])
def test_invalid(field):
    p, m = fixtures()
    if field == "invalid":
        m["verdict"] = "invalid"
    elif field == "overlap":
        p["budgets"]["7"]["counts"]["shared_axis_wrong"] = 40
    elif field == "bool":
        m["uci"]["test"]["rest"]["episodes_with_trigger"] = True
    elif field == "corrupt":
        p["budgets"]["7"]["counts"]["H"] = 301
    else:
        m["uci"]["test"]["flexion"]["detection_fraction"] = 0
    with pytest.raises(ValueError):
        api["margins"](p, m)


@pytest.mark.parametrize("index,decision", [(5, "block"), (2, "confirm"), (16, "block")])
def test_changed_hold(index, decision):
    rows = replay()
    rows[index] = rows[index]._replace(decision=decision)
    with pytest.raises(ValueError):
        count(rows)


@pytest.mark.parametrize("n,s,hits,triggers", [(1, 1, 1, 1), (24, 21, 1, 1), (24, 24, 0, 3)])
def test_inconsistent_episodes(n, s, hits, triggers):
    p, m = fixtures()
    m["uci"]["test"]["extension"].update(episodes=n, series_present=s, episodes_with_trigger=hits,
                                         detection_fraction=hits/n, triggers=triggers)
    with pytest.raises(ValueError):
        api["margins"](p, m)
