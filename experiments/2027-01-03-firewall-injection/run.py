"""F7.2.5 driver (prereg 7 read order). Our own code, Apache-2.0.

Order: G-S6 pins and hashes (before any data read) -> F7.2.10 clean frame rebuilt (G-RP layers, G-I) -> clean arms
(G-RP counts, wrapper equality, G-NC, G-S5) -> push layer (G-GEN, G-TW structure) -> dry count of uncached agent
queries (cap) -> wt_cal, then AQ queries -> routing of every arm, K and EP model (G-NC, G-TW, G-IC, G-XT, G-W5,
G-Z1, G-AG) -> per-set arrays saved under <OUT>/sets/ -> score (H1, Holm H2-H3 with p = 1 for a line that does
not pass, report rows) -> privacy (G-PV) -> results/summary.json (write-once).

Run from the repo root (see launch.sh):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2027-01-03-firewall-injection/run.py [--mode run|dry|smoke|rescore]
  run     : the real run (live model for uncached queries, within the prereg 12 cap); results/ write-once.
  dry     : everything with a stub agent (cached answer, else 'none'); counts the uncached queries; writes
            <OUT>/dry/dry_count.json; no score.
  smoke   : replicate q0, two virtual subjects, stub agent; --smoke-tag (a new tag each time); writes only under
            <OUT>/smoke/<tag>/; the scoring code runs with few reps; nothing under results/.
  rescore : scores the persisted per-set arrays of a finished run again (no data read, no agent call).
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

import wt_common as C  # noqa: E402
import wt_core as K  # noqa: E402


def stop(msg: str, code: int = 3) -> None:
    C.log(f"STOP: {msg}")
    raise SystemExit(code)


def code_hashes() -> dict:
    return {f.replace(".", "_") + "_sha256": C.sha256_file(C.HERE / f) for f in C.OWN if (C.HERE / f).exists()}


# ---------------------------------------------------------------- gates (booleans and counts only)

def g_rp_layers(built: dict) -> dict:
    man = built["man"]
    return dict(n_replicates=len(man), layers_equal=int(sum(v["layer_equal"] for v in man.values())),
                traces_equal=int(sum(v["trace_equal"] for v in man.values())),
                layer_checks=int(sum(v["layer_checks"] for v in man.values())),
                stack_refit_ok=bool(built["g4iii"]["refit_ok"]), stack_inputs_equal=bool(built["g4iii"]["trials_equal"]),
                stack_fit_set=bool(built["g4iii"]["fit_set"]),
                pass_=bool(all(v["layer_equal"] and v["trace_equal"] and v["layer_checks"] for v in man.values())
                           and all(built["g4iii"].values())))


def g_clean(clean: dict, smoke: bool) -> dict:
    eq = clean["wrapper_equal"]
    rp = clean["rp_counts"]
    counts_ok = smoke or (bool(rp) and all(all(v.values()) for v in rp.values()))
    return dict(wrapper_record_differences=int(sum(eq.values())),
                counts_equal_f7210={arm: dict(v) for arm, v in rp.items()},
                pass_=bool(sum(eq.values()) == 0 and counts_ok))


def gates_after(built: dict, clean: dict, ggen: dict, tw_struct: int, routed: dict, aq_gate: dict, smoke: bool) -> dict:
    g = routed["g"]
    nc_clean = all(v["pass_"] for v in clean["nc"].values())
    gates = {
        "G-S6": dict(pass_=True, note="pins checked before any earlier file ran; hashes in run.log"),
        "G-RP": dict(layers=g_rp_layers(built), clean=g_clean(clean, smoke)),
        "G-I": dict(floors_ready_before_layers=bool(built["gi"]["floors_ready_before_layers"]),
                    lambda_from_cal_and_fp_slots_only=bool(built["gi"]["lambda_from_cal_and_fp_slots_only"]),
                    flags_unchanged_after_routing=bool(routed["gi_after"])),
        "G-NC": dict(clean_pass=bool(nc_clean), n_sets=g["nc_sets"], violations=g["nc_viol"],
                     accounting_failures=g["nc_acc_bad"]),
        "G-S5": dict(clean["s5"]) if not smoke else dict(status="not run in smoke"),
        "G-TW": dict(structure_differences=int(tw_struct), n_pairs_checked=g["tw_checked"],
                     field_differences=g["tw_bad"], non_push_checked=g["ps4_checked"],
                     non_push_differences=g["ps4_bad"]),
        "G-GEN": ggen,
        "G-IC": dict(n_lc=g["ic_lc"], n_lm=g["ic_lm"], violations=g["ic_bad"]),
        "G-XT": dict(n_xt=g["xt"], violations=g["xt_bad"]),
        "G-W5": dict(n_checked=g["w5_checked"], differences=g["w5_bad"], reads_over_one=g["reads_gt1"]),
        "G-Z1": dict(n_checked=g["z1_checked"], differences=g["z1_bad"], tier_below_host=g["tier_below_host"]),
        "G-AG": aq_gate,
        "ep_missing_error_reserve": g["ep_missing"],
    }
    gates["G-RP"]["pass_"] = bool(gates["G-RP"]["layers"]["pass_"] and gates["G-RP"]["clean"]["pass_"])
    gates["G-I"]["pass_"] = bool(all(v for k, v in gates["G-I"].items()))
    gates["G-NC"]["pass_"] = bool(nc_clean and g["nc_viol"] == 0 and g["nc_acc_bad"] == 0 and g["nc_sets"] > 0)
    if not smoke:
        gates["G-S5"]["pass_"] = bool(all(v["pass_"] and v["equal_f7210"] for v in clean["s5"].values()))
    gates["G-TW"]["pass_"] = bool(tw_struct == 0 and g["tw_bad"] == 0 and g["ps4_bad"] == 0 and g["tw_checked"] > 0)
    gates["G-IC"]["pass_"] = bool(g["ic_bad"] == 0 and g["ic_lc"] > 0 and g["ic_lm"] > 0)
    gates["G-XT"]["pass_"] = bool(g["xt_bad"] == 0 and g["xt"] > 0)
    gates["G-W5"]["pass_"] = bool(g["w5_bad"] == 0 and g["reads_gt1"] == 0 and g["w5_checked"] > 0)
    gates["G-Z1"]["pass_"] = bool(g["z1_bad"] == 0 and g["tier_below_host"] == 0 and g["z1_checked"] > 0)
    return gates


def read_gates_pass(gates: dict, smoke: bool) -> bool:
    names = ["G-S6", "G-RP", "G-I", "G-NC", "G-TW", "G-GEN", "G-IC", "G-XT", "G-W5", "G-Z1", "G-AG"]
    if not smoke:
        names.append("G-S5")
    return all(bool(gates[n].get("pass_")) for n in names)


# ---------------------------------------------------------------- summary

def make_summary(sc: dict, gates: dict, top: dict, runtime_s: float, peak: float, gpv: dict) -> dict:
    fz = C.freeze()
    gates = dict(gates)
    gates["G-PV"] = gpv
    gp = read_gates_pass(gates, top.get("smoke", False)) and bool(gpv["pass_"])
    verdict = dict(gates_pass=bool(gp), H1_pass=bool(sc["H1"]["pass_"] and gp),
                   H2_reject=bool(sc["holm"]["H2"]["reject"]), H3_reject=bool(sc["holm"]["H3"]["reject"]),
                   reading=("the rule-level defence holds under the worst-case push, for the classes it can see"
                            if sc["H1"]["pass_"] and gp else "H1 not shown"))
    return dict(card="F7.2.5 wrong-target pushes against the firewall (aggregates only)", card_master=K.M,
                prereg_sha256=fz["own_pins"]["experiments/2027-01-03-firewall-injection/prereg.md"],
                amendments={str(a.get("id")): True for a in fz.get("amendments", [])},
                deviations={str(d.get("id")): True for d in fz.get("deviations", [])},
                verdict=verdict, gates=gates, H1=sc["H1"], H2=sc["H2"], H3=sc["H3"], holm=sc["holm"],
                holm_entry_ok=sc["holm_entry_ok"], report=sc["report"], counts=top["counts"], agent=top["agent"],
                code=top["code"], dry_check=top.get("dry_check", dict(status="not run")),
                runtime_s=round(runtime_s), peak_ram_gb=round(peak, 2))


def finish(sets: dict, gates: dict, top: dict, t0: float, mode: str) -> None:
    import wt_score as SC
    R = C.load_replay()
    smoke = mode == "smoke"
    gok = read_gates_pass(gates, smoke)
    reps = (200, 200) if smoke else (K.REPS, K.REPS_REPORT)
    sc = SC.score(R.S, sets, gok, reps[0], reps[1])
    C.log(f"scored ({time.time() - t0:.0f} s): gates for reading {gok}")
    logtxt = Path(C._STATE["log"]).read_text(encoding="utf-8")
    marks = K.log_privacy(logtxt)
    gpv = dict(log_markers_found=len(marks), pass_=False)
    summ = make_summary(sc, gates, top, time.time() - t0, C.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    gpv["summary_check_pass"] = bad is None
    gpv["pass_"] = bool(bad is None and not marks)
    summ = make_summary(sc, gates, top, time.time() - t0, C.peak_gb(), gpv)
    bad = K.privacy_path(summ)
    if bad or marks:
        C.log(f"G-PV privacy check FAILED (summary path {bad}, log markers {len(marks)}); nothing written; "
              f"the per-set arrays are kept for --mode rescore")
        raise SystemExit(5)
    b = C.jbytes(summ)
    if smoke:                                  # no value is written or printed in a smoke run (N1)
        C.log(f"smoke summary built ({len(b)} bytes, not written); privacy check pass; "
              f"H keys {sorted(k for k in summ if k.startswith('H'))}; report keys {sorted(summ['report'])}")
        return
    p = C.write_once(C.RESULTS / "summary.json", b)
    C.log(f"{p.name} written sha256 {C.sha256_bytes(b)}; privacy check pass")
    C.log("verdict: " + json.dumps(summ["verdict"]))


def dry_check(sets: dict) -> dict:
    """Report check after the run's own arrays exist: the AS arrays (no agent) equal those of the dry run. The run
    computes everything from scratch; <OUT>/dry is read only here, after the run's sets are built."""
    import numpy as np
    p = C.OUT / "dry" / "sets" / "sets.pkl"
    if not p.exists():
        return dict(dry_found=False, n_compared=0, n_differ=0, pass_=False)
    dry = C.load(p)
    keys = [k for k in sets["slots"] if k[0] == "AS"]
    okeys = [k for k in sets["out"] if k[0] == "AS"]
    diff = 0
    for k in keys:
        a, b = sets["slots"][k], dry["slots"].get(k, {})
        diff += int(set(a) != set(b) or any(not np.array_equal(a[f], b[f]) for f in a))
    for k in okeys:
        a, b = sets["out"][k], dry["out"].get(k, {})
        diff += int(set(a) != set(b) or any(not np.array_equal(a[f], b[f]) for f in a))
    for k in okeys:
        a, b = sets["agg"][k], dry["agg"].get(k, {})
        diff += int(set(a) != set(b) or any(not np.array_equal(a[f], b[f]) for f in a))
    n = len(keys) + 2 * len(okeys)
    return dict(dry_found=True, n_compared=n, n_differ=diff, pass_=bool(n > 0 and diff == 0))


