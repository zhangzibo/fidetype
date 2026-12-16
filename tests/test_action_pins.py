"""Check action pins in every suite and parse the workflows in the YAML-enabled job."""

import re
from pathlib import Path

import pytest


GITHUB = Path(__file__).resolve().parents[1] / ".github"
USES = re.compile(r"""(?:^\s*(?:-\s+)?|[{,]\s*)(?:uses|"uses"|'uses')\s*:\s*([^,}#]*)""")
PIN = re.compile(r"[^@\s]+@[0-9a-fA-F]{40}")
# Consume quoted scalars intact before matching a YAML comment.
QUOTED_OR_COMMENT = re.compile(r"""'(?:[^']|'')*'|"(?:[^"\\]|\\.)*"|(?<!\S)#.*""")


def unpinned_lines(text: str) -> list[int]:
    failures = []
    for number, line in enumerate(text.splitlines(), 1):
        # Match step actions and job-level reusable workflows, including flow mappings.
        code = QUOTED_OR_COMMENT.sub(lambda m: "" if m[0].startswith("#") else m[0], line)
        for match in USES.finditer(code):
            value = match[1].strip()
            if value[:1] in ('"', "'") and value[-1:] == value[:1]:
                value = value[1:-1]
            if not value.startswith("./") and not PIN.fullmatch(value):
                failures.append(number)
    return failures


def action_files():
    workflows = [p for p in (GITHUB / "workflows").iterdir() if p.suffix in {".yml", ".yaml"}]
    actions = [p for p in (GITHUB / "actions").rglob("*") if p.name in {"action.yml", "action.yaml"}]
    assert workflows and actions
    return sorted(workflows + actions)


def test_external_actions_use_full_commit_shas():
    failures = [
        f"{path.relative_to(GITHUB.parent)}:{line}"
        for path in action_files()
        for line in unpinned_lines(path.read_text(encoding="utf-8-sig"))
    ]
    assert not failures, "External uses entries need a full commit SHA at " + ", ".join(failures)


def yaml_uses(document):
    # Reusable workflow calls are job-level. Composite steps live under runs.
    for job in [*document.get("jobs", {}).values(), document.get("runs", {})]:
        for entry in [job, *job.get("steps", [])]:
            if "uses" in entry:
                yield entry["uses"]


def test_parsed_workflow_and_composite_pins():
    yaml = pytest.importorskip("yaml")
    example = 'runs: {steps: [{name: "Build #1", uses: owner/action@v1}]}'
    assert list(yaml_uses(yaml.safe_load(example))) == ["owner/action@v1"]
    for path in action_files():
        document = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        for value in yaml_uses(document):
            assert isinstance(value, str) and (value.startswith("./") or PIN.fullmatch(value)), path


@pytest.mark.parametrize("entry", [
    "- uses: owner/action@v1",
    "  uses: owner/repo/.github/workflows/build.yml@main",
    "  - uses: 'owner/repo/subdir@release/v1'  # release",
    '- {name: Build, "uses": "owner/action@abcdef1"}',
    '- {name: "Build #1", uses: owner/action@v1}',
    "- {name: 'Build #2', uses: owner/action@main}  # release",
    "uses: owner/action@" + "a" * 39 + "z",
    "uses: owner/action@" + "a" * 41,
    "uses: owner/action",
])
def test_reject_moving_or_incomplete_refs(entry):
    assert unpinned_lines("steps:\n  " + entry) == [2]


def test_allow_local_uses_full_pins_and_comments():
    sha = "0123456789abcdef" * 2 + "12345678"
    assert unpinned_lines(f"""
    uses: ./.github/workflows/build.yml
    - uses: './.github/actions/build'
    - uses: owner/action@{sha}  # v1
    - uses: "owner/repo/path@{sha}"
    - {{name: "Build #1", uses: owner/action@{sha}}}  # v1, uses: owner/action@v1
    # - uses: owner/action@v1
    """) == []
