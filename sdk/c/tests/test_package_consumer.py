"""Check staged version pins and exercise an installed or freshly staged native package."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest


PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
CONSUMER = PACKAGING / "consumer"


def test_consumer_matches_staged_package(tmp_path):
    port = tmp_path / "overlay" / "fidetype"
    subprocess.run([sys.executable, "-I", "-B", PACKAGING / "stage.py", port], check=True)
    version = json.loads((port / "vcpkg.json").read_bytes())["version-semver"]
    assert version == json.loads((port / "conandata.yml").read_bytes())["version"]
    assert f"fidetype/{version}" in (CONSUMER / "conanfile.txt").read_text().splitlines()
    assert f"find_package(fidetype {version} EXACT CONFIG REQUIRED)" in (
        CONSUMER / "CMakeLists.txt").read_text().splitlines()


def build_staged_install(work, cmake, toolchain):
    """Use the exact source tree shared by both recipes, without a package manager."""
    port = work / "overlay" / "fidetype"
    subprocess.run([sys.executable, "-I", "-B", PACKAGING / "stage.py", port], check=True)
    build = work / "producer"
    prefix = work / "install"
    configure = [cmake, "-S", port / "source/sdk/c", "-B", build, "-DCMAKE_BUILD_TYPE=Release",
                 "-DFIDETYPE_INSTALL=ON", "-DFIDETYPE_CARGO_LOCKED=ON", "-DFIDETYPE_CARGO_PROFILE=release",
                 "-DCMAKE_INSTALL_LIBDIR=lib", f"-DCMAKE_INSTALL_PREFIX={prefix}"]
    if toolchain:
        configure.append("-DCMAKE_TOOLCHAIN_FILE=" + toolchain)
    env = {**os.environ, "CARGO_NET_OFFLINE": "true", "RUSTUP_AUTO_INSTALL": "0", "CARGO_BUILD_JOBS": "1"}
    subprocess.run(configure, env=env, check=True)
    subprocess.run([cmake, "--build", build, "--config", "Release", "--parallel", "1"], env=env, check=True)
    subprocess.run([cmake, "--install", build, "--config", "Release"], env=env, check=True)
    # A stale absolute reference back to the producer's install must fail.
    return prefix.rename(work / "relocated SDK")


@pytest.fixture(scope="module")
def native_package(tmp_path_factory):
    prefix = os.environ.get("FIDETYPE_TEST_PACKAGE_PREFIX")
    toolchain = os.environ.get("FIDETYPE_TEST_PACKAGE_TOOLCHAIN")
    staged = os.environ.get("FIDETYPE_TEST_STAGED_INSTALL") == "1"
    if staged and (prefix or os.environ.get("VCPKG_INSTALLED_DIR") or os.environ.get("VCPKG_TARGET_TRIPLET")):
        pytest.fail("Use a separate test invocation for a staged build and an existing package")
    if not (prefix or toolchain or staged):
        pytest.skip("supply the test package prefix or package toolchain for the native ABI check")
    cmake = shutil.which("cmake")
    if not cmake:
        pytest.fail("CMake is required for the configured package smoke test")
    if staged:
        prefix = str(build_staged_install(tmp_path_factory.mktemp("staged"), cmake, toolchain))
    build = tmp_path_factory.mktemp("consumer-build")
    configure = [cmake, "-S", CONSUMER, "-DCMAKE_BUILD_TYPE=Release",
                 "-DCMAKE_FIND_USE_PACKAGE_REGISTRY=FALSE", "-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=FALSE"]
    if prefix:
        configure.append("-DFIDETYPE_EXPECTED_PREFIX=" + prefix)
        if staged or not toolchain:
            configure.append("-DCMAKE_PREFIX_PATH=" + prefix)
    elif os.environ.get("VCPKG_INSTALLED_DIR") and os.environ.get("VCPKG_TARGET_TRIPLET"):
        triplet_prefix = Path(os.environ["VCPKG_INSTALLED_DIR"]) / os.environ["VCPKG_TARGET_TRIPLET"]
        configure.append(f"-DFIDETYPE_EXPECTED_PREFIX={triplet_prefix}")
    if toolchain:
        configure.append("-DCMAKE_TOOLCHAIN_FILE=" + toolchain)
    for name in ("VCPKG_INSTALLED_DIR", "VCPKG_TARGET_TRIPLET"):
        if os.environ.get(name):
            configure.append(f"-D{name}=" + os.environ[name])
    if os.environ.get("VCPKG_INSTALLED_DIR"):
        configure.append("-DVCPKG_MANIFEST_MODE=OFF")
    subprocess.run([*configure, "-B", build], check=True)
    return cmake, configure, build


def test_consumer_loads_expected_abi_and_refuses_wrong_version(native_package):
    cmake, _, build = native_package
    subprocess.run([cmake, "--build", build, "--config", "Release", "--parallel", "1"], check=True)
    ctest = Path(cmake).with_name("ctest" + Path(cmake).suffix)
    result = subprocess.run([ctest, "-C", "Release", "-V"], cwd=build, check=True,
                            text=True, capture_output=True)
    assert "accepted the generated two-symbol frame" in result.stdout
    program = "package_consumer.exe" if os.name == "nt" else "package_consumer"
    exe, = build.rglob(program)
    wrong = subprocess.run([exe, "0.0.0"], text=True, capture_output=True)
    assert wrong.returncode == 1
    assert "SDK version mismatch: expected 0.0.0, loaded " in wrong.stderr
    assert not wrong.stdout


@pytest.mark.parametrize("exists", [False, True], ids=["missing-prefix", "redirected-config"])
def test_rejects_ambient_install_for_another_prefix(native_package, tmp_path, exists):
    _, configure, good_build = native_package
    cache = (good_build / "CMakeCache.txt").read_text(encoding="utf-8")
    found = re.search(r"^fidetype_DIR:[^=]+=(.+)$", cache, re.MULTILINE)
    assert found, "positive control must resolve an installed config"
    requested = tmp_path / "selected"
    if exists:
        requested.mkdir()
    # Reproduce ambient discovery of a real, matching-version SDK, even though
    # the explicitly selected prefix is missing or does not contain that SDK.
    result = subprocess.run([*configure, "-B", tmp_path / "build",
                             f"-DCMAKE_PREFIX_PATH={requested}", f"-DFIDETYPE_EXPECTED_PREFIX={requested}"],
                            env={**os.environ, "fidetype_DIR": found[1]},
                            capture_output=True, text=True)
    assert result.returncode != 0
    reason = "outside expected prefix" if exists else "existing absolute directory"
    assert reason in result.stderr
