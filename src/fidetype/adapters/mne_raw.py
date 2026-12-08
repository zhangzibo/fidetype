"""Replay an MNE Raw object as a chunked signal source. MNE is optional."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
import math
from operator import index
from typing import TYPE_CHECKING

import numpy as np

from fidetype.live.sources import Chunk
from fidetype.live.synthetic import KEYPRESS, SEGMENT_END

if TYPE_CHECKING:
    from mne.io import BaseRaw


ADAPTER_INFO = {
    "id": "mne-raw", "kind": "dataset-reader", "signal": "any", "status": "tested",
    "target": "An in-process MNE Raw recording, replayed in sample order",
    "licence": "Adapter Apache-2.0. MNE-Python BSD-3-Clause. Each recording has its own terms.",
    "extra": "data", "docs": "docs/mne-raw.md",
    "tests": ["tests/test_adapter_mne_raw.py", "tests/test_adapter_mne_raw_edf.py"],
    "support": "replay-only", "transport": ["in-process"],
    "real_data_evidence": ["tests/test_adapter_mne_raw_edf.py"],
    "test_covers": "Generated RawArray replay and one public PhysioNet resting EEG recording. "
                   "The disk-backed check compares samples and times and reads back the decoder's NTS output.",
    "frame_clock": "Raw sample times use first_samp, sample index and recording rate. The live guard "
                   "receives n-best text.",
    "limits": "Continuous offline recordings. Real-file evidence covers EEG only. The fixture decoder "
              "checks interoperability. Hardware and typing performance have not been tested.",
}

# MNE get_data() supplies calibrated samples in these internal units.
_SENSORS = {
    "eeg": ("eeg", "V"), "ecog": ("ecog", "V"), "emg": ("emg", "V"),
    "seeg": ("other", "V"), "dbs": ("other", "V"),
    "mag": ("meg", "T"), "grad": ("meg", "T/m"),
    "hbo": ("fnirs", "mol/L"), "hbr": ("fnirs", "mol/L"),
    "fnirs_od": ("fnirs", "OD"), "fnirs_cw_amplitude": ("fnirs", "V"),
    "ecg": ("other", "V"), "eog": ("other", "V"), "stim": ("other", "a.u."),
}


class MNERawSource:
    """Read bounded slices from a borrowed Raw object without pacing or preloading.

    `channels` selects channel names in output order. By default all channels
    are selected. Each chunk uses the original sample clock, in seconds.
    """

    def __init__(self, raw: BaseRaw, *, channels: Sequence[str] | None = None,
                 chunk_samples: int = 256) -> None:
        from mne.io import BaseRaw
        from mne.io.constants import FIFF

        if not isinstance(raw, BaseRaw):
            raise TypeError("raw must be an mne.io.BaseRaw instance")
        if isinstance(chunk_samples, bool) or index(chunk_samples) < 1:
            raise ValueError("chunk_samples must be a positive integer")
        if isinstance(channels, str):
            raise TypeError("channels must be a sequence of channel names")
        labels = list(raw.ch_names if channels is None else channels)
        if not labels or len(set(labels)) != len(labels) or not set(labels) <= set(raw.ch_names):
            raise ValueError("select one or more distinct channel names present in Raw")
        self._picks = [raw.ch_names.index(name) for name in labels]
        types = raw.get_channel_types(picks=self._picks)
        # MNE's optical_density() changes the channel type and values but keeps
        # the amplitude channel's FIFF voltage code. A new OD RawArray uses NONE.
        expected = {"V": (FIFF.FIFF_UNIT_V,), "T": (FIFF.FIFF_UNIT_T,), "T/m": (FIFF.FIFF_UNIT_T_M,),
                    "mol/L": (FIFF.FIFF_UNIT_MOL,), "OD": (FIFF.FIFF_UNIT_NONE, FIFF.FIFF_UNIT_V)}
        units = []
        for kind, pick in zip(types, self._picks):
            if kind == "misc" and raw.info["chs"][pick]["unit"] == FIFF.FIFF_UNIT_NONE:
                units.append("a.u.")
                continue
            if kind not in _SENSORS:
                raise ValueError(f"unsupported MNE channel type {kind!r}; select supported channels")
            unit = _SENSORS[kind][1]
            if unit in expected and raw.info["chs"][pick]["unit"] not in expected[unit]:
                raise ValueError(f"unexpected MNE physical unit for channel type {kind!r}")
            units.append(unit)
        modalities = {_SENSORS[k][0] if k in _SENSORS else "other" for k in types}
        self._fs = float(raw.info["sfreq"])
        self._raw = raw
        self._step = index(chunk_samples)
        self._pos = 0
        self._end = int(raw.n_times)
        self._first = int(raw.first_samp)
        begin = self._first / self._fs
        end = (self._first + self._end) / self._fs
        # MNE rounds annotation times to microseconds when attaching or cropping them.
        tolerance = 0.5e-6 + max(math.ulp(begin), math.ulp(end))
        self._markers: deque[tuple[float, str]] = deque()
        for onset, label, scope in zip(raw.annotations.onset, raw.annotations.description, raw.annotations.ch_names):
            if scope and set(scope).isdisjoint(labels):
                continue
            if label.lower() in {"bad boundary", "edge boundary", "bad_acq_skip"}:
                raise ValueError("replay each continuous Raw span separately")
            if label in {KEYPRESS, SEGMENT_END} and begin - tolerance <= onset <= end + tolerance:
                self._markers.append((min(end, max(begin, float(onset))), str(label)))
        self.info = {
            "name": "mne-raw", "sample_rate": self._fs, "channels": len(labels),
            "channel_labels": labels, "channel_units": units, "channel_types": types,
            "modality": modalities.pop() if len(modalities) == 1 else "other",
            "meta": {"fidetype.replay": "mne-raw"},
        }

    def start(self) -> None:
        """A recording is ready to poll immediately."""

    def poll(self, timeout: float = 0.05) -> Chunk | None:
        if self._pos >= self._end:
            return None
        stop = min(self._pos + self._step, self._end)
        data = self._raw.get_data(picks=self._picks, start=self._pos, stop=stop)
        if np.iscomplexobj(data):
            raise ValueError("MNE replay needs real-valued samples")
        times = (self._first + np.arange(self._pos, stop, dtype=np.int64)) / self._fs
        markers = []
        limit = (self._first + stop) / self._fs
        while self._markers and (self._markers[0][0] < limit or
                                 (stop == self._end and self._markers[0][0] == limit)):
            markers.append(self._markers.popleft())
        self._pos = stop
        return Chunk(np.ascontiguousarray(data.T, dtype=np.float32), times, markers)

    def close(self) -> None:
        """End replay. The caller owns the Raw object's lifetime."""
        self._pos = self._end
