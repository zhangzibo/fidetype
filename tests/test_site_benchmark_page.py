"""The site benchmark page (benchmark/index.html): it builds, and its leaderboard numbers equal the score cards.

No torch, no data: it runs `node tools/site/build.js` and reads committed JSON files only.
"""
from __future__ import annotations

import json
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
def page(tmp_path_factory) -> str:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    out = tmp_path_factory.mktemp("site")
    r = subprocess.run(["node", str(ROOT / "tools/site/build.js"), "--out", str(out)],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "local links: all OK" in r.stdout
    return (out / "benchmark/index.html").read_text(encoding="utf-8")


def test_every_v02_card_is_a_row_with_the_card_numbers(page):
    lb = json.loads((ROOT / "benchmark/site/leaderboard.json").read_text(encoding="utf-8"))
    tracks = [json.loads(f.read_text(encoding="utf-8"))["track"] for f in sorted(SPLITS.glob("*.json"))]
    n = 0
    for track in tracks:
        for e in lb["tracks"].get(track, []):
            card = json.loads((ROOT / "benchmark/results/v0.2" / e["file"]).read_text(encoding="utf-8"))
            m = re.search(rf'<tr id="r-{re.escape(e["file"][:-5])}"[^>]*>(.*?)</tr>', page, re.S)
            assert m, e["file"]
            row = m.group(1)
            for key in ("wrong_commit_rate", "commit_rate", "cer"):
                assert _pct(card["metrics"][key]["value"]) in row, (e["file"], key)
            lo, hi = card["metrics"]["wrong_commit_rate"]["ci"]
            assert f"[{_fix(100 * lo, 1)}, {_fix(100 * hi, 1)}]" in row, e["file"]
            v = card["safe_wpm_v02"]["value"]
            if e["safe_wpm_status"] == "certified" and v is not None:
                assert _fix(v, 2) in row, e["file"]
            n += 1
    assert n > 0


def test_submission_note_matches_the_submission_folders(page):
    folders = [p for p in (ROOT / "benchmark/submissions").glob("*/*") if p.is_dir()]
    if folders:
        assert f"External submissions: {len(folders)}." in page
    else:
        assert "No external submissions yet." in page


def test_licences_come_from_the_split_files(page):
    for f in sorted(SPLITS.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        assert j["licence"] in page, j["track"]


def test_no_internal_codes_in_the_page_text(page):
    text = re.sub(r"<[^>]*>", " ", page)
    assert not re.search(r"\b(P\d+-\d+|M\d+-\d+|D-\d+|tcfg-[0-9a-f]+)\b", text)
