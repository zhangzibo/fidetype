"""Group-only, chronological Search replay. See analysis-plan.md."""
import numpy as np
from scipy.stats import rankdata

from fidetype.ghost.detectors.mattered import MatteredDetector


N, T, K = 29, 50, 3
LABEL_DRAWS, RESIDUAL_DRAWS, RANK_DRAWS = 99, 199, 100
MAIN, BASE, FULL = "A+E", "A+B", "A+B+E"
MODELS = (BASE, FULL, MAIN, "A", "B")


def _require(ok):
    if not ok:
        raise ValueError("invalid search analysis inputs or computation")


def _array(x, shape, timeout=False):
    x = np.asarray(x)
    _require(x.shape == shape and x.dtype.kind in "biuf")
    x = x.astype(np.float64, copy=False)
    _require(not np.isinf(x).any() and (timeout or np.isfinite(x).all()))
    return x


def _normalize(x):
    z = (x - x.mean(1, keepdims=True)) / (x.std(1, keepdims=True) + 1e-9)
    _require(np.isfinite(z).all())
    return z


def _features(A, E, dwell, rt):
    a = _normalize(_array(A, (N, T, 18)))
    e = _normalize(_array(E, (N, T, 224)))
    dwell = _array(dwell, (N, T))
    rt = _array(rt, (N, T), timeout=True)
    missing = np.isnan(rt)
    _require((dwell >= 0).all() and (rt[~missing] >= 0).all() and not missing.all(1).any())
    filled = np.where(missing, np.nanmedian(rt, axis=1, keepdims=True), rt)
    position = np.broadcast_to(np.arange(1, T+1), (N, T))
    b = _normalize(np.stack((dwell, filled, missing, position), axis=2))
    ab = np.concatenate((a, b), axis=2)
    return {BASE: ab, FULL: np.concatenate((ab, e), axis=2),
            MAIN: np.concatenate((a, e), axis=2), "A": a, "B": b}, dwell


def _folds():
    roster = np.arange(N)
    circle = np.random.default_rng(2240).permutation(N)
    for j, test in enumerate(circle):
        cal = np.sort(circle[(j + np.arange(1, 6)) % N])
        fit = roster[(roster != test) & ~np.isin(roster, cal)]
        yield fit, cal, test


def _score(x, y, fold):
    fit, cal, test = fold
    model = MatteredDetector(needs_baseline=False)
    model.fit_features(x[fit].reshape(-1, x.shape[2]), y[fit].ravel())
    model.calibrate_features(x[cal].reshape(-1, x.shape[2]), y[cal].ravel())
    _require(all(np.isfinite(z).all() for z in (model.mu, model.sd, model.w, model.b,
                                                model.platt, model.tau, model.delta)))
    p = model.proba_features(x[test])
    _require(p.shape == (T,) and ((p >= 0) & (p <= 1)).all())
    return p, model.abstains(p)


def _residuals(ab, e, fit):
    design = np.concatenate((np.ones((N, T, 1)), ab), axis=2)
    coef = np.linalg.lstsq(design[fit].reshape(-1, design.shape[2]),
                           e[fit].reshape(-1, e.shape[2]), rcond=None)[0]
    fitted = design @ coef
    _require(np.isfinite(fitted).all())
    return fitted, e - fitted


def _shuffled(y, j):
    rng = np.random.default_rng([2242, j])
    return np.stack([rng.permutation(row) for row in y])


def _indices(seed, j):
    offsets = np.random.default_rng([seed, j]).integers(5, 46, size=(N, 1))
    return (np.arange(T) - offsets) % T


