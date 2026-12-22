# Online baseline for the mattered signal (G2.2.5)

Protocol dated 2026-12-21. Freeze by Git commit and SHA-256 in `freeze.json` before reading any new results. The [previous study](../2026-12-21-ghost-mattered/prereg.md) and detector stay unchanged.

## Question and prior exposure

Can the artefact plus EEG model rank later remembered words above forgotten words after 60 unlabelled silent study trials, without using the current trial or future trials in the personal baseline? Sixty is the shipped detector's minimum. We compare shorter prefixes and adaptive histories on the same subsequent decisions.

We know the [earlier results](../../wiki/questions/ghost-mattered-results.md), including the whole-session A+E mean AUC 0.582, a post-hoc 30-trial check near chance, and the importance of scaling. The earlier analysis used all rows for scoring and a different SD rule. This is a follow-up on the same recordings. It cannot provide an independent replication or prove an EEG-specific effect.

## Fixed data, order and splits

- Use ds009147 (CC0) with the frozen manifest, file checks, chronological loader, epoch features A (18) and E (224), and silent condition of the previous study. Regenerate features in a new private directory. Do not load its old cache. No word, position, response or memory labels enter the features or the history. The detector window ends 2.5 s after onset. The prior timing audit found a minimum onset gap of 2.998 s. This is a delayed, offline replay.
- Require 38 people, 120 silent study epochs each, in increasing block/trial order. Check onsets and finite valid silent features. Stop on a failed input check. Do not replace missing trials. Count silent epochs from 1. Keep every silent epoch in the timeline, including know and missing memory responses.
- Use only silent ranks 61 through 120 with a remember or forgotten response as labelled rows in every arm, for fit, calibration and test. Positive means remember. This avoids changing the test period or its class balance with the baseline size. It cannot establish performance before rank 61.
- Use the previous eight person-disjoint splits, including the same seven calibration people per fold. Use the raw feature population SD over all silent epochs of fit people only, per fold and feature (ddof 0). No calibration or test data enter that scale.

## Models and history

Stack A then E. Apply the same history rule to fit, calibration and held-out people. For each feature subtract its unlabelled history mean, then divide by the maximum of history SD (ddof 0), 0.1 times the fit population SD and 0.001, as in `MatteredDetector.apply_baseline`.

| Arm | History at silent rank t |
|---|---|
| Primary | Fixed ranks 1 to 60 |
| Short prefixes | Fixed ranks 1 to 15 or 1 to 30, exploratory only, below the live minimum |
| Expanding | Ranks 1 through t minus 1 |
| Recent | Previous 60 silent trials, excluding t |
| Population only | Skip personal normalization |
| Offline reference | All 120 silent trials, including the current and later trials. Ineligible for online claims |
| Artefact control | A features alone with fixed ranks 1 to 60 |

Reuse the previous `fit_predict` for each fold and arm. Standardize again on labelled fit rows. Fit class-balanced logistic regression with penalty 0.1. Apply Platt calibration from calibration people only. Use the same training and calibration prevalence threshold and 20th percentile calibration abstention band. No parameter selection or production detector changes.

## Estimation and verdict

- Primary metric is the unweighted mean of per-person AUCs before abstention. Require at least five positives and five negatives per person in the scored suffix. Report the number eligible and the number of scored rows. Resample eligible people with replacement 10,000 times (`default_rng(0)`). Give percentile 95% intervals for each arm and paired differences (arm minus primary) with identical resamples.
- Report pooled ECE (10 equal-width bins), Brier score and abstention fraction on **all** scored test rows, including people ineligible for the per-person AUC. Use the previous calibration metrics. Undefined secondary quantities are null. Stop if primary estimates are undefined.
- **Pass** only if at least 20 people are eligible, the primary mean AUC interval has lower endpoint strictly above 0.50 and pooled primary ECE is at most 0.10. Otherwise fail. This is a screening rule for a research signal. It grants no permission for live use. Other arms cannot rescue a failure or certify a minimum history.
- Diagnostic only. Hold primary out-of-fold predictions fixed. Shuffle scored labels within each person and study block 999 times (`default_rng(225)`). Preserve all group sizes and class counts. Report the null mean and the fraction at least as large as observed with a plus-one correction (denominator 1,000). This conditional check preserves block effects and does not refit a model or correct for reusing the dataset.
- Save only aggregate metrics and reproducibility information for review. All features and private caches stay outside Git. No result-dependent rule changes. Resolve protocol errors by a dated amendment before any affected run.
