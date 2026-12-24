"""F7.2.10 input stack (prereg 1, 4.3, 5): per-trial hard and soft flags of the replay and calibration trials,
the DSb hard level, the DSa per-person floors, the P refit check, and the decoding of one synthetic input.
Our own code, Apache-2.0. Uses the F6.2.10 / F6.2.11 functions by path, unchanged.

Flag fields of a trial (all arrays over the decoder's trial list):
  q10     F6.2.10 code (eg_feat): good 0, implausible 1, railed 2, flat 3, missing 4 -> the HARD flags
  soft    0 none, 1 no-signal (M3b, q 0.5 %), 2 low-energy (C4) -> the SOFT flags of DS
  hard_b  DSb hard level: M3b features beyond the q 0.01 % floors / ceiling
  soft_a  as soft, with the person's own block-A floors (DSa; clean only)
"""
from __future__ import annotations

import json
import time
import zipfile

import numpy as np

from sn_common import (CORE, D, E, EC, F10, F611_DIR, GG10, HARD_Q, N, NC, NE, NG, P10, RNS, SC, SOFT_Q, L, OUT,
                       gen, load, log, out_dir, peak_gb, save)

SOFT_NONE, SOFT_NS, SOFT_LOW = 0, 1, 2
SOFT_NAME = {SOFT_NS: "no-signal", SOFT_LOW: "low-energy"}


# ---------------------------------------------------------------- frozen F6.2.12 operating points

def ops_epn() -> dict:
    op = json.loads((F611_DIR / "results" / "operating_points.json").read_text(encoding="utf-8"))
    name = op["choice"]["candidate"]
    rule = dict(op["rules"][name])
    rule = dict(kind=rule["kind"], q=rule["q"], floors=dict(rule["floors"]), ceils=dict(rule["ceils"]))
    return dict(name=name, rule=rule, e_min=float(op["e_min"]), tau_P=float(op["tau"]["P"]["tau_off"]),
                tau_X=float(op["tau"]["X"]["tau_off"]), n_T=int(op["fit"]["n_T_spans"]))


def ops_grab() -> dict:
    op = json.loads((F611_DIR / "results" / "operating_points_grab.json").read_text(encoding="utf-8"))
    r = op["rule"]
    return dict(name=op["menu_index"], rule=dict(kind=r["kind"], q=r["q"], floors=dict(r["floors"]),
                                                  ceils=dict(r["ceils"])),
                e_min=float(op["e_min"]), tau=float(op["tau_off"]), n_T=int(op["fit"]["n_T_spans"]))


def at_q(rule: dict, FT: np.ndarray, q: float) -> dict:
    """The rule's features with floors at the q-th and ceilings at the (100 - q)-th percentile of FT (label-free)."""
    return dict(kind="floor", q=q, floors={f: float(np.percentile(FT[:, N.GI[f]], q)) for f in rule["floors"]},
                ceils={f: float(np.percentile(FT[:, N.GI[f]], 100.0 - q)) for f in rule["ceils"]})


def same_rule(a: dict, b: dict, tol: float = 1e-12) -> bool:
    return (set(a["floors"]) == set(b["floors"]) and set(a["ceils"]) == set(b["ceils"])
            and all(abs(a["floors"][f] - b["floors"][f]) <= tol for f in a["floors"])
            and all(abs(a["ceils"][f] - b["ceils"][f]) <= tol for f in a["ceils"]))


# ---------------------------------------------------------------- flags of cached sets

def flags_of(rows: dict, rule: dict, e_min: float, tau: float, rule_b: dict | None = None,
             rule_a: dict | None = None) -> dict:
    """rows: ns_score.real_rows of one set. Returns q10, base call, soft, hard_b, soft_a (prereg 1, 4.3)."""
    q10 = np.asarray(rows["q10"], int)
    ok = q10 == 0
    base = ok & (rows["u"] > tau)
    feat = rows["feat"]

    def soft_of(r):
        ns = (N.nosignal(r, feat) if len(feat) else np.zeros(0, bool)) & ok
        low = base & ~ns & (rows["f5"] < e_min)
        return np.where(ns, SOFT_NS, np.where(low, SOFT_LOW, SOFT_NONE)).astype(np.int8)
    out = dict(q10=q10, base=base, soft=soft_of(rule))
    out["hard_b"] = ((N.nosignal(rule_b, feat) & ok) if rule_b is not None and len(feat)
                     else np.zeros(len(q10), bool))
    out["soft_a"] = soft_of(rule_a) if rule_a is not None else np.zeros(len(q10), np.int8)
    return out


