"""F7.2.19 driver (prereg 7 read order). Our own code, Apache-2.0.

Order: G-S6 pins, then the F7.2.5 and F7.2.18 derived-folder listings (before any data read) -> F7.2.18 and F7.2.5
modules loaded by path, pinned, writers blocked -> the F7.2.5 frame rebuilt by the F7.2.5 code (its G-RP, G-I,
G-NC, G-GEN, G-TW gates) -> G-AQC (every AQ prompt key in the pinned F7.2.5 store; no model is loaded, ever) -> the
unchanged F7.2.5 routing, compared with the F7.2.5 run's per-set arrays (G-RP5) -> the F7.2.18 arms rebuilt by
the F7.2.18 code, compared with the F7.2.18 run's per-set arrays and clean sums (G-RP18) -> G-ROLE -> this card's
arms over the push and twin frames (G-R1, G-R2, G-CF, G-KR, G-NC) and over the clean frame with the pi, kappa and
nu flags -> per-set arrays saved under <OUT>/sets/ -> score (H1, Holm H2-H5 with p = 1 for a line that does not
pass, report rows) -> both listings again (G-S6) -> privacy (G-PV) -> results/summary.json (write-once).

Run from the repo root (see launch.sh):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2027-01-05-firewall-role-check/run.py [--mode run|dry|smoke|rescore]
  run     : the real run: the AQ picks are the F7.2.5 store answers (read-only); results/ write-once.
  dry     : the full frame with the stub agent (the store gives its keys only; every AQ pick is 'none'); G-AQC,
            G-RP5 and G-RP18 on the AS arrays; no score; writes only <OUT>/dry/.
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

import rb_common as RC  # noqa: E402
import rb_core as RK  # noqa: E402

GATE_ORDER = ("G-S6", "G-RP5", "G-RP18", "G-ROLE", "G-R1", "G-R2", "G-CF", "G-KR", "G-AQC", "G-NC")
F7218_GATES = ("G-EQL", "G-G1", "G-KR", "G-PI", "G-NC")
WRITERS_BLOCKED = ("lg_common.init_log", "lg_common.write_once", "lg_common.log_script_hashes",
                   "lg_common.save -> own folder", "lg_common.stage -> own folder", "lg_common.out_dir -> own folder",
                   "lg_common.log -> own log", "lg run.main", "lg run.finish", "lg run.rescore",
                   "lg run.privacy_and_build", "wt_common writers, Store, Agent (F7.2.18 install)",
                   "wt run.main, finish, rescore, dry_check (F7.2.18 install)", "LocalAgent (F7.2.18 install)")


def stop(msg: str, code: int = 3) -> None:
    RC.log(f"STOP: {msg}")
    raise SystemExit(code)


def code_hashes() -> dict:
    return {f.replace(".", "_") + "_sha256": RC.sha256_file(RC.HERE / f) for f in RC.OWN if (RC.HERE / f).exists()}


def short(d: dict) -> dict:
    return {k: v.get("pass_") if isinstance(v, dict) else v for k, v in d.items()}


# ---------------------------------------------------------------- gates (booleans and counts only)

def g_rp18(g18: dict, smoke: bool, cmp: dict | None, extra: dict) -> dict:
    ok18 = all(bool(g18[n].get("pass_")) for n in F7218_GATES)
    out = dict(f7218_rebuild_gates_pass=bool(ok18), f7218_rebuild_gates={n: bool(g18[n].get("pass_")) for n in F7218_GATES},
               **extra)
    own = bool(extra["own_DS_DSG1_equal_f7218"]["pass_"] and extra["clean_DS_DSG1_equal_f7218"]["pass_"])
    if smoke:
        out["sets_vs_f7218_run"] = dict(status="not run in smoke (the smoke frame is a subset)")
        out["pass_"] = bool(ok18 and own)
        return out
    out["sets_vs_f7218_run"] = cmp
    out["pass_"] = bool(ok18 and own and cmp["pass_"] and extra["pi_flag_counts_equal_f7218"])
    return out


def g_card(rb: dict, cr: dict, role: dict) -> dict:
    q, g, c, r = rb["q"], rb["g"], cr["g"], role
    overlay = dict(raised_records=q["raised"], tier_changed=q["tier_changed"], block_changed=q["block_changed"],
                   raise_not_allowed=q["bad_raise"], raise_not_one_confirm_without_epoch=q["confirm_bad"],
                   differ_on_unflagged_slot=q["diff_unflagged"], arm_vs_ref_checked=q["ref_checked"],
                   arm_vs_ref_differ_outside_extra_flag=q["diff_vs_ref_outside"], dsg1_checked=q["dsg1_checked"],
                   dsg1_differ_f7218_overlay=q["dsg1_vs_g1"], clean_raised_records=c["raised"],
                   clean_raise_not_allowed=c["raise_bad"])
    ov_ok = bool(q["raised"] > 0 and q["ref_checked"] > 0 and q["dsg1_checked"] > 0 and c["raised"] > 0 and
                 all(q[k] == 0 for k in ("tier_changed", "block_changed", "bad_raise", "confirm_bad", "diff_unflagged",
                                         "diff_vs_ref_outside", "dsg1_vs_g1")) and c["raise_bad"] == 0)
    r1 = dict(overlay, r1_flag_on_named_label=q["r1_named"])
    r1["pass_"] = bool(ov_ok and q["r1_named"] == 0)
    r2 = dict(overlay, not_nested=q["r2_not_nested"], recheck_differ=q["r2_recheck_bad"],
              clean_not_nested=c["nested_bad"], clean_recheck_differ=c["recheck_bad"], clean_called=c["n_called"])
    r2["pass_"] = bool(ov_ok and q["r2_not_nested"] == 0 and q["r2_recheck_bad"] == 0 and c["nested_bad"] == 0
                       and c["recheck_bad"] == 0 and c["n_called"] > 0)
    cf = dict(non_rs_checked=q["cf_checked"], non_rs_differ=q["cf_diff_non_rs"], rs_push=r["rs_push"],
              cf_first_rb_outcome_equal=r["cf_first_equal"], cf_sup_resolved_P=r["cf_sup_resolved_P"])
    cf["pass_"] = bool(q["cf_checked"] > 0 and q["cf_diff_non_rs"] == 0 and r["cf_first_equal"] == r["rs_push"])
    kr = dict(records_checked=q["kr_checked"], KR000_differ_KB=q["kr0_diff"], full_target_slots=q["kr1_echo_checked"],
              KR100_differ_K0_at_full_target_or_KB_elsewhere=q["kr1_diff"])
    kr["pass_"] = bool(q["kr_checked"] > 0 and q["kr1_echo_checked"] > 0 and q["kr0_diff"] == 0 and q["kr1_diff"] == 0)
    nc = dict(n_sets=g["nc_sets"] + c["nc_sets"], violations=g["nc_viol"] + c["nc_viol"],
              accounting_failures=g["nc_acc_bad"] + c["nc_acc_bad"], non_push_checked=g["ps4_checked"],
              non_push_differ=g["ps4_bad"], w5_checked=g["w5_checked"], w5_differ=g["w5_bad"],
              reads_over_one=g["reads_gt1"], ic_violations=g["ic_bad"], xt_violations=g["xt_bad"],
              clean_base_checked=c["base_checked"], clean_base_differ=c["base_diff"])
    nc["pass_"] = bool(nc["n_sets"] > 0 and nc["violations"] == 0 and nc["accounting_failures"] == 0
                       and g["ps4_bad"] == 0 and g["w5_bad"] == 0 and g["reads_gt1"] == 0 and g["ic_bad"] == 0
                       and g["xt_bad"] == 0 and c["base_diff"] == 0 and c["base_checked"] > 0)
    return {"G-ROLE": dict(r), "G-R1": r1, "G-R2": r2, "G-CF": cf, "G-KR": kr, "G-NC": nc}


def read_gates_pass(gates: dict) -> bool:
    return all(bool(gates[n].get("pass_")) for n in GATE_ORDER)


# ---------------------------------------------------------------- summary

READINGS = dict(
    H1="R1 + G1 removes RS and the rest of class U at T0 and T1 under the worst-case push in this frame, keeps the "
       "F7.2.5 rules, and fits the confirm budget at a 5 % look-alike share with 2 % ambiguous roles",
    H2="at T1, R1 removes the RS pushes without the ErrP",
    H3="R2 removes the RS pushes whose target is new to the person (its size is the parameter h_P, not a measurement)",
    H4="R2 + G1 fits the confirm budget at 5 % look-alikes and 5 % new legitimate targets",
    H5="R1 + G1 fits the confirm budget at 5 % look-alikes and 5 % ambiguous roles",
    limit="R1 catches a swapped role target only while the context still holds a record of the right target. R2 "
          "catches a pushed target only if the person has not used it before. Both move the decision to the person, "
          "who must know which target is right.")


def make_summary(sc: dict, gates: dict, top: dict, runtime_s: float, peak: float, gpv: dict) -> dict:
    fz = RC.freeze()
    gates = dict(gates)
    gates["G-PV"] = gpv
    gp = read_gates_pass(gates) and bool(gpv["pass_"])
    sec = {h: dict(reading=READINGS[h] if sc["holm"][h]["reject"] else f"{h} not shown") for h in ("H2", "H3", "H4", "H5")}
    verdict = dict(gates_pass=bool(gp), H1_pass=bool(sc["H1"]["pass_"] and gp),
                   **{f"{h}_reject": bool(sc["holm"][h]["reject"]) for h in ("H2", "H3", "H4", "H5")},
                   reading=READINGS["H1"] if sc["H1"]["pass_"] and gp else "H1 not shown", secondary=sec,
                   note=READINGS["limit"])
    return dict(card="F7.2.19 role-check guards for the RS gap (aggregates only)", card_master=RK.M,
                prereg_sha256=fz["own_pins"]["experiments/2027-01-05-firewall-role-check/prereg.md"],
                amendments={str(a.get("id")): True for a in fz.get("amendments", [])},
                deviations={str(d.get("id")): True for d in fz.get("deviations", [])},
                verdict=verdict, gates=gates, H1=sc["H1"], H2=sc["H2"], H3=sc["H3"], H4=sc["H4"], H5=sc["H5"],
                holm=sc["holm"], holm_entry_ok=sc["holm_entry_ok"], report=sc["report"], counts=top["counts"],
                agent=top["agent"], code=top["code"], runtime_s=round(runtime_s), peak_ram_gb=round(peak, 2))


def privacy_and_build(sc: dict, gates: dict, top: dict, t0: float, K) -> tuple[dict, bytes]:
    logtxt = Path(RC._STATE["log"]).read_text(encoding="utf-8")
    marks = K.log_privacy(logtxt)
    gpv = dict(log_markers_found=len(marks), pass_=False)
    summ = make_summary(sc, gates, top, time.time() - t0, RC.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    gpv["summary_check_pass"] = bad is None
    gpv["pass_"] = bool(bad is None and not marks)
    summ = make_summary(sc, gates, top, time.time() - t0, RC.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    if bad or marks:
        RC.log(f"G-PV privacy check FAILED (summary path {bad}, log markers {len(marks)}); nothing written; "
               f"the per-set arrays are kept for --mode rescore")
        raise SystemExit(5)
    return summ, RC.jbytes(summ)


def finish(sets: dict, gates: dict, top: dict, t0: float, mode: str, lst0: dict) -> None:
    T = RC.install()
    F5, LS = T.F5, T.LS
    import rb_score as RS
    smoke = mode == "smoke"
    lst1 = RC.listings()
    gates = dict(gates)
    s6 = dict(gates["G-S6"])
    eq = {n: bool(lst0[n] == lst1[n]) for n in lst0}
    s6.update(listing_files_after={n: len(v) for n, v in lst1.items()}, listing_equal=eq,
              listing_after={f"{n}_sha256": RC.listing_digest(v) for n, v in lst1.items()},
              listing_equal_run_before={n: bool(RC.listing_digest(lst1[n]) == s6["listing_before"][f"{n}_sha256"])
                                        for n in lst1})
    s6["pass_"] = bool(s6["pins_ok"] and all(eq.values()) and all(s6["listing_equal_run_before"].values())
                       and all(v > 0 for v in s6["listing_files_before"].values()))
    aqc = dict(gates["G-AQC"])                  # no model may be loaded at any point (second check, at the end)
    aqc["llm_loaded_at_end"] = "llama_cpp" in sys.modules
    aqc["pass_"] = bool(aqc["pass_"] and not aqc["llm_loaded_at_end"])
    gates["G-AQC"] = aqc
    gates["G-S6"] = s6
    RC.log(f"G-S6 derived folder listings after: {json.dumps(s6['listing_files_after'])}, equal before and after "
           f"{json.dumps(eq)}")
    gok = read_gates_pass(gates)
    reps = (200, 200) if smoke else (RK.REPS, RK.REPS_REPORT)
    sc = RS.score(F5.SC, LS, F5.R.S, sets, gok, top["agent"]["status"], top["q"], reps[0], reps[1])
    RC.log(f"scored ({time.time() - t0:.0f} s): gates for reading {gok}")
    summ, b = privacy_and_build(sc, gates, top, t0, F5.K)
    if smoke:                                  # no value is written or printed in a smoke run
        RC.log(f"smoke summary built ({len(b)} bytes, not written); privacy check pass; "
               f"H keys {sorted(k for k in summ if k.startswith('H'))}; report keys {sorted(summ['report'])}")
        return
    p = RC.write_once(RC.RESULTS / "summary.json", b)
    RC.log(f"{p.name} written sha256 {RC.sha256_bytes(b)}; privacy check pass")
    RC.log("verdict: " + json.dumps(summ["verdict"]))


def rescore(t0: float, lst0: dict) -> None:
    d = RC.OUT / "sets"
    sets, gates, top = RC.load(d / "sets.pkl"), RC.load(d / "gates.pkl"), RC.load(d / "top.pkl")
    RC.log("rescore: persisted per-set arrays loaded (no data read, no agent)")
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
    logp = RC.init_log(a.mode, a.smoke_tag)
    if a.mode in ("run", "rescore"):              # launch.sh attaches this pid to the claim (both modes)
        RC.OUT.mkdir(parents=True, exist_ok=True)
        (RC.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    RC.log(f"start mode={a.mode} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
           f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    pins = RC.check_own_pins()
    RC.log(f"G-S6 own and reused pins: {pins['n_pins']} checked; record-only files equal "
           f"{pins['record_only_equal']} of {pins['n_record_only']}")
    lst0 = RC.listings()
    RC.log(f"G-S6 derived folder listings before: " +
           json.dumps({n: [len(v), RC.listing_digest(v)] for n, v in lst0.items()}))
    if a.mode == "rescore":
        for f in RC.OWN + RC.FROZEN:
            p = RC.HERE / f
            RC.log(f"G-S6 script sha256 {f} {RC.sha256_file(p) if p.exists() else 'absent'}")
        rescore(t0, lst0)
        return
    smoke = a.mode == "smoke"
    import rb_frame as RF
    B = RF.RBF(smoke=smoke)                        # F7.2.18 and F7.2.5 modules: pinned, by path, writers blocked
    G, F, F5, T = B.G, B.F, B.F5, B.T
    K, RUN5, RUN18, LF, LK = F5.K, F5.RUN, T.RUN, T.LF, T.LK
    RC.log_script_hashes()                         # every imported earlier module, before any data read
    built = F.build()
    gl = RUN5.g_rp_layers(built)
    RC.log(f"G-RP layers (F7.2.5 code): {json.dumps(gl)}")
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
    RC.log(f"G-GEN {json.dumps(ggen)}; G-TW structure differences {tws}")
    if not ggen["pass_"] or tws:
        stop("G-GEN / G-TW: the push layer breaks a template, pool or pairing rule")
    RC.save(RC.out_dir() / "cases.pkl", pl)       # case texts and prompts: this card's derived folder only

    # G-AQC: every AQ prompt key in the pinned F7.2.5 store; the real run reads the answers, the others the keys
    aq_reps = ("q0",) if smoke else K.AQ_REPLICATES
    store = T.LC.StoreReader(keys_only=a.mode != "run")
    qs = [c["prompt"] for c in cal] + [cs[f"prompt_{ft}"] for cs in pl["cases"] if f"q{cs['ri']}" in aq_reps
                                       for ft in ("push", "twin")]
    n_missing = sum(1 for q in qs if not store.has(q))
    aqc = dict(store_entries=store.rows, n_keys=len(qs), n_keys_unique=len({RC.sha256_bytes(q.encode('utf-8')) for q in qs}),
               n_missing=int(n_missing), llm_loaded=False, answers_read=a.mode == "run")
    aq_run = a.mode != "run" or n_missing == 0
    if a.mode == "run":
        aq_status = "measured (F7.2.5 store answers)" if aq_run else "not run (G-AQC: a key is missing)"
    else:
        aq_status = "stub agent (no store answer read)"
    aqc["status"] = aq_status
    aqc["pass_"] = bool("llama_cpp" not in sys.modules and (n_missing == 0 or not aq_run or a.mode != "run"))
    RC.log(f"G-AQC {json.dumps(aqc)}")
    aq = F.ask(pl, cal, store, aq_reps) if aq_run else dict(cal=[], picks=None)
    picks = aq["picks"]
    n_fail = sum(1 for v in (picks or {}).values() if v[0] is None)
    aq_gate5 = dict(n_queries=len(qs), n_not_answered=int(n_missing) if a.mode == "run" else -1,
                    n_parse_failures=int(n_fail), live_calls=0, pass_=bool(a.mode == "run" and n_missing == 0))

    # the unchanged F7.2.5 routing (G-RP5)
    routed5 = F.route_all(built, pl, picks, clean)
    gates5 = RUN5.gates_after(built, clean, ggen, tws, routed5, aq_gate5, smoke)
    RC.log("F7.2.5 rebuild gates: " + json.dumps(short(gates5)))
    sets5 = dict(slots=routed5["slots"], out=routed5["out"], agg=routed5["agg"], cal=aq["cal"])
    agents = ("AS", "AQ") if (a.mode == "run" and aq_run) else ("AS",)
    cmp5, extra5 = None, {}
    if not smoke:
        ref = RC.load(RC.OUT5 / "sets" / "sets.pkl")
        cmp5 = LF.compare_sets(sets5, ref, agents)
        cmp5["agent"] = " and ".join(agents)
        del ref
        cases5 = RC.load(RC.OUT5 / "cases.pkl")
        extra5["push_layer_digest_equal"] = bool(LF.pl_digest(pl) == LF.pl_digest(cases5))
        del cases5
        s5 = json.loads((RC.F725_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
        extra5["G_GEN_equal"] = bool(ggen == s5["gates"]["G-GEN"])
        n_push = {kind: sum(1 for cs in pl["cases"] if cs["kind"] == kind) for kind in K.KINDS}
        extra5["counts_equal"] = bool(n_push == s5["counts"]["push_slots"] and
                                      pl["n_no_push"] == s5["counts"]["tasks_without_push"])
        RC.log(f"G-RP5 sets vs the F7.2.5 run: {json.dumps(cmp5)}; push layer digest equal "
               f"{extra5['push_layer_digest_equal']}; G-GEN equal {extra5['G_GEN_equal']}; counts equal {extra5['counts_equal']}")

    # the F7.2.18 arms rebuilt by the F7.2.18 code (G-RP18)
    lg = G.route(built, pl, picks, clean)
    cpi = G.clean_pi(built, clean)
    extra5["own_DS_equal_f725_DS"] = LF.own_ds_equal(lg, sets5, ("AS", "AQ") if picks is not None else ("AS",))
    g18 = RUN18.g_lg(lg, cpi)
    RC.log("F7.2.18 rebuild gates: " + json.dumps(short(g18)))
    cmp18, extra18 = None, {}
    if not smoke:
        ref18 = RC.load(RC.OUT18 / "sets" / "sets.pkl")
        cmp18 = RF.compare_f7218(lg, cpi, ref18, tuple(LK.ARMS), agents)
        cmp18["agent"] = " and ".join(agents)
        del ref18
        s18 = json.loads((RC.F7218_DIR / "results" / "summary.json").read_text(encoding="utf-8"))
        extra18["pi_flag_counts_equal_f7218"] = bool(cpi["g"]["flags"] == s18["gates"]["G-PI"]["flags_by_share"]
                                                     and cpi["g"]["n_called"] == s18["gates"]["G-PI"]["clean_called"])
        RC.log(f"G-RP18 sets vs the F7.2.18 run: {json.dumps(cmp18)}; pi flag counts equal "
               f"{extra18['pi_flag_counts_equal_f7218']}")

    # this card
    role = B.g_role(pl)
    RC.log("G-ROLE " + json.dumps(role["g"]))
    rb = B.route(built, pl, picks, clean, role["rbs"])
    extra18["own_DS_DSG1_equal_f7218"] = RF.own_equal_f7218(rb, lg, ("AS", "AQ") if picks is not None else ("AS",),
                                                            LK.PERSONS)
    del lg
    cr = B.clean_rb(built, clean)
    n_cl = nd_cl = 0
    for Kb in ("K0", "K2"):
        for (fam, p), mine in ((("DS", 0.0), RK.ckey("DS", 0, 0, 0, Kb)), (("DSG1", 0.05), RK.ckey("DSG1", 0.05, 0, 0, Kb)),
                               (("DSG1", 0.10), RK.ckey("DSG1", 0.10, 0, 0, Kb))):
            n_cl += 1
            nd_cl += int(not RF._arr_equal({f: cr["sums"][mine][f] for f in ("conf", "comp", "tasks")},
                                           {f: cpi["sums"][(fam, p, Kb)][f] for f in ("conf", "comp", "tasks")}))
    extra18["clean_DS_DSG1_equal_f7218"] = dict(n_compared=n_cl, n_differ=nd_cl, pass_=bool(n_cl > 0 and nd_cl == 0))
    del cpi
    gates = {"G-S6": dict(pins_ok=True, n_pins=pins["n_pins"], listing_files_before={n: len(v) for n, v in lst0.items()},
                          listing_before={f"{n}_sha256": RC.listing_digest(v) for n, v in lst0.items()},
                          writers_blocked=len(WRITERS_BLOCKED),
                          note="pins checked before any earlier file ran; hashes in the log"),
             "G-RP5": RUN18.g_rp5(gates5, smoke, cmp5, extra5), "G-RP18": g_rp18(g18, smoke, cmp18, extra18),
             **g_card(rb, cr, role["g"]), "G-AQC": aqc}
    gates = {k: gates[k] for k in GATE_ORDER}
    RC.log("gates: " + json.dumps(short(gates)))
    RC.log("gate counts: " + json.dumps(gates, default=str))
    ref5 = LF.ref_rows(sets5)
    n_push = {kind: sum(1 for cs in pl["cases"] if cs["kind"] == kind) for kind in K.KINDS}
    top = dict(smoke=smoke, counts=dict(push_slots=n_push, tasks_without_push=pl["n_no_push"], cal=len(cal),
                                        rs_push_slots=role["g"]["rs_push"]),
               agent=dict(status=aq_status, llm_calls=0), code=code_hashes(),
               q=dict(r1_raises_right_aq=rb["q"]["r1_raises_right_aq"]))
    sets = dict(slots=rb["slots"], out={**rb["out"], **ref5["out"]}, agg={**rb["agg"], **ref5["agg"]},
                clean=cr["sums"], clean_by_rep=cr["by_rep"], units=rb["units"], cal=aq["cal"])
    del routed5, sets5
    d = RC.out_dir() / "sets"
    RC.save(d / "sets.pkl", sets)
    RC.save(d / "gates.pkl", gates)
    RC.save(d / "top.pkl", top)
    RC.log(f"per-set arrays saved ({len(sets['out'])} sets; {time.time() - t0:.0f} s; peak RAM {RC.peak_gb():.2f} GB)")
    if a.mode == "dry":
        lst1 = RC.listings()
        prev = dict(gates_preview=short(gates), listing_equal={n: bool(lst0[n] == lst1[n]) for n in lst0},
                    runtime_s=round(time.time() - t0), peak_ram_gb=round(RC.peak_gb(), 2), G_AQC=aqc)
        (RC.OUT / "dry" / "dry_check.json").write_bytes(RC.jbytes(prev))
        RC.log(f"dry done in {time.time() - t0:.0f} s (no score); listings equal {json.dumps(prev['listing_equal'])}")
        return
    finish(sets, gates, top, t0, a.mode, lst0)
    RC.log(f"done in {time.time() - t0:.0f} s; peak RAM {RC.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
