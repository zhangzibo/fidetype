"""Run the paired generated-score comparison in plan.md.

From the checkout, run the CPU Python with -I experiments/spread-aware-drift/compare.py --smoke.
Use --registered for the complete registered comparison. Both modes write aggregate JSON to stdout.
"""

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

import numpy as np

from fidetype.trust import drift


HERE = Path(__file__).resolve().parent
REGISTERED_SEED = 20261208
SMOKE_SEED = 20261209
PRE_CHANGE = 500
# Cell order and seeds are fixed by the published registration.
# (alpha, post-change mean, post-change SD, number of replicates)
CELLS = {
    1: (0.01, None, None, 1000),
    2: (0.05, None, None, 1000),
    3: (0.01, 0.0, 2.0, 200),
    4: (0.01, -0.25, 1.0, 200),
    5: (0.01, -0.50, 1.0, 200),
    6: (0.01, -1.00, 1.0, 200),
}
DETECTORS = ("mean", "equal_weight", "fixed_split")


def generate(cell, replicate, root_seed):
    _, mean, sd, _ = CELLS[cell]
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([root_seed, cell, replicate])))
    reference = rng.normal(size=200)
    if mean is None:
        live = rng.normal(size=2000)
    else:
        live = np.concatenate((rng.normal(size=PRE_CHANGE), rng.normal(mean, sd, size=5000)))
    return reference, live, int(rng.integers(1 << 30))


def first_alarms(reference, live, alpha, seed):
    def crossing(level, spread):
        detector = drift.ConformalDriftTest(reference, level=level, jump=0.01, side="both",
                                            spread=spread, seed=seed)
        return detector.update_many(live).alarm_at

    mean = crossing(alpha, False)
    equal_weight = crossing(alpha, True)
    branches = (crossing(0.90 * alpha, False), crossing(0.10 * alpha, True))
    fixed_split = min((t for t in branches if t is not None), default=None)
    return {"mean": mean, "equal_weight": equal_weight, "fixed_split": fixed_split}


def delay(time, early_credit):
    if time is None:
        return math.inf
    if time <= PRE_CHANGE:
        return 0 if early_credit else math.inf
    return time - PRE_CHANGE


def paired_discordances(baseline, candidate):
    return {
        "candidate_only": sum(c and not b for b, c in zip(baseline, candidate, strict=True)),
        "baseline_only": sum(b and not c for b, c in zip(baseline, candidate, strict=True)),
    }


def summarize(cell, trials):
    alpha, mean, sd, _ = CELLS[cell]
    summary = {"n": len(trials), "alpha": alpha, "post_change_mean": mean, "post_change_sd": sd,
               "detectors": {}}
    times = {name: [trial[name] for trial in trials] for name in DETECTORS}
    for name, values in times.items():
        absent = values.count(None)
        counts = {"absent": absent, "any_alarm": len(values) - absent}
        if mean is not None:
            early = sum(t is not None and t <= PRE_CHANGE for t in values)
            counts.update(early=early, post_change=len(values) - early - absent)
        summary["detectors"][name] = counts
    if mean is None:
        summary["paired"] = paired_discordances([t is not None for t in times["mean"]],
                                                [t is not None for t in times["fixed_split"]])
        return summary
    for convention, early_credit in (("primary", False), ("historical", True)):
        delays = {name: [delay(t, early_credit) for t in values] for name, values in times.items()}
        detected = {name: [math.isfinite(d) for d in ds] for name, ds in delays.items()}
        medians = {name: statistics.median(ds) for name, ds in delays.items()}
        baseline, candidate = medians["mean"], medians["fixed_split"]
        ratio = "undefined"
        if math.isfinite(baseline) and baseline > 0:
            ratio = candidate / baseline if math.isfinite(candidate) else "infinity"
        summary[convention] = {
            "detected": {name: sum(flags) for name, flags in detected.items()},
            "median_delay": {name: d if math.isfinite(d) else "infinity" for name, d in medians.items()},
            "median_ratio": ratio,
            "paired": paired_discordances(detected["mean"], detected["fixed_split"]),
        }
    return summary


def registered_verdict(cells):
    if any(cell not in cells or cells[cell]["n"] != spec[3] for cell, spec in CELLS.items()):
        return {"verdict": "incomplete"}
    gates = {}
    for cell, max_alarms in ((1, 19), (2, 70)):
        gates[f"cell_{cell}_false_alarms"] = cells[cell]["detectors"]["fixed_split"]["any_alarm"] <= max_alarms
    gates["cell_3_spread"] = cells[3]["primary"]["detected"]["fixed_split"] >= 190
    for convention in ("primary", "historical"):
        counts = cells[4][convention]["detected"]
        gates[f"cell_4_detection_{convention}"] = counts["fixed_split"] >= counts["mean"] - 20
        for cell in (5, 6):
            medians = cells[cell][convention]["median_delay"]
            baseline, candidate = medians["mean"], medians["fixed_split"]
            key = f"cell_{cell}_delay_{convention}"
            if baseline == "infinity":
                gates[key] = None
            else:
                gates[key] = candidate != "infinity" and candidate <= 1.25 * baseline
    if False in gates.values():
        verdict = "fail"
    elif None in gates.values():
        verdict = "inconclusive"
    else:
        verdict = "pass"
    return {"verdict": verdict, "gates": gates}


def source_blob(path):
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def run(smoke):
    plan_blob = source_blob(HERE / "plan.md")
    detector_blob = source_blob(drift.__file__)
    if (plan_blob != "7728a8743e7243498b497a37dd90d604042e0147"
            or detector_blob != "a1a1b56e9dad4d076a86996ccb929410390953f8"):
        raise ValueError("plan or detector differs from the published registration")
    seed = SMOKE_SEED if smoke else REGISTERED_SEED
    cells = {}
    for cell, (alpha, _, _, replicates) in CELLS.items():
        trials = []
        for replicate in range(1 if smoke else replicates):
            reference, live, tie_seed = generate(cell, replicate, seed)
            trials.append(first_alarms(reference, live, alpha, tie_seed))
        cells[cell] = summarize(cell, trials)
    return {"mode": "smoke" if smoke else "registered", "plan_commit": "985037a",
            "plan_blob": plan_blob, "implementation_blob": source_blob(__file__), "detector_blob": detector_blob,
            "numpy": np.__version__, "seed_scheme": "PCG64(SeedSequence([root_seed, cell, replicate]))",
            "root_seed": seed, "cells": cells,
            "decision": {"verdict": "smoke_only"} if smoke else registered_verdict(cells)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", action="store_true", help="one off-registration replicate per cell")
    mode.add_argument("--registered", action="store_true", help="full registered replicate counts and gates")
    print(json.dumps(run(parser.parse_args().smoke), indent=2, allow_nan=False))
