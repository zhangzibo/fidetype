"""The public leaderboard pages show no internal project ids (roadmap codes, gap numbers, tcfg ids).

The pages are published on the site. Score cards and commit subjects may hold internal ids, so the generator
removes them (``leaderboard.public_text``), and ``tools/hygiene/wording.js`` checks the generated pages in CI.
These tests read repository files and build into temporary folders. They publish nothing.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from fidetype.benchmark import leaderboard as LB

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "benchmark/site"
RESULTS = [ROOT / "benchmark/results/v0.1", ROOT / "benchmark/results/v0.2"]
#: The rules of tools/hygiene/wording.js (the task-code rule is case-sensitive there, the others are not).
CODE = re.compile(r"\bP\d{1,2}-\d+[a-z]?\b")
OTHER = re.compile(r"\bgaps? \d+|\btcfg-[0-9a-f]{6,}|\buser decisions?\b", re.I)


def _ids(text: str) -> list[str]:
    return CODE.findall(text) + OTHER.findall(text)


@pytest.mark.parametrize("raw,want", [
    ("Safe WPM @ alpha (P14-05): words", "Safe WPM @ alpha: words"),
    ("drop-in guard (P14-03 recipe)", "drop-in guard (standard recipe)"),
    ("Drop-in guard (P14-03 recipe, as P14-05) calibrated on 616", "Drop-in guard (standard recipe) calibrated on 616"),
    ("fidetype P11-01 causal ring-TCN CTC", "fidetype causal ring-TCN CTC"),
    ("+ P11-11 OOV gate + P11-12 no-signal gate", "+ OOV gate + no-signal gate"),
    ("learned score (P11-12 arm SL)", "learned score (arm SL)"),
    ("not yet in the hub registry (gap 79, P13-07); source: x", "not yet in the hub registry; source: x"),
    ("waits 0.20 s after the prompt end. P11-09.", "waits 0.20 s after the prompt end."),
    ("needs the P11-09, P11-11 and P11-12 local files", "needs the local files"),
    ("policy config tcfg-3c03e78a91ba60a9", "policy config (config id in the card)"),
    ("experiments/2026-11-20-p11-12-emg-nosignal-gate/launch.py", "experiments/2026-11-20-p11-12-emg-nosignal-gate/launch.py"),
    ("e-emg2qwerty__p11-12-intended-sl-subset8__guard", "e-emg2qwerty__p11-12-intended-sl-subset8__guard"),
    (None, None),
])
def test_public_text(raw, want):
    assert LB.public_text(raw) == want
    if isinstance(want, str):
        assert not _ids(want)


@pytest.mark.parametrize("raw,want", [
    ("P14-05: safe WPM at a certified wrong-commit rate (metric, CLI)", "safe WPM at a certified wrong-commit rate (metric, CLI)"),
    ("P13-13 (gap 85): refit and freeze the 30 pre-P5-23 trust cards; config_id in every trust card",
     "refit and freeze the 30 older trust cards; config_id in every trust card"),
    ("P13-11 + P13-12: recipe values or reasons (gaps 83, 84)", "recipe values or reasons"),
    ("P6-01 done: benchmark tracks v0.2", "benchmark tracks v0.2"),
    ("Records: P13-06 done, gap 78 closed (hub CLI 81df2af); new gaps 82, 83", ""),
    ("M4-13 rows: safe WPM 2.23, split audit; new gap 53 = P14-23", "safe WPM 2.23, split audit"),
    ("M5-01..03: open benchmark v0.1 (harness)", "open benchmark v0.1 (harness)"),
    ("Record work cycle R-73 and refresh roadmap progress", "Record work cycle and refresh roadmap progress"),
    ("Approve the run (D-04) after the G-13a fix", "Approve the run after the fix"),
    ("cards (P13-11 convention) for b2t25-t15", "cards (the recipe convention) for b2t25-t15"),
    (None, ""),
])
def test_public_subject(raw, want):
    assert LB.public_subject(raw) == want
    assert LB.public_subject(want) == want  # idempotent: pages regenerated from history.json stay identical
    assert not _history_ids(want)


#: Internal-id rules for history.json: the wording.js rules (CODE, OTHER) plus the site-page rule of
#: tests/test_site_benchmark_page.py (any "XN-N" code, D-N, G-N, tcfg ids) and records passes (R-N).
SITE_RULE = re.compile(r"\b([A-Z]{1,2}\d+-\d+[a-z]?|D-\d+|G-\d+[a-z]?|tcfg-[0-9a-f]+)\b", re.I)
RECORDS_RULE = re.compile(r"\bR-\d+\b")


def _history_ids(text: str) -> list[str]:
    return _ids(text) + [m.group(0) for m in SITE_RULE.finditer(text)] + RECORDS_RULE.findall(text)


def test_committed_history_json_has_no_internal_ids():
    """benchmark/site/history.json is published on the site: no internal id anywhere in the file."""
    text = (SITE / "history.json").read_text(encoding="utf-8")
    assert not _history_ids(text), sorted(set(_history_ids(text)))[:10]
    hist = json.loads(text)
    subjects = [v["subject"] for vs in hist["cards"].values() for v in vs] + [r["subject"] for r in hist["removed"]]
    assert subjects and all(s.strip() for s in subjects)


def test_rendered_history_json_scrubs_commit_subjects():
    files = sorted(p.name for d in RESULTS for p in d.glob("*.json"))[:2]
    subjects = ["P14-05 (gap 78): safe WPM column; new gaps 82, 83", "Records: P13-06 done, gap 78 closed",
                "R-73 records: M4-13 rows (D-04, G-13a) with tcfg-3c03e78a91ba60a9"]
    hist = {"available": True, "note": "test history", "removed": [],
            "cards": {f: [{"commit": "abc1234", "date": "2026-11-16", "action": "added", "seq": 0, "subject": s,
                           "split_version": "tracks-v0.2", "split_digest": "1120f819", "scorer_version": "0.2",
                           "metric_versions": {}, "rerun_level": "rescore", "ewpm": 1.0} for s in subjects]
                      for f in files}}
    out = json.loads(LB.render(RESULTS, hist)["history.json"])
    got = [v["subject"] for v in out["cards"][files[0]]]
    assert got == ["safe WPM column", LB.RECORDS_SUBJECT, "rows with (config id in the card)"]
    assert not _history_ids(json.dumps(out))
    assert hist["cards"][files[0]][0]["subject"].startswith("P14-05")  # the input is not changed


def test_rendered_pages_have_no_internal_ids():
    """All committed cards, and a history whose commit subjects hold ids: no id on any Markdown or HTML page."""
    files = sorted(p.name for d in RESULTS for p in d.glob("*.json"))
    hist = {"available": True, "note": "test history", "removed": [],
            "cards": {f: [{"commit": "abc1234", "date": "2026-11-16", "action": "added", "seq": 0,
                           "subject": "P14-05 (gap 78): safe WPM column; new gaps 82, 83", "split_version": "tracks-v0.2",
                           "split_digest": "1120f819", "scorer_version": "0.2", "metric_versions": {},
                           "rerun_level": "rescore", "ewpm": 1.0}] for f in files}}
    out = LB.render(RESULTS, hist)
    pages = {k: v for k, v in out.items() if k.endswith((".md", ".html"))}
    assert len(pages) >= 3
    for name, text in pages.items():
        assert not _ids(text), (name, _ids(text)[:5])
    assert 'title="safe WPM column"' in out["tracks/b2t25-t15.html"]
    # The JSON keeps the identifiers; only the display fields are scrubbed.
    assert "P11-01" in out["leaderboard.json"]  # entry_id of the emg2qwerty entries
    lb = json.loads(out["leaderboard.json"])
    for rows in lb["tracks"].values():
        for r in rows:
            for k in ("decoder", "policy", "controls", "guarantee"):
                assert not _ids(r[k]), (r["file"], k)
            assert not any(_ids(n) for n in r["notes"]), r["file"]


def test_committed_pages_have_no_internal_ids():
    for p in [SITE / "leaderboard.md", SITE / "index.html", *sorted((SITE / "tracks").glob("*.html"))]:
        text = p.read_text(encoding="utf-8")
        assert not _ids(text), (p.name, _ids(text)[:5])


NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_wording_checker_covers_the_leaderboard_pages(tmp_path):
    """wording.js checks the generated pages by default, and it finds an id in a leaderboard page."""
    js = ROOT / "tools/hygiene/wording.js"
    r = subprocess.run([NODE, str(js), "--count"], cwd=ROOT, capture_output=True, text=True, check=True)
    n = int(re.search(r"wording: (\d+) files checked", r.stdout).group(1))
    assert n >= 3 + len(list((SITE / "tracks").glob("*.html")))
    bad = tmp_path / "index.html"
    bad.write_text('<p>Safe WPM @ alpha (P14-05): words</p>\n<tr title="P13-06: recipes (gap 78)"><td>x</td></tr>\n'
                   "<p>policy config tcfg-3c03e78a91ba60a9</p>\n", encoding="utf-8")
    r = subprocess.run([NODE, str(js), "--ci", str(bad)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1
    for x in ("P14-05", "P13-06", "gap 78", "tcfg-3c03e78a91ba60a9"):
        assert x in r.stdout, x
    good = tmp_path / "good.html"
    good.write_text(LB.public_page(bad.read_text(encoding="utf-8")), encoding="utf-8")
    assert subprocess.run([NODE, str(js), "--ci", str(good)], cwd=ROOT, capture_output=True, text=True).returncode == 0
