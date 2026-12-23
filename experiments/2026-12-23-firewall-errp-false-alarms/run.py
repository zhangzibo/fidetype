"""Card F5.2.2: false "that was wrong" vetoes per hour of the Iwane ErrP detector. Follows prereg.md (frozen 2026-12-23).

Dataset: Iwane et al. 2023, Zenodo 6415455, CC BY 4.0. No weights are saved.
Reads the md5-verified extracted copy under <bci-data>/raw/iwane2023/extracted/data/ (read only) and the parent
G1.1.10 epoch cache (<bci-data>/derived/2026-12-21-ghost-iwane-fresh/) for the marker-locked fit and calibration.
Per person and set, the sliding scores are checkpointed in <bci-data>/derived/2026-12-23-firewall-errp-false-alarms/
and reused on a re-start. Only aggregate numbers go to results/summary.json; the console output goes to results/run.log.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-errp-false-alarms/run.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy import signal
from scipy.stats import chi2

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
PARENT = EXP / "2026-12-21-ghost-iwane-fresh"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import ErrPDetector, _logit  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


par = _load("parent_run", PARENT / "run.py")  # recipe, data access, cache, AUC helper
sc = _load("stretch_counts", HERE / "stretch_counts.py")  # frozen zone and window rules
c2b = par.c2b

DATA = par.DATA
OUT = DATA / "derived" / "2026-12-23-firewall-errp-false-alarms"
CKPT = OUT / "checkpoints"
FS = 512.0
L = sc.WIN  # 358
STEP = sc.STEP  # 32
PAD = sc.PAD  # 512
DEAD = round(1.05 * FS)  # 538
SMALL = 20.0
N_BOOT = 2000
LIMIT = 0.95
NAMES = par.NAMES
C2_CH = par.C2_CH
SETS = ("S1cal", "S2", "S3", "CAL")
ARMS = ("strict", "loose", "nofb")
OPS = ("OP-5", "OP-1", "OP-tau", "OP-taudelta", "OP-5s", "OP-1s", "OP-fix-0.25", "OP-fix-0.50", "OP-fix-0.75", "OP-par")
LABEL = "Iwane 2023 (Zenodo 6415455, CC BY 4.0)"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- preprocessing


PICK = [NAMES.index(c) for c in C2_CH]
SOS = signal.butter(4, 10.0, btype="low", fs=FS, output="sos")


def prep_windows(x19: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """Batch form of ErrPDetector.preprocess (reference=()) for windows [s, s + L). I5 checks it equals the per-epoch path."""
    if len(starts) == 0:
        return np.zeros((0, len(PICK), len(range(0, L, 8))))
    v = sliding_window_view(np.asarray(x19[PICK], dtype=float), L, axis=1)  # (8, n - L + 1, L)
    w = np.ascontiguousarray(np.transpose(v[:, starts], (1, 0, 2)))
    w = signal.detrend(w, axis=-1, type="linear")
    w = signal.sosfiltfilt(SOS, w, axis=-1)
    return w[..., ::8]


# --------------------------------------------------------------------------- zones (same rules as stretch_counts.py)


def run_zones(trig: np.ndarray, trials):
    n = len(trig)
    mk = sc.rises((trig & 2) > 0)
    if len(mk) != len(trials):
        raise RuntimeError("I2 failed")
    b1 = (trig & 1) > 0
    ends = []
    for m in mk:
        z = np.flatnonzero(~b1[m:])
        ends.append(int(m + z[0]) if len(z) else n)
    fb = sc.intervals((trig & 8) > 0)
    rot = np.array([t[0] for t in trials])
    err = rot != 0
    fbz = [(a, b + PAD) for a, b in fb]
    errz_strict = [(m - PAD, e + PAD) for m, e, er in zip(mk, ends, err) if er]
    zones = {"strict": fbz + errz_strict, "loose": fbz + [(m - PAD, m + PAD) for m, er in zip(mk, err) if er], "nofb": errz_strict}
    return mk, rot, err, fb, zones, b1


def assert_disjoint(starts: np.ndarray, zones) -> None:
    """I5b: no window [s, s + L) overlaps a zone."""
    for a, b in zones:
        lo = np.searchsorted(starts, a - L, side="right")
        hi = np.searchsorted(starts, b, side="left")
        if hi > lo:
            raise AssertionError(f"eligible window overlaps zone {(a, b)}")


def positions(starts: np.ndarray, b1: np.ndarray, mk: np.ndarray) -> np.ndarray:
    """0 = inside a trial within [marker - 1 s, marker + 1.05 s); 1 = elsewhere inside a trial; 2 = between trials."""
    iv = sc.intervals(b1)
    pos = np.full(len(starts), 2, dtype=np.int8)
    if not iv:
        return pos
    a = np.array([i[0] for i in iv])
    b = np.array([i[1] for i in iv])
    k = np.searchsorted(a, starts, side="right") - 1
    inside = (k >= 0) & (starts < b[np.clip(k, 0, None)])
    pos[inside] = 1
    for m in mk:
        pos[inside & (starts >= m - PAD) & (starts < m + DEAD)] = 0
    return pos


# --------------------------------------------------------------------------- scoring one set


def score_set(pid, sname, runs_or_files, det, detN1, log):
    """runs_or_files: list of (gdf_path, trials or None). Returns dict of arrays (checkpointed)."""
    ck = CKPT / f"{pid}_{sname}.npz"
    if ck.exists():
        z = np.load(ck, allow_pickle=False)
        return {k: z[k] for k in z.files}
    acc = {k: [] for k in ("run", "start", "strict", "loose", "nofb", "pos", "p0", "p1", "ml_run", "ml_start", "ml_kind", "ml_p0", "ml_p1")}
    rec_s, n_trials = 0.0, 0
    counts = []
    for ri, (gdf, trials) in enumerate(runs_or_files):
        x, trig, fs = par.read_gdf(gdf)
        assert fs == FS
        n = x.shape[1]
        rec_s += n / FS
        if trials is None:  # *_calibration file: feedback zones only
            fb = sc.intervals((trig & 8) > 0)
            z = [(a, b + PAD) for a, b in fb]
            zones = {"strict": z, "loose": z, "nofb": z}
            mk, err, rot, b1 = np.zeros(0, int), np.zeros(0, bool), np.zeros(0), np.zeros(n, bool)
        else:
            mk, rot, err, fb, zones, b1 = run_zones(trig, trials)
            n_trials += len(mk)
        st = {a: sc.eligible_starts(n, zones[a]) for a in ARMS}
        for a in ARMS:
            assert_disjoint(st[a], zones[a])
        assert np.all(np.isin(st["strict"], st["loose"])) and np.all(np.isin(st["strict"], st["nofb"]))
        u = np.union1d(st["loose"], st["nofb"])
        pr = prep_windows(x[:19], u)
        s0, s1 = det._scores(pr), detN1._scores(pr)
        acc["run"].append(np.full(len(u), ri))
        acc["start"].append(u)
        for a in ARMS:
            acc[a].append(np.isin(u, st[a]))
        acc["pos"].append(positions(u, b1, mk) if trials is not None else np.full(len(u), 2, np.int8))
        acc["p0"].append(det._apply_cal(s0))
        acc["p1"].append(detN1._apply_cal(s1))
        c = {a: int(len(st[a])) for a in ARMS}
        if trials is not None:
            cor = np.array(sc.eligible_starts_exact(n, zones["strict"], mk[~err]), dtype=int)
            ero = np.array([m for m, r in zip(mk, rot) if abs(r) >= SMALL and not any(a < m + L and b > m for a, b in fb)], dtype=int)
            ml = np.r_[cor, ero].astype(int)
            kind = np.r_[np.zeros(len(cor), int), np.ones(len(ero), int)]
            prm = prep_windows(x[:19], ml)
            acc["ml_run"].append(np.full(len(ml), ri))
            acc["ml_start"].append(ml)
            acc["ml_kind"].append(kind)
            acc["ml_p0"].append(det._apply_cal(det._scores(prm)))
            acc["ml_p1"].append(detN1._apply_cal(detN1._scores(prm)))
            c["correct_eligible"], c["error_ge20"] = int(len(cor)), int(len(ero))
        counts.append(c)
    out = {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in acc.items()}
    out["rec_s"] = np.array(rec_s)
    out["n_trials"] = np.array(n_trials)
    out["counts_json"] = np.array(json.dumps(counts))
    np.savez(ck, **out)
    return out


# --------------------------------------------------------------------------- events and statistics


def fire(op, p, ab, thr):
    if op == "OP-par":
        return p > thr["OP-par"]
    if op == "OP-taudelta":
        return (p >= thr["OP-tau"]) & ~ab
    return p >= thr[op]


def count_events(run, start, mask):
    """Greedy dead time of DEAD samples per run; returns event starts mask."""
    ev = np.zeros(len(start), bool)
    idx = np.flatnonzero(mask)
    last_run, last = None, -10**12
    for i in idx:
        r, s = run[i], start[i]
        if r != last_run:
            last_run, last = r, -10**12
        if s - last >= DEAD:
            ev[i] = True
            last = s
    return ev


def garwood(k, h):
    lo = 0.0 if k == 0 else chi2.ppf(0.025, 2 * k) / 2
    hi = chi2.ppf(0.975, 2 * k + 2) / 2
    return lo / h, hi / h


def boot_ratio(num, den, seed=0):
    num, den = np.asarray(num, float), np.asarray(den, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(num), size=(N_BOOT, len(num)))
    d = den[idx].sum(1)
    r = np.where(d > 0, num[idx].sum(1) / np.where(d > 0, d, 1), np.nan)
    lo, hi = np.nanpercentile(r, [2.5, 97.5])
    return [float(lo), float(hi)], idx


def verdict(lo, hi):
    return "PASS" if hi < LIMIT else ("FAIL" if lo > LIMIT else "INCONCLUSIVE")


def rate_block(ev, hours, fired, windows, people):
    ev, hours = np.asarray(ev, float), np.asarray(hours, float)
    rate = float(ev.sum() / hours.sum())
    bci, _ = boot_ratio(ev, hours)
    g = garwood(int(ev.sum()), float(hours.sum()))
    U, Lo = max(bci[1], g[1]), min(bci[0], g[0])
    pr = ev / hours
    return {"events": int(ev.sum()), "hours": float(hours.sum()), "rate_per_h": rate, "boot_ci95": bci, "garwood_ci95": [float(g[0]), float(g[1])],
            "U": float(U), "Lo": float(Lo), "verdict_vs_0.95": verdict(Lo, U),
            "person_rate_median": float(np.median(pr)), "person_rate_min": float(pr.min()), "person_rate_max": float(pr.max()),
            "n_people_above_0.95": int((pr > LIMIT).sum()), "n_people": len(people),
            "fired_window_fraction": float(np.sum(fired) / np.sum(windows))}


# --------------------------------------------------------------------------- main


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    CKPT.mkdir(parents=True, exist_ok=True)
    log = par.g113.Tee(HERE / "results" / "run.log")
    log(f"F5.2.2 ErrP false alarms per hour; {LABEL}")
    fzj = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    i0 = {k: sha256((HERE / k).resolve()) == v for k, v in fzj["sha256"].items()}
    i0["stretch_counts_output"] = sha256(OUT / "stretch_counts.txt") == fzj["stretch_counts_output"]["sha256"]
    log(f"I0 freeze hashes: {i0}")
    if not all(i0.values()):
        log("I0 failed; stop")
        return 2
    dl = par.LOG_DL.read_text(encoding="utf-8")
    i1 = f"md5 OK {par.MD5}" in dl and "EXTRACT DONE" in dl and (par.RAW / "a1_20190403").exists()
    log(f"I1 md5-verified extracted copy: {i1}")
    if not i1:
        return 3
    d, meta = par.build_cache(log)
    i2 = all(r["ok"] for r in meta["I2_runs"])
    log(f"I2 markers == txt trials in all {len(meta['I2_runs'])} runs: {i2}")
    if not i2:
        return 4
    s = (OUT / "stretch_counts.txt").read_text(encoding="utf-8")
    frozen = json.loads(s[: s.rindex("TOTALS")])

    # ---- detector per person, exactly as parent run_window("primary")
    x = d["x"]
    MAXW = par.MAXW
    det0 = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
    post = x[:, :, MAXW : MAXW + L]
    valid = (d["samples_before"] >= L) & (d["samples_after"] >= L)
    assert valid.all()
    prep = np.stack([det0.preprocess(post[i], FS, NAMES) for i in range(len(x))])
    y = (d["rot"] != 0).astype(int)
    absrot = np.abs(d["rot"])
    P, SE, RUN = d["person"], d["session"], d["run"]
    rng1 = np.random.default_rng(1)
    par_pt = {sn: np.load(par.OUT / f"per_trial_primary_{sn}.npz") for sn in ("S2", "S3")}
    par_sum = json.loads((PARENT / "results" / "summary.json").read_text(encoding="utf-8"))
    i4_p = {"S2": [], "S3": []}
    auc_s2 = []
    i5a = 0.0
    i3 = True
    i3_bad = []
    people = meta["people"]
    per = {}
    for pi, pid in enumerate(people):
        mine = P == pi
        s1 = np.flatnonzero(mine & (SE == 1))
        nrun = int(RUN[s1].max())
        fit, cal = s1[RUN[s1] <= nrun - 2], s1[RUN[s1] > nrun - 2]
        det = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
        det.fit_classifier_arrays(prep[fit], y[fit])
        det.calibrate_arrays(prep[cal], y[cal])
        yy_sh = y.copy()
        both = np.concatenate([fit, cal])
        yy_sh[both] = rng1.permutation(y[both])
        detN1 = ErrPDetector(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")
        detN1.fit_classifier_arrays(prep[fit], yy_sh[fit]).calibrate_arrays(prep[cal], yy_sh[cal])
        # I4: parent R trials and S2 all-trial AUC
        for sn, k in (("S2", 2), ("S3", 3)):
            sess = np.flatnonzero(mine & (SE == k))
            tr = sess[(absrot[sess] == 0) | (absrot[sess] >= SMALL)] if k == 3 else sess
            R = tr[math.ceil(par.R_START * len(tr)) :]
            i4_p[sn].append((R, det.predict_arrays(prep[R])[0]))
            if sn == "S2":
                auc_s2.append(c2b.auc(det._scores(prep[tr]), y[tr]))
        # sliding sets
        sess = par.sessions_with_runs(pid)
        cal_runs = [(rd / f"{rd.name}.gdf", tr) for rd, tr in sess[0][1]][-2:]
        sets = {"S1cal": cal_runs,
                "S2": [(rd / f"{rd.name}.gdf", tr) for rd, tr in sess[1][1]],
                "S3": [(rd / f"{rd.name}.gdf", tr) for rd, tr in sess[2][1]],
                "CAL": [(f, None) for sd, _ in sess for f in sorted(sd.glob("*_calibration/*.gdf"))]}
        res = {sn: score_set(pid, sn, v, det, detN1, log) for sn, v in sets.items()}
        # I5a: sliding path at s = marker equals cache path on S1 cal correct epochs
        cal_cor = cal[y[cal] == 0]
        r1 = res["S1cal"]
        p_slide = r1["ml_p0"][r1["ml_kind"] == 0]
        p_cache = det.predict_arrays(prep[cal_cor])[0]
        i5a = max(i5a, float(np.max(np.abs(p_slide - p_cache))) if len(p_slide) == len(p_cache) else float("inf"))
        # I3: counts equal stretch_counts.txt. Note: I3 reuses stretch_counts' eligible_starts for the windows,
        # so it checks the zone bookkeeping and epoch lists, not that function itself; I5b covers overlap directly.
        fr = frozen["people"][pid]
        exp = {"S1cal": fr["S1"]["cal"], "S2": fr["S2"], "S3": fr["S3"]}
        for sn in ("S1cal", "S2", "S3"):
            cj = json.loads(str(res[sn]["counts_json"]))
            got = {f"windows_{a}": sum(c[a] for c in cj) for a in ARMS}
            got["correct_epochs_eligible"] = sum(c["correct_eligible"] for c in cj)
            got["error_epochs_ge20_no_fb_before_0p70"] = sum(c["error_ge20"] for c in cj)
            for k2, v2 in got.items():
                if int(exp[sn][k2]) != v2:
                    i3 = False
                    i3_bad.append((pid, sn, k2, exp[sn][k2], v2))
        cw = sum(c["strict"] for c in json.loads(str(res["CAL"]["counts_json"])))
        ew = sum(c["windows"] for k in ("S1", "S2", "S3") for c in fr[k]["calibration_gdf"])
        if cw != ew:
            i3 = False
            i3_bad.append((pid, "CAL", "windows", ew, cw))
        # thresholds (S1 cal only)
        thr = {}
        for dn, dd, pk, mk_ in (("M0", det, "p0", "ml_p0"), ("N1", detN1, "p1", "ml_p1")):
            pc = r1[mk_][r1["ml_kind"] == 0]
            ps = r1[pk][r1["strict"]]
            thr[dn] = {"OP-5": float(np.quantile(pc, 0.95, method="linear")), "OP-1": float(np.quantile(pc, 0.99, method="linear")),
                       "OP-tau": float(dd.tau), "delta": float(dd.delta),
                       "OP-5s": float(np.quantile(ps, 0.95, method="linear")), "OP-1s": float(np.quantile(ps, 0.99, method="linear")),
                       "OP-fix-0.25": 0.25, "OP-fix-0.50": 0.50, "OP-fix-0.75": 0.75, "OP-par": float(ps.max())}
        per[pid] = {"res": res, "thr": thr}
        log(f"person {pid} done; per-person thresholds in <bci-data>/derived/2026-12-23-firewall-errp-false-alarms/thresholds.json")
    log("windows scored (all people): " + ", ".join(f"{sn} {sum(len(per[p]['res'][sn]['start']) for p in people)}" for sn in SETS))
    # I4 checks
    i4 = {}
    for sn in ("S2", "S3"):
        idx = np.concatenate([r for r, _ in i4_p[sn]])
        pp = np.concatenate([p for _, p in i4_p[sn]])
        same_idx = bool(np.array_equal(idx, par_pt[sn]["index"]))
        i4[f"{sn}_R_index_equal"] = same_idx
        i4[f"{sn}_M0_max_abs_dp"] = float(np.max(np.abs(pp - par_pt[sn]["M0__p"]))) if same_idx else float("inf")
    auc_mean = float(np.nanmean(auc_s2))
    auc_par = par_sum["primary"]["S2"]["gate_auc_all_trials"]["mean_auc"]
    i4["S2_auc_mean"] = auc_mean
    i4["S2_auc_parent"] = auc_par
    i4_pass = all(i4[f"{s}_R_index_equal"] and i4[f"{s}_M0_max_abs_dp"] <= 1e-9 for s in ("S2", "S3")) and abs(auc_mean - auc_par) <= 1e-9
    log(f"I3 counts equal stretch_counts.txt: {i3} {i3_bad[:5]}")
    log(f"I4: {i4} pass={i4_pass}")
    log(f"I5a sliding vs cache path max |dp| on S1 cal correct epochs: {i5a:.3e} pass={i5a <= 1e-12}; I5b disjoint: asserted on every window")
    if not (i3 and i4_pass and i5a <= 1e-12):
        (HERE / "results" / "summary.json").write_text(json.dumps({"stopped": True, "I3": i3, "I4": i4, "I5a": i5a}, indent=1), encoding="utf-8")
        log("integrity failed; stop")
        return 5

    # ---- statistics
    def per_person_counts(dn, sn, arm, op, pids):
        evs, hrs, fired, wins, posc = [], [], [], [], np.zeros(3, int)
        pk = "p0" if dn == "M0" else "p1"
        for pid in pids:
            r, thr = per[pid]["res"][sn], per[pid]["thr"][dn]
            m = r[arm]
            p = r[pk][m]
            ab = np.abs(_logit(p) - _logit(thr["OP-tau"])) < thr["delta"]
            f = fire(op, p, ab, thr)
            ev = count_events(r["run"][m], r["start"][m], f)
            evs.append(int(ev.sum()))
            hrs.append(m.sum() * STEP / FS / 3600)
            fired.append(int(f.sum()))
            wins.append(int(m.sum()))
            posc += np.bincount(r["pos"][m][ev], minlength=3)
        return evs, hrs, fired, wins, posc

    def ml_counts(dn, sn, op, pids, kind):
        num, den = [], []
        pk = "ml_p0" if dn == "M0" else "ml_p1"
        for pid in pids:
            r, thr = per[pid]["res"][sn], per[pid]["thr"][dn]
            p = r[pk][r["ml_kind"] == kind]
            ab = np.abs(_logit(p) - _logit(thr["OP-tau"])) < thr["delta"]
            num.append(int(fire(op, p, ab, thr).sum()))
            den.append(len(p))
        return np.array(num), np.array(den)

    out_sl, out_ml, per_person_out = {}, {}, {}
    no_a4 = [p for p in people if p != "a4"]
    for dn in ("M0", "N1"):
        out_sl[dn], out_ml[dn] = {}, {}
        for sn in SETS:
            out_sl[dn][sn] = {}
            arms = ARMS if sn in ("S2", "S3") else ("strict",)
            for arm in arms:
                out_sl[dn][sn][arm] = {}
                for op in OPS:
                    evs, hrs, fired, wins, posc = per_person_counts(dn, sn, arm, op, people)
                    blk = rate_block(evs, hrs, fired, wins, people)
                    if sn in ("S2", "S3") and arm == "strict":
                        blk["event_positions"] = {"near_marker_in_trial": int(posc[0]), "elsewhere_in_trial": int(posc[1]), "between_trials": int(posc[2])}
                        e2, h2, f2, w2, _ = per_person_counts(dn, sn, arm, op, no_a4)
                        blk["without_a4"] = rate_block(e2, h2, f2, w2, no_a4)
                    out_sl[dn][sn][arm][op] = blk
                    per_person_out.setdefault(dn, {}).setdefault(sn, {}).setdefault(arm, {})[op] = {p: [e, h] for p, e, h in zip(people, evs, hrs)}
            if sn != "CAL":
                out_ml[dn][sn] = {}
                rec_h = sum(float(per[p]["res"][sn]["rec_s"]) for p in people) / 3600
                trials = sum(int(per[p]["res"][sn]["n_trials"]) for p in people)
                pace = trials / rec_h
                for op in OPS:
                    fp, nc = ml_counts(dn, sn, op, people, 0)
                    tp, ne = ml_counts(dn, sn, op, people, 1)
                    fci, idx = boot_ratio(fp, nc)
                    tci, _ = boot_ratio(tp, ne)
                    fpr = float(fp.sum() / nc.sum())
                    blk = {"fp": int(fp.sum()), "correct_epochs": int(nc.sum()), "fpr": fpr, "fpr_boot_ci95": fci,
                           "tp": int(tp.sum()), "error_epochs": int(ne.sum()), "tpr": float(tp.sum() / ne.sum()), "tpr_boot_ci95": tci,
                           "pace_previews_per_h": pace, "implied_per_h_at_60": fpr * 60, "implied_per_h_at_pace": fpr * pace}
                    if sn in ("S2", "S3"):
                        evs, hrs, _, _, _ = per_person_counts(dn, sn, "strict", op, people)
                        evs, hrs = np.array(evs, float), np.array(hrs, float)
                        rech = np.array([float(per[p]["res"][sn]["rec_s"]) / 3600 for p in people])
                        ntr = np.array([int(per[p]["res"][sn]["n_trials"]) for p in people], float)
                        r_sl = evs[idx].sum(1) / hrs[idx].sum(1)
                        r_ml = (fp[idx].sum(1) / nc[idx].sum(1)) * (ntr[idx].sum(1) / rech[idx].sum(1))
                        ratio = np.where(r_ml > 0, r_sl / np.where(r_ml > 0, r_ml, 1), np.nan)
                        point = (evs.sum() / hrs.sum()) / (fpr * pace) if fpr > 0 else None
                        ci = [float(v) for v in np.nanpercentile(ratio, [2.5, 97.5])] if np.isfinite(ratio).any() else None
                        blk["sliding_over_marker_locked_ratio"] = {"point": point, "boot_ci95": ci}
                    out_ml[dn][sn][op] = blk
    prim = out_sl["M0"]["S2"]["strict"]["OP-5"]
    lines = {
        "PRIMARY_S2_OP5": prim["verdict_vs_0.95"],
        "S-T5_transfers": bool(out_ml["M0"]["S2"]["OP-5"]["fpr_boot_ci95"][1] <= 0.10),
        "S-T1_transfers": bool(out_ml["M0"]["S2"]["OP-1"]["fpr_boot_ci95"][1] <= 0.03),
        "S-S3_holds_on_S3": out_sl["M0"]["S3"]["strict"]["OP-5"]["verdict_vs_0.95"],
        "S-CAL": out_sl["M0"]["CAL"]["strict"]["OP-5"]["verdict_vs_0.95"],
    }
    thr_summary = {dn: {op: {"median": float(np.median([per[p]["thr"][dn][op] for p in people])),
                             "min": float(min(per[p]["thr"][dn][op] for p in people)), "max": float(max(per[p]["thr"][dn][op] for p in people))}
                        for op in ("OP-5", "OP-1", "OP-tau", "OP-5s", "OP-1s", "OP-par")} for dn in ("M0", "N1")}
    (OUT / "per_person_rates.json").write_text(json.dumps(per_person_out, indent=1), encoding="utf-8")
    (OUT / "thresholds.json").write_text(json.dumps({p: per[p]["thr"] for p in people}, indent=1), encoding="utf-8")
    summary = {
        "label": LABEL, "card": "F5.2.2 (+ F5.2.3 comparison line)",
        "prereg_sha256": fzj["sha256"]["prereg.md"], "frozen_hashes": fzj["sha256"],
        "stretch_counts_output_sha256": fzj["stretch_counts_output"]["sha256"],
        "run_py_sha256": sha256(Path(__file__)), "hash_note": "SHA-256 over working-tree bytes as read from disk",
        "integrity": {"I0": i0, "I1": i1, "I2": i2, "I3": bool(i3), "I4": i4, "I4_pass": i4_pass, "I5a_max_abs_dp": i5a, "I5b": "asserted"},
        "constants": {"window_samples": L, "step_samples": STEP, "pad_samples": PAD, "dead_time_samples": DEAD, "limit_per_h": LIMIT, "n_boot": N_BOOT},
        "lines": lines,
        "threshold_summary": thr_summary,
        "sliding": out_sl, "marker_locked": out_ml,
        "comparison": {"value_per_h": 0.95, "source": "Dubois et al., PoPETs 2020(4):255-276, doi:10.2478/popets-2020-0072",
                       "note": "highest reported case (one device, one dialogue-dense TV show), not an average"},
        "runtime_s": round(time.time() - t0, 1),
    }
    (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1), encoding="utf-8")
    for dn in ("M0", "N1"):
        for sn in SETS:
            for arm, blks in out_sl[dn][sn].items():
                for op, b in blks.items():
                    log(f"[{dn} {sn} {arm} {op}] events {b['events']} / {b['hours']:.3f} h = {b['rate_per_h']:.2f}/h boot {b['boot_ci95'][0]:.2f}-{b['boot_ci95'][1]:.2f} "
                        f"garwood {b['garwood_ci95'][0]:.2f}-{b['garwood_ci95'][1]:.2f} fired {b['fired_window_fraction']:.4f} -> {b['verdict_vs_0.95']}")
            if sn in out_ml[dn]:
                for op, b in out_ml[dn][sn].items():
                    log(f"[{dn} {sn} marker-locked {op}] FPR {b['fpr']:.4f} {b['fpr_boot_ci95']} TPR {b['tpr']:.4f} at-pace {b['implied_per_h_at_pace']:.1f}/h ratio {b.get('sliding_over_marker_locked_ratio')}")
    log(f"lines: {lines}; runtime {summary['runtime_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
