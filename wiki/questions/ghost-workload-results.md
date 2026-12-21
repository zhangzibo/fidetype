---
title: Ghost workload detector results (C5)
type: question
tags: [ghost-layer, workload, eeg, band-power, artefacts, emotiv, calibration, nulls, stew, internal-benchmark]
sources: []
updated: 2026-12-20
---

# Ghost workload detector: results (card C5, P21-10)

**Result: FAIL (pre-registered rule).** **Label: internal benchmark** (STEW is CC BY, but the licence version is not yet confirmed).

- On 48 new people, EEG band power raises the mean per-person AUC from **0.842** (artefact-only model) to **0.888**. The gain is **Δ = +0.046**, with a 95 % CI of [+0.017, +0.078] over people.
- The pre-registered shuffled-label test gives **p = 0.20**. The rule needs p ≤ 0.05, so the verdict is **FAIL**.
- The detector itself is calibrated (ECE 0.041) and its AUC CI stays far above 0.5. So the pre-registered **"detector usable" flag is true**.
- The artefact-only model alone reaches AUC 0.84. Most of what separates "hi" from "lo" in STEW is in the eye and muscle features.

| Item | Where |
|---|---|
| Pre-registration (frozen before any analysis or code) | [prereg.md](../../experiments/2026-12-20-ghost-workload/prereg.md), SHA-256 `954fefdf...0e4e` in [freeze.json](../../experiments/2026-12-20-ghost-workload/freeze.json). No amendments. |
| Detector | `src/fidetype/ghost/detectors/workload.py`, class `WorkloadDetector` (state `"workload"`, sources `("eeg",)`, window 0–4 s, sliding). Default normalisation: fit-split mean and SD. Optional per-user baseline with `needs_baseline=True`. That detector refuses `predict()` until `set_baseline()` has run. |
| Tests | `tests/test_ghost_workload.py` (14, synthetic data only) |
| Script | [run.py](../../experiments/2026-12-20-ghost-workload/run.py) (13 s on CPU; feature cache and per-window outputs outside the repo) |
| Hashes | prereg, run.py and STEW zip SHA-256 are in `results/aggregate.json` (prereg §9 names `results/summary.json`; the file is named `aggregate.json` instead, with the same content role). |
| Numbers | [aggregate.json](../../experiments/2026-12-20-ghost-workload/results/aggregate.json), [per_subject_auc.json](../../experiments/2026-12-20-ghost-workload/results/per_subject_auc.json), [null_distribution.json](../../experiments/2026-12-20-ghost-workload/results/null_distribution.json), [run.log](../../experiments/2026-12-20-ghost-workload/results/run.log) |
| Data | [STEW](../entities/stew-dataset.md): 48 people, Emotiv EPOC 14 channels, 128 Hz, SIMKAP multitask ("hi") vs rest ("lo"), 2.5 min each (local, not in git) |
| Contract | [ghost layer work split](ghost-layer-work-split.md), contract v1 |

## Method (short)

- 4 s windows, no overlap. The first 2 s of each recording are dropped. That gives 37 windows per recording and 3,552 windows in all. No window was dropped.
- **Model A (artefact-only, 14 features):**
  - from VEOG = mean(AF3, AF4): blink count and range;
  - from HEOG = F8 − F7: range and maximum slope;
  - delta power of AF3, AF4, F7 and F8;
  - 30–45 Hz (muscle) power of AF3, AF4, F7, F8, T7 and T8.
- **Model A+E (primary, 70 features):** A, plus delta / theta / alpha / beta power of all 14 channels.
- **Model A+E strict (38 features):** A, plus theta / alpha / beta of the 8 channels away from the forehead and temples (F3, FC5, P7, O1, O2, P8, FC6, F4).
- All models use the same steps. Features are standardised with the fit-split mean and SD. Then an L2 logistic regression (λ 0.1, class-balanced) is fitted.
- Platt scaling and the abstain band come from a separate calibration split. The band is the 20th percentile of |logit p|.
- Splits leave people out: 8 folds of 6 test people. Per fold, 34 fit people and 8 calibration people. Each person is tested once.
- **Δ** = mean over people of [AUC(A+E) − AUC(A)]. Its 95 % CI is a paired bootstrap over people (10,000 resamples).
- **Null:** the labels of the training people are swapped at recording level, with probability 0.5 per person. There are 99 permutations. The test labels stay true.

## Results (primary: fit-split normalisation, 48 test people)

| Model | Mean AUC [95 % CI] | Pooled AUC | ECE | Abstain | Bal. acc. (all / kept) | Brier |
|---|---|---|---|---|---|---|
| A (artefact-only) | 0.842 [0.798, 0.883] | 0.802 | 0.043 | 0.186 | 0.733 / 0.775 | 0.183 |
| **A+E (detector)** | **0.888 [0.851, 0.920]** | 0.857 | **0.041** | 0.197 | 0.778 / 0.839 | 0.154 |
| A+E strict | 0.879 [0.843, 0.912] | 0.846 | 0.047 | 0.204 | 0.772 / 0.824 | 0.160 |

| EEG gain | Value [95 % CI] | Shuffled-label null: mean [2.5, 97.5 %] | Permutation p |
|---|---|---|---|
| Δ (A+E − A) | **+0.046 [+0.017, +0.078]** | −0.011 [−0.181, +0.176] | **0.20** |
| Δ strict (A+E strict − A) | +0.038 [+0.016, +0.062] | +0.000 [−0.165, +0.217] | 0.25 |

- In 34 of 48 people, A+E has a higher AUC than A.
- The median per-person AUC is 0.889 for A and 0.922 for A+E.
- Some people stay below chance: 3 with A, 2 with A+E.

