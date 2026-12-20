"""Generated EEG only. Physical board choices are checked without opening them."""
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import time

import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.contract import ConstantDetector
from fidetype.ghost.io import live
from fidetype.ghost.io.privacy import Consent

TOOL = Path(__file__).resolve().parents[1] / "tools/ghost/live.py"


def test_synthetic_live_end_to_end(tmp_path):
    if not all(importlib.util.find_spec(pkg) for pkg in ("brainflow", "pylsl")):
        pytest.skip("requires brainflow and lsl extras")
    result = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--board", "synthetic",
                             "--allow-eeg-lsl", "--seconds", "3"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=35, check=True)
    reports = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    assert len(reports) == 3
    assert any(row["quality"] == "good" and row["reason"] is None for row in reports)
    for row in reports:
        assert row["input"] == "synthetic" and row["model"] == "constant-stub"
        assert row["decision"] == "ABSTAIN" and row["abstain"] is True
        assert row["delay_ms"] >= 0
        assert set(row) == {"input", "model", "quality", "reason", "abstain", "decision", "delay_ms"}
    assert not list(tmp_path.iterdir())


def test_cli_requires_opt_in(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--board", "synthetic"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=10)
    assert result.returncode == 2 and "--allow-eeg-lsl" in result.stderr


@pytest.mark.parametrize("board,transport,port,model", [
    ("synthetic", None, "", "SYNTHETIC_BOARD"),
    ("cyton", None, "COM12", "CYTON_BOARD"),
    ("ganglion", "bled112", "/dev/ttyACM0", "GANGLION_BOARD"),
    ("ganglion", None, "", "GANGLION_NATIVE_BOARD"),
    ("muse-s", "native", "", "MUSE_S_BOARD"),
    ("muse-2", None, "", "MUSE_2_BOARD"),
    ("muse-2016", None, "", "MUSE_2016_BOARD"),
    ("muse-2", "bled112", "/dev/cu.usbmodem1", "MUSE_2_BLED_BOARD"),
    ("muse-s", "bled112", "COM2", "MUSE_S_BLED_BOARD"),
    ("muse-2016", "bled112", "COM3", "MUSE_2016_BLED_BOARD"),
])
def test_board_mapping(board, transport, port, model):
    name, fields = live._config(board, transport, port)
    assert name == model
    assert fields == {"serial_port": port, "mac_address": "", "serial_number": ""}
    assert name in pytest.importorskip("brainflow.board_shim").BoardIds.__members__


def test_device_selectors():
    addr = "00:11:22:33:44:55"
    assert live._config("ganglion", mac_address=addr)[1]["mac_address"] == addr
    assert live._config("muse-2", serial_number="Muse-1234")[1]["serial_number"] == "Muse-1234"


@pytest.mark.parametrize("args", [
    ("cyton",), ("cyton", "native"), ("ganglion", "bled112"),
    ("ganglion", "native", "COM2"), ("cyton", "serial", "file://out"),
    ("cyton", "serial", "/dev/tty/../../tmp/test"), ("muse-s", "native", "", "bad"),
    ("synthetic", None, "", "00:11:22:33:44:55"), ("synthetic", None, "", "", "test"),
    ("muse-2", None, "", "00:11:22:33:44:55", "other"), ("playback",),
])
def test_reject_invalid_config(args):
    with pytest.raises(ValueError):
        live._config(*args)


def test_validate_before_lsl_or_acquisition(monkeypatch):
    monkeypatch.setattr(live, "local_lsl", lambda: pytest.fail("opened LSL"))
    stub = ConstantDetector()
    consent = Consent({"synthetic"})
    with pytest.raises(PermissionError):
        live.live("ganglion", stub, consent)
    with pytest.raises(PermissionError):
        live.live("synthetic", stub, Consent())
    for seconds in (True, 0, .9, 30.1, np.inf, np.nan):
        with pytest.raises(ValueError):
            live.live("synthetic", stub, consent, seconds=seconds)
    stub.sources = ("eeg",)
    with pytest.raises(ValueError):
        live.live("synthetic", stub, Consent({"eeg", "synthetic"}))


class _Device:
    def __init__(self, samples):
        self.samples = samples
        self.calls = []

    def prepare_session(self):
        self.calls.append("prepare")

    def start_stream(self, capacity):
        self.calls.append("start")

    def get_board_data_count(self):
        return self.samples.shape[1]

    def get_board_data(self, count):
        batch, self.samples = self.samples[:, :count], self.samples[:, count:]
        return batch

    def stop_stream(self):
        self.calls.append("stop")

    def release_session(self):
        self.calls.append("release")


class _Pipe:
    def push_sample(self, row, when):
        self.row, self.when = row, when

    def pull_sample(self, timeout):
        return self.row, self.when


def _run(monkeypatch, device, stub, *, board="cyton", eeg=None, states=None, timer=time.monotonic):
    eeg, states = eeg or _Pipe(), states or _Pipe()
    pairs = {"EEG": (eeg, eeg), "StateEvent": (states, states)}
    monkeypatch.setattr(live, "_pair", lambda lsl, stack, session, kind, *args: pairs[kind])
    monkeypatch.setattr(live, "time", SimpleNamespace(time=lambda: 100., monotonic=timer,
                                                       sleep=lambda delay: None))
    desc = {"sampling_rate": 250, "eeg_channels": [1], "timestamp_channel": 2,
            "package_num_channel": 0}
    lsl = SimpleNamespace(local_clock=lambda: 100.)
    with ExitStack() as stack:
        return live._run(device, desc, board, 1., stub, Consent({"synthetic", "eeg"}), lsl, stack)


def _samples():
    x = np.arange(200)
    return np.vstack(((x + 150) % 256, np.sin(2 * np.pi * x / 25), 99.2 + x / 250))


def test_uses_inlet_and_guard(monkeypatch):
    device = _Device(_samples())
    stub = ConstantDetector()
    stub.sources = ("eeg",)
    eeg = _Pipe()
    eeg.pull_sample = lambda timeout: ([2 * eeg.row[0]], eeg.when)

    def predict(epoch):
        assert epoch.channels == ("EEG1",) and epoch.marker is None
        np.testing.assert_array_equal(epoch.data[0], 2 * _samples()[1])
        return .999, False

    stub.predict = predict
    result, = _run(monkeypatch, device, stub, eeg=eeg)
    assert result.decision == "OFFER" and result.event.provenance["quality"] == "good"
    assert device.calls == ["prepare", "start", "stop", "release"]


@pytest.mark.parametrize("fault,reason", [
    ("counter", "packet_loss"), ("gap", "packet_loss"), ("invalid", "packet_loss"),
    ("drift", "clock_drift"), ("flat", "flat"), ("lost_lsl", "packet_loss"),
])
def test_faults_skip_prediction(monkeypatch, fault, reason):
    data = _samples()
    eeg = _Pipe()
    if fault == "counter":
        data[0, 60:] = (data[0, 60:] + 1) % 256
    elif fault == "gap":
        data[2, 100:] += .004
    elif fault == "invalid":
        data[2, 5] = np.nan
    elif fault == "drift":
        data[2] += np.arange(200) * .002 / 250
    elif fault == "flat":
        data[1] = 3.
    elif fault == "lost_lsl":
        eeg.pull_sample = lambda timeout: (None, None)
    stub = ConstantDetector()
    stub.predict = lambda epoch: pytest.fail("predicted despite bad input")
    result, = _run(monkeypatch, _Device(data), stub, eeg=eeg)
    assert result.event.provenance["quality"] == "bad"
    assert result.event.provenance["reason"] == reason
    assert result.event.abstain and result.decision == "ABSTAIN"


def test_timing_checks_across_windows_and_generator_bursts():
    ids, _, times = _samples()
    for prev in ((times[0] - .008, 149), (times[0] - .004, 148)):
        flags, _ = live._timing("cyton", times, ids, 250, prev)
        assert flags["packet_loss"]
    burst = np.arange(200) // 4 * .016 + np.arange(200) % 4 * .00001
    flags, measured = live._timing("synthetic", burst, ids, 250, None)
    assert flags["clock_drift_ppm"] < 1000 and measured is None
    flags, _ = live._timing("synthetic", burst * 1.05, ids, 250, None)
    assert flags["clock_drift_ppm"] > 1000
    burst[50:] += .1
    flags, _ = live._timing("synthetic", burst, ids, 250, None)
    assert flags["packet_loss"]


def test_lost_event_releases_board(monkeypatch):
    device = _Device(_samples())
    states = _Pipe()
    states.pull_sample = lambda timeout: (None, None)
    with pytest.raises(RuntimeError, match="missing state"):
        _run(monkeypatch, device, ConstantDetector(), states=states)
    assert device.calls == ["prepare", "start", "stop", "release"]


def test_start_failure_releases_session(monkeypatch):
    device = _Device(_samples())

    def fail(capacity):
        raise RuntimeError("start failed")

    device.start_stream = fail
    with pytest.raises(RuntimeError, match="start failed"):
        _run(monkeypatch, device, ConstantDetector())
    assert device.calls == ["prepare", "release"]


def test_no_samples_by_deadline(monkeypatch):
    device = _Device(_samples()[:, :0])
    ticks = iter([0., .1, .6, 1.1, 1.2])
    result, = _run(monkeypatch, device, ConstantDetector(), timer=lambda: next(ticks))
    assert device.calls == ["prepare", "start", "stop", "release"]
    assert result.event.provenance["reason"] == "packet_loss"
    assert result.decision == "ABSTAIN"
