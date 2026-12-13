"""Lightweight local package checks. No dependency downloads or Rust compilation."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
STAGE = runpy.run_path(str(PACKAGING / "stage.py"))


@pytest.fixture(scope="module")
def port(tmp_path_factory):
    dest = tmp_path_factory.mktemp("local-overlay") / "fidetype"
    subprocess.run([sys.executable, "-I", "-B", PACKAGING / "stage.py", dest], check=True)
    return dest


def test_package_inputs_and_identity(port):
    manifest = json.loads((port / "vcpkg.json").read_bytes())
    data = json.loads((port / "conandata.yml").read_bytes())
    cargo = STAGE["tomllib"].loads((port / "source/sdk/c/Cargo.toml").read_text())
    assert manifest["version-semver"] == data["version"] == cargo["package"]["version"]
    assert manifest["name"] == port.name
    source = port / "source"
    paths = {file.relative_to(source).as_posix() for file in source.rglob("*") if file.is_file()}
    assert paths == set(data["files"])
    assert STAGE["INPUTS"] <= paths
    assert all(path.startswith("sdk/rust/src/") and path.endswith(".rs")
               for path in paths - STAGE["INPUTS"])
    assert (source / "sdk/c/Cargo.lock").read_bytes() == STAGE["git"](
        "show", data["revision"] + ":sdk/c/Cargo.lock")
    with pytest.raises(ValueError, match="new directory"):
        STAGE["stage"](port)
    with pytest.raises(ValueError, match="outside the checkout"):
        STAGE["stage"](PACKAGING / "preview")


def test_locked_cargo_metadata(port):
    cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo.exe"
    if not Path(cargo).is_file():
        pytest.skip("Cargo unavailable")
    crate = port / "source/sdk/c"
    result = subprocess.check_output([cargo, "metadata", "--no-deps", "--offline", "--locked",
                                      "--format-version", "1"], cwd=crate,
                                     env={**os.environ, "RUSTUP_AUTO_INSTALL": "0"})
    package, = json.loads(result)["packages"]
    dep, = package["dependencies"]
    assert Path(dep["path"]).resolve() == crate.parent / "rust"
    assert {"cdylib", "staticlib"} <= set(package["targets"][0]["crate_types"])


def test_conan_export_and_cmake_contract(port, tmp_path):
    # Exercise the recipe hooks with tool fixtures on hosts without the managers.
    calls = []

    class CMake:
        def __init__(self, recipe):
            self.variables = {}

        def generate(self):
            calls.append(self.variables)

        def configure(self, **kwargs):
            calls.append(kwargs)

        def build(self):
            calls.append("build")

        def install(self):
            calls.append("install")

    class Environment(dict):
        define = dict.__setitem__

        def vars(self, recipe):
            return self

        def apply(self):
            assert self == {"CARGO_NET_OFFLINE": "true", "RUSTUP_AUTO_INSTALL": "0"}
            return patch.dict(os.environ, self)

    modules = {"conan": SimpleNamespace(ConanFile=object),
               "conan.errors": SimpleNamespace(ConanInvalidConfiguration=ValueError),
               "conan.tools.build": SimpleNamespace(cross_building=lambda _: False),
               "conan.tools.cmake": SimpleNamespace(CMake=CMake, CMakeToolchain=CMake, cmake_layout=None),
               "conan.tools.env": SimpleNamespace(Environment=Environment)}
    with patch.dict(sys.modules, modules):
        recipe = runpy.run_path(str(port / "conanfile.py"))["Fidetype"]()
    recipe.recipe_folder = port
    recipe.export_sources_folder = tmp_path / "export"
    recipe.source_folder = recipe.export_sources_folder
    recipe.package_folder = tmp_path / "package"
    recipe.conan_data = json.loads((port / "conandata.yml").read_bytes())
    recipe.set_version()
    recipe.export_sources()
    exported = recipe.source_folder / "source"
    files = [p.relative_to(exported).as_posix() for p in exported.rglob("*") if p.is_file()]
    assert sorted(files) == recipe.conan_data["files"]
    recipe.settings = SimpleNamespace(os="Linux", arch="armv8", compiler="gcc", build_type="Release")
    recipe.validate()
    recipe.generate()
    recipe.build()
    recipe.package()
    assert calls[0]["FIDETYPE_RUST_TARGET"] == "aarch64-unknown-linux-gnu"
    assert calls[0]["FIDETYPE_INSTALL"] and calls[0]["FIDETYPE_CARGO_LOCKED"]
    assert calls[1:] == [{"build_script_folder": "source/sdk/c"}, "build", "install"]
    assert (recipe.package_folder / "licenses/LICENSE").read_bytes() == (exported / "sdk/rust/LICENSE").read_bytes()
    recipe.settings.build_type = "Debug"
    with pytest.raises(ValueError, match="Release"):
        recipe.validate()


@pytest.mark.skipif(not shutil.which("conan"), reason="Conan 2 unavailable")
def test_local_conan_export(port, tmp_path):
    env = {**os.environ, "CONAN_HOME": str(tmp_path / "conan-home")}
    version = json.loads((port / "vcpkg.json").read_bytes())["version-semver"]
    subprocess.run(["conan", "export", str(port)], env=env, check=True)
    source_cache = subprocess.check_output(["conan", "cache", "path", f"fidetype/{version}",
                                            "--folder=export_source"], env=env, text=True)
    cached = Path(source_cache.strip()) / "source/sdk/c"
    assert (cached / "Cargo.lock").read_bytes() == (port / "source/sdk/c/Cargo.lock").read_bytes()


@pytest.mark.skipif(not shutil.which("cmake"), reason="CMake unavailable")
def test_portfile_configures_native_install(port, tmp_path):
    script = tmp_path / "exercise.cmake"
    script.write_text("""cmake_minimum_required(VERSION 3.16)
set(PORT fidetype)
set(VCPKG_TARGET_ARCHITECTURE x64)
set(VCPKG_TARGET_IS_LINUX ON)
function(vcpkg_cmake_configure)
  if(NOT "-DFIDETYPE_RUST_TARGET=x86_64-unknown-linux-gnu" IN_LIST ARGV OR
     NOT EXISTS "${ARGV1}/Cargo.toml" OR NOT "$ENV{CARGO_NET_OFFLINE}" STREQUAL "true")
    message(FATAL_ERROR "unexpected native build inputs")
  endif()
endfunction()
function(vcpkg_cmake_install)
endfunction()
function(vcpkg_cmake_config_fixup)
  if(NOT ARGV1 STREQUAL "lib/cmake/fidetype")
    message(FATAL_ERROR "wrong config path")
  endif()
endfunction()
function(vcpkg_fixup_pkgconfig)
endfunction()
include("${CURRENT_PORT_DIR}/portfile.cmake")
""", encoding="utf-8")
    subprocess.run(["cmake", f"-DCURRENT_PORT_DIR={port}", f"-DCURRENT_PACKAGES_DIR={tmp_path}",
                    "-P", script], check=True)
    assert (tmp_path / "share/fidetype/copyright").is_file()
