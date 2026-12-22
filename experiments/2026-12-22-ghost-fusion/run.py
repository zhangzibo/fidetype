"""Offline flash fusion. Only the reviewed CLI may open the private inventories."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import runpy
import sys
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

import numpy as np
import scipy
from scipy import optimize, signal, stats

from fidetype.adapters import edf
from fidetype.ghost.detectors import errp, p300

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = "a4eabb5bc5b1c462d4421444ffa9721a3116065e8038292a8ffb129ca005befc"
C6 = HERE.parent / "2026-12-20-ghost-deciding/run.py"
REPORT = ROOT / "wiki/questions/ghost-deciding-results.md"
SITES = ("Fz", "Cz", "C3", "C4", "Pz")
FRONT = ("Fp1", "Fp2", "F7", "F8")
MONTAGE = "P3 C3 F3 Fz F4 C4 P4 Cz Pz Fp1 Fp2 T3 T5 O1 O2 F7 F8 T6 T4".split()
ARMS = ("E", "P", "R", "EP", "EPR", "EO", "EPO")
CONTROLS = ("sham", "roll")
SEED = 20261222
REPS = 99


def require(condition):
    if not condition:
        raise ValueError("study gate failed")


def finite(x):
    require(np.isfinite(x).all())
    return x


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    path = HERE / "freeze.json"
    require(sha(path) == LOCK)
    spec = json.loads(path.read_bytes())
    for name, digest in spec["sha256_lf"].items():
        require(sha(ROOT / name) == digest)
    for mod in (edf, errp, p300):
        require(Path(mod.__file__).resolve() == ROOT / "src" / (mod.__name__.replace(".", "/") + ".py"))
    return dict(freeze_sha256_lf=LOCK, protocol_sha256_lf=sha(HERE / "prereg.md"),
                software_sha256_lf={f: sha(HERE / f) for f in ("run.py", "test_g7_fusion.py")},
                inventories=spec["private_inventory_sha256"])


def roster():
    text = REPORT.read_text(encoding="utf8")
    line, = (s for s in text.splitlines() if "6 of 21 people pass** (" in s)
    ids = sorted("sub-" + v for v in re.findall(r"\bS\d{3}\b", line))
    require(len(ids) == len(set(ids)) == 6)
    return ids


def inventory(base, lines, manifest=False):
    """Resolve only members of the pinned local release. Never follow list paths outside it."""
    result = {}
    for line in lines:
        if manifest:
            name, size, digest = line.split("\t")
            if not result and size.lower() == "size":
                continue
            size = int(size)
            digest = digest.strip('"')
        else:
            digest, name = line.split(maxsplit=1)
            if not re.fullmatch("[0-9a-fA-F]{64}", digest):
                name, digest = line.rsplit(maxsplit=1)
            name, size = name.lstrip("*"), None
        rel = PurePosixPath(name.replace("\\", "/"))
        require(not rel.is_absolute() and ".." not in rel.parts and ":" not in name)
        # The inventories can include the release directory or start beneath it.
        if base.name in rel.parts:
            head = rel.parts.index(base.name) + 1
            require(base.parts[-head:] == rel.parts[:head])
            rel = PurePosixPath(*rel.parts[head:])
        path = base / rel
        require(path.resolve(strict=True) == path and path.is_file() and path not in result)
        require(re.fullmatch("[0-9a-f]{32}" if manifest else "[0-9a-f]{64}", digest.lower()))
        result[path] = (size, digest.lower())
    return result


def verify_files(base, checksums, count, nbytes, manifest=None):
    checks = inventory(base, checksums)
    require(len(checks) == count and sum(p.stat().st_size for p in checks) == nbytes)
    if manifest is not None:
        sizes = inventory(base, manifest, True)
        require(checks.keys() == sizes.keys())
    for path, (_, expected) in checks.items():
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == expected)
        if manifest is not None:
            require((len(data), hashlib.md5(data, usedforsecurity=False).hexdigest()) == sizes[path])
    return sorted(checks, key=lambda p: p.as_posix())


def inputs(root, pins):
    lists = {}
    for key, expected in pins.items():
        path = root / key
        require(path.resolve(strict=True) == path)
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected)
        lists[path.name] = raw.decode("utf-8-sig").splitlines()
    ds = root / "raw/ds006593"
    files = verify_files(ds, lists["ds006593.sha256"], 243, 646369679, lists["ds006593.manifest.tsv"])
    h = root / "raw/bigp3bci/bigP3BCI-data/StudyH"
    source = verify_files(h, lists["studyH.sha256"], 372, 1544415224)
    pos = ds / "sourcedata/bcipy_metadata/symbol_positions.json"
    require(pos in files)
    people = {}
    for header in (f for f in files if f.name.endswith("_eeg.vhdr")):
        person = header.relative_to(ds).parts[0]
        require(person.startswith("sub-") and person not in people)
        eye, = (f for f in files if f.is_relative_to(ds / person) and f.name.endswith("_eyetracking.tsv"))
        events = header.with_name(header.name.replace("_eeg.vhdr", "_events.tsv"))
        require(events in files)
        for key, ext in (("DataFile", ".eeg"), ("MarkerFile", ".vmrk")):
            value, = re.findall(r"^" + key + r"=(.*)$", header.read_text(encoding="latin1"), re.M)
            require(value.strip() == header.with_suffix(ext).name and header.with_suffix(ext) in files)
        people[person] = (header, eye, events)
    require(len(people) == 21)
    return source, people, pos


def bins(epochs, fs, transfer=False):
    require(epochs.shape[-1] == round(0.8 * fs))
    band, n = ((1, 10), 8) if transfer else ((0.5, 15), 16)
    sos = signal.butter(4, band, "bandpass", fs=fs, output="sos")
    filtered = signal.sosfiltfilt(sos, epochs.astype(float, copy=False), axis=-1)
    return finite(p300.bin_features(filtered, fs, (0, 0.8), n))


def feedback(record):
    labels = record["labels"]
    eeg = ["EEG_" + c for c in SITES]
    require(record["sample_rate"] == 256 and len(set(labels)) == len(labels))
    channels = [labels.index(k) for k in eeg]
    require(all(record["units"][i] == "uV" for i in channels))
    x = finite(record["signal"].astype(float))
    display, selected, target = (x[:, labels.index(k)] for k in
                                 ("DisplayResults", "SelectedTarget", "CurrentTarget"))
    on = display > 0.5
    o = np.flatnonzero(on & ~np.r_[False, on[:-1]])
    changes = np.flatnonzero(np.diff(selected) != 0) + 1
    f = changes[np.searchsorted(changes, o, side="right")]
    require(np.all((o > 0) & (f - o == 176) & (f >= 205) & (f + 205 <= len(x))))
    indices = np.rint([selected[f], target[o - 1]])
    require(np.all((indices >= 1) & (indices <= 72)))
    return x[:, channels].T[:, f[:, None] + np.arange(205)].transpose(1, 0, 2), indices[0] != indices[1]


def lda(x, y):
    require(set(np.unique(y)) == {0, 1})
    return p300.P300Detector(("features",), fs=1).fit_lda(x, y)


def permuted(y, strata, j):
    rng = np.random.default_rng([SEED, 1, j])
    labels = y.copy()
    for rows in strata:
        labels[rows] = rng.permutation(y[rows])
    return labels


def external(files):
    names = ["EEG_" + c for c in SITES] + ["DisplayResults", "SelectedTarget", "CurrentTarget"]
    feats, errors, groups = [], [], []
    for path in files:
        if not path.match("*/SE001/Test/*/*.edf"):
            continue
        condition = path.parent.name
        require(condition in ("CBGazeNo", "CBGaze01", "CBGaze10", "CBGazeReal"))
        epochs, y = feedback(edf.read_edf(path, channels=names))
        feats.append(bins(epochs, 256, True))
        errors.append(y)
        groups.extend([(path.parents[3].name, condition)] * len(y))
    x, y = np.vstack(feats), np.concatenate(errors)
    require(len(feats) == 321 and len({g[0] for g in groups}) == 16)
    require(x.shape == (1926, 40) and y.sum() == 232)
    strata = [np.flatnonzero([g == pair for g in groups]) for pair in sorted(set(groups))]
    return [lda(x, y)] + [lda(x, permuted(y, strata, j)) for j in range(1, REPS + 1)]


def streams(header, eye):
    import mne

    with mne.io.read_raw_brainvision(header, preload=True, verbose="ERROR") as raw:
        require(raw.info["sfreq"] == 300 and raw.ch_names == MONTAGE)
        require(all(raw._orig_units[ch] in ("µV", "μV", "uV") for ch in MONTAGE))
        x = finite(raw.get_data() * 1e6)
    table = np.genfromtxt(eye, delimiter="\t", names=True)
    t = finite(table["lsl_timestamp"] - table["lsl_timestamp"][0])
    require(len(t) > 1 and np.all(np.diff(t) >= 0) and t[-1] > 0)
    gaze = np.array([np.nanmean([table["left_" + c], table["right_" + c]], axis=0)
                     for c in ("x", "y", "pupil")])
    require(not np.isinf(gaze).any() and np.isfinite(gaze[0]).sum() >= 2)
    return x, t, gaze


def align(people, sync):
    passed = {}
    for person in sorted(people):
        x, t, gaze = streams(*people[person][:2])
        result = sync(x, MONTAGE, 300, t, gaze[0])
        if result["pass"]:
            passed[person] = result["lag"]
    require(list(passed) == roster())
    return passed


def events(path, positions, length):
    header, *lines = path.read_text(encoding="utf-8-sig").splitlines()
    cols = header.split("\t")
    i, k = cols.index("sample"), cols.index("trial_type")
    grouped = {}
    for line in lines:
        if line.strip():
            row = line.split("\t")
            grouped.setdefault(int(float(row[i])), []).append(row[k])
    rows = []
    for s, tags in sorted(grouped.items()):
        flags = [v == "target" for v in tags if v in ("target", "nontarget")]
        if not flags or s < 240 or s + 240 > length:
            continue
        label, = flags
        sym, = [v for v in tags if v not in ("target", "nontarget")]
        rows.append((s, positions[sym], label))
    samples, xy, labels = map(np.array, zip(*rows))
    groups = np.r_[0, np.cumsum(np.diff(samples / 300) > 1.0)]
    require(np.array_equal(groups, np.repeat(np.arange(100), 10)))
    require(xy.shape == (1000, 2))
    return samples, finite(xy.astype(float)), labels


def eye_rows(t, gaze, samples, xy):
    rows = []
    floor = -np.inf
    for i, s in enumerate(samples / 300):
        if i and i % 10 == 0:
            floor = samples[i - 1] / 300 + 1

        def window(a, b):
            lo, hi = np.searchsorted(t, [max(floor, s + a), s + b])
            return gaze[:, lo:hi]

        early = np.nanmean(window(0, .3)[:2], axis=1)
        late = np.nanmean(window(.3, .8)[:2], axis=1)
        pupil = np.nanmean(window(.3, 1)[2]) - np.nanmean(window(-.2, 0)[2])
        x = window(0, .8)[0]
        missing = 1.0 if not len(x) else np.mean(~np.isfinite(x))
        speed = np.nanmean(np.hypot(*np.diff(window(0, .5)[:2]))) * 60 / .11
        rows.append([*early, *late, *xy[i], pupil, missing, speed])
    return np.asarray(rows)


def destination(paths, lag, positions, models, power):
    x, t, gaze = streams(*paths[:2])
    s, xy, y = events(paths[2], positions, x.shape[1])
    eye = eye_rows(t + lag, gaze, s, xy)
    epochs = x.T[s[:, None] + np.arange(240)].transpose(0, 2, 1)
    r = bins(epochs[:, [MONTAGE.index(c) for c in SITES]], 300, True)
    transfer = finite(np.column_stack([m.score_features(r) for m in models]))
    p = bins(epochs, 300)
    indices = [MONTAGE.index(c) for c in FRONT]
    o = np.column_stack([p.reshape(len(y), 19, 16)[:, indices].reshape(len(y), -1),
                         np.stack([power(e[indices], 300) for e in epochs])])
    return eye, p, finite(o), transfer, y


def checked_minimize(*args, **kwargs):
    result = optimize.minimize(*args, **kwargs)
    require(result.success)
    return result


# The pinned functions discard optimizer status. Give a private module instance
# a checking scipy wrapper, leaving the imported detector and scipy untouched.
def regression():
    funcs = runpy.run_path(errp.__file__)
    funcs["logistic_fit"].__globals__["optimize"] = SimpleNamespace(minimize=checked_minimize)
    return SimpleNamespace(**{k: funcs[k] for k in ("logistic_fit", "platt_fit")})


REG = regression()


def logistic(x, fit, yfit):
    require(set(np.unique(yfit)) == {0, 1})
    mu, sd = np.nanmean(x[fit], axis=0), np.nanstd(x[fit], axis=0)
    z = (x - mu) / np.where(sd > 1e-12, sd, 1)
    z[np.isnan(z)] = 0
    w, b = REG.logistic_fit(finite(z)[fit], yfit, lam=.01, balanced=True)
    return finite(errp.logistic_score(z, w, b))


def base_scores(eye, p, o, train, ytrain, predict):
    delta = eye[:, :2] - eye[:, 4:6]
    offset = np.nanmedian(delta[train[ytrain == 1]], axis=0)
    offset = np.where(np.isfinite(offset), offset, 0)
    d = [np.linalg.norm(eye[:, j:j+2] - offset - eye[:, 4:6], axis=1) / .11 for j in (0, 2)]
    e = logistic(np.column_stack([*d, eye[:, 6:]]), train, ytrain)
    return np.column_stack([e[predict], *(lda(x[train], ytrain).score_features(x[predict]) for x in (p, o))])


def shifts():
    return np.stack([np.random.default_rng([SEED, 2, j]).integers(1, 10, (6, 100))
                     for j in range(1, REPS + 1)], axis=1)


def roll_index(offsets):
    return (10 * np.arange(len(offsets))[:, None] + (np.arange(10) - offsets[:, None]) % 10).ravel()


def roles(n, k):
    fold = np.arange(n) // 10 % 5
    test = np.flatnonzero(fold == k)
    cal = np.flatnonzero(fold == (k + 1) % 5)
    fit = np.flatnonzero((fold != k) & (fold != (k + 1) % 5))
    return fold, fit, cal, test


def fold_predictions(eye, p, o, transfer, y, k, offsets):
    fold, fit, cal, test = roles(len(y), k)
    require(set(np.unique(y[cal])) == {0, 1})
    scores = np.full((len(y), 3), np.nan)
    for group in np.unique(fold[fit]):
        held = fit[fold[fit] == group]
        train = fit[fold[fit] != group]
        scores[held] = base_scores(eye, p, o, train, y[train], held)
    outer = np.r_[cal, test]
    scores[outer] = base_scores(eye, p, o, fit, y[fit], outer)
    e, eeg, ocular = finite(scores).T
    r = transfer[:, 0]
    blocks = dict(E=e, P=eeg, O=ocular, R=r)

    def predict(columns):
        logits = logistic(np.column_stack(columns), fit, y[fit])
        a, c = REG.platt_fit(logits[cal], y[cal], lam=.001)
        finite([a, c])
        return finite(errp.platt_apply(logits[test], a, c))

    predictions = [predict([blocks[key] for key in arm]) for arm in ARMS]
    predictions.extend(predict([e, eeg, sham]) for sham in transfer[:, 1:].T)
    for row in offsets:
        idx = roll_index(row)
        predictions.append(predict([e, eeg[idx], r[idx]]))
    return test, np.column_stack(predictions)


def predict_person(data, offsets):
    pred = np.full((len(data[-1]), len(ARMS) + 2 * len(offsets)), np.nan)
    for k in range(5):
        test, values = fold_predictions(*data, k, offsets)
        require(np.isnan(pred[test]).all())
        pred[test] = values
    require(np.all((pred >= 0) & (pred <= 1)))
    return pred


def auc(y, scores):
    positives = y.sum()
    require(0 < positives < len(y))
    ranks = stats.rankdata(finite(scores), axis=0)
    return (ranks[y].sum(axis=0) - positives * (positives + 1) / 2) / (positives * (len(y) - positives))


def reliability(y, p, *, private_rows=None):
    """Compute all metrics before suppression. Preserve empty bins for internal checks."""
    require(y.shape == p.shape and np.all((p >= 0) & (p <= 1)))
    labels = np.searchsorted(np.arange(1, 10) / 10, p, side="right")
    ece = np.zeros(len(y))
    rows = []
    for j in range(10):
        mask = labels == j
        n, people = int(mask.sum()), int(mask.any(axis=1).sum())
        ece += np.abs(np.where(mask, y - p, 0).sum(axis=1)) / p.shape[1]
        mean = float(p[mask].mean()) if n else None
        obs = float(y[mask].mean()) if n else None
        rows.append(dict(bin=j, count=n, people=people, predicted=mean, observed=obs,
                         gap=obs - mean if n else None, status="reported" if n else "empty"))
    if private_rows is not None:
        private_rows.extend(rows)
    if any(0 < row["people"] < 3 for row in rows):
        rows = [dict(bin=j, status="withheld") if row["count"] else row for j, row in enumerate(rows)]
    return ece, ((y - p) ** 2).mean(axis=1), rows


def interval(estimates):
    return dict(mean=float(estimates[0]), ci95=np.percentile(estimates[1:], [2.5, 97.5]).tolist())


def discrimination(aucs, draws):
    # First row is observed, remaining rows are common whole-person bootstrap draws.
    scores = {k: v[draws].mean(axis=1) for k, v in aucs.items()}
    best = np.maximum.reduce([scores[k] for k in ARMS[:3]])
    gain = interval(scores["EPR"] - best)
    diff = {k: interval(scores["EPR"] - v) for k, v in scores.items() if k not in ("EPR", "raw_R")}
    passed = gain["ci95"][0] > 0
    specific = passed and all(diff[k]["ci95"][0] > 0 for k in ("EP", "EO", "EPO", *CONTROLS))
    return dict(auc={k: interval(v) for k, v in scores.items()},
                best_singles=[k for k in ARMS[:3] if scores[k][0] == best[0]],
                epr_minus_best=gain, epr_minus=diff, gain_pass=passed, specific_pass=specific)


def summarize(truth, predictions, raw, *, private_bins=None):
    y = np.stack(truth).astype(bool)
    pred = np.stack(predictions)
    require(y.shape == (6, 1000) and y.sum() == 540)
    require(pred.shape == (6, 1000, len(ARMS) + 2 * REPS) and np.all((pred >= 0) & (pred <= 1)))
    draws = np.vstack([np.arange(6), np.random.default_rng(SEED).integers(0, 6, (10000, 6))])
    values = np.stack([auc(t, p) for t, p in zip(y, pred, strict=True)])
    aucs = {arm: values[:, j] for j, arm in enumerate(ARMS)}
    aucs["raw_R"] = np.array([auc(t, x) for t, x in zip(y, raw, strict=True)])
    controls = {}
    for name, matrix in zip(CONTROLS, np.split(values[:, len(ARMS):], 2, axis=1), strict=True):
        aucs[name] = matrix.mean(axis=1)
        means = matrix.mean(axis=0)
        controls[name] = dict(range=[float(means.min()), float(means.max())],
                              p95=float(np.percentile(means, 95)),
                              at_least_epr=int((means >= aucs["EPR"].mean()).sum()))
    discrimination_report = discrimination(aucs, draws)
    bins_by_arm, metrics = {}, {"ece": {}, "brier": {}}
    for i, arm in enumerate(ARMS):
        detail = []
        ece, brier, rows = reliability(y, pred[:, :, i], private_rows=detail)
        if private_bins is not None:
            private_bins[arm] = detail
        # Totals and the largest visible count can disclose even a complementary
        # hidden cell. Do not disclose which bins are populated in a withheld arm.
        if any(row["status"] == "withheld" for row in rows):
            rows = [dict(bin=j, status="withheld") for j in range(10)]
        bins_by_arm[arm] = rows
        metrics["ece"][arm] = ece
        metrics["brier"][arm] = brier
    calibration = {}
    for key, metric in metrics.items():
        estimates = {k: v[draws].mean(axis=1) for k, v in metric.items()}
        calibration[key] = dict(by_arm={k: interval(v) for k, v in estimates.items()},
                                epr_minus={k: interval(estimates["EPR"] - estimates[k]) for k in ARMS[:4]})
    ece = calibration["ece"]
    calibration["pass"] = ece["by_arm"]["EPR"]["ci95"][1] <= .05 and ece["epr_minus"]["EP"]["ci95"][1] <= .02
    return dict(outcome="flash target only", people=len(y), flashes=y.size, targets=int(y.sum()),
                source=dict(people=16, selections=1926, errors=232), seed=SEED, replicates=REPS,
                discrimination=discrimination_report, controls=controls,
                calibration=calibration, reliability_bins=bins_by_arm)


def replay(root, info):
    import mne

    files, people, pos = inputs(root, info["inventories"])
    c6 = runpy.run_path(str(C6))
    passed = align(people, c6["sync_check"])
    models = external(files)
    positions = json.loads(pos.read_text(encoding="utf8"))
    truth, predictions, raw = [], [], []
    for (person, lag), offsets in zip(passed.items(), shifts(), strict=True):
        data = destination(people[person], lag, positions, models, c6["band_logpow"])
        predictions.append(predict_person(data, offsets))
        truth.append(data[-1])
        raw.append(data[-2][:, 0])
    private_bins = {}
    result = summarize(truth, predictions, raw, private_bins=private_bins)
    result["versions"] = dict(python=platform.python_version(), numpy=np.__version__,
                              scipy=scipy.__version__, mne=mne.__version__)
    return result, private_bins


def execute(root, tag):
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", tag))
    folder = root / "derived" / HERE.name / tag
    require(folder.resolve() == folder and not folder.is_relative_to(ROOT))
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        info = provenance()
        result, private_bins = replay(root, info)
        require(info == provenance())
        text = json.dumps(dict(status="complete", provenance=info, **result),
                          indent=2, sort_keys=True, allow_nan=False)
        diagnostics = dict(private=True, reliability_bins=private_bins)
        with (folder / "private_reliability.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(diagnostics, indent=2, sort_keys=True, allow_nan=False) + "\n")
        pending = folder / "aggregate.tmp"
        with pending.open("x", encoding="utf8", newline="\n") as f:
            f.write(text + "\n")
        pending.rename(folder / "aggregate.json")
    except Exception as error:
        # Record only the last recognized operation. Reader messages can contain private paths.
        stage = "output"
        tb = error.__traceback__
        while tb:
            name = tb.tb_frame.f_code.co_name
            if name in {"provenance", "inputs", "inventory", "verify_files", "align", "streams",
                        "external", "feedback", "destination", "events", "predict_person", "summarize"}:
                stage = name
            tb = tb.tb_next
        with (folder / "invalid.json").open("x", encoding="utf8") as f:
            json.dump(dict(status="invalid", stage=stage), f)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Fresh private run tag")
    args = parser.parse_args(argv)
    try:
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            require(os.environ.get(key) == "1")
        for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
            require(os.environ.get(key) == "-1")
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            execute(root, args.output)
    except Exception:
        print("Fusion replay failed a study or output gate.", file=sys.stderr)
        return 2
    print("Fusion replay complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
