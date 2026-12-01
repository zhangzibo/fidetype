"""Plug a :class:`~fidetype.signal.stages.Pipeline` into the live signal path.

:class:`ProcessedSource` wraps any ``fidetype live`` source
(:class:`~fidetype.live.sources.LSLSource`, :class:`~fidetype.live.sources.BrainFlowSource`,
:class:`~fidetype.live.sources.ArraySource`, ...). It has the same interface
(``info``, ``start()``, ``poll(timeout)``, ``close()``), so it goes wherever
a source goes. Each chunk passes through the pipeline; markers, ``lost`` and
``gap`` pass through unchanged. After a gap or a lost stream the pipeline
starts again from a clean state (``reset_on_gap``), because a filter must
not join two signals across a hole.

:func:`open_processed` opens a device profile from :mod:`fidetype.devices`
and wraps it with the preset that fits (or the one you name).

Time stamps: output sample ``n`` gets the time of the last input sample it
uses (:meth:`Pipeline.src_index`), so a resampled stream keeps the clock of
the source.

The collector works on decoded events (text and scores), not on raw
samples, so the pipeline runs before the decoder, here, and not in the
collector.

Our own code (Apache-2.0).
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

from fidetype.signal.presets import preset, preset_for_profile
from fidetype.signal.stages import FlagReport, Pipeline

__all__ = ["ProcessedSource", "open_processed"]


class ProcessedSource:
    """A live source whose samples pass through ``pipeline`` (module docstring).

    ``on_flags``: called with each list of new :class:`FlagReport` objects;
    they are also kept in :attr:`flag_reports`.
    """

    def __init__(self, source: Any, pipeline: Pipeline, *, reset_on_gap: bool = True,
                 on_flags: Callable[[list[FlagReport]], None] | None = None) -> None:
        info = source.info
        if int(info["channels"]) != pipeline.channels or abs(float(info["sample_rate"]) - pipeline.fs) > 1e-6:
            raise ValueError(f"pipeline is for {pipeline.channels} channels at {pipeline.fs:g} Hz; the source sends "
                             f"{info['channels']} channels at {info['sample_rate']:g} Hz")
        self.source, self.pipeline = source, pipeline
        pipeline.reset()  # a new stream starts from a clean state
        self.reset_on_gap, self.on_flags = reset_on_gap, on_flags
        self.flag_reports: list[FlagReport] = []
        self.info = dict(info)
        self.info["sample_rate"] = pipeline.fs_out
        self.info["channels"] = pipeline.channels_out
        self.info["meta"] = dict(info.get("meta") or {})
        self.info["meta"]["fidetype.signal.pipeline"] = pipeline.name
        self.info["signal_pipeline"] = pipeline.describe()
        self._nin = 0
        self._nout = 0

    def start(self) -> None:
        self.source.start()

    def close(self) -> None:
        self.source.close()

    def _restart(self) -> None:
        self.pipeline.reset()
        self._nin = self._nout = 0

    def poll(self, timeout: float = 0.05) -> Any:
        ch = self.source.poll(timeout)
        if ch is None:
            return None
        if self.reset_on_gap and ch.gap is not None:
            self._restart()
        x = np.asarray(ch.samples, dtype=np.float64)
        times = np.asarray(ch.times, dtype=np.float64)
        y = self.pipeline.process(x.reshape(-1, self.pipeline.channels))
        start = self._nin
        self._nin += x.shape[0]
        if y.shape[0]:
            src = np.array([self.pipeline.src_index(self._nout + k) for k in range(y.shape[0])]) - start
            t = times[np.clip(src, 0, max(len(times) - 1, 0))] if len(times) else np.zeros(y.shape[0])
        else:
            t = np.zeros(0)
        self._nout += y.shape[0]
        new = self.pipeline.flags()
        if new:
            self.flag_reports += new
            if self.on_flags:
                self.on_flags(new)
        ch.samples = y.astype(np.float32)
        ch.times = t
        if self.reset_on_gap and ch.lost:
            self._restart()
        return ch


def open_processed(profile: Any, preset_name: str | None = None, *, fs: float | None = None,
                   channels: int | None = None, preset_options: dict[str, Any] | None = None,
                   reset_on_gap: bool = True, **connect: Any) -> ProcessedSource:
    """Open device profile ``profile`` (see :func:`fidetype.devices.connect.open_source`) with a preset.

    ``preset_name``: a name from :data:`fidetype.signal.PRESETS`, or ``None``
    for the preset that fits the profile. The sample rate and channel count
    come from the opened source, so LSL bridges with no fixed rate also
    work. ``connect`` goes to ``open_source`` (``serial_port``,
    ``stream_name``, test hooks ...).
    """
    from fidetype.devices.connect import open_source

    src = open_source(profile, **connect)
    rate = fs or float(src.info["sample_rate"])
    n = channels or int(src.info["channels"])
    opts = dict(preset_options or {})
    try:
        pipe = (preset(preset_name, rate, n, **opts) if preset_name
                else preset_for_profile(profile, fs=rate, channels=n, **opts))
    except Exception:
        src.close()
        raise
    return ProcessedSource(src, pipe, reset_on_gap=reset_on_gap)
