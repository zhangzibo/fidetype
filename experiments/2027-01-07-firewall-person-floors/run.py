"""F7.2.21 driver (prereg 7 order). Our own code, Apache-2.0.

Order:
  G-S6   pins (own, reused, the F7.2.16 own and code pins, the F7.2.10 / F7.2.9 / F6.2.11 freezes), module hashes,
         RAR, manifest and each .mat
  G-E    file part: 107 files, no image; reader code checks (e7_core.reader_check on e7_read, pfl_core.reader_check
         on pfl_read)
  G-R9   the F7.2.10 clean reproduction (reused data only), before any EMG-EPN-107 value is read
  G-E    training part of the 54 training-group files (e7_read, unchanged); G-E2 rail (F7.2.16 A1-A3)
  G-R10  P and P_-f byte-equal to the F7.2.16 fit files; G-F
  rules  span pools, own floors, PF / G1 / R3 / OWN; G-BAT: admission battery and fallback, logged before G-OP
  G-OP   lambda per cell (CF); results/operating_points.json written and hashed; only then the testing part opens
  test   testing part (training-group files only), decode, rules' flags, held-out battery; layers, traces, G-I;
         arms (G-NC, G-SF, G-S4, G-SUB); no-signal pass
  sums   per-cluster count sums persisted under <OUT>/sets/ (a summary failure is rescored with --rescore)
  score  parts, H1-H3, Holm; privacy check; results/summary.json (write-once)

--smoke: every training part is read (devices, j, G-E2), 3 people are fitted, replicate q0, the no-signal
pass on one v (all its called active slots), 200 bootstrap reps; writes nothing
under results/. A smoke reads NO testing-part value: it opens the testing part for the structure check only
(shapes, label counts, booleans logged) and then uses the person's training-part repetitions as a stand-in.
--rescore: scores the persisted sums again (no data read); summary.json is write-once. With --smoke --smoke-tag
<tag> it rescores the sums that smoke persisted (nothing written under results/).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pfl_common as C  # noqa: E402
import pfl_core as P  # noqa: E402
import pfl_fit as F  # noqa: E402
import pfl_read as RD  # noqa: E402
import pfl_replay as RPL  # noqa: E402
import pfl_score as SC  # noqa: E402

log = C.log


def write_pid() -> None:
    C.OUT.mkdir(parents=True, exist_ok=True)
    (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")


def finish(Ps: dict, top: dict, t_start: float, smoke: bool) -> None:
    reps, rr = (200, 200) if smoke else (P.REPS, P.REPS_REPORT)
    sc = SC.score_all(Ps, {d: top["gates"][P.SETS[d]] for d in Ps}, reps, rr)
    doc = SC.summary_doc(sc, dict(run=dict(top["run"], runtime_s=round(time.time() - t_start),
                                           peak_ram_gb=round(C.peak_gb(), 2))))
    bad = C.X.K7.privacy_path(doc)
    if bad:
        log(f"privacy check FAILED at {bad}; nothing written (the sums are kept for --rescore)")
        raise SystemExit(5)
    b = C.X.C7.jbytes(doc)
    if smoke:
        log(f"smoke: summary built and privacy check pass ({len(b)} bytes); H keys {sorted(sc['holm'])}; gates "
            f"{[(s, v['gates_pass']) for s, v in sc['sets'].items()]}")
        return
    p = C.write_once(C.RESULTS / "summary.json", b)
    log(f"{p.name} written sha256 {C.sha256_bytes(b)}; privacy check pass")
    for h, v in sc["holm"].items():
        log(f"{h}: {v['reading']} ({v['label']})")


def rescore(t_start: float, smoke: bool) -> None:
    base = C.out_dir()                      # OUT, or OUT/smoke/<tag> for a tagged smoke that persisted its sums
    top = C.load(base / "top.pkl")
    Ps = {d: C.load(base / "sets" / f"{P.SETS[d]}.pkl") for d in (0, 1)}
    log(f"rescore: persisted sums of both sets loaded (no data read); sha256 "
        f"{[C.sha256_file(base / 'sets' / f'{P.SETS[d]}.pkl') for d in (0, 1)]}")
    finish(Ps, top, t_start, smoke=smoke)


def g_e_counts(info: dict, smoke: bool) -> dict:
    xs = list(info.values())
    out = dict(structure=all(all(x["structure"].values()) for x in xs),
               group_matches_layout=all(x["group_ok"] for x in xs),
               rate_matches_device=all((x["device"], x["fs"]) in (("myo", 200.0), ("gForce", 500.0)) for x in xs))
    if not smoke:
        dev = [x["device"] for x in xs]
        out.update(files=len(xs) == 54, devices=dev.count("myo") == P.N_TRAIN[0] and
                   dev.count("gForce") == P.N_TRAIN[1])
    out["pass_"] = all(out.values())
    return out


def ops_json(st: dict, lam: dict, RULES: dict, adm: dict) -> dict:
    out = dict(card="F7.2.21 operating points (training part only; before the testing part is opened)",
               stack=dict(T_P=st["T"], tau_off_P=st["tau"], e_min=st["e_min"], lambda_p=st["lam_p"],
                          M3b_q=st["rule"]["q"]), sets={})
    for d in RULES:
        cells = {}
        for (dd, ri), lc in lam.items():
            if dd == d:
                cells[f"q{ri}"] = dict(lam0=lc["full"]["lam0"], lam1=lc["full"]["lam1"],
                                       feasible_T0=lc["feasible_T0"], feasible_T1=lc["feasible_T1"],
                                       calibration_layer_sha256=lc["cal_sha"])
        js = sorted(RULES[d])
        out["sets"][P.SETS[d]] = dict(
            rules_sha256=C.sha256_bytes(C.X.C7.jbytes([RULES[d][j] for j in js])),
            admission=adm[d], lambda_cells=cells)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="")
    ap.add_argument("--rescore", action="store_true")
    args = ap.parse_args()
    smoke = args.smoke
    if args.rescore and smoke and not args.smoke_tag:
        raise SystemExit("a smoke rescore needs the --smoke-tag of a smoke that persisted its sums")
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    X = C.load_f716()
    K7, C7, FT, RP, E = X.K7, X.C7, X.FT, X.RP, X.E
    SC.bind(K7)
    if not smoke:
        write_pid()
    log(f"start smoke={smoke} rescore={args.rescore} log={logp.name} pid={os.getpid()} "
        f"OMP={os.environ.get('OMP_NUM_THREADS')} HIP={os.environ.get('HIP_VISIBLE_DEVICES')} "
        f"CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    # ------------------------------------------------ G-S6
    C.log_script_hashes()
    pins = C.check_own_pins()
    p716 = C7.check_own_pins()
    n_earlier = C7.check_earlier_pins()
    imp = E.RTC.check_imports()
    log(f"G-S6 pins: {pins['n_own']} own and {pins['n_reused']} reused pins equal; F7.2.16 {p716['n_own']} own, "
        f"{p716['n_code']} code pins and {n_earlier} earlier freeze pins equal; F7.2.9 imports {len(imp)}; wiki pins "
        f"equal {sum(pins['wiki_pins_equal'].values())} of {len(pins['wiki_pins_equal'])} (record)")
    if args.rescore:
        rescore(t_start, smoke)
        return
    files = C7.file_list()
    train_k = [k for k, gf in enumerate(files) if gf[0] == "training"]
    use = train_k                    # the smoke reads every training part too (devices and j), but fits 3 people
    raw = C7.check_raw(False)
    rc7 = K7.reader_check((C.F716 / "e7_read.py").read_text(encoding="utf-8"))
    rcp = P.reader_check((C.HERE / "pfl_read.py").read_text(encoding="utf-8"))
    ge1 = dict(files_107=len(files) == 107 and raw["files_107"], no_image=raw["no_image"],
               reader_check_training=rc7["pass_"], reader_check_testing=rcp["pass_"], gate_closed=not RD.GATE["open"])
    log(f"G-S6 raw: RAR {raw['rar']}, manifest {raw['manifest']}, .mat equal {raw['mat_equal']} "
        f"({raw['mat_checked']} checked); G-E file part {ge1}")
    if not (raw["pass_"] and all(ge1.values())):
        log("G-S6 / G-E FAILED: stop before any data read")
        raise SystemExit(3)
    # ------------------------------------------------ G-R9 (reused data only)
    t = time.time()
    g9 = C.stage("g_r9", RP.g_r9)
    log(f"G-R9: pass {g9['pass_']}; C10 T1 {g9['C10_T1_k']} / {g9['C10_T1_n']}, DS T1 {g9['DS_T1_k']} / "
        f"{g9['DS_T1_n']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not g9["pass_"]:
        log("G-R9 FAILED: stop before any EMG-EPN-107 value is read")
        raise SystemExit(3)
    # ------------------------------------------------ the frozen stack
    inp = E.L.load_inputs()
    op10 = E.NC.old10("ops_epn")
    oe = E.ST.ops_epn()
    st = FT.stack(op10, oe, E.L.load_pickle("model_x.pkl")["model"], E.L.load_pickle("lam_p.pkl")["lam_p"])
    consts = dict(T_P_equal=st["T"] == float(inp["opP"]["T"]), tau_P_equal=st["tau"] == float(inp["opP"]["tau"]),
                  menu_index=oe["name"] == "M3b", q=float(st["rule"]["q"]) == P.SOFT_Q)
    log(f"stack constants {consts}")
    if not all(consts.values()):
        raise SystemExit(f"constants differ: {consts}")
    del inp
    sm, lab = E.TR.load_sampler(), E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    pooled = st["rule"]
    GI = E.N.GI
    # ------------------------------------------------ training part, G-E, G-E2
    meta = X.META
    t = time.time()
    rd = {k: C.stage(f"read_{k}", F.read_training, k, files[k], meta) for k in use}
    info = {k: rd[k]["info"] for k in use}
    ge = g_e_counts(info, smoke)
    log(f"G-E training part: {ge} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not ge["pass_"]:
        raise SystemExit(3)
    off = {d: K7.N_SET[d] - K7.N_TRAIN[d] for d in (0, 1)}          # F7.2.16 j of the training-group people
    jk = {0: {}, 1: {}}
    pos = {0: 0, 1: 0}
    for k in train_k:
        dd = info[k]["d"]
        jk[dd][off[dd] + pos[dd]] = k
        pos[dd] += 1
    excl = {P.SETS[d]: sum(info[k].get("rail") is None for k in v.values()) for d, v in jk.items()}
    myo_ok = all(info[k].get("rail") is not None for k in jk[0].values())
    elig = {d: sorted(j for j, k in v.items() if info[k].get("rail") is not None) for d, v in jk.items()}
    ge2 = dict(myo_decided=myo_ok, excluded_per_set=excl,
               eligible_expected=all(len(elig[d]) == P.N_ELIG[d] for d in (0, 1)))
    log(f"G-E2 (F7.2.16 A1-A3): {ge2}; eligible {[(P.SETS[d], len(e)) for d, e in elig.items()]}")
    if not (myo_ok and ge2["eligible_expected"]):
        raise SystemExit("G-E2 failed: stop")
    sets = {d: e for d, e in elig.items() if e}
    if smoke:                        # 3 people: the first Myo, the first and the last G-Force eligible person
        sets = {0: elig[0][:1], 1: [elig[1][0], elig[1][-1]]}
        log(f"smoke people per set {[(P.SETS[d], len(v)) for d, v in sets.items()]}")
    # ------------------------------------------------ fits, G-R10, G-F
    t = time.time()
    FIT, r10 = {d: {} for d in sets}, {}
    for d, js in sets.items():
        for j in js:
            k = jk[d][j]
            FIT[d][j] = C.stage(f"fit_{d}_{j}", FT.person_fit, d, j, rd[k]["lab"], rd[k]["rank"], rd[k]["xs"], st,
                                info[k]["rail"])
            r10[(d, j)] = F.g_r10(FIT[d][j], d, j)
            C.check_time("fits")
    allf = [f for d in FIT for f in FIT[d].values()]
    gf = dict(plan=all(all(f["plan_ok"].values()) for f in allf), folds=all(all(f["G_F"].values()) for f in allf))
    log(f"G-R10: {sum(r10.values())} of {len(r10)} fits byte-equal to F7.2.16; G-F {gf} ({time.time() - t:.0f} s)")
    if not (all(r10.values()) and all(gf.values())):
        log("G-R10 / G-F FAILED: stop")
        raise SystemExit(3)
    # ------------------------------------------------ span pools, rules, admission battery (G-BAT)
    t = time.time()
    SP = {d: {j: C.stage(f"span_{d}_{j}", F.span_pool, FIT[d][j], rd[jk[d][j]]["lab"], rd[jk[d][j]]["rank"],
                         rd[jk[d][j]]["xs"], st) for j in js} for d, js in sets.items()}
    RULES, ADM, BAT, adm = {}, {}, {}, {}
    for d, js in sets.items():
        RULES[d], ADM[d], BAT[d] = {}, {}, {}
        for j in js:
            rules = F.person_rules(pooled, SP[d][j], P.loo_pool({i: SP[d][i]["F"] for i in js}, j))
            k = jk[d][j]
            src = P.battery_src(rd[k]["lab"], rd[k]["rank"], "admission")
            BAT[d][j] = C.stage(f"bat_{d}_{j}", F.battery, d, j, FIT[d][j], rd[k]["xs"], src, st, rules, "pfl_bat")
            ADM[d][j] = F.admit(BAT[d][j], rules)
            rules = dict(rules, PF=ADM[d][j]["PF"])
            if not P.is_looser(rules["PF"], pooled):
                raise SystemExit("G-SUB (code part): a PF rule is tighter than the pooled rule")
            RULES[d][j] = rules
            C.check_time("batteries")
        reasons = [ADM[d][j]["reason"] for j in js]
        adm[d] = dict(eligible=len(js), admitted=reasons.count("admitted"),
                      fallback_few_spans=reasons.count("few spans"), fallback_lost_flags=reasons.count("lost flags"),
                      g1_fallback=sum(RULES[d][j]["g1_fallback"] for j in js),
                      spans_min=int(min(SP[d][j]["n_spans"] for j in js)),
                      spans_median=float(np.median([SP[d][j]["n_spans"] for j in js])),
                      battery_sub_violations=sum(v["sub_violations"] for j in js for v in BAT[d][j].values()))
    gbat = all(len(BAT[d]) == len(sets[d]) for d in sets) and all(a["battery_sub_violations"] == 0 for a in adm.values())
    log(f"G-BAT (before G-OP): {gbat}; admission {adm} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not gbat:
        raise SystemExit(3)
    # ------------------------------------------------ G-OP
    reps = [0] if smoke else list(range(5))
    ppl = {d: sets[d] for d in sets} if smoke else {d: None for d in sets}
    lam = {(d, ri): RPL.lam_cal(d, ri, FIT[d], st, sm, lab, scores, sets[d], ppl[d]) for d in sets for ri in reps}
    opj = ops_json(st, lam, RULES, adm)
    bad = K7.privacy_path(opj)
    if bad:
        raise SystemExit(f"privacy check failed in operating_points.json at {bad}")
    ob = C7.jbytes(opj)
    if smoke:
        (C.out_dir() / "operating_points_smoke.json").write_bytes(ob)
        op_name = "smoke"
    else:
        opp = C.write_once(C.RESULTS / "operating_points.json", ob)
        op_name = opp.name
        if opp.name != "operating_points.json" and (C.RESULTS / "operating_points.json").read_bytes() != ob:
            log(f"G-OP FAILED on resume: {opp.name} differs from operating_points.json; stop")
            raise SystemExit(3)

    def flag_hash() -> str:
        return C.sha256_bytes(C7.jbytes(dict(rules={f"{d}|{j}": RULES[d][j] for d in sorted(RULES)
                                                    for j in sorted(RULES[d])},
                                             lam={f"{d}|{ri}": lc["full"] for (d, ri), lc in sorted(lam.items())})))
    frozen = flag_hash()
    log(f"G-OP: {op_name} sha256 {C.sha256_bytes(ob)}; rules and lambda sha256 {frozen}; lambda cells {len(lam)}, "
        f"T1 feasible {sum(v['feasible_T1'] for v in lam.values())} (before the testing part is opened)")
    RD.GATE["open"] = True
    # ------------------------------------------------ testing part, layers, arms, no-signal pass
    Ps, gates = {}, {}
    for d, js in sets.items():
        t = time.time()
        TST, HB, XT, tshape, grid = {}, {}, {}, [], []
        for j in js:
            k = jk[d][j]
            if smoke:            # shapes, labels and booleans only (no EMG value is kept)
                tr = F.read_testing(files[k], meta, shapes_only=True)
            else:
                tr = C.stage(f"tread_{d}_{j}", F.read_testing, files[k], meta)
            ts = dict(structure=all(tr["structure"].values()), **P.test_part_ok(tr["lab"], tr["rank"]))
            tshape.append(ts)
            if not all(ts.values()):                 # stop before this file is decoded
                log(f"G-E testing part FAILED for a file of {P.SETS[d]}: {ts}; stop before decoding")
                raise SystemExit(3)
            if smoke:            # no testing-part value is decoded in a smoke: the training part stands in
                lt, rt, xt = rd[k]["lab"], rd[k]["rank"], rd[k]["xs"]
                del tr
            else:
                grid.append(P.on_grid(tr["xs"], info[k]["scale"], info[k]["grid_ok"]))
                lt, rt, xt = tr["lab"], tr["rank"], [FT.sig200(a, d) for a in tr["xs"]]
            XT[j] = xt
            TST[j] = C.stage(f"test_{d}_{j}", F.person_test, d, FIT[d][j], lt, rt, xt, st, RULES[d][j])
            HB[j] = C.stage(f"hb_{d}_{j}", F.battery, d, j, FIT[d][j], xt, P.battery_src(lt, rt, "heldout"), st,
                            RULES[d][j], "pfl_bat2")
            C.check_time(f"testing part {P.SETS[d]}")
        tok = all(all(x.values()) for x in tshape)
        log(f"{P.SETS[d]}: testing part structure {tok} ({len(tshape)} files; shapes and booleans only in a smoke); "
            f"decoded {'(training stand-in) ' if smoke else ''}({time.time() - t:.0f} s)")
        if not tok:
            raise SystemExit("G-E testing part failed")
        tgrid = dict(on_grid=all(v is not False for v in grid) if not smoke else None,
                     clusters_with_grid_rule=sum(v is not None for v in grid), clusters_off_grid=sum(v is False for v in grid))
        log(f"{P.SETS[d]}: testing-part grid (prereg 3, report) {tgrid if not smoke else 'not computed in a smoke'}")
        t = time.time()
        layers = {ri: RPL.build(d, ri, FIT[d], TST, st, sm, lab, scores, lam[(d, ri)], sets[d], ppl[d]) for ri in reps}
        gi = all(all(L_["gi"].values()) for L_ in layers.values())
        short = sum(L_["short_error_reserve_active"] for L_ in layers.values())
        called_act = sum(sl["called"] and not sl["is_rest"] for L_ in layers.values() for cx in L_["ctx"]
                         for sl in cx["slots"])
        log(f"{P.SETS[d]}: layers and traces built, G-I {gi}; called active slots {called_act}, with no ErrP error "
            f"reserve {short} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        real, rg = RPL.run_real(layers, smoke)
        log(f"{P.SETS[d]}: real slots G-NC {rg['G_NC']}, G-SF {rg['G_SF']}, G-S4 {rg['G_S4']}, G-SUB violations "
            f"{rg['G_SUB_violations']}; slots {rg['n_slots']}, called {rg['n_called']}")
        t = time.time()
        ns, nchk = RPL.run_ns(d, layers, FIT[d], TST, lambda j: XT[j], st, RULES[d], smoke, frozen, flag_hash)
        log(f"{P.SETS[d]}: no-signal inputs {nchk['inputs']}, G-NC batches failing {nchk['G_NC_violating_batches']}, "
            f"G-SF violations {nchk['G_SF_violations']}, G-SUB violations {nchk['G_SUB_violations']} "
            f"({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        gsub = rg["G_SUB_violations"] + nchk["G_SUB_violations"] + sum(TST[j]["sub_violations"] for j in js) + \
            sum(v["sub_violations"] for j in js for v in HB[j].values())
        if gsub:
            log(f"G-SUB FAILED: {gsub} violations; stop")
            raise SystemExit(3)
        g = {"G-S6": True, "G-E": True, "G-E2": True, "G-R9": True, "G-R10": True, "G-F": True, "G-BAT": True,
             "G-OP": True, "G-SUB": True, "G-I": gi,
             "G-NC": rg["G_NC"] and nchk["G_NC_violating_batches"] == 0,
             "G-SF": rg["G_SF"] and nchk["G_SF_violations"] == 0, "G-S4": rg["G_S4"]}
        log(f"{P.SETS[d]}: A1 extra tier-A leaks per arm (no-reserve, no flag, reached the ErrP read) "
            f"{nchk['a1_extra_tier_A']}")
        extra = extras(d, js, SP, TST, HB, BAT, adm, layers, rg, nchk, pooled, GI, short, called_act, lam)
        extra["testing_grid"] = tgrid
        Pd = RPL.persist(d, real, ns, js, extra)
        sp_ = C.out_dir() / "sets" / f"{P.SETS[d]}.pkl"      # a smoke persists under OUT/smoke/<tag>/
        C.save(sp_, Pd)
        log(f"{P.SETS[d]}: sums persisted ({len(Pd['real'])} real, {len(Pd['ns'])} no-signal keys; sha256 "
            f"{C.sha256_file(sp_)}); gates {g}")
        Ps[d], gates[P.SETS[d]] = Pd, g
        del layers, real, ns
        C.check_time(f"set {P.SETS[d]}")
    top = dict(gates=gates, run=dict(G_R9=g9, G_E=ge, G_E_file=ge1, G_E2=dict(myo_decided=myo_ok,
                                                                              excluded_per_set=excl), G_F=gf,
                                     G_R10=dict(fits=len(r10), equal=sum(r10.values())),
                                     operating_points_sha256=C.sha256_bytes(ob), rules_and_lambda_sha256=frozen,
                                     n_replicates=len(reps)))
    C.save(C.out_dir() / "top.pkl", top)
    finish(Ps, top, t_start, smoke)
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


def extras(d, js, SP, TST, HB, BAT, adm, layers, rg, nchk, pooled, GI, short, called_act, lam) -> dict:
    """Report inputs of prereg 8.3 (aggregates, plus the per-cluster battery vectors used by the count rules)."""
    SC7 = C.X.SC7
    diag_sp = diag_t = {}
    for j in js:
        diag_sp = P.add_diag(diag_sp, P.diag_counts(SP[d][j]["F"], pooled, GI))
        base = np.asarray(TST[j]["fl"]["base"], bool)
        diag_t = P.add_diag(diag_t, P.diag_counts(TST[j]["rows_feat"][base], pooled, GI))
    hv = dict(n=np.array([sum(v["n"] for v in HB[j].values()) for j in js], float))
    for r in ("PF", "G1", "R3", "OWN"):
        hv[f"lost_{r}"] = np.array([sum(v[f"lost_{r}"] for v in HB[j].values()) for j in js], float)

    def per_kind_lost(B):
        kinds = next(iter(B.values())).keys()
        return {k: dict(n=sum(B[j][k]["n"] for j in B), flagged=sum(B[j][k]["flagged"] for j in B),
                        **{f"lost_{r}": sum(B[j][k][f"lost_{r}"] for j in B) for r in ("PF", "G1", "R3", "OWN")})
                for k in kinds}
    return dict(
        heldout_vectors=hv,
        batteries=dict(admission=per_kind_lost(BAT[d]), heldout=per_kind_lost(HB)),
        admission=adm[d],
        diagnostic=dict(span_pool_pooled_rule=diag_sp, test_calls_pooled_rule=diag_t),
        SFR=RPL.soft_rates(layers),
        M_ACC=SC7.m_acc([TST[j]["acc"] for j in js]),
        counts=dict(emg_clusters=len(js), soft_confirms={a: int(v) for a, v in rg["soft_confirms"].items()},
                    no_signal_inputs=int(nchk["inputs"])),
        reserves=dict(called_active_slots=int(called_act), no_error_reserve=int(short)),
        **{"lambda": dict(cells=sum(1 for (dd, _r) in lam if dd == d),
                          T1_infeasible=sum(not v["feasible_T1"] for (dd, _r), v in lam.items() if dd == d))})


if __name__ == "__main__":
    main()
