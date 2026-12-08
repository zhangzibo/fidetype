"""Generated checks of stream pairing, first alarms and the registered decision boundaries."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("spread_comparison", Path(__file__).with_name("compare.py"))
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


@pytest.mark.parametrize("cell", range(1, 7))
def test_draw_order_and_tie_seed(cell):
    # A different domain exercises the registered shapes without inspecting study replicates.
    seed, replicate = 44, 3
    reference, live, tie = comparison.generate(cell, replicate, seed)
    rng = np.random.default_rng([seed, cell, replicate])
    np.testing.assert_array_equal(reference, rng.standard_normal(200))
    if cell in (1, 2):
        np.testing.assert_array_equal(live, rng.standard_normal(2000))
    else:
        location, scale = {3: (0, 2), 4: (-0.25, 1), 5: (-0.5, 1), 6: (-1.0, 1)}[cell]
        np.testing.assert_array_equal(live[:500], rng.standard_normal(500))
        np.testing.assert_array_equal(live[500:], rng.normal(location, scale, 5000))
    assert tie == int(rng.integers(1 << 30))


def test_crossings_match_four_normal_detectors(monkeypatch):
    reference = np.zeros(200)
    live = np.resize([0, 0, 2, -2], 300)
    alpha = 0.05
    original = comparison.drift.ConformalDriftTest
    detectors = []

    def observe(*args, **kwargs):
        detector = original(*args, **kwargs)
        detectors.append(detector)
        return detector

    monkeypatch.setattr(comparison.drift, "ConformalDriftTest", observe)
    got = comparison.first_alarms(reference, live, alpha, 724)
    assert [detector.n for detector in detectors] == [len(live)] * 4
    expected = []
    settings = ((alpha, False), (alpha, True), (alpha * 0.90, False), (alpha * 0.10, True))
    for observed, (level, spread) in zip(detectors, settings, strict=True):
        detector = original(reference, level=level, seed=724, spread=spread)
        expected.append(detector.update_many(live).alarm_at)
        assert observed.p_values == detector.p_values
    assert any(t is not None for t in expected[2:])
    assert got == {"mean": expected[0], "equal_weight": expected[1],
                   "fixed_split": min(t for t in expected[2:] if t is not None)}


def trial(mean, fixed):
    return {"mean": mean, "fixed_split": fixed, "equal_weight": None}


def test_first_alarm_credit_and_censoring():
    rows = [trial(500, 501), trial(501, 500), trial(5500, 501), trial(None, 503)]
    out = comparison.summarize(5, rows)
    assert out["detectors"]["mean"] == {"absent": 1, "any_alarm": 3, "early": 1, "post_change": 2}
    assert out["primary"]["median_delay"] == {"mean": "infinity", "equal_weight": "infinity", "fixed_split": 2}
    assert out["historical"]["median_delay"]["mean"] == 2500.5
    assert out["primary"]["paired"] == {"candidate_only": 2, "baseline_only": 1}
    assert out["historical"]["paired"] == {"candidate_only": 1, "baseline_only": 0}


def boundary_cells():
    cells = {}
    for cell, limit in ((1, 19), (2, 70)):
        cells[cell] = comparison.summarize(cell, [trial(None, 1)] * limit + [trial(None, None)] * (1000 - limit))
    cells[3] = comparison.summarize(3, [trial(501, 501)] * 190 + [trial(501, 500)] * 10)
    cells[4] = comparison.summarize(4, [trial(501, 501)] * 180 + [trial(501, None)] * 20)
    for cell in (5, 6):
        cells[cell] = comparison.summarize(cell, [trial(504, 505)] * 200)
    return cells


def test_inclusive_registered_gates():
    cells = boundary_cells()
    assert comparison.registered_verdict(cells)["verdict"] == "pass"
    for cell in (1, 2):
        cells[cell]["detectors"]["fixed_split"]["any_alarm"] += 1
    cells[3]["primary"]["detected"]["fixed_split"] -= 1
    cells[4]["historical"]["detected"]["fixed_split"] -= 1
    cells[5]["primary"]["median_delay"]["fixed_split"] = 5.5
    cells[6]["historical"]["median_delay"]["fixed_split"] = "infinity"
    result = comparison.registered_verdict(cells)
    assert result["verdict"] == "fail"
    assert {key for key, passed in result["gates"].items() if not passed} == {
        "cell_1_false_alarms", "cell_2_false_alarms", "cell_3_spread", "cell_4_detection_historical",
        "cell_5_delay_primary", "cell_6_delay_historical",
    }


def test_missing_evidence_cannot_pass():
    cells = boundary_cells()
    cells[6] = comparison.summarize(6, [trial(None, 501)] * 200)
    assert comparison.registered_verdict(cells)["verdict"] == "inconclusive"
    cells[4]["n"] -= 1
    assert comparison.registered_verdict(cells)["verdict"] == "incomplete"
