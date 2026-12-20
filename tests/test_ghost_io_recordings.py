"""Generated local fixtures only. The BNCI layout is for internal benchmark use."""

import numpy as np
import pytest

pytest.importorskip("cryptography")
sio = pytest.importorskip("scipy.io")

from fidetype.adapters.bigp3bci import run_signals, synthetic_run, write_edf
from fidetype.ghost.contract import Detector
from fidetype.ghost.detectors import ErrPDetector, P300Detector
from fidetype.ghost.io import recordings
from fidetype.ghost.io.pipeline import epoch_for


def _mat(folder, session, problem=None):
    """Generate ten runs. The last training run has a distinct number of events."""
    rng = np.random.default_rng(session)
    names = list(reversed(ErrPDetector().channels))
    runs = []
    for i in range(10):
        eeg = rng.normal(size=(1640, len(names)))
        codes = [5, 2, 6, 9, 10, 6]
        positions = [1, 20, 411, 821, 1231, 1232]
        if session == 1 and i == 9:
            codes, positions = codes[:3], positions[:3]
        header = dict(Subject=1, Session=session, SampleRate=512,
                      Label=np.array(names + ["Status"], dtype=object),
                      EVENT=dict(TYP=codes, POS=positions))
        runs.append(dict(eeg=eeg, header=header))
    first = runs[0]["header"]
    if problem == "subject":
        first["Subject"] = 2
    elif problem == "session":
        first["Session"] = 2
    elif problem == "rate":
        first["SampleRate"] = 256
    elif problem == "channels":
        first["Label"][1] = first["Label"][0]
    elif problem == "fraction":
        first["EVENT"]["POS"][2] = 3.5
    elif problem == "length":
        first["EVENT"]["TYP"].pop()
    elif problem == "order":
        first["EVENT"]["POS"][2] = 1
    elif problem == "duplicate":
        runs[-1]["eeg"] = runs[0]["eeg"].copy()
    elif problem == "count":
        runs.pop()
    sio.savemat(folder / f"Subject01_s{session}.mat", {"run": np.array(runs, dtype=object)})
    return runs[0]["eeg"]


def test_errp_internal_benchmark_split_and_x4(tmp_path):
    folder = tmp_path / "raw" / "bnci-013-2015"
    folder.mkdir(parents=True)
    _mat(folder, 1)
    replay = _mat(folder, 2)
    fitted = next(recordings.sessions(tmp_path, "errp"))
    assert isinstance(fitted.detector, ErrPDetector) and isinstance(fitted.detector, Detector)
    assert fitted.detector.calibration_id != "uncalibrated"
    assert (fitted.n_fit, fitted.n_cal, len(fitted.runs)) == (36, 2, 10)
    run = fitted.runs[0]
    assert run.indices == [0, 410, 820, 1230]
    assert run.labels == [False, True, True, False]
    assert run.dropped == 1 and run.fs == 512.0
    assert run.channels == fitted.detector.channels
    np.testing.assert_array_equal(run.data, replay.T[::-1])
    epoch = epoch_for(fitted.detector, run.data, run.fs, run.channels, 0., run.indices[-1], "ai_action")
    assert epoch.data.shape == (len(run.channels), 410)
    assert 0 <= fitted.detector.predict(epoch)[0] <= 1


@pytest.mark.parametrize("problem", [
    "subject", "session", "rate", "channels", "fraction", "length", "order", "duplicate", "count",
])
def test_errp_internal_benchmark_rejects_bad_metadata(tmp_path, problem):
    _mat(tmp_path, 1, problem)
    _mat(tmp_path, 2)
    with pytest.raises(ValueError, match="internal benchmark"):
        next(recordings.sessions(tmp_path, "errp"))


def _edf(path, seed, sequences=1):
    raw = synthetic_run("A", np.random.default_rng(seed), sequences=sequences,
                        n_channels=4, sample_rate=256.)
    signal, names = run_signals(raw)
    write_edf(path, signal, names, raw.sample_rate)
    return raw


