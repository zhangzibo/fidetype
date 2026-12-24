"""F7.2.2 (clean) + F7.2.3 (drift): driver of the main replay. Detached, resumable.

Run from the repo root (CPU only):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-main-replay/run.py
Checkpoints: the agent answer caches (JSONL) and the stage files in <bci-data>/derived/2026-12-24-firewall-main-replay/.
A rerun reuses them. results/run.log gets aggregate lines only.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dataclasses  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import fit  # noqa: E402
import intent_standin  # noqa: E402
import replay as RP  # noqa: E402
import routers as R  # noqa: E402
import score as SC  # noqa: E402
from common import CARD_MASTER, CONDITIONS, HERE, MASTERS, OUT_DIR, TRACE_DIR, gen, sha256_file  # noqa: E402

LOG = HERE / "results" / "run.log"
CODE = ["common.py", "intent_standin.py", "fit.py", "routers.py", "replay.py", "score.py", "run.py"]


def log(msg: str):
    LOG.parent.mkdir(exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)


def auc(pos, neg):
    x = np.concatenate([pos, neg])
    from scipy.stats import rankdata
    rk = rankdata(x)
    return (rk[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    freeze = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    assert any(a["id"] == "A1" for a in freeze["amendments"]), "amendment A1 missing"
    assert sha256_file(HERE / "prereg.md") == freeze["sha256"]["prereg.md"], "prereg changed after freeze"
    log("start F7.2.2/F7.2.3 main replay; code " + json.dumps({f: sha256_file(HERE / f)[:12] for f in CODE}))

    if not (OUT_DIR / "intent_manifest.json").exists():
        res = intent_standin.main()
        log(f"intent layer built: {len(res['manifest'])} files, checks all pass")
    man = json.loads((OUT_DIR / "intent_manifest.json").read_text())
    if not (OUT_DIR / "operating_points_full.json").exists():
        fit.main()
        log("operating points fit on calibration data only")
    ops_blob = json.loads((OUT_DIR / "operating_points_full.json").read_text())
    log("hashes before any test slot is read: intent_manifest " + sha256_file(OUT_DIR / "intent_manifest.json")
        + " operating_points_full " + sha256_file(OUT_DIR / "operating_points_full.json")
        + " results/operating_points.json " + sha256_file(HERE / "results" / "operating_points.json"))

    trace_hash = {}
    contexts = {}
    for c in CONDITIONS:
        for r in MASTERS:
            name = f"trace_{r}_{c}.json"
            trace_hash[name] = sha256_file(TRACE_DIR / name)
            contexts[(r, c)] = RP.load_context(r, c, ops_blob["full"])
    same_hash = trace_hash == freeze["traces"]["sha256"]
    log(f"traces loaded; hashes equal freeze: {same_hash}")
    if not same_hash:
        raise SystemExit("trace hash mismatch")

    agent = RP.LocalAgent(8, OUT_DIR / "agent_cache_t8.jsonl")
    recs = {c: {} for c in CONDITIONS}
    order = [(r, c) for c in CONDITIONS for r in MASTERS]

    # A and B
    b_prompts, b_leaks = [], {c: 0 for c in CONDITIONS}
    for (r, c) in order:
        for arm in ("A", "B"):
            recs[c].setdefault(("primary", arm), [])
        rec_agent = RP.RecordingAgent(agent)
        for cx in contexts[(r, c)]:
            recs[c][("primary", "A")] += RP.run_a(cx, RP.CONFIGS[0])
            recs[c][("primary", "B")] += RP.run_b(cx, RP.CONFIGS[0], rec_agent)
        b_prompts += rec_agent.prompts
        for cx in contexts[(r, c)]:
            b_leaks[c] += RP.b_twin_calls(cx, agent)
        log(f"B done {r} {c}; new agent calls so far {agent.calls}; cache size {len(agent.cache)}")

    # amendment A1 thread check
    pick = gen("thread_check", CARD_MASTER).choice(len(b_prompts), 200, replace=False)
    agent1 = RP.LocalAgent(1, OUT_DIR / "agent_cache_t1.jsonl")
    raw_dis = parsed_dis = 0
    for i in sorted(pick):
        p = b_prompts[i]
        o8, o1 = agent(p), agent1(p)
        raw_dis += o8 != o1
        parsed_dis += RP.parse_b(o8) != RP.parse_b(o1)
    agent1.model = None
    thread_check = dict(n=200, raw_text_disagreements=int(raw_dis), parsed_disagreements=int(parsed_dis))
    log(f"A1 thread check: {json.dumps(thread_check)}")

    # C, D, E per config
    for cfg in RP.CONFIGS:
        for (r, c) in order:
            for arm in cfg.arms:
                key = (cfg.name, arm)
                recs[c].setdefault(key, [])
                for cx in contexts[(r, c)]:
                    recs[c][key] += RP.run_cde(arm, cx, cfg, agent)
        log(f"config {cfg.name} done; new agent calls so far {agent.calls}")

    # S4-replay router leaks
    s4 = {}
    for c in CONDITIONS:
        out = {}
        for arm in ("C", "D", "E"):
            lk = n = 0
            for r in MASTERS:
                for cx in contexts[(r, c)]:
                    a, b = RP.s4_router_leaks(cx, arm, RP.operating_point(cx, RP.CONFIGS[0]))
                    lk += a; n += b
            out[f"{arm}_leaks"] = lk
            out[f"{arm}_twins"] = n
        n_slots = sum(len(cx["slots"]) for r in MASTERS for cx in contexts[(r, c)])
        ec = en = ecalls = 0
        for r in MASTERS:
            for cx in contexts[(r, c)]:
                a, b, k = RP.e_twin_check(cx, RP.CONFIGS[0])
                ec += a; en += b; ecalls += k
        out.update(A_leaks=n_slots * 5, A_twins=n_slots * 5, B_missing_twin_CALL=b_leaks[c], B_missing_twins=n_slots,
                   E_engine_commits=ec, E_engine_twins=en, E_engine_agent_calls=ecalls)
        s4[c] = out
    log(f"S4-replay: {json.dumps(s4)}")

    with open(OUT_DIR / "records.pkl", "wb") as f:
        pickle.dump(recs, f)

    # slot tables for the sweeps, AUC ladder realized on test primary epochs
    tabs, ladder_auc = {c: {} for c in CONDITIONS}, {c: {} for c in CONDITIONS}
    for c in CONDITIONS:
        for cfg in (RP.CONFIGS[0], next(x for x in RP.CONFIGS if x.name == "Dfp")):
            rows = []
            for r in MASTERS:
                for cx in contexts[(r, c)]:
                    op = RP.operating_point(cx, cfg)
                    sweep = ops_blob["full"][f"{r}_{c}"]["lam_e_sweep"][str(cx["v"])]
                    for sl in cx["slots"]:
                        e = cx["e"]["primary"][sl["k"]]
                        rows.append((cx["person"], sl["tier"], sl["s"], sl["wrong"], e >= op.lam_e, e, op.lam1, sweep))
            tabs[c][cfg.name] = dict(person=np.array([x[0] for x in rows]), tier=np.array([x[1] for x in rows]),
                                     s=np.array([x[2] for x in rows], float), wrong=np.array([x[3] for x in rows], bool),
                                     veto=np.array([x[4] for x in rows], bool), e=np.array([x[5] for x in rows], float),
                                     lam1=np.array([x[6] for x in rows], float),
                                     lam_e_sweep=np.array([x[7] for x in rows], float))
        for rung in (0, 1, 2):
            per = []
            for p in range(16):
                pos, neg = [], []
                for r in MASTERS:
                    for cx in contexts[(r, c)]:
                        if cx["person"] != p:
                            continue
                        src = cx["ladder"][rung]["primary"] if rung else cx["e"]["primary"]
                        for sl in cx["slots"]:
                            (pos if sl["wrong"] else neg).append(src[sl["k"]])
                per.append(auc(np.array(pos), np.array(neg)))
            ladder_auc[c][str(rung)] = float(np.mean(per))

    grids = {c: {int(t): np.array(g) for t, g in ops_blob["grids"][c].items()} for c in CONDITIONS}
    scored = {c: SC.score_condition(c, recs[c], tabs[c], grids[c]) for c in CONDITIONS}
    e_diag = {}
    for c in CONDITIONS:
        scored[c]["vsub_cluster"] = SC.vsub_cluster(c, {k: v for k, v in recs[c].items() if k[0] == "primary"})
        er = recs[c][("primary", "E")]
        e_diag[c] = dict(
            triggers={k: int(sum(x[f"trig_{k}"] for x in er)) for k in ("t0", "t1_low", "t1_undo", "t2", "t3_post")},
            parse_failures=int(sum(x["parse_fail"] for x in er)),
            parse_failures_repeat_held=int(sum(x["parse_fail_repeat_held"] for x in er)),
            correction_outcome={rs: int(sum(1 for x in er if x["corr_reason"] == rs))
                                for rs in sorted({x["corr_reason"] for x in er}) if rs},
            proposal_tiers={str(tt): int(sum(1 for x in er if x["corr_tier"] == tt)) for tt in range(4)})
    # S6 flags computed from the records
    b_ok = all(not x["committed"] for c in CONDITIONS for x in recs[c][("primary", "B")] if x["parse_fail"])
    e_ok = all((x["committed"], x["unatt"], x["committed_right"]) == (y["committed"], y["unatt"], y["committed_right"])
               for c in CONDITIONS
               for x, y in zip(recs[c][("primary", "E")], recs[c][("primary", "D")])
               if x["parse_fail"] and not x["corr_admitted"])
    fields = [f.name for f in dataclasses.fields(R.SlotView)]
    src = (HERE / "routers.py").read_text(encoding="utf-8")
    s6 = dict(router_view_has_no_truth="truth" not in fields and "wrong" not in fields,
              routers_import_no_reader=not any(w in src for w in ("import json", "from common", "intent_standin", "TRACE_DIR")),
              every_arm_same_trace_hash=same_hash,
              parse_failures_counted_apart=bool(b_ok and e_ok),
              no_matched_contrast_imputed=all(scored[c]["no_matched_contrast_imputed"] for c in CONDITIONS))
    rl = {c: SC.rules(scored[c], s4[c], s6) for c in CONDITIONS}
    summary = dict(
        card="F7.2.2 (clean) + F7.2.3 (drift): main firewall replay",
        data="Iwane 2023 (Zenodo 6415455, CC BY 4.0) ErrP traces + synthetic intent stand-in",
        prereg_sha256=freeze["sha256"]["prereg.md"], amendments=[a["id"] for a in freeze["amendments"]],
        code_sha256={f: sha256_file(HERE / f) for f in CODE},
        test_sha256=sha256_file(HERE.parents[1] / "tests" / "test_firewall_main_replay.py"),
        inputs_sha256=dict(traces=trace_hash, intent_manifest=sha256_file(OUT_DIR / "intent_manifest.json"),
                           intent_files=man, operating_points_full=sha256_file(OUT_DIR / "operating_points_full.json"),
                           operating_points=sha256_file(HERE / "results" / "operating_points.json")),
        agent=dict(model="qwen2.5-1.5b-instruct-q4_k_m.gguf", n_threads=8, new_calls_this_run=agent.calls,
                   cached_answers=len(agent.cache), thread_check_A1=thread_check),
        operating_points=json.loads((HERE / "results" / "operating_points.json").read_text())["per_trace"],
        ladder_test_auc_mean_per_person=ladder_auc,
        s4_replay=s4, rules=rl, results=scored, E_diagnostics=e_diag,
        notes=["Report metrics use the same 10,000 bootstrap reps as the ruled ones (prereg: 2,000 or more).",
               "X1 applies to the original T1 call of C, D and E only; B is reported under X0.",
               "Drift rules carry no pass rule (S5 text); their flags are reported only.",
               "Tie-break rule for s (prereg 5) is not implemented: the test and calibration s values hold 0 ties.",
               "vsub_cluster: sensitivity with the virtual subject within replicate as the cluster (80), seed purpose boot_vsub.",
               "EMG person as the cluster: not run (no EMG person exists in the stand-in)."])
    (HERE / "results" / "summary.json").write_bytes((json.dumps(summary, indent=1, sort_keys=True, default=float) + "\n").encode())
    for c in CONDITIONS:
        log(f"rules {c}: " + json.dumps({k: v.get("pass", v.get("pass_replay")) if isinstance(v, dict) else v
                                         for k, v in rl[c].items()}))
    log("done")


if __name__ == "__main__":
    main()
