"""Fixed-policy T15 replay from an independently attested, text-free projection."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

from fidetype.trust import halluc_bound as H, precision_bound as P
from fidetype.trust.commit_score import LearnedCommitScore


GUARD = (Path(__file__).resolve().parents[1] / "2026-11-18-p5-23-learned-confidence"
         / "results/guard-p5-23-t15-m4-13-learned.json")
GUARD_SHA = "fca9a8d2db4b796f501f5f8408ed1eb704e12aac3abff7e2c83906d39f92ec8b"
CONFIG_ID = "tcfg-4211e41a0b5d69b9"
PRECISION, ALPHA, ALPHA_H, DELTA = 0.80, 0.05, 0.01, 0.10
ROLES = ("fit", "policy", "ltt", "eval", "uniform", "shuffled")


def frozen_head():
    raw = GUARD.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != GUARD_SHA:
        raise ValueError("published learned guard differs from registration")
    return LearnedCommitScore.from_dict(json.loads(raw)["config"]["recipe"]["commit_score"])


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def fit_fluency_cutoff(references):
    if len(references) != 180 or not all(number(x) for x in references):
        raise ValueError("expected 180 finite fit reference scores")
    return float(np.median(references))


def decode_row(row, head, role, fluent_threshold):
    fields = {"key", "position"}
    if role == "fit":
        fields.add("reference_logp_per_word")
    else:
        fields.update(("features", "can_commit"))
    labelled = role in ("policy", "ltt", "eval")
    if labelled:
        fields.update(("wrong", "logp_per_word", "sentence_deficit", "max_word_deficit"))
    if set(row) != fields:
        raise ValueError("unexpected projection columns")
    if role == "fit":
        return row["reference_logp_per_word"]
    features = row["features"]
    if (type(row["can_commit"]) is not bool or not isinstance(features, list)
            or len(features) != len(head.features) or any(x is not None and not number(x) for x in features)):
        raise ValueError("invalid eligibility or learned features")
    score = head.score(np.asarray(features, dtype=float))
    if not labelled:
        return H.ItemStats(row["can_commit"], score, False)
    lp = row["logp_per_word"]
    deficits = [row["sentence_deficit"], row["max_word_deficit"]]
    if (type(row["wrong"]) is not bool or (lp is not None and not number(lp))
            or any(x is not None and not number(x) for x in deficits)
            or (deficits[1] is not None and deficits[1] < 0)):
        raise ValueError("invalid loss or grounding statistics")
    sd, wd = [math.inf if x is None else x for x in deficits]
    return H.ItemStats(row["can_commit"], score, row["wrong"], lp is None or lp >= fluent_threshold,
                       stats=H.GroundingStats(sd, (wd,)))


def partitions(data, head):
    if (set(data) != {"schema", "config_id", "parts"} or data["schema"] != "t15-learned-bounds/1"
            or data["config_id"] != CONFIG_ID or set(data["parts"]) != set(ROLES)):
        raise ValueError("wrong cohort schema or guard")
    order = np.random.default_rng(0).permutation(722)
    expected = (order[:180], order[180:451], order[451:], range(701), range(300), range(300))
    seen = set()
    out = {}
    fluent_threshold = None
    for role, positions in zip(ROLES, expected, strict=True):
        rows = data["parts"][role]
        if not isinstance(rows, list) or len(rows) != len(positions):
            raise ValueError("wrong partition size")
        out[role] = []
        for row, position in zip(rows, positions, strict=True):
            key = row["key"]
            if (type(row["position"]) is not int or row["position"] != position
                    or not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key) or key in seen):
                raise ValueError("duplicated identity or incorrect split position")
            seen.add(key)
            out[role].append(decode_row(row, head, role, fluent_threshold))
        if role == "fit":
            fluent_threshold = fit_fluency_cutoff(out.pop("fit"))
    return out, fluent_threshold


def counts(items, config):
    n = len(items)
    commits = wrong = fluent_wrong = 0
    for item in items:
        if (config is not None and item.can_commit and item.p_top1 >= config.commit_p
                and config.gate.violation(item.stats) is None):
            commits += 1
            wrong += int(item.wrong)
            fluent_wrong += int(item.wrong and item.fluent)
    return {"all": n, "commits": commits, "wrong": wrong, "fluent_wrong": fluent_wrong,
            "coverage": commits / n, "wrong_per_all": wrong / n,
            "fluent_wrong_per_all": fluent_wrong / n, "wrong_per_commit": wrong / commits if commits else None}


def select(policy, ltt, floor):
    def precision_items(items):
        return [P.PrecisionItem(i.can_commit, i.p_top1, i.wrong) for i in items]

    precision = P.precision_ltt(precision_items(policy), precision_items(ltt), target_precision=PRECISION,
                                delta=DELTA, min_commit_p=floor)
    selected = None if precision.selected is None else H.Config(precision.selected, H.HallucGate())
    arms = {"precision": (selected, precision.to_dict())}
    grid = H.grid(tau_commit=(0.01, math.inf), tau_word=(1.0, math.inf))
    for name, target in (("joint", None), ("joint_with_precision", PRECISION)):
        result = H.joint_ltt(policy, ltt, grid, alpha=ALPHA, alpha_h=ALPHA_H, delta=DELTA,
                             min_commit_p=floor, target_precision=target, select="fewest_halluc")
        arms[name] = result.selected, result.to_dict()
    return arms


def compare(parts, floor, *, historical):
    baseline = H.Config(floor, H.HallucGate())
    base_test = counts(parts["ltt"], baseline)
    if historical and (base_test["commits"], base_test["wrong"]) != (61, 8):
        raise ValueError("historical LTT control mismatch")
    for role in ("uniform", "shuffled"):
        if counts(parts[role], baseline)["commits"]:
            raise ValueError("historical null control mismatch")
    arms = select(parts["policy"], parts["ltt"], floor)
    # The evaluation partition is first scored after every policy is fixed.
    base_eval = counts(parts["eval"], baseline)
    if historical and (base_eval["commits"], base_eval["wrong"]) != (113, 10):
        raise ValueError("historical evaluation control mismatch")
    out = {}
    for name, (config, test) in arms.items():
        cal = counts(parts["ltt"], config)
        if config is not None:
            observed = test["test_counts"]
            if name == "precision":
                match = observed["wrong"] == cal["wrong"]
            else:
                match = (observed["wc_loss"], observed["h_loss"]) == (cal["wrong"], cal["fluent_wrong"])
            if not match or observed["commits"] != cal["commits"] or observed["n"] != cal["all"]:
                raise ValueError("selected policy differs from the SDK test counts")
        if name == "precision":
            bounds = {"wrong_per_commit": {"limit": 1 - PRECISION, "pvalue": test["test_pvalue"]}}
        else:
            pvals = test["test_pvalues"]
            bounds = {"wrong_per_all": {"limit": ALPHA, "pvalue": pvals[0]},
                      "fluent_wrong_per_all": {"limit": ALPHA_H, "pvalue": pvals[1]}}
            if name == "joint_with_precision":
                bounds["wrong_per_commit"] = {"limit": 1 - PRECISION,
                                              "pvalue": pvals[2] if config is not None else None}
        out[name] = {"ltt": test, "tested_bounds": bounds, "certification_counts": cal,
                     "evaluation": counts(parts["eval"], config),
                     "nulls": {r: {"all": len(parts[r]), "commits": counts(parts[r], config)["commits"]}
                               for r in ("uniform", "shuffled")}}
    return {"config_id": CONFIG_ID, "basis": "admitted T15" if historical else "generated fixture",
            "base_ltt": base_test, "base_evaluation": base_eval, "arms": out}


def generated(head, fluent_threshold):
    # Artificial extremes of the published feature ranges. No historical trial mapping.
    high = np.where(np.asarray(head.coef) >= 0, head.hi, head.lo).tolist()
    low = np.where(np.asarray(head.coef) >= 0, head.lo, head.hi).tolist()
    parts = {}
    for role, n in (("policy", 100), ("ltt", 250), ("eval", 40), ("uniform", 20), ("shuffled", 20)):
        items = []
        for i in range(n):
            row = {"key": "", "position": i, "features": low if i % 4 == 0 else high,
                   "can_commit": i % 7 != 0 and role not in ("uniform", "shuffled")}
            if role in ("policy", "ltt", "eval"):
                row.update(wrong=i % 9 == 0, logp_per_word=-5.0 if i % 2 else -10.0,
                           sentence_deficit=0.1 if i % 9 == 0 else 0.0, max_word_deficit=0.0)
            items.append(decode_row(row, head, role, fluent_threshold))
        parts[role] = items
    return parts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="use only built-in artificial features")
    mode.add_argument("--projection", type=Path)
    p.add_argument("--sha256", help="digest supplied by the independent source admission")
    args = p.parse_args(argv)
    head = frozen_head()
    if args.demo:
        if args.sha256:
            p.error("--sha256 requires --projection")
        fluent_threshold = fit_fluency_cutoff([-8.0, -6.0] * 90)
        parts = generated(head, fluent_threshold)
    else:
        if not re.fullmatch("[0-9a-f]{64}", args.sha256 or ""):
            p.error("an independently attested projection digest is required")
        raw = args.projection.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.sha256:
            p.error("projection digest mismatch")
        parts, fluent_threshold = partitions(json.loads(raw), head)
    result = compare(parts, head.threshold, historical=not args.demo)
    result["fluent_logp_per_word_cutoff"] = fluent_threshold
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
