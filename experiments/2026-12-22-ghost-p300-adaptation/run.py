"""Offline adaptation replay. See prereg.md. Importing does not open recordings."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import sys
from typing import NamedTuple

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import rankdata

from fidetype.ghost.detectors import p300

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = "5bb38ad071f53fe12dc16291dcdd50843633fa68960de4071ed679945772e31c"
EDGES = np.linspace(0., 1., 11)[1:-1]
SEED, BOOT, REPS = 1315, 1316, 99


def check(ok):
    if not ok:
        raise ValueError("invalid study input or computation")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return sha(path.read_bytes().replace(b"\r\n", b"\n"))


def verify():
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        check(os.getenv(k) == "1")
    for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        check(os.getenv(k) == "-1")
    freeze = HERE / "freeze.json"
    check(lf(freeze) == LOCK)
    spec = json.loads(freeze.read_bytes())
    for path, expected in spec["sha256_lf"].items():
        check(lf(ROOT / path) == expected)
    check(Path(p300.__file__).resolve() == ROOT / "src/fidetype/ghost/detectors/p300.py")
    check((spec["control_seed"], spec["bootstrap_seed"], spec["reps"], spec["draws"])
          == (SEED, BOOT, REPS, 10000))
    return spec, {f: lf(HERE / f) for f in ("run.py", "test_g13_topup.py")}


def reader():
    path = HERE.parent / "2026-12-21-ghost-dry-wet/run.py"
    spec = importlib.util.spec_from_file_location("study_n_reader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Series(NamedTuple):
    ref: np.ndarray
    top: np.ndarray
    tail: np.ndarray
    y: np.ndarray
    baseline: np.ndarray
    old: np.ndarray
    ytop: np.ndarray | None = None
    yref: np.ndarray | None = None
    fit_counts: tuple = ()
    gap: int = 0


class Map(NamedTuple):
    p: np.ndarray
    fallback: bool
    abstain: np.ndarray | None = None


def cuts(n):
    a, b = (n + 4) // 5, (2*n + 4) // 5
    check(0 < a < b < n)
    return a, b


def platt(x, y, ref=None, truth=None):
    """G1 mean-loss convention, including the optional 100-row prior."""
    weight = np.ones(len(x))
    if ref is not None:
        weight = np.r_[weight, np.full(len(ref), 100 / len(ref))]
        x, y = np.r_[x, ref], np.r_[y, truth]
    check(x.shape == y.shape == weight.shape and set(np.unique(y)) == {0, 1})
    weight /= weight.sum()
    signs = 2. * y - 1.

    def objective(theta):
        a, c = theta
        z = -signs * (a*x + c)
        g = -signs * expit(z) * weight
        return weight @ np.logaddexp(0., z) + .0005*a*a, np.array([g @ x + .001*a, g.sum()])

    fit = minimize(objective, np.zeros(2), jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    check(fit.success and np.isfinite(fit.x).all())
    return fit.x


def prob(theta, x):
    return expit(theta[0]*x + theta[1])


def blend(old, new, w):
    return (1-w)*old + w*new


def log_odds(p):
    return logit(np.clip(p, 1e-9, 1-1e-9))


def correction(ref, top):
    """Location and positive scale in units of the person's reference SD."""
    sd, spread = ref.std(), top.std()
    if min(sd, spread) <= 1e-12:
        return None
    return (top.mean() - ref.mean()) / sd, spread / sd


def match(ref, change, scores):
    mu, sd = ref.mean(), ref.std()
    shift, scale = change
    return mu + sd * (((scores - mu) / sd - shift) / scale)


def veto(p, calibration, tau):
    center = log_odds(tau)
    delta = np.quantile(np.abs(log_odds(calibration) - center), .2)
    return np.abs(log_odds(p) - center) < delta


def apply(s, theta, *, fallback=False, shift=None, baseline=False):
    if fallback or baseline:
        p, cal = s.baseline, s.ref
    elif shift is not None:
        p = prob(theta, match(s.ref, shift, s.tail))
        cal = match(s.ref, shift, s.top)
    else:
        p, cal = prob(theta, s.tail), s.top
    check(p.shape == s.tail.shape and np.all((p >= 0) & (p <= 1)))
    abstain = None
    if s.fit_counts:
        n, pos = s.fit_counts
        abstain = veto(p, prob(theta, cal), pos/n)
    return Map(p, fallback, abstain)


