"""Sensor presets: a ready :class:`~fidetype.signal.stages.Pipeline` for each sensor type.

Each value below either comes from a decoder or a page that is already in
this repository (the comment names the file), or is marked "our choice"
with the reason. Every value is an option of :func:`preset`, so you can
change it.

All presets are causal, so the numbers differ from the zero-phase (offline)
filters that some decoders used for training. A decoder trained on the old
offline features needs the same features at run time. These presets are for
**new** decoders and new sensors, trained on the preset output.

=================  =====================================================================
Preset             Stages (default)
=================  =====================================================================
``wrist-semg``     scale -> flags -> guard -> band-pass 20-450 Hz -> notch (line +
                   harmonics in band) -> z-score
``hd-emg``         as ``wrist-semg`` plus a common average before the z-score
``eeg-consumer``   scale -> flags -> guard -> notch (line, 2nd harmonic) -> band-pass
                   0.5-45 Hz -> robust (median / IQR) z-score (clamp 5)
``eeg-research``   the same as ``eeg-consumer`` plus a common average reference, plain z-score
``meg``            scale -> flags -> guard -> notch 50 + 100 Hz -> band-pass 0.5-45 Hz
                   -> resample 100 Hz -> robust (median / IQR) z-score (clamp 5)
``intracortical``  guard -> z-score (clamp 10)
``ecog``           guard -> voltage band-pass 70-150 Hz
``fnirs``          guard -> haemoglobin concentration band-pass 0.05-0.7 Hz
=================  =====================================================================

"scale" converts the input unit (option ``unit``) to the working unit of the
preset: microvolts for EMG and EEG, femtotesla (femtotesla per metre for
gradiometers) for MEG. It is left out when the input is already in the
working unit. "guard" replaces NaN and inf samples (option ``nonfinite``).

Our own code (Apache-2.0).
"""

from __future__ import annotations

from math import isfinite
from typing import Any, Callable, Mapping

from fidetype.signal.stages import (ArtifactFlags, BandPass, CommonAverage, Envelope, FiniteGuard, Notch, Pipeline,
                                    Resample, RobustZScore, RunningZScore, Scale, Stage)
from fidetype.signal.units import declared_units, unit_factors

__all__ = ["PRESETS", "preset", "list_presets", "preset_for_profile", "PRESET_SOURCES", "PRESET_OPTIONS",
           "PRESET_UNITS"]

# --- shared values (with their sources) -----------------------------------------------------------------

#: Running z-score forgetting time 60 s: the forgetting time of the causal z-score of the onset detector
#: (src/fidetype/live/onset.py, ``BlockScaler(forget_s=60.0)``). Only this value is traced. BlockScaler
#: itself updates once per 100 rows (1 s of 10 ms rows) and mixes the block into the old statistics with
#: count weights and a prior of 200 rows; the stage here is a different, simpler estimator.
Z_FORGET_S = 60.0
#: Z-score update step 10 ms: our choice (the statistics follow the signal with a short delay; the cost is
#: small). It is not the BlockScaler update step (1 s).
Z_STEP_S = 0.01
#: Warm-up 60 s: src/fidetype/adapters/kt_semg.py ``standardize_run`` ("a live decoder does the same with
#: the statistics of its first minutes").
Z_WARMUP_S = 60.0
#: Smallest standard deviation of the z-score, in the working unit (1e-6 uV or 1e-6 fT): our choice, far
#: below any real signal, so it only catches dead channels.
Z_MIN_STD = 1e-6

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

