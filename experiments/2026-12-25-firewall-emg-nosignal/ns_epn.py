"""F6.2.11 EMG-EPN-612 part: raw pass (new features on the F6.2.10 decision spans, reader check), K P refit,
G-R3 no-signal reproduction, K no-signal set (pick), test no-signal and adversarial sets (prereg 3, 4, 5, 7).
Our own code, Apache-2.0.

Reads JSON members from inside the zip with the F6.2.8 reader (`epn_load` drops the user information block unread; only `.json`
members are opened; photos are never opened or extracted). The armband's own gesture output is never read.
"""
from __future__ import annotations

import time
import zipfile

import numpy as np

import ns_feat as N
from ns_common import (CORE, D, E, EC, F10, G10, OLDRUN, P10, gen11, load, log, old10, out_dir, peak_gb, save)

DEV = D.EPN_DEV
G = F10.EPN_G
CD = N.EPN_C
C_EPN = 8
ONE = np.ones(C_EPN)
ZERO = np.zeros(C_EPN)
SETS = ("X", "P", "QB_X", "QB_P")


def ctx() -> dict:
    c = P10.ctx()  # F6.2.8 stage files (splits, models, operating points, scored sets), read only
    c["op10"] = old10("ops_epn")
    return c


def f10_person(role: str, u: int) -> dict:
    return G10.load(P10.person_path(role, u))


# ---------------------------------------------------------------- raw pass

def set_rows(sc: dict, xs: list, check: bool) -> tuple[np.ndarray, dict]:
    """g1..g8 per trial of a cached F6.2.10 set; optional reader check (rf, pf recomputed bitwise)."""
    n = len(sc["trials"])
    gf = np.zeros((n, N.N_G))
    eq = dict(n=0, rf_equal=0, pf_equal=0)
    for j, i in enumerate(sc["trials"]):
        if sc["miss"][j]:
            continue
        x = xs[i]
        lo = int(sc["lo"][j])
        gf[j] = N.g_features(x, lo, CD)
        if check:
            eq["n"] += 1
            eq["rf_equal"] += int(np.array_equal(F10.rail_span(x, lo, G), sc["rf"][j]))
            eq["pf_equal"] += int(np.array_equal(
                F10.plaus_features(F10.filtered(x, DEV.sos, DEV.step), lo, sc["logb"], G), sc["pf"][j]))
    return gf, eq


def refit_p_k(c: dict, u: int) -> tuple[object, dict]:
    """P for a K person by the F6.2.7 4.4 rule (block A calibration), checked against the cached block-B logits."""
    rec = D.load(D.cache_path("epn", f"trainingJSON_{u}"))
    sc = c["scored_x_K"][u]
    sel = OLDRUN.k_cal_fn(sc)
    Xw, yw = E.p_windows(rec, sc, sc["logb"], sel, DEV.step)
    mp = CORE.fit_p(c["mx"], Xw, yw, c["lam_p"])
    s2 = E.score(mp, rec, sc["logb"], sc["trials"][~sel], DEV.step)
    old = c["scored_p_K"][u]
    chk = dict(z_maxabs=float(np.abs(s2["Z"] - old["Z"]).max()), lo_equal=bool(np.array_equal(s2["lo"], old["lo"])),
               trials_equal=bool(np.array_equal(sc["trials"][~sel], old["trials"])))
    return mp, chk


def person(zf, c: dict, role: str, u: int, check: bool = True) -> dict:
    g = "testingJSON" if role == "Q" else "trainingJSON"
    d = EC.epn_load(zf, g, u)
    xs, _l, _b, _r = P10.raw_trials(d, (0,) if role == "Q" else (0, 1))
    f10 = f10_person(role, u)
    out = dict(role=role, gf={}, checks={})
    xb = None
    for s in SETS:
        if s not in f10:
            continue
        if s.startswith("QB_"):
            if xb is None:
                xb, _l, _b, _r = P10.raw_trials(d, (1,))
            src = xb
        else:
            src = xs
        out["gf"][s], out["checks"][s] = set_rows(f10[s], src, check)
    if role == "K":
        out["P_model"], out["checks"]["P_refit"] = refit_p_k(c, u)
    return out


def person_path(role: str, u: int):
    return out_dir() / "epn" / f"{role}_{u}.pkl"


