"""Emit NeuralTextStream from your decoder (SDK, M7-01).

Two ways to produce a stream:

- :func:`make_stream` builds an in-memory :class:`NeuralTextStream` from a
  ``(T, V)`` matrix of per-frame CTC log-probabilities (for example the
  output of a CTC decoder after ``log_softmax``). Save it with
  :func:`write_stream` (``.jsonl`` or ``.npz``).
- :class:`StreamWriter` writes JSON Lines (spec v0.1, section 6.2) one
  event at a time: a header, then ``frame`` / ``hypothesis`` /
  ``signal_quality`` / ``segment_end`` events, then ``end``. Use it for a
  live decoder. Every event is checked before it is written.

:func:`stream_meta` builds the ``meta`` keys (spec section 4) that the
conformance levels ``trust-ready`` and ``provenance`` ask for.

::

    import fidetype

    meta = fidetype.stream_meta(modality="eeg", decoder_name="my-ctc", decoder_version="1.2")
    with fidetype.StreamWriter("s.jsonl", vocab=fidetype.VOCAB, source="my-ctc", meta=meta,
                               frame_period=0.04) as w:
        for t, row in my_decoder():          # row: V log-probabilities
            w.frame(t, row)
"""

from __future__ import annotations

import json
import math
import re
import secrets
import uuid
from os import PathLike
from pathlib import Path
from typing import IO, Any, Iterable, Mapping, Sequence

import numpy as np

from fidetype.streams.spec import MAX_JSON_INT, NORM_TOL, SPEC_VERSION, VOCAB_TYPES, NeuralTextStream, _logsumexp_rows
from fidetype.streams.vocab import VOCAB

__all__ = ["StreamWriter", "hypothesis_event", "make_stream", "stream_meta", "write_stream"]

SCORE_SEMANTICS = ("calibrated_prob", "uncalibrated_prob", "power", "strength", "none")
MODALITIES = ("meg", "eeg", "emg", "ecog", "intracortical", "fnirs", "other")
SEGMENT_UNITS = ("utterance", "word", "trial")
SQ_UNITS = ("index", "snr_db", "impedance_ohm", "other")
#: Header keys that the writer sets itself; ``extra_header`` must not hold them.
HEADER_KEYS = ("type", "spec_version", "vocab", "vocab_type", "blank_id", "source", "frame_period", "latency", "meta")
_EMPTY_VOCAB_FRAME = "a stream with an empty vocab must not have frames (HDR-12)"


def new_recording_id() -> str:
    """Create a stream ID for one recording, independent of its display name and contents."""
    return "fidetype-run-v1-" + secrets.token_hex(16)


def is_recording_id(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"fidetype-run-v1-[0-9a-f]{32}", value) is not None


