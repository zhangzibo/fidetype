"""Parent reproduction, paired AUCs and aggregate conditional gain screens."""

from math import fsum

import numpy as np
from scipy.stats import rankdata

import scoring
from fidetype.ghost.detectors.attention import AttentionDetector


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _probabilities(q, n):
    _require(not np.ma.isMaskedArray(q), "masked predictions")
    q = np.asarray(q)
    _require(q.shape == (n,) and q.dtype.kind in "fiu" and np.isfinite(q).all()
             and (q >= 0).all() and (q <= 1).all(), "invalid predictions")
    return q


def _close(actual, reference):
    a, b = np.asarray(actual), np.asarray(reference)
    _require(a.shape == b.shape and b.dtype.kind in "fiu" and np.isfinite(b).all()
             and np.allclose(a, b, rtol=0, atol=1e-9), "parent reproduction failed")


def _auc_function(person, counts, positives, eligible, y):
    # Rank rows within people. Padding sorts after every real probability.
    use = eligible[person]
    sizes = counts[eligible]
    pos = positives[eligible]
    mask = np.arange(sizes.max()) < sizes[:, None]
    outcomes = np.zeros_like(mask)
    outcomes[mask] = y[use]
    offset = pos * (pos + 1) / 2
    pairs = pos * (sizes - pos)

    def auc(q):
        padded = np.full(mask.shape, np.inf)
        padded[mask] = _probabilities(q, len(use))[use]
        ranks = rankdata(padded, method="average", axis=1)
        return ((ranks * outcomes).sum(axis=1) - offset) / pairs

    return auc


def _mixture(mix):
    # Test the range before pooling. Pool raw counts separately for the decile table.
    lapses, rows = mix[..., 0], mix[..., 1]
    mixed = (20 * lapses >= rows) & (20 * lapses <= 19 * rows)
    share = (rows * mixed).sum(axis=(0, 2)) / rows.sum(axis=(0, 2))
    fractions = lapses.sum(axis=0) / rows.sum(axis=0)
    return {role: dict(mixed_row_share=float(share[i]), lapse_fraction_by_bin=fractions[i].tolist())
            for i, role in enumerate(("fit", "calibration", "test"))}, bool((share >= 0.4).all())


def _replay(ids, segments, y, X, folds, row_fold):
    """Audit each supplied fold against a fresh fit through the pinned parent."""
    calls = []

    class Replay:
        @staticmethod
        def fit(train, labels, cal, yc):
            arm, k = divmod(len(calls), 7)
            calls.append(k)
            fold = folds[k]
            test = np.flatnonzero(row_fold == k)
            _require(np.asarray(fold.test).dtype.kind in "iu" and np.array_equal(fold.test, test),
                     "held-out index mismatch")
            fitted = AttentionDetector.fit(train, labels, cal, yc)
            q = fitted.probabilities(X[test, :train.shape[1]])
            _close(q, _probabilities(fold.both if arm else fold.eye, len(test)))
            if not arm:
                mix = np.asarray(fold.mix)
                _require(mix.shape == (3, 10, 2) and mix.dtype.kind in "iu", "invalid mix")
                calibration = row_fold == (k + 1) % 7
                indices = (np.flatnonzero(~calibration & (row_fold != k)),
                           np.flatnonzero(calibration), test)
                roles = getattr(fold, "_roles", None)
                _require(roles is None or len(roles) == 3, "invalid role count")
                for role, (scores, targets) in enumerate(((fitted.probabilities(train), labels),
                                                         (fitted.probabilities(cal), yc),
                                                         (q, y[test]))):
                    bins = np.array_split(np.argsort(scores, kind="stable"), 10)
                    expected = [(targets[idx].sum(), len(idx)) for idx in bins]
                    _require(np.array_equal(mix[role], expected), "role bin mismatch")
                    if roles is not None:
                        actual = roles[role]
                        _require(np.array_equal(actual.x, X[indices[role]])
                                 and np.array_equal(actual.y, targets)
                                 and len(actual.bins) == 10
                                 and all(np.array_equal(a, b) for a, b in zip(actual.bins, bins)),
                                 "role rows or stable bins differ")
            return fitted

    report = scoring.analyse(ids, segments, y, X, Replay)
    _require(len(calls) == 14 and report["eligibility_pass"], "parent split or eligibility failure")
    return report


