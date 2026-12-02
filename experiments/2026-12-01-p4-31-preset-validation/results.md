# P4-31: signal presets on real recordings

**Task:** P4-31 (gap 339). The thresholds, references and unit defaults of the signal presets (`src/fidetype/signal/presets.py`) were our choice, not checked on real data. This run checks them on public recordings that were already on this PC. Nothing was downloaded.

**Script:** [`validate.py`](validate.py). Aggregate numbers: [`results/summary.json`](results/summary.json) (mean, min and max over the recordings of each dataset and variant). The per-recording numbers stay local (`bci-data/derived/p4-31-preset-validation/`; the follow-up files end in `-v2`). CPU only, about 80 s for the first run and 190 s for the follow-up.

The [follow-up](#follow-up-line-flag-and-robust-z-score) (same day) redefines the line-noise flag and adds a robust z-score. `summary.json` now holds the follow-up run. The tables before the follow-up section give the numbers of the first run.

## Method

- Each preset runs chunk by chunk (1 s chunks; 5 s for MEG), as in a live stream.
- The mains frequency comes from the raw spectrum (a peak at 50 or 60 Hz with 3 dB or more of prominence). When no peak is clear, the chain uses the mains of the recording site (Toronto: 60 Hz) or the default 50 Hz.
- **Clean blocks.** A channel-block (1 s, 1 channel) is "clean" when its detrended standard deviation is within 1/3 and 3 times the median of that channel. This test does not use the flags. A flag on a clean block is a likely false flag.
- **Z-score scale.** The per-channel standard deviation of the output after the 60 s warm-up, plus 5 s. Target: 1. For recordings shorter than 65 s, we use all samples after 5 s ("z_all").
- **Pass band.** The median spectrum over the channels, before and after the chain. Gains are in dB relative to the median gain in the pass band. Resolution: 2 Hz (EMG) and 0.25 Hz (EEG and MEG).
- **EMG agreement.** KT-sEMG and emg2qwerty: `kt_semg.window_features` + `standardize_run` at each key press after 70 s, computed on the file signal and on the preset output. Then the per-feature correlation over the key presses. Toronto: 50 ms RMS envelopes of `toronto_clean` (zero phase) against the preset, per channel.
- **Intracortical.** The per-channel correlation with `b2t24_normalise` (the T12 recipe).

## Data

| Dataset | Licence | Sample | Preset |
|---|---|---|---|
| KT-sEMG (Nokia) | CC BY 4.0 | 3 runs, 385 s, 32 ch, 2000 Hz | `wrist-semg` |
| emg2qwerty | CC BY-NC-SA 4.0 | 3 sessions (3 users), 540 s, 32 ch | `wrist-semg` |
| Toronto sEMG typing | CC BY 4.0 | 8 recordings (4 participants), 124 s, 16 ch | `wrist-semg` |
| SpanishBCBL MEG | CC BY-NC 4.0 | 3 subjects, 450 s, 306 ch, 2048 Hz | `meg` |
| PhysioNet EEGMMIDB | ODC-By 1.0 | 2 runs, 186 s, 64 ch, 160 Hz | `eeg-research`, `eeg-consumer` |
| OpenBCI GUI sample (Cyton) | MIT | 1 file, 89 s, 8 ch, 250 Hz | `eeg-consumer` |
| Mendeley cp586sfzrt (Cyton + Daisy) | CC BY 4.0 | 1 file, 180 s, 16 ch, 125 Hz | `eeg-consumer` |
| Brain-to-Text '24 (T12) | CC0 1.0 | 3 sessions, 7546 s, 512 features, 50 Hz | `intracortical` |

Only aggregate numbers are in the repository. No text, no per-trial data and no samples.

## Results

Mean over the recordings (min-max in brackets). Flags are shares of channel-blocks. All flags use the **new** clip fraction (5 %).

| Dataset | Clipped (clean) | Flat (clean) | Line-noisy (clean) | Z std after warm-up | Agreement |
|---|---|---|---|---|---|
| KT-sEMG | 0 (0) | 0 (0) | 0.074 (0.080) [0.015-0.188] | 1.03 [0.98-1.07] | 0.94 [0.92-0.95] |
| emg2qwerty | 0 (0) | 0 (0) | 0.004 (0.003) | 0.98 [0.96-0.99] | 0.98 [0.97-0.99] |
| Toronto | 0 (0) | 0 (0) | 0 (0) | 1.01 (z_all) | 0.93 envelope; RMS ratio 0.97 |
| SpanishBCBL MEG | 0.007 (0) | 0.015 (0) | 0 (0) | 0.94 [0.82-1.00] | - |
| PhysioNet, research | 0 (0) | 0 (0) | 0 (0) | 0.98 | - |
| PhysioNet, consumer | 0 (0) | 0 (0) | 0 (0) | 0.98 | - |
| OpenBCI GUI sample | 0 (0) | 0 (0) | 0.975 (0.975) | 1.17 | - |
| Mendeley | 0.002 (0) | 0.060 (0) | 0.927 (0.992) | 0.55 | - |
| B2T '24 T12 | - | - | - | 0.98 [0.93-1.00] | 0.999 with `b2t24_normalise` |

### Clip fraction (changed: 1 % -> 5 %)

With no `clip_level`, a channel is "clipped" when the share of samples at the block maximum (or minimum) reaches `clip_fraction`. At 160 Hz, 1 % of a block is 2 samples. PhysioNet EEG has 1 uV steps, so two samples often tie at the block maximum.

| Clip fraction | PhysioNet clean blocks flagged | All other datasets, clean blocks |
|---|---|---|
| 0.01 (old) | 0.102-0.115 | 0-0.0007 |
| 0.02 | 0.001 | 0 |
| 0.05 (new) | 0-0.0003 | 0 |
| 0.10 | 0-0.0003 | 0 |

The real faults are still found at 5 %. MEG: 1-4 channels per recording are flagged clipped in most blocks at every fraction (0.01-0.10), and 1-9 channels flat; none of these blocks passes the clean test. Mendeley: one channel sits at the Cyton rail (187,500 uV). The default flags it as flat (6 % of channel-blocks). With `clip_level` at the rail, it is also flagged clipped.

### Units

| Dataset | Unit in the file | Band RMS (median) | Default right? |
|---|---|---|---|
| Toronto | uV (Intan, 0.195 uV steps) | 12.1 uV | yes (`uV`) |
| emg2qwerty | not stated | 9.5 | consistent with uV |
| KT-sEMG | not stated | 0.032 | **no**: 0.032 uV is below any amplifier noise; mV (32 uV) is likely. Give `unit="mV"`. The thresholds still work (1e-6 is far below 0.03). |
| PhysioNet | uV (EDF header) | 42.5 uV (22.7 after the common average) | yes |
| OpenBCI files | uV | 30-43 uV | yes |
| SpanishBCBL MEG | T, T/m (MNE) | mag 1140 fT, grad 7270 fT/m (73 fT/cm) | yes (`T`, per channel `T/m`) |

The MEG files are 2048 Hz (49 of 58 files checked) or 1000 Hz (9 of 58). The `meg()` docstring said "1000 Hz, as the SpanishBCBL recordings". We corrected the docstring. The default rate stays 1000 Hz.

### Pass band (gain relative to the pass band, dB)

| Dataset | At low edge | At high edge | Below band | Above band |
|---|---|---|---|---|
| KT-sEMG | -3.0 | -2.9 | -38.3 | -48.1 |
| emg2qwerty | -1.6 | -3.0 | -14.4 (the file is already high-passed) | -61.7 |
| Toronto | -2.0 | -2.8 | -28.2 | -77.5 |
| SpanishBCBL MEG | -5.7 | -4.0 | -18.4 | (output 100 Hz) |
| PhysioNet, consumer | -3.2 | -3.2 | -11.4 | -50.1 |
| PhysioNet, research | -5.2 | -2.5 | -13.0 | -42.6 |
| OpenBCI GUI sample | -11.5 | -3.1 | -26.9 | -22.1 |
| Mendeley | -2.3 | -4.0 | -14.1 | -46.7 |

The edges are near -3 dB where the raw drift is small. With large drift (MEG: 47-60 % of the raw power below 0.5 Hz; OpenBCI: DC offsets of about 15,000 uV) the low-edge value is lower. We think this is spectral leakage of the 0.25 Hz bins, not a filter fault. In the sEMG chains, the notch gives -2 to -9 dB at the first mains bin (2 Hz resolution). In the EEG and MEG chains the mains frequency is above the 45 Hz band edge.

## Changes

1. `FLAG_CLIP_FRACTION` 0.01 -> 0.05 (all presets with flags). Reason: the table above.
2. `meg()` docstring: the real SpanishBCBL rates.
3. `tests/test_signal.py`: the "every option can be changed" test used `clip_fraction=0.05`, now the default. It now uses 0.1.

## Not changed (evidence not clear)

- **Line-noise threshold (0.5).** (Superseded by the follow-up below.) It never fires on PhysioNet, MEG or Toronto (95th percentile of the ratio: 0.01-0.06). On raw OpenBCI Cyton data it fires on 93-98 % of blocks, also at 0.9 (62-94 %). Mains noise really holds most of the raw power there (80-95 % of it), and the notch removes it. On KT-sEMG it fires on 2-19 % of blocks, mostly where the muscles rest. No single threshold separates "bad contact" from "normal raw mains". The flag may need a new definition, for example after the notch or relative to the pass band (open gap).
- **Flat threshold (1e-6 of the working unit).** It flagged only dead or railed channels (MEG, Mendeley). It gave no flags on clean blocks.
- **Z-score (60 s warm-up, 60 s forgetting time).** (See the follow-up below for the robust z-score.) The median output std after warm-up is 0.94-1.03 on 6 of 8 datasets. The OpenBCI GUI sample gives 1.17 (only 24 s after the warm-up, with blinks and jaw clenches). Mendeley gives 0.55: large artifacts (95th percentile of the band RMS: 774 uV) inflate the running variance. A robust scale (median / IQR, as in the offline MEG pipeline) could help. That needs a new stage (open gap).
- **Clamp 5 (EEG, MEG) and 10 (intracortical).** At most 1.6 % of samples hit the clamp (OpenBCI GUI sample, with blinks and jaw clenches); elsewhere 0-0.3 %.
- **References.** `eeg-research` (common average) on 64-channel PhysioNet: same z scale as `eeg-consumer`, band RMS 22.7 uV against 42.5 uV. No data shows a better choice. `hd-emg`: no high-density EMG data on this PC, not checked.
- **Unit defaults.** They match every file whose unit is known.

## Follow-up: line flag and robust z-score

Same data, same chunking. Each preset ran with the plain and the robust z-score (`z=plain`, `z=robust`). The `wrong-line` runs set the notch to the other mains frequency (60 Hz instead of 50 Hz, or the reverse): a notch failure on real mains.

### Changes

1. **Line-noise flag: residual after the notch.** `ArtifactFlags` runs its own copy of the chain's notch and band-pass (`line_after`) and measures `line_residual`: the power within 1 Hz of 50 Hz, 60 Hz, `line_hz` and their harmonics (3), over the power of the filtered block. `line_noisy` = `line_residual >= 0.5`. The raw ratio stays in each report (`line_ratio`), and `line_flag="raw"` gives the old flag.
2. **Robust z-score.** New stage `RobustZScore` (median / IQR, causal, chunked = offline) and preset option `z_robust`. On by default for `eeg-consumer` and `meg`.
3. **`ArtifactFlags` stage default** `clip_fraction` 0.01 -> 0.05, the same as the presets.
4. `src/fidetype/data/spanishbcbl.py` docstring: "1 kHz" -> "2048 Hz or 1000 Hz".

**Why the residual, not a ratio to the pass band.** On the raw Cyton files the mains holds 80-95 % of the raw power. The EEG band holds much less. So a ratio of mains to pass-band power is also high on almost every block, and no threshold separates them. But the notch removes this mains, so the decoder does not see it. The residual measures what the decoder gets. It fires when the notch fails: a wrong `line_hz` (both 50 and 60 Hz are checked), a mains frequency off its nominal value, or mains too strong for the notch skirts.

### Line flag, before and after

Share of channel-blocks flagged line-noisy. Mean over the recordings.

| Dataset | Before (raw ratio) | After (residual) | After, clean blocks | Residual p99 / max | Notch at the wrong mains: before / after |
|---|---|---|---|---|---|
| KT-sEMG | 0.074 | 0.001 | 0.000 | 0.14 / 0.68 | 0.000 / 0.134 |
| emg2qwerty | 0.004 | 0.003 | 0.003 | 0.26 / 0.51 | - |
| Toronto | 0 | 0 | 0 | 0.15 / 0.19 | - |
| SpanishBCBL MEG | 0 | 0 | 0 | 0.01 / 0.05 | - |
| PhysioNet (both presets) | 0 | 0 | 0 | 0.007 / 0.03 | - |
| OpenBCI GUI sample | 0.975 | 0 | 0 | 0.09 / 0.12 | 0.000 / 0.829 |
| Mendeley | 0.927 | 0.007 | 0.008 | 0.45 / 0.71 | 0.000 / 0.851 |

- The flag no longer fires on normal raw mains (Cyton: 93-98 % -> 0-0.7 %; KT-sEMG: 7.4 % -> 0.1 %).
- With the notch at the wrong mains frequency, the old flag gave 0 (it looks only at `line_hz`). The new flag finds 83-85 % of the Cyton blocks and 13 % of the KT-sEMG blocks. KT-sEMG has weak mains, so most of its blocks stay below 0.5 even without a working notch.
- The threshold stays 0.5. On the real recordings the residual is below 0.5 on 99 % of channel-blocks (worst p99: 0.45, Mendeley).

### Z-score scale, plain and robust

Median over channels of the output scale after the warm-up. "std": standard deviation. "IQR": IQR / 1.349 (the scale of the bulk of the samples; 1 for Gaussian data). Clamp: share of samples at the clamp.

| Dataset | Plain std / IQR | Robust std / IQR | Clamp plain / robust | Agreement plain / robust |
|---|---|---|---|---|
| Mendeley (`eeg-consumer`) | **0.54 / 0.19** | 1.10 / 0.62 | 0.003 / 0.024 | - |
| OpenBCI GUI sample | 1.17 / 0.80 | 1.62 / 1.08 | 0.016 / 0.038 | - |
| PhysioNet (both presets) | 0.98 / 0.95 | 1.03 / 0.99 | 0.0001 / 0.0007 | - |
| SpanishBCBL MEG | 0.94 / 0.86 | 1.04 / 0.98 | 0.0005 / 0.0016 | - |
| KT-sEMG | 1.03 / 0.53 | 2.08 / 1.03 | - | 0.94 / 0.96 |
| emg2qwerty | 0.98 / 0.58 | 1.73 / 1.01 | - | 0.98 / 0.98 |
| Toronto | 1.01 (z_all) | 1.18 (z_all) | - | 0.93 / 0.93 |
| B2T '24 T12 | 0.98 / 0.57 | 1.43 / 0.83 | 0.0004 / 0.023 | **0.999 / 0.949** |

Defaults (only where the evidence supports them):

- **`eeg-consumer`: robust on.** With artifacts, the plain z-score shrinks the bulk of the signal (Mendeley: IQR scale 0.19; the scale of the plain output was 0.55 in the first run). The robust one gives 0.62. On clean EEG both give about 1. The artifact samples go to the clamp instead (2.4-3.8 % of samples).
- **`meg`: robust on.** Robust IQR scale 0.98 and std 1.04, against 0.86 and 0.94 for the plain one (std per subject: 0.97-1.07 against 0.82-1.00). The offline MEG pipeline also scales by median / IQR.
- **`eeg-research`: plain.** Only clean PhysioNet data: no gain shown.
- **EMG presets: plain.** EMG is bursty by nature. The robust output has std 1.7-2.1, and the reference `standardize_run` uses mean / std. The key-press agreement is about the same.
- **`intracortical`: plain.** The plain z-score equals the T12 recipe (0.999); the robust one does not (0.949).

Mendeley stays at 0.62, not 1: its artifacts last long enough to move the running quartiles. A synthetic test (1 s bursts at 100 times the amplitude) keeps the robust scale within 15 % of the true value, while the running standard deviation grows more than 10 times.

## Open gaps

- Line flag: no labelled mains faults were available. The residual threshold (0.5) is checked only on clean recordings and on a simulated notch failure (wrong mains frequency). On weak-mains data (KT-sEMG) a wrong `line_hz` is found in only 13 % of blocks.
- Robust z-score: Mendeley gives a bulk scale of 0.62, not 1 (long artifacts). `eeg-research` was not checked on artifact-heavy data. The start window (1 s) and the quartile gains are our choice.
- `hd-emg` and its common average: no data.
- KT-sEMG unit: likely mV, but the dataset does not say.
- The clean-block test is a simple heuristic. No labelled artifact data was available to measure the true detection rate of each flag.
