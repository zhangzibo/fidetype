"""F6.2.8 GRABMyo part: gates G-G0, G-G1, splits, cache, X_G, calibration on Kg, Rg day 1 / day 29 (prereg 3.2, 8)."""
from __future__ import annotations

import hashlib
import json
import time
import zipfile

import numpy as np

import ei_data as D
import ei_eval as E
from ei_common import ALPHA_R, GRAB_LOG, GRAB_ZIP, HERE, M, gen, json_dumps, log, sha256_file
from ei_core import fit_p, fit_x, window_logloss

LAM_GRID = (1e-4, 1e-3, 1e-2, 1e-1)
LAMP_GRID = (0.1, 1.0, 10.0, 100.0)
NCLS = 7


def wait_download(poll_s: int = 60, limit_s: int = 6 * 3600) -> None:
    t0 = time.time()
    while True:
        txt = GRAB_LOG.read_text(encoding="utf-8", errors="replace") if GRAB_LOG.exists() else ""
        lines = [ln for ln in txt.splitlines() if ln.startswith("grab done")]
        if lines:
            code = lines[-1].split()[-1]
            if code != "0":
                raise SystemExit(f"GRABMyo download ended with code {code}: stop")
            return
        if time.time() - t0 > limit_s:
            raise SystemExit("GRABMyo download did not finish in time")
        time.sleep(poll_s)


def gate_g0() -> dict:
    zsha = sha256_file(GRAB_ZIP)
    zf = zipfile.ZipFile(GRAB_ZIP)
    sums = zf.read(D.GRAB_ROOT + "SHA256SUMS.txt").decode("utf-8").splitlines()
    bad, n = [], 0
    for ln in sums:
        if not ln.strip():
            continue
        h, name = ln.split(None, 1)
        if name == "SHA256SUMS.txt":
            continue
        n += 1
        if hashlib.sha256(zf.read(D.GRAB_ROOT + name)).hexdigest() != h:
            bad.append(name)
    if bad:
        raise SystemExit(f"G-G0 fail: {len(bad)} members differ from SHA256SUMS.txt")
    log(f"G-G0 pass: zip SHA-256 {zsha}; {n} members equal SHA256SUMS.txt")
    return dict(zip_sha256=zsha, zip_bytes=GRAB_ZIP.stat().st_size, members_checked=n)


def gate_g1() -> dict:
    zf = zipfile.ZipFile(GRAB_ZIP)
    ok_people, descs, problems = [], None, 0
    for pt in range(1, 44):
        good = True
        for s in (1, 2, 3):
            for g in range(1, 18):
                for t in range(1, 8):
                    try:
                        h = D.parse_hea(zf.read(D.grab_base(s, pt, g, t) + ".hea").decode("utf-8"))
                    except KeyError:
                        good = False
                        continue
                    d = tuple(x["desc"] for x in h["sigs"])
                    descs = descs or d
                    if (h["nsig"], h["fs"], h["nsamp"]) != (32, 2048.0, 10240) or d != descs:
                        good = False
        problems += not good
        if good:
            ok_people.append(pt)
    channels = np.array([i for i, d in enumerate(descs) if not d.startswith("U")])
    unused = [d for d in descs if d.startswith("U")]
    log(f"G-G1 pass: {len(ok_people)} of 43 participants complete (32 ch, 2048 Hz, 10,240 samples); "
        f"unused channels by header name {unused}; {len(channels)} channels kept")
    return dict(people=ok_people, channels=channels, unused=unused, kept=[descs[i] for i in channels],
                n_incomplete=problems)


def splits(g1: dict) -> dict:
    perm = gen("split_grab").permutation(43) + 1
    elig = [int(p) for p in perm if int(p) in set(g1["people"])]
    Rg, Kg, Tg = elig[:16], elig[16:25], elig[25:]
    menus = {}
    for role, ppl in (("rg", Rg), ("kg", Kg)):
        for p in ppl:
            menus[f"{role}{p}"] = np.sort(gen(f"gestures_{role}", M, (p,)).choice(6, 4, replace=False))
    return dict(R=Rg, K=Kg, T=Tg, menus=menus)


