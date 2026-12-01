"""Per-day table on the B2T '25 "ours" CRC / LTT score cards (2026-11-30).

The "ours" CRC / LTT cards (tracks v0.1 and v0.2) carry the same per-day table as the "published" cards (card
key ``per_group``). No day is above the rule (Clopper-Pearson lower end above alpha), so these cards have no
safety finding. The leaderboard shows the table. No number changes.
"""

from __future__ import annotations

import json
from pathlib import Path

from fidetype.benchmark import leaderboard as LB

ROOT = Path(__file__).resolve().parents[1]
RESULTS = [ROOT / "benchmark/results/v0.1", ROOT / "benchmark/results/v0.2"]


def _card(v: str, name: str) -> dict:
    return json.loads((ROOT / "benchmark/results" / v / name).read_text(encoding="utf-8"))


def test_ours_cards_have_the_per_day_table():
    for v, stem in (("v0.1", "b2t25-t15-copytask"), ("v0.2", "b2t25-t15")):
        for m in ("crc", "ltt"):
            c = _card(v, f"{stem}__ours__{m}.json")
            pg = c["per_group"]
            rows = pg["rows"]
            assert pg["unit"] == "day" and pg["alpha"] == 0.05 and len(rows) == 14
            assert sum(r["n"] for r in rows) == c["n_trials"] == 816
            assert sum(r["commits"] for r in rows) == c["safe_wpm"]["n_commits"]
            assert sum(r["wrong"] for r in rows) == c["safe_wpm"]["n_wrong_commits"]
            for r in rows:
                assert 0.0 <= r["cp_lower"] <= r["rate"] <= r["cp_upper"] <= 1.0
                assert abs(r["rate"] - r["wrong"] / r["n"]) < 1e-12
            assert pg["groups_above_rule"] == [r["group"] for r in rows if r["cp_lower"] > pg["alpha"]] == []
            assert not c.get("safety_findings") and pg["numbers_changed"] is False
            assert any("per-day table added" in n for n in c["notes"])


def test_ours_and_published_tables_cover_the_same_days():
    for m in ("crc", "ltt"):
        ours = _card("v0.2", f"b2t25-t15__ours__{m}.json")["per_group"]["rows"]
        pub = _card("v0.2", f"b2t25-t15__published__{m}.json")["safety_findings"][0]["per_group"]["rows"]
        assert [(r["group"], r["n"]) for r in ours] == [(r["group"], r["n"]) for r in pub]


def test_leaderboard_shows_the_per_day_table():
    by = LB.build_rows(LB.load_results(RESULTS))
    row = next(r for r in by["b2t25-t15"] if r["file"] == "b2t25-t15__ours__crc.json")
    assert row["per_group"]["rows"] and "[" not in row["guarantee"].split("(NOT met)")[-1]
    h = LB.findings_html(row)
    assert "Per-day table" in h and "no day is above the rule" in h and '<td class="num">day076</td>' in h
    md = LB.markdown(by)
    assert "Per-group tables:" in md and "| day076 | 104 | 19 | 8 | 0.077 |" in md
    plain = next(r for r in by["toronto-semg"] if r["file"] == "toronto-semg__cnn-calib__crc.json")
    assert "per_group" not in plain and LB.findings_html(plain) == ""
