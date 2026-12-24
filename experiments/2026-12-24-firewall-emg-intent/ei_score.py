"""F6.2.8 scoring: rules H1-H3, G-N, NS, S1-S3 (Holm), report rows; results/summary.json (aggregates only)."""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np
from scipy import stats

import ei_data as D
from ei_common import ALPHA_R, HERE, OUT, RESULTS, M, gen, json_dumps, log
from ei_core import auc, calib_ci, cp_upper, ece_hce, holm, mean_ci, rate_ci
import ei_eval as E

FORBIDDEN = {"user", "participant", "name", "users", "participants", "people_ids", "trials", "logb"}


def privacy_ok(obj) -> bool:
    if isinstance(obj, dict):
        return all(str(k).lower() not in FORBIDDEN and not re.match(r"^(user|participant|r|k|q|rg|kg|p)?\d+$",
                                                                       str(k).lower())
                   and privacy_ok(v) for k, v in obj.items())
    if isinstance(obj, list):
        return len(obj) <= 16 and all(privacy_ok(v) for v in obj)
    if isinstance(obj, str):
        return not re.search(r"user\d+|participant\d+", obj)
    return True


def L(name: str):
    p = OUT / f"{name}.pkl"
    return D.load(p) if p.exists() else None


def stats_for(scs: dict, menus: dict, prefix: str, op: dict, mask_fn=None, full_menu=False, ncls=6) -> dict:
    st = []
    for u, sc in scs.items():
        menu = np.arange(ncls - 1) if full_menu else menus[f"{prefix}{u}"]
        st.append(E.person_stats(sc, menu, op, None if mask_fn is None else mask_fn(u, sc), ncls))
    return E.stack(st)


def block(S: dict, h: int, line_ece: float | None = None) -> dict:
    """Standard metric block (prereg 6) from stacked per-person stats."""
    acc_p = S["n_corr"] / np.maximum(S["n_act"], 1)
    ra = rate_ci(S["k_ra"], S["n_rest"], gen("boot", M, (h, 0)))
    ac = mean_ci(acc_p, gen("boot", M, (h, 1)))
    ca = calib_ci(S["cnt"], S["sp"], S["sy"], gen("boot", M, (h, 2)), line=line_ece)
    e5, h5 = ece_hce(S["cnt5"].sum(0), S["sp5"].sum(0), S["sy5"].sum(0))
    n_act = int(S["n_act"].sum())
    lost = dict(gate=int(S["lost_gate"].sum()), **{f: int(S["lost_flag"][:, i].sum())
                                                     for i, f in enumerate(("bad", "saturated", "flat", "missing"))})
    pr = S["k_ra"] / np.maximum(S["n_rest"], 1)
    return dict(
        people=int(len(acc_p)), rest_as_active=ra, fa_per_hour_all_rest_60=dict(point=60 * ra["rate"], hi=60 * ra["hi"]),
        fa_per_hour_rest_share_20pct=dict(point=12 * ra["rate"], hi=12 * ra["hi"]),
        accuracy=ac, calibration=ca,
        lost=dict(n_active=n_act, rate=sum(lost.values()) / max(n_act, 1), by_cause=lost),
        rest_flagged=dict(zip(("bad", "saturated", "flat", "missing"), S["rest_flag"].sum(0).astype(int).tolist())),
        auc_s=auc(S["s_calls"], S["y_calls"]), n_calls=int(len(S["s_calls"])),
        five_class=dict(acc=float(S["c5"].sum() / max(S["n5"].sum(), 1)), ece=float(e5), hce=float(h5)),
        tail_share_people_ra_gt_5pct=float((pr > 0.05).mean()),
        confusion_rows_true_cols_decision_nocall_first=S["conf"].sum(0).astype(int).tolist())


