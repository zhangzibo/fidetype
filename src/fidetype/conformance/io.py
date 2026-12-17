"""Raw readers and writers for the conformance suite.

The reference class :class:`fidetype.streams.spec.NeuralTextStream`
validates in its constructor and stops at the first error. A conformance
check must see *every* problem, so this module reads a stream into a
:class:`RawStream` **without** validation. The checks in
:mod:`fidetype.conformance.checks` then test each rule on its own.

Supported inputs:

- an NPZ file (spec section 6.1),
- a JSON Lines file (spec section 6.2), with dense or sparse frames and
  the Development event kinds,
- an in-memory :class:`NeuralTextStream` (for adapters).

The module also holds the **reference consumer** (:func:`load_stream`): it
reads a file, applies the rules of the spec and either returns the stream
or raises :class:`StreamRejected`.
"""

from __future__ import annotations

import json
import math
import zipfile
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import Any, Iterator

import numpy as np

from fidetype.streams.spec import (NORM_TOL, NPZ_NO_BLANK, NeuralTextStream, _SparseStream,
                                   _logsumexp_rows, dense_sparse_keys_check, json_int)

#: NPZ keys that spec 6.1 marks "Required: Yes".
NPZ_REQUIRED = ("version", "log_probs", "frame_times", "vocab", "blank_id", "source", "meta_json")
#: NPZ keys that spec 6.1 defines (required and optional).
NPZ_KNOWN = NPZ_REQUIRED + ("vocab_type", "frame_period", "latency")
#: Header fields that spec 6.2 rule 1 requires in a JSON Lines header.
JSONL_HEADER_REQUIRED = ("spec_version", "vocab", "vocab_type", "blank_id")
#: Header fields that the spec defines (3.1, 3.2, 3.4, 3.8).
HEADER_KNOWN = (
    "type", "spec_version", "vocab", "vocab_type", "blank_id", "source", "meta",
    "frame_period", "latency", "vocab_id", "vocab_version", "clock_domain",
)
#: Event kinds of spec 3.0 (JSON Lines ``type`` values), plus ``end``.
EVENT_TYPES = ("frame", "decision", "hypothesis", "pointer", "signal_quality", "end")
#: The latency fields of NTS 1.0 section 5.2 (TIM-4).
TIMING_KEYS = ("t_signal_start", "t_signal_end", "t_decoded", "t_emitted")
#: Event types (NTS 1.0 registry 12.1) on which the latency fields are checked (TIM-4, NTS 1.0 RC4 / G-12).
TIMED_TYPES = ("frame", "segment_end", "signal_quality", "decision", "hypothesis", "pointer", "intent",
               "intent_feedback", "control", "control_enable")

_MISSING = object()


class StreamRejected(ValueError):
    """The reference consumer rejects the stream. ``clause`` cites the spec."""

    def __init__(self, message: str, clause: str = "") -> None:
        super().__init__(message)
        self.clause = clause


@dataclass
class Issue:
    """A problem found while reading (before the checks run)."""

    check_id: str
    clause: str
    message: str


@dataclass
class RawStream:
    """A stream as read from its serialisation, not validated.

    ``header`` holds the header fields that were present (a missing field
    is absent from the dict). ``log_probs`` is a float64 array of shape
    (T, V) or None if the frames could not be stacked. ``events`` holds
    the non-frame JSON Lines events in file order.
    """

    format: str  # "npz", "jsonl" or "object"
    path: str | None = None
    header: dict[str, Any] = field(default_factory=dict)
    log_probs: np.ndarray | None = None
    frame_times: np.ndarray | None = None
    issues: list[Issue] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    sparse_frames: list[dict[str, Any]] = field(default_factory=list)
    _sparse_rest: dict[int, float] = field(default_factory=dict, init=False)
    #: The latency fields (5.2) of every event of TIMED_TYPES, with ``_line`` (JSON Lines only).
    timed: list[dict[str, Any]] = field(default_factory=list)
    npz_keys: list[str] = field(default_factory=list)
    npz_dtypes: dict[str, str] = field(default_factory=dict)
    unknown_keys: list[str] = field(default_factory=list)
    ignored_events: int = 0
    #: Line numbers of ``trust_decision`` events in a JSON Lines input stream (TD-4, P14-17).
    td_lines: list[int] = field(default_factory=list)
    has_end: bool = False
    lines_after_end: int = 0
    parsed: bool = True

    @property
    def meta(self) -> Any:
        return self.header.get("meta", {})

    def get(self, key: str, default: Any = None) -> Any:
        return self.header.get(key, default)


