"""Aggregate, participant-held-out scoring for the frozen Go forecast."""

import numpy as np
from scipy.stats import rankdata

# Use the reliability table's privacy floor for other published cells too.
_MIN_PEOPLE = 5


def _folds(names):
    strata = np.array([name.removeprefix("sub-")[:1] for name in names])
    rng = np.random.default_rng(321)
    fold = np.empty(len(names), dtype=int)
    if len(names) != 56 or any(sum(strata == p) != 28 for p in "PT"):
        raise ValueError("expected 28 people per prefix")
    for p in "PT":
        fold[rng.permutation(np.flatnonzero(strata == p))] = np.repeat(np.arange(7), 4)
    return strata, fold


def _mean(a):
    return float(a.mean()) if a.size else None


def _metrics(person, y, q, t, band):
    bins = np.searchsorted(np.arange(1, 10) / 10, q, side="right")
    error = 0.0
    table = []
    suppressed = False
    for k in range(10):
        mask = bins == k
        n = int(mask.sum())
        if not n:
            continue
        predicted, observed = float(q[mask].mean()), float(y[mask].mean())
        error += n * abs(predicted - observed)
        if n < 10 or np.unique(person[mask]).size < _MIN_PEOPLE:
            suppressed = True
        else:
            table.append(dict(bin=k, rows=n, mean_q=predicted, frequency=observed))
    # Also hide a populated safe bin so totals cannot reveal a lone small cell.
    if suppressed and table:
        table.remove(max(table, key=lambda row: row["rows"]))
    keep = np.abs(q - t) >= band
    correct = (q >= t) == y

    def kept_rate(label):
        mask = keep & (y == label)
        if np.unique(person[mask]).size < _MIN_PEOPLE:
            return None
        return _mean(correct[mask])

    return dict(
        brier=_mean((q - y) ** 2), ece=float(error / len(y)),
        reliability=table, bins_suppressed=suppressed,
        abstention=_mean(~keep), sensitivity=kept_rate(1), specificity=kept_rate(0),
    )


def _aucs(person, segments, y, scores):
    """Eligible rows only. Draw zero is the observed pairing, followed by 999 shifts."""
    new_person = person[1:] != person[:-1]
    edges = np.flatnonzero(np.r_[True, new_person | (segments[1:] != segments[:-1]), True])
    lengths = np.diff(edges)
    shifts = np.zeros((1000, len(lengths)), dtype=int)
    shifts[1:] = np.random.default_rng(323).integers(lengths, size=shifts[1:].shape)
    bounds = np.searchsorted(edges, np.flatnonzero(np.r_[True, new_person, True]))
    auc = np.empty((len(bounds) - 1, 1000, 2))
    for i, (a, b) in enumerate(zip(bounds[:-1], bounds[1:])):
        start, end = edges[a], edges[b]
        ranks = rankdata(scores[start:end], axis=0, method="average")
        positives = int(y[start:end].sum())
        sums = np.zeros((1000, 2))
        for j in range(a, b):
            left, right = edges[j:j + 2]
            # Precompute each possible positive np.roll once for both rank sums.
            pos = np.arange(lengths[j])
            rolled = y[left:right][(pos - pos[:, None]) % lengths[j]]
            sums += (rolled @ ranks[left - start:right - start])[shifts[:, j]]
        auc[i] = (sums - positives * (positives + 1) / 2) / (positives * (end - start - positives))
    means = auc.mean(axis=0)
    observed, null = means[0], means[1:]
    return auc[:, 0], null.mean(axis=0), (1 + (null >= observed).sum(axis=0)) / 1000


def _intervals(values, strata):
    rng = np.random.default_rng(322)
    draws = []
    for p in "PT":
        idx = np.flatnonzero(strata == p)
        if idx.size:
            draws.append(rng.choice(idx, size=(10000, idx.size), replace=True))
    means = values[np.concatenate(draws, axis=1)].mean(axis=1)
    return np.quantile(means, [0.025, 0.975], axis=0, method="linear").T.tolist()


