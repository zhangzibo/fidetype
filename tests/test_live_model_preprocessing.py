"""Compare model card metadata with the pipeline selected by the live command."""
import hashlib
import json
import shutil

import pytest

from fidetype.cli import main
from fidetype.live.model import load_model, resolve_asset
from fidetype.pretrained.manifest import load_manifest


def model_card(tmp_path, preset, name="fixture"):
    source = resolve_asset("builtin:synthetic-keys", ".model.json")
    card = json.loads(source.read_bytes())
    card["name"] = name
    if preset is None:
        card["training"].pop("signal_preset")
    else:
        card["training"]["signal_preset"] = preset
    shutil.copyfile(source.with_name(card["weights"]), tmp_path / card["weights"])
    path = tmp_path / "fixture.model.json"
    path.write_text(json.dumps(card), encoding="utf-8")
    return path


@pytest.mark.parametrize(("trained", "args", "message"), [
    ("raw", [], None),
    ("raw", ["--preset", "raw"], None),
    ("raw", ["--preset", "eeg-consumer"], "training used raw, live input uses eeg-consumer"),
    ("eeg-consumer", [], "training used eeg-consumer, live input uses raw"),
    ("eeg-consumer", ["--preset", "raw"], "training used eeg-consumer, live input uses raw"),
    ("eeg-consumer", ["--preset", "auto", "--device-profile", "brainflow-synthetic"], None),
    (None, ["--preset", "eeg-consumer"], "does not declare its training signal preset"),
    (None, [], "does not declare its training signal preset"),
])
def test_live_compares_resolved_preset(tmp_path, capsys, trained, args, message):
    path = model_card(tmp_path, trained)
    summary = tmp_path / "summary.json"
    assert main(["live", "--source", "synthetic", "--utterances", "1", "--speed", "0", "--model", str(path),
                 "--guard", "builtin:synthetic-keys", "--summary", str(summary), *args]) == 0
    err = capsys.readouterr().err
    if message:
        assert err.count(message) == 1
    else:
        assert "Signal preset mismatch" not in err and "does not declare" not in err
    assert json.loads(summary.read_bytes())["decisions"] == 1


def test_archive_metadata_requires_matching_files(tmp_path, monkeypatch):
    from fidetype.pretrained import manifest as catalogue

    manifest = load_manifest("kt-semg-lda")
    assert manifest.raw["training"]["signal_preset"] == "raw"
    path = model_card(tmp_path, None, name="kt-semg-lda")
    assert "does not declare" in load_model(path).preprocessing_warning(None)
    doc = manifest.raw.copy()
    hashes = {"card": hashlib.sha256(path.read_bytes()).hexdigest(),
              "weights": json.loads(path.read_bytes())["weights_sha256"]}
    doc["files"] = [{**f, "sha256": hashes.get(f["role"], f["sha256"])} for f in doc["files"]]
    monkeypatch.setattr(catalogue, "load_manifest", lambda name: catalogue.parse_manifest(doc))
    assert load_model(path).preprocessing_warning(None) is None
    path.write_bytes(path.read_bytes() + b"\n")
    assert "does not declare" in load_model(path).preprocessing_warning(None)
