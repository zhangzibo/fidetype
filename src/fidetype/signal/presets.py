"""Sensor presets: a ready :class:`~fidetype.signal.stages.Pipeline` for each sensor type.

Every value below comes from a decoder or a page that is already in this
repository. The comment next to each value names the file. Where the
repository has no value, the comment says "our choice" and why.

All presets are causal, so the numbers differ from the zero-phase (offline)
filters that some decoders used for training. A decoder trained on the old
offline features needs the same features at run time. These presets are for
**new** decoders and new sensors, trained on the preset output.

=================  =====================================================================
Preset             Stages (default)
=================  =====================================================================
``wrist-semg``     flags -> band-pass 20-450 Hz -> notch (line + harmonics in band)
                   -> z-score
``hd-emg``         flags -> band-pass 20-450 Hz -> notch -> common average -> z-score
``eeg-consumer``   flags -> notch (line, 2nd harmonic) -> band-pass 0.5-45 Hz
                   -> z-score (clamp 5)
``eeg-research``   the same as ``eeg-consumer`` plus a common average reference
``meg``            flags -> notch 50 + 100 Hz -> band-pass 0.5-45 Hz -> resample
                   100 Hz -> z-score (clamp 5)
``intracortical``  pass-through -> z-score (clamp 10)
=================  =====================================================================

Our own code (Apache-2.0).
"""

from __future__ import annotations

from typing import Any, Callable

from fidetype.signal.stages import (ArtifactFlags, BandPass, CommonAverage, Envelope, Notch, Pipeline, Resample,
                                    RunningZScore, Stage)

__all__ = ["PRESETS", "preset", "list_presets", "preset_for_profile", "PRESET_SOURCES"]

# --- shared values (with their sources) -----------------------------------------------------------------

#: Running z-score: 10 ms steps and a 60 s forgetting time, as the causal z-score of the onset detector
#: (src/fidetype/live/onset.py, ``BlockScaler(forget_s=60.0, step_s=0.01)``). The warm-up of 60 s follows
#: src/fidetype/adapters/kt_semg.py ``standardize_run`` ("a live decoder does the same with the statistics of
#: its first minutes").
Z_STEP_S = 0.01
Z_FORGET_S = 60.0
Z_WARMUP_S = 60.0

#: sEMG band: high-pass 20 Hz (Butterworth order 4) and low-pass 450 Hz (Butterworth order 8), the filters of
#: the Toronto sEMG decoder (src/fidetype/pretrained/readers.py ``toronto_clean``;
#: experiments/2026-11-11-emg-toronto/prep.py).
EMG_HP_HZ, EMG_HP_ORDER = 20.0, 4
EMG_LP_HZ, EMG_LP_ORDER = 450.0, 8
#: Notch quality factor 30 (``iirnotch(60.0, 30.0)`` in ``toronto_clean``).
NOTCH_Q = 30.0
#: sEMG sample rate of the public wrist / forearm datasets: 2000 Hz (src/fidetype/adapters/emg2qwerty.py,
#: kt_semg.py and toronto_semg.py, ``SAMPLE_RATE_HZ = 2000.0``). Used only as the documented default.
EMG_FS = 2000.0

#: EEG / MEG band 0.5-45 Hz and notches at 50 and 100 Hz (the line frequency and its 2nd harmonic): the
#: default SpanishBCBL MEG pipeline (src/fidetype/data/preprocess.py, ``PreprocConfig``: ``notch=(50.0, 100.0)``,
#: ``l_freq=0.5``, ``h_freq=45.0``). That pipeline filters with MNE (zero phase); the presets use a causal
#: Butterworth of order 4 on each side (our choice: the lowest order with a clear roll-off that stays stable).
BRAIN_LOW_HZ, BRAIN_HIGH_HZ, BRAIN_ORDER = 0.5, 45.0, 4
BRAIN_HARMONICS = 2
#: Output clamp +-5 (``clamp=5.0`` of the same MEG pipeline, after robust scaling per block).
BRAIN_CLIP = 5.0
#: MEG output rate 100 Hz (``sfreq_out=100.0`` of the same pipeline).
MEG_FS_OUT = 100.0

