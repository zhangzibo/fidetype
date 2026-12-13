"""Exercise desktop component assembly with generated wheels and notice files."""
import hashlib
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile

import pytest


ROOT = Path(__file__).resolve().parents[3]
COMPONENT = runpy.run_path(str(ROOT / "tools/installer/lsl_component.py"))


@pytest.mark.parametrize(("target", "suffix"), [
    ("windows", "win_amd64"), ("mac-arm64", "macosx_11_0_universal2"),
    ("linux-x64", "manylinux_2_35_x86_64"),
])
def test_assemble_offline(tmp_path, monkeypatch, target, suffix):
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    dep, = [p for p in lock["package"] if p["name"] == "pylsl"]
    wheel, = [w for w in dep["wheels"] if w["url"].endswith("-" + suffix + ".whl")]
    cached = tmp_path / wheel["url"].rsplit("/", 1)[1]
    with ZipFile(cached, "w") as archive:
        archive.writestr("pylsl/lib/example.txt", "fixture")
        archive.writestr("pylsl-1.18.6.dist-info/METADATA", "fixture")
    wheel["hash"] = "sha256:" + hashlib.sha256(cached.read_bytes()).hexdigest()
    notices = COMPONENT["NOTICES"]
    for name, (url, _) in list(notices.items()):
        data = name.encode()
        digest = hashlib.sha256(data).hexdigest()
        monkeypatch.setitem(notices, name, (url, digest))
        (tmp_path / f"{name}-{digest}.txt").write_bytes(data)
    dest = tmp_path / "component"
    stage = COMPONENT["stage"]
    stage(target, lock, tmp_path, dest)
    assert (dest / "pylsl/lib/example.txt").read_text() == "fixture"
    copied = dest / "pylsl-1.18.6.dist-info/licenses"
    assert {p.stem: p.read_text() for p in copied.iterdir()} == {name: name for name in notices}
    cached.write_text("changed cached wheel")
    with pytest.raises(ValueError, match="cache checksum mismatch"):
        stage(target, lock, tmp_path, tmp_path / "second")
