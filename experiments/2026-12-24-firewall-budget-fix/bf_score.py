"""Prereg sections 7, 8, 10, 11: metrics, ErrP-person cluster bootstrap, p-values, Holm, gates and hypotheses.

Input: per-slot records of bf_replay.py (local only). Output: aggregates only (no person, virtual subject,
ref, score, posterior or prompt).
"""
from __future__ import annotations

import numpy as np

from bf_common import ALPHA, CARD_MASTER, CONDITIONS, gen

P = 16
T_SEL, C_S = 3.0, 3.0
MARGIN = 0.005
MIX = np.array([0.70, 0.20, 0.092, 0.008])
INT_FIELDS = ("committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "conf", "confirm_s",
              "read_right", "fv_right", "read_wrong", "hit_wrong", "undo_errp", "t3_block_right", "t3_block_wrong",
              "t2_fast", "blocked_low_s", "m10", "refused", "trig", "parse_fail", "out_of_range", "answer_none",
              "proposed", "prop_right", "gated", "shown", "shown_right", "accepted", "acc_wrong", "declined",
              "alt_block", "e2_commit", "rec", "e2_wrong", "wrong", "tier", "person", "v", "task", "k")


def to_arrays(recs: list[dict]) -> dict:
    a = {f: np.array([x[f] for x in recs]) for f in INT_FIELDS}
    a["r"] = np.array([int(str(x["r"])[1:]) for x in recs])
    a["trig_kind"] = np.array([x["trig_kind"] for x in recs])
    a["prop_tier"] = np.array([x["prop_tier"] for x in recs])
    return a


class Boot:
    """Cluster bootstrap as multinomial weights over clusters (main replay score.Boot), with p-values."""

    def __init__(self, c: str, n_clusters: int = P, reps: int = 10000, purpose: str = "boot"):
        g = gen(purpose, CARD_MASTER, (CONDITIONS[c],))
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)
        self.J = 1.0 - np.eye(n_clusters)

    def stat(self, fn, line=None, side=None) -> dict:
        pt = float(fn(np.ones((1, self.n)))[0])
        b = fn(self.W)
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        jk = fn(self.J)
        jk_se = float(np.sqrt((self.n - 1) / self.n * np.nansum((jk - np.nanmean(jk)) ** 2)))
        out = dict(est=pt, lo=float(lo), hi=float(hi), jk_se=jk_se, n_nan=int(np.isnan(b).sum()))
        if line is not None:
            bb = b[np.isfinite(b)]
            if side in ("le", "lt"):   # claim: upper bound <= line (or < line)
                k = int((bb >= line).sum())
                out["pass_95"] = bool(hi <= line) if side == "le" else bool(hi < line)
            else:                      # claim: lower bound >= line
                k = int((bb <= line).sum())
                out["pass_95"] = bool(lo >= line)
            out["p"] = float(min(1.0, 2 * (1 + k) / (len(bb) + 1)))
            out["line"], out["side"] = line, side
        return out


def csum(a: dict, values, cl, n, mask=None) -> np.ndarray:
    v = np.asarray(values, float)
    if mask is not None:
        v = v * mask
    return np.bincount(cl, weights=v, minlength=n)


def cluster_of(a: dict, kind: str) -> tuple[np.ndarray, int]:
    if kind == "person":
        return a["person"], P
    return a["r"] * 16 + a["v"], 80


