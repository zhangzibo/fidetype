"""F7.2.17 driver (prereg 7 order). Our own code, Apache-2.0.

Order:
  code   reader code check of p17_read.py (p17_core.reader_check), before any data file is opened
  G-S6   pins (own, reused; the F7.2.16, F7.2.10, F7.2.9 and F6.2.11 freezes), module hashes, the checksum list and
         the SHA-256 of every data file
  G-E    file part (file names only): 264 files, 44 people x 2 sessions x 3 trajectories, trajectory order, no other
         file (no participant file) in the data folder
  G-R9   the F7.2.10 clean reproduction (reused data only), before any putEMG value is read
  read   one whitelisted read per used file (p17_read); trial windows from TRAJ_1; G-E structure part (counts,
         columns, rate, windows inside and not overlapping, trimmed windows counted)
  G-E2   scale rule per person on the stored signal of every used trial; stop if any person is undecided
  G-L    REPORT ONLY (amendment A2): X's confusion counts on session-1 calibration gesture trials (before any P
         fit); never a stop. The gesture map rests on Fig. 3 of the paper (freeze.json N2)
  fits   P, P_-f and the calibration decode (G-F code checks)
  G-OP   lambda per (replicate, CF / P0) from calibration items only; results/operating_points.json written and
         hashed before any R2-block, W-test or S-test trial is decoded
  G-OP2  the R2 block decoded by P; lambda_s per replicate; results/operating_points_r2.json written and hashed
         before any S-test trial is decoded
  test   W and S trials decoded by P; layers, traces, G-I, G-F; arms (G-NC, G-SF, G-S4); no-signal pass
  sums   per-cluster count sums persisted under <OUT>/sets/ (a summary failure is rescored with --rescore)
  score  parts, H1-H3, Holm, report rows; privacy check; results/summary.json (write-once)

Every stop gate logs its booleans and counts and stops with exit 3 (the stop rule: exit 4; privacy: exit 5).
--smoke: 2 people at even positions (0 and 2; hold-out rule, prereg 8.4), replicate q0, 3 no-signal slots of one
v, 200 bootstrap reps; logs gates and counts only; writes nothing under results/. A new --smoke-tag per smoke.
--rescore: scores the persisted sums of a finished replay again (no data read).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p17_common as C  # noqa: E402
import p17_core as K  # noqa: E402

log = C.log
SMOKE_POS = (0, 2)


# ---------------------------------------------------------------- gate dicts (booleans and counts only)

def g_e_file(scan: dict, pinfo: dict, rc: dict, smoke: bool) -> dict:
    out = dict(files_264=scan["hdf5"] == 264 and pinfo["name_pattern_misses"] == 0,
               numbers_44_two_sessions=pinfo["numbers_2_sessions"] == 44,
               sessions_3_trajectories=pinfo["sessions_3_trajectories"] == 88,
               trajectory_order=pinfo["sessions_in_order"] == 88,
               no_other_file=scan["other_files"] == 0, reader_check=bool(rc["pass_"]))
    out["pass_"] = all(out.values())
    return out


def g_e_counts(info: list[dict], n_people: int) -> dict:
    """G-E structure part over the used people (44 in the real run)."""
    ok = [x.get("read_ok", False) for x in info]
    s = [x.get("structure", {}) for x in info]
    out = dict(clusters_read=len(info) == n_people, read_ok=all(ok),
               columns_equal=all(x.get("columns_equal", False) for x in s),
               emg_columns_24=all(x.get("emg_24", False) for x in s),
               rate_within_0p5_percent=all(x.get("rate_ok", False) for x in s),
               run_counts=all(x.get("cue_counts", False) and x.get("relax_counts", False) for x in s),
               run_lengths=all(x.get("cue_runs_1s_or_3s", False) and x.get("idle_runs_3s", False) and
                               x.get("relax_len_5s", False) for x in s),
               holds_1s=int(sum(x.get("holds_1s", 0) for x in s)), holds_3s=int(sum(x.get("holds_3s", 0) for x in s)),
               idle_runs_off_cue=int(sum(x.get("idle_runs_off_cue", 0) for x in s)),
               idle_runs_off_cue_not_at_file_end=int(sum(x.get("idle_runs_off_cue_not_at_file_end", 0) for x in s)),
               labels=all(x.get("labels", False) for x in s),
               windows_inside=all(x.get("inside", False) for x in s),
               no_overlap=all(x.get("no_overlap", False) for x in s),
               blocks_complete=all(x.get("blocks_complete", False) for x in s),
               trimmed_windows=int(sum(x.get("trimmed", 0) for x in s)),
               overlapping_pairs=int(sum(x.get("overlaps", 0) for x in s)),
               overlap_samples_max=int(max([x.get("overlap_max", 0) for x in s], default=0)))
    out["pass_"] = all(v for v in out.values() if isinstance(v, bool))
    return out


def g_e2(info: list[dict]) -> dict:
    sc = [x.get("scale", {}) for x in info]
    out = dict(decided=sum(x.get("offset") is not None for x in sc), offset_0=sum(x.get("offset") == 0.0 for x in sc),
               offset_2048=sum(x.get("offset") == 2048.0 for x in sc),
               undecided=sum(x.get("offset") is None for x in sc), finite=sum(x.get("finite", False) for x in sc),
               integer_valued=sum(x.get("integer", False) for x in sc))
    out["pass_"] = bool(out["undecided"] == 0 and len(info) > 0)
    return out


def g_l(conf: np.ndarray) -> dict:
    out = K.gl_rule(conf)
    out["confusion"] = K.gl_counts_dict(conf)
    out["gesture_windows"] = int(np.asarray(conf).sum())
    return out


def g_f(fits: list[dict]) -> dict:
    return dict(plan=all(all(f["plan_ok"].values()) for f in fits), folds=all(all(f["G_F"].values()) for f in fits))


def run_gates(ge: dict, ge2: dict, gl: dict, g9: dict, gf: dict) -> dict:
    """Run-level gates as they stood (a run stops at any False before it gets here). G-L is a report row (A2) and
    not a gate: gl is not read."""
    return {"G-S6": True, "G-E": bool(ge["pass_"]), "G-E2": bool(ge2["pass_"]), "G-R9": bool(g9["pass_"]),
            "G-F": bool(all(gf.values())), "G-OP": True}


def cell_gates(rg: dict, gi: bool, gf_layers: bool, nc: bool, sf: bool, s4: bool, test: str) -> dict:
    g = dict(rg)
    g.update({"G-F": bool(rg["G-F"] and gf_layers), "G-I": bool(gi), "G-NC": bool(nc), "G-SF": bool(sf),
              "G-S4": bool(s4)})
    if test == "S":
        g["G-OP2"] = True
    return g


def stop(gate: str, d: dict) -> None:
    log(f"{gate} FAILED: {d}; stop")
    raise SystemExit(3)


# ---------------------------------------------------------------- read (G-E structure part, G-E2)

def expected_columns() -> list[str]:
    return json.loads((C.HERE / "results" / "structure.json").read_text(encoding="utf-8"))["columns"]


def read_person(j: int, names: dict) -> dict:
    """One person: the 4 used files read by p17_read (whitelist); trial windows; the stored windows of the used
    trials (int16 once integer-valued); G-E2; then the front-end, cached at 200 Hz under <OUT>/sig/. Returns
    booleans and counts only. No data error text is kept (file names hold dates)."""
    import p17_read as R
    cols = expected_columns()
    st = dict(columns_equal=True, emg_24=True, rate_ok=True, cue_counts=True, relax_counts=True,
              cue_runs_1s_or_3s=True, idle_runs_3s=True, relax_len_5s=True, labels=True, inside=True, no_overlap=True,
              blocks_complete=True, trimmed=0, overlaps=0, overlap_max=0, holds_1s=0, holds_3s=0,
              idle_runs_off_cue=0, idle_runs_off_cue_not_at_file_end=0)
    blk_seconds = 0.0
    stored, gt, chk = {}, {}, dict(finite=True, integer=True, mn=np.inf, mx=-np.inf)
    try:
        for fkey in K.FILES:
            si, traj = K.FILE_OF[fkey]
            rd = R.read_file(C.RAW / names[(si, traj)])
            st["columns_equal"] &= rd["names"] == cols
            st["emg_24"] &= sum(c.startswith("EMG_") for c in rd["names"]) == 24
            st["rate_ok"] &= bool(abs(rd["rate"] / K.FS - 1.0) <= 0.005)
            t1 = rd["traj1"]
            integer_labels = bool(np.array_equal(t1, np.round(t1)))
            t1 = np.round(t1).astype(np.int16)
            wd = K.windows(t1)
            fs = K.file_structure_ok(wd, traj, t1)
            for k in ("cue_counts", "relax_counts", "cue_runs_1s_or_3s", "idle_runs_3s", "relax_len_5s", "labels",
                      "inside", "no_overlap"):
                st[k] &= fs[k]
            for k in ("holds_1s", "holds_3s", "idle_runs_off_cue", "idle_runs_off_cue_not_at_file_end"):
                st[k] += fs[k]
            st["labels"] &= integer_labels
            st["trimmed"] += wd["trimmed"]
            st["overlaps"] += wd["overlaps"]
            st["overlap_max"] = max(st["overlap_max"], wd["overlap_max"])
            for block, (bf, _rr, _gr) in K.BLOCKS.items():
                if bf != fkey:
                    continue
                sel = K.block_windows(wd, block)
                st["blocks_complete"] &= K.block_complete(sel, block)
                xs = []
                for w in sel:
                    x = rd["emg"][w["start"]:w["end"]]
                    fin = bool(np.isfinite(x).all())
                    integ = fin and bool(np.array_equal(x, np.round(x)))
                    chk["finite"] &= fin
                    chk["integer"] &= integ
                    if fin:
                        chk["mn"] = min(chk["mn"], float(x.min()))
                        chk["mx"] = max(chk["mx"], float(x.max()))
                    ok16 = integ and x.min() >= -32768 and x.max() <= 32767
                    xs.append(x.astype(np.int16) if ok16 else None)
                lab = [K.class_of(w["code"]) for w in sel]
                cue = [((w["cue_start"] - w["start"]) / 25.6, (w["cue_end"] - w["start"]) / 25.6) for w in sel]
                rank = [w["rank"] for w in sel]
                stored[block] = dict(lab=lab, rank=rank, xs=xs, cue=cue)
                if block == "blk":
                    blk_seconds = sum(w["end"] - w["start"] for w in sel) / K.FS
                if block in K.TESTS:
                    g = [K.gt_agree(rd["traj_gt"], w) for w in sel if w["code"] != -1]
                    gt[block] = dict(gesture_windows=len(g), agree=int(sum(g)))
            del rd
    except Exception as exc:  # noqa: BLE001  (no message kept: data file names hold dates; the class name only)
        return dict(read_ok=False, error_kind=type(exc).__name__, structure=st, scale=dict(offset=None))
    allx = [x for b in stored.values() for x in b["xs"]]
    if any(x is None for x in allx) or not chk["finite"] or not chk["integer"]:
        scale = dict(finite=chk["finite"], integer=False, case_a=False, case_b=False, offset=None)
    else:
        scale = K.scale_rule(allx)
    info = dict(read_ok=True, structure=st, scale=scale, gt=gt, blk_seconds=blk_seconds,
                n_used=sum(len(b["xs"]) for b in stored.values()))
    if scale["offset"] is None or not all(v for v in st.values() if isinstance(v, bool)):
        return info
    off = scale["offset"]
    info["adc_end"] = {b: K.at_adc_end(stored[b]["xs"], off) for b in K.BLOCKS}
    sig = {b: dict(block=b, lab=stored[b]["lab"], rank=stored[b]["rank"], cue=stored[b]["cue"],
                   xs=[K.front_end(x, off) for x in stored[b]["xs"]]) for b in K.BLOCKS}
    C.save(C.out_dir() / "sig" / f"{j:02d}.pkl", sig)
    return info


def sig(j: int) -> dict:
    return C.load(C.out_dir() / "sig" / f"{j:02d}.pkl")


# ---------------------------------------------------------------- operating points

def ops_json(st: dict, lam: dict, fits: dict, gl: dict) -> dict:
    rule = st["rule"]
    fs = [fits[j] for j in sorted(fits)]
    cells = {}
    for (ri, mode), lc in sorted(lam.items()):
        cells.setdefault(f"q{ri}", {})[mode] = dict(
            lam0=lc["full"]["lam0"], lam1=lc["full"]["lam1"], feasible_T0=lc["feasible_T0"],
            feasible_T1=lc["feasible_T1"], n_cal_called_T1=lc["agg"]["n_cal_called_T1"],
            n_cal_wrong_T1=lc["agg"]["n_cal_wrong_T1"], calibration_layer_sha256=lc["cal_sha"])
    return dict(card="F7.2.17 operating points (session-1 calibration only; before any R2-block, W-test or S-test "
                     "trial is decoded)",
                stack=dict(T_P=st["T"], tau_off_P=st["tau"], e_min=st["e_min"], lambda_p=st["lam_p"],
                           M3b_q=rule["q"], M3b_floors=dict(rule["floors"]), M3b_ceils=dict(rule["ceils"]),
                           rail=K.RAIL),
                G_L_report_pass=gl["pass_"],
                P_sha256=C.sha256_bytes("".join(f["sha"]["P"] for f in fs).encode()),
                P_minus_f_sha256=C.sha256_bytes("".join("".join(f["sha"]["Pf"]) for f in fs).encode()),
                calibration_flags_sha256=C.sha256_bytes(C.jbytes([f["fl_cal"] for f in fs])),
                lambda_cells=cells)


def ops_r2_json(lam2: dict, blk: dict) -> dict:
    cells = {f"q{ri}": dict(lam0=lc["full"]["lam0"], lam1=lc["full"]["lam1"], feasible_T0=lc["feasible_T0"],
                            feasible_T1=lc["feasible_T1"], n_cal_called_T1=lc["agg"]["n_cal_called_T1"],
                            n_cal_wrong_T1=lc["agg"]["n_cal_wrong_T1"], calibration_layer_sha256=lc["cal_sha"])
             for ri, lc in sorted(lam2.items())}
    return dict(card="F7.2.17 R2(k=4) operating points (session-2 block; before any S-test trial is decoded)",
                block_flags_sha256=C.sha256_bytes(C.jbytes([blk[j]["fl"] for j in sorted(blk)])),
                lambda_cells=cells)


def flag_hash_of(fits: dict, blk: dict, lam: dict):
    def fn() -> str:
        return C.sha256_bytes(C.jbytes(dict(
            flags=[fits[j]["fl_cal"] for j in sorted(fits)], block=[blk[j]["fl"] for j in sorted(blk)],
            lam={f"{ri}|{m}": lc["full"] for (ri, m), lc in sorted(lam.items())})))
    return fn


def write_json(name: str, obj: dict, smoke: bool) -> tuple[str, bytes]:
    bad = K.privacy_path(obj)
    if bad:
        log(f"privacy check FAILED in {name} at {bad}; stop")
        raise SystemExit(5)
    b = C.jbytes(obj)
    if smoke:
        (C.out_dir() / f"{Path(name).stem}_smoke.json").write_bytes(b)
        return "smoke", b
    return C.write_once(C.RESULTS / name, b).name, b


# ---------------------------------------------------------------- finish, rescore

def make_doc(P: dict, top: dict, runtime_s: float, reps: int, rr: int) -> tuple[dict, dict]:
    import p17_score as SC
    sc = SC.score_all(P, top["gates"], reps, rr)
    doc = SC.summary_doc(sc, dict(run=dict(top["run"], runtime_s=round(runtime_s), peak_ram_gb=round(C.peak_gb(), 2))))
    return sc, doc


def finish(P: dict, top: dict, t_start: float, smoke: bool) -> None:
    reps, rr = (200, 200) if smoke else (K.REPS, K.REPS_REPORT)
    sc, doc = make_doc(P, top, time.time() - t_start, reps, rr)
    bad = K.privacy_path(doc)
    if bad:
        log(f"privacy check FAILED at {bad}; nothing written (the sums are kept for --rescore)")
        raise SystemExit(5)
    b = C.jbytes(doc)
    if smoke:
        log(f"smoke: summary built and privacy check pass ({len(b)} bytes); H keys {sorted(sc['holm'])}; gates pass "
            f"{[(h, v['gates_pass']) for h, v in sc['lines'].items()]}")
        return
    p = C.write_once(C.RESULTS / "summary.json", b)
    log(f"{p.name} written sha256 {C.sha256_bytes(b)}; privacy check pass")
    for h, v in sc["holm"].items():
        log(f"{h}: {v['reading']}")


def rescore() -> None:
    top = C.load(C.OUT / "top.pkl")
    P = C.load(C.OUT / "sets" / "sums.pkl")
    log("rescore: persisted sums loaded (no data read)")
    finish(P, top, time.time(), smoke=False)


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--smoke-tag", default="")
    ap.add_argument("--rescore", action="store_true")
    args = ap.parse_args()
    smoke = args.smoke
    if args.rescore and smoke:
        raise SystemExit("--rescore is for the real run only")
    if smoke and not args.smoke_tag:
        raise SystemExit("--smoke needs a new --smoke-tag")
    t_start = time.time()
    logp = C.init_log(smoke, args.smoke_tag if smoke else "")
    log(f"start smoke={smoke} rescore={args.rescore} log={logp.name} pid={os.getpid()} "
        f"OMP={os.environ.get('OMP_NUM_THREADS')} HIP={os.environ.get('HIP_VISIBLE_DEVICES')} "
        f"CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')} test suffixes {K.SUF_TEST}")
    # ------------------------------------------------ reader code check (before any data file is opened)
    rc = K.reader_check((C.HERE / "p17_read.py").read_text(encoding="utf-8"))
    log(f"G-E reader code check: {rc}")
    if not rc["pass_"]:
        stop("G-E reader code check", rc)
    H = C.load_earlier()
    E = H.E
    C.route_logs()
    if not smoke:
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    # ------------------------------------------------ G-S6
    C.log_script_hashes()
    pins = C.check_own_pins()
    n_earlier = H.C7.check_earlier_pins()
    imp = E.RTC.check_imports()
    log(f"G-S6 pins: {pins['n_own']} own and {pins['n_reused']} reused pins equal (F7.2.16 freeze checked on load); "
        f"{n_earlier} earlier freeze pins equal; F7.2.9 imported files equal its freeze: {len(imp)}; wiki pins equal "
        f"{pins['wiki_pins_equal']} of {pins['wiki_pins']} (record)")
    if args.rescore:
        rescore()
        return
    # ------------------------------------------------ G-E file part (file names only; no data file opened)
    scan = C.scan_raw()
    people, pinfo = C.parse_names(scan["names"])
    pids = sorted(people)
    gap = pinfo.pop("gap")
    ge1 = g_e_file(scan, pinfo, rc, smoke)
    use = list(SMOKE_POS) if smoke else list(range(len(pids)))
    wanted = sorted(nm for j in use for nm in people[pids[j]].values()) if smoke else None
    raw = C.check_raw(wanted)
    log(f"G-S6 raw: {raw}; G-E file part: {ge1}")
    if not raw["pass_"]:
        stop("G-S6 raw", raw)
    if not ge1["pass_"]:
        stop("G-E file part", ge1)
    # ------------------------------------------------ G-R9 (reused data only)
    t = time.time()
    g9 = C.stage("g_r9", H.RP7.g_r9)
    log(f"G-R9: pass {g9['pass_']}; layers equal {g9['layers_equal']}; C10 T1 {g9['C10_T1_k']} / {g9['C10_T1_n']}, "
        f"DS T1 {g9['DS_T1_k']} / {g9['DS_T1_n']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not g9["pass_"]:
        stop("G-R9", g9)
    C.check_time("G-R9")
    # ------------------------------------------------ stack (frozen EMG-EPN-612 values)
    inp = E.L.load_inputs()
    op10 = E.NC.old10("ops_epn")
    oe = E.ST.ops_epn()
    mx = E.L.load_pickle("model_x.pkl")["model"]
    st = H.FT7.stack(op10, oe, mx, E.L.load_pickle("lam_p.pkl")["lam_p"])
    opx = E.L.load_pickle("op_x.pkl")
    consts = dict(T_P_equal=st["T"] == float(inp["opP"]["T"]), tau_P_equal=st["tau"] == float(inp["opP"]["tau"]),
                  menu_index=oe["name"] == "M3b", op_x_keys=all(k in opx for k in ("T", "tau", "z_hi")))
    log(f"stack constants {consts}")
    if not all(consts.values()):
        stop("stack constants", consts)
    del inp
    sm, lab = E.TR.load_sampler(), E.TR.load_labels()
    scores = E.TR.load_scores(lab)
    # ------------------------------------------------ read: G-E structure part, G-E2
    import p17_fit as FT
    import p17_replay as RP
    t = time.time()
    info = {}
    for j in use:
        info[j] = C.stage(f"read_{j}", read_person, j, people[pids[j]])
        C.check_time("read")
    ge = g_e_counts([info[j] for j in use], len(use))
    log(f"G-E structure: {ge} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
    if not ge["pass_"]:
        stop("G-E structure", ge)
    ge2 = g_e2([info[j] for j in use])
    log(f"G-E2 (stored signal): {ge2}")
    if not ge2["pass_"]:
        stop("G-E2", ge2)
    # ------------------------------------------------ G-L, report only (A2; before any P fit, no test trial)
    t = time.time()
    conf = np.zeros((4, 6), np.int64)
    for j in use:
        conf += C.stage(f"gl_{j}", FT.gl_person, sig(j)["cal"], mx, opx)
    gl = g_l(conf)
    log(f"G-L (report only, A2): {gl} ({time.time() - t:.0f} s)")
    # ------------------------------------------------ fits, G-F
    t = time.time()
    fits = {}
    for j in use:
        fits[j] = C.stage(f"fit_{j}", FT.person_fit, sig(j)["cal"], st)
        C.check_time("fits")
    gf = g_f(list(fits.values()))
    log(f"fits done ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB); G-F: {gf}")
    if not all(gf.values()):
        stop("G-F", gf)
    # ------------------------------------------------ G-OP (R1 = CF, P0)
    reps = [0] if smoke else list(range(5))
    ppl = use if smoke else None
    lam = {(ri, m): RP.lam_cal(ri, m, fits, None, st, sm, lab, scores, ppl) for ri in reps for m in ("CF", "P0")}
    op_name, ob = write_json("operating_points.json", ops_json(st, lam, fits, gl), smoke)
    log(f"G-OP: {op_name} sha256 {C.sha256_bytes(ob)}; lambda cells {len(lam)}, T1 feasible "
        f"{sum(v['feasible_T1'] for v in lam.values())} (before any R2-block, W-test or S-test trial is decoded)")
    # ------------------------------------------------ R2 block, G-OP2
    t = time.time()
    blk = {j: C.stage(f"blk_{j}", FT.person_decode, fits[j], sig(j)["blk"], st, False) for j in use}
    lam2 = {ri: RP.lam_cal(ri, "R2k4", fits, blk, st, sm, lab, scores, ppl) for ri in reps}
    op2_name, ob2 = write_json("operating_points_r2.json", ops_r2_json(lam2, blk), smoke)
    lam.update({(ri, "R2k4"): v for ri, v in lam2.items()})
    flag_hash = flag_hash_of(fits, blk, lam)
    frozen = flag_hash()
    log(f"G-OP2: {op2_name} sha256 {C.sha256_bytes(ob2)}; R2 lambda cells {len(lam2)}, T1 feasible "
        f"{sum(v['feasible_T1'] for v in lam2.values())}; flag and lambda sha256 {frozen} (before any S-test trial "
        f"is decoded; {time.time() - t:.0f} s)")
    # ------------------------------------------------ test decode, layers, arms, no-signal pass
    tst = {test: {j: C.stage(f"test_{test}_{j}", FT.person_decode, fits[j], sig(j)[test], st, True) for j in use}
           for test in K.TESTS}
    xacc = {test: {j: C.stage(f"xacc_{test}_{j}", FT.x_accuracy, fits[j], sig(j)[test], mx, opx) for j in use}
            for test in K.TESTS}                                                  # A2 report row: X alone
    log(f"W and S test trials decoded (P, and X alone for the A2 report row); peak RAM {C.peak_gb():.2f} GB")
    real_all, ns_all, gates, extra = {}, {}, {}, dict(SFR={}, M_ACC={}, M_ACC_X_alone={}, soft_confirms_DS={},
                                                   **{"lambda": {}})
    import p17_score as SC
    for test in K.TESTS:
        t = time.time()
        layers = {}
        for ri in reps:
            for m in K.MODES_OF[test]:
                layers[(ri, f"{test}_{m}")] = RP.build(ri, test, m, fits, blk, tst, st, sm, lab, scores, lam[(ri, m)],
                                                       ppl)
            C.check_time(f"layers {test}")
        gi = all(all(L_["gi"].values()) for L_ in layers.values())
        gfl = all(RP.g_f_layer(L_["lay"], cell.split("_", 1)[1], test) for (_ri, cell), L_ in layers.items())
        log(f"{test}: layers and traces built, checks pass, G-I {gi}, G-F layers {gfl} ({time.time() - t:.0f} s, "
            f"peak RAM {C.peak_gb():.2f} GB)")
        rg = {}
        for m in K.MODES_OF[test]:
            cell = f"{test}_{m}"
            r_, g_ = H.RP7.run_real(layers, cell, smoke)
            real_all.update({(cell,) + key: v for key, v in r_.items()})
            rg[cell] = g_
            extra["soft_confirms_DS"][cell] = g_["soft_confirms"].get("K0|DS", 0)
        log(f"{test}: real slots G-NC {all(g['G_NC'] for g in rg.values())}, G-SF "
            f"{all(g['G_SF'] for g in rg.values())}, G-S4 {all(g['G_S4'] for g in rg.values())}; slots "
            f"{rg[f'{test}_CF']['n_slots']}, called {rg[f'{test}_CF']['n_called']}")
        t = time.time()
        ns, nchk = RP.run_ns(test, layers, fits, tst, lambda j, test=test: sig(j)[test]["xs"], st, smoke, frozen,
                             flag_hash)
        ns_all.update(ns)
        log(f"{test}: no-signal inputs {nchk['inputs']}, G-NC batches failing {nchk['G_NC_violating_batches']}, "
            f"G-SF violations {nchk['G_SF_violations']} ({time.time() - t:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        for m in K.MODES_OF[test]:
            cell = f"{test}_{m}"
            gates[cell] = cell_gates(run_gates(ge, ge2, gl, g9, gf), gi, gfl, rg[cell]["G_NC"] and nchk["G_NC_violating_batches"] == 0,
                                     rg[cell]["G_SF"] and nchk["G_SF_violations"] == 0, rg[cell]["G_S4"], test)
            extra["lambda"][cell] = dict(lambda_cells=len(reps), lambda_T1_infeasible_cells=sum(
                not lam[(ri, m)]["feasible_T1"] for ri in reps))
        extra["SFR"][test] = H.RP7.soft_rates(layers, f"{test}_CF")
        extra["M_ACC"][test] = SC.m_acc([tst[test][j]["acc"] for j in use])
        extra["M_ACC_X_alone"][test] = SC.m_acc([xacc[test][j] for j in use])
        del layers
        C.check_time(f"test {test}")
    gle = np.array([gap[pids[j]] <= K.GAP_SPLIT for j in range(len(pids))], bool)
    present = np.unique(real_all[("S_CF", "K0", "A")]["emg"]) if ("S_CF", "K0", "A") in real_all else []
    extra["cue_GT_agreement"] = {test: dict(gesture_windows=sum(info[j]["gt"][test]["gesture_windows"] for j in use),
                                            agree=sum(info[j]["gt"][test]["agree"] for j in use)) for test in K.TESTS}
    extra["rail_at_adc_end"] = {b: any(info[j]["adc_end"][b] for j in use) for b in K.BLOCKS}
    bs = [info[j]["blk_seconds"] for j in use]
    extra["block_seconds"] = dict(block_seconds_mean=float(np.mean(bs)), block_seconds_min=float(np.min(bs)),
                                  block_seconds_max=float(np.max(bs)))                       # A1 cost figure
    extra["G_L"] = gl                                                                         # A2 report row
    sp = [fits[j]["span_cue"] for j in use]
    n_sp, n_hit = sum(x["spans"] for x in sp), sum(x["overlap_cue"] for x in sp)
    extra["P_span_cue_overlap"] = dict(spans=n_sp, overlap_cue=n_hit, share=n_hit / n_sp if n_sp else None)   # A5
    extra["counts"] = dict(emg_clusters=len(pids), emg_clusters_with_slots=int(len(present)),
                           gap_le_14_clusters=int(gle.sum()), gap_gt_14_clusters=int((~gle).sum()),
                           trimmed_windows=ge["trimmed_windows"], n_replicates=len(reps))
    P = RP.persist(real_all, ns_all, gle, extra)
    top = dict(gates=gates, run=dict(G_R9=g9, G_E=ge, G_E_file=ge1, G_E2=ge2, G_L=gl, G_F=gf,
                                    operating_points_sha256=C.sha256_bytes(ob),
                                    operating_points_r2_sha256=C.sha256_bytes(ob2),
                                    flag_and_lambda_sha256=frozen, n_replicates=len(reps)))
    if smoke:
        log(f"sums built ({len(P['real'])} real, {len(P['ns'])} no-signal keys); gates {gates}")
    else:
        C.save(C.OUT / "sets" / "sums.pkl", P)
        C.save(C.OUT / "top.pkl", top)
        log(f"sums persisted (sha256 {C.sha256_file(C.OUT / 'sets' / 'sums.pkl')}); gates {gates}")
    finish(P, top, t_start, smoke)
    log(f"done in {time.time() - t_start:.0f} s; peak RAM {C.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
