"""Generated package layouts only. The binary prefixes are deliberately inert."""

import json
from pathlib import Path
import runpy
from zipfile import ZipFile

import pytest


audit = runpy.run_path(str(Path(__file__).with_name("audit_local.py")))
SDK = audit["SDK"]
VERSION = audit["VERSION"]
LOCAL = audit["LOCAL"]


def make_c(prefix, manager):
    folder, license_name = (("share/fidetype", "share/fidetype/copyright") if manager == "vcpkg"
                            else ("lib/cmake/fidetype", "licenses/LICENSE"))
    entries = {
        license_name: (SDK / "rust/LICENSE").read_bytes(),
        "lib/libfidetype_c.a": b"!<arch>\n",
        "lib/libfidetype_c.so": b"\x7fELF\x02\x01" + bytes(10) + b"\x03\x00\x3e\x00",
        "lib/pkgconfig/fidetype.pc": f"Name: fidetype\nVersion: {VERSION}\n".encode(),
        folder + "/fidetypeConfigVersion.cmake": f'set(PACKAGE_VERSION "{VERSION}")'.encode(),
        folder + "/fidetypeConfig.cmake": (SDK / "c/cmake/fidetypeConfig.cmake.in").read_bytes(),
    }
    for name in ("include/fidetype.h", "include/fidetype.hpp"):
        entries[name] = (SDK / "c" / name).read_bytes()
    for name, data in entries.items():
        path = prefix / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)


def archive(path, entries):
    with ZipFile(path, "w") as out:
        for name, content in entries.items():
            out.writestr(name, content)


def make_maven(repo):
    dest = repo / "org/fidetype/fidetype-jvm" / LOCAL
    dest.mkdir(parents=True)
    pom = dest / f"fidetype-jvm-{LOCAL}.pom"
    pom.write_bytes((SDK / "kotlin/package.pom").read_bytes())
    classes = ("StreamValidator", "DecisionTracker", "TrackerApi", "ValidatorApi", "TrackedDecision",
               "StreamEvent", "DecisionTracker$Companion")
    files = {f"org/fidetype/{name}.class": bytes.fromhex("cafebabe00000034") for name in classes}
    files.update({"META-INF/LICENSE": (SDK.parent / "LICENSE").read_bytes(),
                  "META-INF/MANIFEST.MF": b"Manifest-Version: 1.0\n", "META-INF/main.kotlin_module": b"module"})
    jar = pom.with_suffix(".jar")
    archive(jar, files)
    return jar, files


def make_nuget(path):
    files = {
        "lib/netstandard2.0/Fidetype.dll": b"MZ",
        "Fidetype.nuspec": f"""<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">
          <metadata><id>Fidetype</id><version>{LOCAL}</version><readme>README.md</readme>
          <license type="expression">Apache-2.0</license></metadata></package>""",
        "README.md": (SDK / "csharp/PACKAGE.md").read_bytes(),
        "_rels/.rels": b"<Relationships/>", "[Content_Types].xml": b"<Types/>",
        "package/services/metadata/core-properties/example.psmdcp": b"<coreProperties/>",
    }
    archive(path, files)
    return files


def test_combined_cli(tmp_path, capsys):
    args = []
    for key in ("vcpkg", "conan"):
        prefix = tmp_path / f"{key} prefix"
        make_c(prefix, key)
        args.extend(["--" + key, str(prefix)])
    make_maven(tmp_path)
    package = tmp_path / f"Fidetype.{LOCAL}.nupkg"
    make_nuget(package)
    audit["main"](args + ["--maven", str(tmp_path), "--nuget", str(package)])
    result = json.loads(capsys.readouterr().out)
    assert result["unchecked"] == []
    assert {k: len(v) for k, v in result["sha256"].items()} == {"conan": 8, "vcpkg": 8, "maven": 2, "nuget": 1}
    assert all(len(h) == 64 for group in result["sha256"].values() for h in group.values())
    audit["main"](["--nuget", str(package)])
    assert json.loads(capsys.readouterr().out)["unchecked"] == ["conan", "maven", "vcpkg"]
    with pytest.raises(SystemExit):
        audit["main"]([])
    with pytest.raises(SystemExit):
        audit["main"](["--nuget", str(package), "--maven", str(tmp_path / "missing")])


