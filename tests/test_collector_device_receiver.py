"""Generated recordings, fake board samples and local speller datagrams."""

import hashlib
import json
import pickle
import socket

import numpy as np
import pytest

from fidetype.adapters import b2t25, brainflow_bridge
from fidetype.collector.config import ConfigError
from fidetype.collector.device_receiver import DeviceReceiver, validate_device
from fidetype.collector.receivers import STATUS
from fidetype.conformance import check_file
from test_adapter_b2t25 import synthetic_dict
from test_adapter_edf import _write_edf
from test_adapter_openbci_gui import _edit_rows, _write_gui


MODEL = {"model": "builtin:synthetic-keys", "segment_s": 0.8}


def receive(tmp_path, adapter, options):
    rec = DeviceReceiver("fixture", adapter, lambda _: None, base_dir=tmp_path,
                         options=options, stream_id="test")
    rec.start()
    return rec


def drain(rec):
    rows = []
    try:
        for _ in range(1000):
            for sid, row in rec.poll(0):
                assert sid == "test"
                rows.append(row)
            if rec.done:
                break
        assert rec.done and rec.poll(0) == rec.finish() == []
    finally:
        rec.stop()
    return rows


@pytest.mark.parametrize("adapter", ["edf", "openbci-gui", "synthetic-typist", "mne-raw"])
def test_generated_signal_to_nts(tmp_path, adapter):
    options = dict(MODEL)
    if adapter != "synthetic-typist":
        samples = np.random.default_rng(1).normal(size=(500, 16))
        if adapter == "edf":
            path = tmp_path / "record.edf"
            _write_edf(path, samples, fs=250)
        elif adapter == "openbci-gui":
            path = tmp_path / "OpenBCI-RAW-generated.txt"
            _write_gui(path, ch=16)
        else:
            mne = pytest.importorskip("mne")
            path = tmp_path / "generated_raw.fif"
            info = mne.create_info(16, 250, "eeg")
            mne.io.RawArray(samples.T * 1e-6, info, verbose=False).save(path, verbose=False)
        options["path"] = path.name
    rec = receive(tmp_path, adapter, options)
    rows = drain(rec)
    kinds = [row["type"] for row in rows]
    assert kinds[0] == "header" and kinds[-2:] == ["end", STATUS]
    assert rows[-1]["status"] == "closed" and rec.stats()["ended_streams"] == 1
    assert "frame" in kinds and "hypothesis" in kinds and "trust_decision" not in kinds
    path = tmp_path / "result.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows[:-1]))
    assert not check_file(path).failures("trust-ready")


def test_segment_evidence_independent_of_acquisition_chunk_size(tmp_path):
    mne = pytest.importorskip("mne")
    path = tmp_path / "chunks_raw.fif"
    samples = np.random.default_rng(7).normal(size=(16, 1000)) * 1e-6
    mne.io.RawArray(samples, mne.create_info(16, 250, "eeg"), verbose=False).save(path, verbose=False)
    def evidence(step):
        rec = receive(tmp_path, "mne-raw", {**MODEL, "path": path.name})
        rec.source._step = step
        return [row for row in drain(rec) if row["type"] in ("frame", "hypothesis", "segment_end")]

    small = evidence(7)
    assert sum(row["type"] == "hypothesis" for row in small) >= 4
    assert evidence(1000) == small


def test_reader_packet_gap_cuts_open_segment(tmp_path):
    path = tmp_path / "OpenBCI-RAW-gap.txt"
    _write_gui(path, ch=16)
    _edit_rows(path, drop=[175])
    rec = receive(tmp_path, "openbci-gui", {**MODEL, "path": path.name})
    rows = drain(rec)
    assert rows[-1]["status"] == "lost" and rec.stats()["cut_streams"] == 1
    assert not any(r["type"] in ("end", "hypothesis") for r in rows)


