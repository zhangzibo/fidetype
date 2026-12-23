"""Offline listening direction check. No events or per-listener results leave memory."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
STARTS = (*range(10, 290, 10), *range(310, 590, 10))
LEFT = ("P3", "P7", "PO3", "PO7", "O1")
RIGHT = ("P4", "P8", "PO4", "PO8", "O2")
FS = 128


def require(value):
    if not value:
        raise ValueError("study input or output check failed")


def inventory(folder, pins):
    paths = sorted(folder.glob("*.mat"))
    require(len(paths) == len(pins) == 13)
    for path, (size, digest) in zip(paths, pins, strict=True):
        require(path.stat().st_size == size)
        with path.open("rb") as stream:
            require("md5:" + hashlib.file_digest(stream, "md5").hexdigest() == digest)
    return paths


def log_power(windows, lo, hi):
    n = windows.shape[1]
    x = windows - windows.mean(axis=1, keepdims=True)
    z = np.fft.rfft(x * np.hanning(n)[None, :, None], axis=1)
    hz = np.fft.rfftfreq(n, 1 / FS)
    power = np.sum(abs(z[:, (hz >= lo) & (hz <= hi)]) ** 2, axis=1)
    return np.log(np.maximum(power, 1e-20))


def features(samples, labels, n_eeg=64):
    require(samples.shape == (600 * FS, n_eeg + 4) and np.isfinite(samples).all())
    require(len(set(labels)) == len(labels) == n_eeg + 4 and labels[n_eeg:] == ["EXG3", "EXG4", "EXG5", "EXG6"])
    cols = [labels.index(label) for label in LEFT + RIGHT]
    windows = np.stack([samples[t * FS:(t + 10) * FS] for t in STARTS]).astype(float)
    windows -= windows[:, :, :n_eeg].mean(axis=2, keepdims=True)
    alpha = log_power(windows[:, :, cols], 8, 12)
    score = alpha[:, 5:].mean(axis=1) - alpha[:, :5].mean(axis=1)
    eye = windows[:, :, n_eeg:]
    diffs = np.stack([eye[:, :, a] - eye[:, :, b]
                      for a, b in itertools.combinations(range(4), 2)], axis=2)
    signals = np.concatenate((eye, diffs), axis=2)
    return np.column_stack([score, signals.mean(axis=1), signals.std(axis=1),
                            log_power(signals, 1, 4), log_power(signals, 8, 12)])


def trials(z, complete=False, common=None):
    require(z["fs"] == FS)
    names = list(z["conditionID"])
    result = []
    for order, side in enumerate(("right", "left"), start=1):
        name = f"NoVisuals{order}"
        require(names.count(name) == 1)
        i = names.index(name)
        require(z["initAttention"][i] == side)
        require(np.array_equal(z["randomization"][i]["switch_times"], 300))
        channels = z["metadata"][i]["FileHeader"]["Channels"]
        labels = [c["Label"].strip() for c in channels]
        if common is not None:
            x = z["data"][i]
            count = 68 if "P9" in labels else 67
            require(len(labels) == count and x.shape == (600 * FS, count) and np.isfinite(x).all())
            if count == 68:
                x = np.delete(x, labels.index("P9"), axis=1)
                labels.remove("P9")
            common.append((labels, count))
            result.append(features(x, labels, 63))
            continue
        require(len(set(labels)) == len(labels) == 68 and labels[64:] == ["EXG3", "EXG4", "EXG5", "EXG6"])
        require(set(LEFT + RIGHT).issubset(labels))
        if complete and z["data"][i].shape == (600 * FS, 67):
            continue
        result.append(features(z["data"][i], labels))
    if complete and not result:
        return None
    require(len(result) == 2)
    return np.stack(result)


def verify_common(common):
    require(len(common) == 26 and all(labels == common[0][0] for labels, _ in common))
    pairs = np.array([n for _, n in common]).reshape(13, 2)
    require((pairs[:, 0] == pairs[:, 1]).all() and sorted(pairs[:, 0]) == [67] + [68] * 12)


def load_one(path, complete, common=None):
    return trials(loadmat(path, simplify_cells=True,
                          variable_names=["conditionID", "fs", "metadata", "initAttention",
                                          "randomization", "data"]), complete, common)


def ridge(train, target, test):
    mu = train.mean(axis=0)
    sd = train.std(axis=0)
    sd[sd == 0] = 1
    x = (train - mu) / sd
    intercept = target.mean(axis=0)
    weights = np.linalg.solve(x.T @ x + 10 * np.eye(x.shape[1]), x.T @ (target - intercept))
    return (test - mu) / sd @ weights + intercept


def fold(data, y, held):
    other = np.arange(len(data)) != held
    train = data[other].reshape(-1, 41)
    target = y[other].reshape(-1)
    test = data[held].reshape(-1, 41)
    combined = ridge(train, target, test)
    estimates = ridge(train[:, 1:], np.column_stack([target, train[:, 0]]), test[:, 1:])
    return np.column_stack([test[:, 0], estimates[:, 0], combined,
                            test[:, 0] - estimates[:, 1]]).reshape(2, 56, 4)


def auc(values, y):
    difference = values[y, None, :] - values[~y][None, :, :]
    return ((difference > 0) + 0.5 * (difference == 0)).mean(axis=(0, 1))


def exact_tail(scores):
    masks = np.array(list(itertools.product([False, True], repeat=len(scores))))
    null = np.where(masks, 1 - scores, scores).mean(axis=1)
    return float(np.mean(null >= scores.mean() - 1e-12))


def evaluate(data, complete=False):
    n = 12 if complete else 13
    require(data.shape == (n, 2, 56, 41) and np.isfinite(data).all())
    early = np.array(STARTS) < 300
    y = np.tile(np.stack([early, ~early]), (n, 1, 1))
    predictions = np.stack([fold(data, y, h) for h in range(n)])
    require(np.isfinite(predictions).all())
    scores = np.array([[auc(x, t) for x, t in zip(pair, labels, strict=True)]
                       for pair, labels in zip(predictions, y, strict=True)])
    schedules = scores[:, :, 0].mean(axis=0)
    per = scores.mean(axis=1)
    p = exact_tail(per[:, 0])
    metrics = np.column_stack([per, per[:, 2] - per[:, 1]])
    draws = np.random.default_rng(331).integers(n, size=(10000, n))
    lo, hi = np.percentile(metrics[draws].mean(axis=1), [2.5, 97.5], axis=0)
    names = ("fixed", "eyes", "combined", "residual", "combined_minus_eyes")
    estimates = {name: dict(mean=float(m), low=float(a), high=float(b))
                 for name, m, a, b in zip(names, metrics.mean(axis=0), lo, hi, strict=True)}
    passed = lo[0] > .5 and lo[3] > .5 and schedules.min() > .5 and p <= .05 and lo[4] > 0
    return dict(listeners=n, trials=2 * n, windows=int(y.size), estimates=estimates,
                fixed_by_schedule=schedules.tolist(), p=p, passed=bool(passed))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--complete-channels", action="store_true")
    mode.add_argument("--common-reference", action="store_true")
    args = parser.parse_args()
    common = [] if args.common_reference else None
    if args.common_reference:
        note = (HERE / "amendment-2.md").read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(note).hexdigest() == (HERE / "amendment-2.sha256").read_text().split()[0])
    if args.complete_channels:
        note = (HERE / "amendment-1.md").read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(note).hexdigest() == (HERE / "amendment-1.sha256").read_text().split()[0])
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", args.output))
    require(all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
    require(os.environ.get("OMP_NUM_THREADS") == "1")
    base = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve()
    require(HERE.parents[1] not in [base, *base.parents])
    folder = base / "raw" / "ghost-covert-11058711"
    out = base / "derived" / HERE.name / args.output
    require(out.resolve().is_relative_to(base))
    out.mkdir(parents=True, exist_ok=False)
    lock = json.loads((HERE / "freeze.json").read_bytes())
    plan = (HERE / "prereg.md").read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(plan).hexdigest() == lock["prereg"])
    paths = inventory(folder, lock["files"])
    rows = []
    for path in paths:
        pair = load_one(path, args.complete_channels, common)
        if pair is not None:
            rows.append(pair)
        print("processed", len(rows), flush=True)
    if common is not None:
        verify_common(common)
    report = evaluate(np.stack(rows), args.complete_channels)
    require(paths == inventory(folder, lock["files"]))
    payload = json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
    (out / "aggregate.json").write_bytes(payload.encode())
    print("scored")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("study stopped: " + type(exc).__name__) from None
