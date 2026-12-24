"""P15-19, P11-09 arm P only. Count-level consequence of the P5-02 floor."""
from fractions import Fraction
from hashlib import sha1
import json
from pathlib import Path

from fidetype.trust.precision_bound import DEFAULT_COMMIT_P_GRID, min_commits_needed, precision_pvalue
from fidetype.utils.binomial import clopper_pearson

RESULTS = Path(__file__).resolve().parents[2] / "experiments/2026-11-19-p11-09-emg-trust/results"
TARGETS = (0.5, 0.8, 0.9, 0.95)


def _aggregate(name, blob):
    raw = (RESULTS / name).read_bytes().replace(b"\r\n", b"\n")
    if sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != blob:
        raise ValueError("P11-09 aggregate changed")
    return json.loads(raw)


def historical():
    results = _aggregate("results.json", "1d0859757dd230ba8f36708a8047b9cf8c38f2c6")
    replay = _aggregate("replay-summary.json", "ea8752f4fec59373f453b946d30792b8918381bc")
    arm = results["arms"]["P"]
    sheet = arm["sheet"]
    # stage_score retained the in-sample count in the SDK warning. A zero
    # held-out count alone would not establish anything about LTT selection.
    if not (sheet["feasible"] and sheet["n_ltt"] == 459
            and any(w.startswith("only 0 of 459 LTT items commit in-sample ") for w in sheet["warnings"])):
        raise ValueError("need the zero-commit LTT observation")
    eligible = [c for c in DEFAULT_COMMIT_P_GRID if c >= sheet["commit_threshold"]]
    exact = round(arm["top1_exact"] * arm["n_eval"])
    if exact / arm["n_eval"] != arm["top1_exact"]:
        raise ValueError("need the unrounded whole-prompt fraction")
    # Higher cutoffs can only remove commits. Ordering affects which tests
    # run, never the p-value at an eligible cutoff.
    tests = {}
    for target in TARGETS:
        p = precision_pvalue(wrong=0, commits=0, beta=1 - target)
        tests[target] = dict(eligible_cutoffs=len(eligible), p_if_tested=p,
                             minimum_all_right=min_commits_needed(target, 0.1),
                             selectable=bool(eligible) and p <= 0.1,
                             top1_only_commit_ceiling=exact // Fraction(str(target)))

    n = replay["prompts"]
    if not (replay["guard"]["config_id"] == arm["config_id"] and replay["guard"]["online"] == "aci"
            and replay["decisions"] == n and replay["committed"] == replay["wrong_commits"] == 0
            and replay["commit_agreement_with_offline"] == {"same": n, "of": n}
            and replay["actions"] == {"OFFER": n} and arm["actions"]["offer"] == arm["n_eval"]):
        raise ValueError("cannot identify all-offer comparison")
    return {"data.licence": results["data.licence"], "data.research_only": True,
            "frozen_arm_P": tests,
            "offline_and_aci": dict(reported_prompts=n, commits=0, wrong=0, precision=None,
                                    wrong_per_prompt_cp95=clopper_pearson(0, n, 0.95, ndigits=None))}


if __name__ == "__main__":
    print(json.dumps(historical(), allow_nan=False))