@pytest.mark.parametrize("fault", ["alternate", "fraction", "out_of_range", "ambiguous_board"])
def test_openbci_requires_consistent_packet_evidence(tmp_path, fault):
    path = tmp_path / "OpenBCI-RAW-generated.txt"
    _write_gui(path, ch=16)
    if fault == "alternate":
        _edit_rows(path, drop=range(1, 500, 2))
    elif fault == "fraction":
        _edit_rows(path, index=lambda i: i % 256 + .2)
    elif fault == "out_of_range":
        _edit_rows(path, index=lambda i: i)
    else:
        path.write_text("%Board = Cyton+Daisy\n" + path.read_text())
    rec = DeviceReceiver("generated", "openbci-gui", lambda _: None, base_dir=tmp_path,
                         options={**MODEL, "path": path.name})
    with pytest.raises(ConfigError):
        rec.start()
    assert rec.counts["streams"] == 0 and not rec.buffer.getvalue()


def test_declared_daisy_stride_two_with_wrap(tmp_path):
    from fidetype.live.model import fit_model

    path = tmp_path / "OpenBCI-RAW-daisy.txt"
    _write_gui(path, ch=16, fs=125, board="OpenBCI_GUI$BoardCytonSerialDaisy")
    _edit_rows(path, index=lambda i: 2 * i % 256)
    card = {"name": "fixture", "version": "1", "sample_rate": 125, "channels": 16,
            "window": {"pre_s": .04, "post_s": .04, "n_sub": 1}}
    model = fit_model([np.random.default_rng(7).normal(size=(96, 16))], [np.arange(96) % 32], card)
    _, model_path = model.save(tmp_path / "fixture")
    rows = drain(receive(tmp_path, "openbci-gui", {**MODEL, "model": model_path.name, "path": path.name}))
    assert rows[0]["meta"]["openbci.samples_lost"] == 0
    assert any(r["type"] == "hypothesis" for r in rows)
    assert rows[-1]["status"] == "closed"


def test_speller_selection(tmp_path):
    rec = receive(tmp_path, "bci2000-speller", {"port": 0, "decoder_version": "fixture"})
    try:
        header, = rec.poll(0)
        assert header[1]["meta"]["decoder.version"] == "fixture"
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            sender.sendto(b"P3Speller_Output <command>\r\n", rec.sock.getsockname())
            assert not rec.poll(.5)
            sender.sendto(b"P3Speller_Output fixture\r\n", rec.sock.getsockname())
            hyp, boundary = rec.poll(.5)
            assert hyp[1]["nbest"][0]["text"] == "fixture" and boundary[1]["type"] == "segment_end"
        assert rec.finish()[0][1]["status"] == "lost"
        assert rec.finish() == [] and rec.sock.fileno() == -1
    finally:
        rec.stop()


@pytest.mark.parametrize("profile", [False, True])
def test_brainflow_acquisition_and_early_stop(tmp_path, monkeypatch, profile):
    clock = [1000.]
    board = brainflow_bridge.FakeBoard(n_eeg=16, clock=lambda: clock[0])
    monkeypatch.setattr(brainflow_bridge, "open_board", lambda *args: (board, board.descr))
    if profile:
        from fidetype.devices import connect

        monkeypatch.setattr(connect, "board_id", lambda p: -1)
        rec = receive(tmp_path, "consumer-devices-brainflow", {**MODEL, "profile": "brainflow-synthetic"})
    else:
        rec = receive(tmp_path, "brainflow", {**MODEL, "board_id": -1})
    try:
        assert rec.poll(0)[0][1]["meta"]["brainflow.board_name"] == "Fake"
        for _ in range(12):
            clock[0] += .05
            rec.poll(0)
        assert board.n > 0 and board.started
        assert rec.finish()[0][1]["status"] == "lost" and not board.started
    finally:
        rec.stop()


@pytest.mark.parametrize("adapter", ["brainflow", "consumer-devices-brainflow"])
def test_brainflow_clock_jump_cuts_before_decode(tmp_path, monkeypatch, adapter):
    clock = [2_000_000_000.]
    board = brainflow_bridge.FakeBoard(n_eeg=16, clock=lambda: clock[0])
    monkeypatch.setattr(brainflow_bridge, "open_board", lambda *args: (board, board.descr))
    options = {"board_id": -1}
    if adapter == "consumer-devices-brainflow":
        from fidetype.devices import connect

        monkeypatch.setattr(connect, "board_id", lambda profile: -1)
        options = {"profile": "brainflow-synthetic"}
    rec = receive(tmp_path, adapter, {**MODEL, **options})
    try:
        bridge = rec.source.bridge
        rec.poll(0)  # header
        clock[0] += .5
        assert any(event["type"] == "frame" for _, event in rec.poll(0))
        board.n += 250  # skip a second of samples while advancing the board clock
        clock[0] += 1.25
        (_, cut), = rec.poll(0)
        assert bridge.stats.jumps == 1
        assert cut["type"] == STATUS and cut["status"] == "lost"
        assert not board.started and rec.counts["cut_streams"] == 1
        assert rec.poll(0) == rec.finish() == []
    finally:
        rec.stop()


