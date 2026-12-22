"""Generated conditional controls, with no recording or study runner imports."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest
from scipy.special import expit

from fidetype.ghost.detectors import attention, errp


spec = importlib.util.spec_from_file_location(
    "attention_conditional_controls", Path(__file__).with_name("conditional.py"))
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def generated():
    rng = np.random.default_rng(421)
    folds = np.arange(166) % 7
    y = (np.arange(len(folds)) % 3 == 0).astype(int)
    x = rng.normal(size=(len(y), 92))
    x[:, 28:] += 2 * x[:, :1] + 3
    x[:, 28] = 5 - 2 * x[:, 2]
    x[:, 29] = x[:, 3] + 1e-9 * x[:, 29]
    x[:, 30] = x[:, 3] + 1e-4 * x[:, 30]
    return x, y, folds


def split(folds, k):
    test, cal = folds == k, folds == (k + 1) % 7
    return [np.flatnonzero(mask) for mask in (~(test | cal), cal, test)]


def parent(x, y, rows):
    f, c, _ = rows
    model = attention.AttentionDetector.fit(x[f], y[f], x[c], y[c])
    return [model.probabilities(x[idx]) for idx in rows]


def reference_s2(x, y, rows):
    f, c, t = rows
    z = (x - x[f].mean(0)) / np.maximum(x[f].std(0), 1e-6)
    w, b = errp.logistic_fit(z[f], y[f], balanced=True, lam=0.1)
    a, d = errp.platt_fit(z[c] @ w + b, y[c], lam=0.001)
    return expit(a * (z[t] @ w + b) + d)


def regression(x, f):
    design = np.column_stack((np.ones(len(x)), x[:, :28]))
    m = design @ np.linalg.lstsq(design[f], x[f, 28:], rcond=None)[0]
    return m, x[:, 28:] - m


@pytest.fixture(scope="module")
def prepared():
    x, y, folds = generated()
    for a in (x, y, folds):
        a.flags.writeable = False
    return x, y, folds, controls.prepare(x, y, folds)


def test_reproduction_and_residual_models(prepared):
    x, y, folds, models = prepared
    assert len(models) == 7
    for k, model in enumerate(models):
        rows = split(folds, k)
        np.testing.assert_array_equal(model.test, rows[2])
        np.testing.assert_allclose(model.eye, parent(x[:, :28], y, rows)[2], rtol=0, atol=1e-12)
        np.testing.assert_allclose(model.both, parent(x, y, rows)[2], rtol=0, atol=1e-12)
        assert model.dropped == 2
        _, r = regression(x, rows[0])
        for features, actual in ((r[:, 2:], model.residual), (np.c_[x[:, :28], r[:, 2:]], model.er)):
            np.testing.assert_allclose(actual, reference_s2(features, y, rows), atol=1e-9, rtol=0)


@pytest.mark.parametrize("raw,seed", [(False, 1), (False, 999), (True, 10001), (True, 10199)])
def test_permutation_path_and_refits(prepared, monkeypatch, raw, seed):
    x, y, folds, models = prepared
    actual, reference = np.random.default_rng(seed), np.random.default_rng(seed)
    # Rebuild the draws with global indices and Python's stable sort.
    for k, model in enumerate(models):
        rows = split(folds, k)
        scores = parent(x[:, :28], y, rows)
        mix = np.empty((3, 10, 2), dtype=int)
        source = np.empty(len(x), dtype=int)
        for role, (idx, q) in enumerate(zip(rows, scores, strict=True)):
            ordered = sorted(range(len(idx)), key=q.__getitem__)
            for rank, group in enumerate(np.array_split(idx[ordered], 10)):
                source[group] = group[reference.permutation(len(group))]
                mix[role, rank] = y[group].sum(), len(group)
        assert model.mix.dtype.kind in "iu"
        np.testing.assert_array_equal(model.mix, mix)
        m, r = regression(x, rows[0])
        null = np.column_stack((x[:, :28], x[source, 28:] if raw else m + r[source]))
        expected = parent(null, y, rows)[2]
        # Check every column, including the ones omitted from S2.
        with monkeypatch.context() as patch:
            original = controls._predict
            observed = []

            def capture(xs, roles):
                observed.extend(xs)
                return original(xs, roles)

            patch.setattr(controls, "_predict", capture)
            result = controls.permuted(model, actual, raw=raw)
        for block, idx in zip(observed, rows, strict=True):
            np.testing.assert_allclose(block, null[idx], rtol=0, atol=1e-12)
        np.testing.assert_allclose(result, expected, rtol=0, atol=1e-10)
    assert actual.bit_generator.state == reference.bit_generator.state


def test_ties_are_stable_and_every_bin_consumes_one_draw():
    x, y, folds = generated()
    x[:, :28] = 1
    model = controls.prepare(x, y, folds)[0]
    calls = []

    class Reverse:
        def permutation(self, n):
            calls.append(n)
            return np.arange(n)[::-1]

    expected = []
    for role in model._roles:
        for group, original in zip(role.bins, np.array_split(np.arange(len(role.x)), 10), strict=True):
            np.testing.assert_array_equal(group, original)
            expected.append(len(original))
    controls.permuted(model, Reverse())
    assert calls == expected


def test_isolation_and_column_selection(prepared):
    x, y, folds, models = prepared
    changed, labels = x.copy(), y.copy()
    labels[folds == 0] ^= 1
    flip = controls.prepare(x, labels, folds)[0]
    for name in ("eye", "both", "er", "residual"):
        np.testing.assert_array_equal(getattr(flip, name), getattr(models[0], name))
    changed[folds <= 1, 28:] *= 200
    other = controls.prepare(changed, y, folds)[0]
    assert other.dropped == 2
    for i, role in enumerate(other._roles):
        np.testing.assert_array_equal(role.mean, models[0]._roles[i].mean)
    np.testing.assert_array_equal(other._roles[0].r, models[0]._roles[0].r)
    np.testing.assert_array_equal(other.eye, models[0].eye)


def test_all_dropped_still_permits_cp_and_zero_sd_equality():
    x, y, folds = generated()
    x[:, 28:] = x[:, :1] + 3
    model = controls.prepare(x, y, folds)[0]
    assert model.dropped == 64 and model.er is None and model.residual is None
    assert np.isfinite(controls.permuted(model, np.random.default_rng(1))).all()
    x[:, -1] = 0
    model = controls.prepare(x, y, folds)[0]
    assert model.dropped == 63 and model.er is not None and model.residual is not None


@pytest.mark.parametrize("bad", ["width", "short", "fold", "dtype", "nan", "label", "class"])
def test_invalid_inputs(bad):
    x, y, folds = generated()
    if bad == "width":
        x = x[:, :-1]
    elif bad == "short":
        y = y[:-1]
    elif bad == "fold":
        folds[0] = 7
    elif bad == "dtype":
        folds = folds.astype(float)
    elif bad == "nan":
        x[-1, -1] = np.nan
    elif bad == "label":
        y[0] = 2
    elif bad == "class":
        y[folds == 6] = 0
    with pytest.raises(ValueError):
        controls.prepare(x, y, folds)


@pytest.mark.parametrize("bad", ["duplicate", "negative", "float", "short"])
def test_invalid_draw(prepared, bad):
    class Invalid:
        def permutation(self, n):
            return {"duplicate": np.zeros(n, int), "negative": np.arange(n) - 1,
                    "float": np.arange(n, dtype=float), "short": np.arange(n - 1)}[bad]

    with pytest.raises(ValueError, match="permutation"):
        controls.permuted(prepared[-1][0], Invalid())


def test_invalid_fits_stop(prepared, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(attention.AttentionDetector, "probabilities", lambda self, x: np.full(len(x), np.nan))
        with pytest.raises(ValueError):
            controls.permuted(prepared[-1][0], np.random.default_rng(1))
    monkeypatch.setattr(errp, "platt_fit", lambda *args, **kwargs: (np.inf, 0.0))
    with pytest.raises(ValueError):
        controls.prepare(*generated())
