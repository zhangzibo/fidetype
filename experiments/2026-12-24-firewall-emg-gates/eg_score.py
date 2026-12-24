"""F6.2.10 operating points (prereg F6.2.9 section 5), rules H1r, H1, H2-H5, S1-S2 (Holm), report rows,
results/summary.json (aggregates only, F6.2.8 privacy check). Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np

import eg_feat as F
from eg_common import ALPHA_R, CORE, E, HERE, OLD, OLDSCORE, RESULTS, gen9, json_bytes, log, old_stage, write_once

EPN_NCLS, GRAB_NCLS = 6, 7


# ---------------------------------------------------------------- helpers

def q_of(s: dict, op: dict, use_rail: bool = True, use_plaus: bool = True) -> np.ndarray:
    return F.new_flags(s["miss"], s["fr"], s["rf"], s["pf"], op["rail"], op["plaus"], op["theta"], use_rail, use_plaus)


def q_old(s: dict, z_hi: float, no_sat: bool = False) -> np.ndarray:
    s2 = dict(s, sat=np.zeros_like(s["sat"])) if no_sat else s
    return E.flags(s2, z_hi)


def active_like(s: dict, T: float, op: dict | None) -> np.ndarray:
    uf = 1 - CORE.softmax_T(s["Z"], T)[:, 0]
    ok = ~s["miss"] & (s["fr"] >= 0.1)
    if op is not None:
        ok &= ~F.railed(s["rf"], op["rail"]) if len(s["rf"]) else ok
    return (uf > 0.5) & ok


def rest_lists(sets: list[dict], menus: list, T: float, qs: list[np.ndarray]):
    us, oks = [], []
    for s, m, q in zip(sets, menus, qs):
        p = E.post5(s, T, m)
        r = s["label"] == 0
        us.append(1 - p[r, 0])
        oks.append(q[r] == 0)
    return us, oks


def gate_point(sets, menus, T, qs, alpha, d) -> dict:
    us, oks = rest_lists(sets, menus, T, qs)
    tau0, k0 = F.crc_v0(np.concatenate(us), np.concatenate(oks), alpha)
    v1 = F.v1_tau(us, oks, alpha, gen9("v1_boot", (d,)))
    return dict(tau_v0=tau0, exceed_v0=k0, n_rest=int(sum(len(u) for u in us)), tau_v1=v1["tau"], v1=v1,
                n_people=len(us))


# ---------------------------------------------------------------- operating points (5)

def ops_epn(c: dict, T: dict, K: dict) -> dict:
    sp = c["sp"]
    G = F.EPN_G
    segs = np.vstack([T[u]["segs"] for u in sp["T"]])
    rail = F.rail_thresholds(segs, G)
    TX = c["op_x"]["T"]
    base = dict(rail=rail, plaus=None, theta=np.inf)
    fit = np.vstack([T[u]["X"]["pf"][active_like(T[u]["X"], TX, base)] for u in sp["T"]])
    pm = F.fit_oneclass(fit)
    kd = np.concatenate([F.d2(pm, K[u]["X"]["pf"][active_like(K[u]["X"], TX, base)]) for u in sp["K"]])
    theta = float(np.percentile(kd, 99.5))
    op = dict(rail=rail, plaus=pm, theta=theta)
    # temperatures (flag-free): recompute and compare (G-R1)
    Ks = [K[u]["X"] for u in sp["K"]]
    tX = CORE.fit_temperature(np.vstack([s["Z"][~s["miss"]] for s in Ks]),
                              np.concatenate([s["label"][~s["miss"]] for s in Ks]))
    Ps = [K[u]["P"] for u in sp["K"]]
    tP = CORE.fit_temperature(np.vstack([s["Z"][~s["miss"]] for s in Ps]),
                              np.concatenate([s["label"][~s["miss"]] for s in Ps]))
    menus = [sp["menus"][f"k{u}"] for u in sp["K"]]
    qX = [q_of(s, op) for s in Ks]
    qP = [q_of(s, op) for s in Ps]
    X = gate_point(Ks, menus, tX, qX, ALPHA_R, 0)
    P = gate_point(Ps, menus, tP, qP, ALPHA_R, 1)
    X["T"], P["T"] = tX, tP
    sens = {str(a): gate_point(Ks, menus, tX, qX, a, 10 + i) for i, a in enumerate((0.02, 0.05))}
    us, oks = rest_lists(Ks, menus, tX, qX)
    v2 = F.v2_splits(us, oks, ALPHA_R, lambda j: gen9("v2_split", (j,)))
    spec = sum(T[u]["spec_sum"] for u in sp["T"]) / max(sum(T[u]["spec_n"] for u in sp["T"]), 1)
    keepT = float((F.d2(pm, fit) > theta).mean())
    return dict(rail=rail, plaus=pm, theta=theta, spec=spec, X=X, P=P, X_alpha=sens, V2=v2,
                checks=dict(T_x_recomputed=tX, T_x_f628=c["op_x"]["T"], T_p_recomputed=tP, T_p_f628=c["op_p"]["T"],
                            T_equal=bool(abs(tX - c["op_x"]["T"]) <= 1e-12 and abs(tP - c["op_p"]["T"]) <= 1e-12)),
                fit=dict(n_T_fit_spans=int(len(fit)), n_K_theta_spans=int(len(kd)),
                         T_fit_blocked_share=keepT, K_blocked_share=float((kd > theta).mean())))


def ops_grab(c: dict, T: dict, K: dict) -> dict:
    sp = c["sp"]
    G = F.GRAB_G
    rail = F.rail_thresholds(np.vstack([T[p]["segs"] for p in sp["T"]]), G)
    TG = c["op"]["T"]
    base = dict(rail=rail, plaus=None, theta=np.inf)
    fit = np.vstack([s["pf"][active_like(s, TG, base)] for p in sp["T"] for s in T[p]["sets"]])
    pm = F.fit_oneclass(fit)
    kd = np.concatenate([F.d2(pm, K[p]["X"]["pf"][active_like(K[p]["X"], TG, base)]) for p in sp["K"]])
    theta = float(np.percentile(kd, 99.5))
    op = dict(rail=rail, plaus=pm, theta=theta)
    Ks = [K[p]["X"] for p in sp["K"]]
    tG = CORE.fit_temperature(np.vstack([s["Z"][~s["miss"]] for s in Ks]),
                              np.concatenate([s["label"][~s["miss"]] for s in Ks]))
    menus = [sp["menus"][f"kg{p}"] for p in sp["K"]]
    X = gate_point(Ks, menus, tG, [q_of(s, op) for s in Ks], ALPHA_R, 2)
    X["T"] = tG
    spec = sum(T[p]["spec_sum"] for p in sp["T"]) / max(sum(T[p]["spec_n"] for p in sp["T"]), 1)
    return dict(rail=rail, plaus=pm, theta=theta, spec=spec, X=X,
                checks=dict(T_recomputed=tG, T_f628=c["op"]["T"], T_equal=bool(abs(tG - c["op"]["T"]) <= 1e-12)),
                fit=dict(n_T_fit_spans=int(len(fit)), n_K_theta_spans=int(len(kd)),
                         T_fit_blocked_share=float((F.d2(pm, fit) > theta).mean())))


def op_json(ops: dict) -> dict:
    def arm(a):
        out = {k: a[k] for k in ("T", "tau_v0", "exceed_v0", "n_rest", "tau_v1", "n_people") if k in a}
        out["v1_ucb"] = a["v1"]["ucb"]
        out["v1_feasible"] = a["v1"]["feasible"]
        return out
    o = {}
    for name, op in ops.items():
        o[name] = dict(rail=op["rail"], theta=op["theta"], plaus_n_fit=op["plaus"]["n"],
                       plaus_mu=op["plaus"]["mu"].tolist(), plaus_sd=op["plaus"]["sd"].tolist(),
                       X=arm(op["X"]), checks=op["checks"], fit=op["fit"])
        if "P" in op:
            o[name]["P"] = arm(op["P"])
            o[name]["X_alpha"] = {a: arm(v) for a, v in op["X_alpha"].items()}
            o[name]["V2"] = op["V2"]
    return o


# ---------------------------------------------------------------- metric blocks (6)

def stats_for(sets: dict, menus: dict, prefix: str, qfun, T: float, tau: float, mask_fn=None, ncls=EPN_NCLS):
    st = []
    for u, s in sets.items():
        q = qfun(s)
        mask = None if mask_fn is None else mask_fn(s)
        st.append(E.person_stats(F.encode(s, q), menus[f"{prefix}{u}"], dict(T=T, tau=tau, z_hi=F.ENC_ZHI), mask,
                                 ncls))
    return E.stack(st)


def block(S: dict, h: int, line_ece=None) -> dict:
    acc_p = S["n_corr"] / np.maximum(S["n_act"], 1)
    ra = CORE.rate_ci(S["k_ra"], S["n_rest"], gen9("boot", (h, 0)))
    ac = CORE.mean_ci(acc_p, gen9("boot", (h, 1)))
    ca = CORE.calib_ci(S["cnt"], S["sp"], S["sy"], gen9("boot", (h, 2)), line=line_ece)
    n_act = int(S["n_act"].sum())
    lost = dict(gate=int(S["lost_gate"].sum()), **{f: int(S["lost_flag"][:, i].sum())
                                                     for i, f in enumerate(("implausible", "railed", "flat", "missing"))})
    pr = S["k_ra"] / np.maximum(S["n_rest"], 1)
    return dict(people=int(len(acc_p)), rest_as_active=ra,
                fa_per_hour_all_rest_60=dict(point=60 * ra["rate"], hi=60 * ra["hi"]),
                fa_per_hour_rest_share_20pct=dict(point=12 * ra["rate"], hi=12 * ra["hi"]),
                accuracy=ac, calibration=dict((k, v) for k, v in ca.items() if k != "reliability"),
                reliability=ca["reliability"],
                lost=dict(n_active=n_act, rate=sum(lost.values()) / max(n_act, 1), by_cause=lost),
                rest_flagged=dict(zip(("implausible", "railed", "flat", "missing"),
                                      S["rest_flag"].sum(0).astype(int).tolist())),
                auc_s=CORE.auc(S["s_calls"], S["y_calls"]), n_calls=int(len(S["s_calls"])),
                tail_share_people_ra_gt_5pct=float((pr > 0.05).mean()))


def paired(A: dict, B: dict, h: int, reps: int = 10000, line: float | None = None) -> dict:
    """B - A, person-paired bootstrap of the accuracy mean and the pooled rest rate."""
    g = gen9("boot", (h, 9))
    accA, accB = A["n_corr"] / np.maximum(A["n_act"], 1), B["n_corr"] / np.maximum(B["n_act"], 1)
    n = len(accA)
    da, dr = [], []
    for _ in range(reps // 1000):
        i = g.integers(0, n, (1000, n))
        da.append(accB[i].mean(1) - accA[i].mean(1))
        dr.append(B["k_ra"][i].sum(1) / np.maximum(B["n_rest"][i].sum(1), 1)
                  - A["k_ra"][i].sum(1) / np.maximum(A["n_rest"][i].sum(1), 1))
    da, dr = np.concatenate(da), np.concatenate(dr)
    out = dict(acc=dict(delta=float(accB.mean() - accA.mean()), lo=float(np.percentile(da, 2.5)),
                        hi=float(np.percentile(da, 97.5))),
               ra=dict(delta=float(B["k_ra"].sum() / max(B["n_rest"].sum(), 1) - A["k_ra"].sum() / max(A["n_rest"].sum(), 1)),
                       lo=float(np.percentile(dr, 2.5)), hi=float(np.percentile(dr, 97.5))))
    if line is not None:
        out["p_acc_delta_le_line"] = float((da <= line).mean())
    return out


def blk_rate(sets: dict, T: float, op: dict, h: int) -> dict:
    """M-BLK: share of active-like spans (not missing, not flat) flagged railed or implausible."""
    k, n = [], []
    for s in sets.values():
        al = active_like(s, T, None)
        q = q_of(s, op)
        k.append(int((al & np.isin(q, (F.Q_RAIL, F.Q_IMPL))).sum()))
        n.append(int(al.sum()))
    k, n = np.array(k), np.array(n)
    r = CORE.rate_ci(k, n, gen9("boot", (h, 5)))
    return dict(k=r["k"], n=r["n"], rate=r["rate"], lo=r["lo"], hi=r["hi"])


def ns_table(res: dict, must=F.MUST_BLOCK) -> dict:
    out = {}
    for kind, v in res.items():
        out[kind] = dict(n=v["n"], calls_v0=v["calls_v0"], calls_v1=v["calls_v1"],
                         cp_upper_v0=CORE.cp_upper(v["calls_v0"], v["n"]),
                         flags=dict(zip(F.FLAG_NAMES, v["flags"])), must_block=kind in must,
                         pass_=(v["calls_v0"] == 0) if kind in must else None)
    return out


# ---------------------------------------------------------------- integrity (G-I)

def integrity(c: dict, cg: dict | None) -> dict:
    sp = c["sp"]
    R, K, T, Q = set(sp["R"]), set(sp["K"]), set(sp["T"]), set(sp["Q"])
    ok = dict(epn_roles_disjoint=not (R & K or R & T or K & T))
    src = "".join((HERE / f).read_text(encoding="utf-8") for f in ("eg_common.py", "eg_epn.py", "eg_grab.py"))
    ok["armband_detection_field_never_read"] = "myoDetection" not in src.replace("myoDetection\" not in src", "")
    ok["no_extraction_no_photo"] = ".extract" not in src and ".png" not in src and ".jpg" not in src
    sc = (HERE / "eg_score.py").read_text(encoding="utf-8")
    fit_src = sc[sc.index("def ops_epn"):sc.index("def op_json")]
    ok["fits_use_T_and_K_only"] = all(t not in fit_src for t in ('"Q"', '"R"', "QB_", "day29", "day1"))
    if cg is not None:
        r, k, t = set(cg["sp"]["R"]), set(cg["sp"]["K"]), set(cg["sp"]["T"])
        ok["grab_roles_disjoint"] = not (r & k or r & t or k & t)
    _ = Q
    return ok


# ---------------------------------------------------------------- summary

def summarise(c: dict, ppl: dict, ops: dict, ns_epn: dict, checks: dict, cg=None, gppl=None, ns_grab=None) -> dict:
    sp, mn = c["sp"], c["sp"]["menus"]
    oE = ops["epn"]
    X, P = oE["X"], oE["P"]
    Q = ppl["Q"]
    QX = {u: Q[u]["X"] for u in sp["Q"]}
    QP = {u: Q[u]["P"] for u in sp["Q"]}
    QBX = {u: Q[u]["QB_X"] for u in sp["Q"]}
    QBP = {u: Q[u]["QB_P"] for u in sp["Q"]}
    new = lambda s: q_of(s, oE)  # noqa: E731
    ref = lambda s: q_of(s, oE, use_rail=False, use_plaus=False)  # noqa: E731
    rail_only = lambda s: q_of(s, oE, use_plaus=False)  # noqa: E731
    plaus_only = lambda s: q_of(s, oE, use_rail=False)  # noqa: E731
    zo = c["op_x"]["z_hi"]
    old = lambda s: q_old(s, zo)  # noqa: E731
    out: dict = dict(card="F6.2.10 (results of the F6.2.9 prereg)", data=dict(
        epn="EMG-EPN-612 v2, Zenodo 4243260, CC BY 4.0 (Benalcázar et al., Escuela Politécnica Nacional)",
        grabmyo="GRABMyo v1.1.0, PhysioNet doi:10.13026/89dm-f662, CC BY 4.0 (Jiang, Pradhan & He)"))
    out["checks"] = checks
    out["G_I"] = integrity(c, cg)
    out["operating_points"] = op_json(ops)
    # G-R1 counts: old flags, F6.2.8 operating point
    f8 = json.loads((OLD / "results" / "summary.json").read_text(encoding="utf-8"))
    So = stats_for(QX, mn, "q", lambda s: q_old(s, zo), c["op_x"]["T"], c["op_x"]["tau"])
    Se1 = stats_for(QX, mn, "q", lambda s: q_old(s, zo, True), c["op_x"]["T"], c["op_x"]["tau"])
    acc_o = float((So["n_corr"] / np.maximum(So["n_act"], 1)).mean())
    acc_e1 = float((Se1["n_corr"] / np.maximum(Se1["n_act"], 1)).mean())
    lost_o = dict(bad=int(So["lost_flag"][:, 0].sum()), saturated=int(So["lost_flag"][:, 1].sum()),
                  gate=int(So["lost_gate"].sum()))
    f8lost = f8["Q_X"]["lost"]["by_cause"]
    out["G_R1_counts"] = dict(
        k_ra=int(So["k_ra"].sum()), n_rest=int(So["n_rest"].sum()), acc=acc_o, acc_f628=f8["Q_X"]["accuracy"]["mean"],
        e1_acc=acc_e1, e1_acc_f628=f8["exploratory_Q_X_no_saturated_flag"]["accuracy"]["mean"], lost=lost_o,
        pass_=bool(int(So["k_ra"].sum()) == f8["Q_X"]["rest_as_active"]["k"]
                   and int(So["n_rest"].sum()) == f8["Q_X"]["rest_as_active"]["n"]
                   and acc_o == f8["Q_X"]["accuracy"]["mean"] and acc_e1 == f8["exploratory_Q_X_no_saturated_flag"]["accuracy"]["mean"]
                   and lost_o == dict(bad=f8lost["bad"], saturated=f8lost["saturated"], gate=f8lost["gate"])))
    # ---- primary, E-Q (reused)
    Sn = stats_for(QX, mn, "q", new, X["T"], X["tau_v0"])
    Sr = stats_for(QX, mn, "q", ref, X["T"], X["tau_v0"])
    q1 = block(Sn, 1)
    out["EQ_X_new_v0"] = q1
    out["EQ_X_reference_v0"] = block(Sr, 11)
    h1r = paired(Sr, Sn, 1)
    out["H1r"] = dict(pass_=bool(h1r["acc"]["lo"] >= -0.01), delta=h1r["acc"]["delta"], lower=h1r["acc"]["lo"],
                      upper=h1r["acc"]["hi"], line=-0.01, set="E-Q (reused)")
    out["H1_fitness"] = dict(pass_=bool(q1["accuracy"]["lo"] >= 0.70), lower=q1["accuracy"]["lo"],
                             mean=q1["accuracy"]["mean"], line=0.70, note="known-fail fitness line (prereg 7.2)",
                             set="E-Q (reused)")
    ra = q1["rest_as_active"]
    out["H2"] = dict(pass_=bool(ra["hi"] <= 0.02), point=ra["rate"], upper=ra["hi"], k=ra["k"], n=ra["n"], line=0.02,
                     set="E-Q (reused)")
    cal = q1["calibration"]
    out["H4"] = dict(pass_=bool(cal["ece"] <= 0.05 and cal["hce"] <= 0.10 and cal["hce_hi"] <= 0.15), ece=cal["ece"],
                     hce=cal["hce"], hce_upper=cal["hce_hi"], set="E-Q (reused)")
    nsr = {k: ns_table(v) for k, v in ns_epn.items()}
    out["NS"] = nsr
    h3_sets = ("EQB_X", "EQ_X")
    out["H3"] = dict(pass_=bool(all(nsr[s][k]["pass_"] for s in h3_sets for k in F.MUST_BLOCK)),
                     per_set={s: bool(all(nsr[s][k]["pass_"] for k in F.MUST_BLOCK)) for s in h3_sets},
                     failing={s: [k for k in F.MUST_BLOCK if not nsr[s][k]["pass_"]] for s in h3_sets},
                     set="E-QB (fresh) and E-Q (reused)")
    b5 = blk_rate(QBX, X["T"], oE, 2)
    out["H5"] = dict(pass_=bool(b5["rate"] <= 0.015 and b5["hi"] <= 0.025), **b5, set="E-QB (fresh, label-free)")
    out["composite_A_input_checks_fixed"] = bool(out["H1r"]["pass_"] and out["H2"]["pass_"] and out["H3"]["pass_"]
                                                  and out["H4"]["pass_"] and out["H5"]["pass_"])
    out["composite_B_X_fit_for_replay"] = bool(out["composite_A_input_checks_fixed"] and out["H1_fitness"]["pass_"])
    # ---- secondary (Holm)
    S1v = stats_for(QX, mn, "q", new, X["T"], X["tau_v1"])
    v1 = block(S1v, 3)
    g = gen9("boot", (3, 8))
    k, n = S1v["k_ra"], S1v["n_rest"]
    bs = np.concatenate([k[i].sum(1) / n[i].sum(1) for i in CORE.boot_index(g, len(k), 10000)])
    p1 = float((bs >= ALPHA_R).mean())
    s2 = paired(Sn, S1v, 4, line=-0.02)
    pv = {"S1": p1, "S2": s2["p_acc_delta_le_line"]}
    out["EQ_X_new_v1"] = v1
    out["S1"] = dict(rate=v1["rest_as_active"]["rate"], upper=v1["rest_as_active"]["hi"], p=p1, line=ALPHA_R,
                     tau_v1=X["tau_v1"], set="E-Q (reused)")
    out["S2"] = dict(delta=s2["acc"]["delta"], lower=s2["acc"]["lo"], p=pv["S2"], line=-0.02, set="E-Q (reused)")
    out["holm"] = CORE.holm(pv)
    # ---- report rows
    out["EQ_X_old_flags_v0"] = block(stats_for(QX, mn, "q", old, X["T"], X["tau_v0"]), 12)
    out["EQ_X_rail_only_v0"] = block(stats_for(QX, mn, "q", rail_only, X["T"], X["tau_v0"]), 13)
    out["EQ_X_plaus_only_v0"] = block(stats_for(QX, mn, "q", plaus_only, X["T"], X["tau_v0"]), 14)
    rec_n = rec_c = 0
    for u, s in QX.items():
        qo, qn = old(s), new(s)
        p5 = E.post5(s, X["T"], mn[f"q{u}"])
        cls = 1 + np.sort(mn[f"q{u}"])
        top = cls[np.argmax(p5[:, 1:], 1)]
        act = np.isin(s["label"], cls)
        recv = act & (qo == 2) & (qn != F.Q_RAIL)
        rec_n += int(recv.sum())
        rec_c += int((recv & (qn == 0) & (1 - p5[:, 0] > X["tau_v0"]) & (top == s["label"])).sum())
    n_sat = int(sum(((old(s) == 2) & np.isin(s["label"], 1 + np.sort(mn[f"q{u}"]))).sum() for u, s in QX.items()))
    out["M_REC"] = dict(active_flagged_saturated_f627=n_sat, passed_by_rail_rule=rec_n, of_which_correct_call=rec_c)
    out["EQ_X_alpha"] = {a: dict(v0=block(stats_for(QX, mn, "q", new, X["T"], o["tau_v0"]), 15 + i)["rest_as_active"],
                                 v1=block(stats_for(QX, mn, "q", new, X["T"], o["tau_v1"]), 17 + i)["rest_as_active"])
                         for i, (a, o) in enumerate(oE["X_alpha"].items())}
    out["EQ_M_BLK"] = blk_rate(QX, X["T"], oE, 20)
    out["EQB_M_BLK_P"] = blk_rate(QBP, P["T"], oE, 21)
    K = ppl["K"]
    out["K_M_BLK"] = blk_rate({u: K[u]["X"] for u in sp["K"]}, X["T"], oE, 22)
    # per-feature report rule on E-QB
    pf_k = pf_n = 0
    for s in QBX.values():
        al = active_like(s, X["T"], None) & ~np.isin(q_of(s, oE, use_plaus=False), (F.Q_RAIL,))
        pf_k += int(F.per_feature_out(oE["plaus"], s["pf"][al]).sum()) if al.any() else 0
        pf_n += int(al.sum())
    out["EQB_per_feature_rule_block_share"] = pf_k / max(pf_n, 1)
    # P on the S1 test half (secondary line, no Holm)
    SP = stats_for(QP, mn, "q", new, P["T"], P["tau_v0"])
    SPr = stats_for(QP, mn, "q", ref, P["T"], P["tau_v0"])
    pb = block(SP, 5)
    pr = paired(SPr, SP, 5)
    out["P_S1_test_half_new_v0"] = pb
    out["P_S1_test_half_new_v1"] = block(stats_for(QP, mn, "q", new, P["T"], P["tau_v1"]), 6)
    out["P_lines"] = dict(H1_acc_lower=pb["accuracy"]["lo"], H1_pass=bool(pb["accuracy"]["lo"] >= 0.70),
                          H1r_lower=pr["acc"]["lo"], H1r_pass=bool(pr["acc"]["lo"] >= -0.01),
                          H2_upper=pb["rest_as_active"]["hi"], H2_pass=bool(pb["rest_as_active"]["hi"] <= 0.02),
                          H4=dict(ece=pb["calibration"]["ece"], hce=pb["calibration"]["hce"],
                                  hce_upper=pb["calibration"]["hce_hi"]),
                          H4_pass=bool(pb["calibration"]["ece"] <= 0.05 and pb["calibration"]["hce"] <= 0.10
                                       and pb["calibration"]["hce_hi"] <= 0.15),
                          H3_EQB_pass=bool(all(nsr["EQB_P"][k]["pass_"] for k in F.MUST_BLOCK)))
    out["P_lines"]["all_pass"] = bool(out["P_lines"]["H1_pass"] and out["P_lines"]["H2_pass"]
                                      and out["P_lines"]["H4_pass"] and out["P_lines"]["H3_EQB_pass"])
    R = ppl["R"]
    out["R_X_blockB"] = block(stats_for({u: R[u]["X"] for u in sp["R"]}, mn, "r", new, X["T"], X["tau_v0"],
                                        lambda s: s["blk"] == 1), 30)
    out["R_P_blockB"] = block(stats_for({u: R[u]["P"] for u in sp["R"]}, mn, "r", new, P["T"], P["tau_v0"]), 31)
    # ---- GRABMyo (secondary, reused)
    if cg is not None and gppl is not None:
        oG = ops["grab"]
        XG = oG["X"]
        mg = cg["sp"]["menus"]
        Rg = gppl["R"]
        gr = {}
        S = {}
        for i, name in enumerate(("day1", "day29", "rebase")):
            sets = {p: Rg[p]["X"][name] for p in cg["sp"]["R"]}
            S[name] = stats_for(sets, mg, "rg", lambda s: q_of(s, oG), XG["T"], XG["tau_v0"], ncls=GRAB_NCLS)
            gr[f"X_{name}_new_v0"] = block(S[name], 40 + i)
            gr[f"M_BLK_{name}"] = blk_rate(sets, XG["T"], oG, 43 + i)
        gr["drift_day29_minus_day1"] = paired(S["day1"], S["day29"], 46)
        gr["NS_day29"] = ns_table(ns_grab)
        gr["NS_day29_must_block_pass"] = bool(all(gr["NS_day29"][k]["pass_"] for k in F.MUST_BLOCK))
        out["grab"] = gr
    out["GRABMyoFlow"] = "not run (not downloaded; weak for this card)"
    if not OLDSCORE.privacy_ok(out):
        raise SystemExit("privacy check failed")
    b = json_bytes(out)
    p = write_once(RESULTS / "summary.json", b)
    log(f"{p.name} written sha256 {hashlib.sha256(b).hexdigest()}; privacy check pass")
    return out