# --- readers ------------------------------------------------------------------


def from_stream(stream: NeuralTextStream) -> RawStream:
    """Wrap an in-memory stream (it is valid by construction)."""
    header: dict[str, Any] = {
        "spec_version": stream.version,
        "vocab": list(stream.vocab),
        "vocab_type": stream.vocab_type,
        "blank_id": stream.blank_id,
        "source": stream.source,
        "meta": stream.meta,
    }
    if stream.frame_period is not None:
        header["frame_period"] = stream.frame_period
    if stream.latency is not None:
        header["latency"] = stream.latency
    raw = RawStream(
        format="object",
        header=header,
        log_probs=(stream._wire_probs() if isinstance(stream, _SparseStream)
                   else np.asarray(stream.log_probs, dtype=np.float64)),
        frame_times=np.asarray(stream.frame_times, dtype=np.float64),
        npz_dtypes={"log_probs": str(stream.log_probs.dtype), "frame_times": str(stream.frame_times.dtype)},
    )
    if isinstance(stream, _SparseStream):
        raw._sparse_rest = stream._rest.copy()
    return raw


def _scalar(a: np.ndarray) -> Any:
    if a.shape != ():
        return a.tolist()
    return a.item()


def read_npz(path: str | PathLike[str]) -> RawStream:
    """Read an NPZ stream (spec 6.1) without validation."""
    raw = RawStream(format="npz", path=str(path))
    try:
        z = np.load(path, allow_pickle=False)
    except (OSError, ValueError, zipfile.BadZipFile, EOFError) as e:
        raw.parsed = False
        raw.issues.append(Issue("NTS-PARSE", "6.1", f"cannot load the NPZ with allow_pickle=False: {e}"))
        return raw
    with z:
        raw.npz_keys = list(z.files)
        arrays: dict[str, np.ndarray] = {}
        for k in z.files:
            try:
                arrays[k] = z[k]
            except ValueError as e:  # object arrays need pickle
                raw.issues.append(Issue("NTS-PARSE", "6.1", f"key {k!r} needs pickle to load: {e}"))
                raw.parsed = False
        raw.npz_dtypes = {k: str(a.dtype) for k, a in arrays.items()}
        raw.unknown_keys = [k for k in z.files if k not in NPZ_KNOWN]
    missing = [k for k in NPZ_REQUIRED if k not in arrays]
    if missing:
        raw.issues.append(Issue("NTS-NPZ-KEYS", "6.1", f"required NPZ keys are missing: {missing}"))
    h = raw.header
    if "version" in arrays:
        h["spec_version"] = _scalar(arrays["version"])
    if "vocab" in arrays:
        v = arrays["vocab"]
        h["vocab"] = v.tolist() if v.ndim == 1 else _scalar(v)
    # 6.1: a reader MUST use "char" if vocab_type is absent.
    h["vocab_type"] = _scalar(arrays["vocab_type"]) if "vocab_type" in arrays else "char"
    if "vocab_type" not in arrays:
        h["_vocab_type_defaulted"] = True
    if "blank_id" in arrays:
        b = arrays["blank_id"]
        if b.shape == () and np.issubdtype(b.dtype, np.integer):
            h["blank_id"] = None if int(b) == NPZ_NO_BLANK else int(b)
        else:
            h["blank_id"] = _scalar(b)
    if "source" in arrays:
        h["source"] = _scalar(arrays["source"])
    if "meta_json" in arrays:
        txt = _scalar(arrays["meta_json"])
        try:
            h["meta"] = json.loads(str(txt), parse_constant=_reject_constant, parse_int=json_int)
        except ValueError as e:
            raw.issues.append(Issue("NTS-META-JSON", "4.1", f"meta_json is not valid JSON: {e}"))
            h["meta"] = _MISSING_META
    for k in ("frame_period", "latency"):
        if k in arrays:
            h[k] = _scalar(arrays[k])
    if "log_probs" in arrays:
        lp = arrays["log_probs"]
        if np.issubdtype(lp.dtype, np.number):
            raw.log_probs = lp.astype(np.float64)
        else:
            raw.issues.append(Issue("NTS-LP-2D", "3.1", f"log_probs has a non-numeric dtype {lp.dtype}"))
    if "frame_times" in arrays:
        ft = arrays["frame_times"]
        if np.issubdtype(ft.dtype, np.number):
            raw.frame_times = ft.astype(np.float64)
        else:
            raw.issues.append(Issue("NTS-FT-SHAPE", "3.1", f"frame_times has a non-numeric dtype {ft.dtype}"))
    return raw


