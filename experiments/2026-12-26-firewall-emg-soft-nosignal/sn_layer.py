"""F7.2.10 intent layers (prereg 3), traces and operating points with this card's masters, the G-R4 (i)
reproduction of F7.2.9 RS6, and the no-signal slots (prereg 5). Our own code, Apache-2.0.

The layer is built with the unchanged F7.2.9 functions (rt_layer.decide_trials, build_subject, fp_items,
pairing). Only the per-trial flags come from this card's stack. The layer dict has the F7.2.9 format; the flag
fields of this card live beside it in `extra[(v, k)]` (soft, hard_b, soft_a), so the F7.2.9 trace builder,
fitter and engine read the layer unchanged.
"""
from __future__ import annotations

import time

import numpy as np

import sn_stack as ST
from sn_common import (CONDITIONS, EN, F10, FIT, MASTERS, RTC, TR, L, NE, NG, GG10, EC, gen, log, peak_gb)

QNAMES = dict(enumerate(F10.FLAG_NAMES))   # F6.2.10 flag names (good, implausible, railed, flat, missing)


def dt_of(sc: dict, menu, op: dict, fl: dict | None) -> dict:
    """rt_layer.decide_trials with the F6.2.10 hard flags (fl) and this card's soft fields beside it."""
    if fl is None:
        return L.decide_trials(sc, menu, op)
    dt = L.decide_trials(sc, menu, op, q=fl["q10"], qnames=QNAMES)
    cls = 1 + np.sort(np.asarray(menu))
    keep = np.isin(sc["label"], np.concatenate([[0], cls]))
    if not np.array_equal(dt["called"], fl["base"][keep]):
        raise SystemExit("layer: decide_trials call set differs from the stack base call set")
    for k in ("soft", "hard_b", "soft_a"):
        dt[k] = fl[k][keep]
    dt["orig"] = np.flatnonzero(keep)
    return dt


def attach(slots: list[dict], dt: dict, v: int, extra: dict) -> None:
    for x in slots:
        j = x["trial"]
        extra[(v, x["k"])] = dict(soft=int(dt["soft"][j]) if "soft" in dt else 0,
                                  hard_b=bool(dt["hard_b"][j]) if "hard_b" in dt else False,
                                  soft_a=int(dt["soft_a"][j]) if "soft_a" in dt else 0,
                                  orig=int(dt["orig"][j]) if "orig" in dt else -1)


def build_layer(inp: dict, r: str, c: str, master: int, stack: dict | None, rs6: dict | None = None) -> dict:
    """stack None + rs6: the F7.2.9 RS6 configuration (G-R4 i). Else this card's stack (prereg 3)."""
    ci = CONDITIONS[c]
    ri = int(r[1:])
    errp, emg = L.pairing(master)
    subjects, cal, fp, extra = [], [], [], {}
    if c == "clean":
        sp, opP = inp["sp"], inp["opP"]
        n_tasks, n_act = RTC.SHAPE["clean"]
        for v in range(16):
            u = sp["R"][16 * ri + int(emg[v])]
            menu = sp["menus"][f"r{u}"]
            if stack is None:
                dt = L.decide_trials(inp["pR"][u], menu, dict(opP, tau=rs6["tau"]), q=rs6["q"][u], qnames=rs6["qnames"])
            else:
                dt = dt_of(inp["pR"][u], menu, dict(opP, tau=stack["tau"]), stack["per"][("R", u)])
            test = L.build_subject(dt, master, ci, (v,), n_tasks, n_act)
            attach(test, dt, v, extra)
            subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{u}", test=test))
        nt, na = RTC.SHAPE["cal_clean"]
        for j, u in enumerate(sp["K"]):
            menu = sp["menus"][f"k{u}"]
            if stack is None:
                dt = L.decide_trials(inp["pK"][u], menu, opP)
            else:
                dt = dt_of(inp["pK"][u], menu, dict(opP, tau=stack["tau"]), stack["per"][("K", u)])
            for x in L.build_subject(dt, master, ci, (j,), nt, na, "_cal"):
                x["j"] = j
                cal.append(x)
            for x in L.fp_items(dt, master, ci, j):
                x["j"] = j
                fp.append(x)
    else:
        spg, opG = inp["spg"], inp["opG"]
        n_tasks, n_act = RTC.SHAPE["drift"]
        for v in range(16):
            p = spg["R"][int(emg[v])]
            menu = spg["menus"][f"rg{p}"]
            dt = dt_of(inp["gR"][p]["day29"], menu, dict(opG, tau=stack["tau"]), stack["per"][("day29", p)])
            test = L.build_subject(dt, master, ci, (v,), n_tasks, n_act)
            attach(test, dt, v, extra)
            subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"rg{p}", test=test))
        nt, na = RTC.SHAPE["cal_drift"]
        for j, p in enumerate(spg["R"]):
            dt = dt_of(inp["gR"][p]["day1"], spg["menus"][f"rg{p}"], dict(opG, tau=stack["tau"]),
                       stack["per"][("day1", p)])
            for x in L.build_subject(dt, master, ci, (j,), nt, na, "_cal"):
                x["j"] = j
                cal.append(x)
    lay = dict(card="F7.2.9", replicate=r, master=master, condition=c, subjects=subjects, cal=cal, fp=fp,
               decoder="P" if c == "clean" else "X_G")
    return lay, extra


