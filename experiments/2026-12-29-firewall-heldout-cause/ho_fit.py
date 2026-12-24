"""F7.2.13 fold fits and scored sets (prereg 3). Our own code, Apache-2.0.

Every model follows the frozen P recipe (ei_core.fit_p on the ei_eval.p_windows of the fit trials, prior pull to
the stack's X model, frozen lambda_p) - only the fit trials change (fold F_j). Scoring, span features and flags use
the F7.2.12 functions unchanged (fe_flow.scored, fe_fit.span_pass, fe_fit.slim, fe_flow.flags).

Jobs per person (one model each):
  P{j}    fold model on F_j, wrist (stack w2048)                 -> C1-out, C1-in (Flow); C3-w (Rg)
  X       the prior X_w alone (no fit)                            -> C2 (Flow)
  P28_{j} fold model on F_j, 28 channels (X_G prior)              -> C3-28 (Rg)
  Pfull   P on all of runs 3-7, wrist (= the F7.2.12 P_w rule)    -> FX2
Session 1 (runs 3-7 only) is scored in stage s1; sessions 2-3 in stage s23, after G-OP.
"""
from __future__ import annotations

import numpy as np

import ho_common as C
import ho_core as H

F = C.F


def view(m) -> dict:
    return dict(W=np.asarray(m.W).tolist(), b=np.asarray(m.b).tolist())


def stacks(gst: dict, op_pg: dict, lam_p_grab: dict) -> dict:
    """The frozen stacks (prereg 2, 3): P_w (the F7.2.12 w2048 stack, tau_off of its A1), X_w alone (T_X, the tau
    under X_w), and the 28-channel P (the F6.2.8 X_G = the G-R5 x28 model, the F6.2.8 lambda_p and T (op_pg), the
    F6.2.10 gate and the F6.2.12 GRABMyo floors, e_min and tau_off; amendment A2)."""
    st_p = F.FL.stack_of(gst, "w2048")
    v = gst["variants"]["w2048"]
    st_x = dict(st_p, T=float(v["T_X"]), tau=float(v["tau_X"][0]))
    v28 = gst["variants"]["x28"]
    st_28 = dict(mx=v28["model"], lam_p=float(lam_p_grab["lam_p"]), T=float(op_pg["T"]), op10=v28["op10"],
                 rule=v28["rule"], e_min=float(v28["e_min"]), tau=float(v28["tau_X"][0]))
    return dict(P=st_p, X=st_x, P28=st_28)


def stack_record(sts: dict, gst: dict) -> dict:
    """A2 check: the 28-channel model equals the F6.2.8 model_xg; rule, e_min and tau equal the F6.2.12 GRABMyo
    operating point (booleans and the frozen constants only)."""
    FF = F.FF
    mxg = FF.old628("model_xg.pkl")
    mxg = mxg["model"] if isinstance(mxg, dict) else mxg
    og = FF.frozen_grab_ops()
    s28 = sts["P28"]
    ok = dict(x28_equals_f628_model_xg=bool(np.array_equal(mxg.W, s28["mx"].W) and np.array_equal(mxg.b, s28["mx"].b)),
              x28_rule_equals_f6212=C.jbytes(s28["rule"]) == C.jbytes(og["rule"]),
              x28_e_min_equals_f6212=float(og["e_min"]) == s28["e_min"],
              x28_tau_equals_f6212_tau_off=float(og["tau_off"]) == s28["tau"])
    const = {k: dict(T=st["T"], tau=st["tau"], lam_p=st["lam_p"], e_min=st["e_min"]) for k, st in sts.items()}
    return dict(checks=ok, constants=const)


def fit_on(rec: dict, st: dict, V, logb, trials: np.ndarray):
    """ei_core.fit_p on the p_windows of `trials` under the stack's X model (fe_flow.p_fit with a trial list)."""
    E = F.E.E
    scX = E.score(st["mx"], rec, logb, trials, V.dev.step)
    Xw, yw = E.p_windows(rec, scX, logb, np.ones(len(trials), bool), V.dev.step)
    return F.E.CORE.fit_p(st["mx"], Xw, yw, st["lam_p"]), int(len(yw))