class _MissingMeta:
    """Marker: meta was present but not parseable."""

    def __repr__(self) -> str:
        return "<unparseable meta>"


_MISSING_META = _MissingMeta()


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a JSON value")


def _lp_value(x: Any) -> float:
    """One JSON log-probability: a number, or null for -inf (6.2 rule 3)."""
    if x is None:
        return -math.inf
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise TypeError(f"{x!r} is not a number or null")
    return float(x)


def read_jsonl(path: str | PathLike[str]) -> RawStream:
    """Read a JSON Lines stream (spec 6.2) without validation.

    This single-stream reader reports a second header before ``end`` as
    an issue. For header transitions, ``fidetype.open_stream`` yields each
    header. The nts-conform check command validates each stream separately.

    Unknown event types are counted and ignored (6.2 rule 5). Sparse
    frames are kept in ``sparse_frames`` and also expanded to dense rows
    as spec 3.3 says (rest mass spread uniformly).
    """
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raw = RawStream(format="jsonl", path=str(path), parsed=False)
        raw.issues.append(Issue("NTS-PARSE", "6.2", f"cannot read the file as UTF-8: {e}"))
        return raw
    raw, objs, _ = next(_jsonl_parts(data, str(path), split_headers=False))
    return _assemble_jsonl(raw, objs)


def _jsonl_parts(data: bytes, source: str, *, split_headers: bool) -> Iterator[
    tuple[RawStream, list[tuple[int, Any]], list[str]]
]:
    """Keep physical line numbers and parse errors with their stream.

    Only a header-led input has stream boundaries. Never split a decision
    log or discard a malformed prefix to make a later header look valid.
    """
    raw = RawStream(format="jsonl", path=source)
    objs: list[tuple[int, Any]] = []
    profile_errors: list[str] = []
    is_input = False
    for n, encoded in enumerate(data.splitlines(), start=1):
        if raw.has_end:
            # GEN-7: recognize Unicode whitespace without rejecting malformed suffix bytes.
            if encoded.decode("utf-8", errors="replace").strip():
                raw.lines_after_end += 1
            continue
        try:
            line = encoded.decode("utf-8")
            if not line.strip():
                continue
            event = json.loads(line, parse_constant=_reject_constant, parse_int=json_int)
        except (ValueError, RecursionError) as e:
            raw.parsed = False
            raw.issues.append(Issue("NTS-PARSE", "6.2", f"line {n} is not a JSON value: {e}"))
            profile_errors.append(f"line {n}: not JSON: {e}")
            continue
        kind = event.get("type") if isinstance(event, dict) else None
        if not objs:
            is_input = kind == "header"
        elif split_headers and is_input and kind == "header":
            yield raw, objs, profile_errors
            raw = RawStream(format="jsonl", path=source)
            objs, profile_errors = [], []
        elif kind == "end" and (is_input or not split_headers):
            raw.has_end = True
        if not isinstance(kind, str):
            profile_errors.append(f"line {n}: not an object with a string type")
        objs.append((n, event))
    yield raw, objs, profile_errors


