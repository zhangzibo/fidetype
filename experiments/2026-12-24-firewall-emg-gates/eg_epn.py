"""F6.2.10 EMG-EPN-612 part: raw pass per person (features on the decision spans), P refit (G-R2), E-QB scoring,
no-signal sets (prereg F6.2.9 sections 3, 4, 7.4). Our own code, Apache-2.0.

Reads JSON members from inside the zip with the F6.2.8 reader (`epn_load` drops `userInfo` unread; only `.json`
members are opened; photos are never opened). The armband's own gesture output is never read.
"""
from __future__ import annotations

import time
import zipfile

import numpy as np

import eg_feat as F
from eg_common import CORE, D, E, EC, M8, OLDRUN, OUT9, gen9, load, log, old_stage, save

DEV = D.EPN_DEV
G = F.EPN_G
C_EPN = 8
ONE = np.ones(C_EPN)
ZERO = np.zeros(C_EPN)


def ctx() -> dict:
    c = dict(sp=old_stage("splits_epn"), mx=old_stage("model_x")["model"], op_x=old_stage("op_x"),
             op_p=old_stage("op_p"), lam_p=old_stage("lam_p")["lam_p"])
    for k in ("scored_x_K", "scored_x_Q", "scored_x_R", "scored_p_K", "scored_p_Q", "scored_p_R"):
        c[k] = old_stage(k)
    return c


def raw_trials(d: dict, blocks: tuple[int, ...]):
    xs, labs, blk, rank = [], [], [], []
    for bi in blocks:
        for r, _k, lab, x, _gt in EC.epn_trials(d, EC.BLOCKS[bi]):
            xs.append(x)
            labs.append(D.LABEL_ID[lab] if lab is not None else -1)
            blk.append(bi)
            rank.append(r)
    return xs, np.array(labs, np.int64), np.array(blk, np.int64), np.array(rank, np.int64)


def make_rec(xs, labs, blk, rank) -> dict:
    feats, bss = [], []
    for x in xs:
        bs = CORE.block_stats(x, DEV)
        bss.append(bs)
        feats.append(None if bs is None else CORE.window_features(bs, DEV.step))
    return dict(feats=feats, bs=bss, label=labs, blk=blk, rank=rank)