def arms(s):
    change = correction(s.ref, s.top)
    maps = {"M0": apply(s, s.old, baseline=True),
            "L": apply(s, s.old, shift=change, fallback=change is None)}
    if s.ytop is not None:
        minimum = min(np.count_nonzero(s.ytop == k) for k in (0, 1))
        update = platt(s.top, s.ytop) if minimum >= 10 else s.old
        pooled = platt(s.top, s.ytop, s.ref, s.yref) if minimum else s.old
        check(np.array_equal(blend(s.old, update, 0), s.old)
              and np.array_equal(blend(s.old, update, 1), update))
        maps["U20"] = apply(s, update, fallback=minimum < 10)
        maps["W075"] = apply(s, blend(s.old, update, .75) if minimum >= 10 else s.old,
                             fallback=minimum < 10)
        maps["P100"] = apply(s, pooled, fallback=minimum == 0)
    return maps


def visits(pair):
    groups = {}
    paths = set()
    check(set(pair) == {"Dry", "Wet"})
    for group in pair.values():
        visit, = {src.path.parents[2].name for src in group}
        suffix = [int(src.path.stem[-2:]) for src in group]
        check(visit not in groups and len(group) == 5 and suffix == sorted(set(suffix)))
        groups[visit] = group
        paths.update(src.path for src in group)
    check(len(paths) == 10 and set(groups) == {"SE001", "SE002"})
    return groups["SE001"], groups["SE002"]


def study_n(pair, dry):
    a, b = visits(pair)
    model = p300.P300Detector(dry.SITES, 256.)

    def extract(sources):
        features, truth, start, run = [], [], [], []
        for i, source in enumerate(sources):
            epoch = dry.load_epochs(source)
            n = len(epoch.y)
            check(epoch.eeg.shape == (n, 8, 205) and epoch.onset.shape == epoch.y.shape == (n,))
            check(set(np.unique(epoch.y)) == {0, 1} and np.all(np.diff(epoch.onset) > 0))
            features.append(model.features(epoch.eeg))
            truth.append(epoch.y)
            start.append(epoch.onset)
            run.append(np.full(n, i))
        return tuple(np.concatenate(part) for part in (features, truth, start, run))

    x, y, _, _ = extract(a[:3])
    model.fit_lda(x, y)
    cal, yref, _, _ = extract(a[3:])
    ref = model.score_features(cal)
    old = platt(ref, yref)
    test, labels, start, run = extract(b)
    scores = model.score_features(test)
    check(np.isfinite(scores).all() and np.isfinite(ref).all())
    lo, hi = cuts(len(labels))
    check(run[lo-1] < run[hi] or start[lo-1] + 205 <= start[hi])
    return Series(ref, scores[:lo], scores[hi:], labels[hi:], prob(old, scores[hi:]), old,
                  labels[:lo], yref, (len(y), int(y.sum())), hi-lo)


def cached_bytes(base, spec):
    def read(rel):
        path = base / rel
        check(base in path.parents and path.resolve(strict=True) == path)
        return path.read_bytes()

    receipt = json.loads(read(spec["cache_receipt"]))
    prov = receipt["provenance"]
    directory = "experiments/2026-12-21-ghost-conformal/"
    pins = spec["sha256_lf"]
    check(prov["freeze_sha256_lf"] == pins[directory + "freeze.json"])
    check(prov["sources_sha256_lf"] == {f: pins[directory+f] for f in ("run.py", "conformal_replay.py")})
    blobs = []
    for visit in ("S2", "S3"):
        data = read(spec["archive_pattern"].format(visit=visit))
        check(sha(data) == receipt["input_sha256"][visit])
        blobs.append(data)
    return blobs