def stream_meta(
    *,
    modality: str,
    decoder_name: str,
    decoder_version: str,
    causal: bool = True,
    lookahead_s: float | None = None,
    language: str = "en",
    calibration_applied: bool = False,
    calibration_method: str = "none",
    derived: bool = True,
    lm_name: str = "none",
    weights_sha256: str | None = None,
    stream_id: str | None = None,
    adapter_name: str | None = None,
    adapter_version: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the ``meta`` dict of a stream (spec section 4 keys).

    The required arguments give the ``trust-ready`` level. Add
    ``weights_sha256`` (SHA-256 of the decoder weights), ``stream_id`` (or
    ``"auto"`` for a random UUID) and an adapter name and version for the
    ``provenance`` level. Put **no** text, labels or participant names in
    ``meta`` (spec 5.3 and 5.4).
    """
    if not decoder_name or not decoder_version:
        raise ValueError("decoder_name and decoder_version must not be empty")
    m: dict[str, Any] = {
        "device.modality": modality,
        "decoder.name": decoder_name,
        "decoder.version": str(decoder_version),
        "decoder.causal": bool(causal),
        "decoder.calibration_method": calibration_method,
        "calibration.applied": bool(calibration_applied),
        "lm.name": lm_name,
        "language": language,
        "data.derived": bool(derived),
    }
    if lookahead_s is not None:
        m["decoder.lookahead_s"] = float(lookahead_s)
    if weights_sha256 is not None:
        m["decoder.weights_sha256"] = weights_sha256
    if stream_id == "auto":
        stream_id = str(uuid.uuid4())
    if stream_id is not None:
        m["stream.id"] = stream_id
    if adapter_name is not None:
        m["adapter.name"] = adapter_name
        m["adapter.version"] = str(adapter_version or "0")
    if extra:
        m.update(extra)
    return m


def make_stream(
    log_probs: Any,
    *,
    vocab: Sequence[str] = VOCAB,
    frame_period: float = 0.04,
    t0: float = 0.0,
    frame_times: Any = None,
    blank_id: int | None = 0,
    source: str = "unknown",
    meta: Mapping[str, Any] | None = None,
    vocab_type: str = "char",
    latency: float | None = None,
    normalize: bool = False,
) -> NeuralTextStream:
    """Build a :class:`NeuralTextStream` from a ``(T, V)`` log-probability matrix.

    ``frame_times`` defaults to ``t0 + frame_period * arange(T)``. With
    ``normalize=True`` each row goes through ``log_softmax`` first (use it
    for raw logits). The result is validated (spec section 2).
    """
    lp = np.asarray(log_probs, dtype=np.float64)
    if lp.ndim != 2:
        raise ValueError(f"log_probs must be 2-D (T, V), got shape {lp.shape}")
    if normalize:
        m = np.max(lp, axis=1, keepdims=True)
        lp = lp - m - np.log(np.sum(np.exp(lp - m), axis=1, keepdims=True))
    if frame_times is None:
        frame_times = t0 + frame_period * np.arange(lp.shape[0])
    return NeuralTextStream(
        log_probs=lp, frame_times=np.asarray(frame_times, dtype=np.float64), vocab=list(vocab),
        blank_id=blank_id, source=source, meta=dict(meta or {}), vocab_type=vocab_type,
        frame_period=frame_period, latency=latency,
    )


def write_stream(stream: NeuralTextStream, path: str | PathLike[str]) -> Path:
    """Save a stream as ``.jsonl`` (spec 6.2) or ``.npz`` (spec 6.1), by file extension."""
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".npz":
        stream.to_npz(p)
    elif suf in (".jsonl", ".ndjson"):
        from fidetype.conformance.io import write_jsonl

        write_jsonl(stream, p)
    else:
        raise ValueError(f"unknown stream file type {p.suffix!r} (use .jsonl or .npz)")
    return p


def _num(x: Any, name: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float, np.integer, np.floating)):
        raise ValueError(f"{name} must be a number")
    v = float(x)
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite")
    return v


def _frame_values(row: np.ndarray, total: float) -> list[float | None]:
    """Keep six decimals when both JSON and the reader's float32 row stay valid."""
    rounded = [round(float(v), 6) for v in row]
    values = np.asarray(rounded)
    with np.errstate(over="ignore"):
        stages = np.stack((values, values.astype(np.float32)))
        if np.any(np.abs(_logsumexp_rows(stages)) > NORM_TOL):
            values = row
            # Even full precision can land just outside tolerance in float32.
            # Shift all finite scores together by at most half a rounding unit.
            if abs(_logsumexp_rows(row.astype(np.float32)[None, :])[0]) > NORM_TOL:
                values = row - math.copysign(5e-7, total)
            stages = np.stack((values, values.astype(np.float32)))
            if np.any(np.abs(_logsumexp_rows(stages)) > NORM_TOL):
                raise ValueError("the frame loses normalization in float32")
    return [None if v == -math.inf else float(v) for v in values]


def _check_hypothesis_fields(ev: Mapping[str, Any]) -> None:
    """Check HYP-5 without normalizing the values used in event hashes."""
    revision = ev.get("revision_of")
    if revision is not None and not isinstance(revision, str):
        raise ValueError("revision_of must be a string or null")
    items = ev.get("nbest", ())
    if not isinstance(items, (list, tuple)):
        raise ValueError("nbest must be a list")
    for i, item in enumerate(items):
        if not isinstance(item, Mapping) or "spans" not in item:
            continue
        spans = item["spans"]
        if not isinstance(spans, list):
            raise ValueError(f"nbest[{i}].spans must be a list")
        for j, span in enumerate(spans):
            path = f"nbest[{i}].spans[{j}]"
            if not isinstance(span, dict):
                raise ValueError(f"{path} must be an object")
            for key in ("char_start", "char_end"):
                if key in span:
                    value = span[key]
                    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_JSON_INT:
                        raise ValueError(f"{path}.{key} must be an integer in [0, {MAX_JSON_INT}]")
            for key in ("t_start", "t_end", "score"):
                if key in span:
                    value = span[key]
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or isinstance(value, float) and not math.isfinite(value)):
                        raise ValueError(f"{path}.{key} must be a finite number")


