"""Offline drift analysis on two later visits. Only group estimates leave the scorer."""
import argparse
import hashlib
import io
import json
import os
import platform
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = "2026-12-21-ghost-iwane-fresh"
LOCK = "df461eb05e8c8c89c0915df94f968f64c81669ab6e740f8002b66a9acc403ee3"


def require(condition):
    if not condition:
        raise ValueError("invalid drift input")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify():
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        require(os.environ.get(key) == ("-1" if "DEVICES" in key else "1"))
    lock = (HERE / "freeze.json").read_bytes().replace(b"\r\n", b"\n")
    require(sha(lock) == LOCK)
    pins = json.loads(lock)
    for name, expected in pins["sources"].items():
        require(sha((ROOT / name).read_bytes().replace(b"\r\n", b"\n")) == expected)
    return pins["inputs"], sha(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))


def dates(root, roster):
    require(len(roster) == 16 and roster == sorted(set(roster)))
    items = list(root.glob("[ab][0-9]_*"))
    require(len(items) == 48 and all(p.is_dir() for p in items))
    gaps = []
    for name in roster:
        require(re.fullmatch("[ab][0-9]", name))
        days = sorted(datetime.strptime(p.name.split("_", 1)[1], "%Y%d%m").date()
                      for p in items if p.name.startswith(name + "_"))
        require(len(days) == 3 and len(set(days)) == 3)
        gaps.append([(days[j] - days[0]).days for j in [1, 2]])
    return np.array(gaps)


def metrics(y, p):
    require(len(y) > 0 and y.ndim == 1 and p.shape == y.shape
            and np.array_equal(np.unique(y), [0, 1])
            and np.all((0 <= p) & (p <= 1)))
    error = p.astype(float) - y
    bins = np.searchsorted(np.arange(1, 10) / 10, p, side="right")
    return np.array([np.abs(np.bincount(bins, weights=error)).sum() / len(y),
                     np.mean(error ** 2), error.mean()])


def read(base, pins):
    source = base / "derived" / PARENT
    files = {k: (source / k).read_bytes() for k in pins}
    require({k: sha(v) for k, v in files.items()} == pins)
    people = json.loads(files["epochs_meta.json"])["people"]
    days = dates(base / "raw/iwane2023/extracted/data", people)
    for v, bounds in zip((days[:, 0], days[:, 1] - days[:, 0]),
                         ((24, 63, 46.1), (10, 52, 27.9)), strict=True):
        require((v.min(), v.max(), round(float(v.mean()), 1)) == bounds)
    return files, days


def extract(files, reference):
    data, indices = [], []
    for visit, n in (("S2", 3840), ("S3", 3483)):
        with np.load(io.BytesIO(files[f"per_trial_primary_{visit}.npz"]), allow_pickle=False) as z:
            g, idx, y, p, veto = (z[key] for key in ("person", "index", "y", "M0__p", "M0__abstain"))
        require(all(x.shape == (n,) for x in (g, idx, y, p, veto))
                and np.array_equal(np.unique(g), np.arange(16)) and idx.dtype.kind == "i"
                and idx.min() >= 0 and np.isin(veto, [0, 1]).all())
        parent = reference["primary"][visit]["maps"]["M0"]
        require(abs(np.mean((p - y) ** 2) - parent["brier"]) <= 1e-8
                and abs(veto.mean() - parent["abstain_rate"]) <= 1e-8)
        indices.append([idx[g == i] for i in range(16)])
        data.append([metrics(y[g == i], p[g == i]) for i in range(16)])
    require(np.unique(np.concatenate(indices[0] + indices[1])).size == 7323)
    for a, b in zip(*indices, strict=True):
        require(np.all(np.diff(np.r_[a, b]) > 0))
    return np.stack(data, axis=1)


def slopes(x, y):
    xc = x - x.mean(axis=-1, keepdims=True)
    den = np.sum(xc ** 2, axis=-1)
    return np.divide(30 * np.sum(xc * y, axis=-1), den,
                     out=np.full(den.shape, np.nan), where=den > 0)


def estimate(value, draws):
    valid = draws[np.isfinite(draws)]
    require(np.isfinite(value) and len(valid))
    return dict(mean=float(value), ci95=np.quantile(valid, [.025, .975]).tolist(),
                undefined=int(len(draws) - len(valid)))


def analyse(days, scores):
    require(days.shape == (16, 2) and scores.shape == (16, 2, 3)
            and np.isfinite(scores).all() and np.all(days[:, 1] > days[:, 0]))
    curve = []
    for j in (0, 1):
        order = np.argsort(days[:, j], kind="stable")
        for group, ix in enumerate(np.split(order, [5, 10]), 1):
            values = scores[ix, j]
            rng = np.random.default_rng(1420 + 10 * (j + 2) + group)
            boot = rng.integers(0, len(ix), (10000, len(ix)))
            curve.append(dict(visit=j + 2, group=group, people=len(ix),
                              days=float(days[ix, j].mean()),
                              ece=estimate(values[:, 0].mean(), values[boot, 0].mean(1)),
                              brier=float(values[:, 1].mean()), bias=float(values[:, 2].mean())))
    ix = np.random.default_rng(142).integers(0, 16, (10000, 16))
    x = days[:, 1] - days[:, 0]
    delta = scores[:, 1] - scores[:, 0]
    stats = {}
    for j, key in enumerate(("ece", "brier")):
        y = delta[:, j]
        stats[key] = dict(per_30_days=estimate(slopes(x, y), slopes(x[ix], y[ix])),
                          paired_change=estimate(y.mean(), y[ix].mean(axis=1)),
                          visits=[estimate(v.mean(), v[ix].mean(axis=1)) for v in scores[:, :, j].T])
    observed = stats["ece"]["per_30_days"]
    rng = np.random.default_rng(143)
    null = slopes(np.stack([rng.permutation(x) for _ in range(9999)]), delta[:, 0])
    require(np.isfinite(null).all())
    p = (1 + int(np.sum(null >= observed["mean"] - 1e-12))) / 10000
    return dict(curve=curve, statistics=stats,
                null=dict(draws=len(null), mean=float(null.mean()),
                          range95=np.quantile(null, [.025, .975]).tolist(), upper_tail=p),
                increase=observed["ci95"][0] > 0 and p <= .05)


def execute(base, tag):
    pins, code = verify()
    require(re.fullmatch(r"[a-z][a-z0-9-]{0,40}", tag))
    out = base / "derived" / HERE.name / tag
    require(not out.is_relative_to(ROOT) and out.resolve() == out)
    out.mkdir(parents=True, exist_ok=False)
    files, days = read(base, pins)
    ref = json.loads((ROOT / "experiments" / PARENT / "results/summary.json").read_bytes())
    result = analyse(days, extract(files, ref))
    result.update(python=platform.python_version(), numpy=np.__version__,
                  freeze_sha256_lf=LOCK, code_sha256_lf=code)
    require(np.array_equal(read(base, pins)[1], days) and verify() == (pins, code))
    content = json.dumps(result, indent=2, allow_nan=False)
    with (out / "aggregate.json").open("x", encoding="utf8", newline="\n") as f:
        f.write(content + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    try:
        execute(Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(),
                parser.parse_args().output)
    except Exception:
        sys.exit("Invalid replay. Input, output or integrity gate failed.")
    print("Completed drift curve.")
