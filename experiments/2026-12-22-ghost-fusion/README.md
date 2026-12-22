# Do three scores improve flash target detection?

**No demonstrated gain over eye alone.** Combining eye, P300 and a
transferred error-response score gave a mean ROC AUC of 0.994426 across
six people. Eye alone was the strongest single score at 0.994302.
The paired gain was **+0.000124** (95% interval
−0.000991 to +0.001239). The gain and specificity checks both failed.

**Target calibration passed both registered limits.** The combined mean
expected calibration error (ECE) was **0.008186**. Confidence was less
reliable in some small middle bins. For example, among 21 flashes with
predictions from 0.30 to below 0.40, the mean prediction was 35.44% and
the observed target rate was 14.29%.

## What the scores measure

This offline replay asks whether the displayed flash is a target.
[OpenNeuro ds006593 v1.0.0](https://doi.org/10.18112/openneuro.ds006593.v1.0.0)
(CC0, [study and software credit](../../wiki/entities/ds006593-cbci-matrix-multimodal-dataset.md))
provides gaze and scalp EEG. It has **no error labels**. Of 21 recordings,
six passed the [earlier study's](../../wiki/questions/ghost-deciding-results.md)
synchronisation check. They contributed 6,000 flashes, including 540 targets
(9%). All flashes counted, including those in inquiries without a target.

- **E** uses gaze distance to the displayed symbol, pupil change, missing
  gaze and gaze speed. Even this arm uses EEG for offline clock alignment.
- **P** uses a P300 discriminant trained on target labels from the same
  person, with 19 EEG channels. **O** is a frontal ocular proxy using Fp1,
  Fp2, F7 and F8. It can also carry neural activity.
- **R** uses a feedback-locked error classifier trained on 1,926 online
  selections, including 232 errors, from 16 people in
  [bigP3BCI v1.0.0, Study H](https://doi.org/10.13026/0byy-ry86)
  ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
  [dataset credit](../../wiki/entities/bigp3bci-study-h-dataset.md)).
  We applied the fixed classifier to flashes using eight 100 ms bins
  at Fz, Cz, C3, C4 and Pz. This changes the task, timing, equipment and
  reference. R shares EEG with P. It supplies a transferred score only.

All seven arms use a logistic readout and Platt calibration for **target**
probability. This readout can reverse R's direction. Before that readout,
the original error-oriented score had a target AUC of
0.519133 (0.480405 to 0.556005). Neither result measures error
detection on these flashes.

## Discrimination and controls

The [registered comparison](prereg.md#frozen-decisions) uses the largest
of the three single-score group means, recomputed in each bootstrap draw.
A gain required a lower 95% endpoint above zero. For specificity, EPR
also had to beat EP, EO, EPO and both control families by that rule.
Differences below are in AUC units. Parentheses give paired-bootstrap
95% intervals. The [aggregate](results/aggregate.json) retains full precision.

| Ranking | Mean AUC | EPR minus ranking |
|---|---:|---:|
| Eye (E) | 0.994302 (0.986468 to 0.999329) | +0.000124 (−0.000991 to 0.001239) |
| P300 (P) | 0.808136 (0.755063 to 0.844760) | +0.186290 (0.145291 to 0.241528) |
| Transferred score (R) | 0.502466 (0.489479 to 0.518376) | +0.491960 (0.476610 to 0.506927) |
| Eye + P300 (EP) | 0.994593 (0.987546 to 0.999076) | −0.000167 (−0.000293 to −0.000049) |
| Eye + ocular proxy (EO) | 0.994375 (0.986469 to 0.999147) | +0.000051 (−0.000566 to 0.000914) |
| Eye + P300 + ocular proxy (EPO) | 0.994676 (0.987475 to 0.999227) | −0.000250 (−0.000444 to −0.000063) |
| Eye + P300 + transferred score (EPR) | 0.994426 (0.987259 to 0.999007) | — |
| Shuffled source labels | 0.994452 (0.987324 to 0.999023) | −0.000026 (−0.000085 to 0.000035) |
| Shifted EEG scores | 0.994097 (0.985904 to 0.999324) | +0.000329 (−0.000983 to 0.001659) |

Adding R to eye and P300 slightly reduced AUC. Its paired interval against
EP lies below zero. Replacing R with the ocular proxy also gave a slightly
higher AUC than EPR. These small differences in a cohort with near-ceiling
gaze performance cannot identify the physiological source of a score.

Each control kept the same rows, splits and three score columns, with a
refitted readout and calibration. The sham control permuted error labels
within each source person and condition before refitting the external
classifier. The alignment control shifted P and R together by one to nine
positions within each ten-flash inquiry, leaving E in place. It can retain
serial dependence. The comparisons above average 99 replicate AUCs per
person. The distribution below describes the 99 group means for each
control. The counts are descriptive and do not define the pass rule.

| Control | Range | 95th percentile | At least EPR |
|---|---:|---:|---:|
| Shuffled source labels | 0.994149 to 0.994740 | 0.994644 | 58 / 99 |
| Shifted EEG scores | 0.993484 to 0.994493 | 0.994416 | 4 / 99 |

## Target calibration

We computed ten-bin ECE within each person as the count-weighted mean
absolute gap between predicted and observed target rates. Brier score is
mean squared probability error. Lower is better for both. We averaged each
metric equally over people before reporting group results.

| Arm | ECE (95% interval) | Brier score (95% interval) |
|---|---:|---:|
| E | 0.008553 (0.005584 to 0.012071) | 0.005527 (0.001032 to 0.013219) |
| P | 0.016897 (0.012604 to 0.022177) | 0.068261 (0.063936 to 0.073511) |
| R | 0.008970 (0.004700 to 0.013103) | 0.082196 (0.081932 to 0.082551) |
| EP | 0.007755 (0.005731 to 0.010216) | 0.006475 (0.002206 to 0.012676) |
| EO | 0.008407 (0.005492 to 0.011872) | 0.005877 (0.001417 to 0.013608) |
| EPO | 0.008159 (0.005931 to 0.010902) | 0.006718 (0.002367 to 0.013047) |
| EPR | 0.008186 (0.005656 to 0.011230) | 0.006806 (0.002407 to 0.013017) |

| Paired contrast | Change in ECE (95% interval) | Change in Brier score (95% interval) |
|---|---:|---:|
| EPR − E | −0.000367 (−0.001575 to 0.000831) | 0.001278 (−0.000586 to 0.002897) |
| EPR − P | −0.008712 (−0.015949 to −0.001873) | −0.061456 (−0.070340 to −0.052702) |
| EPR − R | −0.000785 (−0.004910 to 0.002702) | −0.075391 (−0.079569 to −0.069498) |
| EPR − EP | 0.000431 (−0.000350 to 0.001135) | 0.000330 (0.000152 to 0.000521) |

The upper 95% endpoint for EPR mean ECE was **0.011230**, within the
0.05 limit. The upper endpoint for EPR minus EP ECE was **0.001135**,
within the 0.02 limit. The pass permits some worsening. EPR's Brier score
was slightly higher than EP's. The calibration rule gives no guarantee for
a particular person or probability range.

### Combined reliability bins

All ten EPR bins cleared the disclosure rule. Values below pool flashes
across people. Gap means observed minus predicted. The two end bins
contain 5,746 of 6,000 flashes. The pooled gaps and the within-person ECE
answer different questions.

| Predicted probability | Flashes | People | Mean prediction | Target fraction | Gap |
|---|---:|---:|---:|---:|---:|
| [0.0, 0.1) | 5335 | 6 | 0.002685 | 0.001312 | −0.001373 |
| [0.1, 0.2) | 57 | 6 | 0.144136 | 0.052632 | −0.091504 |
| [0.2, 0.3) | 34 | 5 | 0.238456 | 0.117647 | −0.120809 |
| [0.3, 0.4) | 21 | 5 | 0.354449 | 0.142857 | −0.211592 |
| [0.4, 0.5) | 17 | 4 | 0.444866 | 0.470588 | +0.025722 |
| [0.5, 0.6) | 21 | 5 | 0.551559 | 0.619048 | +0.067489 |
| [0.6, 0.7) | 21 | 4 | 0.653422 | 0.809524 | +0.156101 |
| [0.7, 0.8) | 25 | 5 | 0.750184 | 0.840000 | +0.089816 |
| [0.8, 0.9) | 58 | 6 | 0.862646 | 0.982759 | +0.120113 |
| [0.9, 1.0] | 411 | 6 | 0.981532 | 0.990268 | +0.008736 |

The released JSON includes full tables for **P, EPO and EPR**. For **E, R, EP and EO**, at least one populated bin had fewer than three contributors.
We withheld every cell for the affected arm, including empty cells, so
totals cannot expose a small cell by subtraction. All rows still contribute
to the group metrics. The full ten-bin tables remain in
`private_reliability.json` beside the private run aggregate, outside the
repository. This report used only the disclosure-checked aggregate.

## Design and limits

Each person had 100 inquiries in one recording. Five interleaved folds
held out 20 whole inquiries at a time, with 60 for fitting and 20 for
calibration. Three inner folds supplied out-of-fold training scores for
the readout. Each flash received one held-out probability per arm.
Whole-recording clock alignment used no labels. We pooled predictions
within each person before scoring and used 10,000 paired whole-person
bootstrap draws with seed 20261222 and percentile endpoints. All decisions
used unrounded values.

The intervals condition on the external fit, selected recordings and folds.
The [earlier analysis](../../wiki/questions/ghost-deciding-results.md) used
these labels and its results were known before registration. This secondary
analysis cannot establish generalisation to another visit, live use or
benefit to a user.

## Reproduction and checks

The [plan](prereg.md) and [input pins](freeze.json) were committed at
`79986037`, followed by the [runner](run.py) and
[generated tests](test_g7_fusion.py) at `b2bcd3fe`. Pre-run review found
that hiding one extra cell could still reveal a sparse count or rate.
The revised code withholds the whole affected table. All 19 generated
checks passed, including both disclosure regressions, held-out label
changes and paired selection of the strongest single score. For this
report we checked the aggregate's protocol, inventory and software hashes,
the paired differences, decision thresholds and published bin totals.

With the pinned local releases available, run from the repository root
using a fresh private output tag.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-fusion/run.py --output fusion-reproduction
```
