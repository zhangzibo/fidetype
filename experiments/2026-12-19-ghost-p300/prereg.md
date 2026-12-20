# Pre-registration: P300 "surprise" detector on bigP3BCI Study A (card C3, P21-08)

Written 2026-12-19, before any detector was fitted on real data. The SHA-256 of this file is frozen in `freeze.json` before `run.py` runs. A change after the freeze is a dated amendment at the end of this file. It never replaces the text above it.

## Question
Can a small, numpy-only detector give a calibrated single-trial probability that an EEG window holds a P300 (the state `"surprise"` in ghost contract v1)? How much does it lose with 4 channels at consumer-like sites?

## Data
- bigP3BCI v1.0.0, Study A, row-column (RC) paradigm, CC BY 4.0. Local copy at `<bci-data>/raw/bigp3bci/bigP3BCI-data/StudyA/` (checksums in `experiments/2026-12-19-ghost-datasets/provenance.json`).
- 13 participants, 32 EEG channels, 256 Hz. Each participant: 5 Train runs and 5 Test runs. A trial is one character: 7 sequences x 17 flash groups (9 rows + 8 columns) = 119 flashes. 2 of 17 flashes per sequence hold the target (base rate 2/17 = 0.118).
- Reader: `fidetype.adapters.bigp3bci.read_run` and `find_runs` (existing repo code, imported, not changed).
- Label of a flash: `StimulusType` (1 if the flash holds the target).

## Epochs
- One epoch per flash, at the rising edge of `StimulusBegin`.
- Post-stimulus window: 0.0 to 0.8 s after onset (205 samples at 256 Hz).
- Pre-stimulus window (null only): -0.8 to 0.0 s.
- A flash is kept only if both windows lie inside the recording. The same flash set is used in every condition.
- No filter is applied to the file. Inside the detector each epoch is processed alone (no past samples needed), so the same code runs online.

## Features and model (in `src/fidetype/ghost/detectors/p300.py`)
1. Per channel, subtract the epoch mean.
2. Split the window into 16 equal bins (50 ms) and take the bin means. Features = 16 x n_channels.
3. Standardise each feature with the fit-split mean and SD.
4. Shrinkage LDA, target vs non-target, with the Ledoit-Wolf covariance of the class-centred fit data.
5. Platt scaling (1-D logistic regression on the LDA score, Newton steps) fitted on the **calibration split only**.
6. Abstain rule, chosen on the calibration split only: confidence `c = max(p, 1 - p)`. Threshold `c*` = the smallest value in {0.50, 0.51, ..., 0.99} at which the calibration accuracy of the kept predictions (c >= c*, decision p >= 0.5) is at least 0.95. If no value reaches 0.95, `c* = 1.0` (abstain always). Abstain when `c < c*`.

No xDAWN or Riemannian step: neither scikit-learn nor pyriemann is installed, and the card says not to install packages silently.

## Splits
| Protocol | Fit | Calibration | Test |
|---|---|---|---|
| Within-subject (primary) | Train01-Train04 of the person | Train05 of the person | Test06-Test10 of the person |
| Leave-one-subject-out (LOSO) | Train runs of the 10 other people that are not calibration people | Train runs of 2 calibration people: the next 2 people after the held-out person in sorted ID order (cyclic) | Test06-Test10 of the held-out person |

The test runs are never used for fitting, calibration or the abstain threshold.

## Channel sets
| Name | Channels | Why |
|---|---|---|
| full | all 32 | reference |
| muse-proxy | F7, F8, T7, T8 | Muse sites AF7, AF8, TP9, TP10 are not in the montage. These are the nearest symmetric sites that exist (P8 is absent, so T7/T8 stand in for TP9/TP10). Same file reference as the full set; no re-reference. |
| midline | Fz, Cz, Pz, Oz | a 4-channel midline headband |
| artefact-only (null) | FP1, FP2 | frontal pole: eye-blink / EOG proxy |

## Metrics (test split)
- **Single-trial AUC**: ROC AUC of the LDA score over all test flashes of a person.
- **Averaged-k AUC**, k = 1..7: for each test trial and flash group, the mean LDA score of its first k repetitions; AUC over (trial, group) pairs. k = 1 is one flash per group.
- **ECE**: expected calibration error of the Platt probability, 10 equal-width bins, single-trial, per person.
- **Abstain rate** and **selective accuracy** (accuracy of kept predictions) on test, single-trial.
- Per-person values. The group value is the mean over the 13 people. 95% CI: percentile bootstrap over people, 10,000 resamples, seed 20261219. Differences use a paired bootstrap (same resampled people).

## Nulls (within-subject, single-trial)
1. **Shuffled labels**: fit labels permuted within each fit run (5 permutations, seeds 1000 + 10 x person index + r). Calibration and test use the true labels. Mean AUC over the 5 permutations per person.
2. **Artefact-only**: the FP1/FP2 channel set, same pipeline.
3. **Pre-stimulus**: the -0.8 to 0.0 s window, full montage, same pipeline. Known limit: with a 125 ms flash interval this window holds responses to earlier flashes, so the AUC can move away from 0.5 if target order has structure. It is reported as is.

## Pass rule (all five must hold; within-subject, full montage, single-trial)
- P1: 95% CI lower bound of mean AUC > 0.70.
- P2: shuffled-label null: |mean AUC - 0.5| < 0.03.
- P3: paired difference full - artefact-only: 95% CI lower bound > 0.05.
- P4: paired difference full - pre-stimulus: 95% CI lower bound > 0.05.
- P5: mean ECE <= 0.05.

Reported, no pass criterion: LOSO results, muse-proxy and midline AUC and their paired loss vs full (with CI), averaged-k curves, abstain rate and selective accuracy, LOSO ECE.

## Outputs
- `results/aggregate.json` (group numbers only; no per-sample data, no weights).
- `wiki/questions/ghost-p300-results.md`.
- No EEG, epochs or fitted weights go into git.

## Amendments
None.
