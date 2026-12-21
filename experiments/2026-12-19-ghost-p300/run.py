"""Card C3 (P21-08): evaluate the P300 "surprise" detector on bigP3BCI Study A.

Follows prereg.md (frozen in freeze.json; this script refuses to run if the
file changed). Writes group numbers only to results/aggregate.json. No EEG,
epochs or weights are written.

Post-hoc reporting addition (2026-12-20, card C7, not in the prereg): the
per-flash calibrated p, label and abstain flag of the primary evaluation
(within subject, 32 channels) go to <bci-data>/derived/2026-12-19-ghost-p300/
per_trial_predictions.npz, outside the repo. This is output only: it changes
no fitted model and no number in aggregate.json. The reliability bins are then
computed by experiments/2026-12-20-ghost-calibration-report/reliability.py.

Run from the repo root (CPU only):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-19-ghost-p300/run.py

Data root: FIDETYPE_BCI_DATA, else ~/bci-data.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from fidetype.adapters.bigp3bci import find_runs, read_run
from fidetype.ghost.detectors.p300 import P300Detector, bin_features

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data"))) / "raw" / "bigp3bci"
DERIVED = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data"))) / "derived" / "2026-12-19-ghost-p300"
PER_TRIAL: dict[str, list] = {"p": [], "y": [], "abstain": [], "subject": []}  # output only (post-hoc, C7)
WIN_POST = (0.0, 0.8)
WIN_PRE = (-0.8, 0.0)
N_BINS = 16
KMAX = 7
SEED = 20261219
N_BOOT = 10_000
SETS = {
    "full": None,
    "muse-proxy": ["F7", "F8", "T7", "T8"],
    "midline": ["Fz", "Cz", "Pz", "Oz"],
    "artefact-only": ["FP1", "FP2"],
}


def check_freeze() -> str:
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    raw = (HERE / "prereg.md").read_bytes()
    ok = {hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}
    if fz["sha256"] not in ok:
        raise SystemExit("prereg.md does not match freeze.json; refusing to run")
    return fz["sha256"]


def auc(s: np.ndarray, y: np.ndarray) -> float:
    y = np.asarray(y, bool)
    r = rankdata(s)
    n1, n0 = int(y.sum()), int((~y).sum())
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    idx = np.minimum((p * bins).astype(int), bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(e)


def load_run(path: Path) -> dict:
    r = read_run(path)
    fs = r.sample_rate
    n_s = int(round((WIN_POST[1] - WIN_POST[0]) * fs))
    on = r.flash_samples
    N = r.eeg.shape[0]
    keep = (on - n_s >= 0) & (on + n_s <= N) & (r.flash_trial >= 0)
    on = on[keep]
    x = r.eeg.T.astype(np.float64)  # (C, N)
    post = np.stack([x[:, o:o + n_s] for o in on])
    pre = np.stack([x[:, o - n_s:o] for o in on])
    trial = r.flash_trial[keep]
    code = r.flash_codes[keep]
    rep = np.zeros(len(on), dtype=int)
    seen: dict[tuple[int, int], int] = {}
    for i, key in enumerate(zip(trial.tolist(), code.tolist())):
        rep[i] = seen.get(key, 0)
        seen[key] = rep[i] + 1
    return {
        "post": bin_features(post, fs, WIN_POST, N_BINS),
        "pre": bin_features(pre, fs, WIN_PRE, N_BINS),
        "y": r.flash_is_target[keep].astype(bool),
        "trial": trial, "code": code, "rep": rep,
        "fs": fs, "channels": [c[4:] if c.startswith("EEG_") else c for c in r.channel_names],
        "n_dropped": int((~keep).sum()), "eeg_sha": hashlib.sha256(r.eeg.tobytes()).hexdigest(),
    }


def cat(runs: list[dict], key: str) -> np.ndarray:
    return np.concatenate([r[key] for r in runs])


def avg_k_auc(runs: list[dict], s: np.ndarray) -> list[float]:
    """AUC of the mean score of the first k repetitions per (run, trial, code), k = 1..KMAX."""
    out = []
    run_id = np.concatenate([np.full(len(r["y"]), i) for i, r in enumerate(runs)])
    trial, code, rep, y = cat(runs, "trial"), cat(runs, "code"), cat(runs, "rep"), cat(runs, "y")
    keys = np.stack([run_id, trial, code], 1)
    uniq, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    lab = np.zeros(len(uniq), bool)
    lab[inv] = y
    for k in range(1, KMAX + 1):
        m = rep < k
        tot = np.bincount(inv[m], weights=s[m], minlength=len(uniq))
        cnt = np.bincount(inv[m], minlength=len(uniq))
        ok = cnt > 0
        out.append(auc(tot[ok] / cnt[ok], lab[ok]))
    return out


def evaluate(det: P300Detector, cols: np.ndarray, fit_X, fit_y, cal_X, cal_y, test_runs, feat="post",
             save_subject: int | None = None) -> dict:
    det.fit_lda(fit_X[:, cols], fit_y)
    det.calibrate(cal_X[:, cols], cal_y)
    Xt, yt = cat(test_runs, feat)[:, cols], cat(test_runs, "y")
    s = det.score_features(Xt)
    p = det.proba_from_score(s)
    ab = det.abstains(p)
    if save_subject is not None:  # output only (post-hoc, C7): keep per-flash p for the reliability bins
        PER_TRIAL["p"].append(p.copy())
        PER_TRIAL["y"].append(np.asarray(yt, bool).copy())
        PER_TRIAL["abstain"].append(np.asarray(ab, bool).copy())
        PER_TRIAL["subject"].append(np.full(len(p), save_subject))
    kept = ~ab
    sel = float(((p[kept] >= 0.5) == yt[kept]).mean()) if kept.any() else float("nan")
    return {"auc": auc(s, yt), "ece": ece(p, yt), "abstain_rate": float(ab.mean()), "selective_accuracy": sel,
            "abstain_conf": det.abstain_conf, "avg_k_auc": avg_k_auc(test_runs, s)}


def boot(vals: np.ndarray, rng_seed: int = SEED) -> dict:
    """Mean and percentile CI over people. NaN entries (e.g. selective accuracy of a person who
    abstains on every test flash) are skipped; ``n_contrib`` counts the people who contribute."""
    vals = np.asarray(vals, dtype=np.float64)
    rng = np.random.default_rng(rng_seed)
    idx = rng.integers(0, len(vals), (N_BOOT, len(vals)))
    means = np.nanmean(vals[idx], axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"mean": float(np.nanmean(vals)), "ci95": [float(lo), float(hi)],
            "min": float(np.nanmin(vals)), "max": float(np.nanmax(vals)), "n": int(len(vals)),
            "n_contrib": int(np.isfinite(vals).sum())}


def summarise(per: list[dict]) -> dict:
    out = {k: boot([d[k] for d in per]) for k in ("auc", "ece", "abstain_rate", "selective_accuracy", "abstain_conf")}
    ks = np.array([d["avg_k_auc"] for d in per])
    out["avg_k_auc"] = {f"k{k + 1}": boot(ks[:, k]) for k in range(ks.shape[1])}
    return out


def main() -> int:
    t_start = time.time()
    prereg_sha = check_freeze()
    files = find_runs(DATA)
    subjects = sorted(files)
    print(f"subjects: {len(subjects)}", flush=True)
    data = {}
    for s in subjects:
        tr = [load_run(f) for f in sorted(files[s]["train"])]
        te = [load_run(f) for f in sorted(files[s]["test"])]
        shas = [r["eeg_sha"] for r in tr + te]
        if len(set(shas)) != len(shas):
            raise SystemExit(f"{s}: duplicate EEG across runs")
        data[s] = {"train": tr, "test": te}
        print(f"  loaded {s}: train {len(tr)} test {len(te)}", flush=True)
    ref = data[subjects[0]]["train"][0]
    chans, fs = ref["channels"], ref["fs"]
    n_dropped = sum(r["n_dropped"] for s in subjects for r in data[s]["train"] + data[s]["test"])

    def cols_for(names):
        names = chans if names is None else names
        up = [c.upper() for c in chans]
        ci = [up.index(n.upper()) for n in names]
        return np.concatenate([np.arange(c * N_BINS, (c + 1) * N_BINS) for c in ci]), list(names)

    # --- within-subject -------------------------------------------------------------
    within = {k: [] for k in list(SETS) + ["pre-stimulus", "shuffled"]}
    for si, s in enumerate(subjects):
        tr, te = data[s]["train"], data[s]["test"]
        fit_runs, cal_run = tr[:4], tr[4]
        for name, names in SETS.items():
            cols, nm = cols_for(names)
            within[name].append(evaluate(P300Detector(nm, fs), cols, cat(fit_runs, "post"), cat(fit_runs, "y"),
                                         cal_run["post"], cal_run["y"], te,
                                         save_subject=si if name == "full" else None))
        cols, nm = cols_for(None)
        within["pre-stimulus"].append(evaluate(P300Detector(nm, fs, window=WIN_PRE), cols, cat(fit_runs, "pre"),
                                               cat(fit_runs, "y"), cal_run["pre"], cal_run["y"], te, feat="pre"))
        perm_res = []
        for r in range(5):
            rng = np.random.default_rng(1000 + 10 * si + r)
            yperm = np.concatenate([rng.permutation(fr["y"]) for fr in fit_runs])
            perm_res.append(evaluate(P300Detector(nm, fs), cols, cat(fit_runs, "post"), yperm,
                                     cal_run["post"], cal_run["y"], te))
        within["shuffled"].append({k: (float(np.nanmean([d[k] for d in perm_res])) if k != "avg_k_auc"
                                       else list(np.mean([d[k] for d in perm_res], axis=0)))
                                   for k in perm_res[0]})
        print(f"  within {s}: full auc {within['full'][-1]['auc']:.3f} muse {within['muse-proxy'][-1]['auc']:.3f} "
              f"mid {within['midline'][-1]['auc']:.3f} fp {within['artefact-only'][-1]['auc']:.3f} "
              f"pre {within['pre-stimulus'][-1]['auc']:.3f} shuf {within['shuffled'][-1]['auc']:.3f}", flush=True)

    # --- LOSO -------------------------------------------------------------------------
    loso = {k: [] for k in ("full", "muse-proxy", "midline")}
    n = len(subjects)
    for i, s in enumerate(subjects):
        cal_s = [subjects[(i + 1) % n], subjects[(i + 2) % n]]
        fit_s = [x for x in subjects if x != s and x not in cal_s]
        fit_runs = [r for x in fit_s for r in data[x]["train"]]
        cal_runs = [r for x in cal_s for r in data[x]["train"]]
        fX, fy, cX, cy = cat(fit_runs, "post"), cat(fit_runs, "y"), cat(cal_runs, "post"), cat(cal_runs, "y")
        for name in loso:
            cols, nm = cols_for(SETS[name])
            loso[name].append(evaluate(P300Detector(nm, fs), cols, fX, fy, cX, cy, data[s]["test"]))
        print(f"  loso {s}: full {loso['full'][-1]['auc']:.3f} muse {loso['muse-proxy'][-1]['auc']:.3f} "
              f"mid {loso['midline'][-1]['auc']:.3f}", flush=True)

    def paired(a: list[dict], b: list[dict], key: str = "auc") -> dict:
        return boot(np.array([x[key] for x in a]) - np.array([y[key] for y in b]))

    w = {k: summarise(v) for k, v in within.items()}
    lo = {k: summarise(v) for k, v in loso.items()}
    diffs = {
        "within full - artefact-only": paired(within["full"], within["artefact-only"]),
        "within full - pre-stimulus": paired(within["full"], within["pre-stimulus"]),
        "within full - muse-proxy": paired(within["full"], within["muse-proxy"]),
        "within full - midline": paired(within["full"], within["midline"]),
        "within muse-proxy - artefact-only": paired(within["muse-proxy"], within["artefact-only"]),
        "loso full - muse-proxy": paired(loso["full"], loso["muse-proxy"]),
        "loso full - midline": paired(loso["full"], loso["midline"]),
        "within full - loso full": paired(within["full"], loso["full"]),
    }
    full = w["full"]
    checks = {
        "P1 full AUC CI lower > 0.70": full["auc"]["ci95"][0] > 0.70,
        "P2 |shuffled AUC - 0.5| < 0.03": abs(w["shuffled"]["auc"]["mean"] - 0.5) < 0.03,
        "P3 full - artefact-only CI lower > 0.05": diffs["within full - artefact-only"]["ci95"][0] > 0.05,
        "P4 full - pre-stimulus CI lower > 0.05": diffs["within full - pre-stimulus"]["ci95"][0] > 0.05,
        "P5 mean ECE <= 0.05": full["ece"]["mean"] <= 0.05,
    }
    out = {
        "card": "C3 (P21-08)", "prereg_sha256": prereg_sha, "dataset": "bigP3BCI v1.0.0 Study A RC (CC BY 4.0)",
        "subjects": len(subjects), "fs": fs, "channels_full": len(chans), "flashes_dropped": n_dropped,
        "test_flashes_per_person": int(sum(len(r["y"]) for r in data[subjects[0]]["test"])),
        "within_subject": w, "loso": lo, "paired_differences": diffs,
        "pass_checks": checks, "pass": all(checks.values()),
        "runtime_s": round(time.time() - t_start, 1),
    }
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    (res / "aggregate.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    DERIVED.mkdir(parents=True, exist_ok=True)  # output only (post-hoc, C7); never inside the repo
    np.savez(DERIVED / "per_trial_predictions.npz", subjects=np.array(subjects),
             **{f"within_full__{k}": np.concatenate(v) for k, v in PER_TRIAL.items()})
    print(json.dumps({"pass": out["pass"], "checks": checks}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