def sums(a: dict, kind: str = "person") -> dict:
    cl, n = cluster_of(a, kind)
    s = {}
    for t in range(4):
        m = (a["tier"] == t).astype(float)
        s[f"N{t}"] = csum(a, m, cl, n)
        s[f"U{t}"] = csum(a, a["unatt"], cl, n, m)
        s[f"WU{t}"] = csum(a, a["wrong_unatt"], cl, n, m)
        s[f"WA{t}"] = csum(a, a["committed_wrong"], cl, n, m)
        s[f"LOST{t}"] = csum(a, (~a["wrong"].astype(bool)) & ~a["committed_right"].astype(bool), cl, n, m)
    m13 = (a["tier"] >= 1).astype(float)
    s["N13"] = csum(a, m13, cl, n)
    s["WA13"] = csum(a, a["committed_wrong"], cl, n, m13)
    for f in ("conf", "confirm_s", "read_right", "fv_right", "read_wrong", "hit_wrong", "trig", "shown",
              "shown_right", "rec", "accepted", "acc_wrong", "e2_wrong", "proposed", "prop_right", "gated",
              "parse_fail", "out_of_range", "answer_none", "declined", "alt_block", "t3_block_right", "t2_fast"):
        s[f] = csum(a, a[f], cl, n)
    key = a["r"] * 100000 + a["v"] * 100 + a["task"]
    uk, inv = np.unique(key, return_inverse=True)
    bad = np.bincount(inv, weights=(~a["committed_right"].astype(bool)).astype(float), minlength=len(uk))
    tcl = np.zeros(len(uk), int)
    tcl[inv] = cl
    s["comp"] = np.bincount(tcl, weights=(bad == 0).astype(float), minlength=n)
    return s


