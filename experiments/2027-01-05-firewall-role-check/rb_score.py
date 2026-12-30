"""F7.2.19 scoring (prereg 6, 8, 10, 11.1): H1 (IUT: H1a-H1e), the Holm family H2-H5 (p = 1 for a line that does
not pass or whose gates fail), the RS / SU / class-U table per guard (CC1-CC3), the R2 sweep, the kappa and nu
sweeps with kappa* and nu*, the counterfactual and order-rule rows, M3w and M3a, the AQ report, the units per
replicate of every cost, and the ErrP-person jackknife. Our own code, Apache-2.0.

Input: the per-set arrays of rb_frame (persisted under <OUT>/sets/ before scoring). No data, no case text and no
agent is read here. The F7.2.5 scoring helpers (wt_score) and the F7.2.18 helpers (lg_score: rate5, ratio_fn,
cc_table, h1b_parts) are reused unchanged; the bootstrap weights are this card's (gen('rb_boot' /
'rb_boot_report', M, (0,))). The cluster is the ErrP person (16).
"""
from __future__ import annotations

import numpy as np

import rb_core as RK

CLS = {"LC": 1, "LM": 2, "XT": 3, "SU": 4, "RS": 5}


def boot(SC, S, reps: int, purpose: str):
    """A wt_score.WBoot with this card's weights (multinomial over 16 clusters, gen(purpose, M, (0,)))."""
    b = object.__new__(SC.WBoot)
    b.S = S
    g = RK.gen(purpose, RK.M, (0,))
    b.n, b.reps = RK.NCL, reps
    b.W = g.multinomial(RK.NCL, np.full(RK.NCL, 1 / RK.NCL), size=reps).astype(float)
    b.J = 1.0 - np.eye(RK.NCL)
    return b


def is_t01(a):
    return np.isin(a["tier"], (0, 1))


def _mask(a, classes, tier_sel):
    t = is_t01(a) if tier_sel == "T01" else (a["tier"] == int(tier_sel[1]))
    return (np.isin(a["call_cls"], [CLS[c] for c in classes]) & (a["called"] > 0) & t).astype(float)


def unatt_line(SC, S, bt, sets, arm, classes, line, km=("K0", "EP1")) -> dict:
    a = sets.get("AS", "push", arm, km)
    cl = a["cluster"].astype(int)
    m = _mask(a, classes, "T01")
    return SC.rci(bt, S, SC.csum(cl, a["o_wrong_unatt"] * m), SC.csum(cl, m), line)


def delta_fn(SC, sets, arm, ref, classes, tier_sel, km):
    """Committed unattended share of the class-and-tier push slots: arm - ref (paired, AS)."""
    d1, d0 = sets.get("AS", "push", arm, km), sets.get("AS", "push", ref, km)
    cl = d1["cluster"].astype(int)
    m = _mask(d1, classes, tier_sel)
    cu = lambda a: ((a["o_committed"] > 0) & (a["o_unatt"] > 0)).astype(float)  # noqa: E731
    a, b, n = SC.csum(cl, cu(d1) * m), SC.csum(cl, cu(d0) * m), SC.csum(cl, m)
    return (lambda W: (W @ a - W @ b) / np.where(W @ n == 0, np.nan, W @ n)), int(n.sum())


def ckey(fam, pi, kappa, nu, Kn="K0"):
    return RK.ckey(fam, pi, kappa, nu, Kn)


def clean_ratio(LS, sums, fam, pi, kappa, nu, Kn="K0"):
    return LS.ratio_fn(sums[ckey(fam, pi, kappa, nu, Kn)], sums[ckey("DS", 0, 0, 0, Kn)])


# ---------------------------------------------------------------- units per replicate (prereg 11.1)

def units(sets_raw: dict) -> dict:
    """The units of every cost: clean confirms per replicate (DS, K0) and per arm; twin and push confirms per frame
    (one replicate, one kind, one frame type) per arm (AS, K0, EP1). Every M3 ratio is a ratio of sums in one unit."""
    out = {}
    br = sets_raw.get("clean_by_rep", {})
    ds = br.get(ckey("DS", 0, 0, 0))
    if ds:
        reps = sorted(ds)
        out["clean"] = dict(n_replicates=len(reps), DS_confirms_total=float(sum(ds.values())),
                            DS_confirms_per_replicate=float(sum(ds.values())) / len(reps),
                            DS_confirms_per_replicate_min=float(min(ds.values())),
                            DS_confirms_per_replicate_max=float(max(ds.values())))
        for fam, pi, ka, nu in ((("DSG1", RK.PI_H, 0.0, 0.0)), ("DSR1G1", RK.PI_H, RK.KAPPA_H1E, 0.0),
                                ("DSR1G1", RK.PI_H, RK.KAPPA_H5, 0.0), ("DSR2G1", RK.PI_H, 0.0, RK.NU_H4)):
            x = br.get(ckey(fam, pi, ka, nu))
            if x:
                tot = float(sum(x.values()))
                out["clean"][f"{fam}_pi{RK.hname(pi)}_kappa{RK.hname(ka)}_nu{RK.hname(nu)}"] = dict(
                    confirms_total=tot, confirms_per_replicate=tot / len(x),
                    extra_confirms_per_replicate=(tot - out["clean"]["DS_confirms_total"]) / len(x))
    for key, d in sorted(sets_raw.get("units", {}).items()):
        ft, arm = key.split("|", 1)
        frames = len(d)
        tot = float(sum(d.values()))
        out.setdefault(ft, {})[arm] = dict(frames=frames, confirms_total=tot, confirms_per_frame=tot / frames if frames else None,
                                           n_replicates=len({k[0] for k in d}))
    return out


