"""Synthetic complete bias grids, using the frozen controls and validation store."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.blank_bias.evidence import Evidence, project  # noqa: E402
from tools.blank_bias.test_loader import controls, export  # noqa: E402,F401


def prior(targets, lengths):
    assert len(targets) == len(lengths) in (9, 36, 72)
    assert all(len(t) == 2 and n == 4 for t, n in zip(targets, lengths))
    return 1.0


def run(grid, store):
    return project(grid, store, controls=controls, f3=SimpleNamespace(prior_loss=prior))


@pytest.fixture
def complete(export):
    # Unequal references make mean session CER distinct from pooled CER.
    for r in export.rows[-10:]:
        r["text"] = "a"
    export.files["meta.json"] = json.dumps(export.rows).encode()
    store = export.load()
    grid = []
    for s in controls.schedule("bias"):
        n = s["steps"]
        _, ids = store.split(s["sessions"], s["budget"], 10)
        errors = int(s["bias_on"])
        val = tuple((i, errors if i < 48 else 0, len(store.tgt[i])) for i in ids)
        # One skipped final step means the window reaches into the previous block.
        loss = 2.0 if s["bias_on"] else 2.5
        steps = tuple((i, loss if i < n else None) for i in range(1, n + 1))
        result = dict(s)
        result.pop("bias_on")
        result.update(run=result.pop("dir"), attempt=0, label_deranged=False,
                      init_seed=s["seed"], n_train=3 * s["budget"], blank_bias=9.6 if s["bias_on"] else None,
                      prior_loss=1., final_train_loss=loss, trained=s["bias_on"], trained_max_loss=2.,
                      loss_curve=[[float(i), loss] for i in range(100, n + 1, 100)],
                      skipped=1, val_cer_final=errors / 5, val_falcon_cer_mean=errors / 6)
        grid.append(Evidence(s["dir"], result, steps, val))
    return tuple(grid), store


def test_full_projection(complete):
    rows, windows, summary = run(*complete)
    assert len(rows) == len(windows) == 60
    assert sum(r["steps"] for r in rows) == 48000
    assert all(len(row) == 18 for row in rows)
    assert all(w["indices"] == tuple(range(r["steps"] - 100, r["steps"]))
               and w["finite_window_size"] == 100 and w["skipped"] == 1
               for w, r in zip(windows, rows))
    assert len(summary["groups"]) == 6
    for g in summary["groups"]:
        assert g["trained_on_only"] == 5 and g["trained_off_only"] == 0
        assert g["trained_rate_on_minus_off"] == 1
        assert g["mean_val_cer_on_minus_off"] == .2
    assert controls.bias_summary(json.loads(json.dumps(rows, allow_nan=False))) == summary


@pytest.mark.parametrize("kept", [0, 7])
def test_sparse(complete, kept):
    grid, store = complete
    item = grid[0]
    steps = tuple((i, 1.0 if i <= kept else None) for i, _ in item.steps)
    item.result.update(skipped=500 - kept, trained=bool(kept), final_train_loss=1. if kept else None,
                       loss_curve=[[float(i), 1. if i == 100 and kept else float("nan")]
                                   for i in range(100, 501, 100)])
    rows, windows, _ = run((replace(item, steps=steps), *grid[1:]), store)
    assert rows[0]["trained"] is bool(kept)
    assert windows[0]["indices"] == tuple(range(1, kept + 1))
    assert windows[0]["finite_window_size"] == kept


@pytest.mark.parametrize("field,value", [
    ("attempt", 1), ("skipped", 0), ("trained", False), ("final_train_loss", 1.9),
    ("trained_max_loss", 3.), ("prior_loss", 1.1), ("val_cer_final", 1/6),
    ("val_falcon_cer_mean", .2), ("test_cer_final", .5), ("loss_curve", []),
    ("steps", 400), ("val_cer_final", None),
])
def test_corrupt_result(complete, field, value):
    grid, store = complete
    grid[0].result[field] = value
    with pytest.raises(ValueError):
        run(grid, store)


def test_negative_ctc_cannot_turn_a_failed_fit_into_a_pass(complete):
    grid, store = complete
    off = grid[1]
    off.result.update(skipped=0, final_train_loss=1.475, trained=True)
    off.result["loss_curve"][-1][1] = 1.475
    forged = replace(off, steps=(*off.steps[:-1], (500, -100.)))
    with pytest.raises(ValueError):
        run((grid[0], forged, *grid[2:]), store)


def test_private_evidence(complete):
    grid, store = complete
    item = grid[0]
    val, steps = item.validation, item.steps
    for bad in (grid[1:], grid[::-1], grid + grid[:1]):
        with pytest.raises(ValueError):
            run(bad, store)
    for change in (dict(run="other"), dict(validation=val[::-1]), dict(validation=val[1:]),
                   dict(validation=((38, True, 2), *val[1:])), dict(validation=((38, 1, 1), *val[1:])),
                   dict(validation=((38, 0, 2), *val[1:])), dict(steps=steps[1:]), dict(steps=steps[::-1]),
                   dict(steps=((1, np.inf), *steps[1:])), dict(steps=((1, 1.), *steps[1:]))):
        with pytest.raises(ValueError):
            run((replace(item, **change), *grid[1:]), store)
