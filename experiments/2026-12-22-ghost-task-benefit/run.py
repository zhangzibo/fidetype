"""Private, offline symbol-list replay. See prereg.md at 4cb02e6d."""
import argparse
import contextlib
import copy
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import sys
import warnings

import numpy as np
import scipy
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
C6 = HERE.with_name("2026-12-20-ghost-deciding")
LOCK = "6cb95338d09b6445e39744921dcd3ccee3b6657789a0815592d6c3eecdb9cad3"
ARMS = ("Order", "Fixed", "Position", "Eye", "EEG", "Combined")
PAIRS = [("Combined", a) for a in ARMS[:-1]] + [("Eye", "Fixed"), ("EEG", "Fixed")]
GROUP = np.repeat(np.arange(100) % 5, 10)
POSITION = np.tile(np.eye(10)[:, 1:], (100, 1))

sys.path.insert(0, str(ROOT / "src"))
try:
    from fidetype.ghost.detectors import errp, p300
finally:
    sys.path.pop(0)


def require(ok):
    if not ok:
        raise ValueError("study gate failed")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return sha(path.read_bytes().replace(b"\r\n", b"\n"))


def verify():
    require(all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
    require(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
    lock = HERE / "freeze.json"
    require(lf(lock) == LOCK)
    spec = json.loads(lock.read_bytes())
    for path, digest in spec["sha256_lf"].items():
        require(lf(ROOT / path) == digest)
    for mod in (p300, errp):
        require(Path(mod.__file__).resolve() == ROOT / "src" / (mod.__name__.replace(".", "/") + ".py"))
    require(tuple(spec["analysis"]["arms"]) == ARMS)
    return spec, {p: lf(HERE / p) for p in ("run.py", "test_task_benefit.py")}


def sync_function():
    spec = importlib.util.spec_from_file_location("_benefit_c6", C6 / "run.py")
    module = importlib.util.module_from_spec(spec)
    with warnings.catch_warnings():
        spec.loader.exec_module(module)
    return module.sync_check


def local(root, rel):
    path = root / rel
    require(path.resolve(strict=True) == path and root in path.parents)
    return path


def relative(name):
    name = name.replace("\\", "/").removeprefix("./")
    for prefix in ("raw/ds006593/", "ds006593/"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    require(":" not in name and all(p not in ("", "..", ".") for p in name.split("/")))
    return name


def inventory(root, spec):
    """Check the two pinned lists and every file without decoding recordings."""
    base = local(root, spec["root"])
    sizes, hashes = {}, {}
    for key, entries in (("manifest", sizes), ("checksum_list", hashes)):
        b = local(root, spec[key]).read_bytes()
        require(sha(b) == spec[key + "_sha256"])
        for i, line in enumerate(b.decode("utf-8-sig").splitlines()):
            if key == "manifest":
                name, length, md5 = line.split("\t")
                if i == 0 and not length.isdecimal():
                    continue
                require(re.fullmatch("[a-fA-F0-9]{32}", md5.strip('"')) and length.isdecimal())
                value = int(length)
            else:
                value, name = line.split(maxsplit=1)
                name = name.removeprefix("*")
                require(re.fullmatch("[a-f0-9]{64}", value))
            name = relative(name)
            require(name not in entries)
            entries[name] = value
    require(sizes.keys() == hashes.keys() and len(sizes) == spec["files"]
            and sum(sizes.values()) == spec["bytes"])
    paths = {local(base, name) for name in sizes}
    require(len(paths) == len(sizes))
    for name in sorted(sizes):
        path = base / name
        require(path.stat().st_size == sizes[name])
        with path.open("rb") as src:
            require(hashlib.file_digest(src, "sha256").hexdigest() == hashes[name])
    return base, paths


def roster(base, paths, stage):
    passed, failed = (stage["sync"][k] for k in ("passed", "failed"))
    directories = {p.name for p in base.glob("sub-*") if p.is_dir()}
    require(len(passed) == stage["n_people_used"] == 6 and len(failed) == 15
            and len(directories) == stage["n_people_total"] == 21
            and set(passed + failed) == directories
            and stage["n_flashes"] == 6000 and stage["n_targets"] == 540)
    for key in sorted(passed):
        sub = local(base, key)
        header, = sub.rglob("*_eeg.vhdr")
        eye, = sub.rglob("*_eyetracking.tsv")
        events = header.with_name(header.name.removesuffix("_eeg.vhdr") + "_events.tsv")
        require({header, header.with_suffix(".eeg"), header.with_suffix(".vmrk"), events, eye} <= paths)
        yield header, events, eye


def read_eeg(header, channels):
    import mne

    # BrainVision resolves these companion names from the header.
    text = header.read_text(encoding="latin1")
    for field, suffix in (("DataFile", ".eeg"), ("MarkerFile", ".vmrk")):
        names = re.findall(r"(?im)^\s*" + field + r"\s*=\s*([^\r\n]+)", text)
        require(len(names) == 1 and names[0].strip() == header.with_suffix(suffix).name)
    with mne.io.read_raw_brainvision(header, preload=True, verbose="ERROR") as raw:
        require(raw.info["sfreq"] == 300 and sorted(raw.ch_names) == sorted(channels))
        eeg = raw.get_data(picks=[raw.ch_names.index(k) for k in channels]) * 1e6
    require(eeg.dtype == np.float64 and len(eeg) == 19 and np.isfinite(eeg).all())
    return eeg


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        require(rows.fieldnames and len(set(rows.fieldnames)) == len(rows.fieldnames))
        yield from rows


def flashes(rows, positions, n_samples):
    by_time = {}
    for row in rows:
        sample = float(row["sample"])
        require(sample.is_integer())
        by_time.setdefault(int(sample), []).append(row["trial_type"])
    samples, labels, symbols = [], [], []
    for sample, kinds in sorted(by_time.items()):
        flags = [v for v in kinds if v in ("target", "nontarget")]
        if not flags:
            continue
        require(len(flags) == 1 and len(kinds) == 2)
        symbol, = [v for v in kinds if v != flags[0]]
        require(symbol in positions)
        samples.append(sample)
        labels.append(int(flags[0] == "target"))
        symbols.append(symbol)
    times = np.asarray(samples, dtype=np.int64)
    require(len(times) == 1000 and times[0] >= 0 and times[-1] + 240 <= n_samples)
    require(np.array_equal(np.flatnonzero(np.diff(times) > 300) + 1, np.arange(10, 1000, 10)))
    xy = np.array([positions[s] for s in symbols], dtype=float)
    require(xy.shape == (1000, 2) and np.isfinite(xy).all())
    ids = np.unique(symbols, return_inverse=True)[1].reshape(100, 10)
    y = np.asarray(labels).reshape(100, 10)
    require((y.sum(1) <= 1).all())
    for group, truth in zip(ids, y):
        require(len(set(group)) >= 3 and len(set(zip(group, truth))) == len(set(group)))
    return times, ids, xy, y.ravel()


def aligned_eye(path, eeg, channels, sync):
    names = ("lsl_timestamp", "left_x", "right_x", "left_y", "right_y")
    data = np.genfromtxt(path, delimiter="\t", names=True, usecols=names, encoding="utf-8-sig")
    t = data[names[0]] - data[names[0]][0]
    require(np.isfinite(t).all() and t[-1] > 0 and (np.diff(t) >= 0).all())
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Mean of empty slice", RuntimeWarning)
        xy = np.column_stack([np.nanmean([data["left_" + c], data["right_" + c]], axis=0)
                              for c in "xy"])
    require(not np.isinf(xy).any() and np.isfinite(xy[:, 0]).any())
    result = sync(eeg, channels, 300., t, xy[:, 0])
    require(result["pass"] and abs(result["r"]) >= .10
            and abs(result["lag_h1"] - result["lag_h2"]) <= .1 + 1e-9
            and np.isfinite(result["lag"]))
    return t + result["lag"], xy


def gaze_windows(samples, clock, xy):
    # Use half-open intervals in the aligned clock. Keep missing means missing.
    bounds = np.searchsorted(clock, samples[:, None] / 300 + np.array([0., .3, .8]))
    out = np.full((len(samples), 2, 2), np.nan)
    for i, edges in enumerate(bounds):
        for j in range(2):
            w = xy[edges[j]:edges[j + 1]]
            count = np.isfinite(w).sum(axis=0)
            np.divide(np.nansum(w, axis=0), count, out=out[i, j], where=count > 0)
    return out


def scalp_windows(samples, eeg):
    blocks = samples.reshape(-1, 10)
    require((np.diff(samples) > 0).all() and samples[0] >= 0 and samples[-1] + 240 <= eeg.shape[1]
            and (blocks[1:, 0] >= blocks[:-1, -1] + 240).all())
    sos = signal.butter(4, [.5, 15.], btype="bandpass", fs=300., output="sos")
    result = []
    for group in blocks:
        x = signal.sosfiltfilt(sos, eeg[:, group[0]:group[-1]+240], axis=1)
        epochs = np.stack([x[:, s:s+240] for s in group - group[0]])
        result.append(p300.bin_features(epochs, 300., (0., .8), 16))
    features = np.concatenate(result)
    require(features.shape == (len(samples), 304) and np.isfinite(features).all())
    return features


def eye_features(gaze, positions, y, fit):
    targets = fit & (y == 1)
    error = gaze[targets, 0] - positions[targets]
    offset = [np.median(v[np.isfinite(v)]) if np.isfinite(v).any() else 0. for v in error.T]
    delta = gaze - offset - positions[:, None, :]
    distances = np.hypot(delta[:, :, 0], delta[:, :, 1]) / .11
    return np.column_stack([distances, np.isnan(distances)])


def standardize(x, fit):
    require(not np.isinf(x).any())
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Mean of empty slice|Degrees of freedom", RuntimeWarning)
        mu, sd = np.nanmean(x[fit], axis=0), np.nanstd(x[fit], axis=0)
    mu = np.where(np.isnan(mu), 0., mu)
    sd = np.where(sd > 1e-12, sd, 1.)
    z = (np.where(np.isnan(x), mu, x) - mu) / sd
    require(np.isfinite(z).all())
    return z


def cross_fit(x, y, fit, channels):
    def lda(train, predict):
        require(not (train & predict).any() and np.unique(y[train]).size == 2)
        model = p300.P300Detector(channels, 300.).fit_lda(x[train], y[train])
        require(all(np.isfinite(v).all() for v in (model.w, model.b, model.mu, model.sd)))
        return model.score_features(x[predict])

    s = np.full(len(y), np.nan)
    for g in np.unique(GROUP[fit]):
        s[GROUP == g] = lda(fit & (GROUP != g), GROUP == g)
    s[~fit] = lda(fit, ~fit)
    require(np.isfinite(s).all())
    return s


def calibrated(x, y, fit, cal, test):
    z = standardize(x, fit)
    w, b = errp.logistic_fit(z[fit], y[fit], lam=.01, balanced=True)
    logits = errp.logistic_score(z, w, b)
    a, c = errp.platt_fit(logits[cal], y[cal])
    require(all(np.isfinite(v).all() for v in (w, b, logits, a, c)))
    p = errp.platt_apply(logits[test], a, c)
    require(((p >= 0.) & (p <= 1.)).all())
    return p


def roles(k):
    require(k in range(5))
    test, cal = GROUP == k, GROUP == (k + 1) % 5
    return ~(test | cal), cal, test


def fold_scores(k, gaze, positions, scalp, y, channels):
    fit, cal, test = roles(k)
    require(all(np.unique(y[mask]).size == 2 for mask in (fit, cal, test)))
    eye = eye_features(gaze, positions, y, fit)
    eeg = cross_fit(scalp, y, fit, channels)
    fixed = y[~test].reshape(80, 10).sum(0)
    parts = (POSITION, np.column_stack((POSITION, eye)), np.column_stack((POSITION, eeg)),
             np.column_stack((POSITION, eye, eeg)))
    predictions = [calibrated(z, y, fit, cal, test) for z in parts]
    return np.stack([np.tile(-np.arange(10), 20), np.tile(fixed, 20),
                     *predictions]).reshape(len(ARMS), 20, 10)


def predict_person(paths, positions, channels, sync):
    header, events, eye = paths
    eeg = read_eeg(header, channels)
    clock, xy = aligned_eye(eye, eeg, channels, sync)
    samples, symbols, display, y = flashes(table(events), positions, eeg.shape[1])
    gaze = gaze_windows(samples, clock, xy)
    scalp = scalp_windows(samples, eeg)
    scores = np.full((len(ARMS), 100, 10), np.nan)
    for k in range(5):
        scores[:, k::5] = fold_scores(k, gaze, display, scalp, y, channels)
    require(np.isfinite(scores).all())
    return scores, symbols, y.reshape(100, 10)


def rank(scores, symbols):
    """Return flash indices for three distinct symbols. Truth is unavailable here."""
    order = np.argsort(-scores, axis=-1, kind="stable")
    ordered = np.take_along_axis(symbols, order, axis=-1)
    keep = np.ones_like(ordered, bool)
    for j in range(1, 10):
        keep[..., j] = (ordered[..., :j] != ordered[..., j, None]).all(axis=-1)
    require((keep.sum(axis=-1) >= 3).all())
    return order[keep & (keep.cumsum(axis=-1) <= 3)].reshape(*order.shape[:-1], 3)


def hits(scores, symbols, y):
    selected = rank(scores, symbols)
    truth = np.take_along_axis(y, selected, axis=-1)
    return np.logical_or.accumulate(truth, axis=-1)


def alignment_control(combined, symbols, y, observed):
    # Table indexes are recipient and donor. Rebuild each possible pair once.
    table = np.empty((6, 5, 20, 20), dtype=np.int64)
    for i in range(6):
        for k in range(5):
            donor = np.broadcast_to(combined[i, k::5], (20, 20, 10))
            table[i, k] = hits(donor, symbols[i, k::5, None], y[i, k::5, None])[..., 1]
    require(np.trace(table, axis1=-2, axis2=-1).sum() == observed)
    rng = np.random.default_rng(7301)
    permutations = np.array([rng.permutation(20) for _ in range(999 * 6 * 5)]).reshape(999, 6, 5, 20)
    counts = np.take_along_axis(table[None], permutations[..., None], axis=-1).sum(axis=(1, 2, 3, 4))
    return dict(mean_per_100=float(counts.mean() / 6),
                range95_per_100=np.quantile(counts / 6, [.025, .975]).tolist(),
                upper_tail=(1 + int((counts >= observed).sum())) / 1000)


def estimate(person, draws):
    # Each person has 100 attempts, so counts already measure successes per 100.
    return dict(mean=float(person.mean()),
                ci95=np.quantile(person[draws].mean(axis=1), [.025, .975]).tolist())


def decision(arms, diffs, control):
    combined = arms["Combined"]["success_per_100"]["mean"]
    fixed = diffs["Combined - Fixed"]
    passed = (fixed["mean"] >= 5 and fixed["ci95"][0] > 0
              and diffs["Combined - Order"]["ci95"][0] > 0
              and combined > control["range95_per_100"][1])
    return "positive" if passed else "negative"


def summarize(cohort):
    scores, symbols, y = map(np.stack, zip(*cohort, strict=True))
    require(scores.shape == (6, 6, 100, 10) and symbols.shape == y.shape == (6, 100, 10)
            and np.isfinite(scores).all() and np.isin(y, [0, 1]).all()
            and (y.sum(axis=2) <= 1).all() and y.sum() == 540)
    present = y.any(axis=2)
    distinct = 1 + (np.diff(np.sort(symbols, axis=2), axis=2) != 0).sum(axis=2)
    success = hits(scores, symbols[:, None], y[:, None])
    require((success[..., 1:] >= success[..., :-1]).all())
    draws = np.random.default_rng(7302).integers(0, 6, (10000, 6))
    tables = {}
    for k in (1, 2, 3):
        arms, resolved = {}, {}
        for i, name in enumerate(ARMS):
            hit = success[:, i, :, k-1]
            missed = int((present & ~hit).sum())
            absent = int((~present).sum())
            n = int(hit.sum())
            require(n + missed + absent == 600)
            resolved[name] = hit.sum(axis=1)
            arms[name] = dict(attempts=600, slots=600*k, successes=n, absent_misses=absent,
                              present_misses=missed, success_per_100=estimate(resolved[name], draws),
                              present_hit_fraction=n / int(present.sum()))
        diffs = {f"{a} - {b}": estimate(resolved[a] - resolved[b], draws) for a, b in PAIRS}
        tables[str(k)] = dict(arms=arms, differences_pp=diffs,
                              chance_per_100=float((k * present / distinct).sum() / 6))
    primary = tables["2"]
    control = alignment_control(scores[:, -1], symbols, y, primary["arms"]["Combined"]["successes"])
    verdict = decision(primary["arms"], primary["differences_pp"], control)
    full = dict(people=6, inquiries=600, ceiling_per_100=float(present.sum()/6),
                budgets=tables, alignment=control, verdict=verdict)
    return full, redact(full, success, present)


def safe(mask):
    return not mask.any() or (mask.sum() >= 10 and mask.any(axis=1).sum() >= 5)


def redact(full, success, present):
    """Guard the absent/present split, ranking misses and differences between nested budgets."""
    if not safe(present) or not safe(~present):
        return {"status": "suppressed"}
    result = copy.deepcopy(full)
    for i, name in enumerate(ARMS):
        disclosed = []
        for k in (2, 1, 3):
            hit = success[:, i, :, k-1]
            if safe(hit) and safe(present & ~hit) and all(safe(hit ^ other) for other in disclosed):
                disclosed.append(hit)
                continue
            row = result["budgets"][str(k)]
            row["arms"][name] = None
            for a, b in PAIRS:
                if name in (a, b):
                    row["differences_pp"][f"{a} - {b}"] = None
            if k == 2 and name in ("Combined", "Order", "Fixed"):
                result["verdict"] = None
            if k == 2 and name == "Combined":
                result["alignment"] = None
    return result


def c6_stage():
    return json.loads((C6 / "results/aggregate.json").read_bytes())["stage2_targets_ds006593"]


def execute(root, out):
    import mne

    spec, sources = verify()
    data = spec["data"]
    base, paths = inventory(root, data)
    people = list(roster(base, paths, c6_stage()))
    pos = base / "sourcedata/bcipy_metadata/symbol_positions.json"
    require(pos in paths)
    positions = json.loads(pos.read_bytes())
    sync = sync_function()
    with np.errstate(over="raise", divide="raise"):
        cohort = [predict_person(files, positions, data["eeg_channels"], sync) for files in people]
        full, public = summarize(cohort)
    require(inventory(root, data) == (base, paths) and verify() == (spec, sources))
    provenance = dict(plan_commit="4cb02e6d", freeze_sha256_lf=LOCK, sources_sha256_lf=sources,
                      manifest_sha256=data["manifest_sha256"], checksum_list_sha256=data["checksum_list_sha256"],
                      python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                      mne=mne.__version__, alignment_seed=7301, bootstrap_seed=7302)
    result = dict(private=True, provenance=provenance, complete=full, disclosure_checked=public)
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    with (out / "aggregate.json").open("x", encoding="utf-8") as f:
        f.write(payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="fresh private replay name")
    name = parser.parse_args(argv).output
    try:
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        require(re.fullmatch("[a-z0-9][a-z0-9-]{0,47}", name) and not Path(name).is_reserved())
        out = root / "derived" / HERE.name / name
        require(out.resolve() == out and not out.is_relative_to(ROOT))
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            execute(root, out)
    except (Exception, SystemExit):
        print("Invalid replay. Check the registered input, split and output gates.", file=sys.stderr)
        return 1
    print("Complete. Review the private aggregate before disclosure.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