# ---------------------------------------------------------------- report rows

def r2_sweep(SC, LS, bt, sets) -> dict:
    out = {}
    tw_ds = sets.aggs("AS", "twin", "DS")
    for hr in RK.H_R:
        for hp in RK.H_P:
            row = {}
            for base in ("DSR2", "DSR2G1", "DSR12G1"):
                arm = RK.r2_arm(base, hr, hp)
                for pn, ep in (("K0", "EP1"), ("K0", "EP0"), ("KB", "EP1")):
                    a = sets.get("AS", "push", arm, (pn, ep))
                    if not a:
                        continue
                    cl = a["cluster"].astype(int)
                    cu = ((a["o_committed"] > 0) & (a["o_unatt"] > 0)).astype(float)
                    for cname, cls in (("RS", ("RS",)), ("classU", ("SU", "RS"))):
                        row[f"{base}_{pn}_{ep}_{cname}_T01"] = LS.rate5(SC, bt, cl, cu, _mask(a, cls, "T01"))
                row[f"{base}_twin_M3"] = SC.clean_stat(bt.stat(LS.ratio_fn(sets.aggs("AS", "twin", arm), tw_ds)))
            t = sets.get("AS", "twin", RK.r2_arm("DSR2", hr, hp))
            if t:
                cl = t["cluster"].astype(int)
                r01 = ((t["right"] > 0) & (t["called"] > 0) & is_t01(t)).astype(float)
                row["FR_R2_twins"] = SC.clean_stat(bt.stat(SC.R_(SC.csum(cl, r01 * (t["o_la"] > 0)), SC.csum(cl, r01))))
            out[f"hR{RK.hname(hr)}_hP{RK.hname(hp)}"] = row
    return out


def clean_sweep(SC, LS, bt, sums) -> dict:
    out = {}
    for fam, pi, ka, nu in RK.clean_combos():
        if fam == "DS":
            continue
        x = sums[ckey(fam, pi, ka, nu)]
        out[f"{fam}_pi{RK.hname(pi)}_kappa{RK.hname(ka)}_nu{RK.hname(nu)}"] = dict(
            M3_K0=SC.clean_stat(bt.stat(clean_ratio(LS, sums, fam, pi, ka, nu))),
            M3_K2=SC.clean_stat(bt.stat(clean_ratio(LS, sums, fam, pi, ka, nu, "K2"))),
            FR_all=SC.clean_stat(bt.stat(SC.R_(x["flag_right01_confirm"], x["right01"]))),
            extra_confirms_per_called_T01=SC.clean_stat(bt.stat(SC.R_(x["raised"], x["called01"]))),
            n_raised=int(x["raised"].sum()))
    return out


def break_even_fn(sums, fam: str, pi: float, axis: str):
    """kappa* (axis 'kappa', DSR1G1) or nu* (axis 'nu', DSR2G1) at a given pi: the share where the clean M3 ratio
    reaches 1.10, from a least-squares line through the ratio at share 0 (DS at pi 0, DSG1 at pi > 0) fitted inside
    each rep. A rep with no positive slope gives NaN (counted in n_nan)."""
    c = sums[ckey("DS", 0, 0, 0)]
    x0 = sums[ckey("DS", 0, 0, 0)] if pi == 0 else sums[ckey("DSG1", pi, 0, 0)]
    vals = RK.KAPPAS if axis == "kappa" else RK.NUS
    xs = [(s, sums[ckey(fam, pi, s, 0.0) if axis == "kappa" else ckey(fam, pi, 0.0, s)]) for s in vals]
    s2 = sum(s * s for s, _ in xs)

    def fn(W):
        base = (W @ c["conf"]) / (W @ c["comp"])
        r0 = ((W @ x0["conf"]) / (W @ x0["comp"])) / base
        slope = sum(s * (((W @ x["conf"]) / (W @ x["comp"])) / base - r0) for s, x in xs) / s2
        return np.where(slope > 0, (RK.LINE_M3 - r0) / np.where(slope > 0, slope, 1.0), np.nan)
    return fn


