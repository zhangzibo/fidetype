# Signal processing for each sensor type

Built-in, causal filters and normalisation for EMG, EEG, MEG and intracortical signals. Use them when you connect a new sensor and do not want to build your own processing chain.

**Status:** Experimental ([status levels](glossary.md#status-levels))

The package is `fidetype.signal`. It is opt-in. The pretrained decoders keep their own processing, and their results do not change. Use the presets to train **new** decoders, and use the same preset when the decoder runs live.

## What it gives you

- **Stages.** Small building blocks that you can chain: band-pass, notch, re-reference, envelope, normalisation, artifact flags and resampling.
- **Presets.** One ready chain per sensor type. Each value comes from a decoder or a page in this repository. The table in [Presets](#presets) gives the source of each value.
- **Live use.** A wrapper that puts a chain in front of any live source: a [consumer device](consumer-devices.md) through BrainFlow or LSL, a file replay, or the synthetic source.

Every stage is **causal**: an output sample uses only the input samples up to that time. So the same code runs on a recorded array (offline) and on a live stream, one chunk at a time. **The chunked output is equal to the offline output** (to float rounding). The tests check this for every stage and every preset, with chunks of 0, 1, 3, 7, 13, 64, 250 and 999 samples.

```
raw samples -> flags -> notch -> band-pass -> re-reference -> envelope -> resample -> z-score -> decoder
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

- Markers, `lost` and `gap` pass through unchanged.
- After a gap or a lost stream, the chain starts again from a clean state. A filter must not join two signals across a hole.
- Each output sample gets the time of the last input sample that it uses. A resampled stream keeps the clock of the source.
- The wrapper refuses a chain that was made for a different channel count or sample rate.

The chain runs before the decoder. The [Collector](collector.md) works on decoded events (text and scores), not on raw samples, so the chain does not go into the Collector.

`fidetype live` does not use the presets yet. To use one in a live decode today, wrap the source in Python as shown above.

## Stages

All stages take `(samples, channels)` arrays. Each stage has `process(chunk)` (live), `run(x)` (offline: reset, then process) and `describe()` (its values).

| Stage | What it does | Main options |
|---|---|---|
| `BandPass` | Butterworth high-pass, then low-pass. A low-pass edge above 0.45 x the sample rate is lowered to that value (the chain notes it). | `low_hz`, `high_hz`, `order_low`, `order_high` |
| `HighPass`, `LowPass` | One Butterworth filter. | `cut_hz`, `order` |
| `Notch` | Notch filters at the mains frequency and its harmonics. | `line_hz`, `q` (30), `harmonics`, `max_hz` |
| `CommonAverage` | Subtracts the mean of the reference channels from each channel. | `ref` (channel indices; default all) |
| `Bipolar` | One output channel `x[a] - x[b]` per pair. | `pairs` |
| `Rectify` | Absolute value. | none |
| `Envelope` | Moving RMS over the last `window_s` seconds (rectify and smooth in one step). | `window_s` (0.02) |
| `RunningZScore` | Per-channel online z-score from past samples only. During the warm-up it uses all samples so far. After the warm-up the statistics update every `step_s` and forget with time constant `forget_s` (`None`: they stay fixed). | `warmup_s`, `forget_s`, `step_s`, `clip` |
| `ArtifactFlags` | Reports on blocks of `block_s` seconds: clipped channels, flat channels and the line-noise ratio. The data pass through unchanged. Put it first. | `block_s`, `clip_level`, `flat_std`, `line_hz`, `line_ratio_max` |
| `Resample` | Rational resampling (polyphase FIR with an anti-alias filter). | `fs_out` |
| `Pipeline` | A chain of stages for one stream. | `stages`, `fs`, `channels` |

The filters start in the steady state of the first sample. Thus a large DC offset (common on EEG boards) does not cause a long start transient. Use `init="zero"` to start from zero.

The filters need only numpy. If scipy is installed, they use it for speed. The results are the same.

## Presets

| Preset | For | Stages | Source of the values |
|---|---|---|---|
| `wrist-semg` | Wrist and forearm sEMG bands and armbands (bipolar electrodes) | flags, band-pass 20-450 Hz (orders 4 and 8), notch (mains and each harmonic below 450 Hz, Q 30), z-score. Option `envelope=True` adds a 20 ms moving RMS. | The band, the orders and Q 30: the filters of the pretrained Toronto sEMG decoder. 2000 Hz default rate: the emg2qwerty, KT-sEMG and Toronto datasets. 20 ms envelope: the onset detector of [live decode](live-decode.md). |
| `hd-emg` | High-density EMG grids (monopolar) | `wrist-semg` plus a common average reference | The `wrist-semg` values. The common average reference is our choice: the repository has no high-density decoder yet. |
| `eeg-consumer` | Headbands and small boards (1-16 channels) | flags, notch (mains and 2nd harmonic, Q 30), band-pass 0.5-45 Hz (order 4), z-score clamped at 5. No re-reference. | Band, notches and clamp: the SpanishBCBL MEG pipeline (no EEG decoder in the repository has its own filters yet). No re-reference: these devices have few channels. |
| `eeg-research` | Lab caps (32 or more channels) | `eeg-consumer` plus a common average reference | The `eeg-consumer` values. The common average reference is our choice for many channels. |
| `meg` | MEG systems | flags, notch at mains and 2nd harmonic, band-pass 0.5-45 Hz, resample to 100 Hz, z-score clamped at 5 | The SpanishBCBL MEG pipeline. That pipeline also uses tSSS and per-block robust scaling. The preset cannot do these causally, so it is an approximation. |
| `intracortical` | Binned features from implants (threshold crossings, spike-band power) | z-score clamped at 10, no filters | Clamp 10: the T12 decoder recipe. The bins are already features (10 ms or 20 ms bins). |

Shared values in every preset:

- **Z-score.** Steps of 10 ms and a forgetting time of 60 s: the causal z-score of the onset detector. A warm-up of 60 s: the KT-sEMG reference decoder, which standardises with the first minutes of a session.
- **Artifact flags.** Blocks of 1 s. A channel is flat when its standard deviation is below 1e-6. It is clipped when 1 % or more of a block sits at the rail (`clip_level`) or, with no `clip_level`, at the block maximum or minimum. It is line-noisy when half or more of the block power is within 1 Hz of the mains frequency or its harmonics. These thresholds are our choice. Set them for your device.

`preset_for_profile(profile)` picks a preset for a device profile. EMG profiles get `wrist-semg`. EEG profiles get `eeg-consumer`, or `eeg-research` for lab amplifiers and devices with 32 or more channels. For an LSL bridge with no fixed rate, give `fs` and `channels`.

Every option of a preset can be changed, for example `preset("meg", 1000.0, 306, fs_out=50.0, line_hz=60.0)`.

## Limits

- **Causal filters are not zero-phase filters.** A causal filter delays the signal, and the delay changes with frequency. Decoders trained on zero-phase (offline) features see different numbers. Train a new decoder on the preset output, and use the same preset live.
- `Pipeline.delay_s` gives only the delay of the resampling filter. The IIR filters add their own delay on top.
- The presets have not run on real devices. The project has no EEG or EMG hardware. The tests use synthetic signals, the BrainFlow fake board and scripted LSL streams.
- The thresholds of the artifact flags are not tuned on real recordings.
- The `meg` preset has no tSSS (it needs the whole recording and MNE).
- No pretrained decoder uses a preset yet.

## See also

- [Consumer devices](consumer-devices.md): the device profiles that `open_processed` opens.
- [Live decode](live-decode.md): `fidetype live` and its sources.
- [Device support](device-support.md): which devices and datasets work.
