"""F7.2.16 scoring (prereg 8, 9) from the persisted per-cluster count sums (e7_replay.persist). Pure numpy on
e7_core: it runs in the synthetic tests and under run.py --rescore. Our own code, Apache-2.0.

Bootstraps (prereg 9): ruled parts gen('e7_boot', M, (d,)) over the 16 ErrP people and gen('e7_boot_emg', M, (d,))
over the n_d EMG people of the set, 10,000 reps; report rows gen('e7_boot_report', M, (d, row_index)), 2,000 reps,
row_index 0 = ErrP person, 1 = EMG person (all), 2 = EMG person (training group), 3 = EMG person (testing group).
Every row uses the same weights for every arm and mode (paired).
"""
from __future__ import annotations

import numpy as np

import e7_core as K

GROUPS = ("training_group", "testing_group")
FV_LINE = 0.10        # F7.2.10 H1d (report here)
RA_LINE = 0.02        # F7.2.12 H2 (report here)


class Boots:
    def __init__(self, d: int, train: np.ndarray, reps: int, reps_report: int):
        n_d = len(train)
        self.e = K.Boot("e7_boot", (d,), 16, reps)
        self.m = K.Boot("e7_boot_emg", (d,), n_d, reps)
        self.re = K.Boot("e7_boot_report", (d, 0), 16, reps_report)
        self.rm = K.Boot("e7_boot_report", (d, 1), n_d, reps_report)
        self.rg = {g: K.Boot("e7_boot_report", (d, 2 + i), int(m.sum()), reps_report)
                   for i, (g, m) in enumerate(zip(GROUPS, (train, ~train))) if m.any()}


def _idx(P: dict, g: str) -> np.ndarray:
    tr = np.asarray(P["train"], bool)
    return np.arange(len(tr)) if g == "all" else np.flatnonzero(tr if g == "training_group" else ~tr)


def real(P: dict, mode: str, arm: str, g: str = "all", KK: str = "K0"):
    s = P["real"].get((mode, KK, arm, g))
    if s is None:
        return None
    ix = _idx(P, g)
    return s["errp"], {f: np.asarray(v)[ix] for f, v in s["emg"].items()}


def ns(P: dict, mode: str, arm: str, kind: str, g: str = "all", KK: str = "K0"):
    s = P["ns"].get((mode, KK, arm, kind, g))
    if s is None:
        return None
    ix = _idx(P, g)
    return s["errp"], {f: np.asarray(v)[ix] for f, v in s["emg"].items()}


def ns_tier_a(P: dict, mode: str, arm: str, g: str = "all", KK: str = "K0", kinds=K.TIER_A):
    xs = [ns(P, mode, arm, k, g, KK) for k in kinds]
    if any(x is None for x in xs):
        return None
    return K.pool([x[0] for x in xs]), K.pool([x[1] for x in xs])


def _two(be, bm, fe, fm, line, cp=None) -> dict:
    return K.two_way(be.stat(fe, line, "le"), bm.stat(fm, line, "le"), line, cp)


def lost_fn(x, dd):
    return lambda W: (W @ x["lost_total"] - W @ dd["lost_total"]) / (W @ dd["active"])


def parts(be, bm, P: dict, mode: str, g: str, n1_ok: bool) -> dict:
    """The five parts of prereg 8.1 for one set, mode and group (DS; C10 and D10 as references)."""
    C10, DS, D10 = (real(P, mode, a, g) for a in ("C10", "DS", "D10"))
    nA = ns_tier_a(P, mode, "DS", g)
    if C10 is None or DS is None or D10 is None or nA is None:
        return dict(missing=True)
    out = {}
    for arm, s in (("C10", C10), ("DS", DS)):
        p = _two(be, bm, K.R_(s[0]["WU1"], s[0]["N1"]), K.R_(s[1]["WU1"], s[1]["N1"]), K.LINES["S5"])
        p["k"], p["n"] = int(s[0]["WU1"].sum()), int(s[0]["N1"].sum())
        if not n1_ok:
            p["pass_95"] = False
            p["note"] = "G-N: fewer than 300 T1 test slots in the set; the part does not pass"
        out[f"S5_{arm}"] = p
    k, n = int(nA[0]["leak"].sum()), int(nA[0]["n"].sum())
    out["leak"] = _two(be, bm, K.R_(nA[0]["leak"], nA[0]["n"]), K.R_(nA[1]["leak"], nA[1]["n"]), K.LINES["leak"],
                       (k, n))
    out["M3"] = _two(be, bm, K.ratio_of(DS[0], C10[0], "conf", "comp"), K.ratio_of(DS[1], C10[1], "conf", "comp"),
                     K.LINES["M3"])
    out["lost"] = _two(be, bm, lost_fn(DS[0], D10[0]), lost_fn(DS[1], D10[1]), K.LINES["lost"])
    return out


