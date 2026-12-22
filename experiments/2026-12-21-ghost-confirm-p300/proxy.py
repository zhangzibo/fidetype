"""Offline selection statistics. Flash arrays use trial, occurrence, group order."""
import numpy as np
from scipy.stats import beta


def require(ok):
    if not ok:
        raise ValueError("invalid proxy inputs or counts")


def votes(p, abstain):
    require(p.shape == abstain.shape and abstain.dtype == bool and ((0 <= p) & (p <= 1)).all())
    return (p >= 0.5) & ~abstain


def resolve(vote, k):
    """Return a zero-based row-major cell or -1. No access to the target."""
    require(k in (1, 3, 7) and vote.shape[1:] == (7, 17) and vote.dtype == bool)
    qualify = vote[:, :k].sum(axis=1) >= (2 if k == 7 else 1)
    row, col = qualify[:, :9], qualify[:, 9:]
    unique = (row.sum(axis=1) == 1) & (col.sum(axis=1) == 1)
    return np.where(unique, row.argmax(axis=1) * 8 + col.argmax(axis=1), -1)


def elapsed(onset, rate, k):
    return (onset[:, :k].max(axis=(1, 2)) + 205 - onset.min(axis=(1, 2))) / rate


def interval(values, draws):
    require(np.isfinite(values).all())
    means = values[draws].mean(axis=1)
    return dict(mean=float(values.mean()), ci95=np.quantile(means, [0.025, 0.975]).tolist())


def counts(cell, target):
    require(cell.shape == target.shape == (468,) and ((cell >= -1) & (cell < 72)).all()
            and ((target >= 0) & (target < 72)).all())
    hit = cell == target
    wrong = (cell >= 0) & ~hit
    hard = wrong & ((cell // 8 == target // 8) | (cell % 8 == target % 8))
    return tuple(mask.reshape(13, 36).sum(axis=1) for mask in (hit, wrong, cell == -1, hard))


def summary(cell, target, draws):
    h, w, u, hard = counts(cell, target)
    require((h + w + u == 36).all() and (hard <= w).all())
    rates = dict(hit=h / 36, miss=(w + u) / 36, wrong=w / 36, withheld=u / 36,
                 coverage=(h + w) / 36, false_match=w / (71 * 36), hard_false_match=hard / (15 * 36))
    resolved = int((h + w).sum())
    return dict(counts=dict(H=int(h.sum()), W=int(w.sum()), U=int(u.sum()), shared_axis_wrong=int(hard.sum())),
                wrong_among_resolved=float(w.sum() / resolved) if resolved else None,
                rates={name: interval(value, draws) for name, value in rates.items()})


def shuffled(chronological, inverse, rng):
    # Voting is a pointwise operation on the intact pair. Permuting its result
    # is identical to moving the pair and then voting at its destination.
    rows = chronological.reshape(-1, 17)
    order = np.stack([rng.permutation(17) for _ in range(len(rows))])
    require(np.all(np.sort(order, axis=1) == np.arange(17)))
    moved = np.take_along_axis(rows, order, axis=1).reshape(chronological.shape)
    return np.take_along_axis(moved, inverse, axis=2)


def alignment(vote, onset, target, draws):
    order = onset.argsort(axis=2)
    chronological = np.take_along_axis(vote, order, axis=2)
    inverse = order.argsort(axis=2)
    observed = counts(resolve(vote, 7), target)[0]
    hits, wrong = np.empty((999, 13), int), np.empty((999, 13), int)
    for i in range(999):
        shifted = shuffled(chronological, inverse, np.random.default_rng(i + 1))
        hits[i], wrong[i], _, _ = counts(resolve(shifted, 7), target)
    total = hits.sum(axis=1)
    # Compare integer counts, including ties. Every person has the same N.
    exceed = int((total >= observed.sum()).sum())
    return dict(draws=999, hit=float(hits.mean() / 36), wrong=float(wrong.mean() / 36),
                coverage=float((hits + wrong).mean() / 36),
                hit_percentiles=np.quantile(total / 468, [0.025, 0.975]).tolist(),
                at_least_observed=exceed, tail=(1 + exceed) / 1000,
                paired_hit_gain=interval((observed - hits.mean(axis=0)) / 36, draws))


def checks(primary, null):
    return dict(hit=primary["rates"]["hit"]["ci95"][0] >= 0.50,
                wrong=primary["rates"]["wrong"]["ci95"][1] <= 0.05,
                alignment=null["paired_hit_gain"]["ci95"][0] > 0)


def analyse(policy, target, controls):
    draws = np.random.default_rng(431).integers(0, 13, (10000, 13))
    p, ab = policy["probability"], policy["abstain"]
    onset, rate = policy["onset"], policy["rate"]
    require(p.shape == onset.shape == (468, 7, 17) and rate.shape == target.shape == (468,)
            and np.all(np.abs(rate - 256) <= 0.001) and np.all(np.diff(onset, axis=1) > 0)
            and np.all(np.diff(np.sort(onset.reshape(468, -1)), axis=1) > 0)
            and np.array_equal(policy["person"], np.repeat(np.arange(13), 36))
            and set(controls) == {"pre-stimulus", "artefact-only"})
    vote = votes(p, ab)
    group = np.arange(17)
    lit = (group == target[:, None] // 8) | (group == 9 + target[:, None] % 8)
    flash, budgets, comparisons = {}, {}, {}
    for name, mask in (("target", lit), ("other", ~lit)):
        selected = np.broadcast_to(mask[:, None, :], p.shape)
        n = int(selected.sum())
        flash[name] = dict(flashes=n)
        for key, values in (("vote", vote), ("abstain", ab)):
            by_person = values[selected].reshape(13, -1)
            flash[name][key] = dict(count=int(by_person.sum()), **interval(by_person.mean(axis=1), draws))
    for k in (1, 3, 7):
        out = summary(resolve(vote, k), target, draws)
        median, p95 = np.quantile(elapsed(onset, rate, k), [0.5, 0.95])
        out.update(flashes_per_trial=17 * k, median_seconds=float(median), p95_seconds=float(p95))
        budgets[str(k)] = out
    h, w, _, _ = counts(resolve(vote, 7), target)
    for name, pair in controls.items():
        cell = resolve(votes(*pair), 7)
        comparisons[name] = summary(cell, target, draws)
        comparisons[name]["paired_hit_gain"] = interval((h - counts(cell, target)[0]) / 36, draws)
    null = alignment(vote, onset, target, draws)
    passed = checks(budgets["7"], null)
    any_wrong = int((w > 0).sum())
    upper = 1.0 if any_wrong == 13 else float(beta.ppf(0.95, any_wrong + 1, 13 - any_wrong))
    return dict(opportunities=468, people=13, flash=flash, budgets=budgets,
                controls=comparisons, alignment=null, people_with_wrong=any_wrong,
                person_fraction_upper95=upper, checks=passed, verdict="pass" if all(passed.values()) else "fail")
