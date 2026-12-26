"""Reconcile the private in-memory F3 validation grid before bias-summary.

The caller must independently authenticate the validation-only store,
trainer, schedule and evidence. This module never loads files or starts a fit.
Only the group summary is suitable for aggregate review. The projected rows
and finite step indices stay private.
"""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True, repr=False)
class Evidence:
    run: str
    result: dict
    steps: tuple[tuple[int, float | None], ...]  # one-based, None means skipped
    validation: tuple[tuple[int, int, int], ...]  # store ID, edits, reference length


_FIELDS = ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps", "run",
           "attempt", "init_seed", "label_deranged", "n_train", "blank_bias", "prior_loss",
           "final_train_loss", "trained", "val_cer_final")
_PRIVATE = {"skipped", "loss_curve", "trained_max_loss", "val_falcon_cer_mean"}


def _check(ok):
    if not ok:
        raise ValueError("incomplete or inconsistent bias evidence")


def _number(x):
    return type(x) in (float, int) and math.isfinite(x)


def _window(item, total, prior):
    """Reproduce the trainer's block means and separate rolling finite window."""
    row = item.result
    curve = row["loss_curve"]
    _check(type(item.steps) is tuple and len(item.steps) == total
           and type(curve) is list and len(curve) == total // 100)
    finite, block = [], []
    for step, entry in enumerate(item.steps, 1):
        _check(type(entry) is tuple and len(entry) == 2 and type(entry[0]) is int and entry[0] == step)
        loss = entry[1]
        if loss is not None:
            _check(type(loss) is float and math.isfinite(loss) and loss >= 0)
            finite.append(entry)
            block.append(loss)
        if step % 100 == 0:
            point = curve[step // 100 - 1]
            _check(type(point) is list and len(point) == 2 and _number(point[0]) and point[0] == step)
            mean = point[1]
            if block:
                _check(_number(mean) and mean == float(np.mean(block)))
            else:
                # The frozen trainer writes NaN for an entirely skipped block.
                _check(type(mean) is float and math.isnan(mean))
            block.clear()

    skipped = total - len(finite)
    window = finite[-100:]
    final = float(np.mean([loss for _, loss in window])) if window else None
    _check(type(row["skipped"]) is int and row["skipped"] == skipped
           and _number(row["prior_loss"]) and row["prior_loss"] == prior
           and _number(row["trained_max_loss"]) and row["trained_max_loss"] == prior + 1
           and (row["final_train_loss"] is None or _number(row["final_train_loss"]))
           and row["final_train_loss"] == final
           and row["trained"] is (final is not None and final <= prior + 1))
    return dict(run=item.run, skipped=skipped, finite_window_size=len(window),
                indices=tuple(step for step, _ in window))


def _cer(item, held, store):
    _check(type(item.validation) is tuple and len(item.validation) == len(held) == 30)
    edits, refs = [], []
    for record, expected in zip(item.validation, held):
        _check(type(record) is tuple and len(record) == 3 and all(type(x) is int for x in record))
        i, errors, n = record
        _check(i == expected and n == len(store.tgt[i]) and n > 0
               and 0 <= errors <= max(n, store.length[i]))
        edits.append(errors)
        refs.append(n)
    # Three sessions in the same order, ten validation trials per session.
    means = [sum(edits[k:k+10]) / sum(refs[k:k+10]) for k in range(0, 30, 10)]
    pooled, macro = item.result["val_cer_final"], item.result["val_falcon_cer_mean"]
    _check(_number(pooled) and pooled == sum(edits) / sum(refs)
           and _number(macro) and macro == float(np.mean(means)))


def project(grid, store, *, controls, f3):
    """Return the 18-field rows, private window audit and complete six-group summary."""
    slots = tuple(controls.schedule("bias"))
    _check(type(grid) is tuple and len(grid) == len(slots) == 60)
    for slot, item in zip(slots, grid):
        _check(type(item) is Evidence and item.run == slot["dir"]
               and type(item.result) is dict and set(item.result) == set(_FIELDS) | _PRIVATE
               and item.result["run"] == item.run)
    # Validate role and attempt metadata before reading any targets.
    rows = [{k: item.result[k] for k in _FIELDS} for item in grid]
    controls.validate_attempts("bias", rows)
    dates, _ = controls.inputs("bias")
    _check(list(store.by_date) == dates)
    pools, held = controls.prepare_trials("bias", store.by_date, store.length, store.tgt)
    priors = {}
    for b, (pool, _) in pools.items():
        _check(store.split(dates, b, 10) == (pool, held))
        prior = f3.prior_loss([store.tgt[i] for i in pool], [store.length[i] for i in pool])
        _check(_number(prior) and prior >= 0)
        priors[b] = prior

    windows = []
    for slot, item in zip(slots, grid):
        windows.append(_window(item, slot["steps"], priors[slot["budget"]]))
        _cer(item, held, store)
    return rows, windows, controls.bias_summary(rows)
