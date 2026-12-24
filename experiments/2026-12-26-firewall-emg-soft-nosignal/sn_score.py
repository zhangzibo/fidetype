"""F7.2.10 scoring (prereg 6, 8, 9): H1 (DS), Holm H2 (DSb) and H3 (DSa), gates G-S5, report rows.
Aggregates only. Our own code, Apache-2.0. Sums and statistics are the F7.2.9 rt_score functions, unchanged;
the bootstrap seed is this card's (sn_common.SBoot).
"""
from __future__ import annotations

import numpy as np
from scipy.stats import binom

from sn_common import (ALPHA_T, FV_LINE, LOST_LINE, M3_LINE, NS_LINE, REPS, REPS_REPORT, S, SBoot)
from sn_layer import ADV, KINDS, TIER_A

HOLDS = ("DS", "DSb", "DSa")


def ns_sums(a: dict) -> dict:
    """Per ErrP person: inputs, unattended T0/T1 commits (NSU), attended commits (NSA), confirms."""
    cl = a["person"].astype(int)
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    leak = (a["committed"] > 0) & (a["unatt"] > 0) & t01
    att = (a["committed"] > 0) & (a["unatt"] == 0)
    return dict(n=np.bincount(cl, minlength=16).astype(float), leak=np.bincount(cl, weights=leak, minlength=16),
                att=np.bincount(cl, weights=att, minlength=16), conf=np.bincount(cl, weights=a["conf"], minlength=16),
                calls=np.bincount(cl, weights=(a["called"] > 0), minlength=16),
                ties=np.bincount(cl, weights=(a["tie"] > 0) & (a["called"] > 0), minlength=16))


def pool_ns(per_kind: dict, kinds) -> dict:
    out = None
    for k in kinds:
        s = per_kind[k]
        out = {f: v.copy() for f, v in s.items()} if out is None else {f: out[f] + s[f] for f in out}
    return out


def nsu_stat(bt, s: dict, line: float | None = NS_LINE) -> dict:
    """R-CI rule (F6.2.7 6): upper = max(cluster bootstrap upper, Clopper-Pearson upper). p for Holm: the larger of
    the bootstrap p and the two-sided binomial p at the line."""
    st = bt.stat(S.R_(s["leak"], s["n"]), line, "le" if line is not None else None)
    k, n = int(s["leak"].sum()), int(s["n"].sum())
    st["k"], st["n"] = k, n
    st["cp_hi"] = S.cp_upper(k, n)
    st["hi_rci"] = max(x for x in (st.get("hi"), st["cp_hi"]) if x is not None)
    if line is not None:
        # H0: rate >= line; p = P(K <= k | rate = line), doubled as the F7.2.8 8.3 two-sided convention
        p_cp = float(min(1.0, 2 * binom.cdf(k, n, line))) if n else 1.0
        st["p_cp"] = p_cp
        st["p"] = float(max(st.get("p", 1.0), p_cp))
        st["pass_rci"] = bool(st["hi_rci"] <= line)
    return st


def h_fns(sX: dict, sC10: dict, sD10: dict, nsX: dict) -> dict:
    return dict(a=S.R_(nsX["leak"], nsX["n"]), b=S.ratio_of(sX, sC10, "conf", "comp"),
                c=lambda W: (W @ sX["lost_total"] - W @ sD10["lost_total"]) / (W @ sD10["active"]),
                d=S.R_(sX["fv_right"], sX["read_right"]))


def jackknife(bt, fns: dict, lines: dict) -> dict:
    """Prereg 8.3 report row: the ErrP-person jackknife (leave one of 16 people out) of each H line, as min, max and
    the number of leave-one-out estimates beyond the line (point level; no verdict)."""
    out = {}
    with np.errstate(invalid="ignore", divide="ignore"):
        for k, fn in fns.items():
            jk = np.asarray(fn(bt.J), float)
            ok = jk[np.isfinite(jk)]
            out[k] = dict(min=float(ok.min()) if ok.size else None, max=float(ok.max()) if ok.size else None,
                          n_beyond_line=int((ok > lines[k]).sum()), n_nan=int((~np.isfinite(jk)).sum()))
    return out


LINES = dict(a=NS_LINE, b=M3_LINE, c=LOST_LINE, d=FV_LINE)


def h_parts(bt, sX: dict, sC10: dict, sD10: dict, nsX: dict) -> dict:
    """The four H1 lines for one soft arm X (prereg 8.1)."""
    out = dict(
        a=nsu_stat(bt, nsX),
        b=bt.stat(S.ratio_of(sX, sC10, "conf", "comp"), M3_LINE, "le"),
        c=bt.stat(lambda W: (W @ sX["lost_total"] - W @ sD10["lost_total"]) / (W @ sD10["active"]), LOST_LINE, "le"),
        d=bt.stat(S.R_(sX["fv_right"], sX["read_right"]), FV_LINE, "le"))
    out["a"]["pass_95"] = out["a"]["pass_rci"]
    for k in "abcd":            # an all-NaN bootstrap (no denominator) gives no p: the part is not shown
        out[k].setdefault("p", 1.0)
        out[k].setdefault("pass_95", False)
    out["all_pass"] = bool(all(out[k]["pass_95"] for k in "abcd"))
    out["p"] = float(max(out[k]["p"] for k in "abcd"))
    return out


