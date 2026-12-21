---
title: Ghost workload conditional EEG-gain test results (C5c)
type: question
tags: [ghost-layer, workload, eeg, band-power, artefacts, permutation-test, conditional-test, nulls, stew, internal-benchmark]
sources: []
updated: 2026-12-20
---

# Ghost workload conditional EEG-gain test: results (card C5c, P21-10c)

**Result: PASS, and the strict label is also true.** **Label: internal benchmark** (STEW licence version not yet confirmed).

- The test asks: does the EEG block add class information **beyond the 14 artefact features A**? The null keeps the class information that A carries and keeps the linear link between EEG and A. It removes only the class information that the EEG block has on its own.
- Under this conditional null, the mean gain is **−0.004** (2.5–97.5 %: −0.010 to +0.001). The C5 gain is **Δ = +0.046**. That is **+0.051 above the null mean**, and above all 999 null values, so **p = 0.001**.
- The strict set (no forehead or temple channels) gives Δ = +0.038, +0.043 above its null mean, **p = 0.001**.
- **This closes the C5b thin-margin issue.** The C5b null sat at −0.064 because a no-information block costs AUC. The conditional null sits near 0, and the observed gain is still far above it.
- **What this means (prereg wording):** "the EEG block adds class information beyond the measured artefact features".
- **What it does not mean:** it does not show a brain source and it does not show graded workload. The label is still task vs rest, and the test is conditional only on the 14 artefact features as measured (see "Limits").
- **The C5 verdict (FAIL) and the C5b verdict (PASS) stand.** C5c is a new test. It was written after both results.

| Item | Where |
|---|---|
| Pre-registration (frozen before any C5c null or EEG number) | [prereg.md](../../experiments/2026-12-21-ghost-workload-conditional/prereg.md), SHA-256 `b488c6cc...cea9` in [freeze.json](../../experiments/2026-12-21-ghost-workload-conditional/freeze.json), with the C5 and C5b prereg hashes. No amendments. |
| Parents | C5 [prereg](../../experiments/2026-12-20-ghost-workload/prereg.md), [results](ghost-workload-results.md); C5b [prereg](../../experiments/2026-12-20-ghost-workload-gain/prereg.md), [results](ghost-workload-gain-results.md) |
| Script | [run.py](../../experiments/2026-12-21-ghost-workload-conditional/run.py) (96 s on CPU). It reuses the C5 feature cache and per-window predictions (read-only) and the C5 `run.py` functions. It checks the C5c, C5 and C5b prereg and STEW zip SHA-256 values. |
| Numbers | [aggregate.json](../../experiments/2026-12-21-ghost-workload-conditional/results/aggregate.json) (with all hashes and the run.py SHA-256), [null_distribution.json](../../experiments/2026-12-21-ghost-workload-conditional/results/null_distribution.json), [run.log](../../experiments/2026-12-21-ghost-workload-conditional/results/run.log) |

## Method (short)

- Everything comes from C5 without change: windows, features, fit-split normalisation, model, splits, and the metric (mean per-person AUC; Δ = mean of AUC(A+E) − AUC(A)).
- **Primary null CP** (done per fold, and separately for the fit, calibration and test rows of that fold; A and labels never change):
  1. **Strata.** The C5 A-only model of the fold gives a score to each window. In each role, the windows are sorted by this score and cut into 10 equal bins.
  2. **Residuals.** Each EEG feature is regressed on A (linear, fit rows only). The EEG block is split into the part predicted from A and a residual.
  3. **Swap.** Inside each bin, the residual rows are permuted. Each window keeps its own predicted part.
  4. **Refit.** A+E is refitted and scored with the true labels.
- 999 permutations (seeds 1–999), the same for the strict block. p = (1 + number of null Δ ≥ observed Δ) / 1000.
- **Why it is conditional:** a bin holds windows with a similar A-only score, so a swap keeps the class mix that A predicts. The predicted part stays on its own window, so the EEG–A link stays exact (for example, the 4 frontal delta features that are in both blocks).
- **S1 (reported only):** the same bins, but raw EEG rows are swapped (no residual step). 199 permutations.
- **S2 (reported only):** a held-out control with no permutation. The model A+R uses the residual block R instead of E. An R-only model is also fitted.

## Results

| Null | Observed Δ | Null mean | Null 2.5 % / 97.5 % | Null max | Δ − null mean | p |
|---|---|---|---|---|---|---|
| **CP, full block (verdict)** | **+0.0462** | **−0.0043** | −0.0100 / +0.0014 | +0.0058 | **+0.0506** | **0.001** |
| CP, strict block | +0.0377 | −0.0048 | −0.0098 / +0.0001 | +0.0023 | +0.0426 | 0.001 |
| S1, raw-EEG swap in the same bins | +0.0462 | −0.0122 | −0.0180 / −0.0071 | −0.0049 | +0.0584 | 0.005 |
| *for reference: C5b null P (class ignored)* | +0.0462 | −0.0642 | −0.1582 / −0.0109 | +0.0109 | +0.1104 | 0.001 |

The S1 null has 199 permutations, so its smallest possible p is 0.005.

| S2: held-out residual control | Mean per-person AUC [95 % CI] |
|---|---|
| A only (C5) | 0.842 |
| A + R | 0.872 [0.827, 0.910] |
| Δ_R = A+R − A | +0.030 [−0.004, +0.066] |
| R only (56 − 4 = 52 residual features) | 0.666 [0.611, 0.719] |

