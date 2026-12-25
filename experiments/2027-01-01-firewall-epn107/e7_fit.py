"""F7.2.16 per-person signal, fits and decoding (prereg 3, 4). Our own code, Apache-2.0.

Signal: Myo as stored (200 Hz); G-Force resampled 500 -> 200 Hz with scipy.signal.resample_poly(x, 2, 5, axis=0)
on the whole repetition, before the filter. Rail: G-E2 (e7_core.rail_check, amendment A1) on the STORED baseline
and calibration repetitions, before resampling (run.read_one); passed in here. The F6.2.8 EMG-EPN-612 device and
the F6.2.10 gate device are used with that rail
(dataclasses.replace; every other field unchanged).

Decoder (F6.2.8 4.4, unchanged functions): baseline = relax repetitions 1-2 (ei_core.baseline); the frozen prior X
scores the 30 calibration repetitions (ei_eval.score); P = ei_core.fit_p(X, ei_eval.p_windows(...), lambda_p) on all
5 folds; P_-f on the 4 other folds (prereg 4.2). Decode and flags of one input = sn_stack.evaluate_p5 (EPN branch)
with the person's devices (decode below; equal to evaluate_p5 bitwise at rail 127, and to ns_epn.evaluate at any
rail: checked on the first repetition of every person). Flags: sn_stack.flags_of with the frozen M3b rule, e_min and
tau_off,P (DSb and DSa are not arms of this card: no hard_b, no soft_a).
"""
from __future__ import annotations

import dataclasses
import pickle

import numpy as np
from scipy.signal import resample_poly

import e7_common as C
import e7_core as K


@dataclasses.dataclass(frozen=True)
class Dev:
    dev: object
    gdev: object
    cdev: object
    rail: float


def devices(rail: float) -> Dev:
    E = C.Earlier
    return Dev(dataclasses.replace(E.NE.DEV, rail=float(rail)), dataclasses.replace(E.NE.G, rail=float(rail)),
               E.NE.CD, float(rail))


def sig200(x: np.ndarray, d: int) -> np.ndarray:
    """(n, 8) stored -> (8, n) at 200 Hz, float64."""
    y = resample_poly(x, 2, 5, axis=0) if d == 1 else x
    return np.ascontiguousarray(np.asarray(y, np.float64).T)


def decode(xp, xr, logb, menu, model, T: float, op10: dict, dv: Dev) -> dict | None:
    """sn_stack.evaluate_p5 (EPN branch) with the person's devices; also returns z and lo. None if missing."""
    E = C.Earlier
    CORE, F10, N = E.CORE, E.F10, E.N
    bs = CORE.block_stats(xp, dv.dev)
    if bs is None:
        return None
    Fw = CORE.shifted(CORE.window_features(bs, dv.dev.step), logb)
    y = F10.filtered(xp, dv.dev.sos, dv.dev.step)
    z, lo = CORE.decide(model.predict_log_proba(Fw))
    fr, _sat, _zc = CORE.span_stats(bs, lo, dv.dev.step, logb)
    rf = F10.rail_span(xr, lo, dv.gdev)[None]
    pf = F10.plaus_features(y, lo, logb, dv.gdev)
    q = int(F10.new_flags(np.array([False]), np.array([fr]), rf, pf[None], op10["rail"], op10["plaus"],
                          op10["theta"])[0])
    pfull = CORE.softmax_T(z[None], T)
    p5 = CORE.restrict(pfull, menu)[0]
    feat = N.feature_row(N.g_features(xr, lo, dv.cdev), pf)
    return dict(z=z, lo=int(lo), q=q, p5=p5, uf=float(1 - pfull[0][0]), f5=float(pf[4]), feat=feat)


def as5(r: dict | None):
    if r is None:
        return 4, None, 0.0, 0.0, np.zeros(len(C.Earlier.N.G_NAMES))
    return r["q"], r["p5"], r["uf"], r["f5"], r["feat"]


def check_decode(xp, xr, logb, menu, model, T, op10, dv: Dev, got: dict | None) -> None:
    """Bitwise: equal to ns_epn.evaluate with the same devices; at rail 127 also to sn_stack.evaluate_p5."""
    E = C.Earlier
    g = as5(got)
    E.SL.check_eval(E.NE.evaluate(xp, xr, logb, menu, [E.NE.Arm(model, T)], op10, dev=dv.dev, gdev=dv.gdev,
                                  cdev=dv.cdev)[0], *g)
    if dv.rail == E.NE.DEV.rail:
        ref = E.ST.evaluate_p5(xp, xr, logb, menu, model, T, op10)
        same = ref[0] == g[0] and ((ref[1] is None and g[1] is None) or np.array_equal(ref[1], g[1])) and \
            ref[2:4] == g[2:4] and np.array_equal(ref[4], g[4])
        if not same:
            raise SystemExit("decode differs from sn_stack.evaluate_p5")


def scored_set(res: list, lab, rank, idx) -> tuple[dict, dict]:
    """ei_eval.score form (Z, label, rank, miss, trials) and the flag rows (ns_score.real_rows fields)."""
    N = C.Earlier.N
    n = len(idx)
    Z = np.zeros((n, 6))
    miss = np.zeros(n, bool)
    q10, u, f5 = np.zeros(n, int), np.zeros(n), np.zeros(n)
    feat = np.zeros((n, len(N.G_NAMES)))
    for t, r in enumerate(res):
        if r is None:
            miss[t], q10[t] = True, 4
            continue
        Z[t], q10[t], u[t], f5[t], feat[t] = r["z"], r["q"], 1 - r["p5"][0], r["f5"], r["feat"]
    sc = dict(Z=Z, label=np.asarray(lab)[idx].astype(np.int64), rank=np.asarray(rank)[idx].astype(np.int64),
              miss=miss, trials=np.asarray(idx))
    return sc, dict(q10=q10, u=u, f5=f5, feat=feat)


