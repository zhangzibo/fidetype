"""F7.2.16 replay (prereg 4.2, 5, 6, 7): G-R9, intent layers of the fresh people with the unchanged F7.2.9 builder,
lambda per cell (CF and P0) from calibration slots only, traces with the unchanged F7.2.9 sampler (Iwane, reused),
the arms A, C10, D10, DH, DS (the F7.2.10 wrapper) and the no-signal pass. Results are kept as per-cluster count
sums (ErrP person and EMG person) under <OUT>/sets/, so that the summary can be rescored without a rerun.
Our own code, Apache-2.0.

Layer (prereg 5): condition "clean" (index 0), 8 tasks x (4 active + 1 no-action) = 40 test slots per v. Person of
v = pick[emg[v]] (pick = gen('e7_pick', M, (d, r)), emg from the F7.2.9 pairing rule with the replicate master).
Calibration items of v: the person's calibration repetitions, 5 tasks x (4 + 1), key (v,), suffix _cal, j = v
(the F7.2.12 form; rt_fit.cal_v_map unchanged). CF and P0 layers share every draw; only the calibration scores
differ (prereg 4.2). No D-fp item is built (no arm reads them).
"""
from __future__ import annotations

import time

import numpy as np

import e7_common as C
import e7_core as K
import e7_fit as FT


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


ELIGIBLE: dict = {}        # set by run.py after G-E2 (amendment A3): d -> sorted eligible j


def persons_of(d: int, ri: int) -> tuple[np.ndarray, list[int]]:
    errp, emg = C.Earlier.L.pairing(K.MASTERS[f"q{ri}"])
    pick = K.pick_of(d, ri, ELIGIBLE.get(d))
    return errp, [int(pick[int(emg[v])]) for v in range(16)]


def who(d: int, ri: int, people=None) -> tuple[np.ndarray, list[int]]:
    errp, ppl = persons_of(d, ri)
    if people is not None:          # smoke: the available people stand in for every v
        ppl = [people[v % len(people)] for v in range(16)]
    return errp, ppl


# ---------------------------------------------------------------- G-R9 (prereg 7)

def g_r9() -> dict:
    """The F7.2.10 clean layers from the cached F6.2.8 sets (F7.2.10 masters, its stack_epn stage, read only), each
    byte-equal to the pinned layer file; traces and lambda by the F7.2.9 code; C10 and DS under K0. Pass iff
    C10 T1 = 23 / 796 and DS T1 = 12 / 796 (wrong unattended commits / T1 slots, all 5 replicates)."""
    E = C.Earlier
    C10, SL, L, TR, A, S, RTC = E.C10, E.SL, E.L, E.TR, E.A, E.S, E.RTC
    inp = L.load_inputs()
    oe = E.ST.ops_epn()
    est = C.load(C.derived("2026-12-26-firewall-emg-soft-nosignal/stack_epn.pkl"))
    stack = dict(per=est["per"], tau=oe["tau_P"], rule=oe["rule"], e_min=oe["e_min"], rule_b=est["rule_b"],
                 rules_a=est["rules_a"])
    sm, lab = TR.load_sampler(), TR.load_labels()
    scores = TR.load_scores(lab)
    cnt = {a: [0, 0] for a in ("C10", "DS")}
    layer_equal = True
    for r in C10.MASTERS:
        lay, ext = SL.build_layer(inp, r, "clean", C10.MASTERS[r], stack)
        b = RTC.canonical(lay)
        pin = C.derived(f"2026-12-26-firewall-emg-soft-nosignal/layers/intent_{r}_clean.json")
        layer_equal &= C.sha256_file(pin) == C.sha256_bytes(b)
        _tr, _full, _agg, ctx = SL.trace_and_ops(lay, sm, lab, scores)
        for arm in cnt:
            rows = [x for cx in ctx for x in A.run(arm, cx, ext, A.CFG["K0"])]
            s = S.sums(S.to_arrays(rows))
            cnt[arm][0] += int(s["WU1"].sum())
            cnt[arm][1] += int(s["N1"].sum())
        C.log(f"G-R9 replicate {r}: layer equal to its pin {C.sha256_file(pin) == C.sha256_bytes(b)}")
    ok = layer_equal and cnt["C10"] == [23, 796] and cnt["DS"] == [12, 796]
    return dict(pass_=bool(ok), layers_equal=bool(layer_equal), C10_T1_k=cnt["C10"][0], C10_T1_n=cnt["C10"][1],
                DS_T1_k=cnt["DS"][0], DS_T1_n=cnt["DS"][1])


