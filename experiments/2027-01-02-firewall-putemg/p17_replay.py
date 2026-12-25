"""F7.2.17 replay (prereg 4.2, 5, 6, 7): intent layers with the unchanged F7.2.9 builder, lambda per cell from its
calibration items only, traces with the unchanged F7.2.9 sampler (Iwane, reused), the arms A, C10, D10, DH, DS (the
F7.2.10 wrapper, through f716_e7_replay.run_real) and the no-signal pass. Results are kept as per-cluster count
sums (ErrP person 16 and EMG person 44) under <OUT>/sets/, so that the summary can be rescored without a rerun.
Our own code, Apache-2.0.

Cells (test, lambda protocol): W_CF, W_P0, S_CF, S_P0, S_R2k4 (CF = R1 cross-fit; P0 in-sample; R2k4 = the
session-2 block). Person of v = pick[emg[v]] (pick = gen('p17_pick', M, (r,)), emg from the F7.2.9 pairing rule
with the replicate master). Builder keys: calibration items (v,) suffix _cal, shape (5, 20); R2 block items (v,)
suffix _blk, shape (4, 16); test slots (v,) suffix p17_core.SUF_TEST[test], shape (6, 24). Every cell of one test
shares the test-slot draws (only lambda differs); W and S share them too (prereg 5, paired; see p17_core.SUF_TEST).
"""
from __future__ import annotations

import time

import numpy as np

import p17_common as C
import p17_core as K


def _H():
    return C.Earlier


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


def who(ri: int, people=None) -> tuple[np.ndarray, list[int]]:
    E = _H().E
    errp, emg = E.L.pairing(K.MASTERS[f"q{ri}"])
    pick = K.pick_of(ri)
    ppl = [int(pick[int(emg[v])]) for v in range(16)]
    if people is not None:          # smoke: the available people stand in for every v
        ppl = [people[v % len(people)] for v in range(16)]
    return errp, ppl


def cal_source(mode: str, j: int, FIT: dict, BLK: dict | None) -> tuple[dict, dict, tuple, str]:
    if mode == "R2k4":
        return BLK[j]["sc"], BLK[j]["fl"], K.SHAPE_BLK, K.SUF["blk"]
    return FIT[j]["sc_cal"][mode], FIT[j]["fl_cal"][mode], K.SHAPE_CAL, K.SUF["cal"]


def cal_layer(ri: int, mode: str, FIT: dict, BLK: dict | None, st: dict, people=None) -> dict:
    E = _H().E
    master = K.MASTERS[f"q{ri}"]
    errp, ppl = who(ri, people)
    subjects, cal = [], []
    for v in range(16):
        sc, fl, (nt, na), suf = cal_source(mode, ppl[v], FIT, BLK)
        dt = E.SL.dt_of(sc, K.MENU, op_of(st), fl)
        for x in E.L.build_subject(dt, master, K.CI, (v,), nt, na, suf):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{ppl[v]}", test=[]))
    return dict(card="F7.2.9", replicate=f"q{ri}", master=master, condition=K.CONDITION, subjects=subjects, cal=cal,
                fp=[], decoder="P")


def full_layer(ri: int, test: str, mode: str, FIT, BLK, TST: dict, st: dict, people=None) -> tuple[dict, dict]:
    E = _H().E
    lay = cal_layer(ri, mode, FIT, BLK, st, people)
    nt, na = K.SHAPE_TEST
    ext = {}
    for sub in lay["subjects"]:
        v, j = sub["v"], int(sub["emg_person"][1:])
        dt = E.SL.dt_of(TST[test][j]["sc"], K.MENU, op_of(st), TST[test][j]["fl"])
        sub["test"] = E.L.build_subject(dt, lay["master"], K.CI, (v,), nt, na, K.SUF_TEST[test])
        E.SL.attach(sub["test"], dt, v, ext)
    return lay, ext


