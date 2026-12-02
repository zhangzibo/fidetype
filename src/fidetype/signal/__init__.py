"""Built-in signal processing for each sensor type (opt-in).

Causal, streaming stages that work on whole arrays (offline) and chunk by
chunk (live) with the same result, plus one preset per sensor type:

- :mod:`fidetype.signal.stages`: :class:`Scale`, :class:`FiniteGuard`, :class:`BandPass`, :class:`HighPass`,
  :class:`LowPass`, :class:`Notch`, :class:`CommonAverage`,
  :class:`Bipolar`, :class:`Rectify`, :class:`Envelope`,
  :class:`RunningZScore`, :class:`RobustZScore`, :class:`ArtifactFlags`, :class:`Resample` and
  :class:`Pipeline`.
- :mod:`fidetype.signal.presets`: ``wrist-semg``, ``hd-emg``,
  ``eeg-consumer``, ``eeg-research``, ``meg``, ``intracortical``.
- :mod:`fidetype.signal.stream`: :class:`ProcessedSource` (wrap a
  ``fidetype live`` source) and :func:`open_processed` (a device profile
  with its preset).
- :mod:`fidetype.signal.filters`: numpy-only Butterworth and notch design.
- :mod:`fidetype.signal.units`: unit names and the conversion to the working
  unit of a preset (microvolts, femtotesla).

The existing decoders keep their own preprocessing; nothing here changes
them. numpy only (scipy, when installed, only makes the filters faster).

Docs: ``docs/signal-processing.md``. Our own code (Apache-2.0).
"""

from fidetype.signal.presets import (PRESET_OPTIONS, PRESET_SOURCES, PRESET_UNITS, PRESETS, list_presets, preset,
                                     preset_for_profile)
from fidetype.signal.stages import (ArtifactFlags, BandPass, Bipolar, CommonAverage, Envelope, FiniteGuard, FlagReport,
                                    HighPass, LowPass, Notch, Pipeline, Rectify, Resample, RobustZScore, RunningZScore, Scale,
                                    SosFilter, Stage)
from fidetype.signal.stream import ProcessedSource, open_processed

__all__ = ["ArtifactFlags", "BandPass", "Bipolar", "CommonAverage", "Envelope", "FiniteGuard", "FlagReport", "HighPass",
           "LowPass", "Notch", "Pipeline", "Rectify", "Resample", "RobustZScore", "RunningZScore", "Scale", "SosFilter", "Stage",
           "PRESETS", "PRESET_OPTIONS", "PRESET_SOURCES", "PRESET_UNITS", "list_presets", "preset", "preset_for_profile", "ProcessedSource", "open_processed"]