def same_trials(a: dict, b: dict, keys=("trials", "rank", "label", "miss", "fr")) -> bool:
    return all(np.array_equal(a[k], b[k]) for k in keys) and float(np.abs(a["Z"] - b["Z"]).max()) == 0.0


# ---------------------------------------------------------------- EMG-EPN-612: T fit set (DSb) and G-R4 (ii)

def t_fit_set(sp: dict, op10: dict) -> tuple[np.ndarray, np.ndarray]:
    """F6.2.11 prereg 4.2: features and f5 of the T active-like spans under X (reproduces the frozen fit set)."""
    TX = op10["X"]["T"]
    full = np.arange(5)
    F, f5 = [], []
    for u in sp["T"]:
        r = SC.real_rows(NE.f10_person("T", u)["X"], load(NE.person_path("T", u))["gf"]["X"], TX, full, op10)
        m = SC.active_like(r)
        F.append(r["feat"][m])
        f5.append(r["f5"][m])
    return np.vstack(F), np.concatenate(f5)


def g_r4_ii(inp: dict, op10: dict, oe: dict) -> dict:
    """R block B under P with M3b, tau_off and C4 at the F6.2.12 operating points; must equal the committed
    F6.2.12 report_R_blockB_P (pooled counts and mean accuracy; F6.2.11 functions and seeds unchanged)."""
    ref = json.loads((F611_DIR / "results" / "summary.json").read_text(encoding="utf-8"))["report_R_blockB_P"]
    sp, TP = inp["sp"], op10["P"]["T"]
    sets, rows = {}, {}
    for u in sp["R"]:
        s = NE.f10_person("R", u)["P"]
        sets[u] = s
        rows[u] = SC.real_rows(s, load(NE.person_path("R", u))["gf"]["P"], TP, sp["menus"][f"r{u}"], op10)
    St = SC.stats(sets, rows, sp["menus"], "r", TP, oe["tau_P"], oe["rule"], oe["e_min"])
    got = SC.block(St, (15, 0), (15, 1), (15, 2))
    eq = dict(lost_by_cause=got["lost"]["by_cause"] == ref["lost"]["by_cause"],
              lost_n=got["lost"]["n_active"] == ref["lost"]["n_active"],
              rest_as_active=(got["rest_as_active"]["k"], got["rest_as_active"]["n"]) ==
                             (ref["rest_as_active"]["k"], ref["rest_as_active"]["n"]),
              accuracy_mean=abs(got["accuracy"]["mean"] - ref["accuracy"]["mean"]) <= 1e-12)
    return dict(equal=eq, pass_=bool(all(eq.values())))


# ---------------------------------------------------------------- decoding of one input (prereg 5)

def evaluate_p5(xp, xr, logb, menu, model, T: float, op10: dict, grab: bool = False):
    """ns_epn.evaluate for one decoder, also returning the 5-class posterior p5 = [rest, sorted menu gestures].
    Returns (q10, p5, uf, f5, feat). A missing input gives q10 = 4 (missing) and p5 None."""
    dev, gdev, cdev = (GG10.GRAB_DEV, F10.GRAB_G, N.GRAB_C) if grab else (NE.DEV, NE.G, NE.CD)
    bs = CORE.block_stats(xp, dev, sat_src=np.abs(np.nan_to_num(xr)) if grab else None)
    if bs is None:
        return 4, None, 0.0, 0.0, np.zeros(len(N.G_NAMES))
    Fw = CORE.shifted(CORE.window_features(bs, dev.step), logb)
    y = F10.filtered(xp, dev.sos, dev.step)
    z, lo = CORE.decide(model.predict_log_proba(Fw))
    fr, _sat, _zc = CORE.span_stats(bs, lo, dev.step, logb)
    rf = F10.rail_span(xr, lo, gdev)[None]
    pf = F10.plaus_features(y, lo, logb, gdev)
    q = int(F10.new_flags(np.array([False]), np.array([fr]), rf, pf[None], op10["rail"], op10["plaus"],
                          op10["theta"])[0])
    pfull = CORE.softmax_T(z[None], T)
    p5 = CORE.restrict(pfull, menu)[0]
    feat = N.feature_row(N.g_features(xp if grab else xr, lo, cdev), pf)
    return q, p5, float(1 - pfull[0][0]), float(pf[4]), feat


