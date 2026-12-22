"""Online personal baselines. Inputs are the previous runner and its in-memory arrays."""

import numpy as np
from scipy.stats import rankdata

from fidetype.ghost.detectors.mattered import MatteredDetector


PRIMARY = "fixed60"
ROLES = {
    "fixed15": "exploratory", "fixed30": "exploratory", PRIMARY: "primary",
    "expanding": "comparison", "rolling60": "comparison", "none": "comparison",
    "offline120": "offline diagnostic", "A_fixed60": "artefact control",
}
N_NULL = 999
NULL_SEED = 225


def _silent_order(D):
    """Validate the supplied order. Sorting a damaged chronology would hide an error."""
    person = D["person"]
    if any(D[k].shape != (len(person),) for k in
           ("person", "lab", "block", "trial", "cond", "onset_ok", "ok")):
        raise ValueError("misaligned row columns")
    if not np.array_equal(np.unique(person), np.arange(1, 39)):
        raise ValueError("expected 38 people matching the registered splits")
    if not np.isin(D["cond"], (0, 1)).all():
        raise ValueError("unknown condition")
    groups = [np.flatnonzero((person == p) & (D["cond"] == 0)) for p in range(1, 39)]
    if any(len(g) != 120 for g in groups):
        raise ValueError("expected exactly 120 silent rows per person")
    order = np.stack(groups)
    block, trial = D["block"][order], D["trial"][order]
    if (not np.isin(block, np.arange(1, 5)).all()
            or not np.isin(trial, np.arange(1, 61)).all()
            or not (np.diff(60 * block.astype(int) + trial.astype(int), axis=1) > 0).all()):
        raise ValueError("silent rows out of chronological block/trial order")
    if D["onset_ok"].shape != person.shape or not (D["onset_ok"] == 1).all():
        raise ValueError("study onset does not match sample index")
    if not (D["ok"][order] == 1).all():
        raise ValueError("invalid silent features")
    for key, width in (("A", 18), ("E", 224)):
        features = D[key]
        if features.shape != (len(person), width):
            raise ValueError(f"invalid {key} feature shape")
        if not np.isfinite(features[order]).all():
            raise ValueError(f"nonfinite silent {key} features")
    return order


def _moments(raw, mode):
    """Person by silent rank by feature. Only offline120 can look ahead."""
    if mode == "none":
        return None
    if mode in ("expanding", "rolling60"):
        windows = [raw[:, 0 if mode == "expanding" else stop - 60:stop]
                   for stop in range(60, 120)]
        return (np.stack([w.mean(axis=1) for w in windows], axis=1),
                np.stack([w.std(axis=1, ddof=0) for w in windows], axis=1))
    stop = {"fixed15": 15, "fixed30": 30, "fixed60": 60, "offline120": 120}[mode]
    window = raw[:, :stop]
    return window.mean(axis=1, keepdims=True), window.std(axis=1, ddof=0, keepdims=True)


def _predict(old, D, order, raw, y, scored):
    """Transform every split with the same personal rule and the fold's fit-only floor."""
    person = D["person"]
    folds = []
    visits = np.zeros(len(person), dtype=int)
    if len(old.SPLITS) != 8:
        raise ValueError("expected eight splits")
    for test, calibration, training in old.SPLITS:
        if len(calibration) != 7 or not np.array_equal(
                np.sort(np.concatenate((test, calibration, training))), np.arange(1, 39)):
            raise ValueError("invalid split membership")
        masks = [np.isin(person, group) for group in (training, calibration, test)]
        fit, cal, pred = (mask & scored for mask in masks)
        visits[pred] += 1
        population = raw[np.isin(person[order[:, 0]], training)]
        sd = population.reshape(-1, raw.shape[-1]).std(axis=0, ddof=0)
        folds.append((fit, cal, pred, sd))
    if not np.array_equal(visits, scored):
        raise ValueError("each scored row must be tested exactly once")

    predictions = {}
    for name in ROLES:
        values = raw[:, :, :D["A"].shape[1]] if name == "A_fixed60" else raw
        moments = _moments(values, PRIMARY if name == "A_fixed60" else name)
        probabilities = np.full(len(person), np.nan)
        abstain = np.zeros(len(person), dtype=bool)
        thresholds = np.full(len(person), np.nan)
        X = np.zeros((len(person), values.shape[-1]))
        for fit, cal, pred, sd in folds:
            if not pred.any():
                continue
            suffix = values[:, 60:]
            if moments is not None:
                suffix = MatteredDetector.apply_baseline(suffix, *moments, sd[:values.shape[-1]])
            X[order[:, 60:]] = suffix
            if not np.isfinite(suffix).all():
                raise ValueError("nonfinite transformed features")
            p, ab, tau, _ = old.fit_predict(X, y, fit, cal, pred)
            probabilities[pred], abstain[pred], thresholds[pred] = p, ab, tau
        if not (np.isfinite(probabilities[scored]).all() and np.isfinite(thresholds[scored]).all()):
            raise ValueError("nonfinite test predictions")
        predictions[name] = probabilities, abstain, thresholds
    return predictions


