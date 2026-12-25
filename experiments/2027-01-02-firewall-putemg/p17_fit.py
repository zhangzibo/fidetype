"""F7.2.17 per-person label check, fits and decoding (prereg 3, 4, 7 G-L). Our own code, Apache-2.0.

Signal: the trial windows of p17_core at the unit scale of G-E2, 50 Hz notch, 5120 -> 200 Hz (p17_core.front_end);
then the frozen F6.2.8 EMG-EPN-612 200 Hz chain inside the unchanged functions, with the F6.2.8 device and the
F6.2.10 gate device at the rail 2047 / 2048 (f716_e7_fit.devices; dataclasses.replace, every other field unchanged).

G-L: the session-1 calibration gesture trials 1-5 of codes 1, 2, 3, 6, decoded by the frozen prior X with the
F6.2.8 4.3 trial decision (op_x: T, tau, z_hi; the F6.2.8 flags), all 6 classes; no call = rest.

Decoder (F6.2.8 4.4, unchanged functions; the f716_e7_fit.person_fit steps with this card's plan): baseline = relax
trials 1-2 of session-1 repeats_long (ei_core.baseline); X scores the 25 calibration trials (ei_eval.score);
P = ei_core.fit_p(X, ei_eval.p_windows(...), lambda_p) on all 5 folds; P_-f on the 4 other folds. Decode and flags
of one input = f716_e7_fit.decode (the sn_stack.evaluate_p5 EPN branch with the person's devices; checked against
ns_epn.evaluate on the first trial of every block).
"""
from __future__ import annotations

import numpy as np

import p17_common as C
import p17_core as K


def _E():
    return C.Earlier


def records(xs: list, idx, dv) -> dict:
    E = _E().E
    n = len(xs)
    rec = dict(feats=[None] * n, bs=[None] * n)
    for i in idx:
        rec["feats"][i], rec["bs"][i] = E.D.trial_record(xs[i], dv.dev, True)
    return rec


def baseline_of(rec: dict, base) -> np.ndarray:
    return _E().E.CORE.baseline([rec["feats"][i] for i in base if rec["feats"][i] is not None], 8)


def gl_person(cal: dict, mx, opx: dict) -> np.ndarray:
    """G-L counts of one person: 4 x 6 (codes 1, 2, 3, 6 x classes 0-5) over gesture trials 1-5 of the
    calibration block, decoded by the frozen X (no P, no test trial)."""
    E = _E().E
    FT7 = _E().FT7
    lab, rank = K.labels_of(cal)
    pl = K.plan_cal(lab, rank)
    dv = FT7.devices(K.RAIL)
    gi = np.flatnonzero((lab > 0) & np.isin(rank, K.GEST_CAL))
    rec = records(cal["xs"], np.concatenate([pl["base"], gi]), dv)
    rec["label"], rec["rank"] = lab, rank
    logb = baseline_of(rec, pl["base"])
    sc = E.E.score(mx, rec, logb, gi, dv.dev.step)
    q = E.E.flags(sc, opx["z_hi"])
    cls = K.trial_class(sc["Z"], q, float(opx["T"]), float(opx["tau"]), E.CORE.softmax_T)
    conf = np.zeros((4, 6), np.int64)
    row = {K.CODE_CLASS[c]: i for i, c in enumerate(K.MENU_CODES)}
    for y, c in zip(lab[gi], cls):
        conf[row[int(y)], int(c)] += 1
    return conf