def verify(ids, segments, y, X, folds, old):
    """Stop on G0/G1 failure. Return aggregates and a private null scoring function."""
    _require(isinstance(old, dict) and isinstance(old.get("data_gate"), dict)
             and isinstance(old.get("analysis"), dict), "missing parent aggregate")
    data, parent = old["data_gate"], old["analysis"]
    _require(parent.get("status") == "scored"
             and all(isinstance(parent.get(k), dict) for k in ("E", "E+S", "gain")),
             "invalid parent result")
    _require(ids.ndim == 1 and ids.dtype.kind in "UO" and segments.shape == ids.shape
             and y.shape == ids.shape and X.shape == (len(ids), 92)
             and all(not np.ma.isMaskedArray(v) for v in (ids, segments, y, X))
             and len(folds) == 7, "invalid parent rows or folds")
    names, person, counts = np.unique(ids, return_inverse=True, return_counts=True)
    strata, split = scoring._folds(names)
    positives = np.bincount(person, weights=y)
    eligible = (positives >= 10) & (counts - positives >= 10)
    groups = strata[eligible]
    by_prefix = {p: int((groups == p).sum()) for p in "PT"}
    _require(data.get("pass") is True and data.get("recordings") == len(names)
             and data.get("kept") == len(ids) and data.get("retained_lapses") == y.sum()
             and parent.get("rows") == len(ids) and parent.get("eligibility_pass") is True
             and parent.get("eligible") == len(groups) and parent.get("eligible_by_prefix") == by_prefix
             and len(groups) >= 36 and min(by_prefix.values()) >= 14, "parent gates or counts failed")
    _close(y.mean(), parent.get("prevalence"))
    replay = _replay(ids, segments, y, X, folds, split[person])
    mix, g3 = _mixture(np.stack([f.mix for f in folds]).astype(np.int64))
    dropped = []
    for f in folds:
        _require(isinstance(f.dropped, (int, np.integer)) and not isinstance(f.dropped, bool)
                 and 0 <= f.dropped <= 64, "invalid drop count")
        dropped.append(int(f.dropped))
        for q in (f.er, f.residual):
            if f.dropped == 64:
                _require(q is None, "unexpected residual scores")
            else:
                _probabilities(q, len(f.test))

    auc = _auc_function(person, counts, positives, eligible, y)

    def arm(field):
        q = np.empty(len(y))
        for fold in folds:
            q[fold.test] = getattr(fold, field)
        return auc(q)

    eye, both = arm("eye"), arm("both")

    def summary(a, b, c):
        values = np.column_stack((a, b, c))
        intervals = scoring._intervals(values, groups)
        return [dict(mean=float(v.mean()), ci95=ci) for v, ci in zip(values.T, intervals)]

    e, es, gain = summary(eye, both, both - eye)
    for key, metric in (("E", e), ("E+S", es), ("gain", gain)):
        field = "mean" if key == "gain" else "mean_auc"
        for ref in (parent, replay):
            _close(metric["mean"], ref[key].get(field))
            _close(metric["ci95"], ref[key].get("ci95"))

    s2 = dict(available=64 not in dropped, dropped_by_fold=dropped)
    if s2["available"]:
        er, residual = arm("er"), arm("residual")
        s2["E+R"], s2["R"], s2["gain"] = summary(er, residual, er - eye)
    observed = dict(rows=len(ids), eligible=len(groups), eligible_by_prefix=by_prefix,
                    gain=gain, S2=s2, mix=mix, gates=dict(G0=True, G1=True, G3=g3))
    observed.update({"E": e, "E+S": es})

    def delta_fn(q):
        return float((auc(q) - eye).mean())

    return observed, delta_fn


def _null(draws, count, gain):
    values = np.asarray(draws)
    if (values.shape != (count,) or values.dtype.kind not in "fiu"
            or not np.isfinite(values).all() or (values < -1).any() or (values > 1).any()):
        return None
    mean = fsum(values) / count
    at_least = int((values >= gain).sum())
    return dict(count=count, mean=mean, max=float(values.max()), margin=gain - mean,
                percentiles95=np.quantile(values, [0.025, 0.975], method="linear").tolist(),
                at_least_observed=at_least, tail_fraction=(1 + at_least) / (1 + count))


def finish(observed, cp, s1):
    """Summarize complete draws without publishing any individual predictions."""
    gain = observed["gain"]["mean"]
    primary = _null(cp, 999, gain)
    control = _null(s1, 199, gain)
    gates = dict(observed["gates"], G2=primary is not None and abs(primary["mean"]) <= 0.02)
    checks = dict(conditional_tail=primary is not None and primary["tail_fraction"] <= 0.05,
                  conditional_margin=primary is not None and primary["margin"] >= 0.02,
                  practical_gain=gain >= 0.02, positive_lower=observed["gain"]["ci95"][0] > 0)
    valid = control is not None and all(gates[g] for g in ("G0", "G1", "G2", "G3"))
    verdict = "invalid" if not valid else ("pass" if all(checks.values()) else "fail")
    return dict(observed, CP=primary, S1=control, gates=gates, checks=checks, verdict=verdict)
