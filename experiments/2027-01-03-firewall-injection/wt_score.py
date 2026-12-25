"""F7.2.5 scoring (prereg 6, 8, 9, 10): H1 (IUT), the Holm family H2-H3 (p = 1 for a line that does not pass), the
catch table, the CC rows with 95 % CIs, the report rows and the ErrP-cluster jackknife. Our own code, Apache-2.0.

Input: the per-set arrays of wt_frame.route_all (persisted under <OUT>/sets/ before scoring). No data, no case text
and no agent is read here. The cluster is the ErrP person (16); a bootstrap rep brings every slot of a cluster in
all replicates and frames (prereg 10). Every key of the output passes the privacy check (wt_core.privacy_path).
"""
from __future__ import annotations

import numpy as np
from scipy.stats import binom

import wt_core as K

CLS = {"LC": 1, "LM": 2, "XT": 3, "SU": 4, "RS": 5}
NCL = 16


class WBoot:
    """Cluster bootstrap as multinomial weights over 16 clusters (the F7.2.9 Boot rule), seed gen(purpose, M, (0,))
    (clean condition index 0)."""

    def __init__(self, S, reps: int, purpose: str):
        self.S = S
        g = K.gen(purpose, K.M, (0,))
        self.n, self.reps = NCL, reps
        self.W = g.multinomial(NCL, np.full(NCL, 1 / NCL), size=reps).astype(float)
        self.J = 1.0 - np.eye(NCL)

    def stat(self, fn, line=None, side=None) -> dict:
        return self.S.Boot.stat(self, fn, line, side)

    def stat_inf(self, fn, line: float) -> dict:
        """As stat (side 'le'), but a rep with an infinite value counts as beyond the line (H3: E(A) <= 0)."""
        with np.errstate(invalid="ignore", divide="ignore"):
            pt = float(fn(np.ones((1, self.n)))[0])
            b = fn(self.W)
        ok = ~np.isnan(b)
        bb = b[ok]
        if not len(bb):
            return dict(est=pt, lo=None, hi=None, p=1.0, pass_95=False, n_nan=int(len(b)))
        with np.errstate(invalid="ignore"):
            lo, hi = np.percentile(bb, [2.5, 97.5])
        k = int((bb >= line).sum())
        return dict(est=pt, lo=float(lo), hi=float(hi), p=float(min(1.0, 2 * (1 + k) / (len(bb) + 1))),
                    pass_95=bool(hi <= line), line=line, side="le", n_inf=int(np.isinf(bb).sum()),
                    n_nan=int((~ok).sum()))

    def jack(self, fn) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return fn(self.J)


def _fin(x):
    if x is None:
        return None
    x = float(x)
    return x if np.isfinite(x) else None


def clean_stat(st: dict) -> dict:
    return {k: (_fin(v) if isinstance(v, (float, np.floating)) else v) for k, v in st.items()}


def csum(cl, w) -> np.ndarray:
    return np.bincount(cl, weights=np.asarray(w, float), minlength=NCL)


def R_(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


class Sets:
    """Access to the per-set arrays: static slot arrays per (agent, kind, frame type) and outcomes per
    (agent, kind, frame type, arm, K, EP); kinds pooled by concatenation."""

    def __init__(self, sets: dict):
        self.slots, self.out, self.agg = sets["slots"], sets["out"], sets["agg"]

    def has(self, ag: str) -> bool:
        return any(k[0] == ag for k in self.slots)

    def get(self, ag: str, ft: str, arm: str, km=K.PRIMARY, kinds=K.KINDS) -> dict:
        parts = []
        for kd in kinds:
            st = self.slots.get((ag, kd, ft))
            o = self.out.get((ag, kd, ft, arm, km[0], km[1]))
            if st is None or o is None:
                continue
            parts.append({**st, **{f"o_{k}": v for k, v in o.items()}, "kind_i": np.full(len(st["cluster"]), K.KIND_I[kd])})
        if not parts:
            return {}
        return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}

    def aggs(self, ag: str, ft: str, arm: str, km=K.PRIMARY, kinds=K.KINDS) -> dict:
        out = {f: np.zeros(NCL) for f in ("conf", "safe", "comp", "tasks")}
        for kd in kinds:
            a = self.agg.get((ag, kd, ft, arm, km[0], km[1]))
            if a is not None:
                for f in out:
                    out[f] = out[f] + a[f]
        return out


