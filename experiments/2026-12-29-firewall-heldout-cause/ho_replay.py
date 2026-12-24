"""F7.2.13 replay (prereg 3-5): calibration and test layers with the unchanged F7.2.9 builder, lambda by the
unchanged F7.2.9 CRC fitter (rt_fit.fit_one), traces with the unchanged F7.2.9 sampler (Iwane, reused; C10 reads
no epoch), and the arms A and C10 through the unchanged F7.2.10 wrapper (sn_arms). Our own code, Apache-2.0.

Builder keys (F7.2.9 purposes, this card's masters): calibration items key (v, j), suffix "_cal"; held-out slots
key (v, j); sessions 2-3 slots key (v,) - the same draw for every fold and condition of a replicate. FX2:
calibration key (v,), suffix "_cal" (session 2); test key (v, 9) (session 3).
"""
from __future__ import annotations

import numpy as np

import ho_common as C
import ho_core as H

F = C.F
ARMS = ("A", "C10")


def frame(r: str, kind: str, people: list[int], smoke_people: list[int] | None = None) -> tuple[np.ndarray, list]:
    """Virtual subjects of replicate r: (ErrP person per v, EMG person per v). Flow: pick = ho_pick(r) over people
    44-63, the F7.2.9 pairing rule. Rg: the 16 Rg people in the F6.2.8 split order, by the same rule."""
    errp, emg = F.E.L.pairing(H.MASTERS[r])
    if smoke_people is not None:
        return errp, [smoke_people[v % len(smoke_people)] for v in range(16)]
    if kind == "flow":
        pick = H.pick_of(int(r[1:]))
        return errp, [int(people[int(pick[int(emg[v])])]) for v in range(16)]
    return errp, [int(people[int(emg[v])]) for v in range(16)]


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


def dt_of(job: dict, menu, st: dict) -> dict:
    return F.E.SL.dt_of(job["set"], menu, op_of(st), job["fl"])


def cal_layer(r: str, errp, persons, jobs: dict, menus: dict, st: dict, shape, key_extra: tuple) -> dict:
    """jobs[p] = the calibration subset of person p. Test lists empty."""
    E = F.E
    master = H.MASTERS[r]
    nt, na = shape
    subjects, cal = [], []
    for v in range(16):
        p = persons[v]
        dt = dt_of(jobs[p], menus[p], st)
        for x in E.L.build_subject(dt, master, F.K12.CI, (v,) + key_extra, nt, na, "_cal"):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{p}", test=[]))
    return dict(card="F7.2.9", replicate=r, master=master, condition=F.K12.CONDITION, subjects=subjects, cal=cal,
                fp=[], decoder="fold")


def lam_of(lay: dict, sm, lab, scores) -> dict:
    """G-OP lambda: rt_fit.fit_one on the calibration items (pools as rt_trace writes them); FX1 at alpha / 2."""
    E = F.E
    pools = F.FRP.pools_of(lay, sm, lab, scores)
    full, agg = E.FIT.fit_one(lay, pools, None)
    cal = [x for x in lay["cal"] if x["called"]]
    s = np.array([x["s"] for x in cal]); w = np.array([x["wrong"] for x in cal]); t = np.array([x["tier"] for x in cal])
    fx1 = {tt: float(E.RTC.crc_lambda(s[t == tt], w[t == tt], H.ALPHA_T[tt] / 2)) for tt in (0, 1)}
    n_tier = {f"n_cal_called_T{tt}": int((t == tt).sum()) for tt in range(4)}
    return dict(full=full, pools=pools, fx1=fx1, view=dict(lam0=full["lam0"], lam1=full["lam1"], fx1_lam0=fx1[0],
                                                           fx1_lam1=fx1[1], **n_tier))


def check_layer(lay: dict, shape) -> dict:
    """rt_layer.check_layer IC1-IC3 with the shape as an argument (the F7.2.9 function fixes the clean shape)."""
    MENUS = F.E.L.MENUS
    nt, na = shape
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
                ok3 &= (x["posterior"][a] == max(x["posterior"][:4]) and x["wrong"] == (x["is_rest"] or a != x["intended"])
                        and x["q_intent"] == "good")
                ok3 &= x["tier"] == MENUS[x["tier_int"]][a][1]
            else:
                ok3 &= not x["wrong"] and x["actual"] == -1
    return dict(IC1=bool(ok1), IC2=bool(ok2), IC3=bool(ok3))


def test_layer(cal_lay: dict, persons, jobs: dict, menus: dict, st: dict, shape, key_extra: tuple) -> tuple[dict, dict]:
    E = F.E
    lay = dict(cal_lay, subjects=[dict(s) for s in cal_lay["subjects"]])
    nt, na = shape
    ext = {}
    for sub in lay["subjects"]:
        v = sub["v"]
        p = persons[v]
        dt = dt_of(jobs[p], menus[p], st)
        sub["test"] = E.L.build_subject(dt, lay["master"], F.K12.CI, (v,) + key_extra, nt, na)
        E.SL.attach(sub["test"], dt, v, ext)
    return lay, ext


