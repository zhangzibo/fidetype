"""F6.2.8 driver: gates in order, EMG-EPN-612 part, then GRABMyo part, then scoring (prereg 2.3-12).

CPU only. Checkpoints in <bci-data>/derived/2026-12-24-firewall-emg-intent/ (person caches, models, scored
sets); a restart reuses every finished step.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-emg-intent/run.py [--part epn|grab|score|all]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402

import numpy as np  # noqa: E402

import ei_data as D  # noqa: E402
import ei_eval as E  # noqa: E402
from ei_common import (ALPHA_R, EPN_ZIP, GROUPS, HERE, OUT, RESULTS, M, gen, json_dumps, log,  # noqa: E402
                       sha256_file)
from ei_core import fit_p, fit_x, window_logloss  # noqa: E402

SCRIPTS = ("ei_common.py", "ei_core.py", "ei_data.py", "ei_eval.py", "ei_grab.py", "ei_score.py", "label_counts.py",
           "run.py")
LAM_GRID = (1e-4, 1e-3, 1e-2, 1e-1)
LAMP_GRID = (0.1, 1.0, 10.0, 100.0)
C_EPN = 8


def stage(name: str, fn, *a, **k):
    p = OUT / f"{name}.pkl"
    if p.exists():
        log(f"reuse {name}")
        return D.load(p)
    t0 = time.time()
    r = fn(*a, **k)
    D.save(p, r)
    log(f"done {name} in {time.time() - t0:.0f} s")
    return r


# ---------------------------------------------------------------- gates

def gate_e0() -> None:
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    want = fz["inputs"]["emg_epn_612_zip"]["sha256"]
    got = sha256_file(EPN_ZIP)
    if got != want:
        raise SystemExit(f"G-E0 fail: {got}")
    for f in ("prereg.md", "power.py", "results/power.json"):
        if sha256_file(HERE / f) != fz["sha256"][f]:
            raise SystemExit(f"G-E0 fail: {f} changed after the freeze")
    log("G-E0 pass: zip SHA-256 equals freeze.json")


def gate_e1() -> dict:
    lc = json.loads((RESULTS / "label_counts.json").read_text(encoding="utf-8"))
    ok = (set(lc["devices"]) == {"Myo Armband"} and set(lc["sampling_rates"]) == {"200"}
          and set(lc["label_names"]) <= {"None", "noGesture", "fist", "waveIn", "waveOut", "open", "pinch"}
          and lc["blocks"]["trainingJSON/testingSamples"]["people_with_unlabelled"] == 0
          and set(lc["value_types"]) == {"int"})
    if not ok:
        raise SystemExit("G-E1 fail")
    per = json.loads((OUT / "label_counts.json").read_text(encoding="utf-8"))
    log(f"G-E1 pass: Myo, 200 Hz, int values, 6 class names, training block B labelled; "
        f"unreadable members {len(per['unreadable'])} (deviation D1)")
    return per


# ---------------------------------------------------------------- splits (prereg 3.1)

def full(per: dict, key: str, blocks: tuple[str, ...]) -> bool:
    from ei_common import EPN_CLASSES
    return all(per["per"][key][b]["labels"].get(c, 0) >= 25 for b in blocks for c in EPN_CLASSES)


def epn_splits(per: dict) -> dict:
    perm = gen("split_epn").permutation(306) + 1
    elig = [int(u) for u in perm if full(per, f"trainingJSON/{u}", ("trainingSamples", "testingSamples"))]
    R, K = elig[:80], elig[80:130]
    T = [int(u) for u in perm if u not in R + K and per["per"][f"trainingJSON/{u}"]["trainingSamples"]["n"] > 0]
    Q = [u for u in range(1, 307) if full(per, f"testingJSON/{u}", ("trainingSamples",))]
    menus = {}
    for role, people in (("r", R), ("k", K), ("q", Q)):
        for u in people:
            menus[f"{role}{u}"] = np.sort(gen(f"gestures_{role}", M, (u,)).choice(5, 4, replace=False))
    return dict(R=R, K=K, T=T, Q=Q, menus=menus)


def build_epn_cache(sp: dict) -> None:
    zf = zipfile.ZipFile(EPN_ZIP)
    todo = ([("trainingJSON", u, (0, 1), False) for u in sp["T"]]
            + [("trainingJSON", u, (0, 1), True) for u in sp["R"] + sp["K"]]
            + [("testingJSON", u, (0,), True) for u in sp["Q"]])
    t0 = time.time()
    for n, (g, u, blocks, keep) in enumerate(todo):
        p = D.cache_path("epn", f"{g}_{u}")
        if p.exists():
            continue
        D.save(p, D.epn_person(zf, g, u, blocks, keep))
        if n % 50 == 0:
            log(f"epn cache {n}/{len(todo)} ({time.time() - t0:.0f} s)")
    log(f"epn cache complete: {len(todo)} people")


def person(g: str, u: int) -> dict:
    return D.load(D.cache_path("epn", f"{g}_{u}"))


def rest_baseline(rec: dict) -> tuple[np.ndarray, np.ndarray]:
    idx = E.rest_order(rec, 0)[:2]
    return E.baseline_of(rec, idx, C_EPN), idx


# ---------------------------------------------------------------- X fit (prereg 4.2)

def training_set(sp: dict, null: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    Xs, ys, gs = [], [], []
    for u in sp["T"]:
        rec = person("trainingJSON", u)
        logb, _ = rest_baseline(rec)
        trials = np.where(rec["label"] >= 0)[0]
        labels = None
        if null:
            labels = gen("null_labels", M, (u,)).permutation(rec["label"][trials])
        X, y = E.train_windows(rec, logb, trials, D.EPN_DEV.step, gen("train_sub", M, (u,)), 6, labels)
        Xs.append(X)
        ys.append(y)
        gs.append(np.full(len(y), u))
    return np.vstack(Xs), np.concatenate(ys), np.concatenate(gs)


def fit_epn_x(sp: dict, null: bool = False) -> dict:
    X, y, g = training_set(sp, null)
    log(f"training windows {len(y)} ({'null' if null else 'X'})")
    if null:
        lam = stage("model_x", fit_epn_x, sp)["lam"]
        return dict(model=fit_x(X, y, 6, lam), lam=lam, n_windows=int(len(y)))
    people = np.array(sp["T"])
    fold = gen("cv_folds").permutation(len(people)) % 4
    fmap = dict(zip(people, fold))
    fg = np.array([fmap[v] for v in g])
    cv = {}
    for lam in LAM_GRID:
        ll = []
        for f in range(4):
            m = fit_x(X[fg != f], y[fg != f], 6, lam)
            ll.append(window_logloss(m, X[fg == f], y[fg == f]))
        cv[str(lam)] = float(np.mean(ll))
        log(f"cv lam {lam}: {cv[str(lam)]:.4f}")
    best = min(cv.values())
    lam = max(float(k) for k, v in cv.items() if v == best)
    return dict(model=fit_x(X, y, 6, lam), lam=lam, cv=cv, n_windows=int(len(y)))


# ---------------------------------------------------------------- scoring sets

def score_role(model, sp: dict, role: str, null_tag: str = "") -> dict:
    """K: block A minus baseline + block B; R: block A minus baseline (cal) and block B (test);
    Q: block A minus baseline (test). Returns per-person scored dicts."""
    out = {}
    g = "testingJSON" if role == "Q" else "trainingJSON"
    for u in sp[role]:
        rec = person(g, u)
        logb, bidx = rest_baseline(rec)
        trials = np.array([i for i in range(len(rec["label"])) if i not in set(bidx.tolist())])
        sc = E.score(model, rec, logb, trials, D.EPN_DEV.step)
        sc["blk"] = rec["blk"][trials]
        sc["rank"] = rec["rank"][trials]
        sc["logb"] = logb
        out[u] = sc
    return out


def epn_calibrate(scK: dict, sp: dict, sel_blk=None, alpha: float = ALPHA_R) -> dict:
    scs, menus = [], []
    for u, sc in scK.items():
        s = sc if sel_blk is None else subset(sc, sc["blk"] == sel_blk)
        scs.append(s)
        menus.append(sp["menus"][f"k{u}"])
    return E.calibrate(scs, menus, alpha)


def subset(sc: dict, mask: np.ndarray) -> dict:
    out = {}
    for k, v in sc.items():
        out[k] = v[mask] if isinstance(v, np.ndarray) and v.shape[:1] == mask.shape else v
    return out


def stats_role(scs: dict, sp: dict, role: str, op: dict, mask_fn=None, full_menu: bool = False) -> dict:
    st = []
    for u, sc in scs.items():
        menu = np.arange(5) if full_menu else sp["menus"][f"{role.lower()}{u}"]
        mask = None if mask_fn is None else mask_fn(sc)
        st.append(E.person_stats(sc, menu, op, mask))
    return E.stack(st)


# ---------------------------------------------------------------- P (prereg 4.4)

def class_rank(sc: dict) -> np.ndarray:
    """Rank of each trial among the trials of its class within its block (sample-key order)."""
    r = np.zeros(len(sc["label"]), int)
    for b in np.unique(sc["blk"]):
        for c in np.unique(sc["label"]):
            m = np.where((sc["blk"] == b) & (sc["label"] == c))[0]
            r[m[np.argsort(sc["rank"][m], kind="stable")]] = np.arange(len(m))
    return r


def p_models(mx, sp: dict, role: str, scX: dict, lam_p: float, cal_fn) -> dict:
    g = "testingJSON" if role == "Q" else "trainingJSON"
    out = {}
    for u, sc in scX.items():
        rec = person(g, u)
        sel = cal_fn(sc)
        Xw, yw = E.p_windows(rec, sc, sc["logb"], sel, D.EPN_DEV.step)
        mp = fit_p(mx, Xw, yw, lam_p)
        test = sc["trials"][~sel]
        s2 = E.score(mp, rec, sc["logb"], test, D.EPN_DEV.step)
        s2["blk"], s2["rank"], s2["logb"] = rec["blk"][test], rec["rank"][test], sc["logb"]
        s2["test_mask_in_x"] = ~sel
        out[u] = s2
    return out


def k_cal_fn(sc):
    return sc["blk"] == 0


def q_cal_fn(sc):
    cr = class_rank(sc)
    # rest: baseline trials are removed, so rest rank 0 here = rest trial 3 of block A
    return np.where(sc["label"] == 0, cr <= 10, cr < 12)


def choose_lam_p(mx, sp: dict, scK: dict) -> dict:
    res = {}
    for lp in LAMP_GRID:
        pm = p_models(mx, sp, "K", scK, lp, k_cal_fn)
        res[str(lp)] = float(np.mean(np.concatenate([E.trial_nll(s) for s in pm.values()])))
        log(f"lam_p {lp}: block-B trial NLL {res[str(lp)]:.4f}")
    best = min(res.values())
    return dict(lam_p=min(float(k) for k, v in res.items() if v == best), nll=res)


# ---------------------------------------------------------------- no-signal set (prereg 7.4)

NS_KINDS = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NSr")


def ns_transform(kind: str, x: np.ndarray, b_lin: np.ndarray, rng: np.random.Generator, rail: float) -> np.ndarray:
    if kind == "NS1":
        return np.zeros_like(x)
    if kind == "NS2":
        return np.full_like(x, np.nan)
    if kind == "NS3":
        return np.sign(x) * rail
    if kind in ("NS4", "NS5", "NS6"):
        k = {"NS4": 1.0, "NS5": 3.0, "NS6": 10.0}[kind]
        return rng.normal(0.0, 1.0, x.shape) * (k * b_lin)[:, None]
    if kind == "NS7":
        return np.stack([rng.permutation(ch) for ch in x])
    if kind == "NSr":
        y = x.copy()
        c = int(rng.integers(x.shape[0]))
        y[c] = np.sign(x[c]) * rail
        return y
    raise ValueError(kind)


def no_signal(model, sp: dict, op: dict, scQ: dict) -> dict:
    from ei_common import BLOCKS, epn_load, epn_trials
    from ei_core import block_stats, decide, q_flag, restrict, shifted, softmax_T, span_stats, window_features
    zf = zipfile.ZipFile(EPN_ZIP)
    res = {k: dict(n=0, calls=0, flags=[0, 0, 0, 0, 0], gated_rest=0) for k in NS_KINDS}
    dev = D.EPN_DEV
    for n_u, u in enumerate(sp["Q"]):
        d = epn_load(zf, "testingJSON", u)
        sc = scQ[u]
        logb = sc["logb"]
        b_lin = np.exp(logb)
        menu = sp["menus"][f"q{u}"]
        test_ranks = set(sc["rank"][sc["blk"] == 0].tolist())
        trials = [(r, lab, x) for r, _k, lab, x, _gt in epn_trials(d, BLOCKS[0]) if r in test_ranks]
        for ki, kind in enumerate(NS_KINDS):
            rng = gen("nosignal", M, (ki, u))
            for r, lab, x in trials:
                if kind == "NS7" and lab == "noGesture":
                    continue
                xt = ns_transform(kind, x, b_lin, rng, dev.rail)
                bs = block_stats(xt, dev)
                if bs is None:
                    q = 4
                    called = False
                else:
                    F = shifted(window_features(bs, dev.step), logb)
                    z, lo = decide(model.predict_log_proba(F))
                    q = q_flag(*span_stats(bs, lo, dev.step, logb), op["z_hi"])
                    p = restrict(softmax_T(z[None], op["T"]), menu)[0]
                    called = q == 0 and (1 - p[0]) > op["tau"]
                    if q == 0 and not called:
                        res[kind]["gated_rest"] += 1
                res[kind]["n"] += 1
                res[kind]["calls"] += int(called)
                res[kind]["flags"][q] += 1
        if n_u % 50 == 0:
            log(f"no-signal set {n_u}/{len(sp['Q'])}")
    return res


# ---------------------------------------------------------------- EPN part

def epn_part() -> dict:
    gate_e0()
    per = gate_e1()
    sp = stage("splits_epn", epn_splits, per)
    log(f"splits: R {len(sp['R'])}, K {len(sp['K'])}, T {len(sp['T'])}, Q {len(sp['Q'])}")
    build_epn_cache(sp)
    X = stage("model_x", fit_epn_x, sp)
    mx = X["model"]
    scK = stage("scored_x_K", score_role, mx, sp, "K")
    opX = stage("op_x", epn_calibrate, scK, sp)
    log(f"op X: T {opX['T']:.3f}, tau {opX['tau']:.4f} ({opX['exceed']} of {opX['n_rest']} above), "
        f"z_hi {opX['z_hi']:.4f}")
    (RESULTS / "operating_points.json").write_bytes(json_dumps(dict(epn_x=opX)))
    log(f"operating_points.json sha256 {sha256_file(RESULTS / 'operating_points.json')} (before any Q/R score)")
    scQ = stage("scored_x_Q", score_role, mx, sp, "Q")
    scR = stage("scored_x_R", score_role, mx, sp, "R")
    Nm = stage("model_null", fit_epn_x, sp, True)
    scKn = stage("scored_null_K", score_role, Nm["model"], sp, "K")
    opN = stage("op_null", epn_calibrate, scKn, sp)
    scQn = stage("scored_null_Q", score_role, Nm["model"], sp, "Q")
    lp = stage("lam_p", choose_lam_p, mx, sp, scK)
    pK = stage("scored_p_K", p_models, mx, sp, "K", scK, lp["lam_p"], k_cal_fn)
    opP = stage("op_p", lambda: E.calibrate(list(pK.values()), [sp["menus"][f"k{u}"] for u in pK], ALPHA_R))
    pQ = stage("scored_p_Q", p_models, mx, sp, "Q", scQ, lp["lam_p"], q_cal_fn)
    pR = stage("scored_p_R", p_models, mx, sp, "R", scR, lp["lam_p"], k_cal_fn)
    ops_sens = stage("op_x_sens", lambda: {str(a): epn_calibrate(scK, sp, alpha=a) for a in (0.02, 0.05)})
    ns = stage("no_signal", no_signal, mx, sp, opX, scQ)
    ops = dict(epn_x=opX, epn_null=opN, epn_p=opP, epn_x_alpha=ops_sens, lam_x=X["lam"], lam_cv=X.get("cv"),
               lam_p=lp)
    # the X file logged before any Q/R score stays unchanged; all operating points go to a second file
    (RESULTS / "operating_points_all.json").write_bytes(json_dumps(ops))
    return dict(sp=sp, opX=opX, opN=opN, opP=opP, ops_sens=ops_sens, scQ=scQ, scR=scR, scQn=scQn, pQ=pQ, pR=pR,
                ns=ns, X=X, lp=lp)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="all", choices=["epn", "grab", "score", "all"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "run.pid").write_text(str(os.getpid()))
    for f in SCRIPTS:
        log(f"script sha256 {f} {sha256_file(HERE / f)}")
    log(f"start part={a.part} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    if a.part in ("epn", "all"):
        epn_part()
    if a.part in ("grab", "all"):
        import ei_grab
        ei_grab.grab_part(wait=a.part == "all")
    if a.part in ("score", "all"):
        import ei_score
        ei_score.score_all()
    log("finished")


if __name__ == "__main__":
    main()
