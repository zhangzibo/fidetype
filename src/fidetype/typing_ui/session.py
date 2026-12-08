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

Check items (opt-in, off by default): give a :class:`CheckItems` with a ``rate`` above 0 as ``check_items``.
After a final decision, the session then starts a check item with probability ``rate``: the page shows a
prompted sentence, and the user copy-types it. The first final decision whose input segment starts after the
prompt was shown gets the check item (``Entry.check``), so its true text is known (label source
``prompted-truth``). The feedback file records it, and :mod:`fidetype.typing_ui.accept_audit` uses such items
to bound how many wrong commits users accept (docs/typing-ui.md, "Check items").

Link rule (:meth:`TypingSession._link_check`). The decision's ``input`` gives ``t_start`` and ``t_end`` on the
source clock. The session maps them to its own clock with ``offset = min(receive time - t_end)`` over the
decisions so far. A decoder needs time after ``t_end``, so this offset is too large by at least the smallest
decision latency, and the mapped start is never too early. Then:

* mapped start < prompt time: the segment started before the prompt. The decision is free use, and the check
  item waits for the next decision.
* mapped start >= prompt time + ``CheckItems.min_lead_s``: link ``sure``.
* else, or the decision has no input times, or the source cannot react to a prompt
  (:meth:`TypingSession.untrusted_checks`): link ``uncertain``. The item is kept, but the audit cannot trust it
  (the audit counts a committed one as a missed wrong commit).

