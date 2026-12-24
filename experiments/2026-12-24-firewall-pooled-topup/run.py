"""Cards F5.4.4 + F5.4.5 + F5.4.6: run the combined prereg (pooled ErrP detector + personal top-up, conformal check, stronger nulls).

Follows prereg.md (frozen 2026-12-23) and the dated amendments in freeze.json.
Datasets (both CC BY 4.0): Iwane 2023 (Zenodo 6415455) through the G1.1.10 epoch cache, and Kueper 2024 orthosis
(Zenodo 8345429) through the F5.4.3 epoch cache. Downloaded files are data only: nothing in them is run. No weights are
saved. Per-trial scores, maps, cutoffs, per-person values and checkpoints go to
<bci-data>/derived/2026-12-24-firewall-pooled-topup/. Only aggregate numbers go to results/summary.json and results/run.log.
Each finished fold set is saved as an .npz checkpoint; a restart skips it.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-pooled-topup/run.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import ErrPDetector, _logit  # noqa: E402
from fidetype.trust.conformal import SplitConformal  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fpe = _load("pooled_errp_run", EXP / "2026-12-23-firewall-pooled-errp" / "run.py")  # parent: caches, folds helpers, calib, draws
par, c2b, g113 = fpe.par, fpe.c2b, fpe.g113
shr = par.shr  # blend, fit_pool

DATA = fpe.DATA
OUT = DATA / "derived" / "2026-12-24-firewall-pooled-topup"
PARENT_OUT = fpe.OUT
C2_CH = fpe.C2_CH
CZ = list(C2_CH).index("Cz")
FS_I, FS_K = fpe.FS_I, fpe.FS_K
L_A, L_K = fpe.L_A, fpe.L_K
N_BOOT = 2000
TOP, G_END = 0.20, 0.40
MIN_ERR, MIN_COR = 10, 10
LIMIT = 0.70
ECE_MAX, HCE_MAX, HCE_UP = 0.05, 0.10, 0.15
AUC_DROP = -0.01
ALPHA = 0.10
SEEDS = list(range(1, 11))
LF_MARGIN = 0.05
PARENT_AUC = {"A": 0.887, "K": 0.818}
PARENT_N1 = {"A": 0.691, "K": 0.550}
EXPECT = {"A": {"T": (1280, 376), "G": (1280, 379), "R": (3840, 1160)}, "K": {"T": (480, 96), "G": (480, 96), "R": (1440, 288)}}
MAPS = ("M0", "B", "U20", "W075", "P100")
LABEL = "Iwane 2023 (Zenodo 6415455) + Kueper 2024 (Zenodo 8345429), both CC BY 4.0"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def resolve(k: str) -> Path:
    return DATA / k[len("<bci-data>/"):] if k.startswith("<bci-data>/") else (HERE / k).resolve()


def new_det(L, fs):
    return ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / fs), calibration="platt")


def pci(v):
    v = np.asarray(v, dtype=float)
    ok = np.isfinite(v)
    if not ok.any():
        return [None, None]
    lo, hi = np.percentile(v[ok], [2.5, 97.5])
    return [float(lo), float(hi)]


def per_auc(s, y, g, n):
    return np.array([c2b.auc(s[g == k], y[g == k]) for k in range(n)])


def auc_ci(per, D):
    return {"mean_auc": float(np.nanmean(per)), "ci95": pci(np.nanmean(per[D], axis=1)), "n_people": int(np.isfinite(per).sum())}


def paired(a, b, D):
    d = np.asarray(a) - np.asarray(b)
    return {"mean_delta": float(np.nanmean(d)), "ci95": pci(np.nanmean(d[D], axis=1))}


# --------------------------------------------------------------------------- folds


def run_folds(name, folds, log, cal_scores=False):
    """Fit the pooled pipeline per fold; returns per-fold dicts. Checkpointed as npz in OUT."""
    path = OUT / f"folds_{name}.npz"
    if path.exists():
        z = np.load(path, allow_pickle=False)
        res = []
        for i in range(int(z["n"])):
            r = {"s": z[f"s{i}"], "tau": float(z[f"tau{i}"]), "delta": float(z[f"delta{i}"]), "M0": z[f"m0{i}"].tolist()}
            if cal_scores:
                r["s_cal"], r["y_cal"] = z[f"sc{i}"], z[f"yc{i}"]
            res.append(r)
        log(f"[{name}] loaded from checkpoint")
        return res
    res, sv = [], {"n": len(folds)}
    for i, f in enumerate(folds):
        det = ErrPDetector(channels=C2_CH, reference=(), window=f["window"], calibration="platt")
        det.fit_classifier_arrays(f["Xf"], f["yf"])
        det.calibrate_arrays(f["Xc"], f["yc"])
        r = {"s": det._scores(f["Xt"]), "tau": float(det.tau), "delta": float(det.delta), "M0": [float(det._cal[0]), float(det._cal[1])]}
        sv.update({f"s{i}": r["s"], f"tau{i}": r["tau"], f"delta{i}": r["delta"], f"m0{i}": np.array(r["M0"])})
        if cal_scores:
            r["s_cal"], r["y_cal"] = det._scores(f["Xc"]), np.asarray(f["yc"])
            sv.update({f"sc{i}": r["s_cal"], f"yc{i}": r["y_cal"]})
        res.append(r)
    np.savez(path, **sv)
    log(f"[{name}] {len(folds)} folds fitted")
    return res


# --------------------------------------------------------------------------- calibration metrics


def calib_set(pm, y, g, n, D):
    """pm: dict map -> pooled p on R. Point metrics, CIs and paired deltas vs M0 (person-level bootstrap, pooled trials)."""
    idx = [np.flatnonzero(g == k) for k in range(n)]
    out = {}
    bt = {m: {k: np.empty(N_BOOT) for k in ("ece", "hce", "brier", "gap_0.3")} for m in pm}
    for b in range(N_BOOT):
        ix = np.concatenate([idx[j] for j in D[b]])
        yb = y[ix]
        for m, p in pm.items():
            pb = p[ix]
            bt[m]["ece"][b] = c2b.ece(pb, yb)
            bt[m]["hce"][b] = c2b.hce(pb, yb)[0]
            bt[m]["brier"][b] = float(np.mean((pb - yb) ** 2))
            bt[m]["gap_0.3"][b] = g113.gap(pb, yb, 0.3)
    for m, p in pm.items():
        pt = g113.point_metrics(p, y, g)
        o = {k: float(pt[k]) for k in ("ece", "hce", "brier", "gap_0.3", "gap_H")}
        o["n_high"] = int(pt["n_high"])
        o["ci95"] = {k: pci(v) for k, v in bt[m].items()}
        o["undefined_draws"] = {k: int((~np.isfinite(v)).sum()) for k, v in bt[m].items()}
        if m != "M0":
            o["delta_vs_M0"] = {k: {"point": float(o[k] - out["M0"][k]), "ci95": pci(bt[m][k] - bt["M0"][k])} for k in ("ece", "hce", "brier")}
        o["reliability_bins"] = c2b.bins(p, y)
        lo, hi = o["ci95"]["gap_0.3"]
        o["overshoot_flag"] = bool(o["gap_0.3"] <= -0.05 and hi is not None and hi < 0)
        o["overconfidence_flag"] = bool(o["gap_0.3"] >= 0.05 and lo is not None and lo > 0)
        hu = o["ci95"]["hce"][1]
        o["calibrated"] = bool(o["ece"] <= ECE_MAX and o["hce"] <= HCE_MAX and hu is not None and hu <= HCE_UP)
        out[m] = o
    return out


# --------------------------------------------------------------------------- conformal


def conf_sets(model, p):
    """Return (lo_in, hi_in) membership of label 0 (absence) and 1 (presence) for each p, via SplitConformal.predict."""
    inc = np.zeros((len(p), 2), dtype=bool)
    for i, pi in enumerate(p):
        s = model.predict(np.array([1.0 - pi, pi], dtype=np.float64))
        for j in s.indices:
            inc[i, j] = True
    return inc


def conf_person(inc, y, abst):
    cov = inc[np.arange(len(y)), y]
    size = inc.sum(1)
    single = size == 1
    pred = np.where(single, inc[:, 1].astype(int), -1)
    wrong_single = single & (pred != y)
    kept = single & ~abst
    wrong_kept = kept & (pred != y)
    n = len(y)
    c = {"events": n, "coverage": int(cov.sum()), "empty": int((size == 0).sum()), "both": int((size == 2).sum()), "singleton": int(single.sum()),
         "wrong_singleton": int(wrong_single.sum()), "native_abstention": int(abst.sum()), "kept": int(kept.sum()), "wrong_kept": int(wrong_kept.sum())}
    assert n - c["coverage"] == c["empty"] + c["wrong_singleton"]
    assert c["coverage"] == c["both"] + c["singleton"] - c["wrong_singleton"]
    return c


def conf_summary(per_counts, per_class, n_people, D):
    rate = lambda c, k: c[k] / c["events"] if c["events"] else float("nan")  # noqa: E731
    out = {"pooled": {}, "person_mean": {}, "ci95": {}}
    keys = ("coverage", "empty", "both", "singleton", "wrong_singleton", "native_abstention", "kept", "wrong_kept")
    tot = {k: sum(c[k] for c in per_counts) for k in keys + ("events",)}
    for k in keys:
        out["pooled"][k] = tot[k] / tot["events"]
        v = np.array([rate(c, k) for c in per_counts])
        out["person_mean"][k] = float(np.nanmean(v))
        if k in ("coverage", "kept"):
            out["ci95"][k] = pci(np.nanmean(v[D], axis=1))
    sr = np.array([c["wrong_singleton"] / c["singleton"] if c["singleton"] else np.nan for c in per_counts])
    kr = np.array([c["wrong_kept"] / c["kept"] if c["kept"] else np.nan for c in per_counts])
    out["person_mean"]["singleton_risk"] = float(np.nanmean(sr)) if np.isfinite(sr).any() else None
    out["person_mean"]["kept_risk"] = float(np.nanmean(kr)) if np.isfinite(kr).any() else None
    out["contributors"] = {"singleton_risk": int(np.isfinite(sr).sum()), "kept_risk": int(np.isfinite(kr).sum())}
    covs = np.array([rate(c, "coverage") for c in per_counts])
    out["people_at_0.90"] = int((covs >= 0.90).sum())
    pv = [binomtest(c["coverage"], c["events"], 0.90, alternative="less").pvalue for c in per_counts]
    out["bonferroni_level"] = 0.05 / n_people
    out["people_significantly_below"] = int(sum(p < 0.05 / n_people for p in pv))
    out["min_person_coverage"] = float(covs.min())
    out["coverage_mean_pass"] = bool(np.nanmean(covs) >= 0.90)
    out["coverage_per_person_pass"] = out["people_significantly_below"] == 0
    out["holds_per_person"] = out["coverage_mean_pass"] and out["coverage_per_person_pass"]
    out["by_class"] = {}
    for cls, lst in per_class.items():
        t = {k: sum(c[k] for c in lst) for k in keys + ("events",)}
        v = np.array([rate(c, "coverage") for c in lst])
        out["by_class"][cls] = {"pooled_coverage": t["coverage"] / t["events"], "person_mean_coverage": float(np.nanmean(v)),
                                "kept_rate": t["kept"] / t["events"], "wrong_kept_rate": t["wrong_kept"] / t["events"]}
    return out


# --------------------------------------------------------------------------- one display


def display(tag, n_people, Xp, y, ptrain, blocks, test_all, fold_inputs, shuffle_sets, window, L, fs, log, parent_s):
    """Run every arm on one display. blocks[pi] = dict T, G, R (valid trial indices); test_all[pi] = valid test indices (parent order);
    fold_inputs(pi, ylab) -> (fit idx, cal idx); shuffle_sets[pi] = fit + cal indices of person pi (in parent order)."""
    D = fpe.draws(n_people)
    res = {}
    # ---------------- pooled detector, test = T + G + R (all valid test trials)
    folds = []
    for pi in range(n_people):
        f, c = fold_inputs(pi)
        assert pi not in set(ptrain[f]) | set(ptrain[c])  # I6
        folds.append({"Xf": Xp[f], "yf": y[f], "Xc": Xp[c], "yc": y[c], "Xt": Xp[test_all[pi]], "window": window})
    pooled = run_folds(f"{tag}_pooled", folds, log, cal_scores=True)
    s_all = np.concatenate([r["s"] for r in pooled])
    i2_dev = float(np.max(np.abs(s_all - parent_s)))
    g_all = np.concatenate([np.full(len(test_all[pi]), pi) for pi in range(n_people)])
    y_all = np.concatenate([y[test_all[pi]] for pi in range(n_people)])
    auc_all = auc_ci(per_auc(s_all, y_all, g_all, n_people), D)
    i2 = bool(i2_dev <= 1e-9 and round(auc_all["mean_auc"], 3) == PARENT_AUC[tag])
    log(f"I2 [{tag}] refitted pooled scores vs parent: max |ds| {i2_dev:.1e}; all-trial AUC {auc_all['mean_auc']:.3f} (parent {PARENT_AUC[tag]}): {i2}")
    res["I2"] = {"max_abs_ds": i2_dev, "all_trial_auc": auc_all["mean_auc"], "pass": i2}
    if not i2:
        return res, False
    pos = {pi: {int(t): j for j, t in enumerate(test_all[pi])} for pi in range(n_people)}

    def sub(r, pi, blk):
        return r["s"][[pos[pi][int(t)] for t in blocks[pi][blk]]]

    # ---------------- maps on R
    pm = {m: [] for m in MAPS}
    ab = {m: [] for m in MAPS}
    yR, gR, sR_all, tauR = [], [], [], []
    params, i5, a_pos, fallbacks = [], 0.0, {m: [] for m in ("U20", "W075", "P100")}, 0
    conf_counts = {"CF-pool": [], "CF-own": []}
    conf_class = {"CF-pool": {"absence": [], "presence": []}, "CF-own": {"absence": [], "presence": []}}
    cutoffs = {"CF-pool": [], "CF-own": []}
    i7 = True
    for pi, r in enumerate(pooled):
        s_T, s_G, s_R = sub(r, pi, "T"), sub(r, pi, "G"), sub(r, pi, "R")
        y_T, y_G, y_R = y[blocks[pi]["T"]], y[blocks[pi]["G"]], y[blocks[pi]["R"]]
        tau = r["tau"]
        m0 = {"kind": "platt", "a": r["M0"][0], "c": r["M0"][1]}
        bmap = c2b.fit_beta(r["s_cal"], r["y_cal"])
        ne, nc = int(y_T.sum()), int(len(y_T) - y_T.sum())
        usable = ne >= MIN_ERR and nc >= MIN_COR
        fallbacks += int(not usable)
        mt = c2b.fit_platt(s_T, y_T) if usable else dict(m0)
        maps = {"M0": (m0, r["delta"]), "B": (bmap, c2b.delta_for(c2b.apply_map(bmap, r["s_cal"]), tau))}
        for nm, mp in (("U20", mt), ("W075", shr.blend(m0, mt, 0.75) if usable else dict(m0)), ("P100", shr.fit_pool(s_T, y_T, r["s_cal"], r["y_cal"], 100))):
            maps[nm] = (mp, c2b.delta_for(c2b.apply_map(mp, s_T), tau))
        if usable:
            w1, w0 = shr.blend(m0, mt, 1.0), shr.blend(m0, mt, 0.0)
            i5 = max(i5, abs(w1["a"] - mt["a"]), abs(w1["c"] - mt["c"]), abs(w0["a"] - m0["a"]), abs(w0["c"] - m0["c"]))
        for nm in a_pos:
            a_pos[nm].append(float(maps[nm][0]["a"]))
        for m in MAPS:
            p = c2b.apply_map(maps[m][0], s_R)
            pm[m].append(p)
            ab[m].append(np.abs(_logit(p) - _logit(tau)) < maps[m][1])
        params.append({"person": pi, "tau": tau, "maps": {m: maps[m][0] for m in MAPS}, "delta": {m: maps[m][1] for m in MAPS}, "usable_T": usable})
        yR.append(y_R); gR.append(np.full(len(y_R), pi)); sR_all.append(s_R); tauR.append(np.full(len(y_R), tau))
        # ---------------- conformal
        p_cal = c2b.apply_map(m0, r["s_cal"])
        cf = {"CF-pool": (p_cal, r["y_cal"], pm["M0"][-1], ab["M0"][-1]),
              "CF-own": (c2b.apply_map(maps["U20"][0], s_G), y_G, pm["U20"][-1], ab["U20"][-1])}
        for nm, (pc, yc, pt, at) in cf.items():
            model = SplitConformal(alpha=ALPHA, score="lac", mode="conditional")
            model.fit([np.array([1.0 - q, q], dtype=np.float64) for q in pc], [int(v) for v in yc])
            cutoffs[nm].append(float(model.q))
            inc = conf_sets(model, pt)
            conf_counts[nm].append(conf_person(inc, y_R, at))
            for cls, v in (("absence", 0), ("presence", 1)):
                m = y_R == v
                conf_class[nm][cls].append(conf_person(inc[m], y_R[m], at[m]))
            if nm == "CF-pool":  # I7 constant-0.5 control
                ctl = SplitConformal(alpha=ALPHA, score="lac", mode="conditional")
                ctl.fit([np.array([0.5, 0.5])] * len(yc), [int(v) for v in yc])
                ic = conf_sets(ctl, np.full(len(y_R), 0.5))
                i7 &= bool(ic.all())
    yR, gR, sR_all, tauR = map(np.concatenate, (yR, gR, sR_all, tauR))
    pm = {m: np.concatenate(v) for m, v in pm.items()}
    ab = {m: np.concatenate(v) for m, v in ab.items()}
    (OUT / f"map_params_{tag}.json").write_text(json.dumps(c2b.jsonable(params), indent=1), encoding="utf-8")
    np.savez(OUT / f"per_trial_R_{tag}.npz", s=sR_all, y=yR, g=gR, **{f"p_{m}": pm[m] for m in MAPS}, **{f"abst_{m}": ab[m] for m in MAPS})
    i5ok = i5 == 0.0
    log(f"I5 [{tag}] blend endpoints exact: {i5ok} (max |d| {i5:.1e}); I7 constant-0.5 control full sets: {i7}; T fallbacks: {fallbacks}")
    res["I5"], res["I7"], res["fallbacks"] = i5ok, i7, fallbacks
    if not (i5ok and i7) or fallbacks:
        return res, False
    # ---------------- AUC on R
    perR = per_auc(sR_all, yR, gR, n_people)
    res["auc_R"] = auc_ci(perR, D)
    res["usable_R"] = bool(res["auc_R"]["ci95"][0] > LIMIT)
    kept = {}
    for nm in a_pos:
        allpos = all(a > 0 for a in a_pos[nm])
        dl = per_auc(pm[nm], yR, gR, n_people) - per_auc(pm["M0"], yR, gR, n_people)
        kept[nm] = {"all_slopes_positive": allpos, "min_slope": min(a_pos[nm]), "mean_delta_auc": float(np.nanmean(dl)),
                    "pass": bool(allpos or np.nanmean(dl) >= AUC_DROP)}
    res["auc_kept"] = kept
    log(f"[{tag}] pooled AUC on R {res['auc_R']['mean_auc']:.3f} [{res['auc_R']['ci95'][0]:.3f}, {res['auc_R']['ci95'][1]:.3f}]; usable-R {res['usable_R']}; "
        + ", ".join(f"{k} slopes>0 {v['all_slopes_positive']}" for k, v in kept.items()))
    # ---------------- calibration
    cal = calib_set(pm, yR, gR, n_people, D)
    for m in MAPS:
        cal[m]["balanced_accuracy_at_tau"] = c2b.bal_acc((pm[m] >= tauR).astype(int), yR)
        cal[m]["abstain_rate"] = float(ab[m].mean())
        c = cal[m]
        log(f"[{tag}] {m}: ECE {c['ece']:.3f} [{c['ci95']['ece'][0]:.3f}, {c['ci95']['ece'][1]:.3f}], HCE {c['hce']:.3f} [{c['ci95']['hce'][0]:.3f}, "
            f"{c['ci95']['hce'][1]:.3f}], |H| {c['n_high']}, Brier {c['brier']:.4f}, G0.3 {c['gap_0.3']:+.3f} [{c['ci95']['gap_0.3'][0]:+.3f}, "
            f"{c['ci95']['gap_0.3'][1]:+.3f}]; calibrated {c['calibrated']}; overshoot {c['overshoot_flag']}; overconf {c['overconfidence_flag']}")
    res["calibration_R"] = cal
    # ---------------- conformal summaries
    res["conformal"] = {}
    for nm in conf_counts:
        cs = conf_summary(conf_counts[nm], conf_class[nm], n_people, D)
        cs["cutoff_range"] = [min(cutoffs[nm]), max(cutoffs[nm])]
        res["conformal"][nm] = cs
        log(f"[{tag}] {nm}: mean coverage {cs['person_mean']['coverage']:.4f} [{cs['ci95']['coverage'][0]:.4f}, {cs['ci95']['coverage'][1]:.4f}]; "
            f"people >= 0.90: {cs['people_at_0.90']}/{n_people}; significantly below: {cs['people_significantly_below']}; min {cs['min_person_coverage']:.3f}; "
            f"kept {cs['person_mean']['kept']:.3f}; kept risk {cs['person_mean']['kept_risk']}; error-class coverage {cs['by_class']['presence']['person_mean_coverage']:.3f}; "
            f"holds per person {cs['holds_per_person']}")
    # ---------------- N1 x 10 seeds
    Rpos = {pi: [pos[pi][int(t)] for t in blocks[pi]["R"]] for pi in range(n_people)}
    n1 = {"R": [], "all": [], "R_ci": [], "all_ci": []}
    for seed in SEEDS:
        ysh = y.copy()
        rng = np.random.default_rng(seed)
        for pi in range(n_people):  # parent A3 rule
            ysh[shuffle_sets[pi]] = rng.permutation(y[shuffle_sets[pi]])
        fs_ = []
        for pi in range(n_people):
            f, c = fold_inputs(pi)
            fs_.append({"Xf": Xp[f], "yf": ysh[f], "Xc": Xp[c], "yc": ysh[c], "Xt": Xp[test_all[pi]], "window": window})
        rr = run_folds(f"{tag}_N1_seed{seed}", fs_, log)
        sa = np.concatenate([r_["s"] for r_ in rr])
        pa = auc_ci(per_auc(sa, y_all, g_all, n_people), D)
        sr = np.concatenate([rr[pi]["s"][Rpos[pi]] for pi in range(n_people)])
        pr = per_auc(sr, yR, gR, n_people)
        n1["R"].append(float(np.nanmean(pr))); n1["R_ci"].append(auc_ci(pr, D)["ci95"]); n1["all"].append(pa["mean_auc"]); n1["all_ci"].append(pa["ci95"])
        if seed == 1:
            i3 = bool(round(pa["mean_auc"], 3) == PARENT_N1[tag])
            log(f"I3 [{tag}] N1 seed 1 all-trial AUC {pa['mean_auc']:.3f} (parent {PARENT_N1[tag]}): {i3}")
            res["I3"] = i3
            if not i3:
                return res, False
    v = np.array(n1["R"])
    max_up = max(c[1] for c in n1["R_ci"])
    n1["summary_R"] = {"min": float(v.min()), "median": float(np.median(v)), "max": float(v.max()), "mean": float(v.mean()), "sd": float(v.std(ddof=1)),
                       "max_upper_ci": float(max_up)}
    va = np.array(n1["all"])
    n1["summary_all"] = {"min": float(va.min()), "median": float(np.median(va)), "max": float(va.max()), "mean": float(va.mean()), "sd": float(va.std(ddof=1))}
    n1["seeds"] = SEEDS
    res["N1x10"] = n1
    res["real_N1x10"] = bool(res["auc_R"]["ci95"][0] > max_up)
    log(f"[{tag}] N1 x10 on R: " + ", ".join(f"{x:.3f}" for x in v) + f"; max upper CI {max_up:.3f}; real-N1x10 {res['real_N1x10']}")
    # ---------------- label-free baselines
    lf = {}
    var_s = Xp.var(axis=2).mean(axis=1)
    p2p_s = np.ptp(Xp[:, CZ, :], axis=1)
    ga_parts = []
    for pi in range(n_people):
        f, c = fold_inputs(pi)
        tr = np.concatenate([f, c])
        assert pi not in set(ptrain[tr])  # I6 (template)
        tmpl = Xp[tr].mean(axis=0).ravel()
        ga_parts.append(Xp[blocks[pi]["R"]].reshape(len(blocks[pi]["R"]), -1) @ tmpl)
    sc_lf = {"LF-var": np.concatenate([var_s[blocks[pi]["R"]] for pi in range(n_people)]),
             "LF-ga": np.concatenate(ga_parts),
             "LF-p2p": np.concatenate([p2p_s[blocks[pi]["R"]] for pi in range(n_people)])}
    per_lf = {}
    for nm, sc in sc_lf.items():
        pr = per_auc(sc, yR, gR, n_people)
        flip = bool(np.nanmean(pr) < 0.5)
        if flip:
            pr = 1.0 - pr
        per_lf[nm] = pr
        lf[nm] = auc_ci(pr, D) | {"flipped": flip}
    best = max(("LF-var", "LF-ga"), key=lambda k: lf[k]["mean_auc"])
    dlt = paired(perR, per_lf[best], D)
    lf["LF_star"] = best
    lf["delta_detector_minus_LF_star"] = dlt
    res["label_free"] = lf
    res["real_LF"] = bool(dlt["ci95"][0] > LF_MARGIN)
    res["real_LF0"] = bool(dlt["ci95"][0] > 0)
    log(f"[{tag}] label-free on R: " + ", ".join(f"{k} {lf[k]['mean_auc']:.3f} [{lf[k]['ci95'][0]:.3f}, {lf[k]['ci95'][1]:.3f}]{' (flipped)' if lf[k]['flipped'] else ''}"
                                               for k in ("LF-var", "LF-ga", "LF-p2p"))
        + f"; detector - {best} {dlt['mean_delta']:+.3f} [{dlt['ci95'][0]:+.3f}, {dlt['ci95'][1]:+.3f}]; real-LF {res['real_LF']}; real-LF0 {res['real_LF0']}")
    # ---------------- DT20 (reported only)
    fs_ = []
    for pi in range(n_people):
        f, c = fold_inputs(pi)
        fT = np.concatenate([f, blocks[pi]["T"]])
        fs_.append({"Xf": Xp[fT], "yf": y[fT], "Xc": Xp[c], "yc": y[c], "Xt": Xp[blocks[pi]["R"]], "window": window})
    rd = run_folds(f"{tag}_DT20", fs_, log)
    perD = per_auc(np.concatenate([r_["s"] for r_ in rd]), yR, gR, n_people)
    res["DT20"] = {"auc_R": auc_ci(perD, D), "delta_vs_pooled": paired(perD, perR, D)}
    log(f"[{tag}] DT20 AUC on R {res['DT20']['auc_R']['mean_auc']:.3f}; delta vs pooled {res['DT20']['delta_vs_pooled']['mean_delta']:+.4f} "
        f"[{res['DT20']['delta_vs_pooled']['ci95'][0]:+.4f}, {res['DT20']['delta_vs_pooled']['ci95'][1]:+.4f}]")
    # ---------------- verdict lines
    u = cal["U20"]
    res["lines"] = {
        "U20_calibrated": u["calibrated"], "AUC_kept_U20": kept["U20"]["pass"], "usable_R": res["usable_R"],
        "W075_calibrated": cal["W075"]["calibrated"], "AUC_kept_W075": kept["W075"]["pass"],
        "P100_calibrated": cal["P100"]["calibrated"], "AUC_kept_P100": kept["P100"]["pass"],
        "M0_on_R_calibrated": cal["M0"]["calibrated"],
        "CF_pool_holds_per_person": res["conformal"]["CF-pool"]["holds_per_person"],
        "CF_own_holds_per_person": res["conformal"]["CF-own"]["holds_per_person"],
        "real_N1x10": res["real_N1x10"], "real_LF": res["real_LF"], "real_LF0": res["real_LF0"],
    }
    res["verdict"] = {"F5.4.4_topup_calibrates": bool(u["calibrated"] and kept["U20"]["pass"] and res["usable_R"]),
                      "F5.4.6_real": bool(res["real_N1x10"] and res["real_LF"])}
    res["per_person_private_note"] = "per-person values are in <bci-data>/derived/2026-12-24-firewall-pooled-topup/"
    (OUT / f"per_person_{tag}.json").write_text(json.dumps(c2b.jsonable({"auc_R": perR.tolist(), "DT20": perD.tolist(), "LF": {k: v.tolist() for k, v in per_lf.items()},
                                                                       "conformal": conf_counts, "cutoffs": cutoffs, "N1_R": n1["R"]}), indent=1), encoding="utf-8")
    log(f"[{tag}] lines: {res['lines']}")
    log(f"[{tag}] verdict: {res['verdict']}")
    return res, True


# --------------------------------------------------------------------------- main


def blocks_for(order):
    n = len(order)
    t, g = math.ceil(TOP * n), math.ceil(G_END * n)
    return {"T": order[:t], "G": order[t:g], "R": order[g:]}


def check_counts(tag, blocks_raw, y, log):
    tot = {k: [0, 0] for k in ("T", "G", "R")}
    for b in blocks_raw.values():
        for k in tot:
            tot[k][0] += len(b[k]); tot[k][1] += int(y[b[k]].sum())
    ok = all(tuple(tot[k]) == EXPECT[tag][k] for k in tot)
    log(f"I4 [{tag}] block counts before drops {tot}: equal prereg 2: {ok}")
    return ok, tot


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    log = g113.Tee(HERE / "results" / "run.log")
    log(f"F5.4.4 + F5.4.5 + F5.4.6 pooled top-up, conformal and nulls; {LABEL}")
    fzj = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    hashes = dict(fzj["sha256"])
    hashes.update({k: v for k, v in fzj["derived_inputs_not_opened"].items() if k != "note"})
    i0 = {k: sha256(resolve(k)) == v for k, v in hashes.items()}
    i0["parent_summary_seen"] = sha256(resolve(fzj["parent_results_seen"]["path"])) == fzj["parent_results_seen"]["sha256"]
    log(f"I0 freeze hashes all match: {all(i0.values())}; amendments: {[a['id'] for a in fzj['amendments']]}")
    if not all(i0.values()):
        log(f"I0 failed: {[k for k, v in i0.items() if not v]}; stop")
        return 2
    dl_i = par.LOG_DL.read_text(encoding="utf-8")
    dl_k = fpe.KLOG.read_text(encoding="utf-8")
    i1 = (f"md5 OK {par.MD5}" in dl_i and "EXTRACT DONE" in dl_i and all(f"{f} md5 OK {m}" in dl_k for f, m in fpe.MD5_K.items()) and "EXTRACT DONE" in dl_k)
    log(f"I1 md5-verified extracts: {i1}")
    if not i1:
        return 3
    summary = {"card": "F5.4.4 + F5.4.5 + F5.4.6", "data": LABEL, "integrity": {"I0": True, "I1": True}}

    # ------------------------------------------------------------------ Iwane
    d, meta = par.build_cache(log)
    people_i = meta["people"]
    x, P, SE, RUN, TR = d["x"], d["person"], d["session"], d["run"], d["trial_in_run"]
    sel = np.flatnonzero(SE <= 2)
    MW = par.MAXW
    seg = x[sel, :, MW : MW + L_A]
    valid = (d["samples_before"][sel] >= L_A) & (d["samples_after"][sel] >= L_A)
    Xp = np.zeros((len(sel), len(C2_CH), len(range(0, L_A, 8))))
    d0 = new_det(L_A, FS_I)
    for j in np.flatnonzero(valid):
        Xp[j] = d0.preprocess(seg[j], FS_I, par.NAMES)
    log("Iwane epochs preprocessed (0.70 s)")
    Ps, SEs, RUNs, TRs = P[sel], SE[sel], RUN[sel], TR[sel]
    yI = (d["rot"][sel] != 0).astype(int)
    nI = len(people_i)
    fitI, calI, testI, blkI, rawI, shI = {}, {}, {}, {}, {}, {}
    order_ok = True
    for pi in range(nI):
        s1 = np.flatnonzero((Ps == pi) & (SEs == 1))
        nrun = int(RUNs[s1].max())
        fitI[pi], calI[pi] = s1[RUNs[s1] <= nrun - 2], s1[RUNs[s1] > nrun - 2]
        s2 = np.flatnonzero((Ps == pi) & (SEs == 2))
        key = RUNs[s2] * 100000 + TRs[s2]
        order_ok &= bool(np.all(np.diff(key) > 0))
        rawI[pi] = blocks_for(s2)
        blkI[pi] = {k: v[valid[v]] for k, v in rawI[pi].items()}
        testI[pi] = s2[valid[s2]]
        shI[pi] = np.concatenate([fitI[pi], calI[pi]])
    c_ok, totI = check_counts("A", rawI, yI, log)
    i4 = order_ok and c_ok and all(len(np.intersect1d(blkI[pi]["T"], blkI[pi]["R"])) == 0 and len(np.intersect1d(blkI[pi]["G"], blkI[pi]["R"])) == 0 for pi in range(nI))
    log(f"I4 [A] S2 time order: {order_ok}; blocks disjoint and counts ok: {i4}; drops in T/G/R: "
        + str({k: totI[k][0] - sum(len(blkI[pi][k]) for pi in range(nI)) for k in totI}))
    if not i4:
        return 4

    def fold_I(pi):
        tr = [q for q in range(nI) if q != pi]
        f = np.concatenate([fitI[q] for q in tr]); c = np.concatenate([calI[q] for q in tr])
        return f[valid[f]], c[valid[c]]

    parA = np.load(PARENT_OUT / "per_trial_A.npz")
    resA, ok = display("A", nI, Xp, yI, Ps, blkI, testI, fold_I, shI, (0.0, L_A / FS_I), L_A, FS_I, log, parA["s"])
    summary["iwane"] = resA
    summary["iwane"]["block_counts_before_drops"] = totI
    if not ok:
        log("integrity failure on Iwane; stop")
        (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1), encoding="utf-8")
        return 5
    del Xp, seg, x, d

    # ------------------------------------------------------------------ Kueper
    k, kmeta = fpe.build_kueper(log)
    people_k = kmeta["people"]
    nK = len(people_k)
    KP, KS, KT, yK = k["person"], k["set"], k["trial"], k["y"]
    validK = (k["before"] >= L_K) & (k["after"] >= L_K)
    XK = np.zeros((len(yK), 8, len(range(0, L_K, 8))))
    d0 = new_det(L_K, FS_K)
    for j in np.flatnonzero(validK):
        XK[j] = d0.preprocess(k["x"][j, :, fpe.MAXK : fpe.MAXK + L_K].astype(float), FS_K, C2_CH)
    log("Kueper epochs preprocessed (0.50 s)")
    fitK, calK, testK, blkK, rawK, shK = {}, {}, {}, {}, {}, {}
    order_ok = True
    for pi in range(nK):
        mine = np.flatnonzero(KP == pi)
        order_ok &= bool(np.all(np.diff(KS[mine] * 1000 + KT[mine]) > 0))
        fitK[pi], calK[pi] = mine[KS[mine] <= 8], mine[KS[mine] > 8]
        rawK[pi] = blocks_for(mine)
        order_ok &= bool(set(KS[rawK[pi]["T"]]) == {1, 2} and set(KS[rawK[pi]["G"]]) == {3, 4} and set(KS[rawK[pi]["R"]]) == set(range(5, 11)))
        blkK[pi] = {kk: v[validK[v]] for kk, v in rawK[pi].items()}
        testK[pi] = mine[validK[mine]]
        shK[pi] = np.concatenate([fitK[pi], calK[pi]])
    c_ok, totK = check_counts("K", rawK, yK, log)
    i4k = order_ok and c_ok
    log(f"I4 [K] set order and blocks = sets 1-2 / 3-4 / 5-10: {order_ok}; counts ok: {c_ok}; drops in T/G/R: "
        + str({kk: totK[kk][0] - sum(len(blkK[pi][kk]) for pi in range(nK)) for kk in totK}))
    if not i4k:
        return 6

    def fold_K(pi):
        tr = [q for q in range(nK) if q != pi]
        f = np.concatenate([fitK[q] for q in tr]); c = np.concatenate([calK[q] for q in tr])
        return f[validK[f]], c[validK[c]]

    parK = np.load(PARENT_OUT / "per_trial_K.npz")
    resK, ok = display("K", nK, XK, yK, KP, blkK, testK, fold_K, shK, (0.0, L_K / FS_K), L_K, FS_K, log, parK["s"])
    summary["kueper"] = resK
    summary["kueper"]["block_counts_before_drops"] = totK
    summary["integrity"].update({"I2": resA["I2"]["pass"] and resK.get("I2", {}).get("pass", False), "I3": resA.get("I3") and resK.get("I3"),
                                 "I4": True, "I5": resA["I5"] and resK.get("I5"), "I6": True, "I7": resA["I7"] and resK.get("I7")})
    summary["run_py_sha256"] = sha256(Path(__file__))
    summary["freeze_hashes_checked"] = sorted(hashes)
    summary["runtime_s"] = round(time.time() - t0, 1)
    (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1), encoding="utf-8")
    log(f"done in {summary['runtime_s']} s; run.py sha256 {summary['run_py_sha256']}")
    return 0 if ok else 7


if __name__ == "__main__":
    sys.exit(main())
