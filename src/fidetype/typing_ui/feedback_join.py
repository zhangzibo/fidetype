"""Join typing-page feedback rows to the decoder output they came from (strict; local files only).

An export row of :mod:`fidetype.typing_ui.feedback` holds only the texts that
the page saw. A real recalibration needs the decoder's own scores. This
module finds them: it joins each row, through its ``ref`` (``session``,
``seq``, ``utterance``, ``input``), to exactly one decoder output in one of
three sources.

Sources
-------

:func:`stream_source`
    An NTS input stream file (JSON Lines) written by ``fidetype live --out``
    or by the collector. A file containing several complete, consecutive
    streams needs a distinct header ``meta["stream.id"]`` for each stream
    and a matching ``input.stream_id`` on the feedback row. Hypothesis records
    give a scored n-best list (``input_kind="nbest"``); the frames of a segment give
    a ``(T, V)`` matrix of log-probabilities (``input_kind="logits"``).
:func:`decision_log_source`
    A decision log (``fidetype live --decisions-out``). It is used only if a
    decision carries the scored n-best list under the key ``nbest``. The
    decision logs of ``fidetype live`` do not (they carry ``shown``, the
    texts, and no scores): use the stream file for them.
:func:`nbest_store_source`
    A stored n-best file (schema :data:`STORE_SCHEMA`, one JSON line per
    utterance; :func:`store_record` writes one). Use it for a decoder that
    writes no NTS stream.

Join keys (strongest first)
---------------------------

``hash``
    ``input.hypothesis_sha256`` (or ``input.sha256``) equals the SHA-256 of
    the canonical JSON of a hypothesis record that the join reads (sorted
    keys, compact separators, ensure_ascii false; not the raw line bytes).
    Extra keys of ``input`` (``hypothesis_id``, ``stream_id``) must agree too.
``frames``
    ``input.frame_range`` and ``input.t_range``: the segment of the stream
    with the same number of frames and the same first and last frame times.
    It is strong only with ``input.stream_id``.
``decision``
    A decision of a decision log with the same ``session``, ``seq``,
    ``utterance`` and ``input`` as the row, when the decision carries no
    hypothesis record to hash. The hash in ``input`` is not checked: weak.
``id``
    ``input.stream_id`` with ``input.hypothesis_id``; or, in a stored n-best
    file without a record, ``session``, ``seq`` and ``utterance``. Session
    names can repeat over runs (``default``), so this key is weak.
``recording+hypothesis``
    A recording's marked, random stream ID and a matching hypothesis ID identify one decoder output.

Strict rules
------------

- A row with no true text is not a calibration row (``no_label``).
- A row whose ``ref`` gives no usable key is refused (``no_ref``,
  ``weak_key``, ``unsupported_input``).
- A row that matches no decoder output (``no_match``), or more than one over
  all sources (``ambiguous``), is refused. Nothing is guessed.
- The texts that the page showed must be in the joined n-best list: the
  committed text of a full commit, the words of a prefix commit as the first
  words of an n-best text, and each choice of an offer. Else the row is
  refused (``text_mismatch``). For a ``(T, V)`` matrix, the check needs your
  ``decode_fn`` (else ``no_text_check``).
- A row that showed no text (an abstention, or a decision log without text)
  has nothing to check. It is kept only with a strong key (``hash``, or
  ``frames`` with a stream id, or ``recording+hypothesis``); else it is refused (``no_text_check``).
- All joined inputs have one kind (``kind``, default ``"nbest"``); a row of
  the other kind is refused (``kind_mismatch``).
- A stored n-best line (or a decision) that carries a hypothesis record must
  give the same n-best list (texts and scores) as that record; else the hash
  does not cover the scores and the row is refused (``record_mismatch``).

Each refusal is counted in the report, with the row id (no text). The report
gives the join rate: joined rows / rows with a true text.

Limits: the join proves that the decoder output is the one the decision
used. It does not make the labels right, and it does not remove the
selection bias of feedback rows (:data:`fidetype.typing_ui.feedback.SELECTION_WARNING`).

Command line: ``python -m fidetype.typing_ui.feedback_join --help``. Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np

from fidetype.writer import is_recording_id

__all__ = ["STORE_SCHEMA", "JOINED_SCHEMA", "REASONS", "Candidate", "stream_source", "decision_log_source",
           "nbest_store_source", "store_record", "make_lookup", "Lookup", "join", "JoinResult", "stream_nbests",
           "hypothesis_sha256", "main"]

STORE_SCHEMA = "fidetype.nbest-store/0.1"
JOINED_SCHEMA = "fidetype.typing-joined/0.1"

#: Why a row was left out of the join.
REASONS = ("no_label", "no_ref", "weak_key", "unsupported_input", "no_match", "ambiguous", "kind_mismatch",
           "no_nbest", "text_mismatch", "no_text_check", "record_mismatch")

#: n-best item keys that :func:`fidetype.trust.calibrate` reads (fidetype.adapters.text_nbest.normalise_item).
_ITEM_KEYS = ("text", "score", "char_confidences", "logp_acoustic", "logp_lm", "spans")


def _norm(s: Any) -> str:
    return " ".join(str(s or "").split())


def hypothesis_sha256(ev: Mapping[str, Any]) -> str:
    """SHA-256 of an event as canonical JSON (sorted keys, no spaces, UTF-8): the ``hypothesis_sha256`` of NTS 6.1.1."""
    obj = {k: v for k, v in ev.items() if k != "_line"}
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _items(nbest: Any) -> list[dict[str, Any]] | None:
    """A scored n-best list as dicts with the keys that calibrate() reads; None if it is not one."""
    if not isinstance(nbest, list) or not nbest:
        return None
    out = []
    for it in nbest:
        if not isinstance(it, Mapping) or not isinstance(it.get("text"), str):
            return None
        sc = it.get("score")
        if isinstance(sc, bool) or not isinstance(sc, (int, float)) or not math.isfinite(float(sc)):
            return None  # a list without scores is what the page already has: not a decoder output
        out.append({k: it[k] for k in _ITEM_KEYS if it.get(k) is not None})
    return out


def _record_problem(nbest: Any, hyp: Any) -> str | None:
    """``"record_mismatch"`` if a scored n-best list disagrees (texts or scores) with the record's own n-best."""
    if not isinstance(hyp, Mapping):
        return None
    a, b = _items(nbest), _items(hyp.get("nbest"))
    if a is None:
        return None  # no scored list at all: the join refuses it as no_nbest
    if b is None or [(x["text"], float(x["score"])) for x in a] != [(x["text"], float(x["score"])) for x in b]:
        return "record_mismatch"
    return None


