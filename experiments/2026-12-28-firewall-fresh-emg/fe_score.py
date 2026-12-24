"""F7.2.12 scoring (prereg 6, 8, 9): H1 on DS (K0, 2,048 Hz), Holm H2, the gate G-S5, and the report rows (rate
row, session rows, jackknifes, ties, adversarial kinds, K2, SFR / SFC, DSa floors, M-ACC). Aggregates only. Our own
code, Apache-2.0.

Sums and statistics are the F7.2.9 rt_score and F7.2.10 sn_score functions, unchanged. Two cluster bootstraps
(prereg 9): ErrP person (16; gen('fe_boot', M, (0,))) and EMG person (the Flow people present; gen('fe_boot_emg',
M, (0,))); report rows use gen('fe_boot_report', M, (0, 0)) and (0, 1) with 2,000 reps. A ruled upper is the
larger of the two bootstrap uppers (H1a and H2 also the Clopper-Pearson upper); p is the larger p.
"""
from __future__ import annotations

import numpy as np

import fe_common as C
import fe_core as K

LINES = dict(a=K.NS_LINE, b=K.M3_LINE, c=K.LOST_LINE, d=K.FV_LINE)


class Boots:
    def __init__(self, n_emg: int, reps: int, reps_report: int):
        self.e = C.boot("fe_boot", (K.CI,), 16, reps)
        self.m = C.boot("fe_boot_emg", (K.CI,), n_emg, reps)
        self.re = C.boot("fe_boot_report", (K.CI, 0), 16, reps_report)
        self.rm = C.boot("fe_boot_report", (K.CI, 1), n_emg, reps_report)


def emg_cl(a: dict, people: np.ndarray) -> np.ndarray:
    cl = np.searchsorted(people, a["emg"])
    if not np.array_equal(people[cl], a["emg"]):
        raise SystemExit("EMG person not in the cluster list")
    return cl


def sums2(a: dict, people: np.ndarray) -> tuple[dict, dict]:
    """rt_score.sums by ErrP person (16) and by EMG person (the people list, sorted)."""
    S = C.Earlier.S
    se = S.sums(a, "person")
    b = dict(a, person=emg_cl(a, people))
    sm = S.sums(dict(b, emg=b["person"]), "emg") if len(np.unique(b["person"])) == len(people) else None
    if sm is None:
        raise SystemExit("an EMG person has no slot in this array")
    return se, sm


def nsums2(a: dict, people: np.ndarray) -> tuple[dict, dict]:
    return K.ns_sums_by(a, a["person"], 16), K.ns_sums_by(a, emg_cl(a, people), len(people))


def part(be, bm, fe, fm, line, cp=None) -> dict:
    return K.two_way(be.stat(fe, line, "le"), bm.stat(fm, line, "le"), line, cp)


def h_parts(B, be, bm, sX, sC, sD, nX) -> dict:
    """The four H1 lines of DS (prereg 8.1) with both bootstraps."""
    S = C.Earlier.S
    R_ = S.R_
    out = {}
    out["a"] = part(be, bm, R_(nX[0]["leak"], nX[0]["n"]), R_(nX[1]["leak"], nX[1]["n"]), K.NS_LINE,
                    (int(nX[0]["leak"].sum()), int(nX[0]["n"].sum())))
    out["b"] = part(be, bm, S.ratio_of(sX[0], sC[0], "conf", "comp"), S.ratio_of(sX[1], sC[1], "conf", "comp"),
                    K.M3_LINE)
    lost = lambda x, d: (lambda W: (W @ x["lost_total"] - W @ d["lost_total"]) / (W @ d["active"]))  # noqa: E731
    out["c"] = part(be, bm, lost(sX[0], sD[0]), lost(sX[1], sD[1]), K.LOST_LINE)
    out["d"] = part(be, bm, R_(sX[0]["fv_right"], sX[0]["read_right"]), R_(sX[1]["fv_right"], sX[1]["read_right"]),
                    K.FV_LINE)
    out["all_pass"] = bool(all(out[k]["pass_95"] for k in "abcd"))
    out["p"] = float(max(out[k]["p"] for k in "abcd"))
    return out


