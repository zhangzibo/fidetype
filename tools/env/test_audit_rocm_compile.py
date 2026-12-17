"""Generated Windows layouts only. Target code must never run."""

import json
from pathlib import Path
import runpy
import zipfile

import pytest


AUDIT = runpy.run_path(str(Path(__file__).with_name("audit_rocm_compile.py")))


def put(site, files):
    for relative, data in files.items():
        path = site / relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data, encoding="utf-8")


@pytest.fixture
def site(tmp_path):
    (tmp_path / "pyvenv.cfg").write_text("version_info = 3.12\ninclude-system-site-packages = false\n")
    directory = tmp_path / "Lib" / "site-packages"
    put(directory, {key: "raise AssertionError" for key in AUDIT["MARKERS"]})
    put(directory, {"torch/lib/aotriton_v2.dll": "fixture", "torch/__init__.py": "raise AssertionError",
                    "torch.dist-info/WHEEL": "Tag: cp312-cp312-win_amd64\n"})
    for dist, version in AUDIT["PINS"].items():
        put(directory, {f"{dist}.dist-info/METADATA": f"Name: {dist}\nVersion: {version}\n"})
    return directory


def candidate(name="triton-windows", tag="cp312-cp312-win_amd64", suffix=".pyd"):
    paths = [*AUDIT["TRITON"], "triton/_C/libtriton" + suffix]
    info = f"{name}.dist-info"
    return {**dict.fromkeys(paths, "raise AssertionError"),
            f"{info}/METADATA": f"Name: {name}\nVersion: 3.5.1.post24\n",
            f"{info}/WHEEL": f"Tag: {tag}\n",
            f"{info}/RECORD": "".join(f"{item},,\n" for item in paths)}


def test_archive_never_counts_as_installed(tmp_path, site, capsys):
    wheel = tmp_path / "fixture.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for key, value in candidate().items():
            archive.writestr(key, value)
    assert AUDIT["main"]([str(tmp_path), "--wheel", str(wheel)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["wheel_only"]["candidate"] and report["aotriton"]
    assert not report["providers"] and not report["triton_directory"]
    assert not (site / "triton").exists()


@pytest.mark.parametrize("suffix", [".pyd", ".cp312-win_amd64.pyd"])
def test_empty_native_extension_in_install_and_wheel(tmp_path, site, suffix):
    files = candidate(suffix=suffix)
    files["triton/_C/libtriton" + suffix] = ""
    put(site, files)
    wheel = tmp_path / "empty-extension.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    installed = AUDIT["audit"](tmp_path)
    assert installed["status"] == "incomplete"
    for report in (installed["providers"][0], AUDIT["inspect_wheel"](wheel)):
        assert not report["candidate"]
        assert len(report["missing"]) == 1 and "libtriton" in report["missing"][0]


def test_static_only(tmp_path, site, capsys):
    put(site, candidate())
    assert AUDIT["main"]([str(tmp_path)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "static_candidate" and report["runtime"] == "untested"
    put(site, candidate("triton"))
    assert AUDIT["audit"](tmp_path)["issues"]


@pytest.mark.parametrize("missing", [
    "triton/backends/amd/compiler.py", "triton/backends/amd/driver.py", "triton/_C/libtriton.pyd",
    "triton-windows.dist-info/RECORD", "_rocm_sdk_core/lib/llvm/amdgcn/bitcode/oclc_isa_version_1101.bc",
])
def test_partial_layout(tmp_path, site, missing):
    put(site, candidate())
    (site / missing).unlink()
    assert AUDIT["audit"](tmp_path)["status"] == "incomplete"


def test_wrong_abi_and_pin(tmp_path, site):
    put(site, candidate(tag="cp313-cp313-win_amd64"))
    assert not AUDIT["audit"](tmp_path)["providers"][0]["candidate"]
    put(site, candidate())
    put(site, {"torch.dist-info/METADATA": "Name: torch\nVersion: 2.9.1+cpu\n"})
    assert AUDIT["audit"](tmp_path)["issues"]


def test_missing_environment(tmp_path):
    with pytest.raises(SystemExit) as exc:
        AUDIT["main"]([str(tmp_path)])
    assert exc.value.code == 2