def raw_pass(c: dict, people: dict | None = None) -> None:
    sp = c["sp"]
    people = people or {r: sp[r] for r in ("T", "K", "R", "Q")}
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    todo = [(r, u) for r in ("T", "K", "R", "Q") for u in people.get(r, [])]
    t0 = time.time()
    for n, (role, u) in enumerate(todo):
        p = person_path(role, u)
        if p.exists():
            continue
        save(p, person(zf, c, role, u))
        if n % 25 == 0:
            log(f"epn raw pass {n}/{len(todo)} ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")
    log(f"epn raw pass complete: {len(todo)} people ({time.time() - t0:.0f} s)")


# ---------------------------------------------------------------- evaluation of one synthetic input

class Arm:
    def __init__(self, model, T: float):
        self.model, self.T = model, T


def evaluate(xp: np.ndarray, xr: np.ndarray, logb: np.ndarray, menu: np.ndarray, arms: list, op10: dict,
             dev=DEV, gdev=G, cdev=CD, sat_src: bool = False) -> list[np.ndarray]:
    """One row per arm (ns_feat.row_of): F6.2.10 flag code, 5-class u, s, full-class u, f5, 10 detector features.
    The detector features use the raw input xr (EPN: raw == physical; GRABMyo: physical values, see ns_grab)."""
    bs = CORE.block_stats(xp, dev, sat_src=np.abs(np.nan_to_num(xr)) if sat_src else None)
    if bs is None:
        return [N.row_of(4, 0.0, 0.0, 0.0, 0.0, np.zeros(len(N.G_NAMES))) for _ in arms]
    Fw = CORE.shifted(CORE.window_features(bs, dev.step), logb)
    y = F10.filtered(xp, dev.sos, dev.step)
    rows = []
    for a in arms:
        z, lo = CORE.decide(a.model.predict_log_proba(Fw))
        fr, _sat, _zc = CORE.span_stats(bs, lo, dev.step, logb)
        rf = F10.rail_span(xr, lo, gdev)[None]
        pf = F10.plaus_features(y, lo, logb, gdev)
        q = int(F10.new_flags(np.array([False]), np.array([fr]), rf, pf[None], op10["rail"], op10["plaus"],
                              op10["theta"])[0])
        pfull = CORE.softmax_T(z[None], a.T)
        p5 = CORE.restrict(pfull, menu)[0]
        feat = N.feature_row(N.g_features(xp if sat_src else xr, lo, cdev), pf)
        rows.append(N.row_of(q, 1 - p5[0], float(p5[1:].max()), 1 - pfull[0][0], pf[4], feat))
    return rows


def ns_input(kind: str, x: np.ndarray, b_lin: np.ndarray, rng, spec: np.ndarray):
    if kind in N.ADV_KINDS:
        return N.adv_input(kind, x, x, b_lin, rng, DEV.rail, ONE, ZERO, 5 * G.step)
    return F10.ns_new(kind, x, x, b_lin, rng, DEV.rail, ONE, ZERO, spec, DEV.fs)


# ---------------------------------------------------------------- G-R3: F6.2.10 no-signal reproduction

def repro_pass(c: dict, people=None) -> None:
    """Runs the F6.2.10 no-signal loop (eg_epn.ns_person, its generator and arms) unchanged, per Q person."""
    op = c["op10"]
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    oX, oP = op["X"], op["P"]
    people = c["sp"]["Q"] if people is None else people
    t0 = time.time()
    for n, u in enumerate(people):
        p = out_dir() / "repro" / f"Q_{u}.pkl"
        if p.exists():
            continue
        pm = f10_person("Q", u)["P_model"]
        armX = P10.Arm(c["mx"], oX["T"], oX["tau_v0"], oX["tau_v1"], op["rail"], op["plaus"], op["theta"],
                       old=c["op_x"])
        armP = P10.Arm(pm, oP["T"], oP["tau_v0"], oP["tau_v1"], op["rail"], op["plaus"], op["theta"])
        save(p, P10.ns_person(zf, c, u, armX, armP, op["spec"]))
        if n % 25 == 0:
            log(f"G-R3 no-signal reproduction {n}/{len(people)} ({time.time() - t0:.0f} s)")
    log(f"G-R3 no-signal reproduction pass complete ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")


# ---------------------------------------------------------------- K no-signal set (pick, prereg 5.2)

K_KINDS = F10.NEW_KINDS  # NS1..NS9, NSr, NS11, NS12 (kind index = position, prereg 7.4 order)


