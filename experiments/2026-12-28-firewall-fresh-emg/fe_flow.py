"""F7.2.12 GRABMyoFlow part (prereg 3-5): the personal decoder P_w on each fresh person's own session 1, the
calibration set (session 1 runs 3-7), the test set (sessions 2-3, session-1 baseline), the per-trial hard and soft
flags, the DSa person floors (report), and the decoding of one no-signal input at any rate. Our own code,
Apache-2.0.

Order (gate G-OP): `session1` reads only session-1 records. `test_sets` reads sessions 2-3 and runs only after
results/operating_points.json is written and hashed (run.py). The source records of the no-signal inputs are
re-read from the zip; nothing is extracted.
"""
from __future__ import annotations

import numpy as np

import fe_common as C
import fe_core as K
import fe_fit as FF


def wrist_variants(rates=tuple(K.RATES), base_fs: float = K.BASE_FS) -> dict:
    return {f"w{r}": C.Variant(K.WRIST, r) for r in rates}


def stack_of(gst: dict, k: str) -> dict:
    v = gst["variants"][k]
    tau = float(v["tau_off"])
    if C._STATE.get("smoke_tau") is not None:      # smoke only: exercise the call paths (never in a real run)
        if not C._STATE["smoke"]:
            raise SystemExit("smoke_tau is set outside a smoke run")
        tau = float(C._STATE["smoke_tau"])
    return dict(mx=v["model"], lam_p=float(v["lam_p"]["lam_p"]), T=float(v["T_P"]), op10=v["op10"], rule=v["rule"],
                e_min=float(v["e_min"]), tau=tau)


def p_fit(rec: dict, st: dict, V) -> tuple[object, np.ndarray, int]:
    """Prereg 3: X_w scored on session 1 runs 3-7 (session-1 rest runs 1-2 baseline); P_w = ei_core.fit_p on the
    ei_eval.p_windows of those trials (rest: all windows; active: the 5 span windows of X_w)."""
    E = C.Earlier.E
    logb = FF.baseline(rec, 0, V.C)
    cal = np.where((rec["blk"] == 0) & (rec["rank"] >= 2))[0]
    scX = E.score(st["mx"], rec, logb, cal, V.dev.step)
    Xw, yw = E.p_windows(rec, scX, logb, np.ones(len(cal), bool), V.dev.step)
    return C.Earlier.CORE.fit_p(st["mx"], Xw, yw, st["lam_p"]), logb, int(len(yw))


def scored(model, rec: dict, logb, trials, V) -> dict:
    sc = C.Earlier.E.score(model, rec, logb, trials, V.dev.step)
    sc["blk"], sc["rank"], sc["logb"] = rec["blk"][trials], rec["rank"][trials], logb
    return sc


def flags(sc: dict, st: dict, menu, rule_a=None) -> tuple[dict, dict]:
    """ns_score.real_rows (F6.2.10 hard flags, 5-class u under T_Pw, f5, detector features), then the F7.2.10
    sn_stack.flags_of (soft M3b / C4 flags; DSb not run)."""
    E = C.Earlier
    rows = E.SC.real_rows(sc, sc["gf"], st["T"], menu, st["op10"])
    return rows, E.ST.flags_of(rows, st["rule"], st["e_min"], st["tau"], None, rule_a)