def _screen(metrics):
    return (metrics["ci95"][0] > 0.50 and metrics["ece"] <= 0.10
            and metrics["temporal_tail"] <= 0.05)


def analyse(ids, segments, y, X, model):
    """Score sorted retained rows after data gates. The model owns fit-only scaling,
    logistic fitting, calibration and the calibration-derived abstention band.
    """
    n = len(ids)
    if (ids.shape != (n,) or segments.shape != (n,) or y.shape != (n,)
            or X.shape != (n, 92) or not np.isfinite(X).all()
            or not np.isin(y, [0, 1]).all() or (ids[1:] < ids[:-1]).any()
            or ((ids[1:] == ids[:-1]) & (segments[1:] < segments[:-1])).any()):
        raise ValueError("invalid retained rows or ordering")
    names, person, counts = np.unique(ids, return_inverse=True, return_counts=True)
    strata, folds = _folds(names)
    row_fold = folds[person]
    cases = np.bincount(person, weights=y)
    eligible = (cases >= 10) & (counts - cases >= 10)
    groups = strata[eligible]
    by_prefix = {p: int((groups == p).sum()) for p in "PT"}
    enough = len(groups) >= 36 and min(by_prefix.values()) >= 14
    result = dict(
        rows=n, prevalence=_mean(y), eligible=len(groups), eligible_by_prefix=by_prefix,
        eligibility_pass=enough, eye_pass=False, incremental_pass=False,
        status="scored" if enough else "insufficient_evidence",
    )
    splits = []
    threshold = np.empty(n)
    for k in range(7):
        test, cal = row_fold == k, row_fold == (k + 1) % 7
        fit = ~(test | cal)
        for role, mask in (("fit", fit), ("calibration", cal)):
            if np.unique(y[mask]).size < 2:
                result.update(status="insufficient_evidence", reason=f"single_class_{role}")
                return result
        threshold[test] = y[fit].mean()
        splits.append((fit, cal, test))
    result["brier_fit_prevalence"] = _mean((threshold - y) ** 2)

    scores = np.empty((n, 2))
    arms = ("E", "E+S")
    for j, (key, width) in enumerate(zip(arms, (28, 92))):
        band = np.empty(n)
        for fit, cal, test in splits:
            fitted = model.fit(X[fit, :width], y[fit], X[cal, :width], y[cal])
            q = np.asarray(fitted.probabilities(X[test, :width]), dtype=np.float64)
            if (q.shape != (int(test.sum()),) or not np.isfinite(q).all()
                    or (q < 0).any() or (q > 1).any()
                    or not (threshold[test] == fitted.threshold).all()
                    or not 0 <= fitted.abstain_band <= 1):
                raise ValueError("invalid model output")
            scores[test, j] = q
            band[test] = fitted.abstain_band
        result[key] = _metrics(person, y, scores[:, j], threshold, band)

    # Small-sample bootstrap endpoints can be individual AUCs or paired gains.
    if len(groups) < _MIN_PEOPLE:
        return result
    use = eligible[person]
    auc, null, tail = _aucs(person[use], segments[use], y[use], scores[use])
    values = np.column_stack((auc, auc[:, 1] - auc[:, 0]))
    # Withhold both prefix means to prevent subtraction from the pooled mean.
    small_prefix = any(0 < size < _MIN_PEOPLE for size in by_prefix.values())
    intervals = None if small_prefix else _intervals(values, groups)
    result["gain"] = {}
    for j, key in enumerate((*arms, "gain")):
        result[key]["mean_auc" if j < 2 else "mean"] = _mean(values[:, j])
        if intervals is not None:
            result[key]["ci95"] = intervals[j]
            result[key]["by_prefix"] = {p: _mean(values[groups == p, j]) for p in "PT"}
        if j < 2:
            result[key].update(temporal_mean_auc=float(null[j]), temporal_tail=float(tail[j]))
    result["eye_pass"] = enough and _screen(result["E"])
    result["incremental_pass"] = (
        enough and _screen(result["E+S"]) and result["gain"]["mean"] >= 0.02
        and result["gain"]["ci95"][0] > 0
    )
    return result
