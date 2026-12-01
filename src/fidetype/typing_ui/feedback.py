"""Labelled feedback from the typing page: opt-in capture and export (local files only).

The typing page (``fidetype ui``) lets the user accept, correct, delete and
undo each decision of the trust guard. With ``fidetype ui --save-feedback
FILE`` the page also writes each decision and each user action to ``FILE``
as one JSON line. A later recalibration or self-teaching step can use the
file as labelled data. Without the option, nothing is written.

**Privacy.** A feedback file holds the user's text (what the guard showed and
what the user typed). Capture is off by default. The file is written only on
this computer, with one append per record. This module has no network code,
and the page server has no route that reads the file. Nothing is sent.

Records (schema :data:`RECORD_SCHEMA`)
--------------------------------------

The file is append only. Each decision gets one record when it arrives
(``rev`` 0, ``action`` ``"none"``) and one more record for each user action
(``rev`` 1, 2, ...). The record with the highest ``rev`` of a decision is its
current label. So an undo writes a record whose label is empty: the label is
removed, and no earlier line is changed.

``decision``
    The guard's decision: ``kind`` (``full``, ``prefix``, ``offer``,
    ``abstain``), ``action`` (``COMMIT``, ``OFFER``, ...), ``session``,
    ``seq``, ``utterance``, ``t``, ``config_id``, ``p_top1``, the word counts
    of a prefix commit, ``input`` (the decision's input reference) and
    ``text_hidden`` (the decision log left out the text).
``shown``
    What the page showed: ``committed`` (the committed text), ``choices``
    (offer choices) and ``guesses`` (the decoder's uncommitted guesses just
    before the decision).
``action``
    ``none``, ``accepted``, ``corrected``, ``deleted``, ``undone``,
    ``chose_offer`` (with ``choice``) or ``typed_myself``.
``label``
    ``truth`` (the true text, or None if unknown), ``wrong`` (1 = a wrong
    commit, 0 = no commit or a right commit, None = unknown), ``answer`` (the
    feedback answer in the vocabulary of :mod:`fidetype.trust.label_sources`),
    ``source`` (a label source of that module, or None), ``channel`` (how
    the user gave the label) and ``reliability`` (``high``, ``medium``,
    ``low``, ``none``).

Label mapping (:data:`LABEL_MAP`): a correction or a text that the user
typed is the true text (``high``, close to prompted truth). A choice from an
offer is the true text among the choices that the guard picked (``medium``).
An accept says only that the user did not see an error (``low``: users miss
errors). A delete marks a commit as wrong but gives no true text.

A prefix commit is wrong if its words are not the first words of the true
text. A full commit is wrong if its text differs from the true text (runs of
spaces joined, ends stripped; as :func:`fidetype.trust.label_sources.labels_from_truth`).

Export
------

:func:`export_calibration` turns a feedback file into rows of a labelled
calibration set (schema :data:`CALIBRATION_SCHEMA`). Each row has the
decoder output that the page saw (an n-best list of texts), the true text
or None, and the label source. :func:`calibrate_args` gives the
``inputs`` and ``texts`` of :func:`fidetype.trust.calibrate`;
:func:`feedback_labels` gives the ``committed`` and ``wrong`` lists of
:mod:`fidetype.trust.label_sources`. Rows also carry the keys
``committed``, ``truth_wrong`` and ``feedback_wrong``, so the JSON Lines
output is a valid input of ``python -m fidetype.trust.label_sources compare``.

Command line: ``python -m fidetype.typing_ui.feedback --help``. Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

__all__ = [
    "RECORD_SCHEMA", "CALIBRATION_SCHEMA", "ACTIONS", "LABEL_MAP", "RELIABILITY", "NTS_OUTCOME",
    "FeedbackWriter", "label_for", "read_records", "current_records", "export_calibration",
    "calibrate_args", "feedback_labels", "main",
]

RECORD_SCHEMA = "fidetype.typing-feedback/0.1"
CALIBRATION_SCHEMA = "fidetype.typing-calibration/0.1"

#: User actions in a record.
ACTIONS = ("none", "accepted", "corrected", "deleted", "undone", "chose_offer", "typed_myself")
#: Reliability levels, most reliable first.
RELIABILITY = ("high", "medium", "low", "none")

#: Label source names of :mod:`fidetype.trust.label_sources` (``LABEL_SOURCES``). Copied here so this module does
#: not import the trust package (the page must start fast); a test checks that the names stay equal.
USER_FEEDBACK = "user-feedback"

#: action -> (answer in the label_sources vocabulary, channel, reliability). ``label_for`` adds the true text.
LABEL_MAP: dict[str, tuple[str | None, str, str]] = {
    "none": (None, "no-action", "none"),
    "accepted": ("accept", "explicit-accept", "low"),
    "corrected": ("correction", "correction", "high"),
    "typed_myself": ("correction", "typed-myself", "high"),
    "chose_offer": ("accept", "offer-choice", "medium"),
    "deleted": ("delete", "delete", "high"),
    "undone": (None, "undone", "none"),
}

#: The nearest ``intent_feedback`` outcome of NTS (7.3.4), for a future text feedback event. NTS has no text
#: feedback event yet, so the page emits no NTS event (docs/typing-ui.md, "Feedback file").
NTS_OUTCOME = {"accepted": "correct", "corrected": "wrong", "deleted": "wrong", "undone": "undone",
               "chose_offer": "selected", "typed_myself": None, "none": None}


def _norm(s: str | None) -> str:
    return " ".join((s or "").split())


def _commit_wrong(kind: str, committed: str | None, truth: str) -> int | None:
    """1 if the commit is wrong against ``truth``, 0 if right, None if the committed text is unknown."""
    if committed is None:
        return None
    c, t = _norm(committed), _norm(truth)
    if kind == "prefix":
        cw = c.split()
        return int(t.split()[: len(cw)] != cw)
    return int(c != t)


def action_name(op: str, kind: str) -> str:
    """The record action of a page operation (``accept``, ``correct``, ``delete``, ``restore``) on an entry kind."""
    if op == "accept":
        return "chose_offer" if kind == "offer" else "accepted"
    if op == "correct":
        return "corrected" if kind in ("full", "prefix") else "typed_myself"
    if op == "delete":
        return "deleted"
    if op == "restore":
        return "undone"
    raise ValueError(f"unknown operation {op!r}")


def label_for(kind: str, action: str, *, committed: str | None = None, choices: Sequence[str] = (),
              text: str | None = None, choice: int | None = None) -> dict[str, Any]:
    """The label of one decision after one user action (module docstring, label mapping).

    ``kind``: entry kind; ``committed``: the committed text (None if hidden); ``text``: the user's text of a
    correction; ``choice``: the chosen offer choice.
    """
    if action not in LABEL_MAP:
        raise ValueError(f"unknown action {action!r}")
    answer, channel, rel = LABEL_MAP[action]
    is_commit = kind in ("full", "prefix")
    truth: str | None = None
    wrong: int | None = None
    if action == "accepted":
        truth = _norm(committed) if committed is not None else None
        wrong = 0 if is_commit else None
    elif action in ("corrected", "typed_myself"):
        truth = _norm(text)
        wrong = _commit_wrong(kind, committed, truth) if is_commit else 0
    elif action == "chose_offer":
        truth = _norm(choices[choice]) if choice is not None and 0 <= choice < len(choices) else None
        wrong = 0
    elif action == "deleted":
        wrong = 1 if is_commit else 0
        if not is_commit:
            answer, rel = None, "none"  # dismissing an offer or an abstention says nothing about a commit
    if action in ("none", "undone"):
        return {"truth": None, "wrong": None if is_commit else 0, "answer": None, "source": None,
                "channel": channel, "reliability": "none"}
    return {"truth": truth, "wrong": wrong, "answer": answer, "source": USER_FEEDBACK if answer else None,
            "channel": channel, "reliability": rel}


class FeedbackWriter:
    """Append feedback records to a local JSON Lines file (opt-in; module docstring).

    Each record is one ``os.write`` of one full line to a file opened with ``O_APPEND``, then ``fsync``: a crash
    leaves at most one incomplete last line, which :func:`read_records` skips. A new file gets mode 0600 where
    the system supports it. The writer is thread safe.
    """

    def __init__(self, path: str | os.PathLike[str], *, fsync: bool = True) -> None:
        self.path = Path(path)
        self.fsync = bool(fsync)
        self.page_session = secrets.token_hex(6)
        self.written = 0
        self._lock = threading.Lock()
        self._rev: dict[int, int] = {}
        self._dec: dict[int, dict[str, Any]] = {}
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0)
        self._fd = os.open(self.path, flags, 0o600)

    def close(self) -> None:
        with self._lock:
            if self._fd is not None:
                os.close(self._fd)
                self._fd = None

    def _append(self, rec: Mapping[str, Any]) -> None:
        line = (json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        with self._lock:
            if self._fd is None:
                raise ValueError("the feedback file is closed")
            os.write(self._fd, line)
            if self.fsync:
                os.fsync(self._fd)
            self.written += 1

    def _record(self, entry_id: int, action: str, label: Mapping[str, Any], *, choice: int | None,
                final_text: str) -> dict[str, Any]:
        d = self._dec[entry_id]
        rev = self._rev.get(entry_id, -1) + 1
        self._rev[entry_id] = rev
        return {"schema": RECORD_SCHEMA, "page_session": self.page_session, "entry": entry_id, "rev": rev,
                "t": round(time.time(), 3), "decision": d["decision"], "shown": d["shown"], "action": action,
                "choice": choice, "final_text": final_text, "label": dict(label)}

    def on_decision(self, entry: Any, event: Mapping[str, Any], guesses: Sequence[str] = ()) -> None:
        """Write the rev-0 record of a new page entry (:class:`~fidetype.typing_ui.session.Entry`)."""
        inp = event.get("input")
        t = event.get("t")
        decision = {"kind": entry.kind, "action": entry.action, "session": event.get("session"),
                    "seq": event.get("seq"), "utterance": event.get("utterance"),
                    "t": t if isinstance(t, (int, float)) and not isinstance(t, bool) else None,
                    "received": round(entry.t, 3), "config_id": entry.config_id, "p_top1": entry.p_top1,
                    "n_words_committed": entry.n_words_committed, "n_words_top1": entry.n_words_top1,
                    "text_hidden": entry.text_hidden, "input": dict(inp) if isinstance(inp, Mapping) else None}
        shown = {"committed": entry.committed, "choices": list(entry.choices), "guesses": list(guesses)}
        self._dec[entry.id] = {"decision": decision, "shown": shown}
        self._append(self._record(entry.id, "none", label_for(entry.kind, "none"), choice=None,
                                  final_text=entry.text))

    def on_action(self, entry: Any, op: str, text: str | None = None, choice: int | None = None) -> None:
        """Write the record of one user action on ``entry`` (after the session applied it)."""
        if entry.id not in self._dec:
            return  # the entry came before the writer (not possible with fidetype ui)
        action = action_name(op, entry.kind)
        lab = label_for(entry.kind, action, committed=entry.committed, choices=entry.choices,
                        text=entry.text if action in ("corrected", "typed_myself") else text,
                        choice=entry.choice if action == "chose_offer" else None)
        self._append(self._record(entry.id, action, lab, choice=entry.choice if action == "chose_offer" else None,
                                  final_text=entry.text))


# ---------------------------------------------------------------------------
# reading and export
# ---------------------------------------------------------------------------


def read_records(path: str | os.PathLike[str]) -> Iterator[dict[str, Any]]:
    """The records of a feedback file, in file order. Skips blank lines, a broken line and other schemas."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue  # an incomplete last line after a crash
            if isinstance(d, dict) and d.get("schema") == RECORD_SCHEMA:
                yield d


