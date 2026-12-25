"""F7.2.16 driver (prereg 7 order). Our own code, Apache-2.0.

Order (freeze.json N2):
  G-S6   pins (own, reused, code, F7.2.10 / F7.2.9 / F6.2.11 freezes), module hashes, RAR, manifest and each .mat
  G-E    file part: 107 files, no image under extracted/, reader code check (e7_core.reader_check)
  G-R9   the F7.2.10 clean reproduction (reused data only), before any EMG-EPN-107 value is read
  G-E    structure part: one whitelisted read per file (e7_read), counts of prereg 0.3; 200 Hz signal cached
  G-E2   rail per person on the STORED signal (amendments A1, A2), in the same read; stop if any person has none
  fits   P, P_-f and the calibration decode (G-F code checks)
  G-OP   lambda per cell (CF, P0) from calibration slots only; results/operating_points.json written and hashed
  test   decode of the test repetitions by P; layers, traces, G-I; arms (G-NC, G-SF, G-S4); no-signal pass
  sums   per-cluster count sums persisted under <OUT>/sets/ (a summary failure is rescored with --rescore)
  score  parts, H1-H3, Holm; privacy check; results/summary.json (write-once)

--smoke: at most 2 training-group people (the first and the last training-group file), replicate q0, 3 no-signal
slots of one v, 200 bootstrap reps; logs gates and counts only; writes nothing under results/.
--rescore: scores the persisted sums of a finished replay again (no data read); summary.json is write-once
(a new file gets the _<n> suffix).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e7_common as C  # noqa: E402
import e7_core as K  # noqa: E402
import e7_fit as FT  # noqa: E402
import e7_read as R  # noqa: E402
import e7_replay as RP  # noqa: E402
import e7_score as SC  # noqa: E402

log = C.log


def g_e_counts(info: list[dict]) -> dict:
    dev = [x["device"] for x in info]
    out = dict(files=len(info) == 107,
               structure=all(all(x["structure"].values()) for x in info),
               group_matches_layout=all(x["group_ok"] for x in info),
               devices=dev.count("myo") == 38 and dev.count("gForce") == 69,
               rate_matches_device=all((x["device"], x["fs"]) in (("myo", 200.0), ("gForce", 500.0)) for x in info),
               groups=sum(x["train"] for x in info) == 54,
               split_myo=sum(x["train"] for x in info if x["device"] == "myo") == 19 and
               sum(not x["train"] for x in info if x["device"] == "myo") == 19,
               split_gForce=sum(x["train"] for x in info if x["device"] == "gForce") == 35 and
               sum(not x["train"] for x in info if x["device"] == "gForce") == 34)
    out["pass_"] = all(out.values())
    return out


def g_e_smoke(info: list[dict]) -> dict:
    out = dict(structure=all(all(x["structure"].values()) for x in info),
               group_matches_layout=all(x["group_ok"] for x in info),
               rate_matches_device=all((x["device"], x["fs"]) in (("myo", 200.0), ("gForce", 500.0)) for x in info))
    out["pass_"] = all(out.values())
    return out


def read_one(k: int, gf, meta) -> dict:
    """Structure info of one file; the vocabulary repetitions cached at 200 Hz under <OUT>/sig/ (no metadata)."""
    rp = R.read_person(C.mat_path(gf), meta)
    so = R.structure_ok(rp)
    d = {"myo": 0, "gForce": 1}.get(rp["device"])
    info = dict(structure=so, device=rp["device"], fs=rp["fs"], group_ok=rp["group"] == gf[0],
                train=gf[0] == "training", d=d)
    if d is None or not all(so.values()):
        return info
    lab, rank, xs = R.used(rp)
    pl = K.plan(lab, rank)
    fx = [xs[i] for i in np.concatenate([pl["base"], pl["cal"]])]
    rc = K.rail_check(fx, rp["device"])            # G-E2 on the stored signal (A1, A2)
    mx = max(float(np.max(np.abs(x))) for x in fx)
    info.update(rail=rc["rail"], scale=rc["scale"], grid_ok=rc["grid_ok"], reach_1=mx >= 1.0, reach_099=mx >= 0.99)
    xs200 = [FT.sig200(x, d) for x in xs]
    C.save(C.out_dir() / "sig" / f"{k:03d}.pkl", dict(lab=lab, rank=rank, xs=xs200))
    info["short"] = bool(np.median([x.shape[0] for x in xs]) / rp["fs"] < 4.0)
    return info


def sig(k: int) -> dict:
    return C.load(C.out_dir() / "sig" / f"{k:03d}.pkl")


def ops_json(st: dict, sets: dict, lam: dict, fits: dict) -> dict:
    rule = st["rule"]
    out = dict(card="F7.2.16 operating points (calibration only; before any test repetition is decoded)",
               stack=dict(T_P=st["T"], tau_off_P=st["tau"], e_min=st["e_min"], lambda_p=st["lam_p"],
                          M3b_q=rule["q"], M3b_floors=dict(rule["floors"]), M3b_ceils=dict(rule["ceils"])),
               sets={})
    for d, members in sets.items():
        fs = [fits[d][j] for j in sorted(fits[d])]
        cells = {}
        for (dd, ri, mode), lc in lam.items():
            if dd != d:
                continue
            cells.setdefault(f"q{ri}", {})[mode] = dict(
                lam0=lc["full"]["lam0"], lam1=lc["full"]["lam1"], feasible_T0=lc["feasible_T0"],
                feasible_T1=lc["feasible_T1"], n_cal_called_T1=lc["agg"]["n_cal_called_T1"],
                n_cal_wrong_T1=lc["agg"]["n_cal_wrong_T1"], calibration_layer_sha256=lc["cal_sha"])
        out["sets"][K.SETS[d]] = dict(
            rail_unit_scale=sum(K.unit_scale(f["rail"]) for f in fs), rail_127=sum(f["rail"] == 127.0 for f in fs),
            P_sha256=C.sha256_bytes("".join(f["sha"]["P"] for f in fs).encode()),
            P_minus_f_sha256=C.sha256_bytes("".join("".join(f["sha"]["Pf"]) for f in fs).encode()),
            calibration_flags_sha256=C.sha256_bytes(C.jbytes([f["fl_cal"] for f in fs])),
            lambda_cells=cells)
    return out


def flag_hash_of(fits: dict, lam: dict):
    def fn() -> str:
        return C.sha256_bytes(C.jbytes(dict(
            flags=[[fits[d][j]["fl_cal"] for j in sorted(fits[d])] for d in sorted(fits)],
            lam={f"{d}|{ri}|{m}": lc["full"] for (d, ri, m), lc in sorted(lam.items())})))
    return fn


def rescore() -> None:
    top = C.load(C.OUT / "top.pkl")
    Ps = {d: C.load(C.OUT / "sets" / f"{K.SETS[d]}.pkl") for d in (0, 1)}
    log("rescore: persisted sums of both sets loaded (no data read)")
    finish(Ps, top, time.time(), smoke=False)


def finish(Ps: dict, top: dict, t_start: float, smoke: bool) -> None:
    reps, rr = (200, 200) if smoke else (K.REPS, K.REPS_REPORT)
    sc = SC.score_all(Ps, {d: top["gates"][K.SETS[d]] for d in Ps}, reps, rr)
    doc = SC.summary_doc(sc, dict(run=dict(top["run"], runtime_s=round(time.time() - t_start),
                                           peak_ram_gb=round(C.peak_gb(), 2))))
    bad = K.privacy_path(doc)
    if bad:
        log(f"privacy check FAILED at {bad}; nothing written (the sums are kept for --rescore)")
        raise SystemExit(5)
    b = C.jbytes(doc)
    if smoke:
        log(f"smoke: summary built and privacy check pass ({len(b)} bytes); H keys {sorted(sc['holm'])}; "
            f"gates {[(s, v['gates_pass']) for s, v in sc['sets'].items()]}")
        return
    p = C.write_once(C.RESULTS / "summary.json", b)
    log(f"{p.name} written sha256 {C.sha256_bytes(b)}; privacy check pass")
    for h, v in sc["holm"].items():
        log(f"{h}: {v['reading']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="")
    ap.add_argument("--rescore", action="store_true")
    args = ap.parse_args()
    smoke = args.smoke
    if args.rescore and smoke:
        raise SystemExit("--rescore is for the real run only")
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    E = C.load_earlier()
    C.route_logs()
    if not smoke:
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    log(f"start smoke={smoke} rescore={args.rescore} log={logp.name} pid={os.getpid()} "
        f"OMP={os.environ.get('OMP_NUM_THREADS')} HIP={os.environ.get('HIP_VISIBLE_DEVICES')} "
        f"CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    # ------------------------------------------------ G-S6
    C.log_script_hashes()
    pins = C.check_own_pins()
    n_earlier = C.check_earlier_pins()
    imp = E.RTC.check_imports()
    log(f"G-S6 pins: {pins['n_own']} own, {pins['n_reused']} reused, {pins['n_code']} code pins and {n_earlier} "
        f"earlier freeze pins equal; F7.2.9 imported files equal its freeze: {len(imp)}; wiki pins equal "
        f"{sum(pins['wiki_pins_equal'].values())} of {len(pins['wiki_pins_equal'])} (record)")
    if args.rescore:
        rescore()
        return
    files = C.file_list()
    train_idx = [k for k, gf in enumerate(files) if gf[0] == "training"]
    use = [train_idx[0], train_idx[-1]] if smoke else list(range(len(files)))
    raw = C.check_raw(smoke, wanted=[f"{files[k][0]}/{files[k][1]}/userData.mat" for k in use] if smoke else None)
    rc = K.reader_check((C.HERE / "e7_read.py").read_text(encoding="utf-8"))
    ge1 = dict(files_107=len(files) == 107 and raw["files_107"], no_image=raw["no_image"], reader_check=rc["pass_"])
    log(f"G-S6 raw: RAR {raw['rar']}, manifest {raw['manifest']} ({raw['manifest_lines']}), .mat equal "
        f"{raw['mat_equal']} ({raw['mat_checked']} checked); G-E file part {ge1}")
    if not (raw["pass_"] and all(ge1.values())):
        log("G-S6 / G-E FAILED: stop before any data read")
        raise SystemExit(3)
    # ------------------------------------------------ G-R9 (reused data only)
    t = time.time()
    g9 = C.stage("g_r9", RP.g_r9)
    log(f"G-R9: pass {g9['pass_']}; layers equal {g9['layers_equal']}; C10 T1 {g9['C10_T1_k']} / {g9['C10_T1_n']}, "
        f"DS T1 {g9['DS_T1_k']} / {g9['DS_T1_n']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not g9["pass_"]:
        log("G-R9 FAILED: stop before any EMG-EPN-107 value is read")
        raise SystemExit(3)
    C.check_time("G-R9")
    # ------------------------------------------------ stack (frozen EMG-EPN-612 values)
    inp = E.L.load_inputs()
    op10 = E.NC.old10("ops_epn")
    oe = E.ST.ops_epn()
    st = FT.stack(op10, oe, E.L.load_pickle("model_x.pkl")["model"], E.L.load_pickle("lam_p.pkl")["lam_p"])
    consts = dict(T_P_equal=st["T"] == float(inp["opP"]["T"]), tau_P_equal=st["tau"] == float(inp["opP"]["tau"]),
                  menu_index=oe["name"] == "M3b")
    log(f"stack constants {consts}")
    if not all(consts.values()):
        raise SystemExit(f"constants differ: {consts}")
    del inp
    sm, lab = E.TR.load_sampler(), E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    # ------------------------------------------------ G-E structure part (one whitelisted read per file)
    meta = C.load_meta()
    t = time.time()
    info = {}
    for k in use:
        info[k] = C.stage(f"read_{k}", read_one, k, files[k], meta)
        C.check_time("read")
    ge = g_e_smoke(list(info.values())) if smoke else g_e_counts([info[k] for k in use])
    sets = {d: [k for k in use if info[k]["d"] == d] for d in (0, 1)}
    sets = {d: v for d, v in sets.items() if v}
    log(f"G-E structure: {ge}; files per set {[(K.SETS[d], len(v)) for d, v in sets.items()]}; training group "
        f"{sum(info[k]['train'] for k in use)}; 3 s repetitions {sum(info[k].get('short', False) for k in use)} "
        f"({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not ge["pass_"]:
        log("G-E FAILED: stop")
        raise SystemExit(3)
    ra = [info[k].get("rail") for k in use]
    gfk = [k for k in use if info[k]["device"] == "gForce"]
    ge2 = dict(decided=all(r is not None for r in ra),
               unit_grid_ok_myo=all(info[k].get("grid_ok", False) for k in use
                                    if info[k].get("scale") == "unit" and info[k]["device"] == "myo"),
               gForce_off_grid_rail_1=sum(info[k].get("rail") == 1.0 for k in gfk),
               gForce_any_abs_ge_1=any(info[k].get("reach_1", False) for k in gfk),        # A2, report only
               gForce_any_abs_ge_099=any(info[k].get("reach_099", False) for k in gfk),    # A2, report only
               rail_unit_scale=sum(K.unit_scale(r) for r in ra), rail_127=sum(r == 127.0 for r in ra),
               per_set={K.SETS[d]: dict(unit=sum(K.unit_scale(info[k].get("rail")) for k in v),
                                        int8=sum(info[k].get("rail") == 127.0 for k in v)) for d, v in sets.items()})
    excl = {K.SETS[d]: sum(info[k].get("rail") is None for k in v) for d, v in sets.items()}
    ge2["excluded_per_set"] = excl                                                       # A3
    ge2["myo_decided"] = all(info[k].get("rail") is not None for k in use if info[k]["device"] == "myo")
    log(f"G-E2 (stored signal, A1-A3): {ge2}")
    if not (ge2["myo_decided"] and ge2["unit_grid_ok_myo"]):
        log("G-E2 FAILED: a Myo person has no rail; stop for an amendment")
        raise SystemExit(3)
    elig = {d: [j for j, k in enumerate(ks) if info[k].get("rail") is not None] for d, ks in sets.items()}
    if not smoke and any(len(e) < 16 for e in elig.values()):      # smoke: 1 person per set
        raise SystemExit("G-E2: fewer than 16 eligible people in a set")
    if not smoke:
        RP.ELIGIBLE.update({d: e for d, e in elig.items() if len(e) < len(sets[d])})
    log(f"A3: excluded (structurally unusable, no G-E2 scale) per set {excl}; eligible per set "
        f"{[(K.SETS[d], len(e)) for d, e in elig.items()]}")
    # ------------------------------------------------ fits, G-F
    t = time.time()
    fits = {d: {} for d in sets}
    for d, ks in sets.items():
        for j, k in enumerate(ks):
            if j not in elig[d]:
                continue
            s = sig(k)
            fits[d][j] = C.stage(f"fit_{d}_{j}", FT.person_fit, d, j, s["lab"], s["rank"], s["xs"], st,
                                 info[k]["rail"])
            C.check_time("fits")
    allf = [f for d in fits for f in fits[d].values()]
    log(f"fits done ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    gf = dict(plan=all(all(f["plan_ok"].values()) for f in allf), folds=all(all(f["G_F"].values()) for f in allf))
    log(f"G-F: {gf}")
    if not all(gf.values()):
        raise SystemExit(f"G-F failed: {gf}")
    # ------------------------------------------------ G-OP
    reps = [0] if smoke else list(range(5))
    ppl = {d: elig[d] for d in sets} if smoke else {d: None for d in sets}
    lam = {}
    for d in sets:
        for ri in reps:
            for mode in K.MODES:
                lam[(d, ri, mode)] = RP.lam_cal(d, ri, mode, fits[d], st, sm, lab, scores, ppl[d])
    opj = ops_json(st, sets, lam, fits)
    bad = K.privacy_path(opj)
    if bad:
        raise SystemExit(f"privacy check failed in operating_points.json at {bad}")
    ob = C.jbytes(opj)
    if smoke:
        (C.out_dir() / "operating_points_smoke.json").write_bytes(ob)
        op_name = "smoke"
    else:
        op_name = C.write_once(C.RESULTS / "operating_points.json", ob).name
    flag_hash = flag_hash_of(fits, lam)
    frozen = flag_hash()
    log(f"G-OP: {op_name} sha256 {C.sha256_bytes(ob)}; flag and lambda sha256 {frozen}; lambda cells "
        f"{len(lam)}, T1 feasible {sum(v['feasible_T1'] for v in lam.values())} (before any test repetition is "
        f"decoded)")
    # ------------------------------------------------ test decode, layers, arms, no-signal pass
    Ps, gates = {}, {}
    for d, ks in sets.items():
        t = time.time()
        tst = {j: C.stage(f"test_{d}_{j}", FT.person_test, fits[d][j], sig(k)["lab"], sig(k)["rank"], sig(k)["xs"],
                          st) for j, k in enumerate(ks) if j in elig[d]}
        log(f"{K.SETS[d]}: test repetitions decoded ({time.time() - t:.0f} s)")
        t = time.time()
        layers = {}
        for ri in reps:
            for mode in K.MODES:
                layers[(ri, mode)] = RP.build(d, ri, mode, fits[d], tst, st, sm, lab, scores, lam[(d, ri, mode)],
                                              ppl[d])
            C.check_time(f"layers {K.SETS[d]}")
        gi = all(all(L_["gi"].values()) for L_ in layers.values())
        log(f"{K.SETS[d]}: layers and traces built, checks pass, G-I {gi} ({time.time() - t:.0f} s, peak RAM "
            f"{C.peak_gb():.2f} GB)")
        real, rg = {}, {}
        for mode in K.MODES:
            r_, g_ = RP.run_real(layers, mode, smoke)
            real.update({(mode,) + key: v for key, v in r_.items()})
            rg[mode] = g_
        log(f"{K.SETS[d]}: real slots G-NC {all(g['G_NC'] for g in rg.values())}, G-SF "
            f"{all(g['G_SF'] for g in rg.values())}, G-S4 {all(g['G_S4'] for g in rg.values())}; slots "
            f"{rg['CF']['n_slots']}, called {rg['CF']['n_called']}")
        t = time.time()
        sig_of = {j: (lambda k=k: sig(k)["xs"]) for j, k in enumerate(ks) if j in elig[d]}
        ns, nchk = RP.run_ns(d, layers, fits[d], tst, lambda j: sig_of[j](), st, smoke, frozen, flag_hash)
        log(f"{K.SETS[d]}: no-signal inputs {nchk['inputs']}, G-NC batches failing {nchk['G_NC_violating_batches']}, "
            f"G-SF violations {nchk['G_SF_violations']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        g = {"G-S6": True, "G-E": True, "G-E2": True, "G-R9": True, "G-F": True, "G-OP": True, "G-I": gi,
             "G-NC": all(x["G_NC"] for x in rg.values()) and nchk["G_NC_violating_batches"] == 0,
             "G-SF": all(x["G_SF"] for x in rg.values()) and nchk["G_SF_violations"] == 0,
             "G-S4": all(x["G_S4"] for x in rg.values())}
        train = np.array([info[ks[j]]["train"] for j in elig[d]], bool)       # eligible order (A3)
        lamx = {mode: dict(lambda_cells=sum(1 for (dd, _r, m) in lam if dd == d and m == mode),
                           lambda_T1_infeasible_cells=sum(not v["feasible_T1"] for (dd, _r, m), v in lam.items()
                                                          if dd == d and m == mode)) for mode in K.MODES}
        extra = dict(**{"lambda": lamx}, M_ACC=SC.m_acc([tst[j]["acc"] for j in tst]), SFR=RP.soft_rates(layers, "CF"),
                     counts=dict(emg_clusters=len(elig[d]), excluded=len(ks) - len(elig[d]),
                                 emg_clusters_with_slots=int(len(np.unique(
                         real[("CF", "K0", "A")]["emg"]))) if ("CF", "K0", "A") in real else 0,
                         training_group=int(train.sum()), with_3s_repetitions=sum(info[k].get("short", False)
                                                                                for k in ks),
                         soft_confirms_DS=rg["CF"]["soft_confirms"].get("K0|DS", 0)))
        P = RP.persist(d, real, ns, train, extra, elig[d])
        if smoke:
            log(f"{K.SETS[d]}: sums built ({len(P['real'])} real, {len(P['ns'])} no-signal keys); gates {g}")
        else:
            C.save(C.OUT / "sets" / f"{K.SETS[d]}.pkl", P)
            log(f"{K.SETS[d]}: sums persisted (sha256 {C.sha256_file(C.OUT / 'sets' / f'{K.SETS[d]}.pkl')}); "
                f"gates {g}")
        Ps[d], gates[K.SETS[d]] = P, g
        del layers, real, ns
        C.check_time(f"set {K.SETS[d]}")
    top = dict(gates=gates, run=dict(G_R9=g9, G_E=ge, G_E_file=ge1, G_E2=ge2, G_F=gf,
                                    operating_points_sha256=C.sha256_bytes(ob),
                                    flag_and_lambda_sha256=frozen, n_replicates=len(reps)))
    if not smoke:
        C.save(C.OUT / "top.pkl", top)
    finish(Ps, top, t_start, smoke)
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