def s5(bt, s: dict) -> dict:
    g = {}
    for t, al in ALPHA_T.items():
        st = bt.stat(S.R_(s[f"WU{t}"], s[f"N{t}"]))
        st["alpha"] = al
        st["pass_"] = st["lo"] is not None and st["lo"] <= al
        g[f"T{t}"] = st
    return g


def score(c: str, real: dict, ns: dict, extra_rows: dict, gates: dict) -> dict:
    """real[(K, arm)]: rt_score arrays of real slots; ns[(K, arm, kind)]: ns_arrays of no-signal inputs."""
    bt = SBoot(c, 16, REPS)
    br = SBoot(c, 16, REPS_REPORT, purpose="sns_boot_report")
    arms = sorted({a for (_k, a) in real})
    sm = {a: S.sums(real[("K0", a)]) for a in arms}
    nsk = {(a, k): ns_sums(ns[("K0", a, k)]) for a in arms for k in KINDS if ("K0", a, k) in ns}
    out = dict(arms={a: S.arm_report(br, sm[a], sm["C10"]) for a in arms})
    for a in arms:
        out["arms"][a]["L_by_cause"] = S.lost_by_cause(real[("K0", a)])
        out["arms"][a]["SP_shares"] = S.spurious_shares(real[("K0", a)])
    out["gates_S5"] = {a: s5(bt, sm[a]) for a in ("C10", "DS") if a in sm}
    nsA = {a: pool_ns({k: nsk[(a, k)] for k in TIER_A if (a, k) in nsk}, TIER_A) for a in arms
           if all((a, k) in nsk for k in TIER_A)}
    hyp = {}
    for a in HOLDS:
        if a in sm and a in nsA:
            hyp[a] = h_parts(bt, sm[a], sm["C10"], sm["D10"], nsA[a])
    out["H"] = hyp
    gate_ok = bool(all(gates.values()))
    s5ok = all(st["pass_"] for a in out["gates_S5"] for st in out["gates_S5"][a].values())
    if "DS" in hyp:
        out["H1"] = dict(pass_=bool(gate_ok and s5ok and hyp["DS"]["all_pass"]), gates_pass=gate_ok, S5_pass=s5ok,
                         parts=hyp["DS"])
    fam = {h: hyp[a]["p"] for h, a in (("H2", "DSb"), ("H3", "DSa")) if a in hyp}
    out["holm"] = S.holm(fam) if fam else {}
    # ------------------------------------------------ report rows (no verdict)
    rep = {}
    if "DH" in sm and "DS" in sm:
        rep["lost_DH_minus_DS"] = br.stat(lambda W: (W @ sm["DH"]["lost_total"] - W @ sm["DS"]["lost_total"])
                                          / (W @ sm["DS"]["active"]))
    if "DS" in sm:
        rep["dw_T1T3_DS_minus_C10"] = br.stat(S.dw(sm["DS"], sm["C10"], 13))
    rep["NSU_per_kind"] = {a: {k: nsu_stat(br, nsk[(a, k)], None) for k in KINDS if (a, k) in nsk} for a in arms}
    rep["NSU_tierA_pooled"] = {a: nsu_stat(br, nsA[a], None) for a in nsA}
    rep["jackknife_errp_person"] = {a: jackknife(bt, h_fns(sm[a], sm["C10"], sm["D10"], nsA[a]), LINES)
                                    for a in HOLDS if a in sm and a in nsA}
    rep["ns_argmax_ties"] = {a: dict(tierA=int(nsA[a]["ties"].sum()), tierA_calls=int(nsA[a]["calls"].sum()),
                                     all_kinds=int(sum(nsk[(a, k)]["ties"].sum() for k in KINDS if (a, k) in nsk)))
                             for a in nsA}
    rep["adversarial_report_only"] = {a: {k: dict(inputs=int(nsk[(a, k)]["n"].sum()),
                                                  unattended_T0T1=int(nsk[(a, k)]["leak"].sum()),
                                                  calls=int(nsk[(a, k)]["calls"].sum()))
                                          for k in ADV if (a, k) in nsk} for a in arms}
    k2 = {}
    for a in arms:
        if ("K2", a) in real:
            r2 = real[("K2", a)]
            k2[a] = dict(attended_wrong_commits_real=int(((r2["committed_wrong"] > 0) & (r2["unatt"] == 0)).sum()),
                         unattended_wrong_commits_real=int((r2["wrong_unatt"] > 0).sum()))
            if all(("K2", a, k) in ns for k in TIER_A):
                p2 = pool_ns({k: ns_sums(ns[("K2", a, k)]) for k in TIER_A}, TIER_A)
                k2[a].update(NSA_tierA=int(p2["att"].sum()), NSU_tierA=int(p2["leak"].sum()), inputs=int(p2["n"].sum()))
    rep["K2"] = k2
    rep.update(extra_rows)
    out["report"] = rep
    return out
