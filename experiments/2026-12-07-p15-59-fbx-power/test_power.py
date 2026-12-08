"""Check the sufficient-count simulation against the production itemwise functions in isolation."""

import ast
from pathlib import Path

import numpy as np

import power


def production_gate():
    # The E2 runner's top-level imports start a training environment. Execute the
    # two unmodified pure functions from its source without importing that environment.
    path = Path(__file__).resolve().parents[1] / "2026-11-23-e2-self-teaching-t15/e2.py"
    tree = ast.parse(path.read_bytes(), filename=str(path))
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("norm", "ipw_challenger_test")]
    namespace = {"ipw_slack": power.ipw_slack}
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace["ipw_challenger_test"]


def test_matches_production_observed_items():
    gate = production_gate()
    rng = np.random.default_rng(481)
    branches = set()
    for n in (1, 45, 90, 360):
        for w, b, same in ((0, 0, n), (0, n, 0), (n, 0, 0), (0, 0, n - 1), (n//9, n//8, n//2)):
            if w + b + same > n:
                continue
            items = []
            for i in range(n):
                shown = "ch" if rng.random() < .5 else "cp"
                correct = "cp" if i < w else "ch" if i < w + b else None
                # Nonshown truths may also be observed, e.g. after a retype.
                known = correct if shown == correct or rng.random() < .3 else None
                items.append(dict(shown=shown, ch="cp " if i >= n - same else "ch", cp="cp", truth=known))
            report = gate(items, .5)
            assert report["n_diff"] == n - same
            x = sum(row["shown"] == "cp" for row in items[:w])
            y = sum(row["shown"] == "ch" for row in items[w:w+b])
            assert (report["worse_seen"], report["better_seen"]) == (x, y)
            identical, ni, absolute = power.decisions(n, n - same, x, y)
            which = "identical top-1" if identical else "noninferior" if ni else "few worse items" if absolute else None
            assert (ni, absolute, which) == (report["pass_ni"], report["pass_abs"], report["passed_by"])
            branches.add(which)
    assert branches == {None, "identical top-1", "noninferior", "few worse items"}


def test_strict_feasibility_and_error_denominators():
    assert not power.decisions(45, np.arange(46), 0, 0)[2].any()
    assert not power.decisions(68, 1, 0, 0)[2] and power.decisions(69, 1, 0, 0)[2]
    for n in power.SIZES:
        r = power.simulate(n, "joint-null", 300)
        assert r["unsafe_n"] == r["all_n"] == 300 and r["safe_high"] is None
        assert r["unsafe_pass"] == r["all_pass"]
    r = power.simulate(135, "session-mixture", 2000)
    assert r == power.simulate(135, "session-mixture", 2000)
    assert r["safe_n"] + r["unsafe_n"] == r["all_n"]
    assert r["safe_pass"] + r["unsafe_pass"] == r["identical"] + r["noninferior"] + r["absolute"]
    assert 0 < power.interval(0, 20000)[1] < .001
