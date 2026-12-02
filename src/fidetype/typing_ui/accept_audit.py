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

Gate (:func:`audit_summary`). An export that keeps accepts needs an **informative** audit: at least one answered
check item with a sure link (``has_audit_data``), at least ``min_wrong`` (default :data:`DEFAULT_MIN_WRONG`)
answered wrong commits on sure check items, and a corrected bound below 1. The bound is attached to the rows as a
label only; it does not weight or limit the accepts.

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

__all__ = ["AUDIT_SCHEMA", "PROMPTED_WARNING", "DEFAULT_MIN_WRONG", "audit_inputs", "miss_rate_on_accepts",
           "accept_audit", "audit_summary", "check_summary", "main"]

AUDIT_SCHEMA = "fidetype.typing-accept-audit/0.1"
DEFAULT_DELTA = 0.1
#: The minimum number of answered wrong commits on sure check items for an informative audit (the gate).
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
    (the check items used; module docstring) and ``counts``.
    """
    rows = export_calibration(source, audit=True, silent_as_accept=silent_as_accept)
    daily = [r for r in rows if not r.get("check_item")]
    checks = [r for r in rows if r.get("check_item")]
    truth: list[int] = []
    fb: list[int | None] = []
    unanswered = uncertain = hidden = answered = answered_wrong = 0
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
        if r.get("feedback_wrong") is None and not silent_as_accept:
            unanswered += 1
            continue
        answered += int(is_answer)
        answered_wrong += int(is_answer and int(r["truth_wrong"]) == 1)
        truth.append(int(r["truth_wrong"]))
        fb.append(r.get("feedback_wrong"))
    return {
        "feedback_wrong": [r.get("feedback_wrong") for r in daily],
        "audit_truth_wrong": truth,
        "audit_feedback_wrong": fb,
        "counts": {"decisions": len(daily), "check_items": len(checks),
                   "check_commits": sum(bool(r.get("committed")) for r in checks), "used": len(truth),
                   "answered": answered, "answered_wrong": answered_wrong, "unanswered": unanswered,
                   "uncertain_link": uncertain, "text_hidden": hidden},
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
    item with a sure link. ``informative``: the gate of :func:`audit_summary` passes (``problem`` says why not).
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
           "warning": PROMPTED_WARNING}
    rep["problem"] = _gate_problem(rep)
    rep["informative"] = rep["problem"] is None
    return rep


def _min_wrong(x: Any) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or x < 1:
        raise ValueError("min_wrong must be a whole number >= 1")
    return x


def _gate_problem(rep: Mapping[str, Any]) -> str | None:
    """Why an audit report is not informative enough for an export with accepts (module docstring, gate)."""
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


def audit_summary(report: Mapping[str, Any], *, min_wrong: int | None = None) -> dict[str, Any]:
    """The short form of an :func:`accept_audit` report that an export puts on each row.

    Raises :class:`~fidetype.typing_ui.feedback.AcceptAuditError` if it is not such a report, or if the audit is
    not informative (module docstring, gate). ``min_wrong``: None keeps the report's own value; a number replaces it.
    """
    if not isinstance(report, Mapping) or report.get("schema") != AUDIT_SCHEMA:
        raise AcceptAuditError("accept_audit must be True or a report of fidetype.typing_ui.accept_audit")
    try:
        rep = dict(report)
        rep["min_wrong"] = _min_wrong(rep.get("min_wrong", DEFAULT_MIN_WRONG) if min_wrong is None else min_wrong)
        b, m, c = rep["bound"], rep["miss"], rep["counts"]
        problem = _gate_problem(rep)
    except (KeyError, TypeError, ValueError) as e:
        raise AcceptAuditError(f"not a usable accept audit report ({type(e).__name__}: {e})") from None
    if problem:
        raise AcceptAuditError(problem)
    summ = {"schema": AUDIT_SCHEMA, "delta": rep["delta"], "min_wrong": rep["min_wrong"],
            "check_items_used": c["used"], "answered": c["answered"], "answered_wrong": c["answered_wrong"],
            "uncertain_link": c.get("uncertain_link", 0), "text_hidden": c.get("text_hidden", 0),
            "wrong_in_audit": m["wrong_in_audit"], "missed": m["missed"], "miss_upper": m["upper"],
            "n": b["n"], "k_feedback": b["k_feedback"], "feedback_upper": b["feedback_upper"], "upper": b["upper"],
            "vacuous": b["vacuous"], "use": "label only: the bound does not weight or limit the accepts",
            "warning": PROMPTED_WARNING}
    why = check_summary(summ)
    if why:
        raise AcceptAuditError(why)
    return summ


def check_summary(summary: Any) -> str | None:
    """Why an audit summary on an export row does not pass the gate, or None if it does.

    It checks the schema, the gate (answered wrong check commits >= ``min_wrong`` >= 1, bound below 1), and that
    the numbers agree: ``miss_upper`` = cp_upper(missed, wrong_in_audit, delta / 2), ``feedback_upper`` =
    cp_upper(k_feedback, n, delta / 2) and ``upper`` = min(1, feedback_upper / (1 - miss_upper)), exact up to 1e-9.
    """
    from fidetype.utils.binomial import cp_upper

    if not isinstance(summary, Mapping) or summary.get("schema") != AUDIT_SCHEMA:
        return "the accept audit on the row is not a summary of fidetype.typing_ui.accept_audit"
    try:
        d = float(summary["delta"])
        mw = _min_wrong(summary["min_wrong"])
        aw, wia, mis, n, k = (summary[x] for x in ("answered_wrong", "wrong_in_audit", "missed", "n", "k_feedback"))
        if not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (aw, wia, mis, n, k)) \
                or mis > wia or k > n or aw > wia or not 0.0 < d < 1.0:
            return "the accept audit on the row has bad counts"
        if aw < mw:
            return (f"the accept audit is not informative: {aw} answered wrong commits on check items, at least "
                    f"{mw} are needed (min_wrong)")
        mu, fu = cp_upper(mis, wia, d / 2.0), cp_upper(k, n, d / 2.0)
        up = 1.0 if mu >= 1.0 else min(1.0, fu / (1.0 - mu))
        if any(abs(float(summary[x]) - v) > 1e-9 for x, v in (("miss_upper", mu), ("feedback_upper", fu),
                                                               ("upper", up))):
            return "the accept audit on the row does not match its own counts"
    except (KeyError, TypeError, ValueError):
        return "the accept audit on the row is incomplete"
    if up >= 1.0 or summary.get("vacuous"):
        return "the accept audit is not informative: the audit-corrected bound is 1 (vacuous)"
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
