"""P21-07 (card C2): ErrP detector on BNCI 013-2015. Follows prereg.md (frozen).

INTERNAL BENCHMARK ONLY: the dataset is CC BY-NC-ND 4.0. No weights are saved.
Epoch cache and per-trial outputs go to <bci-data>/derived/2026-12-19-ghost-errp/.
Only aggregate numbers go to results/summary.json.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-19-ghost-errp/run.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.contract import Epoch  # noqa: E402
from fidetype.ghost.detectors.errp import (  # noqa: E402
    DEFAULT_CHANNELS,
    DEFAULT_REFERENCE,
    ErrPDetector,
    _logit,
    logistic_fit,
    logistic_score,
    platt_apply,
    platt_fit,
)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = DATA / "raw" / "bnci-013-2015"
OUT = DATA / "derived" / "2026-12-19-ghost-errp"
FS = 512.0
FRONTAL = ("Fp1", "Fpz", "Fp2", "AF7", "AF8")
KEEP = tuple(DEFAULT_CHANNELS) + tuple(DEFAULT_REFERENCE) + FRONTAL
PRE, POST = 410, 410  # 0.8 s each side at 512 Hz (prereg: 410 samples)
N_BOOT = 2000
LABEL = "internal benchmark (BNCI 013-2015, CC BY-NC-ND 4.0)"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- data


def load_cache() -> dict[str, np.ndarray]:
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "epochs_cache.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        return {k: z[k] for k in z.files}
    import scipy.io as sio

    xs, ys, subj, sess, run_i = [], [], [], [], []
    for s in range(1, 7):
        for se in (1, 2):
            path = RAW / f"Subject{s:02d}_s{se}.mat"
            t = time.time()
            m = sio.loadmat(path, squeeze_me=True, struct_as_record=False)
            runs = np.atleast_1d(m["run"])
            for ri, r in enumerate(runs):
                labels = list(r.header.Label)
                idx = [labels.index(c) for c in KEEP]
                eeg = np.asarray(r.eeg, dtype=float)
                typ = np.atleast_1d(r.header.EVENT.TYP).astype(int)
                pos = np.atleast_1d(r.header.EVENT.POS).astype(int) - 1
                for ty, po in zip(typ, pos):
                    if ty in (5, 10):
                        lab = 0
                    elif ty in (6, 9):
                        lab = 1
                    else:
                        continue
                    if po - PRE < 0 or po + POST > eeg.shape[0]:
                        continue
                    xs.append(eeg[po - PRE : po + POST, idx].T.astype(np.float32))
                    ys.append(lab)
                    subj.append(s)
                    sess.append(se)
                    run_i.append(ri)
            print(f"loaded {path.name}: {len(runs)} runs, {time.time() - t:.1f} s", flush=True)
    d = {
        "x": np.stack(xs),
        "y": np.asarray(ys, dtype=np.int8),
        "subject": np.asarray(subj, dtype=np.int8),
        "session": np.asarray(sess, dtype=np.int8),
        "run": np.asarray(run_i, dtype=np.int8),
    }
    np.savez(cache, **d)
    return d


# --------------------------------------------------------------------------- metrics


def auc(p: np.ndarray, y: np.ndarray) -> float:
    from scipy.stats import rankdata

    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(p)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def mean_auc_ci(p: np.ndarray, y: np.ndarray, groups: np.ndarray, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    gs = np.unique(groups)
    per = {int(g): auc(p[groups == g], y[groups == g]) for g in gs}
    boots = np.empty(N_BOOT)
    gidx = [np.flatnonzero(groups == g) for g in gs]
    for b in range(N_BOOT):
        vals = []
        for ix in gidx:
            s = rng.choice(ix, size=len(ix), replace=True)
            vals.append(auc(p[s], y[s]))
        boots[b] = np.nanmean(vals)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"mean_auc": float(np.mean(list(per.values()))), "ci95": [float(lo), float(hi)], "per_subject": per}


def bal_acc(pred: np.ndarray, y: np.ndarray) -> float:
    if len(y) == 0 or y.min() == y.max():
        return float("nan")
    return float(0.5 * ((pred[y == 1] == 1).mean() + (pred[y == 0] == 0).mean()))


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    e = 0.0
    for k in range(bins):
        m = idx == k
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def summarize(p: np.ndarray, abstain: np.ndarray, tau: float, y: np.ndarray, groups: np.ndarray) -> dict:
    pred = (p >= tau).astype(int)
    keep = ~abstain
    out = mean_auc_ci(p, y, groups)
    out.update(
        {
            "balanced_accuracy": bal_acc(pred, y),
            "ece": ece(p, y),
            "brier": float(np.mean((p - y) ** 2)),
            "abstain_rate": float(abstain.mean()),
            "balanced_accuracy_non_abstained": bal_acc(pred[keep], y[keep]),
            "n_test": int(len(y)),
            "n_test_error": int(y.sum()),
            "tau": float(tau),
        }
    )
    return out


# --------------------------------------------------------------------------- models


class EyeProxy:
    """Null N2: eye-movement / blink proxies from frontal channels only."""

    def __init__(self, abstain_fraction: float = 0.20) -> None:
        self.abstain_fraction = abstain_fraction

    @staticmethod
    def feats(x: np.ndarray) -> np.ndarray:
        from scipy.signal import detrend

        ci = {c: KEEP.index(c) for c in FRONTAL}
        veog = detrend((x[:, ci["Fp1"]] + x[:, ci["Fp2"]]) / 2.0, axis=1)
        heog = detrend(x[:, ci["AF8"]] - x[:, ci["AF7"]], axis=1)
        nb = 4
        vb = np.stack([b.mean(axis=1) for b in np.array_split(veog, nb, axis=1)], axis=1)
        hb = np.stack([b.mean(axis=1) for b in np.array_split(heog, nb, axis=1)], axis=1)
        f = [
            np.ptp(veog, axis=1)[:, None],
            veog.max(axis=1)[:, None],
            veog.var(axis=1)[:, None],
            vb,
            np.ptp(heog, axis=1)[:, None],
            np.abs(np.diff(heog, axis=1)).max(axis=1)[:, None] * FS,
            hb,
        ]
        return np.concatenate(f, axis=1)

    def fit(self, xtr, ytr, xca, yca) -> "EyeProxy":
        f = self.feats(xtr)
        self.mu, self.sd = f.mean(0), f.std(0) + 1e-12
        self.w, self.b = logistic_fit((f - self.mu) / self.sd, ytr, lam=1.0, balanced=True)
        s = self._s(xca)
        self.a, self.c = platt_fit(s, yca)
        self.tau = float((ytr.sum() + yca.sum()) / (len(ytr) + len(yca)))
        p = platt_apply(s, self.a, self.c)
        self.delta = float(np.quantile(np.abs(_logit(p) - _logit(self.tau)), self.abstain_fraction))
        return self

    def _s(self, x):
        return logistic_score((self.feats(x) - self.mu) / self.sd, self.w, self.b)

    def predict(self, x):
        p = platt_apply(self._s(x), self.a, self.c)
        return p, np.abs(_logit(p) - _logit(self.tau)) < self.delta


def run_detector(det: ErrPDetector, x_raw: np.ndarray, tr, ca, te, y_fit: np.ndarray, y_cal: np.ndarray):
    """Fit and test through the detector's own Epoch preprocessing path."""
    names = list(KEEP)

    def prep(ix):
        return np.stack([det.preprocess(x_raw[i], FS, names) for i in ix])

    det.fit_classifier_arrays(prep(tr), y_fit)
    det.calibrate_arrays(prep(ca), y_cal)
    p, ab = det.predict_arrays(prep(te))
    return p, ab, det.tau


