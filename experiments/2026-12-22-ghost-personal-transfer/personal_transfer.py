"""Fixed EOG-to-scalp setting transfer. All arrays stay in memory."""
from itertools import permutations

import numpy as np

from fidetype.ghost.detectors import errp


class InsufficientCoverage(ValueError):
    pass


def require(ok):
    if not ok:
        raise ValueError("invalid replay")


def finite(*values):
    require(all(np.isfinite(x).all() for x in values))


def periods(rows):
    """Each row tuple contains ordered segment numbers, labels and E then S."""
    require(len(rows) == 56)
    early, dev, late = [], [], []
    for i, (segment, y, x) in enumerate(rows):
        n = len(y)
        require(y.shape == segment.shape == (n,) and x.shape == (n, 92)
                and segment.dtype.kind in "iu" and y.dtype.kind in "biu"
                and x.dtype == np.float64 and np.isfinite(x).all()
                and np.isin(y, (0, 1)).all() and np.isin(segment, np.arange(15)).all()
                and (segment[1:] >= segment[:-1]).all())
        a, b = np.searchsorted(segment, [5, 10])
        if np.unique(segment).size != 15 or min(a, b - a, n - b) < 128:
            raise InsufficientCoverage
        early.append(x[:128])
        dev.append((np.full(b - a, i), x[a:b], y[a:b]))
        late.append((np.full(n - b, i), x[b:]))
    return (np.stack(early), tuple(map(np.concatenate, zip(*dev))),
            tuple(map(np.concatenate, zip(*late))))


def settings(early):
    require(early.shape == (56, 128, 92))
    eye = early[:, :, :28].reshape(56, 128, 2, 2, 7).mean(axis=(1, 2))
    v = early[:, :, 28:].reshape(56, 128, 2, 32).mean(axis=(1, 2))
    return eye.reshape(56, 14), eye[:, :, 4:].reshape(56, 6), v


def scale(x):
    center = x.mean(axis=0)
    sd = np.maximum(x.std(axis=0), 1e-6)
    finite(center, sd)
    return center, sd


def project(source, target, u):
    """Only fitting people supply target settings to this function."""
    require(source.shape == (40, 6) and target.shape == (40, 32))
    mu, su = scale(source)
    mv, sv = scale(target)
    a, b = (source - mu) / su, (target - mv) / sv
    w = np.linalg.solve(a.T @ a + 40 * np.eye(6), a.T @ b)
    estimate = mv + sv * (((u - mu) / su) @ w)
    finite(w, estimate)
    return estimate, mv, sv


def readout(x, y):
    center, sd = scale(x)
    w, b = errp.logistic_fit((x - center) / sd, y, lam=.1, balanced=True)
    require(w.shape == center.shape)
    finite(w, b)

    def score(z):
        result = errp.logistic_score((z - center) / sd, w, b)
        require(result.shape == (len(z),))
        finite(result)
        return result
    return score


def calibrated(score, x, y):
    a, c = errp.platt_fit(score(x), y, lam=.001)
    finite(a, c)

    def predict(z):
        logits = score(z)
        finite(a * logits + c)
        p = errp.platt_apply(logits, a, c)
        require(p.shape == (len(z),) and ((0 <= p) & (p <= 1)).all())
        return p
    return predict


def centered(x, baseline):
    return x - np.tile(baseline, (1, 2))


def grouping(strata, folds):
    require(strata.shape == folds.shape == (56,))
    groups = [np.flatnonzero((folds == k) & (strata == s)) for k in range(7) for s in "PT"]
    require(all(len(g) == 4 for g in groups))
    groups = np.stack(groups)
    require(np.array_equal(np.sort(groups.ravel()), np.arange(56)))
    return groups


def predict(early, dev, late, strata, folds):
    """No late labels. Each recipient has four possible donors in sorted group order."""
    groups = grouping(strata, folds)
    peers = np.empty((56, 4), int)
    peers[groups] = groups[:, None, :]
    own = np.argmax(peers == np.arange(56)[:, None], axis=1)
    eye, u, v = settings(early)
    dp, x, y = dev
    person, test_x = late
    n = len(person)
    q = {arm: np.full(n, np.nan) for arm in ("S", "S-own", "E", "E-own", "E-static", "C", "Z")}
    candidates = np.full((n, 4), np.nan)
    mapped = np.full((56, 4, 32), np.nan)
    mean_v, sd_v = np.empty_like(v), np.empty_like(v)

    def designs(data, people):
        e, s = data[:, :28], data[:, 28:]
        return {"S": s, "S-own": centered(s, v[people]), "E": e,
                "E-own": centered(e, eye[people]), "E-static": u[people]}

    for k in range(7):
        test, cal = folds == k, folds == (k + 1) % 7
        fit = ~(test | cal)
        tr, ca, te = fit[dp], cal[dp], test[person]
        require(np.unique(y[tr]).size == np.unique(y[ca]).size == 2)
        estimate, mu, sd = project(u[fit], v[fit], u)
        mapped[test] = estimate[peers[test]]
        mean_v[test], sd_v[test] = mu, sd
        train, calibration = designs(x[tr], dp[tr]), designs(x[ca], dp[ca])
        controls = designs(test_x[te], person[te])
        q["C"][te] = y[tr].mean()
        for arm in train:
            score = readout(train[arm], y[tr])
            q[arm][te] = calibrated(score, calibration[arm], y[ca])(controls[arm])
            if arm == "S-own":
                transfer = calibrated(score, centered(x[ca, 28:], estimate[dp[ca]]), y[ca])
                scalp = test_x[te, 28:]
                q["Z"][te] = transfer(centered(scalp, mu))
                for j in range(4):
                    candidates[te, j] = transfer(centered(scalp, mapped[person[te], j]))

    q["T"] = candidates[np.arange(n), own[person]]
    finite(*q.values(), candidates, mapped, mean_v, sd_v)
    for arr in (*q.values(), candidates, mapped):
        arr.setflags(write=False)
    # Baseline reconstruction is evaluated only after all forecasts are fixed.
    baseline = (((mapped - v[:, None]) / sd_v[:, None]) ** 2).mean(axis=2)
    neutral = (((mean_v - v) / sd_v) ** 2).mean(axis=1)
    finite(baseline, neutral)
    return q, candidates, baseline, neutral, groups, own


