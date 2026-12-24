"""F6.2.10 GRABMyo part (prereg F6.2.9 section 8, secondary, reused data): raw pass, checks fit on Tg / Kg, X_G
operating points with the new flags, Rg day 1 / day 29 scoring inputs, no-signal set on day 29. Our own code.
"""
from __future__ import annotations

import time
import zipfile

import numpy as np

import eg_feat as F
from eg_common import CORE, D, E, EC, OUT9, gen9, load, log, old_stage, save

G = F.GRAB_G
GRAB_DEV = D.grab_device(2048.0)


def ctx() -> dict:
    return dict(sp=old_stage("splits_grab"), g1=old_stage("grab_g1"), mx=old_stage("model_xg")["model"],
                op=old_stage("op_xg"), scK=old_stage("scored_xg_K"), scR=old_stage("scored_xg_R"))


def read_person(zf, p: int, sessions, ch: np.ndarray):
    xs, raws, gains, bases, lab, blk, rank = [], [], [], [], [], [], []
    for s in sessions:
        for g in list(EC.GRAB_GESTURES) + [17]:
            for t in range(1, 8):
                base = D.grab_base(s, p, g, t)
                hea = D.parse_hea(zf.read(base + ".hea").decode("utf-8", "replace"))
                x, raw = D.read_wfdb(zf, base, hea)
                xs.append(x[ch])
                raws.append(raw[ch])
                gains.append(np.array([hea["sigs"][i]["gain"] for i in ch]))
                bases.append(np.array([hea["sigs"][i]["baseline"] for i in ch], float))
                lab.append(D.grab_label(g))
                blk.append(s - 1)
                rank.append(t - 1)
    return xs, raws, gains, bases, np.array(lab), np.array(blk), np.array(rank)


def make_rec(xs, raws, lab, blk, rank) -> dict:
    feats, bss = [], []
    for x, r in zip(xs, raws):
        bs = CORE.block_stats(x, GRAB_DEV, sat_src=np.abs(r))
        bss.append(bs)
        feats.append(None if bs is None else CORE.window_features(bs, GRAB_DEV.step))
    return dict(feats=feats, bs=bss, label=lab, blk=blk, rank=rank)


def set_feats(sc, xs, raws, logb):
    n = len(sc["trials"])
    rf, pf = np.zeros((n, 3)), np.zeros((n, 7))
    for j, i in enumerate(sc["trials"]):
        if sc["miss"][j]:
            continue
        lo = int(sc["lo"][j])
        rf[j] = F.rail_span(raws[i], lo, G)
        pf[j] = F.plaus_features(F.filtered(xs[i], GRAB_DEV.sos, GRAB_DEV.step), lo, logb, G)
    return rf, pf


def slim(sc, rf, pf, logb):
    out = {k: sc[k] for k in ("Z", "lo", "fr", "sat", "zc", "miss", "label", "trials") if k in sc}
    out.update(rf=rf, pf=pf, logb=logb)
    for k in ("blk", "rank"):
        if k in sc:
            out[k] = sc[k]
    return out


