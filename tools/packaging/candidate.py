"""Assemble or verify a four-manager candidate from a trusted clean checkout."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
AUDIT = runpy.run_path(str(HERE / "audit_local.py"))
ROOT = AUDIT["ROOT"]
SDK = AUDIT["SDK"]
VERSION = AUDIT["VERSION"]
LOCAL = AUDIT["LOCAL"]
require = AUDIT["require"]
digest = AUDIT["digest"]
C = SDK / "c/packaging"
MANAGED = Path("maven/org/fidetype/fidetype-jvm") / LOCAL
NUGET = Path("nuget") / f"Fidetype.{LOCAL}.nupkg"
MANIFEST = "candidate.json"
RECIPES = {"vcpkg": ("portfile.cmake", "vcpkg.json"), "conan": ("conanfile.py", "conandata.yml")}


def checkout(revision, version):
    require(re.fullmatch("[0-9a-f]{40}", revision), "expected a full lowercase commit SHA")
    require(version == VERSION and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version), "wrong C version")
    require(ET.parse(SDK / "csharp/src/Fidetype.csproj").findtext(".//Version") == LOCAL,
            "wrong NuGet version")
    require(ET.parse(SDK / "kotlin/package.pom").findtext("{*}version") == LOCAL, "wrong Maven version")
    require(runpy.run_path(str(C / "check_local_package.py"))["VERSION"] == VERSION, "C consumer version")
    paths = ["sdk/c", "sdk/rust", "sdk/csharp", "sdk/kotlin", "LICENSE", "tools/packaging",
             ".github/workflows/sdk-candidates.yml"]
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip() == revision,
            "checkout differs from approved revision")
    require(not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all", "--", *paths],
                                        cwd=ROOT), "package inputs must be clean")


def recipe_name(manager):
    return Path(f"fidetype-{manager}-{VERSION}.zip")


def recipe(port, manager, revision):
    meta = json.loads((port / "conandata.yml").read_bytes())
    require(meta["revision"] == revision and meta["version"] == VERSION, "recipe identity")
    vcpkg = json.loads((port / "vcpkg.json").read_bytes())
    require(vcpkg["name"] == "fidetype" and vcpkg["version-semver"] == VERSION, "port identity")
    # Only stage.py's source allowlist and the selected manager's two files.
    names = list(RECIPES[manager]) + ["source/" + name for name in meta["files"]]
    require(len(set(names)) == len(names), "duplicate recipe input")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as bundle:
        for name in sorted(names):
            p = port / name
            require(re.fullmatch(r"[a-zA-Z0-9_./-]+", name) and ".." not in name.split("/")
                    and not p.is_symlink() and p.resolve().is_relative_to(port.resolve()) and p.is_file(),
                    "unsafe recipe path")
            content = p.read_bytes()
            if not name.startswith("source/"):
                content = content.replace(b"\r\n", b"\n")
            item = ZipInfo("fidetype/" + name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            bundle.writestr(item, content)
    return buf.getvalue()


def expected_recipes(revision):
    with TemporaryDirectory() as tmp:
        port = Path(tmp) / "fidetype"
        require(runpy.run_path(str(C / "stage.py"))["stage"](port) == revision, "revision changed")
        return {recipe_name(m): recipe(port, m, revision) for m in RECIPES}


def inventory(folder, revision, expected):
    files = {*expected, NUGET, *(MANAGED / f"fidetype-jvm-{LOCAL}.{ext}" for ext in ("jar", "pom"))}
    entries = list(folder.rglob("*"))
    require(folder.is_dir() and not folder.is_symlink() and all(
        not p.is_symlink() and (p.is_file() or p.is_dir()) for p in entries), "unexpected file type")
    actual = {p.relative_to(folder) for p in entries if p.is_file()}
    require(actual - {Path(MANIFEST)} == files, "missing or extra package payload")
    for path, data in expected.items():
        require((folder / path).read_bytes() == data, "recipe differs from checkout")
    AUDIT["audit_maven"](folder / "maven")
    AUDIT["audit_nuget"](folder / NUGET)
    return {"schema": "fidetype.sdk-candidate/1", "revision": revision,
            "versions": {"conan": VERSION, "vcpkg": VERSION, "maven": LOCAL, "nuget": LOCAL},
            "sha256": {p.as_posix(): digest(folder / p) for p in sorted(files)}}


def check(folder, revision, sha256):
    require(re.fullmatch("[0-9a-f]{64}", sha256), "expected lowercase manifest SHA-256")
    manifest = folder / MANIFEST
    require(not manifest.is_symlink() and digest(manifest) == sha256, "bad manifest digest")
    require(json.loads(manifest.read_bytes()) == inventory(folder, revision, expected_recipes(revision)),
            "manifest mismatch")


def assemble(work, revision, output):
    require(not output.resolve().is_relative_to(ROOT) and not output.exists(), "use a new external folder")
    expected = expected_recipes(revision)
    checker = runpy.run_path(str(C / "check_local_package.py"))["check"]
    for manager in RECIPES:
        target = work / manager
        target.mkdir()
        checker(manager, revision, target)
        require(recipe(target / "overlay/fidetype", manager, revision) == expected[recipe_name(manager)],
                "tested recipe differs from checkout")

    dotnet = shutil.which("dotnet")
    require(dotnet, "missing dotnet SDK")
    target = work / "nuget"
    target.mkdir()
    runpy.run_path(str(SDK / "csharp/package-test/check.py"))["check"](
        dotnet, target, work / "native/release/libfidetype_c.so", work / "dependencies")
    package = target / "feed" / NUGET.name
    tested_package = AUDIT["audit_nuget"](package)

    sdk = SDK / "kotlin"
    deps = work / "deps"
    compiler = work / "kotlinc/bin/kotlinc"
    repo = Path(subprocess.check_output(
        [sys.executable, "-I", "-B", sdk / "package_jvm.py", "--kotlinc", compiler,
         "--stdlib", deps / "kotlin-stdlib-2.1.20.jar", "--jna", deps / "jna-5.17.0.jar"],
        cwd=work, text=True).strip())
    require(repo.is_dir() and repo.resolve().is_relative_to(work), "unexpected Maven repository")
    before = AUDIT["audit_maven"](repo)
    consumer = work / "consumer"
    shutil.copytree(sdk / "package-test", consumer)
    subprocess.run([work / "gradle-9.0.0/bin/gradle", "--offline", "--no-daemon", "--max-workers=1",
                    "-g", work / "gradle-home", "-p", consumer, f"-PsdkRepo={repo}",
                    f"-PdependencyDir={deps}", f"-PnativeDir={work / 'native/release'}", "run"], cwd=work, check=True)

    output.mkdir()
    for path, data in expected.items():
        (output / path).write_bytes(data)
    (output / NUGET).parent.mkdir()
    shutil.copyfile(package, output / NUGET)
    require(digest(output / NUGET) == tested_package[package.name], "NuGet payload changed")
    (output / MANAGED).mkdir(parents=True)
    for name, sha in before.items():
        dest = output / MANAGED / name
        shutil.copyfile(repo / MANAGED.relative_to("maven") / name, dest)
        require(digest(dest) == sha, "Maven payload changed during consumer test")
    manifest = output / MANIFEST
    manifest.write_bytes((json.dumps(inventory(output, revision, expected), indent=2, sort_keys=True) + "\n").encode())
    return digest(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "build", "verify"))
    parser.add_argument("revision")
    parser.add_argument("version")
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    checkout(args.revision, args.version)
    if args.mode == "preflight":
        return
    require(args.folder is not None, "missing candidate folder")
    if args.mode == "build":
        work = Path(os.environ["TMPDIR"]).resolve()
        require(not work.is_relative_to(ROOT), "use external scratch")
        sha = assemble(work, args.revision, args.folder)
    else:
        sha = args.sha256 or ""
    check(args.folder, args.revision, sha)
    print(f"Verified {args.revision} candidate.json SHA-256 {sha}")


if __name__ == "__main__":
    main()
