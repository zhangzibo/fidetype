"""Card C6 (P21-11): the ghost deciding experiment. Does EEG add to machine + eyes?

Follows prereg.md (frozen in freeze.json; this script refuses to run if the file
changed). Writes group numbers only to results/aggregate.json. Feature caches
go to <bci-data>/derived/2026-12-20-ghost-deciding/ (never in git).

Run from the repo root (CPU only):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-deciding/run.py --stage all

Data root: FIDETYPE_BCI_DATA, else ~/bci-data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.stats import rankdata

from fidetype.adapters.bigp3bci import FlashLda, flash_features, item_log_posteriors, run_from_signals
from fidetype.adapters.edf import read_edf
from fidetype.ghost.detectors.errp import logistic_fit, logistic_score, platt_apply, platt_fit
from fidetype.ghost.detectors.p300 import P300Detector, bin_features

HERE = Path(__file__).resolve().parent
BCI = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = BCI / "raw"
DERIVED = BCI / "derived" / "2026-12-20-ghost-deciding"
SEED = 20261220
N_BOOT = 10_000
LAM = 0.01
ABSTAIN_Q = 0.20
MODELS = ("A", "B", "C", "AE", "N1", "N2", "N3")
CONTRASTS = {"C-B": ("C", "B"), "C-N1": ("C", "N1"), "C-N2": ("C", "N2"), "C-N3": ("C", "N3"),
             "B-A": ("B", "A"), "AE-A": ("AE", "A"), "C-A": ("C", "A")}

warnings.filterwarnings("ignore", category=RuntimeWarning, message="Mean of empty slice")
warnings.filterwarnings("ignore", category=RuntimeWarning, message="All-NaN slice")


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def check_freeze() -> str:
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    raw = (HERE / "prereg.md").read_bytes()
    ok = {hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}
    if fz["sha256"] not in ok:
        raise SystemExit("prereg.md does not match freeze.json; refusing to run")
    return fz["sha256"]


# --------------------------------------------------------------------------- metrics


def logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    return np.log(p) - np.log1p(-p)


def auc(s: np.ndarray, y: np.ndarray) -> float:
    y = np.asarray(y, bool)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    idx = np.minimum((np.asarray(p) * bins).astype(int), bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(e)


def logloss(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(np.where(y, np.log(p), np.log1p(-p))))


def bal_acc_kept(p, y, tau, ab) -> float:
    k = ~ab
    if not k.any():
        return float("nan")
    d, yk = p[k] >= tau[k], y[k].astype(bool)
    if yk.all() or not yk.any():
        return float("nan")
    return float(0.5 * (d[yk].mean() + (~d[~yk]).mean()))


def zfill(X: np.ndarray) -> np.ndarray:
    """Column z-score; NaN (missing) becomes 0."""
    X = np.asarray(X, dtype=float)
    mu, sd = np.nanmean(X, 0), np.nanstd(X, 0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-12), sd, 1.0)
    Z = (X - mu) / sd
    Z[~np.isfinite(Z)] = 0.0
    return Z


def band_logpow(x: np.ndarray, fs: float, lo: float = 20.0, hi: float = 45.0) -> np.ndarray:
    """(C, S) window -> (C,) log mean periodogram power in [lo, hi] Hz."""
    f, pxx = signal.periodogram(signal.detrend(x, axis=1), fs=fs, axis=1)
    m = (f >= lo) & (f <= hi)
    return np.log(pxx[:, m].mean(axis=1) + 1e-12)


# --------------------------------------------------------------------------- models


def lda_scores(Xf: np.ndarray, yf: np.ndarray, others: list[np.ndarray]) -> list[np.ndarray]:
    d = P300Detector(channels=("x",), fs=1.0)
    d.fit_lda(Xf, yf.astype(bool))
    return [d.score_features(X) for X in others]


def block_score(X, y, fit, cal, test, cf_groups, rng=None, shuffle=False):
    """Cross-fitted LDA score on fit rows; full-fit LDA score on calibration and test rows."""
    yf = y[fit].copy()
    if shuffle:
        yf = rng.permutation(yf)
    s_fit = np.empty(len(fit))
    for g in np.unique(cf_groups):
        m = cf_groups == g
        s_fit[m] = lda_scores(X[fit[~m]], yf[~m], [X[fit[m]]])[0]
    s_cal, s_test = lda_scores(X[fit], yf, [X[cal], X[test]])
    return s_fit, s_cal, s_test


def final(Ff, yf, Fc, yc, Ft):
    mu, sd = Ff.mean(0), Ff.std(0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    w, b = logistic_fit((Ff - mu) / sd, yf.astype(float), lam=LAM, balanced=True)
    sc, st = logistic_score((Fc - mu) / sd, w, b), logistic_score((Ft - mu) / sd, w, b)
    a, c = platt_fit(sc, yc.astype(float))
    pc, pt = platt_apply(sc, a, c), platt_apply(st, a, c)
    tau = float(np.concatenate([yf, yc]).mean())
    delta = float(np.quantile(np.abs(logit(pc) - logit(tau)), ABSTAIN_Q))
    return pt, np.abs(logit(pt) - logit(tau)) < delta, tau


def run_fold(A, B, blocks, y, fit, cal, test, cf_groups, rng):
    """All models of one fold. Returns {model: (p_test, abstain_test, tau)}."""
    s = {
        "eeg": block_score(blocks["eeg"], y, fit, cal, test, cf_groups),
        "art": block_score(blocks["art"], y, fit, cal, test, cf_groups),
        "pre": block_score(blocks["pre"], y, fit, cal, test, cf_groups),
        "shuf": block_score(blocks["eeg"], y, fit, cal, test, cf_groups, rng=rng, shuffle=True),
    }
    sets = {"A": [A], "B": [A, B], "C": [A, B, "eeg"], "AE": [A, "eeg"], "N1": [A, B, "art"],
            "N2": [A, B, "shuf"], "N3": [A, B, "pre"]}
    out = {}
    for m, parts in sets.items():
        F = [np.hstack([s[p][i][:, None] if isinstance(p, str) else p[idx] for p in parts])
             for i, idx in enumerate((fit, cal, test))]
        out[m] = final(F[0], y[fit], F[1], y[cal], F[2])
    return out


def metrics(p, ab, tau, y) -> dict:
    return {"auc": auc(p, y), "ece": ece(p, y), "logloss": logloss(p, y), "abstain_rate": float(ab.mean()),
            "bal_acc_kept": bal_acc_kept(p, y, tau, ab)}


def ci(v: np.ndarray) -> list[float]:
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def verdict(contr: dict) -> str:
    lo = lambda k: contr[k]["ci95"][0]
    if not lo("C-B") > 0:
        return "FAIL"
    return "PASS" if all(lo(k) > 0 for k in ("C-N1", "C-N2", "C-N3")) else "NOT SPECIFIC"


# --------------------------------------------------------------------------- Stage 1: bigP3BCI Study H

H_DIR = RAW / "bigp3bci" / "bigP3BCI-data" / "StudyH"
ERRP_CH = ("Fz", "Cz", "C3", "C4", "CP3", "CP4", "Pz")
ART_BIN_CH = ("T7", "T8")
ART_POW_CH = ("F3", "F4", "T7", "T8")
CONDS = ("CBGazeNo", "CBGaze01", "CBGaze10", "CBGazeReal")


def _rising(x: np.ndarray) -> np.ndarray:
    on = x > 0.5
    return np.flatnonzero(on & ~np.concatenate([[False], on[:-1]]))


def _phase2(ph: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p2 = np.round(ph).astype(int) == 2
    starts = _rising(p2.astype(float))
    stops = np.flatnonzero(p2 & ~np.concatenate([p2[1:], [False]])) + 1
    return starts, stops


def _gaze(sig, lab):
    G = lambda n: sig[:, lab.index(n)].astype(float)
    xs, ys, ps = [], [], []
    for eye in ("Left", "Right"):
        v = G(f"ET{eye}EyeValid") > 0.5
        x, yy = G(f"ET{eye}EyeGazeX"), G(f"ET{eye}EyeGazeY")
        ok = v & (x > -0.05) & (yy > -0.05)
        xs.append(np.where(ok, x, np.nan))
        ys.append(np.where(ok, yy, np.nan))
        p = G(f"ET{eye}PupilSize")
        ps.append(np.where(v & (p > 0), p, np.nan))
    return np.nanmean(xs, 0), np.nanmean(ys, 0), np.nanmean(ps, 0)


def _read_h(path: Path):
    r = read_edf(path)
    lab, sig, fs = list(r["labels"]), r["signal"], float(r["sample_rate"])
    return run_from_signals(sig, lab, fs), sig, lab, fs


def _eeg_filtered(run, lo, hi, fs):
    sos = signal.butter(4, [lo, hi], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, run.eeg.T.astype(np.float64), axis=1)


def h_person(subj: Path) -> dict:
    train = sorted(subj.glob("SE001/Train/CB/*.edf"))
    test = sorted(subj.glob("SE001/Test/*/*.edf"))
    # ---- Train: rebuilt classifier (A) and gaze map (B)
    Xs, ys, runs, gmap_rows = [], [], [], []
    for f in train:
        run, sig, lab, fs = _read_h(f)
        keep = run.flash_trial >= 0
        Xs.append(flash_features(run)[keep])
        ys.append(run.flash_is_target[keep])
        gx, gy, _ = _gaze(sig, lab)
        starts, stops = _phase2(sig[:, lab.index("PhaseInSequence")])
        cols = run.grid[1]
        for k, (a, b) in enumerate(zip(starts, stops)):
            t = int(run.trial_target[k]) if k < len(run.trial_target) else -1
            seg = np.isfinite(gx[a:b]) & np.isfinite(gy[a:b])
            if t < 0 or seg.sum() < 10:
                continue
            gmap_rows.append((t % cols, t // cols, np.nanmedian(gx[a:b]), np.nanmedian(gy[a:b])))
        runs.append(run)
    fold = np.concatenate([np.full(len(y), i % 2) for i, y in enumerate(ys)])
    X, Y = np.concatenate(Xs), np.concatenate(ys)
    s_cf = np.empty(len(Y))
    for g in (0, 1):
        m = fold == g
        s_cf[m] = FlashLda.fit(X[~m], Y[~m]).score(X[m])
    lda = FlashLda.fit(X, Y).fit_scores(s_cf, Y)
    gm = np.asarray(gmap_rows)
    D = np.column_stack([np.ones(len(gm)), gm[:, 0], gm[:, 1]])
    coef, *_ = np.linalg.lstsq(D, gm[:, 2:4], rcond=None)  # (3, 2): rows const, col, row
    g0, J = coef[0], coef[1:].T  # gaze = g0 + J @ [col, row]
    Jinv = np.linalg.inv(J)

    def to_key(gx, gy):
        k = (np.column_stack([gx, gy]) - g0) @ Jinv.T
        return k[:, 0], k[:, 1]

    # ---- Test selections
    rows = {k: [] for k in ("A", "B", "eeg", "art", "pre", "y", "cond")}
    n_post = None
    for f in test:
        cond = f.parent.name
        run, sig, lab, fs = _read_h(f)
        n_post = int(round(0.8 * fs))
        rows_c, cols = run.grid
        V = rows_c * cols
        llr = lda.llr(lda.score(flash_features(run)))
        lp = item_log_posteriors(run, llr)
        lp = np.where(np.isfinite(lp), lp, -1e3)
        G = lambda n: sig[:, lab.index(n)].astype(float)
        st, ct = G("SelectedTarget"), G("CurrentTarget")
        starts, stops = _phase2(G("PhaseInSequence"))
        gx, gy, pu = _gaze(sig, lab)
        kx, ky = to_key(gx, gy)
        ef = _eeg_filtered(run, 1.0, 10.0, fs)
        er = run.eeg.T.astype(np.float64)
        names = [c[4:] if c.startswith("EEG_") else c for c in run.channel_names]
        ci_ = lambda chs: [names.index(c) for c in chs]
        for o in _rising(G("DisplayResults")):
            nxt = np.flatnonzero(np.diff(st[o:]) != 0)
            if not len(nxt):
                continue
            t_fb = o + int(nxt[0]) + 1
            if t_fb - n_post < 0 or t_fb + n_post > len(st):
                continue
            sel_v, tgt_v = int(round(st[t_fb])), int(round(ct[o - 1]))
            if not (1 <= sel_v <= V):
                continue
            k = int(np.searchsorted(starts, o, side="right") - 1)
            a, b = starts[k], stops[k]
            sel = sel_v - 1
            L = lp[k, :V]
            srt = np.sort(L)[::-1]
            nfl = int((run.flash_trial == k).sum())
            rows["A"].append([L[sel], srt[0], srt[0] - srt[1], float(np.argmax(L) == sel), lp[k, V],
                              np.log(max(nfl, 1)), *(float(cond == c) for c in CONDS[1:])])
            sc, sr = sel % cols, sel // cols
            med = lambda arr, lo, hi: np.nanmedian(arr[lo:hi])
            mx, my = med(kx, a, b), med(ky, a, b)
            d_sel = np.hypot(mx - sc, my - sr)
            near = int(np.clip(np.round(my), 0, rows_c - 1) * cols + np.clip(np.round(mx), 0, cols - 1)) \
                if np.isfinite(mx) and np.isfinite(my) else -1
            lo2 = max(a, b - int(2 * fs))
            iqr = lambda arr: np.nanpercentile(arr[lo2:b], 75) - np.nanpercentile(arr[lo2:b], 25)
            spread = 0.5 * (iqr(kx) + iqr(ky))
            px, py = med(kx, t_fb, t_fb + n_post), med(ky, t_fb, t_fb + n_post)
            qx, qy = med(kx, t_fb - int(0.5 * fs), t_fb), med(ky, t_fb - int(0.5 * fs), t_fb)
            pup = np.nanmean(pu[t_fb + int(0.2 * fs):t_fb + n_post]) - np.nanmean(pu[t_fb - int(0.5 * fs):t_fb])
            inv_post = float(np.mean(~np.isfinite(gx[t_fb:t_fb + n_post])))
            inv_fl = float(np.mean(~np.isfinite(gx[a:b])))
            rows["B"].append([d_sel, float(near == sel), spread, np.hypot(px - sc, py - sr), np.hypot(px - qx, py - qy),
                              pup, inv_post, inv_fl])
            post = ef[:, t_fb:t_fb + n_post]
            pre = ef[:, t_fb - n_post:t_fb]
            rows["eeg"].append(bin_features(post[ci_(ERRP_CH)], fs, (0.0, 0.8), 8)[0])
            rows["pre"].append(bin_features(pre[ci_(ERRP_CH)], fs, (-0.8, 0.0), 8)[0])
            rows["art"].append(np.concatenate([bin_features(post[ci_(ART_BIN_CH)], fs, (0.0, 0.8), 8)[0],
                                               band_logpow(er[ci_(ART_POW_CH), t_fb:t_fb + n_post], fs)]))
            rows["y"].append(int(sel_v != tgt_v))
            rows["cond"].append(CONDS.index(cond))
    out = {k: np.asarray(v, dtype=float) for k, v in rows.items()}
    # per-person z-scoring of continuous columns (label-free); binary columns stay 0/1
    a_cont, b_cont = [0, 1, 2, 4, 5], [0, 2, 3, 4, 5, 6, 7]
    out["A"][:, a_cont] = zfill(out["A"][:, a_cont])
    out["B"][:, b_cont] = zfill(out["B"][:, b_cont])
    out["B"][~np.isfinite(out["B"])] = 0.0
    for k in ("eeg", "art", "pre"):
        out[k] = zfill(out[k])
    out["gaze_map_trials"] = np.array([len(gm)])
    return out


def stage1(rebuild: bool) -> dict:
    cache = DERIVED / "stage1_features.npz"
    subjects = sorted(p for p in H_DIR.glob("H_*") if p.is_dir())
    if cache.exists() and not rebuild:
        z = np.load(cache)
        data = {k: z[k] for k in z.files}
    else:
        parts = []
        for i, s in enumerate(subjects):
            log(f"stage 1: features {s.name}")
            d = h_person(s)
            d["person"] = np.full(len(d["y"]), i)
            parts.append(d)
        data = {k: np.concatenate([p[k] for p in parts]) for k in ("A", "B", "eeg", "art", "pre", "y", "cond", "person")}
        DERIVED.mkdir(parents=True, exist_ok=True)
        np.savez(cache, **data)
    y = data["y"].astype(int)
    person = data["person"].astype(int)
    people = np.unique(person)
    blocks = {k: data[k] for k in ("eeg", "art", "pre")}
    P = {m: np.full(len(y), np.nan) for m in MODELS}
    AB = {m: np.zeros(len(y), bool) for m in MODELS}
    T = {m: np.full(len(y), np.nan) for m in MODELS}
    for t in people:
        others = people[people != t]
        k = 0
        while True:
            r = np.random.default_rng(SEED + 1000 * k + int(t))
            calp = r.choice(others, 3, replace=False)
            if y[np.isin(person, calp)].sum() >= 5:
                break
            k += 1
        fitp = np.array([p for p in others if p not in calp])
        fit = np.flatnonzero(np.isin(person, fitp))
        cal = np.flatnonzero(np.isin(person, calp))
        test = np.flatnonzero(person == t)
        grp_of = {p: i % 4 for i, p in enumerate(sorted(fitp))}
        cf = np.array([grp_of[p] for p in person[fit]])
        res = run_fold(data["A"], data["B"], blocks, y, fit, cal, test, cf, np.random.default_rng(SEED + int(t)))
        for m, (p, ab, tau) in res.items():
            P[m][test], AB[m][test], T[m][test] = p, ab, tau
        log(f"stage 1: LOPO fold {t} done (C auc so far n/a)")
    per_rows = [np.flatnonzero(person == p) for p in people]

    def summarise(mask: np.ndarray) -> dict:
        rows_by_p = [r[mask[r]] for r in per_rows]
        point = {m: metrics(P[m][mask], AB[m][mask], T[m][mask], y[mask].astype(bool)) for m in MODELS}
        rng = np.random.default_rng(SEED)
        boot = {m: np.empty(N_BOOT) for m in MODELS}
        for bi in range(N_BOOT):
            pick = rng.integers(0, len(people), len(people))
            idx = np.concatenate([rows_by_p[j] for j in pick])
            yy = y[idx].astype(bool)
            for m in MODELS:
                boot[m][bi] = auc(P[m][idx], yy)
        contr = {name: {"diff": point[a]["auc"] - point[b]["auc"], "ci95": ci(boot[a] - boot[b])}
                 for name, (a, b) in CONTRASTS.items()}
        for m in MODELS:
            point[m]["auc_ci95"] = ci(boot[m])
        return {"n_rows": int(mask.sum()), "n_errors": int(y[mask].sum()), "models": point, "contrasts": contr,
                "verdict": verdict(contr)}

    allm = np.ones(len(y), bool)
    primary = summarise(allm)
    gazeno = summarise(data["cond"] == 0)
    per_person_errors = [int(y[r].sum()) for r in per_rows]
    return {"dataset": "bigP3BCI v1.0.0 Study H (CC BY 4.0)", "n_people": int(len(people)),
            "n_selections": int(len(y)), "n_errors": int(y.sum()), "error_rate": float(y.mean()),
            "errors_per_person": per_person_errors, "folds": "LOPO (pre-registered rule: fewer than 8 errors for some people)",
            "primary_all_conditions": primary, "secondary_CBGazeNo_rows": gazeno}


# --------------------------------------------------------------------------- Stage 2: ds006593

DS_DIR = RAW / "ds006593"
DS_ART = ("Fp1", "Fp2", "F7", "F8")
CELL = 0.11


def _read_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="utf-8-sig") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip()]
    return header, rows


def sync_check(x, ch, fs, t_eye, gx) -> dict:
    sos = signal.butter(2, 3.0, "low", fs=fs, output="sos")
    e = signal.sosfiltfilt(sos, x[ch.index("F7")] - x[ch.index("F8")])
    tg = np.arange(0, t_eye[-1], 1 / 60)
    ok = np.isfinite(gx)
    g = np.interp(tg, t_eye[ok], gx[ok])
    te = np.arange(x.shape[1]) / fs
    lags = np.arange(-3, 3 + 1e-9, 1 / 60)
    n = len(tg)
    segs = {"all": slice(0, n), "h1": slice(0, n // 2), "h2": slice(n // 2, n)}
    best = {k: (0.0, 0.0) for k in segs}
    for lag in lags:
        ei = np.interp(tg + lag, te, e)
        for k, sg in segs.items():
            r = np.corrcoef(ei[sg], g[sg])[0, 1]
            if abs(r) > abs(best[k][1]):
                best[k] = (float(lag), float(r))
    passed = abs(best["h1"][0] - best["h2"][0]) <= 0.1 + 1e-9 and abs(best["all"][1]) >= 0.10
    return {"lag": best["all"][0], "r": best["all"][1], "lag_h1": best["h1"][0], "lag_h2": best["h2"][0],
            "pass": bool(passed)}


def ds_person(sub: Path) -> dict:
    import mne

    vhdr = next(sub.rglob("*_eeg.vhdr"))
    etf = next(sub.rglob("*_eyetracking.tsv"))
    raw = mne.io.read_raw_brainvision(vhdr, preload=True, verbose="ERROR")
    fs = float(raw.info["sfreq"])
    x = raw.get_data() * 1e6
    ch = list(raw.ch_names)
    M = np.genfromtxt(etf, delimiter="\t", names=True)
    t_eye = M["lsl_timestamp"] - M["lsl_timestamp"][0]
    gx = np.nanmean(np.vstack([M["left_x"], M["right_x"]]), 0)
    gy = np.nanmean(np.vstack([M["left_y"], M["right_y"]]), 0)
    pu = np.nanmean(np.vstack([M["left_pupil"], M["right_pupil"]]), 0)
    sync = sync_check(x, ch, fs, t_eye, gx)
    if not sync["pass"]:
        return {"sync": sync}
    t_eeg_of_eye = t_eye + sync["lag"]
    pos = json.loads((DS_DIR / "sourcedata" / "bcipy_metadata" / "symbol_positions.json").read_text(encoding="utf-8"))
    header, rows = _read_tsv(Path(str(vhdr).replace("_eeg.vhdr", "_events.tsv")))
    ci_s, ci_t = header.index("sample"), header.index("trial_type")
    by_sample: dict[int, dict] = {}
    for r in rows:
        smp = int(float(r[ci_s]))
        d = by_sample.setdefault(smp, {})
        if r[ci_t] in ("target", "nontarget"):
            d["y"] = int(r[ci_t] == "target")
        else:
            d["sym"] = r[ci_t]
    samples = np.array(sorted(s for s, d in by_sample.items() if "y" in d and "sym" in d))
    n_w = int(round(0.8 * fs))
    samples = samples[(samples - n_w >= 0) & (samples + n_w <= x.shape[1])]
    on_t = samples / fs
    inq = np.concatenate([[0], np.cumsum(np.diff(on_t) > 1.0)])
    posn = np.zeros(len(samples), int)
    for i in range(1, len(samples)):
        posn[i] = posn[i - 1] + 1 if inq[i] == inq[i - 1] else 0
    sos = signal.butter(4, [0.5, 15.0], btype="bandpass", fs=fs, output="sos")
    xf = signal.sosfiltfilt(sos, x, axis=1)
    art_i = [ch.index(c) for c in DS_ART]
    post = np.stack([xf[:, s:s + n_w] for s in samples])
    pre = np.stack([xf[:, s - n_w:s] for s in samples])
    eeg = bin_features(post, fs, (0.0, 0.8), 16)
    pref = bin_features(pre, fs, (-0.8, 0.0), 16)
    art = np.column_stack([bin_features(post[:, art_i], fs, (0.0, 0.8), 16),
                           np.stack([band_logpow(x[art_i, s:s + n_w], fs) for s in samples])])

    def win(arr, t0, t1):
        m = (t_eeg_of_eye >= t0) & (t_eeg_of_eye < t1)
        return arr[m]

    raw_g = []  # mean gaze x, y in [0, 0.3] and [0.3, 0.8]; symbol position
    bfix = []  # pupil change, invalid fraction, gaze speed
    for s, t in zip(samples, on_t):
        sym = by_sample[int(s)]["sym"]
        sx, sy = pos[sym]
        e1x, e1y = np.nanmean(win(gx, t, t + 0.3)), np.nanmean(win(gy, t, t + 0.3))
        e2x, e2y = np.nanmean(win(gx, t + 0.3, t + 0.8)), np.nanmean(win(gy, t + 0.3, t + 0.8))
        raw_g.append([e1x, e1y, e2x, e2y, sx, sy])
        dp = np.nanmean(win(pu, t + 0.3, t + 1.0)) - np.nanmean(win(pu, t - 0.2, t))
        w8 = win(gx, t, t + 0.8)
        inv = float(np.mean(~np.isfinite(w8))) if len(w8) else 1.0
        wx, wy = win(gx, t, t + 0.5), win(gy, t, t + 0.5)
        sp = np.nanmean(np.hypot(np.diff(wx), np.diff(wy))) * 60 / CELL if len(wx) > 1 else np.nan
        bfix.append([dp, inv, sp])
    y = np.array([by_sample[int(s)]["y"] for s in samples])
    A = np.column_stack([*(posn == k for k in range(1, 10)), on_t / on_t[-1]]).astype(float)
    return {"sync": sync, "y": y, "inq": inq, "A": A, "raw_g": np.asarray(raw_g), "bfix": np.asarray(bfix),
            "eeg": eeg, "pre": pref, "art": art}


def ds_B(raw_g, bfix, y, fit) -> np.ndarray:
    tf = fit[y[fit] == 1]
    off = np.nanmedian(raw_g[tf, 0:2] - raw_g[tf, 4:6], axis=0)
    off = np.where(np.isfinite(off), off, 0.0)
    d1 = np.hypot(raw_g[:, 0] - off[0] - raw_g[:, 4], raw_g[:, 1] - off[1] - raw_g[:, 5]) / CELL
    d2 = np.hypot(raw_g[:, 2] - off[0] - raw_g[:, 4], raw_g[:, 3] - off[1] - raw_g[:, 5]) / CELL
    return zfill(np.column_stack([d1, d2, bfix]))


def stage2(rebuild: bool) -> dict:
    subs = sorted(p for p in DS_DIR.glob("sub-*") if p.is_dir())
    DERIVED.mkdir(parents=True, exist_ok=True)
    per = {}
    syncs = {}
    for s in subs:
        cache = DERIVED / f"stage2_{s.name}.npz"
        cj = DERIVED / f"stage2_{s.name}_sync.json"
        if cache.exists() and cj.exists() and not rebuild:
            syncs[s.name] = json.loads(cj.read_text())
            z = np.load(cache)
            per[s.name] = {k: z[k] for k in z.files}
            continue
        if cj.exists() and not rebuild and not json.loads(cj.read_text())["pass"]:
            syncs[s.name] = json.loads(cj.read_text())
            continue
        log(f"stage 2: features {s.name}")
        d = ds_person(s)
        syncs[s.name] = d.pop("sync")
        cj.write_text(json.dumps(syncs[s.name]))
        if d:
            np.savez(cache, **d)
            per[s.name] = d
    results = {m: [] for m in MODELS}
    for name, d in per.items():
        y = d["y"].astype(int)
        fold = d["inq"].astype(int) % 5
        P = {m: np.full(len(y), np.nan) for m in MODELS}
        AB = {m: np.zeros(len(y), bool) for m in MODELS}
        T = {m: np.full(len(y), np.nan) for m in MODELS}
        blocks = {k: d[k] for k in ("eeg", "art", "pre")}
        for k in range(5):
            test = np.flatnonzero(fold == k)
            cal = np.flatnonzero(fold == (k + 1) % 5)
            fit = np.flatnonzero((fold != k) & (fold != (k + 1) % 5))
            B = ds_B(d["raw_g"], d["bfix"], y, fit)
            res = run_fold(d["A"], B, blocks, y, fit, cal, test, fold[fit],
                           np.random.default_rng(SEED + 100 * k + int(name[-3:])))
            for m, (p, ab, tau) in res.items():
                P[m][test], AB[m][test], T[m][test] = p, ab, tau
        for m in MODELS:
            results[m].append(metrics(P[m], AB[m], T[m], y.astype(bool)))
        log(f"stage 2: {name} B auc {results['B'][-1]['auc']:.3f} C auc {results['C'][-1]['auc']:.3f}")
    n = len(per)
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, n, (N_BOOT, n))
    M = {m: {k: np.array([r[k] for r in results[m]]) for k in results[m][0]} for m in MODELS}

    def bmean(v):
        return {"mean": float(np.nanmean(v)), "ci95": ci(np.nanmean(v[picks], axis=1))}

    models = {m: {k: bmean(v) for k, v in M[m].items()} for m in MODELS}
    contr = {}
    for name, (a, b) in CONTRASTS.items():
        dv = M[a]["auc"] - M[b]["auc"]
        contr[name] = {"diff": float(np.nanmean(dv)), "ci95": ci(np.nanmean(dv[picks], axis=1)),
                       "n_people_positive": int((dv > 0).sum())}
    contr["logloss C-B"] = {"diff": float(np.nanmean(M["C"]["logloss"] - M["B"]["logloss"])),
                            "ci95": ci(np.nanmean((M["C"]["logloss"] - M["B"]["logloss"])[picks], axis=1))}
    return {"dataset": "OpenNeuro ds006593 v1.0.0 (CC0)", "n_people_total": len(subs), "n_people_used": n,
            "sync": {"passed": sorted(k for k, v in syncs.items() if v["pass"]),
                     "failed": sorted(k for k, v in syncs.items() if not v["pass"]),
                     "lag_median_s": float(np.median([v["lag"] for v in syncs.values() if v["pass"]])),
                     "lag_range_s": [float(min(v["lag"] for v in syncs.values() if v["pass"])),
                                     float(max(v["lag"] for v in syncs.values() if v["pass"]))],
                     "r_median": float(np.median([abs(v["r"]) for v in syncs.values() if v["pass"]]))},
            "n_flashes": int(sum(len(d["y"]) for d in per.values())),
            "n_targets": int(sum(int(d["y"].sum()) for d in per.values())),
            "folds": "within person, 5 folds by inquiry index mod 5",
            "models": models, "contrasts": contr, "verdict": verdict(contr)}


# --------------------------------------------------------------------------- Stage 3: Eye-BCI


def stage3() -> dict:
    logf = RAW / "ghost-c6.download.log"
    done = logf.exists() and "DONE" in logf.read_text(encoding="utf-8", errors="replace")
    zips = len(list((RAW / "eye-bci-p300-4letter" / "zips").glob("S*.zip")))
    if not done:
        return {"status": "pending", "reason": f"download not finished (no DONE in ghost-c6.download.log; {zips} of 31 zips)",
                "run_later": "after the download log shows DONE and the parse-only amendment is committed: "
                             ".venv/Scripts/python.exe -I experiments/2026-12-20-ghost-deciding/run.py --stage 3"}
    return {"status": "pending", "reason": "download done, but the Stage 3 parser amendment (prereg section 8) is not written yet",
            "run_later": ".venv/Scripts/python.exe -I experiments/2026-12-20-ghost-deciding/run.py --stage 3"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["1", "2", "3", "all"])
    ap.add_argument("--rebuild", action="store_true", help="recompute cached features")
    args = ap.parse_args()
    sha = check_freeze()
    t0 = time.time()
    outp = HERE / "results" / "aggregate.json"
    agg = json.loads(outp.read_text(encoding="utf-8")) if outp.exists() else {}
    agg.update({"card": "C6 (P21-11)", "prereg_sha256": sha})
    if args.stage in ("1", "all"):
        agg["stage1_errors_bigP3BCI_H"] = stage1(args.rebuild)
        log(f"stage 1 verdict: {agg['stage1_errors_bigP3BCI_H']['primary_all_conditions']['verdict']}")
    if args.stage in ("2", "all"):
        agg["stage2_targets_ds006593"] = stage2(args.rebuild)
        log(f"stage 2 verdict: {agg['stage2_targets_ds006593']['verdict']}")
    if args.stage in ("3", "all"):
        agg["stage3_eye_bci"] = stage3()
    agg["runtime_s_last"] = round(time.time() - t0, 1)
    outp.parent.mkdir(exist_ok=True)
    outp.write_text(json.dumps(agg, indent=2), encoding="utf-8", newline="\n")
    log(f"wrote {outp.relative_to(HERE.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
