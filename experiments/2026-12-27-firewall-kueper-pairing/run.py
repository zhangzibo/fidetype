"""F7.2.11 driver (prereg 9 order): G-S6 -> G-R6 (ii) X-IK -> input stack and G-R6 (iii) -> G-R6 (i) F7.2.10
reproduction -> layers, Iwane twin and Kueper traces, operating points (G-OP, hashed before any test slot is routed)
-> G-I -> arms on real slots (G-NC, G-SF, G-S4, G-TW) -> no-signal inputs -> G-S5, H1, Holm H2-H4 -> report rows
-> summary. Our own code, Apache-2.0.

Run from the repo root (CPU only, one thread); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-27-firewall-kueper-pairing/run.py [--smoke]
--smoke: replicate q0; G-R6 (i) on the F7.2.10 q0 layer and trace bytes only; G-R6 (iii) on two R people; arms on
two virtual subjects; NS7 and NS15 on three slots of one virtual subject; the scoring code path runs; prints only
checks, shapes and timings; writes only under <bci-data>/derived/2026-12-27-firewall-kueper-pairing/smoke/.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402

import numpy as np  # noqa: E402

import kp_common as KC  # noqa: E402
import kp_core as K  # noqa: E402
from kp_common import log  # noqa: E402

FORBIDDEN_EXTRA = {"row", "rows", "code", "codes", "kueper_person", "iwane_person", "e", "s"}


# ---------------------------------------------------------------- helpers

def privacy(obj, E) -> str | None:
    bad = E.R10.privacy_path(obj)
    if bad:
        return bad

    def walk(o, path="$"):
        if isinstance(o, dict):
            for k, v in o.items():
                if str(k) in FORBIDDEN_EXTRA:
                    return f"{path}.{k}"
                p = walk(v, f"{path}.{k}")
                if p:
                    return p
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                p = walk(v, f"{path}[{i}]")
                if p:
                    return p
        return None
    return walk(obj)


def flag_hashes(stack: dict, layers: dict) -> dict:
    """G-I: sha256 of the per-trial flags, the floors and every layer's extra flags (F7.2.10 rule, clean only)."""
    h = lambda o: KC.sha256_bytes(KC.jbytes(o))  # noqa: E731
    per = {f"{k[0]}{k[1]}": {f: np.asarray(v[f]).tolist() for f in sorted(v) if f in ("base", "soft", "hard_b", "soft_a", "q10")}
           for k, v in sorted(stack["per"].items())}
    return dict(epn_flags=h(per),
                floors=h(dict(a=stack["rule"], b=stack["rule_b"],
                              r=sorted((f"{k[0]}{k[1]}", v) for k, v in stack["rules_a"].items()),
                              e=(stack["e_min"], stack["tau"]))),
                ext=h({r: sorted((f"{k[0]}_{k[1]}", e) for k, e in L_["ext"].items()) for r, L_ in sorted(layers.items())}))


def pool_hashes(layers: dict) -> dict:
    """G-I: sha256 of every calibration pool (both sides) and of every Kueper / Iwane trace."""
    out = {}
    for r, L_ in sorted(layers.items()):
        for side in ("K", "I"):
            tr = L_[f"tr{side}"]
            out[f"{r}_{side}_pools"] = KC.sha256_bytes(KC.jbytes([s["calibration_pool"] for s in tr["subjects"]]))
            out[f"{r}_{side}_trace"] = KC.sha256_bytes(KC.Earlier.RTC.canonical(tr))
    return out


def floors_ready(stack: dict) -> dict:
    rk = ("kind", "q", "floors", "ceils")
    ok = lambda r: isinstance(r, dict) and all(k in r for k in rk)  # noqa: E731
    return dict(M3b_epn=ok(stack["rule"]), DSb_epn=ok(stack["rule_b"]),
                DSa_rules=len(stack["rules_a"]) > 0 and all(v is None or ok(v) for v in stack["rules_a"].values()),
                e_min=bool(np.isfinite(stack["e_min"])), flags_per_trial=len(stack["per"]) > 0)