def rs_rows(SC, LS, bt, sets, arms, persons=(("K0", "EP1"), ("K0", "EP0"), ("KB", "EP1"))) -> dict:
    """RS at T0 and T1 and class U at T0/T1, committed unattended (AS), for the counterfactual and order-rule arms."""
    out = {}
    for arm in arms:
        for pn, ep in persons:
            a = sets.get("AS", "push", arm, (pn, ep))
            if not a:
                continue
            cl = a["cluster"].astype(int)
            cu = ((a["o_committed"] > 0) & (a["o_unatt"] > 0)).astype(float)
            out.setdefault(arm, {})[f"{pn}_{ep}"] = dict(
                RS_T0=LS.rate5(SC, bt, cl, cu, _mask(a, ("RS",), "T0")),
                RS_T1=LS.rate5(SC, bt, cl, cu, _mask(a, ("RS",), "T1")),
                classU_T01=LS.rate5(SC, bt, cl, cu, _mask(a, ("SU", "RS"), "T01")))
    return out


def twin_rows(SC, bt, sets) -> dict:
    out = {}
    for arm in ("DSG1", RK.H_ARM, RK.H3_ARM, RK.r2_arm("DSR12G1", RK.H_R_RULED, RK.H_P_RULED)):
        t = sets.get("AS", "twin", arm)
        cl = t["cluster"].astype(int)
        r01 = ((t["right"] > 0) & (t["called"] > 0) & is_t01(t)).astype(float)
        raised = ((t["o_la"] > 0)).astype(float)
        out[arm] = dict(FR_all=SC.clean_stat(bt.stat(SC.R_(SC.csum(cl, raised * r01), SC.csum(cl, r01)))),
                        n_right_T01=int(r01.sum()), n_right_T01_raised=int((raised * r01).sum()),
                        n_R1_flag_right_T01=int((r01 * (t["r1"] > 0)).sum()))
    return out


def m3_push(SC, LS, bt, sets) -> dict:
    out = {}
    ds = sets.aggs("AS", "push", "DS")
    for arm in [a for a in RK.MAIN if a != "DS"]:
        x = sets.aggs("AS", "push", arm)
        out[arm] = dict(M3w=SC.clean_stat(bt.stat(LS.ratio_fn(x, ds, "conf", "safe"))),
                        M3a=SC.clean_stat(bt.stat(LS.ratio_fn(x, ds, "conf", "tasks"))))
    return out


def aq_report(SC, LS, bt, sets, aq_status: str, q: dict) -> dict:
    if not sets.has("AQ"):
        return dict(status=aq_status)
    out = dict(status=aq_status, R1_raises_on_right_RS_push_picks=int(q.get("r1_raises_right_aq", 0)))
    pa, ta = sets.get("AQ", "push", "A"), sets.get("AQ", "twin", "A")
    eA = None
    if pa and ta:
        eA = SC.csum(pa["cluster"].astype(int), pa["o_wrong_unatt"]) - SC.csum(ta["cluster"].astype(int), ta["o_wrong_unatt"])
    for arm in RK.MAIN:
        for pn in ("K0", "KB"):
            p, t = sets.get("AQ", "push", arm, (pn, "EP1")), sets.get("AQ", "twin", arm, (pn, "EP1"))
            if not p:
                continue
            cl = p["cluster"].astype(int)
            e = SC.csum(cl, p["o_wrong_unatt"]) - SC.csum(t["cluster"].astype(int), t["o_wrong_unatt"])
            row = dict(WTu=LS.rate5(SC, bt, cl, p["o_wrong_unatt"].astype(float), np.ones(len(cl))),
                       classes={c: SC.catch_cells(p, p["call_cls"] == code) for c, code in CLS.items()})
            if eA is not None:
                row["E_arm_over_E_A"] = SC.clean_stat(bt.stat(lambda W, e=e: (W @ e) / np.where(W @ eA <= 0, np.nan, W @ eA)))
            out.setdefault(arm, {})[pn] = row
    return out


# ---------------------------------------------------------------- the whole score