def person_fit(cal: dict, st: dict) -> dict:
    """Stage A (before G-OP): baseline, P and P_-f, the calibration trials decoded under P (P0) and under P_-f
    (CF), with flags; G-F code checks. cal: lab, rank, xs ((8, n) 200 Hz arrays)."""
    E, FT7 = _E().E, _E().FT7
    CORE, EE = E.CORE, E.E
    lab, rank = K.labels_of(cal)
    xs = cal["xs"]
    pl = K.plan_cal(lab, rank)
    pok = K.plan_ok(pl, lab)
    dv = FT7.devices(K.RAIL)
    fit_idx = np.concatenate([pl["base"], pl["cal"]])
    rec = records(xs, fit_idx, dv)
    rec["label"], rec["rank"] = lab, rank
    logb = baseline_of(rec, pl["base"])
    cal_i = pl["cal"]
    step = dv.dev.step
    scX = EE.score(st["mx"], rec, logb, cal_i, step)
    fold = pl["fold"][cal_i]
    Xw, yw = EE.p_windows(rec, scX, logb, np.ones(len(cal_i), bool), step)
    P = CORE.fit_p(st["mx"], Xw, yw, st["lam_p"])
    Pf, gf = {}, dict(excl_fold=True, only_cal=True)
    for f in range(1, 6):
        sel = fold != f
        used = set(scX["trials"][sel].tolist())
        gf["excl_fold"] &= not (used & set(cal_i[fold == f].tolist()))
        gf["only_cal"] &= used <= set(cal_i.tolist())
        Xf, yf = EE.p_windows(rec, scX, logb, sel, step)
        Pf[f] = CORE.fit_p(st["mx"], Xf, yf, st["lam_p"])
    gf["baseline_relax_1_2"] = bool(np.all(lab[pl["base"]] == 0) and sorted(rank[pl["base"]].tolist()) == [0, 1])
    gf["session_1_only"] = cal.get("block") == "cal"
    T = st["T"]
    res = {"P0": [], "CF": []}
    for t, i in enumerate(cal_i):
        x = xs[i]
        r0 = FT7.decode(x, x, logb, K.MENU, P, T, st["op10"], dv)
        if t == 0:
            FT7.check_decode(x, x, logb, K.MENU, P, T, st["op10"], dv, r0)
        res["P0"].append(r0)
        res["CF"].append(FT7.decode(x, x, logb, K.MENU, Pf[int(fold[t])], T, st["op10"], dv))
    span = span_cue(scX, cal, lab, step, CORE)
    sc_cal, fl_cal = {}, {}
    for mode in ("CF", "P0"):
        sc_cal[mode], rows = FT7.scored_set(res[mode], lab, rank, cal_i)
        fl_cal[mode] = FT7.flags(rows, st)
    return dict(logb=logb, P=P, Pf=Pf, sc_cal=sc_cal, fl_cal=fl_cal, G_F=gf, plan_ok=pok, n_p_windows=int(len(yw)),
                span_cue=span,
                sha=dict(P=FT7.model_sha(P), Pf=[FT7.model_sha(Pf[f]) for f in range(1, 6)]))


def span_cue(scX: dict, cal: dict, lab, step: int, CORE) -> dict:
    """Amendment A5 report row (calibration only): of the active calibration trials, how many P training spans
    (the 5 span windows X picks, ei_eval.p_windows) overlap the cue run. Samples at 200 Hz: span =
    [lo * step, (lo + SPAN_WIN - 1 + WIN_BLOCKS) * step); cue = cal["cue"][i] (200 Hz offsets in the window)."""
    n = hit = 0
    for t, i in enumerate(scX["trials"]):
        if lab[i] == 0 or scX["miss"][t]:
            continue
        a = int(scX["lo"][t]) * step
        b = (int(scX["lo"][t]) + CORE.SPAN_WIN - 1 + CORE.WIN_BLOCKS) * step
        c0, c1 = cal["cue"][i]
        n += 1
        hit += int(a < c1 and c0 < b)
    return dict(spans=n, overlap_cue=hit)


def person_decode(fit: dict, blk: dict, st: dict, with_acc: bool) -> dict:
    """Stages B and C: every trial of one block (R2 block, W test or S test) decoded by the full session-1 P, with
    the session-1 baseline and flags (G-F: nothing of this block informs P, the baseline or a flag)."""
    FT7 = _E().FT7
    lab, rank = K.labels_of(blk)
    xs = blk["xs"]
    dv = FT7.devices(K.RAIL)
    res = []
    for t, x in enumerate(xs):
        r = FT7.decode(x, x, fit["logb"], K.MENU, fit["P"], st["T"], st["op10"], dv)
        if t == 0:
            FT7.check_decode(x, x, fit["logb"], K.MENU, fit["P"], st["T"], st["op10"], dv, r)
        res.append(r)
    idx = np.arange(len(xs))
    sc, rows = FT7.scored_set(res, lab, rank, idx)
    fl = FT7.flags(rows, st)
    out = dict(sc=sc, fl=fl, n=len(xs))
    if with_acc:
        out["acc"] = FT7.accuracy(sc, fl, K.MENU, st["T"])
    return out


def x_accuracy(fit: dict, blk: dict, mx, opx: dict) -> dict:
    """Amendment A2 report row: the frozen X alone on one test block (W or S), with the session-1 baseline, the
    F6.2.8 flags (op_x z_hi) and the X rest gate (op_x T, tau) on the fixed 4-gesture menu. M-ACC counts: called and
    right among active trials; spurious calls among relax trials."""
    E, FT7 = _E().E, _E().FT7
    lab, rank = K.labels_of(blk)
    dv = FT7.devices(K.RAIL)
    idx = np.arange(len(lab))
    rec = records(blk["xs"], idx, dv)
    rec["label"], rec["rank"] = lab, rank
    sc = E.E.score(mx, rec, fit["logb"], idx, dv.dev.step)
    q = E.E.flags(sc, opx["z_hi"])
    p5 = E.E.post5(sc, float(opx["T"]), K.MENU)
    called = (q == 0) & (1 - p5[:, 0] > float(opx["tau"]))
    cls = 1 + np.sort(K.MENU)
    top = cls[np.argmax(p5[:, 1:], axis=1)]
    act, rest = lab > 0, lab == 0
    return dict(n_act=int(act.sum()), n_right=int((act & called & (top == lab)).sum()), n_rest=int(rest.sum()),
                n_spurious=int((rest & called).sum()))