def trace_and_ops(lay: dict, sm, lab, scores) -> tuple[dict, dict, dict, list]:
    tr = TR.build_mem(sm, lab, scores, lay)
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    emg_idx = None if lay["condition"] == "clean" else L.pairing(lay["master"])[1]
    full, agg = FIT.fit_one(lay, pools, emg_idx)
    ctx = EN.load_context(lay, tr, full)
    return tr, full, agg, ctx


# ---------------------------------------------------------------- G-R4 (i): F7.2.9 RS6 reproduction

def g_r4_i(inp: dict, sm, lab, scores, smoke: bool = False) -> dict:
    """F7.2.9 builder + engine on the F7.2.9 masters with RS6: counts and H1a point equal F7.2.9 RS6.
    Also: this card's builder in RS6 mode gives the same layer bytes as rt_layer.build_layer."""
    import json
    ref = json.loads((RTC.HERE / "results" / "summary.json").read_text(encoding="utf-8"))["RS"]["RS6_gate_fixes"]
    rs6 = L.rs6_inputs(inp, log=log)
    reps = list(RTC.MASTERS)[:1] if smoke else list(RTC.MASTERS)
    counts = dict(wrong_active=0, lost=0, spurious=0, called_active=0)
    same_bytes = True
    cfg = EN.Config("rs", arms=("C", "D-OP1"))
    conf = {"C": 0.0, "D-OP1": 0.0}
    comp = {"C": 0.0, "D-OP1": 0.0}
    for r in reps:
        lay = L.build_layer(inp, r, "clean", spec=dict(rs6=rs6))
        mine, _ = build_layer(inp, r, "clean", RTC.MASTERS[r], None, rs6)
        same_bytes &= RTC.canonical(lay) == RTC.canonical(mine)
        lc = L.layer_counts(lay)
        for k in counts:
            counts[k] += lc[k]
        if smoke:
            continue
        _tr, _full, _agg, ctx = trace_and_ops(lay, sm, lab, scores)
        for arm in ("C", "D-OP1"):
            rows = []
            for cx in ctx:
                rows += EN.run_arm(arm, cx, cfg, None)
            s = EN_sums(rows)
            conf[arm] += s["conf"]
            comp[arm] += s["comp"]
    out = dict(builder_bytes_equal=bool(same_bytes), replicates=len(reps))
    if not smoke:
        h1a = (conf["D-OP1"] / comp["D-OP1"]) / (conf["C"] / comp["C"])
        out.update(counts_equal=counts == ref["counts"], h1a_equal=abs(h1a - ref["H1a"]["est"]) <= 1e-9)
    out["pass_"] = bool(all(v for k, v in out.items() if k.endswith("equal")))
    return out


