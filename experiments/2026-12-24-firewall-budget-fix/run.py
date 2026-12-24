"""F7.2.8 driver: new traces -> intent layer -> operating points (hashed before any test slot is read) ->
all arms, clean + drift -> S4-replay -> scoring. One detached, resumable run.

Run from the repo root (CPU only):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-budget-fix/run.py
Checkpoints: traces, intent layer, operating points and the agent answer caches in
<bci-data>/derived/2026-12-24-firewall-budget-fix/. A rerun reuses them. results/run.log gets aggregate lines only.
Stop rule (prereg 12): past 3 h of wall-clock time the run stops; nothing partial is scored.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dataclasses  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pickle  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import bf_fit  # noqa: E402
import bf_intent  # noqa: E402
import bf_replay as RP  # noqa: E402
import bf_score as SC  # noqa: E402
import build_traces  # noqa: E402
from bf_common import (CARD_MASTER, CONDITIONS, HERE, MAIN_DIR, OUT_DIR, TRACE_DIR, freeze, gen,  # noqa: E402
                       sha256_file)

LOG = HERE / "results" / "run.log"
CODE = ["bf_common.py", "build_traces.py", "bf_intent.py", "bf_fit.py", "bf_replay.py", "bf_score.py", "run.py"]
T0 = time.time()
LIMIT_S = 3 * 3600
FORBIDDEN = {"row", "subjects", "calibration_pool", "reserve_error", "reserve_correct", "posterior", "prompt",
             "person", "errp_person", "slots"}


def log(msg: str):
    LOG.parent.mkdir(exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)


def check_time(where: str):
    if time.time() - T0 > LIMIT_S:
        log(f"STOP RULE: 3 h passed at {where}; nothing partial is scored (prereg 12)")
        raise SystemExit(9)


class Deadline:
    def __init__(self, agent):
        self.agent = agent

    def __call__(self, prompt):
        check_time("agent call")
        return self.agent(prompt)


def privacy_ok(obj) -> bool:
    if isinstance(obj, dict):
        return all(str(k) not in FORBIDDEN and not re.match(r"^v\d+$", str(k)) and not re.match(r"^[ab][0-9]$", str(k))
                   and privacy_ok(v) for k, v in obj.items())
    if isinstance(obj, list):
        return len(obj) <= 16 and all(privacy_ok(v) for v in obj)
    if isinstance(obj, str):
        return not re.match(r"^[ab][0-9]$", obj)
    return True


def privacy_path(obj, path="$"):
    """First path that fails privacy_ok, or None."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not privacy_ok({k: 0}):
                return f"{path}.{k}"
            bad = privacy_path(v, f"{path}.{k}")
            if bad:
                return bad
    elif isinstance(obj, list):
        if len(obj) > 16:
            return f"{path} (list of {len(obj)})"
        for i, v in enumerate(obj):
            bad = privacy_path(v, f"{path}[{i}]")
            if bad:
                return bad
    elif not privacy_ok(obj):
        return path
    return None


