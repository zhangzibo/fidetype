"""F7.2.12 fits on the reused GRABMyo people (prereg 3, gate G-R5). Our own code, Apache-2.0.

One read pass over GRABMyo Tg and Kg (sessions 1-2, from inside the zip) gives the F6.2.8 block statistics and
window features of every variant:
  x28      28 channels (F1-F16, W1-W12), 2,048 Hz: the G-R5 reproduction of X_G, its Kg T, the F6.2.10 gate and
           the F6.2.12 GRABMyo floors and e_min
  w2048, w512, w204.8   12 wrist channels W1-W12 at 2,048 Hz and decimated by 4 and 10: the stack of this card
The F6.2.8 / F6.2.10 / F6.2.11 functions are used unchanged (ei_eval, ei_core, eg_feat, ns_feat, ns_score). The
loops that call them are re-written here only because the earlier loops read their own caches; each line below
names the earlier function it follows.

A second read pass gives the span features (rail, plausibility, g1-g8) at the span that each model picks. A trial
is read once per pass; every variant and every scored set of that trial use the same read.
"""
from __future__ import annotations

import json
import time
import zipfile

import numpy as np

import fe_common as C
import fe_core as K

ALL28 = tuple(f"F{i}" for i in range(1, 17)) + K.WRIST
ROLE_SESS = (1, 2)            # Tg and Kg sessions read (F6.2.10 eg_grab.person: T and K read sessions 1-2)


def variants(rates=tuple(K.RATES)) -> dict:
    v = {"x28": C.Variant(ALL28, "2048")}
    for r in rates:
        v[f"w{r}"] = C.Variant(K.WRIST, r)
    return v


def old628(name: str):
    """An F6.2.8 stage file, read only, SHA-256 equal to its pin in the F6.2.10 freeze."""
    fz = json.loads((C.F610_DIR / "freeze.json").read_text(encoding="utf-8"))["f628_stage_files"]["sha256"]
    p = C.DATA / "derived" / "2026-12-24-firewall-emg-intent" / name
    if name not in fz or C.sha256_file(p) != fz[name]:
        raise SystemExit(f"{name}: not pinned or SHA-256 differs from the F6.2.10 freeze")
    return C.load(p)


def frozen_grab_ops() -> dict:
    """The F6.2.12 GRABMyo operating point (F6.2.11 results/operating_points_grab.json, pinned in freeze.json)."""
    p = C.F611_DIR / "results" / "operating_points_grab.json"
    rel = "../2026-12-25-firewall-emg-nosignal/results/operating_points_grab.json"
    if C.sha256_file(p) != C.freeze()["sha256"][rel]:
        raise SystemExit("operating_points_grab.json differs from its pin")
    return json.loads(p.read_text(encoding="utf-8"))


def sig(r: np.ndarray, g: np.ndarray, b: np.ndarray, V) -> tuple[np.ndarray, np.ndarray]:
    """(physical, raw) of one variant: rows by channel name, decimated raw, physical = (raw - baseline) / gain."""
    rr = K.decimate(r, V.q)
    return (rr - b[:, None]) / g[:, None], rr


def rows_of(names_from: tuple, names_to: tuple) -> np.ndarray:
    return np.array([names_from.index(n) for n in names_to])


# ---------------------------------------------------------------- pass 1: block statistics and features

def pass1_person(zf, p: int, base_fn, vs: dict, names=ALL28, sessions=ROLE_SESS) -> dict:
    """ei_data.grab_person (keep_bs) per variant. Returns {variant: rec}."""
    recs = {k: dict(feats=[], bs=[], label=[], blk=[], rank=[], gt=[], n=[]) for k in vs}
    idx = {k: rows_of(names, V.names) for k, V in vs.items()}
    for s, g, t in K.records(sessions):
        x, r, gn, bb = K.read_record(zf, base_fn(s, p, g, t), names)
        for k, V in vs.items():
            i = idx[k]
            xx, rr = sig(r[i], gn[i], bb[i], V)
            bs = C.Earlier.CORE.block_stats(xx, V.dev, sat_src=np.abs(rr))
            rc = recs[k]
            rc["feats"].append(None if bs is None else C.Earlier.CORE.window_features(bs, V.dev.step))
            rc["bs"].append(bs)
            rc["label"].append(K.label_of(g))
            rc["blk"].append(s - 1)
            rc["rank"].append(t - 1)
            lo, hi = V.dev.gt_window_s
            rc["gt"].append((int(lo * V.fs) + 1, int(hi * V.fs)))
            rc["n"].append(xx.shape[1])
    for rc in recs.values():
        for f in ("label", "blk", "rank", "n"):
            rc[f] = np.array(rc[f], dtype=np.int64)
        rc["gt"] = np.array(rc["gt"], dtype=np.int64).reshape(-1, 2)
    return recs