#: Artifact flags: 1 s blocks, flat when the standard deviation is below 1e-6 of the working unit, clipped
#: when at least 5 % of a block sits at the rail, line noise when at least half of the block power is within
#: 1 Hz of the line frequency or its harmonics (3). Our choice: no decoder in the repository flags artifacts
#: on line. The block, flat and line values are checked on real recordings but left unchanged (P4-31).
#: Clip fraction 5 % (was 1 %): P4-31 (experiments/2026-12-01-p4-31-preset-validation/results.md). With no
#: ``clip_level``, 1 % of a 160-sample block (PhysioNet EEGMMIDB, 160 Hz, 1 uV steps) is 2 samples, and two
#: samples often tie at the block maximum. So 1 % flagged 10-12 % of clean EEG channel-blocks as clipped; 2 %
#: flagged 0.1 %, 5 % flagged at most 0.03 %. A channel held at the rail is still flagged (flat, or clipped
#: with ``clip_level``). The sEMG recordings gave 0 clip flags at every fraction.
FLAG_BLOCK_S, FLAG_FLAT_STD, FLAG_CLIP_FRACTION, FLAG_LINE_RATIO, FLAG_HARMONICS = 1.0, 1e-6, 0.05, 0.5, 3
#: Line flag: on the **residual** after the preset's own notch and band-pass (P4-31 follow-up). The raw ratio
#: (mains power over all raw power) was on for 93-98 % of raw OpenBCI Cyton blocks and 2-19 % of resting KT-sEMG
#: blocks: raw mains is normal on consumer boards, and the notch removes it. So the flag now asks "is mains
#: still in the signal that the decoder gets?" (a wrong line_hz, mains drift, or mains too strong for the notch).
#: The raw ratio stays in every report as information. Threshold: see FLAG_LINE_RESIDUAL.
FLAG_LINE_MODE = "residual"
#: Residual threshold 0.5: half of the filtered block power still at the mains (+-1 Hz) and harmonics. P4-31
#: follow-up (experiments/2026-12-01-p4-31-preset-validation/results.md): on every real recording the residual
#: stays far below it; injected mains with a wrong notch frequency gives a residual near 1.
FLAG_LINE_RESIDUAL = 0.5
#: Robust z-score (median / IQR, :class:`RobustZScore`, option ``z_robust``): on by default only for
#: ``eeg-consumer`` and ``meg``. P4-31 follow-up (results.md): on the two artifact-heavy OpenBCI Cyton files the
#: plain z-score left the bulk of the output too small (IQR scale 0.19 and 0.80: blinks, jaw clenches and a
#: channel at the rail inflate a running variance); the robust one gave 0.62 and 1.08, and about the same scale
#: (0.99 against 0.95) on clean PhysioNet EEG. MEG (SpanishBCBL, 3 subjects): robust IQR scale 0.88-1.03 and std
#: 0.97-1.07, plain 0.71-0.95 and 0.82-1.00; the offline MEG pipeline also scales by median / IQR
#: (src/fidetype/data/preprocess.py). eeg-research (only clean PhysioNet data: no gain shown), EMG (bursty by
#: nature: robust output std 1.1-2.6; the reference standardize_run uses mean / std) and intracortical (equal to
#: b2t24_normalise, mean / std) stay plain.
#: The robust start window (exact quartiles of the first 1 s; our choice).
Z_ROBUST_INIT_S = 1.0

#: The EMG envelope window: 20 ms, the log-energy window of the onset front end (src/fidetype/live/onset.py,
#: ``block_s=0.005`` x ``win_blocks=4``).
ENVELOPE_S = 0.02

#: Working unit of each preset and the default input unit. EMG and EEG: microvolts (BrainFlow and most LSL
#: bridges send microvolts: src/fidetype/adapters/brainflow_bridge.py ``UNIT``; profiles in
#: src/fidetype/devices/profiles.py). MEG: SI units (tesla, tesla per metre), as MNE loads FIF files
#: (src/fidetype/data/preprocess.py reads them with MNE). Intracortical: binned features with no physical unit.
PRESET_UNITS: dict[str, dict[str, Any]] = {
    "wrist-semg": {"working": "uV", "default_input": "uV", "dims": {"V": 1e6}},
    "hd-emg": {"working": "uV", "default_input": "uV", "dims": {"V": 1e6}},
    "eeg-consumer": {"working": "uV", "default_input": "uV", "dims": {"V": 1e6}},
    "eeg-research": {"working": "uV", "default_input": "uV", "dims": {"V": 1e6}},
    "meg": {"working": "fT (fT/m for gradiometers)", "default_input": "T", "dims": {"T": 1e15, "T/m": 1e15}},
    "ecog": {"working": "input voltage unit", "default_input": "uV", "dims": {"V": 1.0}},
    "fnirs": {"working": "input concentration unit", "default_input": None, "dims": {"mol/L": 1.0}},
    "intracortical": {"working": None, "default_input": None, "dims": {}},
}

