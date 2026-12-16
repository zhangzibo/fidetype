"""Labelled feedback from the typing page: opt-in capture and export (local files only).

The typing page (``fidetype ui``) lets the user accept, correct, delete and
undo each decision of the trust guard. With ``fidetype ui --save-feedback
FILE`` the page also writes each decision and each user action to ``FILE``
as one JSON line by default. A .ftfeedback store supports authenticated
encryption and retention. A later recalibration or self-teaching step can use the
file as labelled data. Without the option, nothing is written.

**Privacy.** A feedback file holds the user's text (what the guard showed and
what the user typed). Capture is off by default. The file is written only on
this computer, with one append per record. This module has no network code,
and the page server has no route that reads the file. Nothing is sent by
Fidetype; a file in a cloud-synced folder (OneDrive, Dropbox, ...) is uploaded
by that sync tool. Mode 0600 applies only on POSIX systems; on Windows the
file gets the access rights of its folder.

Records (schema :data:`RECORD_SCHEMA`)
--------------------------------------

The JSON Lines file is append only. Each decision gets one record when it arrives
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
``check``
    Only for a check item (the page asked the user to copy-type a sentence; docs/typing-ui.md, "Check items"):
    ``id``, ``prompt``, ``truth`` (the prompt, spaces joined), ``source`` (``prompted-truth``),
    ``truth_wrong`` (1 = the commit differs from the prompt, 0 = right or no commit, None = text hidden),
    ``link`` (``sure``, or ``uncertain``: the decision may not be the answer to the prompt; session link rule)
    and ``lead_s`` (segment start - prompt time in seconds, or None).
    Every record of the decision carries it. ``label`` stays the user's own feedback, so a check item has a
    label under both sources.

Label mapping (:data:`LABEL_MAP`): a correction or a text that the user
typed is the true text (``high``, close to prompted truth). The default export
keeps a chosen offer at ``medium`` because the user selected a candidate.
The decoder limits the choices. If the intended text is missing or the user
overlooks a difference, the chosen text may be a near match. Calibration
then treats a decoder error as truth. Use ``min_reliability="high"`` to keep
corrections, user-typed text and prompted truth without offer-choice labels.
An accept says only that the user did not see an error (``low``: users miss
errors). A delete marks a commit as wrong but gives no true text.

For an accepted commit, the true text equals the guard's own committed text
by construction. A recalibration on accepted commits therefore makes the
guard more permissive. So accepts **never** go to a guard calibration (decision D-19):
:func:`export_calibration` refuses ``min_reliability="low"`` (accepts kept for calibration), and
:func:`calibrate_args` and the feedback join refuse accept rows (:func:`accept_rows_problem`). An accept audit
(:mod:`fidetype.typing_ui.accept_audit`) is a measurement only: it bounds the share of wrong commits that users
accept, and it does not unlock accepts. The only exception is ``unaudited_accepts=True``, a Python-only switch
for tests and research: each row records it. The command line, the typing page and the app cannot set it.

**Selection bias.** The user acts mostly on wrong decisions. Right full
commits often get no action, and an export without ``include_unknown`` drops
them. So the exported rows are not a random sample of the decisions
(:data:`SELECTION_WARNING`). For an audit, export every decision
(``audit=True``): commits without a label stay in, with ``wrong`` None.

A prefix commit is wrong if its words are not the first words of the true
text. A full commit is wrong if its text differs from the true text (runs of
spaces joined, ends stripped; as :func:`fidetype.trust.label_sources.labels_from_truth`).

Export
------

:func:`export_calibration` turns a feedback file into rows of a labelled
calibration set (schema :data:`CALIBRATION_SCHEMA`). Each row has the
decoder output that the page saw (an n-best list of texts), the true text
or None, and the label source. :func:`calibrate_args` gives the
``inputs`` and ``texts`` of :func:`fidetype.trust.calibrate`. The page sees no decoder scores, so for a
real recalibration give it a ``lookup`` of :mod:`fidetype.typing_ui.feedback_join`: it joins each row to
the decoder's scored output (an NTS stream, a decision log or a stored n-best file) and refuses unsure rows;
:func:`feedback_labels` gives the ``committed`` and ``wrong`` lists of
:mod:`fidetype.trust.label_sources` (from the feedback file itself, so that
no decision is left out). Rows also carry the keys
``committed``, ``truth_wrong`` and ``feedback_wrong``, so the JSON Lines
output is a valid input of ``python -m fidetype.trust.label_sources compare``.

Command line: ``python -m fidetype.typing_ui.feedback --help``. Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sqlite3
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

from fidetype.typing_ui.feedback_store import FeedbackStore, KEY_ENV, SUFFIX, protect_feedback_paths, sqlite_header

__all__ = [
    "RECORD_SCHEMA", "CALIBRATION_SCHEMA", "ACTIONS", "LABEL_MAP", "RELIABILITY", "NTS_OUTCOME",
    "FeedbackWriter", "label_for", "read_records", "current_records", "export_calibration",
    "calibrate_args", "accept_rows_problem", "feedback_labels", "summary", "SELECTION_WARNING", "PROMPTED_TRUTH",
    "AcceptAuditError", "ACCEPTS_REFUSED", "main",
]

RECORD_SCHEMA = "fidetype.typing-feedback/0.1"
CALIBRATION_SCHEMA = "fidetype.typing-calibration/0.1"

#: User actions in a record.
ACTIONS = ("none", "accepted", "corrected", "deleted", "undone", "chose_offer", "typed_myself")
#: The warning of every export: the rows are not a random sample of the decisions.
SELECTION_WARNING = (
    "selection bias: users act mostly on wrong decisions, and a right full commit often gets no action. "
    "Rows without a label are dropped unless you keep them (include_unknown / --audit), so the exported rows "
    "are not a random sample of the decisions. Do not read their error rate as the guard's error rate.")

#: Reliability levels, most reliable first.
RELIABILITY = ("high", "medium", "low", "none")

#: Label source names of :mod:`fidetype.trust.label_sources` (``LABEL_SOURCES``). Copied here so this module does
#: not import the trust package (the page must start fast); a test checks that the names stay equal.
USER_FEEDBACK = "user-feedback"
PROMPTED_TRUTH = "prompted-truth"


class AcceptAuditError(ValueError):
    """Accepts were offered for a guard calibration (module docstring: accepts never go to a calibration)."""


#: The refusal of an export or a calibration that keeps accepts (decision D-19).
ACCEPTS_REFUSED = ("accepts never go to a guard calibration: their true text is the guard's own text, and users "
                   "miss errors. An accept audit does not change this. Leave accepts out (min_reliability "
                   "'medium' or 'high'), or use audit=True for bounds only")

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
    """Append feedback to local JSON Lines or a managed .ftfeedback store.

    Each record is one full line, appended to a file opened with ``O_APPEND`` (short writes are continued), then
    ``fsync``: a crash leaves at most one incomplete last line, which :func:`read_records` skips. If the file
    does not end in a newline (an earlier crash, or an earlier failed write), the next record starts with one, so
    an incomplete line never joins a new record. A new file gets mode 0600 on POSIX systems; on Windows the mode
    has no effect and the file gets the access rights of its folder. Windows refuses a reparse point at the
    final file, and POSIX uses ``O_NOFOLLOW`` where available. On POSIX, appending to a file that others can read adds a message to
    :attr:`warnings`. Values that JSON cannot hold are written as text. The writer is thread safe.
    """

    def __init__(self, path: str | os.PathLike[str], *, fsync: bool = True,
                 key_file: str | os.PathLike[str] | None = None, retention_days: int | None = None) -> None:
        self.path = Path(path)
        self.fsync = bool(fsync)
        self.page_session = secrets.token_hex(6)
        self.written = 0
        self._lock = threading.Lock()
        self._rev: dict[int, int] = {}
        self._dec: dict[int, dict[str, Any]] = {}
        #: Messages for the user about the file (for example: others can read it).
        self.warnings: list[str] = []
        if os.name == "nt":
            self.warnings.append("Windows file access has not been checked. Save feedback in a folder "
                                 "that only your account can read.")
        self._store = None
        self._fd = None
        if self.path.suffix.lower() == SUFFIX:
            self._store = FeedbackStore(self.path, create=True, key_file=key_file, retention_days=retention_days)
            if self._store.cipher is None:
                st = self.path.stat()
                w = _readable_by_others_warning(self.path, st.st_mode, st.st_size, posix=os.name == "posix")
                if w:
                    self.warnings.append(w)
            return
        if key_file is not None or retention_days is not None:
            raise ValueError("Choose a new .ftfeedback file for encryption or retention. Your JSON Lines file stays separate.")
        if os.name == "nt":
            from fidetype.typing_ui._windows_feedback import open_regular_feedback

            self._fd = open_regular_feedback(self.path, append=True)
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            self._fd = os.open(self.path, flags, 0o600)
        try:
            st = os.fstat(self._fd)
            if st.st_size and sqlite_header(self.path):
                raise ValueError("A feedback database needs its .ftfeedback suffix for writing.")
            self._ends_nl = st.st_size == 0 or _last_byte_is_newline(self.path)
            w = _readable_by_others_warning(self.path, st.st_mode, st.st_size, posix=os.name == "posix")
            if w:
                self.warnings.append(w)
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        with self._lock:
            if self._store is not None:
                self._store.close()
                self._store = None
            if self._fd is not None:
                os.close(self._fd)
                self._fd = None

    def _append(self, rec: Mapping[str, Any]) -> None:
        line = (json.dumps(rec, ensure_ascii=False, separators=(",", ":"), default=_json_default)
                + "\n").encode("utf-8")
        with self._lock:
            if self._store is not None:
                self.written += self._store.append(line, self._dec[rec["entry"]]["created"])
                return
            if self._fd is None:
                raise ValueError("the feedback file is closed")
            data = line if self._ends_nl else b"\n" + line
            self._ends_nl = False  # until the full line is written
            view = memoryview(data)
            while view:
                n = os.write(self._fd, view)
                if n <= 0:
                    raise OSError("the feedback file took no bytes")
                view = view[n:]
            self._ends_nl = True
            if self.fsync:
                os.fsync(self._fd)
            self.written += 1

    def _record(self, entry_id: int, action: str, label: Mapping[str, Any], *, choice: int | None,
                final_text: str) -> dict[str, Any]:
        d = self._dec[entry_id]
        rev = self._rev.get(entry_id, -1) + 1
        self._rev[entry_id] = rev
        rec = {"schema": RECORD_SCHEMA, "page_session": self.page_session, "entry": entry_id, "rev": rev,
               "t": round(time.time(), 3), "decision": d["decision"], "shown": d["shown"], "action": action,
               "choice": choice, "final_text": final_text, "label": dict(label)}
        if "check" in d:
            rec["check"] = dict(d["check"])
        return rec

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
        self._dec[entry.id] = {"decision": decision, "shown": shown, "created": time.time()}
        chk = getattr(entry, "check", None)
        if isinstance(chk, Mapping) and isinstance(chk.get("prompt"), str):
            truth = _norm(chk["prompt"])
            is_commit = entry.kind in ("full", "prefix")
            link = chk.get("link") if chk.get("link") in ("sure", "uncertain") else "uncertain"
            self._dec[entry.id]["check"] = {
                "id": chk.get("id"), "prompt": chk["prompt"], "truth": truth, "source": PROMPTED_TRUTH,
                "truth_wrong": _commit_wrong(entry.kind, entry.committed, truth) if is_commit else 0,
                "link": link, "lead_s": chk.get("lead_s")}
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


def _json_default(x: Any) -> Any:
    """Values that JSON cannot hold: sets and tuples as lists, everything else as text."""
    if isinstance(x, (set, frozenset, tuple)):
        return list(x)
    return str(x)


def _last_byte_is_newline(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            return f.read(1) == b"\n"
    except OSError:
        return False  # unknown: start the next record with a newline (a blank line is skipped by the reader)


def _readable_by_others_warning(path: Path, mode: int, size: int, *, posix: bool) -> str | None:
    """A warning if an existing POSIX file can be read by other users (group or world). None on Windows."""
    if not posix or size == 0 or not mode & 0o044:
        return None
    return (f"the feedback file {path.name} can be read by other users (mode {mode & 0o777:o}); "
            f"it holds your text. To fix: chmod 600 {path.name}")


# ---------------------------------------------------------------------------
# reading and export
# ---------------------------------------------------------------------------


def read_records(path: str | os.PathLike[str], *, strict: bool = False,
                 key_file: str | os.PathLike[str] | None = None) -> Iterator[dict[str, Any]]:
    """The records of a feedback file, in file order.

    Skips blank lines, a broken line (an incomplete line after a crash), other schemas, and records whose
    ``entry`` or ``rev`` is not a whole number (``rev`` >= 0). With ``strict=True``, an unreadable or
    invalid nonblank record raises ValueError, so an update check cannot silently use an older revision.
    """
    if Path(path).suffix.lower() == SUFFIX or sqlite_header(path):
        store = FeedbackStore(Path(path), create=False, key_file=key_file)
        try:
            for body in store.records():
                rec = json.loads(body)
                if not isinstance(rec, dict) or rec.get("schema") != RECORD_SCHEMA or not _valid_ids(rec):
                    raise ValueError("Invalid stored feedback record.")
                yield rec
        finally:
            store.close()
        return
    if key_file is not None:
        raise ValueError("A key file applies only to an encrypted .ftfeedback file.")
    with open(path, encoding="utf-8", errors="strict" if strict else "replace") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                if strict:
                    raise ValueError("Unreadable feedback record.") from None
                continue
            if isinstance(d, dict) and d.get("schema") == RECORD_SCHEMA and _valid_ids(d):
                yield d
            elif strict:
                raise ValueError("Invalid feedback record.")


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _valid_ids(r: Mapping[str, Any]) -> bool:
    return _is_int(r.get("entry")) and _is_int(r.get("rev")) and r["rev"] >= 0


def current_records(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The current record of each decision (highest ``rev``), in the order the decisions arrived.

    On a tie of ``rev``, the later record wins. Records with a bad ``entry`` or ``rev`` are skipped.
    """
    best: dict[tuple[str, int], dict[str, Any]] = {}
    order: list[tuple[str, int]] = []
    for r in records:
        if not isinstance(r, Mapping) or not _valid_ids(r):
            continue
        k = (str(r.get("page_session")), r["entry"])
        if k not in best:
            order.append(k)
            best[k] = dict(r)
        elif r["rev"] >= best[k]["rev"]:
            best[k] = dict(r)
    return [best[k] for k in order]


