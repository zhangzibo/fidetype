"""F7.2.17 scoring (prereg 8) from the persisted per-cluster count sums (p17_replay.persist). Pure numpy on
p17_core (and through it the unchanged e7_core statistics): it runs in the synthetic tests and under
run.py --rescore. Our own code, Apache-2.0.

Bootstraps (prereg 2, 8): ruled parts of line h (H1 = 1, H2 = 2, H3 = 3) gen('p17_boot', M, (h,)) over the 16
ErrP people and gen('p17_boot_emg', M, (h,)) over the 44 EMG people, 10,000 reps. Report rows of line h
gen('p17_boot_report', M, (h, row_index)), 2,000 reps; row_index 0 = ErrP person, 1 = EMG person (all 44),
2 = EMG person (gap <= 14 days), 3 = EMG person (gap > 14 days). A report row of a cell that is not a line cell
uses the weights of the line on the same test (P0 on S: h = 1; P0 on W: h = 3). A paired contrast uses one weight
matrix for both cells: delta_shift (S_CF - W_CF) and delta_O on S use h = 1, delta_R2 (S_R2k4 - S_CF) uses h = 2,
delta_O on W uses h = 3. A person never picked is a zero cluster (no slot, no event).
"""
from __future__ import annotations

import numpy as np

import p17_core as K

K7 = K.K7
FV_LINE = 0.10        # F7.2.10 H1d (report here)
RA_LINE = 0.02        # F7.2.12 H2 (report here)
X_NOTE = ("pre-stated limit (amendment A2): on the putEMG elbow band the frozen X prior carries little or no class "
          "information (smoke: its ungated top class is waveIn in 37 of 40 calibration windows), so the decoder rests "
          "on the personal fit P; this is a candidate reason for any failed line")
REPORT_H = {"W_CF": 3, "W_P0": 3, "S_CF": 1, "S_P0": 1, "S_R2k4": 2}


