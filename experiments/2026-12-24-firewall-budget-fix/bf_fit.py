"""Prereg section 5: operating points from calibration data only.

Reads the intent calibration slots (cal, cal_fp) of the intent layer and each trace's ErrP calibration pool
through a stripped read (only v -> calibration_pool is kept). It opens no test slot field.
Writes <derived>/operating_points_full.json (per virtual subject, local) and results/operating_points.json
(aggregates only).
"""
from __future__ import annotations

import json

import numpy as np
from scipy.stats import binom

from bf_common import (ALPHA, ALPHA_ALT, CONDITIONS, HERE, LAMBDA_E_PCT, OUT_DIR, TRACE_DIR, best_remaining,
                       crc_lambda, gen)

SWEEP_PCT = (95, 96, 97, 98, 99)
ALT_ALPHAS = (0.10, ALPHA_ALT, 0.30)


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


def pair_cal(sub_cal, pool, g, replace: bool):
    """Main replay fit.pair_cal, unchanged."""
    err = sorted([x for x in pool if x["label"] == 1], key=lambda q: q["row"])
    cor = sorted([x for x in pool if x["label"] == 0], key=lambda q: q["row"])
    if replace:
        out = []
        for x in sub_cal:
            src = err if x["wrong"] else cor
            out.append(src[int(g.integers(len(src)))]["e"])
        return np.array(out)
    pe, pc = g.permutation(len(err)), g.permutation(len(cor))
    ie = ic = 0
    out = []
    for x in sub_cal:
        if x["wrong"]:
            out.append(err[pe[ie]]["e"]); ie += 1
        else:
            out.append(cor[pc[ic]]["e"]); ic += 1
    return np.array(out)


def read_calibration(path) -> dict:
    trace = json.loads(open(path, encoding="utf-8").read())
    return {s["v"]: s["calibration_pool"] for s in trace["subjects"]}


def alt_gate(cal_slots: list[dict], alpha: float) -> float:
    """E2-5: remove the top-1 option, o2 = best remaining non-rest option; loss 1[p(o2) >= lam and o2 != intended]."""
    p2, bad = [], []
    for x in cal_slots:
        o2 = best_remaining(x["posterior"], x["actual"])
        p2.append(x["posterior"][o2])
        bad.append(o2 != x["intended"])
    return crc_lambda(np.array(p2), np.array(bad), alpha)


def fit_one(lay: dict, pools: dict, master: int, ci: int) -> tuple[dict, dict]:
    cal = [x for sub in lay["subjects"] for x in sub["cal"]]
    s = np.array([x["s"] for x in cal]); w = np.array([x["wrong"] for x in cal]); t = np.array([x["tier"] for x in cal])
    lam = {tt: crc_lambda(s[t == tt], w[t == tt], ALPHA[tt]) for tt in (0, 1)}
    lam_e = {op: {} for op in LAMBDA_E_PCT}
    sweep = {}
    for v, pool in pools.items():
        ce = np.array([x["e"] for x in pool if x["label"] == 0])
        for op, q in LAMBDA_E_PCT.items():
            lam_e[op][v] = float(np.percentile(ce, q))
        sweep[v] = {str(q): float(np.percentile(ce, q)) for q in SWEEP_PCT}
    lam2 = {}
    n2 = {}
    for part, purpose, repl, tag in (("cal", "cal_pair", False, "cal"), ("cal_fp", "cal_pair_fp", True, "fp")):
        ss, ee, ww, vv = [], [], [], []
        for sub in lay["subjects"]:
            v = sub["v"]
            e_c = pair_cal(sub[part], pools[v], gen(purpose, master, (ci, v)), repl)
            for x, ev in zip(sub[part], e_c):
                if x["tier"] == 2:
                    ss.append(x["s"]); ee.append(ev); ww.append(x["wrong"]); vv.append(v)
        ss, ee, ww = map(np.array, (ss, ee, ww))
        grid_desc = np.percentile(ss, np.arange(101))[::-1]
        n2[tag] = (int(len(ss)), int(ww.sum()))
        for op in LAMBDA_E_PCT:
            le = np.array([lam_e[op][v] for v in vv])
            lam2[f"{tag}_{op}"] = ltt_lambda(ss, ee, le, ww, grid_desc)
    alt = {str(a): alt_gate(cal, a) for a in ALT_ALPHAS}
    full = dict(lam0=lam[0], lam1=lam[1], lam_e=lam_e, lam_e_sweep=sweep, lam2=lam2, lam_alt=alt)
    agg = dict(lam0=lam[0], lam1=lam[1], n_cal_T0=int((t == 0).sum()), n_cal_T1=int((t == 1).sum()),
               lam2_feasible={k: v is not None for k, v in lam2.items()},
               lam2_value={k: v for k, v in lam2.items()},
               n_cal_T2=n2["cal"][0], n_cal_fp_T2=n2["fp"][0], n_cal_fp_T2_wrong=n2["fp"][1], lam_alt=alt,
               lam_e_median={op: float(np.median(list(lam_e[op].values()))) for op in lam_e})
    return full, agg


def main(masters: dict) -> dict:
    full, agg, grids = {}, {}, {}
    layers = {}
    for c in CONDITIONS:
        cal_s = {tt: [] for tt in range(4)}
        for r in masters:
            lay = json.loads((OUT_DIR / f"intent_{r}_{c}.json").read_text(encoding="utf-8"))
            layers[(r, c)] = lay
            for sub in lay["subjects"]:
                for x in sub["cal"]:
                    cal_s[x["tier"]].append(x["s"])
        grids[c] = {tt: np.percentile(np.array(cal_s[tt]), np.arange(101)).tolist() for tt in range(4)}
    for c, ci in CONDITIONS.items():
        for r, master in masters.items():
            pools = read_calibration(TRACE_DIR / f"trace_{r}_{c}.json")
            f, a = fit_one(layers[(r, c)], pools, master, ci)
            full[f"{r}_{c}"], agg[f"{r}_{c}"] = f, a
    blob = dict(full=full, grids=grids)
    (OUT_DIR / "operating_points_full.json").write_bytes((json.dumps(blob, sort_keys=True) + "\n").encode())
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "operating_points.json").write_bytes(
        (json.dumps(dict(card="F7.2.8 operating points (calibration only)", per_trace=agg), indent=1, sort_keys=True)
         + "\n").encode())
    return agg
