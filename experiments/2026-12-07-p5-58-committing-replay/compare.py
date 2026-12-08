"""Recompute the phase-C comparison from the published P15-81 aggregate only."""
import hashlib
import json
from pathlib import Path

from fidetype.utils.binomial import cp_upper


AGGREGATE = Path(__file__).resolve().parents[1] / "2026-11-29-commit-guard-safety/results/results.json"
BLOB = "1c25b522de6a3d766f4cc855ca55b9287abaab3d"
RUNS = [f"{arm}-{user}-s{seed}" for user in ("U1", "U2")
        for arm in (("F", "FB", "SH") if user == "U1" else ("F", "FB")) for seed in (0, 1)]
DELTA = 0.1


def compare_counts(record):
    """Corrections and silent errors are observed joint categories of this simulator."""
    n, commits, wrong, both, truth_only = (record[key] for key in
                                           ("items", "commits", "wrong", "corrections", "silent"))
    if (any(type(v) is not int or v < 0 for v in (n, commits, wrong, both, truth_only))
            or not n or wrong != both + truth_only or not wrong <= commits <= n):
        raise ValueError("invalid paired evidence")
    truth_upper = cp_upper(wrong, n, DELTA)
    feedback_upper = cp_upper(both, n, DELTA)
    return {
        "items": n, "commits": commits,
        "prompted-truth": {"wrong": wrong, "rate": wrong / n, "upper": truth_upper},
        "user-feedback": {"wrong": both, "rate": both / n, "upper": feedback_upper},
        "feedback_minus_truth": {"rate": (both - wrong) / n, "upper": feedback_upper - truth_upper},
        "commit_table": {"both_wrong": both, "truth_only": truth_only, "feedback_only": 0,
                         "neither_wrong": commits - wrong},
    }


def comparison():
    buf = AGGREGATE.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha1(b"blob %d\0" % len(buf) + buf).hexdigest() != BLOB:
        raise ValueError("published aggregate differs from the reviewed source")
    source = json.loads(buf)
    if (source["status"] != "done" or source["runs_not_run"] or sorted(source["runs_done"]) != sorted(RUNS)
            or sorted(source["runs"]) != sorted(RUNS)):
        raise ValueError("incomplete run roster")
    runs = {}
    for name in RUNS:
        run = source["runs"][name]
        if f"{run['arm']}-{run['user']}-s{run['seed']}" != name or run["items"] != 4495:
            raise ValueError("run identity or phase-C denominator differs")
        sessions = run["per_session"]
        if ([s["session"] for s in sessions] != [f"S{i:02d}" for i in range(9, 45)] or
                any(sum(s[key] for s in sessions) != run[key] for key in ("items", "commits", "wrong"))):
            raise ValueError("inconsistent phase-C session counts")
        runs[name] = compare_counts(run)
    return {"source_blob": BLOB, "phase": "C", "delta": DELTA, "runs": runs}


if __name__ == "__main__":
    print(json.dumps(comparison(), indent=2, allow_nan=False))
