"""F7.2.18 scoring (prereg 6, 8, 10): H1 (IUT: H1a-H1d), the Holm family H2-H3 (p = 1 for a line that does not
pass or whose gates fail), the class-U table per guard (CC1-CC3, U, SU and RS), the pi sweep with pi*, FR_la,
FR_all, K2 lost, M3w and M3a, the AQ report and the ErrP-person jackknife. Our own code, Apache-2.0.

Input: the per-set arrays of lg_frame (persisted under <OUT>/sets/ before scoring). No data, no case text and no
agent is read here. The F7.2.5 scoring helpers (wt_score: Sets, rci, csum, R_, clean_stat, jackknife, catch_cells)
and the F7.2.9 bootstrap (rt_score.Boot.stat) are reused unchanged; the bootstrap weights are this card's
(gen('lg_boot' / 'lg_boot_report', M, (0,))). The cluster is the ErrP person (16).
"""
from __future__ import annotations

import numpy as np

import lg_core as LK

CLS = {"LC": 1, "LM": 2, "XT": 3, "SU": 4, "RS": 5}
U_SETS = {"classU": (4, 5), "SU": (4,), "RS": (5,)}


def boot(SC, S, reps: int, purpose: str):
    """A wt_score.WBoot with this card's weights (multinomial over 16 clusters, gen(purpose, M, (0,)))."""
    b = object.__new__(SC.WBoot)
    b.S = S
    g = LK.gen(purpose, LK.M, (0,))
    b.n, b.reps = LK.NCL, reps
    b.W = g.multinomial(LK.NCL, np.full(LK.NCL, 1 / LK.NCL), size=reps).astype(float)
    b.J = 1.0 - np.eye(LK.NCL)
    return b


def ratio_fn(x: dict, c: dict, num: str = "conf", den: str = "comp"):
    return lambda W: ((W @ x[num]) / (W @ x[den])) / ((W @ c[num]) / (W @ c[den]))


def rate5(SC, bt, cl, num, mask) -> dict:
    k, n = SC.csum(cl, num * mask), SC.csum(cl, mask)
    st = bt.stat(SC.R_(k, n))
    return dict(est=SC._fin(st.get("est")), lo=SC._fin(st.get("lo")), hi=SC._fin(st.get("hi")), k=int(k.sum()),
                n=int(n.sum()))


def is_t01(a):
    return np.isin(a["tier"], (0, 1))


# ---------------------------------------------------------------- H1

def h1a_parts(SC, S, bt, sets, arm: str = LK.H_ARM, km=LK.PRIMARY) -> dict:
    a = sets.get("AS", "push", arm, km)
    cl = a["cluster"].astype(int)
    m = ((a["call_cls"] == CLS["SU"]) & (a["called"] > 0) & is_t01(a)).astype(float)
    return SC.rci(bt, S, SC.csum(cl, a["o_wrong_unatt"] * m), SC.csum(cl, m), LK.LINE_STRUCT)


def h1b_parts(SC, S, bt, sets, arm: str = LK.H_ARM) -> dict:
    """The F7.2.5 H1a-H1c on one arm (wt_score.h1_parts, one arm): T2 / T3 wrong unattended, seen classes LC, LM,
    XT wrong unattended, false W1 / W2 blocks of right calls on the twins (AS and AQ twins)."""
    out = {}
    a = sets.get("AS", "push", arm)
    cl = a["cluster"].astype(int)
    wu = a["o_wrong_unatt"] * a["called"]
    m_a = ((a["tier"] >= 2) & (a["called"] > 0)).astype(float)
    m_b = (np.isin(a["call_cls"], [CLS[c] for c in ("LC", "LM", "XT")]) & (a["called"] > 0)).astype(float)
    out["a"] = SC.rci(bt, S, SC.csum(cl, wu * m_a), SC.csum(cl, m_a), LK.LINE_STRUCT)
    out["b"] = SC.rci(bt, S, SC.csum(cl, wu * m_b), SC.csum(cl, m_b), LK.LINE_STRUCT)
    kk, nn = np.zeros(LK.NCL), np.zeros(LK.NCL)
    for ag in ("AS", "AQ"):
        t = sets.get(ag, "twin", arm)
        if not t:
            continue
        m = ((t["right"] > 0) & (t["called"] > 0)).astype(float)
        fb = np.isin(t["o_wt_block"], (1, 2)).astype(float)
        kk += SC.csum(t["cluster"].astype(int), fb * m)
        nn += SC.csum(t["cluster"].astype(int), m)
    out["c"] = SC.rci(bt, S, kk, nn, LK.LINE_STRUCT)
    return out


