"""Calibration-only KT recheck. No asset discovery, persistence or guard changes."""
from pathlib import Path
from runpy import run_path

from fidetype.trust import recheck_offer_control

gate = run_path(str(Path(__file__).with_name("order_gate.py")))
CONTROLS = {"uniform": 300, "shuffled": 173}


def _check_inventory(report):
    controls = report["controls"]
    if (report["real"]["n"] != 65 or len(controls) != len(CONTROLS)
            or {c["name"]: c["n"] for c in controls} != CONTROLS
            or report["max_ratio"] != 0.5 or report["p_max"] != 0.05):
        raise ValueError("unexpected P5-31 recheck inventory or rule")


def select_and_recheck(guard, lm, nbests, lengths, nulls_for):
    """Use the ordered inputs and pool sampler from P5-33 kt_data(). See plan.md."""
    sh = guard.sheet
    if (sh is None or (sh.n_fit, sh.n_policy) != (43, 65) or sh.ltt_commits != 0
            or sorted((c.name, c.n, c.n_commit) for c in sh.controls)
            != sorted((name, n, 0) for name, n in CONTROLS.items())):
        raise ValueError("expected the original KT calibration sheet")
    selection = gate["select"](guard, lm, nbests, lengths, nulls_for)
    if any(selection["baseline_commits"].values()):
        raise ValueError("unexpected selection commits")
    result = {"selection": selection, "passed": False}
    if selection["choice"] is None:
        return dict(result, reason="no eligible selection")

    # Lock the choice before drawing evaluation controls or touching LTT decisions.
    candidate = gate["Candidate"](guard, lm, selection)
    if any(type(n) is not int or n < 0 for n in lengths):
        raise ValueError("invalid calibration length")
    nulls = list(nulls_for(list(lengths), 0))
    if len(nulls) != CONTROLS["shuffled"]:
        raise ValueError("expected one P5-31 user null per calibration burst")

    before = recheck_offer_control(guard, nbests, null_inputs=nulls)
    _check_inventory(before)
    if (not before["commits_match_sheet"] or before["ltt_commits"] != 0
            or before["real"]["n_offer"] != 65
            or any(c["n_offer"] != c["n"] for c in before["controls"])):
        raise ValueError("ungated recheck differs from P5-31")

    after = recheck_offer_control(candidate, nbests, null_inputs=nulls)
    _check_inventory(after)
    kept = gate["retention"](before["real"]["n_offer"], after["real"]["n_offer"])
    # The pinned baseline has no commits on any of these inputs. Equal zero
    # counts in each group therefore exclude even a change of commit identity.
    checks = {
        "nulls": after["passed"] and all(c["passed"] for c in after["controls"]),
        "commits": (after["commits_match_sheet"] and after["ltt_commits"] == before["ltt_commits"]
                    and after["control_commits"] == before["control_commits"]),
        "retention": kept["met"],
    }
    return dict(result, before=before, after=after, retention=kept, checks=checks,
                passed=all(checks.values()))
