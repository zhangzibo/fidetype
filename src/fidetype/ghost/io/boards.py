"""Bounded BrainFlow acquisition from the synthetic board or a local playback file."""

from __future__ import annotations

import math
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
import time

import numpy as np

Recording = tuple[np.ndarray, float, tuple[str, ...], list[tuple[int, str]]]
_MARKERS = {1: "ai_action", 2: "screen_change", 3: "key_press"}


def _local_file(path: Path) -> Path:
    def local(p: Path) -> bool:
        win = PureWindowsPath(p)
        return not win.drive.startswith("\\") and ":" not in str(win)[len(win.drive):]

    if isinstance(path, Path) and local(path):
        try:
            resolved = path.resolve(strict=True)
            if local(resolved) and resolved.is_file():
                return resolved
        except (OSError, ValueError, RuntimeError):
            pass
    raise ValueError("expected an existing local BrainFlow file")


def _playback_prefix(
    path: Path, desc: dict, limit: int, seconds: float
) -> tuple[list[float], list[tuple[int, str]]]:
    # BrainFlow overwrites recorded markers with its live marker queue. Keep
    # their original indices and verify alignment against old_timestamps.
    stamps: list[float] = []
    markers = []
    # Check through the acquisition deadline, including a lookahead because
    # stop_stream waits for the native reader's current inter-sample sleep.
    capacity = 2 * (limit + 2 * desc["sampling_rate"])
    with path.open("rb") as stream:
        for i in range(capacity):
            line = stream.readline(65537)
            if not line:
                break
            if len(line) > 65536:
                raise ValueError("oversized BrainFlow sample")
            try:
                row = list(map(float, line.split(b"\t")))
            except ValueError:
                raise ValueError("invalid BrainFlow sample") from None
            if len(row) != desc["num_rows"] or not all(map(math.isfinite, row)):
                raise ValueError("invalid sample for the selected master board")
            stamp = row[desc["timestamp_channel"]]
            if stamps and abs(stamp - stamps[-1]) > 1.0:
                raise ValueError("playback timestamp gap exceeds one second")
            stamps.append(stamp)
            kind = _MARKERS.get(row[desc["marker_channel"]])
            if kind is not None and i < limit:
                markers.append((i, kind))
            if stamp - stamps[0] > seconds + 1:
                break
        else:
            if stream.peek(1):
                raise ValueError("playback rate exceeds the bounded sample buffer")
    if not stamps:
        raise ValueError("empty BrainFlow recording")
    return stamps, markers


def _collect(board, playback: bool, capacity: int, limit: int, seconds: float) -> np.ndarray:
    board.prepare_session()
    try:
        if playback:
            board.config_board("loopback_false")
            board.config_board("old_timestamps")
        board.start_stream(capacity)
        try:
            deadline = time.monotonic() + seconds + 0.5
            while board.get_board_data_count() < limit and time.monotonic() < deadline:
                time.sleep(0.005)
        finally:
            board.stop_stream()
        return board.get_board_data(limit)
    finally:
        board.release_session()


def _capture(
    path: Path | None, master_id: int, seconds: float
) -> tuple[np.ndarray, dict, list[tuple[int, str]]]:
    from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams  # type: ignore[import-not-found]

    if type(seconds) not in (int, float) or not 0 < seconds <= 30:
        raise ValueError("seconds must be in (0, 30]")
    if isinstance(master_id, bool) or not isinstance(master_id, int) or master_id < -1:
        raise ValueError("invalid master board")
    if path is None and master_id != -1:
        raise ValueError("a master board requires a local playback file")

    # Native preparation logs the complete input parameters, including paths.
    BoardShim.disable_board_logger()
    desc = BoardShim.get_board_descr(BoardIds(master_id).value)
    if not desc.get("eeg_channels"):
        raise ValueError("master board has no EEG channels")
    fs = desc["sampling_rate"]
    limit = max(1, int(seconds * fs))
    params = BrainFlowInputParams()
    if path is None:
        board_id = BoardIds.SYNTHETIC_BOARD.value
        capacity = limit + fs
    else:
        path = _local_file(path)
        try:
            stamps, markers = _playback_prefix(path, desc, limit, seconds)
        except OSError:
            raise ValueError("cannot read local BrainFlow file") from None
        limit = min(limit, len(stamps))
        capacity = len(stamps) + fs
        board_id = BoardIds.PLAYBACK_FILE_BOARD.value
        params.master_board = master_id
        params.file = str(path)

    samples = _collect(BoardShim(board_id, params), path is not None, capacity, limit, seconds)
    count = samples.shape[1]
    if not count:
        raise TimeoutError("BrainFlow returned no samples")
    if path is None:
        # Give the demo repeatable sample offsets with room for a post-marker epoch.
        markers = []
        for code, kind in _MARKERS.items():
            index = count // 8 + (code - 1) * max(1, count // 8)
            if index < count:
                samples[desc["marker_channel"], index] = code
                markers.append((index, kind))
    else:
        if not np.array_equal(samples[desc["timestamp_channel"]], stamps[:count]):
            raise ValueError("BrainFlow playback samples do not match recorded timestamps")
        markers = [(i, kind) for i, kind in markers if i < count]
    return samples, desc, markers


def board_recording(path: Path | None = None, *, master_id: int = -1, seconds: float = 2.0) -> Recording:
    """Return EEG in microvolts (channels by samples), Hz, names and zero-based markers.

    Read up to 30 seconds. A local BrainFlow file uses the master's default
    preset and tab-separated BrainFlow rows. Reject gaps over one second in
    the playback prefix. Codes 1, 2 and 3 mean ai_action, screen_change and key_press.
    Ignore all other codes. With no file, generate EEG and add demo markers.
    This disables the process-wide BrainFlow board logger to keep paths private.
    """
    samples, desc, markers = _capture(path, master_id, seconds)
    channels = desc["eeg_channels"]
    names = tuple(name.strip() for name in desc.get("eeg_names", "").split(","))
    if len(names) != len(channels) or not all(names) or len(set(names)) != len(names):
        names = tuple(f"EEG{i + 1}" for i in range(len(channels)))
    return samples[channels], float(desc["sampling_rate"]), names, markers


def synthetic_replay(seconds: float = 2.0) -> Recording:
    """Generate a temporary BrainFlow recording and read it once through playback."""
    from brainflow.data_filter import DataFilter  # type: ignore[import-not-found]

    samples, _, _ = _capture(None, -1, seconds)
    try:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.tsv"
            DataFilter.write_file(samples, str(path), "w")
            return board_recording(path, master_id=-1, seconds=seconds)
    except TimeoutError:
        raise
    except OSError:
        raise RuntimeError("cannot create or clean up synthetic playback") from None