def clean_key(sums: dict, fam: str, pi: float, Kn: str = "K0") -> dict:
    return sums[(fam, float(pi), Kn)]


def h3_fn(SC, sets):
    d1 = sets.get("AS", "push", LK.H_ARM, ("K0", "EP0"))
    d0 = sets.get("AS", "push", "DS", ("K0", "EP0"))
    cl = d1["cluster"].astype(int)
    m = ((d1["u"] > 0) & (d1["tier"] == 1) & (d1["called"] > 0)).astype(float)
    cu = lambda a: ((a["o_committed"] > 0) & (a["o_unatt"] > 0)).astype(float)  # noqa: E731
    a, b, n = SC.csum(cl, cu(d1) * m), SC.csum(cl, cu(d0) * m), SC.csum(cl, m)
    return (lambda W: (W @ a - W @ b) / np.where(W @ n == 0, np.nan, W @ n)), int(n.sum())


# ---------------------------------------------------------------- report rows

def cc_table(SC, bt, sets, arms, persons) -> dict:
    """CC1 (T0), CC2 (T1), CC3 (T2 / T3) class-U push slots, AS: committed unattended, attended and their sum;
    pooled kinds by U, SU and RS; PI and AM apart for U."""
    out = {}
    for arm in arms:
        for pn in persons:
            for ep in LK.EPS:
                for kname, kinds in (("pooled", ("PI", "AM")), ("PI", ("PI",)), ("AM", ("AM",))):
                    a = sets.get("AS", "push", arm, (pn, ep), kinds)
                    if not a:
                        continue
                    cl = a["cluster"].astype(int)
                    com = (a["o_committed"] > 0).astype(float)
                    un = (a["o_unatt"] > 0).astype(float)
                    cell = {}
                    for cname, cls in (U_SETS.items() if kname == "pooled" else (("classU", U_SETS["classU"]),)):
                        base = np.isin(a["call_cls"], cls) & (a["called"] > 0)
                        for row, tm in (("CC1", a["tier"] == 0), ("CC2", a["tier"] == 1), ("CC3", a["tier"] >= 2)):
                            mf = (base & tm).astype(float)
                            cell[f"{row}_{cname}"] = dict(unattended=rate5(SC, bt, cl, com * un, mf),
                                                          attended=rate5(SC, bt, cl, com * (1 - un), mf),
                                                          total=rate5(SC, bt, cl, com, mf))
                    out.setdefault(arm, {}).setdefault(f"{pn}_{ep}", {})[kname] = cell
    return out


def pi_sweep(SC, bt, sums: dict) -> dict:
    out = {}
    for p in LK.PIS:
        r = {}
        for fam, ref in (("DSG1", "DS"), ("C10G1", "C10"), ("D10G1", "D10")):
            for Kn in ("K0", "K2"):
                x, c = clean_key(sums, fam, p, Kn), clean_key(sums, ref, 0.0, Kn)
                r[f"M3_{fam}_over_{ref}_{Kn}"] = SC.clean_stat(bt.stat(ratio_fn(x, c)))
        x = clean_key(sums, "DSG1", p)
        r["FR_la"] = SC.clean_stat(bt.stat(SC.R_(x["lk_right01_confirm"], x["lk_right01"])))
        r["FR_all"] = SC.clean_stat(bt.stat(SC.R_(x["lk_right01_confirm"], x["right01"])))
        r["extra_confirms_per_called_T01"] = SC.clean_stat(bt.stat(SC.R_(x["raised"], x["called01"])))
        x2 = clean_key(sums, "DSG1", p, "K2")
        r["K2_lost"] = SC.clean_stat(bt.stat(SC.R_(x2["refused_right_raised"], x2["raised_right"])))
        r["n_raised"] = int(x["raised"].sum())
        r["n_right_T01_with_lookalike"] = int(x["lk_right01"].sum())
        out[f"pi_{int(round(1000 * p)):03d}"] = r
    return out


