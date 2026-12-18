"""Prospective P11-24 paired shift check. Consume only opaque rosters and flags."""

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

K = 40
LEVELS = {"S": 455, "S2": 314}  # basis points, after the historical floor
HISTORY = ("training", "margin", "track_val", "track_test")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, *names):
    check(type(obj) is dict and set(obj) == set(names), "missing or extra fields")


def unique(pairs):
    obj = dict(pairs)
    check(len(pairs) == len(obj), "duplicate JSON key")
    return obj


def identifier(value):
    check(type(value) is str and re.fullmatch("[a-z0-9][a-z0-9_.-]*", value), "invalid opaque ID")


def roster(spec):
    fields(spec, "mode", *HISTORY, "calibration", "test")
    mode = spec["mode"]
    check(mode in ("held_out_users", "new_sessions"), "unknown holdout mode")
    users, prompts = {}, {}
    sessions, seen = set(), set()
    for role in (*HISTORY, "calibration", "test"):
        rows = spec[role]
        check(type(rows) is list and rows, "empty roster role")
        users[role], prompts[role] = set(), []
        for row in rows:
            fields(row, "user", "session", "prompts")
            user, session, ids = row["user"], row["session"], row["prompts"]
            identifier(user)
            identifier(session)
            check(session not in sessions, "reused acquisition session")
            sessions.add(session)
            if role in ("calibration", "test"):
                check(user not in users[role], "expected one session per user per side")
            users[role].add(user)
            check(type(ids) is list and ids, "empty session")
            for key in ids:
                identifier(key)
                check(key not in seen, "reused prompt instance")
                seen.add(key)
                prompts[role].append(key)
    check(users["calibration"] == users["test"], "unpaired user cohorts")
    if mode == "held_out_users":
        check(users["test"].isdisjoint(set.union(*(users[r] for r in HISTORY))), "previously seen user")
    return prompts["calibration"], prompts["test"]


def partition(cal, k):
    # P11-17 draw_order without bootstrap, P11-18 seed family and _split sizes.
    seed = int(hashlib.sha256(f"p11-18|emg|cal|{k}".encode()).hexdigest()[:8], 16)
    n = len(cal)
    fit = max(2, round(n * 0.25))
    ltt = round((n - fit) * 0.5)
    policy = n - fit - ltt
    check(min(policy, ltt) > 0, "empty calibration partition")
    order = np.random.default_rng(seed).permutation(n).tolist()
    digest = hashlib.sha256(json.dumps(order).encode()).hexdigest()[:16]
    return seed, [fit, policy, ltt], digest, [cal[i] for i in order[-ltt:]]


def counts(flags, ids):
    check(type(flags) is dict and flags.keys() == set(ids), "wrong prompt coverage")
    commits = wrong = 0
    for pair in flags.values():
        check(type(pair) is list and len(pair) == 2 and all(type(v) is bool for v in pair),
              "expected two boolean flags")
        commit, correct = pair
        check(commit or not correct, "noncommit marked correct")
        commits += commit
        wrong += commit and not correct
    return commits, wrong


def arm(draw, level, expected, test):
    seed, split, sha, ltt = expected
    status = draw["status"]
    check(status in ("guard", "refused"), "invalid draw status")
    extra = ("ltt", "test") if status == "guard" else ()
    fields(draw, "status", "seed", "ltt_alpha", "draw_info", *extra)
    check(type(draw["seed"]) is int and draw["seed"] == seed, "wrong draw seed")
    check(draw["ltt_alpha"] == level / 10000, "wrong calibration level")
    info = draw["draw_info"]
    fields(info, "split", "distinct_per_part", "sha_desired")
    for field in ("split", "distinct_per_part"):
        check(info[field] == split and all(type(n) is int for n in info[field]), "wrong split or resampling")
    check(info["sha_desired"] == sha, "wrong partition order")
    if status == "refused":
        return None
    _, ltt_wrong = counts(draw["ltt"], ltt)
    commits, wrong = counts(draw["test"], test)
    return dict(commits=commits, wrong=wrong, ltt_wrong=ltt_wrong, above=20 * wrong > len(test),
                above_ltt=10000 * wrong > level * len(test))


def summary(rows, n, n_ltt, level):
    valid = [row for row in rows if row is not None]
    size = len(valid)
    result = dict(ltt_alpha=level / 10000, guards=size, refused=K - size, assumption="incomplete")
    if not size:
        return result
    wrong = sum(r["wrong"] for r in valid)
    above = sum(r["above"] for r in valid)
    risk = wrong / (size * n)
    ltt = sum(r["ltt_wrong"] for r in valid) / (size * n_ltt)
    result.update(wrong=wrong, prompt_decisions=size * n, mean_test_rate=risk, mean_ltt_rate=ltt,
                  mean_gap=risk - ltt, mean_commits=sum(r["commits"] for r in valid) / size,
                  above_alpha=above, above_fraction=above / size,
                  above_ltt_alpha=sum(r["above_ltt"] for r in valid))
    if size == K:
        ok = 20 * wrong <= K * n and above <= 4
        result["assumption"] = "not contradicted" if ok else "fails"
    return result


def score(raw, pin, evidence):
    check(hashlib.sha256(raw).hexdigest() == pin, "wrong roster pin")
    spec = json.loads(raw, object_pairs_hook=unique)
    cal, test = roster(spec)
    fields(evidence, "roster_sha256", "draws")
    check(evidence["roster_sha256"] == pin, "evidence for a different roster")
    draws = evidence["draws"]
    check(type(draws) is list and len(draws) == K, "expected 40 pairs")
    rows = {name: [] for name in LEVELS}
    seen = set()
    for pair in draws:
        fields(pair, "k", *LEVELS)
        k = pair["k"]
        check(type(k) is int and 1 <= k <= K and k not in seen, "duplicate or invalid draw")
        seen.add(k)
        expected = partition(cal, k)
        for name, level in LEVELS.items():
            rows[name].append(arm(pair[name], level, expected, test))
    n_ltt = expected[1][-1]
    arms = {name: summary(rows[name], len(test), n_ltt, level) for name, level in LEVELS.items()}
    result = dict(mode=spec["mode"], alpha=.05, draws=K, n_cal=len(cal), n_test=len(test),
                  n_ltt=n_ltt, arms=arms, comparison="incomplete")
    if any(r["refused"] for r in arms.values()):
        return result
    a = b = 0
    for s, s2 in zip(rows["S"], rows["S2"]):
        a += s["above"] and not s2["above"]
        b += s2["above"] and not s["above"]
    tail = sum(math.comb(a + b, j) for j in range(min(a, b) + 1)) / 2 ** (a + b)
    passed = [key for key in arms if arms[key]["assumption"] == "not contradicted"]
    result.update(comparison="both" if len(passed) == 2 else passed[0] if passed else "neither",
                  paired_above=dict(S_only=a, S2_only=b, mcnemar_two_sided=min(1., 2 * tail)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--roster-sha256", required=True)
    args = parser.parse_args()
    try:
        evidence = json.loads(args.evidence.read_bytes(), object_pairs_hook=unique)
        result = score(args.roster.read_bytes(), args.roster_sha256, evidence)
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        print("Rejected invalid, missing or mismatched inputs.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 3 if result["comparison"] == "incomplete" else 0


if __name__ == "__main__":
    raise SystemExit(main())
