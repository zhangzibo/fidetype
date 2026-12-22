"""Binary prediction sets, native veto, and paired descriptive summaries."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from fidetype.trust.conformal import SplitConformal


def require(ok):
    if not ok:
        raise ValueError("invalid replay")


@dataclass(frozen=True)
class Events:
    person: np.ndarray  # dense zero-based ordinal
    y: np.ndarray
    p: np.ndarray
    veto: np.ndarray

    def __post_init__(self):
        require(self.p.ndim == 1 and self.p.size > 0 and self.p.dtype == np.float64
                and self.p.shape == self.person.shape == self.y.shape == self.veto.shape
                and self.person.dtype.kind == "i" and self.y.dtype.kind in "ib"
                and self.veto.dtype == bool and np.isin(self.y, (0, 1)).all()
                and ((self.p >= 0) & (self.p <= 1)).all())


def predict(cal_p, cal_y, test_p):
    """The held-out truth and the native veto never enter the rank calculation."""
    def pairs(p):
        return np.column_stack((1.0 - p, p))

    model = SplitConformal(alpha=0.10, score="lac", mode="conditional")
    model.fit(list(pairs(cal_p)), cal_y)
    included = np.zeros((len(test_p), 2), bool)
    for i, pair in enumerate(pairs(test_p)):
        included[i, model.predict(pair).indices] = True
    return included


def replay(events, roles):
    """Predict each test event once per arm, before splitting by run or true class."""
    p = events.p
    sets = np.zeros((len(p), 2), bool)
    used = np.zeros(len(p), bool)
    for cal, test in roles:
        for ix in (cal, test):
            require(ix.ndim == 1 and ix.dtype.kind == "i" and len(ix) > 0
                    and np.unique(ix).size == len(ix) and ix.min() >= 0 and ix.max() < len(p))
        require(not np.intersect1d(cal, test).size and not used[test].any())
        sets[test] = predict(p[cal], events.y[cal], p[test])
        require(predict(np.full(len(cal), .5), events.y[cal], np.full(len(test), .5)).all())
        used[test] = True
    require(used.any())
    return used, sets


NAMES = ("events", "coverage", "empty", "both", "singleton", "wrong_singleton",
         "native_abstention", "retention", "wrong_retained")
ENDPOINTS = ("coverage", "singleton_risk", "retention", "retained_risk")


def counts(events, ix, included, apply_veto):
    """Per-person counts. Strata are all, true absence and true presence."""
    y = events.y[ix].astype(int)
    covered = included[np.arange(len(ix)), y]
    size = included.sum(axis=1)
    single = size == 1
    veto = events.veto[ix]
    kept = single & ~veto if apply_veto else single
    flags = np.column_stack((np.ones_like(single), covered, size == 0, size == 2, single,
                             single & ~covered, veto, kept, kept & ~covered))
    a = np.zeros((int(events.person.max()) + 1, 3, len(NAMES)), np.int64)
    np.add.at(a, (events.person[ix], y + 1), flags)
    a[:, 0] = a[:, 1] + a[:, 2]
    n, hit, empty, both, one, wrong = a.transpose(2, 0, 1)[:6]
    require(np.all(n - hit == empty + wrong) and np.all(hit == both + one - wrong))
    return a


def ratio(a, b):
    return np.divide(a, b, out=np.full(np.shape(a), np.nan), where=b != 0)


def rates(a):
    c = dict(zip(NAMES, a.T, strict=True))
    return {**{key: ratio(c[key], c["events"]) for key in NAMES[1:]},
            "singleton_risk": ratio(c["wrong_singleton"], c["singleton"]),
            "retained_risk": ratio(c["wrong_retained"], c["retention"])}


def estimate(x, draws=None):
    valid = np.isfinite(x)
    out = dict(mean=float(x[valid].mean()) if valid.any() else None, contributors=int(valid.sum()))
    if draws is not None:
        # Each row selects all linked people, including both directions of a workload block.
        n = valid[draws].sum(axis=1)
        b = ratio(np.where(valid, x, 0.)[draws].sum(axis=1), n)
        missing = int((n == 0).sum())
        out.update(undefined_draws=missing, ci95=None if missing else np.quantile(b, [.025, .975]).tolist())
    return out


def summary(a, draws=None):
    total = a.sum(axis=0)
    macro = {key: estimate(x, draws if key in ENDPOINTS else None) for key, x in rates(a).items()}
    pooled = {key: float(x) if np.isfinite(x) else None for key, x in rates(total).items()}
    return dict(counts=dict(zip(NAMES, total.tolist(), strict=True)), pooled=pooled, person=macro,
                people_at_target=int((rates(a)["coverage"] >= .90).sum()),
                zero_retained=bool(total[NAMES.index("retention")] == 0))


def differences(within, across, draws):
    a, b = rates(within), rates(across)
    return {key: estimate(a[key] - b[key], draws if key in ENDPOINTS else None) for key in a}


def bootstrap(blocks):
    k = len(blocks)
    ix = np.random.default_rng(621).integers(0, k, (10_000, k))
    return blocks[ix].reshape(10_000, -1)


def analyse(events, splits, blocks, runs=None):
    people = np.arange(blocks.size)
    require(np.array_equal(np.sort(blocks.ravel()), people)
            and np.array_equal(np.unique(events.person), people))
    draws = bootstrap(blocks)
    tables, private = {}, {}
    strata = ("all", "absence", "presence")
    for split, roles in splits.items():
        used, full = replay(events, roles)
        subsets = {split: used}
        if runs is not None:
            require(np.array_equal(used, runs >= 8))
            subsets.update({f"run_{r}": used & (runs == r) for r in (8, 9, 10)})
        for name, mask in subsets.items():
            ix = np.flatnonzero(mask)
            require(np.array_equal(np.unique(events.person[ix]), people))
            argmax = np.column_stack((events.p[ix] <= .5, events.p[ix] > .5))
            absence = np.zeros_like(argmax)
            absence[:, 0] = True
            arms = {"conformal": (full[ix], True), "argmax": (argmax, False),
                    "argmax_veto": (argmax, True), "absence": (absence, False),
                    "constant_half": (np.ones_like(argmax), True)}
            tables[name], private[name] = {}, {}
            for arm, (sets, veto) in arms.items():
                a = counts(events, ix, sets, veto)
                private[name][arm] = a
                ci = draws if name == "primary" and arm == "conformal" else None
                tables[name][arm] = {label: summary(a[:, j], ci) for j, label in enumerate(strata)}
    if "matched_within" in private:
        within = private["matched_within"]["conformal"]
        across = private["matched_across"]["conformal"]
        require(np.array_equal(within[:, :, 0], across[:, :, 0]))
        tables["within_minus_across"] = {
            label: differences(within[:, j], across[:, j], draws) for j, label in enumerate(strata)}
    primary = private["primary"]["conformal"][:, 0]
    coverage = sum(Fraction(int(hit), int(n)) for n, hit in primary[:, :2]) / len(primary)
    verdict = "observed target met" if coverage >= Fraction(9, 10) else "below target"
    detail = {s: {arm: a.tolist() for arm, a in arms.items()} for s, arms in private.items()}
    return dict(verdict=verdict, splits=tables), dict(fields=NAMES, strata=strata, counts=detail)
