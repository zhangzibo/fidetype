"""Generated EEG and acquisition faults. No recordings or hardware required."""

from dataclasses import replace
from unittest.mock import MagicMock

import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.contract import Epoch
from fidetype.ghost.io.events import dumps, loads
from fidetype.ghost.io.pipeline import evaluate, guard, replay, replay_marker
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.quality import check_quality


class Probe:
    state = "error"
    sources = ("eeg",)
    channels = ("Cz", "Pz")
    window = (0., 0.8)
    model = "probe"
    model_version = "1"
    calibration_id = "generated"

    def __init__(self):
        self.calls = 0

    def predict(self, epoch):
        self.calls += 1
        return 0.99, False


CONSENT = Consent({"eeg"})


def clean(fs=250.):
    n = int(np.ceil(fs * 0.8))
    # Large, opposite electrode DC offsets with modest AC variation.
    data = np.random.default_rng(15).normal(0, 7.88, (2, n)) + np.array([[4735.], [-4735.]])
    return Epoch(data, fs, Probe.channels, 10., 10.8, "ai_action")


def assert_bad(epoch, reason, timestamps=None):
    detector = Probe()
    info = {"quality": "good", "reason": "spoofed", "marker": "ai_action"}
    event = evaluate(detector, epoch, CONSENT, lambda: 11., info, timestamps=timestamps)
    assert detector.calls == 0
    assert event.abstain and event.p == 0.5 and guard(event) == "ABSTAIN"
    assert event.provenance == {"quality": "bad", "reason": reason, "marker": "ai_action"}
    assert info["quality"] == "good"
    assert (event.t0, event.t1, event.t_emit) == (epoch.t0, epoch.t1, 11.)
    assert (event.state, event.sources, event.model, event.model_version, event.calibration_id) == (
        "error", ("eeg",), "probe", "1", "generated")
    assert loads(dumps(event)) == event


@pytest.mark.parametrize("fs", [128., 250., 256.00009, 512.])
def test_dc_offset_and_fractional_window_are_valid(fs):
    epoch = clean(fs)
    times = epoch.t0 + np.arange(epoch.data.shape[1]) / fs
    assert check_quality(epoch, timestamps=times) is None
    d = Probe()
    event = evaluate(d, epoch, CONSENT, lambda: 11., {"quality": "bad", "reason": "flat"}, timestamps=times)
    assert d.calls == 1 and event.p == 0.99 and not event.abstain
    assert event.provenance == {"quality": "good"}


@pytest.mark.parametrize("lead", [0, 1])
@pytest.mark.parametrize("fault,reason", [
    ("unplugged", "disconnected"), ("flat", "flat"), ("near_flat", "flat"),
    ("nan", "nonfinite"), ("inf", "nonfinite"), ("clip", "saturation"),
    ("spike", "saturation"), ("noise", "high_variance"), ("50", "mains"), ("60", "mains"),
])
def test_bad_lead_bypasses_prediction(lead, fault, reason):
    epoch = clean()
    x = epoch.data[lead]
    if fault == "unplugged":
        x[:] = 0
    elif fault == "flat":
        x[:] = -41
    elif fault == "near_flat":
        x[:] = 2 + np.linspace(0, 0.01, len(x))
    elif fault in ("nan", "inf"):
        x[8] = float(fault)
    elif fault == "clip":
        x[10:45] = x.max() + 3
    elif fault == "spike":
        x[8] += 1000
    elif fault == "noise":
        x[:] = np.random.default_rng(45).uniform(-300, 300, len(x))
    else:
        x += 30 * np.sin(2 * np.pi * int(fault) * np.arange(len(x)) / epoch.fs)
    assert_bad(epoch, reason)


@pytest.mark.parametrize("fault,reason", [
    ("gap", "packet_loss"), ("duplicate", "packet_loss"), ("short", "packet_loss"),
    ("missing", "packet_loss"), ("slow", "clock_drift"), ("fast", "clock_drift"),
])
def test_observed_clock_faults(fault, reason):
    epoch = clean()
    t = np.arange(epoch.data.shape[1]) / epoch.fs
    if fault == "gap":
        t[50:] += 1 / epoch.fs
    elif fault == "duplicate":
        t[50] = t[49]
    elif fault == "short":
        t = t[:-1]
    elif fault == "missing":
        t[50] = np.nan
    else:
        t *= 1.002 if fault == "slow" else 0.998
    assert_bad(epoch, reason, epoch.t0 + t)


@pytest.mark.parametrize("extra,reason", [
    ({"packet_loss": 0.01}, "packet_loss"), ({"clock_drift_ppm": -2000}, "clock_drift"),
    ({"clock_drift_ppm": np.nan}, "clock_drift"), ({"disconnected": 1}, "disconnected"),
])
def test_acquisition_metadata(extra, reason):
    assert_bad(replace(clean(), extra=extra), reason)


def test_partial_flat_and_one_sample_loss():
    epoch = clean(512.)
    assert_bad(replace(epoch, data=epoch.data[:, :-1]), "packet_loss")
    epoch.data[1, 100:155] = epoch.data[1].mean()
    assert_bad(epoch, "flat")


