"""Public aggregates and generated changes only. Never import the experiment runner."""

import importlib.util
import json
import math
from copy import deepcopy
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("edit8_compare", Path(__file__).with_name("compare.py"))
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)


def fixture(family):
    rows = cmp._published(family)
    if family == "precision":
        for t in rows["targets"].values():
            if t["commit_p"] == math.inf:
                t["commit_p"] = "inf"
    if family.startswith("m4"):
        # Synthetic values for the unpublished sorted cases and bootstrap widths.
        known = {"A1": (1863, 59), "B1": (1789, 77), "C1": (1795, 75), "D1": (1763, 82)}
        if family == "m4-13":
            known = {"B1": (752, 327)}
        for part in ("p15-05", "p15-06"):
            for key, a in rows[part]["arms"].items():
                if a["arm"]["ground"]:
                    errors, exact = known.get(key[:2], (800, 200))
                    a.update(sorted_wer=errors / 4675, sorted_sentence_acc=exact / 701)
                else:
                    a.update(sorted_wer=a["wer"], sorted_sentence_acc=a["sentence_acc"])
                a["wer_half_width"] = 0.01
    return rows


@pytest.mark.parametrize("family,rows", [("precision", 4), ("updates", 4), ("m4-12", 18), ("m4-13", 26)])
def test_complete_self_comparison(family, rows):
    ref = fixture(family)
    orig = deepcopy(ref)
    cmp.reference(family, ref)
    report = cmp.compare(family, ref, deepcopy(ref))
    assert ref == orig
    assert not report["effect"] and report["n_decided"] > 0
    assert not report["reference_config_id_changes"] and not report["controls_pass_to_fail"]
    assert report["n_decided"] + len(report["undefined"]) == len(report["metrics"])
    assert sum(k.endswith("/commit_rate") and not k.startswith("p15-07") for k in report["metrics"]) == rows
    if family == "m4-12":
        assert sum(k.startswith("p15-07/") for k in report["metrics"]) == 6 * 5
    if family == "m4-13":
        assert len(report["sorted_reference_unpublished"]) == 3 + 3 + 3 + 1
    assert json.loads(json.dumps(report, allow_nan=False, separators=(",", ":")).encode()) == report


def test_pinned_aggregate_tamper_is_fatal(monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda self: b"{}")
    with pytest.raises(ValueError, match="published aggregate"):
        cmp.reference("precision", {})


def test_reference_must_precede_any_edit8_access():
    class Forbidden:
        def keys(self):
            pytest.fail("edit 8 read after failed reference")

    ref = fixture("precision")
    ref["targets"]["0.5"]["commits"] += 1
    with pytest.raises(ValueError):
        cmp.compare("precision", ref, Forbidden())
    with pytest.raises(ValueError):
        cmp.reference("unregistered", {})


def test_printed_precision_is_not_an_absolute_tolerance():
    ref = fixture("precision")
    row = ref["targets"]["0.5"]
    row["precision"] = 0.837
    row["wrong_commit_rate"] = 0.0243
    cmp.reference("precision", ref)
    row["precision"] = 0.83649
    with pytest.raises(ValueError):
        cmp.reference("precision", ref)


def test_rejects_count_drift_and_false_zero():
    for k in (False, 0.0, -1, 1, None):
        ref = fixture("precision")
        ref["targets"]["0.95"]["wrong"] = k
        with pytest.raises(ValueError):
            cmp.reference("precision", ref)
    ref = fixture("precision")
    ref["resampling_unconstrained"]["0.8"]["violations"] += 1
    with pytest.raises(ValueError):
        cmp.reference("precision", ref)


