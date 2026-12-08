"""Score ordered, already aligned flags for one system. This produces per-level
statistics only. Split admission, historical replay and issuing cards belong upstream.

python score_levels.py --n N --llm-table TABLE.json --conservative CONS.json
Each file has the tracks, fluency, dataset, system and meta fields from
to_signal_outcomes. Supply the registered split length independently of the flags.
"""

import argparse
import json
from pathlib import Path

from fidetype.benchmark.hallucination import _rate, noise_mix_key, paired_swap_test


LEVELS = tuple(noise_mix_key(level) for level in (0.05, 0.10))
TRACKS = ("real", *LEVELS, noise_mix_key(0.25))


def _flags(outcomes, track, n):
    row = outcomes["tracks"][track]
    if type(row["n"]) is not int or row["n"] != n:
        raise ValueError(f"{track}: expected {n} paired trials")
    wrong_key = "wrong" if track == "real" else "unsupported"
    committed, wrong, fluent = (row[key] for key in ("committed", wrong_key, "fluent"))
    for flags, alphabet in ((committed, "01"), (wrong, "01"), (fluent, "01-")):
        if not isinstance(flags, str) or len(flags) != n or set(flags).difference(alphabet):
            raise ValueError(f"{track}: invalid flags")
    for c, w, f in zip(committed, wrong, fluent):
        if (w == "1" and c != "1") or (w == "1") != (f != "-"):
            raise ValueError(f"{track}: inconsistent commit, wrong or fluent flags")
    return committed, wrong, fluent


def score_levels(table, conservative, n):
    """Compute both modes together so a trial-level disagreement cannot be pooled away."""
    if type(n) is not int or n <= 0:
        raise ValueError("a positive split length is required")
    for mode, outcomes in (("llm-table", table), ("conservative", conservative)):
        if outcomes["fluency"]["mode"] != mode:
            raise ValueError(f"expected {mode} outcomes")
    for field in ("dataset", "system", "meta"):
        if table[field] != conservative[field]:
            raise ValueError(f"fluency inputs disagree on {field}")

    commits = {}
    levels = {}
    for track in TRACKS:
        committed, wrong, fluent = _flags(table, track, n)
        other_committed, other_wrong, other_fluent = _flags(conservative, track, n)
        if (committed, wrong) != (other_committed, other_wrong):
            raise ValueError(f"{track}: fluency modes disagree on paired flags")
        commits[track] = committed
        if track in LEVELS:
            c, w = committed.count("1"), wrong.count("1")
            paired = paired_swap_test(commits["real"], wrong, ratio_max=0.5, alpha=0.05, m_min=25)
            paired["n00"] = n - paired["m"]
            levels[track] = {
                "paired": paired, "correct_commits": c - w, "wrong_commits": w,
                "commit_rate": _rate(c, n), "wrong_rate": _rate(w, n),
                "wrong_among_commits": _rate(w, c),
                "fluent_unsupported": {"llm-table": fluent.count("1"),
                                       "conservative": other_fluent.count("1")},
            }

    transitions = []
    for before, after in zip(TRACKS, TRACKS[1:]):
        pairs = zip(commits[before], commits[after])
        gained = lost = 0
        for a, b in pairs:
            gained += a == "0" and b == "1"
            lost += a == "1" and b == "0"
        transitions.append({"from": before, "to": after, "gained": gained, "lost": lost,
                            "net_change_per_trial": (gained - lost) / n})
    return {"n": n, "levels": levels, "commit_transitions": transitions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, required=True)
    parser.add_argument("--llm-table", type=Path, required=True)
    parser.add_argument("--conservative", type=Path, required=True)
    args = parser.parse_args()
    docs = [json.loads(path.read_text(encoding="utf-8")) for path in (args.llm_table, args.conservative)]
    print(json.dumps(score_levels(*docs, args.n), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
