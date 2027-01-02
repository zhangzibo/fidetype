"""F7.2.21 replay (prereg 5, 6, 7): layers of the training-group people with the unchanged F7.2.9 builder and this
card's masters, picks and slot plan (15 x 5), lambda per cell (CF) from the F7.2.16 calibration slots, traces with
the unchanged F7.2.9 sampler (Iwane, reused), the arms A, C10, D10, DH, DS (pooled soft flag) and DS_PF, DS_G1,
DS_R3 (sn_arms DSa with the rule's flag in soft_a), G-SUB, the no-signal pass, and per-cluster count sums.
Our own code, Apache-2.0.

The layer does not depend on the soft rule: every rule shares the slots, traces, lambda and draws. Only the
per-slot extension (soft_a) differs, so one layer serves all arms (paired).
"""
from __future__ import annotations

import time

import numpy as np

import pfl_common as C
import pfl_core as P

SOFT_RULES = ("PF", "G1", "R3")


def X():
    return C.X


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


def persons_of(d: int, ri: int, eligible, people=None) -> tuple[np.ndarray, list[int]]:
    errp, emg = X().E.L.pairing(P.MASTERS[f"q{ri}"])
    if people is not None:                       # smoke: the available people stand in for every v
        return errp, [people[v % len(people)] for v in range(16)]
    pick = P.pick_of(d, ri, eligible)
    return errp, [int(pick[int(emg[v])]) for v in range(16)]


def check_layer(lay: dict) -> dict:
    """rt_layer.check_layer (IC1-IC3) with this card's shape (15, 60)."""
    MENUS = X().E.L.MENUS
    nt, na = P.SHAPE_TEST
    ok1 = ok2 = ok3 = True
    for sub in lay["subjects"]:
        t = sub["test"]
        ok1 &= len(t) == 5 * nt and sum(not x["is_rest"] for x in t) == na
        ok1 &= all(sum((not x["is_rest"]) and x["tier_int"] == tt for x in t) == na // 4 for tt in range(4))
        trials = [x["trial"] for x in t]
        ok2 &= len(set(trials)) == len(trials)
        for x in t:
            if x["called"]:
                a = x["actual"]
                ok3 &= x["posterior"][a] == max(x["posterior"][:4]) and \
                    x["wrong"] == (x["is_rest"] or a != x["intended"]) and x["q_intent"] == "good"
                ok3 &= x["tier"] == MENUS[x["tier_int"]][a][1]
            else:
                ok3 &= not x["wrong"] and x["actual"] == -1
    return dict(IC1=bool(ok1), IC2=bool(ok2), IC3=bool(ok3))


def cal_layer(d: int, ri: int, FIT: dict, st: dict, eligible, people=None) -> dict:
    E = X().E
    master = P.MASTERS[f"q{ri}"]
    errp, ppl = persons_of(d, ri, eligible, people)
    subjects, cal = [], []
    nt, na = P.SHAPE_CAL
    for v in range(16):
        f = FIT[ppl[v]]
        dt = E.SL.dt_of(f["sc_cal"][P.MODE], f["menu"], op_of(st), f["fl_cal"][P.MODE])
        for x in E.L.build_subject(dt, master, P.CI, (v,), nt, na, "_cal"):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{ppl[v]}", test=[]))
    return dict(card="F7.2.9", replicate=f"q{ri}", master=master, condition=P.CONDITION, subjects=subjects, cal=cal,
                fp=[], decoder="P")


def full_layer(d: int, ri: int, FIT: dict, TST: dict, st: dict, eligible, people=None) -> tuple[dict, dict]:
    """The layer and one slot extension per rule: ext['pooled'] (soft = pooled) and ext[r] (soft_a = rule r)."""
    E = X().E
    lay = cal_layer(d, ri, FIT, st, eligible, people)
    nt, na = P.SHAPE_TEST
    ext = {r: {} for r in ("pooled",) + SOFT_RULES}
    for sub in lay["subjects"]:
        v, j = sub["v"], int(sub["emg_person"][1:])
        dts = {r: E.SL.dt_of(TST[j]["sc"], FIT[j]["menu"], op_of(st), TST[j]["fls"][r]) for r in SOFT_RULES}
        sub["test"] = E.L.build_subject(dts["PF"], lay["master"], P.CI, (v,), nt, na)
        E.SL.attach(sub["test"], dts["PF"], v, ext["pooled"])
        for r in SOFT_RULES:
            E.SL.attach(sub["test"], dts[r], v, ext[r])
    return lay, ext


def lam_cal(d: int, ri: int, FIT: dict, st: dict, sm, lab, scores, eligible, people=None) -> dict:
    E = X().E
    lay = cal_layer(d, ri, FIT, st, eligible, people)
    pools = X().RP.pools_of(lay, sm, lab, scores)
    full, agg = E.FIT.fit_one(lay, pools, None)
    return dict(pools=pools, full=full, agg=agg, feasible_T1=bool(full["lam1"] <= 1.0),
                feasible_T0=bool(full["lam0"] <= 1.0), cal_sha=C.sha256_bytes(E.RTC.canonical(lay)))


def build(d: int, ri: int, FIT, TST, st, sm, lab, scores, lc: dict, eligible, people=None) -> dict:
    """Layer checks (IC1-IC4), trace (F7.2.9 checks), lambda refit; G-I as F7.2.16."""
    E = X().E
    lay, ext = full_layer(d, ri, FIT, TST, st, eligible, people)
    chk = check_layer(lay)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(full_layer(d, ri, FIT, TST, st, eligible, people)[0])) == h
    if not all(chk.values()):
        raise SystemExit(f"layer check failed {d} q{ri}: {chk}")
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        raise SystemExit(f"trace check failed {d} q{ri}: {tchk}")
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    full, agg = E.FIT.fit_one(lay, pools, None)
    strip, _a = E.FIT.fit_one(X().RP.strip_test(lay), pools, None)
    gi = dict(pools_equal_G_OP=C.X.C7.jbytes(pools) == C.X.C7.jbytes(lc["pools"]),
              refit_equal_G_OP=C.X.C7.jbytes(full) == C.X.C7.jbytes(lc["full"]),
              refit_without_test_equal=C.X.C7.jbytes(strip) == C.X.C7.jbytes(full))
    if not all(gi.values()):
        raise SystemExit(f"G-I failed {d} q{ri}: {gi}")
    ctx = E.EN.load_context(lay, tr, full)
    short = sum(s and not sl["is_rest"] for cx in ctx for s, sl in zip(cx["short"]["error"], cx["slots"]))
    return dict(lay=lay, ext=ext, full=full, agg=agg, ctx=ctx, checks=chk, trace_checks=tchk, gi=gi, sha=h,
                short_error_reserve_active=int(short), short_reserves=tr["short_reserves"])