def lam_cal(ri: int, mode: str, FIT, BLK, st, sm, lab, scores, people=None) -> dict:
    """G-OP / G-OP2 input: lambda of one (replicate, protocol) from its calibration layer only (rt_fit.fit_one)."""
    H = _H()
    lay = cal_layer(ri, mode, FIT, BLK, st, people)
    pools = H.RP7.pools_of(lay, sm, lab, scores)
    full, agg = H.E.FIT.fit_one(lay, pools, None)
    return dict(pools=pools, full=full, agg=agg, feasible_T1=bool(full["lam1"] <= 1.0),
                feasible_T0=bool(full["lam0"] <= 1.0), cal_sha=C.sha256_bytes(H.E.RTC.canonical(lay)))


def build(ri: int, test: str, mode: str, FIT, BLK, TST, st, sm, lab, scores, lc: dict, people=None) -> dict:
    """Full layer, layer checks (IC1-IC4 with the (6, 24) shape), trace (F7.2.9 checks), lambda refit. G-I: the
    refit on the full layer and on the layer with every test slot removed equal the G-OP (G-OP2) lambda bytes; the
    trace pools equal the G-OP pools."""
    H = _H()
    E = H.E
    lay, ext = full_layer(ri, test, mode, FIT, BLK, TST, st, people)
    chk = K.check_layer(lay, K.SHAPE_TEST, E.L.MENUS)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(full_layer(ri, test, mode, FIT, BLK, TST, st, people)[0])) == h
    if not all(chk.values()):
        C.log(f"layer check FAILED {test}_{mode} q{ri}: {chk}")
        raise SystemExit(3)
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        C.log(f"trace check FAILED {test}_{mode} q{ri}: {[k for k, v in tchk.items() if v is False]}")
        raise SystemExit(3)
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    full, agg = E.FIT.fit_one(lay, pools, None)
    strip, _a = E.FIT.fit_one(H.RP7.strip_test(lay), pools, None)
    gi = dict(pools_equal_G_OP=C.jbytes(pools) == C.jbytes(lc["pools"]),
              refit_equal_G_OP=C.jbytes(full) == C.jbytes(lc["full"]),
              refit_without_test_equal=C.jbytes(strip) == C.jbytes(full))
    if not all(gi.values()):
        C.log(f"G-I FAILED {test}_{mode} q{ri}: {gi}")
        raise SystemExit(3)
    ctx = E.EN.load_context(lay, tr, full)
    return dict(lay=lay, ext=ext, full=full, agg=agg, ctx=ctx, checks=chk, trace_checks=tchk, gi=gi, sha=h,
                counts=E.L.layer_counts(lay))


def g_f_layer(lay: dict, mode: str, test: str) -> bool:
    """G-F on a built layer: every calibration item comes from its protocol's block (P0 / CF: the 25 calibration
    trials; R2k4: the 20 block trials) and every test slot from the test block (W or S, 30 trials)."""
    n_cal = 20 if mode == "R2k4" else 25
    ok = all(0 <= x["trial"] < n_cal for x in lay["cal"])
    ok &= all(0 <= sl["trial"] < 30 for sub in lay["subjects"] for sl in sub["test"])
    return bool(ok)


# ---------------------------------------------------------------- no-signal inputs (prereg 6)

def ns_input(kind: str, x: np.ndarray, b_lin: np.ndarray, rng, spec: np.ndarray):
    """ns_epn / eg_feat input builders at the unit scale with the rail 2047 / 2048. NS5q / NS6q: the 1/2048 grid
    (gain 2048, clip at +-2047, / 2048). NS3, NS8, NS9 and NS-r sit at +-2047 / 2048."""
    E = _H().E
    nc = x.shape[0]
    one, zero = np.ones(nc), np.zeros(nc)
    if kind in K.ADV:
        if kind in ("NS5q", "NS6q"):
            p, _r = E.N.adv_input(kind, x, x, b_lin, rng, 2047.0, np.full(nc, K.ADC), zero, K.BLK)
            return p, p
        return E.N.adv_input(kind, x, x, b_lin, rng, K.RAIL, one, zero, K.BLK)
    return E.F10.ns_new(kind, x, x, b_lin, rng, K.RAIL, one, zero, spec, 200.0)