def build_cache(sp: dict, g1: dict, dev) -> None:
    zf = zipfile.ZipFile(GRAB_ZIP)
    todo = [(p, (1, 2), False) for p in sp["T"]] + [(p, (1, 2), True) for p in sp["K"]] + \
           [(p, (1, 3), True) for p in sp["R"]]
    for n, (p, sess, keep) in enumerate(todo):
        path = D.cache_path("grab", f"p{p}")
        if path.exists():
            continue
        D.save(path, D.grab_person(zf, p, sess, keep, g1["channels"], dev))
        log(f"grab cache {n + 1}/{len(todo)}")


def person(p: int) -> dict:
    return D.load(D.cache_path("grab", f"p{p}"))


def base_idx(rec: dict, session0: int) -> np.ndarray:
    return E.rest_order(rec, session0)[:2]


def fit_xg(sp: dict, C: int, dev) -> dict:
    Xs, ys, gs = [], [], []
    for p in sp["T"]:
        rec = person(p)
        for s0 in (0, 1):
            logb = E.baseline_of(rec, base_idx(rec, s0), C)
            trials = np.where(rec["blk"] == s0)[0]
            X, y = E.train_windows(rec, logb, trials, dev.step, gen("train_sub_grab", M, (p, s0)), NCLS)
            Xs.append(X)
            ys.append(y)
            gs.append(np.full(len(y), p))
    X, y, g = np.vstack(Xs), np.concatenate(ys), np.concatenate(gs)
    people = np.array(sp["T"])
    fold = gen("cv_folds_grab").permutation(len(people)) % 4
    fmap = dict(zip(people, fold))
    fg = np.array([fmap[v] for v in g])
    cv = {}
    for lam in LAM_GRID:
        cv[str(lam)] = float(np.mean([window_logloss(fit_x(X[fg != f], y[fg != f], NCLS, lam), X[fg == f], y[fg == f])
                                      for f in range(4)]))
        log(f"grab cv lam {lam}: {cv[str(lam)]:.4f}")
    best = min(cv.values())
    lam = max(float(k) for k, v in cv.items() if v == best)
    return dict(model=fit_x(X, y, NCLS, lam), lam=lam, cv=cv, n_windows=int(len(y)))


def score_k(model, sp: dict, C: int, dev) -> dict:
    out = {}
    for p in sp["K"]:
        rec = person(p)
        bi = base_idx(rec, 0)
        logb = E.baseline_of(rec, bi, C)
        trials = np.where((rec["blk"] == 1) | ((rec["blk"] == 0) & (rec["rank"] >= 2)))[0]
        sc = E.score(model, rec, logb, trials, dev.step)
        sc["blk"], sc["rank"], sc["logb"] = rec["blk"][trials], rec["rank"][trials], logb
        out[p] = sc
    return out


def score_r(model, sp: dict, C: int, dev) -> dict:
    """Per Rg person: day1 (s1 runs 3-7), day29 (s3 all runs, day-1 baseline), rebase (s3 runs 3-7,
    s3 baseline)."""
    out = {}
    for p in sp["R"]:
        rec = person(p)
        b1 = base_idx(rec, 0)
        b3 = base_idx(rec, 2)
        lb1 = E.baseline_of(rec, b1, C)
        lb3 = E.baseline_of(rec, b3, C)
        d1 = np.where((rec["blk"] == 0) & (rec["rank"] >= 2))[0]
        d29 = np.where(rec["blk"] == 2)[0]
        rb = np.where((rec["blk"] == 2) & (rec["rank"] >= 2))[0]
        res = {}
        for name, tr, lb in (("day1", d1, lb1), ("day29", d29, lb1), ("rebase", rb, lb3)):
            sc = E.score(model, rec, lb, tr, dev.step)
            sc["blk"], sc["rank"], sc["logb"] = rec["blk"][tr], rec["rank"][tr], lb
            res[name] = sc
        out[p] = res
    return out


