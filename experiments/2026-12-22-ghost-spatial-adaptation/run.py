"""Offline two-visit spatial adaptation. Only group summaries leave memory."""
import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import sys
from typing import NamedTuple
from zipfile import ZipFile
import zlib

import numpy as np
import scipy
from scipy import linalg, signal
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.with_name("2026-12-21-ghost-iwane-fresh")
LOCK = "1ade2c0ae8981eb698c2ad8150be3c4bd3f5b37dc25887fb38cac36e18430011"
sys.path.insert(0, str(ROOT / "src"))
from fidetype.ghost.detectors import errp

SITES = [0, 2, 3, 4, 7, 8, 9, 13, 16, 17, 18]
PAIRS = ("A-C", "A-Vonly", "A-Old", "A-eyeA", "G-L", "G-K", "G-A", "G-C", "G-eyeG",
         "L-eyeL", "eyeG-eyeL")
PRIMARY = ("A-C", "G-L")


class Invalid(ValueError):
    """Fixed gate names only."""


def require(ok, gate):
    if not ok:
        raise Invalid(gate)


def finite(*values):
    require(all(np.isfinite(x).all() for x in values), "nonfinite")


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pins():
    path = HERE / "freeze.json"
    require(sha(path) == LOCK, "lock")
    spec = json.loads(path.read_bytes())
    require(all(sha(ROOT / k) == v for k, v in spec["sha256_lf"].items()), "source")
    require(Path(errp.__file__).resolve() == ROOT / "src/fidetype/ghost/detectors/errp.py", "import")
    d = spec["data"]
    records = json.loads((ROOT / d["provenance"]).read_bytes())["datasets"]
    matches = [r for r in records if r.get("source") == d["source"]]
    require(len(matches) == 1 and hashlib.sha256(json.dumps(matches[0], sort_keys=True).encode()
            ).hexdigest() == d["record_sha256"], "provenance")
    return spec


def stamp(path):
    require(path.is_file() and path.resolve(strict=True) == path, "input path")
    st = path.stat()
    return st.st_ino, st.st_size, st.st_mtime_ns


def archive_check(raw, d):
    archive = raw / d["archive"]
    seen = {archive: stamp(archive)}
    require(seen[archive][1] == d["bytes"], "archive size")
    with archive.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == d["sha256"], "archive digest")
    with ZipFile(archive) as z:
        members = {m.filename: m for m in z.infolist()}
        require(len(members) == len(z.infolist()) == d["entries"], "archive inventory")
    # ZIPs need not have explicit directory entries. Bind all three visits,
    # including the unused third, before selecting either study visit.
    names = {m[1] for key in members if (m := re.match(r"data/([ab][0-9]_[^/]+)/", key))}
    root = raw / "extracted/data"
    ordered = visits(root, names)

    def verify(path):
        name = path.relative_to(raw / "extracted").as_posix()
        require(name in members and path not in seen, "member")
        seen[path] = stamp(path)
        crc = 0
        with path.open("rb") as f:
            while block := f.read(4 << 20):
                crc = zlib.crc32(block, crc)
        require((seen[path][1], crc) == (members[name].file_size, members[name].CRC), "member CRC")

    def recheck():
        require(all(stamp(p) == v for p, v in seen.items()), "input changed")
        visits(root, names)

    return verify, recheck, ordered


def visits(root, names):
    folders = list(root.glob("[ab][0-9]_*"))
    require({p.name for p in folders} == names and
            all(p.is_dir() and p.resolve(strict=True) == p for p in folders), "session inventory")
    sessions = {}
    for name in names:
        who, date = name.split("_", 1)
        require(len(date) == 8, "session")
        sessions.setdefault(who, []).append((datetime.strptime(date, "%Y%d%m"), root / name))
    require(len(sessions) == 16, "roster")
    result = []
    for who in sorted(sessions):
        ordered = sorted(sessions[who])
        require(len(ordered) == len({v[0] for v in ordered}) == 3, "visit dates")
        result.append([v[1] for v in ordered[:2]])
    return result


def read_gdf(path):
    import mne

    with mne.io.read_raw_gdf(path, preload=True, verbose="ERROR") as raw:
        require(raw.info["sfreq"] == 512 and raw.ch_names ==
                [f"eeg:{k}" for k in range(1, 33)] + ["trigger:1", "trigger:2"], "GDF layout")
        x = raw.get_data(picks=SITES + [32])
    finite(x)
    return x[:-1], np.rint(x[-1]).astype(np.int64)


