"""Single-site discriminants, paired simulations and equal-person estimates."""
import math

import numpy as np
from scipy.signal import resample_poly

from layout_search import require


def role(task, session, run):
    if task:
        return "fit" if run <= 4 else "screen" if run == 5 else "test"
    return "test" if session == 2 else "fit" if run <= 6 else "screen"


def rows(y, task, person, label):
    population = np.flatnonzero(y == label)
    require(len(population) >= 16)
    rng = np.random.default_rng([511, task, person, label])
    return population[np.sort(rng.choice(len(population), 16, replace=False))]


def nested(person, label):
    return np.sort(np.random.default_rng([515, 0, person, label]).choice(16, 4, replace=False))


def features(x, onset, rate):
    length = (8 * rate + 5) // 10
    edges = np.arange(17) * length // 16
    require(onset[0] >= 0 and onset[-1] + length <= x.shape[1] and np.isfinite(x).all())
    out = np.empty((len(onset), len(x), 16), dtype=np.float64)
    for lo in range(0, len(onset), 128):
        idx = onset[lo:lo + 128, None] + np.arange(length)
        # Continuous vectors share samples between overlapping epochs.
        b = np.add.reduceat(x[:, idx], edges[:-1], axis=2) / np.diff(edges)
        out[lo:lo + len(idx)] = (b - b.mean(axis=2, keepdims=True)).transpose(1, 0, 2)
    require(np.isfinite(out).all())
    return out


def simulate(x, seed, replicate):
    if not replicate:
        return x
    result = x.copy()
    for site in range(len(x)):
        task, person, session, run, rate = seed
        rng = np.random.default_rng([513, task, person, session, run, site, rate, replicate])
        result[site] += 5 * rng.standard_normal(x.shape[1])
    return result


