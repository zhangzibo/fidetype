"""Full commits and prefix commits: one way to tell them apart, for every object that carries a commit.

A trust guard can commit a whole sentence (a **full commit**) or only the
first words of it (a **prefix commit**, ``commit_unit="prefix"``; see
docs/trust-guarantee.md section 10b and docs/typing-ui.md). A prefix commit
is certified like a full commit, but the sentence is not finished: the
words after the prefix were not sure, and the guard did not type them. An
app must show this, so that the user knows that the sentence is partial.

The mark is the boolean key ``complete``:

- ``complete = true``: a full commit. The committed text claims the whole
  sentence.
- ``complete = false``: a prefix commit. The committed text is only the
  first ``n_words_committed`` words of the guard's top candidate
  (``n_words_top1`` words).

Where the mark is:

=====================================  ==================================================
Object                                 Field
=====================================  ==================================================
:class:`fidetype.trust.TrustResult`    ``result.complete`` (None if not a commit)
NTS ``trust_decision`` event (COMMIT)  key ``complete`` (with ``n_words_committed``)
:class:`fidetype.live.runner.LiveDecision`  ``decision.complete``; ``as_dict()["complete"]``
streaming prefix result / events       ``complete`` (``fidetype.trust.stream_commit``)
=====================================  ==================================================

A streaming commit event (schema ``fidetype.stream-commit-event/0.1``) has
no ``action`` key: each event is one append-only commit.

Older decision logs and other producers can omit the key. Then
:func:`commit_extent` reads the other fields, in this order:

1. ``n_words_committed`` and ``n_words_top1``. A count that is present
   (not missing, not null) but is not a valid word count gives a prefix
   commit (fail-safe). A valid word count is an integer >= 0: an ``int``
   (not a ``bool``) or a whole, finite float such as ``4.0`` or ``1e300``.
   A string such as ``"5"``, a fraction such as ``5.5``, NaN, infinity, a
   negative number, a boolean, a list or an object is not valid. If both
   counts are valid: a prefix commit if fewer words were committed than
   the top candidate has, else a full commit. If only one count is there,
   the next rule applies.
2. ``commit_unit``: ``"prefix"`` (or any value other than ``"sentence"``)
   gives a prefix commit. The guard committed word prefixes, so the
   sentence may be partial.
3. Else a full commit: the meaning of a ``trust_decision`` COMMIT before
   prefix commits existed.

Fail-safe rule: when the mark is there but is not a boolean, a word count
is there but is not a valid word count, or a streaming commit or a
streaming result does not say that it is complete,
the commit is read as a **prefix** commit. An app then shows the sentence
as possibly not finished; it never claims a whole sentence that the guard
did not certify.

Use :func:`commit_extent` or :func:`is_prefix_commit` instead of reading
the fields by hand: they accept all the objects above. Use
:func:`mark_complete` to add the key to a decision event before you write
or send it.
"""

from __future__ import annotations

import math
import numbers
from typing import Any, Mapping

__all__ = ["FULL", "PREFIX", "commit_extent", "is_prefix_commit", "is_full_commit", "mark_complete",
           "describe_commit", "as_word_count", "has_invalid_word_count"]

#: :func:`commit_extent` of a commit that claims the whole sentence.
FULL = "full"
#: :func:`commit_extent` of a commit of only the first words of the sentence.
PREFIX = "prefix"

#: Schema of a streaming commit event (``fidetype.trust.stream_commit.STREAM_EVENT_SCHEMA``; copied here so
#: that this module does not import the streaming code).
STREAM_EVENT_SCHEMA = "fidetype.stream-commit-event/0.1"


def as_word_count(x: Any) -> int | None:
    """A valid word count (an integer >= 0), or None.

    An integer (not a boolean) or a whole, finite float. Whole floats such as
    ``1e300`` keep their exact value, so two counts compare exactly (the
    TypeScript SDK does the same for float literals).
    """
    if isinstance(x, bool):
        return None
    if isinstance(x, numbers.Integral):
        n = int(x)
    elif isinstance(x, numbers.Real):
        if not math.isfinite(x) or int(x) != x:  # NaN, infinity or not whole
            return None
        n = int(x)
    else:
        return None
    return n if n >= 0 else None


def has_invalid_word_count(event: Any) -> bool:
    """True if ``n_words_committed`` or ``n_words_top1`` is set (not None) but is not a valid word count.

    Such a commit is a prefix commit (:func:`commit_extent`), and nobody
    knows how many words the guard committed. A consumer must then send or
    type **no** words of it (withhold), not the whole ``shown[0]``.
    """
    if not isinstance(event, Mapping):
        return False
    return any(event.get(key) is not None and as_word_count(event.get(key)) is None
               for key in ("n_words_committed", "n_words_top1"))


