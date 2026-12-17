"""Offline candidate tests. Use only local Git objects and generated managed payloads."""
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
from types import SimpleNamespace
from zipfile import ZipFile

import pytest


HERE = Path(__file__).resolve().parent
C = SimpleNamespace(**runpy.run_path(str(HERE / "candidate.py")))
FIXTURE = SimpleNamespace(**runpy.run_path(str(HERE / "test_audit_local.py")))
WORKFLOW = C.ROOT / ".github/workflows/sdk-candidates.yml"


def test_manual_artifact_only():
    import yaml

    text = WORKFLOW.read_text(encoding="utf-8")
    doc = yaml.load(text, Loader=yaml.BaseLoader)
    assert list(doc["on"]) == ["workflow_dispatch"]
    inputs = doc["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"revision", "version", "approve_candidate"}
    assert inputs["approve_candidate"]["default"] == "false"
    assert all(item["required"] == "true" for item in inputs.values())
    assert doc["permissions"] == {"contents": "read"}
    job, = doc["jobs"].values()
    assert job["if"].split(" && ") == ["github.repository == 'zhangzibo/fidetype'",
                                      "github.ref == 'refs/heads/main'", "inputs.approve_candidate"]
    assert all(token not in text.lower() for token in
               ("secrets.", "id-token", "packages: write", "publish ", "git push", "continue-on-error"))
    steps = job["steps"]
    for step in steps:
        if "uses" in step:
            assert re.fullmatch(r"actions/(checkout|setup-python|setup-dotnet|upload-artifact)@[0-9a-f]{40}",
                                step["uses"])
            if "checkout@" in step["uses"]:
                assert step["with"]["persist-credentials"] == "false"
        assert "${{" not in step.get("run", "")
    assert steps[0]["with"]["ref"] == "${{ github.sha }}"
    assert '[[ "$REVISION" == "$GITHUB_SHA" ]]' in steps[2]["run"]
    assert 'candidate.py preflight "$REVISION" "$VERSION"' in steps[2]["run"]
    assert 'candidate.py build "$REVISION" "$VERSION"' in steps[-2]["run"]
    assert text.count("actions/upload-artifact@") == 1
    artifact = steps[-1]
    assert "if" not in artifact and artifact["uses"].startswith("actions/upload-artifact@")
    assert artifact["with"]["overwrite"] == "false" and artifact["with"]["if-no-files-found"] == "error"
    assert artifact["with"]["path"] == "${{ runner.temp }}/sdk-candidate/"
    assert all(k in artifact["with"]["name"] for k in ("github.sha", "github.run_id", "github.run_attempt"))


def test_approval_and_clean_inputs(monkeypatch):
    revision = "a" * 40
    dirty = b""
    monkeypatch.setattr(subprocess, "check_output",
                        lambda args, **kw: revision.encode() if args[1] == "rev-parse" else dirty)
    C.checkout(revision, C.VERSION)
    for rev, version in [(revision, C.LOCAL), (revision, "0.1.0\n"), ("b"*40, C.VERSION),
                         ("main", C.VERSION), (revision[:8], C.VERSION)]:
        with pytest.raises(ValueError):
            C.checkout(rev, version)
    dirty = b" M sdk/c/Cargo.toml"
    with pytest.raises(ValueError, match="clean"):
        C.checkout(revision, C.VERSION)


@pytest.fixture
def staged(tmp_path, monkeypatch):
    # Stage the real committed C source set once. No compiler or package manager.
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=C.ROOT, text=True).strip()
    port = tmp_path / "fidetype"
    runpy.run_path(str(C.C / "stage.py"))["stage"](port)
    expected = {C.recipe_name(m): C.recipe(port, m, revision) for m in C.RECIPES}
    monkeypatch.setitem(C.check.__globals__, "expected_recipes", lambda rev: expected)
    return revision, port, expected