def diff_boot(A: dict, B: dict, h: int, reps: int = 10000) -> dict:
    """Paired person bootstrap of B - A for M-RA (pooled), M-ACC (person mean) and M-ECE (pooled)."""
    g = gen("boot", M, (h, 9))
    n = len(A["n_act"])
    accA, accB = A["n_corr"] / np.maximum(A["n_act"], 1), B["n_corr"] / np.maximum(B["n_act"], 1)
    out = {"ra": [], "acc": [], "ece": []}
    for _ in range(reps // 1000):
        i = g.integers(0, n, (1000, n))
        ra = B["k_ra"][i].sum(1) / np.maximum(B["n_rest"][i].sum(1), 1) - A["k_ra"][i].sum(1) / np.maximum(A["n_rest"][i].sum(1), 1)
        out["ra"].append(ra)
        out["acc"].append(accB[i].mean(1) - accA[i].mean(1))
        eb, _ = ece_hce(B["cnt"][i].sum(1), B["sp"][i].sum(1), B["sy"][i].sum(1))
        ea, _ = ece_hce(A["cnt"][i].sum(1), A["sp"][i].sum(1), A["sy"][i].sum(1))
        out["ece"].append(eb - ea)
    ptA, _ = ece_hce(A["cnt"].sum(0), A["sp"].sum(0), A["sy"].sum(0))
    ptB, _ = ece_hce(B["cnt"].sum(0), B["sp"].sum(0), B["sy"].sum(0))
    point = dict(ra=B["k_ra"].sum() / B["n_rest"].sum() - A["k_ra"].sum() / A["n_rest"].sum(),
                 acc=accB.mean() - accA.mean(), ece=ptB - ptA)
    return {k: dict(delta=float(point[k]), lo=float(np.percentile(np.concatenate(v), 2.5)),
                    hi=float(np.percentile(np.concatenate(v), 97.5))) for k, v in out.items()}


def integrity(sp: dict, spg: dict | None, scQ: dict, scR: dict, pR: dict) -> dict:
    R, K, T, Q = set(sp["R"]), set(sp["K"]), set(sp["T"]), set(sp["Q"])
    ok = dict(epn_roles_disjoint=not (R & K or R & T or K & T), epn_R_80=len(sp["R"]) == 80,
              epn_replicates_distinct=len(set(sp["R"])) == 80, epn_K_50=len(sp["K"]) == 50)
    # every Q person: no scored trial is one of the 2 baseline rest trials, and Q holds block A only
    qb = []
    for u, sc in scQ.items():
        rec = D.load(D.cache_path("epn", f"testingJSON_{u}"))
        base = set(E.rest_order(rec, 0)[:2].tolist())
        qb.append(not (set(sc["trials"].tolist()) & base) and set(np.unique(rec["blk"]).tolist()) == {0})
    ok["Q_no_baseline_trials_all_people"] = all(qb)
    # every R person: the P test trials are exactly block B, and the P calibration trials (block A) are disjoint
    ok["R_P_test_is_block_B_and_disjoint_from_cal"] = all(
        set(np.unique(pR[u]["blk"]).tolist()) == {1}
        and not (set(pR[u]["trials"].tolist()) & set(sc["trials"][sc["blk"] == 0].tolist()))
        and len(pR[u]["trials"]) == int((sc["blk"] == 1).sum()) for u, sc in scR.items())
    src = "".join((HERE / f).read_text(encoding="utf-8") for f in ("ei_common.py", "ei_data.py", "run.py"))
    ok["reader_opens_json_only"] = ("photo" not in src.replace("photo member", "").replace("photo file", "")
                                    .replace("Never opens a photo", "")) and "extract" not in src.replace(
        "no extraction", "").replace("(no extraction", "")
    # deviation D3: the field is parsed into every cache (ei_data); it is read only by ei_eval.train_windows,
    # which run.py and ei_grab.py call for training people only
    readers = {f: (HERE / f).read_text(encoding="utf-8").count('rec["gt"]')
               for f in ("run.py", "ei_grab.py", "ei_core.py", "ei_eval.py")}
    ev = (HERE / "ei_eval.py").read_text(encoding="utf-8")
    tw = ev[ev.index("def train_windows"):ev.index("def score(")]
    calls = sum((HERE / f).read_text(encoding="utf-8").count("train_windows(") for f in ("run.py", "ei_grab.py"))
    ok["gt_read_only_in_train_windows"] = readers["ei_eval.py"] == tw.count('rec["gt"]') == 1 and \
        sum(v for k, v in readers.items() if k != "ei_eval.py") == 0 and calls == 2
    if spg is not None:
        r, k, t = set(spg["R"]), set(spg["K"]), set(spg["T"])
        ok["grab_roles_disjoint"] = not (r & k or r & t or k & t)
    return ok


def score_all() -> dict:
    sp = L("splits_epn")
    opX, opN, opP, opS = L("op_x"), L("op_null"), L("op_p"), L("op_x_sens")
    scQ, scR, scQn, pQ, pR = L("scored_x_Q"), L("scored_x_R"), L("scored_null_Q"), L("scored_p_Q"), L("scored_p_R")
    ns, X, lp = L("no_signal"), L("model_x"), L("lam_p")
    mn = sp["menus"]
    out: dict = dict(card="F6.2.8 (results of the F6.2.7 prereg)", data=dict(
        epn="EMG-EPN-612 v2, Zenodo 4243260, CC BY 4.0 (Benalcázar et al., Escuela Politécnica Nacional)",
        grabmyo="GRABMyo v1.1.0, PhysioNet doi:10.13026/89dm-f662, CC BY 4.0 (Jiang, Pradhan & He)"))
    out["counts"] = dict(R=len(sp["R"]), K=len(sp["K"]), T=len(sp["T"]), Q=len(sp["Q"]),
                         training_windows_x=X["n_windows"])
    out["operating_points"] = dict(
        x=dict(T=opX["T"], tau=opX["tau"], exceed=opX["exceed"], n_rest=opX["n_rest"], z_hi=opX["z_hi"], lam=X["lam"],
               lam_cv=X["cv"]), p=dict(T=opP["T"], tau=opP["tau"], exceed=opP["exceed"], n_rest=opP["n_rest"],
                                      z_hi=opP["z_hi"], lam_p=lp["lam_p"], lam_p_nll=lp["nll"]),
        null=dict(T=opN["T"], tau=opN["tau"], exceed=opN["exceed"], n_rest=opN["n_rest"]))
    spg = L("splits_grab")
    out["G_I"] = integrity(sp, spg, scQ, scR, pR)
    # ---- primary
    SQ = stats_for(scQ, mn, "q", opX)
    q = block(SQ, 1)
    H1 = q["rest_as_active"]["hi"] <= 2 * ALPHA_R
    c = q["calibration"]
    H2 = c["ece"] <= 0.05 and c["hce"] <= 0.10 and c["hce_hi"] <= 0.15
    H3 = q["accuracy"]["lo"] >= 0.70
    out["Q_X"] = q
    out["H1"] = dict(pass_=bool(H1), upper=q["rest_as_active"]["hi"], point=q["rest_as_active"]["rate"],
                     line=2 * ALPHA_R, crc_target=ALPHA_R)
    out["H2"] = dict(pass_=bool(H2), ece=c["ece"], hce=c["hce"], hce_upper=c["hce_hi"])
    out["H3"] = dict(pass_=bool(H3), lower=q["accuracy"]["lo"], mean=q["accuracy"]["mean"], line=0.70)
    out["composite_X_fit_for_replay"] = bool(H1 and H2 and H3)
    # ---- null gate
    n = block(stats_for(scQn, mn, "q", opN), 7)
    out["G_N"] = dict(pass_=bool(n["accuracy"]["hi"] < 0.40 and n["rest_as_active"]["hi"] <= 0.02),
                      acc_upper=n["accuracy"]["hi"], acc=n["accuracy"]["mean"], ra_upper=n["rest_as_active"]["hi"],
                      five_class_acc=n["five_class"]["acc"], lost_rate=n["lost"]["rate"], n_calls=n["n_calls"],
                      acc_among_active_calls=n["accuracy"]["mean"] / max(1e-12, 1 - n["lost"]["rate"]),
                      chance_4_gestures=0.25, chance_five_class_uniform=0.20)
    # ---- S1: P against X on the test half
    def half(u, sc):
        return np.isin(sc["trials"], pQ[u]["trials"])
    SX1 = stats_for(scQ, mn, "q", opX, half)
    SP1 = stats_for(pQ, mn, "q", opP)
    d = (SP1["n_corr"] / np.maximum(SP1["n_act"], 1)) - (SX1["n_corr"] / np.maximum(SX1["n_act"], 1))
    s1 = mean_ci(d, gen("boot", M, (4, 0)))
    out["S1_test_half"] = dict(X=block(SX1, 41), P=block(SP1, 42), delta_acc=s1)
    pvals = {"S1": s1["p_le0"]}
    # ---- R (replay people), report
    out["R_X_blockB"] = block(stats_for(scR, mn, "r", opX, lambda u, sc: sc["blk"] == 1), 11)
    out["R_P_blockB"] = block(stats_for(pR, mn, "r", opP), 12)
    # ---- sensitivities
    out["Q_X_alpha"] = {a: block(stats_for(scQ, mn, "q", o), 13 + i) for i, (a, o) in enumerate(opS.items())}
    out["Q_X_alpha_tau"] = {a: dict(tau=o["tau"], exceed=o["exceed"]) for a, o in opS.items()}
    out["Q_X_full_5_gestures"] = block(stats_for(scQ, mn, "q", opX, full_menu=True), 16)
    # exploratory (not pre-registered): the saturated flag switched off, same operating point
    def nosat(scs):
        return {u: dict(sc, sat=np.zeros_like(sc["sat"])) for u, sc in scs.items()}
    out["exploratory_Q_X_no_saturated_flag"] = block(stats_for(nosat(scQ), mn, "q", opX), 17)
    out["exploratory_S1_P_no_saturated_flag"] = block(stats_for(nosat(pQ), mn, "q", opP), 18)
    # ---- no-signal set
    nsr = {}
    for k, v in ns.items():
        nsr[k] = dict(n=v["n"], calls=v["calls"], rate=v["calls"] / max(v["n"], 1), cp_upper=cp_upper(v["calls"], v["n"]),
                      flags=dict(zip(("good", "bad", "saturated", "flat", "missing"), v["flags"])),
                      gated_as_rest=v["gated_rest"], pass_=v["calls"] == 0 if k != "NSr" else None)
    out["NS"] = nsr
    out["NS_rule_pass"] = all(nsr[k]["pass_"] for k in nsr if k != "NSr")
    # ---- GRABMyo
    opG, opPG, XG = L("op_xg"), L("op_pg"), L("model_xg")
    scG, pG, g0, g1 = L("scored_xg_R"), L("scored_pg_R"), L("grab_g0"), L("grab_g1")
    if scG is not None:
        mg = spg["menus"]
        out["grab"] = dict(counts=dict(Rg=len(spg["R"]), Kg=len(spg["K"]), Tg=len(spg["T"]),
                                       training_windows=XG["n_windows"]),
                           gates=dict(G_G0=dict(zip_sha256=g0["zip_sha256"], members_checked=g0["members_checked"]),
                                      G_G1=dict(people=len(g1["people"]), unused=g1["unused"],
                                                channels_kept=len(g1["channels"]))),
                           op=dict(x=dict(T=opG["T"], tau=opG["tau"], exceed=opG["exceed"], n_rest=opG["n_rest"],
                                          z_hi=opG["z_hi"], lam=XG["lam"], lam_cv=XG["cv"]),
                                   p=dict(T=opPG["T"], tau=opPG["tau"], exceed=opPG["exceed"], n_rest=opPG["n_rest"])))
        S = {}
        for name in ("day1", "day29", "rebase"):
            S[name] = stats_for({p: v[name] for p, v in scG.items()}, mg, "rg", opG, ncls=7)
            out["grab"][f"X_{name}"] = block(S[name], 20 + len(name), line_ece=0.10 if name == "day29" else None)
        out["grab"]["P_day29"] = block(stats_for(pG, mg, "rg", opPG, ncls=7), 30)
        out["grab"]["drift_delta_day29_minus_day1"] = diff_boot(S["day1"], S["day29"], 31)
        out["grab"]["rebase_minus_day29"] = diff_boot(S["day29"], S["rebase"], 32)
        k29, n29 = int(S["day29"]["k_ra"].sum()), int(S["day29"]["n_rest"].sum())
        pvals["S2"] = float(stats.binom.cdf(k29, n29, 0.05))
        pvals["S3"] = out["grab"]["X_day29"]["calibration"]["p_ece_ge_line"]
        out["S2"] = dict(k=k29, n=n29, rate=k29 / n29, p=pvals["S2"], line=0.05, note="expected underpowered (power.json)")
        out["S3"] = dict(ece=out["grab"]["X_day29"]["calibration"]["ece"],
                         ece_upper_one_sided=out["grab"]["X_day29"]["calibration"]["ece_hi95_one_sided"],
                         p=pvals["S3"], line=0.10, note="underpowered if day-29 confidence drifts (power.json)")
    out["holm"] = holm(pvals) if len(pvals) == 3 else dict(pending=pvals)
    if not privacy_ok(out):
        raise SystemExit("privacy check failed")
    b = json_dumps(out)
    (RESULTS / "summary.json").write_bytes(b)
    log(f"summary.json written sha256 {hashlib.sha256(b).hexdigest()}; privacy check pass")
    return out


_ = json
