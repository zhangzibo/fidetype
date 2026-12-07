"""The filter and the state of the AAC bridge: only committed text gets through.

:func:`committed_segment` is the one gate. It turns a ``trust_decision``
event into a :class:`Segment`, or gives None. It gives a segment only for a
final text ``COMMIT`` with a non-blank committed text:

- ``is_final`` must be exactly ``true``. A preview (``is_final = false``) or
  an event without the key gives None. This is stricter than the NTS
  default on purpose: the bridge sends text to another program.
- ``OFFER``, ``OFFER_WORDS``, ``ASK`` and ``ABSTAIN`` give None. The
  choices of an offer are guesses; only the user may pick one.
- The extent comes from :func:`fidetype.commits.commit_extent`. A prefix
  commit gives a segment with ``partial = True``.
- Fail-safe: the segment never has more words than ``n_words_committed``.
  If ``shown[0]`` has more words than the count, the bridge cuts the text
  to the count and marks the segment partial.
- Fail-safe: a word count that is set but is not valid (for example the
  string ``"2"``, ``2.5``, infinity or a negative number; see
  :func:`fidetype.commits.has_invalid_word_count`) gives None. Nobody knows
  how many words the guard committed, so the bridge sends no words.

:class:`BridgeState` keeps the committed segments in order. Each segment
gets ``seq`` 1, 2, 3, ... A partial segment stays partial: a later segment
never completes it. The next commit is a new segment.
"""

from __future__ import annotations

import collections
import ipaddress
import threading
import time
from dataclasses import dataclass
from itertools import islice
from typing import Any, Callable, Mapping

from fidetype.commits import PREFIX, as_word_count, commit_extent, has_invalid_word_count

__all__ = ["SCHEMA", "DEFAULT_PARTIAL_MARKER", "Segment", "committed_segment", "licence_verdict", "is_loopback",
           "BridgeState"]

#: Schema name of every JSON object that the bridge serves.
SCHEMA = "fidetype.aac-bridge/0.1"
#: What the bridge adds to the display form (``shown``) of a partial segment.
DEFAULT_PARTIAL_MARKER = " …"
_DISPLAY_SEGMENTS = 5


def is_loopback(host: str) -> bool:
    """True for ``localhost`` and loopback IP addresses (127.0.0.0/8, ::1)."""
    h = (host or "").strip().strip("[]").lower().rstrip(".")
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class Segment:
    """One committed text that the bridge may send. ``partial``: a prefix commit (the sentence is not finished)."""

    text: str
    partial: bool
    n_words: int
    n_words_top1: int | None = None
    hypothesis_id: str | None = None
    seq: int = 0

    def shown(self, marker: str = DEFAULT_PARTIAL_MARKER) -> str:
        """The display form: the text, plus ``marker`` if the segment is partial."""
        return self.text + marker if self.partial else self.text

    def to_dict(self, marker: str = DEFAULT_PARTIAL_MARKER) -> dict[str, Any]:
        d: dict[str, Any] = {"seq": self.seq, "text": self.text, "partial": self.partial,
                             "shown": self.shown(marker), "n_words": self.n_words}
        if self.n_words_top1 is not None:
            d["n_words_top1"] = self.n_words_top1
        if self.hypothesis_id is not None:
            d["hypothesis_id"] = self.hypothesis_id
        return d


def committed_segment(ev: Any) -> Segment | None:
    """The committed text of one decision event, or None (module docstring)."""
    if not isinstance(ev, Mapping):
        return None
    if ev.get("type") != "trust_decision" or ev.get("is_final") is not True or ev.get("action") != "COMMIT":
        return None
    if ev.get("profile", "text") != "text":
        return None
    shown = ev.get("shown")
    if not isinstance(shown, list) or not shown or not isinstance(shown[0], str):
        return None
    words = shown[0].split()
    if not words:
        return None
    ext = commit_extent(ev)
    if ext is None or has_invalid_word_count(ev):  # an invalid count: the committed words are unknown (withhold)
        return None
    partial = ext == PREFIX
    k = as_word_count(ev.get("n_words_committed"))
    if k is not None:
        if k < 1:
            return None
        if len(words) > k:  # never send more words than the guard committed
            words = words[:k]
            partial = True
    m = as_word_count(ev.get("n_words_top1"))
    inp = ev.get("input")
    hid = inp.get("hypothesis_id") if isinstance(inp, Mapping) else None
    return Segment(text=" ".join(words), partial=partial, n_words=len(words),
                   n_words_top1=m if partial else None,
                   hypothesis_id=hid if isinstance(hid, str) else None)