def variants(block, task, person, final):
    native = 256 if task else 512
    for rate in ((native, 200, 128) if final else (native,)):
        divisor = math.gcd(native, rate)
        x = block.x if rate == native else resample_poly(
            block.x, rate // divisor, native // divisor, axis=1, window=("kaiser", 5.), padtype="line")
        on = (block.on * rate + native // 2) // native
        seed = task, person, block.session, block.number, rate
        for rep in range(4 if final else 1):
            yield (rate, rep), features(simulate(x, seed, rep), on, rate)


def lda(training, y, values):
    """Use independent features and solves so no unselected site influences a score."""
    require(y.dtype == bool and 0 < y.sum() < len(y) and len(y) > 2)
    require(len(training) == len(y) and training.shape[1:] == values.shape[1:])
    out = np.empty(values.shape[:2], dtype=np.int64)
    for i in range(out.shape[1]):
        x = training[:, i]
        m0, m1 = x[~y].mean(0), x[y].mean(0)
        r = x - np.where(y[:, None], m1, m0)
        s = r.T @ r / (len(y) - 2)
        require(np.isfinite(s).all())
        if s.trace() == 0 or np.array_equal(m0, m1):
            out[:, i] = 0
            continue
        w = np.linalg.solve(.9 * s + (.1 * s.trace() / 16) * np.eye(16), m1 - m0)
        z = (values[:, i] - (m1 + m0) / 2) @ w
        units = np.rint(z * 100000)
        require(np.isfinite(units).all() and np.max(np.abs(units)) < 2**58)
        out[:, i] = units.astype(np.int64)
    return out


def auc(scores, y, panel):
    require(len(panel) <= 32 and 0 < y.sum() < len(y))
    v = scores[:, list(panel)].sum(1, dtype=np.int64)
    pos, neg = v[y], np.sort(v[~y])
    counts = neg.searchsorted(pos, "left") + neg.searchsorted(pos, "right")
    return int(counts.sum()) / (2 * len(pos) * len(neg))


def assemble(runs, task, person, final, sites, seen):
    """Operate on one person. Keep only features while advancing through runs."""
    parts, labels, counts, fingerprints = {}, {}, {}, []
    expected = ([(1, i) for i in range(1, 11 if final else 6)] if task else
                [(s, i) for s in range(1, 3 if final else 2) for i in range(1, 11)])
    for run, key in zip(runs, expected, strict=True):
        require((run.session, run.number) == key and run.fingerprint not in seen)
        seen.add(run.fingerprint)
        fingerprints.append(run.fingerprint)
        if sites is None:
            sites = run.sites
        require(sites == run.sites)
        label = role(task, *key)
        counts.setdefault(label, np.zeros((2, 2), dtype=np.int64))
        for j, a in enumerate((run.y, run.dropped)):
            counts[label][j] += np.bincount(a.astype(int), minlength=2)
        group = int(label == ("test" if final else "screen"))
        labels.setdefault(group, []).append(run.y)
        for condition, x in variants(run, task, person, final):
            parts.setdefault(condition, [[], []])[group].append(x)
    for totals in counts.values():
        require((totals[0] > 0).all())
    fit_y, other_y = [np.concatenate(labels[g]) for g in (0, 1)]
    if task:
        require(sum(counts[k][0].sum() for k in ("fit", "screen")) == 36 * 119)
        require(not final or len(other_y) == 36 * 119)
    return sites, counts, fingerprints, fit_y, other_y, parts


def screen_person(fit_y, y, parts, task, person):
    (fit, pool), = parts.values()
    indices = np.stack([rows(y, task, person, label) for label in (0, 1)])
    x = np.concatenate(pool)[indices.ravel()]
    z = lda(np.concatenate(fit), fit_y, x).reshape(2, 16, -1)
    draws = {task: indices.tolist()}
    scores = {task: z[:, :, :32]}
    if not task:
        subset = np.stack([nested(person, label) for label in (0, 1)])
        draws[2] = indices[np.arange(2)[:, None], subset].tolist()
        scores[2] = z[np.arange(2)[:, None], subset]
    return draws, scores


def final_person(fit_y, y, parts, task, panels, controls):
    """All variants refit on the entire development block. No screening here."""
    native = 256 if task else 512
    result = {}
    for (rate, rep), (train, test) in parts.items():
        scores = lda(np.concatenate(train), fit_y, np.concatenate(test))
        cache = {}

        def evaluate(panel):
            key = tuple(panel)
            if key not in cache:
                cache[key] = auc(scores, y, panel)
            return cache[key]

        arm = f"{rate}Hz_{5 if rep else 0}uV"
        values = result.setdefault(arm, {})
        for name, panel in panels.items():
            values.setdefault(name, []).append(evaluate(panel))
        if rate == native and not rep:
            for name, group in controls.items():
                values["random_" + name] = [float(np.mean([evaluate(panel) for panel in group]))]
        train.clear()
        test.clear()
    require(len(result) == 6)
    for arm, values in result.items():
        for name, samples in values.items():
            require(len(samples) == (3 if arm.endswith("_5uV") else 1))
            values[name] = float(np.mean(samples))
    return result


def summary(task, results, panels, controls):
    native = "256Hz_0uV" if task else "512Hz_0uV"
    p = len(results)
    draws = np.random.default_rng([514, task]).integers(0, p, (10000, p))

    def estimate(v):
        return dict(mean=float(v.mean()), ci95=np.percentile(v[draws].mean(1), [2.5, 97.5]).tolist())

    def column(arm, name):
        v = np.array([r[arm][name] for r in results])
        require(np.isfinite(v).all() and np.all((v >= 0) & (v <= 1)))
        return v

    conditions = {}
    for arm in results[0]:
        conditions[arm] = {}
        for name in panels:
            a = column(arm, name)
            conditions[arm][name] = dict(auc=estimate(a), change=estimate(a - column(native, name)))
    paired = {}
    for name in controls:
        winner = column(native, name)
        baseline = column(native, "random_" + name)
        paired[name] = dict(random_auc=estimate(baseline), minus_random=estimate(winner - baseline),
                            minus_all32=estimate(winner - column(native, "all32")))
    return dict(conditions=conditions, paired_native=paired)