def _nbest(shown: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for s in [shown.get("committed"), *(shown.get("choices") or []), *(shown.get("guesses") or [])]:
        if isinstance(s, str) and s.strip() and _norm(s) not in out:
            out.append(_norm(s))
    return out


def _accept_label(action: Any, source: Any, label: Mapping[str, Any]) -> bool:
    """Recognize explicit and silent accepts independently of the recorded reliability."""
    channel, answer = label.get("channel"), label.get("answer")
    if action == "accepted" or channel in ("explicit-accept", "silent") or answer == "silent":
        return True
    if action == "none" and source == USER_FEEDBACK:
        return True
    # An offer choice also answers "accept", but selects a candidate.
    return answer == "accept" and action != "chose_offer" and channel != "offer-choice"


def _check_of(r: Mapping[str, Any]) -> dict[str, Any] | None:
    c = r.get("check")
    if isinstance(c, Mapping) and isinstance(c.get("truth"), str) and c.get("source") == PROMPTED_TRUTH:
        return dict(c)
    return None


def export_calibration(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *,
                       min_reliability: str = "medium", include_unknown: bool = False,
                       silent_as_accept: bool = False, audit: bool = False, unaudited_accepts: bool = False,
                       check_items: str = "include") -> list[dict[str, Any]]:
    """Rows of a labelled calibration set from a feedback file or its records (module docstring).

    ``min_reliability``: drop labels below this level (``high``, ``medium``, ``low``). The default ``medium``
    keeps chosen offers, which can be near matches. Use ``"high"`` to exclude those labels. The default
    drops accepts: their true text is the guard's own text, so a recalibration on them makes the guard more
    permissive. Identifiable accepts stay low even if the recorded reliability was raised.
    ``"low"`` (keep accepts) raises :class:`AcceptAuditError`: accepts never go to a calibration.
    ``include_unknown``: keep decisions without a true text (``text``
    None). ``silent_as_accept``: read a full commit that the user left alone as accepted (``channel``
    ``silent``, reliability ``low``, so it needs ``min_reliability="low"``); label_sources calls this a silent
    label. A prefix commit without an action is not a sentence that the user accepted, so it stays unknown.
    ``audit``: every decision, with every label (``include_unknown`` and ``min_reliability="low"``); a commit
    without an action stays in with ``wrong`` None. The rows are not a random sample (:data:`SELECTION_WARNING`).

    ``unaudited_accepts=True`` (tests and research only; Python only, the command line and the page cannot set
    it) allows ``min_reliability="low"``. Only the Boolean ``True`` opts in. Each row then records
    ``export.unaudited_accepts`` True, so
    :func:`calibrate_args` and the feedback join let those rows through and a reader of the rows can see the
    choice. ``audit`` rows keep accepts for bounds, not for calibration: :func:`calibrate_args` refuses them.

    ``check_items``: ``include`` (default), ``exclude`` or ``only`` the decisions of check items. A check-item row
    has the prompt as its true text (``label_source`` ``prompted-truth``, reliability ``high``), its
    ``truth_wrong``, and the user's own label in ``feedback_wrong``, ``answer`` and ``channel``.
    Each row records these options in ``export``.
    """
    if audit:
        min_reliability = "low"
    keeps_accepts = min_reliability == "low" and not audit
    mark_unaudited = keeps_accepts and unaudited_accepts is True
    if keeps_accepts and not mark_unaudited:
        raise AcceptAuditError(ACCEPTS_REFUSED)
    return _export_rows(source, min_reliability=min_reliability, include_unknown=include_unknown,
                        silent_as_accept=silent_as_accept, audit=audit, check_items=check_items,
                        mark_unaudited=mark_unaudited)


def _export_rows(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]], *, min_reliability: str,
                 include_unknown: bool, silent_as_accept: bool, audit: bool, check_items: str,
                 mark_unaudited: bool) -> list[dict[str, Any]]:
    """The rows of :func:`export_calibration`, without its accept rule. Accept rows pass a calibration only if
    ``mark_unaudited`` (the recorded switch ``unaudited_accepts``)."""
    if audit:
        min_reliability, include_unknown = "low", True
    if min_reliability not in RELIABILITY[:3]:
        raise ValueError("min_reliability must be high, medium or low")
    if silent_as_accept and min_reliability != "low":
        raise ValueError("silent_as_accept gives low labels: use it with min_reliability='low'")
    if check_items not in ("include", "exclude", "only"):
        raise ValueError("check_items must be include, exclude or only")
    cut = RELIABILITY.index(min_reliability)
    recs = read_records(source) if isinstance(source, (str, os.PathLike)) else source
    opts = {"min_reliability": min_reliability, "include_unknown": bool(include_unknown),
            "silent_as_accept": bool(silent_as_accept), "audit": bool(audit), "check_items": check_items,
            "unaudited_accepts": bool(mark_unaudited)}
    rows: list[dict[str, Any]] = []
    for r in current_records(recs):
        chk = _check_of(r)
        if (check_items == "exclude" and chk) or (check_items == "only" and not chk):
            continue
        dec, shown, lab = r.get("decision") or {}, r.get("shown") or {}, dict(r.get("label") or {})
        kind = dec.get("kind")
        committed = kind in ("full", "prefix")
        if silent_as_accept and r.get("action") == "none" and kind == "full" and shown.get("committed") is not None:
            lab = label_for(kind, "accepted", committed=shown.get("committed"))
            lab.update(channel="silent", answer="silent")
        # Cap the user's label before filtering. A separate prompt can still supply truth below.
        if lab.get("reliability") in ("high", "medium") and _accept_label(r.get("action"), lab.get("source"), lab):
            lab["reliability"] = "low"
        rel = lab.get("reliability", "none")
        known = rel in RELIABILITY and RELIABILITY.index(rel) <= cut
        if not known:
            lab = {"truth": None, "wrong": None if committed else 0, "answer": None, "source": None,
                   "channel": lab.get("channel", "no-action"), "reliability": "none"}
        text, src, rel_row, truth_wrong = lab.get("truth"), lab.get("source"), lab.get("reliability"), None
        if chk:
            text, src, rel_row, truth_wrong = chk["truth"], PROMPTED_TRUTH, "high", chk.get("truth_wrong")
        if text is None and not include_unknown:
            continue
        rows.append({
            "schema": CALIBRATION_SCHEMA, "id": f"{r.get('page_session')}#{r.get('entry')}",
            "decoder_output": _nbest(shown), "p_top1": dec.get("p_top1"), "text": text,
            "committed": committed, "committed_text": shown.get("committed"),
            "choices": [c for c in (shown.get("choices") or []) if isinstance(c, str)], "kind": kind,
            "text_hidden": bool(dec.get("text_hidden")),
            "truth_wrong": truth_wrong, "feedback_wrong": lab.get("wrong"),
            "label_source": src, "answer": lab.get("answer"), "channel": lab.get("channel"),
            "reliability": rel_row, "action": r.get("action"),
            "check_item": chk.get("id") if chk else None, "prompt": chk.get("prompt") if chk else None,
            "check_link": (chk.get("link") if chk.get("link") in ("sure", "uncertain") else "uncertain")
            if chk else None,
            "ref": {k: dec.get(k) for k in ("session", "seq", "utterance", "t", "config_id", "input")},
            "export": dict(opts),
        })
    return rows


