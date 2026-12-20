"""Generated offline model inputs. The release manifest supplies metadata only."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import uuid

import pytest


INSTALLER = Path(__file__).resolve().parents[1]
component = runpy.run_path(str(INSTALLER / "model_component.py"))


@pytest.fixture
def fixture(tmp_path):
    manifest = json.loads(component["MANIFEST"].read_text(encoding="utf-8"))
    source = tmp_path / "private"
    source.mkdir()
    for f in manifest["files"]:
        generated = json.dumps({"fixture": f["role"]}).encode("ascii")
        f.update(size=len(generated), sha256=hashlib.sha256(generated).hexdigest())
        (source / f["name"]).write_bytes(generated)
    (source / "unrelated").touch()
    return manifest, source, tmp_path / "staged"


def test_verified_component(fixture):
    manifest, source, dest = fixture
    component["stage"](manifest, source, dest)
    names = set(component["FILES"].values())
    assert {p.name for p in dest.iterdir()} == names | {"NOTICE.txt"}
    for name in names:
        assert (dest / name).read_bytes() == (source / name).read_bytes()
    notice = (dest / "NOTICE.txt").read_text(encoding="utf-8")
    assert manifest["licence"]["attribution"] in notice
    assert "creativecommons.org/licenses/by/4.0/" in notice
    assert all(limit in notice for limit in manifest["limits"])
    assert manifest["trust"]["offer_control"]["effect"] in notice
    with pytest.raises(FileExistsError):
        component["stage"](manifest, source, dest)


@pytest.mark.parametrize("problem", ["missing", "size", "sha", "name", "licence"])
def test_reject_incomplete_or_unlicensed_component(fixture, problem):
    manifest, source, dest = fixture
    guard = source / component["FILES"]["guard"]
    if problem == "missing":
        guard.unlink()
    elif problem == "size":
        guard.write_bytes(b"")
    elif problem == "sha":
        guard.write_bytes(b"x" * guard.stat().st_size)
    elif problem == "name":
        manifest["files"][-1]["name"] = "../other.json"
    else:
        manifest["licence"]["weights"] = "unverified"
    with pytest.raises((ValueError, FileNotFoundError)):
        component["stage"](manifest, source, dest)
    assert list(dest.parent.iterdir()) == [source]


def test_private_paths(tmp_path):
    repo, source, build = (tmp_path / name for name in ("repo", "source", "build"))
    repo.mkdir()
    source.mkdir()
    check = component["check_paths"]
    check(repo, source, build)
    for unsafe in (repo, repo / "dist", source, tmp_path):
        with pytest.raises(ValueError):
            check(repo, source, unsafe)
    with pytest.raises(ValueError):
        check(repo, repo, build)


def test_private_installation_layout():
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    private_sections = [s.split("#endif", 1)[0].split("#else", 1)[0]
                        for s in script.split("#ifdef PrivateModelDir")[1:]]
    sources = [line for section in private_sections for line in section.splitlines()
               if line.startswith('Source:')]
    assert len(sources) == 4
    for name in (*component["FILES"].values(), "NOTICE.txt"):
        assert any(f'{{#PrivateModelDir}}\\{name}"' in line
                   and 'DestDir: "{app}\\models\\kt-semg-lda"; Components: ktsemg;' in line
                   for line in sources)
    assert any('Name: "ktsemg"' in section and 'Types:' not in section for section in private_sections)
    assert "OutputBaseFilename=fidetype-{#AppVersion}-windows-x64-setup-local-kt-semg-lda" in private_sections[0]


def test_private_checker_and_guide_share_the_recorded_export():
    build = (INSTALLER / "build_windows.ps1").read_text(encoding="utf-8-sig")
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    export = build.split("$ExportZip =", 1)[1].split("Expand-Archive", 1)[0]
    private = export.split("if ($PrivateModelSource) {", 1)[1].split("}", 1)[0]
    for name in ("check_local_model.py", "local-model.md"):
        assert f"'tools/installer/{name}'" in private
        assert f'Source: "{name}";' in script
    assert "'-o', $ExportZip, $Commit, '--'" in export
    assert '"/DRepoDir=$Src"' in build
    assert r"SourceDir={#RepoDir}\tools\installer" in script.splitlines()


def test_kt_withdrawal_only_targets_registered_component_files(fixture):
    manifest, _, _ = fixture
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    section = script.split("[InstallDelete]", 1)[1].split("[Files]", 1)[0]
    names = {entry["name"] for entry in manifest["files"]} | {"NOTICE.txt", "Local model guide.txt"}
    expected = {r"{app}\models\kt-semg-lda" + "\\" + name for name in names}
    expected.add(r"{app}\check_local_model.py")
    assert set(re.findall(r'^Type: files; Name: "([^"]+)"; Check: WithdrawKt$', section, re.M)) == expected
    assert r'Type: files; Name: "{code:PreviousKtGroup}\Fidetype local model check.lnk"; Check: WithdrawKtShortcut' in section
    assert "filesandordirs" not in "\n".join(line for line in section.splitlines() if "WithdrawKt" in line)
    prepare = script.split("function PrepareToInstall", 1)[1].split("procedure CurStepChanged", 1)[0]
    assert "EarlierInstall and (Earlier <> '') and SameDir(Earlier, App)" in prepare
    assert "'Inno Setup: Selected Components', Components" in prepare
    assert "Pos(',ktsemg,', ',' + Lowercase(Components) + ',')" in prepare
    assert "#if defined(PrivateModelDir)\n  RemoveKt := RemoveKt and not WizardIsComponentSelected('ktsemg');\n#endif" in prepare


def test_shortcut_group_ownership():
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    withdrawal = script.split("function WithdrawKtShortcut()", 1)[1].split("\nend;", 1)[0]
    assert "not HadKt or (OldKtGroup = '') or (CompareText(OldKtGroup, SelectedKtGroup()) = 0)" in withdrawal
    assert "Shortcut.TargetPath" in withdrawal and "Shortcut.Arguments" in withdrawal
    assert "OldKtGroup := GetPreviousData('KtShortcutGroup'" in script
    assert "SetPreviousData(PreviousDataKey, 'KtShortcutGroup', SelectedKtGroup())" in script


@pytest.mark.skipif(os.name != "nt" or not os.environ.get("FIDETYPE_TEST_ISCC"),
                    reason="requires an explicitly selected Inno compiler on a disposable Windows guest")
def test_generated_shortcut_transitions(tmp_path):
    # Compile the production cleanup, registry and icon logic with inert payloads and a fresh AppId.
    script = (INSTALLER / "fidetype.iss").read_text(encoding="utf-8-sig")
    test_id = str(uuid.uuid4()).upper()
    script = script.replace("7C87686E-2A8A-42BE-B564-D77AAAC8B825", test_id)
    files = script.split("[Files]\n", 1)[1].split("[Icons]", 1)[0]
    script = script.replace(files, "\n".join(line for line in files.splitlines()
                            if line.startswith(("Source:", "#")) and "{#WheelDir}" not in line
                            and "{#RepoDir}" not in line) + "\n")
    icons = script.split("[Icons]\n", 1)[1].split("[UninstallDelete]", 1)[0]
    script = script.replace(icons, icons.split("#endif", 1)[0] + "#endif\n")
    sources = tmp_path / "tools" / "installer"
    sources.mkdir(parents=True)
    for name in ("check_local_model.py", "local-model.md"):
        (sources / name).write_text("fixture")
    (tmp_path / "LICENSE").write_text("fixture")
    model = tmp_path / "model"
    model.mkdir()
    for name in (*component["FILES"].values(), "NOTICE.txt"):
        (model / name).write_text("{}")
    payload = tmp_path / "payload"
    (payload / "runtime").mkdir(parents=True)
    (payload / "runtime/pythonw.exe").touch()
    (payload / "fidetype-install.marker").touch()
    app = tmp_path / "app"
    programs = Path(subprocess.check_output(["powershell", "-NoProfile", "-Command",
                    "[Environment]::GetFolderPath('Programs')"], text=True).strip())
    group_a, group_b = (f"Fidetype-test-{test_id}-{suffix}" for suffix in ("A", "B"))
    link_a, link_b = (programs / group / "Fidetype local model check.lnk" for group in (group_a, group_b))
    quiet = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]

    def compile_setup(folder, source):
        folder.mkdir()
        iss = folder / "fixture.iss"
        iss.write_text(source, encoding="utf-8-sig")
        subprocess.run([os.environ["FIDETYPE_TEST_ISCC"], "/Q", "/DAppVersion=1", "/DFileVersion=1.0.0.0",
                        f"/DRepoDir={tmp_path}", f"/DPrivateModelDir={model}", f"/DPayloadDir={payload}",
                        f"/DOutputDir={folder}", str(iss)], check=True, timeout=120)
        result, = folder.glob("*-setup-local-kt-semg-lda.exe")
        return result

    # Keep the production page setting and isolate its default group from real installs.
    assert script.count("DefaultGroupName=Fidetype\n") == 1
    assert script.count("DisableProgramGroupPage=yes\n") == 1
    default_group = f"Fidetype-test-{test_id}-default"
    default_link = programs / default_group / link_a.name
    script = script.replace("DefaultGroupName=Fidetype\n", f"DefaultGroupName={default_group}\n")
    setup = compile_setup(tmp_path / "default", script)

    def install(group, components, *options):
        subprocess.run([str(setup), *quiet, f"/DIR={app}", f"/GROUP={group}", f"/COMPONENTS={components}",
                        "/MERGETASKS=!addtopath", *options], check=True, timeout=120)

    try:
        # Inno ignores /GROUP when the group page is disabled. Prove that the
        # shortcut exists in the default group before testing custom groups.
        install(group_b, "base,ktsemg")
        assert default_link.is_file() and not link_a.exists() and not link_b.exists()

        # Enable /GROUP only in the transition fixture. Keep the same AppId.
        setup = compile_setup(tmp_path / "custom", script.replace(
            "DisableProgramGroupPage=yes\n", "DisableProgramGroupPage=no\n"))
        install(group_a, "base,ktsemg")
        assert link_a.is_file()
        assert not default_link.exists()
        install(group_b, "base,ktsemg")
        assert not link_a.exists() and link_b.is_file() and (app / "check_local_model.py").is_file()
        install(group_b, "base")
        assert not link_a.exists() and not link_b.exists() and not (app / "check_local_model.py").exists()
        install(group_a, "base,ktsemg")
        assert link_a.is_file()
        install(group_a, "base,ktsemg", "/NOICONS")
        assert not link_a.exists() and (app / "check_local_model.py").is_file()
    finally:
        uninstaller = app / "unins000.exe"
        if uninstaller.is_file():
            subprocess.run([str(uninstaller), *quiet], check=True, timeout=120)