def one_flags(q10: int, p5, f5: float, feat, tau: float, rule, e_min, rule_b=None, rule_a=None) -> dict:
    rows = dict(q10=np.array([q10]), u=np.array([0.0 if p5 is None else 1 - p5[0]]), f5=np.array([f5]),
                feat=np.atleast_2d(feat))
    f = flags_of(rows, rule, e_min, tau, rule_b, rule_a)
    return dict(q10=int(f["q10"][0]), base=bool(f["base"][0]), soft=int(f["soft"][0]), hard_b=bool(f["hard_b"][0]),
                soft_a=int(f["soft_a"][0]))


# ---------------------------------------------------------------- P refit (G-R4 iii) and DSa floors

def p_refit_R(inp: dict, u: int, mx, lam_p, scX) -> tuple[object, float]:
    """F7.2.9 rt_ns.refit_p (unchanged); returns the model and the max |posterior error| vs scored_p_R."""
    mp, s2, _logb = RNS.refit_p(u, mx, lam_p, scX)
    menu = inp["sp"]["menus"][f"r{u}"]
    pa = E.post5(s2, inp["opP"]["T"], menu)
    pb = E.post5(inp["pR"][u], inp["opP"]["T"], menu)
    err = float(np.abs(pa - pb).max()) if pa.shape == pb.shape else float("inf")
    return mp, err


def person_rule(zf, role: str, u: int, model, menu, T: float, op10: dict, rule: dict) -> tuple[dict | None, int]:
    """DSa: the M3b features with floors / ceiling at the person's own q 0.5 % over its block-A active-like spans
    under P (F6.2.11 prereg 3 definition). None if the person has no active-like span (pooled rule then).
    R and K are training-group people; block A is P's calibration block (in-sample for P; prereg 4.3 limit)."""
    d = EC.epn_load(zf, "trainingJSON", u)
    xs, _labs, _blk, _rank = P10.raw_trials(d, (0,))
    logb = NE.f10_person(role, u)["P"]["logb"]
    F = []
    for x in xs:
        q, p5, uf, f5, feat = evaluate_p5(x, x, logb, menu, model, T, op10)
        if p5 is not None and uf > 0.5 and q not in (2, 3, 4):
            F.append(feat)
    if not F:
        return None, 0
    return at_q(rule, np.vstack(F), SOFT_Q), len(F)


