"""Generated cases only. No local score cache is needed."""

from pathlib import Path
import runpy

import numpy as np
import pytest


study = runpy.run_path(str(Path(__file__).with_name("paired.py")))["study"]
fn = study.__globals__


def test_order_statistic_and_ties():
    order = np.ones((1000, 200))
    order[:, 0] = 0
    order[:, 1] = -np.arange(1000)[::-1] / 1000
    assert fn["cutoff"](order) == 0.949
    decide = fn["decide"]
    x = np.array([0.5, -0.5, 0.25, 0])
    assert decide(x, 0, 0.5).tolist() == [0, 1, -1, -1]
    assert decide(x, 0, 0).tolist() == [0, 1, 0, -1]


def test_both_sources_against_scalar_reference():
    rng = np.random.default_rng(13)
    pairs = rng.permutation(200).reshape(100, 2)
    matrix = rng.integers(-4, 5, size=(4000, 200)) / 4
    commits, wrong = fn["pair_counts"](matrix, pairs, 0.75)
    for j, (a, b) in enumerate(pairs):
        selected = errors = 0
        for source in (a, b):
            for row in matrix[source * 20:(source + 1) * 20]:
                if abs(row[a] - row[b]) >= 0.75:
                    selected += 1
                    errors += int((a if row[a] > row[b] else b) != source)
        assert (commits[j], wrong[j]) == (selected, errors)


def test_pair_resampling_empty_denominators_and_rank():
    draws = np.zeros((10_000, 100), dtype=int)
    draws[9500:] = 1
    num, den = np.zeros(100), np.zeros(100)
    den[0] = 2
    estimate = fn["rate"](num, den, draws)
    assert estimate["cp_upper"] == pytest.approx(1 - 0.05**0.5)
    assert estimate["pair_upper"] == 0
    draws[9499] = 1
    assert fn["rate"](num, den, draws)["pair_upper"] == 1
    empty = fn["summarize"](num, num, draws, real=True)
    assert empty["conditional"] == {"count": 0, "total": 0, "rate": None, "cp_upper": 1, "pair_upper": 1}
    assert len(empty["failures"]) == 4


def test_distinct_real_and_null_checks():
    draws = np.tile(np.arange(100), (10_000, 1))
    selected = np.full(100, 2)
    wrong = np.zeros(100, dtype=int)
    wrong[:20] = 1
    summarize = fn["summarize"]
    assert not summarize(selected, wrong, draws, real=True)["failures"]
    wrong[20] = 1
    assert summarize(selected, wrong, draws, real=True)["failures"] == ["conditional error rate"]
    assert not summarize(selected * 2, selected * 2, draws, real=False)["failures"]
    assert len(summarize(selected * 6, wrong, draws, real=False)["failures"]) == 3


def test_freeze_before_testing_and_shared_design(tmp_path, monkeypatch):
    calls = []
    matrix = np.zeros((4000, 200))
    matrix[np.arange(4000), np.arange(4000) // 20] = 0.5

    def fake_scores(path, *, calibration):
        calls.append(path.name)
        if calibration:
            return {"order": np.tile([0, 0.25 * len(calls)], (1000, 1))}
        return dict.fromkeys(fn["CONDITIONS"], matrix)

    seen = []
    original = fn["summarize"]

    def record(commits, wrong, draws, *, real):
        seen.append(draws)
        return original(commits, wrong, draws, real=real)

    monkeypatch.setitem(fn, "scores", fake_scores)
    monkeypatch.setitem(fn, "summarize", record)
    report = study(tmp_path)
    assert calls == ["scores_cal.npz"] * 2 + ["scores_test.npz"] * 2
    assert len(seen) == 8 and all(d is seen[0] for d in seen)
    assert not report["passed"]
    assert [p["cutoff"] for p in report["people"]] == [0.25, 0.5]
    for person in report["people"]:
        assert not person["conditions"]["test"]["failures"]
        assert person["conditions"]["test"]["commits"]["count"] == 4000
        for name in ("N1", "N2", "N3"):
            assert len(person["conditions"][name]["failures"]) == 3


@pytest.mark.parametrize("bad", [np.nan, np.inf, -1.000002, 1.000002, "order", "shape"])
def test_invalid_test_archive(tmp_path, bad):
    arrays = {k + "_sim": np.zeros((n, 200), dtype=np.float32) for k, n in fn["TEST_ROWS"].items()}
    for name in ("early", "late", "test"):
        arrays[name + "_img"] = np.repeat(np.arange(200), fn["TEST_ROWS"][name] // 200)
    if bad == "order":
        arrays["test_img"] = arrays["test_img"][::-1]
    elif bad == "shape":
        arrays["N2_sim"] = arrays["N2_sim"][:-1]
    else:
        arrays["N1_sim"][0, 0] = bad
    path = tmp_path / "generated.npz"
    np.savez_compressed(path, **arrays)
    with pytest.raises(ValueError):
        fn["scores"](path, calibration=False)
