"""Commit, offer and withhold counts on the score cards (the optional ``decisions`` block).

No torch, no data: synthetic KT-sEMG fixture (as in tests/test_benchmark_scorer.py) and committed JSON only.
"""
from __future__ import annotations

import importlib.util
import json
import math
import shutil
import subprocess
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


def _check_block(name: str, card: dict) -> None:
    """A filled block must add up; a null block (--missing-null form) must say why and give no count."""
    d = card["decisions"]
    if d["n_units"] is None:
        assert d.get("reason"), f"{name}: the decisions block has no counts and no reason"
        assert all(d[k] is None for k in ("commit", "offer", "withhold", "offer_rate", "withhold_rate")), (
            f"{name}: a null decisions block (no counts available) must not give any count or rate")
        return
    n = card["n_trials"]
    assert d["n_units"] == n, f"{name}: n_units {d['n_units']} is not n_trials {n}"
    assert d["commit"] + d["offer"] + d["withhold"] == n, f"{name}: commit + offer + withhold is not n_units"
    assert d["commit"] / n == card["metrics"]["commit_rate"]["value"], f"{name}: commits / n is not commit_rate"
    for k in ("offer", "withhold"):
        assert d[f"{k}_rate"] == d[k] / n, f"{name}: {k}_rate is not {k} / n_units"


@pytest.mark.parametrize("f", CARDS, ids=[f.name for f in CARDS])
def test_committed_v02_cards_have_consistent_counts(f):
    card = json.loads(f.read_text(encoding="utf-8"))
    _check_block(f.name, card)
    # Same block form as the scorer writes (a rescore shows no difference in it).
    if card["decisions"]["n_units"] is not None:
        assert card["decisions"]["source"] == "scorer", f.name


def test_null_block_form_is_accepted_and_a_broken_one_is_not():
    tool = _tool()
    card = {"n_trials": 5, "metrics": {"commit_rate": {"value": 0.2}}, "decisions": tool.null_block()}
    _check_block("null", card)
    card["decisions"] = {**tool.null_block(), "offer": 3}
    with pytest.raises(AssertionError, match="must not give any count"):
        _check_block("null", card)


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


def _old_card(kt, tmp_path, name="kt-semg__unit__half", where="exp", **mf):  # noqa: F811
    """Score a synthetic submission under <tmp>/derived/<where>/submissions/<name>; return (folder, full card,
    the card without the decisions block, results folder)."""
    _, split, rows = kt
    truth = {r["unit"]: r for r in rows}
    sub = SC.write_submission(tmp_path / "derived" / where / "submissions" / name, _manifest(**mf),
                              _rows(rows, action_wrong="abstain"),
                              {"shuffled": _null_rows(rows), "zeros": _null_rows(rows)})
    full = json.loads(card_json(SC.score("kt-semg", sub, truth, B=50, split=split)))
    old = {k: v for k, v in full.items() if k != "decisions"}
    results = tmp_path / "results"
    results.mkdir(exist_ok=True)
    (results / f"{name}.json").write_text(card_json(old), encoding="utf-8", newline="\n")
    return sub, full, old, results


def _run(tool, results, derived, *extra):
    return tool.main(["--results", str(results), "--derived", str(derived), *extra])


def test_backfill_tool_adds_the_scorer_block_and_a_note(kt, tmp_path):  # noqa: F811
    _, full, old, results = _old_card(kt, tmp_path)
    assert full["latency"] is not None  # the latency check runs
    card = results / "kt-semg__unit__half.json"
    tool = _tool()
    derived = tmp_path / "derived"
    assert _run(tool, results, derived) == 0
    assert "decisions" not in json.loads(card.read_text(encoding="utf-8"))  # dry run writes nothing
    assert _run(tool, results, derived, "--write") == 0
    new = json.loads(card.read_text(encoding="utf-8"))
    assert new["decisions"] == full["decisions"]  # the same block as the scorer, source "scorer"
    assert new["notes"] == [*old["notes"], tool.NOTE]
    assert {k: v for k, v in new.items() if k not in ("decisions", "notes")} == {
        k: v for k, v in old.items() if k != "notes"}
    keys = list(new)
    assert keys[keys.index("metrics") + 1] == "decisions"
    text = card.read_text(encoding="utf-8")
    assert _run(tool, results, derived, "--write") == 0
    assert card.read_text(encoding="utf-8") == text  # idempotent


