# Pre-registration: EMG "confirm" detector on the Toronto sEMG typing set (card C4, P21-09)

Written 2026-12-19, before any detector was fitted on real EMG. Before writing it we looked only at the file layout, channel names, sample rate and keylog lines of one session (no EMG values, no features). The SHA-256 of this file is frozen in `freeze.json` before `prep.py` cuts any window. A change after the freeze is a dated amendment at the end of this file. It never replaces the text above it.

## Question
Can a small, numpy/scipy-only detector give a calibrated probability that a wrist / forearm sEMG window holds one deliberate "confirm" gesture (state `"confirm"` in ghost contract v1)? The trust guard will use it as an explicit confirm channel. So the key metric is the **false-confirm rate**: how often other hand activity or rest crosses the confirm threshold, at a fixed detection rate, on **people the detector has never seen**.

## Data choice
| Option | Licence | People | Use here |
|---|---|---|---|
| Toronto sEMG typing (Achituve et al. 2025, doi:10.5683/SP3/KV65VI) | CC BY 4.0 | 19, 2 sessions each | **Primary.** Held-out-person test is possible. |
| KT-sEMG (Nokia, doi:10.7910/DVN/AV6XIR) | CC BY 4.0 | 1 | Not used: one typist, so no held-out-person result. |
| emg2qwerty (Meta) | CC BY-NC 4.0 | 108 | Not used: non-commercial licence. |

Local copy: `<bci-data>/raw/toronto-semg/extracted/CleanData/` (MD5 of the zip verified 2026-11-11). Reader: `fidetype.adapters.toronto_semg` (`list_recordings`, `read_rhd`, `parse_keylog`, `load_lag_timings`, `key_events`), imported, not changed. Files marked `Used = No` in `Warnings.csv` are dropped (matched by file stem).

Recording facts (from the adapter docs and the M6-07 run): 16 bipolar channels (8 per forearm), 2 kHz, about 16.4 s per recording. Each recording: 5 space-bar presses, then 10 presses of one letter, metronome paced (median 0.79 s between presses).

## Definition of "confirm"
- **Positive (confirm)**: a **space-bar press** (a thumb press). It is the one gesture that every person makes in every recording (about 10,000 presses), so a held-out-person test has enough positives.
- **Negatives**, two kinds:
  1. **Other activity**: presses of any letter key (26 other finger gestures of the same hands). This is the hard, realistic negative: hand activity that is not the confirm gesture.
  2. **Rest**: windows that lie at least 0.3 s away from every keylog entry of the recording (any key). At most 6 per recording, spread evenly over the eligible start times (candidate grid every 0.25 s).
- Alignment: key time in the recording = keylog time - file start + `Lag` (adapter `key_events`). Oracle key timing; this is not a sliding-window online test (see Limits).

## Window, features and model (in `src/fidetype/ghost/detectors/emg_confirm.py`)
- Window: -0.2 to +0.3 s around the aligned key time (1,000 samples at 2 kHz). `Detector.window = (-0.2, 0.3)`.
- Per window, alone (so the same code runs online): zero-phase Butterworth band-pass 20-450 Hz (order 4) and a 60 Hz notch (Q 30).
- Divide each channel by the **label-free baseline**: the median RMS of that channel over all consecutive, non-overlapping 0.5 s blocks of the session (all recordings of one person-day, no event times used). This is allowed on a test session because it uses no labels and no key times.
- Features per channel, in 4 equal sub-windows (125 ms): log RMS, log MAV (mean absolute value), log WL (waveform length per sample). 16 x 3 x 4 = 192 features.
- Standardise with the fit-split mean and SD. Shrinkage LDA (Ledoit-Wolf covariance of the class-centred fit data; `ledoit_wolf` imported from the P300 detector). Confirm vs (letter + rest).
- Platt scaling of the LDA score on the **calibration split only** (`platt_fit` from the P300 detector).
- Abstain rule on the calibration split only (`choose_abstain` from the P300 detector): smallest c* in {0.50, ..., 0.99} at which kept calibration predictions (max(p, 1-p) >= c*) reach accuracy 0.95; else c* = 1.0.
- Detection thresholds on the calibration split only: tau_d = the (1 - d) quantile of the calibration confirm windows' p, for d = 0.80 and 0.90. A window "confirms" when p >= tau_d.
- Input checks in `predict`: fs must match within 1 %; non-finite input or a flat channel (SD = 0) gives (0.5, abstain = True).

