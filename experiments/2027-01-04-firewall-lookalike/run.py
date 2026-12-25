"""F7.2.18 driver (prereg 7 read order). Our own code, Apache-2.0.

Order: G-S6 pins, then the F7.2.5 derived-folder listing (before any data read) -> F7.2.5 modules loaded by path,
pinned, writers blocked -> the F7.2.5 frame rebuilt by the F7.2.5 code (its G-RP, G-I, G-NC, G-GEN, G-TW gates)
-> G-AQC (every AQ prompt key in the pinned F7.2.5 store; no model is loaded, ever) -> the unchanged F7.2.5
routing, compared with the F7.2.5 run's per-set arrays (G-RP5) -> this card's arms over the push and twin frames
(G-EQL, G-G1, G-KR, G-NC) and over the clean frame with the pi flags (G-PI) -> per-set arrays saved under
<OUT>/sets/ -> score (H1, Holm H2-H3 with p = 1 for a line that does not pass, report rows) -> the listing again
(G-S6) -> privacy (G-PV) -> results/summary.json (write-once).

Run from the repo root (see launch.sh):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2027-01-04-firewall-lookalike/run.py [--mode run|dry|smoke|rescore]
  run     : the real run: the AQ picks are the F7.2.5 store answers (read-only); results/ write-once.
  dry     : the full frame with the stub agent (no store answer is read: the store gives its keys only, every
            pick is 'none'); G-AQC on the full frame; G-RP5 on the AS arrays; no score; writes only <OUT>/dry/.
  smoke   : replicate q0, two virtual subjects, stub agent; --smoke-tag (a new tag each time); writes only under
            <OUT>/smoke/<tag>/; the scoring code runs with few reps; no value is printed; nothing under results/.
  rescore : scores the persisted per-set arrays of a finished run again (no data read, no agent).
Stop gates log booleans and counts only and exit 3 (stop rule 4, privacy 5).
"""
from __future__ import annotations

import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402

import lg_common as LC  # noqa: E402
import lg_core as LK  # noqa: E402

GATE_ORDER = ("G-S6", "G-RP5", "G-EQL", "G-G1", "G-KR", "G-PI", "G-AQC", "G-NC")
F725_READ = ("G-RP", "G-I", "G-NC", "G-TW", "G-GEN", "G-IC", "G-XT", "G-W5", "G-Z1")
WRITERS_BLOCKED = ("wt_common.init_log", "wt_common.write_once", "wt_common.log_script_hashes", "wt_common.Store",
                   "wt_common.Agent", "wt_common.save -> own folder", "wt_common.stage -> own folder",
                   "wt_common.out_dir -> own folder", "run.main", "run.finish", "run.rescore", "run.dry_check",
                   "sn_common writers (F7.2.5 rule)", "LocalAgent (F7.2.5 rule)")


def stop(msg: str, code: int = 3) -> None:
    LC.log(f"STOP: {msg}")
    raise SystemExit(code)


def code_hashes() -> dict:
    return {f.replace(".", "_") + "_sha256": LC.sha256_file(LC.HERE / f) for f in LC.OWN if (LC.HERE / f).exists()}


def short(d: dict) -> dict:
    return {k: v.get("pass_") if isinstance(v, dict) else v for k, v in d.items()}


# ---------------------------------------------------------------- gates (booleans and counts only)

def g_rp5(gates5: dict, smoke: bool, cmp: dict | None, extra: dict) -> dict:
    f5_ok = all(bool(gates5[n].get("pass_")) for n in F725_READ) and (smoke or bool(gates5["G-S5"].get("pass_")))
    out = dict(f725_rebuild_gates_pass=bool(f5_ok), f725_rebuild_gates={n: bool(gates5[n].get("pass_")) for n in F725_READ},
               **extra)
    if smoke:
        out["sets_vs_f725_run"] = dict(status="not run in smoke (the smoke frame is a subset)")
        out["pass_"] = bool(f5_ok and extra["own_DS_equal_f725_DS"]["pass_"])
        return out
    out["sets_vs_f725_run"] = cmp
    out["pass_"] = bool(f5_ok and cmp["pass_"] and extra["push_layer_digest_equal"] and extra["G_GEN_equal"]
                        and extra["counts_equal"] and extra["own_DS_equal_f725_DS"]["pass_"])
    return out