| Null (99 permutations) | Mean AUC [2.5, 97.5 %] |
|---|---|
| A | 0.504 [0.313, 0.693] |
| A+E | 0.493 [0.315, 0.631] |
| A+E strict | 0.504 [0.341, 0.677] |

## Verdict (prereg §8, primary variant)

| Check | Rule | Value | Result |
|---|---|---|---|
| G validity gate | null mean AUC of A+E in [0.45, 0.55] | 0.493 | holds |
| Δ CI lower bound | > 0 | +0.017 | yes |
| Permutation p | ≤ 0.05 | 0.20 | **no** |
| Δ size | ≥ 0.02 | +0.046 | yes |
| **C5** | all of the above | | **FAIL** |
| Strict label | same rules for Δ strict | CI low +0.016, p 0.25, Δ +0.038 | no |
| Detector usable | A+E CI low > 0.5 and ECE ≤ 0.10 | 0.851; 0.041 | **yes** |

In the words of the prereg: "EEG band power does not add measurably to the artefact-only model on STEW with this method". A negative result counts as done for card C5.

## Secondary (transductive, reported only)

Here each feature is first z-scored over all 74 windows of its own person, without labels. This uses the test person's windows, so it does not change the verdict.

| Model | Mean AUC [95 % CI] | ECE |
|---|---|---|
| A | 0.819 [0.767, 0.868] | 0.071 |
| A+E | 0.870 [0.831, 0.907] | 0.048 |
| A+E strict | 0.857 [0.814, 0.897] | 0.064 |
| Δ / Δ strict | +0.052 [+0.020, +0.085] / +0.039 [+0.016, +0.065] | |

## Confounds (honest statement)

- **The label is task vs rest, not a graded workload level.** "hi" is the SIMKAP multitask and "lo" is rest. So the model tells a visual task from rest. Posterior alpha drops during any visual task, whatever the workload. So even a brain-source gain would show "task vs rest", not "high vs low workload".
- **The Emotiv EPOC has no EOG channels.** AF3, AF4, F7 and F8 sit on the forehead. They record blinks, eye movements and frontalis EMG with a large amplitude. T7 and T8 record jaw muscle.
- **SIMKAP is a visual task with eye movements and responses. Rest is not.** So "hi" and "lo" differ in eye and muscle activity, not only in brain state. The artefact-only model reaches AUC 0.84 from these features alone.
- **Each person has two separate recordings, one per class.** Any change between them is also a class difference: time on the headset, electrode drying, posture. No model here can remove this.
- **Volume conduction.** Eye and muscle power spreads into the band power of all channels. So the measured gain (+0.046) is **not proof of a brain source**, even if the rule had passed. The strict set, without forehead and temple channels, keeps most of the gain (+0.038). This argues a little against a pure eye / muscle explanation. But the strict channels carry the task-vs-rest alpha change (see the first bullet), and volume conduction still reaches them. So it does not show a workload signal.
- **Few independent units.** One recording per class per person means that each person's AUC is close to one comparison: does this "hi" recording separate from this "lo" one? So the CIs resample people, not windows.

> **Our take:** The FAIL comes from the permutation rule alone. The bootstrap CI of Δ excludes 0, and so does the CI of Δ strict. The pre-registered null is weak for a *gain* question. It swaps labels at recording level, so both null models learn a random direction from a strong signal. Their AUCs then swing from about 0.31 to 0.69, and the null Δ spreads about ±0.18. Against that spread, a real gain of about 0.05 can not reach p ≤ 0.05. The honest reading is: "a small EEG gain over artefacts is likely in STEW, but the pre-registered test can not confirm it, and the source of the gain is not shown to be brain activity". We do not change the rule after the result. A new pre-registration could use a null aimed at the gain: for example, permute the EEG block between people of the same class, or between windows of the same recording, and keep the artefact block fixed. That is a new card, not an amendment.

> **Follow-up (C5b, 2026-12-20):** a new pre-registered test permuted only the EEG block between recordings and kept the artefact features fixed. The C5 gain is larger than the gain a no-information EEG block gives in all 999 permutations (p = 0.001, also for the strict set): [ghost workload EEG-gain test](ghost-workload-gain-results.md). The margin is thin: with the null shifted to mean 0, p would be 0.049 (post-hoc check). The C5 verdict (FAIL) stands. C5b does not show a brain source.

> **Follow-up (C5c, 2026-12-20):** a conditional pre-registered test swapped only the EEG residual (after regression on the artefact features) among windows with a similar artefact-only score. This null keeps the class information of the artefact features; its mean gain is −0.004. The C5 gain is +0.051 above it (p = 0.001, also for the strict set): [conditional EEG-gain test](ghost-workload-conditional-results.md). Verdict PASS. The C5 verdict (FAIL) stands. C5c does not show a brain source.

> **Our take:** For the ghost layer, the detector is usable as a calibrated task-vs-rest (workload proxy) signal: ECE 0.041, AUC about 0.89 on new people. But it must be described as "task vs rest (workload proxy), mostly read from eye and muscle activity on a consumer headset". It must not be described as "brain workload" or as a graded workload level.

Related: [EEG-gain test (C5b)](ghost-workload-gain-results.md) · [conditional EEG-gain test (C5c)](ghost-workload-conditional-results.md) · [STEW](../entities/stew-dataset.md) · [ghost layer work split](ghost-layer-work-split.md) · [calibration report](ghost-calibration-report.md) · [EMG confirm results](ghost-emg-confirm-results.md) · [ErrP results](ghost-errp-results.md) · [P300 results](ghost-p300-results.md)