# ---------------------------------------------------------------- arms on real slots (K0)

def run_arm(arm: str, cx: dict, ext: dict, cfg):
    A = X().E.A
    if arm in P.EXTRA:
        return A.run("DSa", cx, ext[P.EXTRA[arm]], cfg)
    return A.run(arm, cx, ext["pooled"], cfg)


def sf_of(arm: str, cx: dict, ext: dict, recs) -> int:
    A = X().E.A
    if arm in P.EXTRA:
        return A.sf_check("DSa", cx, ext[P.EXTRA[arm]], recs)
    return A.sf_check(arm, cx, ext["pooled"], recs)


def sub_ext(ext: dict) -> int:
    """G-SUB on the slot extensions: PF soft_a != none and pooled soft == none."""
    return sum(int(e["soft_a"] != 0 and ext["pooled"][key]["soft"] == 0) for key, e in ext["PF"].items())


def run_real(layers: dict, smoke: bool) -> tuple[dict, dict]:
    E = X().E
    A, S = E.A, E.S
    cfg = A.CFG["K0"]
    real, nc, sf, twins, sfc = {}, {}, {}, {}, {}
    ctxs = [(L_["ext"], cx) for _ri, L_ in sorted(layers.items()) for cx in L_["ctx"]]
    if smoke:
        ctxs = ctxs[:2]
    n_slots = sum(len(cx["slots"]) for _e, cx in ctxs)
    n_called = sum(sl["called"] for _e, cx in ctxs for sl in cx["slots"])
    for arm in P.ARMS:
        rows, bad = [], 0
        for ext, cx in ctxs:
            recs = run_arm(arm, cx, ext, cfg)
            bad += sf_of(arm, cx, ext, recs)
            rows += recs
        chk = A.nc_check(rows, n_slots, n_called if arm in ("A", "C10", "D10", "DS") else None)
        nc[arm], sf[arm] = chk, int(bad)
        sfc[arm] = int(sum(x.get("soft", 0) for x in rows))
        if chk["pass_"] and bad == 0:
            real[arm] = S.to_arrays(rows)
        else:
            C.log(f"G-NC / G-SF FAILED {arm}: G-SF violations {bad}; the arm is not read")
    for arm in P.ARMS:
        if arm == "A":
            continue
        cm = n = 0
        for ext, cx in ctxs:
            if arm in P.EXTRA:
                a, b = A.twin_commits("DSa", cx, ext[P.EXTRA[arm]], cfg)
            else:
                a, b = A.twin_commits(arm, cx, ext["pooled"], cfg)
            cm += a
            n += b
        twins[arm] = dict(commits=cm, twins=n, pass_=cm == 0)
    gsub = sum(sub_ext(L_["ext"]) for L_ in layers.values())
    return real, dict(G_NC=all(v["pass_"] for v in nc.values()), G_SF=all(v == 0 for v in sf.values()),
                      G_S4=all(v["pass_"] for v in twins.values()), soft_confirms=sfc, n_slots=n_slots,
                      n_called=n_called, G_SUB_violations=int(gsub))