def test_fractional_pre_marker_window_uses_actual_sample_ticks():
    d = Probe()
    d.window = (-0.1, 0.7)
    fs = 256.
    times = 10 + np.arange(300) / fs
    data = np.random.default_rng(4).normal(size=(2, 300))
    result = replay_marker(d, data, fs, d.channels, 10., 80, "ai_action", CONSENT, {}, timestamps=times)
    assert d.calls == 1 and result.event.provenance["quality"] == "good"


@pytest.mark.parametrize("fault,reason", [
    ("flat", "flat"), ("missing", "disconnected"), ("nan", "nonfinite"),
    ("short", "packet_loss"), ("timestamps", "clock_drift"), ("metadata", "packet_loss"),
])
def test_replay_marker_gate(fault, reason):
    epoch = clean()
    d = Probe()
    data = np.pad(epoch.data, ((0, 0), (20, 0)))
    names = epoch.channels
    times = 10 + np.arange(data.shape[1]) / epoch.fs
    extra = {}
    if fault == "flat":
        data[:] = 0
    elif fault == "missing":
        data, names = data[:1], names[:1]
    elif fault == "nan":
        data[0, -1] = np.nan
    elif fault == "short":
        data, times = data[:, :-1], times[:-1]
    elif fault == "timestamps":
        times[20:] += np.arange(200) / epoch.fs * 0.003
    else:
        extra["packet_loss"] = 1.
    result = replay_marker(d, data, epoch.fs, names, 10., 20, "ai_action", CONSENT, {},
                           timestamps=times, extra=extra)
    assert not d.calls and result.decision == "ABSTAIN" and result.event.abstain
    assert result.event.provenance == {"quality": "bad", "reason": reason, "marker": "ai_action"}
    assert result.event.t_emit >= result.event.t1


def test_only_the_requested_window_and_channels_are_checked():
    epoch = clean()
    d = Probe()
    data = np.pad(epoch.data, ((1, 0), (20, 0)), constant_values=np.nan)
    times = 10. + np.arange(data.shape[1]) / epoch.fs
    times[:20] = np.nan
    result = replay_marker(d, data, epoch.fs, ("unused", *epoch.channels), 10., 20, "ai_action",
                           CONSENT, {}, timestamps=times)
    assert d.calls == 1 and result.event.provenance["quality"] == "good"


def test_consent_precedes_checks_and_webcam_skips_eeg_rules():
    epoch = replace(clean(), data=np.zeros((2, 200)))
    d = Probe()
    with pytest.raises(PermissionError):
        evaluate(d, epoch, Consent(), lambda: 11.)
    assert not d.calls
    d.sources = ("face", "gaze")
    event = evaluate(d, epoch, Consent(d.sources), lambda: 11., {"mode": "live"})
    assert d.calls == 1 and event.provenance == {"mode": "live"}


def test_short_epoch_with_full_sample_count():
    assert_bad(replace(clean(), t1=10.1), "clock_drift")


@pytest.mark.parametrize("fault", [None, "packet_loss", "clock_drift", "truncated"])
def test_lsl_uses_received_sample_clock(fault, monkeypatch):
    """Alter inlet timing only. The outgoing EEG and nominal rate stay clean."""
    d = Probe()
    epoch = clean()
    lsl = MagicMock()
    now = [10.]
    lsl.local_clock.side_effect = lambda: now[0]
    monkeypatch.setattr("time.sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    lsl.resolve_byprop.return_value = [object()]
    eeg, markers, events = MagicMock(), MagicMock(), MagicMock()
    lsl.StreamOutlet.side_effect = [eeg, markers, events]
    lsl.StreamInlet.side_effect = [eeg, markers, events]
    markers.pull_sample.side_effect = lambda timeout: markers.push_sample.call_args.args
    events.pull_sample.side_effect = lambda timeout: events.push_sample.call_args.args
    times = np.arange(200) / epoch.fs
    if fault == "clock_drift":
        times *= 1.005
    rows = list(zip(epoch.data.T, 10. + times))
    if fault == "packet_loss":
        rows[-1] = (None, None)
    eeg.pull_sample.side_effect = rows
    samples = epoch.data[:, :25] if fault == "truncated" else epoch.data
    recording = (samples, epoch.fs, epoch.channels, [(0, "ai_action")])
    result, = replay(recording, d, Consent({"eeg", "ai"}), lsl, source="eeg")
    if fault == "truncated":
        from fidetype.ghost.io.action_gate import route
        assert result.delay_ms >= 0 and result.event.t_emit >= result.event.t1
        assert route(result.event, "undoable") == "confirm"
        assert route(result.event, "irreversible") == "block"
        fault = "packet_loss"
    if fault:
        assert d.calls == 0 and result.decision == "ABSTAIN"
        assert result.event.abstain and result.event.provenance["reason"] == fault
    else:
        assert d.calls == 1 and result.event.provenance["quality"] == "good"
