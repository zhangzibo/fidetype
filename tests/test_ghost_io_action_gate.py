"""Generated action replay checks."""
from dataclasses import replace
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.action_gate import Outcomes, THRESHOLDS, route


def event(p, abstain=False):
    return StateEvent("error", p, abstain, "example", ("eeg",), 1., 1.8, 1.81,
                      "probe", "0", {"marker": "ai_action", "licence": "internal benchmark"})


@pytest.mark.parametrize("tier", list(THRESHOLDS))
def test_never_execute_on_abstention(tier):
    for p in [0, .5, 1]:
        assert route(event(p, True), tier) == "confirm"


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


def test_controls_replay_signal_before_gate():
    pytest.importorskip("scipy")
    pytest.importorskip("cryptography")
    assess = runpy.run_path(str(Path(__file__).parents[1] / "tools/ghost/gate.py"))["assess"]
    seen = []

    class Probe:
        state = "error"
        window = (0., .8)
        channels = ("Cz",)
        sources = ("eeg",)
        model = "probe"
        model_version = calibration_id = "0"

        def predict(self, epoch):
            assert epoch.marker == "ai_action" and not epoch.extra
            assert epoch.data.shape == (1, 8)
            seen.append((epoch.t0, epoch.data[0, 0]))
            value = epoch.data[0, 0]
            return float(value), bool(value == 0)

    run = SimpleNamespace(indices=[0, 10], fs=10., channels=("Cz",), dropped=0,
                          data=np.array([[.95] * 10 + [.01] * 10]), labels=[True, False])
    result = assess([SimpleNamespace(detector=Probe(), runs=[run])])
    assert seen == [(0., .95), (0., .01), (0., 0.), (1., .01), (1., .95), (1., 0.)]
    assert result["licence"] == "internal benchmark"
    rows = result["conditions"]
    assert rows["recorded"]["undoable"]["wrong_with_gate"] == [0, 2]
    assert rows["shifted"]["undoable"]["wrong_with_gate"] == [1, 2]
    assert rows["shifted"]["undoable"]["false_block"] == [1, 1]
    assert rows["flat"]["safe"]["wrong_among_automatic"] == [0, 0]
    assert rows["flat"]["safe"]["confirmation"] == [2, 2]
