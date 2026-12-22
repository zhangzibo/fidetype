"""Generated Go forecast checks. No recording loader or detector required."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("scoring", Path(__file__).with_name("scoring.py"))
scoring = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scoring)


def rows():
    ids = np.repeat([f"sub-{p}{i:02d}" for p in "PT" for i in range(28)], 20)
    segments = np.tile(np.repeat([0, 2], 10), 56)
    y = np.arange(len(ids)) % 2
    x = np.zeros((len(ids), 92))
    x[:, 0], x[:, 28], x[:, 1] = 0.5, y, np.arange(len(ids))
    return ids, segments, y, x


class Fake:
    abstain_band = 0.125

    @classmethod
    def fit(cls, x_fit, y_fit, x_cal, y_cal):
        instance = cls()
        instance.threshold = y_fit.mean()
        return instance

    def probabilities(self, x):
        return x[:, 0 if x.shape[1] == 28 else 28]


def test_splits_order_matched_rows_ties_and_independent_screens():
    ids, segments, y, x = rows()
    rng = np.random.default_rng(321)
    blocks = np.hstack([rng.permutation(np.unique(ids)[i:i + 28]).reshape(7, 4)
                        for i in (0, 28)])
    calls = []

    class Spy(Fake):
        @classmethod
        def fit(cls, x_fit, y_fit, x_cal, y_cal):
            k = len(calls) % 7
            width = 28 if len(calls) < 7 else 92
            test, cal = np.isin(ids, blocks[k]), np.isin(ids, blocks[(k + 1) % 7])
            fit = ~(test | cal)
            assert np.array_equal(x[fit, :width], x_fit) and np.array_equal(y[fit], y_fit)
            assert np.array_equal(x[cal, :width], x_cal) and np.array_equal(y[cal], y_cal)
            calls.append(x[test, :width])
            return super().fit(x_fit, y_fit, x_cal, y_cal)

        def probabilities(self, features):
            assert np.array_equal(features, calls[-1])
            return super().probabilities(features)

    report = scoring.analyse(ids, segments, y, x, Spy)
    assert len(calls) == 14 and "sub-" not in json.dumps(report, allow_nan=False)
    assert report["eligible_by_prefix"] == {"P": 28, "T": 28}
    assert report["E"]["ci95"] == [0.5, 0.5] and report["E"]["temporal_tail"] == 1
    assert report["E"]["abstention"] == 1 and report["E"]["sensitivity"] is None
    assert report["E+S"]["ci95"] == [1, 1] and report["E+S"]["temporal_tail"] == 0.001
    assert report["gain"]["ci95"] == [0.5, 0.5] and report["gain"]["mean"] == 0.5
    assert not report["eye_pass"] and report["incremental_pass"]
    x[:, 0] = y
    report = scoring.analyse(ids, segments, y, x, Fake)
    assert report["eye_pass"] and not report["incremental_pass"]
    assert report["gain"]["ci95"] == [0, 0]


def test_temporal_control_matches_literal_label_rolls_and_pairwise_ties():
    person = np.repeat([0, 4], [5, 6])
    segment = np.array([0, 0, 2, 2, 2, 2, 2, 3, 3, 3, 5])
    y = np.array([0, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1])
    scores = np.column_stack([y, np.arange(11) % 3])

    def reference(labels):
        values = []
        for i in [0, 4]:
            pos = scores[(person == i) & (labels == 1)]
            neg = scores[(person == i) & (labels == 0)]
            delta = pos[:, None] - neg
            values.append(((delta > 0) + 0.5 * (delta == 0)).mean(axis=(0, 1)))
        return np.array(values)

    rng = np.random.default_rng(323)
    pieces = np.split(y, [2, 5, 7, 10])
    null = np.array([reference(np.concatenate([np.roll(v, rng.integers(len(v))) for v in pieces]))
                     .mean(axis=0) for _ in range(999)])
    actual, null_mean, tail = scoring._aucs(person, segment, y, scores)
    np.testing.assert_allclose(actual, reference(y))
    np.testing.assert_allclose(null_mean, null.mean(axis=0))
    np.testing.assert_array_equal(tail, (1 + (null >= reference(y).mean(axis=0)).sum(axis=0)) / 1000)


def test_bootstrap_resamples_whole_pairs_within_prefix():
    eye = np.array([0.9, 0.85, 0.75, 0.5, 0.25])
    both = eye + [0, 0.125, -0.25, 0.125, 0.25]
    rng = np.random.default_rng(322)
    idx = np.hstack([rng.integers(0, 3, (10000, 3)), rng.integers(3, 5, (10000, 2))])
    expected = [np.percentile(v[idx].mean(axis=1), [2.5, 97.5]) for v in (eye, both, both - eye)]
    values = np.column_stack([eye, both, both - eye])
    np.testing.assert_allclose(scoring._intervals(values, np.array(list("PPPTT"))), expected)


def test_only_eligible_people_enter_auc_but_all_enter_prevalence_baseline():
    ids, segments, y, x = rows()
    # One ineligible row group with reversed predictions and differing prevalence.
    y[1] = 0
    x[:20, 28] = 1 - y[:20]
    report = scoring.analyse(ids, segments, y, x, Fake)
    assert report["eligible"] == 55 and report["E+S"]["mean_auc"] == 1
    assert report["E+S"]["brier"] == pytest.approx(1 / 56)
    # The affected person appears in five fitting sets, one calibration and one test.
    expected = (5 * (0.25 + (1 / 800) ** 2) + 2 * 0.25) / 7
    assert report["brier_fit_prevalence"] == pytest.approx(expected, abs=1e-14)


def test_screen_boundaries():
    metrics = dict(ci95=[0.51, 0.6], ece=0.10, temporal_tail=0.05)
    assert scoring._screen(metrics)
    assert not scoring._screen(dict(metrics, ci95=[0.50, 0.6]))
    assert not scoring._screen(dict(metrics, temporal_tail=0.051))
    assert not scoring._screen(dict(metrics, ece=0.101))


@pytest.mark.parametrize("p,t,passed", [(14, 22, True), (13, 28, False), (17, 18, False), (0, 0, False)])
def test_eligibility_both_class_counts_and_all_row_calibration(p, t, passed):
    ids, segments, y, x = rows()
    by_id = y.reshape(56, 20)
    by_id[p:28, 1] = 0
    by_id[28 + t:, 0] = 1
    x[:, 0] = x[:, 28] = y
    report = scoring.analyse(ids, segments, y, x, Fake)
    assert report["eligible_by_prefix"] == {"P": p, "T": t}
    assert report["eye_pass"] is passed and report["eligibility_pass"] is passed
    assert report["prevalence"] == y.mean() and report["E"]["brier"] == 0
    assert sum(b["rows"] for b in report["E"]["reliability"]) == len(y)
    if not passed:
        assert report["status"] == "insufficient_evidence" and not report["incremental_pass"]
    if not p + t:
        assert "mean_auc" not in report["E"]
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("role", ["fit", "calibration"])
def test_single_class_stops_before_training(role):
    ids, segments, y, x = rows()
    if role == "fit":
        y[:] = 1
    else:
        _, folds = scoring._folds(np.unique(ids))
        y[np.repeat(folds == 1, 20)] = 0
    report = scoring.analyse(ids, segments, y, x, None)
    assert report["reason"] == f"single_class_{role}"
    assert not report["eye_pass"] and not report["incremental_pass"]


def test_bin_edges_abstention_boundary_and_suppression():
    person = np.tile(np.arange(5), 10)
    y = np.repeat([0, 0, 1, 1, 1], 10)
    q = np.repeat([0, 0.3, 0.5, 0.75, 1], 10)
    metrics = scoring._metrics(person, y, q, 0.5, 0.25)
    assert [b["bin"] for b in metrics["reliability"]] == [0, 3, 5, 7, 9]
    assert metrics["ece"] == pytest.approx(1.05 / 5)
    assert metrics["brier"] == pytest.approx((0.09 + 0.25 + 0.0625) / 5)
    assert metrics["abstention"] == 0.4 and metrics["specificity"] == metrics["sensitivity"] == 1
    assert scoring._metrics(person, y, q, 0.5, 0)["sensitivity"] == 1
    person[:10] = 0
    lone = scoring._metrics(person, y, q, 0.5, 0)
    assert lone["bins_suppressed"] and len(lone["reliability"]) == 3
    assert all(b["bin"] != 0 for b in lone["reliability"])
    q[-1] = 0.6
    metrics = scoring._metrics(person, y, q, 0.5, 0)
    assert metrics["bins_suppressed"] and len(metrics["reliability"]) == 2
    assert {b["bin"] for b in metrics["reliability"]} <= {3, 5, 7}
    assert metrics["ece"] == pytest.approx((10.5 + 0.4) / 50)


def test_invalid_scores_stop():
    ids, segments, y, x = rows()

    class Invalid(Fake):
        def probabilities(self, x):
            return np.full(len(x), np.nan)

    with pytest.raises(ValueError, match="invalid model output"):
        scoring.analyse(ids, segments, y, x, Invalid)


@pytest.mark.parametrize("p,t", [(2, 0), (0, 3), (1, 2), (0, 4), (2, 3), (28, 1), (3, 28)])
def test_small_eligible_cells_do_not_disclose_auc_or_gain(p, t):
    ids, segments, y, x = rows()
    y.reshape(56, 20)[p:28, 1] = 0
    y.reshape(56, 20)[28 + t:, 1] = 0
    # Give the eligible rows distinct rankings in both arms and distinct paired gains.
    x[:, 0], x[:, 28] = y, 1 - y
    for i, person in enumerate([*range(p), *range(28, 28 + t)]):
        sl = slice(20 * person + 1, 20 * person + 2 * (i % 10), 2)
        x[sl, 0], x[sl, 28] = 0, 1
    report = scoring.analyse(ids, segments, y, x, Fake)
    assert report["status"] == "insufficient_evidence"
    assert report["eligible_by_prefix"] == {"P": p, "T": t}
    assert not report["eye_pass"] and not report["incremental_pass"]
    for key in ("E", "E+S", "gain"):
        metrics = report.get(key, {})
        assert "ci95" not in metrics and "by_prefix" not in metrics
        if p + t < 5:
            assert not {"mean", "mean_auc", "temporal_mean_auc", "temporal_tail"} & metrics.keys()
    assert all("brier" in report[key] and "ece" in report[key] for key in ("E", "E+S"))
    json.dumps(report, allow_nan=False)


def test_kept_rates_cannot_describe_one_person():
    person = np.repeat(np.arange(6), 20)
    y = np.tile([0, 1], 60)
    for label, field in [(1, "sensitivity"), (0, "specificity")]:
        q = y.astype(float)
        q[(person != 0) & (y == label)] = 0.5
        assert scoring._metrics(person, y, q, 0.5, 0.1)[field] is None


def test_intervals_preserved_at_eligibility_boundary():
    ids, segments, y, x = rows()
    y.reshape(56, 20)[14:28, 1] = 0
    y.reshape(56, 20)[50:, 1] = 0
    x[:, 28] = y
    report = scoring.analyse(ids, segments, y, x, Fake)
    assert report["eligible_by_prefix"] == {"P": 14, "T": 22}
    assert report["eligibility_pass"] and report["incremental_pass"]
    for key, value in (("E", 0.5), ("E+S", 1), ("gain", 0.5)):
        assert report[key]["ci95"] == [value, value]
        assert report[key]["by_prefix"] == {"P": value, "T": value}
