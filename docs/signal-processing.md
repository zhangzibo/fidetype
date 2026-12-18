# Signal processing for each sensor type

Built-in, causal filters and normalisation for EMG, EEG, MEG, intracortical signals, ECoG and fNIRS. Use them when you connect a new sensor and do not want to build your own processing chain.

**Status:** Experimental ([status levels](glossary.md#status-levels))

The package is `fidetype.signal`. It is opt-in. The pretrained decoders keep their own processing, and their results do not change. Use the presets to train **new** decoders, and use the same preset when the decoder runs live.

For high-gamma voltage and haemoglobin concentration inputs, see [ECoG and fNIRS presets](ecog-fnirs-presets.md).

## What it gives you

- **Stages.** Small building blocks that you can chain: unit conversion, a NaN / inf guard, band-pass, notch, re-reference, envelope, normalisation, artifact flags and resampling.
- **Presets.** One ready chain per sensor type. Some values come from a decoder or a page in this repository. The others are our choice. The table in [Presets](#presets) tells which is which.
- **Live use.** A wrapper that puts a chain in front of any live source: a [consumer device](consumer-devices.md) through BrainFlow or LSL, a file replay, or the synthetic source.

Every stage is **causal**: an output sample uses only the input samples up to that time. So the same code runs on a recorded array (offline) and on a live stream, one chunk at a time. **The chunked output is equal to the offline output** (to float rounding), when both get the same samples and no gap occurs. This is also true for NaN and inf samples. The tests check this for every stage and every preset, with chunks of 0, 1, 3, 7, 13, 64, 250 and 999 samples, and for input with NaN and inf. After a gap, the live wrapper restarts some stages (see [With a device](#with-a-device)). An offline run that does not restart at the same point gives a different result.

```
raw samples -> scale -> flags -> guard -> notch -> band-pass -> re-reference -> envelope -> resample -> z-score -> decoder
               (each stage keeps its own state between chunks)
```

## Quick start

```python
import numpy as np
from fidetype.signal import preset

pipe = preset("wrist-semg", fs=2000.0, channels=16, line_hz=60.0)   # 60 Hz mains (Americas)
x = np.random.randn(4000, 16)                                       # (samples, channels)

y = pipe.run(x)              # offline: the whole array at once

pipe.reset()                 # live: chunk by chunk, same result
parts = [pipe.process(x[i:i + 40]) for i in range(0, len(x), 40)]
assert np.allclose(np.concatenate(parts), y)

print(pipe.describe())       # the stages, their values and the sources of the values
for r in pipe.flags():       # artifact reports, one per second
    print(r.start, r.flat, r.clipped, r.line_ratio)
```

Set `line_hz` to the mains frequency of your country: 50 Hz (Europe, Asia, Africa, Australia) or 60 Hz (the Americas, parts of Japan). The default is 50 Hz.

## With a device

`open_processed` opens a [device profile](consumer-devices.md) and puts the preset that fits in front of it. The result has the same interface as every other live source (`info`, `start()`, `poll()`, `close()`).

```python
from fidetype.signal import open_processed

src = open_processed("muse-2")                        # BrainFlow, Muse 2: preset "eeg-consumer"
src = open_processed("muse-lsl", "eeg-consumer")      # muse-lsl bridge over LSL, preset by name
src = open_processed("gforce-pro", preset_options={"envelope": True})   # EMG armband with an envelope

src.start()
chunk = src.poll(0.05)     # chunk.samples: processed (n, C) float32; chunk.times: the source clock
print(src.info["signal_pipeline"])
src.close()
```

To wrap a source that you made yourself, use `ProcessedSource(source, pipeline)`:

```python
from fidetype.live.sources import LSLSource
from fidetype.signal import ProcessedSource, preset

raw = LSLSource(type="EMG", markers="none")
src = ProcessedSource(raw, preset("wrist-semg", raw.info["sample_rate"], raw.info["channels"]))
```

How the wrapper behaves:

- Markers and `lost` pass through unchanged.
- After a gap or a lost stream, the filters, the envelope and the resampler start again from a clean state. A filter must not join two signals across a hole. The z-score keeps its statistics, so the warm-up does not start again. A board with frequent packet drops thus still leaves the warm-up.
- After a gap, the artifact flags report the samples of the unfinished block as a partial block (`partial` is true, `n` is smaller than the block).
- Each flag report has `t_start`: the source time of its first sample. `start` counts the input samples since the stream start; a gap does not reset it.
- The `gap` field passes through, but `missing_frames` is counted at the output rate (`info["sample_rate"]`). `source_missing_frames` and `source_sample_rate` keep the values of the source. `info["source_sample_rate"]` gives the input rate.
- Each output sample gets the time of the last input sample that it uses. A resampled stream keeps the clock of the source.
- The wrapper refuses a chain that was made for a different channel count or sample rate.
- The wrapper refuses a chain that expects another input unit than the unit that the source declares (see [Units](#units)).

The chain runs before the decoder. The [Collector](collector.md) works on decoded events (text and scores), not on raw samples, so the chain does not go into the Collector.

### In `fidetype live`

`fidetype live --preset NAME` wraps the live source in `ProcessedSource` with a preset. It is off by default: without `--preset`, the decode is the same as before.

```sh
fidetype live --source synthetic --preset eeg-consumer                       # preset by name
fidetype live --source synthetic --preset eeg-consumer --preset-opt line_hz=60 --preset-opt car=true
fidetype live --source lsl --stream-type EEG --preset eeg-consumer --unit V  # the stream sends volts
fidetype live --source synthetic --preset auto --device-profile brainflow-synthetic
fidetype devices live muse-2 -- --preset auto                                # the profile names itself
```

| Option | What it does |
|---|---|
| `--preset NAME` | A preset name from [Presets](#presets), or `auto` |
| `--preset auto` | `preset_for_profile` on the device profile. The profile comes from `--device-profile ID`, or from a source that names its profile. `fidetype devices live ID -- --preset auto` gives the profile for you |
| `--preset-opt KEY=VALUE` | One preset option from [Options](#options). Repeat it for more options. The value is read as JSON (`60`, `true`, `null`, `[1, 2]`), else as text |
| `--unit UNIT` | The input unit of the source (see [Units](#units)). Default: the unit that the source declares, else the default of the preset or the profile |
| `--device-profile ID` | The device profile for `--preset auto` (list: `fidetype devices list`) |

At the start, `fidetype live` prints the chain once on the error stream: the preset, its stages, the input and output rate and channels, and the input unit. It also prints the notes that are not in the source table (for example "chosen for device profile ..."). `--summary` writes the full description (`signal_pipeline`). The NTS header gets the preset name in `meta` (`fidetype.signal.pipeline`).

The model gets the processed signal. So use a model that was trained on the same preset, at the output rate and channel count of the chain. `fidetype live` refuses a model whose rate or channel count is different from the chain output (for example `meg`, which resamples to 100 Hz).

An unknown preset name, an unknown option, a unit of the wrong kind or a missing profile for `auto` stops the run with exit code 2 and a message.

## Stages

All stages take `(samples, channels)` arrays. Each stage has `process(chunk)` (live), `run(x)` (offline: reset, then process) and `describe()` (its values).

| Stage | What it does | Main options |
|---|---|---|
| `Scale` | Multiplies each channel by a factor (unit conversion). | `factor` (one number or one per channel) |
| `FiniteGuard` | Replaces NaN and inf samples (see [NaN and inf samples](#nan-and-inf-samples)). | `mode` (`"hold"` or `"zero"`) |
| `BandPass` | Butterworth high-pass, then low-pass. A low-pass edge above 0.45 x the sample rate is lowered to that value (the chain notes it). | `low_hz`, `high_hz`, `order_low`, `order_high` |
| `HighPass`, `LowPass` | One Butterworth filter. | `cut_hz`, `order` |
| `Notch` | Notch filters at the mains frequency and its harmonics. | `line_hz`, `q` (30), `harmonics`, `max_hz` |
| `CommonAverage` | Subtracts the mean of the reference channels from each channel. | `ref` (channel indices; default all) |
| `Bipolar` | One output channel `x[a] - x[b]` per pair. | `pairs` |
| `Rectify` | Absolute value. | none |
| `Envelope` | Moving RMS over the last `window_s` seconds (rectify and smooth in one step). | `window_s` (0.02) |
| `RunningZScore` | Per-channel online z-score from past samples only. During the warm-up it uses all samples so far. After the warm-up the statistics update every `step_s` and forget with time constant `forget_s` (`None`: they stay fixed). A channel with a standard deviation below `min_std` (in the input unit) is divided by 1. | `warmup_s`, `forget_s`, `step_s`, `clip`, `min_std` |
| `RobustZScore` | Per-channel online robust z-score computed as `(x - median) / (IQR / 1.349)`. On Gaussian data this is the same scale as `RunningZScore`. Each update limits how far a burst can move the quartiles. Long bursts can still shrink the output. See [Robust z-score](#robust-z-score). | the `RunningZScore` options, `init_s` (1 s) |
| `ArtifactFlags` | Reports on blocks of `block_s` seconds: clipped channels, flat channels, the line-noise ratio (raw, and after the notch) and the number of NaN / inf samples. The data pass through unchanged. Put it before the guard. See [Line-noise flag](#line-noise-flag). | `block_s`, `clip_level`, `clip_fraction` (0.05), `flat_std`, `line_hz`, `line_ratio_max`, `harmonics`, `line_after`, `line_residual_max` |
| `Resample` | Rational resampling (polyphase FIR with an anti-alias filter). | `fs_out`, `init` |
| `Pipeline` | A chain of stages for one stream. | `stages`, `fs`, `channels` |

The filters and the resampler start in the steady state of the first sample. Thus a large DC offset (common on EEG boards) does not cause a long start transient. Use `init="zero"` to start from zero. Then the IIR filters show a start transient, and the resampler rings for about `delay_s` seconds.

### NaN and inf samples

One NaN or inf sample makes the state of an IIR filter or of the z-score non-finite until the stage resets. So every preset uses this policy:

1. The artifact flags see the raw samples. Each report counts the NaN and inf samples per channel (`nonfinite`), and the report then counts as flagged (`any`). The other flags use only the finite samples.
2. The guard (`FiniteGuard`) then replaces each NaN or inf sample. With `nonfinite="hold"` (default) it takes the last finite value of the channel, or 0 before the first finite value. With `nonfinite="zero"` it takes 0. `FiniteGuard.replaced` counts the replaced samples per channel.
3. The filters and the z-score after the guard get only finite samples, so their state stays finite.

A chain that you build yourself has no guard unless you add one.

### Line-noise flag

The line-noise flag checks how much power remains near mains frequencies after filtering. **Check the notch setting even when the flag is off.**

- `ArtifactFlags` runs its own copy of the chain's notch and band-pass (`line_after`). It measures the power within 1 Hz of 50 Hz, 60 Hz, `line_hz` and their harmonics in the filtered block. It divides this by the power of the filtered block. This is `line_residual`.
- `line_noisy` is true when `line_residual` is 0.5 or more (`line_residual_max`).
- A wrong `line_hz`, frequency drift or strong interference can trigger the flag. Weak mains can stay below the threshold even with the wrong notch. See [Weak mains on wrist EMG](#weak-mains-on-wrist-emg).
- Strong raw mains that the notch removes does **not** set the flag. This is normal on consumer boards.
- Each report still gives `line_ratio`: the mains share of the **raw** block power, as information.
- `line_flag="raw"` (a preset option) gives the old definition: `line_ratio` against `line_ratio_max`. An `ArtifactFlags` stage without `line_after` also uses the raw ratio.

Why the residual, and not the mains power relative to the pass band? On raw OpenBCI Cyton data the mains holds 80-95 % of the raw power, much more than the EEG band. A ratio to the pass band is then also high on almost every block, but the notch removes this mains. The residual measures what the decoder gets.

### Robust z-score

`RobustZScore` is causal, and its chunked output equals its offline output.

A six-second startup comparison used two public EEG recordings and eight surface EMG recordings. With a one-second start, doubling the three quartile gains reduced both the center and scale departures in both measured intervals. The original gains remain the default pending replication on separate recordings. [Startup comparison and reproduction command](../experiments/2026-12-08-robust-z-startup/results.md)

1. **Start** (the first `init_s` = 1 s): the output uses the mean and standard deviation of all samples so far. At the end of this window, the quartiles are the exact quartiles of its samples.
2. **Then**, once per step (`step_s`, 10 ms), each quartile moves by `gain x scale x (tau - F)`. `F` is the share of the samples of the last step below the quartile. The gain gives a time constant of `forget_s` on Gaussian data. During the warm-up the gain is larger, as in a cumulative estimate.
3. Within a step the statistics are fixed. So an output sample uses only the samples before it.

A burst of any amplitude moves each quartile by at most one bounded step per update. In the test, ten 1 s bursts at 100 times the signal amplitude raise the running standard deviation more than 10 times. The robust scale stays within 15 % of the true value.

The filters need only numpy. If scipy is installed, they use it for speed. The results are the same.

## Presets

| Preset | For | Stages | Source of the values |
|---|---|---|---|
| `wrist-semg` | Wrist and forearm sEMG bands and armbands (bipolar electrodes) | flags, band-pass 20-450 Hz (orders 4 and 8), notch (mains and each harmonic below 450 Hz, Q 30), z-score. Option `envelope=True` adds a 20 ms moving RMS. | The band, the orders and Q 30: the filters of the pretrained Toronto sEMG decoder. 2000 Hz default rate: the emg2qwerty, KT-sEMG and Toronto datasets. 20 ms envelope: the onset detector of [live decode](live-decode.md). |
| `hd-emg` | High-density EMG grids (monopolar) | `wrist-semg` plus a common average reference | The `wrist-semg` values. The common average reference is our choice: the repository has no high-density decoder yet. |
| `eeg-consumer` | Headbands and small boards (1-16 channels) | flags, notch (mains and 2nd harmonic, Q 30), band-pass 0.5-45 Hz (order 4), **robust** z-score (median / IQR) clamped at 5. No re-reference. | Band, notches and clamp: the SpanishBCBL MEG pipeline (no EEG decoder in the repository has its own filters yet). No re-reference: these devices have few channels. Robust z-score: checked on artifact-heavy OpenBCI files (see [Checked on real recordings](#checked-on-real-recordings)). |
| `eeg-research` | Lab caps (32 or more channels) | `eeg-consumer` plus a common average reference, with the plain z-score | The `eeg-consumer` values. The common average reference is our choice for many channels. We kept the plain z-score after comparing scaling and clipping on recordings with repeated large excursions. |
| `meg` | MEG systems (input in tesla by default) | scale to femtotesla, flags, notch at mains and 2nd harmonic, band-pass 0.5-45 Hz, resample to 100 Hz, **robust** z-score clamped at 5 | The SpanishBCBL MEG pipeline. That pipeline also uses tSSS and per-block median / IQR scaling. The preset has no tSSS and uses the running robust z-score, so it is an approximation. The femtotesla working unit is our choice. |
| `intracortical` | Binned features from implants (threshold crossings, spike-band power) | z-score clamped at 10, no filters | Clamp 10: the T12 decoder recipe. The bins are already features (10 ms or 20 ms bins). |

The EMG, EEG and MEG presets start with a unit conversion (when the input is not in the working unit), the artifact flags and the NaN / inf guard. The intracortical, ECoG and fNIRS presets start with the guard.

Shared values in every preset:

- **Z-score.** Plain (mean and standard deviation) in every preset except `eeg-consumer` and `meg`, which use the robust z-score (`z_robust`). A forgetting time of 60 s, the same as the causal z-score of the onset detector (`BlockScaler`). The update step of 10 ms is our choice. `BlockScaler` updates only once per second and mixes each block into the old statistics with count weights and a prior. So only the forgetting time is taken from it. A warm-up of 60 s: the KT-sEMG reference decoder, which standardises with the first minutes of a session.
- **Artifact flags.** Blocks of 1 s. A channel is flat when its standard deviation is below 1e-6 of the working unit (see [Units](#units)). It is clipped when 5 % or more of a block sits at the rail (`clip_level`) or, with no `clip_level`, at the block maximum or minimum. It is line-noisy when, **after the notch and band-pass of the chain**, half or more of the block power is within 1 Hz of 50 Hz, 60 Hz or the mains frequency, or their first 3 harmonics (see [Line-noise flag](#line-noise-flag)). These thresholds are our choice, checked on real recordings (see [Checked on real recordings](#checked-on-real-recordings)). Set them for your device.

`preset_for_profile(profile)` picks a preset for a device profile. EMG profiles get `wrist-semg`. EEG profiles get `eeg-consumer`, or `eeg-research` for lab amplifiers and devices with 32 or more channels. For an LSL bridge with no fixed rate, give `fs` and `channels`. The input unit is the unit of the profile.

A common average reference needs 3 or more channels. With 1 channel it makes every output 0. With 2 channels it gives the same signal twice, with opposite signs. So `preset_for_profile` never picks `eeg-research` for fewer than 3 channels, and the `hd-emg` and `eeg-research` presets leave the reference out (and add a note) when there are fewer than 3 channels. `CommonAverage` refuses a 1-channel stream.

### Options

The ECoG and fNIRS presets accept `unit` and `nonfinite`. The table below lists the options for the other presets. Pass them to `preset(name, fs, channels, **options)`. An unknown option raises `TypeError`. `PRESET_OPTIONS[name]` lists the options of each preset with their defaults.

| Option | What it sets | Presets |
|---|---|---|
| `unit` | Input unit, one for all channels or one per channel (see [Units](#units)) | all but `intracortical` |
| `nonfinite` | NaN / inf policy: `"hold"` or `"zero"` | all |
| `line_hz`, `notch_q`, `harmonics` | Mains frequency, notch Q, number of notched multiples (EMG default: every multiple below the band edge) | all but `intracortical` |
| `low_hz`, `high_hz`, `order_low`, `order_high` | Band edges and Butterworth orders (`None` drops a side) | all but `intracortical` |
| `car` | Common average reference on or off | all but `intracortical` |
| `envelope`, `envelope_s` | Moving RMS on or off, and its window | `wrist-semg`, `hd-emg` |
| `fs_out` | Output rate (resampling) | `eeg-consumer`, `eeg-research`, `meg` |
| `flags`, `flag_block_s`, `flat_std`, `clip_level`, `clip_fraction`, `line_ratio_max`, `flag_harmonics` | Artifact flags on or off, and their thresholds | all but `intracortical` |
| `line_flag`, `line_residual_max` | Line-noise flag on the residual after the notch (`"residual"`, default) or on the raw signal (`"raw"`, threshold `line_ratio_max`), and the residual threshold (0.5) | all but `intracortical` |
| `warmup_s`, `forget_s`, `z_step_s`, `z_clip`, `min_std` | Z-score warm-up, forgetting time, update step, clamp and smallest standard deviation | all (`intracortical` also accepts `clip` for `z_clip`) |
| `z_robust` | Robust (median / IQR) z-score instead of the plain one. Default: on for `eeg-consumer` and `meg`, off for the others | all |

Example: `preset("meg", 1000.0, 306, fs_out=50.0, line_hz=60.0, low_hz=1.0, flat_std=1e-3)`.

### Units

The thresholds `flat_std` and `min_std` are absolute numbers, so they need a known unit. The EMG, EEG and MEG presets convert inputs to a common working unit with a `Scale` stage. ECoG and fNIRS keep the declared input unit.

| Preset | Working unit | Default input unit |
|---|---|---|
| `wrist-semg`, `hd-emg`, `eeg-consumer`, `eeg-research` | microvolts (uV) | uV (BrainFlow and most LSL bridges send microvolts) |
| `meg` | femtotesla (fT); fT/m for gradiometers | T (MNE loads MEG files in tesla and tesla per metre) |
| `intracortical` | none (binned features) | none |

- Raw LSL streams and file readers can declare one unit per channel. The live MEG preset uses those units in sample-column order. Magnetometers convert to fT and gradiometers to fT/m before filtering and normalization.
- For an MNE FIF recording, select the same channels for samples and metadata. After `raw.pick("meg")`, build the pipeline with `preset("meg", raw.info["sfreq"], len(raw.ch_names), info=raw.info)` and pass it `raw.get_data().T`. This uses MNE's calibrated SI values. With no declared units the MEG preset keeps its T default. You can also pass an explicit `unit`, such as `unit=["T", "T/m", "T/m"]`.
- Known units: V, mV, uV (also µV, microvolts), nV; T, pT, fT (also tesla, femtotesla); T/m, fT/cm.
- A unit of the wrong kind (tesla for an EEG preset) raises `ValueError`.
- An unknown unit (for example `"ADC counts"`) gives no conversion. The chain notes it. Then `flat_std` and `min_std` are in that unit; set them yourself.
- Voltage presets convert each recognized unit separately. EEG columns labelled V and mV scale by 1,000,000 and 1,000 respectively to reach microvolts. If some channels declare a physical unit and others have blank labels or uncalibrated counts, the live preset stops before decoding. A command-line override must agree with the declared physical units. Select calibrated channels or convert the counts with the device calibration before replay. An EEG source with no unit labels retains its default or explicit input unit.
- `unit=None` means "not declared": no conversion and no check.
- `open_processed` takes the unit that the stream declares (EDF and OpenBCI GUI files, the `<unit>` of each channel in an LSL stream description), else the unit of the device profile. `ProcessedSource` refuses a chain whose input unit is different from the unit that the source declares.

## Checked on real recordings

In December 2026 we ran the presets on public recordings (no new hardware). The numbers are in the [preset validation results](../experiments/2026-12-01-p4-31-preset-validation/results.md).

| Preset | Checked on | Result |
|---|---|---|
| `wrist-semg` | KT-sEMG, emg2qwerty, Toronto sEMG (14 recordings) | No clip or flat flags. Z-score scale 0.98-1.03. Key-press features agree with the reference processing (correlation 0.93-0.98). |
| `hd-emg` | not checked (no high-density data) | - |
| `eeg-consumer` | PhysioNet EEGMMIDB, two OpenBCI Cyton files | The median robust bulk scale was 0.99 on PhysioNet. The two Cyton files differed in [scale and clamp frequency](#consumer-eeg-scale-and-clamp). |
| `eeg-research` | PhysioNet EEGMMIDB (64 channels) | No false flags. Z-score scale 0.98. |
| `meg` | SpanishBCBL (3 subjects) | Flags only dead or saturated channels. Robust z-score scale 1.04 (plain: 0.94). Units (T, T/m) are right. |
| `intracortical` | Brain-to-Text '24, T12 (3 sessions) | Equal to the T12 recipe (correlation 0.999). |

What changed:

- The clip fraction went from 1 % to 5 % (presets and the `ArtifactFlags` stage default). At 1 %, 10-12 % of clean EEG blocks (160 Hz, 1 uV steps) were flagged as clipped, because 2 samples tied at the block maximum. At 5 %, the share is at most 0.03 %.
- The line-noise flag now measures the mains left after the notch (see [Line-noise flag](#line-noise-flag)). Before, it measured the mains share of the raw power and was on for 93-98 % of raw Cyton blocks and 2-19 % of resting KT-sEMG blocks. Now: 0-0.7 % and 0-0.2 %.
- `eeg-consumer` and `meg` use the robust z-score. EMG, `eeg-research` and `intracortical` keep the plain one (the evidence is in the results).

What to know:

- **KT-sEMG units are unverified.** The [dataset description](https://api.datacite.org/dois/10.7910/dvn/av6xir) lists 32 CSV channels sampled at 2,000 Hz. The [acquisition methods, p. 3](https://arxiv.org/pdf/2109.10743#page=3) report 16-bit sampling and a gain of 1,000. A [related hardware report](https://www.nokia.com/sites/default/files/2024-11/lstm-cnn_enabled_fine-grained_human-machine_interface_using_semg.pdf) describes a 25 mV acquisition scale. Neither source specifies how the export software converted amplifier readings into CSV values. Do not divide the stored values by the gain or use the acquisition range as a conversion factor. The [CSV reader](../src/fidetype/adapters/kt_semg.py) preserves the original amplitude scale as `float32`. Keep that scale for the [pretrained decoder](pretrained-decoders.md). The `wrist-semg` preset defaults to `uV`, but that default cannot establish the file unit. Before reporting voltages or applying physical thresholds, obtain an author statement naming the CSV unit or a documented conversion from stored values to volts. Sample magnitudes alone cannot establish the conversion.
- **MEG rate.** The SpanishBCBL files are 2048 Hz or 1000 Hz. Pass the real rate as `fs`.

### Research EEG with large voltage swings

Keep the plain z-score and common-average reference as a starting point. In a [paired check of 13 continuous research EEG recordings](../experiments/2026-12-16-research-eeg/results.md), we counted each second in which any channel had a peak-to-peak range of at least 200 µV. The channel could change from second to second. Nine recordings met this condition in at least 10% of measured seconds. This screen identifies large swings without assigning a cause.

With the common average enabled, robust scaling brought the central spread closer to 1 in six of those nine recordings. The median share of output values at ±5 rose from 0.189% to 1.252%. The common average usually reduced the range on lower-amplitude channels, but some channels picked up a larger swing. Inspect noisy channels before using them in the reference. Check the spread and the output limits together before changing `z_robust` or `car`. This comparison did not measure decoder accuracy.

### Weak mains on wrist EMG

On three KT-sEMG runs with a 60 Hz peak, setting the notch to 50 Hz triggered `line_noisy` on **13.37%** of one-second channel-blocks on average (7.30% to 22.43% by run). The runs covered 385 seconds on 32 channels, or 12,320 channel-blocks. Each run had equal weight in the mean.

| Residual power threshold | Wrong notch (50 Hz) | Matched notch (60 Hz) |
|---|---:|---:|
| 0.50 (default) | 13.37% | 0.13% |
| 0.10 | 56.53% | 8.11% |

The lower threshold also flagged more blocks with the matched notch. These are flag rates under two settings. The recordings had no independent fault labels. On the two consumer EEG files, the default threshold with the wrong notch flagged these shares of one-second channel-blocks.

- OpenBCI GUI sample, 590 of 712 (82.87%)
- Mendeley, 2,451 of 2,880 (85.10%)

Set `line_hz` from the recording site's mains frequency. Check the raw spectrum near 50 and 60 Hz and inspect `line_residual` after filtering. If the peak is weak, confirm the setting from the recording notes before changing the threshold.

### Consumer EEG scale and clamp

Long artifacts can shift the running quartiles. On the Mendeley Cyton + Daisy file the robust bulk scale reached **0.62**. A value of 1 is the reference for standardized Gaussian output. Bulk scale is the median across channels of each channel's interquartile range divided by 1.349. It is dimensionless. The median robust output standard deviation on that file was 1.10, so checking standard deviation alone would miss the smaller central spread.

Both variants used `z_clip=5`. The [validation aggregates](../experiments/2026-12-01-p4-31-preset-validation/results/summary.json) exclude the first 65 seconds from these scale and clamp measurements (60 seconds of warm-up plus 5 seconds). Each channel at each time point counts once. We reconstructed the counts from the reported shares, durations, channel counts and sampling rates.

| Recording and measured interval | Bulk scale, plain → robust | Values at either limit (±5), plain | Values at either limit (±5), robust |
|---|---:|---:|---:|
| Mendeley, last 115 of 180 s, 16 channels at 125 Hz | 0.19 → 0.62 | 779 / 230,000 (0.34%) | 5,513 / 230,000 (2.40%) |
| OpenBCI GUI sample, last 24 of 89 s, 8 channels at 250 Hz | 0.80 → 1.08 | 761 / 48,000 (1.59%) | 1,844 / 48,000 (3.84%) |

**Check the output clamp separately from input clipping.** The preset computes artifact flags before the z-score. On the GUI sample, none of the 89 one-second blocks had a clipped, flat or line-noisy channel, even though 1,844 robust output values reached a limit. On Mendeley, all 180 blocks had at least one such flag. These block counts cover the entire file and were unchanged between the two scaling methods.

For each channel, count values at either limit after warm-up and divide by the number of output values in the same interval. Compare the result and bulk scale with the decoder's calibration recordings. Check sustained disturbances and channels stuck at a rail before adjusting `z_clip`. The comparison did not isolate the effect of disabling the clamp or measure decoder accuracy.

## Limits

- **Causal filters are not zero-phase filters.** A causal filter delays the signal, and the delay changes with frequency. Decoders trained on zero-phase (offline) features see different numbers. Train a new decoder on the preset output, and use the same preset live.
- `Pipeline.delay_s` adds resampler delay and the group delay of each IIR filter in the signal path, using each stage's sample rate. Read `delay_frequency_hz` in `pipeline.describe()` for the frequency used. The pipeline takes the shared pass band below all Nyquist limits, splits it at the notch frequencies, and uses the centre of the widest interval (the lower one in a tie). When custom filters have disjoint pass bands, it applies the same rule between zero and the lowest Nyquist limit. A pipeline without an active IIR filter reports a null reference frequency. A custom filter can have a zero at the reference frequency. Its phase is then undefined, and the pipeline reports a null delay. The estimate describes a narrowband signal at the reference frequency. It excludes windowing, adaptive normalization, buffering and processing time.
- A gap resets the filters. After the gap, the filters show a short start transient again.
- The presets have not run live on real devices. The project has no EEG or EMG hardware. The tests use synthetic signals, the BrainFlow fake board and scripted LSL streams. The presets ran offline on public recordings (see [Checked on real recordings](#checked-on-real-recordings)).
- The thresholds of the artifact flags are checked on a few public recordings, not tuned on labelled artifacts.
- No pretrained decoder uses a preset yet.

### MEG noise removal

The [SpanishBCBL validation](../experiments/2026-12-01-p4-31-preset-validation/results.md)
checked the causal preset on 450 seconds of public MEG from three participants.
It measured channel flags, scaling and filter response with no spatial separation.
In a separate [startup check](../experiments/2026-12-01-p4-31-preset-validation/meg-prefix-results.md),
replacing the fourth second with zeros left all 900 earlier output rows and
nine completed flag reports unchanged. This check used fixed two-second chunks.

The `meg` preset uses `info` to read channel units. It does not build a spatial filter.
[Signal-space separation (SSS)](https://mne.tools/stable/auto_tutorials/preprocessing/60_maxwell_filtering_sss.html)
can use a fixed projection on each sample, but building it requires sensor positions and
orientations that the stream may lack. Temporal SSS (tSSS) also compares signals across
a time window. The offline MEG pipeline uses 10-second windows by default. Earlier samples
depend on later samples in the window, so the causal preset cannot reproduce that result
as samples arrive.

For offline processing, keep the original MEG channels and sensor geometry. Mark bad
channels before calling [MNE's `maxwell_filter`](https://mne.tools/stable/generated/mne.preprocessing.maxwell_filter.html).
The pipeline uses head coordinates and fits the origin automatically, so retain the
device-to-head transform and head digitization points. For Neuromag systems, use matching
fine calibration and cross-talk files when available. Set `st_duration=10.0` for tSSS
or `st_duration=None` for spatial SSS alone.

## See also

- [Consumer devices](consumer-devices.md): the device profiles that `open_processed` opens.
- [Live decode](live-decode.md): `fidetype live` and its sources.
- [Device support](device-support.md): which devices and datasets work.
