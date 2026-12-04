"""Commit, offer and withhold counts on the score cards (the optional ``decisions`` block).

No torch, no data: synthetic KT-sEMG fixture (as in tests/test_benchmark_scorer.py) and committed JSON only.
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import pytest

from fidetype.benchmark import leaderboard as LB
from fidetype.benchmark import scorecard as SC
from fidetype.benchmark.hub.recipe import card_json
from fidetype.benchmark.scoring import DECISION_KINDS, decisions_block

from test_benchmark_scorer import _manifest, _null_rows, _rows, kt  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
CARDS = sorted((ROOT / "benchmark/results/v0.2").glob("*.json"))


def test_decisions_block_counts_and_rates():
    b = decisions_block(["commit", "offer", "offer", "abstain"])
    assert (b["n_units"], b["commit"], b["offer"], b["withhold"]) == (4, 1, 2, 1)
    assert (b["commit_rate"], b["offer_rate"], b["withhold_rate"]) == (0.25, 0.5, 0.25)
    assert b["source"] == "scorer" and b["definition"].startswith("decisions/")
    # The three outcomes of the trust layer: submission "abstain" is a withhold.
    assert DECISION_KINDS == {"commit": "commit", "offer": "offer", "abstain": "withhold"}
    with pytest.raises(ValueError):
        decisions_block(["commit", "ask"])
    e = decisions_block([])
    assert e["n_units"] == 0 and math.isnan(e["offer_rate"])


@pytest.mark.parametrize("wrong", ["offer", "abstain"])
def test_scorer_fills_the_decisions_block(kt, tmp_path, wrong):  # noqa: F811
    _, split, rows = kt
    truth = {r["unit"]: r for r in rows}
    sub = SC.write_submission(tmp_path / "sub", _manifest(), _rows(rows, wrong_every=3, action_wrong=wrong),
                              {"shuffled": _null_rows(rows), "zeros": _null_rows(rows)})
    res = SC.score("kt-semg", sub, truth, B=50, split=split)
    d = res["decisions"]
    n = res["n_trials"]
    assert d["n_units"] == n == 18
    assert d["commit"] + d["offer"] + d["withhold"] == n
    assert d["commit"] == 6 and d[{"offer": "offer", "abstain": "withhold"}[wrong]] == 12
    assert d["commit_rate"] == res["metrics"]["commit_rate"]["value"]
    assert d["offer_rate"] + d["withhold_rate"] + d["commit_rate"] == pytest.approx(1.0)
    # The block sits right after "metrics" in the card.
    keys = list(res)
    assert keys[keys.index("metrics") + 1] == "decisions"
    assert "decisions: commit 6 (33.3%)" in SC.score_card_text(res)


def test_card_text_without_the_block():
    assert "not in this card" in SC._decisions_text(None)


@pytest.mark.parametrize("f", CARDS, ids=[f.name for f in CARDS])
def test_committed_v02_cards_have_consistent_counts(f):
    card = json.loads(f.read_text(encoding="utf-8"))
    d = card["decisions"]
    n = card["n_trials"]
    assert d["n_units"] == n
    assert d["commit"] + d["offer"] + d["withhold"] == n
    assert d["commit"] / n == card["metrics"]["commit_rate"]["value"]
    for k in ("offer", "withhold"):
        assert d[f"{k}_rate"] == d[k] / n


def test_leaderboard_rows_carry_the_card_counts():
    lb = json.loads((ROOT / "benchmark/site/leaderboard.json").read_text(encoding="utf-8"))
    by_file = {e["file"]: e for rows in lb["tracks"].values() for e in rows}
    for f in CARDS:
        d = json.loads(f.read_text(encoding="utf-8"))["decisions"]
        e = by_file[f.name]
        assert (e["offer_rate"], e["withhold_rate"], e["n_offer"], e["n_withhold"]) == (
            d["offer_rate"], d["withhold_rate"], d["offer"], d["withhold"]), f.name
    # A card without the block gives None, and the full table shows "n/a".
    r = LB.row({"metrics": {}, "track": "kt-semg"})
    assert r["offer_rate"] is None and r["n_withhold"] is None
    assert LB.cells(r)[LB.COLUMNS.index("Offered")] == "n/a"


def _tool():
    spec = importlib.util.spec_from_file_location("add_decisions", ROOT / "tools/benchmark/add_decisions.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_backfill_tool_adds_the_block_and_changes_nothing_else(kt, tmp_path):  # noqa: F811
    _, split, rows = kt
    truth = {r["unit"]: r for r in rows}
    derived = tmp_path / "derived"
    sub = SC.write_submission(derived / "exp" / "submissions" / "kt-semg__unit__half", _manifest(),
                              _rows(rows, action_wrong="abstain"),
                              {"shuffled": _null_rows(rows), "zeros": _null_rows(rows)})
    res = SC.score("kt-semg", sub, truth, B=50, split=split)
    full = json.loads(card_json(res))
    old = {k: v for k, v in full.items() if k != "decisions"}
    results = tmp_path / "results"
    results.mkdir()
    card = results / "kt-semg__unit__half.json"
    card.write_text(card_json(old), encoding="utf-8", newline="\n")
    tool = _tool()
    assert tool.main(["--results", str(results), "--derived", str(derived)]) == 0
    assert "decisions" not in json.loads(card.read_text(encoding="utf-8"))  # dry run writes nothing
    assert tool.main(["--results", str(results), "--derived", str(derived), "--write"]) == 0
    new = json.loads(card.read_text(encoding="utf-8"))
    assert {k: v for k, v in new.items() if k != "decisions"} == old
    for k in ("n_units", "commit", "offer", "withhold", "commit_rate", "offer_rate", "withhold_rate"):
        assert new["decisions"][k] == full["decisions"][k], k
    text = card.read_text(encoding="utf-8")
    assert tool.main(["--results", str(results), "--derived", str(derived), "--write"]) == 0
    assert card.read_text(encoding="utf-8") == text  # idempotent


def test_backfill_tool_stops_on_a_count_mismatch_and_skips_missing(kt, tmp_path):  # noqa: F811
    _, split, rows = kt
    truth = {r["unit"]: r for r in rows}
    derived = tmp_path / "derived"
    sub = SC.write_submission(derived / "exp" / "submissions" / "e1", _manifest(), _rows(rows),
                              {"shuffled": _null_rows(rows), "zeros": _null_rows(rows)})
    res = json.loads(card_json(SC.score("kt-semg", sub, truth, B=50, split=split)))
    res.pop("decisions")
    res["metrics"]["commit_rate"]["value"] = 0.123  # not what the submission gives
    results = tmp_path / "results"
    results.mkdir()
    (results / "e1.json").write_text(card_json(res), encoding="utf-8", newline="\n")
    tool = _tool()
    with pytest.raises(SystemExit, match="commit_rate"):
        tool.main(["--results", str(results), "--derived", str(derived), "--write"])
    # No submission on disk: skipped, or a null block with a reason under --missing-null.
    res["sources"] = ["not-on-disk"]
    (results / "e1.json").write_text(card_json(res), encoding="utf-8", newline="\n")
    assert tool.main(["--results", str(results), "--derived", str(derived), "--write"]) == 0
    assert "decisions" not in json.loads((results / "e1.json").read_text(encoding="utf-8"))
    assert tool.main(["--results", str(results), "--derived", str(derived), "--write", "--missing-null"]) == 0
    d = json.loads((results / "e1.json").read_text(encoding="utf-8"))["decisions"]
    assert d["n_units"] is None and d["offer"] is None and d["reason"].startswith("not available")