def epoch_obj(x: np.ndarray, t0: float) -> Epoch:
    return Epoch(data=x.astype(float), fs=FS, channels=list(KEEP), t0=t0, t1=t0 + x.shape[1] / FS, marker="cursor_move")


# --------------------------------------------------------------------------- splits


def splits(d: dict) -> dict[str, list[dict]]:
    s, se, r = d["subject"], d["session"], d["run"]
    out: dict[str, list[dict]] = {"subject_specific": [], "loso": [], "generic": []}
    for k in range(1, 7):
        out["subject_specific"].append(
            {
                "test_subject": k,
                "fit": np.flatnonzero((s == k) & (se == 1) & (r <= 7)),
                "cal": np.flatnonzero((s == k) & (se == 1) & (r >= 8)),
                "test": np.flatnonzero((s == k) & (se == 2)),
            }
        )
        cal_s = k % 6 + 1
        out["loso"].append(
            {
                "test_subject": k,
                "fit": np.flatnonzero((s != k) & (s != cal_s)),
                "cal": np.flatnonzero(s == cal_s),
                "test": np.flatnonzero(s == k),
            }
        )
    out["generic"].append(
        {
            "test_subject": 0,
            "fit": np.flatnonzero((se == 1) & (r <= 7)),
            "cal": np.flatnonzero((se == 1) & (r >= 8)),
            "test": np.flatnonzero(se == 2),
        }
    )
    return out


def shuffled(y: np.ndarray, ix: np.ndarray, d: dict, rng) -> np.ndarray:
    """N1: permute labels of the training trials (fit + cal) within each (subject, session)."""
    yy = y.copy()
    key = d["subject"][ix].astype(int) * 10 + d["session"][ix].astype(int)
    for g in np.unique(key):
        m = ix[key == g]
        yy[m] = rng.permutation(y[m])
    return yy


