"""Generated action replay checks."""
from dataclasses import replace
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.action_gate import Outcomes, THRESHOLDS, route


def event(p, abstain=False, quality="good"):
    provenance = {"marker": "ai_action", "licence": "internal benchmark"}
    if quality is not None:
        provenance["quality"] = quality
    return StateEvent("error", p, abstain, "example", ("eeg",), 1., 1.8, 1.81,
                      "probe", "0", provenance)


@pytest.mark.parametrize("quality,abstain", [
    ("good", True), ("bad", True), ("bad", False), (None, False), ("unknown", False),
])
def test_quality_and_abstention_override_probability(quality, abstain):
    for p in [0, .5, 1]:
        sample = event(p, abstain, quality)
        assert route(sample, "safe") == "confirm"
        assert route(sample, "undoable") == "confirm"
        assert route(sample, "irreversible") == "block"


@pytest.mark.parametrize("p,expected", [
    (0., ("do", "do", "confirm")),
    (.1, ("do", "confirm", "confirm")),
    (.25, ("confirm", "confirm", "block")),
    (.5, ("confirm", "block", "block")),
    (.75, ("block", "block", "block")),
])
def test_boundaries(p, expected):
    assert tuple(route(event(p), tier) for tier in THRESHOLDS) == expected


def test_fail_closed():
    for e in [replace(event(.01), state="surprise"), replace(event(.01), provenance={}),
              replace(event(.01), t_emit=1.1), replace(event(.01), sources=("face",))]:
        with pytest.raises(ValueError):
            route(e, "safe")
    with pytest.raises(ValueError):
        route(event(.01), "unclassified")


def test_denominators():
    tally = Outcomes()
    for decision, wrong in [("do", True), ("do", False), ("confirm", True),
                            ("block", False), ("confirm", False), ("block", True)]:
        tally.add(decision, wrong)
    report = tally.report()
    assert report["wrong_without_gate"] == [3, 6]
    assert report["wrong_with_gate"] == [1, 6]
    assert report["wrong_among_automatic"] == [1, 2]
    assert report["false_block"] == [1, 3]
    assert report["confirmation"] == [2, 6]


@pytest.mark.parametrize("abstain", [False, True])
def test_controls_replay_signal_before_gate(monkeypatch, abstain):
    pytest.importorskip("cryptography")
    from fidetype.ghost.io import pipeline

    faults = []
    replay = pipeline.replay_marker

    def observe(detector, data, fs, channels, base, at, marker, consent, provenance):
        result = replay(detector, data, fs, channels, base, at, marker, consent, provenance)
        condition = provenance["condition"]
        if condition in ("flat", "unplugged"):
            assert channels == ("Cz", "Pz") and at == 0
            reason = "flat" if condition == "flat" else "disconnected"
            assert result.event.provenance["reason"] == reason
            faults.append((condition, base, data.copy()))
        return result

    monkeypatch.setattr(pipeline, "replay_marker", observe)
    assess = runpy.run_path(str(Path(__file__).parents[1] / "tools/ghost/gate.py"))["assess"]
    seen = []

    class Probe:
        state = "error"
        window = (0., .8)
        channels = ("Cz", "Pz")
        sources = ("eeg",)
        model = "probe"
        model_version = calibration_id = "0"

        def predict(self, epoch):
            assert epoch.marker == "ai_action" and not epoch.extra
            assert epoch.data.shape == (2, 80)
            assert np.all(np.ptp(epoch.data, axis=1) > 0)
            probability = .95 if epoch.data[0, 0] > 0 else .01
            seen.append((epoch.t0, probability))
            return probability, abstain

    phase = np.arange(100) * (2 * np.pi / 100)
    cz = np.cos(7 * phase)
    pz = np.sin(11 * phase)
    # Deliberately reverse the detector order and vary the surviving channel.
    data = np.array([np.r_[pz, -pz], np.r_[cz, -cz]])
    run = SimpleNamespace(indices=[0, 100], fs=100., channels=("Pz", "Cz"), dropped=0,
                          data=data.copy(), labels=[True, False])
    result = assess([SimpleNamespace(detector=Probe(), runs=[run])])
    assert seen == [(0., .95), (0., .01), (1., .01), (1., .95)]
    np.testing.assert_array_equal(run.data, data)
    assert {(condition, base) for condition, base, _ in faults} == {
        (condition, base) for condition in ("flat", "unplugged") for base in (0., 1.)
    }
    for condition, base, window in faults:
        assert not window[0].any()
        start = int(base * run.fs)
        expected = data[0, start:start + 80] if condition == "unplugged" else np.zeros(80)
        np.testing.assert_array_equal(window[1], expected)
    assert result["licence"] == "internal benchmark"
    assert result["bad_quality"] == {
        "recorded": 0, "shifted": 0, "flat": 2, "unplugged": 2,
    }
    rows = result["conditions"]
    if abstain:
        assert result["abstained"] == dict.fromkeys(rows, 2)
    else:
        assert result["abstained"] == result["bad_quality"]
        assert rows["recorded"]["undoable"]["wrong_with_gate"] == [0, 2]
        assert rows["shifted"]["undoable"]["wrong_with_gate"] == [1, 2]
        assert rows["shifted"]["undoable"]["false_block"] == [1, 1]
    held_conditions = rows if abstain else ("flat", "unplugged")
    for condition in held_conditions:
        for tier in THRESHOLDS:
            report = rows[condition][tier]
            assert report["wrong_without_gate"] == [1, 2]
            assert report["wrong_with_gate"] == [0, 2]
            assert report["wrong_among_automatic"] == [0, 0]
            if tier == "irreversible":
                assert report["block_wrong"] == report["block_correct"] == 1
                assert report["false_block"] == [1, 1]
            else:
                assert report["confirmation"] == [2, 2]
                assert report["false_block"] == [0, 1]