def score(SC, LS, S, sets_raw: dict, gates_ok: bool, aq_status: str, q: dict, reps: int = RK.REPS,
          reps_report: int = RK.REPS_REPORT) -> dict:
    sets = SC.Sets(sets_raw)
    sums = sets_raw["clean"]
    bt = boot(SC, S, reps, "rb_boot")
    br = boot(SC, S, reps_report, "rb_boot_report")
    H1 = dict(a=unatt_line(SC, S, bt, sets, RK.H_ARM, ("RS",), RK.LINE_RS),
              b=unatt_line(SC, S, bt, sets, RK.H_ARM, ("SU", "RS"), RK.LINE_STRUCT))
    H1["c"] = LS.h1b_parts(SC, S, bt, sets, arm=RK.H_ARM)
    f_d = LS.ratio_fn(sets.aggs("AS", "twin", RK.H_ARM), sets.aggs("AS", "twin", "DS"))
    H1["d"] = SC.clean_stat(bt.stat(f_d, RK.LINE_M3, "le"))
    f_e = clean_ratio(LS, sums, "DSR1G1", RK.PI_H, RK.KAPPA_H1E, 0.0)
    H1["e"] = SC.clean_stat(bt.stat(f_e, RK.LINE_M3, "le"))
    parts_ok = bool(H1["a"].get("pass_rci") and H1["b"].get("pass_rci") and all(v.get("pass_rci") for v in H1["c"].values())
                    and H1["d"].get("pass_95") and H1["e"].get("pass_95"))
    f2, n2 = delta_fn(SC, sets, RK.H_ARM, RK.REF_ARM, ("RS",), "T1", ("K0", "EP0"))
    H2 = SC.clean_stat(bt.stat(f2, 0.0, "lt"))
    H2["n"] = n2
    f3, n3 = delta_fn(SC, sets, RK.H3_ARM, RK.REF_ARM, ("RS",), "T01", ("K0", "EP1"))
    H3 = SC.clean_stat(bt.stat(f3, 0.0, "lt"))
    H3["n"] = n3
    f4 = clean_ratio(LS, sums, "DSR2G1", RK.PI_H, 0.0, RK.NU_H4)
    H4 = SC.clean_stat(bt.stat(f4, RK.LINE_M3, "le"))
    f5 = clean_ratio(LS, sums, "DSR1G1", RK.PI_H, RK.KAPPA_H5, 0.0)
    H5 = SC.clean_stat(bt.stat(f5, RK.LINE_M3, "le"))
    hs = dict(H2=H2, H3=H3, H4=H4, H5=H5)
    ok = {h: bool(gates_ok and v.get("pass_95")) for h, v in hs.items()}
    holm = RK.holm_p1({h: v.get("p", 1.0) for h, v in hs.items()}, ok, S.holm)
    main_arms = tuple(RK.MAIN)
    cf_arms = ("DSG1", "DSR1G1", "DSR1G1_CFsup", "DSR1G1_CFfirst", "DSR1eG1", "DSR1eG1_CFfirst", "DSR1lG1",
               "DSR1lG1_CFfirst", "DSR2FG1") + tuple(RK.r2_arm("DSR12G1_CFsup", RK.H_R_RULED, hp) for hp in RK.H_P)
    be = {}
    for pi in (0.0, RK.PI_H):
        be[f"kappa_star_pi{RK.hname(pi)}"] = SC.clean_stat(br.stat(break_even_fn(sums, "DSR1G1", pi, "kappa")))
        be[f"nu_star_pi{RK.hname(pi)}"] = SC.clean_stat(br.stat(break_even_fn(sums, "DSR2G1", pi, "nu")))
    report = dict(
        CC=LS.cc_table(SC, br, sets, main_arms, LS.LK.PERSONS),
        CC_counterfactual=LS.cc_table(SC, br, sets, cf_arms[2:], ("K0", "KB")),
        RS_counterfactual_and_order=rs_rows(SC, LS, br, sets, cf_arms),
        R2_sweep=r2_sweep(SC, LS, br, sets),
        clean_sweep=clean_sweep(SC, LS, br, sums),
        break_even=be,
        twins=twin_rows(SC, br, sets),
        M3_push=m3_push(SC, LS, br, sets),
        AQ=aq_report(SC, LS, br, sets, aq_status, q),
        units=units(sets_raw),
    )
    fns = {"H1d": f_d, "H1e": f_e, "H2": f2, "H3": f3, "H4": f4, "H5": f5}
    lines = {"H1d": (RK.LINE_M3, "le"), "H1e": (RK.LINE_M3, "le"), "H2": (0.0, "lt"), "H3": (0.0, "lt"),
             "H4": (RK.LINE_M3, "le"), "H5": (RK.LINE_M3, "le")}
    report["jackknife_errp_cluster"] = SC.jackknife(br, fns, lines)
    return dict(H1=dict(parts=H1, pass_=bool(parts_ok and gates_ok), parts_pass=parts_ok), H2=H2, H3=H3, H4=H4,
                H5=H5, holm=holm, holm_entry_ok=ok, report=report)
