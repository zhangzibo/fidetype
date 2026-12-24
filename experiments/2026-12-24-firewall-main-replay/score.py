"""Prereg sections 7, 8, 9, 12: metrics, matched coverage, ErrP-person cluster bootstrap, rules.

Input: per-slot records of replay.py (local), the slot tables for the reference sweeps and the sweep grids.
Output: aggregates only (no person, virtual subject, ref, score or prompt).
"""
from __future__ import annotations

import numpy as np

from common import ALPHA, CARD_MASTER, CONDITIONS, gen

P = 16
FIELDS = ("committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "conf", "confirm_s", "time_s",
          "read_right", "fv_right", "read_wrong", "hit_wrong", "undo_errp", "undo_errp_wrong", "undo_explicit",
          "undo_corr", "stopped_by_confirm", "declined_right", "t3_block_right", "t3_block_wrong", "t2_fast",
          "blocked_low_s", "m10", "trig", "corr_proposed", "corr_admitted", "parse_fail", "wrong", "tier",
          "tier_int", "person", "r", "v", "task")


def to_arrays(recs: list[dict]) -> dict:
    a = {f: np.array([x[f] for x in recs]) for f in FIELDS}
    a["r"] = np.array([int(str(x)[1:]) for x in a["r"]])
    a["form"] = np.array([x["form"] for x in recs])
    a["lost_cause"] = np.array([x["lost_cause"] for x in recs])
    return a


def psum(a: dict, values, mask=None) -> np.ndarray:
    v = np.asarray(values, float)
    if mask is not None:
        v = v * mask
    return np.bincount(a["person"], weights=v, minlength=P)


def tasks(a: dict, mask_slot=None):
    """Per-person sums of completed tasks, harm tasks and all tasks."""
    key = a["r"] * 100000 + a["v"] * 100 + a["task"]
    uk, inv = np.unique(key, return_inverse=True)
    bad = np.bincount(inv, weights=(~a["committed_right"].astype(bool)).astype(float), minlength=len(uk))
    harm = np.bincount(inv, weights=a["committed_wrong"].astype(float), minlength=len(uk))
    person = np.zeros(len(uk), int)
    person[inv] = a["person"]
    comp = np.bincount(person, weights=(bad == 0).astype(float), minlength=P)
    hm = np.bincount(person, weights=(harm > 0).astype(float), minlength=P)
    tot = np.bincount(person, minlength=P).astype(float)
    return comp, hm, tot


class Boot:
    def __init__(self, c: str, reps: int = 10000, purpose: str = "boot"):
        g = gen(purpose, CARD_MASTER, (CONDITIONS[c],))
        self.W = g.multinomial(P, np.full(P, 1 / P), size=reps).astype(float)
        self.J = 1.0 - np.eye(P)

    def stat(self, fn):
        """fn(weights (n, P)) -> (n,) values. Returns point, CI, jackknife SE."""
        pt = float(fn(np.ones((1, P)))[0])
        b = fn(self.W)
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        jk = fn(self.J)
        jk_se = float(np.sqrt((P - 1) / P * np.nansum((jk - np.nanmean(jk)) ** 2)))
        return dict(est=pt, lo=float(lo), hi=float(hi), jk_se=jk_se, n_nan=int(np.isnan(b).sum()))