def ra(be, bm, s2: tuple) -> dict:
    """H2 RA-E2E: no-action slots with an unattended commit / no-action slots (rt_score.ra_e2e terms)."""
    R_ = C.Earlier.S.R_
    k, n = int(s2[0]["SPU"].sum()), int(s2[0]["rest_slots"].sum())
    return part(be, bm, R_(s2[0]["SPU"], s2[0]["rest_slots"]), R_(s2[1]["SPU"], s2[1]["rest_slots"]), K.RA_LINE,
                (k, n))


def s5(bt, s: dict) -> dict:
    return C.Earlier.SS.s5(bt, s)


def nsu_point(s: dict) -> dict:
    k, n = int(s["leak"].sum()), int(s["n"].sum())
    return dict(k=k, n=n, est=k / n if n else None, cp_hi=K.cp_upper(k, n), calls=int(s["calls"].sum()),
                attended=int(s["att"].sum()), confirms=int(s["conf"].sum()))


def score(real: dict, ns: dict, people: np.ndarray, gates: dict, extra: dict, reps=K.REPS,
          reps_report=K.REPS_REPORT, ruled: bool = True) -> dict:
    """real[(K, arm)]: rt_score arrays of real slots; ns[(K, arm, kind)]: no-signal arrays (with emg)."""
    E = C.Earlier
    S, SS = E.S, E.SS
    B = Boots(len(people), reps, reps_report)
    arms = sorted({a for (_k, a) in real if _k == "K0"})
    sm = {a: sums2(real[("K0", a)], people) for a in arms}
    nsk = {(a, k): nsums2(ns[("K0", a, k)], people) for a in arms for k in K.KINDS if ("K0", a, k) in ns}
    nsA = {a: (K.pool([nsk[(a, k)][0] for k in K.TIER_A]), K.pool([nsk[(a, k)][1] for k in K.TIER_A]))
           for a in arms if all((a, k) in nsk for k in K.TIER_A)}
    out = dict(arms={a: S.arm_report(B.re, sm[a][0], sm["C10"][0]) for a in arms})
    for a in arms:
        out["arms"][a]["L_by_cause"] = S.lost_by_cause(real[("K0", a)])
        out["arms"][a]["SP_shares"] = S.spurious_shares(real[("K0", a)])
        out["arms"][a]["RA_E2E_two_way"] = ra(B.re, B.rm, sm[a])
    out["gates_S5"] = {a: s5(B.e, sm[a][0]) for a in ("C10", "DS") if a in sm}
    out["gates_S5_emg_report"] = {a: s5(B.rm, sm[a][1]) for a in ("C10", "DS") if a in sm}
    s5ok = all(st["pass_"] for a in out["gates_S5"] for st in out["gates_S5"][a].values())
    gate_ok = bool(all(gates.values()))
    if ruled and "DS" in sm and "DS" in nsA:
        h = h_parts(B, B.e, B.m, sm["DS"], sm["C10"], sm["D10"], nsA["DS"])
        out["H1"] = dict(pass_=bool(gate_ok and s5ok and h["all_pass"]), gates_pass=gate_ok, S5_pass=s5ok, parts=h)
        h2 = ra(B.e, B.m, sm["DS"])
        out["holm"] = dict(H2=dict(S.holm({"H2": h2["p"]})["H2"], stat=h2,
                                   pass_=bool(gate_ok and s5ok and h2["pass_95"] and h2["p"] <= 0.05)))
    rep = {}
    if "DH" in sm and "DS" in sm:
        rep["lost_DH_minus_DS"] = B.re.stat(lambda W: (W @ sm["DH"][0]["lost_total"] - W @ sm["DS"][0]["lost_total"])
                                            / (W @ sm["DS"][0]["active"]))
    rep["NSU_per_kind"] = {a: {k: nsu_point(nsk[(a, k)][0]) for k in K.KINDS if (a, k) in nsk} for a in arms}
    rep["NSU_tierA_pooled"] = {a: dict(nsu_point(nsA[a][0]), errp=SS.nsu_stat(B.re, nsA[a][0], None),
                                       emg=SS.nsu_stat(B.rm, nsA[a][1], None)) for a in nsA}
    rep["jackknife_errp_person"] = {a: SS.jackknife(B.e, SS.h_fns(sm[a][0], sm["C10"][0], sm["D10"][0], nsA[a][0]),
                                                    LINES) for a in ("DS",) if a in sm and a in nsA}
    rep["jackknife_emg_person"] = {a: SS.jackknife(B.m, SS.h_fns(sm[a][1], sm["C10"][1], sm["D10"][1], nsA[a][1]),
                                                   LINES) for a in ("DS",) if a in sm and a in nsA}
    rep["ns_argmax_ties"] = {a: dict(tierA=int(nsA[a][0]["ties"].sum()), tierA_calls=int(nsA[a][0]["calls"].sum()),
                                     all_kinds=int(sum(nsk[(a, k)][0]["ties"].sum() for k in K.KINDS if (a, k) in nsk)))
                             for a in nsA}
    rep["adversarial_report_only"] = {a: {k: nsu_point(nsk[(a, k)][0]) for k in K.ADV if (a, k) in nsk}
                                      for a in arms}
    k2 = {}
    for a in arms:
        if ("K2", a) in real:
            r2 = real[("K2", a)]
            k2[a] = dict(attended_wrong_commits_real=int(((r2["committed_wrong"] > 0) & (r2["unatt"] == 0)).sum()),
                         unattended_wrong_commits_real=int((r2["wrong_unatt"] > 0).sum()))
            if all(("K2", a, k) in ns for k in K.TIER_A):
                p2 = K.pool([K.ns_sums_by(ns[("K2", a, k)], ns[("K2", a, k)]["person"], 16) for k in K.TIER_A])
                k2[a].update(NSA_tierA=int(p2["att"].sum()), NSU_tierA=int(p2["leak"].sum()), inputs=int(p2["n"].sum()))
    rep["K2"] = k2
    rep.update(extra)
    out["report"] = rep
    return out