@pytest.fixture
def study(tmp_path, monkeypatch):
    monkeypatch.setattr(recordings, "_STUDY_A_SUBJECTS", 1)
    base = tmp_path / "bigP3BCI-data" / "StudyA" / "generated" / "SE001"
    for phase in ("Train", "Test"):
        directory = base / phase / "RC"
        directory.mkdir(parents=True)
        for i in reversed(range(5)):
            raw = _edf(directory / f"{i}.edf", i + (10 if phase == "Test" else 0),
                       sequences=2 if phase == "Train" and i == 4 else 1)
            if phase == "Test" and i == 0:
                first_test = raw
    return tmp_path, base, first_test


def test_p300_train_calibrate_and_test_files(study):
    root, _, raw = study
    fitted, = recordings.sessions(root, "p300")
    assert isinstance(fitted.detector, P300Detector) and isinstance(fitted.detector, Detector)
    assert fitted.detector.calibration_id != "unfitted"
    assert (fitted.n_fit, fitted.n_cal, len(fitted.runs)) == (48, 24, 5)
    run = fitted.runs[0]
    assert run.indices == raw.flash_samples.tolist()
    assert run.labels == raw.flash_is_target.tolist()
    assert all(type(y) is bool for y in run.labels)
    assert run.dropped == 0 and run.fs == 256.
    assert run.channels == fitted.detector.channels == ("S1", "S2", "S3", "S4")
    np.testing.assert_allclose(run.data[:, :len(raw.eeg)], raw.eeg.T, atol=0.002)
    epoch = epoch_for(fitted.detector, run.data, run.fs, run.channels, 0., run.indices[0], "cue")
    assert epoch.data.shape == (4, 205)
    assert 0 <= fitted.detector.predict(epoch)[0] <= 1


def test_p300_duplicate_eeg_across_train_and_test(study):
    root, base, _ = study
    _edf(base / "Test" / "RC" / "4.edf", 0)
    with pytest.raises(ValueError, match="duplicate EEG"):
        next(recordings.sessions(root, "p300"))


@pytest.mark.parametrize("problem", ["missing", "overlap"])
def test_p300_rejects_incomplete_or_overlapping_split(study, monkeypatch, problem):
    root, _, _ = study
    groups = recordings.find_runs(root)
    if problem == "missing":
        groups["generated"]["test"].pop()
    else:
        groups["generated"]["test"][0] = groups["generated"]["train"][-1]
    monkeypatch.setattr(recordings, "find_runs", lambda path: groups)
    with pytest.raises(ValueError, match="five Test" if problem == "missing" else "overlap"):
        next(recordings.sessions(root, "p300"))


def test_p300_incomplete_flash_windows_are_not_clipped(tmp_path, monkeypatch):
    path = tmp_path / "generated.edf"
    raw = _edf(path, 123)
    edf = recordings.read_edf(path)
    edf["signal"] = edf["signal"][:raw.flash_samples[-1] + 204]
    monkeypatch.setattr(recordings, "read_edf", lambda path: edf)
    run = recordings._p300_run(path, set())
    assert run.indices == raw.flash_samples[:-1].tolist()
    assert run.labels == raw.flash_is_target[:-1].tolist()
    assert run.dropped == 1


@pytest.mark.parametrize("problem", ["rate", "units", "target", "label", "channels", "nonfinite"])
def test_p300_rejects_bad_metadata(tmp_path, monkeypatch, problem):
    path = tmp_path / "generated.edf"
    raw = _edf(path, 42)
    edf = recordings.read_edf(path)
    if problem == "rate":
        edf["sample_rate"] = 128
    elif problem == "units":
        edf["units"][0] = "V"
    elif problem == "target":
        edf["signal"][0, edf["labels"].index("CurrentTarget")] = 73
    elif problem == "label":
        col = edf["labels"].index("StimulusType")
        edf["signal"][raw.flash_samples[0], col] = not raw.flash_is_target[0]
    elif problem == "channels":
        edf["labels"][0] = edf["labels"][1]
    else:
        edf["signal"][0, 0] = np.inf
    monkeypatch.setattr(recordings, "read_edf", lambda path: edf)
    with pytest.raises(ValueError):
        recordings._p300_run(path, set())


def test_unknown_dataset_and_missing_study(tmp_path):
    with pytest.raises(ValueError, match="expected errp or p300"):
        next(recordings.sessions(tmp_path, "unknown"))
    with pytest.raises(ValueError, match="13 Study A"):
        next(recordings.sessions(tmp_path, "p300"))