def test_recipe_versions_and_identity(staged):
    revision, port, expected = staged
    assert C.expected_recipes(revision) == expected
    with pytest.raises(ValueError, match="identity"):
        C.recipe(port, "conan", "0"*40)
    (port / "vcpkg.json").write_text('{"name":"fidetype","version-semver":"0.0.0"}')
    with pytest.raises(ValueError, match="identity"):
        C.recipe(port, "vcpkg", revision)


def fake_tools(monkeypatch, port, calls):
    def ccheck(manager, revision, target):
        calls.append(manager)
        shutil.copytree(port, target / "overlay/fidetype")

    def nuget(dotnet, target, native, feed):
        calls.append("nuget")
        (target / "feed").mkdir()
        FIXTURE.make_nuget(target / "feed" / C.NUGET.name)

    def maven(args, cwd, text):
        assert args[3].name == "package_jvm.py" and text
        repo = cwd / "repo"
        FIXTURE.make_maven(repo)
        return str(repo)

    def gradle(args, cwd, check):
        assert check and args[-1] == "run" and "--offline" in args and "--no-daemon" in args
        assert f"-PsdkRepo={cwd / 'repo'}" in args
        calls.append("maven")

    monkeypatch.setattr(runpy, "run_path", lambda path: {"check": nuget if Path(path).name == "check.py" else ccheck})
    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "check_output", maven)
    monkeypatch.setattr(subprocess, "run", gradle)


def test_complete_roundtrip_and_tampering(tmp_path, staged, monkeypatch):
    revision, port, expected = staged
    calls = []
    fake_tools(monkeypatch, port, calls)
    folder = tmp_path / "candidate"
    sha = C.assemble(tmp_path, revision, folder)
    assert calls == ["vcpkg", "conan", "nuget", "maven"]
    C.check(folder, revision, sha)
    manifest = json.loads((folder / C.MANIFEST).read_bytes())
    assert len(manifest["sha256"]) == 5
    for name in expected:
        with ZipFile(folder / name) as archive:
            assert "fidetype/source/sdk/c/Cargo.lock" in archive.namelist()
            assert "fidetype/source/sdk/rust/src/lib.rs" in archive.namelist()
    with pytest.raises(ValueError, match="manifest digest"):
        C.check(folder, revision, "0"*64)
    with pytest.raises(ValueError, match="new external"):
        C.assemble(tmp_path, revision, folder)
    for name in manifest["sha256"]:
        file = folder / name
        data = file.read_bytes()
        file.unlink()
        with pytest.raises(ValueError, match="missing"):
            C.check(folder, revision, sha)
        file.write_bytes(data + b"extra")
        with pytest.raises(ValueError):
            C.check(folder, revision, sha)
        file.write_bytes(data)
    (folder / "unrelated").write_bytes(b"test")
    with pytest.raises(ValueError, match="extra"):
        C.check(folder, revision, sha)


def test_no_output_on_consumer_failure(tmp_path, staged, monkeypatch):
    revision, port, _ = staged
    fake_tools(monkeypatch, port, [])

    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "gradle")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        C.assemble(tmp_path, revision, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()


@pytest.mark.parametrize("path", ["portfile.cmake", "conanfile.py", "source/sdk/c/Cargo.lock"])
def test_refuse_different_recipe(tmp_path, staged, monkeypatch, path):
    revision, port, _ = staged
    fake_tools(monkeypatch, port, [])
    (port / path).write_bytes(b"unexpected change")
    with pytest.raises(ValueError, match="tested recipe differs"):
        C.assemble(tmp_path, revision, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()


def test_refuse_changed_jar_after_consumer(tmp_path, staged, monkeypatch):
    revision, port, _ = staged
    fake_tools(monkeypatch, port, [])
    gradle = subprocess.run

    def mutate(*args, **kwargs):
        gradle(*args, **kwargs)
        jar, = (tmp_path / "repo").rglob("*.jar")
        jar.write_bytes(jar.read_bytes() + b"changed")

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(ValueError, match="Maven payload changed"):
        C.assemble(tmp_path, revision, tmp_path / "bundle")
    assert not (tmp_path / "bundle" / C.MANIFEST).exists()
