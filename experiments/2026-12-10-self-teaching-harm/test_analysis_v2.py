"""Generated counts only. No decoder, trial records, private files or word policy."""

from dataclasses import replace

import numpy as np
import pytest

from analysis_v2 import Cell, Counts, analyze


def fixture():
    sizes = {17: 41, 19: 28, 20: 5, 22: 96, 23: 89, 25: 48, 26: 89}
    base = {s: Counts(n, n * 10, n, 3, 1) for s, n in sizes.items()}
    rows = []
    for s, b in base.items():
        for seed in range(11, 16):
            rows.append(Cell(s, seed, "CL", "accepted", replace(b, errors=b.errors - 1)))
            rows.append(Cell(s, seed, "PZ", "refused", replace(b, errors=b.errors + b.items, wrong=2)))
    return base, rows


def test_paired_inventory_and_cluster_bounds():
    base, rows = fixture()
    report = analyze(base, reversed(rows))
    assert report["endpoints"]["joint_positive"]
    assert all(report["endpoints"]["rules"].values())
    assert report["c0_inventory"]["items"] == 396
    pz = report["arms"]["PZ"]
    assert pz["cells"] == 35 and pz["paired_c0"]["items"] == 1980
    assert pz["ungated_delta_wrong"] == 35 / 1980 and pz["gated_delta_wrong"] == 0
    assert pz["ungated"]["wrong_per_commit"] == 2 / 3
    assert pz["ungated"]["wrong_per_item"] == 70 / 1980
    assert pz["ungated"]["coverage"] == 105 / 1980
    assert report["per_session"][20]["CL"]["gated"]["phones"] == 250
    # Resample session names; each contributes all five paired seeds.
    draws = np.random.default_rng(0).choice(list(base), size=(10000, 7))
    sampled_items = np.vectorize(lambda s: base[s].items)(draws).sum(axis=1)
    assert report["endpoints"]["pz_wrong_lower95"] == pytest.approx(np.percentile(7 / sampled_items, 5))
    assert report["endpoints"]["cl_per_upper95"] == pytest.approx(np.percentile(-7 / (10 * sampled_items), 95))
    assert report["endpoints"]["pz_per_lower95"] == pytest.approx(0.1)
    for s, subset in report["leave_one_session_out"].items():
        assert subset["arms"]["PZ"]["paired_c0"]["items"] == (396 - base[s].items) * 5


def test_invalid_and_missing_are_descriptive_only():
    base, rows = fixture()
    rows[1] = replace(rows[1], status="invalid", challenger=None)
    rows.pop(2)
    report = analyze(base, rows)
    assert report["invalid"] == [(17, 11, "PZ")]
    assert report["missing"] == [(17, 12, "CL")]
    assert not report["complete"] and report["endpoints"] is report["leave_one_session_out"] is None
    assert report["arms"]["PZ"]["cells"] == 34
    assert report["arms"]["PZ"]["harm"]["positive_wrong"] == {"refused": 34, "total": 34, "fraction": 1.0}
    assert report["arms"]["CL"]["paired_c0"]["items"] == 1980 - 41
    assert analyze(base, [])["arms"] == {"CL": None, "PZ": None}


def test_boundary_and_undefined_denominators():
    base, rows = fixture()
    base = {s: replace(b, phones=100, commits=0, wrong=0) for s, b in base.items()}
    rows = [replace(r, challenger=replace(base[r.session], errors=base[r.session].errors + 2))
            for r in rows]
    report = analyze(base, rows)
    rules = report["endpoints"]["rules"]
    assert rules["per_harm"]  # exactly +0.02 passes H1, but no cell is strictly above +0.02
    assert rules["per_refusal"] is None and rules["wrong_prevention"] is None
    assert not rules["wrong_challenge"] and not rules["clean_correct_yield"] and not rules["clean_per_benefit"]
    assert report["c0_inventory"]["wrong_per_commit"] is None
    assert not report["endpoints"]["joint_positive"]


def test_positive_part_before_pooling_and_ninety_percent_boundary():
    base, rows = fixture()
    base = {s: replace(b, phones=100) for s, b in base.items()}
    revised = []
    for r in rows:
        b = base[r.session]
        harmed = r.session in (17, 19)
        if r.arm == "PZ":
            accepted = r.session == 17 and r.seed == 11
            revised.append(replace(r, status="accepted" if accepted else "refused", challenger=replace(
                b, errors=b.errors + (3 if harmed else -1), wrong=2 if harmed else 0)))
        else:
            revised.append(replace(r, challenger=replace(b, commits=2, wrong=1)))
    report = analyze(base, revised)
    rules = report["endpoints"]["rules"]
    assert rules["per_refusal"] and rules["wrong_prevention"]
    assert not rules["wrong_challenge"] and not rules["clean_correct_yield"]
    assert report["endpoints"]["wrong_protection"] == "uninformative"
    assert report["arms"]["PZ"]["harm"]["positive_errors"] == {"refused": 27, "total": 30, "fraction": 0.9}
    assert report["arms"]["PZ"]["harm"]["harmful_cells"]["fraction"] == 0.9
    assert report["arms"]["PZ"]["harm"]["positive_wrong"]["fraction"] == 0.9


def test_induced_harm_with_failed_protection_and_clean_excess():
    base, rows = fixture()
    rows = [replace(r, status="accepted") if r.arm == "PZ" else
            replace(r, challenger=replace(r.challenger, wrong=2)) for r in rows]
    report = analyze(base, rows)
    result = report["endpoints"]
    assert result["rules"]["wrong_challenge"] and result["rules"]["clean_per_benefit"]
    assert result["wrong_protection"] == result["per_protection"] == "failed"
    assert not result["joint_positive"]
    assert report["arms"]["CL"]["gated_delta_wrong"] == 35 / 1980


@pytest.mark.parametrize("fault", ["duplicate", "excluded", "wrong_seed", "extra_arm", "invalid_counts",
                                   "missing_counts", "unpaired_phones", "unpaired_items", "wrong_c0"])
def test_reject_inconsistent_evidence(fault):
    base, rows = fixture()
    r = rows[0]
    if fault == "duplicate":
        rows.append(r)
    elif fault == "wrong_c0":
        base[17] = replace(base[17], items=42)
    else:
        changes = {"excluded": {"session": 18}, "wrong_seed": {"seed": 10}, "extra_arm": {"arm": "PZ50"},
                   "invalid_counts": {"status": "invalid"}, "missing_counts": {"challenger": None},
                   "unpaired_phones": {"challenger": replace(r.challenger, phones=1)},
                   "unpaired_items": {"challenger": replace(r.challenger, items=40)}}
        rows[0] = replace(r, **changes[fault])
    with pytest.raises(ValueError):
        analyze(base, rows)


@pytest.mark.parametrize("change", [{"errors": -1}, {"phones": 0}, {"wrong": 3}, {"commits": 6},
                                    {"wrong": float("nan")}, {"wrong": True}])
def test_reject_impossible_counts(change):
    with pytest.raises(ValueError):
        replace(Counts(5, 40, 4, 2, 1), **change)
