"""The per-day tables of the B2T '25 "ours" CRC / LTT cards state both day rules (2026-12-01 wording fix).

The pre-registered day rule of the pooled-guard check (R3: CP upper end <= 2 alpha on each day with >= 36 test
trials) recorded these days as FAIL. The cards must not say "no safety finding" without that context."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CARDS = [("v0.1", "b2t25-t15-copytask"), ("v0.2", "b2t25-t15")]
EXPECTED_FAIL = {"crc": (12, 12), "ltt": (9, 12)}  # experiments/2026-11-25-pooled-guard-check/results.md


def _tool():
    import sys

    sys.path.insert(0, str(REPO / "tools" / "benchmark"))
    spec = importlib.util.spec_from_file_location("add_per_day_table", REPO / "tools/benchmark/add_per_day_table.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("method", ["crc", "ltt"])
@pytest.mark.parametrize("version,stem", CARDS)
def test_cards_state_the_preregistered_day_rule(version, stem, method):
    card = json.loads((REPO / "benchmark/results" / version / f"{stem}__ours__{method}.json").read_text(encoding="utf-8"))
    pg = card["per_group"]
    r3 = pg["preregistered_day_rule"]
    assert (len(r3["days_failing"]), r3["days_checked"]) == EXPECTED_FAIL[method] and r3["outcome"] == "FAIL"
    text = json.dumps(card)
    assert "there is no safety finding" not in text
    assert "No day is proven above alpha" in pg["note"] and "pre-registered day rule" in pg["note"]
    assert any(n.startswith("2026-12-01: wording of the per-day table corrected") for n in card["notes"])


def test_reconcile_is_idempotent_and_changes_no_number():
    t = _tool()
    from fidetype.benchmark.hub.recipe import card_json

    for version, stem in CARDS:
        for method in ("crc", "ltt"):
            text = (REPO / "benchmark/results" / version / f"{stem}__ours__{method}.json").read_text(encoding="utf-8")
            card = json.loads(text)
            once = t.reconcile(card)
            assert card_json(t.reconcile(once)) == card_json(once) == text
            for k in ("metrics", "safe_wpm", "guarantee", "n_trials", "controls"):
                assert once.get(k) == card.get(k)


def test_t12_guard_card_has_the_certificate_caveat():
    card = json.loads((REPO / "benchmark/results/v0.2/b2t24-t12__t12v2__guard.json").read_text(encoding="utf-8"))
    (note,) = [n for n in card["notes"] if n.startswith("2026-12-01: caveat on the certificate")]
    assert "committing rarely" in note and "No number changed" in note
    sw = card["safe_wpm"]  # the caveat quotes the card's own numbers; none of them changes
    assert (sw["n_commits"], sw["n_wrong_commits"], sw["n_cal"]) == (17, 9, 330)