def test_backfill_tool_stops_on_mismatches(kt, tmp_path):  # noqa: F811
    _, _, old, results = _old_card(kt, tmp_path)
    tool = _tool()
    derived = tmp_path / "derived"
    f = results / "kt-semg__unit__half.json"
    for path, value, msg in [(("metrics", "commit_rate", "value"), 0.123, "commit_rate"),
                             (("decoder", "name"), "other decoder", "decoder.name"),
                             (("policy", "name"), "other policy", "policy.name"),
                             (("entry_id",), "kt-semg/x/y", "entry_id"),
                             (("check", "n_rows"), 999, "check.n_rows"),
                             (("latency", "median_s"), 9.0, "latency"),
                             (("controls", "null_commit", "commit_rate_zeros"), 0.5, "commit_rate_zeros")]:
        bad = json.loads(card_json(old))
        node = bad
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = value
        f.write_text(card_json(bad), encoding="utf-8", newline="\n")
        with pytest.raises(SystemExit, match=msg):
            _run(tool, results, derived, "--write")
        assert "decisions" not in json.loads(f.read_text(encoding="utf-8"))


def test_backfill_tool_folder_choice(kt, tmp_path):  # noqa: F811
    name = "kt-semg__unit__half"
    sub, full, old, results = _old_card(kt, tmp_path, where="a")
    tool = _tool()
    derived = tmp_path / "derived"
    # A second copy under another experiment: the glob finds two folders and stops.
    shutil.copytree(sub, derived / "b" / "submissions" / name)
    with pytest.raises(SystemExit, match="more than one submission folder"):
        _run(tool, results, derived)
    # The recipe names folder "a": it wins over the glob.
    f = results / f"{name}.json"
    named = json.loads(card_json(old))
    named["rerun"]["command"] = f"python -m fidetype.benchmark score kt-semg <derived>/a/submissions/{name} --truth t"
    f.write_text(card_json(named), encoding="utf-8", newline="\n")
    assert tool.find_submission(derived, name, named) == derived / "a" / "submissions" / name
    assert _run(tool, results, derived, "--write") == 0
    assert json.loads(f.read_text(encoding="utf-8"))["decisions"] == full["decisions"]
    # The recipe names a folder that is not there: stop, no fall back to the glob.
    gone = json.loads(card_json(old))
    gone["rerun"]["command"] = f"python -m fidetype.benchmark score kt-semg <derived>/c/submissions/{name} --truth t"
    f.write_text(card_json(gone), encoding="utf-8", newline="\n")
    with pytest.raises(SystemExit, match="no such submission folder"):
        _run(tool, results, derived, "--write")


def test_backfill_tool_skips_missing_or_writes_a_null_block(kt, tmp_path):  # noqa: F811
    _, _, old, results = _old_card(kt, tmp_path)
    tool = _tool()
    derived = tmp_path / "derived"
    f = results / "kt-semg__unit__half.json"
    gone = json.loads(card_json(old))
    gone["sources"] = ["not-on-disk"]
    f.write_text(card_json(gone), encoding="utf-8", newline="\n")
    assert _run(tool, results, derived, "--write") == 0
    assert "decisions" not in json.loads(f.read_text(encoding="utf-8"))
    assert _run(tool, results, derived, "--write", "--missing-null") == 0
    card = json.loads(f.read_text(encoding="utf-8"))
    assert card["decisions"]["reason"].startswith("not available")
    _check_block(f.name, card)


def test_site_check_fires_on_a_broken_card(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    good = json.loads(next(f for f in CARDS if "guard" in f.name).read_text(encoding="utf-8"))
    cases = {"ok": good["decisions"], "zero": {**good["decisions"], "n_units": 0},
             "rate": {**good["decisions"], "offer_rate": 0.999},
             "wrate": {**good["decisions"], "withhold_rate": 0.5},
             "sum": {**good["decisions"], "offer": good["decisions"]["offer"] + 1},
             "nullcount": {**_tool().null_block(), "offer": 1}}
    js = ("const b = require(process.argv[1]); const fs = require('fs'); const out = {};"
          "for (const f of process.argv.slice(2)) out[f] = b.decisionsErrors(JSON.parse(fs.readFileSync(f, 'utf8')), f);"
          "console.log(JSON.stringify(out));")
    files = []
    for k, dc in cases.items():
        p = tmp_path / f"{k}.json"
        p.write_text(json.dumps({**good, "decisions": dc}), encoding="utf-8")
        files.append(str(p))
    r = subprocess.run(["node", "-e", js, str(ROOT / "tools/site/build.js"), *files],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    errs = {Path(k).stem: v for k, v in json.loads(r.stdout).items()}
    assert errs["ok"] == []
    assert any("n_units must be a whole number > 0" in e for e in errs["zero"])
    assert any("offer_rate" in e for e in errs["rate"])
    assert any("withhold_rate" in e for e in errs["wrate"])
    assert any("commit + offer + withhold" in e for e in errs["sum"])
    assert any("n_units is null" in e for e in errs["nullcount"])