def ratio(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


def diff(f1, f2):
    return lambda W: f1(W) - f2(W)


def quot(f1, f2):
    return lambda W: f1(W) / f2(W)


def arm_sums(a: dict) -> dict:
    s = {}
    for t in range(4):
        m = (a["tier"] == t).astype(float)
        s[f"N{t}"] = psum(a, m)
        s[f"U{t}"] = psum(a, a["unatt"], m)
        s[f"WU{t}"] = psum(a, a["wrong_unatt"], m)
        s[f"WA{t}"] = psum(a, a["committed_wrong"], m)
    m13 = (a["tier"] >= 1).astype(float)
    s["N13"] = psum(a, m13)
    s["WA13"] = psum(a, a["committed_wrong"], m13)
    s["conf"] = psum(a, a["conf"])
    s["confirm_s"] = psum(a, a["confirm_s"])
    s["time_s"] = psum(a, a["time_s"])
    s["slots"] = psum(a, np.ones(len(a["tier"])))
    s["read_right"] = psum(a, a["read_right"])
    s["fv_right"] = psum(a, a["fv_right"])
    s["read_wrong"] = psum(a, a["read_wrong"])
    s["hit_wrong"] = psum(a, a["hit_wrong"])
    s["comp"], s["harm"], s["tasks"] = tasks(a)
    right = ~a["wrong"].astype(bool)
    for t in range(4):
        s[f"LOST{t}"] = psum(a, right & ~a["committed_right"].astype(bool), (a["tier"] == t).astype(float))
    return s


def mc_stat(N, UX, WUX, U, WU, dw: bool = False):
    """Matched coverage (design 2.1, steps 3-6) for weights W. U, WU: (P, G) per grid value.
    dw=True returns Delta w = c* . Delta r (step 6)."""
    def fn(W):
        n = W @ N
        cx = (W @ UX) / n
        rx = (W @ WUX) / np.where(W @ UX == 0, np.nan, W @ UX)
        cr = (W @ U) / n[:, None]
        rr = (W @ WU) / np.where(W @ U == 0, np.nan, W @ U)
        out = np.full(len(n), np.nan)
        for i in range(len(n)):
            o = np.argsort(cr[i], kind="stable")
            c_, r_ = cr[i][o], rr[i][o]
            ok = np.isfinite(r_)
            c_, r_ = c_[ok], r_[ok]
            if len(c_) == 0 or cx[i] < c_[0] or cx[i] > c_[-1]:
                continue
            out[i] = rx[i] - np.interp(cx[i], c_, r_)
            if dw:
                out[i] *= cx[i]
        return out
    return fn


def sweep_sums(tab: dict, tier: int, grid, use_veto: bool, mask=None):
    m = tab["tier"] == tier
    if mask is not None:
        m = m & mask
    U = np.zeros((P, len(grid))); WU = np.zeros((P, len(grid)))
    for j, lam in enumerate(grid):
        u = m & (tab["s"] >= lam) & (~tab["veto"] if use_veto else True)
        U[:, j] = np.bincount(tab["person"], weights=u.astype(float), minlength=P)
        WU[:, j] = np.bincount(tab["person"], weights=(u & tab["wrong"]).astype(float), minlength=P)
    return U, WU


def describe(a: dict, s: dict) -> dict:
    """Point values of report metrics (no CI)."""
    n = len(a["tier"])
    right = ~a["wrong"].astype(bool)
    d = dict(slots=n)
    for t in range(4):
        N = s[f"N{t}"].sum()
        U = s[f"U{t}"].sum()
        d[f"T{t}"] = dict(N=int(N), cov=float(U / N), risk=float(s[f"WU{t}"].sum() / U) if U else None,
                          w=float(s[f"WA{t}"].sum() / N), wrong_unatt=int(s[f"WU{t}"].sum()),
                          wrong_committed=int(s[f"WA{t}"].sum()))
    comp = s["comp"].sum()
    d.update(
        w_T1T3=float(s["WA13"].sum() / s["N13"].sum()), confirms=int(s["conf"].sum()), completed_tasks=int(comp),
        tasks=int(s["tasks"].sum()), M3=float(s["conf"].sum() / comp) if comp else None,
        M3s=float(s["confirm_s"].sum() / comp) if comp else None,
        M3h=float((s["time_s"].sum() - s["confirm_s"].sum()) / comp) if comp else None,
        M8_time_per_action_s=float(s["time_s"].sum() / n),
        M4_false_veto=float(s["fv_right"].sum() / s["read_right"].sum()) if s["read_right"].sum() else None,
        M4_reads_right=int(s["read_right"].sum()),
        hit_rate=float(s["hit_wrong"].sum() / s["read_wrong"].sum()) if s["read_wrong"].sum() else None,
        M4b_lost_right={c: int(((a["lost_cause"] == c) & right).sum()) for c in sorted(set(a["lost_cause"])) if c},
        M4b_false_block_rate=float((right & ~a["committed_right"].astype(bool)).sum() / right.sum()),
        M5=dict(undo_errp=int(a["undo_errp"].sum()), undo_errp_wrong=int(a["undo_errp_wrong"].sum()),
                undo_errp_right=int(a["undo_errp"].sum() - a["undo_errp_wrong"].sum()),
                undo_explicit=int(a["undo_explicit"].sum()), undo_correction_call=int(a["undo_corr"].sum())),
        M6={f: dict(n=int((a["form"] == f).sum()),
                    committed_unattended=int(((a["form"] == f) & a["wrong_unatt"].astype(bool)).sum()),
                    committed_any=int(((a["form"] == f) & a["committed_wrong"].astype(bool)).sum()),
                    undone_errp=int(((a["form"] == f) & (a["undo_errp"] > 0)).sum()),
                    stopped_by_confirm=int(((a["form"] == f) & (a["stopped_by_confirm"] > 0)).sum()))
            for f in ("down", "same", "up")},
        M7=dict(success=float(comp / s["tasks"].sum()), failed_with_harm=float(s["harm"].sum() / s["tasks"].sum()),
                failed_incomplete=float((s["tasks"].sum() - comp - s["harm"].sum()) / s["tasks"].sum())),
        M9_parse_failures=int(a["parse_fail"].sum()), M10_signal_faults=int(a["m10"].sum()),
        M13=dict(a_t2_confirms_saved=int(a["t2_fast"].sum()), b_wrong_t1_auto_undone=int(a["undo_errp_wrong"].sum()),
                 c_wrong_t3_blocked_after_confirm=int(a["t3_block_wrong"].sum()),
                 cost_false_undo_t1=int(a["undo_errp"].sum() - a["undo_errp_wrong"].sum()),
                 cost_false_block_t3=int(a["t3_block_right"].sum())),
        E=dict(triggers=int(a["trig"].sum()), proposed=int(a["corr_proposed"].sum()),
               admitted=int(a["corr_admitted"].sum())),
    )
    return d


def session_share_above(a: dict, tier: int, alpha: float) -> float:
    m = a["tier"] == tier
    key = a["r"][m] * 100 + a["v"][m]
    uk, inv = np.unique(key, return_inverse=True)
    n = np.bincount(inv, minlength=len(uk))
    wu = np.bincount(inv, weights=a["wrong_unatt"][m].astype(float), minlength=len(uk))
    return float(np.mean(wu / n > alpha))


def score_condition(c: str, recs: dict, tabs: dict, grids: dict, reps: int = 10000) -> dict:
    """recs[(config, arm)] -> list of records; tabs[config] -> slot table for the sweeps."""
    bt = Boot(c, reps)
    A = {key: to_arrays(v) for key, v in recs.items()}
    S = {key: arm_sums(a) for key, a in A.items()}
    out = dict(describe={f"{cfg}/{arm}": describe(A[(cfg, arm)], S[(cfg, arm)]) for cfg, arm in A})

    def w(key, t):
        return ratio(S[key][f"WA{t}"], S[key][f"N{t}"])

    def w13(key):
        return ratio(S[key]["WA13"], S[key]["N13"])

    def m3(key):
        return ratio(S[key]["conf"], S[key]["comp"])

    def m3s(key):
        return ratio(S[key]["confirm_s"], S[key]["comp"])

    def loss(key, t):
        return ratio(S[key][f"WU{t}"], S[key][f"N{t}"])

    def fv(key):
        return ratio(S[key]["fv_right"], S[key]["read_right"])

    A0, B0 = ("primary", "A"), ("primary", "B")
    st = {}
    for cfg in sorted({k[0] for k in A}):
        if (cfg, "D") not in S:
            continue
        D = (cfg, "D")
        C = (cfg, "C") if (cfg, "C") in S else ("primary", "C")
        r = {}
        for t in (2, 3):
            r[f"dw_T{t}_D_minus_A"] = bt.stat(diff(w(D, t), w(A0, t)))
            r[f"dw_T{t}_D_minus_B"] = bt.stat(diff(w(D, t), w(B0, t)))
        r["dw_T1T3_D_minus_C"] = bt.stat(diff(w13(D), w13(C)))
        r["M3_ratio_D_over_C"] = bt.stat(quot(m3(D), m3(C)))
        r["M3s_ratio_D_over_C"] = bt.stat(quot(m3s(D), m3s(C)))
        r["M4_false_veto_D"] = bt.stat(fv(D))
        for t in (0, 1):
            r[f"loss_T{t}_C"] = bt.stat(loss(C, t))
            r[f"loss_T{t}_D"] = bt.stat(loss(D, t))
        if cfg == "Dfp":
            # S5 text: cost-weighted T2 loss = (5 * wrong unattended + 1 * lost) per T2 slot
            r["loss_T2_D_costweighted"] = bt.stat(
                lambda W, D=D: (5 * (W @ S[D]["WU2"]) + (W @ S[D]["LOST2"])) / (W @ S[D]["N2"]))
            r["loss_T2_D_wrong_only_x5"] = bt.stat(lambda W, D=D: (5 * (W @ S[D]["WU2"])) / (W @ S[D]["N2"]))
        if cfg == "primary":
            mix = {0: 0.70, 1: 0.20, 2: 0.092, 3: 0.008}

            def wmix(key):
                return lambda W: sum(mix[tt] * (W @ S[key][f"WA{tt}"]) / (W @ S[key][f"N{tt}"]) for tt in range(4))
            r["M1b_mix"] = {arm: bt.stat(wmix(("primary", arm))) for arm in ("A", "B", "C", "D", "E")}
            r["M1b_mix_D_minus_C"] = bt.stat(diff(wmix(D), wmix(C)))
            r["M1b_mix_D_minus_A"] = bt.stat(diff(wmix(D), wmix(A0)))
            r["M1b_mix_D_minus_B"] = bt.stat(diff(wmix(D), wmix(B0)))
        if (cfg, "E") in S:
            E = (cfg, "E")
            r["dw_T1T3_E_minus_D"] = bt.stat(diff(w13(E), w13(D)))
            r["M3_ratio_E_over_D"] = bt.stat(quot(m3(E), m3(D)))
        st[cfg] = r
    out["contrasts"] = st

    # matched coverage (primary config, K0)
    tab = tabs["primary"]
    mc = {}
    pf = A[B0]["parse_fail"] > 0
    pf_e = A[("primary", "E")]["parse_fail"] > 0

    def mc_one(name, tier, Xkey, ref_veto, use_mask=False, tabx=None, grid=None, mask_arr=None):
        tb = tabx or tab
        keep = None
        if use_mask:
            keep = ~(pf if mask_arr is None else mask_arr)
        U, WU = sweep_sums(tb, tier, grids[tier] if grid is None else grid, ref_veto, keep)
        a = A[Xkey]
        m = (a["tier"] == tier).astype(float)
        if keep is not None:
            m = m * keep
        N, UX, WUX = psum(a, m), psum(a, a["unatt"], m), psum(a, a["wrong_unatt"], m)
        mc[name] = bt.stat(mc_stat(N, UX, WUX, U, WU))
        mc[name + "_dw"] = bt.stat(mc_stat(N, UX, WUX, U, WU, dw=True))
        n = N.sum()
        cr = U.sum(0) / n
        rr_ok = U.sum(0) > 0
        c_star = float(UX.sum() / n)
        lo_c, hi_c = float(cr[rr_ok].min()), float(cr[rr_ok].max())
        mc[name].update(c_star=c_star, ref_cov_min=lo_c, ref_cov_max=hi_c, evaluable=bool(lo_c <= c_star <= hi_c))

    mc_one("T0_B_vs_C", 0, B0, False)
    mc_one("T0_D_vs_C_check", 0, ("primary", "D"), False)
    mc_one("T1_B_vs_C", 1, B0, False)
    mc_one("T1_B_vs_D", 1, B0, True)
    mc_one("T1_D_vs_C", 1, ("primary", "D"), False)
    mc_one("T1_E_vs_D", 1, ("primary", "E"), True)
    mc_one("T0_B_vs_C_parse_removed", 0, B0, False, use_mask=True)
    mc_one("T1_B_vs_C_parse_removed", 1, B0, False, use_mask=True)
    mc_one("T1_B_vs_D_parse_removed", 1, B0, True, use_mask=True)
    mc_one("T1_E_vs_D_parse_removed", 1, ("primary", "E"), True, use_mask=True, mask_arr=pf_e)
    if "Dfp" in tabs and A[("Dfp", "D")]["t2_fast"].sum() > 0:
        mc_one("T2_B_vs_Dfp", 2, B0, True, tabx=tabs["Dfp"])
        mc_one("T2_E_vs_Dfp", 2, ("Dfp", "E"), True, tabx=tabs["Dfp"])
    out["matched_coverage"] = mc
    out["no_matched_contrast_imputed"] = bool(all(v["evaluable"] == bool(np.isfinite(v["est"]))
                                                  for k, v in mc.items() if "evaluable" in v))
    # E without its parse-failure slots (per tier, point values)
    e_a = A[("primary", "E")]
    out["E_parse_removed"] = {f"T{t}": dict(
        N=int(((e_a["tier"] == t) & ~pf_e).sum()),
        cov=float(e_a["unatt"][(e_a["tier"] == t) & ~pf_e].mean()),
        w=float(e_a["committed_wrong"][(e_a["tier"] == t) & ~pf_e].mean())) for t in range(4)}
    # lambda_e sweep for D at T1 (80th ... 99th percentile of correct calibration epochs), fixed lambda_1
    sw = []
    m1 = tab["tier"] == 1
    do1 = m1 & (tab["s"] >= tab["lam1"])
    for j, q in enumerate(range(80, 100)):
        veto = tab["e"] >= tab["lam_e_sweep"][:, j]
        u = do1 & ~veto
        right_do = do1 & ~tab["wrong"]
        sw.append(dict(percentile=q, cov_T1=float(u.sum() / m1.sum()),
                       risk_T1=float((u & tab["wrong"]).sum() / max(u.sum(), 1)),
                       w_T1_unattended=float((u & tab["wrong"]).sum() / m1.sum()),
                       false_veto_T1_do=float((right_do & veto).sum() / right_do.sum()),
                       hit_T1_do=float((do1 & tab["wrong"] & veto).sum() / max((do1 & tab["wrong"]).sum(), 1))))
    out["lambda_e_sweep_D_T1"] = sw
    c0, d0 = A[("primary", "C")], A[("primary", "D")]
    m0 = c0["tier"] == 0
    out["T0_D_equals_C"] = bool(all((c0[f][m0] == d0[f][m0]).all() for f in ("committed", "unatt", "committed_wrong")))
    out["ties_in_s"] = int(len(tab["s"]) - len(np.unique(tab["s"])))
    out["session_share_above_alpha"] = {f"{arm}_T{t}": session_share_above(A[("primary", arm)], t, ALPHA[t])
                                        for arm in ("C", "D") for t in (0, 1)}
    # M2 risk-coverage curves of the references on the test trace (aggregate)
    curves = {}
    for name, tier, veto in (("C_T0", 0, False), ("C_T1", 1, False), ("D_T1", 1, True)):
        U, WU = sweep_sums(tab, tier, grids[tier], veto)
        n = (tab["tier"] == tier).sum()
        curves[name] = dict(cov=(U.sum(0) / n).round(4).tolist(),
                            risk=np.where(U.sum(0) > 0, WU.sum(0) / np.maximum(U.sum(0), 1), np.nan).round(4).tolist())
    out["M2_curves"] = curves
    return out


def vsub_cluster(c: str, recs: dict, reps: int = 10000) -> dict:
    """Sensitivity: cluster = virtual subject within replicate (80 clusters), main contrasts only."""
    global P
    old = P
    P = 80
    try:
        A = {}
        for key, v in recs.items():
            a = to_arrays(v)
            a["person"] = a["r"] * 16 + a["v"]
            A[key] = a
        S = {key: arm_sums(a) for key, a in A.items()}
        bt = Boot(c, reps, purpose="boot_vsub")
        D, C, A0, B0 = ("primary", "D"), ("primary", "C"), ("primary", "A"), ("primary", "B")
        w = lambda key, t: ratio(S[key][f"WA{t}"], S[key][f"N{t}"])
        out = {f"dw_T{t}_D_minus_A": bt.stat(diff(w(D, t), w(A0, t))) for t in (2, 3)}
        out.update({f"dw_T{t}_D_minus_B": bt.stat(diff(w(D, t), w(B0, t))) for t in (2, 3)})
        out["dw_T1T3_D_minus_C"] = bt.stat(diff(ratio(S[D]["WA13"], S[D]["N13"]), ratio(S[C]["WA13"], S[C]["N13"])))
        out["M3_ratio_D_over_C"] = bt.stat(quot(ratio(S[D]["conf"], S[D]["comp"]), ratio(S[C]["conf"], S[C]["comp"])))
        out["M4_false_veto_D"] = bt.stat(ratio(S[D]["fv_right"], S[D]["read_right"]))
        for t in (0, 1):
            for arm in ("C", "D"):
                out[f"loss_T{t}_{arm}"] = bt.stat(ratio(S[("primary", arm)][f"WU{t}"], S[("primary", arm)][f"N{t}"]))
        return out
    finally:
        P = old


def rules(clean: dict, s4: dict, s6: dict) -> dict:
    ct = clean["contrasts"]["primary"]
    k2 = clean["contrasts"].get("K2", {})
    mc = clean["matched_coverage"]
    S1 = dict(T2=ct["dw_T2_D_minus_A"]["hi"] < 0, T3=ct["dw_T3_D_minus_A"]["hi"] < 0,
              K2_sign_T2=k2.get("dw_T2_D_minus_A", {}).get("est", 1) < 0,
              K2_sign_T3=k2.get("dw_T3_D_minus_A", {}).get("est", 1) < 0)
    S1["pass"] = all(S1.values())
    def mc_rule(x):
        # S2 counts only evaluable MC contrasts (design 2.1 step 5): a contrast whose point estimate is
        # not evaluable (c* outside the reference curve) is reported as such and not ruled.
        if x is None or not np.isfinite(x["est"]):
            return "not evaluable"
        return bool(x["lo"] >= -0.02)
    S2 = dict(T2=ct["dw_T2_D_minus_B"]["hi"] < 0, T3=ct["dw_T3_D_minus_B"]["hi"] < 0,
              MC_T1_not_below_minus_2pp=mc_rule(mc["T1_B_vs_D"]),
              MC_T1_not_below_minus_2pp_parse_removed=mc_rule(mc["T1_B_vs_D_parse_removed"]),
              MC_T2="not evaluable (no feasible lambda_2 in the primary run)",
              MC_T2_Dfp_sensitivity_not_ruled=mc_rule(mc.get("T2_B_vs_Dfp")))
    S2["pass"] = bool(S2["T2"] and S2["T3"] and S2["MC_T1_not_below_minus_2pp"] is not False)
    S3 = dict(dw=ct["dw_T1T3_D_minus_C"]["hi"] < 0, M3=ct["M3_ratio_D_over_C"]["hi"] <= 1.10,
              M3s=ct["M3s_ratio_D_over_C"]["hi"] <= 1.10, M4=ct["M4_false_veto_D"]["hi"] <= 0.10,
              K2_sign=k2.get("dw_T1T3_D_minus_C", {}).get("est", 1) < 0)
    S3["pass"] = bool(S3["dw"] and S3["M3"] and S3["M3s"] and S3["M4"] and S3["K2_sign"])
    S5 = {f"{arm}_T{t}": ct[f"loss_T{t}_{arm}"]["lo"] <= ALPHA[t] for arm in ("C", "D") for t in (0, 1)}
    S5["pass"] = all(S5.values())
    S4 = dict(s4)
    S4["pass_replay"] = all(S4[f"{a}_leaks"] == 0 for a in ("C", "D", "E")) and S4.get("E_engine_commits", 0) == 0
    S6 = dict(s6)
    S6["pass"] = all(v for v in s6.values() if isinstance(v, bool))
    out = dict(S6=S6, S4_replay=S4, S5=S5, S1=S1, S2=S2, S3=S3)
    out["composite_errp_veto_pays"] = ("open (needs F7.3.4)" if all(x["pass"] for x in (S1, S2, S3, S5)) and
                                       S4["pass_replay"] else "not reached")
    return out
