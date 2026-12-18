"""The site benchmark page (benchmark/index.html): it builds, and its leaderboard numbers equal the score cards.

No torch, no data: it runs `node tools/site/build.js` and reads committed JSON files only.
"""
from __future__ import annotations

import json
import html
import re
import shutil
import subprocess
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ROOT / "src/fidetype/benchmark/splits/tracks-v0.2"


def _fix(x: float, d: int) -> str:
    """Number.prototype.toFixed: rounds the exact double, a tie goes up (Python's format rounds half to even)."""
    return str(Decimal(x).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def _pct(x):
    return "—" if x is None else f"{_fix(100 * x, 1)} %"


@pytest.fixture(scope="module")
def board_dir(tmp_path_factory) -> Path:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    out = tmp_path_factory.mktemp("site")
    r = subprocess.run(["node", str(ROOT / "tools/site/build.js"), "--out", str(out)],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "local links: all OK" in r.stdout
    return out / "benchmark"


@pytest.fixture(scope="module")
def page(board_dir) -> str:
    return (board_dir / "index.html").read_text(encoding="utf-8")


def test_oracle_references_across_board_formats(board_dir, page):
    source = json.loads((ROOT / "benchmark/site/leaderboard.json").read_bytes())
    built = json.loads((board_dir / "leaderboard.json").read_bytes())
    assert built == source
    full = (board_dir / "leaderboard.html").read_text(encoding="utf-8")
    markdown = (board_dir / "leaderboard.md").read_text(encoding="utf-8")
    label = "reference (oracle timing)"
    expected = {f"{track}__lda-oracle__{policy}.json"
                for track in ("kt-semg", "emg2qwerty") for policy in ("guard", "always-commit")}
    seen = set()
    for track, rows in built["tracks"].items():
        for row in rows:
            if row["file"] not in expected:
                assert label not in row["decoder"]
                continue
            seen.add(row["file"])
            assert row["decoder"].count(label) == 1
            assert "oracle key timing" not in row["decoder"]
            card = json.loads((ROOT / "benchmark/results/v0.2" / row["file"]).read_bytes())
            assert row["entry_id"] == card["entry_id"]
            assert row["rerun"]["decoder"]["name"] == card["decoder"]["name"]
            assert f"| {row['decoder']} | {row['policy']} |" in markdown
            for document in (page, full):
                link = document.split(f'href="{row["link"]}">', 1)[1].split("</a>", 1)[0]
                assert link.count(label) == 1
                assert "oracle key timing" not in link
            detail = (board_dir / "tracks" / f"{track}.html").read_text(encoding="utf-8")
            heading = detail.split(f'<section class="entry" id="{row["anchor"]}"><h3>', 1)[1].split("</h3>", 1)[0]
            assert heading.count(label) == 1
            assert "oracle key timing" not in heading
    assert seen == expected


def test_every_v02_card_is_a_row_with_the_card_numbers(page):
    lb = json.loads((ROOT / "benchmark/site/leaderboard.json").read_text(encoding="utf-8"))
    tracks = {json.loads(f.read_text(encoding="utf-8"))["track"] for f in SPLITS.glob("*.json")}
    cards = sorted((ROOT / "benchmark/results/v0.2").glob("*.json"))
    assert cards
    for f in cards:
        card = json.loads(f.read_text(encoding="utf-8"))
        track = card["track"]
        assert track in tracks, f.name
        files = sorted(e["file"] for e in lb["tracks"][track])
        assert f.name in files, f"{f.name}: no board entry names this card"
        rid = f"r-{track}-{files.index(f.name) + 1}"
        m = re.search(rf'<tr id="{re.escape(rid)}">(.*?)</tr>', page, re.S)
        assert m, (f.name, rid)
        row = m.group(1)
        entry = next(e for e in lb["tracks"][track] if e["file"] == f.name)
        visible = html.unescape(re.sub(r"<[^>]+>", "", row))
        assert entry["policy"] in visible, f.name
        assert entry["guarantee"] in visible and entry["controls"] in visible, f.name
        for kind in ("shuffled", "zeros", "null_commit"):
            ctl = card["controls"].get(kind, {})
            assert f"{kind.replace('_', '-')} {ctl.get('status', 'missing')}" in visible, f.name
            if ctl.get("status") in ("pass", "fail") and not ctl.get("basis") and not (
                card["controls"].get("basis", {}).get("zeros" if kind == "null_commit" else kind)
            ):
                assert "basis not reported" in visible, f.name
        for key in ("wrong_commit_rate", "commit_rate", "cer"):
            assert _pct(card["metrics"][key]["value"]) in row, (f.name, key)
        dc = card.get("decisions") or {}
        # Columns in order: typed by itself, offered, withheld (a dash when the card has no decisions block).
        want = "".join(f'<td class="num">{_pct(x)}</td>' for x in
                       (card["metrics"]["commit_rate"]["value"], dc.get("offer_rate"), dc.get("withhold_rate")))
        assert want in row, f.name
        lo, hi = card["metrics"]["wrong_commit_rate"]["ci"]
        assert f"[{_fix(100 * lo, 1)}, {_fix(100 * hi, 1)}]" in row, f.name
        w = card["safe_wpm_v02"]
        if w["status"] == "certified" and w["value"] is not None:
            assert _fix(w["value"], 2) in row, f.name
        else:
            safe_wpm_cell = row.rsplit("<td>", 1)[-1]
            assert "badge muted" in safe_wpm_cell and w["status"] not in safe_wpm_cell, f.name
        if card["controls"]["passed"]:
            assert ">pass<" in row, f.name
        else:
            assert ">fail<" in row or "text-only: controls cannot run" in row, f.name
        if card.get("coverage", {}).get("partial"):
            assert f'partial: {card["coverage"]["n_covered"]} of {card["coverage"]["n_scored_units"]}' in row, f.name


def test_submission_note_matches_the_submission_folders(page):
    folders = [p for p in (ROOT / "benchmark/submissions").glob("*/*") if p.is_dir()]
    if folders:
        assert f"External submissions: {len(folders)}." in page
    else:
        assert "No external submissions yet." in page


def test_guard_comparison_uses_matched_cards_and_separate_timing(page):
    comparison = page.split('id="guard-comparison"', 1)[1].split('id="flow"', 1)[0]
    for prefix, guard in (("b2t24-t12__t12v2", "guard"), ("b2t25-t15__published", "ltt"),
                          ("willett-hw__rnn-published", "guard")):
        for policy in ("always-commit", guard):
            path = ROOT / f"benchmark/results/v0.2/{prefix}__{policy}.json"
            card = json.loads(path.read_bytes())
            row, = [r for r in re.findall(r"<tr>(.*?)</tr>", comparison, re.S) if path.name in r]
            assert _pct(card["metrics"]["wrong_commit_rate"]["value"]) in row
            assert _pct(card["controls"]["null_commit"]["commit_rate_zeros"]) in row
            assert f'<td>{card["n_trials"]}</td>' in row
    exp = ROOT / "experiments/2026-11-17-p3-08-b2t25-collector-replay"
    stages = json.loads((exp / "results/m4-13-summary.json").read_bytes())["latency_ms"]
    for name in ("e2e", "processor.guard"):
        assert all(str(stages[name][q]) in comparison for q in ("p50", "p95"))
    assert "no unguarded latency" in comparison and "includes that decoder change" in comparison
    paired = json.loads((ROOT / "benchmark/site/paired-speech-replay.json").read_bytes())
    for key, m in paired["metrics"].items():
        scale = 1 if key.endswith("_ms") else 100
        values = [_fix(x * scale, 2) for x in (m["value"], *m["ci"])]
        assert f"{values[0]} [{values[1]}, {values[2]}]" in comparison
    assert paired["input_sha256"] in comparison


def test_licences_come_from_the_split_files(page):
    for f in sorted(SPLITS.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        assert j["licence"] in page, j["track"]


def test_no_internal_codes_in_the_page_text(page):
    text = re.sub(r"<[^>]*>", " ", page)
    assert not re.search(r"\b([A-Z]{1,2}\d+-\d+[a-z]?|D-\d+|G-\d+[a-z]?|tcfg-[0-9a-f]+)\b", text, re.I)
