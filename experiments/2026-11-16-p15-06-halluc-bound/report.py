"""P15-06 report: arm table against the matching P15-05 arm, and the pre-registered checks (plan.md).

    .venv\\Scripts\\python.exe -I experiments/2026-11-16-p15-06-halluc-bound/report.py [t15|t12]
Reads results/results-<set>.json, the P15-05 results, and the per-trial top-1 texts of both runs (derived folders,
read only; T12: the t12/ subfolders). Writes results/summary-<set>.json (aggregates only) and prints markdown
tables. Default set: t15.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
DER = DATA_ROOT / "derived"
SRC, OWN = DER / "f2-e3-llm-grounding", DER / "p15-06-halluc-bound"


def _save_log(message: str) -> None:
    # Keep private paths and OS details out of retry diagnostics.
    try:
        print("Retrying output save" if ": retry " in message else "Output save recovered",
              file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass  # A closed log must not interrupt publication.


def f(v, fmt=".4f"):
    return "-" if v is None else format(v, fmt)


def save_text(path: Path, text: str) -> None:
    # This standalone script can run without an installed Fidetype SDK.
    import runpy

    atomic = runpy.run_path(str(Path(__file__).resolve().parents[2] / "src/fidetype/utils/atomic.py"))
    write_text_atomic = atomic["write_text_atomic"]

    write_text_atomic(path, text.replace("\n", os.linesep), log=_save_log)


def main() -> None:
    st = sys.argv[1] if len(sys.argv) > 1 else "t15"
    assert st in ("t15", "t12")
    src, own = (SRC, OWN) if st == "t15" else (SRC / st, OWN / st)
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    res = json.loads((HERE / f"results/results-{st}.json").read_text(encoding="utf-8"))
    p5 = json.loads((REPO / cfg["p15_05_results" if st == "t15" else f"p15_05_results_{st}"])
                    .read_text(encoding="utf-8"))["arms"]
    alpha_h = cfg["halluc"]["alpha_h"]
    rows = {}
    print("| arm | rule | selected (commit_p, tau_commit, tau_word) | P15-05 commits / wrong / fluent-wrong | "
          "P15-06 commits / wrong / fluent-wrong | blocked by gate | fluent-wrong rate [CP95] | wrong-commit rate "
          "[CP95] | uniform | shuffled | swapped (not truth / = lang. truth) | P15-05 swapped | WER | top-1 = P15-05 |")
    print("|" + "---|" * 15)
    for name, r in res["arms"].items():
        if r.get("status") != "ok":
            print(f"| {name} | refused |")
            continue
        a = r["p15_05_arm"]
        q = p5[a]
        h = r["sheet"]["halluc"]
        sel = h["selected"]
        c = r["controls_held_out"]
        qc = q["controls_held_out"]["swapped"]
        fn = name.replace("@", "-")
        tops = json.loads((own / f"trials-{fn}.json").read_text(encoding="utf-8"))["tops"]
        tops5 = json.loads((src / f"trials-{st}-{a}.json").read_text(encoding="utf-8"))["tops"]
        same = sum(x == y for x, y in zip(tops, tops5))
        right5 = q["n_commit"] - q["n_wrong_commit"]
        right6 = r["n_commit"] - r["n_wrong_commit"]
        rows[name] = {
            "p15_05_arm": a, "select": r["select"], "selected": sel, "feasible": h["feasible"],
            "n_certified": h["n_certified"], "n_tested": h["n_tested"], "chain_length": h["chain_length"],
            "base_commit_p": h["base_commit_p"], "base_config_matches_p15_05": r["base_config_matches_p15_05"],
            "in_sample_order": h["order_counts"], "in_sample_test": h["test_counts"],
            "p15_05": {"commits": q["n_commit"], "wrong": q["n_wrong_commit"], "right": right5,
                       "fluent_wrong": q["fluent_wrong_commits"], "swapped_not_truth": qc["commits_not_truth_of_signal"]},
            "p15_06": {"commits": r["n_commit"], "wrong": r["n_wrong_commit"], "right": right6,
                       "fluent_wrong": r["fluent_wrong_commits"], "blocked": r["halluc_gate_blocked"],
                       "fluent_wrong_rate": r["fluent_wrong_rate"], "fluent_wrong_cp95": r["fluent_wrong_cp95"],
                       "wrong_rate": r["wrong_commit_rate"], "wrong_cp95": r["wrong_commit_cp95"],
                       "uniform": c["uniform"]["commits"], "shuffled": c["shuffled"]["commits"],
                       "swapped": c["swapped"], "wer": r["wer"], "sentence_acc": r["sentence_acc"],
                       "hallucination_rate": r["hallucination_rate"], "unsupported_committed_words":
                           r["unsupported_committed_words"]},
            "top1_equal_p15_05": same, "n": len(tops),
            "controls_final": [(x["name"], x["n_commit"], x["allowed"], x["passed"]) for x in r["sheet"]["controls"]],
            "cache": r.get("cache"), "seconds": r.get("seconds"),
        }
        print(f"| {name} | {r['select']} | ({sel['commit_p']}, {sel['tau_commit']}, {sel['tau_word']}) | "
              f"{q['n_commit']} / {q['n_wrong_commit']} / {q['fluent_wrong_commits']} | "
              f"{r['n_commit']} / {r['n_wrong_commit']} / {r['fluent_wrong_commits']} | {r['halluc_gate_blocked']} | "
              f"{f(r['fluent_wrong_rate'])} [{f(r['fluent_wrong_cp95'][0])}, {f(r['fluent_wrong_cp95'][1])}] | "
              f"{f(r['wrong_commit_rate'])} [{f(r['wrong_commit_cp95'][0])}, {f(r['wrong_commit_cp95'][1])}] | "
              f"{c['uniform']['commits']}/{c['uniform']['n']} | {c['shuffled']['commits']}/{c['shuffled']['n']} | "
              f"{c['swapped']['commits_not_truth_of_signal']} / {c['swapped']['commits_equal_truth_of_language_trial']}"
              f" | {qc['commits_not_truth_of_signal']} | {f(r['wer'])} | {same}/{len(tops)} |")
    checks = {}
    b = rows.get("B1_rescore_G")
    if b:
        a0 = p5["A0_ngram"]
        p6 = b["p15_06"]
        checks = {
            "H1_bound": bool(b["feasible"] and p6["fluent_wrong_rate"] <= alpha_h and p6["wrong_rate"] <= 0.05),
            "H2_fluent_wrong_le_A0": p6["fluent_wrong"] <= a0["fluent_wrong_commits"],
            "H3_controls": bool(p6["uniform"] <= 1 and p6["shuffled"] <= 1
                                and p6["swapped"]["commits_not_truth_of_signal"] <= 2
                                and all(x[3] for x in b["controls_final"])),
            "H4_wer_kept": b["top1_equal_p15_05"] == b["n"],
            "utility_right_commits": {"p15_06": p6["right"], "p15_05": b["p15_05"]["right"],
                                      "kept_half": p6["right"] >= b["p15_05"]["right"] / 2},
        }
        checks["P15_06_pass"] = all(checks[k] for k in ("H1_bound", "H2_fluent_wrong_le_A0", "H3_controls",
                                                        "H4_wer_kept"))
        print("\nchecks (B1, primary):", json.dumps(checks))
    out = {"set": st, "alpha_h": alpha_h, "delta_h": cfg["halluc"]["delta_h"], "arms": rows, "checks_B1": checks}
    save_text(HERE / f"results/summary-{st}.json", json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