In each fold, 4 residual columns were dropped as zero (the frontal delta copies of A), as the prereg expected.

## Verdict (prereg §5–6)

| Check | Rule | Value | Result |
|---|---|---|---|
| G0 strata reproduction | A-only test scores equal the C5 values within 1e-9 | max difference 0 | holds |
| G1 Δ reproduction | recomputed Δ and Δ strict equal C5 within 1e-9 | +0.046216825, +0.037740443 | holds |
| G2 null sanity | CP null mean in [−0.0642, +0.020] | −0.0043 | holds |
| G3 stratum mix | ≥ 40 % of rows in bins with hi fraction 0.2–0.8, per role | fit 0.475, calibration 0.636, test 0.561 | holds |
| p under CP | ≤ 0.05 | 0.001 | yes |
| Margin | Δ − CP null mean ≥ 0.02 | +0.051 | yes |
| C5 Δ CI lower bound | > 0 | +0.017 | yes (known before the freeze) |
| C5 Δ size | ≥ 0.02 | +0.046 | yes (known before the freeze) |
| **C5c** | all of the above | | **PASS** |
| Strict label | the same rules for Δ strict | p 0.001; margin +0.043; CI low +0.016; +0.038 | **yes** |

Mean hi fraction by bin rank (test role, over folds): 0.05, 0.09, 0.20, 0.38, 0.53, 0.61, 0.70, 0.79, 0.82, 0.85. So the bins follow the A-only score, and the middle bins hold both classes.

## What the secondaries add

- **S1 vs CP.** Without the residual step, the null mean drops from −0.004 to −0.012. So breaking the EEG–A link costs some AUC, and the residual step removes most of that cost, as designed.
- **S2.** The residual block alone separates the classes in new people (R-only AUC 0.666, CI above 0.5). So the part of the EEG block that is linearly new relative to A carries class information.
- **But Δ_R is smaller than Δ** (+0.030, and its CI [−0.004, +0.066] includes 0). The A+R model has the same linear span as A+E. The gap is probably from the L2 penalty and the per-column standardisation; this is not tested. It is not from the 4 duplicate frontal delta columns: A plus only those columns gives Δ −0.0003 (post-hoc check by the independent reviewer). S2 is reported only. It is weaker evidence than CP, and it does not change the verdict.

## Limits

- **No brain source is shown.** All the C5 confounds hold ([C5 results](ghost-workload-results.md), "Confounds"):
  - the label is task vs rest, not a graded workload level;
  - posterior alpha drops during any visual task;
  - each person has **one recording per class**, so a recording-level change (time on the headset, electrode drying, posture) is also a class difference;
  - volume conduction spreads eye and muscle activity to all channels.
- **Conditional only on A as measured.** The 14 artefact features are proxies. Eye or muscle activity that they miss (other EMG bands, other channels, nonlinear forms) is not conditioned on. The PASS means "beyond these 14 features", not "beyond artefacts".
- **Approximate conditioning.** The strata use one score with 10 bins, and the residual step is linear. Inside a bin the score still varies, so part of the residual's class link can survive the swap. The within-bin spread of the score makes the test conservative. Misspecification of the A-only model (nonlinear A effects) can make it liberal. A post-hoc check (independent reviewer, not a rule): an A model with all squares and pairwise products adds only +0.008 [−0.003, +0.020] over A, and the EEG block still adds +0.041 [+0.017, +0.067] over that quadratic A model. So nonlinear A effects do not explain the gain.
- **Window-level swap (a doubt about the p value).** CP swaps residual rows between windows, also across recordings. This breaks recording-level structure in the residuals.
  - Effect on the null **mean**: in the real data, recording-level noise in R costs AUC; in the null it costs less. This makes the test conservative.
  - Effect on the null **spread**: the null is narrow (2.5–97.5 % width about 0.011). The observed Δ also varies with recording-level noise, which the null does not reproduce. The null SD is about 0.003, while the person-bootstrap SE of the observed Δ is about 0.016. So p = 0.001 can overstate the evidence. CP and CP strict share seeds 1–999, so their nulls are correlated (per the prereg).
  - A check that does not depend on the null spread: the C5 bootstrap CI of Δ over people (+0.017 to +0.078) lies fully above the CP null mean (−0.004). This is a post-hoc reading, not a rule.
- **Multiplicity.** C5, C5b and C5c test related questions on the same data. Each has its own pre-registered verdict. No correction across cards was made. C5c was designed after the C5 and C5b numbers were known.
- **One dataset, one headset** (Emotiv EPOC, 48 people). Treat it as an internal benchmark.

> **Our take:** C5c removes the main weakness of C5b. Once the null keeps what the artefact features already say about the class, it sits near 0 and not at −0.064. The C5 gain stays about 0.05 above it. So in STEW, EEG band power carries task-vs-rest information that these 14 eye and muscle features do not carry. That information may be brain activity (for example alpha changes during a visual task), artefact that the 14 features miss, or a recording-level difference between the two sessions. The data can not separate these. The shipped `WorkloadDetector` keeps its description: "task vs rest (workload proxy), mostly read from eye and muscle activity".

Related: [ghost workload results (C5)](ghost-workload-results.md) · [EEG-gain test (C5b)](ghost-workload-gain-results.md) · [STEW](../entities/stew-dataset.md) · [ghost layer work split](ghost-layer-work-split.md)
