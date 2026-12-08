"""Aggregate private scoring and stability records without emitting item data."""

import math
from collections import Counter

from inputs import SLOTS, f3
from state import read, write

RULES = {"bootstrap_n": 10000, "bootstrap_seed": 0, "c1_applies_if_cer_below": 0.70,
         "c1_min_cer": 0.85, "c2_min_cer": 0.75, "c2_min_gap": 0.10, "c2_e_min_individual": 2}


def slot_name(seed, arm, j):
    return f"{seed}-{arm}-" + ("normal" if j is None else f"deranged{j}")


def choices(out, seeds):
    rows = []
    for seed in seeds:
        for arm, j in SLOTS:
            name = slot_name(seed, arm, j)
            attempts = []
            for a in range(3):
                path = out / name / str(a) / "fit.json"
                if not path.exists():
                    break
                fit = read(path)
                attempts.append(fit)
                if fit["trained"]:
                    break
            accepted = next((a for a, fit in enumerate(attempts) if fit["trained"]), None)
            status = "trained" if accepted is not None else "exhausted" if len(attempts) == 3 else "incomplete"
            pending = out / name / str(len(attempts))
            partial = None
            if status == "incomplete" and (pending / "start.json").exists():
                progress = pending / "progress.json"
                partial = {"attempt": len(attempts), "last_recorded_step": read(progress)["step"] if progress.exists() else 0}
            rows.append({"slot": name, "seed": seed, "arm": arm, "j": j,
                         "attempts": attempts, "accepted": accepted, "status": status, "partial": partial})
    return rows


def comparison(out, rows, seeds, primary):
    normals, controls, eligible, evidence = {}, {}, {}, {}
    for r in rows:
        seed, arm, j = r["seed"], r["arm"], r["j"]
        a = r["accepted"] if primary and r["accepted"] is not None else 0
        path = out / r["slot"] / str(a) / "score.json"
        if not path.exists() or not r["attempts"]:
            continue
        score = read(path)
        key = (arm, seed, j)
        eligible[key] = (r["status"] if primary else "trained")
        evidence[r["slot"]] = {"cer": score["test_cer_final"], "attempt": a,
                               "sentences": len(score["test_ref"]), "characters": sum(score["test_ref"])}
        if j is None:
            normals[arm, seed] = score
        else:
            controls[key] = score["test_cer_final"]
    rules = dict(RULES, seed_ci_min_wins=math.ceil(0.8 * len(seeds)))
    means = {arm: sum(normals[arm, s]["test_cer_final"] for s in seeds) / len(seeds)
             for arm in "ERI" if all((arm, s) in normals for s in seeds)}
    v1 = min(means.values()) <= 0.5 if len(means) == 3 else None
    validity = {}
    for arm in "ERI":
        for s in seeds:
            normal = normals.get((arm, s))
            n = 3 if arm == "E" else 1
            c2 = f3.c2_seed(normal["test_cer_final"] if normal else None,
                            [controls.get((arm, s, j)) for j in range(n)], rules, n)
            c1 = f3.c1_rows([normal], rules) if normal else []
            controls_state = [eligible.get((arm, s, j)) for j in range(n)]
            validity[slot_name(s, arm, None)] = {
                "c1": c1, "c2": c2, "controls_trained": controls_state}
    pairs = {}
    for label, arm, other in (("H1", "E", "R"), ("H4", "I", "R"), ("I_vs_E", "I", "E")):
        pair = f3.pair_rule(arm, other, normals, rules, seeds)
        checks = [validity[slot_name(s, arm, None)] for s in seeds]
        states = [eligible.get((x, s, None)) for x in (arm, other) for s in seeds]
        states += [st for c in checks for st in c["controls_trained"]]
        if v1 is None or pair["pass"] is None or any(st in (None, "incomplete") for st in states):
            verdict = "incomplete"
        elif (not v1 or "exhausted" in states or any(
                not c["c2"]["pass"] or any(not row["pass"] for row in c["c1"]) for c in checks)):
            verdict = "inconclusive"
        else:
            verdict = "pass" if pair["pass"] else "failed"
        pairs[label] = {**pair, "verdict": verdict}
    return {"V1": v1, "mean_cer": means, "scores": evidence, "control_checks": validity, "pairs": pairs}


def summary(out, seeds, reason, score=True, *, cached_only=False):
    rows = choices(out, seeds)
    counts = {}
    for arm in "ERI":
        for kind in ("normal", "deranged"):
            group = [r for r in rows if r["arm"] == arm and (r["j"] is None) == (kind == "normal")]
            counts[arm + "_" + kind] = {"slots": len(group), "attempt0_untrained": sum(
                bool(r["attempts"]) and not r["attempts"][0]["trained"] for r in group),
                "retries": sum(max(len(r["attempts"]) - 1, 0) for r in group),
                **Counter(r["status"] for r in group)}
    result = {"disposition": reason, "stability": counts, "slots": rows}
    if score:
        for key in ("primary", "attempt_zero"):
            path = out / (key + ".json")
            if path.exists():
                result[key] = read(path)
            elif cached_only:
                # Count durable evaluations. Selection and bootstrap may still be incomplete.
                scores = {}
                for row in rows:
                    attempt = (row["accepted"] or 0) if key == "primary" else 0
                    saved = out / row["slot"] / str(attempt) / "score.json"
                    if saved.exists():
                        item = read(saved)
                        scores[row["slot"]] = {"attempt": attempt, "sentences": len(item["test_ref"]),
                                               "characters": sum(item["test_ref"]), "cer": item["test_cer_final"]}
                        if "c1_shuffled_cer" in item:
                            scores[row["slot"]]["c1_shuffled_cer"] = item["c1_shuffled_cer"]
                result[key] = {"scores": scores, "pairs": {
                    h: {"verdict": "incomplete"} for h in ("H1", "H4", "I_vs_E")}}
            else:
                result[key] = comparison(out, rows, seeds, primary=key == "primary")
                write(path, result[key])
        result["verdict_disagreement"] = {}
        for h in ("H1", "H4", "I_vs_E"):
            primary = result["primary"]["pairs"][h]["verdict"]
            secondary = result["attempt_zero"]["pairs"][h]["verdict"]
            result["verdict_disagreement"][h] = None if "incomplete" in (primary, secondary) else primary != secondary
    return result

