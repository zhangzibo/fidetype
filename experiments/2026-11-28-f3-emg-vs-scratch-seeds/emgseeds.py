r"""P15-70 (Plan B) runner: E vs R at 12 sentences per session, 12 + 8 seeds, with C2 (plan.md, d7b699b).

Our own code, Apache-2.0. A thin wrapper over the P15-54 runner (``../2026-11-25-f3-small-data-falcon/f3s.py``,
imported READ-ONLY and UNCHANGED): model, H2 reader and store, target run (S1 blank bias, S2 'trained' flag, S3
re-seeds, checkpoint every 4 min, exact resume, pause / stop file), C2 and C1 rules, GPU clock and the commit gate.
The Plan B rules (session roles, N-seed verdict, labels) come from ``emg_seeds_rules.py`` (frozen with the plan).
Values: ``config.json`` (an overlay on the P15-54 config). Ambiguities and choices: ``amendment-1.md``.

Stages (``all`` runs them in order; finished runs are skipped; every run resumes from its checkpoint):
  prep     stage 0 (CPU): H2 NWB -> own cache; session roles from trial counts (emg_seeds_rules.roles);
           overlap counts and frames per character of the train pools -> session_roles.json (no neural value, no text)
  gate     results/session_roles.json committed and on origin/main (else exit code 4)
  F        group F (fresh test sessions, primary): seeds 40-51; per seed R, E, E0, E-d, R-d (+ conditional C2 pairs)
           group-F cap 6 GPU h: at the cap, group O starts
  O        group O (P15-54 test sessions, secondary): seeds 40-47, same order; total cap 11 GPU h
  summary  N-seed verdicts, C2, C1, labels, outcome -> summary.json (aggregates only; also results/summary.json)
  smoke    CPU only, into a scratch --out: stage 0 on the stand-in sessions only (never a test session of Plan B or
           of the sister plan), every run with 3 steps, no gate. Smoke numbers are not results.

Run (repo root, GPU venv):  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-f3-emg-vs-scratch-seeds\emgseeds.py all
(normally through launch.py: detached, no window). A file ``pause`` or ``stop`` in --out saves latest.pt after the
current step and exits with code 3.
Exit codes: 0 done / cap, 2 refused, 3 paused, 4 waiting for a commit, 5 data stop.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
P1554_DIR = HERE.parent / "2026-11-25-f3-small-data-falcon"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(P1554_DIR))
import emg_seeds_rules as RU  # noqa: E402
import f3s  # noqa: E402

e1, F3, R8 = f3s.e1, f3s.F3, f3s.R8
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/f3-emg-seeds"
DERIVED = f3s.DERIVED
RESULTS = HERE / "results"
OWN = "f3-emg-seeds"
REFUSED, PAUSED, WAITING, DATA_STOP = 2, 3, 4, 5
CONFIG = HERE / "config.json"


# =====================================================================================================================
# Configuration
# =====================================================================================================================


def load_config(path: Path = CONFIG) -> dict:
    """The P15-54 config (read only) with the Plan B overlay: out, caps, planb."""
    ov = json.loads(Path(path).read_text(encoding="utf-8"))
    base = json.loads((Path(path).parent / ov["base_config"]).resolve().read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["out"] = ov["out"]
    cfg["caps"] = dict(ov["caps"])
    cfg["planb"] = copy.deepcopy(ov["planb"])
    cfg["planb"]["config_dir"] = str(Path(path).parent.resolve())
    return cfg


def check_cfg(cfg: dict) -> list[str]:
    """Plan values that the run must use (plan 5, 6, 6.1, 8, 11). Returns the list of mismatches (empty = ok)."""
    t, st, r, pb = cfg["target"], cfg["stability"], cfg["rules"], cfg["planb"]
    want = {
        "budget": (pb["budget"], RU.BUDGET), "steps_12": (t["steps"][str(RU.BUDGET)], 800),
        "test_last": (cfg["roles"]["test_last"], RU.TEST_LAST), "lr": (pb["lr"], 1e-3),
        "S1 blank_bias": (st["blank_bias"], 9.6), "S2 margin": (st["trained_margin"], 1.0),
        "S2 window": (st["trained_window"], 100), "S3 max_reseeds": (st["max_reseeds"], 2),
        "S3 offset": (st["reseed_offset"], 1000), "c2_min_cer": (r["c2_min_cer"], 0.75),
        "c2_min_gap": (r["c2_min_gap"], 0.10), "c2_rng": (r["c2_rng"], 77), "c2_band": (r["c2_band"], 0.03),
        "c2_extra": (r["c2_extra"], 2), "c2_min_individual": (r["c2_min_individual"], 2),
        "c1_min_cer": (r["c1_min_cer"], 0.85), "c1_applies": (r["c1_applies_if_cer_below"], 0.70),
        "bootstrap_n": (r["bootstrap_n"], 10_000), "bootstrap_seed": (r["bootstrap_seed"], 0),
        "cap F": (cfg["caps"]["core_hours"], 6.0), "cap total": (cfg["caps"]["total_hours"], 11.0),
        "groups": (pb["groups_in_order"], ["F", "O"]),
        "slots": ([list(x) for x in pb["slot_order"]], [["R", None], ["E", None], ["E0", None], ["E", 0], ["R", 0]]),
    }
    return [f"{k}: {a!r} != {b!r}" for k, (a, b) in want.items() if a != b]


def check_lr(cfg: dict) -> list[str]:
    """Plan 6: LR 1e-3 for R, E and E0 = the P15-54 val-only selection (selection.json, ea1c834)."""
    pb = cfg["planb"]
    sel = json.loads((Path(pb["config_dir"]) / pb["lr_selection"]).resolve().read_text(encoding="utf-8"))
    return [f"LR of {a} ({s}): {sel['arms'][s]['chosen']['lr']} != {pb['lr']}" for a, s in pb["lr_of"].items()
            if float(sel["arms"][s]["chosen"]["lr"]) != float(pb["lr"])]


# =====================================================================================================================
# Run plan
# =====================================================================================================================


def plan_slots(groups: dict, cfg: dict) -> list[dict]:
    """Plan 5 and 12: group F then group O; per seed R, E, E0, E-d, R-d (conditional C2 pairs j = 1, 2 are added
    at run time right after their j = 0 run)."""
    b = int(cfg["planb"]["budget"])
    out = []
    for g in cfg["planb"]["groups_in_order"]:
        for s in groups[g]["seeds"]:
            for arm, j in cfg["planb"]["slot_order"]:
                out.append({"group": g, "arm": arm, "budget": b, "seed": int(s), "j": j,
                            "dir": f"{g}/{f3s.run_name(arm, b, int(s), j)}"})
    return out


def lr_of(cfg: dict, arm: str) -> float:
    return float(cfg["planb"]["lr"])


def slot_done(env: f3s.Env, d: str) -> bool:
    return f3s.accept(f3s.read_attempts(env, d), env.cfg["stability"])["status"] == "done"


def run_group(env: f3s.Env, g: str, part: str, max_steps: int | None = None) -> bool:
    """All slots of one group in plan order. The cap is checked before each slot that is not done yet (and by
    f3s.slot_run before each re-seed). Returns False on a partial run (max_steps, tests only)."""
    rules, b = env.cfg["rules"], int(env.cfg["planb"]["budget"])
    dates = list(env.roles["groups"][g]["test"])
    for r in [x for x in plan_slots(env.roles["groups"], env.cfg) if x["group"] == g]:
        js = [r["j"]]
        k = 0
        while k < len(js):
            j = js[k]; k += 1
            spec = {"stage": "s2", "arm": r["arm"], "budget": b, "seed": r["seed"], "j": j,
                    "lr": lr_of(env.cfg, r["arm"]), "sessions": dates,
                    "dir": f"{g}/{f3s.run_name(r['arm'], b, r['seed'], j)}"}
            if not slot_done(env, spec["dir"]):
                f3s.cap_check(env, part)
                if j is not None and j > 0:
                    env.log(f"[{spec['dir']}] conditional C2 run {j} of {rules['c2_extra']} "
                            f"(first deranged CER within +-{rules['c2_band']} of the threshold)")
            res = f3s.slot_run(env, spec, max_steps, part)
            if res.get("partial"):
                return False
            if j == 0:  # P15-54 amendment 2: the trigger uses the accepted normal and deranged results of the slot
                nres = f3s.accepted_result(env, f"{g}/{f3s.run_name(r['arm'], b, r['seed'])}")
                if nres is not None and f3s.c2_triggers_extra(nres["test_cer_final"], res["test_cer_final"], rules):
                    js += list(range(1, 1 + int(rules["c2_extra"])))
    return True


# =====================================================================================================================
# Stage 0
# =====================================================================================================================


def n_trials(path: Path) -> int:
    """Trial count of one H2 NWB from its trial table only (no neural value)."""
    import h5py

    with h5py.File(path, "r") as f:
        return int(len(f["intervals/trials/start_time"]))


def pool_report(store: f3s.H2Store, dates: list[str], budget: int, test_last: int) -> dict:
    """Train-pool facts of one group: overlap (test sentences whose text is also in the train pool; count only),
    frames per character (S1 report, descriptive: b is not re-derived). Reads trial lengths and texts only."""
    pool, ev = store.split(dates, budget, test_last)
    texts = {store.meta[i]["text"] for i in pool}
    frames = sum(store.length[i] for i in pool)
    chars = sum(len(store.tgt[i]) for i in pool)
    fpc = frames / max(1, chars)
    return {"n_train": len(pool), "n_test": len(ev), "overlap": int(sum(store.meta[i]["text"] in texts for i in ev)),
            "frames_per_char": round(float(fpc), 2), "b_implied_not_used": round(float(np.log(97 * (fpc - 1))), 3)}


def stage_prep(cfg: dict, out: Path, log, smoke_groups: dict | None = None) -> dict:
    """Stage 0 (CPU). Roles from trial counts (emg_seeds_rules.roles); own H2 cache; session_roles.json.
    smoke_groups: the cache holds the stand-in sessions only (no test session of Plan B or the sister plan)."""
    c = out / "cache"
    if (c / "DONE.json").exists():
        return json.loads((out / "session_roles.json").read_text(encoding="utf-8"))
    (c / "h2").mkdir(parents=True, exist_ok=True)
    files = sorted(Path(cfg["raw"]["h2"]).glob("*.nwb"))
    counts = {f3s.nwb_date(p): n_trials(p) for p in files}
    try:
        real = RU.roles(counts)
    except ValueError as ex:
        raise f3s.DataStop(str(ex)) from ex
    groups = real if smoke_groups is None else copy.deepcopy(smoke_groups)
    keep = set(counts) if smoke_groups is None else {d for g in groups.values() for d in g["test"]}
    if smoke_groups is not None:
        bad = keep & (set(real["F"]["test"]) | set(real["O"]["test"]) | set(RU.SAME_USER_F_TEST))
        if bad:
            raise RuntimeError(f"smoke stand-in sessions include a test session: {sorted(bad)}")
    meta, clip = [], 0
    for p in files:
        d = f3s.nwb_date(p)
        if d not in keep:
            continue
        x, off, rows, cl = f3s.read_h2_file(p)
        if len(rows) != counts[d]:
            raise f3s.DataStop(f"{d}: trial table {counts[d]} != {len(rows)} rows")
        clip += cl
        np.savez(c / "h2" / f"{d}.npz", x=x, off=off)
        for k, r in enumerate(rows):
            meta.append({"date": d, "trial": r["trial"], "block": r["block"], "n_bins": r["n_bins"], "row": k,
                         "text": f3s.map_text(r["cue"], cfg["roles"]["symbol_map"])})
        log(f"[prep] H2 {d}: {len(rows)} trials")
    if f3s.check_symbols([r["text"] for r in meta]):
        raise f3s.DataStop("an H2 symbol is not in the 98-token vocabulary")
    e1.save_json(meta, c / "h2" / "meta.json")
    store = f3s.H2Store.load(c / "h2")
    b, tl = int(cfg["planb"]["budget"]), int(cfg["roles"]["test_last"])
    data = None
    man = Path(cfg["raw"]["manifest"])
    if man.exists():
        m = [x for x in json.loads(man.read_text(encoding="utf-8")) if x["dandiset"] == "000950"]
        data = {"000950": {"files": len(m), "bytes": sum(x["size"] for x in m), "sha256_ok": all(x["ok"] for x in m),
                           "version": m[0]["version"] if m else None}}
    rec = {"note": "P15-70 (Plan B) stage 0 (plan 4.2, 12 step 2): session roles from trial counts only "
                   "(emg_seeds_rules.roles). No neural value, no text. Per group: the 5 test sessions, the seeds, "
                   "the train pool (first 12 trials of each test session) and the test set (last 10 trials). "
                   "'overlap' = test sentences whose text also occurs in the group's train pool (count only, not "
                   "removed). 'frames_per_char' = 10 ms frames per target character of the train pool (S1 report, "
                   "descriptive; the blank bias stays 9.6, b_implied_not_used is not used).",
           "smoke": smoke_groups is not None, "budget": b, "test_last": tl, "threshold": b + tl,
           "groups": groups, "counts": {d: int(counts[d]) for d in sorted(counts)},
           "pool": {g: pool_report(store, groups[g]["test"], b, tl) for g in cfg["planb"]["groups_in_order"]},
           "excluded": {"p15_54_test": list(RU.P1554_TEST), "sister_plan_f_test": list(RU.SAME_USER_F_TEST)},
           "h2_clipped_values": clip, "symbols_ok": True, "data": data}
    if smoke_groups is not None:
        rec["real_groups"] = real
    e1.save_json(rec, out / "session_roles.json")
    e1.save_json({"time": time.strftime("%Y-%m-%dT%H:%M:%S")}, c / "DONE.json")
    log(f"[prep] DONE groups " + json.dumps({g: v["test"] for g, v in groups.items()}))
    return rec


# =====================================================================================================================
# Gate, results
# =====================================================================================================================


def is_real(out: Path) -> bool:
    return Path(out).resolve() == OUT.resolve()


def publish(out: Path, name: str) -> None:
    """Copy an aggregate file from the real output folder to results/ (never from a smoke folder)."""
    if not is_real(out):
        return
    RESULTS.mkdir(parents=True, exist_ok=True)
    src = json.loads((out / name).read_text(encoding="utf-8"))
    if not (RESULTS / name).exists() or json.loads((RESULTS / name).read_text(encoding="utf-8")) != src:
        e1.save_json(src, RESULTS / name)


def gate(env: f3s.Env, name: str = "session_roles.json") -> bool:
    if not env.gates:
        return True
    publish(env.out, name)
    ok, why = f3s.committed(RESULTS / name, env.out / name)
    env.log(f"[gate] {name}: " + (f"committed in {why}" if ok else f"waits: {why} (commit + push it, then re-launch)"))
    return ok


# =====================================================================================================================
# Summary (frozen rule functions)
# =====================================================================================================================


def load_group(env: f3s.Env, g: str) -> dict:
    """Accepted results (S3) of one group: normal[(arm, b, s)], der[(arm, b, s, j)] = test CER, der_bad (S4),
    rows, missing base slots."""
    b = int(env.cfg["planb"]["budget"])
    dates = list(env.roles["groups"][g]["test"])
    normal, der, der_bad, rows, missing = {}, {}, set(), [], []
    for r in [x for x in plan_slots(env.roles["groups"], env.cfg) if x["group"] == g]:
        for j in ([None] if r["j"] is None else range(1 + int(env.cfg["rules"]["c2_extra"]))):
            name = f3s.run_name(r["arm"], b, r["seed"], j)
            res = f3s.accepted_result(env, f"{g}/{name}")
            if res is None:
                if j is None or j == 0:
                    missing.append(name)
                    rows.append({"run": name, "arm": r["arm"], "seed": r["seed"], "j": j, "status": "not_run"})
                continue
            if res["arm"] != r["arm"] or res["j"] != j or list(res["sessions"]) != dates:
                raise RuntimeError(f"{g}/{name} does not match its plan row")
            if j is None:
                normal[(r["arm"], b, r["seed"])] = res
            else:
                der[(r["arm"], b, r["seed"], j)] = float(res["test_cer_final"])
                if res.get("trained") is False:
                    der_bad.add((r["arm"], b, r["seed"], j))
            n_att = sum(x is not None for x in f3s.read_attempts(env, f"{g}/{name}"))
            rows.append({"run": name, "arm": r["arm"], "seed": r["seed"], "j": j, "status": "done",
                         "attempt": res.get("attempt", 0), "attempts_run": n_att, "trained": res.get("trained"),
                         "final_train_loss": res.get("final_train_loss"), "test_cer_final": res["test_cer_final"],
                         "falcon_wer_mean": res.get("falcon_wer_mean"), "c1_shuffled_cer": res.get("c1_shuffled_cer")})
    return {"normal": normal, "der": der, "der_bad": der_bad, "rows": rows, "missing": missing}


def compare(a: str, b_arm: str, normal: dict, seeds: list[int], budget: int, rules: dict) -> dict | None:
    """'a vs b_arm' (plan 8): two-level CI (emg_seeds_rules.hier_ci), N-seed verdict, S4 flag, and the P15-54
    per-seed rule (secondary, for continuity). None if a run is missing."""
    ka = [(a, budget, s) for s in seeds]
    kb = [(b_arm, budget, s) for s in seeds]
    if any(k not in normal for k in ka + kb):
        return None
    ref = np.asarray(normal[ka[0]]["test_ref"], float)
    for k in ka + kb:
        if not np.array_equal(np.asarray(normal[k]["test_ref"], float), ref):
            raise RuntimeError("test references differ inside a group")
    e_a = np.asarray([normal[k]["test_edits_final"] for k in ka], float)
    e_b = np.asarray([normal[k]["test_edits_final"] for k in kb], float)
    ci = RU.hier_ci(e_a, e_b, ref, n=int(rules["bootstrap_n"]), seed=int(rules["bootstrap_seed"]))
    v = RU.verdict(ci["d_seeds"], ci["lo"], ci["hi"])
    w = f3s.win(a, b_arm, budget, normal, rules, seeds)
    per = [{"seed": p["seed"], "cer_a": p["cer_a"], "cer_b": p["cer_b"], "d": p["d"], "ci95": p["ci95"]}
           for p in w["per_seed"]]
    untrained = [s for s in seeds if normal[(a, budget, s)].get("trained") is False
                 or normal[(b_arm, budget, s)].get("trained") is False]
    return {"a": a, "b": b_arm, "verdict": v, "mean_d": ci["mean"], "ci95": [ci["lo"], ci["hi"]],
            "d_seeds": ci["d_seeds"], "n_d_positive": int(sum(d > 0 for d in ci["d_seeds"])),
            "n_d_negative": int(sum(d < 0 for d in ci["d_seeds"])), "seeds_needed": RU.seeds_needed(len(seeds)),
            "per_seed": per, "secondary_p1554_rule": RU.p1554_rule([{"d": p["d"], "lo": p["ci95"][0]} for p in per]),
            "untrained_seeds": untrained, "unstable": bool(untrained)}


def c2_state(p) -> str | None:
    return {True: "pass", False: "fail"}.get(p) if p is not None else None


def group_eval(normal: dict, der: dict, der_bad: set, seeds: list[int], budget: int, rules: dict,
               missing: list[str] | None = None) -> dict:
    """Plan 8 and 9 for one group. label = None (no label) if a needed run is missing (plan 11)."""
    er = compare("E", "R", normal, seeds, budget, rules)
    e0r = compare("E0", "R", normal, seeds, budget, rules)
    c2e = f3s.c2_rule("E", budget, normal, der, rules, seeds, der_bad)
    c2r = f3s.c2_rule("R", budget, normal, der, rules, seeds, der_bad)
    c1e = f3s.c1_rule("E", budget, normal, rules, seeds)
    for c in (c2e, c2r):
        c["n_seeds_fail"] = int(sum(r.get("pass") is False for r in c["seeds"].values()))
    why = []
    if er is None:
        why.append("an E or R normal run is missing")
    if e0r is None:
        why.append("an E0 or R normal run is missing")
    if c2e["pass"] is None:
        why.append("a C2(E) run is missing")
    if c1e["pass"] is None:
        why.append("C1(E) cannot be computed")
    label = e0_label = None
    if not why:
        label = RU.e_label(er["verdict"], c2_state(c2e["pass"]), bool(c1e["pass"]), e0r["verdict"], er["unstable"])
    if e0r is not None:
        e0_label = RU.arm_label(e0r["verdict"], "not_run", True, e0r["unstable"])
    c2r_state = c2_state(c2r["pass"]) or "not_run"
    table = {}
    for arm in ("R", "E", "E0"):
        v = [normal[(arm, budget, s)]["test_cer_final"] for s in seeds if (arm, budget, s) in normal]
        if v:
            table[arm] = {"mean_cer": float(np.mean(v)), "sd_cer": float(np.std(v, ddof=1)) if len(v) > 1 else None,
                          "n": len(v), "seeds": v}
    return {"label": label, "no_label_reasons": why, "missing_runs": list(missing or []), "E_vs_R": er,
            "E0_vs_R": e0r, "C2_E": c2e, "C2_R": c2r, "C1_E": c1e, "E0_label": e0_label,
            "reads_R": RU.reads_label(c2r_state), "c2_r_state": c2r_state, "table": table}


def experiment_outcome(ev: dict) -> dict:
    """Plan 9: primary = group F label, secondary = group O label (emg_seeds_rules.outcome when both exist)."""
    f, o = ev["F"], ev["O"]
    if f["label"] is not None and o["label"] is not None and f["E0_label"] and o["E0_label"]:
        return RU.outcome(f["label"], o["label"], f["c2_r_state"], o["c2_r_state"], f["E0_label"], o["E0_label"])
    return {"primary": f["label"], "secondary": o["label"], "agree": None,
            "reads_R": {"F": f["reads_R"], "O": o["reads_R"]}, "E0": {"F": f["E0_label"], "O": o["E0_label"]},
            "note": "a group has no label (missing runs, plan 11): see groups.<g>.no_label_reasons"}


def stage_summary(env: f3s.Env, status: str) -> dict:
    b, rules = int(env.cfg["planb"]["budget"]), env.cfg["rules"]
    ev, rows = {}, []
    for g in env.cfg["planb"]["groups_in_order"]:
        L = load_group(env, g)
        ev[g] = group_eval(L["normal"], L["der"], L["der_bad"], list(env.roles["groups"][g]["seeds"]), b, rules,
                           L["missing"])
        ev[g]["test_sessions"] = list(env.roles["groups"][g]["test"])
        ev[g]["seeds"] = list(env.roles["groups"][g]["seeds"])
        ev[g]["stability"] = f3s.stability_table(L["rows"])
        rows += [{"group": g, **r} for r in L["rows"]]
    agg = {"note": "P15-70 (Plan B, plan.md d7b699b, amendment-1.md) aggregate only: pooled test CER over the 50 test "
                   "sentences of a group (last 10 trials of its 5 H2 held-in sessions), train = first 12 trials of "
                   "the same sessions, greedy CTC, no LM, final step (800). Group F = fresh test sessions (primary), "
                   "group O = P15-54 test sessions (secondary, multiple-looks risk, plan 4.3). E and E0 are research "
                   "only (emg2qwerty-derived checkpoint). Not comparable with the FALCON leaderboard.",
           "status": status, "smoke": bool(env.roles.get("smoke")),
           "gpu_hours": round(env.clock.hours(), 3) if env.clock is not None else None,
           "lr": float(env.cfg["planb"]["lr"]), "caps": env.cfg["caps"], "outcome": experiment_outcome(ev),
           "groups": ev, "stability_rules": dict(env.cfg["stability"], _comment="Plan B rules S1-S4 (plan.md section 6.1)."),
           "runs": rows,
           "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    agg = json.loads(json.dumps(agg, default=float))
    e1.save_json(agg, env.out / "summary.json")
    if is_real(env.out):
        RESULTS.mkdir(parents=True, exist_ok=True)
        e1.save_json(agg, RESULTS / "summary.json")
    env.log(f"[summary] outcome {json.dumps(agg['outcome'])}")
    return agg


# =====================================================================================================================
# Main
# =====================================================================================================================


def run_all(env: f3s.Env, max_steps: int | None = None) -> int:
    f3s.cap_check(env, "ext")  # total cap
    try:
        if not run_group(env, "F", "core", max_steps):
            return PAUSED
    except f3s.CapReached as ex:
        if str(ex) != "core":
            raise
        env.log(f"[cap] group-F cap {env.cfg['caps']['core_hours']} h reached: remaining group-F runs 'not run "
                f"(cap)'; group O starts (plan 11)")
    if not run_group(env, "O", "ext", max_steps):
        return PAUSED
    stage_summary(env, "done")
    (env.out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    env.log("ALL DONE")
    return 0


def smoke_guard(env: f3s.Env, real: dict) -> None:
    """The smoke run never reads a test session of Plan B or of the sister plan."""
    tests = set(real["F"]["test"]) | set(real["O"]["test"]) | set(RU.SAME_USER_F_TEST)
    used = {d for g in env.roles["groups"].values() for d in g["test"]} | set(env.h2.by_date)
    if used & tests:
        raise RuntimeError(f"smoke would read a test session: {sorted(used & tests)}")


def make_env(cfg: dict, out: Path, device: str, roles: dict, crop: int | None = None) -> f3s.Env:
    t = dict(cfg["trunk"]); t["dilations"] = tuple(t["dilations"])
    env = f3s.Env(cfg=cfg, out=out, device=device, trunk=e1.TrunkCfg(**t), roles=roles)
    env.h2 = f3s.H2Store.load(out / "cache" / "h2", crop=crop)
    return env


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P15-70 Plan B runner (E vs R at 12, more seeds)")
    ap.add_argument("stage", choices=("all", "prep", "gate", "summary", "smoke"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--smoke-steps", type=int, default=3)
    ap.add_argument("--smoke-crop", type=int, default=300)
    ap.add_argument("--smoke-max-frames", type=int, default=1500)
    ap.add_argument("--smoke-margin", type=float, default=1e9,
                    help="smoke only: S2 margin (default: every run counts as trained; 1.0 = the real rule)")
    ap.add_argument("--threads", type=int, default=3)
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    smoke = a.stage == "smoke"
    if not F3.check_out(out, DERIVED, own=OWN):
        print(f"never write into {out}", file=sys.stderr)
        return REFUSED
    if smoke and is_real(out):
        print("smoke needs another --out (not the result folder)", file=sys.stderr)
        return REFUSED
    cfg = load_config(Path(a.config))
    bad = check_cfg(cfg) + check_lr(cfg)
    if bad:
        print("config does not match the plan: " + "; ".join(bad), file=sys.stderr)
        return REFUSED
    device = "cpu" if smoke else a.device
    out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(a.threads)
    logenv = f3s.Env(cfg=cfg, out=out, device=device, trunk=e1.TrunkCfg(), roles={})
    logenv.log(f"start stage={a.stage} device={device} torch={torch.__version__} pid={os.getpid()}")
    if a.stage in ("all", "smoke") and (out / "DONE").exists():
        logenv.log("DONE exists: the run is finished")
        return 0
    try:
        roles = stage_prep(cfg, out, logenv.log, cfg["planb"]["smoke"]["groups"] if smoke else None)
    except f3s.DataStop as ex:
        logenv.log(f"DATA STOP: {ex}")
        (out / "STOPPED").write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {ex}", encoding="utf-8")
        return DATA_STOP
    if bool(roles.get("smoke")) != smoke:
        logenv.log("the cache in --out was built for the other mode (smoke / real): use a new --out")
        return REFUSED
    real = roles.get("real_groups", roles["groups"]) if smoke else RU.roles(roles["counts"])
    if not smoke and roles["groups"] != json.loads(json.dumps(real)):
        logenv.log("session_roles.json groups differ from emg_seeds_rules.roles: refused")
        return REFUSED
    if a.stage == "prep":
        publish(out, "session_roles.json")
        return 0
    env = make_env(cfg, out, device, roles, crop=a.smoke_crop if smoke else None)
    if a.stage == "gate":
        return 0 if gate(env) else WAITING
    if a.stage == "summary":
        stage_summary(env, "summary")
        return 0
    if smoke:
        smoke_guard(env, real)
        env.gates = False
        env.max_frames_override = a.smoke_max_frames
        cfg["target"]["steps"] = {k: a.smoke_steps for k in cfg["target"]["steps"]}
        cfg["target"]["warmup"] = 1
        cfg["stability"]["trained_margin"] = a.smoke_margin
    elif not gate(env):
        return WAITING
    env.clock = F3.Clock(out / "gpu_clock.json")
    R8.keep_awake(True)
    try:
        return run_all(env)
    except R8.Paused:
        return PAUSED
    except f3s.CapReached:
        env.log(f"GPU cap {cfg['caps']['total_hours']} h reached: stop (plan 11); remaining runs 'not run (cap)'")
        stage_summary(env, "cap")
        (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + " cap", encoding="utf-8")
        return 0
    except f3s.DataStop as ex:
        env.log(f"DATA STOP: {ex}")
        (out / "STOPPED").write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {ex}", encoding="utf-8")
        return DATA_STOP
    except Exception as ex:  # noqa: BLE001
        env.log(f"FAILED: {ex!r}")
        (out / "FAILED").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {ex!r}", encoding="utf-8")
        raise
    finally:
        env.clock.save()
        R8.keep_awake(False)


if __name__ == "__main__":
    sys.exit(main())