def prepare(x):
    finite(x)
    x = signal.detrend(x, axis=-1)
    sos = signal.butter(4, 10, fs=512, output="sos")
    out = signal.sosfiltfilt(sos, x, axis=-1)[..., ::8]
    finite(out)
    return out


class Visit(NamedTuple):
    x: np.ndarray
    y: np.ndarray
    run: np.ndarray
    clean: np.ndarray


def read_visit(folder, verify, parse, session):
    runs = []
    for text in sorted(folder.glob("*/*.txt")):
        verify(text)
        trials = parse(text)
        if not trials:
            continue
        path = text.parent / (text.parent.name + ".gdf")
        verify(path)
        x, trigger = read_gdf(path)
        bit = (trigger & 2) != 0
        on = np.flatnonzero(bit[1:] & ~bit[:-1]) + 1
        require(len(on) == len(trials) and np.all(np.diff(on) >= 358)
                and on[-1]+358 <= x.shape[1], "markers or window")
        y = np.array([int(angle != 0) for angle, _, _ in trials])
        clean = np.array([not pre and (fb is None or fb >= 700) for _, fb, pre in trials])
        finite([a for a, _, _ in trials], [b for _, b, _ in trials if b is not None])
        runs.append(Visit(prepare(np.stack([x[:, s:s+358] for s in on])), y,
                          np.full(len(y), len(runs)), clean))
    require(len(runs) == 10, "runs")
    v = Visit(*map(np.concatenate, zip(*runs)))
    require(len(v.y) == 400 and (session != 1 or (v.run < 8).sum() == 320), "visit size")
    return v


def load(raw, spec):
    verify, recheck, ordered = archive_check(raw, spec["data"])
    module = importlib.util.spec_from_file_location("_spatial_labels", PARENT / "label_counts.py")
    parser = importlib.util.module_from_spec(module)
    module.loader.exec_module(parser)
    pairs = [(read_visit(one, verify, parser.run_trials, 1), read_visit(two, verify, parser.run_trials, 2))
             for one, two in ordered]
    recheck()
    return pairs, recheck


def split(pairs, expected):
    require(len(pairs) == 16, "people")
    for early, later in pairs:
        for v in (early, later):
            require(v.x.shape == (400, 11, 45) and v.y.shape == v.clean.shape == v.run.shape == (400,)
                    and np.array_equal(np.unique(v.run), np.arange(10))
                    and np.all(v.run[1:] >= v.run[:-1]) and np.isin(v.y, [0, 1]).all(), "visit")
            finite(v.x)
        require((early.run < 8).sum() == 320, "S1 runs")
    a, b = [Visit(*map(np.stack, zip(*group))) for group in zip(*pairs)]
    old, cal, u, v, test = [(d.x[:, sl], d.y[:, sl]) for d, sl in
                            ((a, slice(320)), (a, slice(320, None)), (b, slice(40)),
                             (b, slice(40, 80)), (b, slice(160, None)))]
    for _, y in (old, cal, u, v, test):
        require(np.all((y.min(axis=1) == 0) & (y.max(axis=1) == 1)), "classes")
    totals = [int(y.sum()) for y in (old[1], cal[1], b.y[:, :80], test[1])]
    require(totals == expected, "label integrity")
    # Neither evaluation labels nor feedback flags enter the prediction interface.
    return (old, cal, u, v, test[0]), test[1], b.run[:, 160:], b.clean[:, 160:]


def moments(x, y):
    h = np.stack([x[y == k].mean(axis=0) for k in (0, 1)])
    z = x - x.mean(axis=-1, keepdims=True)
    n = (z @ z.transpose(0, 2, 1)).mean(axis=0) / (x.shape[-1] - 1)
    return h, n


def spatial(source, update=None):
    h, noise = source
    if update is not None:
        h = .75*h + .25*update[0]
        noise = .75*noise + .25*update[1]
    noise = noise + 1e-6 * np.trace(noise) / len(noise) * np.eye(len(noise))
    w = np.column_stack([linalg.eigh(m @ m.T, noise)[1][:, -1] for m in h])
    # The discriminant template stays fixed even when the basis changes.
    template = w @ w.T @ (source[0][1] - source[0][0])
    finite(w, template)
    return template


