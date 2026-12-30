"""Synthetic private counts. Run this module directly for the full F3 table."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.e1_c2 import percentage as p, percentage_score as s, supplement
from tools.e1_c2.test_percentage import ROWS
from tools.f3_outcomes.f3_outcomes import check_table


FITS = p.schedule(ROWS)
KEYS = [(r.session, r.trial) for r in ROWS if r.role == "test"]
ROSTER = tuple((k, 43 + int(i < 8)) for i, k in enumerate(KEYS))
REF = np.array([n for _, n in ROSTER])
DEFAULT = dict(normal=1000, shuffled=3100, **{"timing-only": 2500}, d0=3000, d1=3100, d2=3200)


def grid(changes=None, default=None):
    def output(f, kind):
        label = f.condition if kind == "signal" else kind
        key = (f.arm, f.percent, f.seed, label)
        total = (changes or {}).get(key, (default or DEFAULT)[label])
        values = ([total//80 + int(i < total % 80) for i in range(80)]
                  if type(total) is int else total)
        return s.Output(kind, tuple((k, n, v, 17) for (k, n), v in zip(ROSTER, values, strict=True)))
    return tuple(s.Run(f, "done", tuple(output(f, k) for k in f.test_inputs)) for f in FITS)


RUNS = grid()


def test_valid_null_aggregates():
    r = s.score(ROWS, ROSTER, RUNS)
    assert r["verdict"] == "null" and r["raw_hit"] is False and not r["reasons"]
    assert r["d_core"] is r["d_all"] is True and r["coverage"] == "D"
    assert r["applicable"] == 32 and len(r["cells"]) == 16
    assert r["mean_normal"]["E25"] == dict(greedy=1000/3448, lm=1360/3448)
    assert len(r["scratch_minus_transfer"]) == 8
    assert r["cells"]["K100"][1]["sentences"] == 781
    assert set(r["comparisons"]) == {"E10", "E25", "K10", "K25"}
    assert "items" not in json.dumps(r, allow_nan=False)


def test_exact_spread_ties_both_directions_and_minimal_hit():
    changes = {("E", 10, 0, "normal"): 997, ("E", 10, 1, "normal"): 999,
               ("E", 25, 0, "normal"): 996, ("E", 25, 1, "normal"): 998,
               ("K", 10, 0, "normal"): 1003, ("K", 10, 1, "normal"): 1001,
               ("K", 25, 0, "normal"): 1001, ("K", 25, 1, "normal"): 1001}
    r = s.score(ROWS, ROSTER, grid(changes))
    c = r["comparisons"]
    assert c["E10"]["delta"] == c["E10"]["spread"] and not c["E10"]["hit"]
    assert c["K10"]["delta"] == -c["K10"]["spread"] and not c["K10"]["reverse"]
    assert c["E25"]["hit"] and c["K25"]["reverse"]
    assert r["verdict"] == "hit" and r["negative"] == ["K"]
    assert r["coverage"] == "H(E25) + neg(K)" and not (r["d_core"] or r["d_all"])
    assert r["scratch_minus_transfer"]["K25"] == pytest.approx(-1/3448)


def test_negative_only_and_anchor_ignored():
    changes = {("K", 10, 1, "normal"): 1001, ("K", 10, 0, "normal"): 1001,
               ("E", 50, 0, "normal"): 100, ("E", 50, 1, "normal"): 100}
    r = s.score(ROWS, ROSTER, grid(changes))
    assert r["verdict"] == "null" and r["coverage"] == "neg(K)"
    assert not r["raw_hit"] and not r["d_all"]


def test_integer_controls_and_inclusive_lower_bound():
    def controls(n=2413, shuffled=2931, timing=2414, repeats=(3000,)*3, low=.1):
        return s._controls([n, shuffled, timing, *repeats], [low, .4])

    assert all(controls()[k] for k in ("applicable", "c1", "timing", "c2"))
    assert controls(2414, 0, 0)["c1"] is controls(2414, 0, 0)["timing"] is None
    assert not controls(shuffled=2930)["c1"] and not controls(timing=2413)["timing"]
    assert not controls(low=np.nextafter(.1, 0))["c2"]
    assert controls(1000, repeats=(2586, 2587, 2585))["c2"]
    assert not controls(1000, repeats=(2586, 2586, 2585))["c2"]
    assert not controls(1000, repeats=(2585, 2585, 2600))["c2"]
    assert not controls(repeats=(2757,)*3)["c2"]
    assert controls(repeats=(2758,)*3)["c2"]


def test_paired_intervals_vs_frozen_c2_and_e1_ratio():
    changes = {("E", 10, 0, "normal"): [i % 31 for i in range(80)],
               ("E", 10, 1, "normal"): [i % 28 for i in range(80)]}
    runs = grid(changes)
    r = s.score(ROWS, ROSTER, runs)
    cells = r["cells"]["E10"]
    evidence = []
    for run in runs:
        f = run.observed
        if f.arm == "E" and f.percent == 10 and f.condition != "timing-only":
            evidence.append(dict(seed=f.seed, run=f.condition, sentence_ids=list(range(80)),
                                 test_ref=REF.tolist(), test_edits_final=[i[2] for i in run.outputs[0].items]))
    original = supplement.scorer()(dict(seeds=[0, 1], derangements=["d0", "d1", "d2"],
                                        bootstrap_n=10000, bootstrap_seed=0, runs=evidence))
    for row, ref in zip(cells, original["per_seed"], strict=True):
        c = row["controls"]
        assert c["gap"] == pytest.approx(ref["gap"])
        assert c["ci95"] == pytest.approx(ref["ci95"], abs=1e-14)
        assert c["c2"] == supplement.decision(ref)["supplement_pass"]
    t = np.array([13]*40 + [12]*40)
    a = np.mean([evidence[0]["test_edits_final"], evidence[4]["test_edits_final"]], axis=0)
    idx = np.random.default_rng(0).integers(0, 80, (10000, 80))
    samples = (t[idx].sum(1) - a[idx].sum(1))/REF[idx].sum(1)
    assert r["comparisons"]["E10"]["ci95"] == pytest.approx(np.percentile(samples, [2.5, 97.5]))


def test_control_failures_keep_raw_hit_and_coverage():
    changes = {("E", 10, i, "normal"): 900 for i in (0, 1)}
    changes.update({("T", 50, 0, "shuffled"): 0, ("R", 25, 1, "timing-only"): 1000,
                    ("K", 100, 0, "d1"): 0})
    r = s.score(ROWS, ROSTER, grid(changes))
    assert r["verdict"] == "inconclusive" and r["raw_hit"]
    assert r["coverage"] == "H(E10) + C2-fail(K100)"
    assert set(r["reasons"]) == {"R25 seed 1 timing", "T50 seed 0 c1", "K100 seed 0 c2"}


def test_c2_interval_alone_can_block_a_full_grid():
    # All three controls clear the point threshold, but errors are concentrated.
    changes = {("E", 25, 1, f"d{j}"): [170]*16 + [0]*64 for j in range(3)}
    changes["E", 25, 1, "normal"] = 2280
    r = s.score(ROWS, ROSTER, grid(changes))
    c = r["cells"]["E25"][1]["controls"]
    assert c["mean_pass"] and c["individual_passes"] == 3
    assert c["ci95"][0] < .1 < c["gap"]
    assert r["verdict"] == "inconclusive" and r["reasons"] == ["E25 seed 1 c2"]
    assert r["coverage"] == "C2-fail(E25)" and not r["d_core"] and not r["d_all"]


def test_only_timing_failure_withholds_even_when_both_d_flags_hold():
    r = s.score(ROWS, ROSTER, grid({("R", 10, 0, "timing-only"): 1000}))
    assert r["verdict"] == "inconclusive" and r["reasons"] == ["R10 seed 0 timing"]
    assert r["coverage"] == "D" and r["d_core"] and r["d_all"]


@pytest.mark.parametrize("n,verdict", [(1724, "null"), (1725, "inconclusive"), (2414, "inconclusive")])
def test_full_budget_and_vacuous_controls(n, verdict):
    r = s.score(ROWS, ROSTER, grid(default=DEFAULT | dict(normal=n)))
    assert r["verdict"] == verdict and r["coverage"] == "D"
    assert ("full-budget CER" in r["reasons"]) == (n > 1724)
    assert ("no applicable C1" in r["reasons"]) == (n == 2414)


def test_incomplete_and_unstable_priorities():
    bad = replace(RUNS[0], status="unstable")
    r = s.score(ROWS, ROSTER, (bad, *RUNS[1:]))
    assert r == dict(status="unstable", reasons=["R10 seed 0 normal unstable"])
    r = s.score(ROWS, ROSTER, (bad, None, replace(RUNS[2], status="cap"), *RUNS[3:]))
    assert set(r) == {"status", "reasons"} and r["status"] == "incomplete"
    assert len(r["reasons"]) == 3 and any("cap" in x for x in r["reasons"])


@pytest.mark.parametrize("status", ["unstable", "cap", "missing"])
def test_failure_reason_requires_matching_assignment(status):
    foreign = s.Run(FITS[-1], status)
    result = s.score(ROWS, ROSTER, (foreign, *RUNS[1:]))
    assert result == dict(status="incomplete", reasons=["R10 seed 0 normal invalid"])

    matched = s.Run(FITS[0], status)
    result = s.score(ROWS, ROSTER, (matched, *RUNS[1:]))
    expected = "unstable" if status == "unstable" else "incomplete"
    assert result == dict(status=expected, reasons=[f"R10 seed 0 normal {status}"])


@pytest.mark.parametrize("field,value", [
    ("seed", False), ("arm", "private"), ("percent", 25), ("steps", 1499),
    ("order", FITS[0].order[::-1]), ("frames", FITS[0].frames[::-1]),
    ("permutation", FITS[2].permutation), ("permutation", (False, *FITS[0].permutation[1:])),
])
def test_observed_assignment_mismatch(field, value):
    bad = replace(RUNS[0], observed=replace(FITS[0], **{field: value}))
    result = s.score(ROWS, ROSTER, (bad, *RUNS[1:]))
    assert result == dict(status="incomplete", reasons=["R10 seed 0 normal invalid"])


@pytest.mark.parametrize("fault", ["short", "extra", "duplicate", "missing", "swap", "reference",
                                   "alias", "negative", "huge", "nan", "lm", "status", "roster", "schedule",
                                   "kind", "over_frames", "lm_over_frames", "reference_longer_than_input"])
def test_pairing_and_malformed_evidence_withheld(fault):
    rows, roster, runs = ROWS, ROSTER, RUNS
    first, second = runs[0].outputs
    items = first.items
    if fault == "short":
        runs = runs[:-1]
    elif fault == "extra":
        runs = (*runs, runs[0])
    elif fault == "duplicate":
        runs = (runs[1], *runs[1:])
    elif fault == "missing":
        runs = (replace(runs[0], outputs=(first,)), *runs[1:])
    elif fault == "kind":
        runs = (replace(runs[0], outputs=(second, first)), *runs[1:])
    elif fault == "reference_longer_than_input":
        rows = tuple(replace(x, frames=1) if x.role == "test" else x for x in rows)
    elif fault == "status":
        runs = (replace(runs[0], status="private"), *runs[1:])
    elif fault == "roster":
        roster = roster[::-1]
    elif fault == "schedule":
        rows = rows[1:]
    else:
        key, n, g, lm = items[0]
        wrong = dict(reference=(key, n+1, g, lm), alias=((False, key[1]), n, g, lm),
                     over_frames=(key, n, 173, lm), lm_over_frames=(key, n, g, 173),
                     negative=(key, n, -1, lm), huge=(key, n, 2**53, lm),
                     nan=(key, n, float("nan"), lm), lm=(key, n, g, True))
        changed = items[::-1] if fault == "swap" else (wrong[fault], *items[1:])
        runs = (replace(runs[0], outputs=(replace(first, items=changed), second)), *runs[1:])
    r = s.score(rows, roster, runs)
    assert set(r) == {"status", "reasons"} and r["status"] == "incomplete"
    assert "private" not in str(r)


if __name__ == "__main__":
    assert check_table(s.CORE, s.ALL, s.outcome) == 2**22