def _assemble_jsonl(raw: RawStream, objs: list[tuple[int, Any]]) -> RawStream:
    """Build frame arrays using only this stream's header."""
    if not raw.parsed:
        return raw
    if not objs:
        raw.parsed = False
        raw.issues.append(Issue("NTS-JSONL-HEADER", "6.2.1", "the file has no header line"))
        return raw
    n0, head = objs[0]
    if not isinstance(head, dict) or head.get("type") != "header":
        raw.parsed = False
        raw.issues.append(Issue("NTS-JSONL-HEADER", "6.2.1", 'line 1 must be an object with "type": "header"'))
        return raw
    missing = [k for k in JSONL_HEADER_REQUIRED if k not in head]
    if missing:
        raw.issues.append(Issue("NTS-JSONL-HEADER", "6.2.1", f"the header lacks required fields {missing}"))
    raw.header = {k: v for k, v in head.items() if k != "type"}
    raw.unknown_keys = [k for k in head if k not in HEADER_KNOWN]
    if "meta" not in raw.header:
        raw.header["meta"] = {}
        raw.header["_meta_defaulted"] = True
    vocab = raw.header.get("vocab")
    V = len(vocab) if isinstance(vocab, list) else None
    rows: list[np.ndarray] = []
    times: list[float] = []
    stackable = True
    for n, obj in objs[1:]:
        if not isinstance(obj, dict) or not isinstance(obj.get("type"), str):
            raw.issues.append(Issue("NTS-JSONL-FRAME", "6.2", f"line {n} is not an event object with a string type"))
            stackable = False
            continue
        typ = obj["type"]
        if typ == "end":
            continue
        if typ == "header":
            raw.issues.append(Issue("NTS-JSONL-HEADER", "6.2.1", f"line {n}: a second header"))
            continue
        if typ in TIMED_TYPES and any(k in obj for k in TIMING_KEYS):
            raw.timed.append({**{k: obj[k] for k in TIMING_KEYS if k in obj}, "_line": n})
        if typ not in EVENT_TYPES:
            raw.ignored_events += 1  # 6.2 rule 5
            if typ == "trust_decision":
                raw.td_lines.append(n)  # trust layer output: not allowed in an input stream (TD-4)
            continue
        if typ != "frame":
            obj = dict(obj)
            obj["_line"] = n
            raw.events.append(obj)
            continue
        t = obj.get("t", _MISSING)
        if isinstance(t, bool) or not isinstance(t, (int, float)):
            raw.issues.append(Issue("NTS-JSONL-FRAME", "6.2.2", f"line {n}: frame without a numeric t"))
            stackable = False
            continue
        row: np.ndarray | None
        try:
            if "log_probs" in obj:
                lp = obj["log_probs"]
                if not isinstance(lp, list):
                    raise TypeError("log_probs is not a list")
                row = np.array([_lp_value(x) for x in lp], dtype=np.float64)
                dense_sparse_keys_check(obj)
            elif "top_ids" in obj or "top_log_probs" in obj:
                row = _sparse_row(obj, V, n, raw, len(rows))
            else:
                raise TypeError("frame has neither log_probs nor top_ids/top_log_probs")
        except (TypeError, ValueError) as e:
            raw.issues.append(Issue("NTS-JSONL-FRAME", "6.2.2", f"line {n}: {e}"))
            stackable = False
            continue
        if row is None:
            stackable = False
            continue
        rows.append(row)
        times.append(float(t))
    if stackable:
        if not rows:
            raw.log_probs = np.zeros((0, V or 0), dtype=np.float64)
        elif len({r.shape[0] for r in rows}) == 1:
            raw.log_probs = np.stack(rows)
        else:
            raw.issues.append(Issue("NTS-V-MATCH", "5.1.2", "frames have different numbers of log-probabilities"))
        raw.frame_times = np.array(times, dtype=np.float64)
    return raw


