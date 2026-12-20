---
title: Ghost P300 "surprise" detector results (C3)
type: question
tags: [ghost-layer, p300, eeg, calibration, consumer-eeg, nulls, bigp3bci]
sources: []
updated: 2026-12-19
---

# Ghost P300 "surprise" detector: results (card C3, P21-08)

**Result: PASS (5 of 5 pre-registered checks).** On bigP3BCI Study A (13 people, within-subject), the full 32-channel detector reaches a single-trial AUC of **0.843** (95% CI 0.806 to 0.880) with a calibration error of **0.022**. With 4 consumer-like channels (F7, F8, T7, T8), the AUC drops to **0.671**. That is only 0.053 above the frontal-pole artefact-only null (0.617).

| Item | Where |
|---|---|
| Pre-registration (frozen before the run) | [prereg.md](../../experiments/2026-12-19-ghost-p300/prereg.md), SHA-256 `292e56c7...4b93` in [freeze.json](../../experiments/2026-12-19-ghost-p300/freeze.json) |
| Detector | `src/fidetype/ghost/detectors/p300.py`, class `P300Detector` (state `"surprise"`, sources `("eeg",)`, window 0 to 0.8 s) |
| Run script | [run.py](../../experiments/2026-12-19-ghost-p300/run.py) (35 s on CPU) |
| Group numbers | [results/aggregate.json](../../experiments/2026-12-19-ghost-p300/results/aggregate.json) |
| Data | [bigP3BCI](../entities/bigp3bci-dataset.md) v1.0.0, Study A, RC, CC BY 4.0 (local, not in git) |
| Contract | [ghost layer work split](ghost-layer-work-split.md), contract v1 |

## Method (short)
- One epoch per flash, 0 to 0.8 s. Per channel: subtract the epoch mean, then 16 bin means of 50 ms. Shrinkage LDA (Ledoit-Wolf). numpy only: scikit-learn and pyriemann are not installed, so there is no xDAWN or Riemannian step.
- Platt scaling and the abstain threshold use a separate calibration split only. Abstain when `max(p, 1 - p)` is below the smallest threshold that gives 95% calibration accuracy on the kept cases.
- Within-subject: fit Train01-04, calibrate Train05, test Test06-10 (4,284 test flashes per person). LOSO: fit on the Train runs of 10 other people, calibrate on 2 more people, test on the Test runs of the held-out person.
- Values are means over 13 people, except selective accuracy (see below). 95% CI = percentile bootstrap over people (10,000 resamples). Differences are paired.

## Pass checks (within-subject, full montage, single-trial)
| Check | Rule | Value | Pass |
|---|---|---|---|
| P1 | AUC CI lower bound > 0.70 | 0.843 [0.806, 0.880] | yes |
| P2 | shuffled-label null within 0.03 of 0.5 | 0.501 [0.493, 0.511] | yes |
| P3 | full - artefact-only, CI lower bound > 0.05 | +0.226 [0.194, 0.255] | yes |
| P4 | full - pre-stimulus, CI lower bound > 0.05 | +0.343 [0.304, 0.380] | yes |
| P5 | mean ECE <= 0.05 | 0.022 [0.015, 0.029] | yes |

## Single-trial AUC, ECE and abstention
| Protocol | Channel set | AUC [95% CI] | ECE | Abstain rate | Selective accuracy (n people) |
|---|---|---|---|---|---|
| within-subject | full (32) | 0.843 [0.806, 0.880] | 0.022 | 0.361 | 0.963 (12) |
| within-subject | midline Fz/Cz/Pz/Oz | 0.737 [0.696, 0.778] | 0.016 | 0.685 | 0.960 (13) |
| within-subject | muse-proxy F7/F8/T7/T8 | 0.671 [0.641, 0.699] | 0.012 | 0.832 | 0.951 (12) |
| null | artefact-only FP1/FP2 | 0.617 [0.595, 0.641] | 0.009 | 0.912 | 0.905 (11) |
| null | pre-stimulus (-0.8 to 0 s), full | 0.501 [0.492, 0.509] | 0.003 | 0.988 | 0.872 (9) |
| null | shuffled labels, full | 0.501 [0.493, 0.511] | 0.004 | 0.990 | 0.870 (12) |
| LOSO | full (32) | 0.747 [0.704, 0.790] | 0.032 | 0.564 | 0.948 (11) |
| LOSO | midline | 0.656 [0.614, 0.696] | 0.022 | 0.878 | 0.944 (11) |
| LOSO | muse-proxy | 0.618 [0.581, 0.655] | 0.014 | 0.961 | 0.919 (9) |