#: Where each preset's values come from (shown by ``describe()`` and in the docs).
PRESET_SOURCES: dict[str, list[str]] = {
    "wrist-semg": ["band 20-450 Hz, orders 4 / 8, notch Q 30: src/fidetype/pretrained/readers.py toronto_clean",
                   "2000 Hz: src/fidetype/adapters/emg2qwerty.py, kt_semg.py, toronto_semg.py",
                   "z-score 60 s forgetting time: src/fidetype/live/onset.py BlockScaler (10 ms step: our choice)",
                   "warm-up 60 s: src/fidetype/adapters/kt_semg.py standardize_run",
                   "envelope 20 ms: src/fidetype/live/onset.py FrontEnd"],
    "hd-emg": ["the wrist-semg values", "common average reference: our choice (no high-density decoder in the "
               "repository yet)"],
    "eeg-consumer": ["band 0.5-45 Hz, notch line + 2nd harmonic, clamp 5: src/fidetype/data/preprocess.py",
                     "z-score 60 s forgetting time: src/fidetype/live/onset.py BlockScaler (10 ms step: our choice)",
                     "no re-reference: consumer devices have 1-8 channels (docs/consumer-devices.md)",
                     "robust (median / IQR) z-score on by default: P4-31 follow-up on artifact-heavy OpenBCI files "
                     "(experiments/2026-12-01-p4-31-preset-validation/results.md); median / IQR as the per-block "
                     "scaling of src/fidetype/data/preprocess.py"],
    "eeg-research": ["the eeg-consumer values", "common average reference: our choice for 32+ channel caps"],
    "meg": ["notch 50 + 100 Hz, band 0.5-45 Hz, 100 Hz output, clamp 5: src/fidetype/data/preprocess.py",
            "robust (median / IQR) z-score: the per-block scaling of src/fidetype/data/preprocess.py, in running "
            "form; on by default after the P4-31 follow-up",
            "z-score 60 s forgetting time: src/fidetype/live/onset.py BlockScaler (10 ms step: our choice)",
            "input in tesla (MNE convention), working unit femtotesla: our choice"],
    "ecog": ["70-150 Hz at 1000 Hz: https://pmc.ncbi.nlm.nih.gov/articles/PMC4854871/"],
    "fnirs": ["0.05-0.7 Hz on haemoglobin concentrations: "
              "https://mne.tools/1.3/auto_tutorials/preprocessing/70_fnirs_processing.html"],
    "intracortical": ["clamp 10: src/fidetype/pretrained/readers.py b2t24_normalise",
                      "no filter (binned features): src/fidetype/adapters/b2t25.py, src/fidetype/pretrained/_xbody.py"],
}

# --- options ----------------------------------------------------------------------------------------------

_COMMON = {"flags": True, "clip_level": None, "clip_fraction": FLAG_CLIP_FRACTION, "flat_std": FLAG_FLAT_STD,
           "line_ratio_max": FLAG_LINE_RATIO, "flag_block_s": FLAG_BLOCK_S, "flag_harmonics": FLAG_HARMONICS,
           "line_flag": FLAG_LINE_MODE, "line_residual_max": FLAG_LINE_RESIDUAL,
           "line_hz": 50.0, "notch_q": NOTCH_Q, "warmup_s": Z_WARMUP_S, "forget_s": Z_FORGET_S, "z_step_s": Z_STEP_S,
           "min_std": Z_MIN_STD, "z_robust": False, "nonfinite": "hold"}
_EMG = dict(_COMMON, low_hz=EMG_HP_HZ, high_hz=EMG_LP_HZ, order_low=EMG_HP_ORDER, order_high=EMG_LP_ORDER,
            harmonics=None, envelope=False, envelope_s=ENVELOPE_S, z_clip=None, unit="uV")
_BRAIN = dict(_COMMON, low_hz=BRAIN_LOW_HZ, high_hz=BRAIN_HIGH_HZ, order_low=BRAIN_ORDER, order_high=BRAIN_ORDER,
              harmonics=BRAIN_HARMONICS, fs_out=None, z_clip=BRAIN_CLIP, unit="uV")

#: The options of each preset and their default values (``preset(name, fs, channels, **options)``).
PRESET_OPTIONS: dict[str, dict[str, Any]] = {
    "wrist-semg": dict(_EMG, car=False),
    "hd-emg": dict(_EMG, car=True),
    "eeg-consumer": dict(_BRAIN, car=False, z_robust=True),
    "eeg-research": dict(_BRAIN, car=True),
    "meg": dict(_BRAIN, car=False, fs_out=MEG_FS_OUT, unit="T", z_robust=True),
    "ecog": {"unit": "uV", "nonfinite": "hold"},
    "fnirs": {"unit": None, "nonfinite": "hold"},
    "intracortical": {"warmup_s": Z_WARMUP_S, "forget_s": Z_FORGET_S, "z_step_s": Z_STEP_S, "z_clip": ICORT_CLIP,
                      "min_std": Z_MIN_STD, "z_robust": False, "nonfinite": "hold"},
}


