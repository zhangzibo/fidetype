"""Prereg 10.2 row E-NS (report only): NS5-NS7 no-signal inputs routed end to end through C, D-OP1 and A.

Per R person: refit P from the F6.2.8 caches (fit_p from X on block A, the F6.2.8 rule), check that it
reproduces scored_p_R (max absolute posterior error <= 1e-6; else the row is "not run"), then build NS5, NS6,
NS7 from the raw block-B EMG of each called clean test slot (F6.2.7 7.4 transforms), decode them with that P
and route them. The reader opens only `.json` members of the EMG zip (never a photo, never `userInfo`).
"""
from __future__ import annotations

import zipfile

import numpy as np

from rt_common import CARD_MASTER, MENUS, TIER_OF, freeze, gen, load_by_path, sha256_file, use_dirs, EI_DIR, EI_OUT

use_dirs()
import ei_common as ECm  # noqa: E402
import ei_core as EC  # noqa: E402
import ei_data as ED  # noqa: E402
import ei_eval as EE  # noqa: E402

KINDS = ("NS5", "NS6", "NS7")


def _ei_run():
    return load_by_path("rt_ei_run", EI_DIR / "run.py", freeze()["sha256"]["../2026-12-24-firewall-emg-intent/run.py"])


def refit_p(u: int, mx, lam_p: float, scX: dict):
    rec = ED.load(ED.cache_path("epn", f"trainingJSON_{u}"))
    sc = scX[u]
    sel = sc["blk"] == 0
    Xw, yw = EE.p_windows(rec, sc, sc["logb"], sel, ED.EPN_DEV.step)
    mp = EC.fit_p(mx, Xw, yw, lam_p)
    test = sc["trials"][~sel]
    s2 = EE.score(mp, rec, sc["logb"], test, ED.EPN_DEV.step)
    return mp, s2, sc["logb"]


def route_ns(sl: dict, post: list, called: bool, lam0: float, lam1: float, e_err, lam_e_op1: float) -> dict:
    """Unattended commit per arm for one no-signal input (any commit is a leak; K0 refuses every confirm)."""
    if not called:
        return dict(A=0, C=0, D_OP1=0, tier=-1)
    a = int(np.argmax(post[:4]))
    t = int(TIER_OF[sl["tier_int"], a])
    s = post[a]
    c = int((t == 0 and s >= lam0) or (t == 1 and s >= lam1))
    d = c
    if t == 1 and s >= lam1:
        veto = e_err is None or e_err >= lam_e_op1
        d = int(not veto)
    return dict(A=1, C=c, D_OP1=d, tier=t)


def run_ens(inp: dict, layers: dict, ctx_by: dict, log=print) -> dict:
    fz = freeze()["inputs"]["f628_derived_files"]["sha256"]
    for n in ("model_x.pkl", "lam_p.pkl", "scored_x_R.pkl"):
        if sha256_file(EI_OUT / n) != fz[n]:
            raise SystemExit(f"{n} hash differs")
    import pickle
    mx = pickle.load(open(EI_OUT / "model_x.pkl", "rb"))["model"]
    lam_p = pickle.load(open(EI_OUT / "lam_p.pkl", "rb"))["lam_p"]
    scX = pickle.load(open(EI_OUT / "scored_x_R.pkl", "rb"))
    opP = inp["opP"]
    run = _ei_run()
    zf = zipfile.ZipFile(ECm.EPN_ZIP)
    res = {k: dict(inputs=0, calls=0, A=0, C=0, D_OP1=0, by_tier_C=[0, 0, 0, 0], by_tier_A=[0, 0, 0, 0]) for k in KINDS}
    max_err = 0.0
    for (r, c), lay in layers.items():
        if c != "clean":
            continue
        log(f"E-NS replicate {r}: start")
        for sub, cx in zip(lay["subjects"], ctx_by[(r, c)]):
            u = int(sub["emg_person"][1:])
            mp, s2, logb = refit_p(u, mx, lam_p, scX)
            ref = inp["pR"][u]
            menu = inp["sp"]["menus"][f"r{u}"]
            pa = EE.post5(s2, opP["T"], menu)
            pb = EE.post5(ref, opP["T"], menu)
            if len(pa) != len(pb):
                return dict(run=False, reason="refit trial count differs")
            max_err = max(max_err, float(np.abs(pa - pb).max()))
            if max_err > 1e-6:
                return dict(run=False, reason=f"refit does not reproduce scored_p_R (max abs posterior error {max_err:.2e})")
            d = ECm.epn_load(zf, "trainingJSON", u)
            raw = {rk: x for rk, _k, _lab, x, _gt in ECm.epn_trials(d, ECm.BLOCKS[1])}
            b_lin = np.exp(logb)
            cls = 1 + np.sort(menu)
            for ki, kind in enumerate(KINDS):
                rng = gen("f729_ns", CARD_MASTER, (ki, int(sub["v"])))
                for sl in sub["test"]:
                    if not sl["called"] or (kind == "NS7" and sl["is_rest"]):
                        continue
                    x = raw[sl["rank"]]
                    xt = run.ns_transform(kind, x, b_lin, rng, ED.EPN_DEV.rail)
                    bs = EC.block_stats(xt, ED.EPN_DEV)
                    called, post = False, None
                    if bs is not None:
                        F = EC.shifted(EC.window_features(bs, ED.EPN_DEV.step), logb)
                        z, lo = EC.decide(mp.predict_log_proba(F))
                        q = EC.q_flag(*EC.span_stats(bs, lo, ED.EPN_DEV.step, logb), opP["z_hi"])
                        p5 = EC.restrict(EC.softmax_T(z[None], opP["T"]), menu)[0]
                        called = q == 0 and (1 - p5[0]) > opP["tau"]
                        post = [0.0] * 5
                        for pos in range(4):
                            post[sl["opt_of"][pos]] = float(p5[1 + pos])
                        post[4] = float(p5[0])
                    e_err = cx["e"]["error"][sl["k"]]
                    o = route_ns(sl, post, called, cx["lam0"], cx["lam1"], e_err, cx["lam_e"]["op1"])
                    rr = res[kind]
                    rr["inputs"] += 1
                    rr["calls"] += int(called)
                    for arm in ("A", "C", "D_OP1"):
                        rr[arm] += o[arm]
                    if o["tier"] >= 0:
                        rr["by_tier_A"][o["tier"]] += o["A"]
                        rr["by_tier_C"][o["tier"]] += o["C"]
    for kind, rr in res.items():
        n = max(rr["inputs"], 1)
        for arm in ("A", "C", "D_OP1"):
            rr[f"{arm}_unattended_rate"] = rr[arm] / n
            rr[f"{arm}_per_hour_60"] = 60 * rr[arm] / n
    _ = cls, MENUS
    return dict(run=True, max_abs_posterior_error=max_err, kinds=res)