@pytest.mark.parametrize("name", ["lib/libfidetype_c.so", "include/fidetype.hpp", "lib/pkgconfig/fidetype.pc",
                                  "share/fidetype/fidetypeConfigVersion.cmake", "share/fidetype/fidetypeConfig.cmake"])
def test_bad_installed_artifact(tmp_path, name):
    make_c(tmp_path, "vcpkg")
    (tmp_path / name).write_bytes(b"stale")
    with pytest.raises(ValueError):
        audit["audit_c"](tmp_path, "vcpkg")


@pytest.mark.parametrize("wrapper", ["  # {}\n", "#[=[\n{}\n]=]\n", 'message("\n{}\n")\n', "set(x [[\n{}\n]])\n"])
def test_inactive_target_text(tmp_path, wrapper):
    make_c(tmp_path, "conan")
    config = tmp_path / "lib/cmake/fidetype/fidetypeConfig.cmake"
    declarations = ["add_library(fidetype::fidetype_c STATIC IMPORTED)",
                    "add_library(fidetype::fidetype_c_shared SHARED IMPORTED)"]
    config.write_text("".join(wrapper.format(line) for line in declarations), encoding="utf-8")
    with pytest.raises(ValueError, match="missing CMake target"):
        audit["audit_c"](tmp_path, "conan")
    config.write_text("".join("  " + line + " # active\n" for line in declarations), encoding="utf-8")
    audit["audit_c"](tmp_path, "conan")


@pytest.mark.parametrize("kind", ["maven", "nuget"])
def test_directory_payload(tmp_path, kind):
    if kind == "maven":
        path, files = make_maven(tmp_path)
        arg = tmp_path
    else:
        path = arg = tmp_path / f"Fidetype.{LOCAL}.nupkg"
        files = make_nuget(path)
    check = audit["audit_" + kind]
    archive(path, {**files, "extra/": b""})
    check(arg)
    archive(path, {**files, "extra/": b"unexpected payload"})
    with pytest.raises(ValueError, match="nonempty directory entry"):
        check(arg)


@pytest.mark.parametrize("change", ["license", "missing", "shadow", "native", "path", "version", "bytecode"])
def test_bad_jvm_package(tmp_path, change):
    jar, files = make_maven(tmp_path)
    if change == "missing":
        del files["org/fidetype/TrackerApi.class"]
    elif change == "version":
        pom = jar.with_suffix(".pom")
        pom.write_bytes(pom.read_bytes().replace(LOCAL.encode(), b"9.9.9"))
    else:
        key = {"license": "META-INF/LICENSE", "shadow": "meta-inf/license", "native": "fidetype_c.dll",
               "path": "../bad", "bytecode": "org/fidetype/TrackedDecision.class"}[change]
        files[key] = b"unexpected"
    archive(jar, files)
    with pytest.raises(ValueError):
        audit["audit_maven"](tmp_path)


@pytest.mark.parametrize("change", ["id", "license", "version", "duplicate", "extra", "dependency", "readme"])
def test_bad_managed_package(tmp_path, change):
    path = tmp_path / f"Fidetype.{LOCAL}.nupkg"
    files = make_nuget(path)
    if change == "extra":
        files["runtimes/win-x64/native/fidetype_c.dll"] = b"MZ"
    elif change == "readme":
        files["README.md"] = b"stale"
    else:
        before, after = {"id": ("<id>Fidetype", "<id>Other"), "license": ("Apache-2.0", "MIT"),
                         "version": (LOCAL, "0.0.0"), "duplicate": ("</id>", "</id><id>Other</id>"),
                         "dependency": ("</metadata>", "<dependencies><dependency/></dependencies></metadata>")}[change]
        files["Fidetype.nuspec"] = files["Fidetype.nuspec"].replace(before, after)
    archive(path, files)
    with pytest.raises(ValueError):
        audit["audit_nuget"](path)