def baseline(rec: dict, s0: int, C_: int) -> np.ndarray:
    """ei_grab.base_idx + ei_eval.baseline_of: rest runs 1-2 of session s0."""
    E = C.Earlier.E
    return E.baseline_of(rec, E.rest_order(rec, s0)[:2], C_)


# ---------------------------------------------------------------- X, Kg scoring, lambda_p, P on Kg

def fit_x(recsT: dict, people, V, sub_purpose: str, cv_purpose: str, master: int, lam_grid) -> dict:
    """ei_grab.fit_xg with the seed purposes and master as arguments (G-R5: the F6.2.8 ones; X_w: prereg 2)."""
    E, CORE, EG = C.Earlier.E, C.Earlier.CORE, C.Earlier.EG
    Xs, ys, gs = [], [], []
    for p in people:
        rec = recsT[p]
        for s0 in (0, 1):
            logb = baseline(rec, s0, V.C)
            trials = np.where(rec["blk"] == s0)[0]
            X, y = E.train_windows(rec, logb, trials, V.dev.step, K.gen(sub_purpose, master, (p, s0)), EG.NCLS)
            Xs.append(X)
            ys.append(y)
            gs.append(np.full(len(y), p))
    X, y, g = np.vstack(Xs), np.concatenate(ys), np.concatenate(gs)
    ppl = np.array(people)
    fold = K.gen(cv_purpose, master).permutation(len(ppl)) % 4
    fmap = dict(zip(ppl, fold))
    fg = np.array([fmap[v] for v in g])
    cv = {}
    for lam in lam_grid:
        cv[str(lam)] = float(np.mean([CORE.window_logloss(CORE.fit_x(X[fg != f], y[fg != f], EG.NCLS, lam),
                                                          X[fg == f], y[fg == f]) for f in range(4)]))
        C.log(f"fit X {V.rate} Hz, {V.C} channels: cv lam {lam}: {cv[str(lam)]:.4f}")
    best = min(cv.values())
    lam = max(float(k) for k, v in cv.items() if v == best)
    return dict(model=CORE.fit_x(X, y, EG.NCLS, lam), lam=lam, cv=cv, n_windows=int(len(y)))


def score_k(model, recsK: dict, people, V) -> dict:
    """ei_grab.score_k: Kg session 1 runs 3-7 and session 2, session-1 baseline."""
    E = C.Earlier.E
    out = {}
    for p in people:
        rec = recsK[p]
        logb = baseline(rec, 0, V.C)
        trials = np.where((rec["blk"] == 1) | ((rec["blk"] == 0) & (rec["rank"] >= 2)))[0]
        sc = E.score(model, rec, logb, trials, V.dev.step)
        sc["blk"], sc["rank"], sc["logb"] = rec["blk"][trials], rec["rank"][trials], logb
        out[p] = sc
    return out


def p_models_k(mx, recsK: dict, scK: dict, lam_p: float, V) -> tuple[dict, dict]:
    """ei_grab.p_models_g, role K: P fit on Kg session 1 runs 3-7, scored on Kg session 2."""
    E, CORE = C.Earlier.E, C.Earlier.CORE
    out, models = {}, {}
    for p, sc in scK.items():
        rec = recsK[p]
        sel = sc["blk"] == 0
        Xw, yw = E.p_windows(rec, sc, sc["logb"], sel, V.dev.step)
        mp = CORE.fit_p(mx, Xw, yw, lam_p)
        test = sc["trials"][~sel]
        s2 = E.score(mp, rec, sc["logb"], test, V.dev.step)
        s2["blk"], s2["rank"], s2["logb"] = rec["blk"][test], rec["rank"][test], sc["logb"]
        out[p], models[p] = s2, mp
    return out, models


