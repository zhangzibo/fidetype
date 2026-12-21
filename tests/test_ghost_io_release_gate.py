"""Release workflow contracts. No registry, hosted runner or network access."""

from pathlib import Path
import re
import subprocess
import sys
from textwrap import dedent
import xml.etree.ElementTree as ET

import pytest


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"
GATE = (WORKFLOWS / "ghost-privacy.yml").read_text(encoding="utf-8")
SHA = "${{ needs.resolve.outputs.sha }}"
CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"


def jobs(filename):
    # Keep the normal ghost suite independent of a YAML package.
    body = (WORKFLOWS / filename).read_text(encoding="utf-8").split("\njobs:\n", 1)[1]
    chunks = re.split(r"^  ([\w-]+):\n", body, flags=re.M)
    return dict(zip(chunks[1::2], chunks[2::2], strict=True))


def test_main_and_release_use_the_same_read_only_check():
    assert "push:\n    branches: [main]" in GATE
    assert "workflow_call:\n    inputs:\n      sha:" in GATE
    assert "required: true\n        type: string" in GATE
    assert "permissions:\n  contents: read" in GATE
    assert not any(s in GATE for s in ("secrets", ": write", "continue-on-error", "|| true"))
    assert CHECKOUT in GATE and "persist-credentials: false" in GATE
    assert "ref: ${{ inputs.sha || github.sha }}" in GATE
    assert "EXPECTED: ${{ inputs.sha }}" in GATE
    assert '"$GITHUB_EVENT_NAME" == push && "$GITHUB_REF" == refs/heads/main' in GATE
    assert '[[ "$EXPECTED" =~ ^[0-9a-f]{40}$ ]]' in GATE
    assert GATE.index('test "$(git rev-parse HEAD)" = "$EXPECTED"') < GATE.index("-m pip install")
    for var in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        assert f'{var}: "-1"' in GATE
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "PYTEST_DISABLE_PLUGIN_AUTOLOAD"):
        assert f'{var}: "1"' in GATE
    assert ".[sign]" in GATE and "set -euo pipefail" in GATE
    assert 'tests/test_ghost_io_privacy.py tests/test_ghost_io_privacy_checks.py' in GATE
    assert '--junitxml="$scratch/privacy.xml"' in GATE
    assert 'python -I -B - "$scratch/privacy.xml"' in GATE


@pytest.mark.parametrize("filename,builds", [
    ("release.yml", ["python-build", "python-publish", "typescript", "rust"]),
    ("release-installer.yml", ["build", "release"]),
])
def test_no_build_or_publication_bypasses_privacy(filename, builds):
    workflow = jobs(filename)
    assert set(workflow) == {"resolve", "privacy", *builds}
    check = workflow["privacy"]
    assert "needs: resolve" in check and "contents: read" in check
    assert "uses: ./.github/workflows/ghost-privacy.yml" in check
    assert "sha: " + SHA in check
    assert not any(s in check for s in ("if:", "secrets", ": write"))
    resolve = workflow["resolve"]
    assert "sha: ${{ steps.tag.outputs.sha }}" in resolve
    assert 'commits/refs/tags/$TAG' in resolve
    assert '[[ "$sha" =~ ^[0-9a-f]{40}$ ]]' in resolve
    assert 'echo "sha=$sha" >> "$GITHUB_OUTPUT"' in resolve
    for name in builds:
        job = workflow[name]
        assert re.search(r"^    needs: \[resolve, privacy(?:, [\w-]+)?\]$", job, re.M)
        assert not any(s in job for s in ("always()", "failure()", "cancelled()"))
        if name in ("python-publish", "release"):
            continue
        assert "ref: " + SHA in job
        if name != "build":
            assert CHECKOUT in job and "persist-credentials: false" in job
            assert "inputs.tag" not in job


def test_tag_checks_remain_in_the_publish_paths():
    sdk = jobs("release.yml")
    assert "needs: [resolve, privacy, python-build]" in sdk["python-publish"]
    assert 'test "$current" = "$EXPECTED"' in sdk["python-publish"]
    for name, check, publish in (
        ("python-publish", "&check-tag", "pypa/gh-action-pypi-publish@"),
        ("typescript", "*check-tag", "npm publish --access public"),
        ("rust", "*check-tag", "rust-lang/crates-io-auth-action@"),
    ):
        assert sdk[name].index(check) < sdk[name].index(publish)
    for name, prefix in (("python-build", "py"), ("typescript", "ts"), ("rust", "rs")):
        assert f'test "{prefix}-v$v" = "$TAG"' in sdk[name]
    installer = jobs("release-installer.yml")
    assert '"$sha" != "$GITHUB_SHA"' in installer["resolve"]
    assert "compare/main...$sha" in installer["resolve"]
    assert "uses: ./.github/workflows/installer.yml" in installer["build"]
    assert "needs: [resolve, privacy, build]" in installer["release"]
    assert '"$now".Trim() -ne $env:SHA' in installer["release"]


def test_junit_guard_requires_each_case_and_rejects_bad_reports(tmp_path):
    # Run the exact report validator against a separate inventory, including
    # both parameter directions. A replacement can keep the total at 13.
    names = {
        "privacy": [
            "disabled_and_per_signal", "local_only_no_telemetry", "derived_only_and_delete",
            "authenticated_encryption", "no_emotion_and_notice",
        ],
        "privacy_checks": [
            "no_network_from_import_through_delete[vault]",
            "no_network_from_import_through_delete[worklog]",
            "raw_opt_in_is_separate_and_revocable[eeg-emg]",
            "raw_opt_in_is_separate_and_revocable[emg-eeg]",
            "only_enabled_eeg_and_emg_can_opt_in",
            "delete_all_removes_hidden_records_and_preserves_neighbor",
            "encrypted_file_contains_only_authenticated_records", "modified_raw_record_is_rejected",
        ],
    }
    guard = dedent(GATE.split("<<'PY'\n", 1)[1].split("\n          PY", 1)[0])
    report = tmp_path / "privacy.xml"

    def check(cases, status=None):
        suite = ET.Element("testsuite")
        for i, (module, name) in enumerate(cases):
            case = ET.SubElement(suite, "testcase", classname=module, name=name)
            if status and i == 5:
                ET.SubElement(case, status)
        ET.ElementTree(suite).write(report)
        result = subprocess.run([sys.executable, "-I", "-B", "-c", guard, str(report)],
                                cwd=tmp_path, capture_output=True, timeout=10)
        return result.returncode

    cases = [("tests.test_ghost_io_" + module, "test_" + name)
             for module, group in names.items() for name in group]
    assert len(cases) == 13 and check(cases) == 0
    assert check([]) != 0
    assert check(cases[:-1]) != 0
    for i in range(len(cases)):
        assert check(cases[:i] + [("tests.other", cases[i][1])] + cases[i + 1:]) != 0
    assert check(cases + [cases[0]]) != 0
    for status in ("skipped", "error", "failure"):
        assert check(cases, status) != 0