@dataclass
class Candidate:
    """One decoder output that a row can join to."""

    source: str
    kind: str  # "nbest" or "logits"
    value: Any  # list of n-best dicts, or a (T, V) float64 matrix
    strength: str  # key reported for the match
    where: str  # file name and record (no text)
    problem: str | None = None  # a refusal reason found by the source (for example "record_mismatch")

    def texts(self) -> list[str]:
        return [_norm(it["text"]) for it in self.value] if self.kind == "nbest" else []


class _Source:
    name = "source"

    def __init__(self) -> None:
        #: Notes about the files (no text): skipped lines, files refused as a whole.
        self.notes: list[str] = []

    def match(self, row: Mapping[str, Any]) -> tuple[list[Candidate], str | None]:
        """The candidates of ``row``; or ([], reason) when the ref gives no usable key for this source."""
        raise NotImplementedError


def _read_jsonl(path: Path, notes: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if isinstance(d, dict):
                out.append(d)
            else:
                bad += 1
    if bad:
        notes.append(f"{path.name}: {bad} lines were not JSON objects")
    return out


def _input(row: Mapping[str, Any]) -> Mapping[str, Any] | None:
    ref = row.get("ref")
    inp = ref.get("input") if isinstance(ref, Mapping) else None
    return inp if isinstance(inp, Mapping) else None


def _sha_of(inp: Mapping[str, Any]) -> str | None:
    s = inp.get("hypothesis_sha256") or inp.get("sha256")
    return s if isinstance(s, str) and len(s) == 64 else None


def _has_recording_key(inp: Mapping[str, Any]) -> bool:
    return (inp.get("kind") == "hypothesis" and inp.get("stream_id_kind") == "recording"
            and is_recording_id(inp.get("stream_id")) and isinstance(inp.get("hypothesis_id"), str)
            and bool(inp["hypothesis_id"].strip()))


# ---------------------------------------------------------------------------
# (a) NTS stream files
# ---------------------------------------------------------------------------


@dataclass
class _Hyp:
    file: str
    stream_id: str | None
    id: str | None
    sha: str
    nbest: list[dict[str, Any]] | None
    line: int
    multi_stream: bool


@dataclass
class _Seg:
    file: str
    stream_id: str | None
    t0: float
    t1: float
    n: int
    rows: list[np.ndarray] = field(repr=False)
    multi_stream: bool


def _stream_sections(evs: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Find input boundaries before indexing any scores. Collector output decisions have no input frames."""
    from fidetype.collector.exporters import DECISION_TYPES

    sections = []
    start = None
    for i, event in enumerate(evs):
        kind = event.get("type")
        if not isinstance(kind, str):
            raise ValueError("missing event type")
        if kind in DECISION_TYPES:
            continue
        if kind == "header":
            if start is not None:
                raise ValueError("overlapping or incomplete stream sections")
            start = i
        elif start is None:
            raise ValueError("input event outside a stream section")
        elif kind == "end":
            sections.append((start, i + 1))
            start = None
    if start is not None:
        if sections:
            raise ValueError("incomplete final stream in multi-stream file")
        sections.append((start, len(evs)))  # A single recording can still be open.
    if not sections:
        raise ValueError("no stream header")
    return sections


class _StreamSource(_Source):
    name = "stream"

    def __init__(self, paths: Iterable[str | os.PathLike[str]], *, final_only: bool = False) -> None:
        super().__init__()
        self.hyps: list[_Hyp] = []
        self.segs: list[_Seg] = []
        for p in dict.fromkeys(Path(x).resolve() for x in paths):  # the same file twice counts once
            self._load(p, final_only)

    def _load(self, p: Path, final_only: bool) -> None:
        read_notes: list[str] = []
        try:
            evs = _read_jsonl(p, read_notes)
        except UnicodeDecodeError:
            self.notes.append(f"{p.name}: invalid UTF-8 (file not used)")
            return
        if read_notes:
            self.notes.extend(f"{note} (file not used)" for note in read_notes)
            return
        try:
            sections = _stream_sections(evs)
        except ValueError as exc:
            self.notes.append(f"{p.name}: {exc} (file not used)")
            return
        ids = []
        for i, _ in sections:
            meta = evs[i].get("meta")
            sid = meta.get("stream.id") if isinstance(meta, Mapping) else None
            ids.append(sid if isinstance(sid, str) else None)
        multi = len(sections) > 1
        if multi:
            if any(not sid or not sid.strip() for sid in ids) or len(set(ids)) != len(ids):
                self.notes.append(f"{p.name}: missing or repeated header stream.id (file not used)")
                return
            self.notes.append(f"{p.name}: {len(sections)} streams; each row needs input.stream_id")
        for (start, end), sid in zip(sections, ids):
            self._load_section(p, evs, start, end, sid, multi, final_only)

    def _load_section(self, p: Path, evs: list[dict[str, Any]], start: int, end: int, sid: str | None,
                      multi: bool, final_only: bool) -> None:
        cur: list[np.ndarray] = []
        times: list[float] = []
        location = f"{p.name}:{start + 1}" if multi else p.name

        def close() -> None:
            if cur:
                self.segs.append(_Seg(location, sid, times[0], times[-1], len(cur), list(cur), multi))
            cur.clear()
            times.clear()

        for i in range(start, end):
            e = evs[i]
            t = e.get("type")
            if t == "hypothesis" and (not final_only or e.get("is_final") is True):
                self.hyps.append(_Hyp(p.name, sid, e.get("id") if isinstance(e.get("id"), str) else None,
                                      hypothesis_sha256(e), _items(e.get("nbest")), i, multi))
            elif t == "frame" and isinstance(e.get("log_probs"), list) and isinstance(e.get("t"), (int, float)):
                cur.append(np.array([-math.inf if v is None else float(v) for v in e["log_probs"]], np.float64))
                times.append(float(e["t"]))
            elif t in ("segment_end", "end", "lsl_status"):
                close()  # an lsl_status (gap or loss) drops the open utterance, as the trust layer does
        close()

    def match(self, row: Mapping[str, Any]) -> tuple[list[Candidate], str | None]:
        inp = _input(row)
        if inp is None:
            return [], "no_ref"
        sid = inp.get("stream_id") if isinstance(inp.get("stream_id"), str) else None
        kind = inp.get("kind")
        if kind == "hypothesis":
            sha, hid = _sha_of(inp), inp.get("hypothesis_id")
            if sha:
                hs, strength = [h for h in self.hyps if h.sha == sha], "hash"
            elif isinstance(hid, str) and sid:
                hs = [h for h in self.hyps if h.id == hid]
                strength = "recording+hypothesis" if _has_recording_key(inp) else "id"
            else:
                return [], "weak_key"
            if isinstance(hid, str):
                hs = [h for h in hs if h.id == hid]
            if sid:
                hs = [h for h in hs if h.stream_id == sid]
            return [Candidate(self.name, "nbest", h.nbest, strength, f"{h.file}:{h.line + 1}",
                              "weak_key" if h.multi_stream and not sid else None) for h in hs], None
        if kind == "frames":
            fr, tr = inp.get("frame_range"), inp.get("t_range")
            if not (isinstance(fr, list) and len(fr) == 2 and isinstance(tr, list) and len(tr) == 2
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in [*fr, *tr])):
                return [], "weak_key"
            n = int(fr[1]) - int(fr[0])
            ss = [s for s in self.segs if s.n == n and math.isclose(s.t0, tr[0], rel_tol=0, abs_tol=1e-9)
                  and math.isclose(s.t1, tr[1], rel_tol=0, abs_tol=1e-9)]
            if sid:
                ss = [s for s in ss if s.stream_id == sid]
            strength = "frames+stream" if sid else "frames"
            return [Candidate(self.name, "logits", np.stack(s.rows), strength, f"{s.file}@{s.t0:g}s",
                              "weak_key" if s.multi_stream and not sid else None)
                    for s in ss], None
        return [], "unsupported_input"


def stream_source(*paths: str | os.PathLike[str], final_only: bool = False) -> _StreamSource:
    """NTS streams from the live decoder or collector. With final_only, skip preview hypotheses."""
    return _StreamSource(paths, final_only=final_only)


def stream_nbests(path: str | os.PathLike[str], final_only: bool = True) -> list[list[dict[str, Any]]]:
    """The scored n-best lists of a stream file, in order (for example ``null_inputs`` from a no-signal run)."""
    out = []
    for e in _read_jsonl(Path(path), []):
        if e.get("type") == "hypothesis" and (e.get("is_final") is True or not final_only):
            it = _items(e.get("nbest"))
            if it is not None:
                out.append(it)
    return out


# ---------------------------------------------------------------------------
# (b) decision logs
# ---------------------------------------------------------------------------


class _DecisionLogSource(_Source):
    name = "decision log"

    def __init__(self, paths: Iterable[str | os.PathLike[str]]) -> None:
        super().__init__()
        self.events: list[tuple[str, int, dict[str, Any]]] = []
        for p in dict.fromkeys(Path(x).resolve() for x in paths):
            evs = [(p.name, i, e) for i, e in enumerate(_read_jsonl(p, self.notes))
                   if e.get("type") == "trust_decision" and e.get("is_final") is True]
            self.events += evs
            if not any(isinstance(e.get("nbest"), list) for _, _, e in evs):
                self.notes.append(f"{p.name}: no decision carries a scored n-best list (key nbest); "
                                  "use the stream file instead")

    def match(self, row: Mapping[str, Any]) -> tuple[list[Candidate], str | None]:
        inp = _input(row)
        ref = row.get("ref") or {}
        if inp is None:
            return [], "no_ref"
        sha = _sha_of(inp)
        if not (sha or inp.get("stream_id")):
            return [], "weak_key"
        out = []
        for f, i, e in self.events:
            if (e.get("session"), e.get("seq"), e.get("utterance")) != (ref.get("session"), ref.get("seq"),
                                                                       ref.get("utterance")):
                continue
            if e.get("input") != dict(inp):
                continue
            h = e.get("hypothesis")
            if isinstance(h, Mapping) and sha:
                if hypothesis_sha256(h) != sha:
                    continue  # the record that the decision carries is not the one its input names
                # the hash is checked: the key is strong if the scored list is the record's own list
                out.append(Candidate(self.name, "nbest", _items(e.get("nbest")), "hash", f"{f}:{i + 1}",
                                     _record_problem(e.get("nbest"), h)))
            else:
                strength = "decision" if sha else "id"
                problem = None
                if not sha and _has_recording_key(inp):
                    if isinstance(h, Mapping) and h.get("id") != inp["hypothesis_id"]:
                        continue
                    strength = "recording+hypothesis"
                    problem = _record_problem(e.get("nbest"), h)
                out.append(Candidate(self.name, "nbest", _items(e.get("nbest")), strength, f"{f}:{i + 1}",
                                     problem))
        return out, None


def decision_log_source(*paths: str | os.PathLike[str]) -> _Source:
    """Source (b): decision logs whose decisions carry the scored n-best list (key ``nbest``).

    The decision logs of ``fidetype live --decisions-out`` carry no scores: every row then gets ``no_nbest``.
    """
    return _DecisionLogSource(paths)


# ---------------------------------------------------------------------------
# (c) stored n-best files
# ---------------------------------------------------------------------------


def store_record(nbest: Sequence[Mapping[str, Any]], *, session: str | None = None, seq: int | None = None,
                 utterance: int | None = None, stream_id: str | None = None,
                 hypothesis: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """One line of a stored n-best file (:data:`STORE_SCHEMA`).

    ``nbest``: the decoder's scored n-best list (dicts with ``text`` and ``score``). ``hypothesis``: the NTS
    hypothesis record the trust guard decided on, if there is one; its SHA-256 is then the join key (strong),
    and its own n-best list must equal ``nbest`` (texts and scores; else the join refuses ``record_mismatch``).
    Without it, the key is ``session``, ``seq`` and ``utterance`` of the decision (weak).
    """
    rec: dict[str, Any] = {"schema": STORE_SCHEMA, "session": session, "seq": seq, "utterance": utterance,
                           "stream_id": stream_id, "nbest": [dict(it) for it in nbest]}
    if hypothesis is not None:
        rec["hypothesis"] = dict(hypothesis)
    return rec


class _StoreSource(_Source):
    name = "n-best store"

    def __init__(self, paths: Iterable[str | os.PathLike[str]]) -> None:
        super().__init__()
        self.recs: list[tuple[str, int, dict[str, Any], str | None]] = []
        for p in dict.fromkeys(Path(x).resolve() for x in paths):
            for i, r in enumerate(_read_jsonl(p, self.notes)):
                if r.get("schema") != STORE_SCHEMA:
                    continue
                h = r.get("hypothesis")
                self.recs.append((p.name, i, r, hypothesis_sha256(h) if isinstance(h, Mapping) else None))

    def match(self, row: Mapping[str, Any]) -> tuple[list[Candidate], str | None]:
        inp = _input(row) or {}
        ref = row.get("ref") or {}
        sha, sid, hid = _sha_of(inp), inp.get("stream_id"), inp.get("hypothesis_id")
        out = []
        if sha:
            for f, i, r, rs in self.recs:
                h = r.get("hypothesis") or {}
                if rs == sha and (not hid or h.get("id") == hid) and (not sid or r.get("stream_id") == sid):
                    # the hash covers r["hypothesis"]: the returned n-best must be that record's own list
                    out.append(Candidate(self.name, "nbest", _items(r.get("nbest")), "hash", f"{f}:{i + 1}",
                                         _record_problem(r.get("nbest"), h)))
            return out, None
        key = (ref.get("session"), ref.get("seq"), ref.get("utterance"))
        recording = _has_recording_key(inp)
        has_key = isinstance(key[0], str) and all(isinstance(k, int) and not isinstance(k, bool) for k in key[1:])
        if not (recording or has_key):
            return [], "weak_key"
        for f, i, r, rs in self.recs:
            if sid and r.get("stream_id") != sid:
                continue
            h = r.get("hypothesis")
            if recording and isinstance(h, Mapping):
                if h.get("id") != hid:
                    continue
                strength = "recording+hypothesis"
            elif has_key and (r.get("session"), r.get("seq"), r.get("utterance")) == key:
                strength = "id"
            else:
                continue
            out.append(Candidate(self.name, "nbest", _items(r.get("nbest")), strength, f"{f}:{i + 1}",
                                 _record_problem(r.get("nbest"), h)))
        return out, None


def nbest_store_source(*paths: str | os.PathLike[str]) -> _Source:
    """Source (c): stored n-best files (:data:`STORE_SCHEMA`, written with :func:`store_record`)."""
    return _StoreSource(paths)


# ---------------------------------------------------------------------------
# the join
# ---------------------------------------------------------------------------


def _text_problem(row: Mapping[str, Any], texts: list[str]) -> str | None:
    """None if the texts the page showed are in the joined n-best texts; else a short reason (no user text)."""
    nb = set(texts)
    committed = row.get("committed_text")
    if isinstance(committed, str) and committed.strip():
        c = _norm(committed)
        if row.get("kind") == "prefix":
            cw = c.split()
            if not any(t.split()[: len(cw)] == cw for t in texts):
                return "prefix commit is not the start of any n-best text"
        elif c not in nb:
            return "committed text is not in the n-best list"
    for ch in row.get("choices") or []:
        if _norm(ch) not in nb:
            return "an offer choice is not in the n-best list"
    return None


def _shows_text(row: Mapping[str, Any]) -> bool:
    c = row.get("committed_text")
    return bool((isinstance(c, str) and c.strip()) or row.get("choices"))


class Lookup:
    """A strict ``lookup(row)`` for :func:`fidetype.typing_ui.feedback.calibrate_args` (module docstring).

    Calling it returns the decoder output of the row (a scored n-best list, or a ``(T, V)`` matrix), or None if
    the row is refused. :meth:`report` counts the refusals by reason.
    """

    def __init__(self, sources: Sequence[_Source], *, kind: str = "nbest",
                 decode_fn: Callable[[np.ndarray], Any] | None = None) -> None:
        if kind not in ("nbest", "logits"):
            raise ValueError("kind must be 'nbest' or 'logits'")
        if not sources:
            raise ValueError("give at least one source")
        self.sources = list(sources)
        self.kind = kind
        self.decode_fn = decode_fn
        self.seen = 0
        self.unlabelled = 0  # unknown truths considered by decision_input, outside the calibration join
        self.joined: list[dict[str, Any]] = []
        self.refused: list[dict[str, Any]] = []

    def _refuse(self, row: Mapping[str, Any], reason: str, detail: str = "") -> None:
        self.refused.append({"id": row.get("id"), "reason": reason, **({"detail": detail} if detail else {})})

    def _decoded_texts(self, m: np.ndarray) -> list[str]:
        out = self.decode_fn(m) if self.decode_fn is not None else []
        items = [out] if isinstance(out, str) else list(out)
        texts = []
        for it in items:
            t = it if isinstance(it, str) else (it[0] if isinstance(it, tuple) else it.get("text"))
            texts.append(_norm(t))
        return texts

    def __call__(self, row: Mapping[str, Any]) -> Any:
        if row.get("text") is None:
            self.seen += 1
            self._refuse(row, "no_label")
            return None
        return self.decision_input(row)

    def decision_input(self, row: Mapping[str, Any]) -> Any:
        """Match scores even when the intended text is unknown (held-out update checks)."""
        self.seen += 1
        self.unlabelled += int(row.get("text") is None)
        cands: list[Candidate] = []
        why: list[str] = []
        for s in self.sources:
            c, r = s.match(row)
            cands += c
            if r:
                why.append(r)
        if not cands:
            # a key problem in every source says more than "no match"
            reason = why[0] if why and len(why) == len(self.sources) else "no_match"
            self._refuse(row, reason)
            return None
        if len(cands) > 1:
            self._refuse(row, "ambiguous", ", ".join(c.where for c in cands[:5]))
            return None
        c = cands[0]
        if c.problem:
            self._refuse(row, c.problem, c.where)
            return None
        if c.value is None:
            self._refuse(row, "no_nbest", c.where)
            return None
        if c.kind != self.kind:
            self._refuse(row, "kind_mismatch", f"{c.kind} at {c.where}")
            return None
        check = "none"
        if _shows_text(row):
            if c.kind == "logits" and self.decode_fn is None:
                self._refuse(row, "no_text_check", "a (T, V) input needs decode_fn for the text check")
                return None
            texts = c.texts() if c.kind == "nbest" else self._decoded_texts(c.value)
            problem = _text_problem(row, texts)
            if problem:
                self._refuse(row, "text_mismatch", f"{problem} ({c.where})")
                return None
            check = "passed"
        elif c.strength not in ("hash", "frames+stream", "recording+hypothesis"):
            self._refuse(row, "no_text_check", f"no shown text and only a {c.strength} key ({c.where})")
            return None
        self.joined.append({"id": row.get("id"), "source": c.source, "where": c.where, "key": c.strength,
                            "text_check": check})
        return [dict(it) for it in c.value] if c.kind == "nbest" else np.array(c.value, copy=True)

    def report(self) -> dict[str, Any]:
        """Counts of the join: rows seen, rows with a true text, joined, join rate, refusals by reason."""
        eligible = self.seen - sum(r["reason"] == "no_label" for r in self.refused)
        by: dict[str, int] = {}
        for r in self.refused:
            by[r["reason"]] = by.get(r["reason"], 0) + 1
        keys: dict[str, int] = {}
        for j in self.joined:
            keys[j["key"]] = keys.get(j["key"], 0) + 1
        notes = [n for s in self.sources for n in s.notes]
        return {"rows": self.seen, "labelled": eligible - self.unlabelled, "joined": len(self.joined),
                "join_rate": (len(self.joined) / eligible) if eligible else None, "kind": self.kind,
                "refused_by_reason": by, "joined_by_key": keys,
                "text_check_none": sum(j["text_check"] == "none" for j in self.joined),
                "refused": list(self.refused), "notes": notes}


def make_lookup(*sources: _Source, kind: str = "nbest",
                decode_fn: Callable[[np.ndarray], Any] | None = None) -> Lookup:
    """A strict lookup over one or more sources (:func:`stream_source`, :func:`decision_log_source`,
    :func:`nbest_store_source`). A row must match exactly one decoder output over all of them."""
    return Lookup(sources, kind=kind, decode_fn=decode_fn)


@dataclass
class JoinResult:
    """``inputs`` and ``texts`` for :func:`fidetype.trust.calibrate`, the joined rows and the report."""

    inputs: list[Any]
    texts: list[str]
    rows: list[dict[str, Any]]
    report: dict[str, Any]
    kind: str


def join(rows: Iterable[Mapping[str, Any]], *sources: _Source, kind: str = "nbest",
         decode_fn: Callable[[np.ndarray], Any] | None = None) -> JoinResult:
    """Join export rows to the decoder output (module docstring). Refused rows are left out and reported.

    The result goes to :func:`fidetype.trust.calibrate`, so the accept gate of
    :func:`fidetype.typing_ui.feedback.calibrate_args` applies first: accept rows (reliability ``low``) never pass,
    also with an accept audit on the row; only the recorded test and research switch ``unaudited_accepts`` lets
    them through (:func:`fidetype.typing_ui.feedback.accept_rows_problem`). Else it raises
    :class:`~fidetype.typing_ui.feedback.AcceptAuditError` and joins nothing.
    """
    from fidetype.typing_ui.feedback import AcceptAuditError, accept_rows_problem

    rows = list(rows)
    problem = accept_rows_problem(rows)
    if problem:
        raise AcceptAuditError(problem)
    lk = make_lookup(*sources, kind=kind, decode_fn=decode_fn)
    inputs: list[Any] = []
    texts: list[str] = []
    out: list[dict[str, Any]] = []
    for r in rows:
        x = lk(r)
        if x is None:
            continue
        inputs.append(x)
        texts.append(str(r["text"]))
        out.append({**dict(r), "join": dict(lk.joined[-1])})
    return JoinResult(inputs, texts, out, lk.report(), kind)


CLI_UNAUDITED_REFUSED = ("The test and research switch unaudited_accepts is honoured only by the Python API "
                         "(decision D-19); the command line refuses such rows. Export the rows again without it.")


def _cli_refused_rows(rows: Iterable[Mapping[str, Any]]) -> list[Any]:
    """Ids of the rows whose ``export`` records the Python-only switch as true (refused by :func:`main`)."""
    out: list[Any] = []
    for i, r in enumerate(rows):
        ex = r.get("export") if isinstance(r, Mapping) else None
        if isinstance(ex, Mapping) and ex.get("unaudited_accepts") is True:
            out.append(r.get("id", i))
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m fidetype.typing_ui.feedback_join",
        description="Join exported feedback rows (python -m fidetype.typing_ui.feedback export) to the decoder's "
                    "scored output. Strict: a row that matches no output, or more than one, or whose texts "
                    "disagree, is left out and reported. Local files only.")
    ap.add_argument("rows", help="export rows (JSON Lines)")
    ap.add_argument("--stream", action="append", default=[], metavar="FILE", help="NTS input stream file")
    ap.add_argument("--decisions", action="append", default=[], metavar="FILE",
                    help="decision log whose decisions carry a scored n-best list (key nbest)")
    ap.add_argument("--nbest-store", action="append", default=[], metavar="FILE", help="stored n-best file")
    ap.add_argument("--out", help="write the joined n-best rows here (JSON Lines: the row + decoder_input + join)")
    ap.add_argument("--report", help="write the join report (JSON) here (default: print)")
    a = ap.parse_args(argv)
    srcs: list[_Source] = []
    if a.stream:
        srcs.append(stream_source(*a.stream))
    if a.decisions:
        srcs.append(decision_log_source(*a.decisions))
    if a.nbest_store:
        srcs.append(nbest_store_source(*a.nbest_store))
    if not srcs:
        ap.error("give --stream, --decisions or --nbest-store")
    from fidetype.typing_ui.feedback import AcceptAuditError

    rows = _read_jsonl(Path(a.rows), [])
    # D-19: the switch is Python-only. The command line never honours it, also in a hand-edited file.
    marked = _cli_refused_rows(rows)
    if marked:
        sys.stderr.write(f"refused: {len(marked)} row(s) carry export.unaudited_accepts true (first: row "
                         f"{marked[0]}). {CLI_UNAUDITED_REFUSED}\n")
        return 2
    try:
        res = join(rows, *srcs, kind="nbest")
    except AcceptAuditError as e:
        sys.stderr.write(f"refused: {e}\n")
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            for r, x in zip(res.rows, res.inputs):
                f.write(json.dumps({**r, "schema": JOINED_SCHEMA, "decoder_input": x, "input_kind": "nbest"},
                                   ensure_ascii=False) + "\n")
        sys.stderr.write(f"{len(res.rows)} joined rows -> {a.out}\n")
    rep = json.dumps(res.report, indent=1)
    if a.report:
        Path(a.report).write_text(rep + "\n", encoding="utf-8")
    else:
        sys.stdout.write(rep + "\n")
    jr = res.report["join_rate"]
    sys.stderr.write(f"join rate: {res.report['joined']}/{res.report['labelled']}"
                     + (f" ({jr:.1%})" if jr is not None else "") + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
