"""Cards G1.1.10 + G1.1.11: fresh test of the ErrP top-up on Iwane 2023. Follows prereg.md (frozen 2026-12-21).

Dataset: Iwane et al. 2023, Zenodo 6415455, CC BY 4.0. No weights are saved.
Reads the md5-verified extracted copy under <bci-data>/raw/iwane2023/extracted/data/ (read only; nothing in it is run).
Epoch cache, per-trial outputs, map parameters, CV weights, fallbacks and the EOG assignment go to
<bci-data>/derived/2026-12-21-ghost-iwane-fresh/. Only aggregate numbers go to results/summary.json;
the console output goes to results/run.log.

Hashes (I0, run_py_sha256) are SHA-256 over the working-tree bytes of the files, as read from disk.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-21-ghost-iwane-fresh/run.py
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
from scipy import signal
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import ErrPDetector, _logit, logistic_fit, logistic_score, platt_apply, platt_fit  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


c2b = _load("c2b_run", EXP / "2026-12-20-ghost-errp-recal" / "run.py")  # fit_platt, fit_beta, apply_map, delta_for, auc, bins, bal_acc, jsonable
g113 = _load("g113_run", EXP / "2026-12-21-ghost-topup-curve" / "run.py")  # point_metrics, ci, Tee
shr = _load("g114_run", EXP / "2026-12-21-ghost-topup-shrink" / "run.py")  # blend, fit_pool, cv_weight
lc = _load("label_counts", HERE / "label_counts.py")  # trial definition (frozen)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = DATA / "raw" / "iwane2023" / "extracted" / "data"
LOG_DL = DATA / "raw" / "iwane2023.download.log"
OUT = DATA / "derived" / "2026-12-21-ghost-iwane-fresh"
FS = 512.0
EEG16 = ["Fz", "FC3", "FC1", "FCz", "FC2", "FC4", "C3", "C1", "Cz", "C2", "C4", "CP3", "CP1", "CPz", "CP2", "CP4"]
NAMES = EEG16 + ["EOG1", "EOG2", "EOG3"]
C2_CH = ("Fz", "FC1", "FCz", "FC2", "C1", "Cz", "C2", "CPz")
WIN = {"primary": round(0.70 * FS), "SW": round(0.80 * FS), "primary_minus_flagged": round(0.70 * FS)}  # 358, 410 samples
MAXW = max(WIN.values())
TOP, R_START, SMALL = 0.20, 0.40, 20.0
MIN_ERR, MIN_COR = 10, 10
N_BOOT = 2000
HCE_TARGET, HCE_UPPER, FLAG = 0.10, 0.15, 0.05
P4 = {"S2": math.ceil(0.03 * 3840), "S3": math.ceil(0.03 * 3483)}  # 116, 105 (prereg 6c, |R| from 2b)
FB_MS = 700.0
MD5 = "324c99737a6758c6ed996627f22416e0"
MAPS = ("M0", "B", "U20", "W050", "W075", "P100", "CV")
CHECK_MAPS = ("W000", "W100")
LABEL = "Iwane 2023 (Zenodo 6415455, CC BY 4.0)"
KEYS = g113.KEYS


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- data


def sessions_with_runs(pid: str):
    """[(session_dir, [(run_dir, trials)])] in date order; mirrors label_counts.sessions exactly."""
    out = []
    for sd in sorted(RAW.glob(f"{pid}_*"), key=lambda p: lc.date_key(p.name)):
        runs = [(t.parent, lc.run_trials(t)) for t in sorted(sd.glob("*/*.txt"))]
        out.append((sd, [(r, tr) for r, tr in runs if tr]))
    return out


def read_gdf(path: Path):
    import mne

    raw = mne.io.read_raw_gdf(path, preload=True, verbose="ERROR")
    x = raw.get_data()  # unit field '?': MNE returns the stored values unchanged; they are uV (freeze.json amendment A1)
    trig = np.rint(x[32]).astype(int) if raw.ch_names[32] == "trigger:1" else None
    if trig is None:
        raise RuntimeError(f"unexpected channel order in {path}")
    return x[:19], trig, float(raw.info["sfreq"])


def markers(trig: np.ndarray) -> np.ndarray:
    b = (trig & 2) > 0
    return np.flatnonzero(b[1:] & ~b[:-1]) + 1


def eog_assign(pid: str, s1: Path):
    """Prereg 3c: nasion channel = largest (P99.9 - median) of 0.5-10 Hz EOG on the S1 calibration file."""
    cal = sorted(s1.glob("*_calibration/*.gdf"))
    x, _, fs = read_gdf(cal[0])
    e = signal.detrend(x[16:19], axis=1)
    sos = signal.butter(4, [0.5, 10.0], btype="band", fs=fs, output="sos")
    e = signal.sosfiltfilt(sos, e, axis=1)
    q = np.percentile(e, 99.9, axis=1) - np.median(e, axis=1)
    n = int(np.argmax(q))
    ab = [i for i in range(3) if i != n]
    qs = np.sort(q)[::-1]
    # data check (prereg 6a): channel-order plausibility on the same file
    import mne

    pos = mne.channels.make_standard_montage("standard_1005").get_positions()["ch_pos"]
    P = np.array([pos[c] for c in EEG16])
    D = np.linalg.norm(P[:, None] - P[None], axis=-1)
    sos2 = signal.butter(4, [1.0, 10.0], btype="band", fs=fs, output="sos")
    g = signal.sosfiltfilt(sos2, signal.detrend(x[:16], axis=1), axis=1)
    g = g - g.mean(0, keepdims=True)
    iu = np.triu_indices(16, 1)
    rho = float(spearmanr(np.corrcoef(g)[iu], -D[iu]).correlation)
    return {"file": cal[0].name, "N": n, "A": ab[0], "B": ab[1], "q": q.tolist(), "q_ratio_1st_2nd": float(qs[0] / qs[1]), "rho_channel_order": rho}


def build_cache(log):
    cache = OUT / "epochs_cache.npz"
    meta_p = OUT / "epochs_meta.json"
    if cache.exists() and meta_p.exists():
        z = np.load(cache, allow_pickle=False)
        log(f"epoch cache loaded: {cache}")
        return {k: z[k] for k in z.files}, json.loads(meta_p.read_text(encoding="utf-8"))
    people = sorted({p.name.split("_")[0] for p in RAW.glob("[ab][0-9]_*")})
    rows, X, i2, eog, counts = [], [], [], {}, {}
    for pi, pid in enumerate(people):
        sess = sessions_with_runs(pid)
        eog[pid] = eog_assign(pid, sess[0][0])
        for si, (sd, runs) in enumerate(sess, 1):
            for ri, (rd, trials) in enumerate(runs, 1):
                x, trig, fs = read_gdf(rd / f"{rd.name}.gdf")
                assert fs == FS
                mk = markers(trig)
                ok = len(mk) == len(trials)
                i2.append({"run": rd.name, "markers": int(len(mk)), "txt_trials": len(trials), "ok": ok})
                if not ok:
                    continue
                n = x.shape[1]
                for k, (m, (rot, fb, pre)) in enumerate(zip(mk, trials)):
                    seg = np.full((19, 2 * MAXW), np.nan, dtype=np.float32)
                    lo, hi = m - MAXW, m + MAXW
                    a, b = max(lo, 0), min(hi, n)
                    seg[:, a - lo : b - lo] = x[:, a:b]
                    X.append(seg)
                    rows.append((pi, si, ri, k, rot, -1.0 if fb is None else fb, int(pre), int(m - 0), int(n - m)))
            log(f"  {pid} S{si}: {len(runs)} runs")
        log(f"person {pid} done; EOG {eog[pid]}")
    R = np.array(rows, dtype=float)
    d = {"x": np.stack(X), "person": R[:, 0].astype(int), "session": R[:, 1].astype(int), "run": R[:, 2].astype(int),
         "trial_in_run": R[:, 3].astype(int), "rot": R[:, 4], "fb_ms": R[:, 5], "fb_pre": R[:, 6].astype(int),
         "samples_before": R[:, 7].astype(int), "samples_after": R[:, 8].astype(int)}
    meta = {"people": people, "eog": eog, "I2_runs": i2}
    np.savez(cache, **d)
    meta_p.write_text(json.dumps(c2b.jsonable(meta), indent=1), encoding="utf-8")
    return d, meta


# --------------------------------------------------------------------------- models


def scores(det, xp: np.ndarray) -> np.ndarray:
    return det._scores(xp) if len(xp) else np.zeros(0)


def eog_feats(e: np.ndarray, asg: dict) -> np.ndarray:
    """C2 N2 features from EOG: VEOG = N - mean(A, B), HEOG = A - B (prereg 3c)."""
    veog = signal.detrend(e[:, asg["N"]] - 0.5 * (e[:, asg["A"]] + e[:, asg["B"]]), axis=1)
    heog = signal.detrend(e[:, asg["A"]] - e[:, asg["B"]], axis=1)
    vb = np.stack([b.mean(axis=1) for b in np.array_split(veog, 4, axis=1)], axis=1)
    hb = np.stack([b.mean(axis=1) for b in np.array_split(heog, 4, axis=1)], axis=1)
    f = [np.ptp(veog, axis=1)[:, None], veog.max(axis=1)[:, None], veog.var(axis=1)[:, None], vb,
         np.ptp(heog, axis=1)[:, None], np.abs(np.diff(heog, axis=1)).max(axis=1)[:, None] * FS, hb]
    return np.concatenate(f, axis=1)


def eog_null(ftr, ytr, fca, yca, fte):
    mu, sd = ftr.mean(0), ftr.std(0) + 1e-12
    w, b = logistic_fit((ftr - mu) / sd, ytr, lam=1.0, balanced=True)
    a, c = platt_fit(logistic_score((fca - mu) / sd, w, b), yca)
    return platt_apply(logistic_score((fte - mu) / sd, w, b), a, c)


def mean_auc_ci(p, y, g, seed=0):
    """C2 prereg 6: mean of per-person AUC; stratified bootstrap within person; 2,000 reps."""
    rng = np.random.default_rng(seed)
    gs = np.unique(g)
    per = {int(k): c2b.auc(p[g == k], y[g == k]) for k in gs}
    gidx = [np.flatnonzero(g == k) for k in gs]
    bt = np.empty(N_BOOT)
    for b in range(N_BOOT):
        vals = []
        for ix in gidx:
            s = rng.choice(ix, size=len(ix), replace=True)
            vals.append(c2b.auc(p[s], y[s]))
        bt[b] = np.nanmean(vals)
    lo, hi = np.percentile(bt, [2.5, 97.5])
    return {"mean_auc": float(np.nanmean(list(per.values()))), "ci95": [float(lo), float(hi)], "per_person": per}


# --------------------------------------------------------------------------- scoring


def score_maps(pm, yy, gg, p4, log, tagname):
    """Point metrics, paired bootstrap within person, per-map lines (prereg 5, 6c)."""
    res = {m: g113.point_metrics(pm[m], yy, gg) for m in pm}
    rng = np.random.default_rng(0)
    gidx = [np.flatnonzero(gg == k) for k in np.unique(gg)]
    boot = {m: {k: np.empty(N_BOOT) for k in KEYS} for m in pm}
    for bi in range(N_BOOT):
        ix = np.concatenate([rng.choice(i, size=len(i), replace=True) for i in gidx])
        yb, gb = yy[ix], gg[ix]
        for m in pm:
            r = g113.point_metrics(pm[m][ix], yb, gb)
            for k in KEYS:
                boot[m][k][bi] = r[k]
        if (bi + 1) % 1000 == 0:
            log(f"  [{tagname}] bootstrap {bi + 1}/{N_BOOT}")

    def delta(m, base, key, fn=lambda v: v):
        c, nd = g113.ci(fn(boot[m][key]) - fn(boot[base][key]))
        return {"point": float(fn(np.array([res[m][key]]))[0] - fn(np.array([res[base][key]]))[0]), "ci95": c, "dropped_reps": nd}

    lines = {}
    for m in pm:
        res[m]["ci95"] = {k: g113.ci(boot[m][k])[0] for k in KEYS}
        res[m]["dropped_reps"] = {k: g113.ci(boot[m][k])[1] for k in KEYS}
        res[m]["reliability_bins"] = c2b.bins(pm[m], yy)
        g3, (g3l, g3u) = res[m]["gap_0.3"], res[m]["ci95"]["gap_0.3"]
        ovr = bool(g3 <= -FLAG and g3u is not None and g3u < 0)
        ovc = bool(g3 >= FLAG and g3l is not None and g3l > 0)
        if m == "M0":
            lines[m] = {"overshoot_flag": ovr, "overconfidence_flag": ovc}
            continue
        dm = {k: delta(m, "M0", k) for k in ("ece", "hce", "brier", "auc", "gap_0.3")}
        db = {k: delta(m, "B", k) for k in ("ece", "hce", "brier")} if m != "B" else None
        res[m]["delta_vs_M0"] = dm
        if db:
            res[m]["delta_vs_B"] = db
        if "U20" in pm and m != "U20":
            res[m]["vs_U20"] = {"hce": delta(m, "U20", "hce"), "abs_gap_0.3": delta(m, "U20", "gap_0.3", np.abs)}
        up = dm["hce"]["ci95"][1]
        rules = {"P1_dHCE_upper_lt_0": bool(up is not None and up < 0), "P2_dECE_le_0.010": bool(dm["ece"]["point"] <= 0.010),
                 "P3_dBrier_le_0.002": bool(dm["brier"]["point"] <= 0.002), f"P4_n_high_ge_{p4}": bool(res[m]["n_high"] >= p4)}
        beats = all(rules.values())
        p2, p3, p4ok = list(rules.values())[1:]
        hu = res[m]["ci95"]["hce"][1]
        target = bool(np.isfinite(res[m]["hce"]) and res[m]["hce"] <= HCE_TARGET and hu is not None and hu <= HCE_UPPER and p2 and p3 and p4ok)
        line = {"rules": rules, "beats_M0": beats, "target": target, "overshoot_flag": ovr, "overconfidence_flag": ovc,
                "clean": bool(beats and target and not ovr and not ovc)}
        if db:
            bu = db["hce"]["ci95"][1]
            line["beats_B"] = bool(bu is not None and bu < 0 and db["ece"]["point"] <= 0.010 and db["brier"]["point"] <= 0.002 and p4ok)
        lines[m] = line
    return res, lines


def replication(lines, gate_ok):
    c = lines["M0"]["overconfidence_flag"]
    u = lines["U20"]
    q1 = ("REPLICATED" if (u["beats_M0"] and not u["overconfidence_flag"]) else "NOT REPLICATED") if c else "N/A (M0 not overconfident)"
    out = {"C_M0_overconfident": c, "Q1": q1, "Q1b_overshoot": "REPLICATED" if u["overshoot_flag"] else "NOT REPLICATED",
           "Q2_W075_clean": "REPLICATED" if lines["W075"]["clean"] else "NOT REPLICATED",
           "Q2_P100_clean": "REPLICATED" if lines["P100"]["clean"] else "NOT REPLICATED",
           "CV_clean": lines["CV"]["clean"]}
    if not gate_ok:
        out = {k: (f"LOW-POWER ({v})" if isinstance(v, str) else v) for k, v in out.items()}
    return out


def run_window(d, meta, wkey, log, fbx=False, exclude=(), nulls_on=True):
    """Fit per person on S1, map on S2 and S3; returns per-session scored results."""
    L = WIN[wkey]
    x = d["x"]
    pre_ok = d["samples_before"] >= L
    post_ok = d["samples_after"] >= L
    det0 = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
    post = x[:, :, MAXW : MAXW + L]
    pre = x[:, :, MAXW - L : MAXW]
    valid = pre_ok & post_ok  # epoch must stay inside the run for both detector and N3 windows
    idx_v = np.flatnonzero(valid)
    prep = np.zeros((len(x), len(C2_CH), len(range(0, L, 8))))
    prep_pre = np.zeros_like(prep)
    for i in idx_v:
        prep[i] = det0.preprocess(post[i], FS, NAMES)
        prep_pre[i] = det0.preprocess(pre[i], FS, NAMES)
    eo = np.nan_to_num(x[:, 16:19, MAXW : MAXW + L].astype(float))  # raw EOG epochs (N2); invalid epochs never used
    y = (d["rot"] != 0).astype(int)
    absrot = np.abs(d["rot"])
    P, SE, RUN = d["person"], d["session"], d["run"]
    out = {"S2": {}, "S3": {}}
    acc = {s: {m: [] for m in MAPS + CHECK_MAPS} | {"_y": [], "_g": [], "_tau": [], "_fbx": [], "_idx": [], "_allp": [], "_ally": [], "_allg": [],
                                                      "_n1": [], "_n2": [], "_n3": [], "_small": []} for s in ("S2", "S3")}
    abst = {s: {m: [] for m in MAPS} for s in ("S2", "S3")}
    params, i4 = [], 0.0
    rng1 = np.random.default_rng(1)
    drops = {"S1": 0, "S2": 0, "S3": 0}
    for pi, pid in enumerate(meta["people"]):
        if pid in exclude:
            continue
        mine = P == pi
        s1 = np.flatnonzero(mine & (SE == 1))
        nrun = int(RUN[s1].max())
        fit_all = s1[RUN[s1] <= nrun - 2]
        cal_all = s1[RUN[s1] > nrun - 2]
        drops["S1"] += int((~valid[s1]).sum())
        fit, cal = fit_all[valid[fit_all]], cal_all[valid[cal_all]]
        det = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
        det.fit_classifier_arrays(prep[fit], y[fit])
        det.calibrate_arrays(prep[cal], y[cal])
        tau, d0 = float(det.tau), float(det.delta)
        m0 = {"kind": "platt", "a": float(det._cal[0]), "c": float(det._cal[1])}
        s_cal, y_cal = det._scores(prep[cal]), y[cal]
        bmap = c2b.fit_beta(s_cal, y_cal)
        dB = c2b.delta_for(c2b.apply_map(bmap, s_cal), tau)
        # nulls (fit on S1, same splits)
        yy_sh = y.copy()
        both = np.concatenate([fit, cal])
        yy_sh[both] = rng1.permutation(y[both])
        detN1 = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
        detN1.fit_classifier_arrays(prep[fit], yy_sh[fit]).calibrate_arrays(prep[cal], yy_sh[cal])
        detN3 = ErrPDetector(channels=C2_CH, reference=(), window=(-L / FS, 0.0), calibration="platt")
        detN3.fit_classifier_arrays(prep_pre[fit], y[fit]).calibrate_arrays(prep_pre[cal], y[cal])
        asg = meta["eog"][pid]
        f_fit, f_cal = eog_feats(eo[fit], asg), eog_feats(eo[cal], asg)
        info = {"person": pid, "tau": tau, "M0": m0, "B": bmap, "n_fit": len(fit), "n_cal": len(cal)}
        for sname, sn in (("S2", 2), ("S3", 3)):
            sess = np.flatnonzero(mine & (SE == sn))
            small = sess[(absrot[sess] > 0) & (absrot[sess] < SMALL)] if sn == 3 else sess[:0]
            tr = sess[(absrot[sess] == 0) | (absrot[sess] >= SMALL)] if sn == 3 else sess
            n = len(tr)  # positions on the trial list before drops (prereg 2a)
            T_all, R_all = tr[: math.ceil(TOP * n)], tr[math.ceil(R_START * n) :]
            drops[sname] += int((~valid[tr]).sum())
            T, R = T_all[valid[T_all]], R_all[valid[R_all]]
            s_T, y_T, s_R, y_R = det._scores(prep[T]), y[T], det._scores(prep[R]), y[R]
            ne, nc = int(y_T.sum()), int(len(y_T) - y_T.sum())
            usable = ne >= MIN_ERR and nc >= MIN_COR
            fitd = {"M0": (m0, d0, False), "B": (bmap, dB, False)}
            mt = c2b.fit_platt(s_T, y_T) if usable else None

            def put(name, mp, fb):
                fitd[name] = (dict(m0, fallback="M0"), d0, True) if fb else (mp, c2b.delta_for(c2b.apply_map(mp, s_T), tau), False)

            put("U20", mt, not usable)
            for w, nm in ((0.0, "W000"), (0.5, "W050"), (0.75, "W075"), (1.0, "W100")):
                put(nm, shr.blend(m0, mt, w) if usable else None, not usable)
            okp = ne >= 1 and nc >= 1
            put("P100", shr.fit_pool(s_T, y_T, s_cal, y_cal, 100) if okp else None, not okp)
            if usable:
                wcv, losses, used = shr.cv_weight(m0, s_T, y_T)
                put("CV", shr.blend(m0, mt, wcv), False)
                info[f"{sname}_CV"] = {"w": wcv, "cv_logloss": losses, "blocks_used": used}
            else:
                put("CV", None, True)
                info[f"{sname}_CV"] = {"w": None, "fallback": "M0"}
            a = acc[sname]
            for m in MAPS + CHECK_MAPS:
                p = c2b.apply_map(fitd[m][0], s_R)
                a[m].append(p)
                if m in MAPS:
                    abst[sname][m].append(np.abs(_logit(p) - _logit(tau)) < fitd[m][1])
            p_det, _ = det.predict_arrays(prep[R])
            i4 = max(i4, float(np.max(np.abs(p_det - a["M0"][-1]))))
            a["_y"].append(y_R); a["_g"].append(np.full(len(R), pi)); a["_tau"].append(np.full(len(R), tau)); a["_idx"].append(R)
            a["_fbx"].append(~(((d["fb_ms"][R] >= 0) & (d["fb_ms"][R] < FB_MS)) | (d["fb_pre"][R] == 1)))
            allv = tr[valid[tr]]
            a["_allp"].append(det._scores(prep[allv])); a["_ally"].append(y[allv]); a["_allg"].append(np.full(len(allv), pi))
            a["_n1"].append(detN1._scores(prep[allv])); a["_n3"].append(detN3._scores(prep_pre[allv]))
            a["_n2"].append(eog_null(f_fit, y[fit], f_cal, y_cal, eog_feats(eo[allv], asg)) if len(allv) else np.zeros(0))
            sv = small[valid[small]]
            a["_small"].append((pi, scores(det, prep[sv]), absrot[sv], s_R[y_R == 0]))
            info[sname] = {"T": [len(T), ne], "R": [len(R), int(y_R.sum())], "usable": usable,
                           "maps": {m: {"map": fitd[m][0], "delta": fitd[m][1], "fallback_to_M0": fitd[m][2]} for m in fitd}}
        params.append(info)
        log(f"[{wkey}] person {pid} done; CV w S2/S3: {info['S2_CV']['w']}/{info['S3_CV']['w']}")
    for sname in ("S2", "S3"):
        a = acc[sname]
        yy, gg = np.concatenate(a["_y"]), np.concatenate(a["_g"])
        pm = {m: np.concatenate(a[m]) for m in MAPS}
        chk = {m: np.concatenate(a[m]) for m in CHECK_MAPS}
        integ = {"W100_eq_U20": float(np.max(np.abs(chk["W100"] - pm["U20"]))), "W000_eq_M0": bool(np.array_equal(chk["W000"], pm["M0"]))}
        ay, ag = np.concatenate(a["_ally"]), np.concatenate(a["_allg"])
        gate = mean_auc_ci(np.concatenate(a["_allp"]), ay, ag)
        nulls = {"N1_shuffled": mean_auc_ci(np.concatenate(a["_n1"]), ay, ag), "N2_eog": mean_auc_ci(np.concatenate(a["_n2"]), ay, ag),
                 "N3_pre_marker": mean_auc_ci(np.concatenate(a["_n3"]), ay, ag)}
        null_pass = all(gate["ci95"][0] > v["ci95"][1] for v in nulls.values())
        p4 = P4[sname] if not exclude else math.ceil(0.03 * len(yy))
        res, lines = score_maps(pm, yy, gg, p4, log, f"{wkey} {sname}")
        for m in MAPS:
            res[m]["abstain_rate"] = float(np.concatenate(abst[sname][m]).mean())
            res[m]["balanced_accuracy"] = c2b.bal_acc((pm[m] >= np.concatenate(a["_tau"])).astype(int), yy)
            res[m]["n_fallback_people"] = int(sum(pp[sname]["maps"][m]["fallback_to_M0"] for pp in params))
        gate_ok = gate["ci95"][0] > 0.60
        o = {"n_R": int(len(yy)), "n_R_err": int(yy.sum()), "gate_auc_all_trials": gate, "gate_pass": gate_ok, "nulls": nulls,
             "detector_beats_nulls": null_pass, "maps": res, "lines": lines, "replication": replication(lines, gate_ok), "integrity_I4": integ}
        if fbx:
            keep = np.concatenate(a["_fbx"])
            r2, l2 = score_maps({m: pm[m][keep] for m in MAPS}, yy[keep], gg[keep], p4, log, f"{wkey} {sname} FBX")
            o["FBX"] = {"n_R": int(keep.sum()), "n_removed": int((~keep).sum()), "maps": r2, "lines": l2, "replication": replication(l2, gate_ok)}
        if sname == "S3":
            rep = {"per_person": {}, "pooled": {}}
            buckets = {"3-9": (0, 10), "12-17": (10, SMALL)}
            for name, (lo, hi) in buckets.items():
                vals = []
                for pi, ss, rr, s0 in a["_small"]:
                    m = (rr > lo) & (rr < hi)
                    if m.sum() and len(s0):
                        v = c2b.auc(np.concatenate([ss[m], s0]), np.r_[np.ones(m.sum()), np.zeros(len(s0))])
                        vals.append(v)
                        rep["per_person"].setdefault(meta["people"][pi], {})[name] = v
                rep["pooled"][name] = {"mean_auc": float(np.nanmean(vals)), "n_people": len(vals),
                                       "n_trials": int(sum(((rr > lo) & (rr < hi)).sum() for _, _, rr, _ in a["_small"]))}
            allsm = [c2b.auc(np.concatenate([ss, s0]), np.r_[np.ones(len(ss)), np.zeros(len(s0))]) for _, ss, _, s0 in a["_small"] if len(ss)]
            rep["pooled"]["3-17_all"] = {"mean_auc": float(np.nanmean(allsm)), "n_people": len(allsm)}
            rep["pooled"][">=20 (R errors vs R correct)"] = {"mean_auc": res["M0"]["auc"]}
            o["S3_small_rotations"] = rep
        out[sname] = o
        o["P4_min_n_high"] = p4
        np.savez(OUT / f"per_trial_{wkey}_{sname}.npz", y=yy, person=gg, tau=np.concatenate(a["_tau"]), index=np.concatenate(a["_idx"]),
                 fbx_keep=np.concatenate(a["_fbx"]), **{f"{m}__p": pm[m] for m in MAPS}, **{f"{m}__abstain": np.concatenate(abst[sname][m]) for m in MAPS})
    (OUT / f"map_params_{wkey}.json").write_text(json.dumps(c2b.jsonable(params), indent=1), encoding="utf-8")
    out["I4_M0_vs_detector_max_abs_dp"] = i4
    out["epoch_drops"] = drops
    return out


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    log = g113.Tee(HERE / "results" / "run.log")
    log(f"G1.1.10/11 Iwane fresh test; {LABEL}")
    fzj = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    fz = fzj["sha256"]
    i0 = {k: sha256((HERE / k).resolve()) == v for k, v in fz.items()}
    i0["label_counts_output"] = sha256(OUT / "label_counts.txt") == fzj["label_counts_output"]["sha256"]
    log(f"I0 freeze hashes: {i0}")
    if not all(i0.values()):
        log("I0 failed; stop")
        return 2
    dl = LOG_DL.read_text(encoding="utf-8")
    i1 = f"md5 OK {MD5}" in dl and "EXTRACT DONE" in dl and (RAW / "a1_20190403").exists()
    log(f"I1 md5-verified extracted copy: {i1}")
    if not i1:
        return 3
    d, meta = build_cache(log)
    i2 = all(r["ok"] for r in meta["I2_runs"])
    log(f"I2 markers == txt trials in all {len(meta['I2_runs'])} runs: {i2}")
    # I3: counts before drops equal the frozen label counts (prereg 2b)
    s = (OUT / "label_counts.txt").read_text(encoding="utf-8")
    frozen = json.loads(s[: s.rindex("}") + 1])
    y = (d["rot"] != 0).astype(int)
    absr = np.abs(d["rot"])
    i3 = True
    for pi, pid in enumerate(meta["people"]):
        m = d["person"] == pi
        s1 = m & (d["session"] == 1)
        nrun = int(d["run"][s1].max())
        fit, cal = s1 & (d["run"] <= nrun - 2), s1 & (d["run"] > nrun - 2)
        i3 &= [int(fit.sum()), int(y[fit].sum())] == frozen[pid]["fit"] and [int(cal.sum()), int(y[cal].sum())] == frozen[pid]["cal"]
        for sn in (2, 3):
            tr = np.flatnonzero(m & (d["session"] == sn) & ((absr == 0) | (absr >= SMALL) if sn == 3 else True))
            n = len(tr)
            T, R = tr[: math.ceil(TOP * n)], tr[math.ceil(R_START * n) :]
            f = frozen[pid][f"S{sn}"]
            i3 &= n == f["n"] and [len(T), int(y[T].sum())] == f["T"] and [len(R), int(y[R].sum())] == f["R"]
    log(f"I3 label counts equal prereg 2b: {bool(i3)}")
    eog = meta["eog"]
    flagged = [p for p, v in eog.items() if v["rho_channel_order"] < 0.5]
    log(f"EOG nasion channel per person: { {p: v['N'] for p, v in eog.items()} }; channel-order rho min {min(v['rho_channel_order'] for v in eog.values()):.3f}; flagged {flagged}")
    if not (i2 and i3):
        (HERE / "results" / "summary.json").write_text(json.dumps({"stopped": True, "I2": i2, "I3": bool(i3)}, indent=1))
        log("integrity failed; stop")
        return 4
    prim = run_window(d, meta, "primary", log, fbx=True)
    i4 = {"M0_vs_detector_max_abs_dp": prim["I4_M0_vs_detector_max_abs_dp"],
          **{f"{s}_{k}": v for s in ("S2", "S3") for k, v in prim[s]["integrity_I4"].items()}}
    i4_pass = i4["M0_vs_detector_max_abs_dp"] <= 1e-9 and all((v <= 1e-9) if isinstance(v, float) else v for k, v in i4.items() if k != "M0_vs_detector_max_abs_dp")
    log(f"I4: {i4} pass={i4_pass}")
    if not i4_pass:
        return 5
    sw = run_window(d, meta, "SW", log)
    flagged_run = None
    if flagged:
        fl = run_window(d, meta, "primary_minus_flagged", log, exclude=tuple(flagged))
        flagged_run = {"excluded": flagged, **{k: fl[k] for k in ("S2", "S3")}}
    summary = {
        "label": LABEL,
        "cards": "G1.1.10 + G1.1.11",
        "prereg_sha256": fz["prereg.md"],
        "frozen_hashes": fz,
        "run_py_sha256": sha256(Path(__file__)),
        "hash_note": "SHA-256 over working-tree bytes as read from disk",
        "integrity": {"I0": i0, "I1": i1, "I2": i2, "I3": bool(i3), "I4": i4, "I4_pass": i4_pass},
        "data_check": {"rho_channel_order": {p: v["rho_channel_order"] for p, v in eog.items()}, "flagged": flagged, "sensitivity": flagged_run},
        "eog_assignment": eog,
        "epoch_drops": {"primary": prim["epoch_drops"], "SW": sw["epoch_drops"]},
        "primary": {k: prim[k] for k in ("S2", "S3")},
        "SW": {k: sw[k] for k in ("S2", "S3")},
        "card_verdict_S2": prim["S2"]["replication"],
        "holds_on_S3": prim["S3"]["replication"],
        "n_boot": N_BOOT,
        "runtime_s": round(time.time() - t0, 1),
    }
    (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1), encoding="utf-8")
    for wk, rr in (("primary", prim), ("SW", sw)) + ((("minus_flagged", flagged_run),) if flagged_run else ()):
        for sname in ("S2", "S3"):
            o = rr[sname]
            g = o["gate_auc_all_trials"]
            log(f"== [{wk}] {sname}: gate AUC {g['mean_auc']:.3f} [{g['ci95'][0]:.3f}, {g['ci95'][1]:.3f}] pass={o['gate_pass']}; "
                f"nulls { {k: round(v['mean_auc'], 3) for k, v in o['nulls'].items()} } beats nulls={o['detector_beats_nulls']}; R {o['n_R']} ({o['n_R_err']})")
            blocks = [("", o)] + ([("FBX ", o["FBX"])] if "FBX" in o else [])
            for pre, oo in blocks:
                log(f"{pre}map   ECE    HCE [CI]              |H|  Brier   G0.3 [CI]               beats  target ovr   ovc   clean")
                for m in MAPS:
                    r, c, v = oo["maps"][m], oo["maps"][m]["ci95"], oo["lines"][m]
                    h = "nan" if r["hce"] is None or not np.isfinite(r["hce"]) else f"{r['hce']:.3f}"
                    log(f"{pre}{m:5s} {r['ece']:.3f}  {h} [{c['hce'][0]}, {c['hce'][1]}]  {r['n_high']:4d}  {r['brier']:.4f}  {r['gap_0.3']:+.3f} "
                        f"[{c['gap_0.3'][0]:+.3f}, {c['gap_0.3'][1]:+.3f}]  {v.get('beats_M0', '-')!s:5} {v.get('target', '-')!s:5} {v['overshoot_flag']!s:5} {v['overconfidence_flag']!s:5} {v.get('clean', '-')}")
                log(f"{pre}replication: {oo['replication']}")
    log(f"S3 small rotations (primary): {prim['S3']['S3_small_rotations']['pooled']}")
    log(f"card verdict (S2): {summary['card_verdict_S2']}; holds on S3: {summary['holds_on_S3']}; runtime {summary['runtime_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