def test_precision_zero_commits_and_new_nonempty_denominator():
    ref = fixture("precision")
    new = deepcopy(ref)
    new["targets"]["0.8"].update(commit_p=.95, feasible=True, commits=20, wrong=1, commit_rate=20 / 701,
                                  wrong_commit_rate=1 / 701, precision=.95, p1_pass=True)
    report = cmp.compare("precision", ref, new)
    assert "0.8/precision" in report["undefined"] and "0.8/commit_rate" in report["effects"]
    assert report["metrics"]["0.8/precision"]["edit8"] == .95
    assert report["metrics"]["0.5/precision"]["half_width"] == pytest.approx(0.070816, abs=.0001)
    new["targets"]["0.9"]["precision"] = 0
    with pytest.raises(ValueError):
        cmp.compare("precision", ref, new)


def test_config_ids_are_reported_without_echoing_inputs():
    ref = fixture("updates")
    ref["s1-oracle"].update(initial_config_id="synthetic-private-value", seconds=-1)
    report = cmp.compare("updates", ref, ref)
    assert report["reference_config_id_changes"] == ["s1-oracle/initial_config_id"]
    assert "synthetic-private-value" not in json.dumps(report)
    ref["s0-oracle"]["rows"][2]["candidate"] = "synthetic-private-value"
    with pytest.raises(ValueError) as err:
        cmp.reference("updates", ref)
    assert "synthetic-private-value" not in str(err.value)


@pytest.mark.parametrize("field", ["accepted", "check_truth_known", "phase_c_commits"])
def test_updates_check_blocks_not_just_totals(field):
    ref = fixture("updates")
    block = ref["s0-feedback-r0.3"]["rows"][1]
    block[field] = not block[field] if field == "accepted" else block[field] + 1
    with pytest.raises(ValueError):
        cmp.reference("updates", ref)


def test_updates_detect_inconsistent_new_totals():
    ref = fixture("updates")
    new = deepcopy(ref)
    new["s1-oracle"]["phase_c_wrong_commits"] = -1
    with pytest.raises(ValueError):
        cmp.compare("updates", ref, new)


@pytest.mark.parametrize("family", ["m4-12", "m4-13"])
@pytest.mark.parametrize("field", ["wer", "sentence_acc", "top1_changed_vs_base", "sorted_wer",
                                   "sorted_sentence_acc", "n_wrong_commit"])
def test_both_reporting_orders_are_gated(family, field):
    ref = fixture(family)
    row = ref["p15-05"]["arms"]["B1_rescore_G"]
    row[field] += 1 / 4675 if "wer" in field else 1 / 701 if "acc" in field else 1
    with pytest.raises(ValueError):
        cmp.reference(family, ref)


def test_unpublished_correction_does_not_bypass_cross_stage_check():
    ref = fixture("m4-13")
    ref["p15-06"]["arms"]["C1_rewrite_G@single"]["sorted_wer"] += 1 / 4675
    with pytest.raises(ValueError):
        cmp.reference("m4-13", ref)


@pytest.mark.parametrize("name", ["D1_free_G@single", "B1_rescore_G@most_right", "A0_ngram"])
def test_missing_joint_row_never_passes(name):
    ref = fixture("m4-13")
    new = deepcopy(ref)
    del new["p15-06"]["arms"][name]
    with pytest.raises(ValueError):
        cmp.reference("m4-13", new)
    with pytest.raises(ValueError):
        cmp.compare("m4-13", ref, new)


def test_use_sorted_reference_and_only_its_half_width():
    ref = fixture("m4-12")
    new = deepcopy(ref)
    for stage in ("p15-05", "p15-06"):
        for k, a in ref[stage]["arms"].items():
            if k.startswith("B1_"):
                a["wer_half_width"] = 50 / 4675
                new[stage]["arms"][k].update(sorted_wer=1739 / 4675, wer_half_width=.2)
    report = cmp.compare("m4-12", ref, new)
    delta = report["metrics"]["p15-05/B1_rescore_G/sorted_wer"]
    assert delta["edit12"] == 1789 / 4675 and delta["effect"] is True
    assert delta["delta"] == pytest.approx(-50 / 4675)


