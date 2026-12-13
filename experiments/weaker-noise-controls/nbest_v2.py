"""Validate private, already decoded n-best mappings for one FrozenDecoderPipeline.

Pass **prepare_nbest_caches(p5, p6_cache=p6, previous=prior) to the constructor.
Use the selected decoder's own P5 base, P6 extra, and previous signal-run
cache. The caller establishes their provenance before supplying them. A
20-byte SHA-1 key identifies only the contiguous float32 frame bytes, not
the decoder that produced the candidates. Never pool caches across decoders.

P5 is required (an explicit empty mapping is valid). The decoder applies
P6 overrides, then uses previous rows for misses, then decodes on CPU. An
empty candidate list is a hit. This adapter takes no paths or serialized
input and has no file, logging, or persistence side effects.
"""

from collections.abc import Mapping
import math
from numbers import Real


def _number(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("expected a finite numeric cache field")
    try:
        value = float(value)
    except OverflowError:
        raise ValueError("numeric cache field exceeds float range") from None
    if not math.isfinite(value):
        raise ValueError("expected a finite numeric cache field")
    return value


def _row(record):
    fields = {"text", "score", "logp_acoustic", "logp_lm", "char_confidences"}
    if not isinstance(record, Mapping) or not {"text", "score"} <= record.keys() <= fields:
        raise ValueError("invalid base n-best record fields")
    text = record["text"]
    if type(text) is not str:
        raise ValueError("expected a candidate string")
    if text != " ".join(text.split()):
        raise ValueError("expected canonical candidate whitespace")
    row = {"text": text, "score": _number(record["score"])}
    for field in ("logp_acoustic", "logp_lm"):
        if field in record:
            value = _number(record[field])
            if value > 0:
                raise ValueError("expected a nonpositive candidate log probability")
            row[field] = value
    if "char_confidences" in record:
        values = record["char_confidences"]
        if not isinstance(values, (list, tuple)) or (values and len(values) != len(text)):
            raise ValueError("invalid character confidence alignment")
        confidences = [_number(v) for v in values]
        if any(v < 0 or v > 1 for v in confidences):
            raise ValueError("character confidence outside unit interval")
        row["char_confidences"] = confidences
    return row


def _cache(source):
    if not isinstance(source, Mapping):
        raise ValueError("expected an already decoded n-best mapping")
    checked = {}
    for key, records in source.items():
        if type(key) is not bytes or len(key) != 20:
            raise ValueError("expected a binary SHA-1 digest")
        if not isinstance(records, (list, tuple)):
            raise ValueError("expected an ordered candidate list")
        rows = []
        seen = set()
        for record in records:
            row = _row(record)
            if row["text"] in seen or (rows and row["score"] > rows[-1]["score"]):
                raise ValueError("expected distinct candidates in descending score order")
            seen.add(row["text"])
            rows.append(row)
        checked[key] = rows
    return checked


def prepare_nbest_caches(p5_cache, *, p6_cache=None, previous=None):
    """Return detached, validated cache kwargs, including any shadowed entries."""
    return {
        "p5_cache": _cache(p5_cache),
        "p6_cache": None if p6_cache is None else _cache(p6_cache),
        "previous": None if previous is None else _cache(previous),
    }
