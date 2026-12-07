"""Generated character frames only. The prospective handwriting cohort is never loaded."""

import json
import runpy
from pathlib import Path

import numpy as np
import pytest

import fidetype.trust as ft
from fidetype.trust.offer_gate import handwriting_letters


DEMO = Path(__file__).resolve().parents[1] / "experiments/2026-12-06-p5-57-offer-activity/demo.py"


def test_majorities_use_token_identity_and_the_configured_blank():
    vocab = ["b", ".", "<blank>", "x", "A", "q"]
    peaks = [0, 0, 2, 1, 3, 5]
    probs = np.full((len(peaks), len(vocab)), 0.04)
    probs[np.arange(len(peaks)), peaks] = 0.8
    assert handwriting_letters(np.log(probs), vocab, 2) == 3
    tied = [0.1, 0.1, 0.1, 0.1, 0.5, 0.1]  # exactly half gives no majority
    assert handwriting_letters(np.log(np.vstack([probs, tied])), vocab, 2) == 3
    assert handwriting_letters(np.log(np.vstack([probs, [.02, .02, .02, .02, .90, .02]])), vocab, 2) == 0
    assert handwriting_letters(np.empty((0, len(vocab))), vocab, 2) == 0


def test_gate_appends_after_existing_gate_and_round_trips(tmp_path):
    demo = runpy.run_path(str(DEMO))
    guard = demo["demo_guard"]()
    path = tmp_path / "guard.json"
    rest, target = (demo["frames"](s) for s in (["<blank>"] * 3, "cab"))
    original = guard.decide(target)
    assert original.action == guard.decide(rest).action == "offer"
    guard.save(path)
    assert "offer_gate" not in json.loads(path.read_text(encoding="utf-8"))
    config_id = guard.config_id
    existing = ft.OfferGate("nb_share", 0)
    activity = ft.OfferGate("handwriting_letters", 3)
    guard.set_offer_gate(existing)
    before_id = guard.guard_id
    guard.set_offer_gate([*guard.offer_gates, activity])
    assert guard.guard_id != before_id
    guard.save(path)
    again = ft.load(path, decode_fn=demo["readout"], audit_text=False)
    assert again.config_id == config_id and again.guard_id == guard.guard_id
    assert [g.feature for g in again.offer_gates] == ["nb_share", "handwriting_letters"]
    kept, stopped = again.decide(target), again.decide(rest)
    assert (kept.raw_action, kept.choices) == (original.raw_action, original.choices)
    assert stopped.action == "withhold" and not stopped.choices and "handwriting_letters" in stopped.reason
    assert ft.load(path, decode_fn=demo["readout"], offer_gate=False).decide(rest).action == "offer"
    with pytest.raises(ValueError, match="nbest"):
        activity.check_kind("nbest")


def test_generated_entry_point_reports_control_denominators_and_paired_loss(capsys):
    runpy.run_path(str(DEMO), run_name="__main__")
    result = json.loads(capsys.readouterr().out)
    report = result["controls"]
    assert result["scope"] == "generated demonstration" and result["verdict_for_this_bank"] is None
    assert set(report) == {"rest", "other_movement", "other_modality"}
    for kind in ("rest", "other_movement", "other_modality"):
        row = report[kind]
        assert row["segments"] == row["baseline_offers"] == 8
        assert row["baseline_cp95"][0] < row["baseline_rate"] == row["baseline_cp95"][1] == 1
        assert row["gated_cp95"][0] <= row["gated_rate"] <= row["gated_cp95"][1]
        assert row["gated_rule"]["upper"] > row["gated_cp95"][1] or row["gated_rate"] == 1
    assert report["rest"]["gated_offers"] == 0
    target = result["target"]
    assert (target["baseline_offers"], target["gated_offers"], target["loss_among_baseline_offers"]) == (2, 1, 0.5)
    assert [s["lost_offers"] for s in result["target_by_session"]] == [0, 1]


@pytest.mark.parametrize(("k", "expected"), [(7, "pass"), (8, "insufficient evidence"),
                                            (24, "insufficient evidence"), (25, "fail")])
def test_registered_bounds_and_utility(k, expected):
    study = runpy.run_path(str(DEMO))
    counts = study["Counts"]
    overall = study["overall_verdict"]
    row = counts(segments=300, baseline=100, gated=k, retained=k).control_report()
    controls = dict.fromkeys(("rest", "other_movement", "other_modality"), row)
    assert row["gated_rule"]["verdict"] == expected
    assert overall(counts(300, 100, 90, 90).target_report(), controls) == expected
    assert overall(counts(300, 100, 89, 89).target_report(), controls) == "fail"
    if expected == "pass":
        assert overall(counts(segments=300).target_report(), controls) == "insufficient evidence"
        assert overall(counts(300, 100, 100, 100, 1).target_report(), controls) == "fail"


def test_empty_offer_is_not_counted_and_changed_commit_is_flagged():
    from types import SimpleNamespace

    counts = runpy.run_path(str(DEMO))["Counts"]()

    def result(action, raw, choices=(), text=None):
        return SimpleNamespace(action=action, raw_action=raw, choices=choices, text=text,
                               complete=None, n_words_committed=None)

    counts.add(result("offer", "OFFER", (" ",)), result("withhold", "ABSTAIN"))
    assert counts.baseline == counts.gated == counts.violations == 0
    counts.add(result("commit", "COMMIT", ("cab",), "cab"), result("withhold", "ABSTAIN"))
    assert counts.violations == 1
