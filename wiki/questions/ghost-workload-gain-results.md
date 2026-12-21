---
title: Ghost workload EEG-gain test results (C5b)
type: question
tags: [ghost-layer, workload, eeg, band-power, artefacts, permutation-test, nulls, stew, internal-benchmark]
sources: []
updated: 2026-12-20
---

# Ghost workload EEG-gain test: results (card C5b, P21-10b)

**Result: PASS, and the strict label is also true.** **Label: internal benchmark** (STEW licence version not yet confirmed).

- The C5 EEG gain over the artefact-only model is **Δ = +0.046**. Under the pre-registered EEG-block permutation, the gain is larger than in all 999 permuted runs, so **p = 0.001**. This is the smallest p that 999 permutations can give.
- The strict set (no forehead or temple channels) gives Δ = +0.038, also with **p = 0.001**.
- **What this means (prereg wording):** "the C5 EEG gain is larger than the gain a no-information EEG block gives". The C5 bootstrap CI of the gain (+0.017 to +0.078) is consistent with extra information beyond the artefact features.
- **Thin margin:** the null sits well below zero (mean −0.064) because a no-information block costs AUC. If the null is shifted to mean 0 with the same spread, p would be 0.049 (strict 0.024). This is a post-hoc sensitivity check, not the verdict.
- **What it does not mean:** it does not show a brain source and it does not show graded workload. The label is still task vs rest, and eye and muscle activity still reaches every channel (see "Limits").
- **The C5 verdict (FAIL) stands.** C5b is a new test. It was written after the C5 result, and the C5 result motivated it.

| Item | Where |
|---|---|
| Pre-registration (frozen before any C5b null) | [prereg.md](../../experiments/2026-12-20-ghost-workload-gain/prereg.md), SHA-256 `c53aa535...daa2` in [freeze.json](../../experiments/2026-12-20-ghost-workload-gain/freeze.json). No amendments. |
| Parent | C5 [prereg](../../experiments/2026-12-20-ghost-workload/prereg.md) and [results](ghost-workload-results.md) |
| Script | [run.py](../../experiments/2026-12-20-ghost-workload-gain/run.py) (84 s on CPU). It reuses the C5 feature cache (read-only) and the C5 `run.py` functions. It checks the C5b prereg, C5 prereg and STEW zip SHA-256 values. |
| Numbers | [aggregate.json](../../experiments/2026-12-20-ghost-workload-gain/results/aggregate.json) (with all hashes), [null_distribution.json](../../experiments/2026-12-20-ghost-workload-gain/results/null_distribution.json), [run.log](../../experiments/2026-12-20-ghost-workload-gain/results/run.log) |

## Method (short)

- Everything comes from C5 without change: windows, features, fit-split normalisation, model, splits, and the metric (mean per-person AUC; Δ = mean of AUC(A+E) − AUC(A)).
- **Primary null P:** the unit is the recording (96 recordings). Each recording gets the EEG feature block of a randomly permuted recording, ignoring the class (about 1 of 96 keeps its own block). Windows stay in the same order. This is done for fit, calibration and test rows. The artefact features A and the labels never change. A+E is then refitted and scored with the true labels. There are 999 permutations, seeds 1–999.
- **S1 (reported only):** each person's EEG block is swapped with that of another person **of the same class**. 199 permutations.
- **S2 (reported only):** the 37 EEG rows are shuffled **inside each recording**. 199 permutations.
- p = (1 + number of null Δ ≥ observed Δ) / (N + 1).

## Results

| | Observed Δ | Null mean | Null 2.5 % / 97.5 % | Null max | p |
|---|---|---|---|---|---|
| **P, full EEG block (verdict)** | **+0.0462** | −0.0642 | −0.1582 / −0.0109 | +0.0109 | **0.001** |
| P, strict block | +0.0377 | −0.0348 | −0.0753 / +0.0024 | +0.0231 | 0.001 |
| S1, same-class swap between people | +0.0462 | +0.0575 | +0.0290 / +0.0790 | +0.0882 | 0.81 |
| S2, shuffle inside each recording | +0.0462 | +0.0670 | +0.0637 / +0.0710 | +0.0725 | 1.00 |

## Verdict (prereg §4–5)

| Check | Rule | Value | Result |
|---|---|---|---|
| G1 reproduction | recomputed Δ and Δ strict equal C5 within 1e-9 | +0.046216825, +0.037740443 (same as C5) | holds |
| G2 null sanity | null mean Δ under P ≤ +0.01 | −0.064 | holds |
| p under P | ≤ 0.05 | 0.001 | yes |
| C5 Δ CI lower bound | > 0 | +0.017 | yes (known before the freeze) |
| C5 Δ size | ≥ 0.02 | +0.046 | yes (known before the freeze) |
| **C5b** | all of the above | | **PASS** |
| Strict label | the same rules for Δ strict | p 0.001; CI low +0.016; +0.038 | **yes** |

## What S1 and S2 add

- Neither null removes the gain; both make it slightly **larger** (+0.058 and +0.067).
- So the gain does not need the EEG of the same person (S1), and it does not need window-by-window pairing of EEG with the artefact features (S2).
- The gain comes from class-level differences in the EEG block. This fits a recording-level task-vs-rest difference.
- As the prereg says, S1 and S2 can not show that the gain is real. They are reported only.

## Limits

- **No brain source is shown.** All the C5 confounds hold ([C5 results](ghost-workload-results.md), "Confounds"):
  - the label is task vs rest, not a graded workload level;
  - posterior alpha drops during any visual task;
  - the forehead and temple channels record eye and muscle activity, and volume conduction spreads it to all channels;
  - each person has one recording per class.
- **P is not a conditional test.** It also breaks the link between EEG and A. A no-information EEG block of 56 features costs AUC (null mean −0.064), so the null sits well below zero. Part of the distance between the observed Δ and the null comes from that cost, not from new information. The observed Δ is also above zero by its own bootstrap CI (C5), and it is above the largest of 999 null values (+0.011). If the null is shifted to mean 0 with the same spread, p would be 0.049 (strict 0.024), so the margin is thin once the no-information cost is removed. This is a post-hoc sensitivity check, not the verdict. A test that permutes EEG only among windows with similar A was not done here; it was done later as C5c ([conditional test](ghost-workload-conditional-results.md): PASS, null mean −0.004, Δ +0.051 above it, p 0.001).
- **Feature cache:** run.py does not hash the C5 feature cache. Gate G1 (exact reproduction of the C5 Δ and Δ strict) shows that the same cache was used.
- **One dataset, one headset** (Emotiv EPOC, 48 people). Treat it as an internal benchmark.

> **Our take:** C5b answers the question that C5's null could not answer. In STEW, EEG band power adds a small amount (about +0.04 to +0.05 AUC) over the eye and muscle features, also on channels away from the forehead and temples. This is task-vs-rest information. It may be brain activity (for example alpha changes during a visual task), muscle or eye activity that the artefact features miss, or a recording-level difference. The data can not separate these. The shipped `WorkloadDetector` keeps its description: "task vs rest (workload proxy), mostly read from eye and muscle activity".

Related: [ghost workload results (C5)](ghost-workload-results.md) · [conditional EEG-gain test (C5c)](ghost-workload-conditional-results.md) · [STEW](../entities/stew-dataset.md) · [ghost layer work split](ghost-layer-work-split.md) · [calibration report](ghost-calibration-report.md)
