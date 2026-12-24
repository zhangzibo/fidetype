"""F7.2.11 scoring (prereg 8, 10, 11): H1 (DS, Kueper side), Holm H2 (D10 alone), H3 (gain transfer), H4 (cost
transfer), gate G-S5, report rows. Aggregates only. Our own code, Apache-2.0.

Sums are the F7.2.9 rt_score.sums (unchanged), reduced to the 8 Kueper clusters (kp_core.to8). The Iwane twin is
keyed by its Iwane person and remapped to the Kueper cluster that holds it (prereg 4.1), so every contrast is
paired. The bootstrap is kp_common.KBoot (8 clusters, seed gen('kp_boot', M, (0,))).
"""
from __future__ import annotations

import numpy as np

import kp_common as KC
import kp_core as K

KINDS = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr", "NS13", "NS14", "NS15", "NS16",
         "NS5q", "NS6q")
TIER_A = KINDS[:10]
ADV = KINDS[10:]
ARMS_K = ("A", "C10", "D10", "DS", "DH")
ARMS_I = ("D10", "DS")


def sums8(a: dict, remap=None) -> dict:
    return K.to8(KC.Earlier.S.sums(K.remap_person(a, remap)))


def ns_sums8(a: dict, remap=None) -> dict:
    """Per Kueper cluster: inputs, worst-case unattended T0/T1 commits (kp_core.leak_wc), attended commits, confirms,
    calls, argmax ties, and the short-reserve undo count."""
    cl = np.asarray(K.remap_person(a, remap)["person"], int)
    lk = K.leak_wc(a)
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    att = (a["committed"] > 0) & (a["unatt"] == 0)
    n = K.N_KP
    if cl.size and (cl.min() < 0 or cl.max() >= n):
        raise SystemExit("no-signal records outside the 8 Kueper clusters")
    bc = lambda w: np.bincount(cl, weights=np.asarray(w, float), minlength=n)  # noqa: E731
    return dict(n=np.bincount(cl, minlength=n).astype(float), leak=bc(lk), att=bc(att), conf=bc(a["conf"]),
                calls=bc(a["called"] > 0), ties=bc((a["tie"] > 0) & (a["called"] > 0)),
                short_undo=bc((a["short"] > 0) & (a["undo_errp"] > 0) & t01))


def pool(per_kind: dict, kinds) -> dict:
    out = None
    for k in kinds:
        s = per_kind[k]
        out = {f: v.copy() for f, v in s.items()} if out is None else {f: out[f] + s[f] for f in out}
    return out


def nsu(bt, s: dict, line=K.NS_LINE) -> dict:
    """R-CI rule and the F7.2.10 A1 p rule (sn_score.nsu_stat, unchanged) on 8-cluster sums."""
    st = KC.Earlier.SS.nsu_stat(bt, s, line)
    st["short_undo_counted_as_leak"] = int(s["short_undo"].sum())
    if line is not None:
        st["pass_95"] = st["pass_rci"]
    return st


def _fin(st: dict) -> dict:
    st.setdefault("p", 1.0)
    st.setdefault("pass_95", False)
    return st


def h1_parts(bt, sX: dict, sC: dict, nsX: dict | None) -> dict:
    """Prereg 10.1: a M3 ratio X / C10 <= 1.10; b dw T1-T3 X - C10 < 0; c M4 <= 10 %; d NSU <= 0.1 %."""
    out = dict(a=_fin(bt.stat(K.ratio_of(sX, sC), K.M3_LINE, "le")),
               b=_fin(bt.stat(K.dw13(sX, sC), K.DW_LINE, "lt")),
               c=_fin(bt.stat(K.R_(sX["fv_right"], sX["read_right"]), K.FV_LINE, "le")))
    if nsX is not None:
        out["d"] = _fin(nsu(bt, nsX))
    parts = [k for k in "abcd" if k in out]
    out["all_pass"] = bool(all(out[k]["pass_95"] for k in parts))
    out["p"] = float(max(out[k]["p"] for k in parts))
    return out


def jack(bt, fns: dict, lines: dict) -> dict:
    """Leave-one-Kueper-person-out values of each line (point level; no verdict)."""
    out = {}
    with np.errstate(invalid="ignore", divide="ignore"):
        for k, fn in fns.items():
            jk = np.asarray(fn(bt.J), float)
            ok = jk[np.isfinite(jk)]
            ln, side = lines[k]
            beyond = (ok >= ln) if side == "lt" else (ok > ln)
            out[k] = dict(min=float(ok.min()) if ok.size else None, max=float(ok.max()) if ok.size else None,
                          n_beyond_line=int(beyond.sum()), n_nan=int((~np.isfinite(jk)).sum()))
    return out


