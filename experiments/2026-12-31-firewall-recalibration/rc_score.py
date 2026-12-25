"""F7.2.15 lines (prereg 5, 7, 8): the five H1 parts of one candidate on one set, with two cluster bootstraps
(ErrP person 16, EMG person), the cost rows and G-N. Sums and statistics are the F7.2.9 rt_score, F7.2.10 sn_score
and F7.2.12 fe_score functions, unchanged. Aggregates only. Our own code, Apache-2.0.

Bootstraps: ruled (half B, the chosen candidate) gen('rc_boot', M, (0,)) and gen('rc_boot_emg', M, (0,)),
10,000 reps; every other row gen('rc_boot_report', M, (set_index, 0)) and (set_index, 1), 2,000 reps.
"""
from __future__ import annotations

import numpy as np

import rc_common as C
import rc_core as H

F = C.F


def boot(purpose: str, key: tuple, n: int, reps: int):
    b = H.Boot(purpose, key, n, reps)
    b.stat = lambda fn, line=None, side=None: F.E.S.Boot.stat(b, fn, line, side)
    return b


def boots(n_emg: int, ruled: bool, si: int, reps: int | None = None):
    if ruled:
        r = reps or H.REPS
        return boot("rc_boot", (0,), 16, r), boot("rc_boot_emg", (0,), n_emg, r)
    r = reps or H.REPS_REPORT
    return boot("rc_boot_report", (si, 0), 16, r), boot("rc_boot_report", (si, 1), n_emg, r)


def parts(real: dict, ns: dict, people: list[int], ruled: bool, si: int, reps: int | None = None) -> dict:
    """The five H1 parts (prereg 7.1) plus false vetoes (report) and T0 rates (report)."""
    FSC, S, K12 = F.FSC, F.E.S, F.K12
    ppl = np.array(sorted(people))
    be, bm = boots(len(ppl), ruled, si, reps)
    sm = {a: FSC.sums2(real[("K0", a)], ppl) for a in ("C10", "D10", "DS")}
    nA = (K12.pool([FSC.nsums2(ns[("K0", "DS", k)], ppl)[0] for k in K12.TIER_A]),
          K12.pool([FSC.nsums2(ns[("K0", "DS", k)], ppl)[1] for k in K12.TIER_A]))
    h = FSC.h_parts(None, be, bm, sm["DS"], sm["C10"], sm["D10"], nA)
    out = dict(a=h["a"], b=h["b"], c=h["c"], d_false_veto_report=h["d"])
    for arm in ("C10", "DS"):
        se, sg = sm[arm]
        out[f"S5_{arm}"] = FSC.part(be, bm, S.R_(se["WU1"], se["N1"]), S.R_(sg["WU1"], sg["N1"]), H.LINES["S5"])
        out[f"S5_{arm}"].update(wrong_unatt=int(se["WU1"].sum()), slots=int(se["N1"].sum()))
        out[f"T0_{arm}_report"] = dict(be.stat(S.R_(se["WU0"], se["N0"])), wrong_unatt=int(se["WU0"].sum()),
                                       slots=int(se["N0"].sum()))
    out["H1"] = H.iut(out, H.PARTS_H1)
    out["H2"] = H.iut(out, H.PARTS_H2)
    return out


def cost_row(real: dict, cand: dict, lam_cells: list[dict]) -> dict:
    """Prereg 7.4: user time, T1 confirm share and confirms per 100 slots (C10, DS), lambda feasibility count."""
    out = dict(user_trials_per_session=cand["user_trials_per_session"],
               user_signal_s_per_session=cand["user_signal_s_per_session"],
               lambda_T1_infeasible_cells=int(sum(not c["feasible_T1"] for c in lam_cells)),
               lambda_cells=len(lam_cells))
    for arm in ("C10", "DS"):
        a = real[("K0", arm)]
        t1c = (np.asarray(a["tier"]) == 1) & (np.asarray(a["called"]) > 0)
        conf = np.asarray(a["conf"], float)
        out[f"{arm}_T1_called"] = int(t1c.sum())
        out[f"{arm}_T1_confirmed"] = int((t1c & (conf > 0)).sum())
        out[f"{arm}_confirms_per_100_slots"] = float(100 * conf.sum() / max(1, len(conf)))
    return out


def g_n(p: dict) -> dict:
    n = p["S5_C10"]["slots"]
    return dict(T1_slots=n, need=H.G_N_T1, ok=bool(n >= H.G_N_T1))