def p_models_g(mx, sp: dict, role: str, scX: dict, lam_p: float, dev) -> dict:
    """K: cal s1 runs 3-7, test s2. R: cal day1 (s1 runs 3-7), test day29 (day-1 baseline)."""
    out = {}
    for p in sp[role]:
        rec = person(p)
        if role == "K":
            sc = scX[p]
            sel = sc["blk"] == 0
            Xw, yw = E.p_windows(rec, sc, sc["logb"], sel, dev.step)
            mp = fit_p(mx, Xw, yw, lam_p)
            test = sc["trials"][~sel]
            lb = sc["logb"]
        else:
            sc = scX[p]["day1"]
            Xw, yw = E.p_windows(rec, sc, sc["logb"], np.ones(len(sc["label"]), bool), dev.step)
            mp = fit_p(mx, Xw, yw, lam_p)
            test = scX[p]["day29"]["trials"]
            lb = sc["logb"]
        s2 = E.score(mp, rec, lb, test, dev.step)
        s2["blk"], s2["rank"], s2["logb"] = rec["blk"][test], rec["rank"][test], lb
        out[p] = s2
    return out


def grab_part(wait: bool = True) -> dict:
    from run import stage
    if wait:
        wait_download()
    g0 = stage("grab_g0", gate_g0)
    fz_path = HERE / "freeze.json"
    fz = json.loads(fz_path.read_text(encoding="utf-8"))
    if fz["inputs"]["grabmyo_zip"].get("sha256") != g0["zip_sha256"]:
        fz["inputs"]["grabmyo_zip"].update(sha256=g0["zip_sha256"], bytes=g0["zip_bytes"],
                                           status="hashed by gate G-G0 before any signal read (record)",
                                           members_checked_vs_SHA256SUMS=g0["members_checked"])
        fz_path.write_text(json.dumps(fz, indent=1) + "\n", encoding="utf-8", newline="\n")
    g1 = stage("grab_g1", gate_g1)
    dev = D.grab_device(2048.0)
    C = len(g1["channels"])
    sp = stage("splits_grab", splits, g1)
    log(f"grab splits: Rg {len(sp['R'])}, Kg {len(sp['K'])}, Tg {len(sp['T'])}")
    build_cache(sp, g1, dev)
    XG = stage("model_xg", fit_xg, sp, C, dev)
    scK = stage("scored_xg_K", score_k, XG["model"], sp, C, dev)
    menusK = [sp["menus"][f"kg{p}"] for p in scK]
    opG = stage("op_xg", lambda: E.calibrate(list(scK.values()), menusK, ALPHA_R))
    log(f"op X_G: T {opG['T']:.3f}, tau {opG['tau']:.4f} ({opG['exceed']} of {opG['n_rest']}), z_hi {opG['z_hi']:.4f}")
    opp = HERE / "results" / "operating_points_grab.json"
    opp.write_bytes(json_dumps(dict(grab_x=opG, grab_lam_x=XG["lam"])))
    log(f"operating_points_grab.json sha256 {sha256_file(opp)} (before any Rg score)")
    scR = stage("scored_xg_R", score_r, XG["model"], sp, C, dev)

    def lamp():
        res = {}
        for lp in LAMP_GRID:
            pm = p_models_g(XG["model"], sp, "K", scK, lp, dev)
            res[str(lp)] = float(np.mean(np.concatenate([E.trial_nll(s) for s in pm.values()])))
        best = min(res.values())
        return dict(lam_p=min(float(k) for k, v in res.items() if v == best), nll=res)
    lpG = stage("lam_p_grab", lamp)
    pK = stage("scored_pg_K", p_models_g, XG["model"], sp, "K", scK, lpG["lam_p"], dev)
    opPG = stage("op_pg", lambda: E.calibrate(list(pK.values()), menusK, ALPHA_R))
    pR = stage("scored_pg_R", p_models_g, XG["model"], sp, "R", scR, lpG["lam_p"], dev)
    opp.write_bytes(json_dumps(dict(grab_x=opG, grab_p=opPG, grab_lam_x=XG["lam"], grab_lam_cv=XG["cv"],
                                    grab_lam_p=lpG)))
    return dict(g0=g0, g1=g1, sp=sp, opG=opG, scR=scR, pR=pR, opPG=opPG)