def _options(name: str, kw: dict[str, Any]) -> dict[str, Any]:
    allowed = PRESET_OPTIONS[name]
    if name == "intracortical" and "clip" in kw:  # the older name of z_clip
        kw = dict(kw)
        kw["z_clip"] = kw.pop("clip")
    bad = sorted(set(kw) - set(allowed))
    if bad:
        raise TypeError(f"preset {name!r}: unknown option(s) {', '.join(bad)}; known: {', '.join(sorted(allowed))}")
    o = {**allowed, **kw}
    if o.get("line_flag", "raw") not in ("residual", "raw"):
        raise ValueError(f"preset {name!r}: line_flag must be 'residual' or 'raw', not {o['line_flag']!r}")
    return o


def _input_stages(name: str, channels: int, o: dict[str, Any], notes: list[str]) -> tuple[list[Stage], Any]:
    """The unit conversion (when needed); returns the stages and the declared input unit."""
    u = PRESET_UNITS[name]
    unit = o["unit"]
    if unit is None:
        notes.append(f"input unit not declared: the thresholds assume {u['working']}")
        return [], None
    f = unit_factors(unit, channels, u["dims"])
    if f is None:
        notes.append(f"input unit {unit!r} is not a known physical unit: no conversion; the thresholds "
                     f"(flat_std, min_std) are in that unit")
        return [], unit
    if (abs(f - 1.0) < 1e-12).all():
        return [], unit
    return [Scale(f if len(set(f.tolist())) > 1 else float(f[0]), unit_in=str(unit), unit_out=u["working"])], unit


def _front(name: str, channels: int, o: dict[str, Any], notes: list[str],
           filters: Callable[[], list[Stage]]) -> tuple[list[Stage], Any]:
    """Unit conversion, flags and guard. ``filters()`` makes a fresh copy of the chain's line filters."""
    st, unit = _input_stages(name, channels, o, notes)
    if o["flags"]:
        st.append(ArtifactFlags(block_s=o["flag_block_s"], clip_level=o["clip_level"], clip_fraction=o["clip_fraction"],
                                flat_std=o["flat_std"], line_hz=o["line_hz"], line_ratio_max=o["line_ratio_max"],
                                harmonics=o["flag_harmonics"],
                                line_after=filters() if o["line_flag"] == "residual" else None,
                                line_residual_max=o["line_residual_max"]))
    st.append(FiniteGuard(o["nonfinite"]))
    return st, unit


def _zscore(o: dict[str, Any]) -> RunningZScore:
    kw = dict(warmup_s=o["warmup_s"], forget_s=o["forget_s"], step_s=o["z_step_s"], clip=o["z_clip"],
              min_std=o["min_std"])
    return RobustZScore(init_s=Z_ROBUST_INIT_S, **kw) if o["z_robust"] else RunningZScore(**kw)


def _car(st: list[Stage], channels: int, o: dict[str, Any], notes: list[str]) -> None:
    if not o["car"]:
        return
    if channels < 3:
        notes.append(f"no common average reference: {channels} channel(s) (with 1 channel it makes every output "
                     f"0, with 2 it gives the same signal twice); it needs 3 or more")
        return
    st.append(CommonAverage())