@pytest.mark.parametrize("width", [None, -1, math.inf, math.nan, True])
def test_invalid_width_is_not_no_effect(width):
    ref = fixture("m4-13")
    ref["p15-05"]["arms"]["A1_ngram_G"]["wer_half_width"] = width
    with pytest.raises(ValueError):
        cmp.reference("m4-13", ref)


@pytest.mark.parametrize("a,width,effect", [(0, 0, False), (.125, .125, True), (.12499, .125, False),
                                            (.126, .125, True), (.1, 0, True)])
def test_half_width_boundary(a, width, effect):
    assert cmp._difference((0, width, "test", 1), (a, .5, "test", 1))["effect"] is effect


def test_null_regression_is_a_separate_finding():
    ref = fixture("m4-12")
    new = deepcopy(ref)
    new["p15-05"]["arms"]["A0_ngram"]["controls_held_out"]["uniform"]["commits"] = 2
    report = cmp.compare("m4-12", ref, new)
    assert report["controls_pass_to_fail"] == ["p15-05/A0_ngram/uniform"] and not report["effect"]
    with pytest.raises(ValueError):
        cmp.reference("m4-12", new)


def test_score_cards_require_both_modes_and_all_tracks():
    ref = fixture("m4-12")
    card = ref["p15-07"]["p14-03-guard"]["llm"]
    card["tracks"]["real"]["wrong_commit_rate"]["cp95"][0] += .001
    with pytest.raises(ValueError):
        cmp.reference("m4-12", ref)
    del ref["p15-07"]["p14-03-guard"]["conservative"]
    with pytest.raises(ValueError):
        cmp.compare("m4-12", fixture("m4-12"), ref)


def test_card_interval_and_zero_wrong_denominator():
    ref = fixture("m4-12")
    report = cmp.compare("m4-12", ref, ref)
    row = report["metrics"]["p15-07/p14-03-guard/llm/wrong_commit_rate"]
    assert row["half_width"] == pytest.approx((.0103 - .0003) / 2)
    assert "p15-07/p15-06-B1_rescore_G/conservative/error_among_commits" in report["undefined"]


def test_reference_ignores_timing_and_checks_rounded_resampling():
    ref = fixture("precision")
    del ref["seconds"]
    ref["resampling"]["0.5"].update(limit=.130, mean_population_precision=.837, mean_commit_rate=.146)
    cmp.reference("precision", ref)
    ref["targets"]["0.9"]["wrong_commit_rate"] = -1e-9
    with pytest.raises(ValueError):
        cmp.reference("precision", ref)


def test_failed_fluency_coverage_stops_comparison():
    ref = fixture("m4-12")
    new = deepcopy(ref)
    new["p15-07"]["p14-03-guard"]["llm"]["fluency"]["missing_scores_counted_fluent"] = 1
    with pytest.raises(ValueError):
        cmp.compare("m4-12", ref, new)


def test_empty_display_never_becomes_a_zero_error_result():
    ref = fixture("m4-12")
    new = deepcopy(ref)
    arm = new["p15-06"]["arms"]["B1_rescore_G"]
    arm.update(shown_words=0, actions=dict(commit=0, offer=0, withhold=701))
    report = cmp.compare("m4-12", ref, new)
    assert "p15-06/B1_rescore_G/hallucination_rate" in report["undefined"]


@pytest.mark.parametrize("section", ["prep", "ground_prep", "arms"])
def test_partial_edit8_cannot_produce_a_verdict(section):
    ref = fixture("m4-13")
    new = deepcopy(ref)
    del new["p15-05"][section]
    with pytest.raises(ValueError):
        cmp.compare("m4-13", ref, new)