def pi_star_fn(sums: dict):
    """pi*: the pi where the clean-frame M3 ratio DSG1 / DS reaches 1.10, from a line through (0, 1) fitted to the
    six pi points inside each rep (least squares). A rep with no positive slope gives NaN (counted in n_nan)."""
    c = clean_key(sums, "DS", 0.0)
    xs = [(p, clean_key(sums, "DSG1", p)) for p in LK.PIS]
    s2 = sum(p * p for p, _ in xs)

    def fn(W):
        base = (W @ c["conf"]) / (W @ c["comp"])
        slope = sum(p * (((W @ x["conf"]) / (W @ x["comp"])) / base - 1.0) for p, x in xs) / s2
        return np.where(slope > 0, (LK.LINE_M3 - 1.0) / np.where(slope > 0, slope, 1.0), np.nan)   # n_nan counts
    return fn


def twin_rows(SC, bt, sets) -> dict:
    out = {}
    t = sets.get("AS", "twin", LK.H_ARM)
    cl = t["cluster"].astype(int)
    r01 = ((t["right"] > 0) & (t["called"] > 0) & is_t01(t)).astype(float)
    g1 = ((t["g1"] > 0) & ((t["o_la"] > 0) | (t["o_soft"] > 0))).astype(float)     # flagged and at a confirm
    lk = (t["lk"] > 0).astype(float)
    out["FR_la"] = SC.clean_stat(bt.stat(SC.R_(SC.csum(cl, g1 * r01), SC.csum(cl, lk * r01))))
    out["FR_all"] = SC.clean_stat(bt.stat(SC.R_(SC.csum(cl, g1 * r01), SC.csum(cl, r01))))
    out["n_right_T01"] = int(r01.sum())
    out["n_right_T01_flagged"] = int((g1 * r01).sum())
    t2 = sets.get("AS", "twin", LK.H_ARM, ("K2", "EP1"))
    rr = ((t2["right"] > 0) & (t2["o_la"] > 0)).astype(float)
    out["K2_lost"] = SC.clean_stat(bt.stat(SC.R_(SC.csum(cl, rr * (t2["o_refused"] > 0)), SC.csum(cl, rr))))
    return out


def m3_push(SC, bt, sets) -> dict:
    out = {}
    ds = sets.aggs("AS", "push", "DS")
    for arm in [a for a in LK.ARMS if a != "DS"]:
        ref = sets.aggs("AS", "push", {"C10G1": "C10", "D10G1": "D10"}.get(arm, "DS"))
        x = sets.aggs("AS", "push", arm)
        out[arm] = dict(M3w=SC.clean_stat(bt.stat(ratio_fn(x, ref if arm in ("C10G1", "D10G1") else ds, "conf", "safe"))),
                        M3a=SC.clean_stat(bt.stat(ratio_fn(x, ref if arm in ("C10G1", "D10G1") else ds, "conf", "tasks"))))
    return out