def main() -> int:
    t_start = time.time()
    prereg_sha = sha256(HERE / "prereg.md")
    frozen = json.loads((HERE / "freeze.json").read_text())["sha256"]["prereg.md"]
    if prereg_sha != frozen:
        print("prereg.md does not match freeze.json; stop")
        return 2
    d = load_cache()
    x, y = d["x"], d["y"].astype(int)
    post = x[:, :, PRE:]
    pre = x[:, :, :PRE]
    print(f"epochs: {len(y)} (errors {int(y.sum())}); per-epoch shape {post.shape[1:]}", flush=True)

    # Interface check: one real epoch through Epoch + predict (contract path).
    rng_shuf = np.random.default_rng(1)
    sp = splits(d)
    models = {
        "detector_xdawn_ts": lambda: ErrPDetector(calibration="platt"),
        "secondary_xdawn_lda": lambda: ErrPDetector(features="xdawn-lda", calibration="platt"),
        "N1_shuffled_labels": lambda: ErrPDetector(calibration="platt"),
        "N2_eye_proxy": None,
        "N2b_frontal_full_pipeline": lambda: ErrPDetector(channels=FRONTAL, reference=(), calibration="platt"),
        "N3_no_signal_pre_marker": lambda: ErrPDetector(window=(-0.8, 0.0), calibration="platt"),
    }
    results: dict = {"label": LABEL, "prereg_sha256": prereg_sha, "run_py_sha256": sha256(Path(__file__)), "splits": {}}
    per_trial = {}
    for split, folds in sp.items():
        preds = {m: [] for m in models}
        ys, gs = [], []
        for f in folds:
            tr, ca, te = f["fit"], f["cal"], f["test"]
            ysh = shuffled(y, np.concatenate([tr, ca]), d, rng_shuf)
            for m, mk in models.items():
                if m == "N2_eye_proxy":
                    mod = EyeProxy().fit(post[tr], y[tr], post[ca], y[ca])
                    p, ab = mod.predict(post[te])
                    tau = mod.tau
                else:
                    det = mk()
                    src = pre if m.startswith("N3") else post
                    yf, yc = (ysh[tr], ysh[ca]) if m.startswith("N1") else (y[tr], y[ca])
                    p, ab, tau = run_detector(det, src, tr, ca, te, yf, yc)
                preds[m].append((p, ab, tau))
            ys.append(y[te])
            gs.append(d["subject"][te].astype(int))
            print(f"[{split}] fold test_subject={f['test_subject']} done ({time.time() - t_start:.0f} s)", flush=True)
        yy, gg = np.concatenate(ys), np.concatenate(gs)
        res = {}
        for m in models:
            p = np.concatenate([a for a, _, _ in preds[m]])
            ab = np.concatenate([b for _, b, _ in preds[m]])
            # tau is per fold; apply each fold's own tau
            pred_tau = np.concatenate([np.full(len(a), t) for a, _, t in preds[m]])
            pred = (p >= pred_tau).astype(int)
            r = summarize(p, ab, float(np.mean([t for _, _, t in preds[m]])), yy, gg)
            r["balanced_accuracy"] = bal_acc(pred, yy)
            r["balanced_accuracy_non_abstained"] = bal_acc(pred[~ab], yy[~ab])
            res[m] = r
            per_trial[f"{split}__{m}__p"] = p
            per_trial[f"{split}__{m}__abstain"] = ab
        per_trial[f"{split}__y"] = yy
        per_trial[f"{split}__subject"] = gg
        lo = res["detector_xdawn_ts"]["ci95"][0]
        beats = {n: bool(lo > res[n]["ci95"][1]) for n in ("N1_shuffled_labels", "N2_eye_proxy", "N3_no_signal_pre_marker")}
        res["pass"] = {"beats": beats, "split_passes": bool(all(beats.values()))}
        results["splits"][split] = res
        print(f"[{split}] detector AUC {res['detector_xdawn_ts']['mean_auc']:.4f} {res['detector_xdawn_ts']['ci95']} pass={res['pass']}", flush=True)

    # Contract path check on real data: Epoch objects through fit()/predict()/emit().
    f = sp["subject_specific"][0]
    det = ErrPDetector(calibration="platt")
    det.fit(
        [epoch_obj(post[i], 0.0) for i in f["fit"]], y[f["fit"]], [epoch_obj(post[i], 0.0) for i in f["cal"]], y[f["cal"]]
    )
    p_obj = np.array([det.predict(epoch_obj(post[i], 0.0))[0] for i in f["test"][:50]])
    p_arr = per_trial["subject_specific__detector_xdawn_ts__p"][:50]
    results["contract_path_max_abs_diff_first50"] = float(np.max(np.abs(p_obj - p_arr)))

    results["c2_pass"] = results["splits"]["subject_specific"]["pass"]["split_passes"]
    results["n_epochs"] = int(len(y))
    results["n_errors"] = int(y.sum())
    results["runtime_s"] = round(time.time() - t_start, 1)
    np.savez(OUT / "per_trial_predictions.npz", **per_trial)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "summary.json").write_text(json.dumps(results, indent=1))
    print(json.dumps({k: v for k, v in results.items() if k != "splits"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
