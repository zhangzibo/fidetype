"""Prereg section 6: operating points from calibration data only.

Inputs: the calibration slots and D-fp items of the intent layer (K people under P, clean; Rg day 1 under X_G,
drift) and each trace's ErrP calibration pools. No test slot field is read.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import binom

from rt_common import ALPHA, ALT_ALPHAS, CONDITIONS, LAMBDA_E_PCT, SWEEP_PCT, best_remaining, crc_lambda, gen


def ltt_lambda(s, e, lam_e, wrong, grid_desc, delta=0.10, rate=0.02 / 5):
    """Main replay 5: fixed sequence from the safest lambda down; binomial tail; None if infeasible."""
    n = len(s)
    last = None
    for lam in grid_desc:
        k = int(((s >= lam) & (e < lam_e) & wrong).sum())
        if binom.cdf(k, n, rate) <= delta:
            last = float(lam)
        else:
            break
    return last


def pair_cal(items, pool, g, replace: bool) -> np.ndarray:
    """Main replay fit.pair_cal form: one calibration epoch of the item's truth class."""
    err = sorted([x for x in pool if x["label"] == 1], key=lambda q: q["row"])
    cor = sorted([x for x in pool if x["label"] == 0], key=lambda q: q["row"])
    if replace:
        return np.array([(err if x["wrong"] else cor)[int(g.integers(len(err if x["wrong"] else cor)))]["e"]
                         for x in items])
    pe, pc = g.permutation(len(err)), g.permutation(len(cor))
    ie = ic = 0
    out = []
    for x in items:
        if x["wrong"]:
            out.append(err[pe[ie]]["e"]); ie += 1
        else:
            out.append(cor[pc[ic]]["e"]); ic += 1
    return np.array(out)


def cal_v_map(lay: dict, emg_index_of_v=None) -> dict:
    """K person j (clean) or Rg person j (drift) -> virtual subject v whose ErrP pool pairs its items."""
    master, ci = lay["master"], CONDITIONS[lay["condition"]]
    if lay["condition"] == "clean":
        perm = gen("cal_fp_v", master, (ci,)).permutation(50)
        return {j: int(perm[j]) % 16 for j in range(50)}
    return {int(emg_index_of_v[v]): v for v in range(16)}


def fit_one(lay: dict, pools: dict, emg_index_of_v=None) -> tuple[dict, dict]:
    master, ci = lay["master"], CONDITIONS[lay["condition"]]
    cal = [x for x in lay["cal"] if x["called"]]
    s = np.array([x["s"] for x in cal]); w = np.array([x["wrong"] for x in cal]); t = np.array([x["tier"] for x in cal])
    lam = {tt: crc_lambda(s[t == tt], w[t == tt], ALPHA[tt]) for tt in (0, 1)}
    lam_e = {op: {} for op in LAMBDA_E_PCT}
    sweep = {}
    for v, pool in pools.items():
        ce = np.array([x["e"] for x in pool if x["label"] == 0])
        for op, q in LAMBDA_E_PCT.items():
            lam_e[op][v] = float(np.percentile(ce, q))
        sweep[v] = {str(q): float(np.percentile(ce, q)) for q in SWEEP_PCT}
    vmap = cal_v_map(lay, emg_index_of_v)
    lam2, n2 = {}, {}
    for tag, items, purpose, repl in (("cal", [x for x in cal if x["tier"] == 2], "cal_pair", False),
                                      ("fp", [x for x in lay["fp"] if x["tier"] == 2], "cal_pair_fp", True)):
        n2[tag] = (len(items), int(sum(x["wrong"] for x in items)))
        if not items:
            for op in LAMBDA_E_PCT:
                lam2[f"{tag}_{op}"] = None
            continue
        ss, ee, ww, vv = [], [], [], []
        for v in range(16):
            its = [x for x in items if vmap[x["j"]] == v]
            if not its:
                continue
            ev = pair_cal(its, pools[v], gen(purpose, master, (ci, v)), repl)
            for x, e in zip(its, ev):
                ss.append(x["s"]); ee.append(e); ww.append(x["wrong"]); vv.append(v)
        ss, ee, ww = map(np.array, (ss, ee, ww))
        grid_desc = np.percentile(ss, np.arange(101))[::-1]
        for op in LAMBDA_E_PCT:
            le = np.array([lam_e[op][v] for v in vv])
            lam2[f"{tag}_{op}"] = ltt_lambda(ss, ee, le, ww, grid_desc)
    alt = {}
    for a in ALT_ALPHAS:
        p2, bad = [], []
        for x in cal:
            o2 = best_remaining(x["posterior"], x["actual"])
            p2.append(x["posterior"][o2])
            bad.append(o2 != x["intended"])
        alt[str(a)] = crc_lambda(np.array(p2), np.array(bad), a)
    full = dict(lam0=lam[0], lam1=lam[1], lam_e=lam_e, lam_e_sweep=sweep, lam2=lam2, lam_alt=alt)
    agg = dict(lam0=lam[0], lam1=lam[1], n_cal_called_T0=int((t == 0).sum()), n_cal_called_T1=int((t == 1).sum()),
               n_cal_wrong_T0=int(w[t == 0].sum()), n_cal_wrong_T1=int(w[t == 1].sum()),
               lam2_feasible={k: v is not None for k, v in lam2.items()}, lam2_value=lam2,
               n_T2_items={f"{k}_items": v[0] for k, v in n2.items()}, n_T2_items_wrong={f"{k}_items": v[1] for k, v in n2.items()},
               lam_alt=alt, lam_e_median={op: float(np.median(list(lam_e[op].values()))) for op in lam_e})
    return full, agg