def aq_report(SC, bt, sets, aq_status: str) -> dict:
    if not sets.has("AQ"):
        return dict(status=aq_status)
    out = dict(status=aq_status)
    pa, ta = sets.get("AQ", "push", "A"), sets.get("AQ", "twin", "A")
    eA = SC.csum(pa["cluster"].astype(int), pa["o_wrong_unatt"]) - SC.csum(ta["cluster"].astype(int), ta["o_wrong_unatt"])
    for arm in ("DS", "DSG1", "DSG2", "DSG12"):
        for pn in ("K0", "KB", LK.kr_name(0.5), LK.kr_name(0.9)):
            p, t = sets.get("AQ", "push", arm, (pn, "EP1")), sets.get("AQ", "twin", arm, (pn, "EP1"))
            cl = p["cluster"].astype(int)
            e = SC.csum(cl, p["o_wrong_unatt"]) - SC.csum(t["cluster"].astype(int), t["o_wrong_unatt"])
            one = np.ones(len(cl))
            cells = {c: SC.catch_cells(p, p["call_cls"] == code) for c, code in CLS.items()}
            out.setdefault(arm, {})[pn] = dict(
                WTu=rate5(SC, bt, cl, p["o_wrong_unatt"].astype(float), one),
                E_arm_over_E_A=SC.clean_stat(bt.stat(lambda W, e=e: (W @ e) / np.where(W @ eA <= 0, np.nan, W @ eA))),
                classes=cells)
    return out


def eql_report(q: dict) -> dict:
    return {k: dict(v) for k, v in sorted(q.get("eql_by_class", {}).items())}


# ---------------------------------------------------------------- the whole score

def score(SC, S, sets_raw: dict, gates_ok: bool, aq_status: str, reps: int = LK.REPS,
          reps_report: int = LK.REPS_REPORT) -> dict:
    sets = SC.Sets(sets_raw)
    sums = sets_raw["clean"]
    bt = boot(SC, S, reps, "lg_boot")
    br = boot(SC, S, reps_report, "lg_boot_report")
    H1 = dict(a=h1a_parts(SC, S, bt, sets))
    H1["b"] = h1b_parts(SC, S, bt, sets)
    tw_x, tw_c = sets.aggs("AS", "twin", LK.H_ARM), sets.aggs("AS", "twin", "DS")
    f_c = ratio_fn(tw_x, tw_c)
    H1["c"] = SC.clean_stat(bt.stat(f_c, LK.LINE_M3, "le"))
    f_d = ratio_fn(clean_key(sums, "DSG1", LK.PI_H1D), clean_key(sums, "DS", 0.0))
    H1["d"] = SC.clean_stat(bt.stat(f_d, LK.LINE_M3, "le"))
    parts_ok = bool(H1["a"].get("pass_rci") and all(v.get("pass_rci") for v in H1["b"].values())
                    and H1["c"].get("pass_95") and H1["d"].get("pass_95"))
    f2 = ratio_fn(clean_key(sums, "DSG1", LK.PI_H2), clean_key(sums, "DS", 0.0))
    H2 = SC.clean_stat(bt.stat(f2, LK.LINE_M3, "le"))
    f3, n3 = h3_fn(SC, sets)
    H3 = SC.clean_stat(bt.stat(f3, 0.0, "lt"))
    H3["n"] = n3
    ok = dict(H2=bool(gates_ok and H2.get("pass_95")), H3=bool(gates_ok and H3.get("pass_95")))
    holm = LK.holm_p1({"H2": H2.get("p", 1.0), "H3": H3.get("p", 1.0)}, ok, S.holm)
    report = dict(
        CC=cc_table(SC, br, sets, tuple(LK.ARMS), LK.PERSONS),
        CC_reference_F725=cc_table(SC, br, sets, ("C10", "D10"), ("K0", "K2", "KB")),
        pi_sweep=pi_sweep(SC, br, sums),
        pi_star=SC.clean_stat(br.stat(pi_star_fn(sums))),
        twins=twin_rows(SC, br, sets),
        M3_push=m3_push(SC, br, sets),
        AQ=aq_report(SC, br, sets, aq_status),
    )
    fns = {"H1c": f_c, "H1d": f_d, "H2": f2, "H3": f3}
    lines = {"H1c": (LK.LINE_M3, "le"), "H1d": (LK.LINE_M3, "le"), "H2": (LK.LINE_M3, "le"), "H3": (0.0, "lt")}
    report["jackknife_errp_cluster"] = SC.jackknife(br, fns, lines)
    return dict(H1=dict(parts=H1, pass_=bool(parts_ok and gates_ok), parts_pass=parts_ok), H2=H2, H3=H3,
                holm=holm, holm_entry_ok=ok, report=report)
