"""Generated flags and probabilities only."""
import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest


spec = importlib.util.spec_from_file_location("action_frontier", Path(__file__).with_name("frontier.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
Trial, Score = audit.Trial, audit.Score


def fixture():
    # Nine people, with many correlated nulls each. Only one high null.
    cal = [Trial(s, t, t == 10) for s in range(9) for t in range(11)]
    scores = [Score(r.subject, r.trial, True, 0.8 if r.trial == 10 or
                    (r.subject, r.trial) == (0, 2) else 0.2) for r in cal]
    held = [Trial(10, 0, False), Trial(10, 1, True), Trial(11, 0, False),
            Trial(11, 1, True), Trial(11, 2, False), Trial(11, 3, True)]
    values = [Score(10, 0, True, 0.9), Score(10, 1, True, 1.0),
              Score(11, 0, True, 0.8), Score(11, 1, False, None),
              Score(11, 2, False, 1.0), Score(11, 3, True, 0.81)]
    return dict(fit_subjects=[12], calibration=cal, calibration_scores=scores,
                test=held, test_scores=values[::-1])


def test_group_support_strict_ties_eligibility_and_denominators():
    report = audit.frontier(**fixture())
    json.dumps(report, allow_nan=False)
    assert report["calibration_subjects"] == 9 and report["calibration_null_trials"] == 90
    points = report["points"]
    assert [p["alpha"] for p in points] == [0.005, 0.01, 0.025, 0.05, 0.10]
    for p in points[:-1]:
        assert p["support_limited"] and p["threshold"] is None
        assert p["false_accept"]["accepted"] == p["utility"]["accepted"] == 0
    p = points[-1]
    assert p["threshold"] == 0.8 and not p["support_limited"]
    assert p["any_false_accept"] == 0.5
    assert p["false_accept"] == dict(accepted=1, trials=3, pooled=1/3, macro=0.5,
                                     unscored=0, subjects_with_accept=1)
    assert p["utility"] == dict(accepted=2, trials=3, pooled=2/3, macro=0.75,
                                unscored=1, subjects_with_accept=2)


def test_svg_plots_macro_rates_and_preserves_all_forced_zeros():
    report, svg = audit.frontier_report(**fixture())
    assert report == audit.frontier(**fixture())
    root = ET.fromstring(svg)
    markers = root.findall(".//{*}circle[{*}title]")
    assert len(markers) == 5
    assert len({m.get("r") for m in markers[:4]}) == 4
    for marker in markers[:4]:
        assert (float(marker.get("cx")), float(marker.get("cy"))) == (68, 378)
        assert marker.get("stroke-dasharray")
    assert markers[-1].get("stroke-dasharray") is None
    assert (float(markers[-1].get("cx")), float(markers[-1].get("cy"))) == (228, 138)
    assert "0.5000" in svg and "0.7500" in svg
    assert "forced to zero" in svg


def test_svg_excludes_keys_and_distinguishes_finite_zero():
    data = fixture()
    data["test"] = [replace(r, trial=r.trial + 987654321) for r in data["test"]]
    data["test_scores"] = [replace(r, trial=r.trial + 987654321, eligible=False)
                           for r in data["test_scores"]]
    _, svg = audit.frontier_report(**data)
    assert "987654321" not in svg
    assert "0.1*" not in svg
    markers = ET.fromstring(svg).findall(".//{*}circle[{*}title]")
    assert (float(markers[-1].get("cx")), float(markers[-1].get("cy"))) == (68, 378)
    assert markers[-1].get("stroke-dasharray") is None


def test_only_calibration_nulls_determine_threshold():
    data = fixture()
    data["test_scores"] = [replace(r, confidence=1.0) for r in data["test_scores"]]
    data["calibration_scores"] = [replace(r, confidence=1.0) if r.trial == 10 else r
                                  for r in data["calibration_scores"]]
    assert audit.frontier(**data)["points"][-1]["threshold"] == 0.8
    data["calibration_scores"][0] = Score(0, 0, False, None)
    report = audit.frontier(**data)
    assert report["calibration_null_unscored"] == 1
    assert report["points"][-1]["threshold"] == 1.0
    assert report["points"][-1]["utility"]["accepted"] == 0


@pytest.mark.parametrize("split", ["calibration", "test"])
def test_reject_inventory_errors_and_split_leakage(split):
    data = fixture()
    scores = data[split + "_scores"]
    for rows in (scores[:-1], scores + scores[:1], scores + [Score(99, 0, True, 0.5)]):
        with pytest.raises(ValueError, match="duplicate|unmatched"):
            audit.frontier(**{**data, split + "_scores": rows})
    with pytest.raises(ValueError, match="duplicate"):
        audit.frontier(**{**data, split: data[split] + data[split][:1]})
    with pytest.raises(ValueError, match="overlap"):
        audit.frontier(**{**data, "fit_subjects": [scores[0].subject]})
    with pytest.raises(ValueError, match="overlap"):
        audit.frontier(**{**data, "test": data["calibration"],
                          "test_scores": data["calibration_scores"]})
    with pytest.raises(ValueError, match="null and intended"):
        audit.frontier(**{**data, split: [replace(r, intended=True) for r in data[split]]})


@pytest.mark.parametrize("flag,score", [(1, 0.7), (True, None), (True, False), (True, -0.1),
                                        (True, float("nan")), (True, float("inf")), (True, 1.1)])
def test_invalid_flags_and_scores(flag, score):
    data = fixture()
    data["test_scores"][0] = Score(11, 3, flag, score)
    with pytest.raises(ValueError):
        audit.frontier(**data)
