"""P21-10 (card C5): workload detector on STEW. Follows prereg.md (frozen 2026-12-20).

Numbers are an "internal benchmark" until the STEW licence version is confirmed.
No weights are saved. The feature cache and per-window outputs go to
<bci-data>/derived/ghost-workload/. Only aggregate numbers go to results/.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-workload/run.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.contract import Epoch, emit  # noqa: E402
from fidetype.ghost.detectors.workload import (  # noqa: E402
    EPOC_CHANNELS,
    WorkloadDetector,
    _prep,
    artefact_features,
    band_powers,
    eeg_features,
)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
ZIP = DATA / "raw" / "stew" / "STEW Dataset.zip"
OUT = DATA / "derived" / "ghost-workload"
EXTRACT = OUT / "extract" / "STEW Dataset"
FS = 128.0
WIN = 512
START = 256
N_WIN = 37
SUBJECTS = np.arange(1, 49)
N_BOOT = 10_000
N_NULL = 99
LABEL = "internal benchmark (STEW, CC BY; licence version not yet confirmed)"
MODELS = ("A", "AE", "AE_strict")
FEATURE_SET = {"A": "artefact", "AE": "full", "AE_strict": "strict"}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- data


def recording(s: int, cond: str) -> np.ndarray:
    """(14, 19200) array of one recording, columns in EPOC_CHANNELS order."""
    x = np.loadtxt(EXTRACT / f"sub{s:02d}_{cond}.txt", dtype=np.float64)
    if x.shape != (19200, 14):
        raise ValueError(f"sub{s:02d}_{cond}: shape {x.shape}")
    return x.T


def windows(rec: np.ndarray) -> np.ndarray:
    return np.stack([rec[:, START + WIN * k: START + WIN * (k + 1)] for k in range(N_WIN)])


def load_features() -> dict[str, np.ndarray]:
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "features_cache.npz"
    if cache.exists():
        return dict(np.load(cache))
    if not EXTRACT.exists():
        with zipfile.ZipFile(ZIP) as z:
            z.extractall(OUT / "extract")
    idx = {c: i for i, c in enumerate(EPOC_CHANNELS)}
    art, bp, y, subj, widx, finite = [], [], [], [], [], []
    for s in SUBJECTS:
        for cond, lab in (("lo", 0), ("hi", 1)):
            w = windows(recording(int(s), cond))
            ok = np.all(np.isfinite(w), axis=(1, 2))
            x = _prep(np.where(np.isfinite(w), w, 0.0))
            b = band_powers(x, FS)
            art.append(artefact_features(x, FS, idx, b))
            bp.append(b)
            y += [lab] * N_WIN
            subj += [int(s)] * N_WIN
            widx += list(range(N_WIN))
            finite += list(ok)
        print(f"features sub{s:02d}", flush=True)
    d = {"art": np.concatenate(art), "bp": np.concatenate(bp), "y": np.array(y), "subject": np.array(subj),
         "window": np.array(widx), "finite": np.array(finite)}
    np.savez(cache, **d)
    return d


def design(d: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    idx = {c: i for i, c in enumerate(EPOC_CHANNELS)}
    return {m: np.concatenate([d["art"], eeg_features(d["bp"], idx, EPOC_CHANNELS, FEATURE_SET[m])], axis=1)
            for m in MODELS}


def per_subject_z(X: np.ndarray, subj: np.ndarray) -> np.ndarray:
    Z = np.empty_like(X)
    for s in np.unique(subj):
        m = subj == s
        Z[m] = (X[m] - X[m].mean(0)) / (X[m].std(0) + 1e-9)
    return Z


# --------------------------------------------------------------------------- splits


def folds() -> list[dict[str, np.ndarray]]:
    perm = np.random.default_rng(0).permutation(SUBJECTS)
    out = []
    for k in range(8):
        test = np.sort(perm[6 * k: 6 * (k + 1)])
        others = np.setdiff1d(SUBJECTS, test)
        p2 = np.random.default_rng(100 + k).permutation(others)
        out.append({"test": test, "cal": np.sort(p2[:8]), "fit": np.sort(p2[8:])})
    return out


def run_model(X: np.ndarray, ylab: np.ndarray, subj: np.ndarray, fs_: str, F: list) -> tuple[np.ndarray, np.ndarray]:
    p = np.full(len(X), np.nan)
    ab = np.zeros(len(X), dtype=bool)
    for f in F:
        fit, cal, te = (np.isin(subj, f[k]) for k in ("fit", "cal", "test"))
        det = WorkloadDetector(feature_set=fs_)
        det.fit_features(X[fit], ylab[fit]).calibrate_features(X[cal], ylab[cal])
        p[te] = det.proba_features(X[te])
        ab[te] = det.abstains(p[te])
    return p, ab


# --------------------------------------------------------------------------- metrics


def auc(p: np.ndarray, y: np.ndarray) -> float:
    pos, neg = p[y == 1], p[y == 0]
    return float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())


def bal_acc(pred: np.ndarray, y: np.ndarray) -> float:
    if len(y) == 0 or y.min() == y.max():
        return float("nan")
    return float(0.5 * ((pred[y == 1] == 1).mean() + (pred[y == 0] == 0).mean()))


def ece(p: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    b = np.minimum((p * n_bins).astype(int), n_bins - 1)
    return float(sum((b == k).sum() / len(p) * abs(y[b == k].mean() - p[b == k].mean())
                     for k in range(n_bins) if (b == k).any()))


def per_subject_auc(p: np.ndarray, y: np.ndarray, subj: np.ndarray) -> np.ndarray:
    return np.array([auc(p[subj == s], y[subj == s]) for s in SUBJECTS])


def summarize(p: np.ndarray, ab: np.ndarray, y: np.ndarray, subj: np.ndarray) -> dict:
    a = per_subject_auc(p, y, subj)
    pred = (p >= 0.5).astype(int)
    return {"mean_auc": float(a.mean()), "pooled_auc": auc(p, y), "ece": ece(p, y), "brier": float(np.mean((p - y) ** 2)),
            "abstain_rate": float(ab.mean()), "balanced_accuracy": bal_acc(pred, y),
            "balanced_accuracy_kept": bal_acc(pred[~ab], y[~ab]), "_per_subject": a}


def boot(per: dict[str, np.ndarray]) -> dict:
    ix = np.random.default_rng(0).integers(0, len(SUBJECTS), (N_BOOT, len(SUBJECTS)))
    out = {}
    for m, a in per.items():
        out[m] = [float(v) for v in np.percentile(a[ix].mean(1), [2.5, 97.5])]
    for k, m in (("delta", "AE"), ("delta_strict", "AE_strict")):
        dlt = per[m] - per["A"]
        out[k] = [float(v) for v in np.percentile(dlt[ix].mean(1), [2.5, 97.5])]
    return out


def evaluate(Xs: dict[str, np.ndarray], y: np.ndarray, subj: np.ndarray, F: list) -> tuple[dict, dict]:
    res, preds = {}, {}
    for m in MODELS:
        p, ab = run_model(Xs[m], y, subj, FEATURE_SET[m], F)
        res[m] = summarize(p, ab, y, subj)
        preds[m] = (p, ab)
    per = {m: res[m].pop("_per_subject") for m in MODELS}
    ci = boot(per)
    for m in MODELS:
        res[m]["mean_auc_ci95"] = ci[m]
    res["delta"] = {"value": float((per["AE"] - per["A"]).mean()), "ci95": ci["delta"]}
    res["delta_strict"] = {"value": float((per["AE_strict"] - per["A"]).mean()), "ci95": ci["delta_strict"]}
    res["_per"] = per
    return res, preds


def main() -> int:
    t0 = time.time()
    prereg_sha = sha256(HERE / "prereg.md")
    freeze = json.loads((HERE / "freeze.json").read_text())
    if prereg_sha != freeze["sha256"]["prereg.md"]:
        print("prereg.md does not match freeze.json; stop")
        return 2
    zip_sha = sha256(ZIP)
    if zip_sha != freeze["data_sha256"]["STEW Dataset.zip"]:
        print("STEW zip SHA-256 does not match freeze.json; stop")
        return 2
    d = load_features()
    keep = d["finite"].astype(bool)
    n_dropped = int((~keep).sum())
    y, subj = d["y"][keep].astype(int), d["subject"][keep].astype(int)
    Xs = {m: X[keep] for m, X in design(d).items()}
    F = folds()
    print(f"windows: {len(y)} (dropped non-finite: {n_dropped}); features: "
          + ", ".join(f"{m}={X.shape[1]}" for m, X in Xs.items()), flush=True)

    primary, preds = evaluate(Xs, y, subj, F)
    per = primary.pop("_per")
    print(f"primary: A {primary['A']['mean_auc']:.4f}  AE {primary['AE']['mean_auc']:.4f}  "
          f"delta {primary['delta']}  ({time.time() - t0:.0f} s)", flush=True)
    Zs = {m: per_subject_z(X, subj) for m, X in Xs.items()}
    secondary, _ = evaluate(Zs, y, subj, F)
    secondary.pop("_per")

    # Shuffled-label null (recording level, training subjects only; test labels stay true).
    null = {m: [] for m in MODELS}
    null_d, null_ds = [], []
    for seed in range(1, N_NULL + 1):
        swap = np.random.default_rng(seed).random(len(SUBJECTS) + 1) < 0.5  # index by subject id
        ylab = np.where(swap[subj], 1 - y, y)
        a = {}
        for m in MODELS:
            p, _ = run_model(Xs[m], ylab, subj, FEATURE_SET[m], F)
            a[m] = per_subject_auc(p, y, subj)
            null[m].append(float(a[m].mean()))
        null_d.append(float((a["AE"] - a["A"]).mean()))
        null_ds.append(float((a["AE_strict"] - a["A"]).mean()))
        if seed % 10 == 0:
            print(f"null {seed}/{N_NULL} ({time.time() - t0:.0f} s)", flush=True)
    nd, nds = np.array(null_d), np.array(null_ds)
    d_obs, ds_obs = primary["delta"]["value"], primary["delta_strict"]["value"]
    p_perm = float((1 + (nd >= d_obs).sum()) / (N_NULL + 1))
    p_perm_s = float((1 + (nds >= ds_obs).sum()) / (N_NULL + 1))
    null_out = {m: {"mean": float(np.mean(v)), "p2.5": float(np.percentile(v, 2.5)), "p97.5": float(np.percentile(v, 97.5))}
                for m, v in null.items()}
    null_out["delta"] = {"mean": float(nd.mean()), "p2.5": float(np.percentile(nd, 2.5)), "p97.5": float(np.percentile(nd, 97.5)),
                         "p_perm": p_perm}
    null_out["delta_strict"] = {"mean": float(nds.mean()), "p2.5": float(np.percentile(nds, 2.5)),
                                "p97.5": float(np.percentile(nds, 97.5)), "p_perm": p_perm_s}

    # Verdict (prereg section 8, primary variant only).
    gate = 0.45 <= null_out["AE"]["mean"] <= 0.55

    def gain_ok(key: str, p: float) -> bool:
        return bool(primary[key]["ci95"][0] > 0 and p <= 0.05 and primary[key]["value"] >= 0.02)

    c5_pass = gate and gain_ok("delta", p_perm)
    strict = c5_pass and gain_ok("delta_strict", p_perm_s)
    verdict = "INVALID" if not gate else ("PASS" if c5_pass else "FAIL")
    usable = bool(primary["AE"]["mean_auc_ci95"][0] > 0.5 and primary["AE"]["ece"] <= 0.10)

    # Contract path check: real windows of one test subject through Epoch + predict + emit.
    f = F[0]
    det = WorkloadDetector()
    fit, cal = np.isin(subj, f["fit"]), np.isin(subj, f["cal"])
    det.fit_features(Xs["AE"][fit], y[fit]).calibrate_features(Xs["AE"][cal], y[cal])
    s0 = int(f["test"][0])
    w_hi = windows(recording(s0, "hi"))[:5]
    p_obj = np.array([det.predict(Epoch(data=w, fs=FS, channels=EPOC_CHANNELS, t0=2.0 + 4 * k, t1=6.0 + 4 * k))[0]
                      for k, w in enumerate(w_hi)])
    m0 = (subj == s0) & (y == 1)
    p_arr = preds["AE"][0][m0][:5]
    ev = emit(det, Epoch(data=w_hi[0], fs=FS, channels=EPOC_CHANNELS, t0=2.0, t1=6.0), t_emit=6.01,
              provenance={"dataset": "STEW", "label": LABEL})

    results = {
        "label": LABEL, "prereg_sha256": prereg_sha, "run_py_sha256": sha256(Path(__file__)), "stew_zip_sha256": zip_sha,
        "n_windows": int(len(y)), "n_dropped_non_finite": n_dropped, "n_subjects": int(len(np.unique(subj))),
        "n_features": {m: int(X.shape[1]) for m, X in Xs.items()},
        "folds": [{k: [int(v) for v in f[k]] for k in ("fit", "cal", "test")} for f in F],
        "primary_fit_split_norm": primary, "secondary_per_subject_norm_transductive": secondary,
        "null_shuffled_labels": null_out,
        "verdict": {"validity_gate": bool(gate), "c5": verdict, "strict_label": bool(strict), "detector_usable": usable,
                    "rules": "prereg section 8, primary (fit-split) variant"},
        "contract_path_max_abs_diff_first5": float(np.max(np.abs(p_obj - p_arr))),
        "contract_event_example": {k: v for k, v in ev.to_dict().items() if k in ("state", "sources", "model", "calibration_id")},
        "runtime_s": round(time.time() - t0, 1),
    }
    np.savez(OUT / "per_window_predictions.npz", y=y, subject=subj, window=d["window"][keep],
             **{f"{m}__p": preds[m][0] for m in MODELS}, **{f"{m}__abstain": preds[m][1] for m in MODELS})
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "aggregate.json").write_text(json.dumps(results, indent=1))
    (HERE / "results" / "per_subject_auc.json").write_text(json.dumps(
        {"label": LABEL, "subjects": [int(s) for s in SUBJECTS], **{m: [round(float(v), 4) for v in per[m]] for m in MODELS}},
        indent=1))
    (HERE / "results" / "null_distribution.json").write_text(json.dumps(
        {"label": LABEL, "seeds": list(range(1, N_NULL + 1)), **{f"{m}_mean_auc": v for m, v in null.items()},
         "delta": null_d, "delta_strict": null_ds}, indent=1))
    print(json.dumps({k: results[k] for k in ("verdict", "null_shuffled_labels", "contract_path_max_abs_diff_first5")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
