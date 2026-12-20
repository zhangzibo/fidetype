"""Only generated samples. All file playback uses BrainFlow's actual native reader."""

import json
from pathlib import Path

import numpy as np
import pytest

shim = pytest.importorskip("brainflow.board_shim")
DataFilter = pytest.importorskip("brainflow.data_filter").DataFilter
from fidetype.ghost.io import boards


def _generated(path, master, count=20):
    desc = shim.BoardShim.get_board_descr(master)
    samples = np.zeros((desc["num_rows"], count))
    i = np.arange(count)
    samples[desc["timestamp_channel"]] = 10 + i / desc["sampling_rate"]
    samples[desc["eeg_channels"]] = np.arange(len(desc["eeg_channels"]))[:, None] * 100 - i
    samples[desc["marker_channel"], [0, 1, 2, 3, 4, 5, -1]] = [1, 1.5, 2, -1, 3, 42, 1]
    DataFilter.write_file(samples, str(path), "w")
    return samples, desc


@pytest.fixture
def trace(monkeypatch):
    """Observe the real sessions without substituting their input or output."""
    calls = []
    for method in ("prepare_session", "config_board", "start_stream", "stop_stream", "release_session"):
        original = getattr(shim.BoardShim, method)

        def record(self, *args, _method=method, _original=original, **kwargs):
            calls.append((_method, self.board_id, json.loads(self.input_json), args))
            return _original(self, *args, **kwargs)

        monkeypatch.setattr(shim.BoardShim, method, record)
    return calls


def test_synthetic_acquisition(trace):
    eeg, fs, names, markers = boards.board_recording(seconds=0.16)
    desc = shim.BoardShim.get_board_descr(-1)
    assert fs == float(desc["sampling_rate"])
    assert names == tuple(desc["eeg_names"].split(","))
    assert eeg.shape == (len(names), int(fs * 0.16))
    assert np.isfinite(eeg).all() and np.ptp(eeg) > 0
    assert markers == [(5, "ai_action"), (10, "screen_change"), (15, "key_press")]
    assert [(method, board) for method, board, _, _ in trace] == [
        ("prepare_session", -1), ("start_stream", -1), ("stop_stream", -1), ("release_session", -1)
    ]


@pytest.mark.parametrize("master", [-1, 0, 1])
def test_playback_uses_master_layout_and_original_indices(tmp_path, trace, capfd, master):
    path = tmp_path / "generated recording.tsv"
    samples, desc = _generated(path, master)
    eeg, fs, names, markers = boards.board_recording(path, master_id=master, seconds=0.25)
    assert fs == desc["sampling_rate"]
    assert isinstance(names, tuple) and len(names) == len(set(names)) == eeg.shape[0]
    assert all(names)
    np.testing.assert_array_equal(eeg, samples[desc["eeg_channels"]])
    assert markers == [(0, "ai_action"), (2, "screen_change"), (4, "key_press"), (19, "ai_action")]
    assert all(board == shim.BoardIds.PLAYBACK_FILE_BOARD for _, board, _, _ in trace)
    expected = shim.BrainFlowInputParams()
    expected.file = str(path.resolve())
    expected.master_board = master
    assert trace[0][2] == json.loads(expected.to_json())
    assert [call[0] for call in trace] == [
        "prepare_session", "config_board", "config_board", "start_stream", "stop_stream", "release_session"
    ]
    assert [call[3] for call in trace[1:3]] == [("loopback_false",), ("old_timestamps",)]
    out, err = capfd.readouterr()
    assert path.name not in out + err


def test_bounded_prefix_excludes_later_markers(tmp_path):
    path = tmp_path / "generated.tsv"
    samples, desc = _generated(path, -1, count=100)
    eeg, _, _, markers = boards.board_recording(path, seconds=0.04)
    np.testing.assert_array_equal(eeg, samples[desc["eeg_channels"], :10])
    assert markers == [(0, "ai_action"), (2, "screen_change"), (4, "key_press")]