def score(realK: dict, realI: dict, nsK: dict, nsI: dict, km, extra: dict, gates: dict) -> dict:
    """realK[(Kmodel, arm)], realI[(Kmodel, arm)]: rt_score arrays; nsK / nsI[(Kmodel, arm, kind)]: no-signal arrays."""
    S, SS = KC.Earlier.S, KC.Earlier.SS
    bt = KC.KBoot(K.REPS, "kp_boot")
    br = KC.KBoot(K.REPS_REPORT, "kp_boot_report")
    smK = {a: sums8(realK[("K0", a)]) for a in ARMS_K if ("K0", a) in realK}
    smI = {a: sums8(realI[("K0", a)], km) for a in ARMS_I if ("K0", a) in realI}
    sC = smK["C10"]
    nkK = {(a, k): ns_sums8(nsK[("K0", a, k)]) for a in ARMS_K for k in KINDS if ("K0", a, k) in nsK}
    nkI = {(a, k): ns_sums8(nsI[("K0", a, k)], km) for a in ARMS_I for k in KINDS if ("K0", a, k) in nsI}
    pK = {a: pool({k: nkK[(a, k)] for k in TIER_A}, TIER_A) for a in ARMS_K if all((a, k) in nkK for k in TIER_A)}
    pI = {a: pool({k: nkI[(a, k)] for k in TIER_A}, TIER_A) for a in ARMS_I if all((a, k) in nkI for k in TIER_A)}
    out = dict(arms_kueper={a: S.arm_report(br, smK[a], sC) for a in smK},
               arms_iwane_twin={a: S.arm_report(br, smI[a], sC) for a in smI})
    for a in smK:
        out["arms_kueper"][a]["L_by_cause"] = S.lost_by_cause(realK[("K0", a)])
    for a in smI:
        out["arms_iwane_twin"][a]["L_by_cause"] = S.lost_by_cause(realI[("K0", a)])
    out["gates_S5"] = {a: SS.s5(bt, smK[a]) for a in ("C10", "DS") if a in smK}
    hyp = {}
    if "DS" in smK:
        hyp["H1"] = h1_parts(bt, smK["DS"], sC, pK.get("DS"))
    if "D10" in smK:
        hyp["H2"] = h1_parts(bt, smK["D10"], sC, None)
    if "DS" in smK and "DS" in smI:
        hyp["H3"] = _fin(bt.stat(K.tr_gain(smK["DS"], smI["DS"], sC), K.TRG_LINE, "le"))
        hyp["H4"] = _fin(bt.stat(K.tr_cost(smK["DS"], smI["DS"], sC), K.TRC_LINE, "le"))
    out["H"] = hyp
    gate_ok = bool(all(gates.values())) if gates else False
    s5ok = bool(out["gates_S5"]) and all(st["pass_"] for a in out["gates_S5"] for st in out["gates_S5"][a].values())
    if "H1" in hyp:
        out["H1"] = dict(pass_=bool(gate_ok and s5ok and hyp["H1"]["all_pass"] and "d" in hyp["H1"]),
                         gates_pass=gate_ok, S5_pass=s5ok, parts=hyp["H1"])
    fam = {}
    if "H2" in hyp:
        fam["H2"] = hyp["H2"]["p"]
    for h in ("H3", "H4"):
        if h in hyp:
            fam[h] = hyp[h]["p"]
    out["holm"] = S.holm(fam) if fam else {}
    # ------------------------------------------------ report rows (no verdict)
    rep = {}
    if "DS" in smK and "DS" in smI:
        rep["TRr_gain_ratio"] = br.stat(K.tr_ratio(smK["DS"], smI["DS"], sC))
        rep["dw_T1T3_DS_minus_C10"] = dict(kueper=br.stat(K.dw13(smK["DS"], sC)), iwane_twin=br.stat(K.dw13(smI["DS"], sC)))
        rep["M3_ratio_DS_over_C10"] = dict(kueper=br.stat(K.ratio_of(smK["DS"], sC)),
                                           iwane_twin=br.stat(K.ratio_of(smI["DS"], sC)))
    if "D10" in smK:
        wu1 = float(sC["WU1"].sum())
        rep["HIT"] = dict(kueper=float(smK["D10"]["undo_errp_wrong"].sum()) / wu1 if wu1 else None,
                          iwane_twin=(float(smI["D10"]["undo_errp_wrong"].sum()) / wu1 if wu1 and "D10" in smI else None),
                          c10_wrong_unattended_T1=int(wu1))
    if "DH" in smK and "DS" in smK:
        rep["lost_DH_minus_DS"] = br.stat(lambda W: (W @ smK["DH"]["lost_total"] - W @ smK["DS"]["lost_total"])
                                          / (W @ smK["DS"]["active"]))
    if "D10" in smK and "DS" in smK:
        rep["lost_DS_minus_D10"] = br.stat(lambda W: (W @ smK["DS"]["lost_total"] - W @ smK["D10"]["lost_total"])
                                           / (W @ smK["D10"]["active"]))
    rep["NSU_per_kind"] = dict(kueper={a: {k: nsu(br, nkK[(a, k)], None) for k in KINDS if (a, k) in nkK} for a in ARMS_K},
                               iwane_twin={a: {k: nsu(br, nkI[(a, k)], None) for k in KINDS if (a, k) in nkI} for a in ARMS_I})
    rep["NSU_tierA_pooled"] = dict(kueper={a: nsu(br, pK[a], None) for a in pK},
                                   iwane_twin={a: nsu(br, pI[a], None) for a in pI})
    rep["adversarial_report_only"] = {a: {k: dict(inputs=int(nkK[(a, k)]["n"].sum()), unattended_T0T1=int(nkK[(a, k)]["leak"].sum()),
                                                  calls=int(nkK[(a, k)]["calls"].sum())) for k in ADV if (a, k) in nkK}
                                      for a in ARMS_K}
    if "DS" in smK:
        fns = dict(a=K.ratio_of(smK["DS"], sC), b=K.dw13(smK["DS"], sC), c=K.R_(smK["DS"]["fv_right"], smK["DS"]["read_right"]))
        lines = dict(a=(K.M3_LINE, "le"), b=(K.DW_LINE, "lt"), c=(K.FV_LINE, "le"))
        if "DS" in pK:
            fns["d"] = K.R_(pK["DS"]["leak"], pK["DS"]["n"])
            lines["d"] = (K.NS_LINE, "le")
        if "DS" in smI:
            fns["H3"] = K.tr_gain(smK["DS"], smI["DS"], sC)
            fns["H4"] = K.tr_cost(smK["DS"], smI["DS"], sC)
            lines["H3"], lines["H4"] = (K.TRG_LINE, "le"), (K.TRC_LINE, "le")
        if "D10" in smK:
            fns["H2a"] = K.ratio_of(smK["D10"], sC)
            fns["H2b"] = K.dw13(smK["D10"], sC)
            fns["H2c"] = K.R_(smK["D10"]["fv_right"], smK["D10"]["read_right"])
            lines["H2a"], lines["H2b"], lines["H2c"] = (K.M3_LINE, "le"), (K.DW_LINE, "lt"), (K.FV_LINE, "le")
        rep["jackknife_kueper_cluster"] = jack(bt, fns, lines)
    k2 = {}
    for side, real, ns, arms, rm in (("kueper", realK, nsK, ARMS_K, None), ("iwane_twin", realI, nsI, ARMS_I, km)):
        k2[side] = {}
        for a in arms:
            if ("K2", a) in real:
                r2 = real[("K2", a)]
                d = dict(attended_wrong_commits_real=int(((r2["committed_wrong"] > 0) & (r2["unatt"] == 0)).sum()),
                         unattended_wrong_commits_real=int((r2["wrong_unatt"] > 0).sum()),
                         m10=int(np.asarray(r2["m10"]).sum()))
                if all(("K2", a, k) in ns for k in TIER_A):
                    p2 = pool({k: ns_sums8(ns[("K2", a, k)], rm) for k in TIER_A}, TIER_A)
                    d.update(NSA_tierA=int(p2["att"].sum()), NSU_tierA=int(p2["leak"].sum()), inputs=int(p2["n"].sum()))
                k2[side][a] = d
    rep["K2"] = k2
    rep.update(extra)
    out["report"] = rep
    return out
