"""Generated final-step vectors only. No experiment runs, recordings or text."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.aligner_routing import recheck as r


ROSTER = tuple((1000 - i, 10 if i % 2 else 30) for i in range(80))


def pin(rows):
    return sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def score(row, edits):
    row["test_edits_final"] = edits
    row["test_cer_final"] = sum(edits) / sum(row["test_ref"])


def row(a, b, seed, ls=False, routed=False):
    name = f"{a}-b{b}-s{seed}" + ("-labelshuf" if ls else "")
    steps = {"3": 1200, "10": 2000, "30": 4000, "100": 2000, "all": 3000}
    rec = dict(run=name, arm=a, budget=b, seed=seed, label_shuffle=ls, steps=steps[b],
               skipped=0, n_train=40, minutes=150. if b == "all" else float(b),
               test_ids=[i for i, _ in ROSTER], test_ref=[n for _, n in ROSTER])
    if b in ("3", "10", "30"):
        rec["recipe"] = "A+F-R20"
    if b in ("30", "all") and not ls:
        rec["c1_shuffled_cer"] = .85
    count = {"R": 9, "S": 9, "T": 13, "E": 10}[a]
    if b == "all":
        count = 10
    elif b == "30" and a in ("R", "S"):
        count = 14
    if routed:
        rec.update(forced_lag=99 if seed else 1, align="uniform" if seed else "forced")
        count = 12 if a == "R" or b == "10" else 9
    score(rec, [15 if ls else count] * 80)
    return rec


@pytest.fixture
def grids():
    old = tuple(row(a, b, s) for s in range(2) for b in ("3", "10", "30", "100", "all")
                for a in "RTES") + (row("E", "30", 0, True),)
    new = tuple(row(a, b, s, routed=True) for s in range(2) for b in ("3", "10", "30") for a in "RS")
    return old, new


def check(old, new, roster=ROSTER):
    return r.recheck(old, new, roster=roster, original_sha256=pin(old), routed_sha256=pin(new))


def test_all_twelve_only_and_aggregate_output(grids):
    before = pin(grids)
    result = check(*grids)
    assert pin(grids) == before
    assert result["replacements"] == 12 and not result["withheld"]
    for side in ("original", "routed"):
        report = result[side]
        assert report["V1"]["pass"] and report["C2"]["pass"]
        assert report["C1"] == {"pass": True, "n_applicable": 16, "failed": 0}
        assert set(report["hypotheses"]) == {"H2", "H3", "H4"}
    for h, wins, status in [("H2", [True] * 3, "pass"), ("H3", [False] * 3, "fail"),
                            ("H4", [False, True, False], "partial")]:
        original = result["original"]["hypotheses"][h]
        revised = result["routed"]["hypotheses"][h]
        assert [q["win"] for q in original["per_budget"]] == [False, False, True]
        assert [q["win"] for q in revised["per_budget"]] == wins
        assert revised["status"] == status
    public = json.dumps(result, allow_nan=False)
    for key in ("test_ids", "test_ref", "edits", "labelshuf", "R-b", "recipe", "H1", "run"):
        assert key not in public


def test_paired_seed_averages_ratio_of_sums_and_strict_spread(grids):
    old, new = grids
    # Uncertain improvement, then a positive CI exactly tied with the spread.
    score(new[0], [0, 22] * 40)
    score(new[6], [2, 20] * 40)
    score(new[2], [12, 13] * 40)
    score(new[8], [17, 18] * 40)
    first, second, _ = check(old, new)["routed"]["hypotheses"]["H2"]["per_budget"]
    rng = np.random.default_rng(0)
    idx = rng.integers(80, size=(10000, 80))
    delta = np.array([-9, 11] * 40)[idx].sum(1) / np.array([30, 10] * 40)[idx].sum(1)
    assert first["ci95"] == pytest.approx(np.percentile(delta, [2.5, 97.5]))
    assert first["delta"] > first["spread"] and first["ci95"][0] < 0 and not first["win"]
    assert second["ci95"][0] > 0 and second["delta"] == second["spread"] == .25
    assert not second["win"]


@pytest.mark.parametrize("gate", ["V1", "original C1", "routed C1", "C2", "C2 gap"])
def test_withhold_even_when_r8_has_wins(grids, gate):
    old, new = grids
    if gate == "V1":
        for rec in old:
            if rec["budget"] == "all":
                score(rec, [11] * 80)
    elif gate == "original C1":
        old[8]["c1_shuffled_cer"] = .849  # CER exactly .70
    elif gate == "routed C1":
        new[4]["c1_shuffled_cer"] = .849
    elif gate == "C2":
        score(old[-1], [14] * 80)
    else:
        score(old[10], [14] * 80)  # E normal .70 requires .80
    result = check(old, new)
    assert result["withheld"]
    assert all(result[k]["hypotheses"] is None for k in ("original", "routed"))
    side = "original" if gate == "original C1" else "routed"
    failed = "C1" if "C1" in gate else gate.split()[0]
    assert not result[side][failed]["pass"]


@pytest.mark.parametrize("bad", ["absent", "extra", "missing_c2", "swap", "protected", "deranged",
                                  "skip", "step", "route", "lag", "recipe", "subset", "control",
                                  "no_shuffle", "score", "length", "ids", "duplicate", "truncated",
                                  "negative", "bool", "float", "run", "seed", "unknown"])
def test_malformed_even_with_matching_pins(grids, bad):
    old, new = grids
    item = new[0]
    if bad == "absent":
        new = new[:-1]
    elif bad == "extra":
        new += (item,)
    elif bad == "missing_c2":
        old = old[:-1]
    elif bad == "swap":
        new = (new[1], new[0], *new[2:])
    elif bad == "protected":
        new = (old[1], *new[1:])
    elif bad == "no_shuffle":
        del old[16]["c1_shuffled_cer"]
    elif bad == "control":
        new[4]["c1_shuffled_cer"] = float("nan")
    elif bad == "length":
        old[-1]["test_ref"].reverse()
    elif bad == "ids":
        item["test_ids"].reverse()
    elif bad == "duplicate":
        item["test_ids"][1] = item["test_ids"][0]
    elif bad == "truncated":
        item["test_edits_final"].pop()
    elif bad in ("negative", "bool", "float"):
        item["test_edits_final"][0] = {"negative": -1, "bool": True, "float": 12.}[bad]
    else:
        item.update({"deranged": dict(label_shuffle=True), "skip": dict(skipped=1),
                     "step": dict(steps=1199), "route": dict(align="uniform"),
                     "lag": dict(forced_lag=101), "recipe": dict(recipe="A"),
                     "subset": dict(minutes=2.), "score": dict(test_cer_final=.5),
                     "run": dict(run="private-marker"), "seed": dict(seed=False),
                     "unknown": dict(partial=True)}[bad])
    with pytest.raises(ValueError, match="inconsistent paired evidence"):
        check(old, new)


@pytest.mark.parametrize("which", ["protected", "routed"])
def test_recomputed_cer_does_not_override_external_pin(grids, which):
    old, new = grids
    pins = pin(old), pin(new)
    score(old[12] if which == "protected" else new[0], [13] * 80)
    with pytest.raises(ValueError):
        r.recheck(old, new, roster=ROSTER, original_sha256=pins[0], routed_sha256=pins[1])


def test_same_forged_order_across_whole_grid(grids):
    for seq in grids:
        for rec in seq:
            rec["test_ids"].reverse()
    with pytest.raises(ValueError):
        check(*grids)


def test_changed_c1_applicability_and_lag_endpoints(grids):
    old, new = grids
    new[0].update(forced_lag=0, align="uniform")
    new[1].update(forced_lag=98, align="forced")
    new[6].update(forced_lag=100, align="uniform")
    # Only the revised 30-minute row exceeds .70. Its weak shuffle no longer applies.
    score(new[4], [15] * 80)
    new[4]["c1_shuffled_cer"] = .50
    result = check(old, new)
    assert not result["withheld"]
    assert result["original"]["C1"]["n_applicable"] == 16
    assert result["routed"]["C1"]["n_applicable"] == 15
    assert result["original"]["C2"] == result["routed"]["C2"]


def test_duplicate_roster_rejected_even_if_all_vectors_agree(grids):
    for seq in grids:
        for rec in seq:
            rec["test_ids"][2] = ROSTER[0][0]
    with pytest.raises(ValueError):
        check(*grids, roster=ROSTER[:2] + (ROSTER[0],) + ROSTER[3:])


@pytest.mark.parametrize("field", ["n_train", "minutes"])
@pytest.mark.parametrize("case", ["C2", "protected", "paired", "routed"])
def test_subset_drift_with_recomputed_pins(grids, field, case):
    old, new = grids
    if case == "C2":
        old[-1][field] += 1
    elif case == "protected":
        old[33][field] += 1  # T, 100 min, seed 1
    elif case == "paired":
        # The two R readouts agree with each other but disagree with T/E/S.
        old[20][field] += 1
        new[6][field] += 1
    else:
        new[0][field] += 1
    with pytest.raises(ValueError, match="inconsistent paired evidence"):
        check(old, new)


def test_subset_can_vary_by_seed_and_budget(grids):
    for rows in grids:
        for rec in rows:
            if rec["budget"] == "10" and rec["seed"] == 1:
                rec.update(n_train=41, minutes=10.025)
    assert not check(*grids)["withheld"]
