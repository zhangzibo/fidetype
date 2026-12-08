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


@pytest.mark.parametrize("arm,decoder,policy", [
    ("p11-12-intended-s", "character six-gram rescoring", "top candidate probability"),
    ("p11-12-intended-sl", "character six-gram rescoring", "using a learned score"),
    ("p11-14-intended-lfl", "lexicon scores during key search", "beam, language-model and acoustic features"),
])
def test_sentence_system_labels_identify_decoder_and_guard(arm, decoder, policy):
    file = f"emg2qwerty__{arm}-subset8__guard.json"
    card = json.loads((RESULTS[1] / file).read_text(encoding="utf-8"))
    labels = LB.row(dict(card, _file=file))
    assert decoder in labels["decoder"] and policy in labels["policy"]
    assert "no-signal check" in labels["policy"]
    assert labels["entry_id"] == card["entry_id"]
    assert "[RESEARCH ONLY]" in labels["decoder"] and "[partial:" in labels["decoder"]
    card["policy"]["name"] = "Custom threshold for generated trials"
    assert LB.row(card)["policy"] == card["policy"]["name"]


@pytest.mark.parametrize("raw,want", [
    ("Safe WPM @ alpha (P14-05): words", "Safe WPM @ alpha: words"),
    ("drop-in guard (P14-03 recipe)", "drop-in guard (standard recipe)"),
    ("Drop-in guard (P14-03 recipe, as P14-05) calibrated on 616", "Drop-in guard (standard recipe) calibrated on 616"),
    ("fidetype P11-01 causal ring-TCN CTC", "fidetype causal ring-TCN CTC"),
    ("+ P11-11 OOV gate + P11-12 no-signal gate", "+ OOV gate + no-signal gate"),
    ("learned score (P11-12 arm SL)", "learned score"),
    ("intended-text guard, learned confidence L (P11-14 arm L-FL)", "intended-text guard, learned confidence L"),
    ("M4-12 causal T15 GRU-CTC + phoneme-to-word decoder (ours)",
     "causal T15 GRU-CTC + phoneme-to-word decoder (ours), retrained"),
    ("M4-13 causal T15 GRU-CTC + phoneme-to-word decoder (ours)",
     "causal T15 GRU-CTC + phoneme-to-word decoder (ours), long training"),
    ("cal and test are not exchangeable (drift; see M2-13/M2-16).", "cal and test are not exchangeable (drift)."),
    ("Matches the committed M6-06 numbers: CER 0.0309", "Matches the earlier committed numbers: CER 0.0309"),
    ("as the v0.1 entry (experiments/x, M2-13 items, tools/y.py)", "as the v0.1 entry (experiments/x, tools/y.py)"),
    ("tasks P5-1a..P5-3 and M5-01..03 done", "tasks and done"),
    ("approved (D-04) after the G-13a fix; R-73 records follow", "approved after the fix; records follow"),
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
        assert not _history_ids(want)
        assert LB.public_text(want) == want


def test_names_that_are_not_internal_codes_stay():
    """Only the internal prefixes (P, M, D, G, R) are removed: band or electrode names and versions stay."""
    for t in ("bands F1-2 and T5-11 kept; data v5-2021", "Fz-4 and C3-1 channels"):
        assert LB.public_text(t) == t and LB.public_subject(t) == t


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
    ("P5-1a..P5-3: range of tasks", "range of tasks"),
    ("Label-null review fixes: withdrawn S-T15 / S-T12 findings, card wording",
     "Label-null review fixes: withdrawn per-participant (T15 / T12) safety findings, card wording"),
    ("learned confidence L-FL (selected on tuning items) (P11-12 SL 5.08, P11-07 S 3.37; no-BCI 3.09); H1-H4 and C0 pass",
     "learned confidence (selected on tuning items) (learned-score guard 5.08, earlier p_top1 guard 3.37; no-BCI 3.09); "
     "the four pre-registered hypotheses and the reproduction check pass"),
    ("P11-12 arm S certified safe WPM v0.1 4.10 [1.99, 6.56] vs no-BCI 3.09, SL 5.08 [2.54, 7.95]",
     "the p_top1 guard certified safe WPM v0.1 4.10 [1.99, 6.56] vs no-BCI 3.09, the learned-score guard 5.08 [2.54, 7.95]"),
    (None, ""),
])
def test_public_subject(raw, want):
    assert LB.public_subject(raw) == want
    assert LB.public_subject(want) == want  # idempotent: pages regenerated from history.json stay identical
    assert not _history_ids(want)


#: Internal-id rules for the public outputs: the wording.js rules (CODE, OTHER) plus the site-page rule of
#: tests/test_site_benchmark_page.py (any "XN-N" code, D-N, G-N, tcfg ids) and records passes (R-N). The site
#: rule is case-sensitive here: the pages keep lower-case file and folder names in rerun commands and links
#: (for example "experiments/2026-11-20-p11-12-.../launch.py"), which are identifiers, not wording.
SITE_RULE = re.compile(r"\b([A-Z]{1,2}\d+-\d+[a-z]?|D-\d+|G-\d+[a-z]?|tcfg-[0-9a-f]+)\b")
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
        assert not _history_ids(text), (name, _history_ids(text)[:5])
    assert 'title="safe WPM column"' in out["tracks/b2t25-t15.html"]
    # The JSON keeps the identifiers; only the display fields are scrubbed.
    assert "P11-01" in out["leaderboard.json"]  # entry_id of the emg2qwerty entries
    lb = json.loads(out["leaderboard.json"])
    for rows in lb["tracks"].values():
        for r in rows:
            for k in ("decoder", "policy", "controls", "guarantee"):
                assert not _history_ids(r[k]), (r["file"], k)
            assert not any(_history_ids(n) for n in r["notes"]), r["file"]


def test_committed_pages_have_no_internal_ids():
    """Every Markdown and HTML file under benchmark/site, and the display fields of leaderboard.json."""
    pages = sorted([*SITE.rglob("*.md"), *SITE.rglob("*.html")])
    assert SITE / "leaderboard.md" in pages and SITE / "index.html" in pages
    for p in pages:
        text = p.read_text(encoding="utf-8")
        assert not _history_ids(text), (p.name, _history_ids(text)[:5])
    lb = json.loads((SITE / "leaderboard.json").read_text(encoding="utf-8"))
    for rows in lb["tracks"].values():
        for r in rows:
            for k in ("decoder", "policy", "controls", "guarantee"):
                assert not _history_ids(r[k]), (r["file"], k)
            assert not any(_history_ids(n) for n in r["notes"]), r["file"]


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
    # The extra board rule (model, decision, gap and records codes) applies to files under benchmark/site/ only.
    board = tmp_path / "benchmark" / "site" / "index.html"
    board.parent.mkdir(parents=True)
    board.write_text("<p>M4-12 causal decoder (D-04, G-13a, R-73)</p>\n", encoding="utf-8")
    r = subprocess.run([NODE, str(js), "--ci", str(board)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and all(x in r.stdout for x in ("M4-12", "D-04", "G-13a", "R-73"))
    board.write_text(LB.public_page(board.read_text(encoding="utf-8")), encoding="utf-8")
    assert subprocess.run([NODE, str(js), "--ci", str(board)], cwd=ROOT, capture_output=True, text=True).returncode == 0
    good = tmp_path / "good.html"
    good.write_text(LB.public_page(bad.read_text(encoding="utf-8")), encoding="utf-8")
    assert subprocess.run([NODE, str(js), "--ci", str(good)], cwd=ROOT, capture_output=True, text=True).returncode == 0
