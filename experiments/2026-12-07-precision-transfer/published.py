"""Describe the published counts and bound their unidentified intersection."""

import json
import subprocess
from pathlib import Path


REV = "804ca005905ba441cc82fd88bdcf680f14b2a382"
DIR = "experiments/2026-12-04-commit-guard-v2/results/"


def source(file):
    return subprocess.check_output(["git", "show", f"{REV}:{DIR}{file}"],
                                   cwd=Path(__file__).resolve().parents[2]).decode("utf-8")


def describe():
    note = source("notes-2026-12-06-fixed-cutoff-comparison.md")
    table = {}
    for line in note.splitlines():
        if line.startswith(("| T12 ", "| T15 ")):
            label, items, eligible, wrong, _ = (x.strip() for x in line.strip("|").split("|"))
            table[label] = [int(v.replace(",", "")) for v in (items, eligible, wrong)]
    if len(table) != 5:
        raise ValueError("published candidate table is incomplete")
    phase = table["T12 phase C, last 35 pool items per session"]
    records = json.loads(source("t12.json"))["per_seed"]
    a, b = records["2"], records["3"]
    if a["sessions"] != b["sessions"] or phase[0] != a["items"]:
        raise ValueError("seeds or phase roster disagree")
    sessions = a["sessions"]
    if any(s["alarms"] or s["certified"] and s["lambda_session"] > .99 for s in sessions):
        raise ValueError("count bounds require alarm-free certified thresholds at or below .99")
    at_cut = [s for s in sessions if s["certified"] and s["lambda_session"] == .99]
    n0, w0 = (sum(s[k] for s in at_cut) for k in ("commits", "wrong"))
    nl, wl = a["commits"] - n0, a["wrong"] - w0
    # Unknown joint counts in the lower-threshold sessions: how many wrong and
    # right deployed commits also passed .99? Enumerate feasible overlaps only.
    eligible, wrong = phase[1:]
    capacity = 35 * sum(not s["certified"] for s in sessions)
    possible = []
    for wrong_overlap in range(wl + 1):
        for right_overlap in range(nl - wl + 1):
            n = n0 + wrong_overlap + right_overlap
            w = w0 + wrong_overlap
            if 0 <= wrong - w <= eligible - n <= capacity:
                possible.append((n, w))
    def bounds(values):
        v = list(values)
        return [min(v), max(v)]

    t15 = json.loads(source("results.json"))["runs"]
    fields = ("items", "commits", "wrong")
    baseline = [t15["F-U1-s2"][k] for k in fields]
    if (baseline != [t15["F-U1-s3"][k] for k in fields]
            or t15["F-U1-s2"]["per_session"] != t15["F-U1-s3"]["per_session"]):
        raise ValueError("fixed T15 seed totals disagree")
    return {"revision": REV, "fixed_rows_items_eligible_wrong": table,
            "deployed_items_commits_wrong": {"T12": [a[k] for k in fields], "T15_fixed": baseline},
            "t12_at_99_sessions_commits_wrong": [len(at_cut), n0, w0],
            "certified_fixed_99_candidate_range": bounds(n for n, w in possible),
            "certified_fixed_99_wrong_range": bounds(w for n, w in possible),
            "certified_fixed_99_error_fraction_range": bounds(w/n for n, w in possible),
            "uncertified_fixed_99_candidate_range": bounds(eligible-n for n, w in possible),
            "added_by_lower_threshold_candidate_range": bounds(a["commits"]-n for n, w in possible)}


if __name__ == "__main__":
    print(json.dumps(describe(), indent=2, allow_nan=False))
