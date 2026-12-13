"""Record final text, intent and control decisions observed at this pipeline stage."""

from __future__ import annotations

import math
import re
import uuid
from pathlib import Path
from typing import Callable

from fidetype.collector.config import DECISION_EVENT_TYPES, ConfigError
from fidetype.collector.processors import Processor
from fidetype.collector.receivers import Item
from fidetype.trust.policy import Action
from fidetype.trust.provenance import ProvenanceLedger, sha256_hex

_ACTIONS = tuple(action.value for action in Action)


class ProvenanceProcessor(Processor):
    type = "provenance"

    def __init__(self, name: str, log: Callable[[str], None], path: Path) -> None:
        super().__init__(name, log)
        try:
            self.ledger = ProvenanceLedger(path, text_mode="omit", id_mode="omit")
        except (ValueError, KeyError, TypeError):
            raise ConfigError(f"processors.{name}.path: cannot continue this provenance ledger") from None
        self.counts["recorded"] = 0

    def _process(self, items: list[Item]) -> list[Item]:
        out = []
        for sid, event in items:
            kind = event.get("type")
            if kind not in DECISION_EVENT_TYPES or event.get("is_final") is not True:
                out.append((sid, event))
                continue
            action = event.get("action")
            context = {"component": "collector.provenance"}
            profile = event.get("profile", "text") if kind == "trust_decision" else kind.removesuffix("_decision")
            if profile in ("text", "intent", "control"):
                context["profile"] = profile
            config_id = event.get("config_id")
            if isinstance(config_id, str):
                if re.fullmatch(r"tcfg-[0-9a-f]{16}", config_id):
                    context["trust_config"] = {"id": config_id}
                else:
                    context["config_id_sha256"] = sha256_hex(config_id)
            context_id = self.ledger.record_context(context)
            source = event.get("input")
            reference = {}
            if isinstance(source, dict):
                for key in ("sha256", "stream_sha256", "hypothesis_sha256"):
                    value = source.get(key)
                    if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value):
                        reference[key] = value
                if isinstance(source.get("stream_id"), str):
                    reference["stream_id_sha256"] = sha256_hex(source["stream_id"])
                if profile == "control" and type(source.get("tick")) is int and source["tick"] >= 0:
                    reference["tick"] = source["tick"]
                frames = source.get("frame_range")
                if (isinstance(frames, list) and len(frames) == 2 and all(type(i) is int for i in frames)
                        and 0 <= frames[0] <= frames[1]):
                    reference["frame_range"] = frames
                if type(source.get("research_only")) is bool:
                    reference["research_only"] = source["research_only"]
            scores = {}
            for key in ("p_top1", "guard_risk", "set_size"):
                value = event.get(key)
                if type(value) is int or (type(value) is float and math.isfinite(value)):
                    scores[key] = value
            did = "dec-" + uuid.uuid4().hex
            body = {"decision_id": did, "context_id": context_id, "action": action if action in _ACTIONS else "unknown",
                    "input": reference, "scores": scores, "shown": [], "reason": "", "top1": None,
                    "word_choices": [], "n_candidates": None}
            if isinstance(action, str) and action not in _ACTIONS:
                body["unknown_action_sha256"] = sha256_hex(action)
            entry = self.ledger.append("decision", body)
            stamped = dict(event, collector_ledger_decision_id=did, collector_ledger_entry_hash=entry["hash"])
            stamped.setdefault("ledger_decision_id", did)
            out.append((sid, stamped))
            self.counts["recorded"] += 1
        return out