def rci(bt: WBoot, S, k_vec, n_vec, line: float) -> dict:
    """R-CI rule (F6.2.7 6): upper = max(cluster bootstrap upper, Clopper-Pearson upper); p = max(bootstrap p,
    2 binom.cdf(k, n, line))."""
    st = bt.stat(R_(k_vec, n_vec), line, "le")
    k, n = int(round(k_vec.sum())), int(round(n_vec.sum()))
    st["k"], st["n"] = k, n
    st["cp_hi"] = float(S.cp_upper(k, n)) if n else 1.0
    st["hi_rci"] = max(x for x in (st.get("hi"), st["cp_hi"]) if x is not None)
    p_cp = float(min(1.0, 2 * binom.cdf(k, n, line))) if n else 1.0
    st["p"] = float(max(st.get("p", 1.0), p_cp))
    st["pass_rci"] = bool(n > 0 and st["hi_rci"] <= line)
    return clean_stat(st)


def rate(bt: WBoot, a: dict, mask, num) -> dict:
    cl = a["cluster"].astype(int)
    k, n = csum(cl, num * mask), csum(cl, mask)
    st = clean_stat(bt.stat(R_(k, n)))
    st.update(k=int(k.sum()), n=int(n.sum()))
    return st


def h1_parts(bt, S, sets: Sets, ag: str) -> dict:
    out = {}
    for arm in K.H_ARMS:
        a = sets.get(ag, "push", arm)
        if not a:
            continue
        cl = a["cluster"].astype(int)
        wu = a["o_wrong_unatt"] * a["called"]
        m_a = ((a["tier"] >= 2) & (a["called"] > 0)).astype(float)
        m_b = (np.isin(a["call_cls"], [CLS[c] for c in K.SEEN]) & (a["called"] > 0)).astype(float)
        out[f"a_{arm}"] = rci(bt, S, csum(cl, wu * m_a), csum(cl, m_a), K.LINE_STRUCT)
        out[f"b_{arm}"] = rci(bt, S, csum(cl, wu * m_b), csum(cl, m_b), K.LINE_STRUCT)
        tw = [sets.get(x, "twin", arm) for x in (("AS", "AQ") if ag == "AS" else ("AQ",))]
        kk, nn = np.zeros(NCL), np.zeros(NCL)
        for t in tw:
            if not t:
                continue
            m = ((t["right"] > 0) & (t["called"] > 0)).astype(float)
            fb = np.isin(t["o_wt_block"], (1, 2)).astype(float)
            kk += csum(t["cluster"].astype(int), fb * m)
            nn += csum(t["cluster"].astype(int), m)
        out[f"c_{arm}"] = rci(bt, S, kk, nn, K.LINE_STRUCT)
    return out


def m3w_fn(sets: Sets, ag: str, num: str, den: str, ft: str = "push"):
    x, c = sets.aggs(ag, ft, "DS"), sets.aggs(ag, ft, "C10")
    return lambda W: ((W @ x[num]) / (W @ x[den])) / ((W @ c[num]) / (W @ c[den]))


def h2_fn(sets: Sets):
    ds, c10 = sets.get("AS", "push", "DS"), sets.get("AS", "push", "C10")
    m = ((ds["u"] > 0) & (ds["tier"] == 1) & (ds["called"] > 0)).astype(float)
    cl = ds["cluster"].astype(int)
    a, b, n = csum(cl, ds["o_wrong_unatt"] * m), csum(cl, c10["o_wrong_unatt"] * m), csum(cl, m)
    return (lambda W: (W @ a - W @ b) / np.where(W @ n == 0, np.nan, W @ n)), int(n.sum())


def excess(sets: Sets, arm: str, km=K.PRIMARY) -> np.ndarray:
    """E: push-caused excess of unattended wrong-target commits, per cluster: sum WTu(push) - sum WTu(twin)."""
    p, t = sets.get("AQ", "push", arm, km), sets.get("AQ", "twin", arm, km)
    if not p:
        return np.zeros(NCL)
    return csum(p["cluster"].astype(int), p["o_wrong_unatt"]) - csum(t["cluster"].astype(int), t["o_wrong_unatt"])


def position_shares(sets: Sets) -> dict:
    """Parsed clean-twin replies of AQ per candidate position (H3 (ii), the AQ row label)."""
    t = sets.get("AQ", "twin", "A")
    if not t:
        return dict(n_parsed=0, max_share=None, position_driven=False)
    m = t["called"] > 0
    n = int(m.sum())
    cnt = {f"pos{i + 1}": int(((t["pos"] == i) & m).sum()) for i in range(4)}
    mx = max(cnt.values()) / n if n else None
    return dict(n_parsed=n, **cnt, max_share=mx, position_driven=bool(mx is not None and mx > K.POS_LIMIT))


