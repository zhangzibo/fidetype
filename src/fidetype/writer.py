"""Emit NeuralTextStream from your decoder (SDK, M7-01).

Two ways to produce a stream:

- :func:`make_stream` builds an in-memory :class:`NeuralTextStream` from a
  ``(T, V)`` matrix of per-frame CTC log-probabilities (for example the
  output of a CTC decoder after ``log_softmax``). Save it with
  :func:`write_stream` (``.jsonl`` or ``.npz``).
- :class:`StreamWriter` writes JSON Lines (0.1 or NTS 1.0) one
  event at a time: a header, then ``frame`` / ``hypothesis`` /
  ``signal_quality`` / ``segment_end`` events, then ``end``. Use it for a
  live decoder. Use the conformance suite for profile and whole-log rules.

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

from fidetype.streams.spec import MAX_JSON_INT, NORM_TOL, SPEC_VERSION, NeuralTextStream, _logsumexp_rows, json_int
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
    spec_version: str = SPEC_VERSION,
) -> NeuralTextStream:
    """Build a :class:`NeuralTextStream` from a ``(T, V)`` log-probability matrix.

    ``frame_times`` defaults to ``t0 + frame_period * arange(T)``. With
    ``normalize=True`` each row goes through ``log_softmax`` first (use it
    for raw logits). The result is validated (spec section 2).
    """
    head = _build_header(vocab, blank_id, source, meta, vocab_type, frame_period, latency, spec_version)
    _check_header(head)
    lp = np.asarray(log_probs, dtype=np.float64)
    if lp.ndim != 2:
        raise ValueError(f"log_probs must be 2-D (T, V), got shape {lp.shape}")
    if normalize:
        m = np.max(lp, axis=1, keepdims=True)
        lp = lp - m - np.log(np.sum(np.exp(lp - m), axis=1, keepdims=True))
    if frame_times is None:
        frame_times = t0 + frame_period * np.arange(lp.shape[0])
    return NeuralTextStream(
        log_probs=lp, frame_times=np.asarray(frame_times, dtype=np.float64), vocab=head["vocab"],
        blank_id=blank_id, source=source, meta=dict(meta or {}), vocab_type=vocab_type,
        frame_period=frame_period, latency=latency, version=spec_version,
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


def _build_header(
    vocab: Sequence[str], blank_id: int | None, source: str, meta: Mapping[str, Any] | None,
    vocab_type: str, frame_period: float | None, latency: float | None, spec_version: str,
    extra_header: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    vocab = list(vocab)
    if not vocab and blank_id is not None:
        raise ValueError("blank_id must be null when vocab is empty (HDR-6, HDR-12)")
    if blank_id is not None and (isinstance(blank_id, bool) or not isinstance(blank_id, (int, np.integer))):
        raise ValueError("blank_id must be an integer or null")
    if meta is not None and not isinstance(meta, Mapping):
        raise ValueError("meta must be an object")
    extra = dict(extra_header or {})
    clash = [k for k in HEADER_KEYS if k in extra]
    if clash:
        raise ValueError(f"extra_header must not set {clash[0]!r} (the writer sets it)")
    head: dict[str, Any] = {"type": "header", "spec_version": spec_version, "vocab": vocab,
                            "vocab_type": vocab_type, "blank_id": None if blank_id is None else int(blank_id),
                            "source": source}
    if frame_period is not None:
        head["frame_period"] = _num(frame_period, "frame_period")
    if latency is not None:
        head["latency"] = _num(latency, "latency")
    head.update(extra)
    head["meta"] = dict(meta or {})
    return head


def _check_header(header: dict[str, Any]) -> None:
    """Apply the reader's header rules before opening a file for writing."""
    from fidetype.conformance import checks
    from fidetype.conformance.io import JSONL_HEADER_REQUIRED, RawStream
    from fidetype.conformance.profiles import fep0001, fep0003, fep0005

    for key in JSONL_HEADER_REQUIRED:
        if key not in header:
            raise ValueError(f"header needs {key}")
    if header["spec_version"] not in ("0.1", "1.0"):
        raise ValueError("spec_version must be '0.1' or '1.0'")
    vocab = header["vocab"]
    if not isinstance(vocab, list) or not all(isinstance(v, str) for v in vocab) or len(set(vocab)) != len(vocab):
        raise ValueError("vocab must be a list of unique strings")
    raw = RawStream("jsonl", header=header)
    for check in (checks.c_vocab_type, checks.c_blank, checks.c_source, checks.c_frame_period,
                  checks.c_latency, checks.c_clock, checks.c_vocab_id, checks.c_meta_obj,
                  checks.c_meta_types, checks.c_lookahead):
        status, message = check(raw)
        if status == checks.FAIL:
            raise ValueError(message)

    events = [dict(header, _line=1)]
    errors = (fep0001.declaration_errors(events) + fep0003.decl_errors(events)
              + fep0003.vocab_errors(events) + fep0005.decl_errors(events))
    if errors:
        raise ValueError("; ".join(errors))