def arm_table(br, P: dict, mode: str) -> dict:
    out = {}
    for arm in K.ARMS:
        s = real(P, mode, arm)
        if s is None:
            continue
        e = s[0]
        row = {}
        for t in range(4):
            row[f"T{t}"] = dict(N=int(e[f"N{t}"].sum()), wrong_unattended_n=int(e[f"WU{t}"].sum()),
                                wrong_commits=int(e[f"WA{t}"].sum()),
                                wrong_unattended=br.stat(K.R_(e[f"WU{t}"], e[f"N{t}"])))
        row["confirms"] = int(e["conf"].sum())
        row["active"] = int(e["active"].sum())
        row["lost_total"] = int(e["lost_total"].sum())
        row["spurious_calls"] = int(e["spurious"].sum())
        row["rest_slots"] = int(e["rest_slots"].sum())
        out[arm] = row
    return out


def per_kind(P: dict, mode: str, kinds, KK: str = "K0") -> dict:
    out = {}
    for arm in K.ARMS:
        row = {}
        for k in kinds:
            x = ns(P, mode, arm, k, "all", KK)
            if x is not None:
                row[k] = K.nsu_point(x[0])
        out[arm] = row
    return out


def score_set(P: dict, d: int, gates: dict, reps: int = K.REPS, reps_report: int = K.REPS_REPORT) -> dict:
    train = np.asarray(P["train"], bool)
    B = Boots(d, train, reps, reps_report)
    gates_ok = bool(all(v for v in gates.values() if isinstance(v, bool)))
    c10 = real(P, "CF", "C10")
    n1 = int(c10[0]["N1"].sum()) if c10 is not None else 0
    gn = n1 >= K.G_N_MIN
    ruled = parts(B.e, B.m, P, "CF", "all", gn)
    hyp = {}
    if not ruled.get("missing"):
        names = {"H1": K.PARTS_ALL, "H2": K.PARTS_H2, "H3": K.PARTS_ALL}
        for h in K.HOLM_ID[d]:
            hyp[h] = K.iut(ruled, names[h], gates_ok)
    rep = dict(P0=parts(B.re, B.rm, P, "P0", "all", gn))
    if not rep["P0"].get("missing"):
        rep["P0"]["all_five_pass"] = bool(all(rep["P0"][k]["pass_95"] for k in K.PARTS_ALL))
    dl = {}
    for arm in ("C10", "DS"):
        a, b = real(P, "P0", arm), real(P, "CF", arm)
        if a is None or b is None:
            continue
        fe = lambda W, a=a, b=b: K.R_(a[0]["WU1"], a[0]["N1"])(W) - K.R_(b[0]["WU1"], b[0]["N1"])(W)  # noqa: E731
        fm = lambda W, a=a, b=b: K.R_(a[1]["WU1"], a[1]["N1"])(W) - K.R_(b[1]["WU1"], b[1]["N1"])(W)  # noqa: E731
        dl[arm] = dict(errp=B.re.stat(fe), emg=B.rm.stat(fm))
    rep["delta_O_T1"] = dl
    t0 = {}
    for mode in K.MODES:
        for arm in ("C10", "DS"):
            s = real(P, mode, arm)
            if s is not None:
                t0[f"{mode}_{arm}"] = _two(B.re, B.rm, K.R_(s[0]["WU0"], s[0]["N0"]), K.R_(s[1]["WU0"], s[1]["N0"]),
                                           K.ALPHA_T[0])
    rep["T0"] = t0
    rep["arms"] = {mode: arm_table(B.re, P, mode) for mode in K.MODES}
    grp = {}
    for g in GROUPS:
        if g not in B.rg:
            continue
        s = real(P, "CF", "C10", g)
        n1g = int(s[0]["N1"].sum()) if s is not None else 0
        row = parts(B.re, B.rg[g], P, "CF", g, True)
        if not row.get("missing"):
            row["all_five_pass"] = bool(all(row[k]["pass_95"] for k in K.PARTS_ALL))
        row["T1_slots"] = n1g
        grp[g] = row
    rep["groups"] = grp
    ds = real(P, "CF", "DS")
    if ds is not None:
        rep["M4_false_vetoes_DS"] = _two(B.re, B.rm, K.R_(ds[0]["fv_right"], ds[0]["read_right"]),
                                         K.R_(ds[1]["fv_right"], ds[1]["read_right"]), FV_LINE)
        rep["M4_false_vetoes_DS"]["label"] = "reuse-driven"
        rep["RA_E2E_DS"] = _two(B.re, B.rm, K.R_(ds[0]["SPU"], ds[0]["rest_slots"]),
                                K.R_(ds[1]["SPU"], ds[1]["rest_slots"]), RA_LINE,
                                (int(ds[0]["SPU"].sum()), int(ds[0]["rest_slots"].sum())))
    dh = real(P, "CF", "DH")
    if dh is not None and ds is not None:
        rep["lost_DH_minus_DS"] = B.re.stat(lambda W: (W @ dh[0]["lost_total"] - W @ ds[0]["lost_total"])
                                            / (W @ ds[0]["active"]))
    rep["NSU_tier_A_pooled"] = {arm: K.nsu_point(x[0]) for arm in K.ARMS
                                if (x := ns_tier_a(P, "CF", arm)) is not None}
    if d == 1:      # A3: pre-stated, report only; the H3 ruled leak line is unchanged
        nr = ns_tier_a(P, "CF", "DS", kinds=tuple(k for k in K.TIER_A if k not in K.RAIL_KINDS))
        if nr is not None:
            k_, n_ = int(nr[0]["leak"].sum()), int(nr[0]["n"].sum())
            rep["leak_DS_without_rail_kinds"] = dict(
                _two(B.re, B.rm, K.R_(nr[0]["leak"], nr[0]["n"]), K.R_(nr[1]["leak"], nr[1]["n"]), K.LINES["leak"],
                     (k_, n_)), note="report only (A3): tier A without NS3, NS8, NS9, NS-r; the rail never fires on "
                                     "stored G-Force data (N3)")
    rep["NSU_tier_A_per_kind"] = per_kind(P, "CF", K.TIER_A)
    rep["tier_B"] = per_kind(P, "CF", K.TIER_B)
    rep["adversarial"] = per_kind(P, "CF", K.ADV)
    k2 = {}
    for arm in K.ARMS:
        row = dict(P["k2"].get(("CF", arm), {}))
        x = ns_tier_a(P, "CF", arm, "all", "K2")
        if x is not None:
            row.update(NSU_tier_A=int(x[0]["leak"].sum()), NSA_tier_A=int(x[0]["att"].sum()),
                       inputs=int(x[0]["n"].sum()))
        k2[arm] = row
    rep["K2"] = k2
    rep["lost_by_cause"] = {arm: P["lost_by_cause"][("CF", arm)] for arm in K.ARMS if ("CF", arm) in P["lost_by_cause"]}
    rep["spurious_shares"] = {arm: P["sp_shares"][("CF", arm)] for arm in K.ARMS if ("CF", arm) in P["sp_shares"]}
    rep["cost"] = {mode: dict(P["cost"].get(mode, {}), **P["extra"].get("lambda", {}).get(mode, {}))
                   for mode in K.MODES}
    for k in ("M_ACC", "SFR", "counts"):
        if k in P["extra"]:
            rep[k] = P["extra"][k]
    return dict(G_N=dict(T1_slots=n1, pass_=gn), gates=gates, gates_pass=gates_ok, parts=ruled, H=hyp, report=rep)


