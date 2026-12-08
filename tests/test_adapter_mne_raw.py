"""MNE Raw object replay with generated signal and the packaged synthetic decoder."""

import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from fidetype.adapters.mne_raw import MNERawSource

mne = pytest.importorskip("mne")


def test_lazy_reads_preserve_channel_order_units_and_first_sample(monkeypatch):
    kinds = ["eeg", "mag", "grad", "ecog", "emg", "hbo", "hbr", "fnirs_od", "stim"]
    names = [f"ch-{i}" for i in range(len(kinds))]
    data = np.arange(63).reshape(9, 7) / 101
    raw = mne.io.RawArray(data, mne.create_info(names, 50, kinds), first_samp=53, verbose=False)
    calls = []
    get_data = raw.get_data

    def monitored(**kw):
        calls.append((kw["start"], kw["stop"]))
        return get_data(**kw)

    monkeypatch.setattr(raw, "get_data", monitored)
    source = MNERawSource(raw, channels=names[::-1], chunk_samples=3)
    assert source.info["channel_labels"] == names[::-1]
    assert source.info["channel_types"] == kinds[::-1]
    assert source.info["channel_units"] == ["V", "T", "T/m", "V", "V", "mol/L", "mol/L", "OD", "a.u."][::-1]
    assert source.info["modality"] == "other"
    assert calls == []
    source.start()
    chunks = list(iter(source.poll, None))
    assert calls == [(0, 3), (3, 6), (6, 7)]
    assert all(c.samples.dtype == np.float32 and c.times.dtype == np.float64 for c in chunks)
    np.testing.assert_array_equal(np.vstack([c.samples for c in chunks]), data[::-1].T.astype(np.float32))
    np.testing.assert_allclose(np.concatenate([c.times for c in chunks]), (53 + np.arange(7)) / 50)
    source.close()
    assert raw.n_times == 7 and source.poll() is None


@pytest.mark.parametrize("kind,modality", [("ecog", "ecog"), ("grad", "meg"), ("hbo", "fnirs"), ("emg", "emg")])
def test_single_modality(kind, modality):
    raw = mne.io.RawArray(np.zeros((1, 3)), mne.create_info(["x"], 10, kind), verbose=False)
    assert MNERawSource(raw).info["modality"] == modality


@pytest.mark.parametrize("with_origin", [False, True])
def test_clock_crop_scoped_markers_and_borrowed_raw(with_origin):
    info = mne.create_info(["a", "b"], 10, "eeg")
    raw = mne.io.RawArray(np.zeros((2, 10)), info, first_samp=50, verbose=False)
    origin = datetime(2000, 1, 1, tzinfo=timezone.utc) if with_origin else None
    raw.set_meas_date(origin)
    labels = ["keypress", "keypress", "segment_end", "private annotation"]
    times = np.array([0.2, 0.4, 0.6, 0.7]) + (5 if with_origin else 0)
    raw.set_annotations(mne.Annotations(times, 0, labels, orig_time=origin, ch_names=[(), ("b",), ("a",), ()]))
    raw.crop(tmin=.1, tmax=.8)
    source = MNERawSource(raw, channels=["a"], chunk_samples=2)
    chunks = list(iter(source.poll, None))
    markers = [m for chunk in chunks for m in chunk.markers]
    np.testing.assert_allclose([m[0] for m in markers], [5.2, 5.6])
    assert [m[1] for m in markers] == ["keypress", "segment_end"]
    assert chunks[0].times[0] == pytest.approx(5.1)
    assert "private annotation" not in json.dumps(source.info)
    source.close()
    assert raw.get_data().shape == (2, 8)


def test_refuses_invalid_selection_and_discontinuity():
    raw = mne.io.RawArray(np.zeros((2, 5)), mne.create_info(["a", "b"], 20, "eeg"), verbose=False)
    for opts in ({"chunk_samples": 0}, {"channels": []}, {"channels": ["z"]}, {"channels": ["a", "a"]}):
        with pytest.raises(ValueError):
            MNERawSource(raw, **opts)
    raw.set_annotations(mne.Annotations([.1], [0], ["BAD boundary"]))
    with pytest.raises(ValueError, match="continuous"):
        MNERawSource(raw)