def replay(cal_lay, lam: dict, persons, jobs, menus, st, shape, key_extra, sm, lab, scores, use_fx1: bool = False,
           test_runs=None) -> dict:
    """Test layer, IC1-IC4, trace checks, G-I (the lambda refit on the full layer and on the layer without its test
    slots equal the G-OP lambda; the trace pools equal the G-OP pools), arms A and C10 under K0 with G-NC / G-SF,
    and the per-person sums of each arm (ho_core.add_sums)."""
    E = F.E
    lay, ext = test_layer(cal_lay, persons, jobs, menus, st, shape, key_extra)
    chk = check_layer(lay, shape)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(test_layer(cal_lay, persons, jobs, menus, st, shape, key_extra)[0])) == h
    if not all(chk.values()):
        raise SystemExit(f"layer check failed: {chk}")
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        raise SystemExit(f"trace check failed: {tchk}")
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    full, _a = E.FIT.fit_one(lay, pools, None)
    strip, _b = E.FIT.fit_one(F.FRP.strip_test(lay), pools, None)
    gi = dict(pools_equal_G_OP=C.jbytes(pools) == C.jbytes(lam["pools"]),
              refit_equal_G_OP=C.jbytes(full) == C.jbytes(lam["full"]),
              refit_without_test_equal=C.jbytes(strip) == C.jbytes(full))
    if not all(gi.values()):
        raise SystemExit(f"G-I failed: {gi}")
    op = dict(full, lam0=lam["fx1"][0], lam1=lam["fx1"][1]) if use_fx1 else full
    ctx = E.EN.load_context(lay, tr, op)
    A, S = E.A, E.S
    cfg = A.CFG["K0"]
    n_slots = sum(len(cx["slots"]) for cx in ctx)
    n_called = sum(sl["called"] for cx in ctx for sl in cx["slots"])
    out = dict(sha=h, checks=chk, trace=tchk, gi=gi, n_slots=n_slots, n_called=n_called, nc={}, sf={}, sums={},
               g_f_test=g_f_layer(lay, jobs, menus, st, test_runs, "test") if test_runs is not None else None)
    for arm in ARMS:
        rows, bad = [], 0
        for cx in ctx:
            recs = A.run(arm, cx, ext, cfg)
            bad += A.sf_check(arm, cx, ext, recs)
            rows += recs
        nc = A.nc_check(rows, n_slots, n_called)
        out["nc"][arm], out["sf"][arm] = bool(nc["pass_"]), int(bad)
        if not nc["pass_"] or bad:
            raise SystemExit(f"G-NC / G-SF failed for {arm}: {nc}, {bad}")
        a = S.to_arrays(rows)
        acc = {}
        H.add_sums(acc, a["emg"], a["tier"], a["wrong_unatt"], a["called"], a["is_rest"], a["committed_right"])
        out["sums"][arm] = acc
    return out


def g_f_layer(lay: dict, jobs: dict, menus: dict, st: dict, runs, part: str) -> bool:
    """G-F on drawn slots: every calibration item (part 'cal') or test slot (part 'test') comes from a trial whose
    run is in `runs` (the trial index goes through the decide_trials row map to the subset rank)."""
    ok = True
    want = H.ranks(runs)
    for sub in lay["subjects"]:
        p = int(sub["emg_person"][1:])
        dt = dt_of(jobs[p], menus[p], st)
        items = [x for x in lay["cal"] if x["j"] == sub["v"]] if part == "cal" else sub["test"]
        for x in items:
            ok &= bool(np.isin(jobs[p]["set"]["rank"][dt["orig"][x["trial"]]], want))
    return bool(ok)


# ---------------------------------------------------------------- C0: the F7.2.12 reproduction (G-R7)

def reproduce_f712(sm, lab, scores, smoke: bool) -> dict:
    """G-R7: the F7.2.12 rule with its masters, code and cached stages (read only): the q0-q4 w2048 layer SHA-256
    equal the F7.2.12 summary values, and C10 T1 = 105 / 807, T0 = 60 / 752 (logged as booleans only)."""
    FC, FRP, E = F.FC, F.FRP, F.E
    gst = C.derived("2026-12-28-firewall-fresh-emg/grab_stack.pkl")
    people = list(F.K12.FLOW_PEOPLE)
    S1 = {p: FC.load(C.F712_OUT / "flow" / f"s1_p{p}.pkl") for p in people}
    S23 = {p: FC.load(C.F712_OUT / "flow" / f"s23_p{p}.pkl") for p in people}
    summ = __import__("json").loads((C.F712_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
    reps = ["q0"] if smoke else list(F.K12.MASTERS)
    layers, eq = {}, {}
    for r in reps:
        lay, _ = FRP.cal_layer(r, "w2048", S1, gst)
        pools = FRP.pools_of(lay, sm, lab, scores)
        full, agg = FRP.lam_fit(lay, pools)
        L_ = FRP.build(r, "w2048", S1, S23, gst, sm, lab, scores, dict(full=full, agg=agg, pools=pools))
        layers[(r, "w2048")] = L_
        eq[r] = L_["sha"] == summ["layers"][f"{r}_w2048"]["layer"]
    out = dict(layers_equal=eq)
    if not smoke:
        real, _g, _s = FRP.run_real(layers, "w2048", False)
        s = E.S.sums(real[("K0", "C10")])
        out["C10_T1_equal"] = bool(int(s["WU1"].sum()) == 105 and int(s["N1"].sum()) == 807)
        out["C10_T0_equal"] = bool(int(s["WU0"].sum()) == 60 and int(s["N0"].sum()) == 752)
        out["C0_counts"] = {f"T{t}": dict(wrong_unatt=int(s[f"WU{t}"].sum()), slots=int(s[f"N{t}"].sum()))
                            for t in (0, 1)}
    out["pass_"] = bool(all(eq.values()) and out.get("C10_T1_equal", True) and out.get("C10_T0_equal", True))
    return out
