"""Generated cues and temporary synthetic EDF+C files only."""
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pytest

import run_eegmmi as study


CHANNELS = tuple(f"EEG C{i}" for i in range(64))
MARKERS = [(3 * i + 0.25, "T2" if i % 2 else "T1") for i in range(15)]


def record(**changes):
    base = dict(format="EDF+C", sample_rate=160, labels=list(CHANNELS),
                units=["uV"] * 64, markers=[(0., "T0"), *MARKERS],
                signal=np.zeros((45 * 160, 64), np.float32))
    return {**base, **changes}


def test_crop_and_unavailable_tail():
    data = record()
    data["signal"][119:441, 0] = np.arange(322)
    data["signal"][600, 1] = np.nan
    data["signal"] = data["signal"][:-41]
    issue, rows = study._run(1, 8, data, CHANNELS)
    assert issue is None and len(rows) == 15
    window, tag = rows[0]
    assert tag == "T1" and window.cue == study.Cue(1, 800, 8, 120)
    assert window.pending == window.cue and window.final and window.quality is None
    np.testing.assert_array_equal(window.signal[:, 0], np.arange(1, 321))
    assert [w.cue.trial for w, _ in rows if w.signal is None] == [801, 814]


@pytest.mark.parametrize("change, reason", [
    (dict(sample_rate=128), "rate"),
    (dict(markers=MARKERS[:-1]), "cue_count"),
    (dict(markers=[(0.25, "T0"), *MARKERS]), "timing"),
    (dict(markers=[MARKERS[0], (2., "T0"), *MARKERS[1:]]), "timing"),
])
def test_protocol_exclusions(change, reason):
    assert study._run(1, 4, record(**change), CHANNELS) == (reason, [])


@pytest.mark.parametrize("change", [
    dict(format="BDF"), dict(units=["V"] * 64), dict(labels=CHANNELS[::-1]),
    dict(markers=[(0., "other")]), dict(markers=[(float("nan"), "T1")]),
])
def test_unrecognized_input_stops(change):
    with pytest.raises(ValueError, match="unexpected EEG"):
        study._run(2, 4, record(**change), CHANNELS)


def test_registered_roster_and_whole_person_exclusion(monkeypatch):
    calls = []
    good, bad = record(), record(sample_rate=128)

    def read(path):
        calls.append(path.as_posix())
        return bad if path.name == "S009R08.edf" else good

    monkeypatch.setattr(study, "read_edf", read)
    # Drop the generated signals after each crop to keep this roster check small.
    make_window = study.Window
    monkeypatch.setattr(study, "Window", lambda c, ch, x, *args: make_window(c, ch, None, *args))
    _, windows, annotations, excluded = study._inventory(Path("."))
    assert calls == [f"S{i:03d}/S{i:03d}R{r:02d}.edf"
                     for i in range(1, 110) for r in (4, 8, 12)]
    assert excluded == {9: "rate"} and all(c.subject != 9 for c in windows)
    assert windows.keys() == annotations.keys() and len(windows) == 108 * 45
    assert [len(g) for g in study.split(windows, 320)] == [36 * 45] * 3


@pytest.fixture
def generated_root():
    with TemporaryDirectory() as folder:
        yield Path(folder)


def test_generated_edf_entry_and_sealing(generated_root, monkeypatch):
    tmp_path = generated_root
    writer = Path(__file__).resolve().parents[2] / "tests" / "test_adapter_edf.py"
    write_edf = runpy.run_path(str(writer))["_write_edf"]
    x = np.zeros((45 * 160, 64))
    for t, tag in MARKERS:
        if tag == "T2":
            start = round(160 * t) + 80
            x[start:start + 320:2, 0] = 5
    source = tmp_path / "raw/eegmmidb/extracted/files"
    output = tmp_path / "derived/2026-12-15-action-confirmation"
    sample = tmp_path / "generated.edf"
    write_edf(sample, x, fs=160, ann=[(0., "T0"), *MARKERS])
    for person in range(1, 4):
        directory = source / f"S{person:03d}"
        directory.mkdir(parents=True)
        for run in (4, 8, 12):
            (directory / f"S{person:03d}R{run:02d}.edf").write_bytes(sample.read_bytes())

    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(study, "SUBJECTS", range(1, 4))
    monkeypatch.setattr(sys, "argv", ["run_eegmmi.py", "--run"])
    original = study.labeled_trial

    def check_join(cue, tag):
        assert (output / "inventory.json").is_file()
        if cue.subject != train:
            assert (output / "scores.json").is_file()
        return original(cue, tag)

    train = study.split([study.Cue(i, j, 4, j * 320)
                         for i in range(1, 4) for j in range(2)], 320)[0][0].subject
    monkeypatch.setattr(study, "labeled_trial", check_join)
    study.main()
    scores = json.loads((output / "scores.json").read_text())
    for group in ("calibration", "test"):
        assert [s["eligible"] for s in scores[group]] == [tag == "T2" for _, tag in MARKERS] * 3
    report = json.loads((output / "frontier.json").read_text())
    assert report["candidates"] == 3 and report["fit_subjects"] == 1
    assert len(report["points"]) == 5 and all(p["support_limited"] for p in report["points"])
    assert report["points"][0]["false_accept"]["trials"] == 24
    assert report["points"][0]["utility"]["trials"] == 21
    assert (output / "frontier.svg").is_file()
    with pytest.raises(FileExistsError):
        study.main()