def p_models_k_swap(mx, recsK: dict, scK: dict, lam_p: float, V) -> dict:
    """Amendment A1, swap fold: P fit on Kg session 2, scored on Kg session 1 runs 3-7. With p_models_k (fit on
    session 1 runs 3-7, scored on session 2) every Kg trial of the frozen X_G tau set is scored by a P model that did
    not see it (two-fold cross-fit), as the X_G precedent scored Kg with a model fit without Kg."""
    E, CORE = C.Earlier.E, C.Earlier.CORE
    out = {}
    for p, sc in scK.items():
        rec = recsK[p]
        sel = sc["blk"] == 1
        Xw, yw = E.p_windows(rec, sc, sc["logb"], sel, V.dev.step)
        mp = CORE.fit_p(mx, Xw, yw, lam_p)
        test = sc["trials"][~sel]
        s1 = E.score(mp, rec, sc["logb"], test, V.dev.step)
        s1["blk"], s1["rank"], s1["logb"] = rec["blk"][test], rec["rank"][test], sc["logb"]
        out[p] = s1
    return out


def lam_p_select(mx, recsK, scK, V, grid) -> dict:
    """ei_grab.grab_part lamp(): trial NLL on Kg session 2; ties go to the smaller lambda_p."""
    E = C.Earlier.E
    res = {}
    for lp in grid:
        pm, _m = p_models_k(mx, recsK, scK, lp, V)
        res[str(lp)] = float(np.mean(np.concatenate([E.trial_nll(s) for s in pm.values()])))
        C.log(f"lambda_p {V.rate} Hz: {lp}: trial NLL {res[str(lp)]:.4f}")
    best = min(res.values())
    return dict(lam_p=min(float(k) for k, v in res.items() if v == best), nll=res)


# ---------------------------------------------------------------- pass 2: span features at the picked span