@pytest.mark.parametrize("fs,first", [(128, 9), (128, 11113), (250, 0), (512, 27)])
@pytest.mark.parametrize("cropped", [False, True])
def test_terminal_marker_precision_and_half_open_chunks(fs, first, cropped):
    pad = 2 if cropped else 0
    raw = mne.io.RawArray(np.zeros((1, 27 + pad)), mne.create_info(["a"], fs, "eeg"),
                          first_samp=first, verbose=False)
    if cropped:
        raw.crop(tmin=pad / fs)
    raw.set_annotations(mne.Annotations([27 / fs], 0, ["segment_end"]))
    start = raw.first_samp / fs
    end = (raw.first_samp + 27) / fs
    # Attach an exact interior chunk boundary and a genuinely out-of-span annotation.
    raw.annotations.append([start + 7 / fs, end + 3e-6], [0, 0], ["keypress", "keypress"])
    chunks = list(iter(MNERawSource(raw, chunk_samples=7).poll, None))
    assert [len(c.samples) for c in chunks] == [7, 7, 7, 6]
    assert [[name for _, name in c.markers] for c in chunks] == [[], ["keypress"], [], ["segment_end"]]
    assert chunks[-1].markers[0][0] == pytest.approx(end, abs=0.501e-6, rel=0)


def test_optical_density_from_mne_conversion():
    from mne.preprocessing.nirs import optical_density

    names = ["S1_D1 760", "S1_D1 850"]
    info = mne.create_info(names, 10, "fnirs_cw_amplitude")
    for ch, wavelength in zip(info["chs"], [760, 850]):
        ch["loc"][9] = wavelength
    samples = np.array([[1, 2, 3], [3, 2, 1]], dtype=float)
    od = optical_density(mne.io.RawArray(samples, info, verbose=False), verbose=False)
    source = MNERawSource(od, channels=names[::-1])
    assert source.info["channel_types"] == ["fnirs_od", "fnirs_od"]
    assert source.info["channel_units"] == ["OD", "OD"]
    np.testing.assert_allclose(source.poll().samples, -np.log(samples[::-1].T / 2), rtol=1e-6)


def test_unsupported_type_conflicting_dimension_and_complex_samples():
    from mne.io.constants import FIFF

    raw = mne.io.RawArray(np.zeros((2, 4)), mne.create_info(["a", "t"], 10, ["eeg", "temperature"]),
                          verbose=False)
    with pytest.raises(ValueError, match="unsupported MNE"):
        MNERawSource(raw)
    assert MNERawSource(raw, channels=["a"]).info["channel_units"] == ["V"]
    raw.info["chs"][0]["unit"] = FIFF.FIFF_UNIT_T
    with pytest.raises(ValueError, match="physical unit"):
        MNERawSource(raw, channels=["a"])
    complex_raw = mne.io.RawArray(np.full((1, 4), 1j), mne.create_info(["c"], 10, "misc"),
                                  verbose=False)
    with pytest.raises(ValueError, match="real-valued"):
        MNERawSource(complex_raw).poll()


def test_example_writes_and_replays_real_decoder_events(tmp_path):
    example = Path(__file__).resolve().parents[1] / "examples/mne-raw/replay.py"
    out = tmp_path / "generated.nts.jsonl"
    cmd = [sys.executable, "-B", "-I", str(example), str(out)]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    assert "2 hypotheses" in result.stdout
    events = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert events[0]["meta"]["fidetype.live"]["source"] == "mne-raw"
    assert events[0]["meta"]["fidetype.synthetic"] is True
    assert events[-1]["type"] == "end"
    frames = [e for e in events if e["type"] == "frame"]
    assert len(frames) > 2 and len({tuple(e["log_probs"]) for e in frames}) > 1
