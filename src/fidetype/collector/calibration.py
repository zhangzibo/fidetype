"""Local, opt-in routing of finalized typing corrections to one personal guard.

The service owns the binding to an authenticated subject and session. Serialize
these calls with guard processing. Observe only decisions emitted by that guard,
before fan-out. Supply settled feedback (after revision/undo resolution) on a
private channel. Retire the route and its controller when the binding ends.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import weakref
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from fidetype.trust.privacy import ConsentRecord
from fidetype.typing_ui.feedback import LABEL_MAP, RECORD_SCHEMA, USER_FEEDBACK

if TYPE_CHECKING:
    from fidetype.collector.processors import GuardProcessor


def _index(value: object) -> bool:
    return type(value) is int and value >= 0


def _input_digest(ref: object) -> bytes:
    # The typing record copies the exported JSON input reference, including any
    # Collector provenance additions. Snapshot it without retaining the payload.
    encoded = json.dumps(ref, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).digest()


@dataclass(frozen=True)
class _Target:
    seq: int
    token: str
    input_digest: bytes
    result: weakref.ReferenceType
    personal_pending: weakref.ReferenceType


class CorrectionRoute:
    """One guard/profile/session binding. Keeps only bounded in-memory decision references."""

    def __init__(self, processor: GuardProcessor, *, user_hash: str, session: str,
                 consent: ConsentRecord, capacity: int = 4096):
        personal = processor.personal
        if personal is None or processor.online is not None or processor.guard is not personal.guard:
            raise ValueError("correction routing requires a personal guard in profile mode")
        if personal.profile.user_hash != user_hash or personal.profile.consent_ref != consent.ref:
            raise ValueError("profile binding mismatch")
        if not isinstance(session, str) or not session or not _index(capacity) or capacity == 0:
            raise ValueError("invalid route settings")
        self._processor = processor
        self._personal = personal
        self._user = user_hash
        self._session = session
        # The update loop may record its session. Keep the transport's raw name out.
        self._update_session = hashlib.sha256(session.encode("utf-8")).hexdigest()
        self._consent = consent
        self._capacity = capacity
        self._pending: dict[int, _Target] = {}
        self._last_seq = self._last_utterance = -1
        self._closed = False

    def close(self) -> None:
        self._closed = True
        self._pending.clear()

    def _active(self) -> bool:
        profile = self._personal.profile
        if (self._processor.personal is not self._personal or self._processor.online is not None
                or self._processor.guard is not self._personal.guard
                or profile.user_hash != self._user or profile.consent_ref != self._consent.ref
                or not self._consent.allows("calibrate") or not self._consent.allows("personalise")):
            self.close()
        return not self._closed

    def observe(self, event: Mapping) -> str | None:
        """Return the private decision_token to carry with this original UI entry."""
        if (not self._active() or event.get("type") != "trust_decision"
                or event.get("is_final") is not True or event.get("session") != self._session):
            return
        seq, utt = event.get("seq"), event.get("utterance")
        if not _index(seq) or not _index(utt):
            return
        if seq <= self._last_seq or utt <= self._last_utterance:
            self.close()  # ambiguous or replayed producer identity
            return
        self._last_seq, self._last_utterance = seq, utt
        result = self._processor.results.get((self._session, utt))
        if (result is None or event.get("config_id") != result.config_id
                or event.get("action") != result.raw_action
                or (result.action == "commit" and event.get("complete") is not True)):
            return
        personal_pending = self._personal._pending.get(result.seq)
        if personal_pending is None:
            return
        token = secrets.token_hex(32)
        self._pending[utt] = _Target(seq, token, _input_digest(event.get("input")),
                                     weakref.ref(result), weakref.ref(personal_pending))
        if len(self._pending) > self._capacity:
            del self._pending[next(iter(self._pending))]
        return token

    def apply(self, record: Mapping, *, user_hash: str, session: str) -> str:
        """Consume one settled explicit correction. Return a text-free status."""
        if not self._active() or user_hash != self._user or session != self._session:
            return "ignored"
        action = record.get("action")
        if record.get("schema") != RECORD_SCHEMA or action not in ("corrected", "typed_myself"):
            return "ignored"
        dec, label = record.get("decision"), record.get("label")
        if not isinstance(dec, Mapping) or not isinstance(label, Mapping) or dec.get("session") != session:
            return "ignored"
        utt, seq = dec.get("utterance"), dec.get("seq")
        truth = label.get("truth")
        if (not _index(utt) or not _index(seq) or not _index(record.get("rev")) or not record["rev"]
                or not isinstance(truth, str) or not truth.strip() or label.get("source") != USER_FEEDBACK
                or (label.get("answer"), label.get("channel"), label.get("reliability")) != LABEL_MAP[action]):
            return "ignored"
        pending = self._pending.get(utt)
        result = self._processor.results.get((session, utt))
        if (pending is None or pending.seq != seq or record.get("decision_token") != pending.token
                or result is None or pending.result() is not result
                or dec.get("config_id") != result.config_id or dec.get("action") != result.raw_action
                or (action == "corrected") != (result.action == "commit")):
            return "ignored"
        try:
            if _input_digest(dec.get("input")) != pending.input_digest:
                return "ignored"
        except (TypeError, ValueError, RecursionError):
            return "ignored"
        # Collector results and PersonalTrust inputs have independent lifetimes.
        # The service serializes this check and feedback with decide/eviction.
        live = self._personal._pending.get(result.seq)
        if live is None or live is not pending.personal_pending():
            del self._pending[utt]
            return "ignored"
        del self._pending[utt]  # a failure after feedback must never replay the label
        self._processor.feedback(session, utt, truth)
        outcome = self._personal.maybe_recalibrate(session=self._update_session)
        if outcome is None:
            return "labelled"
        return "accepted" if outcome.accepted else "rejected"
