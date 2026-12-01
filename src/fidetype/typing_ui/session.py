"""The state of one typing session: decisions in, the user's text out.

:class:`TypingSession` turns NTS ``trust_decision`` events into **entries**
and keeps the user's edits. It has no web code, so tests and other front
ends can use it directly. It is thread safe: a source thread adds
decisions, the web server reads the state and applies the user's actions.

Entry kinds (from the final decision of one utterance):

========  ===========================================  ===================================
kind      decision                                     in the user's text
========  ===========================================  ===================================
full      final COMMIT, full sentence                  yes, at once
prefix    final COMMIT of the first words only         yes, marked partial until the user
                                                       accepts or corrects it
offer     final OFFER / OFFER_WORDS / ASK with choices only after the user picks a choice
abstain   final ABSTAIN (or nothing to show)           no; the guard refused to type
========  ===========================================  ===================================

Decisions with ``is_final = false`` never make an entry (NTS TD-1). Their
texts go to :attr:`TypingSession.candidates`: the decoder's uncommitted
guesses, shown apart from the text and never typed.

User actions: ``accept`` (a full commit: the user marks it right; a prefix:
the sentence ends here; an offer: pick choice ``choice``), ``correct`` (replace the entry text with the user's
text), ``delete`` (remove the entry's text) and ``restore`` (undo a
delete or a correction).

Feedback capture is opt-in: give a :class:`~fidetype.typing_ui.feedback.FeedbackWriter`
as ``feedback`` and each decision and user action is also written to a
local file, with the user's text (docs/typing-ui.md, "Feedback file").
Without it, the session writes nothing.
"""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from fidetype.commits import PREFIX, commit_extent

__all__ = ["Entry", "TypingSession", "ActionError", "STATE_SCHEMA"]

STATE_SCHEMA = "fidetype.typing-ui-state/0.1"

#: Entry kinds.
KINDS = ("full", "prefix", "offer", "abstain")
#: Entry states. ``new``: as the guard decided (a full commit is typed, a prefix is partial, an offer waits).
STATES = ("new", "accepted", "corrected", "deleted")

_OFFER_ACTIONS = ("OFFER", "OFFER_WORDS", "ASK")


class ActionError(ValueError):
    """A user action that does not apply (unknown entry, wrong kind, empty correction)."""


@dataclass
class Entry:
    """One final decision and what the user did with it."""

    id: int
    kind: str
    state: str = "new"
    #: The text that the guard committed (full or prefix); None for offers, abstentions and privacy logs.
    committed: str | None = None
    #: The choices of an offer (blank texts dropped, NTS TD-12).
    choices: list[str] = field(default_factory=list)
    #: The text that this entry adds to the user's text now ("" = nothing).
    text: str = ""
    #: The choice that the user accepted (offers), else None.
    choice: int | None = None
    #: Prefix commits: words committed and words in the guard's top candidate (None if unknown).
    n_words_committed: int | None = None
    n_words_top1: int | None = None
    p_top1: float | None = None
    #: Why the guard decided this, in plain words if the source gives them, else the decision's reason code.
    reason: str = ""
    #: The decision's ``action`` (COMMIT, OFFER, ...) and the trust configuration id.
    action: str = ""
    config_id: str | None = None
    #: ``session`` and ``utterance`` of the decision, if it had them.
    utterance: str | None = None
    #: True if the decision log left out the text (privacy, NTS TD-10).
    text_hidden: bool = False
    t: float = 0.0

    @property
    def partial(self) -> bool:
        """True while a prefix commit waits for the user (accept or correct)."""
        return self.kind == "prefix" and self.state == "new"

    @property
    def needs_user(self) -> bool:
        """True if the entry waits for the user: a partial prefix or an offer without a choice."""
        return self.partial or (self.kind == "offer" and self.state == "new")

    def label(self) -> str:
        """A short label in plain words (also the screen-reader text)."""
        if self.state == "deleted":
            return "Deleted"
        if self.state == "corrected":
            return "Corrected by you"
        if self.kind == "full":
            return "Typed (you marked it right)" if self.state == "accepted" else "Typed"
        if self.kind == "prefix":
            if self.state == "accepted":
                return "Typed (first words only, accepted by you)"
            k, m = self.n_words_committed, self.n_words_top1
            words = f"first {k} of {m} words" if k is not None and m is not None else "first words only"
            return f"Partial: {words}. The rest was not sure"
        if self.kind == "offer":
            return "Chosen by you" if self.state == "accepted" else "Not sure: choose one, or type it"
        return "Not sure: nothing typed"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.update(partial=self.partial, needs_user=self.needs_user, label=self.label())
        return d


def _int_or_none(x: Any) -> int | None:
    return int(x) if isinstance(x, int) and not isinstance(x, bool) else None


