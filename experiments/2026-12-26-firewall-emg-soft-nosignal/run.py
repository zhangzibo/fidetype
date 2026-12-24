"""F7.2.10 driver (prereg 7 order): G-S6 -> G-R4 (i, ii, iii) -> input stack -> layers, traces, operating points
(G-OP, hashed before any test slot is routed) -> G-I -> arms on real slots -> no-signal inputs -> gates (G-NC,
G-S4, G-SF, G-S5) -> H1, Holm H2-H3 -> report rows -> summary. Our own code, Apache-2.0.

Run from the repo root (CPU only, one thread); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-26-firewall-emg-soft-nosignal/run.py [--smoke]
--smoke: one replicate, two virtual subjects, two no-signal kinds on three slots; prints checks, shapes and
timings only; writes only under <bci-data>/derived/.../smoke/ (never results/).
"""
from __future__ import annotations

import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402

import numpy as np  # noqa: E402

import sn_common as C  # noqa: E402
import sn_arms as A  # noqa: E402
import sn_layer as SL  # noqa: E402
import sn_score as SS  # noqa: E402
import sn_stack as ST  # noqa: E402
from sn_common import L, NC, RTC, S, TR, EC, GG10, log  # noqa: E402

FORBIDDEN = {"row", "subjects", "posterior", "prompt", "trial", "rank", "orig", "emg_person", "errp_person",
             "person", "rules_a", "u", "v", "models", "per"}


def privacy_path(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) in FORBIDDEN:
                return f"{path}.{k}"
            p = privacy_path(v, f"{path}.{k}")
            if p:
                return p
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            p = privacy_path(v, f"{path}[{i}]")
            if p:
                return p
    return None


def build_all(inp, stack, gstack, sm, lab, scores, reps, conds, smoke):
    layers, man, gi_lam = {}, {}, []
    for c in conds:
        st = stack if c == "clean" else gstack
        for r in reps:
            lay, ext = SL.build_layer(inp, r, c, C.MASTERS[r], st)
            chk = L.check_layer(lay)
            b = RTC.canonical(lay)
            h = C.sha256_bytes(b)
            if C.sha256_bytes(RTC.canonical(SL.build_layer(inp, r, c, C.MASTERS[r], st)[0])) != h:
                raise SystemExit("IC4: layer build not deterministic")
            chk["IC4"] = True
            if not all(chk.values()):
                raise SystemExit(f"layer check failed {r} {c}: {chk}")
            tr, full, agg, ctx = SL.trace_and_ops(lay, sm, lab, scores)
            gi_lam.append(lam_only_cal(lay, tr, full))
            tchk = TR.check_trace(tr, lab, lay)
            th = C.sha256_bytes(RTC.canonical(tr))
            if not all(v for v in tchk.values() if isinstance(v, bool)):
                raise SystemExit(f"trace check failed {r} {c}: {tchk}")
            p = C.out_dir() / "layers" / f"intent_{r}_{c}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists() and C.sha256_file(p) != h:
                raise SystemExit(f"{p.name} exists with other content (write-once)")
            if not p.exists():
                p.write_bytes(b)
            man[f"{r}_{c}"] = dict(layer=h, trace=th)
            msg = f"layer {r} {c}: sha256 {h}; trace sha256 {th}; checks {chk}"
            if not smoke:
                msg += f"; counts {L.layer_counts(lay)}; trace checks {tchk}"
            log(msg)
            layers[(r, c)] = dict(lay=lay, ext=ext, full=full, agg=agg, ctx=ctx)
    return layers, man, all(gi_lam)


def soft_rates(layers, c) -> dict:
    """SFR: share of called real active slots with a soft flag, by tier (and spurious calls)."""
    n = np.zeros(4)
    f = np.zeros(4)
    sp = [0, 0]
    for (r, cc), L_ in layers.items():
        if cc != c:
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
    return dict(by_tier={str(t): dict(called=int(n[t]), flagged=int(f[t])) for t in range(4)},
                spurious=dict(called=sp[0], flagged=sp[1]))


