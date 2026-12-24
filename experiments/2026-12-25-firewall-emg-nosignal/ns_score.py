"""F6.2.11 operating points (prereg 4.2, 4.3, 5, 6), the pick on K (5.2), lines H1c-H5, Holm F-X / F-P, G1 / G2,
report rows (8) and results/summary.json (aggregates only; the F6.2.8 privacy check). Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np

import ns_feat as N
from ns_common import (ALPHA_R, CORE, E, F10, HERE, OLDSCORE, RESULTS, S10, gen11, json_bytes, log, write_once)

EPN_NCLS, GRAB_NCLS = 6, 7
S_CONF = 0.6  # M-CRA confidence line (prereg 7)


def boot(h: int, j: int):
    return gen11("nsd_boot", (h, j))


# ---------------------------------------------------------------- rows of real sets

def real_rows(s: dict, gf: np.ndarray, T: float, menu: np.ndarray, op10: dict) -> dict:
    """Decision inputs of a cached F6.2.10 set: F6.2.10 flags, 5-class u, s, full-class u, f5, detector features."""
    q10 = S10.q_of(s, op10)
    pfull = CORE.softmax_T(s["Z"], T)
    p5 = CORE.restrict(pfull, menu)
    feat = np.column_stack([gf, s["pf"][:, 1], s["pf"][:, 3]]) if len(gf) else np.zeros((0, len(N.G_NAMES)))
    return dict(q10=q10, u=1 - p5[:, 0], s=p5[:, 1:].max(1), uf=1 - pfull[:, 0], f5=s["pf"][:, 4], feat=feat,
                label=s["label"], miss=s["miss"], fr=s["fr"])


def ns_rows(R: np.ndarray) -> dict:
    R = np.atleast_2d(R) if len(R) else np.zeros((0, N.ROW_LEN))
    return dict(q10=R[:, N.R_Q].astype(int), u=R[:, N.R_U], s=R[:, N.R_S], uf=R[:, N.R_UF], f5=R[:, N.R_F5],
                feat=R[:, N.R_G:])


def decide(r: dict, rule: dict | None, tau: float, e_min: float | None) -> dict:
    ns = N.nosignal(rule, r["feat"]) if rule is not None and len(r["feat"]) else np.zeros(len(r["u"]), bool)
    q = N.final_flags(r["q10"], ns)
    called, low = N.calls(q, r["u"], r["f5"], tau, e_min)
    return dict(q=q, called=called, low=low, ns=ns)


def active_like(r: dict) -> np.ndarray:
    """Prereg 3 / F6.2.9 4.2: u_full > 0.5, not missing, not flat, not railed (F6.2.10 rail rule)."""
    return (r["uf"] > 0.5) & ~np.isin(r["q10"], (2, 3, 4))


def active_like_blk(r: dict) -> np.ndarray:
    """M-BLK denominator (F6.2.9 6): u_full > 0.5, not missing, not flat."""
    return (r["uf"] > 0.5) & ~np.isin(r["q10"], (3, 4))


# ---------------------------------------------------------------- operating points

def op_epn(c: dict, T: dict, K: dict, kns: dict) -> dict:
    """T: {u: {'X': rows}}; K: {u: {'X': rows, 'P': rows}}; kns: {u: {'X': {kind: rows}, 'P': {...}}}."""
    sp = c["sp"]
    FT = np.vstack([T[u]["X"]["feat"][active_like(T[u]["X"])] for u in sp["T"]])
    f5T = np.concatenate([T[u]["X"]["f5"][active_like(T[u]["X"])] for u in sp["T"]])
    FK = np.vstack([K[u]["X"]["feat"][active_like(K[u]["X"])] for u in sp["K"]])
    rules = N.fit_menu(FT, FK)
    singles = N.single_feature_rules(FT)
    e_min = float(np.percentile(f5T, 0.5))
    taus = {}
    for arm in ("X", "P"):
        us = [K[u][arm]["u"][K[u][arm]["label"] == 0] for u in sp["K"]]
        oks = [N.tau_off_ok(K[u][arm]["q10"][K[u][arm]["label"] == 0]) for u in sp["K"]]
        t, k = N.crc_tau(np.concatenate(us), np.concatenate(oks), ALPHA_R)
        v1 = F10.v1_tau(us, oks, ALPHA_R, boot(19, 0 if arm == "X" else 1))
        taus[arm] = dict(tau_off=t, exceed=k, n_rest=int(sum(len(x) for x in us)), v1=v1)
    table = []
    for name in N.MENU_NAMES:
        table.append(pick_row(name, rules[name], K, kns, sp["K"], taus, e_min))
    choice = N.pick(table)
    # coupled tau (report): F6.2.10 V0 loss with D* in the flag set (C4 not in the loss)
    rule = rules[choice["candidate"]]
    coupled = {}
    for arm in ("X", "P"):
        us, oks = [], []
        for u in sp["K"]:
            r = K[u][arm]
            m = r["label"] == 0
            q = N.final_flags(r["q10"], N.nosignal(rule, r["feat"]))
            us.append(r["u"][m])
            oks.append(q[m] == N.Q_GOOD)
        coupled[arm] = dict(zip(("tau", "exceed"), N.crc_tau(np.concatenate(us), np.concatenate(oks), ALPHA_R)))
    return dict(rules=rules, singles=singles, e_min=e_min, tau=taus, table=table, choice=choice, coupled=coupled,
                fit=dict(n_T_spans=int(len(FT)), n_K_spans=int(len(FK))))


def pick_row(name: str, rule: dict, K: dict, kns: dict, people, taus: dict, e_min: float) -> dict:
    out = dict(candidate=name)
    for arm in ("X", "P"):
        ca = cb = 0
        for u in people:
            for kind, R in kns[u][arm].items():
                if not len(R):
                    continue
                d = decide(ns_rows(R), rule, taus[arm]["tau_off"], e_min)
                if kind in N.TIER_A:
                    ca += int(d["called"].sum())
                elif kind in N.TIER_B:
                    cb += int(d["called"].sum())
        out[f"tierA_calls_{arm}"], out[f"tierB_calls_{arm}"] = ca, cb
    k = n = 0
    for u in people:
        r = K[u]["X"]
        al = active_like(r)
        d = decide(r, rule, taus["X"]["tau_off"], e_min)
        k += int((al & (r["q10"] == 0) & (d["ns"] | d["low"])).sum())
        n += int(al.sum())
    out["extra_block_share"] = k / max(n, 1)
    out["extra_block_k"], out["extra_block_n"] = k, n
    return out


def rule_json(rule: dict) -> dict:
    if rule["kind"] == "oneclass":
        return dict(kind="oneclass", q=rule["q"], theta=rule["theta"], n_fit=rule["model"]["n"],
                    mu=rule["model"]["mu"].tolist(), sd=rule["model"]["sd"].tolist())
    return dict(kind="floor", q=rule["q"], floors=rule["floors"], ceils=rule["ceils"])


def op_json(op: dict) -> dict:
    return dict(rules={k: rule_json(v) for k, v in op["rules"].items()},
                singles={k: rule_json(v) for k, v in op["singles"].items()}, e_min=op["e_min"],
                tau={a: dict(tau_off=v["tau_off"], exceed=v["exceed"], n_rest=v["n_rest"], v1_tau=v["v1"]["tau"],
                             v1_ucb=v["v1"]["ucb"], v1_feasible=v["v1"]["feasible"]) for a, v in op["tau"].items()},
                pick_table=op["table"], choice=op["choice"], coupled=op["coupled"], fit=op["fit"])


# ---------------------------------------------------------------- metric blocks

F11_TO_F10 = np.array([0, 1, 1, 2, 3, 4])  # card codes -> F6.2.10 codes for the person_stats adapter


def stats(sets: dict, rows: dict, menus: dict, prefix: str, T: float, tau: float, rule, e_min, mask_fn=None,
          ncls: int = EPN_NCLS, tau_eff: float | None = None) -> dict:
    """Per-person sufficient statistics (ei_eval.person_stats) under the card's decision. A no-signal or
    low-energy input is passed to person_stats as a blocking flag."""
    st, cra, nrest = [], [], []
    for u, s in sets.items():
        r = rows[u]
        d = decide(r, rule, tau, e_min)
        q = F11_TO_F10[d["q"]].copy()
        q[d["low"]] = 1
        mask = None if mask_fn is None else mask_fn(s)
        menu = menus[f"{prefix}{u}"]
        st.append(E.person_stats(F10.encode(s, q), menu, dict(T=T, tau=tau, z_hi=F10.ENC_ZHI), mask, ncls))
        sel = np.isin(s["label"], np.concatenate([[0], 1 + np.sort(menu)]))
        if mask is not None:
            sel &= mask
        rest = sel & (s["label"] == 0)
        cra.append(int((rest & d["called"] & (r["s"] >= S_CONF)).sum()))
        nrest.append(int(rest.sum()))
    out = E.stack(st)
    out["k_cra"], out["n_rest_cra"] = np.array(cra), np.array(nrest)
    return out


def block(S: dict, h_rate: tuple, h_acc: tuple, h_cal: tuple, h_cra: tuple | None = None) -> dict:
    acc_p = S["n_corr"] / np.maximum(S["n_act"], 1)
    ra = CORE.rate_ci(S["k_ra"], S["n_rest"], boot(*h_rate))
    ac = CORE.mean_ci(acc_p, boot(*h_acc))
    ca = CORE.calib_ci(S["cnt"], S["sp"], S["sy"], boot(*h_cal))
    cra = CORE.rate_ci(S["k_cra"], S["n_rest_cra"], boot(*(h_cra or (h_rate[0], 3))))
    n_act = int(S["n_act"].sum())
    lost = dict(gate=int(S["lost_gate"].sum()), **{f: int(S["lost_flag"][:, i].sum()) for i, f in
                                                     enumerate(("blocked_card_or_implausible", "railed", "flat",
                                                                "missing"))})
    return dict(people=int(len(acc_p)), rest_as_active=ra, confident_rest_as_active=cra,
                fa_per_hour_all_rest_60=dict(point=60 * ra["rate"], hi=60 * ra["hi"]),
                fa_per_hour_rest_share_20pct=dict(point=12 * ra["rate"], hi=12 * ra["hi"]),
                accuracy=ac, calibration={k: v for k, v in ca.items() if k != "reliability"},
                lost=dict(n_active=n_act, rate=sum(lost.values()) / max(n_act, 1), by_cause=lost),
                n_calls=int(len(S["s_calls"])))


def paired(A: dict, B: dict, g, line: float | None = None, reps: int = 10000) -> dict:
    """B - A, person-paired bootstrap of the mean accuracy."""
    accA, accB = A["n_corr"] / np.maximum(A["n_act"], 1), B["n_corr"] / np.maximum(B["n_act"], 1)
    da = np.concatenate([accB[i].mean(1) - accA[i].mean(1) for i in CORE.boot_index(g, len(accA), reps)])
    out = dict(delta=float(accB.mean() - accA.mean()), lo=float(np.percentile(da, 2.5)),
               hi=float(np.percentile(da, 97.5)))
    if line is not None:
        out["p_delta_le_line"] = float((da <= line).mean())
    return out


def boot_rate_p(k: np.ndarray, n: np.ndarray, g, line: float, reps: int = 10000) -> float:
    """Share of person-bootstrap reps with pooled rate >= line."""
    bs = np.concatenate([k[i].sum(1) / np.maximum(n[i].sum(1), 1) for i in CORE.boot_index(g, len(k), reps)])
    return float((bs >= line).mean())


def blk(rows: dict, rule, tau: float, e_min, g) -> tuple[dict, np.ndarray, np.ndarray]:
    """M-BLK (all flags of F6.2.10 and this card) over active-like spans; also the extra share (M-XBLK)."""
    k, n, kx = [], [], []
    for r in rows.values():
        al = active_like_blk(r)
        d = decide(r, rule, tau, e_min)
        bad = np.isin(d["q"], (N.Q_RAIL, N.Q_IMPL, N.Q_NOSIG)) | d["low"]
        k.append(int((al & bad).sum()))
        kx.append(int((al & (r["q10"] == 0) & (d["ns"] | d["low"])).sum()))
        n.append(int(al.sum()))
    k, n, kx = np.array(k), np.array(n), np.array(kx)
    ci = CORE.rate_ci(k, n, g)
    return dict(k=ci["k"], n=ci["n"], rate=ci["rate"], lo=ci["lo"], hi=ci["hi"],
                extra_k=int(kx.sum()), extra_share=float(kx.sum() / max(n.sum(), 1))), k, n


def ns_table(res: dict, rule, tau: float, e_min) -> dict:
    """res: {kind: rows (pooled over people)}."""
    out = {}
    for kind, R in res.items():
        r = ns_rows(R)
        d = decide(r, rule, tau, e_min)
        n, kc = int(len(r["u"])), int(d["called"].sum())
        fl = {nm: int((d["q"] == i).sum()) for i, nm in enumerate(N.FLAG_NAMES)}
        fl["low-energy"] = int(d["low"].sum())
        tier = "A" if kind in N.TIER_A else ("B" if kind in N.TIER_B else "adversarial")
        out[kind] = dict(n=n, calls=kc, cp_upper=CORE.cp_upper(kc, n) if n else None, flags=fl, tier=tier,
                         pass_=(kc == 0) if tier == "A" else ((CORE.cp_upper(kc, n) <= 1e-3) if tier == "B" else None))
    return out


def pool(per_person: list[dict], set_name: str) -> dict:
    out = {}
    for r in per_person:
        for kind, R in r[set_name].items():
            out.setdefault(kind, []).append(np.atleast_2d(R) if len(R) else np.zeros((0, N.ROW_LEN)))
    return {k: np.vstack(v) for k, v in out.items()}


def pool_files(paths, set_names=("EQ_X", "EQB_X", "EQB_P"), loader=None) -> dict:
    """Pools per-person NS rows file by file into preallocated arrays (two passes: sizes, then copy), so the
    pooled rows are held once."""
    from ns_common import load as _load
    loader = loader or _load
    size: dict = {}
    for f in paths:
        r = loader(f)
        for s in set_names:
            for k, R in r[s].items():
                size.setdefault(s, {}).setdefault(k, 0)
                size[s][k] += len(R)
    out = {s: {k: np.zeros((n, N.ROW_LEN)) for k, n in ks.items()} for s, ks in size.items()}
    pos = {s: {k: 0 for k in ks} for s, ks in size.items()}
    for f in paths:
        r = loader(f)
        for s in set_names:
            for k, R in r[s].items():
                if len(R):
                    out[s][k][pos[s][k]:pos[s][k] + len(R)] = R
                    pos[s][k] += len(R)
    return out


# ---------------------------------------------------------------- integrity (G-I, before G-OP)

def integrity(c: dict, cg: dict | None) -> dict:
    sp = c["sp"]
    R, K, T, Q = set(sp["R"]), set(sp["K"]), set(sp["T"]), set(sp["Q"])
    ok = dict(epn_roles_disjoint=not (R & K or R & T or K & T))
    src = "".join((HERE / f).read_text(encoding="utf-8") for f in ("ns_common.py", "ns_epn.py", "ns_grab.py"))
    ok["armband_detection_field_never_read"] = "myoDetection" not in src
    ok["no_extraction_no_photo"] = ".extract" not in src and ".png" not in src and ".jpg" not in src \
        and "userInfo" not in src
    sc = (HERE / "ns_score.py").read_text(encoding="utf-8")
    fit_src = sc[sc.index("def op_epn"):sc.index("def rule_json")]
    ok["epn_fits_use_T_and_K_only"] = all(t not in fit_src for t in ('"Q"', '"R"', "QB_", "EQ", "day"))
    gs = (HERE / "ns_grab.py").read_text(encoding="utf-8")
    gfit = gs[gs.index("def op_grab"):gs.index("def r_pass")]
    ok["grab_fits_use_Tg_and_Kg_only"] = all(t not in gfit for t in ('"R"', "day8", "day29", "G-F", "s3"))
    if cg is not None:
        r, k, t = set(cg["sp"]["R"]), set(cg["sp"]["K"]), set(cg["sp"]["T"])
        ok["grab_roles_disjoint"] = not (r & k or r & t or k & t)
    _ = Q
    return ok


# ---------------------------------------------------------------- summary

def privacy_path(obj, path: str = "") -> str | None:
    """First key path that fails the F6.2.8 privacy check (keys only; no value is printed)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not OLDSCORE.privacy_ok({k: 0}):
                return f"{path}/{k}"
            r = privacy_path(v, f"{path}/{k}")
            if r:
                return r
    elif isinstance(obj, list):
        if len(obj) > 16:
            return f"{path} (list of {len(obj)})"
        for i, v in enumerate(obj):
            r = privacy_path(v, f"{path}[{i}]")
            if r:
                return r
    elif isinstance(obj, str) and not OLDSCORE.privacy_ok(obj):
        return f"{path} (string)"
    return None


