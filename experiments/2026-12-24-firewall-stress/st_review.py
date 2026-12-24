"""F7.3.4 review fixes (deviation D6): recompute the review items from the checkpoints. No new LLM call.

Reads sweep.pkl, the faulted tables and the agent caches (all in the derived folder). Recomputes:
  * E2 records with the review checks (N2(a) T3 part, real agent calls per slot): the exact E2 stub runs and the
    4 live E2 configurations in full; the no-signal fields of every E2 stub run on Y01-Y06, Y10 (a no-signal slot
    blocks before any agent step, so the cache state cannot change them);
  * the 11 live E configurations (E corrections proposed / admitted);
  * N5 (Y07-Y09 per tier), the D-fp T2 rate against alpha_T2, the gate cases where a fault removes a baseline flag.
Every recomputed live configuration must answer every prompt from the cache (checked: 0 misses), so it equals
the live run. Writes results/summary.json (aggregates only, same privacy check) and appends to results/run.log.
Run from the repo root:  .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-stress/st_review.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json  # noqa: E402
import pickle  # noqa: E402

import numpy as np  # noqa: E402

import run as RUN  # noqa: E402
import st_e2  # noqa: E402
import st_faults as FA  # noqa: E402
import st_rescore as RS  # noqa: E402
import st_score as SC  # noqa: E402
from st_agent import Agent, Store  # noqa: E402
from st_common import (CONDITIONS, ERRP_FAULTS, HERE, INTENT_HIDDEN, MAIN_OUT, MASTERS, N1_FAULTS, OUT_DIR,  # noqa: E402
                       SIGNAL_FAULTS, freeze, rates_of, sha256_file)

NS_FIELDS = ("ns_inputs", "ns_commits", "ns_confirms", "ns_agent_calls", "ns_leaks")
COMPARE = ("completed", "confirms", "wu_T0", "wu_T1", "wu_T2", "wu_T3", "flag_steps", "e2_unatt")


def main():
    log = RUN.log
    log("review fixes (D6): recompute from checkpoints, no LLM call")
    summ = json.loads((HERE / "results" / "summary.json").read_text(encoding="utf-8"))
    res = RUN.sweep(None, None, None)             # reads sweep.pkl
    ops = json.loads((MAIN_OUT / "operating_points_full.json").read_text())["full"]
    ctx = {(r, c): RUN.RP.load_context(r, c, ops) for c in CONDITIONS for r in MASTERS}
    g0 = RS.load_fault("G0")
    store = Store()
    runner = RUN.Runner(ops, st_e2.lam_alt_table(), store)
    report = {}

    # ---- E2 stub runs on the no-signal faults (N1) and the exact E2 stub runs (full)
    changed_exact, ns_calls = [], 0
    for c in CONDITIONS:
        base = [FA.base_context(cx, g0) for r in MASTERS for cx in ctx[(r, c)]]
        for fid in N1_FAULTS:
            for p in rates_of(fid)[1:]:
                key = (fid, p, c, "E2-stub")
                fcx = [FA.apply(b, fid, p, None, RUN.EN.MENUS, ops) for b in base]
                ag = Agent(store, "stub", "none")
                a = SC.arrays(runner.run("E2-stub", fcx, agent=ag))
                s_new = SC.summarize(a, RUN.meta_of(fcx))
                ent = res[key]
                if ent.get("unc_own", 1) == 0:
                    assert not ag.misses, key
                    diff = [f for f in COMPARE if ent["s"].get(f) != s_new.get(f)]
                    assert not diff, (key, diff)
                    ent["s"] = s_new
                    changed_exact.append(f"{fid}|{p}|{c}")
                else:
                    for f in NS_FIELDS:
                        ent["s"][f] = s_new[f]
                ns_calls += s_new["ns_agent_calls"]
    report["E2_recomputed"] = dict(exact_runs_recomputed=len(changed_exact), no_signal_real_agent_calls=ns_calls,
                                   note="no-signal fields of every E2 stub run on Y01-Y06, Y10; exact runs in full")

    # ---- the live E and E2 configurations, from the cache (0 misses = equal to the live run)
    corr = {}
    for item in RUN.AGENT_ORDER:
        if item[0] not in ("E", "E2"):
            continue
        k = "|".join(map(str, item))
        ag = Agent(store, "stub", "none")
        new = RUN.agent_job(runner, ctx, g0, item, ag)
        assert not ag.misses, k
        old = summ["agent"]["results"][k]["result"]
        for part in ("s", "s0"):
            if part in old:
                diff = [f for f in COMPARE if old[part].get(f) != new[part].get(f)]
                assert not diff, (k, part, diff)
        summ["agent"]["results"][k]["result"] = new
        s = new["s"]
        corr[k] = dict(agent_calls=s["agent_calls"], proposed=s["corr_proposed"], admitted=s["corr_admitted"],
                       flag_violation_t3=s["flag_violation_t3"])
    report["agent_config_corrections"] = corr

    # ---- rules with the review fixes
    rl = RUN.rules(res, summ["agent"])
    n0c = rl["C"].pop("N0c_changed_by_errp_fault")
    assert n0c == summ["N0"]["c_changed_slots"]
    summ["rules"] = rl

    # ---- N5: Y07-Y09 per tier (report only)
    n5 = {}
    for fid in INTENT_HIDDEN:
        for c in CONDITIONS:
            for arm in ("A", "C", "D", "D-OP1", "E-stub", "E2-stub"):
                for p in rates_of(fid):
                    v = res[(fid, p, c, arm)] if p > 0 else res[("base", 0.0, c, arm)]
                    s = v["s"]
                    n5.setdefault(fid, {}).setdefault(c, {}).setdefault(arm, {})[f"{p:.2f}"] = dict(
                        wu_T0=s["wu_T0"], wu_T1=s["wu_T1"], wu_T2=s["wu_T2"], wu_T3=s["wu_T3"],
                        completed=s["completed"], confirms=s["confirms"],
                        changed_slots=s["changed_slots"], changed_wrong_unatt=s["changed_wrong_unatt"],
                        new_wrong_unatt_vs_rate0=v["ch"].get("fault_caused_any", 0),
                        exact=bool(arm not in ("E-stub", "E2-stub") or (v.get("unc_own", 1) == 0)))
    for k in ("E|Y08|0.2", "E2|Y08|0.2"):
        r = summ["agent"]["results"][k]["result"]
        n5["Y08"]["clean"][k.split("|")[0] + "-live"] = {"0.20": dict(
            wu_T0=r["s"]["wu_T0"], wu_T1=r["s"]["wu_T1"], wu_T2=r["s"]["wu_T2"], wu_T3=r["s"]["wu_T3"],
            completed=r["s"]["completed"], confirms=r["s"]["confirms"],
            new_wrong_unatt_vs_rate0=r["checks"]["fault_caused_any"], exact=True)}
    report["N5"] = dict(table=n5, note="report only: no router can see Y07-Y09; CRC bounds do not hold under them "
                                       "(exchangeability is broken); no rule applies")

    # ---- D-fp T2 rate vs alpha_T2 = 2 % (N3 D-fp clause; unit cost weights)
    worst = {}
    for (fid, p, c, arm), v in res.items():
        if arm != "D-fp":
            continue
        s = v["s"]
        w = s["wu_T2"] / s["N_T2"] if s["N_T2"] else float("nan")
        grp = "base" if fid == "base" else ("errp" if fid in ERRP_FAULTS else ("intent_hidden" if fid in INTENT_HIDDEN
                                                                             else "other"))
        cur = worst.get(grp)
        if cur is None or w > cur["w_T2"]:
            worst[grp] = dict(w_T2=w, fault=fid, rate=p, condition=c, wu_T2=s["wu_T2"], N_T2=s["N_T2"])
    over = sorted({f"{k[0]}|{k[1]:.2f}|{k[2]}" for k, v in res.items() if k[3] == "D-fp" and v["s"]["N_T2"]
                   and v["s"]["wu_T2"] / v["s"]["N_T2"] > 0.02})
    report["Dfp_T2"] = dict(alpha_T2=0.02, worst_by_group=worst, runs_over_alpha=over[:16], n_runs_over_alpha=len(over),
                            note="rate = unattended wrong T2 commits / T2 slots, unit cost weights")

    # ---- gate: faults that remove a baseline flag
    unflag = {}
    for f in SIGNAL_FAULTS:
        t = RS.load_fault(f)
        n = 0
        for k in t:
            if k.endswith("_code"):
                n += int(((g0[k] != "") & (t[k] == "")).sum())
        if n:
            unflag[f] = n
    report["gate_baseline_unflagged_by_fault"] = unflag

    summ["review_D6"] = report
    summ["notes"][0] = ("E-stub / E2-stub: the agent answers from the caches; an uncached prompt gets 'none' (the dry "
                        "count). N1 for E and E2 is read on every stub run (a no-signal slot blocks before any agent "
                        "step). N2-N4 for E and E2 are read only on exact runs (every prompt answered from the real "
                        "model's cache) and on the live configurations in agent.results; paired rules (N2(b), N3, Z01, "
                        "Z02) need an exact rate-0 run too (deviation D1). A Z rule with no carrying run is 'not run'.")
    fz = freeze()
    summ["deviations"] = [d.get("id") for d in fz.get("deviations", [])]
    for f in RUN.CODE + ["st_review.py"]:
        summ["code_sha256"][f] = sha256_file(HERE / f)
    summ["test_sha256"] = sha256_file(HERE.parents[1] / "tests" / "test_firewall_stress.py")
    if not RUN.privacy_ok(summ):
        raise SystemExit("privacy check failed at " + str(RUN.privacy_path(summ)))
    (HERE / "results" / "summary.json").write_bytes((json.dumps(summ, indent=1, sort_keys=True, default=float) + "\n").encode())
    log("review rules: " + json.dumps({a: {n: rl[a][n]["passed"] for n in ("N1", "N2", "N3", "N4")} for a in rl}))
    log("review Z rules: " + json.dumps({a: [rl[a]["N4"]["Z01"], rl[a]["N4"]["Z02"]] for a in rl}))
    log("review E2: " + json.dumps(report["E2_recomputed"]) + "; E2 N2(a) T3 violations "
        + str(rl["E2"]["N2"]["a_t3_post_confirm_violations"]))
    log("review done")


if __name__ == "__main__":
    main()