def licence_verdict(ev: Mapping[str, Any], refuse_research_only: bool, unknown_licence: str = "pass") -> str | None:
    """None if the decision may go out, else the counter name of the refusal.

    ``refuse_research_only``: drop a decision whose ``input.research_only``
    is ``true``. ``unknown_licence``: ``"refuse"`` also drops a decision
    without the key (the same rule as the Collector's exporters).
    """
    if not refuse_research_only:
        return None
    inp = ev.get("input")
    ro = inp.get("research_only") if isinstance(inp, Mapping) else None
    if ro is True:
        return "research_only_refused"
    if not isinstance(ro, bool) and unknown_licence == "refuse":
        return "licence_unknown_refused"
    return None


class BridgeState:
    """The committed segments, in order, for the HTTP server and other sinks (thread-safe)."""

    def __init__(self, history: int = 1000, refuse_research_only: bool = False, unknown_licence: str = "pass",
                 marker: str = DEFAULT_PARTIAL_MARKER,
                 on_commit: Callable[[Mapping[str, Any], Segment], None] | None = None) -> None:
        if unknown_licence not in ("pass", "refuse"):
            raise ValueError("unknown_licence must be 'pass' or 'refuse'")
        self.refuse_research_only = bool(refuse_research_only)
        self.unknown_licence = unknown_licence
        self.marker = marker
        self.on_commit = on_commit
        self.segments: collections.deque[Segment] = collections.deque(maxlen=max(1, int(history)))
        self.seq = 0
        self.counts = {"decisions": 0, "sent_full": 0, "sent_partial": 0, "not_committed": 0,
                       "research_only_refused": 0, "licence_unknown_refused": 0, "bad_input": 0}
        self.source_status = "starting"
        self.last_time: float | None = None
        self.listeners: list[Callable[[Segment], None]] = []
        self._cond = threading.Condition()

    def offer(self, ev: Any) -> Segment | None:
        """Read one decision event. Return the new segment if the event is a commit that may go out."""
        with self._cond:
            if not isinstance(ev, Mapping):
                self.counts["bad_input"] += 1
                return None
            if ev.get("type") != "trust_decision":
                return None  # other event types are not decisions: not counted
            self.counts["decisions"] += 1
            refusal = licence_verdict(ev, self.refuse_research_only, self.unknown_licence)
            if refusal is not None:
                self.counts[refusal] += 1
                return None
            seg = committed_segment(ev)
            if seg is None:
                self.counts["not_committed"] += 1
                return None
            self.seq += 1
            seg = Segment(seg.text, seg.partial, seg.n_words, seg.n_words_top1, seg.hypothesis_id, self.seq)
            self.segments.append(seg)
            self.counts["sent_partial" if seg.partial else "sent_full"] += 1
            self.last_time = time.time()
            self._cond.notify_all()
            listeners = list(self.listeners)
        if self.on_commit is not None:
            self.on_commit(ev, seg)
        for fn in listeners:
            fn(seg)
        return seg

    def bad_input(self) -> None:
        with self._cond:
            self.counts["bad_input"] += 1

    def set_source_status(self, status: str) -> None:
        with self._cond:
            self.source_status = status
            self._cond.notify_all()

    def latest(self) -> dict[str, Any]:
        """The newest segment for a polling AAC app (empty texts before the first commit)."""
        with self._cond:
            seg = self.segments[-1] if self.segments else None
            out: dict[str, Any] = {"schema": SCHEMA, "seq": self.seq}
            if seg is None:
                out.update(text="", partial=False, shown="", n_words=0)
            else:
                out.update(seg.to_dict(self.marker))
                out["seq"] = self.seq
            return out

    def recent(self) -> dict[str, Any]:
        """Display the last five retained commits in reading order, with a boundary between segments."""
        with self._cond:
            newest_first = list(islice(reversed(self.segments), _DISPLAY_SEGMENTS))
            shown = " • ".join(seg.shown(self.marker) for seg in reversed(newest_first))
            return {"schema": SCHEMA, "seq": self.seq, "shown": shown}

    def since(self, after: int, wait_s: float = 0.0) -> dict[str, Any]:
        """The segments with ``seq > after``; waits up to ``wait_s`` for one if there is none yet."""
        deadline = time.monotonic() + max(0.0, wait_s)
        with self._cond:
            while self.seq <= after and time.monotonic() < deadline:
                self._cond.wait(timeout=max(0.0, deadline - time.monotonic()))
            segs = [s.to_dict(self.marker) for s in self.segments if s.seq > after]
            first = self.segments[0].seq if self.segments else self.seq + 1
            out: dict[str, Any] = {"schema": SCHEMA, "seq": self.seq, "segments": segs}
            if after + 1 < first and self.seq > after:
                out["missed"] = first - (after + 1)
            return out

    def health(self) -> dict[str, Any]:
        """Status and counters only: no text."""
        with self._cond:
            return {"schema": SCHEMA, "ok": True, "source": self.source_status, "seq": self.seq,
                    "counts": dict(self.counts)}
