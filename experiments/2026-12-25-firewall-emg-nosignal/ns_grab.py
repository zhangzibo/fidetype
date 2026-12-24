"""F6.2.11 GRABMyo part (prereg 9): the picked menu index refit on Tg (sessions 1-2) and Kg; fresh-signal sets
G-F (Rg session 2, day 8, session-1 baseline) and G-F29 (Tg and Kg session 3, session-1 baseline; report);
no-signal and adversarial sets on both; reused Rg day 1 / day 29 rows (report). Our own code, Apache-2.0.

WFDB records are read from inside the zip with the F6.2.8 reader. Nothing is extracted.
"""
from __future__ import annotations

import time
import zipfile

import numpy as np

import ns_feat as N
import ns_epn as NE
import ns_score as SC
from ns_common import ALPHA_R, CORE, E, EC, F10, G10, GG10, S10, gen11, load, log, old10, out_dir, peak_gb, save

G = F10.GRAB_G
CD = N.GRAB_C
DEV = GG10.GRAB_DEV
ADC = 32767.0
BLK_250MS = 512


def ctx() -> dict:
    c = GG10.ctx()  # F6.2.8 stage files (splits, channels, X_G, operating points, scored sets), read only
    c["op10"] = old10("ops_grab")
    return c


def f10_person(role: str, p: int) -> dict:
    return G10.load(GG10.path(role, p))


def gf_of(sc: dict, xs: list, check: bool, raws: list | None = None, logb=None) -> tuple[np.ndarray, dict]:
    n = len(sc["trials"])
    gf = np.zeros((n, N.N_G))
    eq = dict(n=0, rf_equal=0, pf_equal=0)
    for j, i in enumerate(sc["trials"]):
        if sc["miss"][j]:
            continue
        lo = int(sc["lo"][j])
        gf[j] = N.g_features(xs[i], lo, CD)
        if check:
            eq["n"] += 1
            eq["rf_equal"] += int(np.array_equal(F10.rail_span(raws[i], lo, G), sc["rf"][j]))
            eq["pf_equal"] += int(np.array_equal(
                F10.plaus_features(F10.filtered(xs[i], DEV.sos, DEV.step), lo, logb, G), sc["pf"][j]))
    return gf, eq


def score_new(c: dict, xs, raws, lab, blk, rank, trials, logb) -> dict:
    """X_G on trials that no earlier card scored (G-F, G-F29): the F6.2.8 scoring, the F6.2.10 rail and
    plausibility features, and the card's features."""
    rec = GG10.make_rec(xs, raws, lab, blk, rank)
    sc = E.score(c["mx"], rec, logb, trials, DEV.step)
    rf, pf = GG10.set_feats(sc, xs, raws, logb)
    s = GG10.slim(sc, rf, pf, logb)
    s["gf"], _ = gf_of(s, xs, False)
    return s


def tk_person(zf, c: dict, role: str, p: int) -> dict:
    """Tg / Kg: reader check and features on the cached F6.2.10 sets (sessions 1-2), and session 3 (G-F29)."""
    ch = c["g1"]["channels"]
    xs, raws, gains, bases, lab, blk, rank = GG10.read_person(zf, p, (1, 2, 3), ch)
    f10 = f10_person(role, p)
    out = dict(role=role, checks={})
    if role == "T":
        out["gf_sets"], out["checks"]["sets"] = [], []
        for s in f10["sets"]:
            g, eq = gf_of(s, xs, True, raws, s["logb"])
            out["gf_sets"].append(g)
            out["checks"]["sets"].append(eq)
        logb1 = f10["sets"][0]["logb"]
    else:
        sx = f10["X"]
        out["gf_X"], out["checks"]["X"] = gf_of(sx, xs, True, raws, sx["logb"])
        logb1 = sx["logb"]
    out["s3"] = score_new(c, xs, raws, lab, blk, rank, np.where(blk == 2)[0], logb1)
    out["s3_inputs"] = None  # raw trials are re-read for the no-signal pass; never stored
    return out


def path(role: str, p: int):
    return out_dir() / "grab" / f"{role}_{p}.pkl"


def tk_pass(c: dict, people: dict | None = None) -> None:
    zf = zipfile.ZipFile(EC.GRAB_ZIP)
    sp = c["sp"]
    people = people or {"T": sp["T"], "K": sp["K"]}
    t0 = time.time()
    for role in ("T", "K"):
        for p in people.get(role, []):
            if not path(role, p).exists():
                save(path(role, p), tk_person(zf, c, role, p))
    log(f"grab Tg / Kg pass complete ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")


