"""Headerless NTS decision logs. Validate the whole log before returning or writing any records."""

from __future__ import annotations

import json
import math
from os import PathLike
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Protocol

from fidetype.streams.spec import json_int


class _Decision(Protocol):
    def to_event(self, *, spec_version: str | None = None) -> dict[str, Any]: ...


def _finite(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("decision log contains a non-finite number")
    return value


def _parse(line: str, number: int) -> dict[str, Any]:
    event = json.loads(line, parse_int=json_int, parse_float=_finite, parse_constant=_finite)
    if not isinstance(event, dict) or event.get("type") != "trust_decision":
        raise ValueError(f"line {number}: decision logs contain only trust_decision events (TD-11)")
    return event


def checked_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Check an already parsed log with the same integer rules as the file reader."""
    checked = [dict(_parse(json.dumps(row, allow_nan=False), n), _line=n)
               for n, row in enumerate(records, 1)]
    _validate(checked)
    return records


def _validate(events: list[dict[str, Any]], *, history: bool = True) -> None:
    from fidetype.conformance.profiles import fep0005

    if not events:
        raise ValueError("empty decision log")
    for event in events:
        errors = fep0005.td_control_format_errors(event)
        if errors:
            raise ValueError("; ".join(errors))
    errors = fep0005.td_order_errors(events) if history else []
    errors.extend(fep0005.safety_errors(events, check_history=history))
    if errors:
        raise ValueError("; ".join(errors))


def versioned_event(event: dict[str, Any], version: str) -> dict[str, Any]:
    """Check one producer record. References and ordering require a complete log."""
    if version not in ("0.1", "1.0"):
        raise ValueError("spec_version must be '0.1' or '1.0'")
    if "spec_version" in event and event["spec_version"] != version:
        raise ValueError("conflicting decision spec_version")
    event = dict(event, spec_version=version)
    _validate([_parse(json.dumps(event, allow_nan=False), 1)], history=False)
    return event


def read_decisions(path: str | PathLike[str]) -> list[dict[str, Any]]:
    """Read a complete decision log, including provisional and privacy records.

    These are records for inspection. Reading a log does not authorize any action.
    """
    events = []
    checked = []
    with Path(path).open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            if line.strip():
                event = _parse(line, number)
                events.append(event)
                checked.append(dict(event, _line=number))
    _validate(checked)
    return events


def replay_lines(records: Iterable[dict[str, Any]], *, checked: bool) -> Iterator[str]:
    """Validate an explicit-version replay session before writing its first line."""
    if not checked:
        for event in records:
            yield json.dumps(event, ensure_ascii=False)
        return
    lines = []
    events = []
    for number, event in enumerate(records, 1):
        line = json.dumps(event, ensure_ascii=False, allow_nan=False)
        events.append(dict(_parse(line, number), _line=number))
        lines.append(line)
    if events:
        _validate(events)
    yield from lines


def write_decisions(
    decisions: Iterable[_Decision | Mapping[str, Any]], path: str | PathLike[str], *,
    spec_version: str | None = None,
) -> Path:
    """Validate and write a finite batch of text, intent or control decisions.

    Use spec_version="1.0" for a 1.0 producer. By default preserve each
    record's own version, including the legacy omission. Do not renumber
    interleaved sessions or profiles. An invalid log leaves the file intact.
    """
    def records() -> Iterator[dict[str, Any]]:
        for decision in decisions:
            if isinstance(decision, Mapping):
                event = dict(decision)
                yield event if spec_version is None else versioned_event(event, spec_version)
            else:
                yield decision.to_event(spec_version=spec_version)

    lines = list(replay_lines(records(), checked=True))
    if not lines:
        raise ValueError("empty decision log")
    target = Path(path)
    target.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return target