def soft_rates(layers: dict) -> dict:
    """SFR per rule: called real slots with a soft flag, by tier, and spurious calls."""
    out = {}
    for r in ("pooled",) + SOFT_RULES:
        key = "soft" if r == "pooled" else "soft_a"
        n, f, sp = np.zeros(4), np.zeros(4), [0, 0]
        for _ri, L_ in layers.items():
            for sub in L_["lay"]["subjects"]:
                for sl in sub["test"]:
                    if not sl["called"]:
                        continue
                    fl = L_["ext"][r][(sub["v"], sl["k"])][key] > 0
                    if sl["is_rest"]:
                        sp[0] += 1
                        sp[1] += int(fl)
                    else:
                        n[sl["tier"]] += 1
                        f[sl["tier"]] += int(fl)
        out[f"soft_{r}"] = dict(by_tier={f"T{t}": dict(called=int(n[t]), flagged=int(f[t])) for t in range(4)},
                      spurious=dict(called=sp[0], flagged=sp[1]))
    return out


# ---------------------------------------------------------------- no-signal inputs (prereg 6)

def ns_subject(d: int, ri: int, v: int, fit: dict, tst: dict, xs: list, st: dict, rules: dict, cx: dict, ext: dict,
               max_slots: int | None = None) -> tuple[dict, dict]:
    """One input per kind on every called active test slot (D10 call set) of one v; one decode per input, the
    flags of every rule; returns per kind (slots, {rule: ext}) and the G-SUB count."""
    x = X()
    E, FT, RP, K7 = x.E, x.FT, x.RP, x.K7
    dv = FT.devices(fit["rail"])
    menu, logb, Pm = fit["menu"], fit["logb"], fit["P"]
    b_lin = np.exp(logb)
    act = [sl for sl in cx["slots"] if sl["called"] and not sl["is_rest"]]
    if max_slots is not None:
        act = act[:max_slots]
    src = [xs[int(tst["sc"]["trials"][ext["pooled"][(v, sl["k"])]["orig"]])] for sl in act]
    err = 0.0
    if act:
        err = E.SL.check_source(act[0], FT.as5(FT.decode(src[0], src[0], logb, menu, Pm, st["T"], st["op10"], dv))[1])
    out, gsub = {}, 0
    for kind in K7.KINDS:
        rng = P.gen("pfl_ns", P.M, (d, K7.KINDS.index(kind), ri, v))
        slots, exts = [], {r: {} for r in ("pooled",) + SOFT_RULES}
        for sl, a in zip(act, src):
            xp, xr = RP.ns_input(kind, a, b_lin, rng, fit["rail"], st["op10"]["spec"])
            got = FT.decode(xp, xr, logb, menu, Pm, st["T"], st["op10"], dv)
            if not slots:
                FT.check_decode(xp, xr, logb, menu, Pm, st["T"], st["op10"], dv, got)
            q, p5, _uf, f5, feat = FT.as5(got)
            ns = e0 = None
            for r in SOFT_RULES:
                fl = E.ST.one_flags(q, p5, f5, feat, st["tau"], rules["pooled"], st["e_min"], None, rules[r])
                ns, e = E.SL.ns_slot(sl, q, p5, fl)
                exts[r][(v, sl["k"])] = e
                e0 = e
            exts["pooled"][(v, sl["k"])] = e0
            gsub += int(exts["PF"][(v, sl["k"])]["soft_a"] != 0 and e0["soft"] == 0)
            slots.append(ns)
        out[kind] = (slots, exts)
    return out, dict(source_err=err, n_slots=len(act), G_SUB_violations=gsub)


