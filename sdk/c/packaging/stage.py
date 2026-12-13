"""Stage a local vcpkg overlay port and Conan recipe from committed SDK sources."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import tomllib


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INPUTS = {
    "sdk/c/Cargo.toml", "sdk/c/Cargo.lock", "sdk/c/CMakeLists.txt", "sdk/c/README.md",
    "sdk/c/build.rs", "sdk/c/fidetype.pc.in", "sdk/c/src/lib.rs",
    "sdk/c/include/fidetype.h", "sdk/c/include/fidetype.hpp",
    "sdk/c/cmake/fidetypeConfig.cmake.in", "sdk/rust/Cargo.toml",
    "sdk/rust/LICENSE", "sdk/rust/README.md", "sdk/rust/examples/validate_replay.rs",
    "sdk/rust/examples/trust_core_bench.rs",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def stage(destination):
    destination = destination.resolve()
    if destination.is_relative_to(ROOT) or destination.exists():
        raise ValueError("choose a new directory outside the checkout")
    revision = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    blobs = {}
    for entry in git("ls-tree", "-rz", revision, "--", "sdk/c", "sdk/rust").split(b"\0"):
        if not entry:
            continue
        meta, raw_path = entry.split(b"\t", 1)
        path = raw_path.decode("utf-8")
        if path in INPUTS or (path.startswith("sdk/rust/src/") and path.endswith(".rs")):
            mode, kind, oid = meta.decode().split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError(f"expected ordinary source file: {path}")
            blobs[path] = oid
    missing = (INPUTS | {"sdk/rust/src/lib.rs"}) - blobs.keys()
    if missing:
        raise ValueError(f"missing package inputs: {sorted(missing)}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        port = Path(tmp) / "fidetype"
        for path, oid in blobs.items():
            target = port / "source" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git("cat-file", "blob", oid))
        manifest = tomllib.loads((port / "source/sdk/c/Cargo.toml").read_text(encoding="utf-8"))
        version = manifest["package"]["version"]
        for name in ("portfile.cmake", "conanfile.py"):
            shutil.copyfile(HERE / name, port / name)
        metadata = {
            "name": "fidetype", "version-semver": version, "description": "Fidetype C ABI",
            "license": "Apache-2.0",
            "supports": "(x64 | arm64) & (linux | osx | (windows & !uwp & !mingw & !static & !staticcrt))",
            "dependencies": [{"name": "vcpkg-cmake", "host": True},
                             {"name": "vcpkg-cmake-config", "host": True}],
        }
        for name, data in (("vcpkg.json", metadata),
                           ("conandata.yml", {"version": version, "revision": revision,
                                              "files": sorted(blobs)})):
            (port / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        port.rename(destination)
    return revision


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new local port directory named fidetype")
    args = parser.parse_args()
    print(stage(args.destination))
