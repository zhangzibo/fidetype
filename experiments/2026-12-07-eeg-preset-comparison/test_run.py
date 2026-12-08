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


@pytest.mark.parametrize(("text", "samples", "accept"), [
    ("1", 256, True), ("5E-1", 128, True),                  # exactly representable
    ("195.3164", 50001, True), ("195.3165", 50001, False),  # truncated, adjacent last digit
    ("39.06640", 10001, True), ("39.06641", 10001, True),   # truncate or round up
    ("39.06642", 10001, False),
    ("39.07", 10001, False), ("1", 257, False),             # unused field positions
    ("1.003906", 257, True), ("1.003906", 256, False),      # adjacent sample count
    ("10000.00", 2560001, False),                          # ambiguous whole sample counts
    ("1e-99999", 256, False), ("NaN", 1, False), ("0", 0, False),
])
def test_duration_field_precision(text, samples, accept):
    assert runner.nominal_record_duration(text.encode("ascii").ljust(8), samples) is accept


def test_two_stage_cli_on_generated_edfs(tmp_path, monkeypatch, capsys):
    rng = np.random.default_rng(524)
    rows = {}
    for i in range(1, 6):
        path = tmp_path / f"generated-{i}.edf"
        run = runner.p300.synthetic_run("AB", rng, sequences=2, n_channels=32, sample_rate=256)
        signals, names = runner.p300.run_signals(run)
        # Different decimal widths across runs; both arms must see exactly 256 Hz.
        samples = (257, 513, 256, 513, 257)[i-1]
        runner.p300.write_edf(path, signals, names, 256, record_s=samples / 256)
        with path.open("r+b") as stream:
            stream.seek(244)
            duration = {256: b"1       ", 257: b"1.003906", 513: b"2.003906"}[samples]
            stream.write(duration)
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
    assert baseline_card["training"]["fs"] == 256
    card_path = models / "generated-eeg-research.json"
    saved_card = card_path.read_text()
    card = json.loads(saved_card)
    assert card["training"]["pipeline"]["pipeline"] == "eeg-research"
    assert card["training"]["fs"] == 256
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
    # Restore the declared card and give run 05 a new, genuinely off-rate header.
    card_path.write_text(saved_card)
    with holdout.open("r+b") as stream:
        stream.seek(244)
        stream.write(b"1.010000")
    rows[5]["sha256"] = runner.digest(holdout)
    with pytest.raises(ValueError, match="nominal 256 Hz"):
        runner.main(["evaluate", str(tmp_path), str(models)])
