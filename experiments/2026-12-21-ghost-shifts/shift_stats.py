"""Opportunity-weighted residual decomposition and fixed-membership references."""
from typing import NamedTuple

import numpy as np


def require(condition):
    if not condition:
        raise ValueError("study check failed")


def same(a, b):
    require(np.array_equal(a, b))


def near(a, b, tol=1e-8):
    require(np.shape(a) == np.shape(b) and np.all(np.abs(np.asarray(a) - b) <= tol))


class Rows(NamedTuple):
    p: np.ndarray
    y: np.ndarray
    abstain: np.ndarray
    person: np.ndarray
    visit: np.ndarray | None = None

    def __repr__(self):
        return "<private scores>"


def validate(rows):
    p, y, ab, person, visit = rows
    require(p.ndim == 1 and p.size and p.dtype.kind == "f" and ((0 <= p) & (p <= 1)).all())
    for a in (y, ab):
        require(a.shape == p.shape and a.dtype.kind in "biu" and np.isin(a, [0, 1]).all())
    require(person.shape == p.shape and person.dtype.kind in "iu")
    if visit is not None:
        require(visit.shape == p.shape and visit.dtype.kind in "iu")
        require(all(np.unique(visit[person == i]).size == 2 for i in np.unique(person)))
    return rows._replace(p=p.astype(float, copy=False))


def bins(p):
    return np.searchsorted(np.arange(1, 10) / 10, p, side="right")


def ece(p, y, index):
    return float(np.abs(np.bincount(index, weights=y - p)).sum() / len(p))


def partition(parent, key):
    # The inverse indices retain original row order, cells sort by parent then key.
    cells, slot, n = np.unique(np.column_stack((parent, key)), axis=0,
                               return_inverse=True, return_counts=True)
    split = np.bincount(cells[:, 0]) >= 2
    return slot.ravel(), n, [np.flatnonzero(parent == k) for k in np.flatnonzero(split)]


def q(r, slot, n):
    sums = np.bincount(slot, weights=r)
    return float(np.sum(sums * sums / n) / len(r))


def permute(r, groups, rng):
    shuffled = r.copy()
    for ix in groups:
        shuffled[ix] = rng.permutation(r[ix])
    return shuffled


def reference(draws, value):
    mean = float(draws.mean())
    return dict(mean=mean, range95=np.quantile(draws, [.025, .975]).tolist(),
                excess=value - mean, upper_tail=(1 + int((draws >= value).sum())) / (len(draws) + 1))


def support(person, groups):
    if not groups:
        return 0.0
    covered = np.zeros(len(person), bool)
    covered[np.concatenate(groups)] = True
    for subset in (covered, ~covered):
        if subset.any() and (subset.sum() < 10 or np.unique(person[subset]).size < 5):
            return None
    return float(covered.mean())


def _components(rows, arm, draws):
    """Compute the full decomposition in memory. Only diagnose prepares a report."""
    p, y, _, person, visit = rows
    r = y - p
    b = bins(p)
    levels = [("map_shape", b), ("person" if visit is not None else "unresolved", person)]
    if visit is not None:
        levels.append(("session", visit))
    parts = []
    parent = np.zeros(len(p), int)
    for _, key in levels:
        parts.append(partition(parent, key))
        parent = parts[-1][0]

    def stream(level):
        return np.random.default_rng(np.random.SeedSequence([20261221, arm, level]))

    def terms(residual):
        cumulative = [float(residual.mean() ** 2)]
        cumulative.extend(q(residual, slot, n) for slot, n, _ in parts)
        increments = np.diff(cumulative, prepend=0.)
        require(increments.min() >= -1e-12)
        increments = np.maximum(increments, 0.)
        near(increments.sum(), cumulative[-1], 1e-12)
        return increments * 10000, cumulative

    observed, cumulative = terms(r)
    rng = stream(4)
    simulated = np.array([terms((rng.random(len(p)) < p) - p)[0] for _ in range(draws)])
    detail = dict(offset=dict(value=float(observed[0]), bernoulli=reference(simulated[:, 0], observed[0])),
                  person=None, session=None, unresolved=None)
    for i, ((name, _), (slot, n, groups)) in enumerate(zip(levels, parts, strict=True), 1):
        item = detail[name] = dict(cells=len(n), supported_fraction=support(person, groups), value=None)
        if not groups:
            item["status"] = "unsupported"
            continue
        rng = stream(i)
        # Randomization leaves each parent sum invariant.
        null = np.array([max(0., q(permute(r, groups, rng), slot, n) - cumulative[i - 1])
                         for _ in range(draws)]) * 10000
        value = float(observed[i])
        item.update(value=value, matched=reference(null, value),
                    bernoulli=reference(simulated[:, i], value))
    return detail, cumulative[-1] * 10000


def diagnose(rows, arm, draws=999):
    rows = validate(rows)
    p, y, ab, person, visit = rows
    people = len(np.unique(person))
    require(people >= 5 and len(p) >= 10)
    detail, total = _components(rows, arm, draws)
    r = y - p
    brier = float((r * r).mean())
    # A reference mean and excess also reconstruct the observed increment.
    # Hide child counts downstream, which can repeat a hidden parent's count.
    for name in ("map_shape", "person", "unresolved", "session"):
        item = detail[name]
        if item is None:
            continue
        if item["supported_fraction"] is None:
            detail[name] = dict(status="suppressed", cells=None, supported_fraction=None, value=None)
            # Brier equals the total when residuals are constant in each finest
            # cell. Always mask both to avoid signalling when this holds.
            total = brier = None
        elif total is None:
            item["cells"] = None
    return dict(rows=len(p), people=people, visits_per_person=1 if visit is None else 2,
                prevalence=float(y.mean()), mean_p=float(p.mean()), abstention=float(ab.mean()),
                signed_bias_pp=float(r.mean() * 100), brier=brier,
                ece_pp=100 * ece(p, y, bins(p)), terms_pp2=detail, total_pp2=total)
