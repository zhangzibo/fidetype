"""Strict JSON boundary for the frozen StateEvent companion stream."""
import json
import sys
from dataclasses import fields

from fidetype.ghost.contract import CONTRACT_VERSION, StateEvent

_KEYS = {f.name for f in fields(StateEvent)} | {"contract"}


def _validate(obj: dict) -> None:
    if not isinstance(obj, dict) or set(obj) != _KEYS or obj["contract"] != CONTRACT_VERSION:
        raise ValueError("unexpected event fields or version")
    for key in ("model", "model_version", "state", "calibration_id"):
        if not isinstance(obj[key], str):
            raise ValueError(key)
    for key in ("t0", "t1", "t_emit", "p"):
        n = obj[key]
        if type(n) not in (int, float) or not -sys.float_info.max <= n <= sys.float_info.max:
            raise ValueError(key)
    if type(obj["abstain"]) is not bool or not isinstance(obj["sources"], list):
        raise ValueError("abstain or sources")
    p = obj["provenance"]
    if not isinstance(p, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in p.items()):
        raise ValueError("provenance")
    for value in (obj["calibration_id"], obj["model"], obj["model_version"], *p, *p.values()):
        value.encode("utf-8")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate event member")
    return obj


def loads(line: str) -> StateEvent:
    """Read one JSON event without coercing wrongly typed fields."""
    obj = json.loads(line, object_pairs_hook=_unique)
    _validate(obj)
    return StateEvent.from_dict(obj)


def dumps(event: StateEvent) -> str:
    """Write one event without a newline."""
    obj = {f.name: getattr(event, f.name) for f in fields(StateEvent)}
    obj.update(contract=CONTRACT_VERSION, sources=list(event.sources), provenance=dict(event.provenance))
    _validate(obj)
    StateEvent.from_dict(obj)
    return json.dumps(obj, allow_nan=False, separators=(",", ":"))
