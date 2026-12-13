"""Exercise the private installer probe with a generated SDK model and demo guard."""

import hashlib
import json
from pathlib import Path
import runpy
import shutil

import pytest

from fidetype import pretrained, trust
from fidetype.live.model import builtin_dir
from fidetype.pretrained import manifest as registry


probe = runpy.run_path(str(Path(__file__).with_name("installed_kt_model.py")))


@pytest.fixture
def generated_install(tmp_path, monkeypatch):
    name = probe["MODEL"]
    app = tmp_path / "app"
    folder = app / "models" / name
    manifest_path = pretrained.make_toy_manifest(folder, runtime="key-lda", name=name, seed=3)
    doc = json.loads(manifest_path.read_bytes())
    guard = folder / probe["NAMES"]["guard"]
    shutil.copyfile(builtin_dir() / "synthetic-keys.guard.json", guard)
    data = guard.read_bytes()
    doc["files"].append({"role": "guard", "name": guard.name, "size": len(data),
                         "sha256": hashlib.sha256(data).hexdigest(), "url": None})
    doc["trust"] = {"config": f"file:{guard.name}", "config_id": trust.load(guard).config_id,
                    "decode": "nbest-keys"}
    manifest_dir = tmp_path / "registry"
    manifest_dir.mkdir()
    manifest_path.unlink()
    registered = manifest_dir / f"{name}.json"
    registered.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(registry, "manifest_dir", lambda: manifest_dir)
    return app, folder, registered


def test_generated_installed_model(generated_install):
    app, _, _ = generated_install
    probe["check_payload"](app)


@pytest.mark.parametrize("role", ["weights", "card", "guard"])
def test_reject_same_size_corruption(generated_install, role):
    app, folder, _ = generated_install
    path = folder / probe["NAMES"][role]
    data = path.read_bytes()
    path.write_bytes(b"!" + data[1:])
    with pytest.raises(pretrained.WeightsMismatch):
        probe["check_payload"](app)


def test_reject_missing_installed_guard(generated_install):
    app, folder, _ = generated_install
    (folder / probe["NAMES"]["guard"]).unlink()
    with pytest.raises(ValueError, match="missing or redirected"):
        probe["check_payload"](app)


def test_reject_other_guard_id(generated_install):
    app, _, registered = generated_install
    doc = json.loads(registered.read_bytes())
    doc["trust"]["config_id"] = "tcfg-0000000000000000"
    registered.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="guard config does not match"):
        probe["check_payload"](app)