#: Intracortical features: z-score clamp +-10 (src/fidetype/pretrained/readers.py ``b2t24_normalise``,
#: ``clip=10.0``). The bins are already features (20 ms bins in src/fidetype/adapters/b2t25.py, 10 ms bins
#: in src/fidetype/pretrained/_xbody.py), so there is no filter.
ICORT_CLIP = 10.0

#: Artifact flags: 1 s blocks, flat when the standard deviation is below 1e-6 of the unit, clipped when at
#: least 1 % of a block sits at the rail, line noise when at least half of the block power is within 1 Hz of
#: the line frequency or its harmonics. Our choice: no decoder in the repository flags artifacts on line.
FLAG_BLOCK_S, FLAG_FLAT_STD, FLAG_CLIP_FRACTION, FLAG_LINE_RATIO = 1.0, 1e-6, 0.01, 0.5

#: The EMG envelope window: 20 ms, the log-energy window of the onset front end (src/fidetype/live/onset.py,
#: ``block_s=0.005`` x ``win_blocks=4``).
ENVELOPE_S = 0.02

#: Where each preset's values come from (shown by ``describe()`` and in the docs).
PRESET_SOURCES: dict[str, list[str]] = {
    "wrist-semg": ["band 20-450 Hz, orders 4 / 8, notch Q 30: src/fidetype/pretrained/readers.py toronto_clean",
                   "2000 Hz: src/fidetype/adapters/emg2qwerty.py, kt_semg.py, toronto_semg.py",
                   "z-score 10 ms steps, 60 s forgetting: src/fidetype/live/onset.py BlockScaler",
                   "warm-up 60 s: src/fidetype/adapters/kt_semg.py standardize_run",
                   "envelope 20 ms: src/fidetype/live/onset.py FrontEnd"],
    "hd-emg": ["the wrist-semg values", "common average reference: our choice (no high-density decoder in the "
               "repository yet)"],
    "eeg-consumer": ["band 0.5-45 Hz, notch line + 2nd harmonic, clamp 5: src/fidetype/data/preprocess.py",
                     "z-score steps and forgetting: src/fidetype/live/onset.py BlockScaler",
                     "no re-reference: consumer devices have 1-8 channels (docs/consumer-devices.md)"],
    "eeg-research": ["the eeg-consumer values", "common average reference: our choice for 32+ channel caps"],
    "meg": ["notch 50 + 100 Hz, band 0.5-45 Hz, 100 Hz output, clamp 5: src/fidetype/data/preprocess.py",
            "z-score steps and forgetting: src/fidetype/live/onset.py BlockScaler"],
    "intracortical": ["clamp 10: src/fidetype/pretrained/readers.py b2t24_normalise",
                      "no filter (binned features): src/fidetype/adapters/b2t25.py, src/fidetype/pretrained/_xbody.py"],
}


def _flags(line_hz: float | None, clip_level: float | None) -> ArtifactFlags:
    return ArtifactFlags(block_s=FLAG_BLOCK_S, clip_level=clip_level, clip_fraction=FLAG_CLIP_FRACTION,
                         flat_std=FLAG_FLAT_STD, line_hz=line_hz, line_ratio_max=FLAG_LINE_RATIO)


def _zscore(clip: float | None, warmup_s: float, forget_s: float | None) -> RunningZScore:
    return RunningZScore(warmup_s=warmup_s, forget_s=forget_s, step_s=Z_STEP_S, clip=clip)


