"""Opt-in disk-backed MNE replay on a checksum-pinned public resting EEG recording."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from fidetype.adapters.edf import read_edf
from fidetype.adapters.mne_raw import MNERawSource


def test_public_edf_raw_replay(tmp_path):
    mne = pytest.importorskip("mne")
    from test_adapter_files_real import _path, _toy_model

    path = _path("physionet-eegmmidb/S001R01.edf")
    reference = read_edf(path)
    with mne.io.read_raw_edf(path, preload=False, verbose=False) as raw:
        source = MNERawSource(raw, chunk_samples=137)
        assert not raw.preload
        assert source.info["channel_labels"] == reference["labels"]
        assert source.info["channel_units"] == ["V"] * 64
        assert reference["units"] == ["uV"] * 64
        assert source.info["sample_rate"] == reference["sample_rate"] == 160
        offset = 0
        for chunk in iter(source.poll, None):
            stop = offset + len(chunk.samples)
            np.testing.assert_allclose(chunk.samples, reference["signal"][offset:stop] * 1e-6,
                                       rtol=2e-7, atol=1e-12)
            np.testing.assert_array_equal(chunk.times, np.arange(offset, stop) / 160)
            assert not chunk.markers  # the rest annotation is not a typing marker
            offset = stop
        assert offset == len(reference["signal"]) == 9760
        channels = raw.ch_names[1::-1]

    # This model is fitted only on generated features. Its predictions test the
    # software interface and carry no interpretation for this resting recording.
    model = _toy_model(tmp_path / "fixture", len(channels), 160)
    example = Path(__file__).resolve().parents[1] / "examples/mne-raw/replay.py"
    out = tmp_path / "recorded.nts.jsonl"
    result = subprocess.run([sys.executable, "-IB", str(example), str(out), "--edf", str(path),
                             "--model", str(model), "--guard", "builtin:synthetic-keys",
                             "--channel", channels[0], "--channel", channels[1]],
                            capture_output=True, text=True, check=True)
    assert "one end record" in result.stdout
    events = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    meta = events[0]["meta"]
    assert meta["device.channel_count"] == 2 and meta["device.modality"] == "eeg"
    assert meta["fidetype.live"]["timing"] == "fixed" and "fidetype.synthetic" not in meta
    assert events[-1]["type"] == "end"
    assert any(event["type"] == "frame" for event in events)
    assert any(event["type"] == "hypothesis" for event in events)