def run_real(layers, c, arms, smoke):
    real, nc, sf, twins, sfc = {}, {}, {}, {}, {}
    ctxs = [(L_["ext"], cx) for (r, cc), L_ in sorted(layers.items()) if cc == c for cx in L_["ctx"]]
    if smoke:
        ctxs = ctxs[:2]
    n_slots = sum(len(cx["slots"]) for _e, cx in ctxs)
    n_called = sum(sl["called"] for _e, cx in ctxs for sl in cx["slots"])
    for K in ("K0", "K2"):
        cfg = A.CFG[K]
        for arm in arms:
            rows, bad = [], 0
            for ext, cx in ctxs:
                recs = A.run(arm, cx, ext, cfg)
                bad += A.sf_check(arm, cx, ext, recs)
                rows += recs
            chk = A.nc_check(rows, n_slots, n_called if arm in ("A", "C10", "D10", "DS", "DSa") else None)
            nc[f"{K}|{arm}"] = chk
            sf[f"{K}|{arm}"] = int(bad)
            sfc[f"{K}|{arm}"] = int(sum(x.get("soft", 0) for x in rows))
            if chk["pass_"] and bad == 0:
                real[(K, arm)] = S.to_arrays(rows)
            else:
                log(f"G-NC / G-SF FAILED {c} {K} {arm}: {chk}, G-SF violations {bad}; the arm is not read")
    cfg = A.CFG["K0"]
    for arm in arms:
        if arm == "A":
            continue
        cm = n = 0
        for ext, cx in ctxs:
            a, b = A.twin_commits(arm, cx, ext, cfg)
            cm += a
            n += b
        twins[arm] = dict(commits=cm, twins=n, pass_=cm == 0)
    return real, dict(G_NC=nc, G_SF=sf, G_S4=twins, soft_confirms=sfc, n_slots=n_slots)