def span_pass(zf, p: int, base_fn, vs: dict, jobs: dict, spec_T: dict | None, names=ALL28,
              sessions=ROLE_SESS) -> dict:
    """jobs[(variant, set)] = scored set (trials index the person's records in pass-1 order). For every non-missing
    trial: rf (eg_feat.rail_span), pf (eg_feat.plaus_features on the device-filtered signal), gf (ns_feat.g_features
    on the physical signal), as eg_grab.set_feats and ns_grab.gf_of. spec_T[variant] = T_X: also the Tg spectrum
    sum of the active-like spans and the rail segments of every record (eg_grab.person, role T)."""
    E = C.Earlier
    recs = K.records(sessions)
    need = {}
    for (k, nm), sc in jobs.items():
        for j, i in enumerate(sc["trials"]):
            if not sc["miss"][j]:
                need.setdefault(int(i), []).append((k, nm, j))
    out = {key: dict(rf=np.zeros((len(sc["trials"]), 3)), pf=np.zeros((len(sc["trials"]), 7)),
                     gf=np.zeros((len(sc["trials"]), E.N.N_G))) for key, sc in jobs.items()}
    segs = {k: [] for k in (spec_T or {})}
    spec = {k: [np.zeros(vs[k].gdev.span // 2 + 1), 0] for k in (spec_T or {})}
    idx = {k: rows_of(names, V.names) for k, V in vs.items()}
    for i, (s, g, t) in enumerate(recs):
        if i not in need and not spec_T:
            continue
        x, r, gn, bb = K.read_record(zf, base_fn(s, p, g, t), names)
        cache = {}

        def get(k):
            if k not in cache:
                cache[k] = list(sig(r[idx[k]], gn[idx[k]], bb[idx[k]], vs[k])) + [None]
            return cache[k]
        for k in segs:
            segs[k].append(E.F10.rail_segments(get(k)[1], vs[k].gdev))
        for k, nm, j in need.get(i, []):
            V = vs[k]
            c = get(k)
            if c[2] is None:
                c[2] = E.F10.filtered(c[0], V.dev.sos, V.dev.step)
            xx, rr, y = c
            sc = jobs[(k, nm)]
            lo = int(sc["lo"][j])
            o = out[(k, nm)]
            o["rf"][j] = E.F10.rail_span(rr, lo, V.gdev)
            o["pf"][j] = E.F10.plaus_features(y, lo, sc["logb"], V.gdev)
            o["gf"][j] = E.N.g_features(xx, lo, V.cdev)
            if spec_T and k in spec_T and nm.startswith("T"):
                uf = 1 - E.CORE.softmax_T(sc["Z"][j:j + 1], spec_T[k])[0, 0]
                if uf > 0.5:
                    a = lo * V.gdev.step
                    seg = xx[:, a:a + V.gdev.span]
                    seg = seg - seg.mean(1, keepdims=True)
                    spec[k][0] += (np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(0)
                    spec[k][1] += 1
    res = dict(feat=out)
    if spec_T:
        res["segs"] = {k: np.vstack(v) for k, v in segs.items()}
        res["spec"] = spec
    return res


def slim(sc: dict, f: dict) -> dict:
    """eg_grab.slim with the card's g features (as the F6.2.11 sets)."""
    out = {k: sc[k] for k in ("Z", "lo", "fr", "sat", "zc", "miss", "label", "trials", "blk", "rank", "logb") if k in sc}
    out.update(rf=f["rf"], pf=f["pf"], gf=f["gf"])
    return out


# ---------------------------------------------------------------- operating points

def active_like10(s: dict, T: float, rail: dict) -> np.ndarray:
    """eg_score.active_like with the rail rule only (the plausibility fit set, F6.2.10 5)."""
    E = C.Earlier
    uf = 1 - E.CORE.softmax_T(s["Z"], T)[:, 0]
    ok = ~s["miss"] & (s["fr"] >= 0.1)
    ok &= ~E.F10.railed(s["rf"], rail) if len(s["rf"]) else ok
    return (uf > 0.5) & ok


def ops10(Tsets: dict, Ksets: dict, segs: list, spec: list, T_X: float, V) -> dict:
    """eg_score.ops_grab (rail, one-class plausibility model, theta_99.5 on Kg, the no-signal spectrum)."""
    F = C.Earlier.F10
    rail = F.rail_thresholds(np.vstack(segs), V.gdev)
    fit = np.vstack([s["pf"][active_like10(s, T_X, rail)] for ss in Tsets.values() for s in ss])
    pm = F.fit_oneclass(fit)
    kd = np.concatenate([F.d2(pm, s["pf"][active_like10(s, T_X, rail)]) for s in Ksets.values()])
    theta = float(np.percentile(kd, 99.5))
    sp_sum = sum(x[0] for x in spec)
    sp_n = sum(x[1] for x in spec)
    return dict(rail=rail, plaus=pm, theta=theta, spec=sp_sum / max(sp_n, 1), X=dict(T=T_X),
                fit=dict(n_T_fit_spans=int(len(fit)), n_K_theta_spans=int(len(kd))))


def floors(Tsets: dict, Ksets: dict, T_X: float, op10: dict, menusK: dict) -> dict:
    """ns_grab.real_rows_tk + op_grab without tau_off: M3b floors and ceiling (N.fit_menu, q 0.5 %) and e_min
    (0.5th percentile of f5) on the Tg active-like spans under X; the Kg spans only feed the menu's M4 theta."""
    E = C.Earlier
    full = np.arange(6)
    Tr = [E.SC.real_rows(s, s["gf"], T_X, full, op10) for ss in Tsets.values() for s in ss]
    Kr = [E.SC.real_rows(s, s["gf"], T_X, menusK[p], op10) for p, s in Ksets.items()]
    FT = np.vstack([r["feat"][E.SC.active_like(r)] for r in Tr])
    f5T = np.concatenate([r["f5"][E.SC.active_like(r)] for r in Tr])
    FK = np.vstack([r["feat"][E.SC.active_like(r)] for r in Kr])
    rule = E.N.fit_menu(FT, FK)["M3b"]
    return dict(rule=rule, e_min=float(np.percentile(f5T, 0.5)), n_T=int(len(FT)), n_K=int(len(FK)), FT=FT,
                Kr=Kr)


def tau_off(sets: dict, T: float, op10: dict, menusK: dict) -> tuple[float, int, int]:
    """ns_grab.op_grab tau_off: CRC (alpha_R 0.01) on Kg rest trials; the loss ignores missing, flat, railed."""
    E = C.Earlier
    us, oks = [], []
    for p, s in sets.items():
        r = E.SC.real_rows(s, s["gf"], T, menusK[p], op10)
        us.append(r["u"][r["label"] == 0])
        oks.append(E.N.tau_off_ok(r["q10"][r["label"] == 0]))
    tau, k = E.N.crc_tau(np.concatenate(us), np.concatenate(oks), K.ALPHA_R)
    return float(tau), int(k), int(sum(len(u) for u in us))


def tau_off_a1(sets: dict, sets_swap: dict, T: float, op10: dict, menusK: dict) -> tuple[float, int, int]:
    """Amendment A1: the CRC of tau_off (alpha_R 0.01, same loss) on the frozen X_G tau trial set (Kg session 1 runs
    3-7 plus session 2: 9 x 12 = 108 rest trials), each fold scored under T_Pw by the cross-fitted P_w-style model."""
    E = C.Earlier
    us, oks = [], []
    for d in (sets, sets_swap):
        for p, s in d.items():
            r = E.SC.real_rows(s, s["gf"], T, menusK[p], op10)
            us.append(r["u"][r["label"] == 0])
            oks.append(E.N.tau_off_ok(r["q10"][r["label"] == 0]))
    tau, k = E.N.crc_tau(np.concatenate(us), np.concatenate(oks), K.ALPHA_R)
    return float(tau), int(k), int(sum(len(u) for u in us))


def rule_equal(a: dict, b: dict) -> bool:
    return (a["kind"] == b["kind"] and float(a["q"]) == float(b["q"]) and dict(a["floors"]) == dict(b["floors"])
            and dict(a["ceils"]) == dict(b["ceils"]))


# ---------------------------------------------------------------- the whole GRABMyo part

def grab_stack(smoke=False, rates=tuple(K.RATES)) -> dict:
    """smoke == "small": Tg 4, Kg 2, one lambda (code path only); any other value: every Tg / Kg person (the smoke
    run then tests G-R5 for real; GRABMyo is reused data). Pass 1, X fits, Kg scoring, lambda_p, P on Kg, pass 2, gate, floors, e_min, tau_off; G-R5 checks."""
    E = C.Earlier
    sp = old628("splits_grab.pkl")
    T_people, K_people = list(sp["T"]), list(sp["K"])
    if smoke == "small":
        T_people, K_people = T_people[:4], K_people[:2]
    menusK = {p: sp["menus"][f"kg{p}"] for p in K_people}
    vs = variants(rates)
    zf = zipfile.ZipFile(C.EARLIER_GRAB_ZIP())
    t0 = time.time()
    p1 = lambda k, p: C.out_dir() / "grab" / f"pass1_{k}_p{p}.pkl"  # noqa: E731
    for n, p in enumerate(T_people + K_people, 1):
        if all(p1(k, p).exists() for k in vs):
            continue
        recs = pass1_person(zf, p, K.grab_base, vs)
        for k in vs:
            C.save(p1(k, p), recs[k])
        del recs
        C.log(f"GRABMyo pass 1: {n}/{len(T_people) + len(K_people)} people ({time.time() - t0:.0f} s, "
              f"peak RAM {C.peak_gb():.2f} GB)")
    C.check_time("GRABMyo pass 1")
    # feature equality with the F6.2.8 cache (28 channels, record)
    feq = 0
    for p in T_people + K_people:
        rc = E.D.load(E.D.cache_path("grab", f"p{p}"))
        a, b = C.load(p1("x28", p))["feats"], rc["feats"]
        feq += int(len(a) == len(b) and all((u is None and w is None) or (u is not None and w is not None and
                                                                          np.array_equal(u, w)) for u, w in zip(a, b)))
        del rc
    lam_grid = (E.EG.LAM_GRID[1],) if smoke == "small" else E.EG.LAM_GRID
    lamp_grid = E.EG.LAMP_GRID[:2] if smoke == "small" else E.EG.LAMP_GRID
    st = {}
    for k, V in vs.items():
        rT = {p: C.load(p1(k, p)) for p in T_people}
        rK = {p: C.load(p1(k, p)) for p in K_people}
        if k == "x28":
            XG = C.stage("fit_x28", fit_x, rT, T_people, V, "train_sub_grab", "cv_folds_grab", E.EC.M, lam_grid)
        else:
            XG = C.stage(f"fit_{k}", fit_x, rT, T_people, V, "train_sub", "cv_folds", K.M, lam_grid)
        scK = score_k(XG["model"], rK, K_people, V)
        opX = E.E.calibrate(list(scK.values()), [menusK[p] for p in K_people], K.ALPHA_R)
        d = dict(XG=XG, scK=scK, T_X=float(opX["T"]), opX=opX)
        if k != "x28":
            lp = C.stage(f"lam_p_{k}", lam_p_select, XG["model"], rK, scK, V, lamp_grid)
            pK, _models = p_models_k(XG["model"], rK, scK, lp["lam_p"], V)
            Zs = np.vstack([s["Z"][~s["miss"]] for s in pK.values()])
            ys = np.concatenate([s["label"][~s["miss"]] for s in pK.values()])
            d.update(lam_p=lp, pK=pK, T_P=float(E.CORE.fit_temperature(Zs, ys)),
                     pKs=p_models_k_swap(XG["model"], rK, scK, lp["lam_p"], V))
        st[k] = d
        del rT, rK
        C.log(f"variant {k}: lam_X {XG['lam']}, T_X {d['T_X']:.6f}" + (
            f", lambda_p {d['lam_p']['lam_p']}, T_P {d['T_P']:.6f}" if k != "x28" else ""))
        C.check_time(f"fits {k}")
    # pass 2 (span features) per person; every variant in one read
    Tsets = {k: {} for k in vs}
    Ksets = {k: {} for k in vs}
    KPsets = {k: {} for k in vs if k != "x28"}
    KPSsets = {k: {} for k in vs if k != "x28"}
    segs = {k: [] for k in vs}
    spec = {k: [] for k in vs}
    t0 = time.time()
    for n, p in enumerate(T_people + K_people, 1):
        jobs = {}
        rp = {k: C.load(p1(k, p)) for k in vs}
        if p in T_people:
            for k in vs:
                for s0 in (0, 1):
                    rec = rp[k]
                    logb = baseline(rec, s0, vs[k].C)
                    trials = np.where(rec["blk"] == s0)[0]
                    sc = E.E.score(st[k]["XG"]["model"], rec, logb, trials, vs[k].dev.step)
                    sc["logb"] = logb
                    jobs[(k, f"T{s0}")] = sc
            res = C.stage(f"grab/pass2_p{p}", span_pass, zf, p, K.grab_base, vs, jobs,
                          {k: st[k]["T_X"] for k in vs})
            for k in vs:
                Tsets[k][p] = [slim(jobs[(k, f"T{s0}")], res["feat"][(k, f"T{s0}")]) for s0 in (0, 1)]
                segs[k].append(res["segs"][k])
                spec[k].append(res["spec"][k])
        else:
            for k in vs:
                jobs[(k, "KX")] = st[k]["scK"][p]
                if k in KPsets:
                    jobs[(k, "KP")] = st[k]["pK"][p]
                    jobs[(k, "KPS")] = st[k]["pKs"][p]
            res = C.stage(f"grab/pass2_p{p}", span_pass, zf, p, K.grab_base, vs, jobs, None)
            for k in vs:
                Ksets[k][p] = slim(jobs[(k, "KX")], res["feat"][(k, "KX")])
                if k in KPsets:
                    KPsets[k][p] = slim(jobs[(k, "KP")], res["feat"][(k, "KP")])
                    KPSsets[k][p] = slim(jobs[(k, "KPS")], res["feat"][(k, "KPS")])
        del rp
        C.log(f"GRABMyo pass 2: {n}/{len(T_people) + len(K_people)} people ({time.time() - t0:.0f} s, "
              f"peak RAM {C.peak_gb():.2f} GB)")
    C.check_time("GRABMyo pass 2")
    out = dict(T_people=len(T_people), K_people=len(K_people), feat_equal_f628_cache=f"{feq} of "
               f"{len(T_people) + len(K_people)}", variants={})
    for k, V in vs.items():
        d = st[k]
        op10 = ops10(Tsets[k], Ksets[k], segs[k], spec[k], d["T_X"], V)
        fl = floors(Tsets[k], Ksets[k], d["T_X"], op10, menusK)
        v = dict(model=d["XG"]["model"], lam_X=d["XG"]["lam"], cv=d["XG"]["cv"], n_windows=d["XG"]["n_windows"],
                 T_X=d["T_X"], op10=op10, rule=fl["rule"], e_min=fl["e_min"], n_T=fl["n_T"], n_K=fl["n_K"])
        tX = tau_off(Ksets[k], d["T_X"], op10, menusK)
        v["tau_X"] = tX
        if k != "x28":
            v["lam_p"] = d["lam_p"]
            v["T_P"] = d["T_P"]
            v["tau_off_prereg"] = tau_off(KPsets[k], d["T_P"], op10, menusK)   # record: session 2 only (n 63)
            v["tau_off"], v["tau_exceed"], v["tau_n_rest"] = tau_off_a1(KPsets[k], KPSsets[k], d["T_P"], op10,
                                                                        menusK)   # amendment A1
            v["spec_fs"] = V.fs
        out["variants"][k] = v
        C.log(f"stack {k}: rail {op10['rail']}, theta {op10['theta']:.4f}, plaus n {op10['plaus']['n']}, M3b "
              f"{fl['rule']['floors']} / {fl['rule']['ceils']}, e_min {fl['e_min']:.6f}, spans T {fl['n_T']} K "
              f"{fl['n_K']}" + (f", tau_off {v['tau_off']:.6f} ({v['tau_exceed']} of {v['tau_n_rest']})"
                                if k != "x28" else f", tau under X {tX[0]:.6f}"))
    out["G_R5"] = g_r5(out["variants"]["x28"], smoke == "small")
    return out


def g_r5(v28: dict, smoke: bool) -> dict:
    """G-R5 (prereg 7): (i) X_G weights (max abs difference <= 1e-8) and the Kg T; (ii) the F6.2.12 GRABMyo floors
    and e_min, exact. The F6.2.10 gate values and tau_off are compared as a record."""
    m0 = old628("model_xg.pkl")
    op0 = old628("op_xg.pkl")
    mx, mf = v28["model"], m0["model"]
    dW = float(max(np.max(np.abs(mx.W.astype(np.float64) - mf.W)), np.max(np.abs(mx.b.astype(np.float64) - mf.b))))
    pre = bool(np.array_equal(mx.mu, mf.mu) and np.array_equal(mx.sd, mf.sd) and np.array_equal(mx.rot, mf.rot))
    dT = abs(v28["T_X"] - float(op0["T"]))
    fz = frozen_grab_ops()
    old10 = C.Earlier.NC.old10("ops_grab")
    i = dict(max_abs_weight_diff=dW, preprocessing_equal=pre, lam_equal=float(v28["lam_X"]) == float(m0["lam"]),
             T_abs_diff=dT, pass_=bool(dW <= 1e-8 and dT <= 1e-8))
    rule_f = dict(kind=fz["rule"]["kind"], q=fz["rule"]["q"], floors=fz["rule"]["floors"], ceils=fz["rule"]["ceils"])
    ii = dict(rule_equal=rule_equal(v28["rule"], rule_f), e_min_equal=float(v28["e_min"]) == float(fz["e_min"]),
              n_T_spans=v28["n_T"], n_T_frozen=fz["fit"]["n_T_spans"], n_K_spans=v28["n_K"],
              n_K_frozen=fz["fit"]["n_K_spans"])
    ii["pass_"] = bool(ii["rule_equal"] and ii["e_min_equal"])
    rec = dict(rail_equal=v28["op10"]["rail"] == old10["rail"], theta_equal=v28["op10"]["theta"] == old10["theta"],
               tau_X_equal=float(v28["tau_X"][0]) == float(fz["tau_off"]))
    out = dict(i=i, ii=ii, record=rec, pass_=bool(i["pass_"] and ii["pass_"]), smoke_subset=smoke)
    C.log(f"G-R5 {'(smoke subset: not a test) ' if smoke else ''}(i) {i}; (ii) {ii}; record {rec}")
    return out
