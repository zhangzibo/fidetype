"""Optional, session-local text corrections. All storage is in application memory."""

import json
import math
import re
import secrets
import threading
import time
from dataclasses import dataclass

from .commits import FULL, STREAM_EVENT_SCHEMA, as_word_count, commit_extent, has_invalid_word_count
from .conformance.io import TIMING_KEYS
from .conformance.profiles.fep0001 import td_format_errors
from .streams.spec import MAX_JSON_INT


class CorrectionError(ValueError):
    """A fixed reason code safe to report without the private input."""


def _valid_decision_fields(event):
    """Validate one in-memory text decision, including fields common to the wire bindings."""
    try:
        if td_format_errors(event):
            return False
        for key in ("set_size", "seq", "utterance", "ws_seq", "lsl_clamped", "lsl_dropped_before"):
            if key in event:
                value = event[key]
                minimum = 1 if key == "ws_seq" else 0
                if type(value) is not int or not minimum <= value <= MAX_JSON_INT:
                    return False
        for key in ("lsl", "ws"):
            if key in event and not isinstance(event[key], dict):
                return False
        for key in (*TIMING_KEYS, "lsl_t", "t_source", "ws_t_sent", "ws_t_recv"):
            if key in event and (type(event[key]) not in (int, float) or not math.isfinite(event[key])):
                return False
        times = [event[key] for key in TIMING_KEYS if key in event]
        return all(start <= end for start, end in zip(times, times[1:]))
    except (OverflowError, ValueError, TypeError):
        # Format diagnostics may quote input fields. Keep them inside this check.
        return False


def _fields(target_id, replacement):
    if type(target_id) is not str or not re.fullmatch("[0-9a-f]{32}", target_id):
        raise CorrectionError("invalid_target")
    if type(replacement) is str and 0 < len(replacement) <= 4096:
        try:
            if len(replacement.encode("utf-8")) <= 4096:
                return
        except UnicodeEncodeError:
            pass
    raise CorrectionError("invalid_replacement")