def test_pinned_copytask_replay(tmp_path, monkeypatch):
    path = tmp_path / "t15_copyTask.pkl"
    data = synthetic_dict(2)
    path.write_bytes(pickle.dumps(data, protocol=4))
    opts = {"path": path.name, "trial": 1}
    with pytest.raises(ConfigError) as failure:
        receive(tmp_path, "b2t25", opts)
    assert "SHA-256" in str(failure.value.__cause__)
    monkeypatch.setattr(b2t25, "DRYAD_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    rows = drain(receive(tmp_path, "b2t25", opts))
    native = b2t25.trial_stream(b2t25.load_copytask(path)[1])
    assert rows[0]["meta"] == native.meta and rows[-1]["status"] == "closed"
    np.testing.assert_allclose([row["t"] for row in rows if row["type"] == "frame"], native.frame_times)
    assert data["cue_sentence"][1] not in json.dumps(rows)


@pytest.mark.parametrize("adapter", ["kt-semg", "toronto-semg", "emg2qwerty"])
def test_emg_recordings_keep_dataset_terms(tmp_path, adapter):
    from fidetype.live.model import fit_model
    from test_adapter_kt_semg import _write_csv
    from test_adapter_toronto_semg import write_rhd

    rng = np.random.default_rng(43)
    card = {"name": "fixture", "version": "1", "sample_rate": 2000, "channels": 32,
            "window": {"pre_s": .04, "post_s": .04, "n_sub": 1}}
    model = fit_model([rng.normal(size=(96, 32))], [np.arange(96) % 32], card)
    _, model_path = model.save(tmp_path / "matched")
    if adapter == "kt-semg":
        path = tmp_path / "generated.csv"
        _write_csv(path, rng.normal(size=(1024, 32)))
    elif adapter == "toronto-semg":
        path = tmp_path / "generated.rhd"
        write_rhd(path, np.full((32, 1024), 32768, dtype=np.uint16))
    else:
        from test_adapter_emg2qwerty import _write_session

        path = tmp_path / "generated.h5"
        _write_session(path, n_prompts=1)
    rows = drain(receive(tmp_path, adapter, {"model": model_path.name, "segment_s": .25, "path": path.name}))
    meta = rows[0]["meta"]
    assert meta["data.research_only"] is (adapter == "emg2qwerty")
    assert meta["decoder.weights_sha256"] == model.weights_sha256
    assert any(row["type"] == "frame" for row in rows)
    assert rows[-1]["status"] == "closed"


def test_spanish_decoder_segment_preserves_restrictions(tmp_path):
    from fidetype.adapters import spanishbcbl_meg as meg

    values = np.full((4, len(meg.VOCAB)), -np.log(len(meg.VOCAB)))
    np.save(tmp_path / "segment.npy", values)
    rows = drain(receive(tmp_path, "spanishbcbl-meg", dict(path="segment.npy", frame_period_s=.04,
                         subject="generated", session="fixture", run_name="synthetic", checkpoint="generated")))
    assert rows[0]["meta"]["data.research_only"] is True
    assert rows[0]["meta"]["decoder.causal"] is False
    np.testing.assert_allclose([row["log_probs"] for row in rows if row["type"] == "frame"], values)
    assert rows[-1]["status"] == "closed"


def test_paced_replay_preserves_order_across_timeout_and_stop(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fidetype.collector import device_receiver
    from fidetype.adapters import spanishbcbl_meg as meg

    clock = [42.]
    def advance(dt):
        clock[0] += dt

    monkeypatch.setattr(device_receiver, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=advance))
    path = tmp_path / "segment.npy"
    np.save(path, np.full((3, len(meg.VOCAB)), -np.log(len(meg.VOCAB))))
    cfg = dict(path=path.name, frame_period_s=1., subject="fixture", session="s", run_name="r",
               checkpoint="generated", speed=2.)
    rec = receive(tmp_path, "spanishbcbl-meg", cfg)
    try:
        assert rec.poll(0)[0][1]["type"] == "header"
        assert rec.poll(0)[0][1]["t"] == 0.
        assert rec.poll(.1) == [] and clock[0] == pytest.approx(42.1)
        advance(.41)
        assert rec.poll(0)[0][1]["t"] == 1.
        assert not rec.poll(0) and rec.finish()[0][1]["status"] == "lost"
        assert rec.stats()["items"] == 3 and not rec.poll(1)
    finally:
        rec.stop()


def test_handwriting_uses_native_closed_loop_trial(tmp_path, monkeypatch):
    from fidetype.adapters import willett_handwriting as wh
    from fidetype.conformance.producers import synthetic_willett_session

    source = synthetic_willett_session(seed=4, n_trials=3)
    def load(path):
        assert path == tmp_path / "generated.mat"
        return source

    monkeypatch.setattr(wh, "load_sentences", load)
    index = source.closed_loop_trials()[0]
    rows = drain(receive(tmp_path, "willett-handwriting", {"path": "generated.mat", "trial": index}))
    native = wh.trial_stream(source, index)
    assert rows[0]["meta"] == native.meta
    assert sum(row["type"] == "frame" for row in rows) == native.n_frames
    assert source.intended_text[index] not in json.dumps(rows)


@pytest.mark.parametrize("adapter", ["openvibe-lsl", "lsl-signal-source", "consumer-devices-lsl"])
@pytest.mark.parametrize("licence,flag,expected", [("CC BY-NC 4.0", "false", "CC-BY-NC-4.0"),
                                                  ("CC0-1.0", "true", "CC0-1.0"),
                                                  ("private-licence-canary", "false", "LicenseRef-unknown")])
def test_lsl_numeric_samples_and_lost_status(tmp_path, monkeypatch, adapter, licence, flag, expected):
    from fidetype.adapters.lsl import ScriptedInlet
    from fidetype.live import sources
    from test_live_reconnect import _sig_info

    info = _sig_info()
    info.fidetype.update({"brainflow.serial_number": "private-board-canary",
                          "fidetype.replay.path": "private-file-canary",
                          "data.licence": licence, "data.research_only": flag})
    inlet = ScriptedInlet(info, [(np.zeros((180, 16)).tolist(), (1 + np.arange(180) / 250).tolist()), "lost"])
    source_type = sources.LSLSource
    opts = {**MODEL, "stream_name": "fixture"}
    if adapter == "consumer-devices-lsl":
        from fidetype.devices import connect

        open_profile = connect.open_source
        def open_generated_profile(profile, *, trial_s, stream_name):
            assert stream_name == "fixture" and trial_s == 0
            return open_profile(profile, inlet=inlet)

        monkeypatch.setattr(connect, "open_source", open_generated_profile)
        opts["profile"] = "generic-lsl-emg"
    else:
        def open_generated(**options):
            assert options == {"name": "fixture", "markers": "none", "max_reconnects": 0}
            return source_type(inlet=inlet, markers="none", max_reconnects=0)

        monkeypatch.setattr(sources, "LSLSource", open_generated)
    rows = drain(receive(tmp_path, adapter, opts))
    assert rows[0]["meta"]["data.research_only"] is True
    assert rows[0]["meta"]["data.licence"] == expected
    header = json.dumps(rows[0])
    for private in ("brainflow.serial_number", "fidetype.replay.path", "private-board-canary",
                    "private-file-canary", "private-licence-canary"):
        assert private not in header
    assert "frame" in [r["type"] for r in rows]
    assert rows[-1]["status"] == "lost" and not any(r["type"] == "end" for r in rows)


@pytest.mark.parametrize(("adapter", "opts"), [
    ("imaginary", {}), ("edf", {"path": "x"}), ("brainflow", {**MODEL, "board_id": True}),
    ("openvibe-lsl", {**MODEL, "stream_name": ""}), ("willett-handwriting", {"path": "x", "trial": -1}),
    ("consumer-devices-lsl", {**MODEL, "profile": "invalid"}), ("synthetic-typist", {**MODEL, "other": 1}),
])
def test_invalid_configuration_before_acquisition(adapter, opts):
    with pytest.raises(ConfigError):
        validate_device(adapter, opts)