def _sparse_row(obj: dict, V: int | None, n: int, raw: RawStream, index: int = 0) -> np.ndarray | None:
    ids = obj.get("top_ids")
    vals = obj.get("top_log_probs")
    rest = obj.get("rest_log_prob", None)
    info = {"_line": n, "_index": index, "top_ids": ids, "top_log_probs": vals, "rest_log_prob": rest}
    raw.sparse_frames.append(info)
    if not isinstance(ids, list) or not isinstance(vals, list) or len(ids) != len(vals):
        raise ValueError("sparse frame needs top_ids and top_log_probs lists of the same length")
    if V is None:
        return None
    if any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < V for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("top_ids must be unique integers in 0..V-1")
    lv = [_lp_value(x) for x in vals]
    r = _lp_value(rest)
    row = np.full(V, -math.inf)
    k = len(ids)
    if V > k and r > -math.inf:
        row[:] = r - math.log(V - k)  # 3.3: spread the rest mass uniformly
    elif V == k and math.isfinite(r):
        raw._sparse_rest[index] = r
    for i, x in zip(ids, lv):
        row[i] = x
    info["_rest"] = r
    info["_vals"] = lv
    return row


def read_raw(path: str | PathLike[str]) -> RawStream:
    """Read a file by its extension: ``.npz`` or ``.jsonl`` / ``.ndjson``."""
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".npz":
        return read_npz(p)
    if suf in (".jsonl", ".ndjson", ".json"):
        return read_jsonl(p)
    raise ValueError(f"unknown stream file type {p.suffix!r} (use .npz or .jsonl)")


# --- writers ------------------------------------------------------------------


def _json_lp(row: np.ndarray, decimals: int = 6) -> list[float | None]:
    return [None if v == -math.inf else round(float(v), decimals) for v in row]


def _precision_rows(raw: RawStream) -> dict[int, dict[str, Any]]:
    """Retain sparse encoding if float32 or six-decimal dense export would fail FRM-3."""
    keep: dict[int, dict[str, Any]] = {}
    if raw.log_probs is None:
        return keep
    for frame in raw.sparse_frames:
        i = frame["_index"]
        if i in raw._sparse_rest:
            continue  # already retained for FRM-5
        row = raw.log_probs[i].astype(np.float32).astype(np.float64)
        rounded = np.array([_lp_value(value) for value in _json_lp(row)])
        stages = np.stack([row, rounded, rounded.astype(np.float32)])
        if np.any(np.abs(_logsumexp_rows(stages)) > NORM_TOL):
            keep[i] = {key: frame[key] for key in ("top_ids", "top_log_probs", "rest_log_prob")}
    return keep