def hypothesis_event(
    nbest: Sequence[Mapping[str, Any] | tuple[str, float] | str],
    *,
    is_final: bool,
    id: str,
    revision_of: str | None = None,
    score_semantics: str = "none",
    t_start: float | None = None,
    t_end: float | None = None,
) -> dict[str, Any]:
    """The ``hypothesis`` record (spec 3.6) that :meth:`StreamWriter.hypothesis` writes. It writes nothing.

    Items as in :meth:`StreamWriter.hypothesis`. The record is checked here;
    :meth:`StreamWriter.write_hypothesis` writes it as it is.
    """
    if score_semantics not in SCORE_SEMANTICS:
        raise ValueError(f"score_semantics must be one of {SCORE_SEMANTICS}")
    if not isinstance(id, str) or not id:
        raise ValueError("a hypothesis needs a string id")
    items: list[dict[str, Any]] = []
    for it in nbest:
        if isinstance(it, str):
            d: dict[str, Any] = {"text": it, "score": 0.0}
        elif isinstance(it, tuple):
            d = {"text": it[0], "score": _num(it[1], "score")}
        else:
            d = dict(it)
            if not isinstance(d.get("text"), str):
                raise ValueError("each n-best item needs a string text")
            d["score"] = _num(d.get("score", 0.0), "score")
            cc = d.get("char_confidences")
            if cc is not None:
                cc = [float(c) for c in cc]
                if len(cc) != len(d["text"]) or any(not 0.0 <= c <= 1.0 for c in cc):
                    raise ValueError("char_confidences needs one value in [0, 1] per character")
                d["char_confidences"] = cc
        items.append(d)
    if not items:
        raise ValueError("nbest must not be empty")
    ev: dict[str, Any] = {"type": "hypothesis", "id": id, "is_final": bool(is_final),
                          "score_semantics": score_semantics, "nbest": items}
    if revision_of is not None:
        ev["revision_of"] = revision_of
    if t_start is not None:
        ev["t_start"] = _num(t_start, "t_start")
    if t_end is not None:
        ev["t_end"] = _num(t_end, "t_end")
    _check_hypothesis_fields(ev)
    return ev