def calibrate_args(rows: Iterable[Mapping[str, Any]],
                   lookup: Callable[[Mapping[str, Any]], Any] | None = None) -> tuple[list[Any], list[str]]:
    """``(inputs, texts)`` for :func:`fidetype.trust.calibrate` from export rows with a true text.

    ``lookup(row)`` returns the decoder's own output for a row (a ``(T, V)`` matrix or a scored n-best list),
    found by ``row["ref"]`` (session, utterance, seq, input); :func:`fidetype.typing_ui.feedback_join.make_lookup`
    builds a strict one. Without it, the input is the n-best list that the page saw (texts only, no scores):
    enough to run the code, not enough for a useful guard (docs/typing-ui.md).
    Rows whose ``lookup`` returns None, or without decoder output, are skipped. Accept rows (reliability ``low``)
    raise :class:`AcceptAuditError` (:func:`accept_rows_problem`): accepts never go to a calibration, also with an
    accept audit on the row. The only exception is the test and research switch ``unaudited_accepts`` recorded on
    the row.
    """
    rows = list(rows)
    problem = accept_rows_problem(rows)
    if problem:
        raise AcceptAuditError(problem)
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


def accept_rows_problem(rows: Iterable[Mapping[str, Any]]) -> str | None:
    """Why accept rows may not go to a calibration, or None if they may (the gate of :func:`calibrate_args` and
    :func:`fidetype.typing_ui.feedback_join.join`).

    Reject low-reliability text and recognizable accepts even after a reliability edit (decision D-19).
    A check item can supply its own prompt as the text. The only override is the test and research switch:
    ``export.unaudited_accepts`` True. Rows without a true text are not used, so they pass.
    """
    for r in rows:
        if not isinstance(r, Mapping) or r.get("text") is None:
            continue
        if r.get("reliability") != "low":
            if not _accept_label(r.get("action"), r.get("label_source"), r):
                continue
            prompt = r.get("prompt")
            if (r.get("label_source") == PROMPTED_TRUTH and r.get("check_item") is not None
                    and isinstance(prompt, str) and _norm(prompt) == r["text"]):
                continue
        ex = r.get("export") if isinstance(r.get("export"), Mapping) else {}
        if ex.get("unaudited_accepts") is True:
            continue
        return f"accept row {r.get('id')}: {ACCEPTS_REFUSED}"
    return None