# ---------------------------------------------------------------- operating points (prereg 9)

def real_rows_tk(c: dict, T: dict, K: dict) -> tuple[dict, dict]:
    sp, op10 = c["sp"], c["op10"]
    TG = op10["X"]["T"]
    full = np.arange(6)
    Tr = {p: [SC.real_rows(s, g, TG, full, op10) for s, g in zip(f10_person("T", p)["sets"], T[p]["gf_sets"])]
          for p in sp["T"]}
    Kr = {p: SC.real_rows(f10_person("K", p)["X"], K[p]["gf_X"], TG, sp["menus"][f"kg{p}"], op10)
          for p in sp["K"]}
    return Tr, Kr


def op_grab(c: dict, Tr: dict, Kr: dict, name: str) -> dict:
    """Tg sessions 1-2 for floors, the one-class model and e_min; Kg for theta_g and tau_off (CRC floor)."""
    sp = c["sp"]
    FT = np.vstack([r["feat"][SC.active_like(r)] for p in sp["T"] for r in Tr[p]])
    f5T = np.concatenate([r["f5"][SC.active_like(r)] for p in sp["T"] for r in Tr[p]])
    FK = np.vstack([Kr[p]["feat"][SC.active_like(Kr[p])] for p in sp["K"]])
    rule = N.fit_menu(FT, FK)[name]
    e_min = float(np.percentile(f5T, 0.5))
    us = [Kr[p]["u"][Kr[p]["label"] == 0] for p in sp["K"]]
    oks = [N.tau_off_ok(Kr[p]["q10"][Kr[p]["label"] == 0]) for p in sp["K"]]
    tau, k = N.crc_tau(np.concatenate(us), np.concatenate(oks), ALPHA_R)
    return dict(name=name, rule=rule, e_min=e_min, tau_off=tau, exceed=k, n_rest=int(sum(len(u) for u in us)),
                fit=dict(n_T_spans=int(len(FT)), n_K_spans=int(len(FK))))


# ---------------------------------------------------------------- Rg pass (after G-OP grab)

def r_pass(c: dict, gop: dict, people=None) -> None:
    """Rg: features on the reused day-1 / day-29 sets; G-F (session 2) scoring; no-signal sets on G-F; and the
    no-signal sets on G-F29 (Tg, Kg session 3)."""
    zf = zipfile.ZipFile(EC.GRAB_ZIP)
    sp = c["sp"]
    ch = c["g1"]["channels"]
    t0 = time.time()
    rg = sp["R"] if people is None else people.get("R", [])
    for n_done, p in enumerate(rg, 1):
        if path("R", p).exists():
            continue
        xs, raws, gains, bases, lab, blk, rank = GG10.read_person(zf, p, (1, 3), ch)
        f10 = f10_person("R", p)
        out = dict(role="R", gf={})
        for nm in ("day1", "day29", "rebase"):
            out["gf"][nm], _ = gf_of(f10["X"][nm], xs, False)
        logb1 = c["scR"][p]["day1"]["logb"]
        x2, r2, g2, b2, l2, k2, n2 = GG10.read_person(zf, p, (2,), ch)
        out["day8"] = score_new(c, x2, r2, l2, k2, n2, np.arange(len(l2)), logb1)
        out["ns_day8"] = ns_set(x2, r2, g2, b2, l2, logb1, sp["menus"][f"rg{p}"], gop, c, 2, p)
        save(path("R", p), out)
        log(f"grab Rg pass {n_done}/{len(rg)} ({time.time() - t0:.0f} s)")
    tk = {} if people is None else people
    for role, key in (("T", None), ("K", "kg")):
        for p in (sp[role] if people is None else tk.get(role, [])):
            q = out_dir() / "grab" / f"ns29_{role}_{p}.pkl"
            if q.exists():
                continue
            xs, raws, gains, bases, lab, blk, rank = GG10.read_person(zf, p, (3,), ch)
            f10 = f10_person(role, p)
            logb1 = f10["sets"][0]["logb"] if role == "T" else f10["X"]["logb"]
            menu = np.arange(6) if key is None else sp["menus"][f"{key}{p}"]
            save(q, ns_set(xs, raws, gains, bases, lab, logb1, menu, gop, c, 3, p))
    log(f"grab Rg and G-F29 no-signal pass complete ({time.time() - t0:.0f} s, peak RAM {peak_gb():.2f} GB)")


