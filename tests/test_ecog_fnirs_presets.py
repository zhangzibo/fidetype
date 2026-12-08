"""Generated ECoG voltage and fNIRS concentration samples through the public signal API and CLI."""
import json

import numpy as np
import pytest

from fidetype.cli import main
from fidetype.signal import preset
from fidetype.signal.units import parse_unit
from test_adapter_edf import _write_edf


@pytest.mark.parametrize("name, fs, edges, unit, tones", [
    ("ecog", 1000.0, (70, 150), "mV", (10, 100, 300)),
    ("fnirs", 7.8125, (0.05, 0.7), "µmol/L", (0.01, 0.2, 2.0)),
])
def test_passband_and_chunk_parity(name, fs, edges, unit, tones):
    t = np.arange(4096) / fs
    samples = np.sin(2 * np.pi * t[:, None] * tones)
    pipe = preset(name, fs, 3, unit=unit)
    actual = pipe.run(samples)
    band = pipe.stages[-1]
    assert (band.low_hz, band.high_used) == edges
    rms = np.sqrt(np.mean(actual[2048:] ** 2, axis=0))
    assert rms[1] > .65 and max(rms[0], rms[2]) < .05
    samples[13, 1] = np.nan
    samples[64, 2] = np.inf
    full = pipe.run(samples)
    pipe.reset()
    pieces = [pipe.process(x) for x in np.split(samples, [0, 1, 3, 7, 13, 64, 250, 999])]
    np.testing.assert_allclose(np.concatenate(pieces), full, atol=1e-10)
    assert np.isfinite(full).all()
    assert pipe.fs_out == fs and pipe.channels_out == 3 and pipe.unit == unit


@pytest.mark.parametrize("name, fs, edges, unit", [
    ("ecog", 1000, (70, 150), "uV"),
    ("fnirs", 7.8125, (.05, .7), "mol/L"),
])
def test_independent_filter_reference(name, fs, edges, unit):
    signal = pytest.importorskip("scipy.signal")
    samples = np.random.default_rng(37).normal(size=(1024, 2))
    samples[0] = 0  # steady-state initialization equals zero state here
    expected = samples
    for edge, kind in zip(edges, ("highpass", "lowpass")):
        sections = signal.butter(4, edge, btype=kind, fs=fs, output="sos")
        expected = signal.sosfilt(sections, expected, axis=0)
    np.testing.assert_allclose(preset(name, fs, 2, unit=unit).run(samples), expected, atol=1e-9)


@pytest.mark.parametrize("name, fs, unit", [
    ("ecog", 250, "uV"), ("ecog", np.inf, "uV"), ("ecog", 1000, "ADC counts"),
    ("fnirs", 1, "M"), ("fnirs", 10, None), ("fnirs", 10, "optical density"),
    ("fnirs", 10, "m"), ("fnirs", 10, "V"), ("fnirs", 10, ["M", "uM"]),
])
def test_unsupported_inputs(name, fs, unit):
    with pytest.raises(ValueError):
        preset(name, fs, 2, unit=unit)


def test_concentration_units():
    for unit in ["µmol/L", "umol/l", "μM", "uM"]:
        assert parse_unit(unit) == ("mol/L", 1e-6)
    assert parse_unit("mol/L") == parse_unit("M") == ("mol/L", 1.0)
    assert parse_unit("mmol/L") == ("mol/L", 1e-3)
    assert parse_unit("m") is None


@pytest.mark.parametrize("name, fs, declared, override, expected", [
    ("ecog", 1000, ("uV",), None, "uV"),
    ("ecog", 1000, ("mV",), "mV", "mV"),
    ("ecog", 1000, ("mV", ""), None, None),
    ("fnirs", 8, ("uM",), None, "uM"),
    ("fnirs", 8, ("mol/L",), "M", "M"),
    ("fnirs", 8, ("",), "mM", "mM"),
    ("fnirs", 8, ("OD",), "uM", None),
])
def test_live_file_header(tmp_path, name, fs, declared, override, expected):
    from fidetype.conformance import check_file
    from fidetype.live.model import load_model

    # Timing stays marker-driven. This file contains no decoding trials.
    model = load_model("builtin:synthetic-keys")
    model.card["sample_rate"] = fs
    _, card = model.save(tmp_path / "generated")
    path = tmp_path / "generated.edf"
    freq, edges = (100, (70, 150)) if name == "ecog" else (.2, (.05, .7))
    t = np.arange(2 * fs) / fs
    values = np.tile(np.sin(2 * np.pi * freq * t)[:, None], (1, model.channels))
    _write_edf(path, values, fs=fs, phys=2)
    # EDF physical dimensions are eight-byte ASCII fields following labels and transducers.
    data = bytearray(path.read_bytes())
    offset = 256 + (16 + 80) * (model.channels + 1)
    units = [declared[i % len(declared)] for i in range(model.channels)]
    data[offset:offset + 8 * model.channels] = b"".join(u.encode().ljust(8) for u in units)
    path.write_bytes(data)
    out = tmp_path / "filtered.nts.jsonl"
    summary = tmp_path / "summary.json"
    options = ["--unit", override] if override else []
    rc = main(["live", "--source", "file", "--path", str(path), "--modality", name, "--preset", name,
               "--timing", "markers", "--model", str(card), "--guard", "builtin:synthetic-keys",
               "--speed", "0", "--no-text", "--out", str(out), "--summary", str(summary), *options])
    if expected is None:
        assert rc == 2 and not out.exists() and not summary.exists()
        return
    assert rc == 0
    with out.open(encoding="utf-8") as stream:
        header = json.loads(stream.readline())
    assert header["meta"]["device.modality"] == name
    assert header["meta"]["fidetype.signal.pipeline"] == name
    assert header["meta"]["fidetype.signal.bandpasses"] == [
        {"low_hz": edges[0], "high_hz": edges[1], "high_hz_used": edges[1]}]
    assert json.loads(summary.read_bytes())["signal_pipeline"]["unit_in"] == expected
    assert not check_file(out).failures("trust-ready")
