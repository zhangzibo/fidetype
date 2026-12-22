"""Generated EDFs only. No private root or participant values."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("dry_wet_study_n", Path(__file__).with_name("run.py"))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def generated(seed=0, *, fault=None, extra=False):
    sites = study.pins()["eeg_sites"]
    names = ["EEG_" + s for s in sites[::-1]] + list(study.MARKERS) + ["EDF Annotations"]
    n = len(names)
    signal = np.random.default_rng(seed).integers(-50, 51, size=(n, 512), dtype="<i2")
    phase, begin, target = signal[-4:-1]
    phase[:] = 2
    begin[:] = target[:] = 0
    for j, t in enumerate([0, 80, 160, 230, 307]):
        begin[t:t + 2] = 1
        target[t] = j % 2
    if extra:
        begin[120] = target[120] = 1
    phase[310:] = 3
    signal[names.index("EEG_Fz"), [0, 80, 256, -1]] = [4, -8, 12, 400]
    signal[names.index("EEG_Oz"), 0] = -400
    units = ["uV"] * 16 + ["int", "bool", "bool", ""]
    counts = [256] * n
    if fault == "end":
        begin[307] = 0  # rising edge now at 308, one sample too late
    elif fault == "phase":
        phase[80] = 1
    elif fault == "constant":
        target[:] = 0
    elif fault == "missing":
        names[-2] = "Unknown"
    elif fault == "duplicate":
        names[0] = names[1]
    elif fault == "units":
        units[0] = "mV"
    elif fault == "marker":
        begin[20] = 2
    elif fault == "fractional":
        target[80] = 0
    elif fault == "range":
        signal[names.index("EEG_Pz"), 4] = 500

    def fields(width, items):
        return b"".join(str(k).encode().ljust(width) for k in items)

    header = (b"0".ljust(184) + fields(8, [256 * (n + 1)]) + b"EDF+C".ljust(44)
              + fields(8, [2, 1]) + fields(4, [n]) + fields(16, names)
              + b" " * (80 * n) + fields(8, units)
              + fields(8, [-100] * 16 + [0] * 4)
              + fields(8, [100] * 16 + [3, 2, 0.5 if fault == "fractional" else 1, 1])
              + fields(8, [-400] * 16 + [0] * 4)
              + fields(8, [400] * 16 + [3, 2, 1, 1])
              + b" " * (80 * n) + fields(8, counts) + b" " * (32 * n))
    return header + signal.reshape(n, 2, 256).transpose(1, 0, 2).tobytes()


@pytest.fixture
def cohort(tmp_path, monkeypatch):
    config = study.pins()
    root = tmp_path / "raw" / "g5-dry-wet"
    entries = []
    size = 0
    for person in range(8):
        key = f"N_{person + 80}"
        for j, condition in enumerate(study.SETUPS):
            visit = f"SE00{1 + (j ^ (person >= 6))}"
            for k in range(2, 7):
                path = (f"bigP3BCI-data/StudyN/{key}/{visit}/Train/{condition}/"
                        f"{key}_{visit}_{condition}_Train{k:02}.edf")
                f = root / path
                f.parent.mkdir(parents=True, exist_ok=True)
                data = generated(len(entries), extra=j == 0)
                f.write_bytes(data)
                size += len(data)
                entries.append((path, study.digest(data)))
    inventory = "".join(f"{h}  {p}\n" for p, h in sorted(entries)).encode()
    manifest = b"0  bigP3BCI-data/StudyM/ignored\n" + b"".join(
        f"{h}  {p}\n".encode() for p, h in reversed(entries))
    (root / "SHA256SUMS.txt").write_bytes(manifest)
    config.update(manifest_bytes=len(manifest), manifest_sha256=study.digest(manifest),
                  inventory_sha256=study.digest(inventory), edf_bytes=size)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(study, "pins", lambda: config)
    return root


def test_loader_and_positions(cohort):
    pairs = study.verify_inputs(cohort)
    assert len(pairs) == 8
    assert [s.path.stem[-2:] for s in pairs[0]["Wet"]] == ["02", "03", "04", "05", "06"]
    assert "SE002" in pairs[0]["Wet"][0].path.parts
    assert "SE001" in pairs[-1]["Wet"][0].path.parts
    run = study.load_epochs(pairs[0]["Wet"][0])
    assert run.eeg.shape == (5, 8, 205) and run.eeg.dtype == np.float64
    assert run.onset.tolist() == [0, 80, 160, 230, 307]
    assert run.y.tolist() == [0, 1, 0, 1, 0]
    assert run.eeg[0, 0, 0] == 1 and run.eeg[1, 0, 0] == -2
    assert run.eeg[3, 0, 26] == 3 and run.eeg[-1, 0, -1] == 100
    assert run.rail.tolist() == [True, False, False, False, True]
    assert run.eeg[0, -1, 0] == -100


@pytest.mark.parametrize("fault", ["end", "phase", "constant", "missing", "duplicate",
                                  "units", "marker", "fractional", "range", "size", "gap"])
def test_bad_edf(fault):
    b = generated(fault=fault)
    if fault == "size":
        b = b[:-2]
    if fault == "gap":
        b = b.replace(b"EDF+C", b"EDF+D")
    with pytest.raises(study.Invalid):
        study._decode(b, study.pins()["eeg_sites"])


def test_integrity_before_decode_and_on_reload(cohort, monkeypatch, capsys):
    source = study.verify_inputs(cohort)[-1]["Wet"][-1]
    monkeypatch.setattr(study, "_decode", lambda *_: pytest.fail("decoded before verification"))
    extra = cohort / "unknown.EDF"
    extra.write_bytes(b"")
    with pytest.raises(study.Invalid, match="file set"):
        study.verify_inputs(cohort)
    extra.unlink()
    source.path.write_bytes(generated(100))
    with pytest.raises(study.Invalid, match="file digest"):
        study.load_epochs(source)
    assert study.main() == 1
    assert json.loads(capsys.readouterr().out) == {"gates": "invalid", "reason": "file digest"}
    (cohort / "SHA256SUMS.txt").write_bytes(b"x")
    with pytest.raises(study.Invalid, match="manifest"):
        study.verify_inputs(cohort)


def test_reject_wrong_inventory_and_visit_order(cohort):
    config = study.pins()
    for key, value, gate in [("inventory_sha256", "0" * 64, "inventory"),
                             ("dry_in_se001", 4, "cohort"),
                             ("edf_bytes", config["edf_bytes"] - 1, "cohort")]:
        with pytest.raises(study.Invalid, match=gate):
            study._inventory(cohort.resolve(), {**config, key: value})
    manifest = cohort / "SHA256SUMS.txt"
    lines = manifest.read_bytes().splitlines(keepends=True)
    for entry in (lines[2][:64] + lines[1][64:], lines[2].replace(b"_Wet_Train", b"_Dry_Train"),
                  lines[1][:64] + lines[2][64:]):
        data = b"".join(lines[:2] + [entry] + lines[3:])
        manifest.write_bytes(data)
        altered = dict(config, manifest_bytes=len(data), manifest_sha256=study.digest(data))
        with pytest.raises(study.Invalid, match="inventory entry"):
            study._inventory(cohort.resolve(), altered)


def test_fit_roles_match_only_within_position(cohort, monkeypatch):
    pair = study.verify_inputs(cohort)[-1]
    history = []
    real_load = study.load_epochs

    def recorded(source):
        history.append(source)
        return real_load(source)

    monkeypatch.setattr(study, "load_epochs", recorded)
    models = study._models(pair, {"Dry": {}, "Wet": {}})
    assert history == [pair[s][k] for k in range(3) for s in study.SETUPS]
    assert not np.array_equal(models["Dry"][1], models["Wet"][1])
    dry, wet = study.matched(np.array([0, 1, 1, 1, 0, 1, 1]), np.array([0, 0, 1, 0, 1]))
    assert dry.tolist() == [0, 2, 4, 5] and wet.tolist() == [0, 2, 3, 4]


def test_thresholds_and_overlap():
    x = np.zeros((5, 8, 205))
    x[:, :, 0] = 1
    x[:, 0, 0] = [0.5, 0.51, 100, 99.99, 101]
    x[-1, 2, 0] = 0
    rail = np.array([False, True, False, False, True])
    run = study.Epochs(x, np.arange(5) % 2, np.arange(5), rail)
    assert study.quality(run) == dict(flagged=0.8, flat=0.4, large=0.4, rail=0.4,
                                      median_peak_to_peak_uv=99.99)


def test_bins_fit_and_quantization():
    rng = np.random.default_rng(5)
    x = rng.normal(size=(20, 8, 205))
    y = np.arange(20) % 2
    bins = np.stack([x[:, :, j * 205 // 16:(j + 1) * 205 // 16].mean(2)
                     for j in range(16)], axis=2)
    z = study.features(x)
    np.testing.assert_allclose(z, bins - bins.mean(2, keepdims=True), atol=1e-14)
    scores = np.zeros(len(z))
    for a in z.transpose(1, 0, 2):
        neg, pos = a[::2], a[1::2]
        s = (np.cov(pos.T) + np.cov(neg.T)) / 2
        w = np.linalg.inv(0.9 * s + 0.1 * np.eye(16) * np.trace(s) / 16) @ (pos - neg).mean(0)
        scores += np.rint((a - a.mean(0)) @ w * 100000)
    np.testing.assert_array_equal(study.score(study.fit(z, y), z), scores)
    assert not study.score(study.fit(z * 0, y), z).any()
    a = np.zeros((1, 8, 16))
    a[0, :3, 0] = [0.5 / 1e5, 1.5 / 1e5, 2.5 / 1e5]
    assert study.score((0, 1), a)[0] == 4
    with pytest.raises(study.Invalid):
        study.score((0, 1), np.full_like(z, 1e19))


def test_every_shift_and_control_stream():
    rng = np.random.default_rng(1)
    tables = []
    for k in range(32):
        scores = rng.integers(-2, 3, size=5 + k)
        y = np.arange(len(scores)) % 3 == 0
        direct = []
        for offset in range(len(y)):
            target = np.roll(y, offset)
            diff = scores[target, None] - scores[~target]
            direct.append(np.mean((diff > 0) + 0.5 * (diff == 0)))
        tables.append(study.rotation_aucs(y, scores))
        np.testing.assert_allclose(tables[-1], direct)
    stream = np.random.default_rng(5221)
    null = np.array([[a[stream.integers(1, len(a))] for a in tables] for _ in range(999)])
    control = study.control(tables)
    for j, setup in enumerate(study.SETUPS):
        v = null[:, (np.arange(32) // 2) % 2 == j].mean(axis=1)
        np.testing.assert_allclose(control[setup]["range95"], np.percentile(v, [2.5, 97.5]))
        assert control[setup]["median"] == pytest.approx(np.median(v))


def test_paired_intervals():
    values = np.arange(32).reshape(8, 2, 2) / 40
    result = study.paired(values, 100)
    np.testing.assert_allclose(result["dry_minus_wet"]["ci95"], [-5, -5])
    draw = np.random.default_rng(5222).integers(0, 8, (10000, 8))
    v = values[:, 1].mean(1)[draw].mean(1)
    np.testing.assert_allclose(result["Wet"]["ci95"], np.quantile(v, [.025, .975]))


def test_generated_cli(cohort, capsys):
    assert study.main() == 0
    output = capsys.readouterr().out
    assert all(x not in output for x in ("N_8", "SE00", "Train0", ".edf", "onset", "weights"))
    result = json.loads(output)
    assert result["gates"] == "valid"
    dry, wet = (result["counts"][s] for s in study.SETUPS)
    assert dry["fit_after"] == wet["fit_after"] == wet["fit_before"] == {
        "files": 24, "flashes": 120, "targets": 48, "others": 72}
    assert dry["fit_before"]["targets"] == 72
    assert dry["held_out"]["flashes"] == 96 and wet["held_out"]["flashes"] == 80
    assert result["estimates"]["auc"]["difference_unit"] == "native"
    assert result["estimates"]["flagged"]["difference_unit"] == "percentage points"
