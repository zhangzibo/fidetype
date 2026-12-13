"""Application-owned sink for final navigation switch decisions."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from math import isfinite
from threading import current_thread
from typing import Any

from fidetype.collector.exporters import Exporter
from fidetype.collector.receivers import Item
from fidetype.conformance.io import TIMING_KEYS
from fidetype.conformance.profiles.fep0003 import td_intent_format_errors


# Apple's report 2, with the default next and previous button indices (1 and 2).
_PRESSED = {"intent.next": bytes.fromhex("02 02 00 00 00"),
            "intent.previous": bytes.fromhex("02 04 00 00 00")}
_RELEASED = bytes.fromhex("02 00 00 00 00")


def _index(value: Any) -> bool:
    return type(value) is int and 0 <= value < 2**53


def _valid_timing(event: dict[str, Any]) -> bool:
    previous = None
    for key in TIMING_KEYS:
        if key in event:
            value = event[key]
            if type(value) not in (int, float) or not isfinite(value):
                return False
            if previous is not None and value < previous:
                return False
            previous = value
    return True


class BciHidExporter(Exporter):
    """One opt-in binding, used synchronously on the owning application's thread."""

    type = "bci_hid"

    def __init__(self, name: str, log: Callable[[str], None], *, stream: str, session: str,
                 config_id: str, vocab_id: str,
                 sink: Callable[[tuple[bytes, bytes], dict[str, Any]], None]) -> None:
        super().__init__(name, log)
        if not all(isinstance(key, str) and key.strip() for key in (stream, session, config_id, vocab_id)):
            raise ValueError("A stream, session, trust configuration and vocabulary are required")
        if not callable(sink):
            raise ValueError("An application-owned callback is required")
        self._stream = stream
        self._session = session
        self._config = config_id
        self._vocab = vocab_id
        self._sink = sink
        self._owner = current_thread()
        self._stopped = False
        self._delivering = False
        self._seq = -1
        self._unit = -1
        self._closed_unit = -1

    def stop(self) -> None:
        self._stopped = True

    def deliver(self, items: list[Item]) -> None:
        # Consume final identities even if the optional licence gate refuses delivery.
        self.export(items)

    def export(self, items: list[Item]) -> None:
        if self._stopped or self._delivering or current_thread() is not self._owner:
            return
        self._delivering = True
        try:
            for source, event in items:
                if self._stopped:
                    break
                if source != self._stream:
                    continue
                if not isinstance(event, dict):
                    self.stop()
                    break
                if event.get("session") == self._session:
                    self._decision(source, event)
        finally:
            self._delivering = False

    def _decision(self, source: str, event: dict[str, Any]) -> None:
        if event.get("type") != "trust_decision":
            return
        seq = event.get("seq")
        if not _index(seq) or seq <= self._seq:
            self.stop()
            return
        self._seq = seq  # Sequence numbers are shared across decision profiles.
        if event.get("profile") != "intent":
            return
        unit = event.get("unit")
        if not _index(unit) or type(event.get("is_final")) is not bool:
            self.stop()
            return
        if unit < self._unit or unit == self._closed_unit:
            return
        self._unit = unit
        if not event["is_final"]:
            return
        self._closed_unit = unit
        intent = event.get("intent")
        if (event.get("action") != "COMMIT" or event.get("risk_class") != "safe"
                or event.get("role", "action") != "action"
                or not isinstance(intent, str) or intent not in _PRESSED
                or event.get("config_id") != self._config or event.get("vocab_id") != self._vocab
                or event.get("score_semantics") != "calibrated_prob"
                or any(k in event for k in ("confirmation_of", "confirmed_via", "undo_of", "offered"))):
            return
        try:
            if ("set_size" in event and not _index(event["set_size"])) or not _valid_timing(event):
                return
            if td_intent_format_errors(event):
                return
        except (TypeError, OverflowError):
            return  # Invalid JSON field types or unrepresentable numeric values.
        source_input = event.get("input", {})
        if ("score_semantics" in source_input
                and source_input["score_semantics"] not in ("calibrated_prob", "uncalibrated_prob")):
            return
        probability, threshold = event["p_top1"], event.get("threshold")
        if probability is None or threshold is None or probability < threshold:
            return
        if self.licence_gate and not self.licence_gate.admit([(source, event)]):
            return
        try:
            self._sink((_PRESSED[intent], _RELEASED), deepcopy(event))
        except Exception:
            self.stop()  # The sink may already have consumed the pair.
            raise
        self.counts["exported"] += 1
