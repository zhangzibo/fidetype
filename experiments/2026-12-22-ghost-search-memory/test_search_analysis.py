"""Synthetic Search features only. No loader, files or recordings."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.ghost.detectors.mattered import MatteredDetector


spec = importlib.util.spec_from_file_location("_search_analysis", Path(__file__).with_name("analysis.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def generated():
    rng = np.random.default_rng(799)
    a = rng.normal(size=(29, 50, 18))
    e = rng.normal(size=(29, 50, 224))
    dwell = rng.uniform(0, 2000, size=(29, 50))
    rt = rng.uniform(0, 9800, size=dwell.shape)
    y = rng.integers(0, 2, size=dwell.shape)
    rt[::2, :3] = np.nan
    return a, e, dwell, rt, y


def test_input_checks():
    for i, value in enumerate([np.nan, np.inf, -3., -1., 2.]):
        args = list(generated())
        args[i] = args[i].astype(float)
        args[i].flat[0] = value
        with pytest.raises(ValueError):
            m.evaluate(*args)
        args[i] = args[i][:-1]
        with pytest.raises(ValueError):
            m.evaluate(*args)
    a, e, d, r, y = generated()
    y[:10] = 0
    with pytest.raises(ValueError):
        m.evaluate(a, e, d, r, y)
    r[0] = np.nan
    with pytest.raises(ValueError):
        m._features(a, e, d, r)
    r[0] = np.inf
    with pytest.raises(ValueError):
        m._features(a, e, d, r)


def test_features_and_fold_boundary():
    a, e, d, r, y = generated()
    d[0] = 0
    x, raw = m._features(a, e, d, r)
    np.testing.assert_equal(raw, d)
    assert np.isnan(r[0, :3]).all()
    assert not x["B"][0, :, 0].any() and not x["B"][1, :, 2].any()
    filled = r[0].copy()
    filled[:3] = np.median(filled[3:])
    expected = np.column_stack([d[0], filled, np.isnan(r[0]), np.arange(1, 51)])
    np.testing.assert_allclose(x["B"][0], (expected-expected.mean(0))/(expected.std(0)+1e-9))
    np.testing.assert_allclose(x[m.MAIN].mean(1), 0, atol=1e-12)
    folds = list(m._folds())
    ring = np.random.default_rng(2240).permutation(29)
    for j, (fit, cal, test) in enumerate(folds):
        assert len(fit) == 23 and len(cal) == 5 and test == ring[j]
        np.testing.assert_equal(np.sort(np.r_[fit, cal, test]), np.arange(29))
        np.testing.assert_equal(cal, sorted(np.roll(ring, -j)[1:6]))
    assert len(folds) == 29
    fold = folds[0]
    fit, cal, test = fold
    model = MatteredDetector(needs_baseline=False)
    ae = x[m.MAIN]
    model.fit_features(ae[fit].reshape(-1, 242), y[fit].ravel())
    model.calibrate_features(ae[cal].reshape(-1, 242), y[cal].ravel())
    q = model.proba_features(ae[test])
    p, veto = m._score(ae, y, fold)
    np.testing.assert_equal(p, q)
    np.testing.assert_equal(veto, model.abstains(q))
    changed = y.copy()
    changed[test] = 1-y[test]
    for block in x.values():
        before = m._score(block, y, fold)
        after = m._score(block, changed, fold)
        np.testing.assert_equal(before[0], after[0])
        np.testing.assert_equal(before[1], after[1])
    y[cal] = 0
    with pytest.raises(ValueError):
        m._score(ae, y, fold)


def test_null_roles_seeds_and_direction():
    a, e, d, r, y = generated()
    x, _ = m._features(a, e, d, r)
    ab = x[m.BASE]
    eeg = x[m.FULL][:, :, 22:]
    fit, cal, test = next(m._folds())
    mean, noise = m._residuals(ab, eeg, fit)
    np.testing.assert_allclose(mean + noise, eeg, atol=1e-12)
    design = np.column_stack([np.ones(23*50), ab[fit].reshape(-1, 22)])
    np.testing.assert_allclose(design.T @ noise[fit].reshape(-1, 224), 0, atol=1e-10)
    changed = eeg.copy()
    changed[np.r_[cal, test]] += 8
    np.testing.assert_equal(m._residuals(ab, changed, fit)[0], mean)
    for j in (1, 99):
        rng = np.random.default_rng([2242, j])
        expected = np.stack([row[rng.permutation(50)] for row in y])
        np.testing.assert_equal(m._shuffled(y, j), expected)
    for j in (1, 199):
        idx = m._indices(2243, j)
        shifted = np.take_along_axis(noise, idx[:, :, None], axis=1)
        offsets = np.random.default_rng([2243, j]).integers(5, 46, 29)
        for i, offset in enumerate(offsets):
            np.testing.assert_equal(shifted[i], np.roll(noise[i], offset, axis=0))


def test_auc_and_decision_boundaries():
    y = np.tile([1, 0], 25)[None, :]
    p = np.tile([1., .5, .5, .25, .0], 10)[None, :]
    pairs = p[y == 1][:, None] - p[y == 0]
    expected = (pairs > 0).mean() + .5*(pairs == 0).mean()
    assert m._auc(p, y)[0] == pytest.approx(expected)
    assert m._auc(y, y)[0] == 1.
    assert m._auc(p*0, y)[0] == .5
    assert m._null(np.array([1, 2, 3]), 2)["upper_tail"] == .75
    gain = dict(mean=.02, ci95=[.001, .05])
    null = dict(mean=0., upper_tail=.05)
    assert m._conditional_verdict(gain, null, True) == "PASS"
    assert m._conditional_verdict(gain, null, False) == "INVALID"
    assert m._conditional_verdict(gain, dict(null, mean=-.031), True) == "INVALID"
    assert m._conditional_verdict(gain, dict(null, mean=.001), True) == "FAIL"
    assert m._conditional_verdict(gain, dict(null, upper_tail=.051), True) == "FAIL"
    assert m._conditional_verdict(dict(gain, ci95=[0., .05]), null, True) == "FAIL"
    assert m._conditional_verdict(None, None, True) is None
    diffs = dict.fromkeys(("chance", "dwell", "A", m.BASE, "shifted"), gain)
    assert m._screens(diffs, null, True) == dict(verdict="PASS", robustness="PASS")
    assert m._screens(diffs, dict(null, upper_tail=.06), True)["robustness"] == "FAIL"
    assert m._screens(diffs, null, False)["verdict"] == "INVALID"
    assert m._screens(dict(diffs, dwell=None), null, True)["verdict"] is None
    assert m._screens(dict(diffs, dwell=dict(ci95=[0, .1])), null, True)["verdict"] == "FAIL"


def test_control_refits_in_each_role(monkeypatch):
    monkeypatch.setattr(m, "LABEL_DRAWS", 1)
    monkeypatch.setattr(m, "RESIDUAL_DRAWS", 1)
    a, e, d, r, y = generated()
    x, _ = m._features(a, e, d, r)
    pristine = x[m.FULL].copy()
    _, _, labels, shifted = m._predict(x, y)
    np.testing.assert_equal(x[m.FULL], pristine)
    rng = np.random.default_rng([2242, 1])
    perm = np.stack([rng.permutation(row) for row in y])
    offsets = np.random.default_rng([2243, 1]).integers(5, 46, size=29)
    for fold in list(m._folds())[::14]:
        fit, _, test = fold
        for arm in (m.MAIN, m.FULL):
            np.testing.assert_equal(labels[arm][0, test], m._score(x[arm], perm, fold)[0])
        fitted, residual = m._residuals(x[m.BASE], pristine[:, :, 22:], fit)
        rolled = np.stack([np.roll(row, k, axis=0) for row, k in zip(residual, offsets, strict=True)])
        expected = np.concatenate([x[m.BASE], fitted+rolled], axis=2)
        np.testing.assert_equal(shifted[0, test], m._score(expected, y, fold)[0])


def test_top_three_raw_dwell_paired_bootstrap_and_shift():
    rng = np.random.default_rng(7)
    _, _, dwell, _, y = generated()
    y[4] = 0
    valid = np.arange(29) != 4
    p = {k: rng.random(y.shape).round(1) for k in m.MODELS}
    veto = {k: rng.random(y.shape) < .25 for k in m.MODELS}
    veto[m.MAIN][0] = True
    dwell[1] = 0
    draws = np.random.default_rng(2241).integers(0, 28, (10000, 28))
    selection = m._selection(p, veto, dwell, y, valid, draws, True)
    assert selection["budget"] == 3
    assert selection["coverage"]["chance"]["mean"] == pytest.approx(.06)
    tie = [np.random.default_rng([2310, i]).permutation(50) for i in range(29)]

    def frac(i, ids):
        return y[i, ids[:3]].sum()/y[i].sum()

    def detector(i, offset):
        q = np.roll(p[m.MAIN][i], offset)
        v = np.roll(veto[m.MAIN][i], offset)
        return frac(i, sorted(tie[i], key=lambda j: 1 if v[j] else -q[j]))

    ids = np.flatnonzero(valid)
    actual = np.array([detector(i, 0) for i in ids])
    raw = np.array([frac(i, sorted(tie[i], key=lambda j: -dwell[i, j])) for i in ids])
    shifts = []
    for j in range(1, 101):
        offset = np.random.default_rng([2311, j]).integers(5, 46, 29)
        shifts.append([detector(i, offset[i]) for i in ids])
    shifts = np.array(shifts)
    assert selection["shift"]["upper_tail"] == (1+(shifts.mean(1) >= actual.mean()).sum())/101
    assert selection["coverage"][m.MAIN]["mean"] == pytest.approx(actual.mean())
    for name, reference in [("dwell", raw), ("shifted", shifts.mean(0)),
                            ("random", np.array([frac(i, tie[i]) for i in ids])),
                            ("uniform", np.array([frac(i, [8, 25, 41]) for i in ids]))]:
        got = selection["detector_minus_pp"][name]
        diff = 100*(actual-reference)
        assert got["mean"] == pytest.approx(diff.mean())
        np.testing.assert_allclose(got["ci95"], np.percentile(diff[draws].mean(1), [2.5, 97.5]))


def test_sparse_complements_and_dependent_outputs():
    _, _, dwell, _, y = generated()
    valid = np.ones(29, bool)
    chosen = np.zeros_like(y, bool)
    chosen[:, :3] = True
    truth = chosen.copy()
    truth[:, 2] = False
    truth[:4, 3:8] = True
    assert not m._supported(chosen, truth)
    assert not m._supported(np.stack([chosen]*100), truth)
    truth[4, 3:8] = True
    assert m._supported(chosen, truth)
    assert not m._disclose(np.arange(29) < 4, {"other": np.zeros(29)})
    assert m._disclose(np.arange(29) < 5, {"other": np.zeros(29)})
    rng = np.random.default_rng(2313)
    p = {k: rng.random(y.shape) for k in m.MODELS}
    veto = {k: np.zeros_like(y, bool) for k in m.MODELS}
    p[m.MAIN] = y.astype(float)
    draws = rng.integers(0, 29, (80, 29))
    result = m._selection(p, veto, dwell, y, valid, draws, True)
    assert result["coverage"][m.MAIN] is result["shift"] is result["coverage"]["shifted"] is None
    assert all(v is None for v in result["detector_minus_pp"].values())
    assert result["verdict"] is result["robustness"] is None
    p[m.FULL] = p[m.BASE].copy()
    p[m.FULL][0] = y[0]
    shams = {k: rng.random((2, 29, 50)) for k in (m.FULL, m.MAIN)}
    res = m._conditional(p, shams, shams[m.FULL], y, valid, draws)
    assert res["auc"][m.FULL] is res["label_shuffle"][m.FULL] is None
    assert res["gain"] is res["residual_shift"] is res["verdict"] is None


def test_evaluate_generated_only(monkeypatch):
    assert (m.LABEL_DRAWS, m.RESIDUAL_DRAWS, m.RANK_DRAWS) == (99, 199, 100)
    monkeypatch.setattr(m, "LABEL_DRAWS", 2)
    monkeypatch.setattr(m, "RESIDUAL_DRAWS", 3)
    a, e, d, r, y = generated()
    y[0] = 0
    result = m.evaluate(a, e, d, r, y)
    assert (result["people"], result["eligible"], result["items_per_person"]) == (29, 28, 50)
    assert result["bootstrap_draws"] == 10000
    c = result["conditional"]
    assert c["residual_shift"]["draws"] == 3
    assert c["label_shuffle"][m.MAIN]["draws"] == 2
    assert result["selection"]["shift"]["draws"] == 100
    blocks, _ = m._features(a, e, d, r)
    gains = np.zeros(29)
    for fold in m._folds():
        i = fold[2]
        if not i:
            continue
        auc = {}
        for arm in (m.FULL, m.BASE):
            q = m._score(blocks[arm], y, fold)[0]
            pairs = q[y[i] == 1][:, None] - q[y[i] == 0]
            auc[arm] = (pairs > 0).mean() + .5*(pairs == 0).mean()
        gains[i] = auc[m.FULL]-auc[m.BASE]
    draws = np.random.default_rng(2241).integers(1, 29, (10000, 28))
    assert c["gain"]["mean"] == pytest.approx(gains[1:].mean())
    np.testing.assert_allclose(c["gain"]["ci95"], np.quantile(gains[draws].mean(1), [.025, .975]))

    def group_only(item):
        if isinstance(item, dict):
            for k, v in item.items():
                assert k not in {"person", "id", "prediction", "labels", "weights", "path"}
                group_only(v)
        elif isinstance(item, list):
            assert len(item) == 2 and all(isinstance(v, float) for v in item)

    group_only(json.loads(json.dumps(result, allow_nan=False)))