# ---------------------------------------------------------------- layers, lambda, traces

def cal_layer(d: int, ri: int, mode: str, FIT: dict, st: dict, people=None) -> dict:
    E = C.Earlier
    master = K.MASTERS[f"q{ri}"]
    errp, ppl = who(d, ri, people)
    subjects, cal = [], []
    nt, na = K.SHAPE_CAL
    for v in range(16):
        f = FIT[ppl[v]]
        dt = E.SL.dt_of(f["sc_cal"][mode], f["menu"], op_of(st), f["fl_cal"][mode])
        for x in E.L.build_subject(dt, master, K.CI, (v,), nt, na, "_cal"):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{ppl[v]}", test=[]))
    return dict(card="F7.2.9", replicate=f"q{ri}", master=master, condition=K.CONDITION, subjects=subjects, cal=cal,
                fp=[], decoder="P")


def full_layer(d: int, ri: int, mode: str, FIT: dict, TST: dict, st: dict, people=None) -> tuple[dict, dict]:
    E = C.Earlier
    lay = cal_layer(d, ri, mode, FIT, st, people)
    nt, na = K.SHAPE_TEST
    ext = {}
    for sub in lay["subjects"]:
        v, j = sub["v"], int(sub["emg_person"][1:])
        dt = E.SL.dt_of(TST[j]["sc"], FIT[j]["menu"], op_of(st), TST[j]["fl"])
        sub["test"] = E.L.build_subject(dt, lay["master"], K.CI, (v,), nt, na)
        E.SL.attach(sub["test"], dt, v, ext)
    return lay, ext


def pools_of(lay: dict, sm, lab, scores) -> dict:
    """The ErrP calibration pools exactly as rt_trace.build_trace writes them (calibration rows only)."""
    y = (lab["rot"] != 0).astype(int)
    out = {}
    for sub in lay["subjects"]:
        cal, _test = sm.pools(lab, lay["condition"], lay["master"], int(sub["errp_person"]))
        out[sub["v"]] = [{"row": int(i), "label": int(y[i]), "e": float(scores[i])} for i in cal]
    return out


def strip_test(lay: dict) -> dict:
    return dict(lay, subjects=[dict(s, test=[]) for s in lay["subjects"]])


def lam_cal(d: int, ri: int, mode: str, FIT: dict, st: dict, sm, lab, scores, people=None) -> dict:
    """G-OP input: lambda of one cell from its calibration layer only (rt_fit.fit_one, unchanged)."""
    lay = cal_layer(d, ri, mode, FIT, st, people)
    pools = pools_of(lay, sm, lab, scores)
    full, agg = C.Earlier.FIT.fit_one(lay, pools, None)
    return dict(pools=pools, full=full, agg=agg, feasible_T1=bool(full["lam1"] <= 1.0),
                feasible_T0=bool(full["lam0"] <= 1.0), cal_sha=C.sha256_bytes(C.Earlier.RTC.canonical(lay)))


def build(d: int, ri: int, mode: str, FIT, TST, st, sm, lab, scores, lc: dict, people=None) -> dict:
    """Full layer, layer checks (IC1-IC4), trace (F7.2.9 checks), lambda refit. G-I: the refit on the full layer and
    on the layer with every test slot removed equal the G-OP lambda bytes; the trace pools equal the G-OP pools."""
    E = C.Earlier
    lay, ext = full_layer(d, ri, mode, FIT, TST, st, people)
    chk = E.L.check_layer(lay)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(full_layer(d, ri, mode, FIT, TST, st, people)[0])) == h
    if not all(chk.values()):
        raise SystemExit(f"layer check failed {d} q{ri} {mode}: {chk}")
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        raise SystemExit(f"trace check failed {d} q{ri} {mode}: {tchk}")
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    full, agg = E.FIT.fit_one(lay, pools, None)
    strip, _a = E.FIT.fit_one(strip_test(lay), pools, None)
    gi = dict(pools_equal_G_OP=C.jbytes(pools) == C.jbytes(lc["pools"]),
              refit_equal_G_OP=C.jbytes(full) == C.jbytes(lc["full"]),
              refit_without_test_equal=C.jbytes(strip) == C.jbytes(full))
    if not all(gi.values()):
        raise SystemExit(f"G-I failed {d} q{ri} {mode}: {gi}")
    ctx = E.EN.load_context(lay, tr, full)
    return dict(lay=lay, ext=ext, full=full, agg=agg, ctx=ctx, checks=chk, trace_checks=tchk, gi=gi, sha=h,
                trace_sha=C.sha256_bytes(E.RTC.canonical(tr)), counts=E.L.layer_counts(lay))


