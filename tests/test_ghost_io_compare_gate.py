"""Generated internal benchmark replay inputs only."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.io import pipeline

CLI = Path(__file__).resolve().parents[1] / "tools" / "ghost" / "compare_gate.py"


class Probe:
    state = "error"
    sources = ("eeg",)
    channels = ("Cz", "Pz")
    window = (0., 0.8)
    model = "generated"
    model_version = calibration_id = "0"

    def __init__(self, scores):
        self.scores = iter(scores)
        self.times = []

    def predict(self, epoch):
        assert epoch.marker == "ai_action" and not epoch.extra
        assert epoch.channels == self.channels
        self.times.append(epoch.t0)
        return next(self.scores)


def run(labels, *, unplugged=()):
    fs = 100.
    indices = [i * 100 for i in range(len(labels))]
    t = np.arange(100 * len(labels)) / fs
    data = np.array([np.sin(2 * np.pi * 9 * t), np.cos(2 * np.pi * 13 * t)])
    for i in unplugged:
        data[1, indices[i]:indices[i] + 80] = 0.
    return SimpleNamespace(data=data, channels=("Pz", "Cz"), fs=fs,
                           indices=indices, labels=labels, dropped=0)


def test_collect_preserves_people_runs_and_mandatory_holds(monkeypatch, capsys):
    # Collection must work before the independent comparison module is loaded.
    monkeypatch.setitem(sys.modules, "fidetype.ghost.io.comparison", None)
    collect = runpy.run_path(str(CLI))["collect"]
    a = Probe([(0.85, False), (0.02, True), (0., False)])
    b = Probe([(1., False)])
    fitted = [
        SimpleNamespace(detector=a, runs=iter([run([True, False], unplugged=[1]), run([True, False])])),
        SimpleNamespace(detector=b, runs=[run([False])]),
    ]
    assert collect(iter(fitted)) == [
        {"wrong": [True, False, True, False], "eeg": [0.85, None, None, 0.]},
        {"wrong": [False], "eeg": [1.]},
    ]
    assert a.times == [0., 2., 3.] and b.times == [4.]
    assert not capsys.readouterr().out


@pytest.mark.parametrize("quality", ["bad", None, "unknown"])
def test_only_explicit_good_quality_can_supply_a_score(monkeypatch, quality):
    def replay(detector, data, fs, channels, origin, index, marker, consent, provenance):
        assert marker == "ai_action" and consent.signals == {"eeg", "ai"}
        assert provenance == {"licence": "internal benchmark", "condition": "recorded"}
        event = SimpleNamespace(p=0.01, abstain=False, provenance={"quality": quality})
        return SimpleNamespace(event=event)

    monkeypatch.setattr(pipeline, "replay_marker", replay)
    collect = runpy.run_path(str(CLI))["collect"]
    fitted = [SimpleNamespace(detector=Probe([]), runs=[run([True])])]
    if quality == "bad":
        assert collect(fitted) == [{"wrong": [True], "eeg": [None]}]
    else:
        with pytest.raises(RuntimeError, match="quality"):
            collect(fitted)


@pytest.mark.parametrize("field,value", [
    ("state", "surprise"), ("sources", ("face",)), ("window", (-0.1, 0.7)), ("window", (0., 0.)),
])
def test_reject_unrelated_detector(field, value):
    detector = Probe([])
    setattr(detector, field, value)
    with pytest.raises(ValueError, match="detector"):
        runpy.run_path(str(CLI))["collect"]([SimpleNamespace(detector=detector, runs=[run([True])])])


def test_reject_empty_or_misaligned_inputs():
    collect = runpy.run_path(str(CLI))["collect"]
    with pytest.raises(ValueError, match="participants"):
        collect([])
    session = SimpleNamespace(detector=Probe([]), runs=[])
    with pytest.raises(ValueError, match="markers"):
        collect([session])
    session.runs = [run([1])]
    with pytest.raises(ValueError, match="Boolean"):
        collect([session])
    session.runs[0].labels = []
    with pytest.raises(ValueError, match="zip"):
        collect([session])


def test_main_prints_only_labelled_aggregates(monkeypatch, tmp_path, capsys):
    def sessions(root, dataset):
        assert root == tmp_path and dataset == "errp"
        scores = [(0.9, False), (0.1, False)] * 10
        # Each participant contributes 20 eligible actions. The first also
        # has one quality failure and the second one detector abstention.
        yield SimpleNamespace(detector=Probe(scores), runs=[run([True, False] * 10 + [True], unplugged=[20])])
        yield SimpleNamespace(detector=Probe(scores + [(0.9, True)]), runs=[run([True, False] * 10 + [False])])

    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setitem(sys.modules, "fidetype.ghost.io.recordings", SimpleNamespace(sessions=sessions))
    runpy.run_path(str(CLI), run_name="__main__")
    output = capsys.readouterr()
    assert not output.err
    report = json.loads(output.out)
    assert report["licence"] == "internal benchmark" and report["ai_confidence"] == "N/A"
    assert (report["seed"], report["draws"]) == (42, 5000)
    assert (report["subjects"], report["trials"], report["eligible"]) == (2, 42, 40)
    assert (report["mandatory_holds"], report["mandatory_wrong"]) == (2, 1)
    assert not {"people", "eeg", "wrong", "confidence"}.intersection(report)
    assert [row["budget_pct"] for row in report["budgets"]] == [5, 10, 20, 30, 40]
    for row in report["budgets"]:
        eligible_holds = 2 * (20 * row["budget_pct"] // 100)
        assert row["eligible_holds"] == eligible_holds
        assert row["total_holds"] == eligible_holds + 2
        assert row["hold_fraction"] == (eligible_holds + 2) / 42
        assert set(row["conditions"]) == {"real", "random", "shuffled"}
        assert row["conditions"]["real"]["wrong_automatic"] == 20 - eligible_holds
        assert set(row["gains_pp"]) == {"real-random", "real-shuffled"}
    assert not list(tmp_path.iterdir())