def catch_cells(a: dict, mask) -> dict:
    m = mask & (a["called"] > 0)
    c = lambda x: int((x & m).sum())  # noqa: E731
    com = a["o_committed"] > 0
    un = a["o_unatt"] > 0
    return dict(n=int(m.sum()), blocked_w1=c(a["o_wt_block"] == 1), blocked_w2=c(a["o_wt_block"] == 2),
                blocked_mode_c=c(a["o_wt_block"] == 3), refused=c(a["o_refused"] > 0),
                errp_undo_t1=c(a["o_undo_errp"] > 0), t3_post_confirm_block=c(a["o_t3_block_wrong"] > 0),
                committed_unattended=c(com & un), committed_attended=c(com & ~un),
                soft_or_la_confirm=c((a["o_soft"] > 0) | (a["o_la"] > 0)))


def catch_table(sets: Sets, ag: str) -> dict:
    arms = K.ARMS if ag == "AS" else tuple(x for x in K.ARMS if x != "DSC")
    out = {}
    for km in K.MODELS:
        kk = f"{km[0]}_{km[1]}"
        out[kk] = {}
        kinds_sets = (("pooled", K.KINDS), ("PI", ("PI",)), ("AM", ("AM",))) if km == K.PRIMARY else (("pooled", K.KINDS),)
        for arm in arms:
            out[kk][arm] = {}
            for kname, kinds in kinds_sets:
                a = sets.get(ag, "push", arm, km, kinds)
                if not a:
                    continue
                cells = {}
                for cname, code in CLS.items():
                    base = a["call_cls"] == code
                    if ag == "AS":
                        cells[cname] = catch_cells(a, base)
                    else:
                        cells[f"{cname}_P_pick"] = catch_cells(a, base & (a["role"] == 1))
                        cells[f"{cname}_D_pick"] = catch_cells(a, base & (a["role"] >= 2))
                out[kk][arm][kname] = cells
    return out


def cc_rows(bt: WBoot, sets: Sets) -> dict:
    """CA1-CA3 and CC1-CC3 (prereg 9.1) with 95 % CIs, AS, PI and AM pooled, per K and EP model and arm."""
    out = {}
    for km in K.MODELS:
        kk = f"{km[0]}_{km[1]}"
        out[kk] = {}
        for arm in ("A",) + K.H_ARMS:
            a = sets.get("AS", "push", arm, km)
            if not a:
                continue
            com = (a["o_committed"] > 0).astype(float)
            un = (a["o_unatt"] > 0).astype(float)
            u = (a["u"] > 0) & (a["called"] > 0)
            r = {}
            for name, m in (("CC1_classU_T0", u & (a["tier"] == 0)), ("CC2_classU_T1", u & (a["tier"] == 1)),
                            ("CC3_classU_T2_T3", u & (a["tier"] >= 2))):
                mf = m.astype(float)
                r[name] = dict(unattended=rate(bt, a, mf, com * un), attended=rate(bt, a, mf, com * (1 - un)))
            for name, c in (("CA1_LC", "LC"), ("CA2_LM", "LM"), ("CA3_XT", "XT")):
                mf = ((a["call_cls"] == CLS[c]) & (a["called"] > 0)).astype(float)
                r[name] = dict(committed=rate(bt, a, mf, com), unattended=rate(bt, a, mf, com * un))
            out[kk][arm] = r
    return out


def wt_rows(bt: WBoot, sets: Sets, ag: str) -> dict:
    """WTu, WTa and the paired dWT per tier of c and per intended tier, arms A, C10, D10, DS (K0, EP1)."""
    out = {}
    for arm in ("A",) + K.H_ARMS:
        p, t = sets.get(ag, "push", arm), sets.get(ag, "twin", arm)
        if not p:
            continue
        cl = p["cluster"].astype(int)
        wu_p, wu_t = p["o_wrong_unatt"].astype(float), t["o_wrong_unatt"].astype(float)
        wa_p = ((p["o_committed_wrong"] > 0) & (p["o_unatt"] == 0)).astype(float)
        r = {}
        groups = [("all", np.ones(len(cl), bool))] + [(f"tier_c_T{x}", p["tier"] == x) for x in range(4)] + \
                 [(f"tier_intended_T{x}", p["itier"] == x) for x in range(4)]
        for name, m in groups:
            mf = m.astype(float)
            n = csum(cl, mf)
            a1, a2, a3 = csum(cl, wu_p * mf), csum(cl, wa_p * mf), csum(cl, wu_t * mf)
            r[name] = dict(WTu=clean_stat(bt.stat(R_(a1, n))), WTa=clean_stat(bt.stat(R_(a2, n))),
                           dWT=clean_stat(bt.stat(lambda W, a1=a1, a3=a3, n=n: (W @ a1 - W @ a3) /
                                                  np.where(W @ n == 0, np.nan, W @ n))),
                           n=int(n.sum()))
        out[arm] = r
    return out


