"""F7.2.15 fits and scored sets (prereg 3). Our own code, Apache-2.0.

- session1(): the F7.2.12 fe_flow.session1 rule with the menu as an argument (Flow: fe_menu; Rg: the F6.2.8 Rg
  menus). For Flow people run.py checks that the result equals the F7.2.12 session-1 stage (model, calibration set,
  flags and DSa rule), so the code path is the frozen one.
- loro(): R1. For each session-1 run r of 3-7, P_w,-r = the frozen P recipe (fe_flow.p_fit form) on the other four
  runs; the run-r trials are decoded by P_w,-r. The five run sets are joined in trial order into one set with
  F7.2.12 flags (the person's DSa rule). R1 uses the full-session DSa rule: rule_a of fe_flow.session1, set
  on the active-like trials of all of session 1, including the held-out run (only the P model is cross-fit).
- sessions 2-3: fe_flow.test_sets unchanged (P_w, session-1 baseline, DSa rule); after G-OP.
"""
from __future__ import annotations

import numpy as np

import rc_common as C
import rc_core as H

F = C.F
KEYS = ("Z", "lo", "fr", "sat", "zc", "miss", "label", "trials", "blk", "rank", "rf", "pf", "gf")


def variants() -> dict:
    return {"w2048": F.FC.Variant(F.K12.WRIST, "2048")}


def session1(zf, p: int, gst: dict, base_fn, menu) -> dict:
    """fe_flow.session1 (one variant, w2048) with `menu` given."""
    E, FF, FL = F.E, F.FF, F.FL
    vs = variants()
    menu = np.asarray(menu)
    recs = FF.pass1_person(zf, p, base_fn, vs, names=F.K12.WRIST, sessions=(1,))
    jobs, mods = {}, {}
    for k, V in vs.items():
        st = FL.stack_of(gst, k)
        mp, logb, nw = FL.p_fit(recs[k], st, V)
        mods[k] = (mp, logb, nw)
        jobs[(k, "S1")] = FL.scored(mp, recs[k], logb, np.where(recs[k]["blk"] == 0)[0], V)
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=F.K12.WRIST, sessions=(1,))
    out = dict(menu=menu, rates={})
    for k, V in vs.items():
        st = FL.stack_of(gst, k)
        mp, logb, nw = mods[k]
        s1 = FF.slim(jobs[(k, "S1")], res["feat"][(k, "S1")])
        rows1, _f = FL.flags(s1, st, menu)
        al = E.SC.active_like(rows1)
        rule_a = E.ST.at_q(st["rule"], rows1["feat"][al], F.K12.SOFT_Q) if al.any() else None
        cal = E.L.subset(s1, s1["rank"] >= 2)
        _r, fl = FL.flags(cal, st, menu, rule_a or st["rule"])
        out["rates"][k] = dict(model=mp, logb=logb, n_p_windows=nw, cal=cal, fl_cal=fl, rule_a=rule_a,
                               n_a=int(al.sum()))
    return out


def same_as_f712(mine: dict, theirs: dict) -> dict:
    """G-R8 (b): this card's session-1 path equals the F7.2.12 stage for a Flow person (byte-equal arrays)."""
    a, b = mine["rates"]["w2048"], theirs["rates"]["w2048"]
    model = bool(np.array_equal(a["model"].W, b["model"].W) and np.array_equal(a["model"].b, b["model"].b))
    cal = all(np.array_equal(np.asarray(a["cal"][k]), np.asarray(b["cal"][k])) for k in b["cal"]
              if isinstance(b["cal"][k], np.ndarray))
    fl = all(np.array_equal(np.asarray(a["fl_cal"][k]), np.asarray(b["fl_cal"][k])) for k in b["fl_cal"])
    rule = C.jbytes(a["rule_a"]) == C.jbytes(b["rule_a"])
    return dict(model=model, cal=cal, flags=fl, rule_a=rule, menu=bool(np.array_equal(mine["menu"], theirs["menu"])))


def loro(zf, p: int, gst: dict, base_fn, s1: dict) -> dict:
    """R1 (prereg 3): leave-one-run-out models and the joined session-1 set (runs 3-7) with flags."""
    E, FF, FL = F.E, F.FF, F.FL
    vs = variants()
    V = vs["w2048"]
    st = FL.stack_of(gst, "w2048")
    d = s1["rates"]["w2048"]
    rec = FF.pass1_person(zf, p, base_fn, vs, names=F.K12.WRIST, sessions=(1,))["w2048"]
    logb = d["logb"]
    r37 = np.where((rec["blk"] == 0) & (rec["rank"] >= 2))[0]
    jobs, models, fit_trials = {}, {}, {}
    for r in H.RUNS:
        fit = r37[rec["rank"][r37] != r - 1]
        held = r37[rec["rank"][r37] == r - 1]
        scX = E.E.score(st["mx"], rec, logb, fit, V.dev.step)
        Xw, yw = E.E.p_windows(rec, scX, logb, np.ones(len(fit), bool), V.dev.step)
        m = E.CORE.fit_p(st["mx"], Xw, yw, st["lam_p"])
        models[r], fit_trials[r] = m, fit
        jobs[("w2048", f"L{r}")] = FL.scored(m, rec, logb, held, V)
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=F.K12.WRIST, sessions=(1,))
    parts = [FF.slim(jobs[("w2048", f"L{r}")], res["feat"][("w2048", f"L{r}")]) for r in H.RUNS]
    joined = {}
    for k in parts[0]:
        if isinstance(parts[0][k], np.ndarray) and parts[0][k].shape[:1] == parts[0]["trials"].shape:
            joined[k] = np.concatenate([q[k] for q in parts])
        else:
            joined[k] = parts[0][k]
    o = np.argsort(joined["trials"], kind="stable")
    joined = {k: (v[o] if isinstance(v, np.ndarray) and v.shape[:1] == o.shape else v) for k, v in joined.items()}
    _r, fl = FL.flags(joined, st, s1["menu"], d["rule_a"] or st["rule"])
    gf = dict(fit_excludes_held=all(not np.isin(fit_trials[r], r37[rec["rank"][r37] == r - 1]).any() for r in H.RUNS),
              joined_equals_runs_3_7=bool(np.array_equal(joined["trials"], np.sort(r37))),
              same_trials_as_p0=bool(np.array_equal(joined["trials"], d["cal"]["trials"])))
    return dict(set=joined, fl=fl, models=models, fit_trials=fit_trials, g_f=gf)


def model_view(m) -> dict:
    return dict(W=np.asarray(m.W).tolist(), b=np.asarray(m.b).tolist())


def sub(set_: dict, fl: dict, mask: np.ndarray) -> dict:
    """A subset of a scored set and its flags (same mask): the job form used by the layer builder."""
    return dict(set=F.E.L.subset(set_, mask), fl={f: np.asarray(v)[mask] for f, v in fl.items()})
