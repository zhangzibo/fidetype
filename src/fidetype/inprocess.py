"""Experimental bounded, single-producer/single-consumer NTS event transport."""

from collections import deque
from contextlib import contextmanager
import hashlib
import json
from threading import Condition

from .collector.processors import (
    PROFILE_EVENT_TYPES, header_errors, profile_event_errors, profile_header_errors,
)
from .conformance import checks
from .conformance.io import JSONL_HEADER_REQUIRED, TIMED_TYPES, RawStream, _sparse_row
from .conformance.profiles.fep0001 import declaration_errors, evidence_errors, score_errors, segment_errors
from .streams.spec import json_int
from .trust.streaming import frame_row, parse_event


class StreamLost(RuntimeError):
    """The open segment was cut. Its buffered input must not produce a final decision."""


def _check_object_keys(value):
    """Check every object before the JSON encoder can coerce its keys."""
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise TypeError("expected a JSON string key")
            _check_object_keys(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            _check_object_keys(child)


class InProcessStream:
    """One NTS input stream. send() and next() block until capacity or data is available."""

    def __init__(self, *, capacity=64, max_event_bytes=1024 * 1024, max_ids=65536):
        if not all(type(n) is int and n > 0 for n in (capacity, max_event_bytes, max_ids)):
            raise ValueError("transport limits must be positive integers")
        self._capacity = capacity
        self._max_bytes = max_event_bytes
        self._max_ids = max_ids
        self._condition = Condition()
        self._pending = deque()
        self._ended = False
        self._lost = False
        self._header = None
        self._last_t = float("-inf")
        self._ids = set()
        self._last_control = []
        self._line = 0

    def _validate(self, event):
        kind = event["type"]
        record = {**event, "_line": self._line + 1}
        if kind == "header":
            if (not all(k in event for k in JSONL_HEADER_REQUIRED)
                    or header_errors(event) or profile_header_errors(event) or declaration_errors([record])):
                raise ValueError("invalid header")
            self._release_validation_state()
            self._header = event
            self._last_t = float("-inf")
            return
        if self._header is None or kind in ("fidetype.text_correction", "trust_decision", "ws_status"):
            raise ValueError("invalid input event")
        raw = RawStream(format="jsonl", header=self._header, events=[record])
        if kind in TIMED_TYPES:
            raw.timed = [record]
            if checks.c_evt_timing(raw)[0] == "fail":
                raise ValueError("invalid timestamps")
        if kind == "frame":
            t = event.get("t")
            if type(t) not in (float, int) or not self._last_t < t < float("inf"):
                raise ValueError("invalid frame time")
            width = len(self._header["vocab"])
            if "log_probs" in event:
                frame_row(event, width)
            else:
                row = _sparse_row(event, width, record["_line"], raw)
                raw.log_probs = row.reshape(1, width)
                if checks.c_sparse(raw)[0] == "fail" or checks.c_norm(raw)[0] == "fail":
                    raise ValueError("invalid sparse probability mass")
            self._last_t = t
        elif kind == "segment_end":
            if segment_errors([self._header, {"type": "frame", "t": self._last_t}, record]):
                raise ValueError("invalid segment boundary")
        elif kind == "hypothesis":
            if (checks.c_evt_hyp(raw)[0] == "fail" or score_errors([record])
                    or evidence_errors([record]) or declaration_errors([record])):
                raise ValueError("invalid hypothesis")
        else:
            check = {"decision": checks.c_evt_decision, "pointer": checks.c_evt_pointer,
                     "signal_quality": checks.c_evt_sq}.get(kind)
            if check and check(raw)[0] == "fail":
                raise ValueError("invalid event fields")
            if kind in PROFILE_EVENT_TYPES:
                if profile_event_errors(self._header, self._last_control, event, record["_line"]):
                    raise ValueError("invalid profile event")
                if kind == "control" and event.get("source", "decoder") == "decoder":
                    self._last_control = [record]
        if kind in ("intent", "hypothesis"):
            key = (kind, hashlib.sha256(event["id"].encode()).digest())
            if key in self._ids or len(self._ids) >= self._max_ids:
                raise ValueError("duplicate id or id limit exceeded")
            self._ids.add(key)

    def send(self, event):
        """Queue a detached JSON event. Invalid input cuts the stream and wakes the reader."""
        with self._condition:
            self._condition.wait_for(lambda: self._lost or self._ended or len(self._pending) < self._capacity)
            if self._lost:
                raise StreamLost("stream cancelled")
            if self._ended:
                raise ValueError("stream already ended")
            try:
                if not isinstance(event, dict):
                    raise TypeError("expected an event object")
                _check_object_keys(event)
                data = json.dumps(event, ensure_ascii=False, allow_nan=False).encode("utf-8")
                if len(data) > self._max_bytes:
                    raise ValueError("event exceeds byte limit")
                obj = parse_event(json.loads(data, parse_int=json_int))
                self._validate(obj)
            except (ValueError, TypeError, OverflowError, RecursionError, IndexError, KeyError, AttributeError):
                self.cancel()
            else:
                self._line += 1
                self._pending.append(data)
                self._ended = obj["type"] == "end"
                if self._ended:
                    self._release_validation_state()
                self._condition.notify_all()
                return
        raise ValueError("invalid in-process stream event")

    def _release_validation_state(self):
        self._header = None
        self._ids.clear()
        self._last_control.clear()

    def cancel(self):
        """Cut delivery immediately, discard queued events and unblock both endpoints."""
        with self._condition:
            if self._ended and not self._pending:
                return
            self._lost = True
            self._pending.clear()
            self._release_validation_state()
            self._condition.notify_all()

    @contextmanager
    def writer(self):
        """Send end on successful exit. Cancel on a producer exception."""
        try:
            yield self
            if not self._ended:
                self.send({"type": "end"})
        except BaseException:
            self.cancel()
            raise

    @contextmanager
    def reader(self):
        """Release a blocked producer if consumption stops early."""
        try:
            yield self
        finally:
            self.cancel()

    def __iter__(self):
        return self

    def __next__(self):
        with self._condition:
            self._condition.wait_for(lambda: self._pending or self._ended or self._lost)
            if self._lost:
                raise StreamLost("stream cancelled")
            if not self._pending:
                raise StopIteration
            data = self._pending.popleft()
            self._condition.notify_all()
        return json.loads(data)