def lines_point(real: dict, ns: dict, people: np.ndarray, reps_report: int = K.REPS_REPORT) -> dict:
    """Report form of the H1 lines and H2 (session rows, rate rows): both report bootstraps, no verdict."""
    S = C.Earlier.S
    B = Boots(len(people), 10, reps_report)
    have = all(("K0", a) in real for a in ("C10", "D10", "DS"))
    if not have:
        return dict(missing=True)
    sm = {a: sums2(real[("K0", a)], people) for a in ("C10", "D10", "DS")}
    out = {}
    if all(("K0", "DS", k) in ns for k in K.TIER_A):
        nA = (K.pool([nsums2(ns[("K0", "DS", k)], people)[0] for k in K.TIER_A]),
              K.pool([nsums2(ns[("K0", "DS", k)], people)[1] for k in K.TIER_A]))
        out = h_parts(B, B.re, B.rm, sm["DS"], sm["C10"], sm["D10"], nA)
    out["H2_RA_E2E"] = ra(B.re, B.rm, sm["DS"])
    out["M3_DS"] = B.re.stat(S.R_(sm["DS"][0]["conf"], sm["DS"][0]["comp"]))
    return out


def subset(d: dict, sess: int) -> dict:
    return {k: K.mask_arrays(v, v["sess"] == sess) for k, v in d.items()}


def rate_row(per_rate: dict) -> dict:
    """Prereg 8.3 row 1: tier-A NSU per kind under D10 and DS, SFR and the DS / C10 ratio per rate, and the
    pre-stated reading from NS7 under D10 (<= 0.5 % at 2,048 Hz and >= 5 % at 204.8 Hz: replicates; >= 5 % at
    2,048 Hz: does not replicate; else mixed)."""
    out = {}
    for k, d in per_rate.items():
        out[k] = dict(NSU={a: d["NSU_per_kind"].get(a, {}) for a in ("D10", "DS")}, SFR=d["SFR"],
                      M3_ratio_DS_C10=d.get("ratio"))
    n7 = {k: out[k]["NSU"]["D10"].get("NS7", {}) for k in out}
    called = {k: (v.get("calls", 0) / v["n"]) if v.get("n") else None for k, v in n7.items()}
    a, b = called.get("w2048"), called.get("w204.8")
    if a is not None and a >= 0.05:
        reading = "does not replicate"
    elif a is not None and b is not None and a <= 0.005 and b >= 0.05:
        reading = "replicates"
    else:
        reading = "mixed"
    out["NS7_called_share_D10"] = called
    out["reading"] = reading
    return out