def session1(zf, p: int, base_fn, sts: dict, kind: str, menu) -> dict:
    """kind 'flow': jobs P0-P4, X, Pfull (wrist). kind 'rg': P0-P4, Pfull (wrist) and P28_0-4 (28 channels).
    Returns models, the fit-trial lists (G-F), baselines and the scored, flagged session-1 runs 3-7 per job."""
    FF, FL = F.FF, F.FL
    vs = {"w2048": F.FC.Variant(F.K12.WRIST, "2048")}
    names = F.K12.WRIST
    if kind == "rg":
        vs["x28"] = F.FC.Variant(FF.ALL28, "2048")
        names = FF.ALL28
    recs = FF.pass1_person(zf, p, base_fn, vs, names=names, sessions=(1,))
    out = dict(menu=np.asarray(menu), jobs={}, models={}, fit_trials={}, logb={}, n_windows={})
    jobs = {}
    for k, V in vs.items():
        rec = recs[k]
        logb = FF.baseline(rec, 0, V.C)
        out["logb"][k] = logb
        r37 = np.where((rec["blk"] == 0) & (rec["rank"] >= 2))[0]
        st = sts["P28"] if k == "x28" else sts["P"]
        defs = []
        for f in H.folds():
            ft = r37[np.isin(rec["rank"][r37], H.ranks(f["F"]))]
            defs.append((f"P28_{f['j']}" if k == "x28" else f"P{f['j']}", ft))
        if k == "w2048":
            defs.append(("Pfull", r37))
        for name, ft in defs:
            m, nw = fit_on(rec, st, V, logb, ft)
            out["models"][name], out["fit_trials"][name], out["n_windows"][name] = m, ft, nw
            jobs[(k, name)] = FL.scored(m, rec, logb, r37, V)
        if k == "w2048" and kind == "flow":
            out["models"]["X"], out["fit_trials"]["X"], out["n_windows"]["X"] = st["mx"], np.zeros(0, int), 0
            jobs[(k, "X")] = FL.scored(st["mx"], rec, logb, r37, V)
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=names, sessions=(1,))
    for (k, name), sc in jobs.items():
        st = sts["X"] if name == "X" else (sts["P28"] if k == "x28" else sts["P"])
        s = FF.slim(sc, res["feat"][(k, name)])
        _rows, fl = FL.flags(s, st, menu)
        out["jobs"][name] = dict(set=s, fl=fl, variant=k)
    return out


def session23(zf, p: int, base_fn, sts: dict, s1: dict) -> dict:
    """Sessions 2-3 of one person, every job's model, the session-1 baseline (after G-OP)."""
    FF, FL = F.FF, F.FL
    kinds = {j["variant"] for j in s1["jobs"].values()}
    vs = {"w2048": F.FC.Variant(F.K12.WRIST, "2048")}
    names = F.K12.WRIST
    if "x28" in kinds:
        vs["x28"] = F.FC.Variant(FF.ALL28, "2048")
        names = FF.ALL28
    recs = FF.pass1_person(zf, p, base_fn, vs, names=names, sessions=(2, 3))
    jobs = {}
    for name, jb in s1["jobs"].items():
        k = jb["variant"]
        rec = recs[k]
        jobs[(k, name)] = FL.scored(s1["models"][name], rec, s1["logb"][k], np.arange(len(rec["label"])), vs[k])
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=names, sessions=(2, 3))
    out = {}
    for (k, name), sc in jobs.items():
        st = sts["X"] if name == "X" else (sts["P28"] if k == "x28" else sts["P"])
        s = FF.slim(sc, res["feat"][(k, name)])
        _rows, fl = FL.flags(s, st, s1["menu"])
        out[name] = dict(set=s, fl=fl, variant=k)
    return out


def sub(job: dict, mask: np.ndarray) -> dict:
    """Subset of a scored set and its flags (same mask)."""
    L = F.E.L
    return dict(set=L.subset(job["set"], mask), fl={f: np.asarray(v)[mask] for f, v in job["fl"].items()},
                variant=job["variant"])


def g_f(s1: dict, rec_rank: dict | None = None) -> dict:
    """G-F (prereg 5): per fold, F, L, H disjoint and covering runs 3-7; each fold model's fit trials have ranks in
    F_j only; the session-1 set holds runs 3-7 only."""
    ok_folds = all(H.fold_ok(f) for f in H.folds())
    ok_fit = True
    for f in H.folds():
        for pre in ("P", "P28_"):
            name = f"{pre}{f['j']}"
            if name not in s1["fit_trials"]:
                continue
            jb = s1["jobs"][name]
            ranks = jb["set"]["rank"][np.isin(jb["set"]["trials"], s1["fit_trials"][name])]
            ok_fit &= bool(len(ranks) == len(s1["fit_trials"][name]) and np.isin(ranks, H.ranks(f["F"])).all())
    ok_set = all(bool(np.isin(j["set"]["rank"], H.ranks(H.RUNS)).all() and (j["set"]["blk"] == 0).all())
                 for j in s1["jobs"].values())
    return dict(folds=ok_folds, fit_trials_in_F=ok_fit, session1_runs_3_7=ok_set)