def cached_series(blobs):
    visits = []
    for j, (blob, n) in enumerate(zip(blobs, (3840, 3483), strict=True)):
        with np.load(io.BytesIO(blob), allow_pickle=False) as z:
            check(len(set(z.files)) == len(z.files))
            key, index, p = (z[k] for k in ("person", "index", "M0__p"))
            check(key.shape == index.shape == p.shape == (n,) and key.dtype.kind == index.dtype.kind == "i")
            check(np.array_equal(np.unique(key), np.arange(16)) and np.all(np.diff(key) >= 0))
            check(np.all(np.diff(index) > 0) and index[0] >= 0 and p.dtype.kind == "f")
            check(np.all((p >= 0) & (p <= 1)))
            visits.append((key, index, p.astype(float)))
            if j == 1:
                y = z["y"]
                check(y.shape == (n,) and y.dtype.kind in "ib")
    (ka, ia, pa), (kb, ib, pb) = visits
    check(len(np.unique(np.r_[ia, ib])) == len(ia)+len(ib))
    for person in range(16):
        a, b = ka == person, kb == person
        check(ia[a].max() < ib[b].min())
        scores = log_odds(pb[b])
        lo, hi = cuts(len(scores))
        yield Series(log_odds(pa[a]), scores[:lo], scores[hi:], y[b][hi:],
                     pb[b][hi:], np.array([1., 0.]), gap=hi-lo)


def safe(count):
    return not np.any(count) or (np.count_nonzero(count) >= 5 and np.sum(count) >= 10)


def partition(count, total):
    return safe(count) and safe(total-count)


def ratio(num, denominator):
    return np.divide(num, denominator, out=np.full(len(num), np.nan), where=denominator > 0)


def bins(p, y):
    index = np.digitize(p, EDGES)
    return np.array([np.bincount(index, weights=w, minlength=10) for w in (None, p, y)])


def pooled(tables, weights):
    n, p, y = (weights @ a for a in np.stack(tables).transpose(1, 0, 2))
    mass = n.sum(1)
    diffs = p-y
    high = n[:, 5:].sum(1)
    return dict(ece=np.abs(diffs).sum(1)/mass,
                hce=ratio(np.abs(diffs[:, 5:]).sum(1), high), n_high=high,
                gap_high=ratio(diffs[:, 5:].sum(1), high))


def auc(p, y):
    k = int(y.sum())
    return (rankdata(p)[y == 1].sum() - k*(k+1)/2) / (k*(len(y)-k))


def estimates(series, maps, weights):
    probabilities = [m.p for m in maps]
    tables = [bins(p, s.y) for p, s in zip(probabilities, series, strict=True)]
    n = np.array([len(s.y) for s in series])
    metrics = pooled(tables, weights)
    metrics["brier"] = (weights @ [np.sum((p-s.y)**2) for p, s in zip(probabilities, series)]) / (weights @ n)
    metrics["auc"] = (weights @ [auc(p, s.y) for p, s in zip(probabilities, series)]) / len(n)
    gap_count = np.array([np.sum(p >= .3) for p in probabilities])
    signed = [np.sum((p-s.y)[p >= .3]) for p, s in zip(probabilities, series)]
    metrics["gap_03"] = ratio(weights @ signed, weights @ gap_count)
    fixed = [bins(p[s.baseline >= .5], s.y[s.baseline >= .5]) for p, s in zip(probabilities, series)]
    c, a, b = (weights @ z for z in np.stack(fixed).transpose(1, 0, 2))
    metrics["fixed_high_ece"] = ratio(np.abs(a-b).sum(1), c.sum(1))
    if series[0].fit_counts:
        correct, count = [], []
        for s, p in zip(series, probabilities):
            pred = p >= s.fit_counts[1]/s.fit_counts[0]
            count.append(np.bincount(s.y, minlength=2))
            correct.append(np.bincount(s.y[pred == s.y], minlength=2))
        metrics["balanced_accuracy"] = ((weights @ correct) / (weights @ count)).mean(1)
        metrics["abstain_rate"] = (weights @ [m.abstain.sum() for m in maps]) / (weights @ n)
    counts = np.array([row[0] for row in tables])
    allowed = partition(counts[:, 5:].sum(1), n) and partition(gap_count, n)
    release = None
    if allowed and all(safe(col) for col in counts.T):
        release = [dict(bin=j, count=int(num), positives=int(pos),
                        predicted=float(total/num) if num else None, observed=float(pos/num) if num else None)
                   for j, (num, total, pos) in enumerate(np.sum(tables, axis=0).T)]
    return metrics, release, allowed