def k_ns_person(zf, c: dict, u: int, pmodel) -> dict:
    d = EC.epn_load(zf, "trainingJSON", u)
    xs, _l, _b, _r = P10.raw_trials(d, (0, 1))
    sx = f10_person("K", u)["X"]
    logb = sx["logb"]
    b_lin = np.exp(logb)
    menu = c["sp"]["menus"][f"k{u}"]
    op10 = c["op10"]
    aX, aP = Arm(c["mx"], op10["X"]["T"]), Arm(pmodel, op10["P"]["T"])
    res = {"X": {}, "P": {}}
    for ki, kind in enumerate(K_KINDS):
        rng = gen11("nsd_ns_k", (ki, u))
        rx, rp = [], []
        for j, i in enumerate(sx["trials"]):
            xp, xr = ns_input(kind, xs[i], b_lin, rng, op10["spec"])
            if sx["blk"][j] == 1:
                a, b = evaluate(xp, xr, logb, menu, [aX, aP], op10)
                rx.append(a)
                rp.append(b)
            else:
                rx.append(evaluate(xp, xr, logb, menu, [aX], op10)[0])
        res["X"][kind] = np.array(rx)
        res["P"][kind] = np.array(rp)
    return res


def k_ns_pass(c: dict, people=None) -> None:
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    people = c["sp"]["K"] if people is None else people
    t0 = time.time()
    for n, u in enumerate(people):
        p = out_dir() / "ns_k" / f"K_{u}.pkl"
        if p.exists():
            continue
        pm = load(person_path("K", u))["P_model"]
        save(p, k_ns_person(zf, c, u, pm))
        if n % 5 == 0:
            log(f"K no-signal {n}/{len(people)} ({time.time() - t0:.0f} s)")
    log(f"K no-signal pass complete ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")


# ---------------------------------------------------------------- test no-signal and adversarial sets (7.4, 7.5)

TEST_KINDS = F10.NEW_KINDS + N.ADV_KINDS


def test_ns_person(zf, c: dict, u: int, pmodel) -> dict:
    d = EC.epn_load(zf, "testingJSON", u)
    sc = c["scored_x_Q"][u]
    logb = sc["logb"]
    b_lin = np.exp(logb)
    menu = c["sp"]["menus"][f"q{u}"]
    op10 = c["op10"]
    aX, aP = Arm(c["mx"], op10["X"]["T"]), Arm(pmodel, op10["P"]["T"])
    test_ranks = set(sc["rank"][sc["blk"] == 0].tolist())
    trials = [(lab, x) for r, _k, lab, x, _gt in EC.epn_trials(d, EC.BLOCKS[0]) if r in test_ranks]
    xb = [x for _r, _k, _lab, x, _gt in EC.epn_trials(d, EC.BLOCKS[1])]
    res = {"EQ_X": {}, "EQB_X": {}, "EQB_P": {}}
    for kind in TEST_KINDS:
        adv = kind in N.ADV_KINDS
        ki = (N.ADV_KINDS if adv else K_KINDS).index(kind)
        purpose = "nsd_adv" if adv else "nsd_ns_test"
        rng = gen11(purpose, (ki, 0, u))
        rows = []
        for lab, x in trials:
            if kind == "NS7" and lab == "noGesture":
                continue
            xp, xr = ns_input(kind, x, b_lin, rng, op10["spec"])
            rows.append(evaluate(xp, xr, logb, menu, [aX], op10)[0])
        res["EQ_X"][kind] = np.array(rows)
        rng = gen11(purpose, (ki, 1, u))
        rx, rp = [], []
        for x in xb:
            xp, xr = ns_input(kind, x, b_lin, rng, op10["spec"])
            a, b = evaluate(xp, xr, logb, menu, [aX, aP], op10)
            rx.append(a)
            rp.append(b)
        res["EQB_X"][kind] = np.array(rx)
        res["EQB_P"][kind] = np.array(rp)
    return res


def test_ns_pass(c: dict, people=None) -> None:
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    people = c["sp"]["Q"] if people is None else people
    t0 = time.time()
    for n, u in enumerate(people):
        p = out_dir() / "ns_q" / f"Q_{u}.pkl"
        if p.exists():
            continue
        pm = f10_person("Q", u)["P_model"]
        save(p, test_ns_person(zf, c, u, pm))
        if n % 25 == 0:
            log(f"test no-signal {n}/{len(people)} ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")
    log(f"test no-signal pass complete ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")
