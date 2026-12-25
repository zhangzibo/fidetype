"""F7.2.15 replay (prereg 3, 4, 6): calibration and test layers with the unchanged F7.2.9 builder, lambda by the
unchanged F7.2.9 CRC fitter, traces with the unchanged F7.2.9 sampler, the five F7.2.10 arms through the unchanged
F7.2.12 fe_replay.run_real, and the no-signal inputs through the unchanged F7.2.12 fe_flow.ns_subject. Our own
code, Apache-2.0.

Builder keys (this card's masters; amendment A1):
  P0 / R1 items     key (v,), suffix "_cal"   (the same draws for P0 and R1: only the scores differ)
  R2(k) items       key (v, s), suffix "_cal", session s
  test slots        key (v, s), shape (3, 12) per session (the same slots for every candidate)
No-signal draws: gen("rc_ns", M, (kind_index, r, v, s, set_index)).
"""
from __future__ import annotations

import numpy as np

import rc_common as C
import rc_core as H

F = C.F
SETS = ("A", "B", "Rg")


def frame(r: str, people: list[int]) -> tuple[np.ndarray, list[int]]:
    errp, emg = F.E.L.pairing(H.MASTERS[r])
    return errp, H.persons_of(emg, people)


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


def dt_of(job: dict, menu, st: dict) -> dict:
    return F.E.SL.dt_of(job["set"], menu, op_of(st), job["fl"])


def cal_layer(r: str, errp, persons, jobs: dict, menus: dict, st: dict, shape, key_extra: tuple) -> dict:
    E, K12 = F.E, F.K12
    master = H.MASTERS[r]
    nt, na = shape
    subjects, cal = [], []
    for v in range(16):
        p = persons[v]
        dt = dt_of(jobs[p], menus[p], st)
        for x in E.L.build_subject(dt, master, K12.CI, (v,) + key_extra, nt, na, "_cal"):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{p}", test=[]))
    return dict(card="F7.2.9", replicate=r, master=master, condition=K12.CONDITION, subjects=subjects, cal=cal,
                fp=[], decoder="P_w")


def g_f_cal(lay: dict, jobs: dict, menus: dict, st: dict, runs, sess_blk: int) -> bool:
    """G-F on calibration layers (pre-run review S1): the F7.2.13 g_f_layer run check (every item from a run in
    `runs`) plus a session check (every item from session block `sess_blk`: 0 = session 1, s - 1 = session s)."""
    ok = F.HR.g_f_layer(lay, jobs, menus, st, runs, "cal")
    for sub in lay["subjects"]:
        p = int(sub["emg_person"][1:])
        dt = dt_of(jobs[p], menus[p], st)
        for x in (y for y in lay["cal"] if y["j"] == sub["v"]):
            ok &= bool(jobs[p]["set"]["blk"][dt["orig"][x["trial"]]] == sess_blk)
    return bool(ok)


def lam_of(lay: dict, sm, lab, scores) -> dict:
    """rt_fit.fit_one on the calibration items (pools as rt_trace writes them)."""
    pools = F.FRP.pools_of(lay, sm, lab, scores)
    full, agg = F.E.FIT.fit_one(lay, pools, None)
    cal = [x for x in lay["cal"] if x["called"]]
    t = np.array([x["tier"] for x in cal])
    return dict(full=full, pools=pools, view=dict(lam0=full["lam0"], lam1=full["lam1"],
                                                  n_cal_called_T0=int((t == 0).sum()), n_cal_called_T1=int((t == 1).sum()),
                                                  feasible_T1=bool(full["lam1"] <= 1.0)))


def test_layer(cal_lay: dict, persons, jobs: dict, menus: dict, st: dict, s: int) -> tuple[dict, dict]:
    E = F.E
    lay = dict(cal_lay, subjects=[dict(x) for x in cal_lay["subjects"]])
    nt, na = H.SHAPE_TEST_SESSION
    ext = {}
    for sub in lay["subjects"]:
        v = sub["v"]
        p = persons[v]
        dt = dt_of(jobs[p], menus[p], st)
        sub["test"] = E.L.build_subject(dt, lay["master"], F.K12.CI, (v, s), nt, na)
        E.SL.attach(sub["test"], dt, v, ext)
        for sl in sub["test"]:
            sl["sess"] = s
    return lay, ext


