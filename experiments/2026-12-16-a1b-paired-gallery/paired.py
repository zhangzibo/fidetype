"""Registered two-image CPU analysis. Reads four frozen score archives only."""

import argparse
import json
import os
from pathlib import Path
from runpy import run_path as _run_path

import numpy as np
from scipy.stats import beta

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]


CONDITIONS = ("test", "N1", "N2", "N3")
CAL_ROWS = {"val": 2000, "order": 1000, "certify": 2000}
TEST_ROWS = {**dict.fromkeys(CONDITIONS, 4000), "avg80": 200, "early": 2000, "late": 2000}


def scores(path, *, calibration):
    rows = CAL_ROWS if calibration else TEST_ROWS
    labels = ("order", "certify") if calibration else ("test", "early", "late")
    expected = {k + "_sim" for k in rows} | {k + "_img" for k in labels}
    keep = ("order",) if calibration else CONDITIONS
    result = {}
    with np.load(path, allow_pickle=False) as data:
        if sorted(data.files) != sorted(expected):
            raise ValueError("unexpected archive layout")
        for k in labels:
            y = data[k + "_img"]
            if y.shape != (rows[k],) or y.dtype.kind not in "iu":
                raise ValueError("invalid image index array")
            if not calibration and not np.array_equal(y, np.repeat(np.arange(200), rows[k] // 200)):
                raise ValueError("unexpected test row order")
        for k, n in rows.items():
            x = data[k + "_sim"]
            if x.shape != (n, 200) or x.dtype.kind != "f":
                raise ValueError("invalid score matrix")
            x = x.astype(np.float64, copy=False)
            if not np.all(np.isfinite(x)) or np.abs(x).max() > 1.000001:
                raise ValueError("invalid cosine")
            if k in keep:
                result[k] = x
    return result


def cutoff(order):
    return float(np.sort(np.abs(order[:, 0] - order[:, 1]))[949])


def decide(left, right, threshold):
    """Return column 0 or 1, or -1 for abstention. No labels enter this rule."""
    gap = left - right
    return np.where((gap != 0) & (np.abs(gap) >= threshold), gap < 0, -1)


def pair_counts(matrix, pairs, threshold):
    # Rows are image-major, 20 units per image. Index both columns in
    # the same fixed order for both source images in each gallery.
    blocks = matrix.reshape(200, 20, 200)
    left = blocks[pairs, :, pairs[:, :1]]
    right = blocks[pairs, :, pairs[:, 1:]]
    decisions = decide(left, right, threshold)
    committed = decisions >= 0
    wrong = committed & (decisions != np.arange(2)[None, :, None])
    return committed.sum(axis=(1, 2)), wrong.sum(axis=(1, 2))


def rate(numerator, denominator, draws):
    k, n = int(numerator.sum()), int(denominator.sum())
    upper = 1.0 if k == n else float(beta.ppf(0.95, k + 1, n - k))
    den = denominator[draws].sum(axis=1)
    ratios = np.divide(numerator[draws].sum(axis=1), den, out=np.ones(len(den)), where=den > 0)
    return {"count": k, "total": n, "rate": k / n if n else None, "cp_upper": upper,
            "pair_upper": float(np.sort(ratios)[9499])}


def summarize(commits, wrong, draws, *, real):
    units = np.full(100, 40)
    selection = rate(commits, units, draws)
    conditional = rate(wrong, commits, draws)
    checks = conditional if real else selection
    failures = []
    if real and selection["rate"] < 0.05:
        failures.append("selection below 5%")
    for key, limit in (("rate", 0.10), ("cp_upper", 0.20), ("pair_upper", 0.20)):
        if checks[key] is None or checks[key] > limit:
            failures.append(("conditional error " if real else "null selection ") + key)
    return {"commits": selection, "wrong": rate(wrong, units, draws),
            "conditional": conditional, "failures": failures}


def study(root):
    folders = [root / f"sub-{i:02d}" for i in (1, 2)]
    thresholds = tuple(cutoff(scores(d / "scores_cal.npz", calibration=True)["order"]) for d in folders)
    pairs = np.random.Generator(np.random.PCG64(1615)).permutation(200).reshape(100, 2)
    draws = np.random.Generator(np.random.PCG64(0)).integers(100, size=(10_000, 100))
    results = []
    for folder, threshold in zip(folders, thresholds):
        matrices = scores(folder / "scores_test.npz", calibration=False)
        rows = {k: summarize(*pair_counts(matrices[k], pairs, threshold), draws, real=k == "test")
                for k in CONDITIONS}
        results.append({"cutoff": threshold, "conditions": rows,
                        "passed": all(not row["failures"] for row in rows.values())})
    return {"registration": "ea2f2987", "people": results, "passed": all(r["passed"] for r in results)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="write aggregate summary.json beside this script")
    args = parser.parse_args()
    data = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    summary = study(data / "derived" / "a1-things-eeg2")
    text = json.dumps(summary, indent=2, allow_nan=False) + "\n"
    if args.save:
        with _staged(Path(__file__).with_name("summary.json")) as _tmp:
            _tmp.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