def feedback_labels(source: str | os.PathLike[str] | Iterable[Mapping[str, Any]]
                    ) -> tuple[list[bool], list[int | None]]:
    """``(committed, wrong)`` for :func:`fidetype.trust.label_sources.wrong_commit_bound` and its friends.

    ``source`` is a feedback file, its records, or export rows. From a file or records, every decision is used
    (``export_calibration(..., audit=True)``): deletes give ``wrong`` 1, accepts 0, and commits without a label
    None (``wrong_commit_bound`` counts None as wrong). Export rows are accepted only if they were made with
    ``include_unknown`` (or ``audit``): a default export drops deletes and commits without a label, and its bound
    is too optimistic. Such rows raise :class:`ValueError`. Rows made with ``min_reliability`` above ``low``
    give accepts ``wrong`` None, which makes the bound more conservative, not less.
    """
    if isinstance(source, (str, os.PathLike)):
        rows: list[Mapping[str, Any]] = export_calibration(source, audit=True)
    else:
        items = list(source)
        if items and all(isinstance(r, Mapping) and r.get("schema") == RECORD_SCHEMA for r in items):
            rows = export_calibration(items, audit=True)
        else:
            for r in items:
                ex = r.get("export") if isinstance(r, Mapping) else None
                if not (isinstance(r, Mapping) and r.get("schema") == CALIBRATION_SCHEMA and isinstance(ex, Mapping)
                        and ex.get("include_unknown") is True):
                    raise ValueError("feedback_labels needs the feedback file, its records, or export rows made with "
                                     "include_unknown=True (or audit=True); other rows leave out deletes and "
                                     "commits without a label, so the bound would be too optimistic")
            rows = items
    c: list[bool] = []
    w: list[int | None] = []
    for r in rows:
        c.append(bool(r.get("committed")))
        w.append(r.get("feedback_wrong"))
    return c, w