def set_feats(sc: dict, xs: list, logb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = len(sc["trials"])
    rf, pf = np.zeros((n, 3)), np.zeros((n, 7))
    for j, i in enumerate(sc["trials"]):
        if sc["miss"][j]:
            continue
        x = xs[i]
        lo = int(sc["lo"][j])
        rf[j] = F.rail_span(x, lo, G)
        pf[j] = F.plaus_features(F.filtered(x, DEV.sos, DEV.step), lo, logb, G)
    return rf, pf


def slim(sc: dict, rf, pf, logb) -> dict:
    keep = ("Z", "lo", "fr", "sat", "zc", "miss", "label", "trials", "blk", "rank")
    out = {k: sc[k] for k in keep if k in sc}
    out.update(rf=rf, pf=pf, logb=logb)
    return out


def compare(sc_new: dict, sc_old: dict) -> dict:
    return dict(z_maxabs=float(np.abs(sc_new["Z"] - sc_old["Z"]).max()) if len(sc_old["Z"]) else 0.0,
                lo_equal=bool(np.array_equal(sc_new["lo"], sc_old["lo"])),
                span_equal=bool(all(np.array_equal(sc_new[k], sc_old[k]) for k in ("fr", "sat", "zc", "miss"))))


def person(zf, c: dict, role: str, u: int) -> dict:
    g = "testingJSON" if role in ("Q",) else "trainingJSON"
    rec_c = D.load(D.cache_path("epn", f"{g}_{u}"))
    d = EC.epn_load(zf, g, u)
    blocks = (0,) if role == "Q" else (0, 1)
    xs, labs, blk, rank = raw_trials(d, blocks)
    rec = make_rec(xs, labs, blk, rank)
    feat_eq = len(rec["feats"]) == len(rec_c["feats"]) and all(
        (a is None and b is None) or (a is not None and b is not None and np.array_equal(a, b))
        for a, b in zip(rec["feats"], rec_c["feats"])) and np.array_equal(labs, rec_c["label"])
    out = dict(role=role, feat_equal=bool(feat_eq), checks={})
    mx = c["mx"]
    if role == "T":
        logb, _ = OLDRUN.rest_baseline(rec_c)
        trials = np.arange(len(labs))
        sc = E.score(mx, rec, logb, trials, DEV.step)
        rf, pf = set_feats(sc, xs, logb)
        out["X"] = slim(sc, rf, pf, logb)
        out["segs"] = np.vstack([F.rail_segments(x, G) for x in xs])
        # mean raw power spectrum of active-like spans (for NS11)
        u_full = 1 - CORE.softmax_T(sc["Z"], c["op_x"]["T"])[:, 0]
        spec, ns = np.zeros(G.span // 2 + 1), 0
        for j in np.where((u_full > 0.5) & ~sc["miss"])[0]:
            a = int(sc["lo"][j]) * G.step
            seg = xs[j][:, a:a + G.span]
            seg = seg - seg.mean(1, keepdims=True)
            spec += (np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(0)
            ns += 1
        out["spec_sum"], out["spec_n"] = spec, ns
        return out
    key = {"K": ("scored_x_K", "scored_p_K"), "R": ("scored_x_R", "scored_p_R"), "Q": ("scored_x_Q", "scored_p_Q")}
    scx_old, scp_old = c[key[role][0]][u], c[key[role][1]][u]
    logb = scx_old["logb"]
    scx = E.score(mx, rec, logb, scx_old["trials"], DEV.step)
    out["checks"]["X"] = compare(scx, scx_old)
    for k in ("blk", "rank"):
        scx[k] = scx_old[k]
    rf, pf = set_feats(scx_old, xs, logb)
    out["X"] = slim(scx_old, rf, pf, logb)
    rf, pf = set_feats(scp_old, xs, logb)
    out["P"] = slim(scp_old, rf, pf, logb)
    if role == "Q":
        sel = OLDRUN.q_cal_fn(scx_old)
        Xw, yw = E.p_windows(rec, scx_old, logb, sel, DEV.step)
        mp = CORE.fit_p(mx, Xw, yw, c["lam_p"])
        test = scx_old["trials"][~sel]
        s2 = E.score(mp, rec, logb, test, DEV.step)
        out["checks"]["P_refit"] = dict(z_maxabs=float(np.abs(s2["Z"] - scp_old["Z"]).max()),
                                        lo_equal=bool(np.array_equal(s2["lo"], scp_old["lo"])),
                                        trials_equal=bool(np.array_equal(test, scp_old["trials"])))
        out["P_model"] = mp
        xb, lb, bb, rb = raw_trials(d, (1,))
        recB = make_rec(xb, lb, bb, rb)
        allb = np.arange(len(lb))
        for name, model in (("QB_X", mx), ("QB_P", mp)):
            sc = E.score(model, recB, logb, allb, DEV.step)
            sc["blk"], sc["rank"] = bb, rb
            rf, pf = set_feats(sc, xb, logb)
            out[name] = slim(sc, rf, pf, logb)
    return out


def person_path(role: str, u: int):
    return OUT9 / "epn" / f"{role}_{u}.pkl"


def raw_pass(c: dict) -> None:
    sp = c["sp"]
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    todo = [("T", u) for u in sp["T"]] + [("K", u) for u in sp["K"]] + [("R", u) for u in sp["R"]] + \
           [("Q", u) for u in sp["Q"]]
    t0 = time.time()
    for n, (role, u) in enumerate(todo):
        p = person_path(role, u)
        if p.exists():
            continue
        save(p, person(zf, c, role, u))
        if n % 25 == 0:
            log(f"epn raw pass {n}/{len(todo)} ({time.time() - t0:.0f} s)")
    log(f"epn raw pass complete: {len(todo)} people")


def load_people(role: str, people) -> dict:
    return {u: load(person_path(role, u)) for u in people}


# ---------------------------------------------------------------- no-signal sets (7.4)

class Arm:
    """One decoder with its operating points (new flags) and optionally the F6.2.8 point (old flags)."""

    def __init__(self, model, T, tau0, tau1, th, pm, theta, old=None):
        self.model, self.T, self.tau0, self.tau1 = model, T, tau0, tau1
        self.th, self.pm, self.theta, self.old = th, pm, theta, old


def evaluate(xp: np.ndarray, xr: np.ndarray, logb: np.ndarray, menu: np.ndarray, arms: list) -> list[tuple]:
    """Returns per arm (q_new, call_v0, call_v1, q_old, call_old)."""
    bs = CORE.block_stats(xp, DEV)
    if bs is None:
        return [(F.Q_MISS, False, False, 4, False) for _ in arms]
    Fw = CORE.shifted(CORE.window_features(bs, DEV.step), logb)
    y = F.filtered(xp, DEV.sos, DEV.step)
    out = []
    for a in arms:
        z, lo = CORE.decide(a.model.predict_log_proba(Fw))
        fr, sat, zc = CORE.span_stats(bs, lo, DEV.step, logb)
        rf = F.rail_span(xr, lo, G)[None]
        pf = F.plaus_features(y, lo, logb, G)[None]
        q = int(F.new_flags(np.array([False]), np.array([fr]), rf, pf, a.th, a.pm, a.theta)[0])
        u = 1 - CORE.restrict(CORE.softmax_T(z[None], a.T), menu)[0][0]
        qo, co = -1, False
        if a.old is not None:
            qo = CORE.q_flag(fr, sat, zc, a.old["z_hi"])
            uo = 1 - CORE.restrict(CORE.softmax_T(z[None], a.old["T"]), menu)[0][0]
            co = qo == 0 and uo > a.old["tau"]
        out.append((q, q == 0 and u > a.tau0, q == 0 and u > a.tau1, qo, co))
    return out


def _acc(res: dict, kind: str, r: tuple) -> None:
    e = res.setdefault(kind, dict(n=0, calls_v0=0, calls_v1=0, flags=[0] * 5, calls_old=0, flags_old=[0] * 5,
                                  gated_rest_old=0, gated_rest_v0=0))
    q, c0, c1, qo, co = r
    e["n"] += 1
    e["calls_v0"] += int(c0)
    e["calls_v1"] += int(c1)
    e["flags"][q] += 1
    e["gated_rest_v0"] += int(q == 0 and not c0)
    if qo >= 0:
        e["calls_old"] += int(co)
        e["flags_old"][qo] += 1
        e["gated_rest_old"] += int(qo == 0 and not co)


def ns_person(zf, c: dict, u: int, armX: Arm, armP: Arm, spec: np.ndarray) -> dict:
    d = EC.epn_load(zf, "testingJSON", u)
    sc = c["scored_x_Q"][u]
    logb = sc["logb"]
    b_lin = np.exp(logb)
    menu = c["sp"]["menus"][f"q{u}"]
    test_ranks = set(sc["rank"][sc["blk"] == 0].tolist())
    trials = [(r, lab, x) for r, _k, lab, x, _gt in EC.epn_trials(d, EC.BLOCKS[0]) if r in test_ranks]
    res = {"EQ_X": {}, "EQB_X": {}, "EQB_P": {}}
    # E-Q, F6.2.8 kinds: same generator, same loop as run.no_signal (reproduction, G-R1)
    for ki, kind in enumerate(OLDRUN.NS_KINDS):
        rng = EC.gen("nosignal", M8, (ki, u))
        for _r, lab, x in trials:
            if kind == "NS7" and lab == "noGesture":
                continue
            xt = OLDRUN.ns_transform(kind, x, b_lin, rng, DEV.rail)
            _acc(res["EQ_X"], kind, evaluate(xt, xt, logb, menu, [armX])[0])
    # E-Q, new kinds
    for kind in ("NS8", "NS9", "NS11", "NS12"):
        rng = gen9("nosignal9", (F.NEW_KINDS.index(kind), 0, u))
        for _r, lab, x in trials:
            xp, xr = F.ns_new(kind, x, x, b_lin, rng, DEV.rail, ONE, ZERO, spec, DEV.fs)
            _acc(res["EQ_X"], kind, evaluate(xp, xr, logb, menu, [armX])[0])
    # E-QB (fresh signal): all kinds, X and P on the same input
    xb = [x for _r, _k, _lab, x, _gt in EC.epn_trials(d, EC.BLOCKS[1])]
    for kind in F.NEW_KINDS:
        rng = gen9("nosignal9", (F.NEW_KINDS.index(kind), 1, u))
        for x in xb:
            xp, xr = F.ns_new(kind, x, x, b_lin, rng, DEV.rail, ONE, ZERO, spec, DEV.fs)
            rX, rP = evaluate(xp, xr, logb, menu, [armX, armP])
            _acc(res["EQB_X"], kind, rX)
            _acc(res["EQB_P"], kind, rP)
    return res


def ns_pass(c: dict, ops: dict, pmodels: dict) -> None:
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    t0 = time.time()
    oX, oP = ops["epn"]["X"], ops["epn"]["P"]
    for n, u in enumerate(c["sp"]["Q"]):
        p = OUT9 / "ns" / f"Q_{u}.pkl"
        if p.exists():
            continue
        armX = Arm(c["mx"], oX["T"], oX["tau_v0"], oX["tau_v1"], ops["epn"]["rail"], ops["epn"]["plaus"],
                   ops["epn"]["theta"], old=c["op_x"])
        armP = Arm(pmodels[u], oP["T"], oP["tau_v0"], oP["tau_v1"], ops["epn"]["rail"], ops["epn"]["plaus"],
                   ops["epn"]["theta"])
        save(p, ns_person(zf, c, u, armX, armP, ops["epn"]["spec"]))
        if n % 25 == 0:
            log(f"epn no-signal {n}/{len(c['sp']['Q'])} ({time.time() - t0:.0f} s)")
    log("epn no-signal complete")
