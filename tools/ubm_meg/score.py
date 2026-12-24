"""Draft P19-10 paired summaries from complete, already scored SDK target CERs."""

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import product
from math import isfinite
from numbers import Real

import numpy as np

from .study import BUDGETS, Fold, Item, check

ARMS = ("raw", "raw_timing", "ubm", "ubm_timing")
HEADS = ("key", "sentence")
MODES = ("greedy", "beam")


@dataclass(frozen=True, slots=True, repr=False)
class Score:
    """One test instance. U1 has target=k=None. U2 names the held-out person even at k=0."""

    item: Item
    target: str | None
    k: int | None
    arm: str
    head: str
    mode: str
    cer: float


def summarize(u1: Fold, u2: tuple[Fold, ...], scores: Iterable[Score]):
    """Use study.folds and unordered Score rows. Return aggregates only.

    The primary comparison is result["u1"]["sentence"]["beam"]["ubm_minus_raw"].
    Intervals are descriptive because source fits are shared. The caller verifies
    score provenance and authorized test release before supplying any rows.
    """
    people = sorted({item.person for item in u1.test})
    check(not u1.target_train and len(people) == len(u2) == 19)
    index = {(item.ordinal, item.trial.trial_idx): i for i, item in enumerate(u1.test)}
    check(len(index) == len(u1.test) and all(x.trial.split == "test" for x in u1.test))
    groups = []
    for person, fold in zip(people, u2, strict=True):
        group = [i for i, item in enumerate(u1.test) if item.person == person]
        check(fold.test == tuple(u1.test[i] for i in group))
        check(fold.train == tuple(x for x in u1.train if x.person != person))
        check(fold.val == tuple(x for x in u1.val if x.person != person))
        check(fold.target_train == tuple(x for x in u1.train if x.person == person))
        check(len(fold.target_train) >= max(BUDGETS))
        groups.append(group)

    # Only the frozen test roster defines the denominator, even if every arm
    # omitted the same instance. Repeated sentences retain distinct trial keys.
    cells = {key: np.full(len(index), np.nan)
             for key in product((None, *BUDGETS), HEADS, MODES, ARMS)}
    for row in scores:
        i = index.get((row.item.ordinal, row.item.trial.trial_idx))
        check(i is not None and row.item == u1.test[i])
        if row.k is None:
            check(row.target is None)
        else:
            check(type(row.k) is int and row.target == row.item.person)
        cell = cells.get((row.k, row.head, row.mode, row.arm))
        check(cell is not None and np.isnan(cell[i]))
        # SDK CER can exceed one due to insertions.
        check(isinstance(row.cer, Real) and not isinstance(row.cer, bool)
              and isfinite(row.cer) and row.cer >= 0)
        cell[i] = row.cer
    check(all(np.isfinite(v).all() for v in cells.values()))

    draws = np.random.default_rng(0).integers(19, size=(10_000, 19))

    def estimate(values):
        limits = np.percentile(values[draws].mean(axis=1), [2.5, 97.5])
        return {"mean": float(values.mean()), "ci95": limits.tolist()}

    def summary(k, head, mode):
        means = {}
        for arm in ARMS:
            values = cells[k, head, mode, arm]
            means[arm] = np.array([values[group].mean() for group in groups])
        means["ubm_minus_raw"] = means["ubm"] - means["raw"]
        if k is None:
            for arm in ("raw", "ubm"):
                means[f"{arm}_timing_minus_{arm}"] = means[f"{arm}_timing"] - means[arm]
        return {name: estimate(values) for name, values in means.items()}

    def readouts(k):
        return {head: {mode: summary(k, head, mode) for mode in MODES} for head in HEADS}

    return {"n_people": len(people), "n_sentences": len(index),
            "u1": readouts(None), "u2": {k: readouts(k) for k in BUDGETS}}