def summary(v):
    values = v[1:][np.isfinite(v[1:])]
    return dict(point=float(v[0]) if np.isfinite(v[0]) else None,
                ci95=np.percentile(values, [2.5, 97.5]).tolist() if len(values) else None,
                dropped=len(v)-1-len(values))


def decide(metrics, delta, n):
    h, g, dh = metrics["hce"], metrics["gap_03"], delta["hce"]
    if any(not np.isfinite(v[0]) or np.isfinite(v[1:]).sum() < 9500 for v in (h, g, dh)):
        return dict(clean=False, evaluable=False)
    lower, upper = summary(g)["ci95"]
    p1 = summary(dh)["ci95"][1] < 0
    p2 = delta["ece"][0] <= .010
    p3 = delta["brier"][0] <= .002
    p4 = metrics["n_high"][0] >= (3*n + 99)//100
    beats = all((p1, p2, p3, p4))
    target = all((h[0] <= .1, summary(h)["ci95"][1] <= .15, p2, p3, p4))
    over = bool(g[0] >= .05 and lower > 0)
    under = bool(g[0] <= -.05 and upper < 0)
    return dict(P1=p1, P2=bool(p2), P3=bool(p3), P4=bool(p4), beats=beats, target=target,
                overconfidence=over, overshoot=under, evaluable=True,
                clean=beats and target and not over and not under)


def donors(n, rng):
    while True:
        order = rng.permutation(n)
        if np.all(order != np.arange(n)):
            return order


def sham(series, family, j):
    rng = np.random.default_rng([SEED, family, j])
    if family == 1:
        for s in series:
            y = np.roll(s.ytop, rng.integers(1, len(s.top)))
            if min(np.count_nonzero(y == k) for k in (0, 1)) < 10:
                yield s.baseline
            else:
                yield prob(blend(s.old, platt(s.top, y), .75), s.tail)
    else:
        changes = [correction(s.ref, s.top) for s in series]
        for i, donor in enumerate(donors(len(series), rng)):
            s = series[i]
            if changes[i] is None or changes[donor] is None:
                yield s.baseline
            else:
                yield prob(s.old, match(s.ref, changes[donor], s.tail))


def controls(series, family, real, allow_high):
    sizes = np.array([len(s.y) for s in series])
    results = {"hce": [], "ece": [], "brier": []}
    for j in range(1, REPS+1):
        p = list(sham(series, family, j))
        check(all(np.all((v >= 0) & (v <= 1)) for v in p))
        allow_high &= partition(np.array([(v >= .5).sum() for v in p]), sizes)
        stats = pooled([bins(v, s.y) for s, v in zip(series, p, strict=True)], np.ones((1, len(series))))
        for key in ("ece", "hce"):
            results[key].append(stats[key][0])
        results["brier"].append(sum(np.sum((v-s.y)**2) for s, v in zip(series, p))/sizes.sum())
    out = {}
    for key, values in results.items():
        keep = np.array(values)[np.isfinite(values)]
        if key == "hce" and not allow_high:
            out[key] = None
        else:
            out[key] = dict(undefined=REPS-len(keep),
                            percentiles_025_50_975=np.percentile(keep, [2.5, 50, 97.5]).tolist() if len(keep) else None,
                            at_or_below=int((keep <= real[key][0]).sum()) if np.isfinite(real[key][0]) else None)
    return out