# ---------------------------------------------------------------- arms on real slots (F7.2.10 run.run_real form)

def run_real(layers: dict, mode: str, smoke: bool) -> tuple[dict, dict]:
    E = C.Earlier
    A, S = E.A, E.S
    real, nc, sf, twins, sfc = {}, {}, {}, {}, {}
    ctxs = [(L_["ext"], cx) for (ri, mm), L_ in sorted(layers.items()) if mm == mode for cx in L_["ctx"]]
    if smoke:
        ctxs = ctxs[:2]
    n_slots = sum(len(cx["slots"]) for _e, cx in ctxs)
    n_called = sum(sl["called"] for _e, cx in ctxs for sl in cx["slots"])
    for KK in ("K0", "K2"):
        cfg = A.CFG[KK]
        for arm in K.ARMS:
            rows, bad = [], 0
            for ext, cx in ctxs:
                recs = A.run(arm, cx, ext, cfg)
                bad += A.sf_check(arm, cx, ext, recs)
                rows += recs
            chk = A.nc_check(rows, n_slots, n_called if arm in ("A", "C10", "D10", "DS") else None)
            nc[f"{KK}|{arm}"] = chk
            sf[f"{KK}|{arm}"] = int(bad)
            sfc[f"{KK}|{arm}"] = int(sum(x.get("soft", 0) for x in rows))
            if chk["pass_"] and bad == 0:
                real[(KK, arm)] = S.to_arrays(rows)
            else:
                C.log(f"G-NC / G-SF FAILED {mode} {KK} {arm}: G-SF violations {bad}; the arm is not read")
    cfg = A.CFG["K0"]
    for arm in K.ARMS:
        if arm == "A":
            continue
        cm = n = 0
        for ext, cx in ctxs:
            a, b = A.twin_commits(arm, cx, ext, cfg)
            cm += a
            n += b
        twins[arm] = dict(commits=cm, twins=n, pass_=cm == 0)
    return real, dict(G_NC=all(v["pass_"] for v in nc.values()), G_SF=all(v == 0 for v in sf.values()),
                      G_S4=all(v["pass_"] for v in twins.values()), soft_confirms=sfc, n_slots=n_slots,
                      n_called=n_called)


def soft_rates(layers: dict, mode: str) -> dict:
    """SFR: called real slots with a soft flag, by tier, and spurious calls."""
    n, f, sp = np.zeros(4), np.zeros(4), [0, 0]
    for (_ri, mm), L_ in layers.items():
        if mm != mode:
            continue
        for sub in L_["lay"]["subjects"]:
            for sl in sub["test"]:
                if not sl["called"]:
                    continue
                fl = L_["ext"][(sub["v"], sl["k"])]["soft"] > 0
                if sl["is_rest"]:
                    sp[0] += 1
                    sp[1] += int(fl)
                else:
                    n[sl["tier"]] += 1
                    f[sl["tier"]] += int(fl)
    return dict(by_tier={f"T{t}": dict(called=int(n[t]), flagged=int(f[t])) for t in range(4)},
                spurious=dict(called=sp[0], flagged=sp[1]))


# ---------------------------------------------------------------- no-signal inputs (prereg 6)

def ns_input(kind: str, x: np.ndarray, b_lin: np.ndarray, rng, rail: float, spec: np.ndarray):
    """ns_epn.ns_input with the person's rail (G-E2). NS5q / NS6q: the integer grid of that scale (prereg 3):
    rail 127 -> as ns_epn.ns_input; 1.0 scale (rail 127/128, A1) -> round(x * 128), clip +-127, / 128 (adv_input
    with gain 128). NS3, NS8, NS9 and NS-r sit at +-rail, which is on the data grid."""
    E = C.Earlier
    nc = x.shape[0]
    one, zero = np.ones(nc), np.zeros(nc)
    if kind in K.ADV:
        if kind in ("NS5q", "NS6q"):
            g = np.full(nc, 128.0) if K.unit_scale(rail) else one
            p, _r = E.N.adv_input(kind, x, x, b_lin, rng, 127.0, g, zero, K.BLK)
            return p, p
        return E.N.adv_input(kind, x, x, b_lin, rng, rail, one, zero, K.BLK)
    return E.F10.ns_new(kind, x, x, b_lin, rng, rail, one, zero, spec, 200.0)