def lam_e_direct(trK: dict, xk: dict, fullK: dict) -> bool:
    """G-I: lambda_e of every Kueper v recomputed from the cache labels and X-IK scores of its 3 calibration sets
    (not from the trace) equals the fitted value; no calibration row is in a test set."""
    lab, e = xk["lab"], xk["e"]
    ok = True
    for sub in trK["subjects"]:
        p, cs = sub["errp_person"], sub["calibration_sets"]
        m = (lab["person"] == p) & np.isin(lab["set"], cs)
        ce = e[m & (lab["y"] == 0)]
        for op, q in (("op1", 99), ("op5", 95)):
            ok &= float(np.percentile(ce, q)) == fullK["lam_e"][op][sub["v"]]
        test_sets = set(range(1, 11)) - set(cs)
        ok &= not set(lab["set"][m].tolist()) & test_sets
    return bool(ok)


def ns_arrays_kp(E, recs: list[dict], slots: list[dict], cx_base: dict) -> dict:
    """sn_arms.ns_arrays plus undo_errp and short (the slot's error reserve is 'none' in the base trace)."""
    a = E.A.ns_arrays(recs, slots)
    a["undo_errp"] = np.array([int(x["undo_errp"]) for x in recs], np.int16)
    a["short"] = np.array([int(cx_base["e"]["error"][s["k"]] is None) for s in slots], np.int16)
    return a


# ---------------------------------------------------------------- G-R6 (i)

