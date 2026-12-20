import json
from pathlib import Path

import pytest

from fidetype.ghost.contract import STATE_NAMES
from fidetype.ghost.io.events import dumps, loads

SPEC = Path(__file__).resolve().parents[1] / "spec"
VECTORS = json.loads((SPEC / "conformance/ghost/state-events.json").read_text(encoding="utf8"))


def test_registry():
    manifest = (SPEC / "semconv/manifest.yaml").read_text(encoding="utf8")
    draft = manifest.split("draft_events:", 1)[1].split("\nspec:", 1)[0]
    assert "values: [" + ", ".join(STATE_NAMES) + "]" in draft
    assert {row["state"] for row in VECTORS["valid"]} == set(STATE_NAMES)


@pytest.mark.parametrize("row", VECTORS["valid"])
def test_roundtrip(row):
    assert json.loads(dumps(loads(json.dumps(row)))) == row


@pytest.mark.parametrize("row", VECTORS["invalid"])
def test_reject(row):
    with pytest.raises(ValueError):
        loads(json.dumps(row))


def test_duplicate():
    with pytest.raises(ValueError, match="duplicate"):
        loads('{"p":0,' + json.dumps(VECTORS["valid"][0])[1:])


def test_scalar_strings():
    event = loads(json.dumps(VECTORS["valid"][0]))
    event.provenance["\U0001f600"] = "one"
    assert loads(dumps(event)) == event
    event.provenance["\ud83d\ude00"] = "two"
    with pytest.raises(ValueError):
        dumps(event)
    with pytest.raises(ValueError):
        loads(json.dumps(dict(VECTORS["valid"][0], model="\ud800")))