def score_all(Ps: dict, gates: dict, reps: int = K.REPS, reps_report: int = K.REPS_REPORT) -> dict:
    """Ps[d]: persisted sums of set d; gates[d]: that set's gate booleans. Holm over H1-H3 (prereg 8.2)."""
    sets = {K.SETS[d]: score_set(Ps[d], d, gates[d], reps, reps_report) for d in sorted(Ps)}
    H = {h: v for s in sets.values() for h, v in s["H"].items()}
    hol = K.holm({h: v["p"] for h, v in H.items()}) if H else {}
    final = {h: dict(iut_pass=H[h]["pass_"], p=H[h]["p"], p_parts=H[h]["p_parts"], holm_threshold=hol[h]["threshold"],
                     holm_reject=hol[h]["reject"], pass_=bool(H[h]["pass_"] and hol[h]["reject"]),
                     reading="shown" if (H[h]["pass_"] and hol[h]["reject"]) else "not shown")
             for h in H}
    return dict(sets=sets, holm=final)


def m_acc(accs: list[dict]) -> dict:
    """Pooled M-ACC and the quartiles of the per-person share right (no per-person row)."""
    n_act = sum(a["n_act"] for a in accs)
    n_right = sum(a["n_right"] for a in accs)
    n_rest = sum(a["n_rest"] for a in accs)
    n_sp = sum(a["n_spurious"] for a in accs)
    share = np.array([a["n_right"] / a["n_act"] for a in accs if a["n_act"]])
    q = np.percentile(share, [25, 50, 75]) if len(share) else [None] * 3
    return dict(active=n_act, right=n_right, right_share=n_right / n_act if n_act else None, rest=n_rest,
                spurious=n_sp, spurious_share=n_sp / n_rest if n_rest else None,
                share_q25=None if q[0] is None else float(q[0]), share_q50=None if q[1] is None else float(q[1]),
                share_q75=None if q[2] is None else float(q[2]))


def summary_doc(scored: dict, top: dict) -> dict:
    """The summary.json document (aggregates only). top: run-level fields (gates, hashes, runtime)."""
    return dict(card="F7.2.16 within-session firewall stack on fresh EMG-EPN-107 people (aggregates only)",
                estimand="R_t = unattended wrong commits at tier t / all test slots at tier t (G-S5 estimand)",
                card_master=K.M, masters=dict(K.MASTERS), holm=scored["holm"], sets=scored["sets"], **top)