def encode_correction(target_id: str, replacement: str) -> bytes:
    """Encode one private UTF-8 JSON line, including its LF terminator."""
    _fields(target_id, replacement)
    event = dict(type="fidetype.text_correction", target_id=target_id, replacement=replacement)
    return (json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise CorrectionError("duplicate_field")
    return obj


def decode_correction(line: bytes) -> tuple[str, str]:
    """Decode one record. Authorization and occurrence resolution belong to the sink."""
    if type(line) is not bytes:
        raise CorrectionError("invalid_record")
    body = line.removesuffix(b"\r\n") if line.endswith(b"\r\n") else line.removesuffix(b"\n")
    if b"\r" in body or b"\n" in body:
        raise CorrectionError("invalid_record")
    try:
        obj = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        obj = None
    if (type(obj) is not dict or obj.keys() != {"type", "target_id", "replacement"}
            or obj["type"] != "fidetype.text_correction"):
        raise CorrectionError("invalid_record")
    _fields(obj["target_id"], obj["replacement"])
    return obj["target_id"], obj["replacement"]


@dataclass(frozen=True, eq=False, repr=False)
class Grant:
    session: str
    destination: str
    purpose: str
    retention_seconds: float


class LocalCorrections:
    """One private in-memory sink owned by an application. Starts disabled."""

    def __init__(self):
        self._lock = threading.RLock()
        self._grant = None
        self._timer = None
        self._by_occurrence = {}
        self._segments = {}
        self._presented = set()
        self._labels = {}

    def _clear(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._grant = None
        self._by_occurrence.clear()
        self._segments.clear()
        self._presented.clear()
        self._labels.clear()

    def enable(self, *, session: str, destination: str, purpose: str,
               retention_seconds: float, consent: bool) -> Grant:
        """Call after the user grants this exact scope. Replaces the previous grant."""
        with self._lock:
            self._clear()
            if (consent is not True or not all(type(s) is str and s.strip() for s in
                                               (session, destination, purpose))
                    or type(retention_seconds) not in (int, float)
                    or not 0 < retention_seconds <= threading.TIMEOUT_MAX):
                raise CorrectionError("invalid_grant")
            grant = Grant(session, destination, purpose, retention_seconds)
            self._deadline = time.monotonic() + retention_seconds
            self._timer = threading.Timer(retention_seconds, self.revoke, args=(grant,))
            self._timer.daemon = True
            self._timer.start()
            self._grant = grant
            return grant

    def revoke(self, grant: Grant):
        """Use on opt-out or session end. An obsolete handle cannot revoke a new grant."""
        with self._lock:
            if self._grant is grant:
                self._clear()

    def _authorize(self, grant):
        if self._grant is not None and time.monotonic() >= self._deadline:
            self._clear()
        if self._grant is None or self._grant is not grant:
            raise CorrectionError("inactive_grant")

    def delivered(self, grant: Grant, occurrence: str, decision: dict, delivered_text: str) -> str | None:
        """Bind a successful host insertion. Supply its stable session-local receipt ID."""
        with self._lock:
            self._authorize(grant)
            if type(occurrence) is not str or not occurrence:
                raise CorrectionError("invalid_occurrence")
            if (type(decision) is not dict or decision.get("session", grant.session) != grant.session
                    or decision.get("type") != "trust_decision" or decision.get("profile", "text") != "text"
                    or decision.get("is_final") is not True or decision.get("action") != "COMMIT"
                    or decision.get("schema") == STREAM_EVENT_SCHEMA or commit_extent(decision) != FULL
                    or has_invalid_word_count(decision)
                    or ("complete" in decision and type(decision["complete"]) is not bool)):
                return None
            if not _valid_decision_fields(decision):
                return None
            shown = decision.get("shown")
            if (type(delivered_text) is not str or not delivered_text.strip() or not isinstance(shown, list)
                    or not shown or shown[0] != delivered_text):
                return None
            count = len(delivered_text.split())
            if any(as_word_count(decision[k]) != count for k in ("n_words_top1", "n_words_committed")
                   if decision.get(k) is not None):
                return None
            if occurrence in self._by_occurrence:
                target = self._by_occurrence[occurrence]
                if self._segments[target] != delivered_text:
                    raise CorrectionError("occurrence_conflict")
                self._authorize(grant)
                return target
            target = secrets.token_hex(16)
            while target in self._segments:
                target = secrets.token_hex(16)
            self._authorize(grant)
            self._by_occurrence[occurrence] = target
            self._segments[target] = delivered_text
            return target

    def present(self, grant: Grant, target_id: str) -> str:
        """Return the delivered segment for the application's explicit correction dialog."""
        with self._lock:
            self._authorize(grant)
            if type(target_id) is not str or target_id not in self._segments:
                raise CorrectionError("unknown_target")
            self._presented.add(target_id)
            return self._segments[target_id]

    def submit(self, grant: Grant, target_id: str, replacement: str, *, confirmed: bool) -> bool:
        """Submit from the dialog's full-replacement action. True means first application."""
        with self._lock:
            self._authorize(grant)
            if confirmed is not True or type(target_id) is not str or target_id not in self._presented:
                raise CorrectionError("submission_not_confirmed")
            return self.receive(grant, encode_correction(target_id, replacement))

    def receive(self, grant: Grant, line: bytes) -> bool:
        """Receive a correction from the authorized private writer; compare decoded fields."""
        with self._lock:
            self._authorize(grant)
            target, replacement = decode_correction(line)
            self._authorize(grant)
            if target not in self._segments:
                raise CorrectionError("unknown_target")
            if target in self._labels:
                if replacement != self._labels[target]:
                    raise CorrectionError("replacement_conflict")
                return False
            self._labels[target] = replacement
            return True

    def read(self, grant: Grant, target_id: str) -> bytes | None:
        """Read the private JSON line for this binding, or None before submission."""
        with self._lock:
            self._authorize(grant)
            if type(target_id) is not str or target_id not in self._segments:
                raise CorrectionError("unknown_target")
            if target_id in self._labels:
                line = encode_correction(target_id, self._labels[target_id])
                self._authorize(grant)
                return line
            return None