def _emg(fs: float, channels: int, line_hz: float, car: bool, envelope: bool, flags: bool,
         clip_level: float | None, warmup_s: float, forget_s: float | None, name: str) -> Pipeline:
    bp = BandPass(EMG_HP_HZ, EMG_LP_HZ, order_low=EMG_HP_ORDER, order_high=EMG_LP_ORDER)
    # Notch the line frequency and every harmonic inside the pass band (the Toronto chain has only 60 Hz; an
    # EMG band up to 450 Hz holds harmonics up to 400 Hz at 50 Hz, so we notch every one below the band edge).
    top = min(EMG_LP_HZ, 0.45 * fs)
    st: list[Stage] = [_flags(line_hz, clip_level)] if flags else []
    st += [bp, Notch(line_hz, NOTCH_Q, harmonics=int(top // line_hz) or 1, max_hz=top)]
    if car:
        st.append(CommonAverage())
    if envelope:
        st.append(Envelope(ENVELOPE_S))
    st.append(_zscore(None, warmup_s, forget_s))  # standardize_run has no clamp
    notes = []
    if 0.45 * fs < EMG_LP_HZ:
        notes.append(f"low-pass lowered to {0.45 * fs:g} Hz: the sample rate {fs:g} Hz is below 1000 Hz")
    return Pipeline(st, fs, channels, name=name, notes=notes)


def wrist_semg(fs: float = EMG_FS, channels: int = 16, *, line_hz: float = 50.0, envelope: bool = False,
               flags: bool = True, clip_level: float | None = None, warmup_s: float = Z_WARMUP_S,
               forget_s: float | None = Z_FORGET_S) -> Pipeline:
    """Wrist or forearm sEMG (bipolar / differential electrodes: no re-reference).

    ``envelope=True`` adds a 20 ms moving RMS (rectify + envelope) before the
    z-score, for envelope or energy decoders.
    """
    return _emg(fs, channels, line_hz, False, envelope, flags, clip_level, warmup_s, forget_s, "wrist-semg")


def hd_emg(fs: float = EMG_FS, channels: int = 64, *, line_hz: float = 50.0, envelope: bool = False,
           flags: bool = True, clip_level: float | None = None, warmup_s: float = Z_WARMUP_S,
           forget_s: float | None = Z_FORGET_S) -> Pipeline:
    """High-density EMG grids (monopolar): the sEMG chain plus a common average reference."""
    return _emg(fs, channels, line_hz, True, envelope, flags, clip_level, warmup_s, forget_s, "hd-emg")


def _brain(fs: float, channels: int, line_hz: float, car: bool, fs_out: float | None, flags: bool,
           clip_level: float | None, warmup_s: float, forget_s: float | None, name: str, src: str) -> Pipeline:
    st: list[Stage] = [_flags(line_hz, clip_level)] if flags else []
    # preprocess.py: notch first, then band-pass (steps 4 and 5).
    st += [Notch(line_hz, NOTCH_Q, harmonics=BRAIN_HARMONICS),
           BandPass(BRAIN_LOW_HZ, BRAIN_HIGH_HZ, order_low=BRAIN_ORDER, order_high=BRAIN_ORDER)]
    if car:
        st.append(CommonAverage())
    if fs_out is not None and abs(fs_out - fs) > 1e-9:
        st.append(Resample(fs_out))
    st.append(_zscore(BRAIN_CLIP, warmup_s, forget_s))
    return Pipeline(st, fs, channels, name=name, notes=[src])


def eeg_consumer(fs: float = 256.0, channels: int = 4, *, line_hz: float = 50.0, fs_out: float | None = None,
                 flags: bool = True, clip_level: float | None = None, warmup_s: float = Z_WARMUP_S,
                 forget_s: float | None = Z_FORGET_S) -> Pipeline:
    """Consumer EEG (headbands, small boards; 1-16 channels): no re-reference.

    The default rate (256 Hz, 4 channels) is the Muse profile of
    docs/consumer-devices.md; pass your device's values.
    """
    return _brain(fs, channels, line_hz, False, fs_out, flags, clip_level, warmup_s, forget_s, "eeg-consumer",
                  "MEG band and notches reused for EEG: no EEG decoder in the repository has its own filters yet")


def eeg_research(fs: float = 1000.0, channels: int = 64, *, line_hz: float = 50.0, fs_out: float | None = None,
                 car: bool = True, flags: bool = True, clip_level: float | None = None,
                 warmup_s: float = Z_WARMUP_S, forget_s: float | None = Z_FORGET_S) -> Pipeline:
    """Research EEG caps (32+ channels): the consumer chain plus a common average reference."""
    return _brain(fs, channels, line_hz, car, fs_out, flags, clip_level, warmup_s, forget_s, "eeg-research",
                  "MEG band and notches reused for EEG: no EEG decoder in the repository has its own filters yet")


def meg(fs: float = 1000.0, channels: int = 306, *, line_hz: float = 50.0, fs_out: float | None = MEG_FS_OUT,
        flags: bool = True, clip_level: float | None = None, warmup_s: float = Z_WARMUP_S,
        forget_s: float | None = Z_FORGET_S) -> Pipeline:
    """MEG (306 channels at 1000 Hz by default, as the SpanishBCBL recordings).

    No tSSS / Maxwell filter (it needs MNE and the whole recording) and a
    running z-score instead of the per-block median / IQR scaling, so this is
    a causal approximation of the offline MEG pipeline.
    """
    return _brain(fs, channels, line_hz, False, fs_out, flags, clip_level, warmup_s, forget_s, "meg",
                  "causal approximation of src/fidetype/data/preprocess.py: no tSSS, running z-score")


def intracortical(fs: float = 50.0, channels: int = 512, *, warmup_s: float = Z_WARMUP_S,
                  forget_s: float | None = Z_FORGET_S, clip: float | None = ICORT_CLIP) -> Pipeline:
    """Binned intracortical features (threshold crossings, spike-band power): pass-through plus z-score.

    The default (50 bins/s, 512 features) is the T12 data (20 ms bins,
    ``tx1`` + ``spikePow``). The T12 recipe z-scores with the statistics of
    the last 20 sentences; the running z-score here is the streaming form.
    """
    return Pipeline([_zscore(clip, warmup_s, forget_s)], fs, channels, name="intracortical")


PRESETS: dict[str, Callable[..., Pipeline]] = {
    "wrist-semg": wrist_semg,
    "hd-emg": hd_emg,
    "eeg-consumer": eeg_consumer,
    "eeg-research": eeg_research,
    "meg": meg,
    "intracortical": intracortical,
}


def list_presets() -> list[str]:
    return list(PRESETS)


def preset(name: str, fs: float, channels: int, **kw: Any) -> Pipeline:
    """The pipeline of preset ``name`` for a stream of ``channels`` channels at ``fs`` Hz.

    Keyword options depend on the preset (``line_hz``, ``envelope``,
    ``fs_out``, ``car``, ``flags``, ``clip_level``, ``warmup_s``,
    ``forget_s``; see each preset function).
    """
    if name not in PRESETS:
        raise KeyError(f"unknown preset {name!r}; known: {', '.join(PRESETS)}")
    p = PRESETS[name](fs, channels, **kw)
    p.notes = PRESET_SOURCES[name] + p.notes
    return p


#: Device profiles of lab amplifiers (many channels) that get the research EEG preset.
_RESEARCH_EEG = {"brainproducts-lsl", "generic-lsl-eeg", "freeeeg32"}


def preset_for_profile(profile: Any, *, fs: float | None = None, channels: int | None = None, **kw: Any) -> Pipeline:
    """The preset that fits a :class:`fidetype.devices.DeviceProfile` (or a profile id).

    EMG profiles get ``wrist-semg`` (the armbands are bipolar); EEG profiles
    get ``eeg-consumer``, or ``eeg-research`` for lab amplifiers and 32+
    channels. ``fs`` / ``channels`` are needed when the profile does not fix
    them (LSL bridges); they also override the profile.
    """
    from fidetype.devices import get_profile

    p = get_profile(profile) if isinstance(profile, str) else profile
    rate = fs or p.sample_rate
    n = channels or p.channel_count
    if not rate or not n:
        raise ValueError(f"profile {p.id} does not fix the sample rate or channel count: pass fs and channels")
    if p.modality == "emg":
        name = "wrist-semg"
    elif p.modality == "eeg":
        name = "eeg-research" if (p.id in _RESEARCH_EEG or n >= 32) else "eeg-consumer"
    else:
        raise ValueError(f"profile {p.id}: no preset for modality {p.modality!r}")
    pipe = preset(name, rate, n, **kw)
    pipe.notes.append(f"chosen for device profile {p.id}")
    return pipe