def ns_subject(t: int, ri: int, v: int, fit: dict, tst: dict, xs: list, st: dict, cx: dict, ext: dict,
               max_slots: int | None = None) -> tuple[dict, dict]:
    """One input per kind on every called active test slot (D10 call set) of one v; slots in k order."""
    H = _H()
    E, FT7 = H.E, H.FT7
    dv = FT7.devices(K.RAIL)
    logb, P = fit["logb"], fit["P"]
    b_lin = np.exp(logb)
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    src = [xs[int(tst["sc"]["trials"][ext[(v, sl["k"])]["orig"]])] for sl in act]
    err = 0.0
    if act:
        err = E.SL.check_source(act[0], FT7.as5(FT7.decode(src[0], src[0], logb, K.MENU, P, st["T"], st["op10"],
                                                            dv))[1])
    out = {}
    for kind in K.KINDS:
        rng = K.ns_rng(t, K.KINDS.index(kind), ri, v)
        slots, exts = [], {}
        for sl, x in zip(act, src):
            xp, xr = ns_input(kind, x, b_lin, rng, st["op10"]["spec"])
            got = FT7.decode(xp, xr, logb, K.MENU, P, st["T"], st["op10"], dv)
            if not slots:
                FT7.check_decode(xp, xr, logb, K.MENU, P, st["T"], st["op10"], dv, got)
            q, p5, _uf, f5, feat = FT7.as5(got)
            fl = E.ST.one_flags(q, p5, f5, feat, st["tau"], st["rule"], st["e_min"], None, None)
            ns, e = E.SL.ns_slot(sl, q, p5, fl)
            slots.append(ns)
            exts[(v, sl["k"])] = e
        out[kind] = (slots, exts)
    return out, dict(source_err=err, n_slots=len(act))


def run_ns(test: str, layers: dict, FIT: dict, TST: dict, sig_of, st: dict, smoke: bool, frozen: str,
           flag_hash) -> tuple[dict, dict]:
    """Every called active slot of one test x every kind, routed through every arm under every lambda protocol of
    that test (the inputs and their flags do not depend on lambda). G-I: flag hashes equal before and after."""
    A = _H().E.A
    if flag_hash() != frozen:
        C.log("G-I FAILED: flags or lambda changed before the no-signal pass")
        raise SystemExit(3)
    t = K.TESTS.index(test)
    modes = K.MODES_OF[test]
    acc, nc_bad, sf_bad, done, max_err, n_in = {}, 0, 0, 0, 0.0, 0
    t0 = time.time()
    reps = sorted({ri for (ri, _c) in layers})
    for ri in reps:
        Ls = {m: layers[(ri, f"{test}_{m}")] for m in modes}
        base = Ls["CF"]
        subs = base["lay"]["subjects"][:1] if smoke else base["lay"]["subjects"]
        for si, sub in enumerate(subs):
            v, j = sub["v"], int(sub["emg_person"][1:])
            cxs = {m: Ls[m]["ctx"][si] for m in modes}
            calls = [s["called"] for s in cxs["CF"]["slots"]]
            if any([s["called"] for s in cxs[m]["slots"]] != calls for m in modes):
                C.log("G-I FAILED: the test slots differ between lambda protocols")
                raise SystemExit(3)
            ns, info = ns_subject(t, ri, v, FIT[j], TST[test][j], sig_of(j), st, cxs["CF"], base["ext"],
                                  max_slots=3 if smoke else None)
            max_err = max(max_err, info["source_err"])
            for kind, (slots, exts) in ns.items():
                n_in += len(slots)
                for m in modes:
                    cxn = A.ns_cx(cxs[m], slots)
                    for KK in ("K0", "K2"):
                        cfg = A.CFG[KK]
                        for arm in K.ARMS:
                            recs = A.run(arm, cxn, exts, cfg)
                            nc_bad += int(not A.nc_check(recs, len(slots), None)["pass_"])
                            sf_bad += A.sf_check(arm, cxn, exts, recs)
                            a = A.ns_arrays(recs, slots)
                            a["emg"] = np.full(len(recs), j, np.int64)
                            acc.setdefault((f"{test}_{m}", KK, arm, kind), []).append(a)
            done += 1
            if done % 10 == 0 or smoke:
                C.log(f"no-signal {test}: {done} virtual subjects ({time.time() - t0:.0f} s, peak RAM "
                      f"{C.peak_gb():.2f} GB)")
            C.check_time(f"no-signal {test} q{ri}")
    if flag_hash() != frozen:
        C.log("G-I FAILED: flags or lambda changed during the no-signal pass")
        raise SystemExit(3)
    fields = tuple(A.NS_FIELDS) + ("emg",)
    out = {key: {f: np.concatenate([x[f] for x in v]) for f in fields} for key, v in acc.items()}
    return out, dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad, source_max_err=max_err, inputs=n_in)