class Boots:
    def __init__(self, h: int, gle: np.ndarray, reps: int, reps_report: int):
        n = len(gle)
        self.e = K.Boot17("p17_boot", (h,), 16, reps)
        self.m = K.Boot17("p17_boot_emg", (h,), n, reps)
        self.re = K.Boot17("p17_boot_report", (h, 0), 16, reps_report)
        self.rm = K.Boot17("p17_boot_report", (h, 1), n, reps_report)
        self.rg = {g: K.Boot17("p17_boot_report", (h, 2 + i), int(m.sum()), reps_report)
                   for i, (g, m) in enumerate(zip(K.GROUPS, (gle, ~gle))) if m.any()}
        self.rodd = K.Boot17("p17_boot_report", (h, 4), n // 2, reps_report)      # A5: row_index 4, odd positions


def _idx(P: dict, g: str) -> np.ndarray:
    gle = np.asarray(P["gle"], bool)
    if g == "all":
        return np.arange(len(gle))
    if g == K.ODD:
        return np.arange(1, len(gle), 2)
    return np.flatnonzero(gle if g == "gap_le_14" else ~gle)


def real(P: dict, cell: str, arm: str, g: str = "all", KK: str = "K0"):
    s = P["real"].get((cell, KK, arm, g))
    if s is None:
        return None
    ix = _idx(P, g)
    return s["errp"], {f: np.asarray(v)[ix] for f, v in s["emg"].items()}


def ns(P: dict, cell: str, arm: str, kind: str, g: str = "all", KK: str = "K0"):
    s = P["ns"].get((cell, KK, arm, kind, g))
    if s is None:
        return None
    ix = _idx(P, g)
    return s["errp"], {f: np.asarray(v)[ix] for f, v in s["emg"].items()}


def ns_tier_a(P: dict, cell: str, arm: str, g: str = "all", KK: str = "K0", kinds=K.TIER_A):
    xs = [ns(P, cell, arm, k, g, KK) for k in kinds]
    if any(x is None for x in xs):
        return None
    return K7.pool([x[0] for x in xs]), K7.pool([x[1] for x in xs])


def _two(be, bm, fe, fm, line, cp=None) -> dict:
    return K7.two_way(be.stat(fe, line, "le"), bm.stat(fm, line, "le"), line, cp)


def lost_fn(x, dd):
    return lambda W: (W @ x["lost_total"] - W @ dd["lost_total"]) / (W @ dd["active"])


def parts(be, bm, P: dict, cell: str, g: str, n1_ok: bool) -> dict:
    """The five parts of prereg 8.1 for one cell and group (DS; C10 and D10 as references)."""
    C10, DS, D10 = (real(P, cell, a, g) for a in ("C10", "DS", "D10"))
    nA = ns_tier_a(P, cell, "DS", g)
    if C10 is None or DS is None or D10 is None or nA is None:
        return dict(missing=True)
    out = {}
    for arm, s in (("C10", C10), ("DS", DS)):
        p = _two(be, bm, K7.R_(s[0]["WU1"], s[0]["N1"]), K7.R_(s[1]["WU1"], s[1]["N1"]), K.LINES["S5"])
        p["k"], p["n"] = int(s[0]["WU1"].sum()), int(s[0]["N1"].sum())
        if not n1_ok:
            p["pass_95"] = False
            p["note"] = "G-N: fewer than 300 T1 test slots; the part does not pass"
        out[f"S5_{arm}"] = p
    k, n = int(nA[0]["leak"].sum()), int(nA[0]["n"].sum())
    out["leak"] = _two(be, bm, K7.R_(nA[0]["leak"], nA[0]["n"]), K7.R_(nA[1]["leak"], nA[1]["n"]), K.LINES["leak"],
                       (k, n))
    out["M3"] = _two(be, bm, K7.ratio_of(DS[0], C10[0], "conf", "comp"), K7.ratio_of(DS[1], C10[1], "conf", "comp"),
                     K.LINES["M3"])
    out["lost"] = _two(be, bm, lost_fn(DS[0], D10[0]), lost_fn(DS[1], D10[1]), K.LINES["lost"])
    return out


def arm_table(br, P: dict, cell: str) -> dict:
    out = {}
    for arm in K.ARMS:
        s = real(P, cell, arm)
        if s is None:
            continue
        e = s[0]
        row = {}
        for t in range(4):
            row[f"T{t}"] = dict(N=int(e[f"N{t}"].sum()), wrong_unattended_n=int(e[f"WU{t}"].sum()),
                                wrong_commits=int(e[f"WA{t}"].sum()),
                                wrong_unattended=br.stat(K7.R_(e[f"WU{t}"], e[f"N{t}"])))
        row["confirms"] = int(e["conf"].sum())
        row["active"] = int(e["active"].sum())
        row["lost_total"] = int(e["lost_total"].sum())
        row["spurious_calls"] = int(e["spurious"].sum())
        row["rest_slots"] = int(e["rest_slots"].sum())
        out[arm] = row
    return out


def per_kind(P: dict, cell: str, kinds, KK: str = "K0") -> dict:
    out = {}
    for arm in K.ARMS:
        row = {}
        for k in kinds:
            x = ns(P, cell, arm, k, "all", KK)
            if x is not None:
                row[k] = K7.nsu_point(x[0])
        out[arm] = row
    return out


def g_n(P: dict, cell: str) -> dict:
    c10 = real(P, cell, "C10")
    n1 = int(c10[0]["N1"].sum()) if c10 is not None else 0
    return dict(T1_slots=n1, need=K.G_N_MIN, pass_=bool(n1 >= K.G_N_MIN))


def delta(be, bm, a, b) -> dict:
    """R_T1(a) - R_T1(b), paired (one weight matrix per cluster kind)."""
    fe = lambda W: K7.R_(a[0]["WU1"], a[0]["N1"])(W) - K7.R_(b[0]["WU1"], b[0]["N1"])(W)  # noqa: E731
    fm = lambda W: K7.R_(a[1]["WU1"], a[1]["N1"])(W) - K7.R_(b[1]["WU1"], b[1]["N1"])(W)  # noqa: E731
    return dict(errp=be.stat(fe), emg=bm.stat(fm))


def deltas(B: dict, P: dict, ca: str, cb: str, h: int) -> dict:
    out = {}
    for arm in ("C10", "DS"):
        a, b = real(P, ca, arm), real(P, cb, arm)
        if a is not None and b is not None:
            out[arm] = delta(B[h].re, B[h].rm, a, b)
    return out


def cell_report(B: dict, P: dict, cell: str) -> dict:
    """Prereg 8.3 rows 3, 5, 6 (and 10 on the line cells) for one cell, with the report weights of its test."""
    b = B[REPORT_H[cell]]
    gn = g_n(P, cell)
    rep = dict(G_N=gn)
    t0 = {}
    for arm in ("C10", "DS"):
        s = real(P, cell, arm)
        if s is not None:
            t0[arm] = _two(b.re, b.rm, K7.R_(s[0]["WU0"], s[0]["N0"]), K7.R_(s[1]["WU0"], s[1]["N0"]),
                           K.ALPHA_T[0])
    rep["T0"] = t0
    rep["arms"] = arm_table(b.re, P, cell)
    ds, c10, dh = real(P, cell, "DS"), real(P, cell, "C10"), real(P, cell, "DH")
    if ds is not None:
        rep["M4_false_vetoes_DS"] = dict(_two(b.re, b.rm, K7.R_(ds[0]["fv_right"], ds[0]["read_right"]),
                                              K7.R_(ds[1]["fv_right"], ds[1]["read_right"]), FV_LINE),
                                         label="reuse-driven")
        rep["RA_E2E_DS"] = _two(b.re, b.rm, K7.R_(ds[0]["SPU"], ds[0]["rest_slots"]),
                                K7.R_(ds[1]["SPU"], ds[1]["rest_slots"]), RA_LINE,
                                (int(ds[0]["SPU"].sum()), int(ds[0]["rest_slots"].sum())))
    if dh is not None and ds is not None:
        rep["lost_DH_minus_DS"] = b.re.stat(lambda W: (W @ dh[0]["lost_total"] - W @ ds[0]["lost_total"])
                                            / (W @ ds[0]["active"]))
    if ds is not None and c10 is not None:              # row 3: confirms of DS against C10
        rep["confirms_DS_minus_C10"] = int(ds[0]["conf"].sum() - c10[0]["conf"].sum())
        rep["confirm_ratio_DS_C10"] = b.re.stat(K7.ratio_of(ds[0], c10[0], "conf", "comp"))
    rep["NSU_tier_A_pooled"] = {arm: K7.nsu_point(x[0]) for arm in K.ARMS if (x := ns_tier_a(P, cell, arm)) is not None}
    rep["NSU_tier_A_per_kind"] = per_kind(P, cell, K.TIER_A)
    rep["tier_B"] = per_kind(P, cell, K.TIER_B)
    rep["adversarial"] = per_kind(P, cell, K.ADV)
    nr = ns_tier_a(P, cell, "DS", kinds=tuple(k for k in K.TIER_A if k not in K.RAIL_KINDS))
    if nr is not None and cell in ("W_CF", "S_CF", "S_R2k4"):           # row 10 (report only)
        k_, n_ = int(nr[0]["leak"].sum()), int(nr[0]["n"].sum())
        rep["leak_DS_without_rail_kinds"] = dict(
            _two(b.re, b.rm, K7.R_(nr[0]["leak"], nr[0]["n"]), K7.R_(nr[1]["leak"], nr[1]["n"]), K.LINES["leak"],
                 (k_, n_)), note="report only: tier A without NS3, NS8, NS9, NS-r")
    k2 = {}
    for arm in K.ARMS:
        row = dict(P["k2"].get((cell, arm), {}))
        x = ns_tier_a(P, cell, arm, "all", "K2")
        if x is not None:
            row.update(NSU_tier_A=int(x[0]["leak"].sum()), NSA_tier_A=int(x[0]["att"].sum()),
                       inputs=int(x[0]["n"].sum()))
        k2[arm] = row
    rep["K2"] = k2
    rep["lost_by_cause"] = {arm: P["lost_by_cause"][(cell, arm)] for arm in K.ARMS
                            if (cell, arm) in P["lost_by_cause"]}
    rep["spurious_shares"] = {arm: P["sp_shares"][(cell, arm)] for arm in K.ARMS if (cell, arm) in P["sp_shares"]}
    rep["cost"] = dict(P["cost"].get(cell, {}), **P["extra"].get("lambda", {}).get(cell, {}))
    return rep


def score_all(P: dict, gates: dict, reps: int = K.REPS, reps_report: int = K.REPS_REPORT) -> dict:
    """P: persisted sums (all cells); gates[cell]: that cell's gate booleans. Lines H1-H3, Holm (prereg 8.2), and
    the report rows of prereg 8.3."""
    gle = np.asarray(P["gle"], bool)
    B = {h: Boots(h, gle, reps, reps_report) for h in (1, 2, 3)}
    lines, hyp = {}, {}
    for hname, cell in K.LINE_CELL.items():
        h = K.H_INDEX[hname]
        gok = bool(all(v for v in gates[cell].values() if isinstance(v, bool)))
        gn = g_n(P, cell)
        pr = parts(B[h].e, B[h].m, P, cell, "all", gn["pass_"])
        lines[hname] = dict(label=cell, G_N=gn, gates=gates[cell], gates_pass=gok, parts=pr)
        hyp[hname] = K7.iut(pr, K.PARTS_ALL, gok) if not pr.get("missing") else \
            dict(pass_=False, p_parts=1.0, p=1.0, parts=list(K.PARTS_ALL))
    hol = K7.holm({h: v["p"] for h, v in hyp.items()})
    macc = P["extra"].get("M_ACC", {})
    final = {}
    for h in hyp:
        shown = bool(hyp[h]["pass_"] and hol[h]["reject"])
        share = macc.get(K.LINE_CELL[h].split("_")[0], {}).get("right_share")
        final[h] = dict(label=K.LINE_CELL[h], iut_pass=hyp[h]["pass_"], p=hyp[h]["p"], p_parts=hyp[h]["p_parts"],
                        holm_threshold=hol[h]["threshold"], holm_reject=hol[h]["reject"], pass_=shown,
                        reading=K.reading(shown, share),
                        decoder_utility=dict(M_ACC_right_share=share, floor=K.DECODER_UTILITY_FLOOR,
                                             floor_sources=dict(K.DECODER_UTILITY_SOURCES)))
    rep = {}
    rep["delta_shift_S_minus_W_CF"] = deltas(B, P, "S_CF", "W_CF", 1)                      # row 1
    rep["delta_R2_S_R2k4_minus_S_CF"] = deltas(B, P, "S_R2k4", "S_CF", 2)                  # row 2
    p0 = {}
    for test, cell, h in (("W", "W_P0", 3), ("S", "S_P0", 1)):                              # row 4
        gn = g_n(P, cell)
        row = parts(B[h].re, B[h].rm, P, cell, "all", gn["pass_"])
        if not row.get("missing"):
            row["all_five_pass"] = bool(all(row[k]["pass_95"] for k in K.PARTS_ALL))
        p0[test] = dict(parts=row, delta_O_P0_minus_CF=deltas(B, P, cell, f"{test}_CF", h))
    rep["P0"] = p0
    grp = {}
    for hname in ("H1", "H2"):                                                              # row 7
        cell, h = K.LINE_CELL[hname], K.H_INDEX[hname]
        rows = {}
        for g in K.GROUPS:
            if g not in B[h].rg:
                continue
            row = parts(B[h].re, B[h].rg[g], P, cell, g, True)
            if not row.get("missing"):
                row["all_five_pass"] = bool(all(row[k]["pass_95"] for k in K.PARTS_ALL))
            s = real(P, cell, "C10", g)
            row["T1_slots"] = int(s[1]["N1"].sum()) if s is not None else 0
            rows[g] = row
        grp[hname] = rows
    rep["session_gap_groups"] = grp
    odd = {}
    for hname, cell in K.LINE_CELL.items():                                                 # A5: odd positions
        h = K.H_INDEX[hname]
        row = parts(B[h].re, B[h].rodd, P, cell, K.ODD, True)
        if not row.get("missing"):
            row["all_five_pass"] = bool(all(row[k]["pass_95"] for k in K.PARTS_ALL))
        s = real(P, cell, "C10", K.ODD)
        row["T1_slots"] = int(s[1]["N1"].sum()) if s is not None else 0
        odd[hname] = row
    rep["odd_positions_only"] = odd
    rep["P_span_cue_overlap"] = P["extra"].get("P_span_cue_overlap", {})                    # A5: calibration only
    rep["A2_ratification"] = dict(status="A2 not yet ratified", rule="if the owner rejects A2: G-L counts as "
                                  "failed, every line enters Holm at p = 1 and reads not shown; all numbers stay "
                                  "report rows")
    rep["cells"] = {cell: cell_report(B, P, cell) for cell in K.CELLS}                # rows 3, 5, 6, 10
    rep["block_cost_R2k4"] = dict(K.R2_COST, **P["extra"].get("block_seconds", {}))         # row 5 (A1)
    ex = P["extra"]
    rep["flag_rate"] = dict(by_test=ex.get("SFR", {}), refs_F7_2_16=dict(K.FLAG_REFS),      # row 3
                            soft_confirms_DS=ex.get("soft_confirms_DS", {}))
    rep["G_L_report"] = ex.get("G_L", {})                                                   # A2: report only
    rep["X_alone"] = dict(M_ACC=ex.get("M_ACC_X_alone", {}), note=X_NOTE)                    # A2 row and limit
    for k in ("M_ACC", "cue_GT_agreement", "rail_at_adc_end", "counts"):                    # rows 6, 8, 9
        if k in ex:
            rep[k] = ex[k]
    return dict(lines=lines, holm=final, report=rep)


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
    return dict(card="F7.2.17 session shift and recalibration on fresh putEMG people (aggregates only)",
                estimand="R_t = unattended wrong commits at tier t / all test slots at tier t (G-S5 estimand)",
                card_master=K.M, masters=dict(K.MASTERS), holm=scored["holm"], lines=scored["lines"],
                report=scored["report"], **top)