def flags(rows: dict, st: dict) -> dict:
    return C.Earlier.ST.flags_of(rows, st["rule"], st["e_min"], st["tau"], None, None)


def model_sha(m) -> str:
    return C.sha256_bytes(pickle.dumps(m, protocol=4))


def person_fit(d: int, j: int, lab, rank, xs: list, st: dict, rail: float | None) -> dict:
    """Stage A (before G-OP): rail, baseline, P and P_-f, the calibration set decoded under P (P0) and under
    P_-f (CF), with flags; G-F code checks. xs: (8, n) 200 Hz arrays of the used repetitions (stored order)."""
    E = C.Earlier
    CORE, D, EE = E.CORE, E.D, E.E
    pl = K.plan(lab, rank)
    pok = K.plan_ok(pl, lab)
    fit_idx = np.concatenate([pl["base"], pl["cal"]])
    out = dict(rail=rail, plan_ok=pok, menu=K.menu_of(d, j))
    if rail is None:
        return out
    dv = devices(rail)
    n = len(lab)
    rec = dict(feats=[None] * n, bs=[None] * n, label=np.asarray(lab, np.int64), rank=np.asarray(rank, np.int64))
    for i in fit_idx:
        rec["feats"][i], rec["bs"][i] = D.trial_record(xs[i], dv.dev, True)
    logb = CORE.baseline([rec["feats"][i] for i in pl["base"] if rec["feats"][i] is not None], 8)
    cal = pl["cal"]
    step = dv.dev.step
    scX = EE.score(st["mx"], rec, logb, cal, step)
    fold = pl["fold"][cal]
    Xw, yw = EE.p_windows(rec, scX, logb, np.ones(len(cal), bool), step)
    P = CORE.fit_p(st["mx"], Xw, yw, st["lam_p"])
    Pf, gf = {}, dict(excl_fold=True, only_cal=True)
    for f in range(1, 6):
        sel = fold != f
        used = set(scX["trials"][sel].tolist())
        gf["excl_fold"] &= not (used & set(cal[fold == f].tolist()))
        gf["only_cal"] &= used <= set(cal.tolist())
        Xf, yf = EE.p_windows(rec, scX, logb, sel, step)
        Pf[f] = CORE.fit_p(st["mx"], Xf, yf, st["lam_p"])
    gf["no_test_or_gap"] = not (set(fit_idx.tolist()) & (set(pl["test"].tolist()) | set(pl["gap"].tolist())))
    gf["baseline_relax_1_2"] = bool(np.all(np.asarray(lab)[pl["base"]] == 0) and
                                    sorted(np.asarray(rank)[pl["base"]].tolist()) == [0, 1])
    menu = out["menu"]
    T = st["T"]
    res = {"P0": [], "CF": []}
    for t, i in enumerate(cal):
        x = xs[i]
        r0 = decode(x, x, logb, menu, P, T, st["op10"], dv)
        if t == 0:
            check_decode(x, x, logb, menu, P, T, st["op10"], dv, r0)
        res["P0"].append(r0)
        res["CF"].append(decode(x, x, logb, menu, Pf[int(fold[t])], T, st["op10"], dv))
    sc_cal, fl_cal = {}, {}
    for mode in K.MODES:
        sc_cal[mode], rows = scored_set(res[mode], lab, rank, cal)
        fl_cal[mode] = flags(rows, st)
    out.update(logb=logb, P=P, Pf=Pf, sc_cal=sc_cal, fl_cal=fl_cal, G_F=gf, n_p_windows=int(len(yw)),
               sha=dict(P=model_sha(P), Pf=[model_sha(Pf[f]) for f in range(1, 6)]))
    return out


def person_test(fit: dict, lab, rank, xs: list, st: dict) -> dict:
    """Stage C (after G-OP): the test repetitions of relax and the 4 menu gestures, decoded by the full P."""
    pl = K.plan(lab, rank)
    menu = fit["menu"]
    cls = 1 + np.sort(menu)
    lab = np.asarray(lab)
    test = pl["test"][np.isin(lab[pl["test"]], np.concatenate([[0], cls]))]
    dv = devices(fit["rail"])
    res = [decode(xs[i], xs[i], fit["logb"], menu, fit["P"], st["T"], st["op10"], dv) for i in test]
    sc, rows = scored_set(res, lab, rank, test)
    fl = flags(rows, st)
    return dict(sc=sc, fl=fl, acc=accuracy(sc, fl, menu, st["T"]), n_test=len(test))


def accuracy(sc: dict, fl: dict, menu, T: float) -> dict:
    """M-ACC (prereg 8.3 item 5): called and right among active menu repetitions; spurious calls among rest."""
    p5 = C.Earlier.E.post5(sc, T, menu)
    cls = 1 + np.sort(np.asarray(menu))
    top = cls[np.argmax(p5[:, 1:], axis=1)]
    lab = sc["label"]
    act = np.isin(lab, cls)
    rest = lab == 0
    called = np.asarray(fl["base"], bool)
    return dict(n_act=int(act.sum()), n_right=int((act & called & (top == lab)).sum()), n_rest=int(rest.sum()),
                n_spurious=int((rest & called).sum()))


def stack(op10: dict, oe: dict, mx, lam_p: float) -> dict:
    """The frozen EMG-EPN-612 stack of this card (prereg 1, 3)."""
    return dict(mx=mx, lam_p=float(lam_p), T=float(op10["P"]["T"]), tau=float(oe["tau_P"]), rule=oe["rule"],
                e_min=float(oe["e_min"]), op10=op10)