def run_ns(layers, c, arms, inp, stack, gstack, est, op10, smoke, frozen):
    """No-signal inputs on every called active slot (prereg 5), routed through every arm; compact arrays only.
    frozen: the flag and floor hashes taken at G-OP; they must not change before the inputs are built (G-I)."""
    if flag_hashes(stack, gstack, layers) != frozen:
        raise SystemExit("G-I: flags or floors changed after G-OP")
    zf = zipfile.ZipFile(EC.EPN_ZIP if c == "clean" else EC.GRAB_ZIP)
    acc = {}
    nc_bad = sf_bad = 0
    t0 = time.time()
    kinds = ("NS7", "NS15") if smoke else SL.KINDS
    done = 0
    for (r, cc), L_ in sorted(layers.items()):
        if cc != c:
            continue
        ri = int(r[1:])
        subs = L_["lay"]["subjects"][:1] if smoke else L_["lay"]["subjects"]
        for sub, cx in zip(subs, L_["ctx"]):
            key = C.out_dir() / "ns" / f"{c}_{r}_{sub['v']}.pkl"
            if key.exists() and not smoke:   # the smoke run never reuses (or adds to) a no-signal cache
                ns = C.load(key)
            else:
                if c == "clean":
                    u = int(sub["emg_person"][1:])
                    ns = SL.ns_epn_subject(zf, inp, stack, op10, est["models"][u], u, cx, L_["ext"],
                                           ri, C.M, kinds, 3 if smoke else None)
                else:
                    p = int(sub["emg_person"][2:])
                    ns = SL.ns_grab_subject(zf, inp, gstack, p, cx, L_["ext"], ri, C.M, kinds, 3 if smoke else None)
                if not smoke:
                    C.save(key, ns)
            for kind, (slots, exts) in ns.items():
                cxn = A.ns_cx(cx, slots)
                for K in ("K0", "K2"):
                    cfg = A.CFG[K]
                    for arm in arms:
                        recs = A.run(arm, cxn, exts, cfg)
                        chk = A.nc_check(recs, len(slots), None)
                        nc_bad += int(not chk["pass_"])
                        sf_bad += A.sf_check(arm, cxn, exts, recs)
                        acc.setdefault((K, arm, kind), []).append(A.ns_arrays(recs, slots))
            done += 1
            if done % 10 == 0 or smoke:
                log(f"no-signal {c}: {done} virtual subjects ({time.time() - t0:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
            C.check_time(f"no-signal {c} {r}")
    if flag_hashes(stack, gstack, layers) != frozen:
        raise SystemExit("G-I: flags or floors changed during the no-signal pass")
    out = {k: {f: np.concatenate([x[f] for x in v]) for f in A.NS_FIELDS} for k, v in acc.items()}
    return out, dict(G_NC_violating_batches=nc_bad, G_SF_violations=sf_bad)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    smoke = args.smoke
    t_start = time.time()
    logp = C.init_log(smoke)
    C.route_nc_log()
    if not smoke:
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    log(f"start smoke={smoke} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    C.log_script_hashes()
    pins = C.check_pins()
    log(f"G-S6 pins: {pins['n_pins']} card pins and {pins['n_earlier_pins']} earlier pins equal; wiki pins equal "
        f"{sum(pins['wiki_pins_equal'].values())} of {len(pins['wiki_pins_equal'])} (record)")
    imp = RTC.check_imports()
    log(f"G-S6 F7.2.9 imported files equal its freeze: {len(imp)}")
    t = time.time()
    inp = L.load_inputs()
    op10 = NC.old10("ops_epn")
    oe, og = ST.ops_epn(), ST.ops_grab()
    consts = dict(T_P_equal=float(op10["P"]["T"]) == float(inp["opP"]["T"]),
                  tau_P_equal=float(oe["tau_P"]) == float(inp["opP"]["tau"]),
                  menu_index=oe["name"] == og["name"] == "M3b")
    log(f"inputs loaded ({time.time() - t:.0f} s); constants {consts}")
    if not all(consts.values()):
        raise SystemExit(f"constants differ: {consts}")
    sm = TR.load_sampler()
    lab = TR.load_labels()
    scores = TR.load_scores(lab)
    # ------------------------------------------------ G-R4
    t = time.time()
    g4i = SL.g_r4_i(inp, sm, lab, scores, smoke)
    log(f"G-R4 (i) F7.2.9 RS6 reproduction: {g4i} ({time.time() - t:.0f} s)")
    t = time.time()
    g4ii = ST.g_r4_ii(inp, op10, oe)
    log(f"G-R4 (ii) F6.2.12 R block-B reproduction: {g4ii} ({time.time() - t:.0f} s)")
    sp = inp["sp"]
    ppl = None
    if smoke:
        _e, emg = L.pairing(C.MASTERS["q0"])
        ppl = {"R": [sp["R"][int(emg[0])], sp["R"][int(emg[1])]], "K": [sp["K"][0]]}
    est = C.stage("stack_epn", ST.epn_stack, inp, op10, oe, ppl)
    g4iii = dict(refit_ok=est["refit_ok"], trials_equal=est["trials_equal"], fit_set=est["fit_chk"])
    log(f"G-R4 (iii) P refit and fit set: {g4iii}")
    gst = C.stage("stack_grab", ST.grab_stack, inp, og)
    drift_ok = bool(gst["trials_equal"] and all(gst["chk"].values()))
    log(f"drift stack usable: {drift_ok} ({gst['chk']})")
    g4 = bool(g4i["pass_"] and g4ii["pass_"] and est["refit_ok"] and est["trials_equal"]
              and all(est["fit_chk"].values()))
    if not g4:
        log("G-R4 FAILED: stop before any new trace")
        raise SystemExit(3)
    stack = dict(per=est["per"], tau=oe["tau_P"], rule=oe["rule"], e_min=oe["e_min"], rule_b=est["rule_b"],
                 rules_a=est["rules_a"])
    gstack = dict(per=gst["per"], tau=og["tau"], rule=og["rule"], e_min=og["e_min"], rule_b=gst["rule_b"],
                  op10=gst["op10"], mx=gst["mx"], T=gst["T"], ch=gst["ch"])
    # ------------------------------------------------ layers, traces, operating points
    reps = ["q0"] if smoke else list(C.MASTERS)
    conds = ["clean"] + (["drift"] if drift_ok else [])
    fr = floors_ready(stack, gstack)
    log(f"G-I floors ready before any layer: {fr}")
    if not all(fr.values()):
        raise SystemExit(f"G-I: floors missing before the layers: {fr}")
    t = time.time()
    layers, man, lam_ok = build_all(inp, stack, gstack, sm, lab, scores, reps, conds, smoke)
    log(f"layers and traces built ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    opj = dict(card="F7.2.10 operating points (calibration only)",
               per_trace={f"{r}_{c}": L_["agg"] for (r, c), L_ in layers.items()},
               M3b_epn=SC_rule(oe["rule"]), M3b_grab=SC_rule(og["rule"]), DSb_hard_epn=SC_rule(est["rule_b"]),
               DSb_hard_grab=SC_rule(gst["rule_b"]), e_min=dict(epn=oe["e_min"], grab=og["e_min"]),
               tau_off=dict(P=oe["tau_P"], X_G=og["tau"]),
               DSa=dict(people_with_own_rule=int(sum(v is not None for v in est["rules_a"].values())),
                        people=len(est["rules_a"]),
                        rules_sha256=C.sha256_bytes(C.jbytes({f"{k[0]}{i}": v for i, (k, v) in
                                                               enumerate(sorted(est["rules_a"].items(),
                                                                                key=lambda kv: (kv[0][0], kv[0][1])))}))),
               manifest=man)
    frozen = flag_hashes(stack, gstack, layers)
    opj["flag_and_floor_sha256"] = frozen
    bad = privacy_path(opj)
    if bad:
        raise SystemExit(f"privacy check failed in operating_points.json at {bad}")
    ob = C.jbytes(opj)
    if smoke:
        (C.out_dir() / "operating_points_smoke.json").write_bytes(ob)
        op_path = "smoke"
    else:
        op_path = C.write_once(C.RESULTS / "operating_points.json", ob).name
    log(f"G-OP: {op_path} sha256 {C.sha256_bytes(ob)} (before any test slot is routed)")
    gi = dict(floors_ready_before_layers=all(fr.values()), lambda_from_cal_and_fp_slots_only=bool(lam_ok),
              flags_hashed_at_G_OP=True)
    log(f"G-I: {gi}; the no-signal pass asserts the G-OP flag hashes before and after")
    if not all(gi.values()):
        raise SystemExit(f"G-I failed: {gi}")
    # ------------------------------------------------ arms
    res = {}
    for c in conds:
        arms = A.ARMS if c == "clean" else A.ARMS_DRIFT
        t = time.time()
        real, gchk = run_real(layers, c, arms, smoke)
        C.check_time(f"real slots {c}")
        log(f"real slots {c}: G-NC {all(v['pass_'] for v in gchk['G_NC'].values())}, G-SF "
            f"{all(v == 0 for v in gchk['G_SF'].values())}, G-S4 {all(v['pass_'] for v in gchk['G_S4'].values())} "
            f"({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        t = time.time()
        ns, nchk = run_ns(layers, c, arms, inp, stack, gstack, est, op10, smoke, frozen)
        log(f"no-signal {c}: G-NC batches failing {nchk['G_NC_violating_batches']}, G-SF violations "
            f"{nchk['G_SF_violations']}; arrays {len(ns)} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        if smoke:
            shapes = {f"{k[0]}|{k[1]}|{k[2]}": int(len(v["person"])) for k, v in list(ns.items())[:4]}
            log(f"smoke shapes: real arms {len(real)}, ns arrays (first 4) {shapes}")
            sc = SS.score(c, real, ns, {}, {"smoke": True})
            log(f"smoke scoring code path ran: keys {sorted(sc)}; H keys {sorted(sc['H'])}; holm keys {sorted(sc['holm'])}")
            res[c] = dict(gates=gchk, ns_gates=nchk)
            continue
        gates = {"G-S6": True, "G-R4": g4, "G-OP": True, "G-I": all(gi.values()),
                 "G-NC": all(v["pass_"] for v in gchk["G_NC"].values()) and nchk["G_NC_violating_batches"] == 0,
                 "G-S4": all(v["pass_"] for v in gchk["G_S4"].values()),
                 "G-SF": all(v == 0 for v in gchk["G_SF"].values()) and nchk["G_SF_violations"] == 0}
        extra = dict(SFR=soft_rates(layers, c), soft_confirms=gchk["soft_confirms"],
                     soft_confirms_per_task_DS=gchk["soft_confirms"].get("K0|DS", 0) / max(
                         int(real[("K0", "DS")]["task"].size / 5), 1) if ("K0", "DS") in real else None,
                     soft_confirms_per_hour_60_DS=60 * gchk["soft_confirms"].get("K0|DS", 0) / max(gchk["n_slots"], 1))
        C.check_time(f"scoring {c} (start)")
        t = time.time()
        res[c] = dict(score=SS.score(c, real, ns, extra, gates), gates=gates, gate_detail=gchk, ns_gates=nchk,
                      rule=c == "clean")
        C.check_time(f"scoring {c} (end)")
        log(f"scored {c} ({time.time() - t:.0f} s)")
        del real, ns
    if smoke:
        log(f"smoke done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")
        return
    summ = dict(card="F7.2.10 soft no-signal replay results (aggregates only)", card_master=C.M,
                masters=C.MASTERS, G_R4=dict(i=g4i, ii=g4ii, iii=g4iii), constants=consts,
                drift_run=drift_ok, operating_points_sha256=C.sha256_bytes(ob), layers=man,
                results={c: v for c, v in res.items()}, runtime_s=round(time.time() - t_start),
                peak_ram_gb=round(C.peak_gb(), 2))
    bad = privacy_path(summ)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    sb = C.jbytes(summ)
    p = C.write_once(C.RESULTS / "summary.json", sb)
    log(f"{p.name} written sha256 {C.sha256_bytes(sb)}; privacy check pass")
    h1 = res["clean"]["score"].get("H1")
    log(f"H1 (clean, DS): {None if h1 is None else {k: h1[k] for k in ('pass_', 'gates_pass', 'S5_pass')}}")
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


def flag_hashes(stack, gstack, layers) -> dict:
    """sha256 of the per-trial flags, the floors (M3b, DSb, DSa) and every layer's extra flags (G-I)."""
    def h(o):
        return C.sha256_bytes(C.jbytes(o))
    per = lambda st: {f"{k[0]}{k[1]}": {f: np.asarray(v[f]).tolist() for f in sorted(v) if f in
                                         ("base", "soft", "hard_b", "soft_a", "q10")} for k, v in sorted(st["per"].items())}
    return dict(epn_flags=h(per(stack)), grab_flags=h(per(gstack)),
                floors=h(dict(a=stack["rule"], b=stack["rule_b"], g=gstack["rule"], gb=gstack["rule_b"],
                              r=sorted((f"{k[0]}{k[1]}", v) for k, v in stack["rules_a"].items()),
                              e=(stack["e_min"], gstack["e_min"], stack["tau"], gstack["tau"]))),
                ext=h({f"{r}_{c}": sorted((f"{k[0]}_{k[1]}", e) for k, e in L_["ext"].items())
                       for (r, c), L_ in sorted(layers.items())}))


def lam_only_cal(lay, tr, full) -> bool:
    """G-I (prereg 6): the lambda inputs are only lay["cal"], lay["fp"] and the ErrP calibration pools. A refit on a
    copy of the layer with every test slot removed must give the same operating points, byte for byte."""
    stripped = dict(lay, subjects=[dict(s, test=[]) for s in lay["subjects"]])
    pools = {s["v"]: s["calibration_pool"] for s in tr["subjects"]}
    emg_idx = None if lay["condition"] == "clean" else L.pairing(lay["master"])[1]
    full2, _agg = SL.FIT.fit_one(stripped, pools, emg_idx)
    return C.jbytes(full2) == C.jbytes(full)


def floors_ready(stack, gstack) -> dict:
    """G-I: every floor the arms use exists before any layer is built."""
    rk = ("kind", "q", "floors", "ceils")
    ok = lambda r: isinstance(r, dict) and all(k in r for k in rk)
    return dict(M3b_epn=ok(stack["rule"]), DSb_epn=ok(stack["rule_b"]), M3b_grab=ok(gstack["rule"]),
                DSb_grab=ok(gstack["rule_b"]), DSa_rules=len(stack["rules_a"]) > 0 and all(
                    v is None or ok(v) for v in stack["rules_a"].values()),
                e_min=all(np.isfinite([stack["e_min"], gstack["e_min"]])),
                flags_per_trial=len(stack["per"]) > 0 and len(gstack["per"]) > 0)


def SC_rule(r: dict) -> dict:
    return dict(kind=r["kind"], q=r["q"], floors=r["floors"], ceils=r["ceils"])


if __name__ == "__main__":
    main()