def forecast(source, source_x, calibration, test, update=None):
    t = spatial(source, update)
    scores = np.einsum("nct,ct->n", source_x, t)
    mu, sd = scores.mean(), max(scores.std(), 1e-6)

    def standardized(x):
        return (np.einsum("nct,ct->n", x, t) - mu) / sd

    ca, y = calibration
    s, r = standardized(ca), standardized(test)
    finite(mu, sd, s, r)
    a, c = errp.platt_fit(s, y, lam=.001)
    finite(a, c, a*r+c)
    q = errp.platt_apply(r, a, c)
    require(q.shape == (len(test),) and np.all((0 <= q) & (q <= 1)), "probabilities")
    return q


def generic(x, y, held):
    others = np.arange(len(y)) != held
    return np.concatenate(x[others]), np.concatenate(y[others])


def predict(old, cal, u, v, test):
    probs = {}
    candidates = np.empty((16, 16, 240))
    for eye, channels in (("", slice(8)), ("eye", slice(8, 11))):
        x = old[0][:, :, channels]
        update_x = u[0][:, :, channels]
        updates = [moments(z, y) for z, y in zip(update_x, u[1])]
        for i in range(16):
            personal = moments(x[i], old[1][i])
            pooled, y = generic(x, old[1], i)
            other = moments(pooled, y)
            r = test[i, :, channels]
            last = v[0][i, :, channels], v[1][i]
            both = np.concatenate([update_x[i], last[0]]), np.r_[u[1][i], last[1]]
            outputs = dict(G=forecast(other, pooled, last, r, updates[i]),
                           L=forecast(updates[i], update_x[i], last, r))
            if eye:
                outputs["A"] = forecast(personal, x[i], last, r, updates[i])
            else:
                for j, update in enumerate(updates):
                    candidates[i, j] = forecast(personal, x[i], last, r, update)
                outputs.update(A=candidates[i, i], C=forecast(personal, x[i], both, r),
                               Vonly=forecast(personal, x[i], last, r),
                               Old=forecast(personal, x[i], (cal[0][i, :, channels], cal[1][i]), r),
                               K=forecast(other, pooled, both, r))
            for k, pred in outputs.items():
                probs.setdefault(eye+k, []).append(pred)
    return {k: np.stack(rows) for k, rows in probs.items()}, candidates


def auc(y, q):
    """Final axis is chronological. Leading axes broadcast over donors or people."""
    k = y.sum(axis=-1)
    n = y.shape[-1]
    require(np.all((k > 0) & (k < n)), "AUC classes")
    return ((rankdata(q, axis=-1)*y).sum(axis=-1) - k*(k+1)/2) / (k*(n-k))


def ece(y, q):
    k = np.searchsorted(np.arange(1, 10)/10, q.ravel(), side="right")
    return float(np.abs(np.bincount(k, weights=(y-q).ravel())).sum()/y.size)


def interval(values, boot):
    finite(values)
    return dict(mean=float(values.mean()), ci95=np.quantile(
        values[boot].mean(axis=1), [.025, .975]).tolist())


def reference(values, observed):
    finite(values, observed)
    count = int((values >= observed).sum())
    return dict(draws=len(values), observed=float(observed), null_mean=float(values.mean()),
                central95=np.quantile(values, [.025, .975]).tolist(),
                at_least=count, tail=(count+1)/(len(values)+1))


def matching(candidates, y):
    scores = auc(y[:, None, :], candidates)
    rng = np.random.default_rng(1313)
    ids = np.arange(len(y))
    null = []
    while len(null) < 9999:
        donors = rng.permutation(ids)
        if (donors != ids).all():
            null.append(scores[ids, donors].mean())
    return reference(np.array(null), scores.diagonal().copy().mean())


def alignment(q, y, run, draws=999):
    # Rank differences cancel the common positive-rank offset. Shuffling labels
    # leaves the denominator fixed. Reduce along the same axis for every draw.
    rng = np.random.default_rng(1312)
    groups = [(i, np.flatnonzero(row == k)) for i, row in enumerate(run) for k in np.unique(row)]
    labels = np.broadcast_to(y, (draws+1, *y.shape)).copy()
    for row in labels[1:]:
        for i, g in groups:
            row[i, g] = rng.permutation(y[i, g])
    k = y.sum(axis=1)
    denom = k*(y.shape[1]-k)
    results = {}
    for key in PRIMARY:
        a, b = key.split("-")
        delta = rankdata(q[a], axis=1) - rankdata(q[b], axis=1)
        values = (((labels*delta).sum(axis=2))/denom).mean(axis=1)
        results[key] = reference(values[1:], values[0])
    return results


