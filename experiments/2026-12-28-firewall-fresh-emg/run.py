"""F7.2.12 driver (prereg 7 order): G-S6 (pins, modules, raw archives) -> G-R5 (X_G, Kg T, F6.2.12 floors and
e_min reproduced on GRABMyo) and the wrist stacks at 2,048 / 512 / 204.8 Hz -> G-H (Flow headers) -> Flow session 1
(P_w, calibration flags) -> lambda from calibration slots -> G-OP (operating_points.json hashed before any
session-2 or session-3 trial is read) -> Flow sessions 2-3 -> layers, traces, G-I -> arms on real slots ->
no-signal inputs -> gates -> H1, Holm H2 -> report rows (rate row, sessions, Ozdemir) -> summary.
Our own code, Apache-2.0.

Run from the repo root (CPU only, one thread); see README.md and launch.sh:
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-28-firewall-fresh-emg/run.py [--smoke]
--smoke: reused and synthetic data only. The GRABMyo part runs in full (Tg 18, Kg 9: G-R5 is a real check;
--smoke-small-grab: Tg 4, Kg 2, one lambda); three GRABMyo Rg people (sessions 1-3)
stand in for the Flow people; one replicate; every no-signal kind on three slots of one v per rate; Ozdemir rows on
synthetic signals. The G-H check reads the Flow headers only (no .dat member). Writes only under
<bci-data>/derived/.../smoke/ (never results/).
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

import fe_common as C  # noqa: E402
import fe_core as K  # noqa: E402

C.load_earlier()

import fe_fit as FF  # noqa: E402
import fe_flow as FL  # noqa: E402
import fe_oz as OZ  # noqa: E402
import fe_replay as RP  # noqa: E402
import fe_score as SC  # noqa: E402

log = C.log


def h(o) -> str:
    return C.sha256_bytes(C.jbytes(o))


def model_view(m) -> dict:
    return dict(W=np.asarray(m.W).tolist(), b=np.asarray(m.b).tolist())


def fit_hash(gst: dict, S1: dict, people) -> str:
    """G-I: every fit, floor, threshold and lambda input of section 3 (stack per rate; per person P_w, baseline,
    calibration flags and DSa rule), as one hash."""
    st = {}
    for k, v in gst["variants"].items():
        st[k] = dict(rule=v["rule"], e_min=v["e_min"], tau=v.get("tau_off"), T=v.get("T_P"), T_X=v["T_X"],
                     rail=v["op10"]["rail"], theta=v["op10"]["theta"], spec=np.asarray(v["op10"]["spec"]).tolist(),
                     model=model_view(v["model"]))
    pp = {}
    for i, p in enumerate(people):
        for k, d in S1[p]["rates"].items():
            pp[f"{i}_{k}"] = dict(m=model_view(d["model"]), logb=np.asarray(d["logb"]).tolist(), rule_a=d["rule_a"],
                                  fl={f: np.asarray(d["fl_cal"][f]).tolist() for f in sorted(d["fl_cal"])})
    return h(dict(stack=st, s1=pp))


def test_flag_hash(S23: dict, layers: dict, people) -> str:
    pp = {}
    for i, p in enumerate(people):
        for k, d in S23[p]["rates"].items():
            pp[f"{i}_{k}"] = {f: np.asarray(d["fl"][f]).tolist() for f in sorted(d["fl"])}
    ext = {f"{r}_{k}": sorted((f"{a}_{b}", e) for (a, b), e in L_["ext"].items()) for (r, k), L_ in sorted(layers.items())}
    return h(dict(test=pp, ext=ext))


def stack_json(gst: dict) -> dict:
    out = {}
    for k, v in gst["variants"].items():
        o10 = v["op10"]
        out[k] = dict(lam_X=v["lam_X"], cv=v["cv"], n_windows=v["n_windows"], T_X=v["T_X"], rail=o10["rail"],
                      theta=o10["theta"], plaus_n_fit=o10["plaus"]["n"], plaus_mu=np.asarray(o10["plaus"]["mu"]).tolist(),
                      plaus_sd=np.asarray(o10["plaus"]["sd"]).tolist(), gate_fit=o10["fit"],
                      M3b=dict(kind=v["rule"]["kind"], q=v["rule"]["q"], floors=v["rule"]["floors"],
                               ceils=v["rule"]["ceils"]),
                      e_min=v["e_min"], n_T_spans=v["n_T"], n_K_spans=v["n_K"], tau_under_X=v["tau_X"][0])
        if k != "x28":
            out[k].update(lam_p=v["lam_p"], T_Pw=v["T_P"], tau_off=v["tau_off"], tau_exceed=v["tau_exceed"],
                          tau_n_rest=v["tau_n_rest"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="", help="smoke folder name under <OUT>/smoke/")
    ap.add_argument("--smoke-small-grab", action="store_true", help="smoke: Tg 4, Kg 2, one lambda")
    ap.add_argument("--smoke-tau", type=float, default=None,
                    help="smoke only: replace tau_off of every rate (to exercise the call paths)")
    args = ap.parse_args()
    smoke = args.smoke
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    C.route_logs()
    C._STATE["standin"] = smoke
    if args.smoke_tau is not None and not smoke:
        raise SystemExit("--smoke-tau needs --smoke")
    C._STATE["smoke_tau"] = args.smoke_tau
    if not smoke:
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    E = C.Earlier
    log(f"start smoke={smoke} smoke_tau={args.smoke_tau} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
        f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    C.log_script_hashes()
    pins = C.check_own_pins()
    ep = C.check_earlier_pins()
    log(f"G-S6 pins: {pins['n_pins']} card pins and {ep['n_earlier_pins']} earlier pins equal; wiki pins equal "
        f"{sum(pins['wiki_pins_equal'].values())} of {len(pins['wiki_pins_equal'])} (record)")
    imp = E.RTC.check_imports()
    log(f"G-S6 F7.2.9 imported files equal its freeze: {len(imp)}")
    t = time.time()
    raw = C.check_raw_archives(smoke)
    log(f"G-S6 raw archives: {raw} ({time.time() - t:.0f} s)")
    nat = C.Variant(K.WRIST, "2048").native_equal()
    log(f"rate mapping: 2,048 Hz devices equal the frozen GRABMyo devices {nat}; "
        + "; ".join(f"{r} Hz {K.rate_params(r)}" for r in K.RATES))
    if not all(nat.values()):
        raise SystemExit(f"native devices differ: {nat}")
    # ------------------------------------------------ G-R5 and the wrist stacks (reused GRABMyo only)
    t = time.time()
    gst = C.stage("grab_stack", FF.grab_stack, ("small" if args.smoke_small_grab else "full") if smoke else False)
    g5 = gst["G_R5"]
    log(f"G-R5: pass {g5['pass_']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not g5["pass_"] and not smoke:
        log("G-R5 FAILED: stop before any Flow signal is read")
        raise SystemExit(3)
    C.check_time("G-R5")
    taus = {k: v["tau_off"] for k, v in gst["variants"].items() if k != "x28"}
    feas = {k: bool(t <= 1.0) for k, t in taus.items()}
    log(f"tau_off per rate {taus} (Kg rest n {[gst['variants'][k]['tau_n_rest'] for k in taus]}); a value above 1 "
        f"is the CRC top (no call possible): feasible {feas}")
    if not all(feas.values()) and C._STATE.get("smoke_tau") is None:
        log("STOP: tau_off has no feasible CRC value at alpha_R 0.01 (amendment A1 tau set); "
            "every call would be blocked. No Flow signal is read. An amendment is needed (freeze.json).")
        raise SystemExit(7)
    # ------------------------------------------------ G-H (headers only)
    t = time.time()
    with zipfile.ZipFile(C.FLOW_ZIP) as zh:
        gh = K.header_check(zh)
    log(f"G-H Flow headers: {gh} ({time.time() - t:.0f} s; .hea members only)")
    if not gh["pass_"]:
        raise SystemExit("G-H failed: a Flow record is missing or has another shape")
    # ------------------------------------------------ ErrP side (reused)
    sm = E.TR.load_sampler()
    lab = E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    # ------------------------------------------------ Flow session 1 (calibration only)
    if smoke:
        sp = FF.old628("splits_grab.pkl")
        people = [int(p) for p in sp["R"][:3]]
        zf, base_fn = zipfile.ZipFile(C.EARLIER_GRAB_ZIP()), K.grab_base
        log(f"smoke: {len(people)} GRABMyo Rg people stand in for the Flow people (reused data)")
    else:
        people = list(K.FLOW_PEOPLE)
        zf, base_fn = zipfile.ZipFile(C.FLOW_ZIP), K.flow_base
    vs = FL.wrist_variants()
    S1 = {}
    t = time.time()
    for n, p in enumerate(people, 1):
        S1[p] = C.stage(f"flow/s1_p{p}", FL.session1, zf, p, gst, vs, base_fn)
        if n % 5 == 0 or smoke:
            log(f"session 1: {n}/{len(people)} people ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    C.check_time("session 1")
    reps = ["q0"] if smoke else list(K.MASTERS)
    standin = people if smoke else None
    lam_cal = {}
    for r in reps:
        for k in vs:
            lay, _ = RP.cal_layer(r, k, S1, gst, standin)
            pools = RP.pools_of(lay, sm, lab, scores)
            full, agg = RP.lam_fit(lay, pools)
            lam_cal[(r, k)] = dict(full=full, agg=agg, pools=pools)
    fh = fit_hash(gst, S1, people)
    opj = dict(card="F7.2.12 operating points (GRABMyo fits and Flow session 1 only)", stack=stack_json(gst),
               G_R5={k: v for k, v in g5.items()}, lambda_per_trace={f"{r}_{k}": d["agg"] for (r, k), d in lam_cal.items()},
               p_windows=dict(min=int(min(S1[p]["rates"][k]["n_p_windows"] for p in people for k in vs)),
                              max=int(max(S1[p]["rates"][k]["n_p_windows"] for p in people for k in vs))),
               DSa=dict(people_with_own_rule={k: int(sum(S1[p]["rates"][k]["rule_a"] is not None for p in people))
                                              for k in vs}, n_people=len(people)),
               fit_sha256=fh,
               lambda_full_sha256=h({f"{r}_{k}": d["full"] for (r, k), d in sorted(lam_cal.items())}))
    bad = K.privacy_path(opj)
    if bad:
        raise SystemExit(f"privacy check failed in operating_points.json at {bad}")
    ob = C.jbytes(opj)
    if smoke:
        (C.out_dir() / "operating_points_smoke.json").write_bytes(ob)
        op_name = "smoke"
    else:
        op_name = C.write_once(C.RESULTS / "operating_points.json", ob).name
    op_sha = C.sha256_bytes(ob)
    log(f"G-OP: {op_name} sha256 {op_sha}; fit sha256 {fh} (before any session-2 or session-3 trial is read)")
    # ------------------------------------------------ Flow sessions 2-3 (test)
    S23 = {}
    t = time.time()
    for n, p in enumerate(people, 1):
        S23[p] = C.stage(f"flow/s23_p{p}", FL.test_sets, zf, p, gst, vs, S1[p], base_fn)
        if n % 5 == 0 or smoke:
            log(f"sessions 2-3: {n}/{len(people)} people ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    C.check_time("sessions 2-3")
    fh_after_test = fit_hash(gst, S1, people)
    if fh_after_test != fh:
        raise SystemExit("G-I: a fit changed after the test sessions were read")
    layers, man, gi_all = {}, {}, []
    t = time.time()
    for k in vs:
        for r in reps:
            L_ = RP.build(r, k, S1, S23, gst, sm, lab, scores, lam_cal[(r, k)], standin)
            layers[(r, k)] = L_
            man[f"{r}_{k}"] = dict(layer=L_["sha"], trace=L_["trace_sha"])
            gi_all.append(L_["gi"])
            msg = f"layer {r} {k}: sha256 {L_['sha']}; checks {L_['checks']}; trace {L_['trace_checks']}; G-I {L_['gi']}"
            log(msg if smoke else msg + f"; counts {E.L.layer_counts(L_['lay'])}")
    log(f"layers and traces built ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    frozen = test_flag_hash(S23, layers, people)
    gi = dict(refit_without_test_equal=all(g["refit_without_test_equal"] for g in gi_all),
              refit_equal_G_OP=all(g["refit_equal_G_OP"] for g in gi_all),
              pools_equal_G_OP=all(g["pools_equal_G_OP"] for g in gi_all), fits_unchanged_after_test_read=bool(fh_after_test == fh))
    log(f"G-I fit hash at G-OP {fh}; after the session-2/3 read {fh_after_test}")
    log(f"G-I: {gi}; test flag hash {frozen} is checked before and after the no-signal pass")
    # ------------------------------------------------ arms, no-signal inputs, scores per rate
    res, rate_in = {}, {}
    for k in vs:
        t = time.time()
        real, gchk, sess = RP.run_real(layers, k, smoke)
        for a in real.values():
            a["sess"] = sess
        C.check_time(f"real slots {k}")
        log(f"real slots {k}: G-NC {all(v['pass_'] for v in gchk['G_NC'].values())}, G-SF "
            f"{all(v == 0 for v in gchk['G_SF'].values())}, G-S4 {all(v['pass_'] for v in gchk['G_S4'].values())} "
            f"({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        t = time.time()
        ns, nchk = RP.run_ns(layers, k, S1, S23, gst, smoke, frozen, lambda: test_flag_hash(S23, layers, people))
        fh_ns = fit_hash(gst, S1, people)
        log(f"G-I fit hash after the no-signal pass {k}: {fh_ns} (equal to G-OP: {fh_ns == fh})")
        if fh_ns != fh:
            raise SystemExit("G-I: a fit changed during the no-signal pass")
        log(f"no-signal {k}: G-NC batches failing {nchk['G_NC_violating_batches']}, G-SF violations "
            f"{nchk['G_SF_violations']}, source max error {nchk['source_max_err']:.2e}; arrays {len(ns)} "
            f"({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        ppl = np.unique(real[("K0", "DS")]["emg"]) if ("K0", "DS") in real else np.array(people)
        if not smoke and len(ppl) != 20:
            raise SystemExit(f"EMG bootstrap: {len(ppl)} Flow people hold slots, not 20")
        gates = {"G-S6": True, "G-R5": bool(g5["pass_"]), "G-H": bool(gh["pass_"]), "G-OP": True,
                 "G-I": all(gi.values()),
                 "G-NC": all(v["pass_"] for v in gchk["G_NC"].values()) and nchk["G_NC_violating_batches"] == 0,
                 "G-S4": all(v["pass_"] for v in gchk["G_S4"].values()),
                 "G-SF": all(v == 0 for v in gchk["G_SF"].values()) and nchk["G_SF_violations"] == 0}
        n_tasks = int(real[("K0", "DS")]["task"].size / 5) if ("K0", "DS") in real else 0
        extra = dict(SFR=RP.soft_rates(layers, k), SFR_DSa_floors=RP.soft_rates(layers, k, "soft_a"),
                     soft_confirms=gchk["soft_confirms"],
                     soft_confirms_per_task_DS=gchk["soft_confirms"].get("K0|DS", 0) / max(n_tasks, 1),
                     soft_confirms_per_hour_60_DS=60 * gchk["soft_confirms"].get("K0|DS", 0) / max(gchk["n_slots"], 1),
                     M_ACC=acc_rows(S23, people, k), G_S4=gchk["G_S4"])
        ruled = k == "w2048"
        reps_r = (50 if smoke else K.REPS) if ruled else (50 if smoke else K.REPS_REPORT)
        sc = SC.score(real, ns, ppl, gates, extra, reps=reps_r, reps_report=50 if smoke else K.REPS_REPORT,
                      ruled=ruled)
        if ruled:
            sc["report"]["sessions"] = {f"session_{s}": SC.lines_point(SC.subset(real, s), SC.subset(ns, s), ppl,
                                                                       50 if smoke else K.REPS_REPORT) for s in (2, 3)}
        res[k] = dict(score=sc, gates=gates, gate_detail=dict(G_NC=gchk["G_NC"], G_SF=gchk["G_SF"]), ns_gates=nchk)
        rate_in[k] = dict(NSU_per_kind=sc["report"]["NSU_per_kind"], SFR=extra["SFR"],
                          ratio=float(E.S.ratio_of(SC.sums2(real[("K0", "DS")], ppl)[0],
                                                   SC.sums2(real[("K0", "C10")], ppl)[0], "conf", "comp")(
                              np.ones((1, 16)))[0]) if ("K0", "DS") in real else None)
        C.check_time(f"scoring {k}")
        log(f"scored {k} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        del real, ns
    rate = SC.rate_row(rate_in)
    log(f"rate row: reading '{rate['reading']}'; NS7 called share under D10 {rate['NS7_called_share_D10']}")
    t = time.time()
    oz = C.stage("oz_rows", OZ.oz_rows, smoke)
    log(f"Ozdemir rows done ({time.time() - t:.0f} s)")
    if smoke:
        sc = res["w2048"]["score"]
        log(f"smoke scoring code path ran: keys {sorted(sc)}; H1 keys {sorted(sc.get('H1', {}))}; holm "
            f"{sorted(sc.get('holm', {}))}; report keys {sorted(sc['report'])}")
        log(f"smoke done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")
        return
    summ = dict(card="F7.2.12 fresh-EMG soft no-signal replay results (aggregates only)", card_master=K.M,
                masters=K.MASTERS, G_R5=g5, G_H=gh, G_I=gi, raw_archives=raw, operating_points_sha256=op_sha,
                layers=man, results=res, rate_row=rate, ozdemir=oz,
                emg_epn_107="blocked: RAR5 method 3, no decoder installed; not read (prereg 0.4)",
                runtime_s=round(time.time() - t_start), peak_ram_gb=round(C.peak_gb(), 2))
    bad = K.privacy_path(summ)
    if bad:
        raise SystemExit(f"privacy check failed at {bad}")
    sb = C.jbytes(summ)
    p = C.write_once(C.RESULTS / "summary.json", sb)
    log(f"{p.name} written sha256 {C.sha256_bytes(sb)}; privacy check pass")
    h1 = res["w2048"]["score"].get("H1")
    log(f"H1 (DS, 2,048 Hz): {None if h1 is None else {k: h1[k] for k in ('pass_', 'gates_pass', 'S5_pass')}}; "
        f"H2: {res['w2048']['score'].get('holm', {}).get('H2', {}).get('pass_')}")
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


def acc_rows(S23: dict, people, k: str) -> dict:
    """M-ACC and the spurious-call rate on rest test trials: pooled and the spread over people (no per-person row)."""
    a = [S23[p]["rates"][k]["acc"] for p in people]
    acc = np.array([x["n_right"] / x["n_act"] for x in a if x["n_act"]])
    spu = np.array([x["n_spurious"] / x["n_rest"] for x in a if x["n_rest"]])
    return dict(pooled_accuracy=sum(x["n_right"] for x in a) / max(sum(x["n_act"] for x in a), 1),
                accuracy_mean=float(acc.mean()), accuracy_min=float(acc.min()), accuracy_max=float(acc.max()),
                pooled_spurious=sum(x["n_spurious"] for x in a) / max(sum(x["n_rest"] for x in a), 1),
                spurious_max=float(spu.max()), n=len(a))


if __name__ == "__main__":
    main()