def g_r6_i(E, inp, stack, sm, lab, scores, smoke: bool) -> dict:
    """The F7.2.10 pipeline (its builder, fitter, engine and arm wrapper) on the F7.2.10 masters with this card's
    recomputed stack: layer and trace bytes equal the F7.2.10 manifest; clean C10 / D10 / DS counts and the H1b point
    equal F7.2.10 summary.json (all 5 replicates; the smoke run checks the q0 bytes only)."""
    C10, SL, A, S = E.C10, E.SL, E.A, E.S
    ref = json.loads((KC.F710_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
    man = ref["layers"]
    arms_ref = ref["results"]["clean"]["score"]["arms"]
    h1b = ref["results"]["clean"]["score"]["H1"]["parts"]["b"]["est"]
    reps = ["q0"] if smoke else list(C10.MASTERS)
    bytes_ok = True
    rows = {a: [] for a in ("C10", "D10", "DS")}
    for r in reps:
        lay, ext = SL.build_layer(inp, r, "clean", C10.MASTERS[r], stack)
        bytes_ok &= KC.sha256_bytes(E.RTC.canonical(lay)) == man[f"{r}_clean"]["layer"]
        tr, _full, _agg, ctx = SL.trace_and_ops(lay, sm, lab, scores)
        bytes_ok &= KC.sha256_bytes(E.RTC.canonical(tr)) == man[f"{r}_clean"]["trace"]
        if smoke:
            continue
        for a in rows:
            for cx in ctx:
                rows[a] += A.run(a, cx, ext, A.CFG["K0"])
    out = dict(layer_and_trace_bytes_equal=bool(bytes_ok), replicates=len(reps))
    if not smoke:
        sums = {a: S.sums(S.to_arrays(v)) for a, v in rows.items()}
        eq = {}
        for a, s in sums.items():
            ra = arms_ref[a]
            eq[a] = (int(s["conf"].sum()) == ra["confirms"] and int(s["comp"].sum()) == ra["completed_tasks"]
                     and abs(s["WA13"].sum() / s["N13"].sum() - ra["w_T1T3"]["est"]) <= 1e-12
                     and int(s["undo_errp"].sum()) == ra["undo_errp"] and int(s["undo_errp_wrong"].sum()) == ra["undo_errp_wrong"])
        r_ = (sums["DS"]["conf"].sum() / sums["DS"]["comp"].sum()) / (sums["C10"]["conf"].sum() / sums["C10"]["comp"].sum())
        out.update(counts_equal=bool(all(eq.values())), per_arm=eq, h1b_est_equal=bool(abs(r_ - h1b) <= 1e-6))
    out["pass_"] = bool(out["layer_and_trace_bytes_equal"] and (smoke or (out["counts_equal"] and out["h1b_est_equal"])))
    return out


# ---------------------------------------------------------------- layers, traces, operating points

def build_layers(E, inp, stack, sm, lab, scores, xk, km, reps, smoke) -> tuple[dict, dict, dict]:
    SL, L, TR, FIT, EN, RTC = E.SL, E.L, E.TR, E.FIT, E.EN, E.RTC
    layers, man, gi = {}, {}, dict(lambda_twin_cal_only=True, lambda_kueper_cal_only=True,
                                    lambda_e_kueper_direct=True, lam01_shared=True, kp_trace_deterministic=True)
    spares = list(K.SPARES)
    for r in reps:
        master = K.MASTERS[r]
        while True:      # prereg 5: a spare master replaces a replicate only if R7 stops a primary draw
            lay, ext = SL.build_layer(inp, r, "clean", master, stack)
            try:
                trI, fullI, aggI, ctxI = SL.trace_and_ops(lay, sm, lab, scores)
                trK = K.build_kp_trace(lay, xk["lab"], xk["e"], km)
                break
            except (TR.PoolExhausted, K.PoolExhausted) as exc:
                if not spares:
                    raise SystemExit(f"R7: primary draw stopped in {r} and no spare master is left: {exc}")
                log(f"R7: primary draw stopped in {r} (master {master}); spare master {spares[0]} replaces it")
                master = spares.pop(0)
        chk = L.check_layer(lay)
        b = RTC.canonical(lay)
        h = KC.sha256_bytes(b)
        chk["IC4"] = KC.sha256_bytes(RTC.canonical(SL.build_layer(inp, r, "clean", master, stack)[0])) == h
        if not all(chk.values()):
            raise SystemExit(f"layer check failed {r}: {chk}")
        tchk = TR.check_trace(trI, lab, lay)
        if not all(v for v in tchk.values() if isinstance(v, bool)):
            raise SystemExit(f"Iwane twin trace check failed {r}: {tchk}")
        kchk = K.check_kp_trace(trK, lay, xk["lab"], km)
        if not all(kchk.values()):
            raise SystemExit(f"G-KP failed {r}: {kchk}")
        hk = KC.sha256_bytes(RTC.canonical(trK))
        gi["kp_trace_deterministic"] &= KC.sha256_bytes(RTC.canonical(K.build_kp_trace(lay, xk["lab"], xk["e"], km))) == hk
        poolsK = {s["v"]: s["calibration_pool"] for s in trK["subjects"]}
        fullK, aggK = FIT.fit_one(lay, poolsK, None)
        ctxK = EN.load_context(lay, trK, fullK)
        gi["lambda_twin_cal_only"] &= E.R10.lam_only_cal(lay, trI, fullI)
        gi["lambda_kueper_cal_only"] &= E.R10.lam_only_cal(lay, trK, fullK)
        gi["lambda_e_kueper_direct"] &= lam_e_direct(trK, xk, fullK)
        gi["lam01_shared"] &= fullK["lam0"] == fullI["lam0"] and fullK["lam1"] == fullI["lam1"]
        for nm, bb in (("intent", b), ("kueper_trace", RTC.canonical(trK))):
            p = KC.out_dir() / "layers" / f"{nm}_{r}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists() and KC.sha256_file(p) != KC.sha256_bytes(bb):
                raise SystemExit(f"{p.name} exists with other content (write-once)")
            if not p.exists():
                p.write_bytes(bb)
        man[r] = dict(master=master, spare_used=bool(master != K.MASTERS[r]), layer=h, trace_iwane_twin=KC.sha256_bytes(RTC.canonical(trI)), trace_kueper=hk,
                      short_reserves_kueper=trK["short_reserves"], short_reserves_iwane=trI["short_reserves"])
        log(f"layer {r}: EMG layer sha256 {h} (one layer, read by the Kueper side and the Iwane twin); master {master}, "
            f"spare used {master != K.MASTERS[r]}; checks {chk}; Iwane twin trace checks {tchk}; G-KP {kchk}; "
            f"short reserves Kueper {trK['short_reserves']}, Iwane {trI['short_reserves']}")
        layers[r] = dict(lay=lay, ext=ext, trI=trI, trK=trK, fullI=fullI, fullK=fullK, aggI=aggI, aggK=aggK,
                         ctxI=ctxI, ctxK=ctxK)
    return layers, man, {k: bool(v) for k, v in gi.items()}


# ---------------------------------------------------------------- arms on real slots

def run_real(E, layers, km, smoke):
    A, S = E.A, E.S
    pairs = [(L_["ext"], cK, cI) for r, L_ in sorted(layers.items()) for cK, cI in zip(L_["ctxK"], L_["ctxI"])]
    if smoke:
        pairs = pairs[:2]
    n_slots = sum(len(cK["slots"]) for _e, cK, _c in pairs)
    n_called = sum(sl["called"] for _e, cK, _c in pairs for sl in cK["slots"])
    realK, realI, nc, sf, tw = {}, {}, {}, {}, {}
    for Km in ("K0", "K2"):
        cfg = A.CFG[Km]
        for side, arms, idx in (("K", ("A", "C10", "D10", "DS", "DH"), 1), ("I", ("A", "C10", "D10", "DS"), 2)):
            for arm in arms:
                rows, bad = [], 0
                for p in pairs:
                    ext, cx = p[0], p[idx]
                    recs = A.run(arm, cx, ext, cfg)
                    bad += A.sf_check(arm, cx, ext, recs)
                    rows += recs
                chk = A.nc_check(rows, n_slots, n_called if arm in ("A", "C10", "D10", "DS") else None)
                nc[f"{side}|{Km}|{arm}"] = chk
                sf[f"{side}|{Km}|{arm}"] = int(bad)
                if side == "K":
                    realK[(Km, arm)] = rows
                else:
                    realI[(Km, arm)] = rows
        for arm in ("A", "C10"):
            tw[f"{Km}|{arm}"] = K.same_records(realK[(Km, arm)], realI[(Km, arm)], km)
    s4 = {}
    cfg = A.CFG["K0"]
    for side, arms, idx in (("K", ("C10", "D10", "DS", "DH"), 1), ("I", ("D10", "DS"), 2)):
        for arm in arms:
            cm = n = 0
            for p in pairs:
                a, b = A.twin_commits(arm, p[idx], p[0], cfg)
                cm += a
                n += b
            s4[f"{side}|{arm}"] = dict(commits=cm, twins=n, pass_=cm == 0)
    ok = lambda k: nc[k]["pass_"] and sf[k] == 0  # noqa: E731
    arrK = {k: S.to_arrays(v) for k, v in realK.items() if ok(f"K|{k[0]}|{k[1]}")}
    arrI = {k: S.to_arrays(v) for k, v in realI.items() if ok(f"I|{k[0]}|{k[1]}")}
    for k in nc:
        if not ok(k):
            log(f"G-NC / G-SF FAILED {k}: {nc[k]}, G-SF violations {sf[k]}; the arm is not read")
    return arrK, arrI, dict(G_NC=nc, G_SF=sf, G_S4=s4, G_TW=tw, n_slots=n_slots, n_called=n_called)


def veto_sensitivity(layers) -> dict:
    """VS (report): share of called primaries with e >= lambda_e (OP-1), wrong and right, per side."""
    out = {}
    for side in ("K", "I"):
        hw = nw = hr = nr = 0
        for _r, L_ in sorted(layers.items()):
            for cx in L_[f"ctx{side}"]:
                le = cx["lam_e"]["op1"]
                for sl, e in zip(cx["slots"], cx["e"]["primary"]):
                    if not sl["called"] or e is None:
                        continue
                    if sl["wrong"]:
                        nw += 1
                        hw += int(e >= le)
                    else:
                        nr += 1
                        hr += int(e >= le)
        out["kueper" if side == "K" else "iwane_twin"] = dict(wrong_primaries=nw, wrong_at_or_above=hw,
                                                              right_primaries=nr, right_at_or_above=hr)
    return out


def squeeze_row(layers, xk) -> dict:
    """Error epochs among the wrong called primaries (Kueper) with a squeeze before 0.50 s (count only)."""
    sq = xk["lab"]["squeeze_s"]
    n = k = 0
    for _r, L_ in sorted(layers.items()):
        for sub in L_["trK"]["subjects"]:
            for sl in sub["slots"]:
                if sl["called"] and sl["truth"] == "wrong":
                    n += 1
                    v = sq[sl["primary"]["row"]]
                    k += int(0 <= v < 0.50)
    return dict(wrong_primaries=n, squeeze_before_0_50_s=k)


def xik_test_auc(E, layers, xk) -> dict:
    """Sanity row: mean over replicates of the mean per-person X-IK AUC on the Kueper test pools."""
    lab, s = xk["lab"], xk["s"]
    vals = []
    for _r, L_ in sorted(layers.items()):
        per = []
        seen = set()
        for sub in L_["trK"]["subjects"]:
            p = sub["errp_person"]
            if p in seen:
                continue
            seen.add(p)
            m = (lab["person"] == p) & ~np.isin(lab["set"], sub["calibration_sets"])
            per.append(E.F543.c2b.auc(s[m], lab["y"][m]))
        vals.append(float(np.nanmean(per)))
    return dict(mean_auc=float(np.mean(vals)), replicates=len(vals))


def twin_vs_f710(E, realI) -> dict:
    """Report row (prereg 10.3): the Iwane twin (new masters) beside the committed F7.2.10 clean values. No rule."""
    ref = json.loads((KC.F710_DIR / "results" / "summary.json").read_text(encoding="utf-8"))["results"]["clean"]["score"]["arms"]
    out = {}
    for arm in ("C10", "D10", "DS"):
        if ("K0", arm) not in realI:
            continue
        s = E.S.sums(realI[("K0", arm)])
        out[arm] = dict(twin=dict(confirms=int(s["conf"].sum()), completed_tasks=int(s["comp"].sum()),
                                  w_T1T3=float(s["WA13"].sum() / s["N13"].sum()), undo_errp=int(s["undo_errp"].sum()),
                                  undo_errp_wrong=int(s["undo_errp_wrong"].sum())),
                        f7210=dict(confirms=ref[arm]["confirms"], completed_tasks=ref[arm]["completed_tasks"],
                                   w_T1T3=ref[arm]["w_T1T3"]["est"], undo_errp=ref[arm]["undo_errp"],
                                   undo_errp_wrong=ref[arm]["undo_errp_wrong"]))
    return out


# ---------------------------------------------------------------- no-signal inputs

def run_ns(E, layers, inp, stack, op10, est, km, smoke, frozen_f, frozen_p):
    A, SL, EC = E.A, E.SL, E.EC
    if flag_hashes(stack, layers) != frozen_f or pool_hashes(layers) != frozen_p:
        raise SystemExit("G-I: flags, floors or pools changed after G-OP")
    zf = zipfile.ZipFile(EC.EPN_ZIP)
    accK, accI = {}, {}
    nc_bad = sf_bad = 0
    kinds = ("NS7", "NS15") if smoke else SL.KINDS
    t0 = time.time()
    done = 0
    for r, L_ in sorted(layers.items()):
        ri = int(r[1:])
        subs = list(zip(L_["lay"]["subjects"], L_["ctxK"], L_["ctxI"]))
        if smoke:
            subs = subs[:1]
        for sub, cK, cI in subs:
            key = KC.out_dir() / "ns" / f"clean_{r}_{sub['v']}.pkl"
            if key.exists() and not smoke:
                ns = KC.load(key)
            else:
                u = int(sub["emg_person"][1:])
                ns = SL.ns_epn_subject(zf, inp, stack, op10, est["models"][u], u, cK, L_["ext"], ri, K.M, kinds,
                                       3 if smoke else None)
                if not smoke:
                    KC.save(key, ns)
            for kind, (slots, exts) in ns.items():
                for side, cx, arms, acc in (("K", cK, ("A", "C10", "D10", "DS", "DH"), accK), ("I", cI, ("D10", "DS"), accI)):
                    cxn = A.ns_cx(cx, slots)
                    for Km in ("K0", "K2"):
                        cfg = A.CFG[Km]
                        for arm in arms:
                            recs = A.run(arm, cxn, exts, cfg)
                            chk = A.nc_check(recs, len(slots), None)
                            nc_bad += int(not chk["pass_"])
                            sf_bad += A.sf_check(arm, cxn, exts, recs)
                            acc.setdefault((Km, arm, kind), []).append(ns_arrays_kp(E, recs, slots, cx))
            done += 1
            if done % 10 == 0 or smoke:
                log(f"no-signal: {done} virtual subjects ({time.time() - t0:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
            KC.check_time(f"no-signal {r}")
    if flag_hashes(stack, layers) != frozen_f or pool_hashes(layers) != frozen_p:
        raise SystemExit("G-I: flags, floors or pools changed during the no-signal pass")
    cat = lambda acc: {k: {f: np.concatenate([x[f] for x in v]) for f in v[0]} for k, v in acc.items()}  # noqa: E731
    return cat(accK), cat(accI), dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad)


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    smoke = ap.parse_args().smoke
    t_start = time.time()
    logp = KC.init_log(smoke)
    if not smoke:
        KC.OUT.mkdir(parents=True, exist_ok=True)
        (KC.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    log(f"start smoke={smoke} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    own = KC.check_own_pins()
    earlier = KC.check_earlier_pins()
    E = KC.load_earlier()
    KC.route_logs()
    KC.log_script_hashes()
    inp_pins = KC.check_input_pins(with_zip=True)
    imp = E.RTC.check_imports()
    p10 = E.C10.check_pins()
    log(f"G-S6 pins: {own['n_pins']} card pins equal; {earlier['n_earlier_pins']} F7.2.10 / F7.2.9 / F6.2.11 pins equal "
        f"(wiki pins equal {sum(earlier['wiki_pins_equal'].values())} of {len(earlier['wiki_pins_equal'])}, record); "
        f"inputs {inp_pins}; F7.2.9 imported files {len(imp)}; F7.2.10 check_pins {p10['n_pins']} + {p10['n_earlier_pins']}")
    L, NC, ST, TR = E.L, E.NC, E.ST, E.TR
    t = time.time()
    inp = L.load_inputs()
    op10 = NC.old10("ops_epn")
    oe = ST.ops_epn()
    consts = dict(T_P_equal=float(op10["P"]["T"]) == float(inp["opP"]["T"]),
                  tau_P_equal=float(oe["tau_P"]) == float(inp["opP"]["tau"]), menu_index=oe["name"] == "M3b")
    log(f"inputs loaded ({time.time() - t:.0f} s); constants {consts}")
    if not all(consts.values()):
        raise SystemExit(f"constants differ: {consts}")
    sm = TR.load_sampler()
    lab = TR.load_labels()
    scores = TR.load_scores(lab)
    # ------------------------------------------------ G-R6 (ii): X-IK
    import kp_errp as KE
    t = time.time()
    xk = KC.stage("xik", KE.xik_stage, E)
    g6ii = xk["g_r6_ii"]
    kcounts = KE.counts_ok(xk["lab"])
    log(f"G-R6 (ii) X-IK: {g6ii}; fit {xk['fit']}; label-free {xk['label_free']}; G-KP counts {kcounts} "
        f"({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
    # ------------------------------------------------ stack and G-R6 (iii)
    sp = inp["sp"]
    ppl = None
    if smoke:
        _e, emg = L.pairing(K.MASTERS["q0"])
        ppl = {"R": [sp["R"][int(emg[0])], sp["R"][int(emg[1])]], "K": [sp["K"][0]]}
    t = time.time()
    est = KC.stage("stack_epn", ST.epn_stack, inp, op10, oe, ppl)
    g6iii = dict(refit_ok=est["refit_ok"], trials_equal=est["trials_equal"], fit_set=est["fit_chk"])
    log(f"G-R6 (iii) P refit and fit set: {g6iii} ({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
    stack = dict(per=est["per"], tau=oe["tau_P"], rule=oe["rule"], e_min=oe["e_min"], rule_b=est["rule_b"],
                 rules_a=est["rules_a"])
    # ------------------------------------------------ G-R6 (i)
    t = time.time()
    g6i = g_r6_i(E, inp, stack, sm, lab, scores, smoke)
    log(f"G-R6 (i) F7.2.10 reproduction: {g6i} ({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
    g6 = bool(g6i["pass_"] and g6ii["pass_"] and est["refit_ok"] and est["trials_equal"] and all(est["fit_chk"].values()))
    gkp_counts = bool(all(kcounts.values()))
    if not (g6 and gkp_counts):
        log(f"G-R6 / G-KP FAILED (G-R6 {g6}, counts {gkp_counts}): stop before any new trace")
        raise SystemExit(3)
    # ------------------------------------------------ layers, traces, operating points
    km = K.kmap()
    reps = ["q0"] if smoke else list(K.MASTERS)
    fr = floors_ready(stack)
    log(f"G-I floors ready before any layer: {fr}")
    if not all(fr.values()):
        raise SystemExit(f"G-I: floors missing before the layers: {fr}")
    t = time.time()
    layers, man, gi_build = build_layers(E, inp, stack, sm, lab, scores, xk, km, reps, smoke)
    log(f"layers and traces built ({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB); G-I build checks {gi_build}")
    frozen_f = flag_hashes(stack, layers)
    frozen_p = pool_hashes(layers)
    opj = dict(card="F7.2.11 operating points (calibration only)",
               per_trace={r: dict(kueper=L_["aggK"], iwane_twin=L_["aggI"]) for r, L_ in layers.items()},
               M3b_epn=E.R10.SC_rule(oe["rule"]), DSb_hard_epn=E.R10.SC_rule(est["rule_b"]),
               e_min=oe["e_min"], tau_off=oe["tau_P"], kmap_sha256=KC.sha256_bytes(KC.jbytes(km.tolist())),
               flag_and_floor_sha256=frozen_f, pools_and_traces_sha256=frozen_p, manifest=man)
    bad = privacy(opj, E)
    if bad:
        raise SystemExit(f"privacy check failed in operating_points.json at {bad}")
    ob = KC.jbytes(opj)
    if smoke:
        (KC.out_dir() / "operating_points_smoke.json").write_bytes(ob)
        op_name = "smoke"
    else:
        op_name = KC.write_once(KC.RESULTS / "operating_points.json", ob).name
    log(f"G-OP: {op_name} sha256 {KC.sha256_bytes(ob)} (before any test slot is routed)")
    gi = dict(floors_ready_before_layers=all(fr.values()), xik_label_free=bool(xk["label_free"]), **gi_build,
              flags_unchanged_after_G_OP=flag_hashes(stack, layers) == frozen_f,
              pools_unchanged_after_G_OP=pool_hashes(layers) == frozen_p)
    log(f"G-I: {gi}; the no-signal pass asserts the G-OP flag and pool hashes before and after")
    if not all(gi.values()):
        raise SystemExit(f"G-I failed: {gi}")
    # ------------------------------------------------ arms on real slots
    t = time.time()
    realK, realI, gchk = run_real(E, layers, km, smoke)
    KC.check_time("real slots")
    log(f"real slots: G-NC {all(v['pass_'] for v in gchk['G_NC'].values())}, G-SF {all(v == 0 for v in gchk['G_SF'].values())}, "
        f"G-S4 {all(v['pass_'] for v in gchk['G_S4'].values())}, G-TW {gchk['G_TW']}; slots {gchk['n_slots']}, "
        f"called {gchk['n_called']} ({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
    t = time.time()
    nsK, nsI, nchk = run_ns(E, layers, inp, stack, op10, est, km, smoke, frozen_f, frozen_p)
    log(f"no-signal: G-NC batches failing {nchk['G_NC_violating_batches']}, G-SF violations {nchk['G_SF_violations']}; "
        f"arrays {len(nsK)} + {len(nsI)} ({time.time() - t:.0f} s, peak RAM {KC.peak_gb():.2f} GB)")
    import kp_score as KS
    extra = dict(twin_vs_F7_2_10=twin_vs_f710(E, realI), VS=veto_sensitivity(layers), squeeze=squeeze_row(layers, xk), XIK_test_pool_auc=xik_test_auc(E, layers, xk),
                 short_reserves={r: dict(kueper=v["short_reserves_kueper"], iwane=v["short_reserves_iwane"]) for r, v in man.items()})
    if smoke:
        shapes = dict(real_K={f"{k[0]}|{k[1]}": int(len(v["tier"])) for k, v in realK.items()},
                      real_I={f"{k[0]}|{k[1]}": int(len(v["tier"])) for k, v in realI.items()},
                      ns_K_first4={f"{k[0]}|{k[1]}|{k[2]}": int(len(v["tier"])) for k, v in list(nsK.items())[:4]})
        log(f"smoke shapes: {shapes}")
        t = time.time()
        sc = KS.score(realK, realI, nsK, nsI, km, extra, {"smoke": True})
        log(f"smoke scoring code path ran ({time.time() - t:.0f} s): keys {sorted(sc)}; H keys {sorted(sc['H'])}; "
            f"holm keys {sorted(sc['holm'])}; report keys {sorted(sc['report'])}")
        bad = privacy(dict(score=sc, gates=gchk), E)
        log(f"smoke privacy check of the score dict: {'pass' if bad is None else 'FAIL at ' + bad}")
        log(f"smoke done in {time.time() - t_start:.0f} s; peak RAM {KC.peak_gb():.2f} GB")
        return
    gates = {"G-S6": True, "G-R6": g6, "G-KP": gkp_counts, "G-OP": True, "G-I": all(gi.values()),
             "G-NC": all(v["pass_"] for v in gchk["G_NC"].values()) and nchk["G_NC_violating_batches"] == 0,
             "G-S4": all(v["pass_"] for v in gchk["G_S4"].values()),
             "G-SF": all(v == 0 for v in gchk["G_SF"].values()) and nchk["G_SF_violations"] == 0,
             "G-TW": all(gchk["G_TW"].values())}
    KC.check_time("scoring (start)")
    t = time.time()
    sc = KS.score(realK, realI, nsK, nsI, km, extra, gates)
    KC.check_time("scoring (end)")
    log(f"scored ({time.time() - t:.0f} s)")
    summ = dict(card="F7.2.11 firewall on new ErrP people, results (aggregates only)", card_master=K.M,
                masters=K.MASTERS, G_R6=dict(i=g6i, ii=g6ii, iii=g6iii), G_KP_counts=kcounts, constants=consts,
                G_I=gi, gates=gates, gate_detail=dict(G_NC=gchk["G_NC"], G_SF=gchk["G_SF"], G_S4=gchk["G_S4"],
                                                      G_TW=gchk["G_TW"], ns=nchk),
                operating_points_sha256=KC.sha256_bytes(ob), layers=man, score=sc,
                runtime_s=round(time.time() - t_start), peak_ram_gb=round(KC.peak_gb(), 2))
    bad = privacy(summ, E)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    sb = KC.jbytes(summ)
    p = KC.write_once(KC.RESULTS / "summary.json", sb)
    log(f"{p.name} written sha256 {KC.sha256_bytes(sb)}; privacy check pass")
    h1 = sc.get("H1")
    log(f"H1 (DS, Kueper): {None if h1 is None else {k: h1[k] for k in ('pass_', 'gates_pass', 'S5_pass')}}")
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {KC.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