def summarise(c: dict, op: dict, P: dict, pooled: dict, grab: dict | None, gi: dict, checks: dict) -> dict:
    """P: {'Q': {u: rows-by-set}, 'QS': {u: cached sets}, 'R': ..., 'RS': ...}; pooled: test NS rows pooled over
    the Q people, {set: {kind: rows}} (pool_files)."""
    sp, mn = c["sp"], c["sp"]["menus"]
    op10 = c["op10"]
    TX, TP = op10["X"]["T"], op10["P"]["T"]
    ch = op["choice"]
    rule = op["rules"][ch["candidate"]]
    e_min = op["e_min"]
    tX, tP = op["tau"]["X"]["tau_off"], op["tau"]["P"]["tau_off"]
    Q, QS = P["Q"], P["QS"]
    sets = lambda nm: {u: QS[u][nm] for u in sp["Q"]}  # noqa: E731
    rows = lambda nm: {u: Q[u][nm] for u in sp["Q"]}  # noqa: E731
    out: dict = dict(card="F6.2.11 phase 2 (results of the F6.2.11 prereg)", data=dict(
        epn="EMG-EPN-612 v2, Zenodo 4243260, CC BY 4.0 (Benalcázar et al., Escuela Politécnica Nacional)",
        grabmyo="GRABMyo v1.1.0, PhysioNet doi:10.13026/89dm-f662, CC BY 4.0 (Jiang, Pradhan & He)"))
    out["checks"], out["G_I"], out["operating_points"] = checks, gi, op_json(op)
    out["pick"] = dict(choice=ch, table=op["table"])
    # ---- primary, E-Q (reused)
    Sn = stats(sets("X"), rows("X"), mn, "q", TX, tX, rule, e_min)
    Sref = stats(sets("X"), rows("X"), mn, "q", TX, op10["X"]["tau_v0"], None, None)  # F6.2.10 primary row
    q1 = block(Sn, (2, 0), (1, 1), (3, 2))
    out["EQ_X_card"] = q1
    out["EQ_X_f6210_primary"] = block(Sref, (2, 4), (1, 4), (3, 4), (2, 5))
    h1 = paired(Sref, Sn, boot(1, 9))
    out["H1c"] = dict(pass_=bool(h1["lo"] >= -0.01), **h1, line=-0.01, set="E-Q (reused)")
    ra = q1["rest_as_active"]
    out["H2"] = dict(pass_=bool(ra["hi"] <= 0.02), point=ra["rate"], upper=ra["hi"], k=ra["k"], n=ra["n"],
                     line=0.02, set="E-Q (reused)")
    cal = q1["calibration"]
    out["H4"] = dict(pass_=bool(cal["ece"] <= 0.05 and cal["hce"] <= 0.10 and cal["hce_hi"] <= 0.15),
                     ece=cal["ece"], hce=cal["hce"], hce_upper=cal["hce_hi"], set="E-Q (reused)")
    taus = {"EQ_X": tX, "EQB_X": tX, "EQB_P": tP}
    nst = {s: ns_table(pooled[s], rule, taus[s], e_min) for s in pooled}
    out["NS"] = nst
    a_sets = ("EQB_X", "EQ_X", "EQB_P")
    out["H3"] = dict(pass_=bool(all(nst[s][k]["pass_"] for s in a_sets for k in N.TIER_A)),
                     failing={s: [k for k in N.TIER_A if not nst[s][k]["pass_"]] for s in a_sets},
                     set="E-QB (reused signal, new draws) and E-Q; X and P")
    b_sets = ("EQB_X", "EQB_P")
    out["H3b"] = dict(pass_=bool(all(nst[s][k]["pass_"] for s in b_sets for k in N.TIER_B)),
                      upper={s: {k: nst[s][k]["cp_upper"] for k in N.TIER_B} for s in b_sets}, line=1e-3)
    b5, _, _ = blk(rows("QB_X"), rule, tX, e_min, boot(4, 0))
    out["H5"] = dict(pass_=bool(b5["rate"] <= 0.015 and b5["hi"] <= 0.025), **b5, set="E-QB (reused signal)")
    out["composite_N"] = bool(all(out[k]["pass_"] for k in ("H1c", "H2", "H3", "H3b", "H4", "H5")))
    # ---- Holm F-X
    S0 = stats(sets("X"), rows("X"), mn, "q", TX, tX, rule, None)  # D* without C4
    g = boot(5, 0)
    k1, k0 = Sn["k_cra"], S0["k_cra"]
    rs = []
    for i in CORE.boot_index(g, len(k1), 10000):
        a, b = k1[i].sum(1), k0[i].sum(1)
        rs.append(np.where(b > 0, a / np.maximum(b, 1), 1.0))
    rs = np.concatenate(rs)
    p_s1 = float((rs >= 0.8).mean())
    ratio = float(k1.sum() / k0.sum()) if k0.sum() else None
    p_s2 = boot_rate_p(Sn["k_ra"], Sn["n_rest"], boot(6, 0), ALPHA_R)
    out["S1"] = dict(ratio=ratio, k_with_c4=int(k1.sum()), k_without_c4=int(k0.sum()), p=p_s1, line=0.8)
    out["S2"] = dict(rate=ra["rate"], p=p_s2, line=ALPHA_R)
    out["holm_FX"] = CORE.holm({"S1": p_s1, "S2": p_s2})
    # ---- Holm F-P
    SPn = stats(sets("P"), rows("P"), mn, "q", TP, tP, rule, e_min)
    SPr = stats(sets("P"), rows("P"), mn, "q", TP, op10["P"]["tau_v0"], None, None)
    s3 = paired(SPr, SPn, boot(7, 9), line=-0.01)
    b4, k4, n4 = blk(rows("QB_P"), rule, tP, e_min, boot(8, 0))
    p_s4 = boot_rate_p(k4, n4, boot(8, 1), 0.015)
    out["S3"] = dict(delta=s3["delta"], lower=s3["lo"], p=s3["p_delta_le_line"], line=-0.01, set="P S1 test half")
    out["S4"] = dict(**b4, p=p_s4, line=0.015, set="E-QB under P")
    out["holm_FP"] = CORE.holm({"S3": s3["p_delta_le_line"], "S4": p_s4})
    out["P_S1_test_half_card"] = block(SPn, (7, 0), (7, 1), (7, 2))
    # ---- report rows (h 10-19)
    cand = {}
    for name in N.MENU_NAMES:
        rl = op["rules"][name]
        Sx = stats(sets("X"), rows("X"), mn, "q", TX, tX, rl, e_min)
        bx, _, _ = blk(rows("QB_X"), rl, tX, e_min, boot(10, 0))
        cand[name] = dict(picked=name == ch["candidate"], label="picked" if name == ch["candidate"] else
                          "not picked; exploratory",
                          acc_mean=float((Sx["n_corr"] / np.maximum(Sx["n_act"], 1)).mean()),
                          rest_as_active=float(Sx["k_ra"].sum() / Sx["n_rest"].sum()), EQB_block=bx,
                          NS_calls={s: {k: v["calls"] for k, v in ns_table(pooled[s], rl, taus[s], e_min).items()}
                                    for s in pooled})
    out["report_candidates"] = cand
    cX, cP = op["coupled"]["X"]["tau"], op["coupled"]["P"]["tau"]
    Sc = stats(sets("X"), rows("X"), mn, "q", TX, cX, rule, e_min)
    out["report_coupled_tau"] = dict(tau_X=cX, tau_P=cP, EQ_X=block(Sc, (11, 0), (11, 1), (11, 2)),
                                     NS_calls={s: {k: v["calls"] for k, v in ns_table(
                                         pooled[s], rule, cX if s != "EQB_P" else cP, e_min).items()}
                                         for s in pooled})
    out["report_no_c4"] = dict(EQ_X=block(S0, (12, 0), (12, 1), (12, 2)),
                               NS_calls={s: {k: v["calls"] for k, v in ns_table(pooled[s], rule, taus[s], None).items()}
                                         for s in pooled})
    out["report_single_features"] = {f: dict(EQB_block=blk(rows("QB_X"), rl, tX, e_min, boot(13, i))[0],
                                             NS_calls_EQB_X={k: v["calls"] for k, v in
                                                             ns_table(pooled["EQB_X"], rl, tX, e_min).items()})
                                     for i, (f, rl) in enumerate(op["singles"].items())}
    if "R" in P:
        RS, RR = P["RS"], P["R"]
        out["report_R_blockB_X"] = block(stats({u: RS[u]["X"] for u in sp["R"]}, {u: RR[u]["X"] for u in sp["R"]},
                                               mn, "r", TX, tX, rule, e_min, lambda s: s["blk"] == 1),
                                         (14, 0), (14, 1), (14, 2))
        out["report_R_blockB_P"] = block(stats({u: RS[u]["P"] for u in sp["R"]}, {u: RR[u]["P"] for u in sp["R"]},
                                               mn, "r", TP, tP, rule, e_min), (15, 0), (15, 1), (15, 2))
    out["report_M_CRA"] = dict(X=q1["confident_rest_as_active"],
                               P=out["P_S1_test_half_card"]["confident_rest_as_active"], s_line=S_CONF)
    out["report_fa_per_hour"] = dict(X=q1["fa_per_hour_all_rest_60"], P=out["P_S1_test_half_card"][
        "fa_per_hour_all_rest_60"])
    out["report_V1_tau_off_loss"] = {a: dict(tau=v["v1"]["tau"], ucb=v["v1"]["ucb"], feasible=v["v1"]["feasible"])
                                     for a, v in op["tau"].items()}
    if grab is not None:
        out["grab"] = grab
    if not OLDSCORE.privacy_ok(out):
        raise SystemExit(f"privacy check failed at {privacy_path(out)}")
    b = json_bytes(out)
    p = write_once(RESULTS / "summary.json", b)
    log(f"{p.name} written sha256 {hashlib.sha256(b).hexdigest()}; privacy check pass")
    _ = json
    return out
