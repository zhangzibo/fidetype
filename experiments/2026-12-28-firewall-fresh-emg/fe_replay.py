"""F7.2.12 replay (prereg 4-6): intent layers of the fresh people with the unchanged F7.2.9 builder, traces with the
unchanged F7.2.9 sampler (Iwane, reused), operating points from calibration slots only, the arms A, C10, D10, DH,
DS (the F7.2.10 wrapper), and the no-signal pass. Our own code, Apache-2.0.

Layer (prereg 4): condition "clean" (index 0), 8 tasks x (4 active + 1 no-action) = 40 test slots per v. v takes
the Flow person 44 + pick[emg[v]] (pick = gen('fe_pick', M, (r,)), emg from the F7.2.9 pairing rule). The
calibration items of v are the person's session 1 runs 3-7 (5 tasks x (4 + 1); key (v,), suffix _cal, j = v).
The F7.2.9 fitter maps cal item j to an ErrP calibration pool by its clean rule (rt_fit.cal_v_map); it is used
unchanged. No D-fp items are built (no arm reads them).
"""
from __future__ import annotations

import time
import zipfile

import numpy as np

import fe_common as C
import fe_core as K
import fe_flow as FL

SHAPE_TEST = (8, 32)
SHAPE_CAL = (5, 20)


def persons_of(r: str) -> tuple[np.ndarray, list[int]]:
    E = C.Earlier
    errp, emg = E.L.pairing(K.MASTERS[r])
    pick = K.pick_of(int(r[1:]))
    return errp, [int(K.FLOW_PEOPLE[int(pick[int(emg[v])])]) for v in range(16)]


def op_of(st: dict) -> dict:
    return dict(T=st["T"], tau=st["tau"])


def cal_layer(r: str, k: str, S1: dict, gst: dict, people=None) -> tuple[dict, dict]:
    """Layer with the calibration items only (test lists empty): the input of the lambda fit at G-OP."""
    E = C.Earlier
    st = FL.stack_of(gst, k)
    master = K.MASTERS[r]
    errp, ppl = persons_of(r)
    subjects, cal = [], []
    nt, na = SHAPE_CAL
    for v in range(16):
        p = ppl[v] if people is None else people[v % len(people)]
        d = S1[p]["rates"][k]
        dt = E.SL.dt_of(d["cal"], S1[p]["menu"], op_of(st), d["fl_cal"])
        for x in E.L.build_subject(dt, master, K.CI, (v,), nt, na, "_cal"):
            x["j"] = v
            cal.append(x)
        subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{p}", test=[]))
    return dict(card="F7.2.9", replicate=r, master=master, condition=K.CONDITION, subjects=subjects, cal=cal, fp=[],
                decoder="P_w"), {}


def full_layer(r: str, k: str, S1: dict, S23: dict, gst: dict, people=None) -> tuple[dict, dict]:
    E = C.Earlier
    lay, _ = cal_layer(r, k, S1, gst, people)
    st = FL.stack_of(gst, k)
    master = K.MASTERS[r]
    nt, na = SHAPE_TEST
    ext = {}
    for sub in lay["subjects"]:
        v = sub["v"]
        p = int(sub["emg_person"][1:])
        d = S23[p]["rates"][k]
        dt = E.SL.dt_of(d["test"], S1[p]["menu"], op_of(st), d["fl"])
        sub["test"] = E.L.build_subject(dt, master, K.CI, (v,), nt, na)
        E.SL.attach(sub["test"], dt, v, ext)
        for sl in sub["test"]:
            sl["sess"] = int(d["test"]["blk"][ext[(v, sl["k"])]["orig"]]) + 1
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


def lam_fit(lay: dict, pools: dict) -> tuple[dict, dict]:
    """rt_fit.fit_one, unchanged; it reads lay['cal'], lay['fp'] and the pools only."""
    return C.Earlier.FIT.fit_one(lay, pools, None)


def build(r: str, k: str, S1, S23, gst, sm, lab, scores, lam_cal: dict, people=None) -> dict:
    """Full layer, layer checks (IC1-IC4), trace (F7.2.9 checks), lambda refit; G-I: the refit on the full layer
    and on the layer with every test slot removed equal the G-OP lambda bytes; the trace pools equal the G-OP pools."""
    E = C.Earlier
    lay, ext = full_layer(r, k, S1, S23, gst, people)
    chk = E.L.check_layer(lay)
    h = C.sha256_bytes(E.RTC.canonical(lay))
    chk["IC4"] = C.sha256_bytes(E.RTC.canonical(full_layer(r, k, S1, S23, gst, people)[0])) == h
    if not all(chk.values()):
        raise SystemExit(f"layer check failed {r} {k}: {chk}")
    tr = E.TR.build_mem(sm, lab, scores, lay)
    tchk = E.TR.check_trace(tr, lab, lay)
    if not all(v for v in tchk.values() if isinstance(v, bool)):
        raise SystemExit(f"trace check failed {r} {k}: {tchk}")
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    full, agg = lam_fit(lay, pools)
    strip, _a = lam_fit(strip_test(lay), pools)
    gi = dict(pools_equal_G_OP=C.jbytes(pools) == C.jbytes(lam_cal["pools"]),
              refit_equal_G_OP=C.jbytes(full) == C.jbytes(lam_cal["full"]),
              refit_without_test_equal=C.jbytes(strip) == C.jbytes(full))
    if not all(gi.values()):
        raise SystemExit(f"G-I failed {r} {k}: {gi}")
    ctx = E.EN.load_context(lay, tr, full)
    return dict(lay=lay, ext=ext, full=full, agg=agg, ctx=ctx, checks=chk, trace_checks=tchk, gi=gi, sha=h,
                trace_sha=C.sha256_bytes(E.RTC.canonical(tr)))


