"""Replay an independently attested, text-free projection of frozen sentence decisions."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, safe_wpm
from fidetype.trust.bandit_risk import BanditCommitRiskControl
from fidetype.trust.online_risk import OnlineCommitRiskControl


BASE = Path(__file__).resolve().parents[1] / "2026-11-18-p5-23-learned-confidence/results"
SOURCES = {"t12": "t12-v2", "t15": "t15-m4-13"}
METHODS = ("aci", "window", "aci_window", "bandit")
FIELDS = {"ordinal", "item_sha256", "score", "fallback_offer", "exact", "top_words",
          "truth_words", "truth_chars", "neural_bins"}


def validate(rows, threshold):
    seen = set()
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty ordered cohort")
    for i, r in enumerate(rows):
        if set(r) != FIELDS or type(r["ordinal"]) is not int or r["ordinal"] != i:
            raise ValueError("unexpected fields or chronological order")
        key = r["item_sha256"]
        if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key) or key in seen:
            raise ValueError("invalid or duplicated item identity")
        seen.add(key)
        if any(type(r[k]) is not bool for k in ("fallback_offer", "exact")):
            raise ValueError("invalid feedback flags")
        if any(type(r[k]) is not int or r[k] < 0 for k in
               ("top_words", "truth_words", "truth_chars", "neural_bins")) or not r["neural_bins"]:
            raise ValueError("invalid word, character or duration counts")
        if r["truth_words"] > r["truth_chars"] or (r["exact"] and r["top_words"] != r["truth_words"]):
            raise ValueError("inconsistent text lengths")
        s = r["score"]
        if s is not None and (type(s) not in (float, int) or not threshold <= s <= 1 or not r["top_words"]):
            raise ValueError("invalid offline commit score or length")


def online(rows, method, threshold):
    settings = dict(alpha=0.05, eta=0.05, lam_init=threshold, lam_min=threshold)
    if method == "bandit":
        ctrl = BanditCommitRiskControl(**settings, target="marginal", rule="aci", explore=0, seed=0)
    else:
        ctrl = OnlineCommitRiskControl(**settings, method=method, gamma=0.005, window=200)
    commits = []
    for r in rows:
        score = -math.inf if r["score"] is None else r["score"]
        if method == "bandit":
            # OnlineGuard marks commits shown; otherwise it uses the fallback offer.
            ticket = ctrl.decide(score, offered=r["fallback_offer"])
            ctrl.observe(ticket, float(not r["exact"]) if ticket.shown else None)
        else:
            ticket = ctrl.decide(score)
            ctrl.observe(ticket, float(not r["exact"]), fallback_loss=0.0)
        commits.append(ticket.commit)
    report = ctrl.report()
    wrong = sum(c and not r["exact"] for c, r in zip(commits, rows))
    if any(c and r["score"] is None for c, r in zip(commits, rows)):
        raise ValueError("online commit outside the offline floor")
    if report["n_observed"] != len(rows) or report["pending"] or report["n_missing"]:
        raise ValueError("incomplete simulated feedback")
    bound = report["certificate"]
    if method != "window" and (not math.isfinite(bound) or wrong / len(rows) > bound + 1e-12):
        raise ValueError("online certificate unavailable or inconsistent")
    return commits, {"n_observed": report["n_observed"], "realized_loss": wrong / len(rows),
                     "bound": bound if math.isfinite(bound) else None, "method": method}


def metrics(rows, commits, sheet, version):
    extra = {"committed_words": [r["top_words"] for r in rows]} if version == "0.2" else {}
    report = safe_wpm(commits, [c and r["exact"] for c, r in zip(commits, rows)],
                      [r["truth_words"] for r in rows], [r["truth_chars"] for r in rows],
                      [0.02 * r["neural_bins"] for r in rows], guarantee=guarantee_from_sheet(sheet),
                      controls=controls_from_sheet(sheet), timing="20 ms measured neural bins",
                      metric_version=version, **extra)
    fields = ("status", "value", "n_trials", "n_commits", "n_wrong_commits", "measured_wrong_commit",
              "n_correct_commits", "committed_correct_words", "total_words", "minutes_neural", "minutes_correction")
    result = {key: report[key] for key in fields}
    result["coverage"] = result["n_commits"] / result["n_trials"]
    if version == "0.2":
        result["minutes_reading"] = report["reading_cost"]["minutes_reading"]
    return result


def compare(rows, sheet, reference):
    threshold = sheet["commit_threshold"]
    validate(rows, threshold)
    offline = [r["score"] is not None for r in rows]
    historical = metrics(rows, offline, sheet, "0.1")
    for k in ("n_trials", "n_commits", "n_wrong_commits", "committed_correct_words", "total_words",
              "minutes_neural", "minutes_correction", "value"):
        if not math.isclose(historical[k], reference[k], rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(f"historical offline reproduction failed for {k}")
    if sum(r["exact"] for r in rows) != reference["n_top1_exact"]:
        raise ValueError("historical exactness mismatch")
    arms = {"offline": metrics(rows, offline, sheet, "0.2")}
    for method in METHODS:
        commits, cert = online(rows, method, threshold)
        arms[method] = {**metrics(rows, commits, sheet, "0.2"), "online": cert}
    return {"offline_v01": historical, "arms_v02": arms, "offline_alpha": sheet["alpha"],
            "offline_delta": sheet["delta"], "n_certify": sheet["n_ltt"],
            "scope": "fixed offline LTT floor conditional on exchangeability; simulated immediate feedback"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True, choices=SOURCES)
    p.add_argument("--projection", required=True, type=Path)
    p.add_argument("--sha256", required=True, help="trusted projection digest from independent admission")
    args = p.parse_args()
    raw = args.projection.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.sha256:
        p.error("projection digest mismatch")
    data = json.loads(raw)
    bundle = json.loads((BASE / f"guard-p5-23-{SOURCES[args.dataset]}-learned.json").read_bytes())
    sheet = bundle["sheet"]
    reference = json.loads((BASE / "results.json").read_bytes())["stages"][args.dataset]["result"]["arms"]["learned"]
    if (set(data) != {"dataset", "config_id", "rows"} or data["dataset"] != args.dataset
            or data["config_id"] != reference["config_id"] or sheet["config_id"] != data["config_id"]
            or sheet["alpha"] != 0.05 or sheet["confidence"]["kind"] != "learned"
            or bundle["config"]["policy"]["offer_words"] or not sheet["feasible"]
            or not all(c["passed"] for c in sheet["controls"])):
        p.error("source guard or projection differs from the registered cohort")
    result = compare(data["rows"], sheet, reference)
    print(json.dumps({"dataset": args.dataset, "config_id": data["config_id"], **result}, allow_nan=False))


if __name__ == "__main__":
    main()