def session1(zf, p: int, gst: dict, vs: dict, base_fn=K.flow_base) -> dict:
    """Session 1 of one fresh person at every rate: P_w, the calibration set (runs 3-7) with flags, and the DSa
    person rule from the session-1 active-like spans under P_w (report)."""
    E = C.Earlier
    menu = K.menu_of(p)
    recs = FF.pass1_person(zf, p, base_fn, vs, names=K.WRIST, sessions=(1,))
    jobs, mods = {}, {}
    for k, V in vs.items():
        st = stack_of(gst, k)
        mp, logb, nw = p_fit(recs[k], st, V)
        mods[k] = (mp, logb, nw)
        jobs[(k, "S1")] = scored(mp, recs[k], logb, np.where(recs[k]["blk"] == 0)[0], V)
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=K.WRIST, sessions=(1,))
    out = dict(menu=menu, rates={})
    for k, V in vs.items():
        st = stack_of(gst, k)
        mp, logb, nw = mods[k]
        s1 = FF.slim(jobs[(k, "S1")], res["feat"][(k, "S1")])
        rows1, _f = flags(s1, st, menu)
        al = E.SC.active_like(rows1)
        rule_a = E.ST.at_q(st["rule"], rows1["feat"][al], K.SOFT_Q) if al.any() else None
        cal = E.L.subset(s1, s1["rank"] >= 2)
        _r, fl = flags(cal, st, menu, rule_a or st["rule"])
        out["rates"][k] = dict(model=mp, logb=logb, n_p_windows=nw, cal=cal, fl_cal=fl, rule_a=rule_a,
                               n_a=int(al.sum()))
    return out


def test_sets(zf, p: int, gst: dict, vs: dict, s1: dict, base_fn=K.flow_base) -> dict:
    """Sessions 2-3 of one fresh person, decoded by its P_w with the session-1 baseline (after G-OP)."""
    recs = FF.pass1_person(zf, p, base_fn, vs, names=K.WRIST, sessions=(2, 3))
    jobs = {}
    for k, V in vs.items():
        d = s1["rates"][k]
        jobs[(k, "S23")] = scored(d["model"], recs[k], d["logb"], np.arange(len(recs[k]["label"])), V)
    res = FF.span_pass(zf, p, base_fn, vs, jobs, None, names=K.WRIST, sessions=(2, 3))
    out = dict(rates={})
    for k in vs:
        st = stack_of(gst, k)
        d = s1["rates"][k]
        te = FF.slim(jobs[(k, "S23")], res["feat"][(k, "S23")])
        rows, fl = flags(te, st, s1["menu"], d["rule_a"] or st["rule"])
        out["rates"][k] = dict(test=te, fl=fl, acc=accuracy(te, rows, fl, s1["menu"], st))
    return out


def accuracy(te: dict, rows: dict, fl: dict, menu, st: dict) -> dict:
    """M-ACC (prereg 8.3 item 4): called and right among active menu trials; spurious calls among rest trials."""
    p5 = C.Earlier.E.post5(te, st["T"], menu)
    cls = 1 + np.sort(np.asarray(menu))
    top = cls[np.argmax(p5[:, 1:], axis=1)]
    lab = te["label"]
    act = np.isin(lab, cls)
    rest = lab == 0
    called = np.asarray(fl["base"], bool)
    return dict(n_act=int(act.sum()), n_right=int((act & called & (top == lab)).sum()), n_rest=int(rest.sum()),
                n_spurious=int((rest & called).sum()))


# ---------------------------------------------------------------- one input at any rate

def evaluate_p5(xp, xr, logb, menu, model, T: float, op10: dict, V):
    """sn_stack.evaluate_p5 (GRABMyo branch) with the variant's devices. Returns (q10, p5, uf, f5, feat)."""
    E = C.Earlier
    CORE, F10, N = E.CORE, E.F10, E.N
    bs = CORE.block_stats(xp, V.dev, sat_src=np.abs(np.nan_to_num(xr)))
    if bs is None:
        return 4, None, 0.0, 0.0, np.zeros(len(N.G_NAMES))
    Fw = CORE.shifted(CORE.window_features(bs, V.dev.step), logb)
    y = F10.filtered(xp, V.dev.sos, V.dev.step)
    z, lo = CORE.decide(model.predict_log_proba(Fw))
    fr, _sat, _zc = CORE.span_stats(bs, lo, V.dev.step, logb)
    rf = F10.rail_span(xr, lo, V.gdev)[None]
    pf = F10.plaus_features(y, lo, logb, V.gdev)
    q = int(F10.new_flags(np.array([False]), np.array([fr]), rf, pf[None], op10["rail"], op10["plaus"],
                          op10["theta"])[0])
    pfull = CORE.softmax_T(z[None], T)
    p5 = CORE.restrict(pfull, menu)[0]
    feat = N.feature_row(N.g_features(xp, lo, V.cdev), pf)
    return q, p5, float(1 - pfull[0][0]), float(pf[4]), feat


