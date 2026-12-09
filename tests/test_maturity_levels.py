"""The maturity checklist (docs/maturity-levels.json), its page and the README status table agree.

Standard library only. No data, no network.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "docs" / "maturity-levels.json"
PAGE_PATH = ROOT / "docs" / "maturity-levels.md"
README_PATH = ROOT / "README.md"

if not JSON_PATH.exists():  # pragma: no cover - only in a stripped sdist
    pytest.skip("docs not in this checkout", allow_module_level=True)

DATA = json.loads(JSON_PATH.read_text(encoding="utf-8"))
PAGE = PAGE_PATH.read_text(encoding="utf-8")
LEVELS = DATA["levels"]
COMPONENTS = DATA["components"]
CRITERIA = {c["id"]: c for c in DATA["criteria"]}
ASSESSMENTS = {"beta": "Beta", "rc": "Release Candidate", "stable": "Stable"}


def _applies(crit: dict, comp_id: str) -> bool:
    return crit["applies_to"] == "all" or comp_id in crit["applies_to"]


def _table_rows(text: str, heading: str) -> list[list[str]]:
    """Body rows of the first Markdown table after `heading`."""
    start = text.index(heading)
    rows, seen = [], False
    for line in text[start:].splitlines()[1:]:
        if line.startswith("|"):
            seen = True
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not set("".join(cells)) <= set("-: "):
                rows.append(cells)
        elif seen:
            break
    return rows[1:]  # drop the header row


def _readme_levels() -> dict[str, str]:
    rows = _table_rows(README_PATH.read_text(encoding="utf-8"), "## Status")
    return {r[0].strip("*").strip(): r[1] for r in rows}


def test_ids_levels_and_states_are_valid():
    ids = [c["id"] for c in DATA["criteria"]]
    assert len(ids) == len(set(ids)), "duplicate criterion id"
    comp_ids = {c["id"] for c in COMPONENTS}
    for c in DATA["criteria"]:
        assert c["level"] in ("Beta", "Release Candidate", "Stable")
        assert c["id"].startswith({"Beta": "beta.", "Release Candidate": "rc.", "Stable": "stable."}[c["level"]])
        assert isinstance(c["outside"], bool)
        if c["applies_to"] != "all":
            assert set(c["applies_to"]) <= comp_ids, c["id"]
    for comp in COMPONENTS:
        assert comp["level"] in LEVELS, comp["id"]
        for key in ASSESSMENTS:
            for cid, (state, evidence) in comp[key].items():
                assert state in DATA["states"], (comp["id"], cid)
                assert evidence.strip(), (comp["id"], cid)


@pytest.mark.parametrize(("key", "level"), ASSESSMENTS.items())
def test_each_component_has_exactly_its_applicable_checks(key, level):
    for comp in COMPONENTS:
        want = {cid for cid, c in CRITERIA.items() if c["level"] == level and _applies(c, comp["id"])}
        assert set(comp[key]) == want, comp["id"]


def test_every_criterion_id_is_on_the_page_and_the_page_has_no_extra_ids():
    for cid in CRITERIA:
        assert f"`{cid}`" in PAGE, f"{cid} is missing in {PAGE_PATH.name}"
    on_page = set(re.findall(r"`((?:beta|rc|stable)\.[a-z0-9.-]+)`", PAGE))
    assert on_page <= set(CRITERIA), f"ids on the page but not in the JSON: {sorted(on_page - set(CRITERIA))}"


def test_outside_marks_agree_with_the_page():
    checked = set()
    for line in PAGE.splitlines():
        m = re.match(r"\|\s*(?:[^|]*\|\s*)?`((?:beta|rc|stable)\.[a-z0-9.-]+)`", line)
        if m and line.count("|") >= 4:
            cid = m.group(1)
            last = line.rstrip().rstrip("|").rsplit("|", 1)[1].strip()
            assert (last == "Outside") == CRITERIA[cid]["outside"], cid
            checked.add(cid)
    assert checked == set(CRITERIA), f"no definition row for {sorted(set(CRITERIA) - checked)}"


def test_readme_status_table_agrees():
    readme = _readme_levels()
    assessed = {c["readme_row"]: c for c in COMPONENTS if c["readme_row"]}
    for row, level in readme.items():
        if row in DATA["not_assessed"]:
            continue
        assert row in assessed, f"README row {row!r} has no component in {JSON_PATH.name}"
        assert assessed[row]["level"] == level, f"{row}: README says {level}, JSON says {assessed[row]['level']}"
    for row in assessed:
        assert row in readme, f"{row!r} is not in the README status table"


STATUS_RE = re.compile(r"^\*\*Status:\*\*\s*(Development|Alpha|Beta|Release Candidate|Stable|Deprecated)\b", re.M)


def page_level(text: str) -> str | None:
    """The level named first on the ``**Status:**`` line of a page, or None."""
    m = STATUS_RE.search(text)
    return m.group(1) if m else None


def test_component_pages_state_the_same_level():
    """Every component page (with or without a README row) states the level of the JSON file."""
    for comp in COMPONENTS:
        text = (ROOT / comp["doc"]).read_text(encoding="utf-8")
        got = page_level(text)
        assert got is not None, f"{comp['doc']} has no status line"
        assert got == comp["level"], f"{comp['id']}: {comp['doc']} says {got}, JSON says {comp['level']}"


def test_every_component_has_a_quickstart_verdict():
    assert DATA["quickstarts_assessed_on"] in PAGE
    for comp in COMPONENTS:
        state, evidence = comp["beta"]["beta.docs"]
        assert state in {"met", "unmet"} and evidence.strip(), comp["id"]


def test_page_level_reads_every_level_name():
    assert page_level("**Status:** Beta ([status levels](glossary.md))") == "Beta"
    assert page_level("x\n**Status:** Release Candidate, except section 9") == "Release Candidate"
    assert page_level("**Status:** Alpha, except the bounds (Development)") == "Alpha"
    assert page_level("no status here") is None


def test_declared_level_is_backed_by_the_checks():
    """A declaration needs passing checks for that level and the levels below it."""
    for comp in COMPONENTS:
        rank = LEVELS.index(comp["level"])
        if comp["level"] == "Deprecated" or rank < LEVELS.index("Beta"):
            continue
        for key, level in ASSESSMENTS.items():
            if rank >= LEVELS.index(level):
                for cid, (state, _) in comp[key].items():
                    assert state in ("met", "n/a"), (comp["id"], comp["level"], cid)


def test_assessment_table_on_the_page_matches_the_json():
    rows = _table_rows(PAGE, "## 6. Assessment")
    by_name = {r[0]: r for r in rows}
    assert set(by_name) == {c["name"] for c in COMPONENTS}
    for comp in COMPONENTS:
        r = by_name[comp["name"]]
        counts = Counter(state for state, _ in comp["beta"].values())
        assert r[1] == comp["level"], comp["id"]
        got = tuple(int(x) for x in r[2:6])
        want = (counts["met"], counts["unmet"], counts["unknown"], counts["n/a"])
        assert got == want, f"{comp['name']}: page {got}, JSON {want}"
        assert r[6] == comp["blockers"], f"{comp['name']}: page blockers {r[6]!r}, JSON {comp['blockers']!r}"
        if counts["unmet"] or counts["unknown"]:
            assert comp["blockers"].strip(), f"{comp['name']} has open Beta checks but no blockers text"


def test_rc_and_stable_table_matches_the_assessments():
    rows = _table_rows(PAGE, "### 6.1 Release Candidate and Stable assessments")
    expected = []
    for comp in COMPONENTS:
        row = [comp["name"]]
        for key in ("rc", "stable"):
            counts = Counter(state for state, _ in comp[key].values())
            row.extend(str(counts[state]) for state in DATA["states"])
        expected.append(row)
    assert rows == expected
    assert DATA["rc_stable_assessed_on"] in PAGE.split("### 6.1", 1)[1]


def test_governance_uses_the_same_ladder():
    """GOVERNANCE.md section 5 lists exactly the levels of the JSON file, in the same order."""
    gov = ROOT / "GOVERNANCE.md"
    if not gov.exists():  # pragma: no cover - not in the sdist
        pytest.skip("GOVERNANCE.md not in this checkout")
    rows = _table_rows(gov.read_text(encoding="utf-8"), "## 5. Stability levels")
    assert [r[0].strip("*").strip() for r in rows] == LEVELS
    assert "docs/maturity-levels.md" in gov.read_text(encoding="utf-8")