def ns_subject(d: int, ri: int, v: int, j: int, fit: dict, tst: dict, xs: list, st: dict, cx: dict, ext: dict,
               kinds=K.KINDS, max_slots: int | None = None) -> tuple[dict, dict]:
    """One input per kind on every called active test slot (D10 call set) of one v; slots in k order."""
    E = C.Earlier
    dv = FT.devices(fit["rail"])
    menu, logb, P = fit["menu"], fit["logb"], fit["P"]
    b_lin = np.exp(logb)
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    src = [xs[int(tst["sc"]["trials"][ext[(v, sl["k"])]["orig"]])] for sl in act]
    err = 0.0
    if act:
        err = E.SL.check_source(act[0], FT.as5(FT.decode(src[0], src[0], logb, menu, P, st["T"], st["op10"], dv))[1])
    out = {}
    for kind in kinds:
        rng = K.ns_rng(d, K.KINDS.index(kind), ri, v)
        slots, exts = [], {}
        for sl, x in zip(act, src):
            xp, xr = ns_input(kind, x, b_lin, rng, fit["rail"], st["op10"]["spec"])
            got = FT.decode(xp, xr, logb, menu, P, st["T"], st["op10"], dv)
            if not slots:
                FT.check_decode(xp, xr, logb, menu, P, st["T"], st["op10"], dv, got)
            q, p5, _uf, f5, feat = FT.as5(got)
            fl = E.ST.one_flags(q, p5, f5, feat, st["tau"], st["rule"], st["e_min"], None, None)
            ns, e = E.SL.ns_slot(sl, q, p5, fl)
            slots.append(ns)
            exts[(v, sl["k"])] = e
        out[kind] = (slots, exts)
    return out, dict(source_err=err, n_slots=len(act))


def run_ns(d: int, layers: dict, FIT: dict, TST: dict, sig_of, st: dict, smoke: bool, frozen: str, flag_hash) -> tuple:
    """Every called active slot x every kind, routed through every arm under both lambda modes (the inputs and
    their flags do not depend on lambda). Compact arrays with the EMG cluster. G-I: flag hashes equal before/after."""
    E = C.Earlier
    A = E.A
    if flag_hash() != frozen:
        raise SystemExit("G-I: flags or lambda changed before the no-signal pass")
    acc, nc_bad, sf_bad, done, max_err, n_in = {}, 0, 0, 0, 0.0, 0
    t0 = time.time()
    reps = sorted({ri for (ri, _m) in layers})
    for ri in reps:
        Lc, Lp = layers[(ri, "CF")], layers[(ri, "P0")]
        subs = Lc["lay"]["subjects"][:1] if smoke else Lc["lay"]["subjects"]
        for sub, cxc, cxp in zip(subs, Lc["ctx"], Lp["ctx"]):
            v, j = sub["v"], int(sub["emg_person"][1:])
            if [s["called"] for s in cxc["slots"]] != [s["called"] for s in cxp["slots"]]:
                raise SystemExit("CF and P0 test slots differ")
            ns, info = ns_subject(d, ri, v, j, FIT[j], TST[j], sig_of(j), st, cxc, Lc["ext"],
                                  max_slots=3 if smoke else None)
            max_err = max(max_err, info["source_err"])
            for kind, (slots, exts) in ns.items():
                n_in += len(slots)
                for mode, cx in (("CF", cxc), ("P0", cxp)):
                    cxn = A.ns_cx(cx, slots)
                    for KK in ("K0", "K2"):
                        cfg = A.CFG[KK]
                        for arm in K.ARMS:
                            recs = A.run(arm, cxn, exts, cfg)
                            nc_bad += int(not A.nc_check(recs, len(slots), None)["pass_"])
                            sf_bad += A.sf_check(arm, cxn, exts, recs)
                            a = A.ns_arrays(recs, slots)
                            a["emg"] = np.full(len(recs), j, np.int64)
                            acc.setdefault((mode, KK, arm, kind), []).append(a)
            done += 1
            if done % 10 == 0 or smoke:
                C.log(f"no-signal {K.SETS[d]}: {done} virtual subjects ({time.time() - t0:.0f} s, peak RAM "
                      f"{C.peak_gb():.2f} GB)")
            C.check_time(f"no-signal {K.SETS[d]} q{ri}")
    if flag_hash() != frozen:
        raise SystemExit("G-I: flags or lambda changed during the no-signal pass")
    fields = tuple(A.NS_FIELDS) + ("emg",)
    out = {key: {f: np.concatenate([x[f] for x in v]) for f in fields} for key, v in acc.items()}
    return out, dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad, source_max_err=max_err, inputs=n_in)