def draws(groups):
    derangements = [p for p in permutations(range(4)) if all(i != j for i, j in enumerate(p))]
    ix = np.random.default_rng(7221).integers(0, 9, size=(9999, 14))
    options = np.asarray(derangements)[ix].reshape(9999, 56)
    # Put donor slots in recipient ID order, independent of row counts.
    wrong = options[:, np.argsort(groups.ravel())]
    rng = np.random.default_rng(7222)
    boot = np.concatenate([g[rng.integers(0, 4, size=(10000, 4))] for g in groups], axis=1)
    return wrong, boot


def interval(values, boot):
    require(values.shape == (56,))
    finite(values)
    return dict(mean=float(values.mean()),
                ci95=np.quantile(values[boot].mean(axis=1), [.025, .975]).tolist())


def wrong_person(losses, own, wrong, boot):
    correct = losses[np.arange(56), own]
    others = losses[np.arange(4) != own[:, None]].reshape(56, 3).mean(axis=1)
    null = losses[np.arange(56), wrong].mean(axis=1)
    observed = correct.mean()
    count = int((null <= observed).sum())
    return dict(correct=interval(correct, boot), mean_wrong=interval(others, boot),
                gain=interval(others - correct, boot), draws=len(null),
                null_mean=float(null.mean()), null_range95=np.quantile(null, [.025, .975]).tolist(),
                excess=float(null.mean() - observed), at_or_below=count,
                lower_tail=(1 + count) / (1 + len(null)))


def reliability(person, y, q):
    bins = np.searchsorted(np.arange(1, 10) / 10, q, side="right")
    error, table, suppressed = 0., [], False
    for k in np.unique(bins):
        use = bins == k
        n = int(use.sum())
        p, rate = float(q[use].mean()), float(y[use].mean())
        error += n * abs(rate - p)
        if n < 10 or np.unique(person[use]).size < 5:
            suppressed = True
        table.append(dict(bin=int(k), rows=n, mean_p=p, observed=rate))
    return dict(prevalence=float(y.mean()), mean_p=float(q.mean()), bias=float((y - q).mean()),
                ece=error / len(y), reliability=None if suppressed else table)


def decision(arms, gains, wrong):
    def beats(name):
        return gains[name]["mean"] >= .001 and gains[name]["ci95"][0] > 0

    t = arms["T"]
    passed = (beats("S") and beats("Z") and wrong["gain"]["mean"] > 0
              and wrong["gain"]["ci95"][0] > 0 and wrong["lower_tail"] <= .05
              and t["ece"] <= .05 and abs(t["bias"]) <= .03
              and t["personal_absolute_bias"]["mean"] <= arms["S"]["personal_absolute_bias"]["mean"] + .01)
    return dict(transfer=passed, stronger=passed and all(beats(k) for k in
                ("S-own", "E", "E-own", "E-static", "C")))


def analyse(rows, strata, folds):
    early, dev, late = periods(rows)
    q, candidates, baseline, neutral, groups, own = predict(early, dev, late, strata, folds)
    person = late[0]
    y = np.concatenate([labels[seg >= 10] for seg, labels, _ in rows])
    counts = np.bincount(person)
    require(len(y) == len(person) and len(counts) == 56 and counts.min() >= 128)
    wrong, boot = draws(groups)

    def means(values):
        return np.bincount(person, weights=values) / counts

    losses = {k: means((p - y) ** 2) for k, p in q.items()}
    bias = {k: np.abs(means(y - p)) for k, p in q.items()}
    arms = {k: dict(brier=interval(losses[k], boot), personal_absolute_bias=interval(bias[k], boot),
                    **reliability(person, y, p)) for k, p in q.items()}
    gains = {k: interval(x - losses["T"], boot) for k, x in losses.items() if k != "T"}
    differences = {k: interval(x - bias["T"], boot) for k, x in bias.items() if k != "T"}
    donor_losses = np.column_stack([means((p - y) ** 2) for p in candidates.T])
    require(np.array_equal(losses["T"], donor_losses[np.arange(56), own]))
    forecast = wrong_person(donor_losses, own, wrong, boot)
    setting = wrong_person(baseline, own, wrong, boot)
    setting.update(population=interval(neutral, boot),
                   population_gain=interval(neutral - baseline[np.arange(56), own], boot))
    return dict(status="scored", people=56, late_rows=len(y), arms=arms, brier_gain=gains,
                absolute_bias_difference=differences, forecast_wrong_person=forecast,
                baseline_check=setting, screens=decision(arms, gains, forecast))