def build(cal_lay, lam: dict, persons, jobs, menus, st, s: int, sm, lab, scores, op_over: dict | None = None) -> dict:
    """Test layer, IC1-IC4, trace checks, G-I, contexts. op_over: the R3 lambda (G-I still checks the fitted one)."""
    E, HR = F.E, F.HR
    lay, ext = test_layer(cal_lay, persons, jobs, menus, st, s)
    chk = HR.check_layer(lay, H.SHAPE_TEST_SESSION)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(test_layer(cal_lay, persons, jobs, menus, st, s)[0])) == h
    if not all(chk.values()):
        raise SystemExit(f"layer check failed: {chk}")
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        raise SystemExit(f"trace check failed: {tchk}")
    pools = {x["v"]: x["calibration_pool"] for x in tr["subjects"]}
    full, _a = E.FIT.fit_one(lay, pools, None)
    strip, _b = E.FIT.fit_one(F.FRP.strip_test(lay), pools, None)
    gi = dict(pools_equal_G_OP=C.jbytes(pools) == C.jbytes(lam["pools"]),
              refit_equal_G_OP=C.jbytes(full) == C.jbytes(lam["full"]),
              refit_without_test_equal=C.jbytes(strip) == C.jbytes(full))
    if not all(gi.values()):
        raise SystemExit(f"G-I failed: {gi}")
    op = op_over if op_over is not None else full
    ctx = E.EN.load_context(lay, tr, op)
    gf = F.HR.g_f_layer(dict(lay, subjects=[dict(x, emg_person=x["emg_person"]) for x in lay["subjects"]]),
                        jobs, menus, st, H.TEST_RUNS, "test")
    return dict(lay=lay, ext=ext, ctx=ctx, sha=h, checks=chk, gi=gi, g_f_test=gf, lam1=float(op["lam1"]))


def arms(cells: dict) -> tuple[dict, dict]:
    """cells[(r, s)] = build() output. The F7.2.12 run_real on them (A, C10, D10, DH, DS; K0, K2; G-NC, G-SF, G-S4)."""
    layers = {(f"{r}s{s}", "w2048"): L_ for (r, s), L_ in cells.items()}
    real, gates, _sess = F.FRP.run_real(layers, "w2048", False)
    ok = (all(v["pass_"] for v in gates["G_NC"].values()) and not any(gates["G_SF"].values())
          and all(v["pass_"] for v in gates["G_S4"].values()))
    return real, dict(G_NC_SF_S4=bool(ok), n_slots=gates["n_slots"])


def ns_inputs(zf, base_fn, p: int, s1: dict, te_job: dict, st: dict, cx: dict, ext: dict, ri: int, s: int, si: int,
              max_slots: int | None = None) -> tuple[dict, dict]:
    """fe_flow.ns_subject on the test slots of one v and session (the D10 call set is the same for every candidate:
    the decoder and the slots do not depend on lambda)."""
    V = F.FC.Variant(F.K12.WRIST, "2048")
    rng_of = lambda ki: H.gen("rc_ns", H.M, (ki, ri, cx["v"], s, si))  # noqa: E731
    return F.FL.ns_subject(zf, p, s1, te_job["set"], st, V, "w2048", cx, ext, rng_of, F.K12.KINDS, max_slots, base_fn)


def ns_route(ns: dict, cx: dict, p: int, acc: dict) -> dict:
    """Every no-signal input of one v through every arm (K0, K2) with this candidate's context."""
    A = F.E.A
    bad = dict(nc=0, sf=0)
    for kind, (slots, exts) in ns.items():
        cxn = A.ns_cx(cx, slots)
        for KK in ("K0", "K2"):
            cfg = A.CFG[KK]
            for arm in F.K12.ARMS:
                recs = A.run(arm, cxn, exts, cfg)
                bad["nc"] += int(not A.nc_check(recs, len(slots), None)["pass_"])
                bad["sf"] += A.sf_check(arm, cxn, exts, recs)
                a = A.ns_arrays(recs, slots)
                a["emg"] = np.full(len(recs), p, np.int64)
                acc.setdefault((KK, arm, kind), []).append(a)
    return bad


def ns_join(acc: dict) -> dict:
    fields = tuple(F.E.A.NS_FIELDS) + ("emg",)
    return {key: {f: np.concatenate([x[f] for x in v]) for f in fields} for key, v in acc.items()}