An abstention or an offer with a ``sure`` link also uses up the check item: it is the decoder's answer to the
prompt. :meth:`TypingSession.clear` and a pause drop a waiting check item.
"""

from __future__ import annotations

import random
import secrets
import threading
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from fidetype.commits import PREFIX, as_word_count, commit_extent, has_invalid_word_count

__all__ = ["Entry", "TypingSession", "ActionError", "STATE_SCHEMA", "CheckItems", "DEFAULT_CHECK_SENTENCES"]

STATE_SCHEMA = "fidetype.typing-ui-state/0.1"

#: Entry kinds.
KINDS = ("full", "prefix", "offer", "abstain")
#: Entry states. ``new``: as the guard decided (a full commit is typed, a prefix is partial, an offer waits).
STATES = ("new", "accepted", "corrected", "deleted")

_OFFER_ACTIONS = ("OFFER", "OFFER_WORDS", "ASK")


#: Short everyday sentences for check items (our own list). Give your own with ``CheckItems(sentences=...)``.
DEFAULT_CHECK_SENTENCES = (
    "i would like a glass of water", "please open the window", "can you call my sister", "i am feeling tired today",
    "turn the music down a little", "what time is it now", "i need help with my phone", "thank you for coming",
    "the food is very good", "please close the door", "i want to go outside", "can we talk later",
    "my back hurts a bit", "where are my glasses", "it is too cold in here", "i will read the news",
)


@dataclass(frozen=True)
class CheckItems:
    """Check-item mode of a session (module docstring). ``rate`` = 0 (the default) turns it off.

    ``rate``: the probability that a check item starts after a final decision (0 to 1). ``sentences``: the prompts,
    picked at random. ``seed``: the seed of the random choices (None: a new seed each run). ``min_lead_s``: a
    segment must start at least this many seconds after the prompt for a ``sure`` link (module docstring, link
    rule). It covers the smallest decision latency, which the clock mapping cannot see.
    """

    rate: float = 0.0
    sentences: Sequence[str] = DEFAULT_CHECK_SENTENCES
    seed: int | None = None
    min_lead_s: float = 0.5

    def __post_init__(self) -> None:
        if isinstance(self.rate, bool) or not isinstance(self.rate, (int, float)) or not 0.0 <= self.rate <= 1.0:
            raise ValueError("the check-item rate must be a number from 0 to 1")
        if isinstance(self.min_lead_s, bool) or not isinstance(self.min_lead_s, (int, float)) \
                or not math.isfinite(self.min_lead_s) or self.min_lead_s < 0:
            raise ValueError("min_lead_s must be a number >= 0")
        clean = tuple(" ".join(t.split()) for t in self.sentences if isinstance(t, str) and t.strip())
        if self.rate > 0 and not clean:
            raise ValueError("check items need at least one sentence")
        object.__setattr__(self, "sentences", clean)

    @property
    def on(self) -> bool:
        return self.rate > 0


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
    #: The check item of this decision (``id``, ``prompt``, ``t``, ``link``: ``sure`` or ``uncertain``,
    #: ``lead_s``: mapped segment start - prompt time, or None), or None for a decision of free use.
    check: dict[str, Any] | None = None
    display_order: list[int] | None = None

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
        if self.display_order is None:
            del d["display_order"]
        d.update(partial=self.partial, needs_user=self.needs_user, label=self.label())
        return d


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

    def __init__(self, max_entries: int = 2000, feedback: Any = None,
                 check_items: CheckItems | None = None, clock: Any = time.time, offer_ranking: Any = None) -> None:
        self._lock = threading.Condition()
        self.offer_ranking = offer_ranking
        if offer_ranking is not None and check_items is not None and check_items.on:
            offer_ranking.revoke()
        self.entries: list[Entry] = []
        self.max_entries = int(max_entries)
        #: The decoder's uncommitted guesses (from ``is_final = false`` decisions or hypotheses).
        self.candidates: list[str] = []
        self.version = 0
        self.content_version = 0  # Last change to anything other than the decoder guesses.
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
        #: Check-item mode (None or rate 0: off), the check item that waits for the next final decision, and counts.
        self.check_items = check_items if check_items is not None and check_items.on else None
        self.check: dict[str, Any] | None = None
        self.checks_done = 0
        self.checks_skipped = 0
        self._check_rng = random.Random(self.check_items.seed if self.check_items is not None else None)
        self._check_prefix = secrets.token_hex(3)
        self._check_n = 0
        #: Check items dropped by clear() or a pause, and the reason of untrusted links (None: links are checked).
        self.checks_dropped = 0
        self._untrusted: str | None = None
        #: min(receive time - input t_end) over final decisions: the source clock on the session clock.
        self._offset: float | None = None
        #: The session clock (seconds; tests give a fake one). Prompt times and receive times use it.
        self.clock = clock

    # --- source side ------------------------------------------------------------------------

    def _bump(self, *, candidates_only: bool = False) -> None:
        self.version += 1
        if not candidates_only:
            self.content_version = self.version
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
                self._bump(candidates_only=True)

    def add_decision(self, event: Mapping[str, Any], reason: str | None = None, *,
                     input_clock: Callable[[], float] | None = None) -> Entry | None:
        """Add one ``trust_decision`` event. Returns the new entry, or None.

        A preview (``is_final = false``) only updates :attr:`candidates`.
        Intent and control decisions are skipped (counted in
        :attr:`skipped`). ``reason`` replaces the decision's ``reason``
        (for example the plain-words reason of a
        :class:`~fidetype.trust.TrustResult`). A local acquisition client may pass the actual
        monotonic clock callable that stamped the input segment. Only the same callable
        configured as the session clock permits a direct comparison with the prompt time.
        Leave it unset for replay, reconstructed times or external clock domains.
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
                  p_top1=_float_or_none(event.get("p_top1")), config_id=event.get("config_id"), t=self.clock())
        if event.get("session") is not None or event.get("utterance") is not None:
            e.utterance = f"{event.get('session', '')}#{event.get('utterance', '')}"
        if action == "COMMIT":
            ext = commit_extent(dict(event))
            total = as_word_count(event.get("n_words_top1"))
            e.kind = "prefix" if ext == PREFIX else "full"
            if "shown" not in event:
                e.text_hidden = True
                e.committed = None
            elif has_invalid_word_count(event):
                # A word count that is not valid: nobody knows how many words were committed. Type none.
                e.kind = "abstain"
            else:
                # The committed text is shown[0] itself. Do not take it from the filtered list: a blank
                # shown[0] would let the next string be typed. A blank COMMIT (TD-9 forbids it in 1.x)
                # types nothing.
                raw = event.get("shown")
                first = raw[0] if isinstance(raw, list) and raw else None
                words = first.split() if isinstance(first, str) else []
                # Never show more words than the guard committed (as the AAC bridge and @fidetype/react do).
                k = as_word_count(event.get("n_words_committed"))
                if k is not None and len(words) > k:
                    # the label counts the words of shown[0], so it never says "first 1 of 1 words" for a cut
                    total = max(total or 0, len(words))
                    words = words[:k]
                    e.kind = "prefix"
                if words:
                    e.committed = " ".join(words)
                else:
                    e.kind = "abstain"  # blank text or a count of 0: type nothing
            e.text = e.committed or ""
            if e.kind == "abstain":  # withheld: no words committed, no counts (as committed is None)
                e.n_words_committed = e.n_words_top1 = None
            else:
                e.n_words_committed = (len(e.committed.split()) if e.committed
                                       else as_word_count(event.get("n_words_committed")))  # text hidden
                e.n_words_top1 = total
        elif action in _OFFER_ACTIONS:
            if shown:
                e.kind = "offer"
                e.choices = shown
                if "offer_display_order" in event:
                    from fidetype.trust.offer_provider import display_order

                    e.display_order = display_order(event, event["offer_display_order"])
            elif "shown" not in event:
                e.kind, e.text_hidden = "offer", True
        with self._lock:
            e.id = self._next_id
            self._next_id += 1
            link, lead = self._link_check(e, event, input_clock)
            if link is not None:
                e.check, self.check = {**self.check, "link": link, "lead_s": lead}, None
                self.checks_done += 1
            elif self.check is not None:
                pass  # the segment started before the prompt: free use; the check item waits
            elif self.check_items is not None and self._check_rng.random() < self.check_items.rate:
                self._new_check()
            self.entries.append(e)
            if len(self.entries) > self.max_entries:
                del self.entries[: len(self.entries) - self.max_entries]
            guesses, self.candidates = self.candidates, []
            if self.feedback is not None:
                self._write_feedback(self.feedback.on_decision, e, event, guesses)
            self._bump()
        return e

    def _link_check(self, e: Entry, event: Mapping[str, Any],
                    input_clock: Callable[[], float] | None) -> tuple[str | None, float | None]:
        """The link of the waiting check item to the decision ``e`` (lock held; module docstring, link rule).

        Returns ``(link, lead_s)``: link ``sure``, ``uncertain``, or None (no check item waits, or the decision's
        segment started before the prompt). Also updates the clock offset.
        """
        inp = event.get("input")
        t0 = _float_or_none(inp.get("t_start")) if isinstance(inp, Mapping) else None
        t1 = _float_or_none(inp.get("t_end")) if isinstance(inp, Mapping) else None
        if t0 is not None and t1 is not None and math.isfinite(t0) and math.isfinite(t1) and t0 <= t1:
            if input_clock is None:
                off = e.t - t1
                self._offset = off if self._offset is None else min(self._offset, off)
        else:
            t0 = None
        if self.check is None:
            return None, None
        if t0 is None:
            return "uncertain", None
        lead_min = self.check_items.min_lead_s if self.check_items is not None else CheckItems.min_lead_s
        prompt = self.check["t"]
        if input_clock is not None:
            if input_clock is not self.clock or input_clock is time.time or t1 > e.t:
                return "uncertain", None
            lead = t0 - prompt
            if lead < 0:
                return None, None
            clears_cutoff = lead >= lead_min
        else:
            mapped = t0 + self._offset
            lead = mapped - prompt
            # Delivery delay is unknown. Greater precision alone cannot upgrade a link.
            legacy_lead = round(mapped - round(prompt, 3), 4)
            if legacy_lead < 0:
                return None, None
            clears_cutoff = min(lead, legacy_lead) >= lead_min
        if self._untrusted is not None:
            return "uncertain", round(lead, 4)
        return ("sure" if clears_cutoff else "uncertain"), round(lead, 4)

    def untrusted_checks(self, why: str) -> None:
        """Mark every later check-item link ``uncertain`` (for example: the source cannot react to a prompt)."""
        with self._lock:
            self._untrusted = str(why) or "untrusted"
            self._bump()

    def _drop_check(self, why: str) -> None:
        """Drop the waiting check item (lock held): after clear() or a pause, its link is not sure."""
        if self.check is not None:
            self.check = None
            self.checks_dropped += 1
            self.actions.append({"entry": None, "op": "drop_check", "why": why, "t": round(self.clock(), 3)})

    def _new_check(self, prompt: str | None = None) -> dict[str, Any]:
        """Start a check item (lock held)."""
        if prompt is None:
            sentences = self.check_items.sentences if self.check_items is not None else DEFAULT_CHECK_SENTENCES
            prompt = self._check_rng.choice(list(sentences))
        self._check_n += 1
        self.check = {"id": f"{self._check_prefix}-{self._check_n}", "prompt": " ".join(prompt.split()),
                      "t": self.clock()}
        return dict(self.check)

    def start_check(self, prompt: str | None = None) -> dict[str, Any]:
        """Show a check item now (``prompt``, or a random sentence of the mode). The next final decision whose segment
        starts after now gets it (module docstring, link rule)."""
        if prompt is not None and (not isinstance(prompt, str) or not prompt.strip()):
            raise ActionError("the check sentence is empty")
        with self._lock:
            self.disable_offer_ranking()
            c = self._new_check(prompt)
            self._bump()
            return c

    def disable_offer_ranking(self) -> None:
        with self._lock:
            if self.offer_ranking is not None:
                self.offer_ranking.revoke()
                self._bump()

    def skip_check(self) -> bool:
        """Drop the waiting check item (the user did not type it). Returns True if there was one."""
        with self._lock:
            if self.check is None:
                return False
            self.check = None
            self.checks_skipped += 1
            self.actions.append({"entry": None, "op": "skip_check", "t": round(self.clock(), 3)})
            self._bump()
            return True

    def check_status(self) -> dict[str, Any]:
        """For the page: is the mode on, its rate, the waiting prompt (or None), and counts."""
        c = self.check_items
        return {"on": c is not None, "rate": c.rate if c is not None else 0.0,
                "prompt": self.check["prompt"] if self.check is not None else None,
                "id": self.check["id"] if self.check is not None else None,
                "done": self.checks_done, "skipped": self.checks_skipped, "dropped": self.checks_dropped}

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
            self.actions.append({"entry": e.id, "op": op, "kind": e.kind, "t": round(self.clock(), 3),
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
        """Pause or resume. A pause drops the waiting check item: the user may type during the pause."""
        with self._lock:
            self.paused = bool(paused)
            if self.paused:
                self._drop_check("pause")
            self._bump()

    def clear(self) -> None:
        """Remove every entry (a new page of text) and drop the waiting check item. The action log stays."""
        with self._lock:
            self.entries = []
            self.candidates = []
            self._drop_check("clear")
            self.actions.append({"entry": None, "op": "clear", "t": round(self.clock(), 3)})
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
            return {"schema": STATE_SCHEMA, "version": self.version, "content_version": self.content_version,
                    "source": dict(self.source),
                    **({"offer_provider": self.offer_ranking.provider.identity}
                       if self.offer_ranking is not None and self.offer_ranking.active else {}),
                    "paused": self.paused, "candidates": list(self.candidates),
                    "entries": [e.to_dict() for e in self.entries], "text": self.text(), "counts": self.counts(),
                    "feedback": self.feedback_status(), "check": self.check_status()}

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
