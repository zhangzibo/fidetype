---
title: Ghost ErrP "error" detector results (card C2, internal benchmark)
type: question
tags: [ghost-layer, errp, error-detection, eeg, calibration, null-controls, internal-benchmark]
sources: []
updated: 2026-12-20
---

# Ghost ErrP "error" detector results (card C2, P21-07)

> **Internal benchmark.** All numbers on this page come from [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (CC BY-NC-ND 4.0, non-commercial, no derivatives). They must not back a shipped model or a commercial claim. No weights are saved or committed. Per-trial outputs stay in `<bci-data>/derived/2026-12-19-ghost-errp/`.

**Verdict: C2 PASS.** The pre-registered rule needs the subject-specific split to beat all three nulls with non-overlapping 95 % CIs. It does. The leave-one-subject-out (LOSO) and generic splits also pass.

| Item | Where |
|---|---|
| Pre-registration (frozen before any ErrP analysis, no amendments) | [prereg.md](../../experiments/2026-12-19-ghost-errp/prereg.md), SHA-256 `4b4d3be3…cec69` in [freeze.json](../../experiments/2026-12-19-ghost-errp/freeze.json) |
| Run script and aggregate numbers | [run.py](../../experiments/2026-12-19-ghost-errp/run.py), [results/summary.json](../../experiments/2026-12-19-ghost-errp/results/summary.json) (run.py SHA-256 `9d0dabc2…0280d` for the first run; `db121bee…f2d4` since 2026-12-20, when every `ErrPDetector(...)` call was pinned to `calibration="platt"` because card C2b made beta calibration the default. This only keeps the old default. A re-run gave the same numbers; see the amendment in freeze.json.) |
| Detector | [`src/fidetype/ghost/detectors/errp.py`](../../src/fidetype/ghost/detectors/errp.py), `ErrPDetector`, state `"error"`, sources `("eeg",)`, window (0.0, 0.8) s |
| Tests (synthetic, no real data) | [`tests/test_ghost_detectors_errp.py`](../../tests/test_ghost_detectors_errp.py), 13 tests |
| Freeze order | prereg.md and freeze.json were committed in `2692d09f`. The run happened before that commit, so the order prereg -> freeze -> run -> results rests on file times, not on git history. The hash proves only that prereg.md did not change after freeze.json was written. |
| Data | 6 people × 2 sessions, 6,437 cursor-move epochs, 1,322 errors (20.5 %) |

## What the detector does

```
Epoch (raw µV, 512 Hz, 0-0.8 s after the machine action)
  -> 8 fronto-central channels (Fz FC1 FCz FC2 C1 Cz C2 CPz) minus mean(P9, P10)
  -> linear detrend -> 10 Hz low-pass (zero phase) -> 64 Hz
  -> xDAWN (2 filters per class) -> ERP super-trial covariance -> Riemannian tangent space (36 features)
  -> L2 logistic regression (class balanced)                 [fit split only]
  -> Platt scaling, threshold tau = error base rate,
     abstain band = 20 % of calibration trials nearest tau   [calibration split only]
  -> (p, abstain) -> contract.emit() -> StateEvent
```

numpy and scipy only. `pyriemann`, `scikit-learn` and `torch` are not installed, so xDAWN, the Riemannian mean, the tangent space, logistic regression and Ledoit-Wolf LDA are our own short implementations. No EEGNet-class model was run (no `torch`; the card makes it optional). Run time: 221 s on 1 CPU thread for all splits and nulls.

## Splits

| Split | Fit | Calibration | Test |
|---|---|---|---|
| Subject-specific (primary) | same person, session 1, runs 1–8 | session 1, runs 9–10 | session 2 (50–643 days later; dataset description, Table I, see [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md)) |
| LOSO (new person) | 4 other people, both sessions | 1 more other person | held-out person, both sessions |
| Generic (pooled, new session) | session 1 of all 6, runs 1–8 | session 1 of all 6, runs 9–10 | session 2 of all 6 |

## Headline numbers

AUC = mean of per-person AUCs. CI = 95 % stratified bootstrap (2,000 reps, trials resampled within each person). Balanced accuracy (BA) at τ, pooled.

| Split | Model | AUC [95 % CI] | BA | ECE | Brier | Abstain | BA kept |
|---|---|---|---|---|---|---|---|
| **Subject-specific** | **detector (xDAWN + tangent space)** | **0.8146 [0.7965, 0.8331]** | 0.7304 | 0.0616 | 0.1384 | 0.2646 | 0.7744 |
| | secondary (xDAWN + LDA) | 0.7936 [0.7728, 0.8133] | 0.7230 | 0.0638 | 0.1329 | 0.2186 | 0.7724 |
| | N1 shuffled labels | 0.4962 [0.4738, 0.5207] | 0.4712 | 0.0698 | 0.1658 | 0.2733 | 0.4739 |
| | N2 eye proxies (artefact-only) | 0.6237 [0.6003, 0.6478] | 0.5924 | 0.0523 | 0.1688 | 0.3021 | 0.5944 |
| | N3 no signal (pre-marker) | 0.5074 [0.4825, 0.5337] | 0.5113 | 0.0073 | 0.1581 | 0.1649 | 0.5253 |
| | N2b frontal full pipeline (reported only) | 0.6268 [0.6024, 0.6494] | 0.5869 | 0.1698 | 0.2624 | 0.3471 | 0.6192 |
| **LOSO** | **detector** | **0.7607 [0.7469, 0.7740]** | 0.6756 | 0.0478 | 0.1500 | 0.1760 | 0.7152 |
| | secondary (xDAWN + LDA) | 0.7553 [0.7404, 0.7704] | 0.6876 | 0.0295 | 0.1369 | 0.2100 | 0.7256 |
| | N1 shuffled labels | 0.5526 [0.5352, 0.5689] | 0.4980 | 0.0200 | 0.1634 | 0.2672 | 0.5144 |
| | N2 eye proxies | 0.5447 [0.5271, 0.5617] | 0.5193 | 0.0315 | 0.1662 | 0.1818 | 0.5330 |
| | N3 no signal | 0.4889 [0.4719, 0.5067] | 0.4978 | 0.0221 | 0.1638 | 0.1690 | 0.4949 |
| | N2b frontal full pipeline | 0.6241 [0.6072, 0.6411] | 0.5717 | 0.0140 | 0.1617 | 0.2144 | 0.5860 |
| **Generic** | **detector** | **0.7958 [0.7766, 0.8140]** | 0.7184 | 0.0372 | 0.1330 | 0.2024 | 0.7610 |
| | secondary (xDAWN + LDA) | 0.8023 [0.7823, 0.8217] | 0.7419 | 0.0272 | 0.1203 | 0.2327 | 0.7801 |
| | N1 shuffled labels | 0.4638 [0.4384, 0.4885] | 0.4995 | 0.0344 | 0.1598 | 0.2099 | 0.5000 |
| | N2 eye proxies | 0.4435 [0.4193, 0.4670] | 0.5031 | 0.0039 | 0.1585 | 0.2396 | 0.4970 |
| | N3 no signal | 0.5150 [0.4902, 0.5394] | 0.5008 | 0.0044 | 0.1583 | 0.2348 | 0.5000 |
| | N2b frontal full pipeline | 0.6097 [0.5856, 0.6331] | 0.5729 | 0.0594 | 0.1647 | 0.1604 | 0.5876 |

## Pass rule check (detector CI lower bound vs null CI upper bound)

| Split | vs N1 | vs N2 | vs N3 | Split passes |
|---|---|---|---|---|
| Subject-specific | 0.7965 > 0.5207 | 0.7965 > 0.6478 | 0.7965 > 0.5337 | **yes (C2 verdict)** |
| LOSO | 0.7469 > 0.5689 | 0.7469 > 0.5617 | 0.7469 > 0.5067 | yes |
| Generic | 0.7766 > 0.4885 | 0.7766 > 0.4670 | 0.7766 > 0.5394 | yes |

## Per-person AUC (detector)

| Split | P1 | P2 | P3 | P4 | P5 | P6 |
|---|---|---|---|---|---|---|
| Subject-specific | 0.929 | 0.877 | 0.862 | 0.723 | 0.762 | 0.735 |
| LOSO | 0.877 | 0.798 | 0.835 | 0.795 | 0.751 | **0.508** |
| Generic | 0.889 | 0.867 | 0.835 | 0.806 | 0.731 | 0.647 |

Person 6 is at chance as a new person (LOSO 0.508) but reaches 0.735 with own session-1 data.

## Error and correct recognition rates (detector, at τ)

| Split | Errors caught (TPR) | Correct kept (TNR) | TPR / TNR on non-abstained |
|---|---|---|---|
| Subject-specific | 0.7382 | 0.7329 | 0.7816 / 0.7672 |
| LOSO | 0.6808 | 0.6686 | 0.7325 / 0.6980 |
| Generic | 0.7489 | 0.6880 | 0.7985 / 0.7235 |

Subject-specific and LOSO rates use the split-mean τ (fold τ values differ slightly); generic is one fold, so its rates are exact.

## Contract check

The run also fitted one detector through `Epoch` objects, `fit()` and `predict()` (the contract path). Its first 50 test probabilities match the array path to 1.1e-16. `emit()` makes a valid `StateEvent` (tested on synthetic data).

## Comparison with the literature (approximate)

Literature numbers come from the [ghost-layer components briefing](../../references/briefings/2026-12-19-ghost-layer-components.md), section "Error / disagreement". Split definitions in those papers were not checked and may differ from ours.

| Source | Setup | Generic | LOSO | Subject-specific |
|---|---|---|---|---|
| Xavier Fidêncio et al. 2024 ([PMC11288877](https://pmc.ncbi.nlm.nih.gov/articles/PMC11288877/)) | dry 32 ch, BA | 62.7 % | 71.2 % | 78.8 % |
| same | wet 8 ch, BA | 71.0 % | 72.6 % | 82.3 % |
| IEEE 5491194 (briefing tag [S]) | observation ErrP, recognition | | | 75.8 % erroneous, 63.2 % correct |
| **Ours** (internal benchmark) | wet 64-ch Biosemi, 8 ch used, BA (BA on non-abstained) | **71.84 % (76.10 %)** | **67.56 % (71.52 %)** | **73.04 % (77.44 %)** |

> **Our take:** our numbers sit in the published range for wet EEG, a little below the wet 8-channel BA for subject-specific (73.0 % vs 82.3 %). Our subject-specific test is **cross-session** (50–643 days later), which is harder than a within-session split. Abstention at about 20 % adds about 4 BA points (4.0–4.4). Calibration holds across sessions (ECE 0.037–0.062), but the abstain rate drifts up (target 20 %, test 26.5 % subject-specific), so the band needs a short recalibration per session.

> **Update 2026-12-20 (post-hoc reliability bins):** the low ECE hides overconfidence at high `p`. Subject-specific split: in the 0.9–1.0 bin the mean `p` is 0.963 but the observed error rate is 0.722 (n 176); above `p` ≈ 0.3 every bin is below the diagonal. Most epochs have `p` below 0.2, where calibration is good. See the [calibration report](ghost-calibration-report.md#reliability-curves). Card C2b then tested other calibration maps: beta calibration (now the detector default) helps only a little, and a short top-up from the new session helps much more. See [ErrP recalibration results](ghost-errp-recal-results.md).

## What the nulls show

- **Eye proxies carry some signal within a person** (N2 AUC 0.6237 subject-specific) but **do not transfer** (LOSO 0.5447, generic 0.4435). The detector beats them by about 0.19 AUC.
- **Frontal EEG** with the full pipeline (N2b) gives 0.61–0.63 in every split. That fits ErrP volume conduction to frontal sites. It is not a pure artefact null, so it is outside the pass rule.
- **Shuffled labels and the pre-marker window** stay near 0.5 (0.46–0.55). The LOSO shuffled null (0.5526) is slightly above 0.5; the CI is still far below the detector.

> **Our take:** for the ghost layer this is the first state signal with a calibrated `p`, an abstain flag and three nulls. It shows that observation ErrP is detectable across sessions with a calibrated `p`. It does not rank ErrP against other states: this run compares no states. It does **not** answer the deciding question (does EEG add value beyond AI confidence plus webcam gaze?). That is card C6. Product use still needs a licence-clean ErrP set or the owner's own recordings ([self-recording protocol](ghost-self-recording-protocol.md)), and a check on a 4-channel consumer montage (FCz, Cz only), which this run did not test.

## Limits

- **Prereg erratum (noted 2026-12-19, no amendment needed).** Prereg §7 N2 says "(15 features)". The list it gives has 13 (VEOG: peak-to-peak, max, variance, 4 bin means = 7; HEOG: peak-to-peak, max |slope|, 4 bin means = 6). run.py builds the 13 listed features. Only the count in the prereg is wrong.
- The secondary `xdawn-lda` model uses the Ledoit-Wolf covariance of the pooled standardized features, not the class-centred one. With shrinkage this is not exact LDA. It is the secondary model only and does not affect the verdict.

- 6 people only. The bootstrap resamples trials, not people, so the CI does not cover person-to-person variation.
- The paradigm is a slow cursor (about one action per 2–3 s) with 20 % errors. Real AI use has fewer and less clear errors.
- No trial rejection, no ICA. A blink at the action time could still help the detector; the N2 null limits but does not remove this.
- The detector needs P9/P10 as a reference. A consumer device needs its own reference choice.

Related: [ErrP recalibration (C2b)](ghost-errp-recal-results.md) · [error-related potentials](../concepts/error-related-potentials.md) · [ghost-layer work split](ghost-layer-work-split.md) · [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) · [Ghost P300 results](ghost-p300-results.md)