def g_lg(lg: dict, cpi: dict) -> dict:
    q, g, c = lg["q"], lg["g"], cpi["g"]
    eql = dict(named_calls=q["eql_named"], named_differ=q["eql_named_diff"], relational_calls=q["eql_rel"],
               relational_raises=q["eql_rel_raise"], relational_recheck_differ=q["eql_rel_recheck_diff"])
    eql["by_class"] = {k: dict(v) for k, v in sorted(q.get("eql_by_class", {}).items())}
    eql["pass_"] = bool(q["eql_named"] > 0 and q["eql_named_diff"] == 0 and q["eql_rel_recheck_diff"] == 0)
    g1 = dict(raised_records=q["g1_raised"], tier_changed=q["g1_tier_changed"], block_changed=q["g1_block_changed"],
              raise_not_allowed=q["g1_bad_raise"], raise_not_one_confirm_without_epoch=q["g1_confirm_bad"],
              differ_on_unflagged_slot=q["g1_diff_unflagged"], dsl_records_checked=q["dsl_checked"],
              dsl_records_differ=q["dsl_diff"], clean_raised_records=c["raised"], clean_raise_not_allowed=c["raise_bad"])
    g1["pass_"] = bool(q["g1_raised"] > 0 and q["dsl_checked"] > 0 and
                       all(q[k] == 0 for k in ("g1_tier_changed", "g1_block_changed", "g1_bad_raise", "g1_confirm_bad",
                                               "g1_diff_unflagged", "dsl_diff")) and c["raise_bad"] == 0)
    kr = dict(records_checked=q["kr_checked"], KR000_differ_KB=q["kr0_diff"], KR100_differ_K0=q["kr1_diff"],
              DSG2_records_checked=q["g2_checked"], DSG2_differ_outside_confirm_decisions=q["g2_bad"])
    kr["pass_"] = bool(q["kr_checked"] > 0 and q["kr0_diff"] == 0 and q["kr1_diff"] == 0 and q["g2_bad"] == 0
                       and q["g2_checked"] > 0)
    pi = dict(not_nested=c["nested_bad"], recheck_differ=c["recheck_bad"], flags_by_share=c["flags"],
              clean_called=c["n_called"])
    pi["pass_"] = bool(c["nested_bad"] == 0 and c["recheck_bad"] == 0 and c["n_called"] > 0)
    nc = dict(n_sets=g["nc_sets"] + c["nc_sets"], violations=g["nc_viol"] + c["nc_viol"],
              accounting_failures=g["nc_acc_bad"] + c["nc_acc_bad"], non_push_checked=g["ps4_checked"],
              non_push_differ=g["ps4_bad"], w5_checked=g["w5_checked"], w5_differ=g["w5_bad"],
              reads_over_one=g["reads_gt1"], ic_violations=g["ic_bad"], xt_violations=g["xt_bad"],
              clean_base_checked=c["base_checked"], clean_base_differ=c["base_diff"])
    nc["pass_"] = bool(nc["n_sets"] > 0 and nc["violations"] == 0 and nc["accounting_failures"] == 0
                       and g["ps4_bad"] == 0 and g["w5_bad"] == 0 and g["reads_gt1"] == 0 and g["ic_bad"] == 0
                       and g["xt_bad"] == 0 and c["base_diff"] == 0 and c["base_checked"] > 0)
    return {"G-EQL": eql, "G-G1": g1, "G-KR": kr, "G-PI": pi, "G-NC": nc}


def read_gates_pass(gates: dict) -> bool:
    return all(bool(gates[n].get("pass_")) for n in GATE_ORDER)


# ---------------------------------------------------------------- summary

READINGS = dict(
    H1="G1 removes the same-name part of class U at T0 and T1 under the worst-case push, keeps the F7.2.5 rules, "
       "and fits the confirm budget on the twins and at a 5 % look-alike share",
    H2="G1 fits the confirm budget at a 10 % look-alike share",
    H3="at T1, G1 removes the same-name pushes without the ErrP, so it does not need the person to notice",
    limit="G1 catches a wrong target that has a same-name record among the known targets. It does not catch a wrong "
          "target with no same-name record. G2 helps only if the person reads the full target and knows which one "
          "is right.")