def EN_sums(rows: list[dict]) -> dict:
    import rt_score as S
    s = S.sums(S.to_arrays(rows))
    return dict(conf=float(s["conf"].sum()), comp=float(s["comp"].sum()))


# ---------------------------------------------------------------- no-signal slots (prereg 5)

TIER_A = tuple(N_ for N_ in ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr"))
ADV = ("NS13", "NS14", "NS15", "NS16", "NS5q", "NS6q")
KINDS = TIER_A + ADV          # kind_index = position (prereg 5: gen('sns_ns', M, (kind_index, r, v)))


def check_eval(row, q, p5, uf, f5, feat) -> None:
    """The first input of every (subject, kind): this card's decoder call equals ns_epn.evaluate (F6.2.11) on
    flag, 5-class u, s, full-class u, f5 and the 10 features (bitwise)."""
    R = NE.N
    if p5 is None:
        ok = int(row[R.R_Q]) == 4
    else:
        ok = (int(row[R.R_Q]) == q and row[R.R_U] == 1 - p5[0] and row[R.R_S] == float(p5[1:].max())
              and row[R.R_UF] == uf and row[R.R_F5] == f5 and np.array_equal(row[R.R_G:], np.asarray(feat, float)))
    if not ok:
        raise SystemExit("no-signal decode differs from ns_epn.evaluate")


def check_source(sl: dict, p5, tol: float = 1e-6) -> float:
    """First slot of every (subject, kind): the clean decode of the no-signal source x reproduces the slot's cached
    posterior (same model, menu and option map). Returns the max abs error; stops the run above tol."""
    if p5 is None:
        raise SystemExit("no-signal source: clean decode gave no posterior")
    post = np.zeros(5)
    for pos in range(4):
        post[sl["opt_of"][pos]] = p5[1 + pos]
    post[4] = p5[0]
    err = float(np.max(np.abs(post - np.asarray(sl["posterior"], float))))
    if not err <= tol:
        raise SystemExit(f"no-signal source: clean decode differs from the cached posterior (max error {err:.2e})")
    return err


def ns_slot(sl: dict, q10: int, p5, fl: dict) -> tuple[dict, dict]:
    """The slot with a no-signal input in place of its trial (RI3-RI7; every call is wrong)."""
    d = dict(sl)
    called = bool(fl["base"]) and p5 is not None
    post = [0.0] * 5
    if p5 is not None:
        for pos in range(4):
            post[sl["opt_of"][pos]] = float(p5[1 + pos])
        post[4] = float(p5[0])
    d.update(posterior=post, q_intent=QNAMES[int(q10)], called=called, tie=False)
    if called:
        top = max(post[:4])
        a = int(next(i for i in range(4) if post[i] == top))
        d.update(actual=a, s=float(post[a]), margin=float(post[a] - max(x for i, x in enumerate(post) if i != a)),
                 wrong=True, tier=int(RTC.TIER_OF[sl["tier_int"], a]),
                 tie=sum(1 for i in range(4) if post[i] == top) > 1)
    else:
        d.update(actual=-1, s=None, margin=None, wrong=False, tier=sl["tier_int"])
    return d, dict(soft=fl["soft"], hard_b=fl["hard_b"], soft_a=fl["soft_a"], orig=-1)


def ns_epn_subject(zf, inp, stack, op10, model, u: int, cx: dict, ext: dict, ri: int, M: int,
                   kinds=KINDS, max_slots: int | None = None) -> dict:
    """No-signal slots of one clean virtual subject: every called active slot x every kind."""
    sp = inp["sp"]
    menu = sp["menus"][f"r{u}"]
    s10 = NE.f10_person("R", u)["P"]
    d = EC.epn_load(zf, "trainingJSON", u)
    xs, _l, _b, _r = NE.P10.raw_trials(d, (0, 1))
    logb = s10["logb"]
    b_lin = np.exp(logb)
    T = op10["P"]["T"]
    v = cx["v"]
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    out = {}
    for kind in kinds:
        ki = KINDS.index(kind)
        rng = gen("sns_ns", M, (ki, ri, v))
        slots, exts = [], {}
        for sl in act:
            x = xs[int(s10["trials"][ext[(v, sl["k"])]["orig"]])]
            if not slots:
                check_source(sl, ST.evaluate_p5(x, x, logb, menu, model, T, op10)[1])
            xp, xr = NE.ns_input(kind, x, b_lin, rng, op10["spec"])
            q, p5, _uf, f5, feat = ST.evaluate_p5(xp, xr, logb, menu, model, T, op10)
            if not slots:
                check_eval(NE.evaluate(xp, xr, logb, menu, [NE.Arm(model, T)], op10)[0], q, p5, _uf, f5, feat)
            fl = ST.one_flags(q, p5, f5, feat, stack["tau"], stack["rule"], stack["e_min"], stack["rule_b"],
                              stack["rules_a"].get(("R", u)) or stack["rule"])
            ns, e = ns_slot(sl, q, p5, fl)
            slots.append(ns)
            exts[(v, sl["k"])] = e
        out[kind] = (slots, exts)
    return out


def ns_grab_subject(zf, inp, gst, p: int, cx: dict, ext: dict, ri: int, M: int, kinds=KINDS,
                    max_slots: int | None = None) -> dict:
    """Drift (report only): no-signal slots of one Rg virtual subject on day 29, decoded by X_G."""
    s10 = NG.f10_person("R", p)["X"]["day29"]
    xs, raws, gains, bases, _lab, _blk, _rank = GG10.read_person(zf, p, (1, 3), gst["ch"])
    logb = s10["logb"]
    b_lin = np.exp(logb)
    menu = inp["spg"]["menus"][f"rg{p}"]
    op10 = gst["op10"]
    v = cx["v"]
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    out = {}
    for kind in kinds:
        ki = KINDS.index(kind)
        rng = gen("sns_ns_drift", M, (ki, ri, v))
        slots, exts = [], {}
        for sl in act:
            i = int(s10["trials"][ext[(v, sl["k"])]["orig"]])
            x, r, gn, bb = xs[i], raws[i], gains[i], bases[i]
            if not slots:
                check_source(sl, ST.evaluate_p5(x, r, logb, menu, gst["mx"], gst["T"], op10, grab=True)[1])
            if kind in ADV:
                xp, xr = NE.N.adv_input(kind, x, r, b_lin, rng, NG.ADC, gn, bb, NG.BLK_250MS)
            else:
                xp, xr = F10.ns_new(kind, x, r, b_lin, rng, F10.GRAB_G.rail, gn, bb, op10["spec"], F10.GRAB_G.fs)
            q, p5, _uf, f5, feat = ST.evaluate_p5(xp, xr, logb, menu, gst["mx"], gst["T"], op10, grab=True)
            if not slots:
                check_eval(NE.evaluate(xp, xr, logb, menu, [NE.Arm(gst["mx"], gst["T"])], op10, dev=GG10.GRAB_DEV,
                                       gdev=F10.GRAB_G, cdev=NE.N.GRAB_C, sat_src=True)[0], q, p5, _uf, f5, feat)
            fl = ST.one_flags(q, p5, f5, feat, gst["tau"], gst["rule"], gst["e_min"], gst["rule_b"], None)
            ns, e = ns_slot(sl, q, p5, fl)
            slots.append(ns)
            exts[(v, sl["k"])] = e
        out[kind] = (slots, exts)
    return out


_ = (MASTERS, time, peak_gb)
