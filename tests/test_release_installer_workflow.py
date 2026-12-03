"""Guard test for .github/workflows/release-installer.yml (the Windows installer as a draft release file).

It reads the workflow file only. It publishes nothing and runs nothing.
Needs PyYAML (skipped without it). CI job "semconv" runs it with PyYAML.
"""

from __future__ import annotations

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "release-installer.yml"


@pytest.fixture(scope="module")
def wf() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _on(wf: dict) -> dict:
    # PyYAML reads the bare key "on" as the boolean True.
    return wf[True] if True in wf else wf["on"]


def test_triggers_are_py_tags_and_manual_only(wf: dict) -> None:
    on = _on(wf)
    assert set(on) == {"push", "workflow_dispatch"}
    assert on["push"] == {"tags": ["py-v*"]}  # no branches, no paths: only py-v tags
    inputs = on["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"tag", "attach_to_published"}
    assert inputs["attach_to_published"]["type"] == "boolean"
    assert inputs["attach_to_published"]["default"] is False


def test_permissions_are_minimal(wf: dict) -> None:
    assert wf["permissions"] == {}
    writers = []
    for name, job in wf["jobs"].items():
        perms = job.get("permissions")
        assert perms is not None, f"job {name} must set its permissions"
        assert "id-token" not in perms, name
        for scope, level in perms.items():
            assert level in ("read", "write"), (name, scope)
            if level == "write":
                writers.append((name, scope))
    assert writers == [("release", "contents")]


def test_never_publishes_and_uses_no_secrets() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets." not in text
    assert "--draft=false" not in text
    assert "--draft" in text
    assert "gh release edit" not in text


def test_actions_pinned_by_sha(wf: dict) -> None:
    for name, job in wf["jobs"].items():
        for step in job.get("steps", []):
            uses = step.get("uses")
            if uses:
                ref = uses.rsplit("@", 1)[1]
                assert len(ref) == 40 and all(c in "0123456789abcdef" for c in ref), (name, uses)