def report(series, supervised):
    n = len(series)
    check(n == (8 if supervised else 16))
    mappings = []
    for s in series:
        check(all(v.ndim == 1 and len(v) and np.isfinite(v).all() for v in (s.ref, s.top, s.tail)))
        check((s.ytop is not None) == supervised)
        mappings.append(arms(s))
    for s in series:
        check(s.y.shape == s.tail.shape and set(np.unique(s.y)) == {0, 1})
    draws = np.random.default_rng(BOOT).integers(0, n, (10000, n))
    weights = np.vstack([np.ones(n), np.eye(n)[draws].sum(1)])
    estimates_by_arm, tables = {}, {}
    allowed = True
    for arm in mappings[0]:
        metrics, table, ok = estimates(series, [m[arm] for m in mappings], weights)
        estimates_by_arm[arm] = metrics
        tables[arm] = table
        allowed &= ok
    counts = {key: sum(len(getattr(s, key)) for s in series) for key in ("ref", "top", "tail")}
    counts.update(people=n, gap=sum(s.gap for s in series), positives=sum(int(s.y.sum()) for s in series))
    if supervised:
        positives = np.array([s.ytop.sum() for s in series])
        sizes = np.array([len(s.ytop) for s in series])
        counts.update(fit=sum(s.fit_counts[0] for s in series), fit_positive=sum(s.fit_counts[1] for s in series),
                      ref_positive=sum(int(s.yref.sum()) for s in series),
                      top_positive=int(positives.sum()) if partition(positives, sizes) else None)
    # Fallback predictions equal M0. Subtracting two published totals can
    # isolate the updates even without an explicit paired comparison.
    fallbacks = {a: sum(m[a].fallback for m in mappings) for a in estimates_by_arm}
    withheld = {a for a, k in fallbacks.items() if 0 < min(k, n-k) < 5}
    rows = {}
    hidden = {"gap_03", "hce", "gap_high", "n_high", "fixed_high_ece"} if not allowed else set()
    for arm, v in estimates_by_arm.items():
        if arm in withheld:
            rows[arm] = None
            continue
        delta = {k: x-estimates_by_arm["M0"][k] for k, x in v.items()}
        row = dict(metrics={k: summary(x) for k, x in v.items() if k not in hidden},
                   reliability=tables[arm] if allowed else None, fallback=int(fallbacks[arm]))
        if arm != "M0":
            row["vs_M0"] = {k: summary(x) for k, x in delta.items() if k not in hidden}
            if supervised and allowed:
                row["rules"] = decide(v, delta, counts["tail"])
                if "U20" not in withheld:
                    u = estimates_by_arm["U20"]
                    row["vs_U20"] = dict(hce=summary(v["hce"]-u["hce"]),
                                         abs_gap_03=summary(np.abs(v["gap_03"])-np.abs(u["gap_03"])))
        rows[arm] = row
    nulls = {}
    for name, family, arm in (("donor_L", 2, "L"), ("rotated_W075", 1, "W075")):
        if arm in estimates_by_arm:
            result = controls(series, family, estimates_by_arm[arm], allowed)
            nulls[name] = None if arm in withheld else result
    decisions = None
    if supervised and allowed:
        decisions = {a: None if a in withheld else rows[a]["rules"]["clean"] for a in ("W075", "L")}
    return dict(status="complete", counts=counts, high_support_disclosed=bool(allowed),
                arms=rows, controls=nulls, clean_primary=decisions)


def replay(root):
    spec, software = verify()
    dry = reader()
    directory = root / "raw/g5-dry-wet"
    check(directory.resolve(strict=True) == directory)
    pairs = dry.verify_inputs(directory)
    primary = report([study_n(pair, dry) for pair in pairs], True)
    check(pairs == dry.verify_inputs(directory))
    try:
        blobs = cached_bytes(root / "derived", spec)
        errp = report(list(cached_series(blobs)), False)
        check(blobs == cached_bytes(root / "derived", spec))
        errp["input_sha256"] = list(map(sha, blobs))
    except Exception:
        errp = dict(status="unavailable", reason="cache or analysis gate")
    check((spec, software) == verify())
    provenance = dict(freeze_sha256_lf=LOCK, software_sha256_lf=software, study_n=spec["study_n"],
                      python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                      draws=10000, replicates=REPS, control_seed=SEED, bootstrap_seed=BOOT)
    return dict(provenance=provenance, p300=primary, errp_cached=errp)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Fresh private directory name")
    tag = parser.parse_args(argv).output
    try:
        check(re.fullmatch("[a-z0-9][a-z0-9-]{0,47}", tag) and not Path(tag).is_reserved())
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        out = root / "derived" / HERE.name / tag
        check(not out.is_relative_to(ROOT) and out.resolve() == out)
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            result = replay(root)
        payload = json.dumps(result, allow_nan=False, sort_keys=True, indent=2)
        pending = out / "aggregate.tmp"
        with pending.open("x", encoding="utf8", newline="\n") as f:
            f.write(payload + "\n")
        pending.rename(out / "aggregate.json")
    except Exception:
        print("Invalid replay. Check pins, inputs, computations and output.", file=sys.stderr)
        return 2
    print("P300 complete. Cached ErrP:", result["errp_cached"]["status"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