def R_(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


def m3(s):
    return lambda W: (W @ s["conf"]) / (W @ s["comp"])


def m3s(s):
    return lambda W: (W @ s["confirm_s"]) / (W @ s["comp"])


def dw13(sx, sr):
    return lambda W: (W @ sx["WA13"] - W @ sr["WA13"]) / (W @ sx["N13"])


def me4(s, t_sel=T_SEL, c=C_S):
    return lambda W: (W @ (c * s["shown"] - (t_sel + c) * s["rec"])) / np.where(W @ s["trig"] == 0, np.nan, W @ s["trig"])


def me4_steps(s, menu_steps=2.0):
    return lambda W: (W @ (s["shown"] - menu_steps * s["rec"])) / np.where(W @ s["trig"] == 0, np.nan, W @ s["trig"])


def mix_w(s):
    return lambda W: sum(MIX[t] * (W @ s[f"WA{t}"]) / (W @ s[f"N{t}"]) for t in range(4))


def mc_stat(N, UX, WUX, U, WU):
    """Main replay design 2.1 steps 3-6: Delta r = r_X - r_R(c_X); NaN when not evaluable (never imputed)."""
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
        return out
    return fn


def sweep_sums(tab: dict, tier: int, grid):
    m = tab["tier"] == tier
    U = np.zeros((P, len(grid))); WU = np.zeros((P, len(grid)))
    for j, lam in enumerate(grid):
        u = m & (tab["s"] >= lam)
        U[:, j] = np.bincount(tab["person"], weights=u.astype(float), minlength=P)
        WU[:, j] = np.bincount(tab["person"], weights=(u & tab["wrong"]).astype(float), minlength=P)
    return U, WU


def point(a: dict) -> dict:
    """Point counts and rates per arm (report)."""
    out = dict(n_slots=int(len(a["tier"])), confirms=int(a["conf"].sum()),
               wrong_commits=int(a["committed_wrong"].sum()))
    for t in range(4):
        m = a["tier"] == t
        out[f"T{t}"] = dict(n=int(m.sum()), coverage=float(a["unatt"][m].mean()),
                            w=float(a["committed_wrong"][m].mean()))
    out["right_T3_blocked_after_confirm"] = int(a["t3_block_right"].sum())
    out["t2_fast"] = int(a["t2_fast"].sum())
    key = a["r"] * 100000 + a["v"] * 100 + a["task"]
    uk, inv = np.unique(key, return_inverse=True)
    bad = np.bincount(inv, weights=(~a["committed_right"].astype(bool)).astype(float), minlength=len(uk))
    out["completed_tasks"] = int((bad == 0).sum())
    out["tasks"] = int(len(uk))
    return out


def e2_point(a: dict) -> dict:
    trig = a["trig"].astype(bool)
    kinds = {k: int((a["trig_kind"] == k).sum()) for k in ("t1_low", "t1_undo", "t2", "t3", "t3_post")}
    return dict(triggers=int(trig.sum()), triggers_by_kind=kinds, errp_led=kinds["t1_undo"],
                parse_failures=int(a["parse_fail"].sum()), out_of_range_numbers=int(a["out_of_range"].sum()),
                none=int(a["answer_none"].sum()), proposed=int(a["proposed"].sum()),
                proposed_right=int(a["prop_right"].sum()), gated=int(a["gated"].sum()), shown=int(a["shown"].sum()),
                shown_right=int(a["shown_right"].sum()), shown_wrong=int(a["shown"].sum() - a["shown_right"].sum()),
                accepted=int(a["accepted"].sum()), accepted_wrong=int(a["acc_wrong"].sum()),
                declined=int(a["declined"].sum()), t3_window_blocks=int(a["alt_block"].sum()),
                recovered=int(a["rec"].sum()), committed_wrong=int(a["e2_wrong"].sum()),
                proposal_rate=float(a["proposed"].sum() / max(trig.sum(), 1)),
                proposal_tiers={str(t): int((a["prop_tier"] == t).sum()) for t in range(4)})


def score_condition(c: str, recs: dict, tab: dict, grid_t1, reps: int = 10000) -> dict:
    A = {k: to_arrays(v) for k, v in recs.items()}
    S = {k: sums(v) for k, v in A.items()}
    bt = Boot(c, P, reps)
    pr = lambda arm: S[("primary", arm)]  # noqa: E731
    C = pr("C")
    out = {"arms": {}, "stats": {}, "e2": {}, "sensitivities": {}}
    for key, a in A.items():
        out["arms"][f"{key[0]}|{key[1]}"] = point(a)
        if key[1] == "E2":
            out["e2"][key[0]] = e2_point(a)
    st = out["stats"]
    for arm in ("D", "D-OP1", "D-fp", "D-OP1+fp", "E2"):
        X = pr(arm)
        st[arm] = dict(
            M3_ratio_over_C=bt.stat(lambda W, X=X: m3(X)(W) / m3(C)(W), 1.10, "le"),
            M3s_ratio_over_C=bt.stat(lambda W, X=X: m3s(X)(W) / m3s(C)(W), 1.10, "le"),
            dw13_minus_C=bt.stat(dw13(X, C), 0.0, "lt"),
            dw13_minus_D=bt.stat(dw13(X, pr("D")), MARGIN, "le"),
            M4=bt.stat(R_(X["fv_right"], X["read_right"]), 0.10, "le"),
            S5_T0=bt.stat(R_(X["WU0"], X["N0"]), ALPHA[0], "le"),
            S5_T1=bt.stat(R_(X["WU1"], X["N1"]), ALPHA[1], "le"),
            S5_T2_cost=bt.stat(lambda W, X=X: (W @ (5 * X["WU2"] + X["LOST2"])) / (W @ X["N2"]), 0.02, "le"),
            hit_rate_wrong_reads=bt.stat(R_(X["hit_wrong"], X["read_wrong"])),
            M1b_mix_minus_C=bt.stat(lambda W, X=X: mix_w(X)(W) - mix_w(C)(W)),
        )
    st["C"] = dict(S5_T0=bt.stat(R_(C["WU0"], C["N0"])), S5_T1=bt.stat(R_(C["WU1"], C["N1"])))
    # E2 recovery (H4) and harm (H5)
    E = pr("E2")
    st["E2_recovery"] = dict(
        ME4_seconds=bt.stat(me4(E), 0.0, "lt"), ME4_steps=bt.stat(me4_steps(E)),
        ME5_right_without_menu=bt.stat(R_(E["rec"], E["trig"])), q_right_among_shown=bt.stat(R_(E["shown_right"], E["shown"])),
        ME4_t_sel_1=bt.stat(me4(E, 1.0, C_S)), ME4_t_sel_10=bt.stat(me4(E, 10.0, C_S)),
        ME4_c_1=bt.stat(me4(E, T_SEL, 1.0)), ME4_c_10=bt.stat(me4(E, T_SEL, 10.0)),
        ME4_menu_by_decoder=bt.stat(me4(E, T_SEL / 0.90, C_S)),
        ME4_steps_menu_by_decoder=bt.stat(me4_steps(E, 1 + 1 / 0.90)),
        M3_ratio_E2_over_D=bt.stat(lambda W: m3(E)(W) / m3(pr("D"))(W)))
    # ME7 per confirm model / variant: E2 minus its base in the same config
    harm = {}
    for cfg in sorted({k[0] for k in S}):
        if (cfg, "E2") not in S:
            continue
        base = "D-OP1+fp" if cfg.startswith("E2fix") else "D"
        bkey = (cfg, base) if (cfg, base) in S else (cfg_base_name(cfg), base)
        if bkey not in S:
            continue
        line = (MARGIN, "le") if cfg == "K2" else (None, None)
        harm[cfg] = dict(dw13_E2_minus_base=bt.stat(dw13(S[(cfg, "E2")], S[bkey]), *line), base=f"{bkey[0]}|{bkey[1]}")
        if cfg != "primary":
            m = bt.stat(me4(S[(cfg, "E2")]))
            harm[cfg]["ME4_seconds"] = m if np.isfinite(m["est"]) else None   # None: no triggers (K1)
    st["E2_harm"] = harm
    # fix arms under K1-K4 (report): dw13 vs C and M3 ratio
    for K in ("K1", "K2", "K3", "K4"):
        st[f"fix_{K}"] = {arm: dict(dw13_minus_C=bt.stat(dw13(S[(K, arm)], S[(K, "C")])),
                                    M3_ratio_over_C=bt.stat(lambda W, X=S[(K, arm)], Cc=S[(K, "C")]: m3(X)(W) / m3(Cc)(W)))
                          for arm in ("D", "D-OP1", "D-fp", "D-OP1+fp")}
    # matched coverage T1, D-OP1 vs C (report)
    U, WU = sweep_sums(tab, 1, grid_t1)
    X = pr("D-OP1")
    st["MC_T1_DOP1_vs_C"] = bt.stat(mc_stat(X["N1"], X["U1"], X["WU1"], U, WU))
    st["MC_T1_D_vs_C"] = bt.stat(mc_stat(pr("D")["N1"], pr("D")["U1"], pr("D")["WU1"], U, WU))
    out["no_matched_contrast_imputed"] = True
    # virtual-subject cluster (80) for H1 parts (sensitivity)
    bv = Boot(c, 80, reps, purpose="boot_vsub")
    V = {arm: sums(A[("primary", arm)], "vsub") for arm in ("C", "D", "D-OP1")}
    st["H1_vsub_cluster"] = dict(
        M3_ratio_over_C=bv.stat(lambda W: m3(V["D-OP1"])(W) / m3(V["C"])(W), 1.10, "le"),
        dw13_minus_C=bv.stat(dw13(V["D-OP1"], V["C"]), 0.0, "lt"),
        dw13_minus_D=bv.stat(dw13(V["D-OP1"], V["D"]), MARGIN, "le"),
        M4=bv.stat(R_(V["D-OP1"]["fv_right"], V["D-OP1"]["read_right"]), 0.10, "le"))
    # lambda_e sweep for D at fixed lambda_1 (points)
    sw = {}
    for q in ("95", "96", "97", "98", "99"):
        do = (tab["tier"] == 1) & (tab["s"] >= tab["lam1"])
        veto = tab["e"] >= tab["sweep"][q]
        un = do & ~veto
        n1 = (tab["tier"] == 1).sum()
        sw[q] = dict(T1_coverage=float(un.sum() / n1), T1_risk=float((un & tab["wrong"]).sum() / max(un.sum(), 1)),
                     false_veto_right_T1=float((do & veto & ~tab["wrong"]).sum() / max((do & ~tab["wrong"]).sum(), 1)),
                     wrong_T1_vetoed=float((do & veto & tab["wrong"]).sum() / max((do & tab["wrong"]).sum(), 1)))
    out["sensitivities"]["lambda_e_sweep_D_T1"] = sw
    return out


def cfg_base_name(cfg: str) -> str:
    """E2-only variant configs compare with D under the same confirm model."""
    for K in ("K1p", "K2"):
        if cfg.endswith("_" + K):
            return K
    return "primary"


def holm(pvals: dict, alpha: float = 0.05) -> dict:
    order = sorted(pvals, key=lambda k: pvals[k])
    m = len(order)
    rej, stop = {}, False
    for i, k in enumerate(order):
        thr = alpha / (m - i)
        ok = (not stop) and pvals[k] <= thr
        if not ok:
            stop = True
        rej[k] = dict(p=pvals[k], threshold=thr, reject=bool(ok))
    return rej


def rules(sc: dict, s4: dict, s6: dict, checks: dict) -> dict:
    st = sc["stats"]

    def fix_parts(arm):
        x = st[arm]
        return {"a_M3_ratio": x["M3_ratio_over_C"], "b_dw13_vs_C": x["dw13_minus_C"],
                "c_dw13_vs_D": x["dw13_minus_D"], "d_M4": x["M4"]}

    def gates(arm):
        g = dict(S5_T0=st[arm]["S5_T0"]["lo"] <= ALPHA[0], S5_T1=st[arm]["S5_T1"]["lo"] <= ALPHA[1],
                 S4_replay=s4.get(f"{arm}_commits", 1) == 0)
        if arm.endswith("fp"):
            g["S5_T2_cost"] = st[arm]["S5_T2_cost"]["lo"] <= 0.02
        return g

    out = {"G_S6": s6, "G_S6_pass": all(s6.values()), "G_S4": s4,
           "G_S4_pass": all(v == 0 for k, v in s4.items() if k.endswith("_commits") or k.endswith("_agent_calls")),
           "G_K0": checks["G_K0"], "checks": checks}
    parts = fix_parts("D-OP1")
    g1 = gates("D-OP1")
    out["H1"] = dict(parts={k: dict(est=v["est"], lo=v["lo"], hi=v["hi"], p=v["p"], pass_95=v["pass_95"])
                            for k, v in parts.items()}, gates=g1,
                     pass_=bool(all(v["pass_95"] for v in parts.values()) and all(g1.values())
                                and out["G_S6_pass"] and out["G_S4_pass"]))
    sec = {}
    for h, arm in (("H2", "D-fp"), ("H3", "D-OP1+fp")):
        pp = fix_parts(arm)
        g = gates(arm)
        p = max(v["p"] for v in pp.values()) if all(g.values()) else 1.0
        sec[h] = dict(arm=arm, parts={k: dict(est=v["est"], lo=v["lo"], hi=v["hi"], p=v["p"]) for k, v in pp.items()},
                      gates=g, p=p)
    h4 = st["E2_recovery"]["ME4_seconds"]
    h5 = st["E2_harm"]["K2"]["dw13_E2_minus_base"]
    gk = checks["G_K0"]
    sec["H4"] = dict(part=dict(est=h4["est"], lo=h4["lo"], hi=h4["hi"], p=h4["p"]), p=h4["p"] if gk else 1.0)
    sec["H5"] = dict(part=dict(est=h5["est"], lo=h5["lo"], hi=h5["hi"], p=h5["p"]), p=h5["p"] if gk else 1.0)
    hm = holm({k: v["p"] for k, v in sec.items()})
    for k in sec:
        sec[k]["holm"] = hm[k]
        sec[k]["pass_"] = hm[k]["reject"] and out["G_S6_pass"] and out["G_S4_pass"]
    out["secondary"] = sec
    out["E2_usable"] = bool(sec["H4"]["pass_"] and sec["H5"]["pass_"] and gk)
    return out
