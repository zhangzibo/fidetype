"""Offline command and provenance checks. No package manager runs here."""

import json
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest


SDK = Path(__file__).resolve().parents[1]
HELPER = runpy.run_path(str(SDK / "packaging/check_local_package.py"))
SHA = "a" * 40
SUCCESS = "Fidetype 0.1.0 accepted the generated two-symbol frame"


def graph(*folders):
    return {"graph": {"nodes": {
        str(i): {"context": "host", "name": "fidetype", "version": "0.1.0",
                 "package_folder": str(folder)}
        for i, folder in enumerate(folders)
    }}}


@pytest.fixture
def commands(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setenv("VCPKG_ROOT", str(tmp_path / "tools"))
    monkeypatch.setenv("CMAKE_PREFIX_PATH", "ambient")

    def fake(args, *, cwd, env, check, text, stdout):
        assert cwd == tmp_path and check and text
        assert env["CARGO_NET_OFFLINE"] == "true" and env["RUSTUP_AUTO_INSTALL"] == "0"
        assert "CMAKE_PREFIX_PATH" not in env
        assert env["CONAN_HOME"] == str(tmp_path / "conan")
        calls.append(args)
        output = None
        if args[1:3] == ("-I", "-B"):
            port = tmp_path / "overlay/fidetype"
            assert args[3:] == (SDK / "packaging/stage.py", port)
            port.mkdir(parents=True)
            (port / "conandata.yml").write_text(json.dumps({"revision": SHA, "version": "0.1.0"}))
        elif args[:2] == ("conan", "install"):
            folder = tmp_path / "conan/p/pkg"
            folder.mkdir(parents=True)
            output = json.dumps(graph(folder))
        elif args[0] == "ctest":
            if isinstance(fake.result, Exception):
                raise fake.result
            output = fake.result
        if output is not None:
            assert stdout == subprocess.PIPE
        return SimpleNamespace(stdout=output)

    fake.result = SUCCESS
    fake.calls = calls
    monkeypatch.setattr(subprocess, "run", fake)
    return fake


@pytest.mark.parametrize("manager", ["vcpkg", "conan"])
def test_fresh_install_and_consume(manager, commands, tmp_path):
    HELPER["check"](manager, SHA, tmp_path)
    stage, *install, configure, build, test = commands.calls
    if manager == "vcpkg":
        assert install == [(tmp_path / "tools/vcpkg", "install", "fidetype:x64-linux",
                            f"--overlay-ports={stage[-1].parent}", f"--x-install-root={tmp_path / 'installed'}",
                            "--no-downloads", "--binarysource=clear")]
        prefix = tmp_path / "installed/x64-linux"
        toolchain = tmp_path / "tools/scripts/buildsystems/vcpkg.cmake"
        assert "-DVCPKG_MANIFEST_MODE=OFF" in configure
        assert "-DVCPKG_TARGET_TRIPLET=x64-linux" in configure
        assert f"-DVCPKG_INSTALLED_DIR={prefix.parent}" in configure
    else:
        detect, create, resolve = install
        assert detect == ("conan", "profile", "detect", "--name", "native")
        assert create[:3] == ("conan", "create", stage[-1])
        assert resolve[:5] == ("conan", "install", tmp_path / "consumer", "-of", tmp_path / "generators")
        assert "--no-remote" in create and create[3:] == resolve[5:-2]
        assert resolve[-2:] == ("--build=never", "--format=json")
        prefix = tmp_path / "conan/p/pkg"
        toolchain = tmp_path / "generators/conan_toolchain.cmake"
    assert configure[:5] == ("cmake", "-S", tmp_path / "consumer", "-B", tmp_path / "build")
    assert f"-DFIDETYPE_EXPECTED_PREFIX={prefix}" in configure
    assert f"-DCMAKE_TOOLCHAIN_FILE={toolchain}" in configure
    assert build[:5] == ("cmake", "--build", tmp_path / "build", "--config", "Release")
    assert test[:3] == ("ctest", "--test-dir", tmp_path / "build")
    assert "--no-tests=error" in test and "^installed_c_abi$" in test


def test_wrong_revision_stops_before_install(commands, tmp_path):
    with pytest.raises(ValueError, match="revision"):
        HELPER["check"]("vcpkg", "b" * 40, tmp_path)
    assert len(commands.calls) == 1


def test_skip_is_not_proof(commands, tmp_path):
    commands.result = "Skipped"
    with pytest.raises(RuntimeError, match="ABI"):
        HELPER["check"]("conan", SHA, tmp_path)


def test_failed_ctest_keeps_diagnostics(commands, tmp_path, capsys):
    commands.result = subprocess.CalledProcessError(8, "ctest", output="library mismatch")
    with pytest.raises(subprocess.CalledProcessError):
        HELPER["check"]("vcpkg", SHA, tmp_path)
    assert "library mismatch" in capsys.readouterr().out


def test_conan_rejects_unproven_package(tmp_path):
    home = tmp_path / "conan"
    folder = home / "p"
    folder.mkdir(parents=True)
    wrong = graph(folder)
    wrong["graph"]["nodes"]["0"]["version"] = "0.1.1"
    for bad in (graph(), graph(folder, folder), graph(tmp_path), graph(home / "missing"), wrong):
        with pytest.raises(ValueError):
            HELPER["conan_prefix"](bad, home)
