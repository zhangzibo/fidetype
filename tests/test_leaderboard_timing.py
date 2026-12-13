"""Public timing diagnostics must stay attached to the reviewed archived submission."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from fidetype.benchmark import leaderboard as board


ROOT = Path(__file__).resolve().parents[1]
CARDS = Path("benchmark/results/v0.2")
EVIDENCE = Path("experiments/2026-12-07-p6-15-timing-only")


def test_render_partial_archive(tmp_path):
    cards = tmp_path / CARDS
    cards.mkdir(parents=True)
    evidence = tmp_path / EVIDENCE
    evidence.mkdir(parents=True)
    other = "kt-semg__lda-oracle__always-commit.json"
    shutil.copyfile(ROOT / CARDS / other, cards / other)
    files = board.render(cards, {})
    rows = json.loads(files["leaderboard.json"])["tracks"]
    assert [row["file"] for group in rows.values() for row in group] == [other]
    assert not (set(files) & board._TIMING_FILES)

    guard = "emg2qwerty__lda-oracle__guard.json"
    filename = board._TIMING_ARCHIVES[guard][1]
    shutil.copyfile(ROOT / CARDS / guard, cards / guard)
    with pytest.raises(FileNotFoundError, match=filename):
        board.render(cards, {})
    shutil.copyfile(ROOT / EVIDENCE / filename, evidence / filename)
    files = board.render(cards, {})
    assert set(files) & board._TIMING_FILES == {filename}


@pytest.mark.skipif(shutil.which("node") is None, reason="local site build requires node")
def test_built_site_evidence_links_resolve_to_bound_bytes(tmp_path):
    subprocess.run(["node", str(ROOT / "tools/site/build.js"), "--out", str(tmp_path / "site")],
                   cwd=ROOT, check=True, capture_output=True, timeout=120)
    site = tmp_path / "site/benchmark"
    rows = json.loads((site / "leaderboard.json").read_bytes())["tracks"]["emg2qwerty"]
    md = (site / "leaderboard.md").read_text(encoding="utf-8")
    index = (site / "leaderboard.html").read_text(encoding="utf-8")
    track = (site / "tracks/emg2qwerty.html").read_text(encoding="utf-8")
    for name, (_, filename, _, digest) in board._TIMING_ARCHIVES.items():
        row, = [r for r in rows if r["file"] == name]
        paragraph = next(p for p in re.findall(r"<p>.*?</p>", index, re.S)
                         if row["link"] in p and "Timing evidence (JSON)" in p)
        section = track.split(f'<section class="entry" id="{row["anchor"]}">')[1].split("</section>")[0]
        line, = [line for line in md.splitlines() if f"**{row['decoder']} / {row['policy']}**" in line
                 and "Timing evidence (JSON)" in line]
        for base, href in [(site, re.search(r'\[Timing evidence \(JSON\)\]\(([^)]+)\)', line)[1]),
                           (site, re.search(r'href="([^"]+)">Timing evidence \(JSON\)</a>', paragraph)[1]),
                           (site / "tracks", re.search(r'href="([^"]+)">Timing evidence \(JSON\)</a>', section)[1])]:
            target = (base / href).resolve()
            assert href == ("../" if base.name == "tracks" else "") + filename
            assert target == (site / row["timing_evidence"]).resolve()
            assert target.read_bytes() == (ROOT / EVIDENCE / filename).read_bytes()
            assert json.loads(target.read_bytes())["submission_sha256"] == digest


def test_timing_controls_render_for_the_two_bound_cards_only():
    rows = board.build_rows(board._public_cards(ROOT / CARDS))["emg2qwerty"]
    linked = {r["file"]: r for r in rows if "decoder_timing_control" in r}
    assert set(linked) == set(board._TIMING_ARCHIVES)
    assert len({r["decoder_timing_control"]["submission_sha256"] for r in linked.values()}) == 2
    detail = board.track_page_html("emg2qwerty", rows, {})
    for name, r in linked.items():
        expected = json.loads((ROOT / EVIDENCE / board._TIMING_ARCHIVES[name][1]).read_bytes())
        assert r["decoder_timing_control"] == expected
        section = detail.split(f'<section class="entry" id="{r["anchor"]}">')[1].split("</section>")[0]
        for text in ("before policy decisions", "42.62 percentage points", "40.17 to 45.27", "Timing ambiguous: no"):
            assert text in section
    assert "Timing ambiguous: no" in board.markdown({"emg2qwerty": rows})
    assert "Timing ambiguous: no" in board.page({"emg2qwerty": rows})


@pytest.mark.parametrize("fault", ["stale-card", "wrong-submission", "stale-interval", "repinned-wrong-submission"])
def test_reject_changed_card_or_evidence(tmp_path, fault, monkeypatch):
    (tmp_path / CARDS).mkdir(parents=True)
    (tmp_path / EVIDENCE).mkdir(parents=True)
    for name, (_, filename, _, _) in board._TIMING_ARCHIVES.items():
        shutil.copyfile(ROOT / CARDS / name, tmp_path / CARDS / name)
        shutil.copyfile(ROOT / EVIDENCE / filename, tmp_path / EVIDENCE / filename)
    guard = tmp_path / EVIDENCE / "emg2qwerty-guard-timing-2026-12-12.json"
    if fault in ("wrong-submission", "repinned-wrong-submission"):
        shutil.copyfile(tmp_path / EVIDENCE / "emg2qwerty-timing-2026-12-12.json", guard)
        if fault == "repinned-wrong-submission":
            name = "emg2qwerty__lda-oracle__guard.json"
            digest, filename, _, submission = board._TIMING_ARCHIVES[name]
            evidence_digest = hashlib.sha256(guard.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            monkeypatch.setitem(board._TIMING_ARCHIVES, name, (digest, filename, evidence_digest, submission))
    elif fault == "stale-interval":
        value = json.loads(guard.read_bytes())
        value["paired_cluster_ci95"][0] = -0.01
        guard.write_text(json.dumps(value), encoding="utf-8")
    else:
        path = tmp_path / CARDS / "emg2qwerty__lda-oracle__guard.json"
        value = json.loads(path.read_bytes())
        value["regime"] = "other"
        path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="timing-control binding|approved submission or split"):
        board._public_cards(tmp_path / CARDS)