## Splits (held-out people)
- The 19 participants are permuted with seed 20261219 and cut into 5 folds (4, 4, 4, 4, 3).
- For each test fold: of the 15 other people, the first 4 in permutation order after the test fold (cyclic) are the **calibration** people; the other 11 are the **fit** people.
- Fit people: LDA only. Calibration people: Platt, abstain threshold and detection thresholds only. Test people: never used for any fitted value. Both sessions of a person stay in the same role.
- The label-free baseline is computed per session for every person (fit, calibration and test alike).

## Metrics (test people; per person, then the mean over the 19 people)
- **FCR-letter@d**: fraction of letter-press windows with p >= tau_d. **Primary metric.**
- **FCR-rest@d**: same on rest windows. **FCR-all@d**: same on all negatives.
- **Detection@d**: fraction of confirm windows with p >= tau_d (checks that the threshold transfers to new people).
- FCR among kept windows: as above, but a window counts as a confirm only if p >= tau_d and the detector does not abstain. Reported, not in the pass rule.
- **AUC** (confirm vs all negatives) and **AUC-letter** (confirm vs letter presses only).
- **ECE**: 10 equal-width bins of p, all test windows of the person (base rate set by this window mix, about 0.25; see Limits).
- **Abstain rate** and selective accuracy (accuracy of kept predictions, decision p >= 0.5).
- 95% CI: percentile bootstrap over the 19 people, 10,000 resamples, seed 20261219. Paired differences use the same resampled people.

## Nulls
1. **Shuffled labels**: confirm labels permuted within each session of the fit and calibration people (seed 1000 + fold). Full pipeline refit. Test uses the true labels. Expected AUC near 0.5.
2. **Rest-only / no-signal**: (a) FCR-rest@d (above). (b) Synthetic no-signal windows: per test session, 50 windows of white Gaussian noise whose band-passed RMS per channel equals that session's 10th-percentile block RMS (a quiet floor). Report FCR@0.80 on them. (c) Flat (all-zero) windows: the detector must abstain on every one.
3. **Timing-shifted labels**: per recording, every key time is shifted by one random offset u ~ Uniform(2 s, D - 2 s) (D = usable duration), wrapped circularly inside [0.35 s, duration - 0.35 s]. Windows are cut at the shifted times with the labels kept; the full pipeline is refit (fit / calibration / test as above) on confirm vs letter windows only. Compared with the real pipeline's AUC-letter. Expected near 0.5.

## Pass rule (all must hold; held-out people, d = 0.80)
- P1: AUC (confirm vs all negatives): 95% CI lower bound > 0.85.
- P2: FCR-letter@0.80: mean <= 0.10 and 95% CI upper bound <= 0.15.
- P3: FCR-rest@0.80: mean <= 0.02.
- P4: Detection@0.80: mean in [0.70, 0.90].
- P5: ECE: mean <= 0.10.
- P6: Nulls: shuffled-label AUC 95% CI upper bound < 0.60; timing-shift AUC-letter mean < 0.60 and the paired difference (real - shifted) has a CI lower bound > 0; no-signal FCR@0.80 <= 0.01; all flat windows abstain.

d = 0.90 numbers are reported in full but are not in the pass rule.

## Limits stated in advance
- **Oracle timing**: windows are cut at keylogger times. A real confirm channel slides a window over continuous EMG. False confirms per minute of continuous use are not measured here.
- **The gesture is a key press**, not a free-air micro-gesture. The person pushes a real space bar. A wristband "yes" gesture in the air may look different.
- **Base rate**: Platt is fitted at the window mix of the calibration people (about 1 confirm in 4 windows). In real use a confirm is much rarer. FCR at a fixed threshold does not depend on the base rate; p does.
- Metronome-paced presses in short blocks; spaces always come before the letters in a recording.
- 19 people, one lab, one sleeve layout.

## Outputs
`experiments/2026-12-19-ghost-emg-confirm/`: `prep.py` (features cache outside the repo, `<bci-data>/cache/ghost-emg-confirm/v1/`), `run.py`, `results/aggregate.json`, `results/run.log`. Wiki: `wiki/questions/ghost-emg-confirm-results.md`.
