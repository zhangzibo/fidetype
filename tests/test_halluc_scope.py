"""Pool scope line on the hallucination-benchmark score cards (tools/benchmark/add_halluc_scope.py, P13-20).

Done when: each hallucination-benchmark card with a pooled bound has a scope line (pool, not each session or day)
with a link to trust-guarantee section 4; no number changes; or a recorded reason says why a card needs none.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from fidetype.benchmark import hallucination as HB
from fidetype.benchmark.hub.recipe import card_json

ROOT = Path(__file__).resolve().parents[1]
CARDS = sorted(p for d in sorted((ROOT / "benchmark/results").glob("halluc-*")) for p in d.glob("*.card.json"))

_spec = importlib.util.spec_from_file_location("add_halluc_scope", ROOT / "tools/benchmark/add_halluc_scope.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)


def test_there_are_cards():
    assert len(CARDS) == 32


@pytest.mark.parametrize("path", CARDS, ids=[f"{p.parent.name}/{p.name}" for p in CARDS])
def test_every_pooled_card_has_a_scope_line(path):
    card = json.loads(path.read_text(encoding="utf-8"))
    why = T.no_scope_reason(card)
    if why:  # a card without a pooled bound needs no line; the tool records why
        assert "scope" not in card, why
        return
    s = card["scope"]
    single = T.POOL[card["rerun"]["track"]["data_track"]][1]
    assert T.SCOPE_MARK in s and f"not each {single}" in s and T.SECTION4 in s
    assert single in ("session", "day")
    assert list(card).index("scope") == list(card).index("rerun") - 1


def test_tool_is_idempotent_and_changes_no_other_key():
    for p in CARDS:
        text = p.read_text(encoding="utf-8")
        card = json.loads(text)
        assert card_json(T.with_scope(card)) == text, p.name  # a second run changes nothing
        bare = {k: v for k, v in card.items() if k != "scope"}
        assert T.with_scope(bare) == card, p.name  # the tool adds only the scope key, at the same place


def test_no_scope_for_a_card_without_a_pooled_bound():
    card = json.loads(CARDS[0].read_text(encoding="utf-8"))
    card.pop("scope", None)
    card["rerun"] = copy.deepcopy(card["rerun"])
    card["rerun"]["policy"]["guarantee"] = "none"
    assert T.no_scope_reason(card) and "scope" not in T.with_scope(card)


def test_unknown_data_track_is_an_error():
    card = json.loads(CARDS[0].read_text(encoding="utf-8"))
    card.pop("scope")
    card["rerun"] = copy.deepcopy(card["rerun"])
    card["rerun"]["track"]["data_track"] = "new-track"
    with pytest.raises(KeyError):
        T.with_scope(card)


def test_rescore_check_ignores_the_scope_line(tmp_path, monkeypatch):
    for folder in ("halluc-v0.1", "halluc-v0.2"):
        card = sorted((ROOT / "benchmark/results" / folder).glob("*.card.json"))[0]
        d = json.loads(card.read_text(encoding="utf-8"))
        assert "scope" in d
        args = d["rerun"]["command"].split()
        args = args[args.index("fidetype.benchmark.hallucination") + 1:]
        monkeypatch.chdir(ROOT)  # the recorded command uses paths relative to the repo root
        assert HB.main([*args, "--out", str(tmp_path / "new.json")]) == 0, folder
        assert "scope" not in json.loads((tmp_path / "new.json").read_text(encoding="utf-8"))