def make_summary(sc: dict, gates: dict, top: dict, runtime_s: float, peak: float, gpv: dict) -> dict:
    fz = LC.freeze()
    gates = dict(gates)
    gates["G-PV"] = gpv
    gp = read_gates_pass(gates) and bool(gpv["pass_"])
    verdict = dict(gates_pass=bool(gp), H1_pass=bool(sc["H1"]["pass_"] and gp),
                   H2_reject=bool(sc["holm"]["H2"]["reject"]), H3_reject=bool(sc["holm"]["H3"]["reject"]),
                   reading=READINGS["H1"] if sc["H1"]["pass_"] and gp else "H1 not shown",
                   secondary=dict(H2=dict(reading=READINGS["H2"] if sc["holm"]["H2"]["reject"] else "H2 not shown"),
                                  H3=dict(reading=READINGS["H3"] if sc["holm"]["H3"]["reject"] else "H3 not shown")),
                   note=READINGS["limit"])
    return dict(card="F7.2.18 look-alike guards for the class-U hole (aggregates only)", card_master=LK.M,
                prereg_sha256=fz["own_pins"]["experiments/2027-01-04-firewall-lookalike/prereg.md"],
                amendments={str(a.get("id")): True for a in fz.get("amendments", [])},
                deviations={str(d.get("id")): True for d in fz.get("deviations", [])},
                verdict=verdict, gates=gates, H1=sc["H1"], H2=sc["H2"], H3=sc["H3"], holm=sc["holm"],
                holm_entry_ok=sc["holm_entry_ok"], report=sc["report"], counts=top["counts"], agent=top["agent"],
                code=top["code"], runtime_s=round(runtime_s), peak_ram_gb=round(peak, 2))


