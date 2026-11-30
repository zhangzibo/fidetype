"""Device profiles (fidetype.devices): consumer EEG / EMG devices through BrainFlow and LSL.

No hardware. The tests use profile data, BrainFlow's own board descriptions,
the BrainFlow Synthetic board, a fake board, scripted LSL inlets and a real
pylsl loopback with a stream shaped like the one of a Muse bridge. The tests
that need ``brainflow`` or ``pylsl`` skip without them.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import pytest

from fidetype.adapters import brainflow_bridge as B
from fidetype.adapters import lsl as L
from fidetype.adapters.lsl import LSLStreamInfo, ScriptedInlet
from fidetype.devices import PROFILES, get_profile, list_profiles
from fidetype.devices import connect as C
from fidetype.devices.__main__ import main as dev_main
from fidetype.devices.__main__ import splice, table_markdown

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "consumer-devices.md"
brainflow_only = pytest.mark.skipif(not B.brainflow_available(), reason="brainflow not installed")
lsl_only = pytest.mark.skipif(not L.pylsl_available(), reason="pylsl / liblsl not available")


# --- profile data ------------------------------------------------------------------------------


def test_profiles_are_consistent():
    ids = [p.id for p in PROFILES]
    assert len(ids) == len(set(ids))
    for p in PROFILES:
        assert p.device and p.vendor and p.modality in ("eeg", "emg", "fnirs", "other")
        assert p.synthetic or p.refs, p.id  # every real device cites a page
        assert (p.path == "none") == (p.access == "not-reachable"), p.id
        assert p.reachable == (p.path in ("brainflow", "lsl")), p.id
        if p.channels and p.n_channels:
            assert len(p.channels) == p.n_channels, p.id
    # the devices the project named have a profile
    for want in ("muse-2", "muse-s", "openbci-cyton", "openbci-ganglion", "neurosity-crown", "emotiv", "gforce-pro",
                 "unicorn", "muse-lsl", "openbci-gui-lsl", "myo", "mendi"):
        get_profile(want)
    assert {p.id for p in list_profiles(path="plugin")} >= {"emotiv", "neurosity-sdk", "mindrove"}
    assert {p.id for p in list_profiles(path="none")} == {"myo", "mendi"}
    # the user's rule: every reachable consumer device has a profile with no vendor account
    assert get_profile("muse-2").no_account and get_profile("muse-lsl").no_account
    assert not get_profile("emotiv-pro-lsl").no_account and not get_profile("neurosity-crown").no_account
    with pytest.raises(KeyError, match="unknown device profile"):
        get_profile("no-such-device")


def test_profile_validation():
    with pytest.raises(ValueError, match="needs brainflow_board"):
        C.DeviceProfile(id="x", device="x", vendor="x", modality="eeg", path="brainflow", access="open")
    with pytest.raises(ValueError, match="not-reachable"):
        C.DeviceProfile(id="x", device="x", vendor="x", modality="eeg", path="plugin", access="not-reachable")
    with pytest.raises(ValueError, match="not-reachable"):
        C.DeviceProfile(id="x", device="x", vendor="x", modality="eeg", path="none", access="open")
    with pytest.raises(ValueError, match="lsl_type or lsl_name"):
        C.DeviceProfile(id="x", device="x", vendor="x", modality="eeg", path="lsl", access="open")


def test_importing_devices_loads_no_optional_package():
    code = ("import sys, fidetype.devices, fidetype.devices.connect; "
            "bad = [m for m in ('brainflow', 'pylsl') if m in sys.modules]; print(bad); sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_adapters_and_trust_do_not_load_devices():
    # The adapters, the trust layer and the eval code never import this package.
    code = ("import sys, fidetype.adapters, fidetype.adapters.lsl, fidetype.adapters.brainflow_bridge, "
            "fidetype.adapters.registry, fidetype.trust, fidetype.eval.harness, fidetype.live.sources; "
            "sys.exit(1 if any(m.startswith('fidetype.devices') for m in sys.modules) else 0)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr


# --- BrainFlow profiles -----------------------------------------------------------------------


@brainflow_only
def test_brainflow_profiles_match_the_installed_brainflow():
    from brainflow.board_shim import BoardIds

    checked = 0
    for p in list_profiles(path="brainflow"):
        if p.brainflow_board not in BoardIds.__members__:
            continue  # an older BrainFlow: board_id() reports it (test below)
        c = C.check_board(p)
        assert c.ok, (p.id, c.problems)
        checked += 1
    assert checked >= 15


def test_check_board_reports_differences():
    p = get_profile("muse-2")
    descr = {"name": "Muse2", "sampling_rate": 250, "eeg_channels": [1, 2, 3, 4], "eeg_names": "TP9,AF7,AF8,TP10"}
    c = C.check_board(p, descr)
    assert not c.ok and "sample rate" in c.problems[0]
    descr = {"name": "Muse2", "sampling_rate": 256, "eeg_channels": [1, 2, 3, 4], "eeg_names": "A,B,C,D"}
    assert "channel names" in C.check_board(p, descr).problems[0]
    descr = {"name": "Muse2", "sampling_rate": 256, "eeg_channels": [1, 2, 3], "eeg_names": ""}
    assert "channel count" in C.check_board(p, descr).problems[0]
    descr = {"name": "Muse2", "sampling_rate": 256}
    assert "no eeg channels" in C.check_board(p, descr).problems[0]


@brainflow_only
def test_board_id_unknown_board_is_a_clear_error():
    p = C.DeviceProfile(id="future", device="A future board", vendor="x", modality="eeg", path="brainflow",
                        access="open", brainflow_board="NO_SUCH_FUTURE_BOARD")
    with pytest.raises(ValueError, match="update brainflow"):
        C.board_id(p)


def test_open_source_brainflow_fake_board():
    board = B.FakeBoard(n_eeg=16, srate=250.0)
    src = C.open_source("brainflow-synthetic", board=board, descr=board.descr, board_id=-1, poll_s=0.01)
    assert src.info["channels"] == 16 and src.info["sample_rate"] == 250.0
    assert src.info["meta"]["fidetype.device_profile"] == "brainflow-synthetic"
    n = 0
    t_end = time.monotonic() + 0.5
    while time.monotonic() < t_end:
        ch = src.poll(0.02)
        n += ch.samples.shape[0]
    src.close()
    assert n > 0


@brainflow_only
@pytest.mark.parametrize("pid,kind,n_ch", [("brainflow-synthetic", "eeg", 16), ("brainflow-synthetic-emg", "emg", 16)])
def test_open_source_real_synthetic_board(pid, kind, n_ch):
    src = C.open_source(pid)
    try:
        assert src.info["channels"] == n_ch
        assert src.info["modality"] == kind
        got = []
        t_end = time.monotonic() + 1.5
        while time.monotonic() < t_end:
            ch = src.poll(0.05)
            if ch.samples.size:
                got.append(ch.samples)
        x = np.concatenate(got)
        assert x.shape[1] == n_ch and x.shape[0] > 100
    finally:
        src.close()


@brainflow_only
def test_devices_live_on_the_synthetic_board(tmp_path, capsys):
    summ = tmp_path / "s.json"
    rc = dev_main(["live", "brainflow-synthetic", "--", "--trial-s", "1", "--duration", "3.5", "--json",
                   "--summary", str(summ)])
    assert rc == 0
    s = json.loads(summ.read_text())
    assert s["decisions"] >= 2 and s["commits"] == 0  # no text in the synthetic board signal


# --- LSL profiles -----------------------------------------------------------------------------


def _info(name, typ="EEG", ch=5, rate=256.0, labels=(), units=(), fmt="float32", sid=""):
    return LSLStreamInfo(name=name, type=typ, channel_count=ch, nominal_srate=rate, channel_format=fmt,
                         source_id=sid or name, uid=uuid.uuid4().hex, channel_labels=list(labels),
                         channel_units=list(units))


def test_match_stream_muse_bridge():
    si = _info("Muse", labels=("TP9", "AF7", "AF8", "TP10", "Right AUX"), units=("microvolts",) * 5)
    ids = [m.profile.id for m in C.match_stream(si)]
    assert ids[0] == "muse-lsl" and "bluemuse" in ids and ids[-1] == "generic-lsl-eeg"
    assert not C.match_stream(si)[0].warnings


def test_match_stream_warnings_and_misses():
    si = _info("Muse", rate=220.0, units=("volts",) * 5)
    w = C.match_stream(si)[0].warnings
    assert any("rate 220" in x for x in w) and any("units" in x for x in w)
    ids = [m.profile.id for m in C.match_stream(_info("obci_eeg1", ch=8, rate=250.0))]
    assert "openbci-gui-lsl" in ids and ids[-1] == "generic-lsl-eeg" and "muse-lsl" not in ids
    assert [m.profile.id for m in C.match_stream(_info("EmotivDataStream-EEG", ch=14, rate=128.0))][0] == "emotiv-pro-lsl"
    assert [m.profile.id for m in C.match_stream(_info("Myo EMG", typ="EMG", ch=8, rate=200.0))] == ["generic-lsl-emg"]
    assert C.match_stream(_info("Markers", typ="Markers", ch=1, rate=0.0, fmt="string")) == []
    assert C.match_stream(_info("Muse", typ="PPG", ch=3, rate=64.0)) == []


def test_find_stream_none_one_many():
    a, b = _info("Muse-A"), _info("Muse-B")
    assert C.find_stream("muse-lsl", streams=[a, _info("Other", typ="EMG")]).stream is a
    with pytest.raises(LookupError, match="2 LSL streams fit"):
        C.find_stream("muse-lsl", streams=[a, b])
    assert C.find_stream("muse-lsl", streams=[a, b], name="Muse-B").stream is b
    with pytest.raises(LookupError, match="Is muse-lsl"):
        C.find_stream("muse-lsl", streams=[_info("Other", typ="EMG")])
    with pytest.raises(ValueError, match="not an LSL profile"):
        C.find_stream("muse-2", streams=[a])


def test_open_source_lsl_scripted_inlet():
    si = _info("Muse", labels=("TP9", "AF7", "AF8", "TP10", "Right AUX"))
    rows = [[float(i + k) for k in range(5)] for i in range(64)]
    times = [100.0 + i / 256.0 for i in range(64)]
    inlet = ScriptedInlet(si, [(rows, times)])
    src = C.open_source("muse-lsl", inlet=inlet, clock=lambda: 0.0)
    assert src.info["channels"] == 5 and src.info["sample_rate"] == 256.0 and src.info["modality"] == "eeg"
    assert src.info["meta"]["fidetype.device_profile"] == "muse-lsl"
    ch = src.poll(0.01)
    assert ch.samples.shape == (64, 5)
    src.close()


@lsl_only
def test_open_source_lsl_loopback_muse_shaped_stream():
    import pylsl

    name = f"Muse-test-{uuid.uuid4().hex[:8]}"
    info = pylsl.StreamInfo(name, "EEG", 5, 256, "float32", name)
    chs = info.desc().append_child("channels")
    for lab in ("TP9", "AF7", "AF8", "TP10", "Right AUX"):
        c = chs.append_child("channel")
        c.append_child_value("label", lab)
        c.append_child_value("unit", "microvolts")
        c.append_child_value("type", "EEG")
    out = pylsl.StreamOutlet(info, 12)
    stop = threading.Event()

    def push() -> None:
        rng = np.random.default_rng(0)
        while not stop.is_set():
            out.push_chunk(rng.normal(0, 10, (12, 5)).astype(np.float32).tolist())
            time.sleep(12 / 256)

    th = threading.Thread(target=push, daemon=True)
    th.start()
    try:
        m = C.find_stream("muse-lsl", name=name, wait_s=2.0)
        assert not m.warnings and m.stream.channel_count == 5  # short info: no channel labels
        src = C.open_source("muse-lsl", stream_name=name, timeout=10.0)
        n = 0
        t_end = time.monotonic() + 3.0
        while time.monotonic() < t_end and n < 256:
            ch = src.poll(0.2)
            if ch is not None:
                n += ch.samples.shape[0]
                assert ch.samples.shape[1] == 5
        src.close()
        assert n >= 100
    finally:
        stop.set()
        th.join(5)


# --- plugin-later and not-reachable profiles, command line, docs ---------------------------------


@pytest.mark.parametrize("pid", ["emotiv", "myo", "mendi", "neurosity-sdk", "mindrove", "idun-guardian"])
def test_no_open_path_is_a_clear_error(pid):
    with pytest.raises(C.DeviceNotReachable):
        C.open_source(pid)
    with pytest.raises(C.DeviceNotReachable):
        C.live_args(pid)


def test_live_args_lsl_and_cli_dry_run(capsys):
    assert C.live_args("muse-lsl", "Muse") == ["--source", "lsl", "--stream-type", "EEG", "--stream-name", "Muse",
                                               "--markers", "none", "--timing", "fixed"]
    assert dev_main(["live", "muse-lsl", "--dry-run", "--", "--model", "m.json"]) == 0
    assert capsys.readouterr().out.strip().endswith("--timing fixed --model m.json")
    assert dev_main(["live", "emotiv", "--dry-run"]) == 2
    assert dev_main(["show", "nope"]) == 2


@brainflow_only
def test_live_args_brainflow(capsys):
    assert C.live_args("muse-2")[:4] == ["--source", "brainflow", "--board-id", "38"]
    assert C.live_args("gforce-pro")[4:6] == ["--kind", "emg"]


def test_cli_list_and_show(capsys):
    assert dev_main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == len(PROFILES) and {"id", "path", "access", "reachable"} <= set(rows[0])
    assert dev_main(["show", "muse-2"]) == 0
    assert json.loads(capsys.readouterr().out)["brainflow_board"] == "MUSE_2_BOARD"


def test_docs_table_is_current():
    text = DOC.read_text(encoding="utf-8")
    assert splice(text, table_markdown()) == text, "run: python -m fidetype.devices table --write docs/consumer-devices.md"
    assert dev_main(["table", "--check", str(DOC)]) == 0
