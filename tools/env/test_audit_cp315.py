"""Generated wheel metadata only. No downloads or installs."""

import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest


MODULE = runpy.run_path(str(Path(__file__).with_name("audit_cp315.py")))


def wheel(tags, **metadata):
    return {"filename": f"h5py-3.16.0-{tags}.whl", "packagetype": "bdist_wheel", **metadata}


@pytest.mark.parametrize("tags", [
    "cp315-cp315-manylinux_2_28_x86_64",
    "cp315-cp315-manylinux_2_40_x86_64.manylinux_2_39_x86_64",
    "cp312-abi3-manylinux2014_x86_64",
    "cp315-cp315-linux_x86_64",
    "py2.py3-none-any",
])
def test_compatible(tags):
    item = wheel(tags)
    assert MODULE["audit"]("3.16.0", [item])["candidates"] == [item["filename"]]


@pytest.mark.parametrize("tags", [
    "cp315-cp315t-manylinux_2_28_x86_64",
    "cp315-abi3t-manylinux_2_28_x86_64",
    "cp315-cp314-manylinux_2_28_x86_64",
    "cp314-cp314-manylinux_2_28_x86_64",
    "cp316-abi3-manylinux_2_28_x86_64",
    "cp315-cp315-manylinux_2_40_x86_64",
    "cp315-cp315-manylinux_2_28_aarch64",
    "cp315-cp315-musllinux_1_2_x86_64",
    "cp315-cp315-win_amd64",
    "cp315-cp315-macosx_11_0_x86_64",
])
def test_incompatible(tags):
    assert MODULE["audit"]("3.16.0", [wheel(tags)])["candidates"] == []


def test_release_filters():
    tags = "cp315-cp315-manylinux_2_28_x86_64"
    files = [wheel(tags, yanked=True), wheel(tags, requires_python="<3.15"), {"packagetype": "sdist"}]
    assert MODULE["audit"]("3.16.0", files) == {
        "files": 3, "wheels": 2, "cp315_interpreter": 2, "candidates": []}


def test_cli(monkeypatch, capsys):
    main = MODULE["main"]
    lock = ('[[package]]\nname="h5py"\nversion="3.16.0"\n'
            'wheels=[{url="https://example.invalid/h5py-3.16.0-cp315-cp315t-linux_x86_64.whl"}]')
    monkeypatch.setitem(main.__globals__, "LOCK", SimpleNamespace(read_text=lambda encoding: lock))
    assert main([]) == 1
    assert json.loads(capsys.readouterr().out)["cp315_interpreter"] == 1
    data = {"info": {"name": "h5py", "version": "3.16.0"},
            "urls": [wheel("cp315-cp315-manylinux_2_40_x86_64")]}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
    assert main(["--pypi-json", "--glibc-minor", "40"]) == 0
    data["info"]["version"] = "3.17.0"
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
    with pytest.raises(SystemExit) as exc:
        main(["--pypi-json"])
    assert exc.value.code == 2