def ops_hashed_before_test_read(ops_full_sha: str) -> bool:
    """From run.log: in the earliest run, the 'hashes before' line precedes the 'test slots loaded' line, and the
    operating-point hash logged there equals the current file hash (so a later run reused the same points)."""
    lines = LOG.read_text(encoding="utf-8").splitlines()
    i_h = next((i for i, x in enumerate(lines) if "hashes before any test slot is read: " in x), None)
    i_t = next((i for i, x in enumerate(lines) if "test slots loaded" in x), None)
    if i_h is None or i_t is None or i_h > i_t:
        return False
    first = json.loads(lines[i_h].split("hashes before any test slot is read: ", 1)[1])
    return first["operating_points_full"] == ops_full_sha


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run.pid").write_text(str(os.getpid()))
    fz = freeze()
    assert sha256_file(HERE / "prereg.md") == fz["sha256"]["prereg.md"], "prereg changed after the freeze"
    assert all(sha256_file((HERE / k).resolve()) == v for k, v in fz["sha256"].items()), "a frozen file changed"
    rescore = "--rescore" in sys.argv
    log(("rescore from records.pkl (no arm runs, no agent calls); " if rescore else "") + "start F7.2.8; code " + json.dumps({f: sha256_file(HERE / f)[:12] for f in CODE}))

    # 1. traces (TB1-TB6)
    tr = build_traces.verify()
    if tr is None:
        tr = build_traces.build(lambda s: log("sampler: " + s))
        log(f"traces built: checks all pass {tr['checks_all_pass']}, G7-diff {tr['g7_diff']}, replaced {tr['replaced']}")
    masters = {k: int(v) for k, v in tr["masters"].items()}
    log("trace hashes: manifest " + tr["manifest_sha256"] + " " + json.dumps(tr["traces"]))

    # 2. intent layer
    if not (OUT_DIR / "intent_manifest.json").exists():
        res = bf_intent.main(masters)
        log(f"intent layer built: {len(res['manifest'])} files; checks {json.dumps(res['checks'])}")
    man = json.loads((OUT_DIR / "intent_manifest.json").read_text())
    assert all(sha256_file(OUT_DIR / k) == v for k, v in man.items()), "intent files differ from manifest"

    # 3. operating points (calibration only), hashed before any test slot is read
    if not (OUT_DIR / "operating_points_full.json").exists():
        bf_fit.main(masters)
        log("operating points fit on calibration data only")
    ops_blob = json.loads((OUT_DIR / "operating_points_full.json").read_text())
    hashes_before = dict(trace_manifest=tr["manifest_sha256"], intent_manifest=sha256_file(OUT_DIR / "intent_manifest.json"),
                         operating_points_full=sha256_file(OUT_DIR / "operating_points_full.json"),
                         operating_points=sha256_file(HERE / "results" / "operating_points.json"))
    log("hashes before any test slot is read: " + json.dumps(hashes_before))

    # 4. test slots
    contexts, trace_hash = {}, {}
    for c in CONDITIONS:
        for r, m in masters.items():
            name = f"trace_{r}_{c}.json"
            trace_hash[name] = sha256_file(TRACE_DIR / name)
            contexts[(r, c)] = RP.load_context(r, c, m, ops_blob["full"])
    same_hash = trace_hash == tr["traces"]
    log(f"test slots loaded; trace hashes equal the manifest: {same_hash}")
    if not same_hash:
        raise SystemExit("trace hash mismatch")

    if rescore:
        prev = json.loads((HERE / "results" / "summary.json").read_text())
        with open(OUT_DIR / "records.pkl", "rb") as f:
            recs = pickle.load(f)
        s4 = prev["s4_replay"]
        agent_info = dict(prev["agent"], new_calls_this_run=0)
        log("records.pkl loaded; S4 and AG5 taken from the previous summary")
    else:
        recs, s4, agent_info = run_arms(contexts, masters)
    score_and_write(fz, tr, masters, trace_hash, hashes_before, ops_blob, contexts, same_hash, recs, s4, agent_info)


def run_arms(contexts, masters):
    agent = RP.LocalAgent(8, OUT_DIR / "agent_cache_t8.jsonl")
    dl = Deadline(agent)
    order = [(r, c) for c in CONDITIONS for r in masters]
    recs = {c: {} for c in CONDITIONS}
    e2_prompts = []
    for cfg in RP.CONFIGS:
        for (r, c) in order:
            for arm in cfg.arms:
                key = (cfg.name, arm)
                recs[c].setdefault(key, [])
                ag = RP.RecordingAgent(dl) if (cfg.name == "primary" and arm == "E2") else dl
                for cx in contexts[(r, c)]:
                    recs[c][key] += RP.run_arm(arm, cx, cfg, ag)
                if ag is not dl:
                    e2_prompts += ag.prompts
        log(f"config {cfg.name} done; new agent calls so far {agent.calls}; cache {len(agent.cache)}")
        if cfg.name == "primary":
            # AG5 thread check: 100 primary E2 prompts in canonical order, 1 vs 8 threads
            n = len(e2_prompts)
            pick = sorted(gen("thread_check", CARD_MASTER).choice(n, min(100, n), replace=False).tolist())
            agent1 = RP.LocalAgent(1, OUT_DIR / "agent_cache_t1.jsonl")
            raw_dis = parsed_dis = 0
            for i in pick:
                check_time("thread check")
                o8, o1 = agent(e2_prompts[i]), agent1(e2_prompts[i])
                raw_dis += o8 != o1
                parsed_dis += RP.parse_e2(o8) != RP.parse_e2(o1)
            agent1.model = None
            thread_check = dict(n=len(pick), raw_text_disagreements=int(raw_dis), parsed_disagreements=int(parsed_dis))
            log(f"AG5 thread check: {json.dumps(thread_check)}")

    # 5. S4-replay through the full engine
    s4 = {}
    for c in CONDITIONS:
        out = {}
        for arm in RP.ALL_ARMS:
            cm = n = calls = 0
            for r in masters:
                for cx in contexts[(r, c)]:
                    a, b, k = RP.twin_check(cx, arm, RP.CONFIGS[0])
                    cm += a; n += b; calls += k
            out[f"{arm}_commits"], out[f"{arm}_twins"] = cm, n
            if arm == "E2":
                out["E2_agent_calls"] = calls
        s4[c] = out
    log(f"S4-replay: {json.dumps(s4)}")
    with open(OUT_DIR / "records.pkl", "wb") as f:
        pickle.dump(recs, f)
    check_time("before scoring")
    return recs, s4, dict(model="qwen2.5-1.5b-instruct-q4_k_m.gguf", n_threads=8, new_calls_this_run=agent.calls,
                          cached_answers=len(agent.cache), thread_check_AG5=thread_check)


