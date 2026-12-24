"""Only generated study folds and synthetic sentence error rates."""

from dataclasses import replace
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import study  # noqa: E402
from tools.ubm_meg.score import Score, summarize  # noqa: E402
from tools.ubm_meg.test_study import roster  # noqa: E402

BUDGETS = (0, 5, 10, 20, 50)


@pytest.fixture(scope="module")
def example():
    u1, u2 = study.folds(*roster())
    rows = []
    for p, fold in enumerate(u2):
        for j, item in enumerate(fold.test):
            for k in (None, *BUDGETS):
                for head in ("key", "sentence"):
                    for mode in ("greedy", "beam"):
                        base = (p + j + (1 if k is None else k) + 2 * (head == "key") + 4 * (mode == "beam")) / 16
                        for arm, diff in (("raw", 0), ("raw_timing", 0.25),
                                          ("ubm", -p / 32), ("ubm_timing", 0.125 - p / 32)):
                            rows.append(Score(item, None if k is None else item.person, k,
                                              arm, head, mode, base + diff))
    return u1, u2, rows


def test_paired_summary(example):
    u1, u2, rows = example
    result = summarize(u1, u2, reversed(rows))
    assert result["n_people"] == 19 and result["n_sentences"] == 80
    assert tuple(result["u2"]) == BUDGETS
    # Independent reference using person multiplicities, not sentence sampling.
    draws = np.random.default_rng(0).choice(19, (10_000, 19))
    weights = np.stack([(draws == p).sum(axis=1) for p in range(19)], axis=1)
    p = np.arange(19)
    sizes = np.array([len(f.test) for f in u2])
    assert len(set(sizes)) > 1
    for k, readouts in [(None, result["u1"]), *result["u2"].items()]:
        for head in ("key", "sentence"):
            for mode in ("greedy", "beam"):
                offset = (1 if k is None else k) + 2 * (head == "key") + 4 * (mode == "beam")
                raw = (p + (sizes - 1) / 2 + offset) / 16
                ubm = raw - p / 32
                expected = dict(raw=raw, ubm=ubm, raw_timing=raw + 0.25, ubm_timing=ubm + 0.125,
                                ubm_minus_raw=-p / 32)
                if k is None:
                    expected.update(raw_timing_minus_raw=np.full(19, 0.25),
                                    ubm_timing_minus_ubm=np.full(19, 0.125))
                actual = readouts[head][mode]
                assert actual.keys() == expected.keys()
                for key, values in expected.items():
                    assert actual[key]["mean"] == pytest.approx(sum(values) / 19)
                    limits = np.quantile(weights @ values / 19, [0.025, 0.975])
                    np.testing.assert_allclose(actual[key]["ci95"], limits)


@pytest.mark.parametrize("omit", [
    lambda r: r.arm == "ubm_timing", lambda r: r.head == "key", lambda r: r.mode == "beam",
    lambda r: r.k == 0, lambda r: r.k is None, lambda r: r.item.ordinal == 0,
])
def test_no_partial_summaries(example, omit):
    u1, u2, rows = example
    with pytest.raises(ValueError):
        summarize(u1, u2, (r for r in rows if not omit(r)))


def test_reject_duplicate_unpaired_or_invalid_rows(example):
    u1, u2, rows = example
    first = rows[0]
    zero = next(r for r in rows if r.k == 0)
    with pytest.raises(ValueError):
        summarize(u1, u2, [first, *rows])
    with pytest.raises(ValueError):
        summarize(u1, u2, rows[1:])
    for original, changes in [
        (first, dict(target=first.item.person)), (zero, dict(target=None)),
        (zero, dict(target=u2[-1].test[0].person)), (zero, dict(k=False)), (zero, dict(k=7)),
        (first, dict(item=u1.train[0])), (first, dict(item=replace(first.item, person="other"))),
        *((first, dict(cer=x)) for x in (-1, np.inf, np.nan, True)),
    ]:
        bad = replace(original, **changes)
        with pytest.raises(ValueError):
            summarize(u1, u2, (bad if r is original else r for r in rows))


def test_reject_fold_drift(example):
    u1, u2, rows = example
    for folds in (u2[:-1], (u2[1], *u2[1:]),
                  (replace(u2[0], train=u1.train), *u2[1:]),
                  (replace(u2[0], val=u1.val), *u2[1:]),
                  (replace(u2[0], test=u2[0].test[:-1]), *u2[1:]),
                  (replace(u2[0], target_train=u2[0].target_train[:49]), *u2[1:])):
        with pytest.raises(ValueError):
            summarize(u1, folds, rows)
