"""F7.2.11 ErrP side (prereg 3): the F5.4.3 X-IK recipe, recomputed with the committed F5.4.3 functions and
errp.py, and its reproduction gate G-R6 (ii). Our own code, Apache-2.0.

Data: the G1.1.10 Iwane epoch cache (hash pinned by the F7.2.9 freeze) and the F5.4.3 Kueper cache (hash pinned
here; it was built by committed code from the md5-verified Kueper EEG.zip). Neither raw folder is opened.
One detector is fitted on all 16 Iwane people (S1 fit runs, 0-0.50 s at 512 Hz), its Platt map M0 on their S1 cal
runs, and it scores every Kueper main-set epoch (key xx: TP9/TP10 reference, FCz restored, 512 Hz).
F5.4.3 refits the same detector once per Kueper test person (8 identical fits); one fit here gives the same values,
which G-R6 (ii) checks against per_trial_X_IK.npz.
"""
from __future__ import annotations

import json
import zipfile

import numpy as np

import kp_common as KC

IW_KEYS = ("x", "person", "session", "run", "samples_before", "samples_after")
K_KEYS = ("xx", "person", "set", "trial", "y", "squeeze_s", "before_x", "after_x")


def _npz_keys(path, keys) -> dict:
    out = {}
    with zipfile.ZipFile(path) as z:
        for k in keys:
            with z.open(f"{k}.npy") as f:
                out[k] = np.lib.format.read_array(f, allow_pickle=False)
    return out


def iwane_xik_arrays(E) -> dict:
    """Iwane fit / cal arrays of the X-IK fold, exactly as F5.4.3 main (iw_prep(L_X), split, mixed_folds)."""
    F = E.F543
    par = F.par
    cache = E.RTC.CACHE
    if KC.sha256_file(cache) != E.RTC.freeze()["inputs"]["epoch_cache"]["sha256"]:
        raise SystemExit("Iwane epoch cache hash differs from the F7.2.9 freeze")
    d = _npz_keys(cache, IW_KEYS + ("rot",))
    P, SE, RUN = d["person"], d["session"], d["run"]
    yI = (d["rot"] != 0).astype(int)
    MW, L = par.MAXW, F.L_X
    sel = np.flatnonzero(SE <= 2)
    x = d.pop("x")
    seg = x[sel, :, MW: MW + L]
    del x
    valid = (d["samples_before"][sel] >= L) & (d["samples_after"][sel] >= L)
    d0 = F.det_new(L, F.FS_I)
    pX = np.zeros((len(sel), len(F.C2_CH), len(range(0, L, 8))))
    for j in np.flatnonzero(valid):
        pX[j] = d0.preprocess(seg[j], F.FS_I, par.NAMES)
    del seg
    Ps, SEs, RUNs, ys = P[sel], SE[sel], RUN[sel], yI[sel]
    Xf, yf, Xc, yc = [], [], [], []
    n_people = int(Ps.max()) + 1
    for q in range(n_people):
        s1 = np.flatnonzero((Ps == q) & (SEs == 1))
        nrun = int(RUNs[s1].max())
        f, c = s1[RUNs[s1] <= nrun - 2], s1[RUNs[s1] > nrun - 2]
        f, c = f[valid[f]], c[valid[c]]
        Xf.append(pX[f]); yf.append(ys[f]); Xc.append(pX[c]); yc.append(ys[c])
    return dict(Xf=np.concatenate(Xf), yf=np.concatenate(yf), Xc=np.concatenate(Xc), yc=np.concatenate(yc),
                n_people=n_people)


def kueper_arrays(E) -> dict:
    F = E.F543
    path = KC.F543_OUT / "kueper_cache.npz"
    k = _npz_keys(path, K_KEYS)
    L, Mx = F.L_X, F.MAXKX
    X = k.pop("xx")
    seg = X[:, :, Mx: Mx + L]
    valid = (k["before_x"] >= L) & (k["after_x"] >= L)
    d0 = F.det_new(L, F.FS_X)
    pKX = np.zeros((len(X), 8, len(range(0, L, 8))))
    for j in np.flatnonzero(valid):
        pKX[j] = d0.preprocess(seg[j].astype(float), F.FS_X, F.C2_CH)
    del X, seg
    k["valid"] = valid
    k["pKX"] = pKX
    return k


def fit_xik(E, iw: dict):
    F = E.F543
    det = F.ErrPDetector(channels=F.C2_CH, reference=(), window=(0.0, F.L_X / F.FS_X), calibration="platt")
    det.fit_classifier_arrays(iw["Xf"], iw["yf"])
    det.calibrate_arrays(iw["Xc"], iw["yc"])
    return det