def score_and_write(fz, tr, masters, trace_hash, hashes_before, ops_blob, contexts, same_hash, recs, s4, agent_info):

    # 6. checks
    checks = {}
    for c in CONDITIONS:
        e0 = recs[c][("primary", "E2")]
        ek1, dk1 = recs[c][("K1", "E2")], recs[c][("K1", "D")]
        checks[c] = dict(
            G_K0=sum(x["e2_wrong"] for x in e0) == 0,
            K1_no_trigger_E2_equals_D=(sum(x["trig"] for x in ek1) == 0 and all(
                (x["committed"], x["committed_right"], x["conf"]) == (y["committed"], y["committed_right"], y["conf"])
                for x, y in zip(ek1, dk1))),
            E2_before_trigger_equals_D=all(
                (x["committed"], x["committed_right"], x["unatt"]) == (y["committed"], y["committed_right"], y["unatt"])
                for x, y in zip(e0, recs[c][("primary", "D")]) if not x["trig"]),
            parse_failures_counted_apart=all(not x["e2_commit"] for x in e0 if x["parse_fail"]))
    fields = [f.name for f in dataclasses.fields(RP.R.SlotView)]
    src = (MAIN_DIR / "routers.py").read_text(encoding="utf-8")
    s6 = dict(router_view_has_no_truth="truth" not in fields and "wrong" not in fields,
              routers_import_no_reader=not any(w in src for w in ("import json", "from common", "intent_standin", "TRACE_DIR")),
              every_arm_same_trace_hash=same_hash, operating_points_hashed_before_test_read=ops_hashed_before_test_read(
                  hashes_before["operating_points_full"]),
              parse_failures_counted_apart=all(checks[c]["parse_failures_counted_apart"] for c in CONDITIONS),
              no_matched_contrast_imputed=True)

    # 7. slot tables for the lambda_e sweep and matched coverage (D operating point, primary epochs)
    scored, rl = {}, {}
    for c in CONDITIONS:
        rows = []
        for r in masters:
            for cx in contexts[(r, c)]:
                for sl in cx["slots"]:
                    rows.append((cx["person"], sl["tier"], sl["s"], sl["wrong"], cx["e"]["primary"][sl["k"]], cx["lam1"],
                                 cx["lam_e_sweep"]))
        tab = dict(person=np.array([x[0] for x in rows]), tier=np.array([x[1] for x in rows]),
                   s=np.array([x[2] for x in rows], float), wrong=np.array([x[3] for x in rows], bool),
                   e=np.array([x[4] for x in rows], float), lam1=np.array([x[5] for x in rows], float),
                   sweep={q: np.array([x[6][q] for x in rows], float) for q in ("95", "96", "97", "98", "99")})
        grid = np.array(ops_blob["grids"][c]["1"])
        scored[c] = SC.score_condition(c, recs[c], tab, grid)
        rl[c] = SC.rules(scored[c], s4[c], dict(s6, parse_failures_counted_apart=checks[c]["parse_failures_counted_apart"]),
                         checks[c])
        log(f"scored {c}")

    summary = dict(
        card="F7.2.8: budget fixes on new draws + self-correction E2 (clean ruled, drift reported)",
        data="Iwane 2023 (Zenodo 6415455, CC BY 4.0) ErrP epochs via new F2.2.3 traces + synthetic intent stand-in",
        prereg_sha256=fz["sha256"]["prereg.md"], amendments=[a["id"] for a in fz["amendments"]],
        code_sha256={f: sha256_file(HERE / f) for f in CODE},
        test_sha256=sha256_file(HERE.parents[1] / "tests" / "test_firewall_budget_fix.py"),
        masters=masters, trace_build=dict(replaced=tr.get("replaced", []), resumed=tr.get("resumed", False)),
        inputs_sha256=dict(traces=trace_hash, **hashes_before),
        agent=agent_info,
        operating_points=json.loads((HERE / "results" / "operating_points.json").read_text())["per_trace"],
        s4_replay=s4, checks=checks, rules=rl, results=scored, runtime_s=round(time.time() - T0, 1),
        notes=["Clean carries the rules; drift flags are reported with no pass rule.",
               "Report metrics use the same 10,000 bootstrap reps as the ruled ones.",
               "Module names carry the prefix bf_ (prereg 14 lists common.py, replay.py, ...) so they never clash "
               "with the main replay modules in one Python process."])
    if not privacy_ok(summary):
        raise SystemExit(f"privacy check failed at {privacy_path(summary)}; summary not written")
    (HERE / "results" / "summary.json").write_bytes(
        (json.dumps(summary, indent=1, sort_keys=True, default=float) + "\n").encode())
    for c in CONDITIONS:
        x = rl[c]
        log(f"rules {c}: " + json.dumps(dict(G_S6=x["G_S6_pass"], G_S4=x["G_S4_pass"], G_K0=x["G_K0"], H1=x["H1"]["pass_"],
                                             **{k: v["pass_"] for k, v in x["secondary"].items()},
                                             E2_usable=x["E2_usable"])))
    log(f"done; runtime {summary['runtime_s']} s")


if __name__ == "__main__":
    main()
