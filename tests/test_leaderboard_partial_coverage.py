"""Coverage rule of the leaderboard: partial entries (declared subset) rank only among themselves.

A subset can be easier than the full test set, so a partial entry with a better score must not outrank a
full-coverage entry or appear in the main table. No torch, no data: committed cards only.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from fidetype.benchmark import leaderboard as LB

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "benchmark/results/v0.2/kt-semg__lda-oracle__guard.json"


def _cards() -> list[dict]:
    base = json.loads(CARD.read_text(encoding="utf-8"))
    full = copy.deepcopy(base)
    full["_file"] = "kt-semg__full__guard.json"
    full["decoder"]["name"] = "Full decoder"
    full["metrics"]["ewpm"]["value"] = 5.0
    part = copy.deepcopy(base)
    part["_file"] = "kt-semg__part__guard.json"
    part["decoder"]["name"] = "Partial decoder"
    part["metrics"]["ewpm"]["value"] = 50.0  # better score, but on a subset
    n = part["coverage"]["n_scored_units"]
    part["coverage"] = {"subset": "only some units", "n_scored_units": n, "n_covered": n // 4, "partial": True}
    part2 = copy.deepcopy(part)
    part2["_file"] = "kt-semg__part2__guard.json"
    part2["decoder"]["name"] = "Second partial decoder"
    part2["metrics"]["ewpm"]["value"] = 70.0
    return [part, full, part2]


def test_partial_never_outranks_full_in_the_rows():
    rows = LB.build_rows(_cards())["kt-semg"]
    assert [r["file"] for r in rows] == ["kt-semg__full__guard.json", "kt-semg__part2__guard.json",
                                         "kt-semg__part__guard.json"]
    full, p2, p1 = rows
    assert (full["ranking"], full["rank"]) == ("full", 1)
    assert (p2["ranking"], p2["rank"]) == ("partial", 1)  # ranked among the partial entries only
    assert (p1["ranking"], p1["rank"]) == ("partial", 2)
    groups = dict(LB.coverage_groups(rows))
    assert [r["file"] for r in groups["full"]] == ["kt-semg__full__guard.json"]
    assert all(r["coverage_partial"] for r in groups["partial"])


def test_partial_is_not_in_the_main_table_of_any_output(tmp_path):
    folder = tmp_path / "cards"
    folder.mkdir()
    for c in _cards():
        name = c.pop("_file")
        (folder / name).write_text(json.dumps(c), encoding="utf-8")
    files = LB.render([folder], {"available": False, "note": "test", "cards": {}, "removed": []})
    lb = json.loads(files["leaderboard.json"])
    assert lb["partial_rule"] == LB.PARTIAL_RULE
    assert [(r["decoder"].split(" (")[0], r["ranking"], r["rank"]) for r in lb["tracks"]["kt-semg"]] == [
        ("Full decoder", "full", 1), ("Second partial decoder", "partial", 1), ("Partial decoder", "partial", 2)]
    md = files["leaderboard.md"]
    track = md.split("### Forearm sEMG natural typing", 1)[1].split("\n### ", 1)[0]
    main, part = track.split("**Partial coverage**", 1)
    assert "Full decoder" in main and "Partial decoder" not in main
    assert "Partial decoder" in part and "Full decoder" not in part.split("Rerun recipes", 1)[0]
    assert part.index("Second partial decoder") < part.index("| Partial decoder")
    for doc in (files["index.html"], files["tracks/kt-semg.html"]):
        main, part = doc.split("<b>Partial coverage</b>", 1)
        main = main.rsplit('<div class="wrap"><table>', 1)[1]
        assert "Full decoder" in main and "Partial decoder" not in main
        part = part.split("</table>", 1)[0]
        assert "Partial decoder" in part and "Full decoder" not in part


def test_all_partial_track_has_no_main_ranking():
    cards = [c for c in _cards() if c["coverage"].get("partial")]
    rows = LB.build_rows(cards)["kt-semg"]
    assert [k for k, _ in LB.coverage_groups(rows)] == ["partial"]
    assert "No full-coverage entries." in "\n".join(LB._md_track("kt-semg", rows))


def test_committed_board_keeps_partial_entries_apart():
    lb = json.loads((ROOT / "benchmark/site/leaderboard.json").read_text(encoding="utf-8"))
    for track, rows in lb["tracks"].items():
        kinds = [r["ranking"] for r in rows]
        assert kinds == sorted(kinds, key=LB.RANKINGS.index), track  # full entries first, then partial
        for r in rows:
            assert (r["ranking"] == "partial") == r["coverage_partial"] == ("[partial:" in r["decoder"]), r["file"]