def score_rows(det, pKX: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    s = det._scores(pKX[rows])
    p, _ab = det.predict_arrays(pKX[rows])
    return s, p


def xik_stage(E) -> dict:
    """e (M0 probability) and s (raw score) for every Kueper cache row; NaN where the epoch is not valid.
    Also the reproduction, determinism and label-free checks (G-R6 ii; G-I)."""
    F = E.F543
    iw = iwane_xik_arrays(E)
    kq = kueper_arrays(E)
    det = fit_xik(E, iw)
    n = len(kq["person"])
    e = np.full(n, np.nan)
    s = np.full(n, np.nan)
    order = []
    people = np.unique(kq["person"])
    for q in people:
        t = np.flatnonzero(kq["person"] == q)
        t = t[kq["valid"][t]]
        order.append(t)
    rows = np.concatenate(order)
    s_, p_ = score_rows(det, kq["pKX"], rows)
    s[rows], e[rows] = s_, p_
    # determinism: an independent second fit gives the same scores, bitwise
    det2 = fit_xik(E, iw)
    s2, p2 = score_rows(det2, kq["pKX"], rows)
    determ = bool(np.array_equal(s2, s_) and np.array_equal(p2, p_))
    # label-free (G-I): the scores do not depend on the Kueper labels or the calibration sets
    rng = np.random.default_rng(0)
    kshuf = dict(kq, y=rng.permutation(kq["y"]), set=rng.permutation(kq["set"]))
    s3, p3 = score_rows(det, kshuf["pKX"], rows)
    label_free = bool(np.array_equal(s3, s_) and np.array_equal(p3, p_))
    # G-R6 (ii): per_trial_X_IK.npz of F5.4.3 (p, s, y in the same order), counts, mean per-person AUC
    ref = np.load(KC.F543_OUT / "per_trial_X_IK.npz", allow_pickle=False)
    y = kq["y"][rows].astype(int)
    g = kq["person"][rows].astype(int)
    same_order = bool(len(ref["p"]) == len(rows) and np.array_equal(ref["y"].astype(int), y)
                      and np.array_equal(ref["g"].astype(int) - 16, g))
    dp = float(np.max(np.abs(ref["p"] - p_))) if same_order else float("inf")
    ds = float(np.max(np.abs(ref["s"] - s_))) if same_order else float("inf")
    per = F.person_auc(s_, y, g, people)
    mean_auc = float(np.nanmean(per))
    want = json.loads((KC.F543_DIR / "results" / "summary.json").read_text(encoding="utf-8"))["arms"]["X_IK"]
    g6 = dict(same_order=same_order, max_abs_dp=dp, max_abs_ds=ds, p_within_1e9=bool(dp <= 1e-9),
              n_trials=int(len(rows)), n_errors=int(y.sum()),
              counts_equal=bool(len(rows) == want["n_trials"] == 2400 and int(y.sum()) == want["n_errors"] == 480),
              mean_auc_4dp_equal=bool(round(mean_auc, 4) == round(want["auc"]["mean_auc"], 4) == 0.8372),
              deterministic=determ)
    g6["pass_"] = bool(g6["same_order"] and g6["p_within_1e9"] and g6["counts_equal"] and g6["mean_auc_4dp_equal"]
                       and determ)
    lab = dict(person=kq["person"].astype(int), set=kq["set"].astype(int), y=kq["y"].astype(int),
               squeeze_s=kq["squeeze_s"].astype(float), valid=kq["valid"])
    return dict(e=e, s=s, lab=lab, g_r6_ii=g6, label_free=label_free,
                fit=dict(n_fit=int(len(iw["yf"])), n_cal=int(len(iw["yc"])), n_iwane_people=iw["n_people"]))


def counts_ok(lab: dict) -> dict:
    """G-KP counts from the cache labels: 8 people x 10 main sets x (6 errors, 24 correct)."""
    P, Sx, y = lab["person"], lab["set"], lab["y"]
    ok = len(np.unique(P)) == 8
    for p in np.unique(P):
        for st in range(1, 11):
            m = (P == p) & (Sx == st)
            ok &= int(m.sum()) == 30 and int(y[m].sum()) == 6
    ok &= set(np.unique(Sx).tolist()) == set(range(1, 11))
    return dict(people_8_sets_10_6_24=bool(ok), all_valid=bool(np.all(lab["valid"])))