def ns_set(xs, raws, gains, bases, lab, logb, menu, gop, c, set_index: int, p: int) -> dict:
    b_lin = np.exp(logb)
    arm = NE.Arm(c["mx"], c["op10"]["X"]["T"])
    res = {}
    for kind in NE.TEST_KINDS:
        adv = kind in N.ADV_KINDS
        ki = (N.ADV_KINDS if adv else NE.K_KINDS).index(kind)
        rng = gen11("nsd_adv" if adv else "nsd_ns_test", (ki, set_index, p))
        rows = []
        for x, r, gn, bb in zip(xs, raws, gains, bases):
            if adv:
                xp, xr = N.adv_input(kind, x, r, b_lin, rng, ADC, gn, bb, BLK_250MS)
            else:
                xp, xr = F10.ns_new(kind, x, r, b_lin, rng, G.rail, gn, bb, c["op10"]["spec"], G.fs)
            rows.append(NE.evaluate(xp, xr, logb, menu, [arm], c["op10"], dev=DEV, gdev=G, cdev=CD,
                                    sat_src=True)[0])
        res[kind] = np.array(rows)
    _ = lab
    return res


# ---------------------------------------------------------------- lines G1 / G2 and report rows

def grab_summary(c: dict, gop: dict, Tr: dict, Kr: dict) -> dict:
    sp, op10 = c["sp"], c["op10"]
    TG = op10["X"]["T"]
    rule, e_min, tau = gop["rule"], gop["e_min"], gop["tau_off"]
    mg = sp["menus"]
    R = {p: load(path("R", p)) for p in sp["R"]}
    d8 = {p: SC.real_rows(R[p]["day8"], R[p]["day8"]["gf"], TG, mg[f"rg{p}"], op10) for p in sp["R"]}
    out = dict(menu_index=gop["name"], e_min=e_min, tau_off=tau, exceed=gop["exceed"], n_rest=gop["n_rest"],
               fit=gop["fit"], rule=SC.rule_json(rule))
    ns8 = SC.pool([R[p] for p in sp["R"]], "ns_day8")
    t8 = SC.ns_table(ns8, rule, tau, e_min)
    b8, _, _ = SC.blk(d8, rule, tau, e_min, SC.boot(9, 0))
    out["G_F_NS"] = t8
    out["G1"] = dict(pass_=bool(all(t8[k]["pass_"] for k in N.TIER_A)),
                     failing=[k for k in N.TIER_A if not t8[k]["pass_"]], set="GRABMyo Rg day 8 (fresh signal)")
    out["G2"] = dict(pass_=bool(b8["rate"] <= 0.025), **b8, line=0.025, set="GRABMyo Rg day 8 (fresh signal)")
    S8 = SC.stats({p: R[p]["day8"] for p in sp["R"]}, d8, mg, "rg", TG, tau, rule, e_min, ncls=7)
    out["G_F_X_G"] = SC.block(S8, (9, 2), (9, 3), (9, 4), (9, 6))
    ns29 = []
    for role in ("T", "K"):
        for p in sp[role]:
            ns29.append({"s3": load(out_dir() / "grab" / f"ns29_{role}_{p}.pkl")})
    t29 = SC.ns_table(SC.pool(ns29, "s3"), rule, tau, e_min)
    r29 = {}
    for role, key in (("T", None), ("K", "kg")):
        for p in sp[role]:
            s3 = load(path(role, p))["s3"]
            menu = np.arange(6) if key is None else mg[f"{key}{p}"]
            r29[(role, p)] = SC.real_rows(s3, s3["gf"], TG, menu, op10)
    b29, _, _ = SC.blk({i: v for i, v in enumerate(r29.values())}, rule, tau, e_min, SC.boot(9, 5))
    out["report_G_F29"] = dict(NS=t29, M_BLK=b29, note="Tg are fit people of X_G and of the detector; report only")
    for nm, h in (("day1", 16), ("day29", 16)):
        rows = {p: SC.real_rows(f10_person("R", p)["X"][nm], R[p]["gf"][nm], TG, mg[f"rg{p}"], op10)
                for p in sp["R"]}
        sets = {p: f10_person("R", p)["X"][nm] for p in sp["R"]}
        S = SC.stats(sets, rows, mg, "rg", TG, tau, rule, e_min, ncls=7)
        j = (0, 1, 2, 7) if nm == "day1" else (4, 5, 6, 8)
        out[f"report_Rg_{nm}"] = SC.block(S, (h, j[0]), (h, j[1]), (h, j[2]), (h, j[3]))
    _ = (CORE, S10, Kr, Tr)
    return out