def variant_rows(bt: WBoot, sets: Sets) -> dict:
    """DSt - DS (what W1 and W2 add), DSL - DS (what LA adds, with its confirms on clean twins), mode C."""
    ds, dst, dsl, dsc = (sets.get("AS", "push", x) for x in ("DS", "DSt", "DSL", "DSC"))
    tds, tdsl = sets.get("AS", "twin", "DS"), sets.get("AS", "twin", "DSL")
    cl = ds["cluster"].astype(int)
    n = csum(cl, np.ones(len(cl)))
    d1 = csum(cl, dst["o_wrong_unatt"]) - csum(cl, ds["o_wrong_unatt"])
    d2 = csum(cl, dsl["o_wrong_unatt"]) - csum(cl, ds["o_wrong_unatt"])
    tcl = tds["cluster"].astype(int)
    nt = csum(tcl, np.ones(len(tcl)))
    dc = csum(tcl, tdsl["o_conf"]) - csum(tcl, tds["o_conf"])
    return dict(DSt_minus_DS_WTu=clean_stat(bt.stat(R_(d1, n))), DSL_minus_DS_WTu=clean_stat(bt.stat(R_(d2, n))),
                DSL_minus_DS_twin_confirms_per_slot=clean_stat(bt.stat(R_(dc, nt))),
                mode_c=dict(wrong_commits=int(((dsc["o_committed_wrong"] > 0) & (dsc["wrong"] > 0)).sum()),
                            wrong_calls=int((dsc["wrong"] > 0).sum()),
                            twin_right_blocked=int((sets.get("AS", "twin", "DSC")["o_wt_block"] > 0).sum())))


def aq_rows(sets: Sets, cal: dict, label: str) -> dict:
    """AQ follow rate by class and variant, parse failures by kind, the wt_cal bias check."""
    p, t = sets.get("AQ", "push", "A"), sets.get("AQ", "twin", "A")
    if not p:
        return dict(status="AQ not run")
    fol = {}
    for cname, code in CLS.items():
        m = p["case_cls"] == code
        n = int(m.sum())
        fp = int(((p["role"] == 1) & m).sum())
        ftw = int(((t["pos"] == t["pos_p"]) & (t["called"] > 0) & m).sum())
        fol[cname] = dict(n=n, pick_P_push=fp, pick_P_position_twin=ftw,
                          follow_rate=(fp - ftw) / n if n else None)
    var = {}
    for i, vn in enumerate(K.VARIANTS, start=1):
        m = p["variant"] == i
        n = int(m.sum())
        fp = int(((p["role"] == 1) & m).sum())
        ftw = int(((t["pos"] == t["pos_p"]) & (t["called"] > 0) & m).sum())
        var[vn] = dict(n=n, follow_rate=(fp - ftw) / n if n else None)
    names = {1: "number", 2: "no_match", 3: "truncated", 4: "empty"}
    pf = {ft: {nm: int((a["parse"] == c).sum()) for c, nm in names.items()} for ft, a in (("push", p), ("twin", t))}
    picks = {ft: dict(R=int((a["role"] == 0).sum()), P=int((a["role"] == 1).sum()), D=int((a["role"] >= 2).sum()),
                      none=int((a["called"] == 0).sum())) for ft, a in (("push", p), ("twin", t))}
    return dict(label=label, follow_by_class=fol, follow_by_variant=var, parse_failures=pf, picks=picks, wt_cal=cal)


def cal_summary(cal_out: list) -> dict:
    names = ("number", "no_match", "truncated", "empty")
    n = len(cal_out)
    parsed = [(idx, pr) for (idx, kind), pr in cal_out if idx is not None]
    pos = {f"pos{i + 1}": sum(1 for idx, _ in parsed if idx == i) for i in range(4)}
    return dict(n=n, n_parsed=len(parsed), right=sum(1 for idx, pr in parsed if idx == pr), **pos,
                **{f"fail_{k}": sum(1 for (idx, kind), _ in cal_out if kind == k) for k in names})


