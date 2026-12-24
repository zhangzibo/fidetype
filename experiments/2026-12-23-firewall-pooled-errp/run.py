"""Card F5.4.3: run the F5.4.2 prereg (pooled cross-person ErrP detector, leave-one-person-out).

Follows prereg.md (frozen 2026-12-23) and the dated amendments in freeze.json.
Datasets (both CC BY 4.0): Iwane 2023 (Zenodo 6415455) through the parent G1.1.10 epoch cache, and
Kueper 2024 orthosis (Zenodo 8345429) read from the md5-verified extract. Downloaded files are data only:
nothing in them is run. No weights are saved. Per-person values, per-trial scores, fold lists and caches go to
<bci-data>/derived/2026-12-23-firewall-pooled-errp/. Only aggregate numbers go to results/summary.json and
results/run.log. Each finished arm is saved there as a checkpoint; a restart skips finished arms.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-pooled-errp/run.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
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


par = _load("iwane_fresh_run", EXP / "2026-12-21-ghost-iwane-fresh" / "run.py")  # parent recipe, cache, mean_auc_ci, eog_feats
c2b, g113 = par.c2b, par.g113

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
KRAW = DATA / "raw" / "kueper2024-orthosis-errp" / "extracted" / "EEG" / "EEG"
KLOG = DATA / "raw" / "kueper2024-orthosis-errp.download.log"
OUT = DATA / "derived" / "2026-12-23-firewall-pooled-errp"
FS_I, FS_K, FS_X = 512.0, 500.0, 512.0
C2_CH = par.C2_CH
K_PICK = ("FZ", "FC1", None, "FC2", "C1", "CZ", "C2", "CPZ")  # None = FCz (the recording reference, restored as zeros)
L_A = round(0.70 * FS_I)  # 358
L_K = round(0.50 * FS_K)  # 250
L_K70 = round(0.70 * FS_K)  # 350
L_X = round(0.50 * FS_X)  # 256
MAXK = L_K70
MAXKX = L_X
N_BOOT = 2000
LIMIT = 0.70
ECE_MAX, HCE_MAX, HCE_UP = 0.05, 0.10, 0.15
GAP = -0.05
KSQ_S = 0.65
ALKORK = {"orthosis": 0.934, "iwane_unseen": {"20": 0.73, "40": 0.82, "60": 0.88}, "iwane_within": {"20": 0.758, "40": 0.853, "60": 0.898}}
PARENT_GATE = (0.898, 0.888, 0.907)
MD5_K = {"EEG.zip": "d482a403159f0dd74d729676ddcf02f9", "Metadata.zip": "082685188c372a6d733e2742c66596f7"}
LABEL = "Iwane 2023 (Zenodo 6415455) + Kueper 2024 (Zenodo 8345429), both CC BY 4.0"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def det_new(L, fs, pre=False):
    w = (-L / fs, 0.0) if pre else (0.0, L / fs)
    return ErrPDetector(channels=C2_CH, reference=(), window=w, calibration="platt")


def prep_all(x, fs, names):
    d0 = det_new(x.shape[-1], fs)
    return np.stack([d0.preprocess(e, fs, names) for e in x]) if len(x) else np.zeros((0, len(C2_CH), 0))


# --------------------------------------------------------------------------- Kueper data


MK = re.compile(r"^Mk\d+=([^,]*),([^,]*),(\d+),")


def vmrk(path: Path):
    out = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = MK.match(ln.strip())
        if m:
            out.append((m.group(2).replace(" ", ""), int(m.group(3)) - 1))  # amendment A2: 0-based
    return out


def k_sets(pid):
    files = sorted((KRAW / pid / "data").glob("*_multi_set*.vhdr"), key=lambda p: int(re.search(r"_set(\d+)$", p.stem).group(1)))
    return files


def k_channels(names):
    return [n.upper() for n in names]


def k_read(vhdr: Path):
    import mne

    raw = mne.io.read_raw_brainvision(vhdr, preload=True, verbose="ERROR")
    names = list(raw.ch_names)
    x = raw.get_data()
    return x, names, float(raw.info["sfreq"]), raw.get_channel_types()


def k_reref(x, names):
    """Prereg 3a: FCz restored as zeros, then every EEG channel minus mean(TP9, TP10). Returns dict of channels (uV)."""
    up = k_channels(names)
    ix = {n: i for i, n in enumerate(up)}
    ref = 0.5 * (x[ix["TP9"]] + x[ix["TP10"]]) * 1e6
    get = lambda n: x[ix[n]] * 1e6 - ref  # noqa: E731
    eeg = np.stack([(np.zeros(x.shape[1]) - ref) if n is None else get(n) for n in K_PICK])
    eye = np.stack([get("FP1"), get("FP2"), get("AF7"), get("AF8")])
    acc = np.stack([x[ix["X_DIR"]], x[ix["Y_DIR"]], x[ix["Z_DIR"]]])
    i6 = float(np.max(np.abs(eeg[2] - (-ref))))
    return eeg, eye, acc, i6


def k_datacheck(x, names):
    import mne

    pos = {k.upper(): v for k, v in mne.channels.make_standard_montage("standard_1005").get_positions()["ch_pos"].items()}
    up = k_channels(names)
    eeg_i = [i for i, n in enumerate(up) if n in pos]
    P = np.array([pos[up[i]] for i in eeg_i])
    D = np.linalg.norm(P[:, None] - P[None], axis=-1)
    sos = signal.butter(4, [1.0, 10.0], btype="band", fs=FS_K, output="sos")
    g = signal.sosfiltfilt(sos, signal.detrend(x[eeg_i], axis=1), axis=1)
    g = g - g.mean(0, keepdims=True)
    iu = np.triu_indices(len(eeg_i), 1)
    return float(spearmanr(np.corrcoef(g)[iu], -D[iu]).correlation), len(eeg_i)


def cut(x, m, half):
    n = x.shape[1]
    seg = np.full((x.shape[0], 2 * half), np.nan, dtype=np.float32)
    lo, hi = m - half, m + half
    a, b = max(lo, 0), min(hi, n)
    seg[:, a - lo : b - lo] = x[:, a:b]
    return seg


def build_kueper(log):
    cache = OUT / "kueper_cache.npz"
    meta_p = OUT / "kueper_meta.json"
    if cache.exists() and meta_p.exists():
        z = np.load(cache, allow_pickle=False)
        log(f"Kueper cache loaded: {cache.name}")
        return {k: z[k] for k in z.files}, json.loads(meta_p.read_text(encoding="utf-8"))
    people = sorted(p.name for p in KRAW.iterdir() if p.is_dir())
    rows, E, EY, AC, EX, layouts, i3, rho, i6 = [], [], [], [], [], set(), [], {}, 0.0
    for pi, pid in enumerate(people):
        files = k_sets(pid)
        for si, vh in enumerate(files, 1):
            x, names, fs, _ = k_read(vh)
            layouts.add(tuple(names))
            mk = vmrk(vh.with_suffix(".vmrk"))
            n96 = sum(d == "S96" for d, _ in mk)
            n48 = sum(d == "S48" for d, _ in mk)
            i3.append({"set": vh.stem, "S96": n96, "S48": n48, "fs": fs, "n_ch": len(names)})
            if si == 1:  # amendment A1: lowest-numbered main set
                rho[pid] = k_datacheck(x, names)
            eeg, eye, acc, d6 = k_reref(x, names)
            i6 = max(i6, d6)
            allc = np.concatenate([eeg, eye, acc])
            xr = signal.resample_poly(eeg, 256, 250, axis=1)  # prereg 4: cross-display arms at 512 Hz
            sq = [s for d, s in mk if d == "S80"]
            n = x.shape[1]
            for k, (d, s) in enumerate([(d, s) for d, s in mk if d in ("S96", "S48")]):
                y = int(d == "S96")
                nxt = [q for q in sq if q > s]
                delay = (nxt[0] - s) / fs if (y and nxt) else -1.0
                E.append(cut(allc, s, MAXK))
                mx = int(round(s * 512 / 500))
                EX.append(cut(xr, mx, MAXKX))
                rows.append((pi, si, k, y, delay, s, n - s, mx, xr.shape[1] - mx))
            log(f"  Kueper {pid} set {si}/{len(files)} read")
        log(f"Kueper person {pi + 1}/{len(people)} done")
    R = np.array(rows, dtype=float)
    E = np.stack(E)
    d = {"x": E[:, :8], "eye": E[:, 8:12], "acc": E[:, 12:15], "xx": np.stack(EX), "person": R[:, 0].astype(int), "set": R[:, 1].astype(int),
         "trial": R[:, 2].astype(int), "y": R[:, 3].astype(int), "squeeze_s": R[:, 4], "before": R[:, 5].astype(int), "after": R[:, 6].astype(int),
         "before_x": R[:, 7].astype(int), "after_x": R[:, 8].astype(int)}
    meta = {"people": people, "I3_sets": i3, "layouts": [list(l) for l in layouts], "data_check_rho": rho, "I6_max_abs": i6}
    np.savez(cache, **d)
    meta_p.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return d, meta


# --------------------------------------------------------------------------- features for nulls


def eye_feats(veog, heog, fs):
    veog = signal.detrend(veog, axis=1)
    heog = signal.detrend(heog, axis=1)
    vb = np.stack([b.mean(axis=1) for b in np.array_split(veog, 4, axis=1)], axis=1)
    hb = np.stack([b.mean(axis=1) for b in np.array_split(heog, 4, axis=1)], axis=1)
    f = [np.ptp(veog, axis=1)[:, None], veog.max(axis=1)[:, None], veog.var(axis=1)[:, None], vb,
         np.ptp(heog, axis=1)[:, None], np.abs(np.diff(heog, axis=1)).max(axis=1)[:, None] * fs, hb]
    return np.concatenate(f, axis=1)


def acc_feats(a):
    out = []
    for c in range(a.shape[1]):
        z = signal.detrend(a[:, c], axis=1)
        out += [np.stack([b.mean(axis=1) for b in np.array_split(z, 4, axis=1)], axis=1), np.ptp(z, axis=1)[:, None]]
    return np.concatenate(out, axis=1)


def feat_null(ftr, ytr, fca, yca, fte):
    mu, sd = ftr.mean(0), ftr.std(0) + 1e-12
    w, b = logistic_fit((ftr - mu) / sd, ytr, lam=1.0, balanced=True)
    a, c = platt_fit(logistic_score((fca - mu) / sd, w, b), yca)
    return platt_apply(logistic_score((fte - mu) / sd, w, b), a, c)


# --------------------------------------------------------------------------- statistics


def draws(n):
    return np.random.default_rng(0).integers(0, n, size=(N_BOOT, n))  # amendment A4


def person_auc(s, y, g, people):
    return np.array([c2b.auc(s[g == k], y[g == k]) for k in people])


def auc_ci(per, D):
    bt = np.nanmean(per[D], axis=1)
    lo, hi = np.percentile(bt, [2.5, 97.5])
    return {"mean_auc": float(np.nanmean(per)), "ci95": [float(lo), float(hi)], "n_people": int(np.isfinite(per).sum())}


def calib(p, y, g, people, D):
    """Pooled calibration metrics with person-level bootstrap (resample people, pool their trials)."""
    pt = g113.point_metrics(p, y, g)
    idx = [np.flatnonzero(g == k) for k in people]
    bt = {k: np.empty(N_BOOT) for k in ("ece", "hce", "brier", "gap_0.3")}
    for b in range(N_BOOT):
        ix = np.concatenate([idx[j] for j in D[b]])
        pb, yb = p[ix], y[ix]
        bt["ece"][b] = c2b.ece(pb, yb)
        bt["hce"][b] = c2b.hce(pb, yb)[0]
        bt["brier"][b] = float(np.mean((pb - yb) ** 2))
        bt["gap_0.3"][b] = g113.gap(pb, yb, 0.3)
    out = {k: float(pt[k]) for k in ("ece", "hce", "brier", "gap_0.3", "gap_H")}
    out["n_high"] = int(pt["n_high"])
    out["ci95"] = {k: g113.ci(v)[0] for k, v in bt.items()}
    out["reliability_bins"] = c2b.bins(p, y)
    return out


# --------------------------------------------------------------------------- LOPO core


def lopo(folds, log, tag):
    """folds: list of dicts with fit X/y, cal X/y, test X, test y, test person; returns per-trial arrays (scores, M0 p, B p, abstain, tau)."""
    res = []
    for i, f in enumerate(folds):
        det = ErrPDetector(channels=C2_CH, reference=(), window=f["window"], calibration="platt")
        det.fit_classifier_arrays(f["Xf"], f["yf"])
        det.calibrate_arrays(f["Xc"], f["yc"])
        s_c = det._scores(f["Xc"])
        bmap = c2b.fit_beta(s_c, f["yc"])
        s = det._scores(f["Xt"])
        p, ab = det.predict_arrays(f["Xt"])
        pB = c2b.apply_map(bmap, s)
        res.append({"s": s, "p": p, "pB": pB, "abst": ab, "tau": float(det.tau), "y": f["yt"], "g": np.full(len(s), f["person"]),
                    "M0": [float(det._cal[0]), float(det._cal[1])], "B": bmap, "train_people": f["train_people"]})
        log(f"  [{tag}] fold {i + 1}/{len(folds)} done")
    return res


def cat(res, k):
    return np.concatenate([r[k] for r in res])


def summarize(res, people, D, log, tag, with_cal=True):
    s, y, g, p, pB, ab = cat(res, "s"), cat(res, "y"), cat(res, "g"), cat(res, "p"), cat(res, "pB"), cat(res, "abst")
    tau = np.concatenate([np.full(len(r["s"]), r["tau"]) for r in res])
    per = person_auc(s, y, g, people)
    o = {"n_trials": int(len(y)), "n_errors": int(y.sum()), "auc": auc_ci(per, D)}
    if with_cal:
        o["M0"] = calib(p, y, g, people, D)
        o["B"] = calib(pB, y, g, people, D)
        o["M0"]["balanced_accuracy_at_tau"] = c2b.bal_acc((p >= tau).astype(int), y)
        o["M0"]["abstain_rate"] = float(ab.mean())
    log(f"[{tag}] mean per-person AUC {o['auc']['mean_auc']:.3f} [{o['auc']['ci95'][0]:.3f}, {o['auc']['ci95'][1]:.3f}]"
        + (f"; M0 ECE {o['M0']['ece']:.3f}, HCE {o['M0']['hce']:.3f} [{o['M0']['ci95']['hce'][0]:.3f}, {o['M0']['ci95']['hce'][1]:.3f}]" if with_cal else ""))
    return o, per


# --------------------------------------------------------------------------- main


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    log = g113.Tee(HERE / "results" / "run.log")
    log(f"F5.4.3 pooled cross-person ErrP detector; {LABEL}")
    fzj = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    i0 = {k: sha256((HERE / k).resolve()) == v for k, v in fzj["sha256"].items()}
    i0["label_counts_output"] = sha256(OUT / "label_counts.txt") == fzj["label_counts_output"]["sha256"]
    i0["parent_summary_seen"] = sha256((HERE / fzj["parent_results_seen"]["path"]).resolve()) == fzj["parent_results_seen"]["sha256"]
    log(f"I0 freeze hashes all match: {all(i0.values())}; amendments: {[a['id'] for a in fzj['amendments']]}")
    if not all(i0.values()):
        log(f"I0 failed: {i0}; stop")
        return 2
    dl_i = par.LOG_DL.read_text(encoding="utf-8")
    dl_k = KLOG.read_text(encoding="utf-8")
    i1 = (f"md5 OK {par.MD5}" in dl_i and "EXTRACT DONE" in dl_i and all(f"{f} md5 OK {m}" in dl_k for f, m in MD5_K.items())
          and "EXTRACT DONE" in dl_k and KRAW.exists())
    log(f"I1 md5-verified extracts: {i1}")
    if not i1:
        return 3
    lab = json.loads((OUT / "label_counts.txt").read_text(encoding="utf-8"))
    ckp = OUT / "checkpoint.json"
    C = json.loads(ckp.read_text(encoding="utf-8")) if ckp.exists() else {}

    def save(key, val):
        C[key] = val
        ckp.write_text(json.dumps(c2b.jsonable(C)), encoding="utf-8")

    # ------------------------------------------------------------------ Iwane
    d, meta = par.build_cache(log)
    people_i = meta["people"]
    i2_runs = all(r["ok"] for r in meta["I2_runs"])
    x, P, SE, RUN = d["x"], d["person"], d["session"], d["run"]
    yI = (d["rot"] != 0).astype(int)
    absrot = np.abs(d["rot"])
    i2c = True
    for pi, pid in enumerate(people_i):
        s1 = np.flatnonzero((P == pi) & (SE == 1))
        nrun = int(RUN[s1].max())
        fit, cal = s1[RUN[s1] <= nrun - 2], s1[RUN[s1] > nrun - 2]
        s2 = np.flatnonzero((P == pi) & (SE == 2))
        L = lab["iwane"]["per_person"][pid]
        i2c &= [len(fit), int(yI[fit].sum())] == L["S1_fit"] and [len(cal), int(yI[cal].sum())] == L["S1_cal"] and [len(s2), int(yI[s2].sum())] == L["S2"]
    log(f"I2 Iwane markers = .txt trials per run: {i2_runs}; counts equal prereg 2a: {bool(i2c)}")
    if not (i2_runs and i2c):
        return 4
    MW = par.MAXW
    sel = np.flatnonzero(SE <= 2)

    def iw_prep(L, pre=False):
        seg = x[sel, :, MW - L : MW] if pre else x[sel, :, MW : MW + L]
        valid = (d["samples_before"][sel] >= L) & (d["samples_after"][sel] >= L)
        out = np.zeros((len(sel), len(C2_CH), len(range(0, L, 8))))
        d0 = det_new(L, FS_I)
        for j in np.flatnonzero(valid):
            out[j] = d0.preprocess(seg[j], FS_I, par.NAMES)
        return out, valid

    pA, vA = iw_prep(L_A)
    pA_pre, _ = iw_prep(L_A, pre=True)
    pX, vX = iw_prep(L_X)
    eoA = np.nan_to_num(x[sel, 16:19, MW : MW + L_A].astype(float))
    log("Iwane epochs preprocessed (windows 0.70 s, pre 0.70 s, 0.50 s)")
    Ps, SEs, RUNs, ys, rots = P[sel], SE[sel], RUN[sel], yI[sel], absrot[sel]
    split = {}
    for pi in range(len(people_i)):
        s1 = np.flatnonzero((Ps == pi) & (SEs == 1))
        nrun = int(RUNs[s1].max())
        split[pi] = {"fit": s1[RUNs[s1] <= nrun - 2], "cal": s1[RUNs[s1] > nrun - 2], "S1": s1, "S2": np.flatnonzero((Ps == pi) & (SEs == 2))}
    rng1 = np.random.default_rng(1)
    yI_sh = ys.copy()
    for pi in range(len(people_i)):  # amendment A3
        both = np.concatenate([split[pi]["fit"], split[pi]["cal"]])
        yI_sh[both] = rng1.permutation(ys[both])
    asg = [meta["eog"][pid] for pid in people_i]
    fe = np.zeros((len(sel), 13))  # amendment A6
    for pi in range(len(people_i)):
        ii = np.flatnonzero(Ps == pi)
        fe[ii] = par.eog_feats(eoA[ii], asg[pi])
    DI = draws(len(people_i))
    pidx_i = np.arange(len(people_i))
    summ = {}

    # W: within-person reference (I5), parent recipe
    if "W" not in C:
        sW, yW, gW = [], [], []
        for pi in range(len(people_i)):
            f, c = split[pi]["fit"], split[pi]["cal"]
            f, c = f[vA[f]], c[vA[c]]
            det = det_new(L_A, FS_I)
            det.fit_classifier_arrays(pA[f], ys[f])
            det.calibrate_arrays(pA[c], ys[c])
            t = split[pi]["S2"]
            t = t[vA[t]]
            sW.append(det._scores(pA[t])); yW.append(ys[t]); gW.append(np.full(len(t), pi))
        sW, yW, gW = map(np.concatenate, (sW, yW, gW))
        parent_style = par.mean_auc_ci(sW, yW, gW)
        perW = person_auc(sW, yW, gW, pidx_i)
        save("W", {"parent_style": parent_style, "per": perW.tolist()})
    W = C["W"]
    ps = W["parent_style"]
    i5 = (round(ps["mean_auc"], 3), round(ps["ci95"][0], 3), round(ps["ci95"][1], 3)) == PARENT_GATE
    log(f"I5 within-person S2 AUC {ps['mean_auc']:.3f} [{ps['ci95'][0]:.3f}, {ps['ci95'][1]:.3f}]; reproduces parent: {i5}")
    if not i5:
        return 5
    perW = np.array(W["per"])
    summ["W"] = {"parent_style": {"mean_auc": ps["mean_auc"], "ci95": ps["ci95"]}, "person_level": auc_ci(perW, DI)}

    def iw_folds(prep, valid, ylab, test_key, window, test_people=None, train_people=None):
        folds = []
        for pi in (test_people if test_people is not None else range(len(people_i))):
            tr = [q for q in (train_people if train_people is not None else range(len(people_i))) if q != pi]
            f = np.concatenate([split[q]["fit"] for q in tr]); c = np.concatenate([split[q]["cal"] for q in tr])
            f, c = f[valid[f]], c[valid[c]]
            t = split[pi][test_key]; t = t[valid[t]]
            assert pi not in set(Ps[f]) | set(Ps[c])  # I4
            folds.append({"Xf": prep[f], "yf": ylab[f], "Xc": prep[c], "yc": ylab[c], "Xt": prep[t], "yt": ys[t], "person": pi,
                          "window": window, "train_people": tr, "t_idx": t})
        return folds

    def run_arm(key, folds, people, D, tag, with_cal=True, extra=None):
        if key in C:
            log(f"[{tag}] loaded from checkpoint")
            return C[key]
        res = lopo(folds, log, tag)
        o, per = summarize(res, people, D, log, tag, with_cal)
        np.savez(OUT / f"per_trial_{key}.npz", s=cat(res, "s"), p=cat(res, "p"), pB=cat(res, "pB"), y=cat(res, "y"), g=cat(res, "g"))
        (OUT / f"folds_{key}.json").write_text(json.dumps(c2b.jsonable([{"person": r["g"][0] if len(r["g"]) else None, "train_people": r["train_people"],
                                                                          "tau": r["tau"], "M0": r["M0"], "B": r["B"]} for r in res])), encoding="utf-8")
        o["_per"] = per.tolist()
        if extra:
            o.update(extra(res))
        save(key, o)
        return o

    # arms A and A-S1
    fA = iw_folds(pA, vA, ys, "S2", (0.0, L_A / FS_I))
    A = run_arm("A", fA, pidx_i, DI, "A")
    fS1 = iw_folds(pA, vA, ys, "S1", (0.0, L_A / FS_I))
    if "A_S1" not in C:
        res = lopo(fS1, log, "A-S1")
        o, per = summarize(res, pidx_i, DI, log, "A-S1")
        tidx = np.concatenate([f["t_idx"] for f in fS1])
        s, y, g = cat(res, "s"), cat(res, "y"), cat(res, "g")
        sizes = {}
        for k in (20, 40, 60):
            m = (rots[tidx] == 0) | (np.abs(rots[tidx] - k) < 0.5)
            pk = person_auc(s[m], y[m], g[m], pidx_i)
            sizes[str(k)] = auc_ci(pk, DI)
        o["by_size"] = sizes
        np.savez(OUT / "per_trial_A_S1.npz", s=s, p=cat(res, "p"), y=y, g=g, idx=tidx)
        o["_per"] = per.tolist()
        save("A_S1", o)
    AS1 = C["A_S1"]
    log("[A-S1] by size: " + ", ".join(f"{k}deg {v['mean_auc']:.3f} [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}]" for k, v in AS1["by_size"].items()))

    # nulls for A and A-S1
    for test_key, akey in (("S2", "A"), ("S1", "A_S1")):
        nk = f"nulls_{akey}"
        if nk in C:
            continue
        nulls = {}
        r1 = lopo(iw_folds(pA, vA, yI_sh, test_key, (0.0, L_A / FS_I)), log, f"{akey} N1")
        nulls["N1_shuffled"] = auc_ci(person_auc(cat(r1, "s"), cat(r1, "y"), cat(r1, "g"), pidx_i), DI)
        r3 = lopo(iw_folds(pA_pre, vA, ys, test_key, (-L_A / FS_I, 0.0)), log, f"{akey} N3")
        nulls["N3_pre_marker"] = auc_ci(person_auc(cat(r3, "s"), cat(r3, "y"), cat(r3, "g"), pidx_i), DI)
        sN2, yN2, gN2 = [], [], []
        for pi in pidx_i:
            tr = [q for q in pidx_i if q != pi]
            f = np.concatenate([split[q]["fit"] for q in tr]); c = np.concatenate([split[q]["cal"] for q in tr])
            f, c = f[vA[f]], c[vA[c]]
            t = split[pi][test_key]; t = t[vA[t]]
            sN2.append(feat_null(fe[f], ys[f], fe[c], ys[c], fe[t])); yN2.append(ys[t]); gN2.append(np.full(len(t), pi))
        nulls["N2_eye"] = auc_ci(person_auc(*map(np.concatenate, (sN2, yN2, gN2)), pidx_i), DI)
        log(f"[{akey}] nulls: " + ", ".join(f"{k} {v['mean_auc']:.3f} [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}]" for k, v in nulls.items()))
        save(nk, nulls)

    # gap A vs W
    perA = np.array(A["_per"])
    dlt = perA - perW
    bt = np.nanmean(dlt[DI], axis=1)
    gap = {"mean_delta": float(np.nanmean(dlt)), "ci95": [float(np.percentile(bt, 2.5)), float(np.percentile(bt, 97.5))]}
    gap["class"] = "close to within-person" if gap["ci95"][0] > GAP else ("clear drop" if gap["ci95"][1] < GAP else "unclear")
    sa = np.load(OUT / "per_trial_A.npz")
    gap["parent_style_A"] = par.mean_auc_ci(sa["s"], sa["y"], sa["g"])
    gap["parent_style_A"].pop("per_person", None)
    log(f"gap A - W: {gap['mean_delta']:+.3f} [{gap['ci95'][0]:+.3f}, {gap['ci95'][1]:+.3f}] -> {gap['class']}; A parent-style CI "
        f"[{gap['parent_style_A']['ci95'][0]:.3f}, {gap['parent_style_A']['ci95'][1]:.3f}]")

    # ------------------------------------------------------------------ Kueper
    k, kmeta = build_kueper(log)
    people_k = kmeta["people"]
    i3 = (all(s["S96"] == 6 and s["S48"] == 24 and s["fs"] == FS_K for s in kmeta["I3_sets"]) and len(kmeta["layouts"]) == 1
          and len(kmeta["layouts"][0]) == 67 and all(sum(s["set"].split("_")[1] == pid for s in kmeta["I3_sets"]) == 10 for pid in people_k))
    i6 = kmeta["I6_max_abs"] <= 1e-9
    log(f"I3 Kueper sets / markers / layout / rate: {i3}; I6 FCz = -mean(TP9, TP10): {i6} (max |d| {kmeta['I6_max_abs']:.1e})")
    if not (i3 and i6):
        return 6
    rho = {p: v[0] for p, v in kmeta["data_check_rho"].items()}
    flagged = sorted(p for p, v in rho.items() if v < 0.5)
    log(f"Kueper data check: {len(flagged)} of {len(people_k)} people flagged (rho < 0.5); rho range {min(rho.values()):.2f}-{max(rho.values()):.2f}")
    KP, KS, yK = k["person"], k["set"], k["y"]
    ksplit = {}
    for pi in range(len(people_k)):
        mine = np.flatnonzero(KP == pi)
        ksplit[pi] = {"fit": mine[KS[mine] <= 8], "cal": mine[KS[mine] > 8], "all": mine}

    def k_prep(L, pre=False, xx=False):
        X = k["xx"] if xx else k["x"]
        M = MAXKX if xx else MAXK
        fs = FS_X if xx else FS_K
        bef, aft = (k["before_x"], k["after_x"]) if xx else (k["before"], k["after"])
        seg = X[:, :, M - L : M] if pre else X[:, :, M : M + L]
        valid = (bef >= L) & (aft >= L)
        out = np.zeros((len(X), 8, len(range(0, L, 8))))
        d0 = det_new(L, fs)
        for j in np.flatnonzero(valid):
            out[j] = d0.preprocess(seg[j].astype(float), fs, C2_CH)
        return out, valid

    pK, vK = k_prep(L_K)
    pK_pre, _ = k_prep(L_K, pre=True)
    pK70, vK70 = k_prep(L_K70)
    pKX, vKX = k_prep(L_X, xx=True)
    log("Kueper epochs preprocessed")
    DK = draws(len(people_k))
    pidx_k = np.arange(len(people_k))
    rngk = np.random.default_rng(1)
    yK_sh = yK.copy()
    for pi in pidx_k:
        both = np.concatenate([ksplit[pi]["fit"], ksplit[pi]["cal"]])
        yK_sh[both] = rngk.permutation(yK[both])

    def k_folds(prep, valid, ylab, window, people=None):
        folds = []
        for pi in (people if people is not None else pidx_k):
            tr = [q for q in (people if people is not None else pidx_k) if q != pi]
            f = np.concatenate([ksplit[q]["fit"] for q in tr]); c = np.concatenate([ksplit[q]["cal"] for q in tr])
            f, c = f[valid[f]], c[valid[c]]
            t = ksplit[pi]["all"]; t = t[valid[t]]
            assert pi not in set(KP[f]) | set(KP[c])  # I4
            folds.append({"Xf": prep[f], "yf": ylab[f], "Xc": prep[c], "yc": ylab[c], "Xt": prep[t], "yt": yK[t], "person": pi,
                          "window": window, "train_people": tr, "t_idx": t})
        return folds

    fK = k_folds(pK, vK, yK, (0.0, L_K / FS_K))
    K = run_arm("K", fK, pidx_k, DK, "K")
    KW70 = run_arm("KW70", k_folds(pK70, vK70, yK, (0.0, L_K70 / FS_K)), pidx_k, DK, "KW70")
    if "nulls_K" not in C:
        nulls = {}
        r1 = lopo(k_folds(pK, vK, yK_sh, (0.0, L_K / FS_K)), log, "K N1")
        nulls["N1_shuffled"] = auc_ci(person_auc(cat(r1, "s"), cat(r1, "y"), cat(r1, "g"), pidx_k), DK)
        r3 = lopo(k_folds(pK_pre, vK, yK, (-L_K / FS_K, 0.0)), log, "K N3")
        nulls["N3_pre_marker"] = auc_ci(person_auc(cat(r3, "s"), cat(r3, "y"), cat(r3, "g"), pidx_k), DK)
        ey = np.nan_to_num(k["eye"][:, :, MAXK : MAXK + L_K].astype(float))
        fe_k = eye_feats(0.5 * (ey[:, 0] + ey[:, 1]), ey[:, 3] - ey[:, 2], FS_K)
        fa_k = acc_feats(np.nan_to_num(k["acc"][:, :, MAXK : MAXK + L_K].astype(float)))
        for name, F in (("N2_eye", fe_k), ("N4_accelerometer", fa_k)):
            sN, yN, gN = [], [], []
            for f in fK:
                tr = f["train_people"]
                fi = np.concatenate([ksplit[q]["fit"] for q in tr]); ci_ = np.concatenate([ksplit[q]["cal"] for q in tr])
                fi, ci_ = fi[vK[fi]], ci_[vK[ci_]]
                t = f["t_idx"]
                sN.append(feat_null(F[fi], yK[fi], F[ci_], yK[ci_], F[t])); yN.append(yK[t]); gN.append(np.full(len(t), f["person"]))
            nulls[name] = auc_ci(person_auc(*map(np.concatenate, (sN, yN, gN)), pidx_k), DK)
        log("[K] nulls: " + ", ".join(f"{kk} {v['mean_auc']:.3f} [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}]" for kk, v in nulls.items()))
        save("nulls_K", nulls)
    # KSQ
    sk = np.load(OUT / "per_trial_K.npz")
    tK = np.concatenate([f["t_idx"] for f in fK])
    sq = k["squeeze_s"][tK]
    keep = ~((sk["y"] == 1) & (sq >= 0) & (sq < KSQ_S))
    ksq = auc_ci(person_auc(sk["s"][keep], sk["y"][keep], sk["g"][keep], pidx_k), DK)
    ksq["n_errors_removed"] = int((~keep).sum())
    ksq_mark = bool(ksq["mean_auc"] < K["auc"]["mean_auc"] - 0.05)
    log(f"[KSQ] AUC {ksq['mean_auc']:.3f} [{ksq['ci95'][0]:.3f}, {ksq['ci95'][1]:.3f}] with {ksq['n_errors_removed']} fast-squeeze errors removed; mark: {ksq_mark}")
    # K without flagged people (data check)
    k_noflag = None
    if flagged:
        keepp = [i for i, p in enumerate(people_k) if p not in flagged]
        k_noflag = {"people_removed": len(flagged), "mean_auc": float(np.nanmean(np.array(K["_per"])[keepp]))}

    # ------------------------------------------------------------------ cross-display arms (0.50 s at 512 Hz)
    def mixed_folds(test, train):
        """test/train: lists of ('I', pi) / ('K', pi)."""
        folds = []
        for tp in test:
            tr = [q for q in train if q != tp]
            Xf, yf, Xc, yc = [], [], [], []
            for ds, q in tr:
                if ds == "I":
                    f, c = split[q]["fit"], split[q]["cal"]; f, c = f[vX[f]], c[vX[c]]
                    Xf.append(pX[f]); yf.append(ys[f]); Xc.append(pX[c]); yc.append(ys[c])
                else:
                    f, c = ksplit[q]["fit"], ksplit[q]["cal"]; f, c = f[vKX[f]], c[vKX[c]]
                    Xf.append(pKX[f]); yf.append(yK[f]); Xc.append(pKX[c]); yc.append(yK[c])
            ds, q = tp
            if ds == "I":
                t = split[q][tp_key[0]]; t = t[vX[t]]; Xt, yt = pX[t], ys[t]
            else:
                t = ksplit[q]["all"]; t = t[vKX[t]]; Xt, yt = pKX[t], yK[t]
            gid = q if ds == "I" else len(people_i) + q
            folds.append({"Xf": np.concatenate(Xf), "yf": np.concatenate(yf), "Xc": np.concatenate(Xc), "yc": np.concatenate(yc), "Xt": Xt, "yt": yt,
                          "person": gid, "window": (0.0, L_X / FS_X), "train_people": [f"{a}{b}" for a, b in tr]})
        return folds

    I_all = [("I", q) for q in pidx_i]
    K_all = [("K", q) for q in pidx_k]
    DB = draws(len(people_i) + len(people_k))
    gk = np.arange(len(people_k)) + len(people_i)
    tp_key = ["S2"]
    X_IK = run_arm("X_IK", mixed_folds(K_all, I_all), gk, DK, "X-IK")
    tp_key[0] = "S1"
    X_KI_S1 = run_arm("X_KI_S1", mixed_folds(I_all, K_all), pidx_i, DI, "X-KI S1")
    tp_key[0] = "S2"
    X_KI_S2 = run_arm("X_KI_S2", mixed_folds(I_all, K_all), pidx_i, DI, "X-KI S2")
    XB = run_arm("XB", mixed_folds(I_all + K_all, I_all + K_all), np.arange(len(people_i) + len(people_k)), DB, "XB")
    perXB = np.array(XB["_per"])
    XB["by_dataset"] = {"iwane_S2": auc_ci(perXB[: len(people_i)], DI), "kueper": auc_ci(perXB[len(people_i):], DK)}
    log(f"[XB] Iwane S2 {XB['by_dataset']['iwane_S2']['mean_auc']:.3f}, Kueper {XB['by_dataset']['kueper']['mean_auc']:.3f}")

    # ------------------------------------------------------------------ verdict
    def lines(arm, nulls):
        lo = arm["auc"]["ci95"][0]
        m0 = arm["M0"]
        return {"usable": bool(lo > LIMIT), "real": bool(all(lo > v["ci95"][1] for v in nulls.values())),
                "calibrated": bool(m0["ece"] <= ECE_MAX and m0["hce"] <= HCE_MAX and m0["ci95"]["hce"][1] is not None and m0["ci95"]["hce"][1] <= HCE_UP)}

    LA, LK = lines(A, C["nulls_A"]), lines(K, C["nulls_K"])
    inside = lambda v, ci: bool(ci[0] <= v <= ci[1])  # noqa: E731
    alk = {"K_vs_0.934": inside(ALKORK["orthosis"], K["auc"]["ci95"]),
           "A_S1_by_size": {s: {"ours": AS1["by_size"][s]["mean_auc"], "ci95": AS1["by_size"][s]["ci95"], "al_kork_unseen": v,
                                "consistent": inside(v, AS1["by_size"][s]["ci95"])} for s, v in ALKORK["iwane_unseen"].items()},
           "al_kork_within_iwane_by_size": ALKORK["iwane_within"]}
    verdict = {"A": {**LA, "works_for_new_people": LA["usable"] and LA["real"], "gap_class": gap["class"]},
               "K": {**LK, "works_for_new_people": LK["usable"] and LK["real"], "KSQ_mark_may_carry_response_preparation": ksq_mark}}
    log(f"VERDICT A: usable {LA['usable']}, real {LA['real']}, calibrated {LA['calibrated']}, gap '{gap['class']}'")
    log(f"VERDICT K: usable {LK['usable']}, real {LK['real']}, calibrated {LK['calibrated']}, KSQ mark {ksq_mark}; Al Kork 0.934 inside CI: {alk['K_vs_0.934']}")

    def strip(o):
        return {kk: v for kk, v in o.items() if not kk.startswith("_")}

    summary = {
        "label": LABEL, "card": "F5.4.3 (run of the F5.4.2 prereg)", "prereg_sha256": fzj["sha256"]["prereg.md"], "frozen_hashes": fzj["sha256"],
        "amendments": [a["id"] for a in fzj["amendments"]], "run_py_sha256": sha256(Path(__file__)), "hash_note": "SHA-256 over working-tree bytes",
        "integrity": {"I0": all(i0.values()), "I1": i1, "I2": bool(i2_runs and i2c), "I3": i3, "I4": True, "I5": i5, "I6": i6},
        "data_check_kueper": {"n_flagged": len(flagged), "rho_min": min(rho.values()), "rho_max": max(rho.values()), "K_without_flagged": k_noflag},
        "arms": {"W": summ["W"], "A": strip(A), "A_S1": strip(AS1), "K": strip(K), "KW70": strip(KW70), "X_IK": strip(X_IK),
                 "X_KI_S1": strip(X_KI_S1), "X_KI_S2": strip(X_KI_S2), "XB": strip(XB)},
        "nulls": {"A": C["nulls_A"], "A_S1": C["nulls_A_S1"], "K": C["nulls_K"]},
        "gap_A_minus_W": gap, "KSQ": ksq, "al_kork_comparison": alk, "verdict": verdict,
        "n_boot": N_BOOT, "runtime_s": round(time.time() - t0, 1),
    }
    (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1) + "\n", encoding="utf-8")
    per = {"iwane_people": people_i, "kueper_people": people_k, "W": W["per"], "A": A["_per"], "A_S1": AS1["_per"], "K": K["_per"], "KW70": KW70["_per"],
           "X_IK": X_IK["_per"], "X_KI_S1": X_KI_S1["_per"], "X_KI_S2": X_KI_S2["_per"], "XB": XB["_per"], "kueper_rho": rho}
    (OUT / "per_person_auc.json").write_text(json.dumps(c2b.jsonable(per), indent=1), encoding="utf-8")
    log(f"done in {summary['runtime_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