def sensitivity(q, y, clean):
    omitted = ~clean
    if omitted.any() and (omitted.sum() < 10 or omitted.any(axis=1).sum() < 5):
        return None
    if any(np.unique(v[m]).size < 2 for v, m in zip(y, clean)):
        return None
    out = {}
    for key in PRIMARY:
        a, b = key.split("-")
        gains = []
        for target, l, r, keep in zip(y, q[a], q[b], clean):
            t, l, r = target[keep], l[keep], r[keep]
            gains.append([auc(t, l)-auc(t, r), ((r-t)**2-(l-t)**2).mean()])
        out[key] = dict(zip(("auc_gain", "brier_improvement"), map(float, np.mean(gains, axis=0))))
    return out


def decision(arms, paired, tests, match):
    results = {}
    for key in PRIMARY:
        arm = key[0]
        gain = paired[key]["auc_gain"]
        checks = dict(min_gain=gain["mean"] >= .01, lower_positive=gain["ci95"][0] > 0,
                      alignment=tests[key]["tail"] <= .05,
                      brier=paired[key]["brier_improvement"]["mean"] >= -.002,
                      ece=arms[arm]["ece"] <= .10,
                      eye=paired[arm+"-eye"+arm]["auc_gain"]["ci95"][0] > 0)
        if arm == "A":
            checks["same_calibration"] = paired["A-Vonly"]["auc_gain"]["ci95"][0] > 0
        results[key] = dict(checks=checks, passed=all(checks.values()))
    results["person_matching"] = results["A-C"]["passed"] and match["tail"] <= .05
    return results


def analyse(pairs, expected):
    inputs, y, run, clean = split(pairs, expected)
    q, candidates = predict(*inputs)
    boot = np.random.default_rng(1311).integers(0, 16, size=(10000, 16))
    aucs = {k: auc(y, pred) for k, pred in q.items()}
    losses = {k: ((pred-y)**2).mean(axis=1) for k, pred in q.items()}
    arms = {k: dict(auc=interval(aucs[k], boot), brier=interval(losses[k], boot), ece=ece(y, q[k]))
            for k in q}
    paired = {}
    for key in PAIRS:
        a, b = key.split("-")
        paired[key] = dict(auc_gain=interval(aucs[a]-aucs[b], boot),
                           brier_improvement=interval(losses[b]-losses[a], boot))
    matched = matching(candidates, y)
    tests = alignment(q, y, run)
    require(matched["observed"] == arms["A"]["auc"]["mean"] and all(
        abs(tests[k]["observed"]-paired[k]["auc_gain"]["mean"]) < 1e-12 for k in PRIMARY), "controls")
    return dict(status="scored", people=len(y), evaluation_rows=y.size, errors=int(y.sum()),
                arms=arms, paired=paired, alignment=tests, matching=matched,
                feedback_sensitivity=sensitivity(q, y, clean),
                verdicts=decision(arms, paired, tests, matched))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    name = parser.parse_args(argv).output
    try:
        for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                  "HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
            require(os.getenv(k) == ("-1" if "DEVICES" in k else "1"), "CPU masks")
        spec = pins()
        code = sha(HERE / "run.py")
        root = Path(os.getenv("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        require(re.fullmatch("[a-z][a-z0-9-]{0,47}", name), "output name")
        out = root / "derived" / HERE.name / name
        require(out.resolve() == out and not out.is_relative_to(ROOT), "output location")
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        import mne
        pairs, recheck = load(root / "raw/iwane2023", spec)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = analyse(pairs, spec["expected_errors"])
        recheck()
        require(pins() == spec and sha(HERE / "run.py") == code, "source changed")
        result["provenance"] = dict(archive_sha256=spec["data"]["sha256"], freeze_sha256_lf=LOCK,
                                    run_sha256_lf=code, python=platform.python_version(),
                                    numpy=np.__version__, scipy=scipy.__version__, mne=mne.__version__)
        payload = json.dumps(result, allow_nan=False, indent=2, sort_keys=True)
        with (out / "aggregate.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(payload + "\n")
        print(json.dumps(result["verdicts"]))
        return 0
    except Exception as error:
        reason = str(error) if isinstance(error, Invalid) else "input or computation"
        print(json.dumps(dict(status="invalid", gate=reason)))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
