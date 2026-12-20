> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P21-07 (card C2): ErrP "error" detector on BNCI 013-2015 (pre-registration)

**FROZEN 2026-12-19.** `freeze.json` holds the SHA-256 of this file. Written before any ErrP analysis. Card C2 in [ghost-layer-work-split.md](../../wiki/questions/ghost-layer-work-split.md). Dataset: [BNCI 013-2015](../../wiki/entities/bnci-013-2015-errp-dataset.md), **CC BY-NC-ND 4.0: every number from this experiment is an "internal benchmark"**. No weights are committed. Data and per-trial outputs stay in `<bci-data>/derived/2026-12-19-ghost-errp/`.

## 0. Exposure (honest statement)

| Data | Earlier use | Here |
|---|---|---|
| All 12 files | C1 smoke load: shape, channel names, event-code counts of `Subject01_s1` | first ErrP analysis |
| Before the freeze | event codes and inter-event gaps of Subject01/02 were printed to plan the epoching. No class-conditional signal was looked at. | |

## 1. Question

Can a small CPU detector with calibrated probability and abstention detect "the machine just moved the wrong way" from EEG at FCz/Cz, and does it beat three null controls on the same splits?

## 2. Epochs

| Item | Rule |
|---|---|
| Events | `EVENT.TYP` 5 and 10 = correct (label 0); 6 and 9 = error (label 1). All other codes (1, 2, 4, 8) are not used. |
| Epoch time | marker at `EVENT.POS` (1-based sample index, converted to 0-based). Any epoch that would leave the run is dropped. |
| Detector window | (0.0, 0.8) s after the marker; 512 Hz, 410 samples |
| No-signal window | (-0.8, 0.0) s before the marker (same length) |
| Rejection | none (no trial is removed for amplitude) |

## 3. Detector (`src/fidetype/ghost/detectors/errp.py`)

| Step | Rule |
|---|---|
| Channels | Fz, FC1, FCz, FC2, C1, Cz, C2, CPz; reference = mean of P9, P10 (mastoid-like) |
| Per-epoch preprocessing | subtract reference; linear detrend per channel; Butterworth low-pass 10 Hz, order 4, zero phase (`sosfiltfilt`); keep every 8th sample (64 Hz, 52 samples) |
| Primary features ("xdawn-ts") | xDAWN, 2 filters per class (4 filters), noise covariance = covariance of all training epochs; super-trial = [class prototypes filtered; trial filtered] (8 × 52); covariance with shrinkage 0.01 × trace / n; tangent space at the Riemannian (affine-invariant) mean of training covariances (36 features); standardize |
| Primary classifier | L2 logistic regression, λ = 1.0 on the mean loss, class-balanced weights, L-BFGS |
| Secondary model ("xdawn-lda") | same xDAWN filters on the trial only (4 × 52 = 208 features), Ledoit-Wolf shrinkage LDA. Reported, not used for pass/fail. |
| EEGNet-class model | not run: no `torch` in the CPU environment, and the card makes it optional |

## 4. Calibration and abstention (calibration split only)

| Item | Rule |
|---|---|
| Calibration | Platt scaling (1-D logistic regression on the decision score, L2 1e-3) fitted on the **calibration split only**. The classifier never sees the calibration split. |
| Decision threshold τ | error base rate of the fit + calibration labels |
| Abstain band | in logit space, centred on logit(τ), half-width δ = 20th percentile of \|logit(p) − logit(τ)\| over the calibration split. Abstain when \|logit(p) − logit(τ)\| < δ. Target abstain rate about 20 %. |

## 5. Splits

| Split | Fit | Calibration | Test |
|---|---|---|---|
| **Subject-specific (primary)** | subject *s*, session 1, runs 1–8 | subject *s*, session 1, runs 9–10 | subject *s*, session 2 (all runs) |
| Leave-one-subject-out (LOSO) | the 4 other subjects except *s+1*, both sessions | subject *s+1* (mod 6), both sessions | subject *s*, both sessions |
| Generic (pooled, new session) | session 1 of all 6 subjects, runs 1–8 | session 1 of all 6 subjects, runs 9–10 | session 2 of all 6 subjects |

Note: the literature terms "generic / LOSO / subject-specific" ([Xavier Fidêncio et al. 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11288877/)) may be defined differently there. Comparisons are approximate.

## 6. Metrics (test set)

| Metric | Rule |
|---|---|
| AUC (primary) | mean over the 6 test subjects of the per-subject AUC (generic: per subject on session 2) |
| 95 % CI | stratified bootstrap: resample test trials with replacement within each test subject, recompute the mean AUC; 2,000 reps; seed 0; percentile interval |
| Balanced accuracy | at threshold τ, pooled over test trials |
| ECE | 10 equal-width bins on p, pooled over test trials |
| Abstain | abstain rate; balanced accuracy on non-abstained trials |
| Brier score | pooled |

## 7. Nulls (same split, same fit/calibration/test trials)

| Null | Rule |
|---|---|
| N1 shuffled labels | permute fit and calibration labels within each (subject, session) with seed 1; test with true labels; same detector |
| N2 artefact-only (eye proxies) | features from frontal channels only, no reference: VEOG = mean(Fp1, Fp2), HEOG = AF8 − AF7, each detrended. Features: VEOG peak-to-peak, max, variance, means in 4 bins of 200 ms; HEOG peak-to-peak, max \|slope\|, means in 4 bins (15 features); standardize; same logistic regression |
| N3 no-signal | same detector on the pre-marker window (-0.8, 0.0) s |
| N2b (reported only) | full detector on Fp1, Fpz, Fp2, AF7, AF8 (no reference). Frontal EEG also carries ErrP by volume conduction, so this null is not in the pass rule. |

## 7a. Pass rule

A split **passes** if the lower 95 % CI bound of the detector's AUC is above the upper 95 % CI bound of **each** of N1, N2 and N3.

**C2 passes** if the subject-specific split passes. LOSO and generic are reported with their own pass/fail and do not change the C2 verdict. A failure is reported as a failure.

## 8. Not changed after results

Channels, window, features, λ, abstain rule, splits, metrics and the pass rule are fixed here. Any change needs a dated amendment before a re-run, and the first-run numbers stay in the results.