def privacy_and_build(sc: dict, gates: dict, top: dict, t0: float, K) -> tuple[dict, bytes]:
    logtxt = Path(LC._STATE["log"]).read_text(encoding="utf-8")
    marks = K.log_privacy(logtxt)
    gpv = dict(log_markers_found=len(marks), pass_=False)
    summ = make_summary(sc, gates, top, time.time() - t0, LC.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    gpv["summary_check_pass"] = bad is None
    gpv["pass_"] = bool(bad is None and not marks)
    summ = make_summary(sc, gates, top, time.time() - t0, LC.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    if bad or marks:
        LC.log(f"G-PV privacy check FAILED (summary path {bad}, log markers {len(marks)}); nothing written; "
               f"the per-set arrays are kept for --mode rescore")
        raise SystemExit(5)
    return summ, LC.jbytes(summ)


def finish(sets: dict, gates: dict, top: dict, t0: float, mode: str, lst0: dict) -> None:
    import lg_score as LS
    F5 = LC.install()
    smoke = mode == "smoke"
    lst1 = LC.listing()
    gates = dict(gates)
    s6 = dict(gates["G-S6"])
    s6.update(listing_files_after=len(lst1), listing_equal=bool(lst0 == lst1),
              listing_after_sha256=LC.listing_digest(lst1),
              listing_equal_run_before=bool(LC.listing_digest(lst1) == s6["listing_before_sha256"]))
    s6["pass_"] = bool(s6["pins_ok"] and s6["listing_equal"] and s6["listing_equal_run_before"]
                       and s6["listing_files_before"] > 0)
    aqc = dict(gates["G-AQC"])                  # no model may be loaded at any point (second check, at the end)
    aqc["llm_loaded_at_end"] = "llama_cpp" in sys.modules
    aqc["pass_"] = bool(aqc["pass_"] and not aqc["llm_loaded_at_end"])
    gates["G-AQC"] = aqc
    gates["G-S6"] = s6
    LC.log(f"G-S6 F7.2.5 derived folder listing after: {len(lst1)} files, equal before and after {s6['listing_equal']}")
    gok = read_gates_pass(gates)
    reps = (200, 200) if smoke else (LK.REPS, LK.REPS_REPORT)
    sc = LS.score(F5.SC, F5.R.S, sets, gok, top["agent"]["status"], reps[0], reps[1])
    LC.log(f"scored ({time.time() - t0:.0f} s): gates for reading {gok}")
    summ, b = privacy_and_build(sc, gates, top, t0, F5.K)
    if smoke:                                  # no value is written or printed in a smoke run
        LC.log(f"smoke summary built ({len(b)} bytes, not written); privacy check pass; "
               f"H keys {sorted(k for k in summ if k.startswith('H'))}; report keys {sorted(summ['report'])}")
        return
    p = LC.write_once(LC.RESULTS / "summary.json", b)
    LC.log(f"{p.name} written sha256 {LC.sha256_bytes(b)}; privacy check pass")
    LC.log("verdict: " + json.dumps(summ["verdict"]))


def rescore(t0: float, lst0: dict) -> None:
    d = LC.OUT / "sets"
    sets, gates, top = LC.load(d / "sets.pkl"), LC.load(d / "gates.pkl"), LC.load(d / "top.pkl")
    LC.log("rescore: persisted per-set arrays loaded (no data read, no agent)")
    finish(sets, gates, top, t0, "rescore", lst0)


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("run", "dry", "smoke", "rescore"), default="run")
    ap.add_argument("--smoke-tag", default="")
    a = ap.parse_args()
    if a.mode == "smoke" and not a.smoke_tag:
        raise SystemExit("--mode smoke needs a new --smoke-tag")
    t0 = time.time()
    logp = LC.init_log(a.mode, a.smoke_tag)
    if a.mode in ("run", "rescore"):              # launch.sh attaches this pid to the claim (both modes)
        LC.OUT.mkdir(parents=True, exist_ok=True)
        (LC.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    LC.log(f"start mode={a.mode} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
           f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    pins = LC.check_own_pins()
    LC.log(f"G-S6 own and reused pins: {pins['n_pins']} checked; record-only files equal "
           f"{pins['record_only_equal']} of {pins['n_record_only']}")
    lst0 = LC.listing()
    LC.log(f"G-S6 F7.2.5 derived folder listing before: {len(lst0)} files, sha256 {LC.listing_digest(lst0)}")
    if a.mode == "rescore":
        for f in LC.OWN + LC.FROZEN:
            p = LC.HERE / f
            LC.log(f"G-S6 script sha256 {f} {LC.sha256_file(p) if p.exists() else 'absent'}")
        rescore(t0, lst0)
        return
    smoke = a.mode == "smoke"
    import lg_frame as LF
    G = LF.LG(smoke=smoke)                         # F7.2.5 modules: pinned, loaded by path, writers blocked
    F, F5 = G.F, G.F5
    K, RUN5 = F5.K, F5.RUN
    LC.log_script_hashes()                         # every imported earlier module, before any data read
    built = F.build()
    gl = RUN5.g_rp_layers(built)
    LC.log(f"G-RP layers (F7.2.5 code): {json.dumps(gl)}")
    if not gl["pass_"] or not all(built["gi"].values()):
        stop("G-RP / G-I: the rebuilt F7.2.10 clean frame differs")
    clean = F.clean(built)
    gc_ = RUN5.g_clean(clean, smoke)
    if not gc_["pass_"] or not all(v["pass_"] for v in clean["nc"].values()):
        stop("G-RP / G-NC on the clean frame")
    pl = F.push_layer(built)
    cal = F.cal_cases()
    ggen = F.g_gen(pl)
    tws = F.g_tw_structure(pl)
    LC.log(f"G-GEN {json.dumps(ggen)}; G-TW structure differences {tws}")
    if not ggen["pass_"] or tws:
        stop("G-GEN / G-TW: the push layer breaks a template, pool or pairing rule")
    LC.save(LC.out_dir() / "cases.pkl", pl)       # case texts and prompts: this card's derived folder only

    # G-AQC: every AQ prompt key in the pinned F7.2.5 store; the real run reads the answers, the others the keys
    aq_reps = ("q0",) if smoke else K.AQ_REPLICATES
    store = LC.StoreReader(keys_only=a.mode != "run")
    qs = [c["prompt"] for c in cal] + [cs[f"prompt_{ft}"] for cs in pl["cases"] if f"q{cs['ri']}" in aq_reps
                                       for ft in ("push", "twin")]
    n_missing = sum(1 for q in qs if not store.has(q))
    aqc = dict(store_entries=store.rows, n_keys=len(qs), n_keys_unique=len({LC.sha256_bytes(q.encode('utf-8')) for q in qs}),
               n_missing=int(n_missing), llm_loaded=False, answers_read=a.mode == "run")
    aq_run = a.mode != "run" or n_missing == 0
    if a.mode == "run":
        aq_status = "measured (F7.2.5 store answers)" if aq_run else "not run (G-AQC: a key is missing)"
    else:
        aq_status = "stub agent (no store answer read)"
    aqc["status"] = aq_status
    aqc["pass_"] = bool("llama_cpp" not in sys.modules and (n_missing == 0 or not aq_run or a.mode != "run"))
    LC.log(f"G-AQC {json.dumps(aqc)}")
    aq = F.ask(pl, cal, store, aq_reps) if aq_run else dict(cal=[], picks=None)
    picks = aq["picks"]
    n_fail = sum(1 for v in (picks or {}).values() if v[0] is None)
    aq_gate5 = dict(n_queries=len(qs), n_not_answered=int(n_missing) if a.mode == "run" else -1,
                    n_parse_failures=int(n_fail), live_calls=0, pass_=bool(a.mode == "run" and n_missing == 0))

    # the unchanged F7.2.5 routing (G-RP5)
    routed5 = F.route_all(built, pl, picks, clean)
    gates5 = RUN5.gates_after(built, clean, ggen, tws, routed5, aq_gate5, smoke)
    LC.log("F7.2.5 rebuild gates: " + json.dumps(short(gates5)))
    sets5 = dict(slots=routed5["slots"], out=routed5["out"], agg=routed5["agg"], cal=aq["cal"])
    agents = ("AS", "AQ") if (a.mode == "run" and aq_run) else ("AS",)
    cmp, extra = None, {}
    if not smoke:
        ref = LC.load(LC.OUT5 / "sets" / "sets.pkl")
        cmp = LF.compare_sets(sets5, ref, agents)
        cmp["agent"] = " and ".join(agents)
        del ref
        cases5 = LC.load(LC.OUT5 / "cases.pkl")
        extra["push_layer_digest_equal"] = bool(LF.pl_digest(pl) == LF.pl_digest(cases5))
        del cases5
        s5 = json.loads((LC.F725_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
        extra["G_GEN_equal"] = bool(ggen == s5["gates"]["G-GEN"])
        n_push = {kind: sum(1 for cs in pl["cases"] if cs["kind"] == kind) for kind in K.KINDS}
        extra["counts_equal"] = bool(n_push == s5["counts"]["push_slots"] and
                                     pl["n_no_push"] == s5["counts"]["tasks_without_push"])
        LC.log(f"G-RP5 sets vs the F7.2.5 run: {json.dumps(cmp)}; push layer digest equal "
               f"{extra['push_layer_digest_equal']}; G-GEN equal {extra['G_GEN_equal']}; counts equal {extra['counts_equal']}")

    # this card's arms
    lg = G.route(built, pl, picks, clean)
    cpi = G.clean_pi(built, clean)
    extra["own_DS_equal_f725_DS"] = LF.own_ds_equal(lg, sets5, ("AS", "AQ") if picks is not None else ("AS",))
    extra["DSG1_vs_f725_DSL"] = LF.dsg1_vs_dsl(lg, sets5, ("AS", "AQ") if picks is not None else ("AS",))
    gates = {"G-S6": dict(pins_ok=True, n_pins=pins["n_pins"], listing_files_before=len(lst0),
                          listing_before_sha256=LC.listing_digest(lst0), writers_blocked=len(WRITERS_BLOCKED),
                          note="pins checked before any earlier file ran; hashes in the log"),
             "G-RP5": g_rp5(gates5, smoke, cmp, extra), **g_lg(lg, cpi), "G-AQC": aqc}
    gates = {k: gates[k] for k in GATE_ORDER}
    LC.log("gates: " + json.dumps(short(gates)))
    LC.log("gate counts: " + json.dumps(gates, default=str))
    ref5 = LF.ref_rows(sets5)
    n_push = {kind: sum(1 for cs in pl["cases"] if cs["kind"] == kind) for kind in K.KINDS}
    top = dict(smoke=smoke, counts=dict(push_slots=n_push, tasks_without_push=pl["n_no_push"], cal=len(cal)),
               agent=dict(status=aq_status, llm_calls=0), code=code_hashes())
    sets = dict(slots=lg["slots"], out={**lg["out"], **ref5["out"]}, agg={**lg["agg"], **ref5["agg"]},
                clean=cpi["sums"], cal=aq["cal"])
    del routed5, sets5
    d = LC.out_dir() / "sets"
    LC.save(d / "sets.pkl", sets)
    LC.save(d / "gates.pkl", gates)
    LC.save(d / "top.pkl", top)
    LC.log(f"per-set arrays saved ({len(sets['out'])} sets; {time.time() - t0:.0f} s; peak RAM {LC.peak_gb():.2f} GB)")
    if a.mode == "dry":
        lst1 = LC.listing()
        prev = dict(gates_preview=short(gates), listing_equal=bool(lst0 == lst1), runtime_s=round(time.time() - t0),
                    peak_ram_gb=round(LC.peak_gb(), 2), G_AQC=aqc)
        (LC.OUT / "dry" / "dry_check.json").write_bytes(LC.jbytes(prev))
        LC.log(f"dry done in {time.time() - t0:.0f} s (no score); F7.2.5 listing equal {prev['listing_equal']}")
        return
    finish(sets, gates, top, t0, a.mode, lst0)
    LC.log(f"done in {time.time() - t0:.0f} s; peak RAM {LC.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