def _label_null(person, block, y, p, eligible, observed):
    """Fixed scores. Shuffle within each person and original block, including ineligible people."""
    groups = []
    for q in np.unique(person):
        for b in np.unique(block[person == q]):
            groups.append(np.flatnonzero((person == q) & (block == b)))
    rng = np.random.default_rng(NULL_SEED)
    shuffled = np.empty((N_NULL, len(y)), dtype=np.int8)
    for replicate in shuffled:
        for g in groups:
            replicate[g] = rng.permutation(y[g])

    # The ranks and both class counts are invariant under these permutations.
    # Use the same average-tie rank sum as the original runner's auc().
    aucs = []
    for q in eligible:
        m = person == q
        n1, n0 = int(y[m].sum()), int((y[m] == 0).sum())
        rank_sum = shuffled[:, m] @ rankdata(p[m])
        aucs.append((rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0))
    means = np.stack(aucs, axis=1).mean(axis=1)
    return {"replicates": N_NULL, "seed": NULL_SEED, "mean_auc": float(means.mean()),
            "p_ge": float((1 + np.count_nonzero(means >= observed)) / (N_NULL + 1))}


def _gate(n, lower, ece):
    checks = {"eligible": n >= 20, "auc": lower is not None and lower > 0.50,
              "ece": ece is not None and ece <= 0.10}
    return {**checks, "pass": all(checks.values())}


def _finite(value):
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_finite(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    return None if isinstance(value, float) and not np.isfinite(value) else value


def analyse(old, D):
    """Return only aggregates. No I/O, fitted parameters or individual predictions."""
    order = _silent_order(D)
    suffix = order[:, 60:]
    if not np.isin(D["lab"][suffix], (old.R, old.F, old.K, old.NA)).all():
        raise ValueError("unexpected silent suffix response code")
    scored = np.zeros(len(D["person"]), dtype=bool)
    scored[suffix] = np.isin(D["lab"][suffix], (old.R, old.F))
    y = np.zeros(len(scored), dtype=int)
    y[scored] = D["lab"][scored] == old.R
    eligible = old.eligible(D, scored, y, min_n=5)
    n = len(eligible)
    if not n:
        raise ValueError("undefined primary AUC: no eligible people")
    idx = old.boot_idx(n)
    if idx.shape != (10_000, n):
        raise ValueError("expected 10,000 bootstrap resamples")
    raw = np.concatenate([D[k][order] for k in ("A", "E")], axis=2).astype(float, copy=False)
    predictions = _predict(old, D, order, raw, y, scored)
    models, aucs, gains = {}, {}, {}
    for name, (p, ab, tau) in predictions.items():
        values = old.person_aucs(D, p, y, scored, eligible)
        aucs[name] = values
        metrics = old.calib_stats(p[scored], y[scored], ab[scored], tau[scored])
        models[name] = {"features": "A" if name == "A_fixed60" else "A+E", "role": ROLES[name],
                        "mean_auc": float(values.mean()), "ci95": old.ci(values, idx), **metrics}
    for name, values in aucs.items():
        if name == PRIMARY:
            continue
        diff = values - aucs[PRIMARY]
        gains[name] = {"model": name, "base": PRIMARY, "delta": float(diff.mean()), "ci95": old.ci(diff, idx)}

    primary = models[PRIMARY]
    required = (primary["mean_auc"], *primary["ci95"], primary["ece"], primary["brier"],
                primary["abstain_rate"])
    if any(v is None or not np.isfinite(v) for v in required):
        raise ValueError("undefined primary estimates")
    gate = _gate(n, primary["ci95"][0], primary["ece"])
    null = _label_null(D["person"][scored], D["block"][scored], y[scored],
                       predictions[PRIMARY][0][scored], eligible, primary["mean_auc"])
    return _finite({"n_people": len(order), "n_eligible": n, "n_scored": int(scored.sum()),
                    "n_remember": int(y[scored].sum()), "n_forgotten": int((y[scored] == 0).sum()),
                    "primary": PRIMARY, "models": models, "gains": gains, "gate": gate,
                    "label_null": null})
