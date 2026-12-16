"""Build one local recipe and consume its Release binary on native x64 Linux."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
VERSION = "0.1.0"
TRIPLET = "x64-linux"


def conan_prefix(graph, home):
    packages = [
        node for node in graph["graph"]["nodes"].values()
        if node.get("name") == "fidetype" and node.get("context") == "host"
    ]
    if len(packages) != 1 or packages[0].get("version") != VERSION:
        raise ValueError(f"Expected one host package fidetype/{VERSION}")
    folder = Path(packages[0].get("package_folder") or "")
    if not folder.is_absolute() or not folder.is_dir() or home.resolve() not in folder.resolve().parents:
        raise ValueError("Expected an installed binary inside the fresh Conan home")
    return folder.resolve()


def check(manager, revision, work):
    env = dict(os.environ, CARGO_NET_OFFLINE="true", RUSTUP_AUTO_INSTALL="0",
               CONAN_HOME=str(work / "conan"), VCPKG_BINARY_SOURCES="clear")
    for key in ("CMAKE_PREFIX_PATH", "fidetype_DIR", "fidetype_ROOT", "CMAKE_TOOLCHAIN_FILE"):
        env.pop(key, None)

    def run(*args, capture=False):
        return subprocess.run(args, cwd=work, env=env, check=True, text=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    port = work / "overlay" / "fidetype"
    run(sys.executable, "-I", "-B", HERE / "stage.py", port)
    metadata = json.loads((port / "conandata.yml").read_text(encoding="utf-8"))
    if metadata["revision"] != revision or metadata["version"] != VERSION:
        raise ValueError("Staged revision or version differs from the requested package")

    consumer = work / "consumer"
    shutil.copytree(HERE / "consumer", consumer)
    options = []
    if manager == "vcpkg":
        root = Path(env["VCPKG_ROOT"])
        installed = work / "installed"
        run(root / "vcpkg", "install", f"fidetype:{TRIPLET}", f"--overlay-ports={port.parent}",
            f"--x-install-root={installed}", "--no-downloads", "--binarysource=clear")
        prefix = installed / TRIPLET
        toolchain = root / "scripts/buildsystems/vcpkg.cmake"
        options = [f"-DVCPKG_INSTALLED_DIR={installed}", f"-DVCPKG_TARGET_TRIPLET={TRIPLET}",
                   "-DVCPKG_MANIFEST_MODE=OFF"]
    elif manager == "conan":
        generators = work / "generators"
        profile = ["-pr:b", "native", "-pr:h", "native", "-s:h", "build_type=Release", "--no-remote"]
        run("conan", "profile", "detect", "--name", "native")
        run("conan", "create", port, *profile)
        graph = run("conan", "install", consumer, "-of", generators, *profile,
                    "--build=never", "--format=json", capture=True)
        prefix = conan_prefix(json.loads(graph), work / "conan")
        toolchain = generators / "conan_toolchain.cmake"
    else:
        raise ValueError(manager)

    build = work / "build"
    run("cmake", "-S", consumer, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF", "-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF",
        f"-DCMAKE_TOOLCHAIN_FILE={toolchain}", f"-DFIDETYPE_EXPECTED_PREFIX={prefix}", *options)
    run("cmake", "--build", build, "--config", "Release", "--parallel", "1")
    try:
        output = run("ctest", "--test-dir", build, "-C", "Release", "-R", "^installed_c_abi$",
                     "--no-tests=error", "-V", capture=True)
    except subprocess.CalledProcessError as exc:
        print(exc.stdout)
        raise
    print(output)
    if f"Fidetype {VERSION} accepted the generated two-symbol frame" not in output:
        raise RuntimeError("Missing installed ABI confirmation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manager", choices=("vcpkg", "conan"))
    parser.add_argument("revision")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        check(args.manager, args.revision, Path(tmp))