def _float_or_none(x: Any) -> float | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x:
        return None
    return float(x)


def _texts(shown: Any) -> list[str]:
    if not isinstance(shown, list):
        return []
    return [" ".join(s.split()) for s in shown if isinstance(s, str) and s.strip()]


class TypingSession:
    """The decisions of one session and the user's edits (module docstring)."""

    def __init__(self, max_entries: int = 2000, feedback: Any = None) -> None:
        self._lock = threading.Condition()
        self.entries: list[Entry] = []
        self.max_entries = int(max_entries)
        #: The decoder's uncommitted guesses (from ``is_final = false`` decisions or hypotheses).
        self.candidates: list[str] = []
        self.version = 0
        self.source: dict[str, Any] = {"name": "", "status": "starting", "detail": ""}
        self.paused = False
        #: The user's actions, oldest first (entry id, op, time); no text, so it can be logged.
        self.actions: list[dict[str, Any]] = []
        self.skipped = 0
        self._next_id = 0
        #: The opt-in feedback writer (None: nothing is written), its last write error, and the number of
        #: records that were not saved. Both stay after a later successful write, so the page keeps showing them.
        self.feedback = feedback
        self.feedback_error: str | None = None
        self.feedback_lost = 0

    # --- source side ------------------------------------------------------------------------

    def _bump(self) -> None:
        self.version += 1
        self._lock.notify_all()

    def set_source(self, name: str | None = None, status: str | None = None, detail: str | None = None) -> None:
        """Set the source line of the page (``status``: starting, preparing, running, paused, finished, error)."""
        with self._lock:
            if name is not None:
                self.source["name"] = name
            if status is not None:
                self.source["status"] = status
            if detail is not None:
                self.source["detail"] = detail
            self._bump()

    def set_candidates(self, texts: Sequence[str]) -> None:
        """Show the decoder's current uncommitted guesses (best first). They are never typed."""
        clean = _texts(list(texts))[:5]
        with self._lock:
            if clean != self.candidates:
                self.candidates = clean
                self._bump()

    def add_decision(self, event: Mapping[str, Any], reason: str | None = None) -> Entry | None:
        """Add one ``trust_decision`` event. Returns the new entry, or None.

        A preview (``is_final = false``) only updates :attr:`candidates`.
        Intent and control decisions are skipped (counted in
        :attr:`skipped`). ``reason`` replaces the decision's ``reason``
        (for example the plain-words reason of a
        :class:`~fidetype.trust.TrustResult`).
        """
        if not isinstance(event, Mapping) or event.get("type", "trust_decision") != "trust_decision":
            return None
        if event.get("profile", "text") != "text":
            with self._lock:
                self.skipped += 1
                self._bump()
            return None
        shown = _texts(event.get("shown"))
        if event.get("is_final") is not True:
            self.set_candidates(shown)
            return None
        action = str(event.get("action", ""))
        e = Entry(id=0, kind="abstain", action=action, reason=str(reason or event.get("reason") or ""),
                  p_top1=_float_or_none(event.get("p_top1")), config_id=event.get("config_id"), t=time.time())
        if event.get("session") is not None or event.get("utterance") is not None:
            e.utterance = f"{event.get('session', '')}#{event.get('utterance', '')}"
        if action == "COMMIT":
            ext = commit_extent(dict(event))
            e.kind = "prefix" if ext == PREFIX else "full"
            if "shown" not in event:
                e.text_hidden = True
                e.committed = None
            else:
                # The committed text is shown[0] itself. Do not take it from the filtered list: a blank
                # shown[0] would let the next string be typed. A blank COMMIT (TD-9 forbids it in 1.x)
                # types nothing.
                raw = event.get("shown")
                first = raw[0] if isinstance(raw, list) and raw else None
                if isinstance(first, str) and first.strip():
                    e.committed = " ".join(first.split())
                else:
                    e.kind = "abstain"
            e.text = e.committed or ""
            e.n_words_committed = _int_or_none(event.get("n_words_committed"))
            if e.n_words_committed is None and e.committed:
                e.n_words_committed = len(e.committed.split())
            e.n_words_top1 = _int_or_none(event.get("n_words_top1"))
        elif action in _OFFER_ACTIONS:
            if shown:
                e.kind = "offer"
                e.choices = shown
            elif "shown" not in event:
                e.kind, e.text_hidden = "offer", True
        with self._lock:
            e.id = self._next_id
            self._next_id += 1
            self.entries.append(e)
            if len(self.entries) > self.max_entries:
                del self.entries[: len(self.entries) - self.max_entries]
            guesses, self.candidates = self.candidates, []
            if self.feedback is not None:
                self._write_feedback(self.feedback.on_decision, e, event, guesses)
            self._bump()
        return e

    def wait_while_paused(self, stop: threading.Event | None = None, poll_s: float = 0.2) -> None:
        """Block a source thread while the user has paused the session."""
        while self.paused and not (stop is not None and stop.is_set()):
            with self._lock:
                self._lock.wait(poll_s)

    # --- user side --------------------------------------------------------------------------

    def _find(self, entry_id: Any) -> Entry:
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ActionError("the entry id must be an integer")
        for e in self.entries:
            if e.id == entry_id:
                return e
        raise ActionError(f"no entry {entry_id}")

    def act(self, op: str, entry_id: Any, text: Any = None, choice: Any = None) -> Entry:
        """Apply one user action (module docstring). Raises :class:`ActionError` if it does not apply."""
        with self._lock:
            e = self._find(entry_id)
            if op == "accept":
                if e.state == "deleted":
                    raise ActionError("restore the entry first")
                if e.kind == "offer":
                    if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice < len(e.choices):
                        raise ActionError("give the number of a choice")
                    e.choice, e.text, e.state = choice, e.choices[choice], "accepted"
                elif e.kind == "abstain":
                    raise ActionError("nothing to accept: the guard typed nothing (use correct to type it)")
                else:
                    e.state = "accepted"
                    e.text = e.committed or ""
            elif op == "correct":
                if not isinstance(text, str) or not text.strip():
                    raise ActionError("the correction is empty (use delete to remove the text)")
                e.text, e.state, e.choice = " ".join(text.split()), "corrected", None
            elif op == "delete":
                e.text, e.state = "", "deleted"
            elif op == "restore":
                e.state, e.choice = "new", None
                e.text = (e.committed or "") if e.kind in ("full", "prefix") else ""
            else:
                raise ActionError(f"unknown action {op!r} (accept, correct, delete, restore)")
            self.actions.append({"entry": e.id, "op": op, "kind": e.kind, "t": round(time.time(), 3),
                                 **({"choice": choice} if op == "accept" and e.kind == "offer" else {})})
            if self.feedback is not None:
                self._write_feedback(self.feedback.on_action, e, op, text, choice)
            self._bump()
            return e

    def _write_feedback(self, fn: Any, *args: Any) -> None:
        """Call the feedback writer. An error never stops the session (or the source thread): it is counted and shown
        on the page, and a later successful write does not clear it."""
        try:
            fn(*args)
        except Exception as err:  # noqa: BLE001 - a feedback bug must not stop typing
            self.feedback_lost += 1
            self.feedback_error = f"{type(err).__name__}: {err}"

    def feedback_status(self) -> dict[str, Any]:
        """For the page: is the feedback file on, its file name (no folder), records written, records lost, last
        error, and warnings about the file (for example: other users can read it)."""
        fb = self.feedback
        if fb is None:
            return {"saving": False}
        return {"saving": True, "file": Path(str(fb.path)).name, "written": int(getattr(fb, "written", 0)),
                "lost": self.feedback_lost, "error": self.feedback_error,
                "warnings": [str(w) for w in (getattr(fb, "warnings", None) or [])]}

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = bool(paused)
            self._bump()

    def clear(self) -> None:
        """Remove every entry (a new page of text). The action log stays."""
        with self._lock:
            self.entries = []
            self.candidates = []
            self.actions.append({"entry": None, "op": "clear", "t": round(time.time(), 3)})
            self._bump()

    # --- read side --------------------------------------------------------------------------

    def text(self) -> str:
        """The user's text now: the text of each entry, in order, joined by spaces."""
        with self._lock:
            return " ".join(e.text for e in self.entries if e.text)

    def counts(self) -> dict[str, int]:
        with self._lock:
            c = {k: 0 for k in KINDS}
            for e in self.entries:
                c[e.kind] += 1
            c["waiting"] = sum(e.needs_user for e in self.entries)
            c["skipped"] = self.skipped
            return c

    def state(self) -> dict[str, Any]:
        """The full state for the page (JSON-ready)."""
        with self._lock:
            return {"schema": STATE_SCHEMA, "version": self.version, "source": dict(self.source),
                    "paused": self.paused, "candidates": list(self.candidates),
                    "entries": [e.to_dict() for e in self.entries], "text": self.text(), "counts": self.counts(),
                    "feedback": self.feedback_status()}

    def wait_state(self, since: int, timeout: float) -> dict[str, Any]:
        """Wait up to ``timeout`` seconds for a version newer than ``since``, then return :meth:`state`."""
        end = time.monotonic() + max(0.0, timeout)
        with self._lock:
            while self.version <= since:
                left = end - time.monotonic()
                if left <= 0:
                    break
                self._lock.wait(left)
            return self.state()