def _predict(blocks, y):
    p = {arm: np.full((N, T), np.nan) for arm in MODELS}
    veto = {arm: np.zeros((N, T), bool) for arm in MODELS}
    shuffled = {arm: np.full((LABEL_DRAWS, N, T), np.nan) for arm in (FULL, MAIN)}
    shifted = np.full((RESIDUAL_DRAWS, N, T), np.nan)
    labels = [_shuffled(y, j) for j in range(1, LABEL_DRAWS+1)]
    indices = [_indices(2243, j) for j in range(1, RESIDUAL_DRAWS+1)]
    for fold in _folds():
        fit, cal, test = fold
        _require(all(np.unique(y[ids]).size == 2 for ids in (fit, cal)))
        for arm in MODELS:
            p[arm][test], veto[arm][test] = _score(blocks[arm], y, fold)
        for arm in shuffled:
            for j, lab in enumerate(labels):
                shuffled[arm][j, test] = _score(blocks[arm], lab, fold)[0]
        ab = blocks[BASE]
        fitted, residual = _residuals(ab, blocks[FULL][:, :, ab.shape[2]:], fit)
        x = blocks[FULL].copy()
        for j, idx in enumerate(indices):
            x[:, :, ab.shape[2]:] = fitted + np.take_along_axis(residual, idx[:, :, None], axis=1)
            shifted[j, test] = _score(x, y, fold)[0]
    _require(all(np.isfinite(v).all() for v in (*p.values(), *shuffled.values(), shifted)))
    return p, veto, shuffled, shifted


def _auc(p, y):
    """Final axes are people and items. Any leading axis indexes controls."""
    pos = y.sum(-1)
    _require(np.all((pos > 0) & (pos < T)))
    ranks = rankdata(p, axis=-1, method="average")
    return ((ranks*y).sum(-1) - pos*(pos+1)/2) / (pos*(T-pos))


def _estimate(v, draws):
    _require(np.isfinite(v).all())
    samples = v[draws].mean(1)
    return dict(mean=float(v.mean()), ci95=np.quantile(samples, [.025, .975]).tolist())


def _null(draws, observed):
    _require(np.isfinite(draws).all() and np.isfinite(observed))
    hits = int((draws >= observed).sum())
    return dict(draws=len(draws), mean=float(draws.mean()),
                range95=np.quantile(draws, [.025, .975]).tolist(),
                at_least_observed=hits, upper_tail=(1+hits)/(1+len(draws)))


def _disclose(values, released):
    # Subtraction of two otherwise safe averages can isolate one contribution.
    return all(not 0 < np.count_nonzero(np.abs(values-other) > 1e-12) < 5
               for other in released.values())


def _conditional_verdict(delta, control, valid):
    if delta is None or control is None:
        return None
    if not valid or not -.03 <= control["mean"] <= .02:
        return "INVALID"
    ok = (delta["mean"] >= .02 and delta["ci95"][0] > 0 and
          delta["mean"] - control["mean"] >= .02 and control["upper_tail"] <= .05)
    return "PASS" if ok else "FAIL"


def _conditional(p, shuffled, shifted, y, valid, draws):
    truth = y[valid]
    released, scores = {}, {}
    for arm in MODELS:
        v = _auc(p[arm][valid], truth)
        scores[arm] = None
        if _disclose(v, released):
            released[arm] = v
            scores[arm] = _estimate(v, draws)
    label_gate, labels = True, {}
    for arm, predictions in shuffled.items():
        null = _auc(predictions[:, valid], truth).mean(1)
        label_gate &= bool(.45 <= null.mean() <= .55)
        labels[arm] = _null(null, scores[arm]["mean"]) if arm in released else None
    delta = control = None
    if FULL in released:
        delta = _estimate(released[FULL] - released[BASE], draws)
        null = (_auc(shifted[:, valid], truth) - released[BASE]).mean(1)
        control = _null(null, delta["mean"])
        control["observed_minus_mean"] = delta["mean"] - control["mean"]
    return dict(auc=scores, gain=delta, residual_shift=control, label_shuffle=labels,
                label_gate=label_gate, verdict=_conditional_verdict(delta, control, label_gate))


def _select(p, veto, order):
    key = np.take_along_axis(np.where(veto, np.inf, -p), order, axis=1)
    which = np.argsort(key, axis=1, kind="stable")[:, :K]
    picks = np.take_along_axis(order, which, axis=1)
    return _mask(picks)