Selective accuracy is the accuracy on the flashes the detector does not abstain on. A person who abstains on every test flash has no selective accuracy. That person is left out of the mean, so the number in brackets is how many of the 13 people contribute (`n_contrib` in aggregate.json). Selective accuracy must be read against the base rate: 2 of 17 flashes are targets, so "never a P300" is already 0.882 accurate. ECE is low in part for the same reason.

## Averaged over k repetitions (mean AUC over people)
Each (trial, flash group) gets the mean LDA score of its first k flashes. k = 1 uses only the first repetition, so it differs a little from the single-trial AUC (which uses all 7).

| Protocol | Set | k=1 | k=2 | k=3 | k=4 | k=5 | k=7 [95% CI] |
|---|---|---|---|---|---|---|---|
| within | full | 0.857 | 0.923 | 0.948 | 0.960 | 0.969 | 0.981 [0.966, 0.994] |
| within | midline | 0.743 | 0.815 | 0.850 | 0.877 | 0.895 | 0.920 [0.870, 0.959] |
| within | muse-proxy | 0.688 | 0.748 | 0.778 | 0.809 | 0.827 | 0.859 [0.809, 0.901] |
| within | artefact-only (null) | 0.636 | 0.676 | 0.707 | 0.725 | 0.739 | 0.761 [0.716, 0.805] |
| within | pre-stimulus (null) | 0.493 | 0.492 | 0.498 | 0.511 | 0.512 | 0.503 [0.480, 0.525] |
| LOSO | full | 0.769 | 0.830 | 0.867 | 0.889 | 0.905 | 0.920 [0.879, 0.958] |
| LOSO | midline | 0.681 | 0.731 | 0.753 | 0.772 | 0.790 | 0.809 [0.725, 0.881] |
| LOSO | muse-proxy | 0.628 | 0.676 | 0.697 | 0.719 | 0.738 | 0.754 [0.679, 0.822] |

## Cheap-device loss (paired, single-trial AUC)
| Comparison | Loss [95% CI] |
|---|---|
| within: full - midline | 0.106 [0.089, 0.123] |
| within: full - muse-proxy | 0.173 [0.151, 0.194] |
| within: muse-proxy - artefact-only (gain) | 0.053 [0.037, 0.069] |
| LOSO: full - midline | 0.091 [0.054, 0.123] |
| LOSO: full - muse-proxy | 0.129 [0.098, 0.156] |
| within full - LOSO full (cost of no own calibration) | 0.096 [0.076, 0.123] |

## What this says
- The detector works on single trials with the full montage, and its probabilities are calibrated on unseen runs. Both nulls with no P300 information sit at 0.50.
- The frontal-pole null is **not** at 0.50: FP1/FP2 alone give 0.617. This can be eye activity locked to the target flash, or the P300 spreading to the front of the head. This test cannot tell them apart.
- A 4-channel midline band keeps most of the signal (0.737 single-trial, 0.920 at k = 7).

> **Our take:** a Muse-like layout is a weak P300 sensor. Its single-trial AUC (0.671) is only 0.053 above the frontal artefact-only null. Its proxy sites are lateral-frontal and temporal, close to the eyes, so part of its signal may be eye activity. For the ghost layer, a "surprise" event from a Muse-class device needs averaging (k >= 5 gives 0.827 within-subject) or eye-tracking controls. Even then it abstains on 83% of single flashes. A midline headband (Fz/Cz/Pz/Oz, as in kit C of the [self-recording protocol](ghost-self-recording-protocol.md)) is the better cheap layout.

> **Our take:** cross-person use costs about 0.10 AUC (0.843 to 0.747). A short per-person calibration is worth it.

## Limits
- One dataset, one paradigm (row-column speller, 125 ms flash interval), 13 able-bodied people, one session each. The ghost layer will see sparse events in daily use, not rapid flashes. With rapid flashes, neighbouring responses overlap in the window.
- The muse-proxy uses the nearest existing sites (F7, F8, T7, T8), not AF7, AF8, TP9, TP10. It keeps the file reference; Muse uses an Fpz reference. Real Muse data can be worse (dry electrodes, motion).
- The pre-stimulus null holds responses to earlier flashes. It still lands at 0.501, so flash order leaks no label information here.
- Selective-accuracy means skip people who abstain on every test flash (1 to 4 of 13, see the table). Those means are over fewer people and lean towards the people with a usable signal.
- No xDAWN or Riemannian model was tried (packages not installed). The numbers are a simple baseline, not a ceiling.
- The abstain rule targets 95% accuracy. With an 11.8% base rate, this mostly withholds positive calls. A rule tuned on precision of "surprise" calls may suit apps better. It is not tested here.

Related: [ghost layer work split](ghost-layer-work-split.md) · [north star](north-star.md) · [bigP3BCI](../entities/bigp3bci-dataset.md) · [ghost-layer competitors](ghost-layer-competitors.md)