def _event_extent(ev: Mapping[str, Any]) -> str | None:
    """The extent of a ``trust_decision`` or streaming commit dict (None if it is not a final text COMMIT)."""
    if ev.get("schema") == STREAM_EVENT_SCHEMA:
        # one append-only streaming commit: complete only if it says so (fail-safe)
        return FULL if ev.get("complete") is True else PREFIX
    if ev.get("type", "trust_decision") != "trust_decision":
        return None
    if ev.get("profile", "text") != "text" or ev.get("action") != "COMMIT" or ev.get("is_final") is False:
        return None
    c = ev.get("complete")
    if isinstance(c, bool):
        return FULL if c else PREFIX
    if c is not None:
        return PREFIX  # a mark that is not a boolean: do not claim the whole sentence
    if has_invalid_word_count(ev):
        return PREFIX  # a count that is not a valid word count: do not claim the whole sentence
    k, m = as_word_count(ev.get("n_words_committed")), as_word_count(ev.get("n_words_top1"))
    if k is not None and m is not None:
        return PREFIX if k < m else FULL
    unit = ev.get("commit_unit")
    if unit is not None and unit != "sentence":
        return PREFIX  # a prefix guard (or an unknown unit) without counts: the sentence may be partial
    return FULL


def commit_extent(obj: Any) -> str | None:
    """``"full"``, ``"prefix"``, or None if ``obj`` is not a commit.

    ``obj`` is a :class:`~fidetype.trust.TrustResult`, a streaming prefix
    result or a streaming commit event (``fidetype.trust.stream_commit``),
    a :class:`~fidetype.live.runner.LiveDecision`, or an NTS
    ``trust_decision`` event (a dict). A dict that is not a final text
    ``COMMIT`` (a preview, an offer, an intent or control decision) gives
    None. See the module docstring for the rules when the mark is missing.
    """
    if isinstance(obj, Mapping):
        return _event_extent(obj)
    action = getattr(obj, "action", None)
    if action is None:  # a streaming prefix result: text + complete
        if getattr(obj, "text", None) is None:
            return None
        return FULL if getattr(obj, "complete", None) is True else PREFIX  # fail-safe: unknown is not full
    if str(getattr(action, "value", action)).lower() != "commit":
        return None
    c = getattr(obj, "complete", None)
    if isinstance(c, bool):
        return FULL if c else PREFIX
    ev = getattr(obj, "event", None)
    if isinstance(ev, Mapping) and ev:
        return _event_extent({**ev, "action": "COMMIT", "is_final": True}) or FULL
    return FULL


def is_prefix_commit(obj: Any) -> bool:
    """True if ``obj`` is a prefix commit (see :func:`commit_extent`)."""
    return commit_extent(obj) == PREFIX


def is_full_commit(obj: Any) -> bool:
    """True if ``obj`` is a full commit (see :func:`commit_extent`)."""
    return commit_extent(obj) == FULL


def mark_complete(event: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of ``event`` with the key ``complete`` on a final text COMMIT or a streaming commit event.

    The value comes from :func:`commit_extent`. A full commit also gets
    ``n_words_committed`` when it has a committed text (``shown[0]``) and
    no count yet. Other events are copied unchanged. An existing boolean
    ``complete`` is kept; a ``complete`` that is not a boolean becomes
    ``false`` (fail-safe rule, module docstring).
    """
    out = dict(event)
    ext = _event_extent(out)
    if ext is None:
        return out
    out["complete"] = ext == FULL
    shown = out.get("shown")
    if "n_words_committed" not in out and isinstance(shown, list) and shown and isinstance(shown[0], str):
        if ext == FULL:
            out["n_words_committed"] = len(shown[0].split())
    return out


def describe_commit(obj: Any) -> str:
    """A short label in plain words: ``"full commit"``, ``"prefix commit (3 of 5 words)"`` or ``"no commit"``.

    A prefix commit with a word count that is not valid gives ``"prefix commit (word count not valid)"``.
    """
    ext = commit_extent(obj)
    if ext is None:
        return "no commit"
    if ext == FULL:
        return "full commit"
    if isinstance(obj, Mapping):
        ev: Mapping[str, Any] = obj
        raw_k = ev.get("n_words_committed")
    else:
        e = getattr(obj, "event", None)
        ev = e if isinstance(e, Mapping) else {}
        raw_k = getattr(obj, "n_words_committed", None)
        if raw_k is None:
            raw_k = ev.get("n_words_committed")
    if has_invalid_word_count({"n_words_committed": raw_k, "n_words_top1": ev.get("n_words_top1")}):
        return "prefix commit (word count not valid)"
    k, m = as_word_count(raw_k), as_word_count(ev.get("n_words_top1"))
    if k is not None and m is not None:
        return f"prefix commit ({k} of {m} words)"
    if k is not None:
        return f"prefix commit ({k} words)"
    return "prefix commit"
