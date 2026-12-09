"""Evidence drift via disposable source copies, never the actual assessment."""

import json
import shutil
import subprocess
import sys

import pytest
import yaml

import evidence


@pytest.fixture
def checkout(tmp_path):
    root = evidence.ROOT
    data = json.loads((root / evidence.ASSESSMENT).read_text(encoding="utf-8"))
    paths = {evidence.ASSESSMENT, evidence.WORKFLOW, evidence.POLICY, "SECURITY.md", "src/fidetype/__init__.py",
             "sdk/rust/Cargo.toml", "sdk/typescript/package.json", "pyproject.toml", "src/fidetype/conformance/rules.py",
             "tests/test_collector.py", "tests/test_maturity_quickstarts.py", "sdk/typescript/test/core.test.mjs",
             "spec/release-1.0-rc-checklist.md", "sdk/rust/tests/trust_core.rs", "tools/trust_core/make_vectors.py"}
    paths.update(comp["doc"] for comp in data["components"])
    for sdk, _ in evidence.VALIDATORS.values():
        paths.add(f"spec/conformance/certified/fidetype-{sdk}.kit-report.json")
    for path in paths:
        dst = tmp_path / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, dst)
    for folder in (evidence.KIT, "src/fidetype/pretrained/manifests"):
        shutil.copytree(root / folder, tmp_path / folder)
    return tmp_path


def run(root):
    return subprocess.run([sys.executable, "-IB", evidence.__file__, "--root", str(root), "--check", "--json"],
                          capture_output=True, text=True)


def test_normal_report_covers_every_cell_and_preserves_context(checkout):
    before = (checkout / evidence.ASSESSMENT).read_bytes()
    declared = json.loads(before)
    result = run(checkout)
    assert result.returncode == 0, result.stderr
    view = json.loads(result.stdout)
    assert view["context"]["project_wide"] == declared["project_wide"]
    rows = {(r["component"], r["criterion"]): r for r in view["cells"]}
    total = 0
    for comp in declared["components"]:
        for group in evidence.LEVELS:
            for criterion, (state, note) in comp[group].items():
                row = rows[comp["id"], criterion]
                assert (row["state"], row["stated"], row["evidence"], row["level"]) == (state, state, note, comp["level"])
                if row["method"] == "derived":
                    assert row["source"] and row["basis"]
                else:
                    assert row["method"] == "manual"
                total += 1
    assert total == len(view["cells"]) == len(rows)
    assert rows["typing-page", "stable.ui.usability"]["method"] == "manual"
    assert (checkout / evidence.ASSESSMENT).read_bytes() == before


def test_disagreement_fails_via_cli_without_changing_stated_level(checkout):
    path = checkout / evidence.ASSESSMENT
    data = json.loads(path.read_text(encoding="utf-8"))
    comp = next(c for c in data["components"] if c["id"] == "rust-sdk")
    comp["stable"]["stable.semver"][0] = "met"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = run(checkout)
    assert result.returncode == 1 and "rust-sdk stable.semver: declared met, derived unmet" in result.stderr
    assert comp["level"] == next(r["level"] for r in json.loads(result.stdout)["cells"] if r["component"] == "rust-sdk")


def test_stale_guide_and_ci_evidence(checkout):
    (checkout / "docs/collector.md").write_text("**Status:** Alpha\n\n```md\n## Known limits\nExample\n```\n",
                                                encoding="utf-8")
    path = checkout / evidence.WORKFLOW
    flow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    for step in flow["jobs"]["rust"]["steps"]:
        if "cargo build --locked --no-default-features" in step.get("run", ""):
            step["if"] = "false"
    path.write_text(yaml.safe_dump(flow), encoding="utf-8")
    result = run(checkout)
    assert result.returncode == 1
    assert "collector beta.limits: declared met, derived unmet" in result.stderr
    assert "collector beta.docs: declared met, derived unknown" in result.stderr
    assert "rust-sdk beta.rust.no-std: declared met, derived unknown" in result.stderr


@pytest.mark.parametrize(("component", "path", "old", "new"), [
    ("collector", "docs/collector.md", "collector.toml --check", "collector.toml --check --no-such-option"),
    ("collector", "docs/collector.md", "collector.toml           # run it", "collector.toml --no-such-option"),
    ("rust-sdk", "sdk/rust/README.md", "cargo test ", "cargo test --no-such-option "),
    ("rust-sdk", "sdk/rust/README.md", "w.frame_probs(", "w.no_such_method("),
    ("typescript-sdk", "sdk/typescript/README.md", "npm run conformance\n", "npm run missing\n"),
    ("typescript-sdk", "sdk/typescript/README.md", "w.segmentEnd(", "w.missing("),
    ("on-device-trust-core", "docs/on-device-trust.md", "my-guard.json -o my-guard.core.json",
     "my-guard.json --no-such-option my-guard.core.json"),
    ("on-device-trust-core", "docs/on-device-trust.md", "core.decide(&nbest, None)?", "core.decide(&nbest)?"),
    ("pretrained-decoders", "docs/pretrained-decoders.md", 'ftp.load("t15-m4-13")', 'ftp.load("t15-m4-13", invalid=True)'),
])
def test_changed_guide_example_loses_its_assessment(checkout, component, path, old, new):
    doc = checkout / path
    original = doc.read_text(encoding="utf-8")
    assert old in original
    doc.write_text(original.replace(old, new, 1) + "\n## Appendix\n\n```sh\n" + old + "\n```\n", encoding="utf-8")
    result = run(checkout)
    assert result.returncode == 1
    row, = [r for r in json.loads(result.stdout)["cells"]
            if (r["component"], r["criterion"]) == (component, "beta.docs")]
    assert row["state"] == "unknown"


@pytest.mark.parametrize("change", ["duplicate", "wrong-sdk", "changed-input", "contradictory-total"])
def test_report_bound_to_validator_roster_and_inputs(checkout, change):
    report = checkout / "spec/conformance/certified/fidetype-python.kit-report.json"
    data = json.loads(report.read_text(encoding="utf-8"))
    if change == "duplicate":
        data["entries"][-1] = data["entries"][0]
    elif change == "wrong-sdk":
        data["validator"] = evidence.VALIDATORS["rust-sdk"][1]
    elif change == "changed-input":
        (checkout / evidence.KIT / data["entries"][0]["path"]).write_text("{}\n", encoding="utf-8")
    else:
        data["entries"][0]["level_actual"] = "core"
    report.write_text(json.dumps(data), encoding="utf-8")
    assert evidence.sdk_report(checkout, "python-sdk")[0] == "unknown"


def test_version_or_url_does_not_attest_a_release(checkout):
    src = checkout / "sdk/rust/Cargo.toml"
    src.write_text('[package]\nversion = "1.0.0"\n', encoding="utf-8")
    for path in (checkout / "src/fidetype/pretrained/manifests").glob("*.json"):
        card = json.loads(path.read_text(encoding="utf-8"))
        for f in card["files"]:
            f["url"] = "https://example.invalid/" + f["name"]
        path.write_text(json.dumps(card), encoding="utf-8")
    assert evidence.weights(checkout)[0] == "unknown"
    assert evidence.derive(checkout, {"id": "rust-sdk"}, "stable.semver", {})[0] == "unknown"
