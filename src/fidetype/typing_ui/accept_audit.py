"""Accept audit: bound the share of wrong commits that users accept, from check items (a measurement only).

Users miss errors. An accept on the typing page says only that the user did not see an error, so the feedback
file under-counts wrong commits. Check items (docs/typing-ui.md, "Check items") give known truth: the page asks
the user to copy-type a prompted sentence, so the true text of that decision is the prompt.

This module estimates the **miss rate on accepts**

    m = P(the feedback says right | the commit is wrong)

from the check items that the user answered (accept, correct, delete), with an exact one-sided Clopper-Pearson
upper bound (:func:`fidetype.utils.binomial.cp_upper`, through :mod:`fidetype.trust.label_sources`). It then
gives the **audit-corrected** wrong-commit bound of :func:`fidetype.trust.label_sources.audit_corrected_bound`:

    min(1, cp_upper(k_feedback, n, delta / 2) / (1 - m_upper)),  m_upper = cp_upper(missed, wrong, delta / 2)

where ``n`` = the decisions of free use (not check items) and ``k_feedback`` = those that the feedback marks wrong
or leaves without a label. The inputs are exactly the lists of that function: ``feedback_wrong`` (0/1/None per
decision of free use), ``audit_truth_wrong`` (0/1 per check item, from the prompt) and ``audit_feedback_wrong``
(0/1/None per check item, from the user's answer).

Which check items count. Only committed check items enter ``m`` (an abstention or an offer has no commit).

* Link ``uncertain`` (the decision may not be the answer to the prompt; :mod:`fidetype.typing_ui.session`, link
  rule) or text hidden (no ``truth_wrong``): the item counts as a **wrong commit that the user missed**
  (truth 1, feedback None). Why not drop it: a wrong link is not random. It can turn a right free-use commit
  into a "caught error" (the user corrects it to what they meant), and that pushes ``m`` down. Counting it as a
  miss can only raise the Clopper-Pearson bound (one more miss and one more trial never lower it), so the bound
  stays at least as high as the bound on the sure items alone. The price: many such items make the bound wide.
* Without ``silent_as_accept``, a commit that the user left alone has no label, and the feedback bound counts it
  as wrong. Then unanswered check items are dropped: P(accept | wrong) over all wrong items is at most the same
  rate over answered wrong items, so the bound stays valid. With ``silent_as_accept``, a full commit left alone
  counts as an accept, so every committed check item is used; a prefix commit left alone keeps feedback None, and
  :func:`fidetype.trust.label_sources.miss_rate_upper` counts None on a wrong commit as a miss.

Measurement only. The audit does **not** unlock accepts for a guard calibration: accepts never go to a
calibration, also after a passed audit (decision D-19; :func:`fidetype.typing_ui.feedback.accept_rows_problem`).
It reports how often users miss errors, and an audit-corrected bound of the wrong-commit rate of free use.

Informative (``informative``, ``problem``). A report is informative if it has at least one answered check item
with a sure link (``has_audit_data``), at least ``min_wrong`` (default :data:`DEFAULT_MIN_WRONG`) answered wrong
commits on sure check items, and a corrected bound below 1. Else the numbers say little.

**Limit.** The union bound of label_sources assumes that the check items are a random part of the decisions.
Prompted items are not free use: a person who copies a sentence types differently, and may check the result
against the sentence more carefully. So ``m`` from check items can be lower than ``m`` in daily use
(:data:`PROMPTED_WARNING`). The report says so.

Command line: ``python -m fidetype.typing_ui.accept_audit FEEDBACK_FILE``. Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from fidetype.typing_ui.feedback import export_calibration

__all__ = ["AUDIT_SCHEMA", "PROMPTED_WARNING", "DEFAULT_MIN_WRONG", "audit_inputs", "miss_rate_on_accepts",
           "accept_audit", "main"]

AUDIT_SCHEMA = "fidetype.typing-accept-audit/0.1"
DEFAULT_DELTA = 0.1
#: The minimum number of answered wrong commits on sure check items for an informative audit.
DEFAULT_MIN_WRONG = 5

#: The warning of every audit report.
PROMPTED_WARNING = (
    "check items are prompted copy-typing, not free daily use: people type differently when they copy a sentence, "
    "and they can compare the result with the sentence. The miss rate of daily accepts can be higher than the "
    "miss rate of check items, and then the audit-corrected bound is too low.")


def audit_inputs(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *,
                 silent_as_accept: bool = False) -> dict[str, Any]:
    """The inputs of :func:`fidetype.trust.label_sources.audit_corrected_bound` from a feedback file or its records.

    Returns ``feedback_wrong`` (every decision of free use), ``audit_truth_wrong`` and ``audit_feedback_wrong``
    (the check items used; module docstring), ``counts``, and descriptive ``label_agreement`` on explicit answers.
    """
    rows = export_calibration(source, audit=True, silent_as_accept=silent_as_accept)
    daily = [r for r in rows if not r.get("check_item")]
    checks = [r for r in rows if r.get("check_item")]
    truth: list[int] = []
    fb: list[int | None] = []
    unanswered = uncertain = hidden = answered = answered_wrong = 0
    compared = agreed = 0
    for r in checks:
        if not r.get("committed"):
            continue  # no commit: nothing to miss
        if r.get("check_link") != "sure" or r.get("truth_wrong") is None:
            uncertain += int(r.get("check_link") != "sure")
            hidden += int(r.get("check_link") == "sure")
            truth.append(1)
            fb.append(None)  # conservative: a wrong commit that the user missed (module docstring)
            continue
        is_answer = r.get("answer") in ("accept", "correction", "delete")
        if is_answer and r["truth_wrong"] in (0, 1) and r.get("feedback_wrong") in (0, 1):
            compared += 1
            agreed += int(r["feedback_wrong"] == r["truth_wrong"])
        if r.get("feedback_wrong") is None and not silent_as_accept:
            unanswered += 1
            continue
        answered += int(is_answer)
        answered_wrong += int(is_answer and int(r["truth_wrong"]) == 1)
        truth.append(int(r["truth_wrong"]))
        fb.append(r.get("feedback_wrong"))
    check_commits = sum(bool(r.get("committed")) for r in checks)
    uncertain_checks = sum(r.get("check_link") != "sure" for r in checks)
    return {
        "check_links": {"total": len(checks), "uncertain": uncertain_checks,
                        "uncertain_share": uncertain_checks / len(checks) if checks else None,
                        "committed": check_commits, "uncertain_committed": uncertain,
                        "uncertain_committed_share": uncertain / check_commits if check_commits else None},
        "feedback_wrong": [r.get("feedback_wrong") for r in daily],
        "audit_truth_wrong": truth,
        "audit_feedback_wrong": fb,
        "counts": {"decisions": len(daily), "check_items": len(checks),
                   "check_commits": check_commits, "used": len(truth),
                   "answered": answered, "answered_wrong": answered_wrong, "unanswered": unanswered,
                   "uncertain_link": uncertain, "text_hidden": hidden},
        "label_agreement": {"agreed": agreed, "compared": compared, "unknown": check_commits - compared,
                            "fraction": agreed / compared if compared else None},
    }


def miss_rate_on_accepts(audit_truth_wrong: Sequence[int], audit_feedback_wrong: Sequence[int | None], *,
                         delta: float = DEFAULT_DELTA / 2) -> dict[str, Any]:
    """The miss rate ``m``: wrong commits that the feedback calls right / wrong commits, with an exact upper bound.

    ``upper`` is the one-sided Clopper-Pearson bound at ``1 - delta``
    (:func:`fidetype.trust.label_sources.miss_rate_upper`). ``estimate`` is None if no check item was wrong.
    """
    from fidetype.trust.label_sources import miss_rate_upper

    m = miss_rate_upper(audit_truth_wrong, audit_feedback_wrong, delta=delta)
    return {**m, "estimate": (m["missed"] / m["wrong_in_audit"]) if m["wrong_in_audit"] else None}


def accept_audit(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *, delta: float = DEFAULT_DELTA,
                 silent_as_accept: bool = False, min_wrong: int = DEFAULT_MIN_WRONG) -> dict[str, Any]:
    """The accept audit of a feedback file (module docstring).

    ``miss`` = :func:`miss_rate_on_accepts` at ``delta / 2``; ``bound`` = the result of
    :func:`fidetype.trust.label_sources.audit_corrected_bound` at ``delta`` (``upper``: the audit-corrected bound
    of the wrong-commit rate of free use, ``vacuous`` if it is 1). ``has_audit_data``: at least one answered check
    item with a sure link. ``informative``: the report says enough (module docstring; ``problem`` says why not).
    The report never unlocks accepts for a calibration.
    """
    from fidetype.trust.label_sources import audit_corrected_bound

    if not 0.0 < delta < 1.0:
        raise ValueError("delta must be in (0, 1)")
    mw = _min_wrong(min_wrong)
    inp = audit_inputs(source, silent_as_accept=silent_as_accept)
    b = audit_corrected_bound(inp["feedback_wrong"], inp["audit_truth_wrong"], inp["audit_feedback_wrong"],
                              delta=delta)
    miss = miss_rate_on_accepts(inp["audit_truth_wrong"], inp["audit_feedback_wrong"], delta=delta / 2.0)
    rep = {"schema": AUDIT_SCHEMA, "delta": delta, "silent_as_accept": bool(silent_as_accept), "min_wrong": mw,
           "counts": inp["counts"], "has_audit_data": inp["counts"]["answered"] > 0, "miss": miss, "bound": b,
           "label_agreement": inp["label_agreement"], "check_links": inp["check_links"], "warning": PROMPTED_WARNING}
    rep["problem"] = _gate_problem(rep)
    rep["informative"] = rep["problem"] is None
    return rep


def _min_wrong(x: Any) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or x < 1:
        raise ValueError("min_wrong must be a whole number >= 1")
    return x


def _gate_problem(rep: Mapping[str, Any]) -> str | None:
    """Why an audit report is not informative (module docstring)."""
    c, mw = rep["counts"], rep.get("min_wrong", DEFAULT_MIN_WRONG)
    if not rep.get("has_audit_data"):
        return ("no audit data: the feedback file has no check item with a sure link that the user answered "
                "(turn on check items with a live source: fidetype ui --check-rate ... --live)")
    if c.get("answered_wrong", 0) < mw:
        return (f"the audit is not informative: {c.get('answered_wrong', 0)} answered wrong commits on check items, "
                f"at least {mw} are needed (min_wrong)")
    if rep["bound"]["upper"] >= 1.0:
        return "the audit is not informative: the audit-corrected bound is 1 (vacuous)"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.typing_ui.accept_audit",
                                 description="Bound the share of wrong commits that users accept, from the check "
                                             "items of a typing-page feedback file. Local files only.")
    ap.add_argument("feedback", help="the feedback file (fidetype ui --save-feedback --check-rate)")
    ap.add_argument("--delta", type=float, default=DEFAULT_DELTA, help="1 - confidence (default 0.1)")
    ap.add_argument("--silent-as-accept", action="store_true",
                    help="read a commit that the user left alone as accepted (as the export option)")
    ap.add_argument("--min-wrong", type=int, default=DEFAULT_MIN_WRONG,
                    help=f"answered wrong check commits needed for an informative audit (default {DEFAULT_MIN_WRONG})")
    ap.add_argument("--out", help="write the report here (default: print)")
    a = ap.parse_args(argv)
    rep = accept_audit(a.feedback, delta=a.delta, silent_as_accept=a.silent_as_accept, min_wrong=a.min_wrong)
    text = json.dumps(rep, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    if rep["problem"]:
        sys.stderr.write(f"{rep['problem']}\n")
    sys.stderr.write(f"warning: {PROMPTED_WARNING}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