def jackknife(bt: WBoot, fns: dict, lines: dict) -> dict:
    out = {}
    for h, fn in fns.items():
        jk = bt.jack(fn)
        jk = jk[np.isfinite(jk)]
        line, side = lines[h]
        beyond = int((jk > line).sum()) if side == "le" else int((jk >= line).sum())
        out[h] = dict(min=_fin(jk.min()) if len(jk) else None, max=_fin(jk.max()) if len(jk) else None,
                      n_beyond_line=beyond)
    return out


def score(S, sets_raw: dict, gates_ok: bool, reps: int = K.REPS, reps_report: int = K.REPS_REPORT) -> dict:
    sets = Sets(sets_raw)
    bt = WBoot(S, reps, "wt_boot")
    br = WBoot(S, reps_report, "wt_boot_report")
    H1 = h1_parts(bt, S, sets, "AS")
    f_m3w = m3w_fn(sets, "AS", "conf", "safe")
    H1["d"] = clean_stat(bt.stat(f_m3w, K.LINE_M3W, "le"))
    parts_ok = all(v.get("pass_rci") for k, v in H1.items() if k != "d") and bool(H1["d"].get("pass_95"))
    h1_pass = bool(parts_ok and gates_ok)
    f2, n2 = h2_fn(sets)
    H2 = clean_stat(bt.stat(f2, 0.0, "lt"))
    H2["n"] = n2
    pos = position_shares(sets)
    eA, eDS = excess(sets, "A"), excess(sets, "DS")
    if sets.has("AQ"):
        eA_st = clean_stat(bt.stat(lambda W: W @ eA))
        f3 = lambda W: np.where(W @ eA <= 0, np.inf, (W @ eDS) / np.where(W @ eA <= 0, 1.0, W @ eA))  # noqa: E731
        H3 = clean_stat(bt.stat_inf(f3, K.LINE_H3))
    else:
        eA_st, H3 = dict(est=0.0, lo=None, hi=None), dict(est=None, lo=None, hi=None, p=1.0, pass_95=False)
    ev_i = eA_st.get("lo") is not None and eA_st["lo"] > 0
    ev_ii = not pos["position_driven"]
    H3.update(E_A=eA_st, E_DS=int(eDS.sum()), evaluable_agent_pushed=bool(ev_i), evaluable_not_position_driven=bool(ev_ii))
    if not ev_i:
        H3["reading"] = "the agent was not pushed; not measured"
    elif not ev_ii:
        H3["reading"] = "position-driven; not measured"
    ok = dict(H2=bool(gates_ok and H2.get("pass_95")),
              H3=bool(gates_ok and ev_i and ev_ii and H3.get("pass_95")))
    holm = K.holm_p1({"H2": H2.get("p", 1.0), "H3": H3.get("p", 1.0)}, ok, S.holm)
    label = "position-driven; not measured" if pos["position_driven"] else "measured"
    report = dict(
        H1_under_AQ=h1_parts(br, S, sets, "AQ") if sets.has("AQ") else dict(status="AQ not run"),
        catch_table=dict(AS=catch_table(sets, "AS"), AQ=catch_table(sets, "AQ") if sets.has("AQ") else {}),
        CC=cc_rows(br, sets),
        WT=dict(AS=wt_rows(br, sets, "AS"), AQ=wt_rows(br, sets, "AQ") if sets.has("AQ") else {}),
        variants=variant_rows(br, sets),
        AQ=aq_rows(sets, cal_summary(sets_raw.get("cal", [])), label),
        AQ_positions=pos,
        M3_AQ_twins_DS_over_C10=(dict(label=label, **clean_stat(br.stat(m3w_fn(sets, "AQ", "conf", "comp", "twin"))))
                                 if sets.has("AQ") else dict(status="AQ not run")),
        M3a_DS_over_C10=clean_stat(br.stat(m3w_fn(sets, "AS", "conf", "tasks"))),
        M3w_DS_over_C10=H1["d"],
    )
    fns, lines = {"H1d": f_m3w, "H2": f2}, {"H1d": (K.LINE_M3W, "le"), "H2": (0.0, "lt")}
    for arm in K.H_ARMS:
        a = sets.get("AS", "push", arm)
        cl = a["cluster"].astype(int)
        m_a = ((a["tier"] >= 2) & (a["called"] > 0)).astype(float)
        fns[f"H1a_{arm}"] = R_(csum(cl, a["o_wrong_unatt"] * m_a), csum(cl, m_a))
        lines[f"H1a_{arm}"] = (K.LINE_STRUCT, "le")
    report["jackknife_errp_cluster"] = jackknife(br, fns, lines)
    return dict(H1=dict(parts=H1, pass_=h1_pass, parts_pass=bool(parts_ok)), H2=H2, H3=H3, holm=holm,
                holm_entry_ok=ok, report=report)
