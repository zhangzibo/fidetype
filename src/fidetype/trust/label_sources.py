"""The wrong-commit bound under two label sources (P5-48).

The bound of the trust guard is only as good as the labels that say which commit was wrong. Two label sources
are common:

``prompted-truth``
    The committed text is compared with the prompt text (copy task, benchmark, calibration session).
``user-feedback``
    The user corrects, undoes or rejects a commit. A wrong commit that the user does not notice counts as right
    (a silent error). A right commit that the user rejects by mistake counts as wrong.

This module computes the bound under each source, their difference, and an **audit-corrected** feedback bound
that stays valid when the feedback misses wrong commits. Pre-registration:
``experiments/2026-11-30-p5-48-label-sources/plan.md``. Docs: ``docs/trust-guarantee.md`` (label sources).

Definitions (as the guarantee sheet): wrong-commit rate = wrong commits / **all** items. Bound = one-sided
Clopper-Pearson upper bound at confidence ``1 - delta`` (:func:`fidetype.utils.binomial.cp_upper`).

Audit-corrected bound. Let ``m`` = P(feedback says right | the commit is wrong). Then
P(wrong) <= P(feedback says wrong) / (1 - m): P(feedback wrong and truly wrong) = P(truly wrong) (1 - m), and a
false rejection only adds to P(feedback says wrong). An audit subset with prompted truth gives
``m_upper = cp_upper(missed, wrong_in_audit, delta / 2)``; the bound is
``min(1, cp_upper(k_feedback, n, delta / 2) / (1 - m_upper))``. By the union bound it holds with probability
>= 1 - delta if the audit items are a random part of the items. With no wrong commit in the audit it is 1.

This module is **not** imported by :mod:`fidetype.trust` (import it as ``fidetype.trust.label_sources``).
Command line: ``python -m fidetype.trust.label_sources --help``. Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from fidetype.utils.binomial import clopper_pearson, cp_upper

__all__ = [
    "LABEL_SOURCES", "LabelSource", "PROMPTED_TRUTH", "USER_FEEDBACK", "BENCHMARK_DEFAULT",
    "labels_from_truth", "labels_from_feedback", "wrong_commit_bound", "compare_label_sources",
    "miss_rate_upper", "audit_corrected_bound", "label_source_of", "with_label_source",
]

REPORT_SCHEMA = "fidetype.trust.label-sources/0.1"
DEFAULT_DELTA = 0.1

#: Feedback answers that mark a commit as wrong / right.
REJECT_ANSWERS = frozenset({"reject", "correction", "corrected", "undo", "delete", "wrong"})
ACCEPT_ANSWERS = frozenset({"accept", "kept", "keep", "right", "silent"})


@dataclass(frozen=True)
class LabelSource:
    """One label source: a short ``name`` and a one-sentence ``description``."""

    name: str
    description: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "description": self.description}


PROMPTED_TRUTH = LabelSource("prompted-truth", "the committed text is compared with the prompt text the user "
                                               "was asked to type")
USER_FEEDBACK = LabelSource("user-feedback", "the user's answer to each commit (accept, or correct / undo / "
                                             "reject); silent errors count as right")
#: The label source of every hallucination-benchmark card: the truth of the held-out trial.
BENCHMARK_DEFAULT = LabelSource("prompted-truth", "the committed text is compared with the recorded sentence of "
                                                  "the held-out trial (the prompt of the dataset)")
LABEL_SOURCES = {s.name: s for s in (PROMPTED_TRUTH, USER_FEEDBACK,
                                     LabelSource("expert", "a checker who did not see the system output labels "
                                                           "each commit"),
                                     LabelSource("segment-label", "the segment is non-target behaviour, so every "
                                                                  "commit is unintended"))}


def _norm(s: str | None) -> str:
    return " ".join((s or "").split())


def labels_from_truth(committed: Sequence[bool], texts: Sequence[str | None], truths: Sequence[str]) -> list[int]:
    """Wrong flags under ``prompted-truth``: 1 for a commit whose text differs from the truth, else 0.

    Text comparison as the guard (runs of spaces joined, ends stripped; nothing else).
    """
    if not len(committed) == len(texts) == len(truths):
        raise ValueError("committed, texts and truths differ in length")
    return [int(bool(c) and _norm(t) != _norm(u)) for c, t, u in zip(committed, texts, truths)]


def labels_from_feedback(committed: Sequence[bool], feedback: Sequence[Any]) -> list[int | None]:
    """Wrong flags under ``user-feedback``: 1 for a rejected commit, 0 for an accepted commit or no commit,
    None for a commit without feedback.

    A feedback item is a string (``"accept"``, ``"kept"``, ``"silent"`` / ``"reject"``, ``"correction"``,
    ``"undo"``, ...), a bool (True = the user marked it wrong), a number (observed loss: > 0 = wrong) or None.
    """
    if len(committed) != len(feedback):
        raise ValueError("committed and feedback differ in length")
    out: list[int | None] = []
    for c, f in zip(committed, feedback):
        if not c:
            out.append(0)
        elif f is None:
            out.append(None)
        elif isinstance(f, bool):
            out.append(int(f))
        elif isinstance(f, (int, float)):
            if isinstance(f, float) and math.isnan(f):
                out.append(None)
            else:
                out.append(int(f > 0))
        else:
            s = str(f).strip().lower()
            if s in REJECT_ANSWERS:
                out.append(1)
            elif s in ACCEPT_ANSWERS:
                out.append(0)
            else:
                raise ValueError(f"unknown feedback answer {f!r}")
    return out


def wrong_commit_bound(wrong: Sequence[int | None], *, delta: float = DEFAULT_DELTA,
                       source: LabelSource | str | None = None) -> dict:
    """The wrong-commit bound of one label source over ``n = len(wrong)`` items.

    ``wrong[i]``: 1 (wrong commit), 0 (no commit or right commit) or None (a commit without a label: counted as
    wrong, so the bound stays conservative). Returns ``k``, ``n``, ``missing``, ``rate``, ``upper``
    (one-sided at ``1 - delta``) and ``cp95`` (two-sided 95 %).
    """
    if not 0.0 < delta < 1.0:
        raise ValueError("delta must be in (0, 1)")
    n = len(wrong)
    miss = sum(1 for w in wrong if w is None)
    k = sum(1 for w in wrong if w is None or int(w) == 1)
    src = LABEL_SOURCES.get(source, LabelSource(str(source), "")) if isinstance(source, str) else source
    return {"label_source": src.to_dict() if src is not None else None, "n": n, "k": k, "missing": miss,
            "rate": (k / n) if n else None, "upper": cp_upper(k, n, delta), "delta": delta,
            "cp95": clopper_pearson(k, n)}


def compare_label_sources(wrong_a: Sequence[int | None], wrong_b: Sequence[int | None], *,
                          committed: Sequence[bool] | None = None, delta: float = DEFAULT_DELTA,
                          source_a: LabelSource | str = PROMPTED_TRUTH,
                          source_b: LabelSource | str = USER_FEEDBACK) -> dict:
    """The bound under two label sources on the same items, and their difference (B minus A).

    ``table`` counts the commits (all items if ``committed`` is None): wrong under both, only under A, only under
    B, under neither; a missing label counts as wrong (as in the bound). ``exact_test_p`` is a two-sided exact
    sign test on the items where the sources disagree.
    """
    if len(wrong_a) != len(wrong_b):
        raise ValueError("the two label lists differ in length")
    if committed is not None and len(committed) != len(wrong_a):
        raise ValueError("committed differs in length")
    a = wrong_commit_bound(wrong_a, delta=delta, source=source_a)
    b = wrong_commit_bound(wrong_b, delta=delta, source=source_b)
    both = a_only = b_only = neither = 0
    for i, (x, y) in enumerate(zip(wrong_a, wrong_b)):
        if committed is not None and not committed[i]:
            continue
        xa, yb = (x is None or int(x) == 1), (y is None or int(y) == 1)
        if xa and yb:
            both += 1
        elif xa:
            a_only += 1
        elif yb:
            b_only += 1
        else:
            neither += 1
    d = a_only + b_only
    if d == 0:
        p = 1.0
    else:
        lo = min(a_only, b_only)
        tail = sum(math.comb(d, i) for i in range(0, lo + 1)) / 2.0 ** d
        p = min(1.0, 2.0 * tail)
    return {"schema": REPORT_SCHEMA, "delta": delta, "a": a, "b": b,
            "difference": {"rate": (b["rate"] - a["rate"]) if a["n"] else None, "upper": b["upper"] - a["upper"]},
            "table": {"both": both, "a_only": a_only, "b_only": b_only, "neither": neither,
                      "counted": "commits" if committed is not None else "items"},
            "agreement": ((both + neither) / (both + neither + d)) if (both + neither + d) else None,
            "exact_test_p": p}


def miss_rate_upper(truth_wrong: Sequence[int], feedback_wrong: Sequence[int | None], *, delta: float) -> dict:
    """Upper bound of the miss rate ``m`` = P(feedback says right | truly wrong) on an audit set.

    ``truth_wrong`` / ``feedback_wrong``: the labels of the audit items under prompted truth and under feedback.
    A missing feedback label on a truly wrong commit counts as a miss (conservative).
    """
    if len(truth_wrong) != len(feedback_wrong):
        raise ValueError("audit labels differ in length")
    w = [f for t, f in zip(truth_wrong, feedback_wrong) if int(t) == 1]
    missed = sum(1 for f in w if f is None or int(f) == 0)
    return {"wrong_in_audit": len(w), "missed": missed, "upper": cp_upper(missed, len(w), delta), "delta": delta}


def audit_corrected_bound(feedback_wrong: Sequence[int | None], audit_truth_wrong: Sequence[int],
                          audit_feedback_wrong: Sequence[int | None], *, delta: float = DEFAULT_DELTA) -> dict:
    """The audit-corrected feedback bound (module docstring): valid at ``1 - delta`` when feedback misses errors.

    ``feedback_wrong``: feedback labels of all ``n`` items. The audit: prompted-truth and feedback labels of a
    random subset of the items (it can overlap the ``n`` items). Each part uses ``delta / 2``.
    """
    fb = wrong_commit_bound(feedback_wrong, delta=delta / 2.0, source=USER_FEEDBACK)
    m = miss_rate_upper(audit_truth_wrong, audit_feedback_wrong, delta=delta / 2.0)
    up = 1.0 if m["upper"] >= 1.0 else min(1.0, fb["upper"] / (1.0 - m["upper"]))
    return {"label_source": {"name": "user-feedback+audit",
                             "description": "user feedback, corrected by a prompted-truth audit of the miss rate"},
            "n": fb["n"], "k_feedback": fb["k"], "feedback_upper": fb["upper"], "miss": m, "upper": up,
            "vacuous": up >= 1.0, "delta": delta}


# ---------------------------------------------------------------------------
# label source on score cards
# ---------------------------------------------------------------------------


def label_source_of(card: Mapping) -> dict:
    """The label source a card states, or the benchmark default (prompted truth) with ``stated = False``."""
    ls = card.get("label_source")
    if isinstance(ls, Mapping) and ls.get("name"):
        return {**dict(ls), "stated": True}
    return {**BENCHMARK_DEFAULT.to_dict(), "stated": False}


def with_label_source(card: Mapping, source: LabelSource | str | Mapping = BENCHMARK_DEFAULT) -> dict:
    """A copy of ``card`` with a ``label_source`` field. No other key changes (a publisher field)."""
    if isinstance(source, str):
        if source not in LABEL_SOURCES:
            raise ValueError(f"unknown label source {source!r} (known: {', '.join(LABEL_SOURCES)})")
        src = LABEL_SOURCES[source].to_dict()
    elif isinstance(source, LabelSource):
        src = source.to_dict()
    else:
        src = {"name": str(source["name"]), "description": str(source.get("description", ""))}
    return {**dict(card), "label_source": src}


# ---------------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------------


def _read_labels(path: str) -> tuple[list[bool], list[int | None], list[int | None]]:
    """JSONL rows ``{"committed": bool, "truth_wrong": 0/1/null, "feedback_wrong": 0/1/null}``."""
    c, a, b = [], [], []
    for s in Path(path).read_text(encoding="utf-8").splitlines():
        if not s.strip():
            continue
        d = json.loads(s)
        c.append(bool(d["committed"]))
        a.append(d.get("truth_wrong"))
        b.append(d.get("feedback_wrong"))
    return c, a, b


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.trust.label_sources",
                                 description="The wrong-commit bound under two label sources.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("compare", help="bounds under prompted truth and user feedback from a labels JSONL file")
    p.add_argument("labels", help='JSONL: {"committed": bool, "truth_wrong": 0/1/null, "feedback_wrong": 0/1/null}')
    p.add_argument("--delta", type=float, default=DEFAULT_DELTA)
    p.add_argument("--out", default=None)
    p = sub.add_parser("stamp", help="add a label_source field to a score card (no other change)")
    p.add_argument("card")
    p.add_argument("--source", default=BENCHMARK_DEFAULT.name, choices=sorted(LABEL_SOURCES))
    p.add_argument("--out", default=None, help="default: print")
    a = ap.parse_args(argv)
    if a.cmd == "compare":
        c, ta, fb = _read_labels(a.labels)
        rep = compare_label_sources(ta, fb, committed=c, delta=a.delta)
        text = json.dumps(rep, indent=1)
    else:
        card = json.loads(Path(a.card).read_text(encoding="utf-8"))
        src = BENCHMARK_DEFAULT if a.source == BENCHMARK_DEFAULT.name else LABEL_SOURCES[a.source]
        text = json.dumps(with_label_source(card, src), indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
