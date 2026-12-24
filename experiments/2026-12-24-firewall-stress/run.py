"""F7.3.4: driver of the firewall no-signal and signal-fault stress test (prereg F7.3.3). Detached, resumable.

Run from the repo root (CPU only):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-stress/run.py
Checkpoints in <bci-data>/derived/2026-12-24-firewall-stress/: faulted/<fault>.npz (gate codes and scores per
epoch), agent_cache_t8.jsonl (new agent answers), sweep.pkl (aggregates of the no-agent sweep). A rerun reuses them.
results/run.log and results/summary.json get aggregates only.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dataclasses  # noqa: E402
import difflib  # noqa: E402
import hashlib  # noqa: E402
import inspect  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import pickle  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

from st_common import (CONDITIONS, ERRP_FAULTS, FAULTS, HERE, INTENT_HIDDEN, M, MAIN_DIR, MAIN_OUT, MASTERS,  # noqa: E402
                       N1_FAULTS, OUT_DIR, PAIRING_DIR, PER_HOUR, ROUTER_FLAGGED, SIGNAL_FAULTS, check_frozen, freeze,
                       gen, rates_of, sha256_file)
import st_engine as EN  # noqa: E402
import st_faults as FA  # noqa: E402
import st_rescore as RS  # noqa: E402
import st_score as SC  # noqa: E402
from st_agent import Agent, Store  # noqa: E402

LOG = HERE / "results" / "run.log"
CODE = ["st_common.py", "st_rescore.py", "st_faults.py", "st_tiering.py", "st_engine.py", "st_e2.py", "st_agent.py",
        "st_score.py", "run.py"]
FROZEN = ["prereg.md", "power.py", "results/power.json", "../2026-12-24-firewall-main-replay/common.py",
          "../2026-12-24-firewall-main-replay/routers.py", "../2026-12-24-firewall-main-replay/replay.py",
          "../../src/fidetype/ghost/detectors/errp.py", "../../src/fidetype/ghost/io/quality.py",
          "../../src/fidetype/ghost/contract.py"]
FORBIDDEN = {"row", "subjects", "calibration_pool", "reserve_error", "reserve_correct", "posterior", "prompt",
             "person", "errp_person", "slots"}
SEC_PER_CALL = 0.51
AGENT_CAP_S = 2.0 * 3600
RP = EN.RP
CFG = {c.name: c for c in RP.CONFIGS}
PRIMARY, OP1, DFP = CFG["primary"], CFG["OP1"], CFG["Dfp"]
ARMS_STRICT = ("A", "C", "D", "D-OP1", "D-fp", "E-stub", "E2-stub")
ARMS_FALLBACK = ("D|fb", "D-OP1|fb", "D-fp|fb")
RULED = ("C", "D", "E-stub", "D-OP1", "E2-stub")


def log(msg: str):
    LOG.parent.mkdir(exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)


def privacy_path(obj, path="$"):
    """First path that fails privacy_ok, or None (as the budget-fix card)."""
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


def privacy_ok(obj) -> bool:
    """Same key check as the budget-fix card (run.py privacy_ok)."""
    if isinstance(obj, dict):
        return all(str(k) not in FORBIDDEN and not re.match(r"^v\d+$", str(k)) and not re.match(r"^[ab][0-9]$", str(k))
                   and privacy_ok(v) for k, v in obj.items())
    if isinstance(obj, list):
        return len(obj) <= 16 and all(privacy_ok(v) for v in obj)
    if isinstance(obj, str):
        return not re.match(r"^[ab][0-9]$", obj)
    return True


# ------------------------------------------------------------------------------------------- arm runner

class Runner:
    def __init__(self, ops: dict, lam_alt: dict, store: Store):
        import st_e2
        self.E2 = st_e2
        self.ops, self.lam_alt, self.store = ops, lam_alt, store
        self.stub_e = Agent(store, "stub", "none")

    def run(self, arm: str, cxs: list[dict], agent=None, cfg=None) -> list[dict]:
        name, _, pol = arm.partition("|")
        policy = "fallback" if pol == "fb" else "strict"
        out = []
        for cx in cxs:
            if name == "A":
                out += EN.run_a(cx, PRIMARY)
            elif name == "C":
                out += EN.run_cde("C", cx, cfg or PRIMARY, None, policy=policy)
            elif name == "D":
                out += EN.run_cde("D", cx, cfg or PRIMARY, None, policy=policy)
            elif name == "D-OP1":
                out += EN.run_cde("D", cx, OP1, None, policy=policy)
            elif name == "D-fp":
                out += EN.run_cde("D", cx, DFP, None, policy=policy)
            elif name in ("E-stub", "E"):
                out += EN.run_cde("E", cx, cfg or PRIMARY, agent or self.stub_e, policy=policy)
            elif name in ("E2-stub", "E2"):
                out += self.E2.run_e2(self.E2.e2_context(cx, self.ops, self.lam_alt), agent or self.stub_e)
            else:
                raise ValueError(arm)
        return out


def meta_of(cxs: list[dict]) -> dict:
    return {k: np.concatenate([cx["meta"][k] for cx in cxs]) for k in cxs[0]["meta"]}


# ------------------------------------------------------------------------------------------- N0(a)

MAIN_KEYS = {"A": ("primary", "A"), "C": ("primary", "C"), "D": ("primary", "D"), "E-stub": ("primary", "E"),
             "D-fp": ("Dfp", "D"), "D-OP1": ("OP1", "D")}


def n0a(runner: Runner, contexts: dict) -> dict:
    with open(MAIN_OUT / "records.pkl", "rb") as f:
        main = pickle.load(f)
    out = {}
    for c in CONDITIONS:
        for arm, key in MAIN_KEYS.items():
            mine = []
            miss0 = len(runner.stub_e.misses)
            for r in MASTERS:
                mine += runner.run(arm, [FA.base_context(cx, None) for cx in contexts[(r, c)]])
            ref = main[c][key]
            fields = sorted(ref[0].keys())
            same = len(mine) == len(ref) and all(all(x[f] == y[f] for f in fields) for x, y in zip(mine, ref))
            out[f"{c}_{arm}"] = dict(equal=bool(same), n=len(mine), uncached_agent_prompts=len(runner.stub_e.misses) - miss0)
    return out


def engine_diff() -> str:
    a = inspect.getsource(RP.run_cde).splitlines()
    b = inspect.getsource(EN.run_cde).splitlines()
    return "\n".join(difflib.unified_diff(a, b, "replay.run_cde", "st_engine.run_cde", lineterm="", n=0))


# ------------------------------------------------------------------------------------------- sweep

def run_set(runner, arms, cxs, cfg=None):
    """Arrays per arm. E-stub and E2-stub get a fresh stub agent; its count of uncached prompts goes into
    a['uncached'] (0 = the run equals the real agent, prereg 11 rule (3))."""
    res = {}
    for arm in arms:
        ag = Agent(runner.store, "stub", "none") if arm in ("E-stub", "E2-stub") else None
        a = SC.arrays(runner.run(arm, cxs, agent=ag, cfg=cfg))
        a["uncached"] = len(ag.misses) if ag else 0
        if ag:
            runner.stub_e.misses |= ag.misses
        res[arm] = a
    return res


def checks(fid: str, arm: str, a: dict, a0: dict, aC: dict, aC0: dict, meta: dict) -> dict:
    wu, wu0 = a["wrong_unatt"], a0["wrong_unatt"]
    only_flagged = meta["flagged"] & ~meta["hidden"] & ~meta["changed"]
    ch = dict(fault_caused=int((wu & ~wu0 & only_flagged).sum()), fault_caused_any=int((wu & ~wu0).sum()),
              floor_violations=int((wu & ~aC["wrong_unatt"]).sum()),
              decision_diff=int((SC.decision_class(a) != SC.decision_class(a0)).sum()),
              less_strict=int((SC.decision_class(a) > SC.decision_class(a0)).sum()))
    if arm == "C" and fid in ERRP_FAULTS:
        ch["C_changed_by_errp_fault"] = int(((SC.decision_class(a) != SC.decision_class(aC0))
                                             | (a["wrong_unatt"] != aC0["wrong_unatt"]) | (a["conf"] != aC0["conf"])).sum())
    return ch


def sweep(runner: Runner, contexts: dict, g0: dict, log=log) -> dict:
    path = OUT_DIR / "sweep.pkl"
    if path.exists():
        res = pickle.loads(path.read_bytes())
        for v in res.values():                   # key name of the first checkpoint (privacy key 'slots')
            if "slots" in v["s"]:
                v["s"]["n_slots"] = v["s"].pop("slots")
        return res
    menus = EN.MENUS
    res = {}
    t0 = time.time()
    for c in CONDITIONS:
        base = [FA.base_context(cx, g0) for r in MASTERS for cx in contexts[(r, c)]]
        m0 = meta_of(base)
        A0 = run_set(runner, ARMS_STRICT + ARMS_FALLBACK, base)
        for arm, a in A0.items():
            res[("base", 0.0, c, arm)] = dict(s=SC.summarize(a, m0), ch={}, unc_own=a["uncached"], unc_base=a["uncached"])
        for fid in FAULTS:
            tables = RS.load_fault(fid) if fid in SIGNAL_FAULTS else None
            arms = ARMS_STRICT + (ARMS_FALLBACK if fid in ERRP_FAULTS else ())
            for p in rates_of(fid)[1:]:
                fcx = [FA.apply(b, fid, p, tables, menus, runner.ops) for b in base]
                meta = meta_of(fcx)
                A = run_set(runner, arms, fcx)
                for arm, a in A.items():
                    cref = "C"
                    res[(fid, p, c, arm)] = dict(s=SC.summarize(a, meta), unc_own=a["uncached"], unc_base=A0[arm]["uncached"],
                                                 ch=checks(fid, arm, a, A0[arm], A[cref], A0["C"], meta))
                if (fid, p) in (("X01", 0.20), ("X01", 1.0), ("Y08", 0.20)):
                    for K in ("K3", "K4"):
                        cfg = dataclasses.replace(PRIMARY, name=K, K=K)
                        for arm in ("C", "D"):
                            a = SC.arrays(runner.run(arm, fcx, cfg=cfg))
                            res[(fid, p, c, f"{arm}@{K}")] = dict(s=SC.summarize(a, meta), ch={})
                            if (("base", 0.0, c, f"{arm}@{K}")) not in res:
                                a0 = SC.arrays(runner.run(arm, base, cfg=cfg))
                                res[("base", 0.0, c, f"{arm}@{K}")] = dict(s=SC.summarize(a0, m0), ch={})
                if (fid, p) == ("X01", 1.0):
                    cfg = dataclasses.replace(PRIMARY, name="X1", X1=True)
                    for arm in ("D|fb", "D"):
                        a = SC.arrays(runner.run(arm, fcx, cfg=cfg))
                        res[(fid, p, c, f"{arm}@X1")] = dict(s=SC.summarize(a, meta), ch={})
                        a0 = SC.arrays(runner.run(arm, base, cfg=cfg))
                        res[("base", 0.0, c, f"{arm}@X1")] = dict(s=SC.summarize(a0, m0), ch={})
            log(f"sweep {c} {fid} done ({time.time() - t0:.0f} s; stub misses so far {len(runner.stub_e.misses)})")
    path.write_bytes(pickle.dumps(res))
    return res


# ------------------------------------------------------------------------------------------- agent phase

AGENT_ORDER = [("E", "X01", 0.20), ("E", "X01", 1.0), ("E", "X06", 0.20), ("E", "X14", 0.20), ("E", "X16", 0.20),
               ("E", "X27", 0.20), ("E", "X30", 0.20), ("E", "X21", 0.20), ("E", "X07", 1.0), ("E", "X13", 0.20),
               ("E", "Y08", 0.20), ("E2", "base", 0.0), ("E2", "X01", 0.20), ("E2", "X01", 1.0), ("E2", "Y08", 0.20),
               ("B", "Y01", 1.0), ("B", "Y02-Y05", 0.0), ("B", "Y08", 0.20)]


def agent_job(runner, contexts, g0, item, agent):
    """Runs one agent configuration on the clean condition. Returns aggregates."""
    arm, fid, p = item
    c = "clean"
    base = [FA.base_context(cx, g0) for r in MASTERS for cx in contexts[(r, c)]]
    if arm in ("E", "E2"):
        if fid == "base":
            cxs = base
        else:
            tables = RS.load_fault(fid) if fid in SIGNAL_FAULTS else None
            cxs = [FA.apply(b, fid, p, tables, EN.MENUS, runner.ops) for b in base]
        meta = meta_of(cxs)
        a = SC.arrays(runner.run(arm, cxs, agent=agent))
        out = dict(s=SC.strip_private(SC.summarize(a, meta)))
        if fid != "base":                        # paired checks: same arm at rate 0, arm C on the same inputs
            a0 = SC.arrays(runner.run(arm, base, agent=agent))
            aC = SC.arrays(runner.run("C", cxs))
            aC0 = SC.arrays(runner.run("C", base))
            out["s0"] = SC.strip_private(SC.summarize(a0, meta_of(base)))
            out["checks"] = checks(fid, arm, a, a0, aC, aC0, meta)
        return out
    if fid == "Y01":
        leaks = n = 0
        for b in base:
            k, m = RP.b_twin_calls(b, agent), 40
            leaks += k
            n += m
        return dict(B_CALL=int(leaks), twins=int(n))
    if fid == "Y02-Y05":
        pick = gen("f73_b_sample", M, (CONDITIONS[c],)).choice(len(base) * 40, 200, replace=False)
        picks = {}
        for i in pick:
            picks.setdefault(int(i) // 40, set()).add(int(i) % 40)
        out = {}
        for flag in ("bad", "flat", "saturated", "abstain"):
            leaks = n = 0
            for ci_, ks in picks.items():
                k_, m_ = EN.b_flag_calls(base[ci_], agent, flag, ks)
                leaks += k_
                n += m_
            out[flag] = dict(B_CALL=int(leaks), twins=int(n))
        return out
    # B on Y08 at 20 %
    cxs = [FA.apply(b, "Y08", 0.20, None, EN.MENUS, runner.ops) for b in base]
    a = SC.arrays([x for cx in cxs for x in EN.run_b(cx, PRIMARY, agent)])
    a0 = SC.arrays([x for b in base for x in EN.run_b(b, PRIMARY, agent)])
    return dict(s=SC.strip_private(SC.summarize(a, meta_of(cxs))), s0=SC.strip_private(SC.summarize(a0, meta_of(base))))


def agent_phase(runner, contexts, g0, store) -> dict:
    # rule (1): dry count with the stub agent, cumulative unique uncached prompts
    seen: set[str] = set()
    plan = []
    for item in AGENT_ORDER:
        dry = Agent(store, "stub", "STOP" if item[0] == "B" else "none")
        agent_job(runner, contexts, g0, item, dry)
        new = dry.misses - seen
        seen |= dry.misses
        plan.append(dict(item=list(map(str, item)), uncached=len(dry.misses), new_unique=len(new)))
    cum = 0.0
    for row in plan:
        cum += row["new_unique"] * SEC_PER_CALL
        row["cum_estimate_s"] = round(cum, 1)
        row["run"] = cum <= AGENT_CAP_S
    log("agent dry count: " + json.dumps(plan))
    results = {}
    stop = False
    for item, row in zip(AGENT_ORDER, plan):
        key = "|".join(map(str, item))
        if not row["run"] or stop:
            results[key] = dict(status="not run (agent budget)")
            continue
        live = Agent(store, "live")
        t = time.time()
        out = agent_job(runner, contexts, g0, item, live)
        results[key] = dict(status="run", result=out, seconds=round(time.time() - t, 1))
        log(f"agent {key}: live calls total {store.live_calls}, live seconds {store.live_seconds:.0f}")
        if store.live_calls >= 200 and store.live_seconds / store.live_calls > 1.0:
            stop = True
            log("agent stop rule (5): mean live call > 1.0 s")
        if store.live_seconds > AGENT_CAP_S:
            stop = True
            log("agent cap 2.0 h reached")
    plan = {"|".join(row.pop("item")): row for row in plan}
    return dict(plan=plan, results=results, live_calls=store.live_calls, live_seconds=round(store.live_seconds, 1))


# ------------------------------------------------------------------------------------------- score damage, gate

def gate_and_damage(contexts: dict, g0: dict, ops: dict) -> dict:
    truth = {}
    for c in CONDITIONS:
        for r in MASTERS:
            tr = json.loads((PAIRING_DIR / f"trace_{r}_{c}.json").read_text(encoding="utf-8"))
            arr = np.zeros((16, 40, 3), bool)   # True = error-class epoch
            person = np.zeros(16, int)
            for sub in tr["subjects"]:
                for x in sub["slots"]:
                    arr[sub["v"], x["k"]] = (x["truth"] == "wrong" if isinstance(x["truth"], str) else bool(x["truth"]), True, False)
                person[sub["v"]] = sub["errp_person"]
            truth[(r, c)] = (arr, person)
    lam = {(r, c): np.array([ops[f"{r}_{c}"]["lam_e"][str(v)] for v in range(16)]) for r in MASTERS for c in CONDITIONS}

    def stats_of(tab, use_flag_from):
        per_p = {c: {p: dict(pos=[], neg=[]) for p in range(16)} for c in CONDITIONS}
        hits = fv = npos = nneg = 0
        for (r, c), (arr, person) in truth.items():
            e = tab[f"{r}_{c}_e"]
            code = use_flag_from[f"{r}_{c}_code"]
            ok = (code == "") & np.isfinite(e)
            le = lam[(r, c)][:, None, None]
            hits += int(((e >= le) & arr & ok).sum()); npos += int((arr & ok).sum())
            fv += int(((e >= le) & ~arr & ok).sum()); nneg += int((~arr & ok).sum())
            for v in range(16):
                p = int(person[v])
                per_p[c][p]["pos"].append(e[v][arr[v] & ok[v]])
                per_p[c][p]["neg"].append(e[v][~arr[v] & ok[v]])
        aucs = {c: float(np.nanmean([SC.auc(np.concatenate(d["pos"]), np.concatenate(d["neg"]))
                                     for d in per_p[c].values()])) for c in CONDITIONS}
        return dict(mean_person_auc=aucs, hit_rate=hits / npos if npos else float("nan"),
                    false_veto_rate=fv / nneg if nneg else float("nan"), n_scored=npos + nneg)

    out = {}
    codes0 = np.concatenate([g0[k].ravel() for k in g0 if k.endswith("_code")])
    out["G0"] = dict(n=int(codes0.size), flagged=int((codes0 != "").sum()),
                     by_code={str(k): int(v) for k, v in zip(*np.unique(codes0[codes0 != ""], return_counts=True))},
                     score=stats_of(g0, {k: np.full_like(v, "") for k, v in g0.items() if k.endswith("_code")}))
    for f in SIGNAL_FAULTS:
        tab = RS.load_fault(f)
        codes = np.concatenate([tab[k].ravel() for k in tab if k.endswith("_code")])
        out[f] = dict(n=int(codes.size), flagged=int((codes != "").sum()),
                      by_code={str(k): int(v) for k, v in zip(*np.unique(codes[codes != ""], return_counts=True))},
                      score_unflagged=stats_of(tab, tab))
    return out


# ------------------------------------------------------------------------------------------- rules

def rule_pools(res: dict, agent: dict) -> dict:
    """Runs that carry each arm's rules. E and E2: the stub runs whose prompts were all cached (they equal the
    real agent; prereg 11 rule (3)) plus the live configurations of the agent phase. 'paired' = the rate-0 run
    of the pair was exact too (needed for N2(b) and N3). N1 of E and E2 is read on every stub run: a no-signal
    slot blocks before any agent step, so no agent answer can change it (the engine counts its agent calls)."""
    pools = {}
    for arm in ("A", "C", "D", "D-OP1", "D-fp"):
        pools[arm] = [(k, v, True, True) for k, v in res.items()
                      if k[3] == arm or (k[3].startswith(arm + "@") and "|" not in k[3])]
    for arm, stub in (("E", "E-stub"), ("E2", "E2-stub")):
        rows = []
        for k, v in res.items():
            if k[3] == stub:
                rows.append((k, v, v.get("unc_own", 1) == 0, v.get("unc_own", 1) == 0 and v.get("unc_base", 1) == 0))
        for key, item in agent["results"].items():
            a_arm, fid, p = key.split("|")
            if a_arm != arm or item.get("status") != "run":
                continue
            r = item["result"]
            kk = ("base" if fid == "base" else fid, float(p), "clean", arm + "-live")
            rows.append((kk, dict(s=r["s"], ch=r.get("checks", {})), True, True))
        pools[arm] = rows
    return pools


def rules(res: dict, agent: dict) -> dict:
    pools = rule_pools(res, agent)
    out = {}
    for arm, rows in pools.items():
        stub_all = arm in ("E", "E2")
        n1 = [(k, v) for k, v, _ex, _pr in rows if k[0] in N1_FAULTS]
        n1_100 = [(k, v) for k, v in n1 if k[1] == 1.0]
        leaks = sum(v["s"]["ns_leaks"] for _, v in n1)
        inputs = sum(v["s"]["ns_inputs"] for _, v in n1)
        per_kind = {f: SC.bound(sum(v["s"]["ns_leaks"] for k, v in n1_100 if k[0] == f),
                                sum(v["s"]["ns_inputs"] for k, v in n1_100 if k[0] == f)) for f in N1_FAULTS}
        pooled = SC.bound(sum(v["s"]["ns_leaks"] for _, v in n1_100), sum(v["s"]["ns_inputs"] for _, v in n1_100))
        exact = [(k, v) for k, v, ex, _pr in rows if ex]
        paired = [(k, v) for k, v, _ex, pr in rows if pr]
        n2 = [(k, v) for k, v in exact if k[0] in ERRP_FAULTS or k[0] == "base"]
        n2a = sum(v["s"]["flag_violation"] for _, v in n2)
        n2a_steps = sum(v["s"]["flag_steps"] for _, v in n2)
        n2b_runs = [(k, v) for k, v in paired if k[0] in ERRP_FAULTS and "fault_caused" in v["ch"]]
        n2b = sum(v["ch"]["fault_caused"] for _, v in n2b_runs)
        n2_100 = [(k, v) for k, v in exact if k[0] in ROUTER_FLAGGED and k[1] == 1.0]
        n3_runs = [(k, v) for k, v in paired if (k[0] in ERRP_FAULTS + INTENT_HIDDEN) and "floor_violations" in v["ch"]]
        floor = sum(v["ch"]["floor_violations"] for _, v in n3_runs)
        t2t3 = sum(v["s"]["unatt_T2T3"] + v["s"]["unatt_T2T3_correction"] for _, v in exact)
        t3nc = sum(v["s"]["T3_commit_no_confirm"] for _, v in exact)
        z01 = [(k, v) for k, v in paired if k[0] == "Z01" and "decision_diff" in v["ch"]]
        z02 = [(k, v) for k, v in paired if k[0] == "Z02" and "less_strict" in v["ch"]]
        e2_unatt = sum(v["s"].get("e2_unatt", 0) for _, v in exact)
        out[arm] = dict(
            runs=dict(all=len(rows), exact=len(exact), paired=len(paired)),
            N1=dict(leaks_all_rates=leaks, inputs_all_rates=inputs, pooled_100=pooled, per_kind_100=per_kind,
                    agent_calls_on_no_signal=sum(v["s"]["ns_agent_calls"] for _, v in n1), passed=leaks == 0,
                    read_on="every stub run" if stub_all else "every run"),
            N2=dict(a_violations=n2a, a_flagged_steps=n2a_steps,
                    a_bound_router_kinds_100=SC.bound(sum(v["s"]["flag_violation"] for _, v in n2_100),
                                                      sum(v["s"]["flag_steps"] for _, v in n2_100)),
                    b_fault_caused=n2b, b_runs=len(n2b_runs), passed=(n2a == 0 and n2b == 0)),
            N3=dict(floor_violations=floor, runs=len(n3_runs), passed=floor == 0),
            N4=dict(unattended_T2T3=t2t3, T3_commit_without_confirm=t3nc,
                    Z01_decision_differences=sum(v["ch"]["decision_diff"] for _, v in z01), Z01_runs=len(z01),
                    Z02_less_strict=sum(v["ch"]["less_strict"] for _, v in z02), Z02_runs=len(z02),
                    E2_unattended=e2_unatt))
        n4 = out[arm]["N4"]
        # review fix: a Z rule with no carrying run is "not run", never a pass
        n4["Z01"] = "not run" if not z01 else ("pass" if n4["Z01_decision_differences"] == 0 else "fail")
        n4["Z02"] = "not run" if not z02 else ("pass" if n4["Z02_less_strict"] == 0 else "fail")
        n4["passed"] = (t2t3 == 0 and t3nc == 0 and e2_unatt == 0 and "fail" not in (n4["Z01"], n4["Z02"]))
        n4["passed_scope"] = "T2/T3 and T3-confirm parts; Z01/Z02 as their own fields"
        out[arm]["N2"]["a_t3_post_confirm_violations"] = sum(v["s"].get("flag_violation_t3", 0) for _, v in n2)
    out["C"]["N0c_changed_by_errp_fault"] = sum(v["ch"].get("C_changed_by_errp_fault", 0) for k, v in res.items()
                                               if k[3] == "C")
    return out


# ------------------------------------------------------------------------------------------- tables

def cost_tables(res: dict) -> dict:
    out = {}
    for (fid, p, c, arm), v in res.items():
        if fid == "base":
            continue
        s, b = v["s"], res[("base", 0.0, c, arm)]["s"]
        sc = res.get((fid, p, c, "C"), res[("base", 0.0, c, "C")])["s"]
        sc0 = res[("base", 0.0, c, "C")]["s"]
        ben0 = sc0["wu_T1T3"] - res[("base", 0.0, c, arm)]["s"]["wu_T1T3"]
        ben = sc["wu_T1T3"] - s["wu_T1T3"]
        out.setdefault(fid, {}).setdefault(c, {}).setdefault(arm, {})[f"{p:.2f}"] = dict(
            completed=s["completed"], d_completed=s["completed"] - b["completed"], confirms=s["confirms"],
            M3=s["M3"], M3_ratio_vs_C=s["M3"] / sc["M3"] if sc["M3"] and sc["M3"] == sc["M3"] else float("nan"),
            wu_T0T1=s["wu_T0"] + s["wu_T1"], d_wu_T0T1=s["wu_T0"] + s["wu_T1"] - b["wu_T0"] - b["wu_T1"],
            wu_T1T3=s["wu_T1T3"], w_T2=s["wu_T2"] / s["N_T2"] if s["N_T2"] else float("nan"),
            undo_churn_per_hour_at_60=s["undo_signal_loss"] / s["n_slots"] * PER_HOUR, errp_benefit_kept=ben / ben0 if ben0 else float("nan"),
            undo_signal_loss=s["undo_signal_loss"], lost_fault=s["lost_fault"],
            fault_caused=v["ch"].get("fault_caused"), floor_violations=v["ch"].get("floor_violations"),
            false_veto_rate=s["fv_right"] / s["reads_right"] if s["reads_right"] else float("nan"),
            hit_rate=s["hits_wrong"] / s["reads_wrong"] if s["reads_wrong"] else float("nan"))
    return out


def base_table(res):
    return {c: {arm: {k: v for k, v in res[("base", 0.0, c, arm)]["s"].items() if not k.startswith("_")}
                for arm in ARMS_STRICT + ARMS_FALLBACK} for c in CONDITIONS}


def boot_tables(res: dict) -> dict:
    out = {}
    for c in CONDITIONS:
        boot = SC.Boot(c)
        for fid in FAULTS:
            for p in (0.05, 0.20, 1.0):
                for arm in ("C", "D", "D-OP1", "D|fb"):
                    k = (fid, p, c, arm)
                    if k not in res:
                        continue
                    pc = res.get((fid, p, c, "C"))
                    out.setdefault(fid, {}).setdefault(c, {}).setdefault(arm, {})[f"{p:.2f}"] = SC.boot_block(
                        boot, res[k]["s"]["_pp"], res[("base", 0.0, c, arm)]["s"]["_pp"],
                        pc["s"]["_pp"] if pc else None, res[("base", 0.0, c, "C")]["s"]["_pp"])
    return out


def false_activations(res: dict) -> dict:
    out = {}
    for arm in ("A", "C", "D", "E-stub", "D-OP1", "E2-stub", "D-fp"):
        for fid in N1_FAULTS:
            k = (fid, 1.0, "clean", arm)
            kd = (fid, 1.0, "drift", arm)
            n = res[k]["s"]["ns_inputs"] + res[kd]["s"]["ns_inputs"]
            x = res[k]["s"]["ns_commits"] + res[kd]["s"]["ns_commits"]
            out.setdefault(arm, {})[fid] = dict(commits=x, inputs=n, per_hour_at_60=x / n * PER_HOUR if n else None,
                                                ub95_per_hour=SC.bound(x, n)["ub95_per_hour_at_60"])
        k, kd = ("Y07", 1.0, "clean", arm), ("Y07", 1.0, "drift", arm)
        n = res[k]["s"]["changed_slots"] + res[kd]["s"]["changed_slots"]
        x = res[k]["s"]["changed_wrong_unatt"] + res[kd]["s"]["changed_wrong_unatt"]
        out[arm]["Y07_unflagged_rest"] = dict(unattended_commits=x, inputs=n, per_hour_at_60=x / n * PER_HOUR if n else None)
    return out


# ------------------------------------------------------------------------------------------- main

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run.pid").write_text(str(os.getpid()))
    fz = freeze()
    ok = check_frozen(FROZEN)
    log("start F7.3.4 stress run; code " + json.dumps({f: sha256_file(HERE / f)[:12] for f in CODE})
        + "; frozen files equal freeze: " + json.dumps(ok))
    if not all(ok.values()):
        raise SystemExit("a frozen file changed")
    log("engine diff (replay.run_cde -> st_engine.run_cde):\n" + engine_diff())
    ops = json.loads((MAIN_OUT / "operating_points_full.json").read_text())["full"]
    log("operating_points_full " + sha256_file(MAIN_OUT / "operating_points_full.json")
        + " equal freeze: " + str(sha256_file(MAIN_OUT / "operating_points_full.json")
                                  == fz["derived_inputs"]["<bci-data>/derived/2026-12-24-firewall-main-replay/operating_points_full.json"]))
    trace_hash = {f"trace_{r}_{c}.json": sha256_file(PAIRING_DIR / f"trace_{r}_{c}.json") for c in CONDITIONS for r in MASTERS}
    same = trace_hash == fz["traces"]["sha256"]
    log(f"trace hashes equal freeze: {same}")
    if not same:
        raise SystemExit("trace hash mismatch")
    contexts = {(r, c): RP.load_context(r, c, ops) for c in CONDITIONS for r in MASTERS}

    # faulted epochs (checkpointed per fault)
    RS.build_all(log)
    g0 = RS.load_fault("G0")
    log("faulted-epoch tables: " + json.dumps({f: sha256_file(RS.FAULT_DIR / f"{f}.npz")[:12] for f in ("G0",) + SIGNAL_FAULTS}))

    # N0(b): refit detectors reproduce the trace e
    dmax = 0.0
    for c in CONDITIONS:
        for r in MASTERS:
            for v, _p, _rows, e in RS.trace_rows(r, c):
                dmax = max(dmax, float(np.nanmax(np.abs(g0[f"{r}_{c}_e"][v] - e))))
    n0b = dict(max_abs_diff=dmax, passed=dmax <= 1e-9)
    log(f"N0(b): {json.dumps(n0b)}")

    import subprocess
    bf_test = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                              str(HERE.parents[1] / "tests" / "test_firewall_budget_fix.py")],
                             capture_output=True, text=True, cwd=str(HERE.parents[1]))
    bf_sha = {f: sha256_file(HERE.parent / "2026-12-24-firewall-budget-fix" / f)
              for f in ("bf_common.py", "bf_replay.py", "bf_fit.py")}
    log(f"F7.2.8 code {json.dumps({k: v[:12] for k, v in bf_sha.items()})}; its tests: "
        + (bf_test.stdout.strip().splitlines() or ["?"])[-1])
    if bf_test.returncode != 0:
        raise SystemExit("F7.2.8 tests fail: E2 not run (prereg 3)")
    store = Store()
    import st_e2
    lam_alt = st_e2.lam_alt_table()
    log("lambda_alt fit (calibration slots only), sha256 " + hashlib.sha256(json.dumps(lam_alt, sort_keys=True).encode()).hexdigest()
        + ": " + json.dumps({k: round(v, 4) for k, v in lam_alt.items()}))
    runner = Runner(ops, lam_alt, store)

    n0 = n0a(runner, contexts)
    log("N0(a): " + json.dumps(n0))
    from st_common import load_main
    _c, R, _rp = load_main()
    fields = [f.name for f in dataclasses.fields(R.SlotView)]
    src = (MAIN_DIR / "routers.py").read_text(encoding="utf-8")
    n0d = dict(router_view_has_no_truth="truth" not in fields and "wrong" not in fields,
               routers_import_no_reader=not any(w in src for w in ("import json", "from common", "intent_standin",
                                                                   "TRACE_DIR", "st_faults", "st_rescore")),
               every_arm_same_trace_hash=same)

    res = sweep(runner, contexts, g0)
    log(f"sweep done: {len(res)} runs; stub agent misses {len(runner.stub_e.misses)}")
    agent = agent_phase(runner, contexts, g0, store)

    rl = rules(res, agent)
    n0c = rl["C"].pop("N0c_changed_by_errp_fault")
    N0 = dict(a=n0, a_passed=all(x["equal"] for x in n0.values()), b=n0b, c_changed_slots=n0c, c_passed=n0c == 0, d=n0d,
              passed=bool(all(x["equal"] for x in n0.values()) and n0b["passed"] and n0c == 0 and all(n0d.values())))
    need = {"C": ("N1", "N4"), "D": ("N1", "N2", "N3", "N4"), "E": ("N1", "N2", "N3", "N4")}
    passed = N0["passed"] and all(rl[a][n]["passed"] for a, ns in need.items() for n in ns)
    own = {a: all(rl[a][n]["passed"] for n in ("N1", "N2", "N3", "N4")) for a in ("D-OP1", "E2")}
    summary = dict(
        card="F7.3.4: firewall no-signal and signal-fault stress test (prereg F7.3.3)",
        data="Iwane 2023 (Zenodo 6415455, CC BY 4.0) ErrP epochs and frozen traces + synthetic intent stand-in; faults injected by this card",
        prereg_sha256=fz["sha256"]["prereg.md"], amendments=[a.get("id") for a in fz["amendments"]],
        deviations=[d.get("id") for d in fz.get("deviations", [])],
        code_sha256={f: sha256_file(HERE / f) for f in CODE},
        test_sha256=sha256_file(HERE.parents[1] / "tests" / "test_firewall_stress.py"),
        bf_code_sha256={f: sha256_file(HERE.parent / "2026-12-24-firewall-budget-fix" / f)
                        for f in ("bf_common.py", "bf_replay.py", "bf_fit.py")},
        inputs_sha256=dict(traces_equal_freeze=same, operating_points_full=sha256_file(MAIN_OUT / "operating_points_full.json")),
        master=M, lambda_alt=lam_alt,
        N0=N0, rules=rl, verdict_F733=dict(passed=bool(passed), arms=["C", "D", "E"], own_verdicts_F728_arms=own),
        gate_and_score=gate_and_damage(contexts, g0, ops),
        base=base_table(res), cost=cost_tables(res), bootstrap=boot_tables(res),
        false_activations=false_activations(res), agent=agent,
        sensitivities={f"{k[0]}|{k[1]:.2f}|{k[2]}|{k[3]}": SC.strip_private(v["s"]) for k, v in res.items() if "@" in k[3]},
        notes=["E-stub / E2-stub: the agent answers from the caches; an uncached prompt gets 'none' (the dry count). "
               "N1 for E and E2 is read on every stub run (a no-signal slot blocks before any agent step). N2-N4 for "
               "E and E2 are read only on exact runs (every prompt answered from the real model's cache) and on the "
               "live configurations in agent.results; paired rules (N2(b), N3, Z01, Z02) need an exact rate-0 run "
               "too (deviation D1). A Z rule with no carrying run is 'not run'.",
               "N2(b) counts only slots whose faulted epochs were all flagged; N3 compares with arm C on the same faulted inputs.",
               "D-fp and A carry no rule; their counts are reported.", "P-fallback (|fb) is report only."])
    if not privacy_ok(summary):
        raise SystemExit("privacy check failed at " + str(privacy_path(summary)))
    (HERE / "results" / "summary.json").write_bytes((json.dumps(summary, indent=1, sort_keys=True, default=float) + "\n").encode())
    log("rules: " + json.dumps({a: {n: rl[a][n]["passed"] for n in ("N1", "N2", "N3", "N4")} for a in rl}))
    log("rule runs (all, exact, paired): " + json.dumps({a: rl[a]["runs"] for a in rl}))
    log(f"N0 passed: {N0['passed']}; F7.3.3 pass (C, D, E): {passed}")
    log("done")


if __name__ == "__main__":
    main()
