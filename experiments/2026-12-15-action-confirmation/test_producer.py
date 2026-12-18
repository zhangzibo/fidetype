"""Generated windows only. No recordings or fitted artifacts."""
from dataclasses import replace

import numpy as np
import pytest

from frontier import Trial, frontier_report
from producer import Cue, Gates, Window, fit, labeled_trial, split

CHANNELS = ("a", "b")
ROSTER = tuple(Cue(i, j, 1, j * 4) for i in range(8) for j in range(2))
FIT, CAL, TEST = split(ROSTER, 4)
GATES = Gates(0.7, 0.6, None)


def windows(group):
    pattern = np.array([-1., 1., -1., 1.])
    return [Window(c, CHANNELS, np.column_stack((pattern * c.trial, pattern)), c, True, 1.)
            for c in group]


def labels(group):
    return [labeled_trial(c, "T2" if c.trial else "T1") for c in group]


def test_annotation_mapping():
    assert labels(FIT)[:2] == [Trial(5, 0, False), Trial(5, 1, True)]
    with pytest.raises(ValueError):
        labeled_trial(FIT[0], "T0")


def build(rows=None, truth=None, gates=GATES):
    return fit(ROSTER[::-1], windows(FIT) if rows is None else rows,
               labels(FIT) if truth is None else truth, channels=CHANNELS, samples=4, gates=gates)


def test_partition_fit_only_and_frontier():
    assert [[c.subject for c in g[::2]] for g in (FIT, CAL, TEST)] == [[5, 4], [6, 1], [0, 3, 7, 2]]
    train = windows(FIT)
    model = build(train[::-1], labels(FIT)[::-1])
    train[0].signal[:] = 900
    assert model == build()
    cal = model.score("calibration", windows(CAL)[::-1])
    held = model.score("test", windows(TEST))
    assert [r.eligible for r in held] == [False, True] * 4
    assert [r.confidence for r in held[:2]] == pytest.approx([1/(1+np.exp(2)), 1/(1+np.exp(-2))])
    changed = windows(TEST)
    changed[0].signal[:] *= 50
    assert model.score("test", changed)[1:] == held[1:]
    report, svg = frontier_report(fit_subjects=model.fit_subjects, calibration=labels(CAL),
                                  calibration_scores=cal, test=labels(TEST), test_scores=held)
    assert report["test_subjects"] == 4 and "svg" in svg
    assert len(report["points"]) == 5 and all(p["support_limited"] for p in report["points"])


@pytest.mark.parametrize("change", [
    dict(final=False), dict(pending=None), dict(pending=TEST[0]), dict(pending=TEST[3]),
    dict(quality=0.1), dict(quality=None)])
def test_gate_retains_probability(change):
    rows = windows(TEST)
    rows[1] = replace(rows[1], **change)
    score = build().score("test", rows)[1]
    assert not score.eligible and score.confidence > .8


def test_missing_ineligible_tie_and_policy():
    rows = windows(TEST)
    rows[0] = replace(rows[0], signal=None)
    score = build().score("test", rows)[0]
    assert score.confidence is None and not score.eligible
    for gates in [Gates(.99, None, None), Gates(.5, None, .01)]:
        assert not build(gates=gates).score("test", rows)[1].eligible
    tied = build([replace(w, signal=np.ones((4, 2))) for w in windows(FIT)])
    score = tied.score("test", rows)[1]
    assert score.confidence == .5 and not score.eligible


def test_reject_training_leakage_or_incomplete_fit():
    for wrong in [labels(CAL), labels(FIT)[:-1], labels(FIT) + labels(TEST),
                  [replace(r, intended=False) for r in labels(FIT)]]:
        with pytest.raises(ValueError):
            build(truth=wrong)
    with pytest.raises(ValueError):
        build(windows(CAL))
    with pytest.raises(ValueError):
        build([replace(w, signal=None) for w in windows(FIT)])


@pytest.mark.parametrize("change", [
    dict(cue=replace(TEST[0], subject=False)), dict(cue=replace(TEST[0], run=2)),
    dict(cue=replace(TEST[0], start=8)), dict(channels=CHANNELS[::-1]),
    dict(quality=float("nan")), dict(final=1), dict(signal=np.zeros((2, 4))),
    dict(signal=np.full((4, 2), np.inf)), dict(pending=replace(TEST[0], trial=False))])
def test_invalid_window(change):
    rows = windows(TEST)
    rows[0] = replace(rows[0], **change)
    with pytest.raises(ValueError):
        build().score("test", rows)


def test_exact_rosters():
    for bad in [ROSTER[:-1], ROSTER + ROSTER[:1], (replace(ROSTER[0], start=1), *ROSTER[1:])]:
        with pytest.raises(ValueError):
            split(bad, 4)
    for bad in [windows(CAL), windows(TEST)[:-1], windows(TEST) + windows(TEST[:1]), labels(TEST)]:
        with pytest.raises(ValueError):
            build().score("test", bad)