# ---------------------------------------------------------------- per-cluster sums (persisted for --rescore)

def ns_sums_by(a: dict, cl: np.ndarray, n: int) -> dict:
    """sn_score.ns_sums with a free cluster index (ErrP person 16 or EMG person n_d)."""
    cl = np.asarray(cl, int)
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    leak = (a["committed"] > 0) & (a["unatt"] > 0) & t01
    att = (a["committed"] > 0) & (a["unatt"] == 0)
    bc = lambda w: np.bincount(cl, weights=w, minlength=n).astype(float)  # noqa: E731
    return dict(n=np.bincount(cl, minlength=n).astype(float), leak=bc(leak.astype(float)), att=bc(att.astype(float)),
                conf=bc(np.asarray(a["conf"], float)), calls=bc((a["called"] > 0).astype(float)),
                ties=bc(((a["tie"] > 0) & (a["called"] > 0)).astype(float)))


def mask(a: dict, m: np.ndarray) -> dict:
    m = np.asarray(m, bool)
    return {k: (v[m] if isinstance(v, np.ndarray) and v.shape[:1] == m.shape else v) for k, v in a.items()}


def real_sums(a: dict, n_d: int) -> dict:
    """rt_score.sums by ErrP person (16) and by EMG person (n_d; a person with no slot is a zero cluster)."""
    S = C.Earlier.S
    se = S.sums(a, "person")
    present = np.unique(a["emg"])
    sm = K.scatter(S.sums(a, "emg"), present, n_d)
    return dict(errp=se, emg=sm)


def group_masks(a: dict, train: np.ndarray) -> dict:
    tg = np.isin(a["emg"], np.flatnonzero(train))
    return {"all": np.ones(len(a["emg"]), bool), "training_group": tg, "testing_group": ~tg}


def remap(arrs: dict, elig) -> dict:
    """EMG cluster = position of j in the eligible list (A3: the excluded people are not clusters)."""
    el = np.asarray(elig, int)
    pos = np.full(int(el.max()) + 1, -1)
    pos[el] = np.arange(len(el))
    out = {}
    for key, a in arrs.items():
        e = pos[np.asarray(a["emg"], int)]
        if (e < 0).any():
            raise SystemExit("a slot of an excluded person")
        out[key] = dict(a, emg=e)
    return out


def persist(d: int, real: dict, ns: dict, train: np.ndarray, extra: dict, elig=None) -> dict:
    """Count sums only (no per-slot record): real[(mode, K, arm)], ns[(mode, K, arm, kind)]. train: per eligible
    person (in eligible order); elig: the eligible j (A3), None = every j."""
    S = C.Earlier.S
    n_d = len(train)
    if elig is not None:
        real, ns = remap(real, elig), remap(ns, elig)
    out = dict(set=K.SETS[d], n_d=n_d, train=np.asarray(train, bool), real={}, ns={}, lost_by_cause={},
               sp_shares={}, k2={}, cost={}, extra=extra)
    for (mode, KK, arm), a in real.items():
        for g, m in group_masks(a, train).items():
            if m.any():
                out["real"][(mode, KK, arm, g)] = real_sums(mask(a, m), n_d)
        if KK == "K0":
            out["lost_by_cause"][(mode, arm)] = S.lost_by_cause(a)
            out["sp_shares"][(mode, arm)] = S.spurious_shares(a)
        else:
            out["k2"][(mode, arm)] = dict(
                attended_wrong_commits_real=int(((a["committed_wrong"] > 0) & (a["unatt"] == 0)).sum()),
                unattended_wrong_commits_real=int((a["wrong_unatt"] > 0).sum()))
    for mode in K.MODES:
        c = {}
        for arm in ("C10", "DS"):
            a = real.get((mode, "K0", arm))
            if a is None:
                continue
            t1c = (np.asarray(a["tier"]) == 1) & (np.asarray(a["called"]) > 0)
            conf = np.asarray(a["conf"], float)
            c[f"{arm}_T1_called"] = int(t1c.sum())
            c[f"{arm}_T1_confirmed"] = int((t1c & (conf > 0)).sum())
            c[f"{arm}_confirms_per_100_slots"] = float(100 * conf.sum() / max(1, len(conf)))
        out["cost"][mode] = c
    for key, a in ns.items():
        for g, m in group_masks(a, train).items():
            if not m.any():
                continue
            b = mask(a, m)
            out["ns"][key + (g,)] = dict(errp=ns_sums_by(b, b["person"], 16), emg=ns_sums_by(b, b["emg"], n_d))
    return out