def run_ns(d: int, layers: dict, FIT: dict, TST: dict, sig_of, st: dict, RULES: dict, smoke: bool, frozen: str,
           flag_hash) -> tuple:
    E = X().E
    A = E.A
    cfg = A.CFG["K0"]
    if flag_hash() != frozen:
        raise SystemExit("G-I: rules or lambda changed before the no-signal pass")
    acc, nc_bad, sf_bad, done, max_err, n_in, gsub, a1x = {}, 0, 0, 0, 0.0, 0, 0, {}
    t0 = time.time()
    for ri in sorted(layers):
        L_ = layers[ri]
        subs = L_["lay"]["subjects"][:1] if smoke else L_["lay"]["subjects"]
        for sub, cx in zip(subs, L_["ctx"]):
            v, j = sub["v"], int(sub["emg_person"][1:])
            ns, info = ns_subject(d, ri, v, FIT[j], TST[j], sig_of(j), st, RULES[j], cx, L_["ext"],
                                  max_slots=None)
            max_err = max(max_err, info["source_err"])
            gsub += info["G_SUB_violations"]
            pos = {k: i for i, k in enumerate(sorted(sl["k"] for sl in cx["slots"]))}
            for kind, (slots, exts) in ns.items():
                n_in += len(slots)
                cxn = A.ns_cx(cx, slots)
                nr = np.array([cx["e"]["error"][pos[s["k"]]] is None for s in slots], np.int16)
                for arm in P.ARMS:
                    recs = run_arm(arm, cxn, exts, cfg)
                    nc_bad += int(not A.nc_check(recs, len(slots), None)["pass_"])
                    sf_bad += sf_of(arm, cxn, exts, recs)
                    a = A.ns_arrays(recs, slots)
                    a["emg"] = np.full(len(recs), j, np.int64)
                    a["noreserve"] = nr
                    P.a1_check(a)
                    if kind in X().K7.TIER_A:
                        a1x[arm] = a1x.get(arm, 0) + int(P.a1_masks(a)["extra"].sum())
                    acc.setdefault((arm, kind), []).append(a)
            done += 1
            if done % 10 == 0 or smoke:
                C.log(f"no-signal {P.SETS[d]}: {done} virtual subjects, {n_in} inputs ({time.time() - t0:.1f} s, peak RAM "
                      f"{C.peak_gb():.2f} GB)")
            C.check_time(f"no-signal {P.SETS[d]} q{ri}")
    if flag_hash() != frozen:
        raise SystemExit("G-I: rules or lambda changed during the no-signal pass")
    fields = tuple(A.NS_FIELDS) + ("emg", "noreserve")
    out = {key: {f: np.concatenate([x[f] for x in v]) for f in fields} for key, v in acc.items()}
    return out, dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad, source_max_err=max_err, inputs=n_in,
                     G_SUB_violations=gsub, a1_extra_tier_A=a1x)


# ---------------------------------------------------------------- per-cluster sums (persisted for --rescore)

def persist(d: int, real: dict, ns: dict, elig, extra: dict) -> dict:
    """Count sums only: real[arm] by ErrP person and EMG cluster (= position in the eligible list), ns[(arm, kind)];
    plus the per-cluster battery and count vectors in `extra` (kept local, scored to aggregates)."""
    RP = X().RP
    S = X().E.S
    n_d = len(elig)
    real = RP.remap({(a,): v for a, v in real.items()}, elig)
    ns = RP.remap(ns, elig)
    out = dict(set=P.SETS[d], n_d=n_d, real={}, ns={}, lost_by_cause={}, sp_shares={}, extra=extra)
    for (arm,), a in real.items():
        out["real"][arm] = RP.real_sums(a, n_d)
        out["lost_by_cause"][arm] = S.lost_by_cause(a)
        out["sp_shares"][arm] = S.spurious_shares(a)
    for key, a in ns.items():
        out["ns"][key] = dict(errp=P.ns_sums(a, a["person"], 16), emg=P.ns_sums(a, a["emg"], n_d))   # A1
    return out