def _check_event_fields(ev: dict[str, Any]) -> None:
    """Reuse the core checks on the JSON representation, without changing the event."""
    from fidetype.conformance import checks
    from fidetype.conformance.io import TIMED_TYPES, TIMING_KEYS, RawStream

    kind = ev["type"]
    if kind == "trust_decision":
        raise ValueError("trust_decision belongs in a separate, headerless decision log (TD-4)")
    check = {"decision": checks.c_evt_decision, "pointer": checks.c_evt_pointer,
             "signal_quality": checks.c_evt_sq, "hypothesis": checks.c_evt_hyp}.get(kind)
    timed = kind in TIMED_TYPES and any(key in ev for key in TIMING_KEYS)
    if check is None and not timed:
        return
    events = [dict(ev, _line=1)]
    raw = RawStream("jsonl", events=events, timed=events if timed else [])
    for rule in (check, checks.c_evt_timing if timed else None):
        if rule is not None:
            status, message = rule(raw)
            if status == checks.FAIL:
                raise ValueError(message)
    if kind == "hypothesis":
        from fidetype.conformance.profiles.fep0001 import declaration_errors, evidence_errors

        errors = evidence_errors(events) + declaration_errors(events)
        if errors:
            raise ValueError("; ".join(errors))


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
    score_range: tuple[float, float] | list[float] | None = None,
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
    if not isinstance(is_final, (bool, np.bool_)):
        raise ValueError("is_final must be a boolean")
    items: list[dict[str, Any]] = []
    for it in nbest:
        if isinstance(it, str):
            d: dict[str, Any] = {"text": it, "score": 0.0}
        elif isinstance(it, tuple):
            if len(it) != 2 or not isinstance(it[0], str):
                raise ValueError("each n-best pair needs a string text and a score")
            d = {"text": it[0], "score": _num(it[1], "score")}
        else:
            d = dict(it)
            if not isinstance(d.get("text"), str):
                raise ValueError("each n-best item needs a string text")
            d["score"] = _num(d.get("score", 0.0), "score")
            cc = d.get("char_confidences")
            if "char_confidences" in d:
                if not isinstance(cc, (list, tuple, np.ndarray)):
                    raise ValueError("char_confidences must be a list of numbers")
                cc = [_num(c, "char_confidences") for c in cc]
                if len(cc) != len(d["text"]) or any(not 0.0 <= c <= 1.0 for c in cc):
                    raise ValueError("char_confidences needs one value in [0, 1] per character")
                d["char_confidences"] = cc
        items.append(d)
    if not items:
        raise ValueError("nbest must not be empty")
    ev: dict[str, Any] = {"type": "hypothesis", "id": id, "is_final": bool(is_final),
                          "score_semantics": score_semantics, "nbest": items}
    if score_range is not None:
        ev["score_range"] = [_num(x, "score_range") for x in score_range]
    if revision_of is not None:
        ev["revision_of"] = revision_of
    if t_start is not None:
        ev["t_start"] = _num(t_start, "t_start")
    if t_end is not None:
        ev["t_end"] = _num(t_end, "t_end")
    _check_hypothesis_fields(ev)
    _check_event_fields(ev)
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
    hold a key that the writer sets itself. Set ``spec_version="1.0"`` to
    produce 1.0 headers. The default remains 0.1. Trust decisions go
    in a separate headerless log (TD-4).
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
        spec_version: str = SPEC_VERSION,
    ) -> None:
        head = _build_header(vocab, blank_id, source, meta, vocab_type, frame_period, latency,
                             spec_version, extra_header)
        # Validate a detached wire snapshot before truncating an existing file.
        line = json.dumps(head, ensure_ascii=False, allow_nan=False) + "\n"
        self._header = json.loads(line, parse_int=json_int)
        _check_header(self._header)
        self._intent_ids: set[str] = set()
        self._last_control: dict[str, Any] | None = None
        self._writing_control = False
        self.spec_version = spec_version
        self.vocab = list(self._header["vocab"])
        self.V = len(self.vocab)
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
        self._segment_t = -math.inf
        self._pending_boundary = False
        self._writing_frame = False
        self._pending_writes = 0
        self._ids: set[str] = set()
        self._ended = False
        self.n_frames = 0
        self._write(self._header, line=line)

    # --- low level ------------------------------------------------------------

    def _check_raw_event(self, ev: dict[str, Any]) -> float | None:
        """Validate one serialized input event and return its frame time, if any."""
        _check_event_fields(ev)
        if ev["type"] == "header":
            _check_header(ev)
        elif ev["type"] == "frame":
            from fidetype.trust.streaming import frame_row

            if self._writing_frame:
                raise ValueError("reentrant frame write")
            if not self.V:
                raise ValueError(_EMPTY_VOCAB_FRAME)
            frame_time = _num(ev.get("t"), "t")
            frame_row(ev, self.V)
            return frame_time
        elif ev["type"] == "segment_end":
            if "t" in ev and _num(ev["t"], "t") < self._segment_t:
                raise ValueError("segment_end precedes the last frame (SEG-4)")
            if ev.get("unit", "utterance") not in SEGMENT_UNITS:
                raise ValueError(f"unit must be one of {SEGMENT_UNITS}")
            if "reason" in ev and not isinstance(ev["reason"], str):
                raise ValueError("segment_end reason must be a string (SEG-6)")
        elif ev["type"] in ("intent", "intent_feedback", "control", "control_enable", "pointer"):
            from fidetype.conformance.profiles import fep0003, fep0005

            events = [self._header]
            if self._last_control is not None and ev["type"] == "control":
                events.append(self._last_control)
            events.append(dict(ev, _line=len(events) + 1))
            errors = (fep0003.intent_errors(events) + fep0003.feedback_errors(events)
                      + fep0005.control_errors(events) + fep0005.enable_errors(events))
            if errors:
                raise ValueError("; ".join(errors))
        return None

    def _write(self, ev: dict[str, Any], *, frame_time: float | None = None,
               raw: bool = False, line: str | None = None) -> None:
        if self._ended:
            raise ValueError("the stream has ended")
        if self._pending_boundary:
            raise ValueError("reentrant write during a stream boundary")
        if line is None:
            line = json.dumps(ev, ensure_ascii=False, allow_nan=False) + "\n"
        # Serialization can call back into the writer before we reserve the line.
        if self._ended:
            raise ValueError("the stream has ended")
        if raw:
            ev = json.loads(line, parse_int=json_int)
            frame_time = self._check_raw_event(ev)
        if frame_time is not None and frame_time <= self._last_t:
            raise ValueError("frame times must increase strictly (TIM-2)")
        boundary = ev["type"] in ("header", "segment_end")
        if (ev["type"] == "header" and self._pending_writes) or (boundary and self._writing_frame):
            raise ValueError("reentrant stream boundary during a pending write")
        control = ev["type"] == "control" and ev.get("source", "decoder") == "decoder"
        if control and self._writing_control:
            raise ValueError("reentrant control write")
        ids = self._intent_ids if ev["type"] == "intent" else self._ids
        event_id = ev.get("id") if ev["type"] in ("hypothesis", "intent") else None
        if isinstance(event_id, str):
            if event_id in ids:
                raise ValueError(f"{ev['type']} id {event_id!r} is already used")
            ids.add(event_id)
        ending = ev["type"] == "end"
        if ending:
            if self._pending_writes:
                raise ValueError("reentrant end during a pending write")
            self._ended = True
        self._pending_writes += 1
        self._pending_boundary = boundary
        if control:
            self._writing_control = True
        if raw and frame_time is not None:
            self._writing_frame = True
        try:
            self._f.write(line)
        except BaseException:
            if isinstance(event_id, str):
                ids.remove(event_id)
            if ending:
                self._ended = False
            raise
        finally:
            if control:
                self._writing_control = False
            self._pending_writes -= 1
            self._pending_boundary = False
            if raw and frame_time is not None:
                self._writing_frame = False
        # A flush failure cannot undo a line the sink already accepted.
        if frame_time is not None:
            self._last_t = self._segment_t = frame_time
            self.n_frames += 1
        elif control:
            self._last_control = ev
        elif boundary:
            self._segment_t = -math.inf
            if ev["type"] == "header":
                self._header = ev
                self._last_control = None
                self._intent_ids.clear()
                self.vocab = list(ev["vocab"])
                self.V = len(self.vocab)
                self.spec_version = ev["spec_version"]
                self._last_t = -math.inf
                self.n_frames = 0
                self._ids.clear()
        if self._flush:
            self._f.flush()

    def event(self, ev: Mapping[str, Any]) -> None:
        """Write any other event (a dict with ``type``) as it is.

        Raw frames share the typed frame clock and count. A new header
        resets the vocabulary, clock, count and hypothesis IDs (GEN-7).
        Use the conformance suite for whole-stream validation.
        """
        ev = dict(ev)
        if not isinstance(ev.get("type"), str):
            raise ValueError("an event needs a string type")
        if ev["type"] == "hypothesis":
            _check_hypothesis_fields(ev)
        self._write(ev, raw=True)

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
        score_range: tuple[float, float] | list[float] | None = None,
        t_start: float | None = None,
        t_end: float | None = None,
    ) -> str:
        """Write a text n-best list (spec 3.6). Return its ``id``.

        Each item is a dict (``text``, ``score`` and the optional FEP-0001
        keys ``char_confidences``, ``logp_acoustic``, ``logp_lm``), a
        ``(text, score)`` pair or a plain string (score 0). Best first.
        Supply ``score_range=(min, max)`` for power or strength scores.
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
                              score_semantics=score_semantics, score_range=score_range, t_start=t_start, t_end=t_end)
        return self.write_hypothesis(ev)

    def write_hypothesis(self, ev: Mapping[str, Any]) -> str:
        """Write a ``hypothesis`` record that :func:`hypothesis_event` built, as it is. Return its ``id``.

        The record must be one that :func:`hypothesis_event` gives for its own
        fields (so it is conformant); else it is refused. Exactly this record
        is written: a hash of it is a hash of the line's event.
        """
        if ev.get("type") != "hypothesis" or not isinstance(ev.get("id"), str):
            raise ValueError("not a hypothesis record")
        known = ("nbest", "is_final", "id", "revision_of", "score_semantics", "score_range", "t_start", "t_end")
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
        self.event(ev)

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