# ---------------------------------------------------------------- arms on real slots (F7.2.10 run.run_real form)

def sess_of(ctxs) -> np.ndarray:
    return np.array([sl["sess"] for _e, cx in ctxs for sl in cx["slots"]], np.int8)


def run_real(layers: dict, k: str, smoke: bool) -> tuple[dict, dict, np.ndarray]:
    E = C.Earlier
    A, S = E.A, E.S
    real, nc, sf, twins, sfc = {}, {}, {}, {}, {}
    ctxs = [(L_["ext"], cx) for (r, kk), L_ in sorted(layers.items()) if kk == k for cx in L_["ctx"]]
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
                C.log(f"G-NC / G-SF FAILED {k} {KK} {arm}: {chk}, G-SF violations {bad}; the arm is not read")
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
    return real, dict(G_NC=nc, G_SF=sf, G_S4=twins, soft_confirms=sfc, n_slots=n_slots), sess_of(ctxs)


def soft_rates(layers: dict, k: str, key: str = "soft") -> dict:
    """SFR: share of called real slots with a soft flag, by tier (and spurious calls). key soft_a: DSa floors."""
    n, f, sp = np.zeros(4), np.zeros(4), [0, 0]
    for (r, kk), L_ in layers.items():
        if kk != k:
            continue
        for sub in L_["lay"]["subjects"]:
            for sl in sub["test"]:
                if not sl["called"]:
                    continue
                fl = L_["ext"][(sub["v"], sl["k"])][key] > 0
                if sl["is_rest"]:
                    sp[0] += 1
                    sp[1] += int(fl)
                else:
                    n[sl["tier"]] += 1
                    f[sl["tier"]] += int(fl)
    return dict(by_tier={str(t): dict(called=int(n[t]), flagged=int(f[t])) for t in range(4)},
                spurious=dict(called=sp[0], flagged=sp[1]), active_called=int(n.sum()), active_flagged=int(f.sum()))


# ---------------------------------------------------------------- no-signal pass (prereg 5)

def ns_rng(k: str, ri: int, v: int):
    """2,048 Hz: gen('fe_ns', M, (kind_index, r, v)); rate rows: gen('fe_ns_rate', M, (rate_index, kind_index,
    r, v)) with rate_index 1 (512 Hz) and 2 (204.8 Hz)."""
    rate_i = list(K.RATES).index(k[1:])
    if rate_i == 0:
        return lambda ki: K.gen("fe_ns", K.M, (ki, ri, v))
    return lambda ki: K.gen("fe_ns_rate", K.M, (rate_i, ki, ri, v))


def run_ns(layers: dict, k: str, S1, S23, gst, smoke: bool, frozen: dict, flag_hash) -> tuple[dict, dict]:
    """Every called active slot x every kind, routed through every arm; compact arrays (with the EMG person and the
    session) only. frozen: the flag hashes taken before the pass; equal before and after (G-I)."""
    E = C.Earlier
    A = E.A
    if flag_hash() != frozen:
        raise SystemExit("G-I: flags or floors changed before the no-signal pass")
    zf = zipfile.ZipFile(C.FLOW_ZIP if not C._STATE.get("standin") else C.EARLIER_GRAB_ZIP())
    base_fn = K.grab_base if C._STATE.get("standin") else K.flow_base
    st = FL.stack_of(gst, k)
    V = C.Variant(K.WRIST, k[1:])
    acc = {}
    nc_bad = sf_bad = 0
    t0 = time.time()
    kinds = K.KINDS
    done, max_err = 0, 0.0
    for (r, kk), L_ in sorted(layers.items()):
        if kk != k:
            continue
        ri = int(r[1:])
        subs = L_["lay"]["subjects"][:1] if smoke else L_["lay"]["subjects"]
        for sub, cx in zip(subs, L_["ctx"]):
            p = int(sub["emg_person"][1:])
            key = C.out_dir() / "ns" / f"{k}_{r}_{sub['v']}.pkl"
            if key.exists() and not smoke:
                ns, info = C.load(key)
            else:
                ns, info = FL.ns_subject(zf, p, S1[p], S23[p]["rates"][k]["test"], st, V, k, cx, L_["ext"],
                                         ns_rng(k, ri, cx["v"]), kinds, 3 if smoke else None, base_fn)
                if not smoke:
                    C.save(key, (ns, info))
            max_err = max(max_err, info["source_err"])
            for kind, (slots, exts) in ns.items():
                cxn = A.ns_cx(cx, slots)
                sess = np.array([sl["sess"] for sl in slots], np.int8)
                for KK in ("K0", "K2"):
                    cfg = A.CFG[KK]
                    for arm in K.ARMS:
                        recs = A.run(arm, cxn, exts, cfg)
                        chk = A.nc_check(recs, len(slots), None)
                        nc_bad += int(not chk["pass_"])
                        sf_bad += A.sf_check(arm, cxn, exts, recs)
                        a = A.ns_arrays(recs, slots)
                        a["emg"] = np.full(len(recs), p, np.int64)
                        a["sess"] = sess
                        acc.setdefault((KK, arm, kind), []).append(a)
            done += 1
            if done % 10 == 0 or smoke:
                C.log(f"no-signal {k}: {done} virtual subjects ({time.time() - t0:.0f} s, peak RAM "
                      f"{C.peak_gb():.2f} GB)")
            C.check_time(f"no-signal {k} {r}")
    if flag_hash() != frozen:
        raise SystemExit("G-I: flags or floors changed during the no-signal pass")
    fields = tuple(A.NS_FIELDS) + ("emg", "sess")
    out = {key: {f: np.concatenate([x[f] for x in v]) for f in fields} for key, v in acc.items()}
    return out, dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad, source_max_err=max_err)
