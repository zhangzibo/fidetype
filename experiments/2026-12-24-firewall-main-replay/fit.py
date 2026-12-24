"""Prereg section 5 + 10 + 11 (D-fp): operating points from calibration data only.

Reads the intent calibration slots (cal, cal_fp) and each trace's ErrP calibration pool. It opens no test
slot field of the trace (it reads only `subjects[*].calibration_pool` and `v`).
Writes <derived>/operating_points_full.json (per virtual subject, local) and results/operating_points.json
(aggregates only).
"""
from __future__ import annotations

import json

import numpy as np
from scipy.stats import binom, rankdata

from common import (ALPHA, CARD_MASTER, CONDITIONS, HERE, MASTERS, OUT_DIR, TRACE_DIR, crc_lambda, gen)

RUNGS = {1: 0.80, 2: 0.70}
SIGMA_GRID = np.round(np.arange(0, 501) * 0.01, 2)


def logit(e):
    e = np.clip(np.asarray(e, float), 1e-6, 1 - 1e-6)
    return np.log(e / (1 - e))


def auc_rows(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """AUC per row of x (positives = y == 1)."""
    r = rankdata(x, axis=-1)
    n1, n0 = y.sum(), (1 - y).sum()
    return (r[..., y == 1].sum(-1) - n1 * (n1 + 1) / 2) / (n1 * n0)


def ladder_sigma(e: np.ndarray, y: np.ndarray, target: float, g) -> tuple[float, float]:
    lg = logit(e)
    noise = g.standard_normal((100, len(e)))
    native = float(auc_rows(lg[None], y)[0])
    if native <= target:
        return 0.0, native
    for sg in SIGMA_GRID:
        a = float(auc_rows(lg[None] + sg * noise, y).mean())
        if a <= target:
            return float(sg), a
    return float(SIGMA_GRID[-1]), a


def ltt_lambda(s, e, lam_e, wrong, grid_desc, delta=0.10, rate=0.02 / 5):
    """Fixed sequence from the safest lambda down; binomial tail; None if infeasible."""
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
    """Stripped read: keep only v -> calibration_pool; every test slot field is dropped at once."""
    trace = json.loads(open(path, encoding="utf-8").read())
    return {s["v"]: s["calibration_pool"] for s in trace["subjects"]}


def main() -> dict:
    full, agg = {}, {}
    grids = {}
    layers = {}
    for c in CONDITIONS:
        cal_s_all = {t: [] for t in range(4)}
        for r in MASTERS:
            lay = json.loads((OUT_DIR / f"intent_{r}_{c}.json").read_text(encoding="utf-8"))
            layers[(r, c)] = lay
            for sub in lay["subjects"]:
                for x in sub["cal"]:
                    cal_s_all[x["tier"]].append(x["s"])
        grids[c] = {t: np.percentile(np.array(cal_s_all[t]), np.arange(101)).tolist() for t in range(4)}
    for c, ci in CONDITIONS.items():
        for r, master in MASTERS.items():
            lay = layers[(r, c)]
            pools = read_calibration(TRACE_DIR / f"trace_{r}_{c}.json")
            cal = [(sub["v"], x) for sub in lay["subjects"] for x in sub["cal"]]
            s = np.array([x["s"] for _, x in cal]); w = np.array([x["wrong"] for _, x in cal])
            t = np.array([x["tier"] for _, x in cal])
            lam = {tt: crc_lambda(s[t == tt], w[t == tt], ALPHA[tt]) for tt in (0, 1)}
            lam_e, lam_e1, lam_e_sweep, ladder = {}, {}, {}, {}
            for v, pool in pools.items():
                ce = np.array([x["e"] for x in pool if x["label"] == 0])
                lam_e[v] = float(np.percentile(ce, 95))
                lam_e1[v] = float(np.percentile(ce, 99))
                lam_e_sweep[v] = [float(np.percentile(ce, q)) for q in range(80, 100)]
                e_all = np.array([x["e"] for x in pool]); y = np.array([x["label"] for x in pool])
                ladder[v] = {}
                for rung, target in RUNGS.items():
                    sg, a_cal = ladder_sigma(e_all, y, target, gen("auc_ladder_cal", master, (ci, v, rung)))
                    nz = gen("auc_ladder", master, (ci, v, rung)).standard_normal(len(pool) + 3 * 40)[:len(pool)]
                    e_noisy = 1 / (1 + np.exp(-(logit(e_all) + sg * nz)))
                    ladder[v][rung] = dict(sigma=sg, cal_auc_mean=a_cal,
                                           lam_e=float(np.percentile(e_noisy[y == 0], 95)))
            # LTT for lambda_2 (primary: cal slots, without replacement; D-fp: cal_fp, with replacement)
            res_l2 = {}
            for part, purpose, repl in (("cal", "cal_pair", False), ("cal_fp", "cal_pair_fp", True)):
                ss, ee, ww, le = [], [], [], []
                for sub in lay["subjects"]:
                    v = sub["v"]
                    e_c = pair_cal(sub[part], pools[v], gen(purpose, master, (ci, v)), repl)
                    for x, ev in zip(sub[part], e_c):
                        if x["tier"] == 2:
                            ss.append(x["s"]); ee.append(ev); ww.append(x["wrong"]); le.append(lam_e[v])
                ss, ee, ww, le = map(np.array, (ss, ee, ww, le))
                grid_desc = np.percentile(ss, np.arange(101))[::-1]
                res_l2[part] = dict(lam2=ltt_lambda(ss, ee, le, ww, grid_desc), n_t2=int(len(ss)),
                                    n_t2_wrong=int(ww.sum()))
            full[f"{r}_{c}"] = dict(lam0=lam[0], lam1=lam[1], lam_e=lam_e, lam_e_op1=lam_e1,
                                    lam_e_sweep=lam_e_sweep, ladder=ladder, lam2=res_l2["cal"]["lam2"],
                                    lam2_fp=res_l2["cal_fp"]["lam2"])
            agg[f"{r}_{c}"] = dict(
                lam0=lam[0], lam1=lam[1], n_cal_T0=int((t == 0).sum()), n_cal_T1=int((t == 1).sum()),
                lam2_feasible=res_l2["cal"]["lam2"] is not None, n_cal_T2=res_l2["cal"]["n_t2"],
                lam2_fp_feasible=res_l2["cal_fp"]["lam2"] is not None, n_cal_fp_T2=res_l2["cal_fp"]["n_t2"],
                n_cal_fp_T2_wrong=res_l2["cal_fp"]["n_t2_wrong"],
                ladder_sigma_median={str(k): float(np.median([ladder[v][k]["sigma"] for v in ladder])) for k in RUNGS},
                ladder_cal_auc_mean={str(k): float(np.mean([ladder[v][k]["cal_auc_mean"] for v in ladder])) for k in RUNGS})
    blob = dict(full=full, grids=grids)
    (OUT_DIR / "operating_points_full.json").write_bytes((json.dumps(blob, sort_keys=True) + "\n").encode())
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "operating_points.json").write_bytes(
        (json.dumps(dict(card="F7.2 operating points (calibration only)", per_trace=agg), indent=1, sort_keys=True) + "\n").encode())
    return agg


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
