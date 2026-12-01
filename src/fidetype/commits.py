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

Older decision logs and other producers can omit the key. Then
:func:`commit_extent` uses ``n_words_committed`` and ``n_words_top1`` if
both are there, and else reads the commit as full (the meaning of a
``trust_decision`` COMMIT before prefix commits existed).

Use :func:`commit_extent` or :func:`is_prefix_commit` instead of reading
the fields by hand: they accept all the objects above. Use
:func:`mark_complete` to add the key to a decision event before you write
or send it.
"""

from __future__ import annotations

from typing import Any, Mapping

__all__ = ["FULL", "PREFIX", "commit_extent", "is_prefix_commit", "is_full_commit", "mark_complete",
           "describe_commit"]

#: :func:`commit_extent` of a commit that claims the whole sentence.
FULL = "full"
#: :func:`commit_extent` of a commit of only the first words of the sentence.
PREFIX = "prefix"


def _as_int(x: Any) -> int | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    if x != x or int(x) != x:  # NaN or not whole
        return None
    return int(x)


def _event_extent(ev: Mapping[str, Any]) -> str | None:
    """The extent of a ``trust_decision`` dict (None if it is not a final text COMMIT)."""
    if ev.get("type", "trust_decision") != "trust_decision":
        return None
    if ev.get("profile", "text") != "text" or ev.get("action") != "COMMIT" or ev.get("is_final") is False:
        return None
    c = ev.get("complete")
    if isinstance(c, bool):
        return FULL if c else PREFIX
    k, m = _as_int(ev.get("n_words_committed")), _as_int(ev.get("n_words_top1"))
    if k is not None and m is not None:
        return PREFIX if k < m else FULL
    return FULL


def commit_extent(obj: Any) -> str | None:
    """``"full"``, ``"prefix"``, or None if ``obj`` is not a commit.

    ``obj`` is a :class:`~fidetype.trust.TrustResult`, a streaming prefix
    result (``fidetype.trust.stream_commit``), a
    :class:`~fidetype.live.runner.LiveDecision`, or an NTS
    ``trust_decision`` event (a dict). A dict that is not a final text
    ``COMMIT`` (a preview, an offer, an intent or control decision) gives
    None.
    """
    if isinstance(obj, Mapping):
        return _event_extent(obj)
    action = getattr(obj, "action", None)
    if action is None:  # a streaming prefix result: text + complete
        if getattr(obj, "text", None) is None:
            return None
        c = getattr(obj, "complete", None)
        return PREFIX if c is False else FULL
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
    """A copy of ``event`` with the key ``complete`` on a final text COMMIT.

    The value comes from :func:`commit_extent`. A full commit also gets
    ``n_words_committed`` when it has a committed text (``shown[0]``) and
    no count yet. Other events are copied unchanged. An existing boolean
    ``complete`` is kept.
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
    """A short label in plain words: ``"full commit"``, ``"prefix commit (3 of 5 words)"`` or ``"no commit"``."""
    ext = commit_extent(obj)
    if ext is None:
        return "no commit"
    if ext == FULL:
        return "full commit"
    if isinstance(obj, Mapping):
        k, m = _as_int(obj.get("n_words_committed")), _as_int(obj.get("n_words_top1"))
    else:
        ev = getattr(obj, "event", None) or {}
        k = _as_int(getattr(obj, "n_words_committed", None)) or _as_int(ev.get("n_words_committed"))
        m = _as_int(ev.get("n_words_top1")) if isinstance(ev, Mapping) else None
    if k is not None and m is not None:
        return f"prefix commit ({k} of {m} words)"
    if k is not None:
        return f"prefix commit ({k} words)"
    return "prefix commit"