def summary(rows: Sequence[Mapping[str, Any]], all_rows: Sequence[Mapping[str, Any]] | None = None
            ) -> dict[str, Any]:
    """Counts of an export: rows, true texts, wrong commits, by channel and reliability, and the selection warning.

    ``all_rows`` (an ``audit=True`` export of the same file) adds the number of decisions and of commits that got no
    action (they are not in ``rows`` unless kept).
    """
    by_ch: dict[str, int] = {}
    by_rel: dict[str, int] = {}
    for r in rows:
        by_ch[str(r.get("channel"))] = by_ch.get(str(r.get("channel")), 0) + 1
        by_rel[str(r.get("reliability"))] = by_rel.get(str(r.get("reliability")), 0) + 1
    return {"rows": len(rows), "with_text": sum(r.get("text") is not None for r in rows),
            "commits": sum(bool(r.get("committed")) for r in rows),
            "wrong_commits": sum(r.get("feedback_wrong") == 1 for r in rows),
            "by_channel": by_ch, "by_reliability": by_rel,
            **({"decisions": len(all_rows),
                "commits_without_action": sum(bool(r.get("committed")) and r.get("action") == "none"
                                              for r in all_rows)} if all_rows is not None else {}),
            "warning": SELECTION_WARNING}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.typing_ui.feedback",
                                 description="Turn a typing-page feedback file (fidetype ui --save-feedback) into "
                                             "a labelled calibration set. Local files only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("export", help="write the calibration rows as JSON Lines")
    p.add_argument("feedback", help="the feedback file")
    p.add_argument("--out", help="output JSON Lines file (default: print)")
    p.add_argument("--min-reliability", default="medium", choices=RELIABILITY[:3],
                   help="drop weaker labels (default medium: accepts are dropped). low is refused: accepts never "
                        "go to a calibration (use --audit for bounds)")
    p.add_argument("--include-unknown", action="store_true", help="keep decisions without a true text")
    p.add_argument("--silent-as-accept", action="store_true",
                   help="read a full commit that the user left alone as accepted (low reliability: only with "
                        "--audit)")
    p.add_argument("--audit", action="store_true",
                   help="every decision with every label; commits without an action stay in as unknown")
    p.add_argument("--check-items", default="include", choices=("include", "exclude", "only"),
                   help="keep, drop, or keep only the check items (prompted sentences); default include")
    p = sub.add_parser("summary", help="print counts of the export")
    p.add_argument("feedback")
    p.add_argument("--min-reliability", default="medium", choices=RELIABILITY[:3])
    p.add_argument("--include-unknown", action="store_true")
    for cmd in sub.choices.values():
        cmd.add_argument("--key-file", help="local Fernet key file for encrypted feedback")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "export" and a.out:
            protect_feedback_paths(a.feedback, a.key_file or os.environ.get(KEY_ENV), [a.out])
            dest = Path(a.out)
            if dest.suffix.lower() == SUFFIX or sqlite_header(dest):
                raise ValueError("Choose a JSON Lines file for the plaintext export.")
        return _run_command(a)
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.stderr.write(f"feedback: {exc}\n")
        return 2


def _run_command(a) -> int:
    source = read_records(a.feedback, key_file=a.key_file)
    if a.cmd == "export":
        try:
            rows = export_calibration(source, min_reliability=a.min_reliability,
                                      include_unknown=a.include_unknown, silent_as_accept=a.silent_as_accept,
                                      audit=a.audit, check_items=a.check_items)
        except AcceptAuditError as e:
            sys.stderr.write(f"refused: {e}\n")
            return 2
        except ValueError as e:
            sys.stderr.write(f"error: {e}\n")
            return 2
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            sys.stderr.write(f"{len(rows)} rows -> {a.out}\n")
        else:
            sys.stdout.write(text)
        sys.stderr.write(f"warning: {SELECTION_WARNING}\n")
    else:
        # counts only: accept rows are not marked unaudited_accepts, so no calibration takes them
        latest = current_records(source)
        rows = _export_rows(latest, min_reliability=a.min_reliability, include_unknown=a.include_unknown,
                            silent_as_accept=False, audit=False, check_items="include", mark_unaudited=False)
        sys.stdout.write(json.dumps(summary(rows, export_calibration(latest, audit=True)), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