def _mask(picks):
    selected = np.zeros((N, T), bool)
    np.put_along_axis(selected, picks, True, axis=1)
    _require(np.all(selected.sum(1) == K))
    return selected


def _supported(selected, truth):
    # For controls a row can be selected in one draw and unselected in another.
    for group in (selected, ~selected):
        distinct = group.any(0) if group.ndim == 3 else group
        for outcome in (truth, ~truth):
            cell = distinct & outcome
            if cell.sum() < 10 or cell.any(1).sum() < 5:
                return False
    return True


def _screens(diffs, shift, label_gate):
    def verdict(keys, require_shift):
        if any(diffs[k] is None for k in keys) or (require_shift and shift is None):
            return None
        if not label_gate:
            return "INVALID"
        ok = all(diffs[k]["ci95"][0] > 0 for k in keys)
        if require_shift:
            ok &= shift["upper_tail"] <= .05
        return "PASS" if ok else "FAIL"

    primary = ("chance", "dwell")
    return dict(verdict=verdict(primary, False),
                robustness=verdict((*primary, "A", BASE, "shifted"), True))


def _selection(p, veto, dwell, y, valid, draws, label_gate):
    order = np.stack([np.random.default_rng([2310, i]).permutation(T) for i in range(N)])
    masks = {MAIN: _select(p[MAIN], veto[MAIN], order),
             "dwell": _select(dwell, False, order)}
    for arm in ("A", BASE, "B", FULL):
        masks[arm] = _select(p[arm], veto[arm], order)
    masks["random"] = _mask(order[:, :K])
    masks["uniform"] = _mask(np.tile([8, 25, 41], (N, 1)))
    rolled = []
    for j in range(1, RANK_DRAWS+1):
        idx = _indices(2311, j)
        q = np.take_along_axis(p[MAIN], idx, axis=1)
        v = np.take_along_axis(veto[MAIN], idx, axis=1)
        rolled.append(_select(q, v, order))
    masks["shifted"] = np.stack(rolled)

    truth = y[valid].astype(bool)
    count = truth.sum(1)
    released = {"chance": np.full(len(count), K/T)}
    coverage = {"chance": _estimate(released["chance"], draws)}
    shift = None
    for arm, mask in masks.items():
        coverage[arm] = None
        chosen = mask[..., valid, :]
        if not _supported(chosen, truth):
            continue
        cov = (chosen & truth).sum(-1) / count
        if arm == "shifted":
            if MAIN not in released:
                continue
            group_draws = cov.mean(1)
            cov = cov.mean(0)
        if _disclose(cov, released):
            released[arm] = cov
            coverage[arm] = _estimate(cov, draws)
            if arm == "shifted":
                shift = _null(group_draws, released[MAIN].mean())
    diffs = {arm: _estimate(100*(released[MAIN]-released[arm]), draws)
             if MAIN in released and arm in released else None
             for arm in coverage if arm != MAIN}
    return dict(budget=K, coverage=coverage, detector_minus_pp=diffs, shift=shift,
                **_screens(diffs, shift, label_gate))


def evaluate(A, E, dwell, rt, y):
    """Return aggregate held-person results for aligned Search targets only."""
    blocks, dwell = _features(A, E, dwell, rt)
    y = _array(y, (N, T))
    _require(np.isin(y, [0, 1]).all())
    y = y.astype(int)
    valid = (y.sum(1) > 0) & (y.sum(1) < T)
    n = int(valid.sum())
    _require(n >= 20)
    p, veto, shuffled, shifted = _predict(blocks, y)
    draws = np.random.default_rng(2241).integers(0, n, (10000, n))
    conditional = _conditional(p, shuffled, shifted, y, valid, draws)
    selection = _selection(p, veto, dwell, y, valid, draws, conditional["label_gate"])
    return dict(people=N, items_per_person=T, eligible=n, bootstrap_draws=len(draws),
                conditional=conditional, selection=selection)