def epn_stack(inp: dict, op10: dict, oe: dict, people: dict | None = None) -> dict:
    """Per-trial flags of R and K block B under P, the DSb hard rule, the DSa person rules, the P refit check.
    people (smoke): {'R': [...], 'K': [...]} restricts the DSa / refit part only."""
    sp = inp["sp"]
    t0 = time.time()
    FT, f5T = t_fit_set(sp, op10)
    rule_soft_chk = at_q(oe["rule"], FT, SOFT_Q)
    fit_chk = dict(n_T=int(len(FT)) == oe["n_T"], rule_equal=same_rule(rule_soft_chk, oe["rule"]),
                   e_min_equal=abs(float(np.percentile(f5T, 0.5)) - oe["e_min"]) <= 1e-12)
    rule_b = at_q(oe["rule"], FT, HARD_Q)
    log(f"stack epn: T fit set reproduced {fit_chk} ({len(FT)} spans, {time.time() - t0:.0f} s)")
    import rt_layer as RL
    mx = RL.load_pickle("model_x.pkl")["model"]
    lam_p = RL.load_pickle("lam_p.pkl")["lam_p"]
    scX = RL.load_pickle("scored_x_R.pkl")
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    TP = op10["P"]["T"]
    rR = (people or {}).get("R", sp["R"])
    rK = (people or {}).get("K", sp["K"])
    rules_a, n_a, refit_err, models = {}, {}, {}, {}
    for n, u in enumerate(rR):
        mp, err = p_refit_R(inp, u, mx, lam_p, scX)
        refit_err[u] = err
        models[u] = mp
        rules_a[("R", u)], n_a[("R", u)] = person_rule(zf, "R", u, mp, sp["menus"][f"r{u}"], TP, op10,
                                                       oe["rule"])
        if n % 20 == 0:
            log(f"stack epn: R person {n + 1}/{len(rR)} ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")
    for u in rK:
        mp = load(NE.person_path("K", u))["P_model"]
        rules_a[("K", u)], n_a[("K", u)] = person_rule(zf, "K", u, mp, sp["menus"][f"k{u}"], TP, op10,
                                                       oe["rule"])
    per = {}
    eq_ok = True
    for role, key, ref in (("R", "r", inp["pR"]), ("K", "k", inp["pK"])):
        for u in sp[role]:
            s = NE.f10_person(role, u)["P"]
            eq_ok &= same_trials(s, ref[u])
            rows = SC.real_rows(s, load(NE.person_path(role, u))["gf"]["P"], TP, sp["menus"][f"{key}{u}"], op10)
            ra = rules_a.get((role, u)) or oe["rule"]
            per[(role, u)] = flags_of(rows, oe["rule"], oe["e_min"], oe["tau_P"], rule_b, ra)
    max_err = max(refit_err.values()) if refit_err else float("nan")
    log(f"stack epn: P refit {len(refit_err)} R people, max |posterior error| {max_err:.2e}; trials equal "
        f"scored_p_R / scored_p_K: {eq_ok}; DSa rules {sum(v is not None for v in rules_a.values())} of "
        f"{len(rules_a)} ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")
    return dict(per=per, rule_b=rule_b, rules_a={k: v for k, v in rules_a.items()}, n_a=n_a, fit_chk=fit_chk,
                refit_max_err=max_err, refit_ok=bool(max_err <= 1e-6), trials_equal=bool(eq_ok), models=models)


# ---------------------------------------------------------------- GRABMyo (drift, report only)

def grab_stack(inp: dict, og: dict) -> dict:
    cg = NG.ctx()
    op10 = cg["op10"]
    TG = op10["X"]["T"]
    spg = inp["spg"]
    Tm = {p: load(NG.path("T", p)) for p in cg["sp"]["T"]}
    Km = {p: load(NG.path("K", p)) for p in cg["sp"]["K"]}
    Tr, _Kr = NG.real_rows_tk(cg, Tm, Km)
    FT = np.vstack([r["feat"][SC.active_like(r)] for p in cg["sp"]["T"] for r in Tr[p]])
    chk = dict(n_T=int(len(FT)) == og["n_T"], rule_equal=same_rule(at_q(og["rule"], FT, SOFT_Q), og["rule"]),
               T_equal=float(TG) == float(inp["opG"]["T"]))
    rule_b = at_q(og["rule"], FT, HARD_Q)
    per, eq = {}, True
    for p in spg["R"]:
        f10 = NG.f10_person("R", p)
        mine = load(NG.path("R", p))
        for nm in ("day1", "day29"):
            s = f10["X"][nm]
            eq &= same_trials(s, inp["gR"][p][nm])
            rows = SC.real_rows(s, mine["gf"][nm], TG, spg["menus"][f"rg{p}"], op10)
            per[(nm, p)] = flags_of(rows, og["rule"], og["e_min"], og["tau"], rule_b, None)
    log(f"stack grab: Tg fit set {chk}; Rg day 1 / day 29 trials equal scored_xg_R: {eq}")
    return dict(per=per, rule_b=rule_b, chk=chk, trials_equal=bool(eq), op10=op10, mx=cg["mx"], T=TG,
                ch=cg["g1"]["channels"])


_ = (D, L, OUT, gen, out_dir, save, NC)
