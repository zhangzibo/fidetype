"""Check the public lookup of decoder training inputs without weights."""

import json

import pytest

from fidetype.cli import main
from fidetype.pretrained import info


@pytest.mark.parametrize(("name", "details"), [
    ("emg2qwerty-p11-01", ("2 kHz", "left then right", "log-power bands")),
    ("kt-semg-lda", ("CSV amplitude scale", "onset times", "running z-score")),
    ("t12-v2", ("tx1 and spikePow", "previous 20 trials", "Array input requires these z-scores")),
    ("t15-m4-13", ("input_features", "already z-scored", "20 ms")),
    ("toronto-semg-cnn", ("microvolts at 2 kHz", "decimates to 1 kHz", "scaled key-aligned windows")),
    ("willett-hw", ("counts per 10 ms", "session for array input", "fixed per-session z-scores")),
    ("willett-hw-v2", ("counts per 10 ms", "session for array input", "fixed per-session z-scores")),
])
def test_decoder_info_shows_native_training_input(name, details, capsys):
    assert main(["decoders", "info", name, "--json"]) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest == info(name).raw
    assert manifest["training"]["signal_preset"] == "raw"
    assert main(["decoders", "info", name]) == 0
    card = capsys.readouterr().out
    assert "training signal preset: raw" in card
    assert all(detail in card for detail in details)


def test_legacy_lookup_preserves_unknown_preset(tmp_path, capsys):
    doc = info("t15-m4-13").raw
    del doc["training"]["signal_preset"]
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert main(["decoders", "info", str(path)]) == 0
    card = capsys.readouterr().out
    assert "training signal preset: unknown" in card
    assert doc["input"]["features"] in card
    assert "signal_preset" not in info(str(path)).raw["training"]