def _emg(name: str, fs: float, channels: int, kw: dict[str, Any]) -> Pipeline:
    o = _options(name, kw)
    notes: list[str] = []
    # Notch the line frequency and every harmonic inside the pass band (the Toronto chain has only 60 Hz; an
    # EMG band up to 450 Hz holds harmonics up to 400 Hz at 50 Hz, so we notch every one below the band edge).
    top = 0.45 * fs if o["high_hz"] is None else min(o["high_hz"], 0.45 * fs)
    h = o["harmonics"] if o["harmonics"] is not None else (int(top // o["line_hz"]) or 1)

    def filters() -> list[Stage]:
        return [BandPass(o["low_hz"], o["high_hz"], order_low=o["order_low"], order_high=o["order_high"]),
                Notch(o["line_hz"], o["notch_q"], harmonics=h, max_hz=top)]

    st, unit = _front(name, channels, o, notes, filters)
    st += filters()
    _car(st, channels, o, notes)
    if o["envelope"]:
        st.append(Envelope(o["envelope_s"]))
    st.append(_zscore(o))  # standardize_run has no clamp
    if o["high_hz"] is not None and 0.45 * fs < o["high_hz"]:
        notes.append(f"low-pass lowered to {0.45 * fs:g} Hz: the sample rate {fs:g} Hz is too low for "
                     f"{o['high_hz']:g} Hz")
    return Pipeline(st, fs, channels, name=name, notes=notes, unit_in=unit, unit=PRESET_UNITS[name]["working"])


def _brain(name: str, fs: float, channels: int, kw: dict[str, Any], src: str) -> Pipeline:
    o = _options(name, kw)
    notes: list[str] = [src]

    def filters() -> list[Stage]:  # preprocess.py: notch first, then band-pass (steps 4 and 5).
        return [Notch(o["line_hz"], o["notch_q"], harmonics=o["harmonics"]),
                BandPass(o["low_hz"], o["high_hz"], order_low=o["order_low"], order_high=o["order_high"])]

    st, unit = _front(name, channels, o, notes, filters)
    st += filters()
    _car(st, channels, o, notes)
    if o["fs_out"] is not None and abs(o["fs_out"] - fs) > 1e-9:
        st.append(Resample(o["fs_out"]))
    st.append(_zscore(o))
    return Pipeline(st, fs, channels, name=name, notes=notes, unit_in=unit, unit=PRESET_UNITS[name]["working"])


def wrist_semg(fs: float = EMG_FS, channels: int = 16, **options: Any) -> Pipeline:
    """Wrist or forearm sEMG (bipolar / differential electrodes: no re-reference). Input in microvolts by default.

    ``envelope=True`` adds a 20 ms moving RMS (rectify + envelope) before the
    z-score, for envelope or energy decoders. Options: :data:`PRESET_OPTIONS`.
    """
    return _emg("wrist-semg", fs, channels, options)


def hd_emg(fs: float = EMG_FS, channels: int = 64, **options: Any) -> Pipeline:
    """High-density EMG grids (monopolar): the sEMG chain plus a common average reference."""
    return _emg("hd-emg", fs, channels, options)


_EEG_SRC = "MEG band and notches reused for EEG: no EEG decoder in the repository has its own filters yet"


def eeg_consumer(fs: float = 256.0, channels: int = 4, **options: Any) -> Pipeline:
    """Consumer EEG (headbands, small boards; 1-16 channels): no re-reference. Input in microvolts by default.

    The default rate (256 Hz, 4 channels) is the Muse profile of
    docs/consumer-devices.md; pass your device's values. The z-score is the
    robust one (median / IQR, ``z_robust=True``): blinks and jaw clenches do
    not shrink the output scale. ``z_robust=False`` gives the plain z-score.
    """
    return _brain("eeg-consumer", fs, channels, options, _EEG_SRC)


def eeg_research(fs: float = 1000.0, channels: int = 64, **options: Any) -> Pipeline:
    """Research EEG caps (32+ channels): the consumer chain plus a common average reference (3+ channels)."""
    return _brain("eeg-research", fs, channels, options, _EEG_SRC)


def meg(fs: float = 1000.0, channels: int = 306, *, info: Mapping[str, Any] | None = None,
        **options: Any) -> Pipeline:
    """MEG (306 channels at 1000 Hz by default). Input in tesla by default.

    Pass the real rate: the SpanishBCBL FIF files are 2048 Hz (49 of 58
    files checked) or 1000 Hz (9 of 58) (P4-31,
    experiments/2026-12-01-p4-31-preset-validation/results.md).

    Pass source info or a picked MNE Info in sample-column order to read the
    magnetometer and gradiometer units. An explicit ``unit`` takes precedence.
    No tSSS / Maxwell filter (it needs MNE and the
    whole recording) and a running z-score instead of the per-block median /
    IQR scaling (the running z-score is the robust median / IQR one), so this
    is a causal approximation of the offline MEG pipeline.
    """
    if info is not None and "unit" not in options:
        units = declared_units(info, channels=channels)
        if units:
            if len(units) not in (1, channels):
                raise ValueError("MEG metadata must describe the selected sample columns in order")
            options["unit"] = units[0] if len(set(units)) == 1 else units
    return _brain("meg", fs, channels, options,
                  "causal approximation of src/fidetype/data/preprocess.py: no tSSS, running robust z-score")


def _native_band(name: str, fs: float, channels: int, low: float, high: float, options: dict[str, Any]) -> Pipeline:
    """Filter each column in its original physical unit without changing reference or scale."""
    o = _options(name, options)
    if not isfinite(fs) or high > 0.45 * fs:
        raise ValueError(f"{name}: the {high:g} Hz band edge requires a finite sample rate of at least {high / .45:g} Hz")
    unit = o["unit"]
    dims = PRESET_UNITS[name]["dims"]
    factors = unit_factors(unit, channels, dims) if unit is not None else None
    if factors is None or not len(factors) or (factors != factors[0]).any():
        raise ValueError(f"{name}: declare one common physical unit ({', '.join(dims)} or an SI multiple)")
    label = unit if isinstance(unit, str) else unit[0]
    stages = [FiniteGuard(o["nonfinite"]), BandPass(low, high, order_low=4, order_high=4)]
    return Pipeline(stages, fs, channels, name=name, unit_in=label, unit=label,
                    notes=["Causal fourth-order Butterworth on each edge; voltage or concentration unit retained."])


def ecog(fs: float = 1000.0, channels: int = 1, **options: Any) -> Pipeline:
    """High-gamma voltage from referenced ECoG electrodes."""
    return _native_band("ecog", fs, channels, 70.0, 150.0, options)


def fnirs(fs: float = 7.8125, channels: int = 2, **options: Any) -> Pipeline:
    """Slow changes in haemoglobin concentration; requires a declared concentration unit."""
    return _native_band("fnirs", fs, channels, 0.05, 0.7, options)


def intracortical(fs: float = 50.0, channels: int = 512, **options: Any) -> Pipeline:
    """Binned intracortical features (threshold crossings, spike-band power): pass-through plus z-score.

    The default (50 bins/s, 512 features) is the T12 data (20 ms bins,
    ``tx1`` + ``spikePow``). The T12 recipe z-scores with the statistics of
    the last 20 sentences; the running z-score here is the streaming form.
    The features have no physical unit, so there is no ``unit`` option.
    """
    o = _options("intracortical", options)
    return Pipeline([FiniteGuard(o["nonfinite"]), _zscore(o)], fs, channels, name="intracortical")


PRESETS: dict[str, Callable[..., Pipeline]] = {
    "wrist-semg": wrist_semg,
    "hd-emg": hd_emg,
    "eeg-consumer": eeg_consumer,
    "eeg-research": eeg_research,
    "meg": meg,
    "intracortical": intracortical,
    "ecog": ecog,
    "fnirs": fnirs,
}


def list_presets() -> list[str]:
    return list(PRESETS)


def preset(name: str, fs: float, channels: int, **options: Any) -> Pipeline:
    """The pipeline of preset ``name`` for a stream of ``channels`` channels at ``fs`` Hz.

    ``options``: any key of ``PRESET_OPTIONS[name]`` (band edges, filter
    orders, notch Q and harmonics, flag thresholds, z-score values, input
    unit, NaN policy, ...). An unknown key raises :class:`TypeError`.
    """
    if name not in PRESETS:
        raise KeyError(f"unknown preset {name!r}; known: {', '.join(PRESETS)}")
    p = PRESETS[name](fs, channels, **options)
    p.notes = PRESET_SOURCES[name] + p.notes
    return p


#: Device profiles of lab amplifiers (many channels) that get the research EEG preset.
_RESEARCH_EEG = {"brainproducts-lsl", "generic-lsl-eeg", "freeeeg32"}


def preset_for_profile(profile: Any, *, fs: float | None = None, channels: int | None = None, **kw: Any) -> Pipeline:
    """The preset that fits a :class:`fidetype.devices.DeviceProfile` (or a profile id).

    EMG profiles get ``wrist-semg`` (the armbands are bipolar); EEG profiles
    get ``eeg-consumer``, or ``eeg-research`` for lab amplifiers and 32+
    channels. A stream of fewer than 3 channels never gets a common average
    reference. ``fs`` / ``channels`` are needed when the profile does not fix
    them (LSL bridges); they also override the profile. The input unit is
    the profile's unit unless ``unit`` is given.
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
        name = "eeg-research" if (p.id in _RESEARCH_EEG or n >= 32) and n >= 3 else "eeg-consumer"
    else:
        raise ValueError(f"profile {p.id}: no preset for modality {p.modality!r}")
    if "unit" not in kw and getattr(p, "unit", None):
        kw = dict(kw, unit=p.unit)  # an unknown unit (ADC counts) gives no conversion and a note
    pipe = preset(name, rate, n, **kw)
    pipe.notes.append(f"chosen for device profile {p.id}")
    return pipe
