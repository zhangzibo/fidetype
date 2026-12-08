"""Generated EDFs exercise both stages without opening the public data."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("eeg_comparison", Path(__file__).with_name("run.py"))
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_registered_split_uses_only_calibration_files():
    groups = runner.registered_groups()
    assert len(groups) == 13
    for group in groups.values():
        for number, row in group.items():
            path = Path(row["name"])
            assert path.parts[-3:-1] == ("Train", "RC")
            assert path.name.endswith(f"Train{number:02}.edf")


def test_two_stage_cli_on_generated_edfs(tmp_path, monkeypatch, capsys):
    rng = np.random.default_rng(524)
    rows = {}
    for i in range(1, 6):
        path = tmp_path / f"generated-{i}.edf"
        run = runner.p300.synthetic_run("AB", rng, sequences=2, n_channels=32, sample_rate=256)
        signals, names = runner.p300.run_signals(run)
        runner.p300.write_edf(path, signals, names, 256)
        rows[i] = {"name": path.name, "sha256": runner.digest(path)}
    monkeypatch.setattr(runner, "registered_groups", lambda: {"generated": rows})
    models = tmp_path / "models"
    holdout = tmp_path / rows[5]["name"]
    reserved = holdout.rename(tmp_path / "unavailable")
    runner.main(["fit", str(tmp_path), str(models)])
    assert len(list(models.iterdir())) == 4
    reserved.rename(holdout)
    baseline_card = json.loads((models / "generated-raw.json").read_text())
    assert baseline_card["training"]["signal_preset"] == "raw"
    card_path = models / "generated-eeg-research.json"
    card = json.loads(card_path.read_text())
    assert card["training"]["pipeline"]["pipeline"] == "eeg-research"
    training = [runner.read(tmp_path, rows[i]) for i in (1, 2, 3)]
    x = np.concatenate([runner.p300.flash_features(run)[run.flash_trial >= 0] for run in training])
    y = np.concatenate([run.flash_is_target[run.flash_trial >= 0] for run in training])
    independent = runner.p300.FlashLda.fit(x, y)
    saved = runner.p300.FlashLda.load(models / "generated-raw.npz")
    np.testing.assert_array_equal(independent.w, saved.w)
    for i in range(1, 5):
        (tmp_path / rows[i]["name"]).unlink()
    runner.main(["evaluate", str(tmp_path), str(models)])
    result = json.loads(capsys.readouterr().out)
    assert result["people"] == result["improved"] + result["tied"] + result["worsened"] == 1
    a, b = (result["arms"][arm] for arm in runner.ARMS)
    assert a["known"] == b["known"] == 2
    assert result["paired_accuracy_gain_pp"] == 50 * (b["correct"] - a["correct"])
    assert all(np.isfinite(row["macro_nll_nats"]) for row in (a, b))
    card["training"]["signal_preset"] = "raw"
    card_path.write_text(json.dumps(card))
    with pytest.raises(ValueError, match="contract mismatch"):
        runner.main(["evaluate", str(tmp_path), str(models)])
