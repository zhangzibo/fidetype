"""Aggregate P15-67 synthetic replay, in memory only.

The caller authenticates code, inputs, latest archive and source pins, admission,
clock and stop reason. Only the source checkpoint digest belongs in the report.
No trial evidence, archive pins, pending work records or caller commentary.
"""

import json
from statistics import fmean

from . import session_archive
from .session_verdict import ALL


_PLAN = "Session-specific wrist EMG inputs for low-data handwriting transfer, plan §4"
_SCOPE = "Synthetic evidence only. No recordings were evaluated. These results demonstrate replay mechanics."
_LIMITS = ("The design uses one source initialization and one reused target split for one participant. "
           "Intervals condition on that checkpoint and split. They do not measure variation across people, "
           "source seeds or independent recordings. Secondary comparisons are descriptive and unadjusted.")
_STUDY = ("primary", "coverage", "d_core", "d_all")


def _public(report):
    # Archive replay produces the fixed decision vocabulary and aggregate fields.
    if report["generated_only"] is not True or report["status"] not in ("complete", "unstable", "incomplete"):
        raise ValueError("expected generated schedule replay")
    fields = ("generated_only", "source_sha256", "status", "counts", "cells", "controls", "comparisons")
    if report["status"] == "complete":
        fields += _STUDY
    elif report["status"] == "incomplete":
        if report["reason"] not in ("cap", "interruption"):
            raise ValueError("unknown stop reason")
        fields += ("reason",)
    result = {k: report[k] for k in fields}
    # Keep the original per-draw and mean C2 margins. Also expose distance
    # from the C1 threshold without deriving any decisions from it.
    result["c1_margins"] = {
        name: {s: None if r["shuffled"] is None else r["shuffled"] - 0.85
               for s, r in report["controls"][name]["seeds"].items()}
        for name in ALL.controls
    }
    return dict(result, plan=_PLAN, scope=_SCOPE, limits=_LIMITS)


def _pass(value):
    return {True: "pass", False: "fail", None: "missing"}[value]


def _markdown(r):
    c = r["counts"]
    status = r["status"] + (f' ({r["reason"]})' if "reason" in r else "")
    lines = [
        "# Synthetic replay · EMG transfer to handwriting", "", _SCOPE, "",
        f"**Study status** {status}.", "",
        f"Attempts {c['attempts']} · Retries {c['retries']} · Retained normals {c['normals']} · "
        f"Initial C2 draws {c['first_draws']} · Conditional draws {c['extras']} · Flagged fits {c['flagged']}", "",
    ]
    if r["status"] == "complete":
        lines += [f"**Primary (E0_12)** {r['primary']}. **Coverage** `{r['coverage']}`.", "",
                  f"**D-core** {r['d_core']} · **D-all** {r['d_all']}. D does not establish equivalence."]
    else:
        if "reason" in r:
            lines.append(f"**Unfinished required slots** {c['unfinished']}.")
        lines.append("The study verdict, coverage label and both D flags are withheld.")
    lines += [
        "", "## Paired comparisons", "",
        "R starts from scratch. E0 transfers the trunk and final normalization. E also transfers the head. "
        "The suffix gives labelled sentences per target session.",
        "",
        "The difference is character error rate (CER) for R minus transfer, averaged over five matched seeds. "
        "Positive values favor transfer. Intervals use 10,000 paired bootstrap draws. "
        "The secondary win rule does not affect the verdict.",
        "",
        "| Transfer | Mean difference | 95% interval | Raw | C1 | C2 | R qualifier | Verdict | Secondary win |",
        "|---|---:|---|---|---|---|---|---|---|",
    ]
    for key in ALL.arms:
        cell, pair = r["cells"][key], r["comparisons"].get(key)
        delta = interval = secondary = "—"
        if pair:
            delta = f"{pair['mean_d']:+.4f}"
            lo, hi = pair["ci95"]
            interval = f"[{lo:+.4f}, {hi:+.4f}]"
            secondary = "yes" if pair["secondary_p1554_rule"] else "no"
        arm = cell["arm"]
        lines.append(f"| {key} | {delta} | {interval} | {cell['raw'] or '—'} | {_pass(arm['c1'])} | "
                     f"{_pass(arm['c2'])} | {cell['qualifier'] or '—'} | {cell['verdict']} | {secondary} |")
    lines += [
        "", "## Controls", "",
        "C1 requires shuffled CER ≥ 0.85 when normal CER ≤ 0.70. A complete arm with no eligible seeds passes C1. "
        "C1 for R is descriptive. C2 uses deranged labels. Its margin is mean draw CER minus "
        "max(0.75, normal CER + 0.10). Votes and training flags also affect C2.",
        "",
        "| Arm | Mean normal CER | C1 failed / eligible | C1 | Extra draws | Flagged draws | Min C2 margin | C2 | Missing slots |",
        "|---|---:|---:|---|---:|---:|---:|---|---:|",
    ]
    for key in ALL.controls:
        ctrl = r["controls"][key]
        seeds = ctrl["seeds"].values()
        rates = [s["normal"] for s in seeds]
        margins = [s["margin"] for s in seeds]
        mean = "—" if None in rates else f"{fmean(rates):.4f}"
        minimum = "—" if None in margins else f"{min(margins):+.4f}"
        extras = sum(max(0, s["n_draws"] - 1) for s in seeds)
        flagged = sum(len(s["flagged_draws"]) for s in seeds)
        lines.append(f"| {key} | {mean} | {ctrl['failed']} / {ctrl['applicable']} | {_pass(ctrl['c1'])} | "
                     f"{extras} | {flagged} | {minimum} | {_pass(ctrl['c2'])} | {len(ctrl['missing'])} |")
    unstable = [key for key in ALL.controls if r["controls"][key]["unstable"]]
    if unstable:
        lines += ["", "Flagged normal fits affect " + ", ".join(unstable) + "."]
    lines += [
        "", "Dashes mark unavailable values. The JSON preserves unrounded results, control margins and all reasons.",
        "", _LIMITS, "", f"[{_PLAN}](plan.md#4-target-fits-and-controls). Sections 5 and 6 govern reporting.",
        "", f"Source checkpoint SHA-256 `{r['source_sha256']}`", "",
    ]
    return "\n".join(lines)


def render(data, *, expected_sha256, source_sha256, controls, rules):
    """Return (JSON, Markdown) only after the pinned archive replays successfully."""
    result = _public(session_archive.replay(data, expected_sha256=expected_sha256, source_sha256=source_sha256,
                                            controls=controls, rules=rules))
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", _markdown(result)
