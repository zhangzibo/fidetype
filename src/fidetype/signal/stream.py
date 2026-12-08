"""Plug a :class:`~fidetype.signal.stages.Pipeline` into the live signal path.

:class:`ProcessedSource` wraps any ``fidetype live`` source
(:class:`~fidetype.live.sources.LSLSource`, :class:`~fidetype.live.sources.BrainFlowSource`,
:class:`~fidetype.live.sources.ArraySource`, ...). It has the same interface
(``info``, ``start()``, ``poll(timeout)``, ``close()``), so it goes wherever
a source goes. Each chunk passes through the pipeline; markers and ``lost``
pass through unchanged. After a gap or a lost stream the filters, the
envelope and the resampler start again (``reset_on_gap``), because a filter
must not join two signals across a hole. The z-score keeps its statistics,
so a stream with frequent packet drops still leaves the warm-up.

Gaps: the ``gap`` dict passes through with ``missing_frames`` counted at the
output rate (``info["sample_rate"]``). ``source_missing_frames`` and
``source_sample_rate`` keep the values of the source.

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

from fidetype.signal.presets import PRESET_UNITS, preset, preset_for_profile
from fidetype.signal.stages import ArtifactFlags, BandPass, FlagReport, Pipeline, RunningZScore
from fidetype.signal.units import declared_units, parse_unit, same_unit

__all__ = ["ProcessedSource", "open_processed"]


def _output_unit(pipeline: Pipeline, declared: list[str] | None) -> str | None:
    """The unit of the pipeline output: ``z-score`` after a running z-score, else the ``unit_out`` of the last
    scaling stage, else ``pipeline.unit``, else the declared input unit when all channels share it; else ``None``."""
    stages = list(pipeline.stages)
    if stages and isinstance(stages[-1], RunningZScore):
        return "z-score"
    for s in reversed(stages):
        if getattr(s, "unit_out", None):
            return str(s.unit_out)
    if pipeline.unit:
        return str(pipeline.unit)
    if declared and len(set(declared)) == 1:
        return declared[0]
    return None


class ProcessedSource:
    """A live source whose samples pass through ``pipeline`` (module docstring).

    ``on_flags``: called with each list of new :class:`FlagReport` objects;
    they are also kept in :attr:`flag_reports`. Each report gets
    ``t_start``, the source time of its first sample.

    ``reset_on_gap``: after a gap or a lost stream, call
    :meth:`Pipeline.restart`: the filters, the envelope and the resampler
    start again; the z-score keeps its statistics; the artifact flags report
    the partial block.

    Units: when the source declares its channel units
    (:func:`fidetype.signal.units.declared_units`) and the pipeline declares
    its input unit (``Pipeline.unit_in``), they must be the same, else the
    constructor raises :class:`ValueError`.
    """

    def __init__(self, source: Any, pipeline: Pipeline, *, reset_on_gap: bool = True,
                 on_flags: Callable[[list[FlagReport]], None] | None = None) -> None:
        info = source.info
        if int(info["channels"]) != pipeline.channels or abs(float(info["sample_rate"]) - pipeline.fs) > 1e-6:
            raise ValueError(f"pipeline is for {pipeline.channels} channels at {pipeline.fs:g} Hz; the source sends "
                             f"{info['channels']} channels at {info['sample_rate']:g} Hz")
        physical_preset = bool(PRESET_UNITS.get(pipeline.name, {}).get("dims"))
        declared = declared_units(info, source, channels=pipeline.channels, strict=physical_preset)
        if declared and len(declared) not in (1, pipeline.channels):
            declared = None  # a stream description that does not match the channels: not used
        same = same_unit(declared, pipeline.unit_in)
        # Once the source declares physical units, an unrecognised override cannot establish a match.
        require_match = physical_preset and declared and (
            pipeline.name in {"ecog", "fnirs"} or any(parse_unit(u) is not None for u in declared)
        )
        if same is False or (require_match and same is None):
            raise ValueError(f"pipeline expects input in {pipeline.unit_in!r}; the source declares {declared}. "
                             f"Make the pipeline with unit=... (for example preset(..., unit={declared[0]!r}))")
        self.source, self.pipeline = source, pipeline
        pipeline.reset()  # a new stream starts from a clean state
        self.reset_on_gap, self.on_flags = reset_on_gap, on_flags
        self.flag_reports: list[FlagReport] = []
        self.info = dict(info)
        self.info["sample_rate"] = pipeline.fs_out
        self.info["channels"] = pipeline.channels_out
        self.info["meta"] = dict(info.get("meta") or {})
        self.info["meta"]["fidetype.signal.pipeline"] = pipeline.name
        self.info["meta"]["fidetype.signal.bandpasses"] = [
            {"low_hz": stage.low_hz, "high_hz": stage.high_hz, "high_hz_used": stage.high_used}
            for stage in pipeline.stages if isinstance(stage, BandPass)
        ]
        self.info["signal_pipeline"] = pipeline.describe()
        self.info["source_sample_rate"] = float(info["sample_rate"])
        if "channel_units" in info or (pipeline.name == "meg" and declared):
            out = _output_unit(pipeline, declared)
            if out:
                self.info["channel_units"] = [out] * pipeline.channels_out
            else:  # the output unit is not known (or not one unit): state none
                self.info.pop("channel_units", None)
        self._nin = 0  # input samples since the stream start
        self._seg_in0 = 0  # input index at the last restart
        self._seg_out = 0  # output samples since the last restart
        self._tmap: list[tuple[int, np.ndarray]] = []  # (first input index, times) of recent chunks

    def start(self) -> None:
        self.source.start()

    def close(self) -> None:
        self.source.close()

    def _restart(self) -> None:
        self.pipeline.restart()
        self._seg_in0, self._seg_out = self._nin, 0

    def _time_of(self, index: int) -> float | None:
        for i0, t in reversed(self._tmap):
            if i0 <= index < i0 + len(t):
                return float(t[index - i0])
        return None

    def _emit_flags(self) -> None:
        new = self.pipeline.flags()
        if new:
            for r in new:
                r.t_start = self._time_of(r.start)
            self.flag_reports += new
            if self.on_flags:
                self.on_flags(new)
        pend = min((s.pending_start for s in self.pipeline.stages if isinstance(s, ArtifactFlags)), default=self._nin)
        self._tmap = [(i0, t) for i0, t in self._tmap if i0 + len(t) > pend]

    def _gap_fields(self, gap: dict[str, Any]) -> dict[str, Any]:
        """The gap in output frames; the source values stay in ``source_*`` fields."""
        g = dict(gap)
        fs_in, fs_out = self.pipeline.fs, self.pipeline.fs_out
        g["source_sample_rate"] = fs_in
        g["sample_rate"] = fs_out
        mf = gap.get("missing_frames")
        if mf is not None:
            g["source_missing_frames"] = mf
            if abs(fs_in - fs_out) > 1e-9:
                g["missing_frames"] = int(round(float(mf) * fs_out / fs_in))
        return g

    def poll(self, timeout: float = 0.05) -> Any:
        ch = self.source.poll(timeout)
        if ch is None:
            return None
        if ch.gap is not None:
            if self.reset_on_gap:
                self._restart()
                self._emit_flags()  # the partial block before the gap
            ch.gap = self._gap_fields(ch.gap)
        x = np.asarray(ch.samples, dtype=np.float64)
        times = np.asarray(ch.times, dtype=np.float64)
        y = self.pipeline.process(x.reshape(-1, self.pipeline.channels))
        start = self._nin
        if x.shape[0]:
            self._tmap.append((start, times if len(times) == x.shape[0] else np.full(x.shape[0], np.nan)))
        self._nin += x.shape[0]
        if y.shape[0]:
            src = np.array([self.pipeline.src_index(self._seg_out + k) for k in range(y.shape[0])])
            src = src + self._seg_in0 - start
            t = times[np.clip(src, 0, max(len(times) - 1, 0))] if len(times) else np.zeros(y.shape[0])
        else:
            t = np.zeros(0)
        self._seg_out += y.shape[0]
        if self.reset_on_gap and ch.lost:
            self._restart()
        self._emit_flags()
        ch.samples = y.astype(np.float32)
        ch.times = t
        return ch


def open_processed(profile: Any, preset_name: str | None = None, *, fs: float | None = None,
                   channels: int | None = None, preset_options: dict[str, Any] | None = None,
                   reset_on_gap: bool = True, **connect: Any) -> ProcessedSource:
    """Open device profile ``profile`` (see :func:`fidetype.devices.connect.open_source`) with a preset.

    ``preset_name``: a name from :data:`fidetype.signal.PRESETS`, or ``None``
    for the preset that fits the profile. The sample rate and channel count
    come from the opened source, so LSL bridges with no fixed rate also
    work. ``connect`` goes to ``open_source`` (``serial_port``,
    ``stream_name``, test hooks ...). The input unit is the unit that the
    stream declares (:func:`fidetype.signal.units.declared_units`), else the
    unit of the profile, unless ``preset_options`` gives ``unit``.
    """
    from fidetype.devices.connect import open_source

    src = open_source(profile, **connect)
    rate = fs or float(src.info["sample_rate"])
    n = channels or int(src.info["channels"])
    opts = dict(preset_options or {})
    declared = declared_units(src.info, src)
    if declared and len(declared) not in (1, n):
        declared = None  # a stream description that does not match the channels: not used
    if "unit" not in opts and (preset_name or "") != "intracortical":
        if declared:
            opts["unit"] = declared[0] if len(set(declared)) == 1 else declared
        elif preset_name:
            from fidetype.devices import get_profile

            unit = (get_profile(profile) if isinstance(profile, str) else profile).unit
            if unit:
                opts["unit"] = unit
    try:
        pipe = (preset(preset_name, rate, n, **opts) if preset_name
                else preset_for_profile(profile, fs=rate, channels=n, **opts))
        return ProcessedSource(src, pipe, reset_on_gap=reset_on_gap)
    except Exception:
        src.close()
        raise
