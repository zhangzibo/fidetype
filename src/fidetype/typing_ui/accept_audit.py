"""Accept audit: bound the share of wrong commits that users accept, from check items.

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

Which check items count. Without ``silent_as_accept``, a commit that the user left alone has no label, and the
bound counts it as wrong. Then only answered check items are used: P(says right | wrong) over all items is at most
the same rate over answered items, so the bound stays valid. With ``silent_as_accept``, a commit left alone counts
as right, so every committed check item is used (an unlabelled one counts as a miss if it is wrong).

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

from fidetype.typing_ui.feedback import AcceptAuditError, export_calibration

__all__ = ["AUDIT_SCHEMA", "PROMPTED_WARNING", "audit_inputs", "miss_rate_on_accepts", "accept_audit",
           "audit_summary", "main"]

AUDIT_SCHEMA = "fidetype.typing-accept-audit/0.1"
DEFAULT_DELTA = 0.1

#: The warning of every audit report.
PROMPTED_WARNING = (
    "check items are prompted copy-typing, not free daily use: people type differently when they copy a sentence, "
    "and they can compare the result with the sentence. The miss rate of daily accepts can be higher than the "
    "miss rate of check items, and then the audit-corrected bound is too low.")


def audit_inputs(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *,
                 silent_as_accept: bool = False) -> dict[str, Any]:
    """The inputs of :func:`fidetype.trust.label_sources.audit_corrected_bound` from a feedback file or its records.

    Returns ``feedback_wrong`` (every decision of free use), ``audit_truth_wrong`` and ``audit_feedback_wrong``
    (the check items used; module docstring) and ``counts``.
    """
    rows = export_calibration(source, audit=True, silent_as_accept=silent_as_accept)
    daily = [r for r in rows if not r.get("check_item")]
    checks = [r for r in rows if r.get("check_item")]
    used, unanswered, unusable = [], 0, 0
    for r in checks:
        if not r.get("committed") or r.get("truth_wrong") is None:
            unusable += int(bool(r.get("committed")))  # a commit whose text the log left out
            continue
        if r.get("feedback_wrong") is None and not silent_as_accept:
            unanswered += 1
            continue
        used.append(r)
    return {
        "feedback_wrong": [r.get("feedback_wrong") for r in daily],
        "audit_truth_wrong": [int(r["truth_wrong"]) for r in used],
        "audit_feedback_wrong": [r.get("feedback_wrong") for r in used],
        "counts": {"decisions": len(daily), "check_items": len(checks),
                   "check_commits": sum(bool(r.get("committed")) for r in checks), "used": len(used),
                   "unanswered": unanswered, "text_hidden": unusable},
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
                 silent_as_accept: bool = False) -> dict[str, Any]:
    """The accept audit of a feedback file (module docstring).

    ``miss`` = :func:`miss_rate_on_accepts` at ``delta / 2``; ``bound`` = the result of
    :func:`fidetype.trust.label_sources.audit_corrected_bound` at ``delta`` (``upper``: the audit-corrected bound
    of the wrong-commit rate of free use, ``vacuous`` if it is 1). ``has_audit_data`` is False if no check item
    can be used; then the bound is 1.
    """
    from fidetype.trust.label_sources import audit_corrected_bound

    if not 0.0 < delta < 1.0:
        raise ValueError("delta must be in (0, 1)")
    inp = audit_inputs(source, silent_as_accept=silent_as_accept)
    b = audit_corrected_bound(inp["feedback_wrong"], inp["audit_truth_wrong"], inp["audit_feedback_wrong"],
                              delta=delta)
    miss = miss_rate_on_accepts(inp["audit_truth_wrong"], inp["audit_feedback_wrong"], delta=delta / 2.0)
    return {"schema": AUDIT_SCHEMA, "delta": delta, "silent_as_accept": bool(silent_as_accept),
            "counts": inp["counts"], "has_audit_data": inp["counts"]["used"] > 0, "miss": miss, "bound": b,
            "warning": PROMPTED_WARNING}


def audit_summary(report: Mapping[str, Any]) -> dict[str, Any]:
    """The short form of an :func:`accept_audit` report that an export puts on each row.

    Raises :class:`~fidetype.typing_ui.feedback.AcceptAuditError` if it is not such a report, or if it has no audit
    data (no check item that the user answered).
    """
    if not isinstance(report, Mapping) or report.get("schema") != AUDIT_SCHEMA:
        raise AcceptAuditError("accept_audit must be True or a report of fidetype.typing_ui.accept_audit")
    if not report.get("has_audit_data"):
        raise AcceptAuditError("no audit data: the feedback file has no check item that the user answered "
                               "(turn on check items: fidetype ui --check-rate)")
    b, m = report["bound"], report["miss"]
    return {"schema": AUDIT_SCHEMA, "delta": report["delta"], "check_items_used": report["counts"]["used"],
            "wrong_in_audit": m["wrong_in_audit"], "missed": m["missed"], "miss_upper": m["upper"],
            "n": b["n"], "k_feedback": b["k_feedback"], "feedback_upper": b["feedback_upper"], "upper": b["upper"],
            "vacuous": b["vacuous"], "warning": PROMPTED_WARNING}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.typing_ui.accept_audit",
                                 description="Bound the share of wrong commits that users accept, from the check "
                                             "items of a typing-page feedback file. Local files only.")
    ap.add_argument("feedback", help="the feedback file (fidetype ui --save-feedback --check-rate)")
    ap.add_argument("--delta", type=float, default=DEFAULT_DELTA, help="1 - confidence (default 0.1)")
    ap.add_argument("--silent-as-accept", action="store_true",
                    help="read a commit that the user left alone as accepted (as the export option)")
    ap.add_argument("--out", help="write the report here (default: print)")
    a = ap.parse_args(argv)
    rep = accept_audit(a.feedback, delta=a.delta, silent_as_accept=a.silent_as_accept)
    text = json.dumps(rep, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    if not rep["has_audit_data"]:
        sys.stderr.write("no audit data: no check item that the user answered\n")
    sys.stderr.write(f"warning: {PROMPTED_WARNING}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
