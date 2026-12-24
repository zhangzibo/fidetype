"""P14-14: fixed-decision cost sensitivity of the P15-26 prefix arm, public aggregates only."""
import itertools
import json
import math
import os
from pathlib import Path
import subprocess

REV = "2e1e598b78e26765cf08e1778f2a966abc2171c8"


def report(folder):
    path = f"{REV}:experiments/{folder}/results/results.json"
    return json.loads(subprocess.check_output(
        ["git", "--no-replace-objects", "show", path], cwd=Path(__file__).resolve().parents[2],
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1")))


def speed(words, seconds, commits, emitted, c, w):
    """All trials count towards seconds, including offers. Charge every emitted word."""
    return 60 * words / (seconds + c * commits + w * emitted)


def short_prefix_bounds(hist, score, minimum):
    """Bound the filtered score without imputing which lengths were wrong.

    This calculation requires all complete commits to be wrong. The scorer
    retains them regardless of length. Charge their possible reading time
    in the lower bound, and waive all correction time in the upper bound.
    """
    if score["n_right_complete_commits"] or minimum < 2:
        raise ValueError("requires zero right complete commits and a prefix cutoff of at least two")
    widths = sorted(hist)
    emitted = sum(k * hist[k] for k in widths)
    missed = emitted - score["committed_correct_words"]
    wrong = score["n_wrong_commits"]
    # Enumerate counts, never individual assignments. The two marginal
    # totals must hold simultaneously. Solve the width-one cell last.
    retained = []
    rest = [k for k in widths if k != 1]
    for xs in itertools.product(*(range(min(hist[k], wrong) + 1) for k in rest)):
        ones = wrong - sum(xs)
        if not 0 <= ones <= hist.get(1, 0) or ones + sum(k * x for k, x in zip(rest, xs)) != missed:
            continue
        retained.append(sum(k * (hist[k] - x) for k, x in zip(rest, xs) if k >= minimum))
    if not retained:
        raise ValueError("incompatible length and credit totals")
    lo, hi = min(retained), max(retained)
    neural = 60 * score["minutes_neural"]
    corrected = neural + 60 * score["minutes_correction"]
    kept = sum(hist[k] for k in widths if k >= minimum)
    read = sum(k * hist[k] for k in widths if k >= minimum)
    extra = min(score["n_complete_commits"], score["n_commits"] - kept)
    rc = score["reading_cost"]
    c, w = rc["read_s_per_commit"], rc["read_s_per_word"]
    return dict(words=(lo, hi), lower=speed(lo, corrected, kept + extra, read + extra * (minimum - 1), c, w),
                upper=speed(hi, neural, kept, read, c, w), free_upper=60 * hi / neural)


def compare():
    study = report("2026-11-19-p15-26-replication")["stages"]["t12"]["result"]
    old = report("2026-11-18-p5-24-prefix-commits")["stages"]["t12"]["result"]
    costs = report("2026-11-18-p14-28-reading-cost")["sets"]["t12"]
    arm = study["arms"]["llm_prefix"]
    score = arm["v0_2_reading"]
    original = old["arms"]["prefix"]["v0_2"]
    hist = {int(k): n for k, n in arm["commit_words_hist"].items()}
    emitted = sum(k * n for k, n in hist.items())
    commits = sum(hist.values())
    if not (all(old["split"][k] == v for k, v in study["split"].items())
            and score["n_trials"] == original["n_trials"] == costs["n_trials"] == 400
            and score["minutes_neural"] == original["minutes_neural"] == costs["minutes_neural"]
            and score["no_bci_wpm"] == original["no_bci_wpm"] == study["no_bci_recomputed"]
            and commits == score["n_commits"] == score["n_wrong_commits"] + score["n_correct_commits"]):
        raise ValueError("incompatible comparisons")
    reference = score["no_bci_wpm"]
    seconds = 60 * (score["minutes_neural"] + score["minutes_correction"])
    words = score["committed_correct_words"]
    grid = []
    for row in costs["table"]:
        if row["min_prefix_words"] != 1:
            continue
        c, w = row["read_s_per_commit"], row["read_s_per_word"]
        new = speed(words, seconds, commits, emitted, c, w)
        grid.append((c, w, row["prefix"]["value"], new))
    for c, w, old_wpm, new_wpm in grid:
        if (c, w) in ((0, 0), (0.5, 0.3)):
            suffix = "_reading" if c else ""
            pair = study["paired"]["llm_prefix_vs_p5_24_prefix_v0_2" + suffix]
            if not (math.isclose(old_wpm, pair["a"]) and math.isclose(new_wpm, pair["b"])):
                raise ValueError("published anchor mismatch")
    # Strictly less overhead than this per commit is required at the stated per-word cost.
    budget = 60 * words / reference - seconds
    filters = {m: short_prefix_bounds(hist, score, m) for m in (2, 3)}
    for m, bounds in filters.items():
        bounds["ngram"] = next(row["prefix"]["value"] for row in costs["table"]
                               if row["min_prefix_words"] == m and row["read_s_per_commit"] == 0.5
                               and row["read_s_per_word"] == 0.3)
    # Keep every longer commit. Optimistically restore only correct singletons
    # and waive all correction and reading of any remaining short errors.
    best = filters[2]["words"][1]
    needed = next(x for x in range(words - best + 1)
                  if speed(best + x, 60 * score["minutes_neural"], commits - hist[1] + x,
                           emitted - hist[1] + x, 0.5, 0.3) > reference)
    # Perfect sentence selection on this split: all exact choices, no errors.
    # Every extra correct sentence has at least one word and beats the reference
    # at its marginal reading cost, so taking all of them is optimal for this test.
    learned = study["arms"]["llm_learned"]
    exact = learned["n_top1_exact"]
    known = learned["v0_2_reading"]["committed_correct_words"]
    neural = 60 * score["minutes_neural"]
    target = math.floor((neural + 0.5 * exact) / (60 / reference - 0.3)) + 1
    sentence = dict(exact=exact, free_needed=math.floor(reference * neural / 60) + 1,
                    reading_needed=target, missing_words_needed=target - known,
                    uncommitted_exact=exact - learned["v0_2_reading"]["n_correct_commits"])
    return dict(reference=reference, sentence=sentence, grid=grid, fixed_only_limit=budget / commits,
                fixed_with_reading_limit=(budget - 0.3 * emitted) / commits,
                filters=filters, optimistic_singletons_needed=needed)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
