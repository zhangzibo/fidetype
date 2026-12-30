"""Synthetic prospective receipts and character counts, entirely in memory."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.e1_c2 import prospective as p


SALT = "generated"
POOL = tuple(divmod(i, 100) for i in range(781))
ROSTER = tuple(((i // 10, 100 + i % 10), 40 if i < 72 else 71) for i in range(80))


def digest(obj):
    return sha256(json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def observe(seed, label):
    def rank(pair):
        fields = (SALT, "budget", str(seed), *map(str, pair))
        return sha256("|".join(fields).encode()).hexdigest()

    order = tuple(sorted(POOL, key=rank))
    positions = np.arange(len(order))
    if label != "normal":
        rng = np.random.default_rng([seed, 77 + int(label[-1])])
        while True:
            draw = rng.permutation(len(order))
            if (draw != positions).all():
                positions = draw
                break
    return p.Assignment(seed, label, order, tuple(map(int, positions)))


@pytest.fixture(scope="module")
def study():
    intended = p.assignments(POOL, salt=SALT)
    runs = []
    for seed in range(5):
        for label in ("normal", "d0", "d1", "d2"):
            observed = observe(seed, label)
            edits = 20 if label == "normal" else 35
            test = tuple((key, length, edits) for key, length in ROSTER)
            runs.append(p.Run(digest([seed, label]), observed, "done", "E", "all", .001, 6000,
                              0, 506.027, label != "normal", test, edits * 80 / 3448))
    return intended, tuple(runs)


def pins(intended, runs, roster=ROSTER):
    plan = digest(["e1-c2-plan-v1", SALT, intended, roster])
    return dict(plan_sha256=plan, observed_sha256=digest(["e1-c2-observed-v1", plan, runs]))


def check(intended, runs, roster=ROSTER):
    return p.readout(intended, runs, salt=SALT, roster=roster, **pins(intended, runs, roster))


def replace(seq, i, value):
    return (*seq[:i], value, *seq[i + 1:])


def counts(run, edits):
    test = tuple((*pair, n) for pair, n in zip(ROSTER, edits, strict=True))
    return run._replace(test=test, test_cer_final=sum(edits) / 3448)


def test_repeated_scores_are_valid_with_distinct_assignments(study):
    planned, runs = study
    assert tuple(r.observed for r in runs) == planned
    assert len({a.permutation for a in planned if a.label != "normal"}) == 15
    report = check(planned, runs)
    assert report["supplement_pass"] and report["original_pass"]
    assert report["n_sentences"] == 80 and report["ref_chars"] == 3448
    assert report["bootstrap_n"] == 10000 and report["bootstrap_seed"] == 0
    assert [r["seed"] for r in report["per_seed"]] == list(range(5))
    public = json.dumps(report, allow_nan=False)
    for word in ("receipt", "order", "permutation", "test_ref", "edits", "sentence_ids",
                 "test_cer_final", runs[0].receipt_sha256, SALT):
        assert word not in public
    assert repr(planned[0]) == "<private assignment>" and repr(runs[0]) == "<private readout>"


def test_independent_bootstrap_and_every_failure_retained(study):
    intended, runs = study
    rows = list(runs)
    for seed in (0, 4):
        rows[4 * seed] = counts(rows[4 * seed], [32] * 80)
        for j in range(3):
            idx = 4 * seed + j + 1
            rows[idx] = counts(rows[idx], [37 + j + 16 * (-1)**i for i in range(80)])
    # One vote despite high mean, two votes despite low mean, then exact .75.
    for seed, totals in enumerate(((2500, 2500, 3100), (2100, 2600, 2600), (2586,) * 3), 1):
        for j, total in enumerate(totals):
            idx = 4 * seed + j + 1
            q, rem = divmod(total, 80)
            rows[idx] = counts(rows[idx], [q + int(i < rem) for i in range(80)])
    report = check(intended, tuple(rows))
    assert not report["supplement_pass"] and not report["original_pass"]
    results = report["per_seed"]
    assert [row["original_pass"] for row in results] == [True, False, False, True, True]
    assert [row["supplement_pass"] for row in results] == [False, False, False, True, False]
    assert [row["individual_passes"] for row in results] == [3, 1, 2, 3, 3]
    for row in results:
        block = rows[4 * row["seed"]:4 * row["seed"] + 4]
        edits = np.array([[item[2] for item in r.test] for r in block])
        diff = edits[1:].mean(0) - edits[0]
        idx = np.random.default_rng(0).integers(80, size=(10000, 80))
        ratios = diff[idx].sum(1) / np.array([n for _, n in ROSTER])[idx].sum(1)
        np.testing.assert_allclose(row["ci95"], np.percentile(ratios, [2.5, 97.5], method="linear"))
        assert row["gap"] == pytest.approx(diff.sum() / 3448)


@pytest.mark.parametrize("bad", ["missing", "extra", "duplicate", "swapped", "receipt", "bool",
                                  "wrong_seed", "missing_order", "reordered", "duplicate_item",
                                  "absent_perm", "fixed", "reused", "out_of_range", "wrong_normal",
                                  "bool_position", "different_draw", "inverse"])
def test_assignment_failures_with_matching_pins(study, bad):
    planned, runs = study
    i = 19
    a = runs[i].observed
    perm, order = a.permutation, a.order
    if bad == "missing":
        runs = runs[:-1]
    elif bad == "extra":
        runs += (runs[i],)
    elif bad == "duplicate":
        runs = replace(runs, i, runs[i - 1])
    elif bad == "swapped":
        runs = runs[:-2] + runs[-2:][::-1]
    elif bad == "receipt":
        runs = replace(runs, i, runs[i]._replace(receipt_sha256=runs[0].receipt_sha256))
    elif bad == "wrong_normal":
        runs = replace(runs, 16, runs[16]._replace(observed=a._replace(label="normal")))
    else:
        wrong = {
            "bool": dict(seed=True), "wrong_seed": dict(seed=1), "missing_order": dict(order=()),
            "reordered": dict(order=order[::-1]), "duplicate_item": dict(order=(order[1], *order[1:])),
            "absent_perm": dict(permutation=None), "fixed": dict(permutation=tuple(range(781))),
            "reused": dict(permutation=(perm[1], *perm[1:])),
            "out_of_range": dict(permutation=(781, *perm[1:])),
            "bool_position": dict(permutation=replace(perm, perm.index(0), False)),
            "different_draw": dict(permutation=planned[i - 1].permutation),
            "inverse": dict(permutation=tuple(map(int, np.argsort(perm))))}[bad]
        runs = replace(runs, i, runs[i]._replace(observed=a._replace(**wrong)))
    with pytest.raises(ValueError):
        check(planned, runs)


@pytest.mark.parametrize("change", ["order", "assignment", "missing", "unordered"])
def test_intended_must_follow_rule_even_when_observation_agrees(study, change):
    planned, runs = study
    if change == "missing":
        planned = planned[:-1]
    elif change == "unordered":
        planned = list(planned)
    else:
        a = planned[1]
        wrong = a._replace(order=a.order[::-1]) if change == "order" else a._replace(permutation=planned[2].permutation)
        planned = replace(planned, 1, wrong)
        runs = replace(runs, 1, runs[1]._replace(observed=wrong))
    with pytest.raises(ValueError):
        check(planned, runs)


@pytest.mark.parametrize("bad", ["equal_length_swap", "missing", "repeated", "wrong_ref", "negative",
                                  "float", "bool", "unordered", "wrong_total", "train_overlap"])
def test_item_evidence_with_matching_pins(study, bad):
    planned, runs = study
    test = runs[-1].test
    key, length, edits = test[0]
    roster = ROSTER
    if bad == "train_overlap":
        roster = ((POOL[0], length), *roster[1:])
        runs = tuple(r._replace(test=((POOL[0], length, r.test[0][2]), *r.test[1:])) for r in runs)
    else:
        wrong = dict(equal_length_swap=(*test[:2][::-1], *test[2:]), missing=test[:-1],
                     repeated=(test[1], *test[1:]), wrong_ref=((key, length + 1, edits), *test[1:]),
                     negative=((key, length, -1), *test[1:]), float=((key, length, float(edits)), *test[1:]),
                     bool=((key, length, False), *test[1:]), unordered=list(test),
                     wrong_total=((key, length, edits + 1), *test[1:]))[bad]
        runs = replace(runs, 19, runs[-1]._replace(test=wrong))
    with pytest.raises(ValueError):
        check(planned, runs, roster)


@pytest.mark.parametrize("change", [dict(observed=None), dict(status="partial"), dict(arm="R"), dict(budget="30"),
                                     dict(lr=.002), dict(steps=5999), dict(skipped=1), dict(minutes=500.),
                                     dict(label_shuffle=False), dict(test_cer_final=float("nan"))])
def test_incomplete_or_foreign_result(study, change):
    planned, runs = study
    with pytest.raises(ValueError):
        check(planned, replace(runs, 19, runs[-1]._replace(**change)))


def test_frozen_pins_and_same_total_edit_swap(study):
    planned, runs = study
    trusted = pins(planned, runs)
    changed = replace(runs, 19, counts(runs[-1], [34, 36] + [35] * 78))
    with pytest.raises(ValueError):
        p.readout(planned, changed, salt=SALT, roster=ROSTER, **trusted)
    with pytest.raises(ValueError):
        p.readout(planned, runs, salt=SALT, roster=ROSTER, **dict(trusted, plan_sha256="0" * 64))


@pytest.mark.parametrize("pool", [POOL[:-1], (POOL[1], *POOL[1:]), list(POOL)])
def test_full_distinct_pool_required(pool):
    with pytest.raises(ValueError):
        p.assignments(pool, salt=SALT)


@pytest.mark.parametrize("order", [(1, 0), (1, 1)])
def test_matching_test_order_across_runs_does_not_override_split(study, order):
    planned, runs = study

    def reorder(seq):
        return (seq[order[0]], seq[order[1]], *seq[2:])

    changed = tuple(r._replace(test=reorder(r.test)) for r in runs)
    with pytest.raises(ValueError):
        check(planned, changed, reorder(ROSTER))
