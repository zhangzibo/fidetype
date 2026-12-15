"""The maturity checklist (docs/maturity-levels.json), its page and the README status table agree.

Standard library only. No data, no network.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from fnmatch import fnmatchcase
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


# The checklist cites checkout files in prose, including globs, short workflow
# names, and the SDK's own README. A registry URL or HTTP endpoint is not a file.
FILE_REF = re.compile(
    r"(?<![\w./@-])(?:"
    r"(?:[.\w*-]+/)+[\w*-]+(?:\.[\w*-]+)*"
    r"|[\w*-]+(?:\.[\w*-]+)*\.(?:md|py|ya?ml|json|toml|mjs|js|rs|ts|sh|ps1|txt)"
    r"|py\.typed|README(?=\s+section\b))"
    r"(?:#[\w-]+)?(?![\w/-]|\.\w)"
)
SHORT_PATHS = {
    "py.typed": "src/fidetype/py.typed",
    "tests.yml": ".github/workflows/tests.yml",
    "release.yml": ".github/workflows/release.yml",
    "make_vectors.py": "tools/trust_core/make_vectors.py",
}


def _visible_lines(path):
    """Exclude fenced examples and HTML comments from document references."""
    page = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    fence = ""
    for line in page.splitlines():
        if fence:
            if re.fullmatch(rf" {{0,3}}{fence[0]}{{{len(fence)},}}\s*", line):
                fence = ""
            continue
        marker = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if marker:
            fence = marker[1]
            continue
        yield line


def _headings(lines):
    for line in lines:
        heading = re.match(r" {0,3}#{1,6}\s+(.+?)\s*$", line)
        if heading:
            yield re.sub(r"\s+#+$", "", heading[1]).strip("[]")


def _check_sections(path, headings, prose):
    for section in re.finditer(r"\bsections?\s+", prose, re.I):
        tail = prose[section.end():]
        numbers = re.match(r"\d+(?:\.\d+)*(?:\s+and\s+\d+(?:\.\d+)*)*", tail)
        if numbers:
            for number in re.findall(r"\d+(?:\.\d+)*", numbers[0]):
                candidates = [h for h in headings if re.match(re.escape(number) + r"\.?\s", h)]
                assert candidates, f"{path}: missing section {number}"
            title = re.match(r"""\s+['"]([^'"]+)['"]""", tail[numbers.end():])
            if title:
                assert any(re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", h) == title[1]
                           for h in candidates), f"{path}: section {number} is not {title[1]!r}"
        else:
            title = re.match(r"""['"]([^'"]+)['"]|([^,;.()]+)""", tail)
            assert title, f"{path}: expected a section title after {section[0]!r}"
            name = (title[1] or title[2]).strip()
            assert name in headings, f"{path}: missing section {name!r}"


def _check_evidence(root, evidence, component_doc=None):
    prose = re.sub(r"https?://[^\s)]+", "", evidence)
    refs = list(FILE_REF.finditer(prose))
    for i, ref in enumerate(refs):
        name, _, anchor = ref[0].partition("#")
        # These are a kit pass count and a wire schema identifier in the evidence.
        if re.fullmatch(r"\d+/\d+|fidetype\.[\w-]+/\d+(?:\.\d+)+", name):
            continue
        if name == "README":
            assert component_doc and Path(component_doc).name == "README.md", evidence
            name = component_doc
        if name == "dist/*.d.ts":
            # Generated package files need not exist in a source-only checkout.
            package = root / "sdk/typescript/package.json"
            types = json.loads(package.read_text(encoding="utf-8"))["types"].removeprefix("./")
            assert fnmatchcase(types, name), f"{package}: no declared types matching {name}"
            continue
        path = root / SHORT_PATHS.get(name, name)
        assert path.resolve().is_relative_to(root.resolve()), f"outside checkout: {name}"
        if "*" in name:
            assert any(p.is_file() for p in path.parent.glob(path.name)), f"empty evidence glob: {name}"
            continue
        if name == ".github/workflows":
            assert path.is_dir(), f"missing evidence directory: {name}"
        else:
            assert path.is_file(), f"missing evidence file: {name}"
        if path.suffix == ".md":
            lines = list(_visible_lines(path))
            headings = list(_headings(lines))
            if anchor:
                slugs = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                assert anchor in slugs, f"{path}: missing anchor #{anchor}"
            column = re.search(r"""['"]([^'"]+)['"] column of\s*$""", prose[:ref.start()])
            if column:
                headers = [line.strip().strip("|").split("|") for line, separator in zip(lines, lines[1:])
                           if line.startswith("|") and re.fullmatch(r"\|[| :\-]+\|", separator)]
                assert any(column[1] in [cell.strip() for cell in row] for row in headers), (
                    f"{path}: missing table column {column[1]!r}"
                )
            end = refs[i + 1].start() if i + 1 < len(refs) else len(prose)
            _check_sections(path, headings, prose[ref.end():end])


def test_recorded_evidence_references_exist():
    for key, evidence in DATA["project_wide"].items():
        try:
            _check_evidence(ROOT, evidence)
        except AssertionError as error:
            pytest.fail(f"project_wide/{key}: {error}")
    for component in COMPONENTS:
        for level in ASSESSMENTS:
            for key, (_, evidence) in component[level].items():
                try:
                    _check_evidence(ROOT, evidence, component["doc"])
                except AssertionError as error:
                    pytest.fail(f"{component['id']}/{key}: {error}")


@pytest.mark.parametrize("bad", [
    "docs/absent.md", "docs/absent*.py", "docs/guide.md#missing",
    "README section 'Other'", "docs/guide.md section 2 'Other'",
    "docs/guide.md section 1", "docs/guide.md sections 2 and 3",
    "docs/guide.md section 'Example'", "docs/guide.md section 'Comment'",
    "docs/guide.md and absent.yml", "docs/guide.md and docs/other.md section 'Actual'",
    "'Absent' column of docs/guide.md",
])
def test_missing_evidence_is_rejected(tmp_path, bad):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text(
        "## 1.1 Nested\n## 2. Right\n## Actual\n~~~\n## Example\n~~~\n<!--\n## Comment\n-->\n"
    )
    (docs / "other.md").write_text("## Other\n")
    (docs / "README.md").write_text("## Actual\n")
    _check_evidence(tmp_path, "docs/guide.md section 2 'Right' and README section 'Actual'", "docs/README.md")
    with pytest.raises(AssertionError):
        _check_evidence(tmp_path, bad, "docs/README.md")


def test_python_sdk_evidence_requires_package_marker(tmp_path):
    sdk = next(c for c in COMPONENTS if c["id"] == "python-sdk")
    evidence = sdk["beta"]["beta.api"][1]
    (tmp_path / "CHANGELOG.md").touch()
    (tmp_path / "py.typed").touch()  # A checkout-root marker does not count.
    marker = tmp_path / "src/fidetype/py.typed"
    marker.parent.mkdir(parents=True)
    with pytest.raises(AssertionError, match=r"missing evidence file: py\.typed"):
        _check_evidence(tmp_path, evidence, sdk["doc"])
    marker.touch()
    _check_evidence(tmp_path, evidence, sdk["doc"])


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