def test_phase_c_precision_uses_detailed_table_for_both_edits():
    ref = fixture("updates")
    ref["s0-oracle"]["phase_c_precision"] = .893  # 25 / 28
    cmp.reference("updates", ref)
    wrong = deepcopy(ref)
    wrong["s0-oracle"]["phase_c_precision"] = .886
    with pytest.raises(ValueError):
        cmp.reference("updates", wrong)
    with pytest.raises(ValueError):
        cmp.compare("updates", ref, wrong)


def test_relabelled_primary_is_not_single():
    ref = fixture("m4-13")
    new = deepcopy(ref)
    arms = new["p15-06"]["arms"]
    for key in arms:
        if key.endswith("@single"):
            arms[key] = dict(arms[key.removesuffix("@single")], select="single")
    with pytest.raises(ValueError):
        cmp.compare("m4-13", ref, new)


@pytest.mark.parametrize("variant", ["", "@most_right", "@single"])
@pytest.mark.parametrize("field", ["n_order", "n_test", "order_counts", "test_counts"])
def test_joint_split_requires_both_totals_and_nested_counts(variant, field):
    ref = fixture("m4-13")
    new = deepcopy(ref)
    h = new["p15-06"]["arms"]["B1_rescore_G" + variant]["sheet"]["halluc"]
    if field.endswith("_counts"):
        h[field]["n"] += 1
    else:
        h[field] += 1
    with pytest.raises(ValueError):
        cmp.compare("m4-13", ref, new)


@pytest.mark.parametrize("field", ["commit_rate", "wrong_commit_rate", "fluent_wrong_rate", "fluent_wrong_cp95"])
def test_edited_headline_requires_all_rates_and_interval(field):
    ref = fixture("m4-12")
    new = deepcopy(ref)
    del new["p15-07"]["p14-03-guard"]["llm"]["headline"][field]
    with pytest.raises(ValueError):
        cmp.compare("m4-12", ref, new)


@pytest.mark.parametrize("track,metric", [
    ("real", "commit_rate"), ("real", "wrong_commit_rate"), ("real", "fluent_wrong_rate"),
    ("real", "error_among_commits"), ("real", "fluent_among_wrong_commits"),
    ("swapped", "commit_rate"), ("null", "error_among_commits"), ("scrambled", "fluent_wrong_rate"),
])
def test_edited_intervals_are_required_even_when_undefined(track, metric):
    ref = fixture("m4-12")
    new = deepcopy(ref)
    del new["p15-07"]["p14-03-guard"]["llm"]["tracks"][track][metric]["cp95"]
    with pytest.raises(ValueError):
        cmp.compare("m4-12", ref, new)


@pytest.mark.parametrize("section", ["headline", "real", "undefined"])
def test_edit8_rejects_stale_or_invented_intervals(section):
    ref = fixture("m4-12")
    new = deepcopy(ref)
    card = new["p15-07"]["p14-03-guard"]["llm"]
    if section == "headline":
        card["headline"]["fluent_wrong_cp95"] = [0, .1]
    elif section == "real":
        card["tracks"]["real"]["commit_rate"]["cp95"] = [0, .1]
    else:
        card["tracks"]["null"]["error_among_commits"]["cp95"] = [0, 0]
    with pytest.raises(ValueError):
        cmp.compare("m4-12", ref, new)


def test_changed_card_checks_new_counts_but_keeps_reference_half_width():
    ref = fixture("m4-12")
    new = deepcopy(ref)
    card = new["p15-07"]["p14-03-guard"]["llm"]
    real = card["tracks"]["real"]
    real["fluent_wrong_rate"].update(k=1, value=1 / 701, cp95=[0., .0079])
    real["fluent_among_wrong_commits"].update(k=1, value=.5, cp95=[.0126, .9874])
    card["headline"].update(fluent_wrong_rate=1 / 701, fluent_wrong_cp95=[0., .0079])
    report = cmp.compare("m4-12", ref, new)
    row = report["metrics"]["p15-07/p14-03-guard/llm/fluent_wrong_rate"]
    assert row["edit8"] == 1 / 701 and row["half_width"] == .0052 / 2