# ---------------------------------------------------------------- per-cluster sums (persisted for --rescore)

def group_masks(a: dict, gle: np.ndarray) -> dict:
    g = np.isin(a["emg"], np.flatnonzero(gle))
    odd = np.asarray(a["emg"]) % 2 == 1                 # A5: odd positions in sorted person-number order
    return {"all": np.ones(len(a["emg"]), bool), "gap_le_14": g, "gap_gt_14": ~g, K.ODD: odd}


def persist(real: dict, ns: dict, gle: np.ndarray, extra: dict) -> dict:
    """Count sums only (no per-slot record): real[(cell, K, arm)], ns[(cell, K, arm, kind)]. gle: per person
    (44, sorted person-number order), session gap <= 14 days."""
    H = _H()
    S, RP7 = H.E.S, H.RP7
    n_d = len(gle)
    out = dict(n_d=n_d, gle=np.asarray(gle, bool), real={}, ns={}, lost_by_cause={}, sp_shares={}, k2={}, cost={},
               extra=extra)
    for (cell, KK, arm), a in real.items():
        for g, m in group_masks(a, gle).items():
            if m.any():
                out["real"][(cell, KK, arm, g)] = RP7.real_sums(RP7.mask(a, m), n_d)
        if KK == "K0":
            out["lost_by_cause"][(cell, arm)] = S.lost_by_cause(a)
            out["sp_shares"][(cell, arm)] = S.spurious_shares(a)
        else:
            out["k2"][(cell, arm)] = dict(
                attended_wrong_commits_real=int(((a["committed_wrong"] > 0) & (a["unatt"] == 0)).sum()),
                unattended_wrong_commits_real=int((a["wrong_unatt"] > 0).sum()))
    for cell in K.CELLS:
        c = {}
        for arm in ("C10", "DS"):
            a = real.get((cell, "K0", arm))
            if a is None:
                continue
            t1c = (np.asarray(a["tier"]) == 1) & (np.asarray(a["called"]) > 0)
            conf = np.asarray(a["conf"], float)
            c[f"{arm}_T1_called"] = int(t1c.sum())
            c[f"{arm}_T1_confirmed"] = int((t1c & (conf > 0)).sum())
            c[f"{arm}_confirms_per_100_slots"] = float(100 * conf.sum() / max(1, len(conf)))
        out["cost"][cell] = c
    for key, a in ns.items():
        for g, m in group_masks(a, gle).items():
            if not m.any():
                continue
            b = RP7.mask(a, m)
            out["ns"][key + (g,)] = dict(errp=RP7.ns_sums_by(b, b["person"], 16), emg=RP7.ns_sums_by(b, b["emg"], n_d))
    return out