def person(zf, c, role: str, p: int) -> dict:
    ch = c["g1"]["channels"]
    sess = {"T": (1, 2), "K": (1, 2), "R": (1, 3)}[role]
    xs, raws, gains, bases, lab, blk, rank = read_person(zf, p, sess, ch)
    rec = make_rec(xs, raws, lab, blk, rank)
    rec_c = D.load(D.cache_path("grab", f"p{p}"))
    feq = all((a is None and b is None) or (a is not None and b is not None and np.array_equal(a, b))
              for a, b in zip(rec["feats"], rec_c["feats"])) and len(rec["feats"]) == len(rec_c["feats"])
    out = dict(role=role, feat_equal=bool(feq))
    C = len(ch)
    if role == "T":
        sets, segs, spec, nsp = [], [], np.zeros(G.span // 2 + 1), 0
        for s0 in (0, 1):
            logb = E.baseline_of(rec_c, E.rest_order(rec_c, s0)[:2], C)
            trials = np.where(blk == s0)[0]
            sc = E.score(c["mx"], rec, logb, trials, GRAB_DEV.step)
            rf, pf = set_feats(sc, xs, raws, logb)
            sets.append(slim(sc, rf, pf, logb))
            uf = 1 - CORE.softmax_T(sc["Z"], c["op"]["T"])[:, 0]
            for j in np.where((uf > 0.5) & ~sc["miss"])[0]:
                a = int(sc["lo"][j]) * G.step
                seg = xs[trials[j]][:, a:a + G.span]
                seg = seg - seg.mean(1, keepdims=True)
                spec += (np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(0)
                nsp += 1
        segs = np.vstack([F.rail_segments(r, G) for r in raws])
        out.update(sets=sets, segs=segs, spec_sum=spec, spec_n=nsp)
        return out
    if role == "K":
        sc = c["scK"][p]
        rf, pf = set_feats(sc, xs, raws, sc["logb"])
        out["X"] = slim(sc, rf, pf, sc["logb"])
        return out
    res = {}
    for name in ("day1", "day29", "rebase"):
        sc = c["scR"][p][name]
        rf, pf = set_feats(sc, xs, raws, sc["logb"])
        res[name] = slim(sc, rf, pf, sc["logb"])
    out["X"] = res
    out["day29_raw_idx"] = c["scR"][p]["day29"]["trials"]
    return out


def path(role, p):
    return OUT9 / "grab" / f"{role}_{p}.pkl"


def raw_pass(c) -> None:
    zf = zipfile.ZipFile(EC.GRAB_ZIP)
    sp = c["sp"]
    t0 = time.time()
    todo = [("T", p) for p in sp["T"]] + [("K", p) for p in sp["K"]] + [("R", p) for p in sp["R"]]
    for n, (role, p) in enumerate(todo):
        if path(role, p).exists():
            continue
        save(path(role, p), person(zf, c, role, p))
        log(f"grab raw pass {n + 1}/{len(todo)} ({time.time() - t0:.0f} s)")


def load_people(role, people) -> dict:
    return {p: load(path(role, p)) for p in people}


def evaluate(xp, xr, logb, menu, op) -> tuple:
    bs = CORE.block_stats(xp, GRAB_DEV, sat_src=np.abs(np.nan_to_num(xr)))
    if bs is None:
        return (F.Q_MISS, False, False)
    Fw = CORE.shifted(CORE.window_features(bs, GRAB_DEV.step), logb)
    z, lo = CORE.decide(op["model"].predict_log_proba(Fw))
    fr, _s, _z = CORE.span_stats(bs, lo, GRAB_DEV.step, logb)
    y = F.filtered(xp, GRAB_DEV.sos, GRAB_DEV.step)
    q = int(F.new_flags(np.array([False]), np.array([fr]), F.rail_span(xr, lo, G)[None],
                        F.plaus_features(y, lo, logb, G)[None], op["rail"], op["plaus"], op["theta"])[0])
    u = 1 - CORE.restrict(CORE.softmax_T(z[None], op["T"]), menu)[0][0]
    return (q, q == 0 and u > op["tau_v0"], q == 0 and u > op["tau_v1"])


def ns_pass(c, op: dict) -> dict:
    """No-signal set from the Rg day-29 trials (all 49 per person, day-1 baseline)."""
    zf = zipfile.ZipFile(EC.GRAB_ZIP)
    ch = c["g1"]["channels"]
    res = {}
    for p in c["sp"]["R"]:
        xs, raws, gains, bases, lab, blk, rank = read_person(zf, p, (3,), ch)
        logb = c["scR"][p]["day1"]["logb"]
        b_lin = np.exp(logb)
        menu = c["sp"]["menus"][f"rg{p}"]
        for kind in F.NEW_KINDS:
            rng = gen9("nosignal9_grab", (F.NEW_KINDS.index(kind), p))
            for x, r, gn, bb, lb in zip(xs, raws, gains, bases, lab):
                if kind == "NS7" and lb == 0:
                    continue
                xp, xr = F.ns_new(kind, x, r, b_lin, rng, G.rail, gn, bb, op["spec"], G.fs)
                q, c0, c1 = evaluate(xp, xr, logb, menu, op)
                e = res.setdefault(kind, dict(n=0, calls_v0=0, calls_v1=0, flags=[0] * 5))
                e["n"] += 1
                e["calls_v0"] += int(c0)
                e["calls_v1"] += int(c1)
                e["flags"][q] += 1
        log(f"grab no-signal person done ({len(res)} kinds)")
    return res