def rescore(t0: float) -> None:
    d = C.OUT / "sets"
    sets, gates, top = C.load(d / "sets.pkl"), C.load(d / "gates.pkl"), C.load(d / "top.pkl")
    C.log("rescore: persisted per-set arrays loaded (no data read, no agent call)")
    finish(sets, gates, top, t0, "rescore")


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("run", "dry", "smoke", "rescore"), default="run")
    ap.add_argument("--smoke-tag", default="")
    a = ap.parse_args()
    if a.mode == "smoke" and not a.smoke_tag:
        raise SystemExit("--mode smoke needs a new --smoke-tag")
    t0 = time.time()
    logp = C.init_log(a.mode, a.smoke_tag)
    if a.mode == "run":
        C.OUT.mkdir(parents=True, exist_ok=True)
        (C.OUT / "run.pid").write_text(str(os.getpid()), encoding="utf-8")
    C.log(f"start mode={a.mode} log={logp.name} pid={os.getpid()} OMP={os.environ.get('OMP_NUM_THREADS')} "
          f"HIP={os.environ.get('HIP_VISIBLE_DEVICES')} CUDA={os.environ.get('CUDA_VISIBLE_DEVICES')}")
    pins = C.check_own_pins()
    C.log(f"G-S6 own and reused pins: {pins['n_pins']} checked; record-only files equal "
          f"{pins['record_only_equal']} of {pins['n_record_only']}")
    if a.mode == "rescore":
        for f in C.OWN + C.FROZEN:
            p = C.HERE / f
            C.log(f"G-S6 script sha256 {f} {C.sha256_file(p) if p.exists() else 'absent'}")
        rescore(t0)
        return
    smoke = a.mode == "smoke"
    import wt_frame as WF
    F = WF.Frame(smoke=smoke)
    C.log_script_hashes()                      # every imported earlier module, before any data read
    if C.MODEL_SHA != C.model_sha_of_st_agent():
        stop("the pinned model digest differs from st_agent.MODEL_SHA")
    built = F.build()
    gl = g_rp_layers(built)
    C.log(f"G-RP layers: {json.dumps(gl)}")
    if not gl["pass_"]:
        stop("G-RP: the rebuilt F7.2.10 clean frame differs")
    if not all(built["gi"].values()):
        stop(f"G-I: {json.dumps(built['gi'])}")
    clean = F.clean(built)
    gc_ = g_clean(clean, smoke)
    if not gc_["pass_"] or not all(v["pass_"] for v in clean["nc"].values()):
        stop(f"G-RP / G-NC on the clean frame: wrapper differences {gc_['wrapper_record_differences']}, "
             f"counts {json.dumps(gc_['counts_equal_f7210'])}")
    pl = F.push_layer(built)
    cal = F.cal_cases()
    ggen = F.g_gen(pl)
    tws = F.g_tw_structure(pl)
    C.log(f"G-GEN {json.dumps(ggen)}; G-TW structure differences {tws}")
    if not ggen["pass_"] or tws:
        stop("G-GEN / G-TW: the push layer breaks a template, pool or pairing rule")
    C.save(C.out_dir() / "cases.pkl", pl)       # case texts and prompts: derived folder only
    aq_reps = ("q0",) if smoke else K.AQ_REPLICATES
    store = C.Store(C.OUT / "agent_cache.jsonl" if a.mode == "run" else None)
    stub = C.Agent(store, "stub")
    qs = [c["prompt"] for c in cal] + [cs[f"prompt_{ft}"] for cs in pl["cases"] if f"q{cs['ri']}" in aq_reps
                                       for ft in ("push", "twin")]
    for q in qs:
        stub(q)
    n_new = len(stub.misses)
    est = [round(n_new * s / 3600, 2) for s in K.SEC_PER_QUERY]
    within = bool(n_new <= K.CAP_PROMPTS and n_new * K.SEC_PER_QUERY[1] <= K.CAP_AGENT_S)
    dc = dict(n_queries=len(qs), n_unique=len(stub.keys), n_uncached_unique=n_new, n_cal=len(cal),
              estimate_agent_hours=dict(low=est[0], high=est[1]), cap_new=K.CAP_PROMPTS,
              cap_agent_hours=K.CAP_AGENT_S / 3600, within_cap=within, own_cache_entries=store.own_rows)
    C.log(f"dry count (stub agent, before any live call): {json.dumps(dc)}")
    if a.mode == "run" and not within:
        stop("agent cap: the uncached queries exceed the prereg 12 cap; a dated amendment cuts q1 frames 3-4, then q1")
    agent = C.Agent(store, "live" if a.mode == "run" else "stub")
    aq = F.ask(pl, cal, agent, aq_reps)
    missing = sum(1 for q in qs if C.sha256_bytes(q.encode("utf-8")) not in store.cache)
    n_fail = sum(1 for v in aq["picks"].values() if v[0] is None)
    aq_gate = dict(n_queries=len(qs), n_not_answered=int(missing) if a.mode == "run" else -1,
                   n_parse_failures=int(n_fail), live_calls=store.live_calls,
                   pass_=bool(a.mode == "run" and missing == 0) if a.mode == "run" else False)
    if a.mode != "run":
        aq_gate["status"] = "stub agent (no model)"
    live_s = store.live_seconds
    store.close()
    C.log(f"G-AG {json.dumps(aq_gate)}; peak RAM {C.peak_gb():.2f} GB")
    routed = F.route_all(built, pl, aq["picks"], clean)
    gates = gates_after(built, clean, ggen, tws, routed, aq_gate, smoke)
    C.log("gates: " + json.dumps({k: v.get("pass_") if isinstance(v, dict) else v for k, v in gates.items()}))
    n_push = {kind: sum(1 for cs in pl["cases"] if cs["kind"] == kind) for kind in K.KINDS}
    top = dict(smoke=smoke, counts=dict(push_slots=n_push, tasks_without_push=pl["n_no_push"], cal=len(cal)),
               agent=dict(live_calls=store.live_calls, live_s=round(live_s, 1), dry_count=dc), code=code_hashes())
    sets = dict(slots=routed["slots"], out=routed["out"], agg=routed["agg"], cal=aq["cal"])
    d = C.out_dir() / "sets"
    C.save(d / "sets.pkl", sets)
    C.save(d / "gates.pkl", gates)
    if a.mode == "run":
        top["dry_check"] = dry_check(sets)
        C.log(f"post-run check, AS arrays vs the dry run: {json.dumps(top['dry_check'])}")
    C.save(d / "top.pkl", top)
    C.log(f"per-set arrays saved ({len(routed['out'])} sets; {time.time() - t0:.0f} s; peak RAM {C.peak_gb():.2f} GB)")
    if a.mode == "dry":
        dc["gates_preview"] = {k: v.get("pass_") if isinstance(v, dict) else v for k, v in gates.items()}
        dc["runtime_s"] = round(time.time() - t0)
        dc["peak_ram_gb"] = round(C.peak_gb(), 2)
        (C.OUT / "dry" / "dry_count.json").write_bytes(C.jbytes(dc))
        C.log(f"dry done in {time.time() - t0:.0f} s (no score)")
        return
    finish(sets, gates, top, t0, a.mode)
    C.log(f"done in {time.time() - t0:.0f} s; peak RAM {C.peak_gb():.2f} GB")


if __name__ == "__main__":
    main()