def test_file_with_no_known_codes_gets_no_demo_markers(tmp_path):
    path = tmp_path / "generated.tsv"
    samples, desc = _generated(path, -1)
    samples[desc["marker_channel"]] = 1.9
    DataFilter.write_file(samples, str(path), "w")
    assert boards.board_recording(path, seconds=0.1)[3] == []


def test_never_pair_markers_with_shifted_samples(tmp_path, monkeypatch, trace):
    path = tmp_path / "generated.tsv"
    _generated(path, -1)
    original = shim.BoardShim.get_board_data

    def drop_first(board, count):
        return original(board, count)[:, 1:]

    monkeypatch.setattr(shim.BoardShim, "get_board_data", drop_first)
    with pytest.raises(ValueError, match="timestamps"):
        boards.board_recording(path, seconds=0.1)
    assert trace[-1][:2] == ("release_session", -3)


def test_synthetic_replay_uses_both_boards_and_removes_file(trace, capfd):
    eeg, fs, names, markers = boards.synthetic_replay()
    assert eeg.shape == (len(names), 500) and fs == 250
    assert np.isfinite(eeg).all() and np.ptp(eeg) > 0
    assert markers == [(62, "ai_action"), (124, "screen_change"), (186, "key_press")]
    assert [(method, board) for method, board, _, _ in trace if method.endswith("session")] == [
        ("prepare_session", -1), ("release_session", -1),
        ("prepare_session", -3), ("release_session", -3),
    ]
    params = trace[-1][2]
    assert params["master_board"] == -1
    path = Path(params["file"])
    assert not path.parent.exists()
    out, err = capfd.readouterr()
    assert path.parent.name not in out + err


@pytest.mark.parametrize("failure", ["config_board", "start_stream", "get_board_data_count", "get_board_data"])
def test_release_and_temporary_cleanup_on_failure(monkeypatch, trace, failure):
    original = getattr(shim.BoardShim, failure)

    def fail_playback(self, *args, **kwargs):
        if self.board_id == -3:
            raise RuntimeError("injected failure")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(shim.BoardShim, failure, fail_playback)
    with pytest.raises(RuntimeError, match="injected"):
        boards.synthetic_replay(0.08)
    assert trace[-1][:2] == ("release_session", -3)
    assert not Path(trace[-1][2]["file"]).parent.exists()
    stops = [board for method, board, _, _ in trace if method == "stop_stream"]
    assert stops == ([-1] if failure in {"config_board", "start_stream"} else [-1, -3])


@pytest.mark.parametrize("seconds", [0, -1, 31, float("nan"), float("inf"), True, "2"])
def test_invalid_duration_before_session(trace, seconds):
    with pytest.raises(ValueError):
        boards.board_recording(seconds=seconds)
    assert not trace


def test_timeout_releases_board(monkeypatch, trace):
    def no_samples(board, count):
        return np.empty((32, 0))

    monkeypatch.setattr(shim.BoardShim, "get_board_data", no_samples)
    with pytest.raises(TimeoutError):
        boards.board_recording(seconds=0.04)
    assert trace[-1][:2] == ("release_session", -1)


def test_reject_nonlocal_paths_and_device_options(tmp_path, trace):
    for path in [tmp_path, tmp_path / "missing.tsv", Path("https://invalid/stream"), Path("//host/share/test")]:
        with pytest.raises(ValueError, match="local BrainFlow file") as exc:
            boards.board_recording(path)
        assert str(path) not in str(exc.value)
    for master in (-3, -2, 0, True, 1.0):
        with pytest.raises(ValueError):
            boards.board_recording(master_id=master)
    with pytest.raises(TypeError):
        boards.board_recording(serial_port="unused")
    assert not trace


def test_reject_wrong_layout_and_long_native_wait(tmp_path, trace):
    path = tmp_path / "generated.tsv"
    samples, desc = _generated(path, -1)
    with pytest.raises(ValueError, match="selected master"):
        boards.board_recording(path, master_id=0)
    samples[desc["timestamp_channel"], 10:] += 100
    DataFilter.write_file(samples, str(path), "w")
    with pytest.raises(ValueError, match="gap"):
        boards.board_recording(path, seconds=0.04)
    assert not trace