def write_jsonl(
    stream: NeuralTextStream,
    path: str | PathLike[str],
    events: list[dict[str, Any]] | None = None,
    end: bool = True,
    extra_header: dict[str, Any] | None = None,
) -> None:
    """Write the frame core of ``stream`` as JSON Lines (spec 6.2).

    ``events`` are written after the frames (each a dict with ``type``).
    ``-inf`` becomes ``null`` (6.2 rule 3).
    """
    from fidetype.writer import _frame_values

    head: dict[str, Any] = {
        "type": "header",
        "spec_version": stream.version,
        "vocab": list(stream.vocab),
        "vocab_type": stream.vocab_type,
        "blank_id": stream.blank_id,
        "source": stream.source,
    }
    if stream.frame_period is not None:
        head["frame_period"] = stream.frame_period
    if stream.latency is not None:
        head["latency"] = stream.latency
    head.update(extra_header or {})
    head["meta"] = stream.meta
    lines = [json.dumps(head, ensure_ascii=False, allow_nan=False)]
    if isinstance(stream, _SparseStream):
        stream.validate()
        rest, rows = stream._rest, stream._wire_probs()
    else:
        rest, rows = {}, stream.log_probs
    rounded = [round(float(t), 9) for t in stream.frame_times]
    for i, (t, row) in enumerate(zip(stream.frame_times, rows)):
        # Keep every member of a tie at full precision, including the first.
        collision = (i > 0 and rounded[i] == rounded[i - 1]) or (
            i + 1 < len(rounded) and rounded[i] == rounded[i + 1]
        )
        frame: dict[str, Any] = {"type": "frame", "t": float(t) if collision else rounded[i]}
        if isinstance(stream, _SparseStream) and i in stream._wire and np.array_equal(row, stream._original[i]):
            frame.update(stream._wire[i])
        elif i in rest:
            values = [None if x == -math.inf else float(x) for x in row]
            frame.update(top_ids=list(range(len(row))), top_log_probs=values, rest_log_prob=rest[i])
        else:
            frame["log_probs"] = _frame_values(row, float(_logsumexp_rows(row[None, :])[0]))
        lines.append(json.dumps(frame, allow_nan=False))
    for e in events or []:
        lines.append(json.dumps(e, ensure_ascii=False, allow_nan=False))
    if end:
        lines.append(json.dumps({"type": "end"}))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# --- reference consumer ------------------------------------------------------------


@dataclass
class ConsumedStream:
    """What the reference consumer returns for an accepted file."""

    stream: NeuralTextStream
    events: list[dict[str, Any]]
    ignored_events: int
    unknown_keys: list[str]
    vocab_type_defaulted: bool
    #: Sorted ids of the advisory checks that warn (P1-16 / P7-02).
    warnings: list[str] = field(default_factory=list)
    #: Highest stream level reached: core, trust-ready or provenance (P7-02).
    level: str | None = None


def load_stream(path: str | PathLike[str]) -> ConsumedStream:
    """The reference consumer: read a stream file and accept or reject it.

    It accepts a file when every Core-level MUST check passes (see
    :mod:`fidetype.conformance.checks`). Otherwise it raises
    :class:`StreamRejected` with the first failing clause.
    """
    from fidetype.conformance.checks import run_checks  # local import: no cycle at import time

    raw = read_raw(path)
    results = run_checks(raw)
    for r in results:
        if r.status == "fail" and r.blocks("core"):
            raise StreamRejected(f"[{r.check_id}, spec {r.clause}] {r.message}", r.clause)
    h = raw.header
    fields: dict[str, Any] = dict(
        log_probs=raw.log_probs if raw.log_probs is not None else np.zeros((0, len(h["vocab"]))),
        frame_times=raw.frame_times if raw.frame_times is not None else np.zeros(0),
        vocab=list(h["vocab"]),
        blank_id=h.get("blank_id"),
        source=h.get("source", "unknown"),
        meta=dict(h.get("meta") or {}),
        version=h["spec_version"],
        vocab_type=h.get("vocab_type", "char"),
        frame_period=h.get("frame_period"),
        latency=h.get("latency"),
    )
    wire = _precision_rows(raw)
    stream = (_SparseStream(sparse_rest=raw._sparse_rest, sparse_rows=wire, **fields) if raw._sparse_rest or wire
              else NeuralTextStream(**fields))
    events = [{k: v for k, v in e.items() if k != "_line"} for e in raw.events]
    from fidetype.conformance.report import levels_passed

    warns = sorted({r.check_id for r in results if r.outcome == "warn"})
    lv = levels_passed(results)
    return ConsumedStream(stream, events, raw.ignored_events, raw.unknown_keys, bool(h.get("_vocab_type_defaulted")),
                          warns, lv[-1] if lv else None)