def check_native(xp, xr, logb, menu, model, T, op10, V, got) -> None:
    """At 2,048 Hz the card's decode equals sn_stack.evaluate_p5 (GRABMyo) and ns_epn.evaluate, bitwise."""
    E = C.Earlier
    if V.q != 1:
        return
    ref = E.ST.evaluate_p5(xp, xr, logb, menu, model, T, op10, grab=True)
    same = ref[0] == got[0] and ((ref[1] is None and got[1] is None) or np.array_equal(ref[1], got[1])) and \
        ref[2:4] == got[2:4] and np.array_equal(ref[4], got[4])
    if not same:
        raise SystemExit("no-signal decode differs from sn_stack.evaluate_p5")
    E.SL.check_eval(E.NE.evaluate(xp, xr, logb, menu, [E.NE.Arm(model, T)], op10, dev=E.GG10.GRAB_DEV,
                                  gdev=E.F10.GRAB_G, cdev=E.N.GRAB_C, sat_src=True)[0], *got)


def ns_subject(zf, p: int, s1: dict, te: dict, st: dict, V, k: str, cx: dict, ext: dict, rng_of, kinds=K.KINDS,
               max_slots: int | None = None, base_fn=K.flow_base) -> tuple[dict, dict]:
    """Prereg 5: one input per kind on every called active test slot (D10 call set) of one virtual subject.
    rng_of(kind_index) gives the kind's generator; slots in k order."""
    E = C.Earlier
    d = s1["rates"][k]
    menu, logb, mp = s1["menu"], d["logb"], d["model"]
    rule_a = d["rule_a"] or st["rule"]
    b_lin = np.exp(logb)
    v = cx["v"]
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    recs = K.records((2, 3))
    src, err = [], 0.0
    for n, sl in enumerate(act):
        i = int(te["trials"][ext[(v, sl["k"])]["orig"]])
        s, g, t = recs[i]
        _x, r, gn, bb = K.read_record(zf, base_fn(s, p, g, t), K.WRIST)
        xx, rr = FF.sig(r, gn, bb, V)
        if n == 0:
            err = E.SL.check_source(sl, evaluate_p5(xx, rr, logb, menu, mp, st["T"], st["op10"], V)[1])
        src.append((xx, rr, gn, bb))
    out = {}
    for kind in kinds:
        ki = K.KINDS.index(kind)
        rng = rng_of(ki)
        slots, exts = [], {}
        for sl, (x, r, gn, bb) in zip(act, src):
            if kind in K.ADV:
                xp, xr = E.N.adv_input(kind, x, r, b_lin, rng, V.rail, gn, bb, V.blk)
            else:
                xp, xr = E.F10.ns_new(kind, x, r, b_lin, rng, V.rail, gn, bb, st["op10"]["spec"], V.fs)
            got = evaluate_p5(xp, xr, logb, menu, mp, st["T"], st["op10"], V)
            if not slots:
                check_native(xp, xr, logb, menu, mp, st["T"], st["op10"], V, got)
            q, p5, _uf, f5, feat = got
            fl = E.ST.one_flags(q, p5, f5, feat, st["tau"], st["rule"], st["e_min"], None, rule_a)
            ns, e = E.SL.ns_slot(sl, q, p5, fl)
            slots.append(ns)
            exts[(v, sl["k"])] = e
        out[kind] = (slots, exts)
    return out, dict(source_err=err, n_slots=len(act))