class StreamWriter:
    """Write NeuralTextStream JSON Lines one event at a time (spec 6.2).

    The header is written at once. Each method checks its event, writes
    one line and (with ``flush=True``) flushes it, so a live consumer can
    read the file or pipe as it grows. Use it as a context manager: the
    ``end`` event is written on a normal exit, not after an exception.

    ``target`` is a path or an open text file (for example ``sys.stdout``
    or a socket file).

    ``vocab = []`` makes a hypothesis-only (or control-only) stream (spec
    HDR-12). Then ``blank_id`` must be ``None`` (HDR-6), and the writer
    refuses every frame. ``extra_header`` adds header keys (for example
    ``clock_domain`` or ``decode_declaration``) before ``meta``; it must not
    hold a key that the writer sets itself.
    """

    def __init__(
        self,
        target: str | PathLike[str] | IO[str],
        *,
        vocab: Sequence[str] = VOCAB,
        source: str,
        vocab_type: str = "char",
        blank_id: int | None = 0,
        frame_period: float | None = None,
        latency: float | None = None,
        meta: Mapping[str, Any] | None = None,
        extra_header: Mapping[str, Any] | None = None,
        flush: bool = True,
    ) -> None:
        vocab = list(vocab)
        if not all(isinstance(v, str) for v in vocab) or len(set(vocab)) != len(vocab):
            raise ValueError("vocab must be a list of unique strings")
        if vocab_type not in VOCAB_TYPES:
            raise ValueError(f"vocab_type must be one of {VOCAB_TYPES}")
        if not vocab and blank_id is not None:
            raise ValueError("blank_id must be null when vocab is empty (HDR-6, HDR-12)")
        if blank_id is not None and not 0 <= int(blank_id) < len(vocab):
            raise ValueError("blank_id is out of range")
        if not source:
            raise ValueError("source must not be empty")
        extra = dict(extra_header or {})
        clash = [k for k in HEADER_KEYS if k in extra]
        if clash:
            raise ValueError(f"extra_header must not set {clash[0]!r} (the writer sets it)")
        self.vocab = vocab
        self.V = len(vocab)
        self._flush = flush
        if isinstance(target, (str, PathLike)):
            self.path: Path | None = Path(target)
            self._f: IO[str] = self.path.open("w", encoding="utf-8", newline="\n")
            self._own = True
        else:
            self.path = None
            self._f = target
            self._own = False
        self._last_t = -math.inf
        self._writing_frame = False
        self._pending_writes = 0
        self._ids: set[str] = set()
        self._ended = False
        self.n_frames = 0
        head: dict[str, Any] = {"type": "header", "spec_version": SPEC_VERSION, "vocab": vocab,
                                "vocab_type": vocab_type, "blank_id": None if blank_id is None else int(blank_id),
                                "source": source}
        if frame_period is not None:
            head["frame_period"] = _num(frame_period, "frame_period")
        if latency is not None:
            head["latency"] = _num(latency, "latency")
        head.update(extra)
        head["meta"] = dict(meta or {})
        self._write(head)

    # --- low level ------------------------------------------------------------

    def _write(self, ev: dict[str, Any], *, frame_time: float | None = None) -> None:
        if self._ended:
            raise ValueError("the stream has ended")
        line = json.dumps(ev, ensure_ascii=False, allow_nan=False) + "\n"
        # Serialization can call back into the writer before we reserve the line.
        if self._ended:
            raise ValueError("the stream has ended")
        hypothesis_id = ev.get("id") if ev["type"] == "hypothesis" else None
        if isinstance(hypothesis_id, str):
            if hypothesis_id in self._ids:
                raise ValueError(f"hypothesis id {hypothesis_id!r} is already used")
            self._ids.add(hypothesis_id)
        ending = ev["type"] == "end"
        if ending:
            if self._pending_writes:
                raise ValueError("reentrant end during a pending write")
            self._ended = True
        self._pending_writes += 1
        try:
            self._f.write(line)
        except BaseException:
            if isinstance(hypothesis_id, str):
                self._ids.remove(hypothesis_id)
            if ending:
                self._ended = False
            raise
        finally:
            self._pending_writes -= 1
        # A flush failure cannot undo a line the sink already accepted.
        if frame_time is not None:
            self._last_t = frame_time
            self.n_frames += 1
        if self._flush:
            self._f.flush()

    def event(self, ev: Mapping[str, Any]) -> None:
        """Write any other event (a dict with ``type``) as it is.

        With an empty vocab, a ``frame`` event is refused (HDR-12).
        """
        if not isinstance(ev.get("type"), str):
            raise ValueError("an event needs a string type")
        if ev["type"] == "frame" and self.V == 0:
            raise ValueError(_EMPTY_VOCAB_FRAME)
        if ev["type"] == "hypothesis":
            _check_hypothesis_fields(ev)
            for key in ("t_start", "t_end"):
                if key in ev:
                    _num(ev[key], key)
        self._write(dict(ev))

    # --- events ---------------------------------------------------------------

    def frame(self, t: float, log_probs: Any = None, *, probs: Any = None, logits: Any = None) -> None:
        """Write one frame at time ``t`` (seconds).

        Give exactly one of ``log_probs`` (natural log, may contain
        ``-inf``), ``probs`` (in [0, 1]) or ``logits`` (any real numbers;
        ``log_softmax`` is applied). The row must sum to 1 within the spec
        tolerance. Times must increase strictly. With an empty vocab every
        frame is refused (HDR-12).
        """
        # A custom sink can call back before the timestamp and count advance.
        if self._writing_frame:
            raise ValueError("reentrant frame write")
        self._writing_frame = True
        try:
            self._write_frame(t, log_probs, probs, logits)
        finally:
            self._writing_frame = False

    def _write_frame(self, t: float, log_probs: Any, probs: Any, logits: Any) -> None:
        if self.V == 0:
            raise ValueError(_EMPTY_VOCAB_FRAME)
        given = [x is not None for x in (log_probs, probs, logits)]
        if sum(given) != 1:
            raise ValueError("give exactly one of log_probs, probs or logits")
        if logits is not None:
            row = np.asarray(logits, dtype=np.float64)
            max_logit = np.max(row)
            row = row - max_logit - math.log(float(np.sum(np.exp(row - max_logit))))
        elif probs is not None:
            pr = np.asarray(probs, dtype=np.float64)
            if np.any(pr < 0) or np.any(pr > 1 + NORM_TOL):
                raise ValueError("probs must be in [0, 1]")
            with np.errstate(divide="ignore"):
                row = np.log(pr)
        else:
            row = np.asarray(log_probs, dtype=np.float64)
        if row.shape != (self.V,):
            raise ValueError(f"a frame needs {self.V} values, got shape {row.shape}")
        if np.any(np.isnan(row)) or np.any(row == math.inf):
            raise ValueError("log-probabilities must not be NaN or +inf")
        fin = row[np.isfinite(row)]
        if fin.size == 0:
            raise ValueError("a frame needs at least one finite log-probability")
        m = float(np.max(fin))
        total = m + math.log(float(np.sum(np.exp(fin - m))))
        if abs(total) > NORM_TOL:
            raise ValueError(f"the frame does not sum to 1 (logsumexp = {total:.3g}); use logits= for raw scores")
        # Compare the timestamps that readers see on the wire.
        t = round(_num(t, "t"), 9)
        if t <= self._last_t:
            raise ValueError("frame times must increase strictly (spec 2)")
        self._write({"type": "frame", "t": t, "log_probs": _frame_values(row, total)}, frame_time=t)

    def frames(self, times: Iterable[float], log_probs: Any) -> None:
        """Write many frames: ``times`` (T) and a ``(T, V)`` matrix."""
        lp = np.asarray(log_probs, dtype=np.float64)
        ts = list(times)
        if lp.ndim != 2 or lp.shape[0] != len(ts):
            raise ValueError("log_probs must be (T, V) with one time per row")
        for t, row in zip(ts, lp):
            self.frame(t, row)

    def hypothesis(
        self,
        nbest: Sequence[Mapping[str, Any] | tuple[str, float] | str],
        *,
        is_final: bool,
        id: str | None = None,
        revision_of: str | None = None,
        score_semantics: str = "none",
        t_start: float | None = None,
        t_end: float | None = None,
    ) -> str:
        """Write a text n-best list (spec 3.6). Return its ``id``.

        Each item is a dict (``text``, ``score`` and the optional FEP-0001
        keys ``char_confidences``, ``logp_acoustic``, ``logp_lm``), a
        ``(text, score)`` pair or a plain string (score 0). Best first.
        The record is built by :func:`hypothesis_event`; to know the exact
        record before it is written (for example to hash it), build it with
        that function and write it with :meth:`write_hypothesis`.
        """
        if id is None:
            number = len(self._ids) + 1
            while f"h{number}" in self._ids:
                number += 1
            id = f"h{number}"
        ev = hypothesis_event(nbest, is_final=is_final, id=id, revision_of=revision_of,
                              score_semantics=score_semantics, t_start=t_start, t_end=t_end)
        return self.write_hypothesis(ev)

    def write_hypothesis(self, ev: Mapping[str, Any]) -> str:
        """Write a ``hypothesis`` record that :func:`hypothesis_event` built, as it is. Return its ``id``.

        The record must be one that :func:`hypothesis_event` gives for its own
        fields (so it is conformant); else it is refused. Exactly this record
        is written: a hash of it is a hash of the line's event.
        """
        if ev.get("type") != "hypothesis" or not isinstance(ev.get("id"), str):
            raise ValueError("not a hypothesis record")
        known = ("nbest", "is_final", "id", "revision_of", "score_semantics", "t_start", "t_end")
        if any(k not in (*known, "type") for k in ev):
            raise ValueError("the hypothesis record has an unknown key")
        rebuilt = hypothesis_event(**{k: ev[k] for k in known if k in ev})
        if rebuilt != dict(ev):
            raise ValueError("the hypothesis record is not the one hypothesis_event() builds for its fields")
        self._write(rebuilt)
        return rebuilt["id"]

    def signal_quality(self, t: float, value: float, unit: str = "index") -> None:
        """Write a signal-quality event (spec 3.9). ``index`` values are in [0, 1]."""
        if not isinstance(unit, str) or unit not in SQ_UNITS:
            raise ValueError(f"unit must be one of {SQ_UNITS}")
        v = _num(value, "value")
        if unit == "index" and not 0.0 <= v <= 1.0:
            raise ValueError("an index value must be in [0, 1]")
        self._write({"type": "signal_quality", "t": _num(t, "t"), "value": v, "unit": unit})

    def segment_end(self, t: float | None = None, unit: str | None = None) -> None:
        """Mark the end of a segment (``segment_end``, spec 4.3).

        ``unit`` is ``utterance``, ``word`` or ``trial`` (SEG-5); absent means
        ``utterance``.
        """
        ev: dict[str, Any] = {"type": "segment_end"}
        if t is not None:
            ev["t"] = _num(t, "t")
        if unit is not None:
            if unit not in SEGMENT_UNITS:
                raise ValueError(f"unit must be one of {SEGMENT_UNITS}")
            ev["unit"] = unit
        self._write(ev)

    def end(self) -> None:
        """Write the ``end`` event. Later writes raise an error."""
        if not self._ended:
            self._write({"type": "end"})

    def close(self) -> None:
        """Write ``end`` (if not written) and close a file that this writer opened."""
        try:
            self.end()
        finally:
            if self._own and not self._f.closed:
                self._f.close()

    def __enter__(self) -> "StreamWriter":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc_type is None:
            self.close()
        elif self._own and not self._f.closed:
            self._f.close()

