"""Generated rows only. Load local modules without shadowing other studies."""

import importlib.util
import json
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest


def _load(path):
    spec = importlib.util.spec_from_file_location("_conditional_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
    return module


HERE = Path(__file__).resolve().parent
scoring = _load(HERE.parent / "2026-12-21-ghost-attention-lapse" / "scoring.py")
conditional = _load(HERE / "conditional.py")
with pytest.MonkeyPatch.context() as patch:
    patch.setitem(sys.modules, "scoring", scoring)
    assessment = _load(HERE / "assessment.py")


@pytest.fixture(scope="module")
def generated():
    names = np.array([f"sub-{p}{i:02d}" for p in "PT" for i in range(28)])
    sizes = 20 + np.arange(56) % 5
    ids = np.repeat(names, sizes)
    step = np.concatenate([np.arange(n) for n in sizes])
    segments, y = step // 7, step % 2
    y[:20] = 0  # Ineligible. Still included in the parent and in mixture diagnostics.
    x = np.random.default_rng(234).normal(size=(len(ids), 92))
    x[:, 0] += 0.3 * y
    args = ids, segments, y, x
    _, fold = scoring._folds(names)
    folds = conditional.prepare(x, y, np.repeat(fold, sizes))
    parent = scoring.analyse(*args, assessment.AttentionDetector)
    data = {"pass": True, "recordings": 56, "kept": len(y), "retained_lapses": int(y.sum())}
    return (*args, folds, {"data_gate": data, "analysis": parent})


def test_reproduction_paired_intervals_and_vectorized_draws(generated):
    ids, _, y, _, folds, old = generated
    observed, delta = assessment.verify(*generated)
    assert observed["eligible_by_prefix"] == {"P": 27, "T": 28}
    assert observed["gates"] == {"G0": True, "G1": True, "G3": True}
    assert observed["gain"]["mean"] == pytest.approx(old["analysis"]["gain"]["mean"])
    assert observed["gain"]["ci95"] == pytest.approx(old["analysis"]["gain"]["ci95"])
    assert "sub-" not in json.dumps(observed, allow_nan=False)

    def pairwise(q):
        values = []
        for name in np.unique(ids)[1:]:
            pos = q[(ids == name) & (y == 1)]
            neg = q[(ids == name) & (y == 0)]
            d = pos[:, None] - neg
            values.append(((d > 0) + 0.5 * (d == 0)).mean())
        return np.asarray(values)

    def held_out(field):
        q = np.empty(len(ids))
        for f in folds:
            q[f.test] = getattr(f, field)
        return pairwise(q)

    eye, er, residual = map(held_out, ("eye", "er", "residual"))
    rng = np.random.default_rng(322)
    idx = np.hstack([rng.integers(0, 27, (10000, 27)), rng.integers(27, 55, (10000, 28))])
    for key, v in (("E+R", er), ("R", residual), ("gain", er - eye)):
        item = observed["S2"][key]
        assert item["mean"] == pytest.approx(v.mean())
        assert item["ci95"] == pytest.approx(np.percentile(v[idx].mean(axis=1), [2.5, 97.5]))
    for q in (np.zeros(len(ids)), rng.integers(0, 5, len(ids)) / 4, rng.random(len(ids))):
        assert delta(q) == pytest.approx((pairwise(q) - eye).mean(), abs=1e-14)
    for bad in (np.full(len(ids), np.nan), np.ones(len(ids) - 1), np.full(len(ids), 1.1)):
        with pytest.raises(ValueError):
            delta(bad)


def test_s2_all_dropped_does_not_change_primary(generated):
    *args, folds, old = generated
    empty = replace(folds[0], er=None, residual=None, dropped=64)
    observed, _ = assessment.verify(*args, [empty, *folds[1:]], old)
    assert observed["S2"] == dict(available=False, dropped_by_fold=[64] + [0] * 6)
    assert observed["gain"]["mean"] == pytest.approx(old["analysis"]["gain"]["mean"])


@pytest.mark.parametrize("error", ["index", "eye", "both", "mix", "role", "bin", "residual"])
def test_fold_mismatches_stop(generated, error):
    *args, folds, old = generated
    f = deepcopy(folds[0])
    if error == "index":
        f.test[:2] = f.test[1::-1]
    elif error in ("eye", "both"):
        getattr(f, error)[0] += 1.1e-9
    elif error == "mix":
        f.mix[0, 0, 0] += 1
    elif error == "role":
        f._roles[1].x[:2] = f._roles[1].x[1::-1]
    elif error == "bin":
        f._roles[0].bins[0][:2] = f._roles[0].bins[0][1::-1]
    else:
        f.residual[0] = np.nan
    with pytest.raises(ValueError):
        assessment.verify(*args, [f, *folds[1:]], old)


@pytest.mark.parametrize("key", ["analysis", "pass", "kept", "eligible", "mean", "ci95"])
def test_parent_mismatches_stop(generated, key):
    *args, pinned = generated
    old = deepcopy(pinned)
    if key == "analysis":
        old["analysis"] = None
    elif key in ("pass", "kept"):
        old["data_gate"][key] = False
    elif key == "eligible":
        old["analysis"]["eligible"] -= 1
    elif key == "mean":
        old["analysis"]["E"]["mean_auc"] += 2e-9
    else:
        old["analysis"]["gain"]["ci95"][1] -= 2e-9
    with pytest.raises(ValueError):
        assessment.verify(*args, old)


def test_parent_tolerance_is_absolute(generated):
    *args, pinned = generated
    old = deepcopy(pinned)
    old["analysis"]["E+S"]["ci95"][0] += 9e-10
    observed, _ = assessment.verify(*args, old)
    assert observed["gates"]["G1"]


def test_mix_is_row_weighted_before_pooling_and_includes_boundaries():
    mix = np.zeros((7, 3, 10, 2), dtype=int)
    mix[..., 1] = 20
    mix[:, :, :2, 0] = 1
    mix[:, :, 2:4, 0] = 19
    mix[0, :, 4:, 0] = 20
    table, passed = assessment._mixture(mix)
    assert passed and table["test"]["mixed_row_share"] == 0.4
    assert table["fit"]["lapse_fraction_by_bin"][5] == pytest.approx(1 / 7)
    mix[1, 1, 9, 1] += 1
    table, passed = assessment._mixture(mix)
    assert not passed and table["calibration"]["mixed_row_share"] == 560 / 1401


def _finish(gain=0.02, low=0.001, cp=None, s1=None, g3=True):
    observed = dict(gain=dict(mean=gain, ci95=[low, 0.1]), gates=dict(G0=True, G1=True, G3=g3))
    return assessment.finish(observed, [0.] * 999 if cp is None else cp,
                             [0.1] * 199 if s1 is None else s1)


def test_tail_margin_and_practical_boundaries():
    result = _finish(cp=[0.02, -0.02] * 49 + [0.] * 901)
    assert result["verdict"] == "pass"
    assert result["CP"]["tail_fraction"] == 0.05 and result["CP"]["margin"] == 0.02
    assert result["CP"]["at_least_observed"] == 49
    assert result["S1"]["tail_fraction"] == 1 and result["S1"]["count"] == 199
    assert _finish(cp=[0.02, -0.02] * 50 + [0.] * 899)["verdict"] == "fail"
    assert _finish(cp=[0.001] * 999)["verdict"] == "fail"
    assert _finish(gain=0.019, cp=[-0.02] * 999)["verdict"] == "fail"
    assert _finish(low=0)["verdict"] == "fail"
    draws = np.linspace(-0.01, 0.02, 199).tolist()
    s1 = _finish(s1=draws)["S1"]
    assert s1["percentiles95"] == pytest.approx(np.percentile(draws, [2.5, 97.5]))
    assert s1["max"] == 0.02 and s1["tail_fraction"] == 2 / 200


def test_invalid_precedes_screens_and_missing_draws_never_pass():
    for sign in (-1, 1):
        assert _finish(gain=0.05, cp=[sign * 0.02] * 999)["verdict"] == "pass"
        assert _finish(gain=0.05, cp=[sign * 0.020001] * 999)["verdict"] == "invalid"
    for result in (_finish(g3=False), _finish(cp=[]), _finish(s1=[0.] * 198),
                   _finish(cp=[0.] * 998 + [np.nan]), _finish(s1=[np.inf] * 199)):
        assert result["verdict"] == "invalid"
        json.dumps(result, allow_nan=False)
