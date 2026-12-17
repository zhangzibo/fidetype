"""Read local Fidetype package artifacts without extraction, builds or network access."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import tomllib
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[2]
SDK = ROOT / "sdk"
VERSION = tomllib.loads((SDK / "c/Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
LOCAL = VERSION + "-local"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def same_text(data, reference):
    require(data.decode("utf-8").replace("\r\n", "\n") == reference.read_text(encoding="utf-8"),
            f"content differs from {reference.name}")


def cmake_code(text):
    """Remove comments and mask quoted/bracket arguments without executing the package."""
    tokens = re.compile(r'#?\[(=*)\[.*?(?:\]\1\]|\Z)|#[^\n]*|"(?:\\.|[^"\\])*(?:"|\Z)', re.S)
    return tokens.sub(lambda m: " " if m[0].startswith("#") else "ARG", text)


def audit_c(prefix, manager):
    """Inspect the installed Linux x64 layout used by both local CI consumers."""
    folder, license_path = {
        "conan": ("lib/cmake/fidetype", "licenses/LICENSE"),
        "vcpkg": ("share/fidetype", "share/fidetype/copyright"),
    }[manager]
    hashes = {}

    def artifact(name):
        path = prefix / name
        require(path.resolve().is_relative_to(prefix.resolve()) and path.is_file() and path.stat().st_size,
                f"missing, empty or external C artifact {name}")
        hashes[name] = digest(path)
        return path

    for header in ("include/fidetype.h", "include/fidetype.hpp"):
        same_text(artifact(header).read_bytes(), SDK / "c" / header)
    same_text(artifact(license_path).read_bytes(), SDK / "rust/LICENSE")
    pc = artifact("lib/pkgconfig/fidetype.pc").read_text(encoding="utf-8")
    for field, expected in (("Name", "fidetype"), ("Version", VERSION)):
        require(re.findall(rf"^{field}:[ \t]*(.*)$", pc, re.M) == [expected], f"wrong pkg-config {field}")
    cfg = artifact(folder + "/fidetypeConfig.cmake").read_text(encoding="utf-8")
    statements = {line.strip() for line in cmake_code(cfg).splitlines()}
    for target in ("fidetype_c STATIC", "fidetype_c_shared SHARED"):
        require(f"add_library(fidetype::{target} IMPORTED)" in statements, f"missing CMake target {target}")
    versions = artifact(folder + "/fidetypeConfigVersion.cmake").read_text(encoding="utf-8")
    require(re.findall(r'^set\(PACKAGE_VERSION "([^"]+)"\)', versions, re.M) == [VERSION], "CMake version")
    with artifact("lib/libfidetype_c.a").open("rb") as f:
        require(f.read(8) == b"!<arch>\n", "static archive signature")
    with artifact("lib/libfidetype_c.so").open("rb") as f:
        header = f.read(20)
        require(header[:6] == b"\x7fELF\x02\x01" and header[16:] == b"\x03\x00\x3e\x00",
                "expected Linux x64 shared object")
    return hashes


def members(path):
    """Small thin archives only. Read every payload to exercise ZIP CRC checks."""
    with ZipFile(path) as archive:
        files = {}
        seen = set()
        require(sum(i.file_size for i in archive.infolist()) <= 16 * 1024**2, "unexpected package size")
        for info in archive.infolist():
            name = info.filename
            require(name == info.orig_filename and "\\" not in name and ":" not in name
                    and all(part not in ("", ".", "..") for part in name.removesuffix("/").split("/"))
                    and not stat.S_ISLNK(info.external_attr >> 16), "invalid archive entry")
            key = name.removesuffix("/").casefold()
            require(key not in seen, "duplicate archive entry")
            seen.add(key)
            if info.is_dir():
                require(info.file_size == 0 and not archive.read(info), "nonempty directory entry")
            else:
                require(info.file_size > 0, f"empty entry {name}")
                files[name] = archive.read(info)
        return files


def one(node, name):
    nodes = node.findall("{*}" + name)
    require(len(nodes) == 1, f"expected one {name}")
    return nodes[0]


def audit_maven(repo):
    base = repo / "org/fidetype/fidetype-jvm" / LOCAL
    pom = base / f"fidetype-jvm-{LOCAL}.pom"
    jar = pom.with_suffix(".jar")
    same_text(pom.read_bytes(), SDK / "kotlin/package.pom")
    project = ET.parse(pom).getroot()
    for name, value in (("groupId", "org.fidetype"), ("artifactId", "fidetype-jvm"),
                        ("version", LOCAL), ("packaging", "jar")):
        require(one(project, name).text == value, f"Maven {name}")
    files = members(jar)
    required = {"org/fidetype/" + name + ".class" for name in (
        "StreamValidator", "DecisionTracker", "StreamEvent", "TrackedDecision", "ValidatorApi", "TrackerApi")}
    require(required | {"META-INF/LICENSE", "META-INF/MANIFEST.MF"} <= files.keys(), "missing JVM payload")
    same_text(files["META-INF/LICENSE"], ROOT / "LICENSE")
    for name, data in files.items():
        if re.fullmatch(r"org/fidetype/[\w$]+\.class", name):
            require(data[:4] == b"\xca\xfe\xba\xbe" and data[6:8] == b"\x00\x34", "expected JVM 8 class")
        else:
            require(name in ("META-INF/LICENSE", "META-INF/MANIFEST.MF")
                    or re.fullmatch(r"META-INF/[\w.-]+\.kotlin_module", name), f"unexpected JAR entry {name}")
    return {p.name: digest(p) for p in (pom, jar)}


def audit_nuget(path):
    require(path.name == f"Fidetype.{LOCAL}.nupkg", "unexpected NuGet filename")
    files = members(path)
    dll = "lib/netstandard2.0/Fidetype.dll"
    required = {dll, "Fidetype.nuspec", "README.md", "_rels/.rels", "[Content_Types].xml"}
    extra = files.keys() - required
    require(required <= files.keys() and len(extra) == 1 and
            re.fullmatch(r"package/services/metadata/core-properties/[^/]+\.psmdcp", next(iter(extra))),
            "unexpected NuGet payload")
    require(files[dll].startswith(b"MZ"), "assembly signature")
    same_text(files["README.md"], SDK / "csharp/PACKAGE.md")
    root = ET.fromstring(files["Fidetype.nuspec"])
    require(root.tag.split("}")[-1] == "package", "expected nuspec package")
    metadata = one(root, "metadata")
    for name, expected in (("id", "Fidetype"), ("version", LOCAL), ("license", "Apache-2.0"),
                           ("readme", "README.md")):
        require(one(metadata, name).text == expected, f"NuGet {name}")
    require(one(metadata, "license").get("type") == "expression", "NuGet license type")
    require(not metadata.findall(".//{*}dependency"), "unexpected managed dependency")
    return {path.name: digest(path)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    checks = {"vcpkg": lambda path: audit_c(path, "vcpkg"), "conan": lambda path: audit_c(path, "conan"),
              "maven": audit_maven, "nuget": audit_nuget}
    for key in checks:
        parser.add_argument("--" + key, type=Path, help="installed prefix, Maven repository or .nupkg file")
    args = vars(parser.parse_args(argv))
    if not any(args.values()):
        parser.error("supply at least one artifact")
    results = {}
    for key, path in args.items():
        if path is not None:
            try:
                results[key] = checks[key](path)
            except (OSError, ValueError, RuntimeError, BadZipFile, ET.ParseError) as exc:
                parser.error(f"{key}: {exc}")
    print(json.dumps({"sha256": results, "unchecked": sorted(checks.keys() - results.keys())}, sort_keys=True))


if __name__ == "__main__":
    main()