def current_records(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The current record of each decision (highest ``rev``), in the order the decisions arrived."""
    best: dict[tuple[str, int], dict[str, Any]] = {}
    order: list[tuple[str, int]] = []
    for r in records:
        k = (str(r.get("page_session")), int(r.get("entry", -1)))
        if k not in best:
            order.append(k)
            best[k] = dict(r)
        elif int(r.get("rev", 0)) >= int(best[k].get("rev", 0)):
            best[k] = dict(r)
    return [best[k] for k in order]


def _nbest(shown: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for s in [shown.get("committed"), *(shown.get("choices") or []), *(shown.get("guesses") or [])]:
        if isinstance(s, str) and s.strip() and _norm(s) not in out:
            out.append(_norm(s))
    return out


def export_calibration(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *,
                       min_reliability: str = "low", include_unknown: bool = False,
                       silent_as_accept: bool = False) -> list[dict[str, Any]]:
    """Rows of a labelled calibration set from a feedback file or its records (module docstring).

    ``min_reliability``: drop labels below this level (``high``, ``medium``, ``low``). ``include_unknown``: keep
    decisions without a true text (``text`` None). ``silent_as_accept``: read a commit that the user left alone as
    accepted (``channel`` ``silent``, reliability ``low``); label_sources calls this a silent label.
    """
    if min_reliability not in RELIABILITY[:3]:
        raise ValueError("min_reliability must be high, medium or low")
    cut = RELIABILITY.index(min_reliability)
    recs = read_records(source) if isinstance(source, (str, os.PathLike)) else source
    rows: list[dict[str, Any]] = []
    for r in current_records(recs):
        dec, shown, lab = r.get("decision") or {}, r.get("shown") or {}, dict(r.get("label") or {})
        kind = dec.get("kind")
        committed = kind in ("full", "prefix")
        if silent_as_accept and r.get("action") == "none" and committed and shown.get("committed") is not None:
            lab = label_for(kind, "accepted", committed=shown.get("committed"))
            lab.update(channel="silent", answer="silent")
        rel = lab.get("reliability", "none")
        known = rel in RELIABILITY and RELIABILITY.index(rel) <= cut
        if not known:
            lab = {"truth": None, "wrong": None if committed else 0, "answer": None, "source": None,
                   "channel": lab.get("channel", "no-action"), "reliability": "none"}
        if lab.get("truth") is None and not include_unknown:
            continue
        rows.append({
            "schema": CALIBRATION_SCHEMA, "id": f"{r.get('page_session')}#{r.get('entry')}",
            "decoder_output": _nbest(shown), "p_top1": dec.get("p_top1"), "text": lab.get("truth"),
            "committed": committed, "committed_text": shown.get("committed"), "kind": kind,
            "truth_wrong": None, "feedback_wrong": lab.get("wrong"),
            "label_source": lab.get("source"), "answer": lab.get("answer"), "channel": lab.get("channel"),
            "reliability": lab.get("reliability"), "action": r.get("action"),
            "ref": {k: dec.get(k) for k in ("session", "seq", "utterance", "t", "config_id", "input")},
        })
    return rows


def calibrate_args(rows: Iterable[Mapping[str, Any]],
                   lookup: Callable[[Mapping[str, Any]], Any] | None = None) -> tuple[list[Any], list[str]]:
    """``(inputs, texts)`` for :func:`fidetype.trust.calibrate` from export rows with a true text.

    ``lookup(row)`` returns the decoder's own output for a row (a ``(T, V)`` matrix or a scored n-best list),
    found by ``row["ref"]`` (session, utterance, seq, input). Without it, the input is the n-best list that the
    page saw (texts only, no scores): enough to run the code, not enough for a useful guard (docs/typing-ui.md).
    Rows whose ``lookup`` returns None, or without decoder output, are skipped.
    """
    inputs: list[Any] = []
    texts: list[str] = []
    for r in rows:
        if r.get("text") is None:
            continue
        x = lookup(r) if lookup is not None else (list(r.get("decoder_output") or []) or None)
        if x is None:
            continue
        inputs.append(x)
        texts.append(str(r["text"]))
    return inputs, texts


def feedback_labels(rows: Iterable[Mapping[str, Any]]) -> tuple[list[bool], list[int | None]]:
    """``(committed, wrong)`` for :func:`fidetype.trust.label_sources.wrong_commit_bound` and its friends."""
    c: list[bool] = []
    w: list[int | None] = []
    for r in rows:
        c.append(bool(r.get("committed")))
        w.append(r.get("feedback_wrong"))
    return c, w


def summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Counts of an export: rows, true texts, wrong commits, by channel and reliability."""
    by_ch: dict[str, int] = {}
    by_rel: dict[str, int] = {}
    for r in rows:
        by_ch[str(r.get("channel"))] = by_ch.get(str(r.get("channel")), 0) + 1
        by_rel[str(r.get("reliability"))] = by_rel.get(str(r.get("reliability")), 0) + 1
    return {"rows": len(rows), "with_text": sum(r.get("text") is not None for r in rows),
            "commits": sum(bool(r.get("committed")) for r in rows),
            "wrong_commits": sum(r.get("feedback_wrong") == 1 for r in rows),
            "by_channel": by_ch, "by_reliability": by_rel}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.typing_ui.feedback",
                                 description="Turn a typing-page feedback file (fidetype ui --save-feedback) into "
                                             "a labelled calibration set. Local files only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("export", help="write the calibration rows as JSON Lines")
    p.add_argument("feedback", help="the feedback file")
    p.add_argument("--out", help="output JSON Lines file (default: print)")
    p.add_argument("--min-reliability", default="low", choices=RELIABILITY[:3])
    p.add_argument("--include-unknown", action="store_true", help="keep decisions without a true text")
    p.add_argument("--silent-as-accept", action="store_true",
                   help="read a commit that the user left alone as accepted (low reliability)")
    p = sub.add_parser("summary", help="print counts of the export")
    p.add_argument("feedback")
    p.add_argument("--include-unknown", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "export":
        rows = export_calibration(a.feedback, min_reliability=a.min_reliability,
                                  include_unknown=a.include_unknown, silent_as_accept=a.silent_as_accept)
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            sys.stderr.write(f"{len(rows)} rows -> {a.out}\n")
        else:
            sys.stdout.write(text)
    else:
        rows = export_calibration(a.feedback, include_unknown=a.include_unknown)
        sys.stdout.write(json.dumps(summary(rows), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
