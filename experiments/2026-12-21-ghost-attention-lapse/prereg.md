# G3.2.1 | Predicting slow or missed Go responses from the preceding four seconds

Pre-registration, 2026-12-21. The freeze consists of this file and [freeze.json](freeze.json) in the same Git commit. No fitting or scoring before that commit. Run G3.2.2 separately.

## Question and scope

Can eye movements recorded before a Go stimulus predict whether the person will respond slowly or miss it? Does adding scalp EEG improve prediction at the same opportunities? Evaluate the eye-only model before the combined model. A lapse here is a task outcome. It cannot establish a person's mental state, diagnosis or attention to other content.

Use [ATTLAPSE](https://doi.org/10.5281/zenodo.17314289), CC BY 4.0. See the [dataset citation and attribution](../../wiki/entities/attlapse-sart-dataset.md) and the [science roadmap](../../wiki/questions/ghost-science-roadmap.md). The eye signal is electrooculography (EOG). There is no gaze position or pupil measurement.

**Prior exposure.** Earlier work read the study description, event and response counts, probe codes, sidecars and a recording in a loader smoke check. For this plan we checked file integrity, BDF headers, channel layouts, event codes, sample alignment, stimulus spacing and probe boundaries. We did not pair responses to stimuli, inspect waveforms, derive features or measure prediction results for this task. The time thresholds below are operational choices fixed before seeing the response distribution.

## Input and clock checks

- Use all 56 single-session recordings from the complete archive. Verify the frozen aggregate of the 224 files before feature extraction. Stop on mismatch. No early range-read copy. Do not use diagnoses, group labels, demographics, questionnaire scores, behavioural tables or inferred probe meanings.
- Read the BioSemi BDF at 2,048 Hz. Verify the physical units and convert to microvolts. The recording sidecars all have 73 rows. **49 BDF headers have 73 channels and seven have 80.** Require the common prefix A1 through A32, B1 through B32, EXG1 through EXG8. Map those 72 positions to the corresponding channel rows. Verify the EOG and ear names below. Ignore the seven optional auxiliary channels after EXG8, hand EMG and the final Status channel. Do not map Status by sidecar position.
- Use zero-based integer `sample` from `events.tsv`. Require strictly increasing samples in bounds and agreement with rounded onset seconds times 2,048. Require event types and codes Go 1, No-Go 2, response 4, probe start 8 and end 16. Require 40,317 Go markers (53 people with 720, three with 719), 90 No-Go and 15 paired probes per person, and 41,187 response markers across the dataset. Do not insert missing stimuli or join events by behavioural row number.
- Define 15 segments per person. Start at recording start or the preceding probe end. Finish at the next probe start, excluded. Ignore the tail after the last probe. Validate pairing and require no stimulus inside a probe. A Go must have a complete feature and outcome window within its segment. No-Go stimuli never count as opportunities. Require each next stimulus to be at least 3,072 samples later. Stop on any timing or structural inconsistency.

## Locked prediction target

Let s be a retained Go onset. Use the earliest code 4 in **[s + 205, s + 3072)**. Earlier presses are anticipations and do not count. Ignore additional presses. Response windows cannot overlap. In samples relative to s:

| Interval | Outcome | Lapse label |
|---|---|---:|
| 205 to 1,023 | Timely response | 0 |
| 1,024 to 3,071 | Slow response, at least 500 ms | 1 |
| No qualifying response | Miss in the 1.5 s window | 1 |

Report anticipation, multiple-response and no-qualifying-response counts separately. Report slow and missed cases separately as well as together. A miss can include a response outside the window. No post-hoc threshold changes or class balancing of test rows.

## Inputs available at prediction time

For every arm take exactly 8,192 samples **[s − 8,397, s − 205)**. The last 205 samples before the stimulus are withheld. Read only this window for feature computation. No continuous filtering, padding from neighbouring samples, full-session normalization, trigger data or knowledge of the upcoming digit. Earlier task responses can affect the recorded physiology. The task uses known stimulus times in replay.

Use float64. Reject a window for all arms together if a required physical channel contains a nonfinite sample or is constant, or either bipolar EOG lead is constant. Report counts by reason in that order. Do not use the outcome to reject or replace data. Require at least 95% of otherwise complete Go windows to survive overall and at least 90% for each person. Below either threshold, report a failed data gate and stop before fitting. Keep all other amplitudes. Do not apply trial selection after inspecting predictions.

### Eye-only baseline (E)

Form vertical EOG = `eog_up − eog_down` (EXG3 minus EXG4), horizontal EOG = `eog_left − eog_right` (EXG5 minus EXG6). EXG1 and EXG2 are the ears. Split each lead into earlier and later two-second halves. Within each half:

1. Reshape 4,096 samples into 512 consecutive groups of eight. Average each group. Use these 256 Hz traces for **both** sensor arms.
2. For each eye lead compute the population SD, peak-to-peak range, root mean square of successive differences, and the 95th percentile of absolute successive differences (linear quantile). Use the natural log of each value plus 1e−6 inside the log.
3. Add log power in [0.5, 4), [4, 8) and [8, 13) Hz. This gives 28 eye features (two leads × two halves × seven).

### Scalp EEG addition (E+S)

Before grouping samples, subtract the mean of left and right ears from each of Fz, FCz, Cz, CPz, Pz, POz, O1 and O2. Use the same halves and grouping. Add log power in [1, 4), [4, 8), [8, 13) and [13, 30) Hz for each site and half (64 more, 92 total). No electrode selection or tuning.

For every band use a one-sided density periodogram on exactly 512 points at 256 Hz, linear detrend, periodic Hann window, FFT length 512. Sum included PSD bins times 0.5 Hz and take ln(power + 1e−12). Order by half, then channel as listed, then feature as listed. Append the scalp block to the eye block. Stop on nonfinite features. The box average can leave residual high-frequency artefacts. Scalp features can contain eye and muscle activity. Conditional attribution is a separate question for G3.2.3.

## Person splits, fitting and confidence

- Partition by the recorded identifier prefixes P and T as sampling strata only. Within each, sort the 28 IDs lexicographically. With a single NumPy `default_rng(321)`, permute P then T and split each permutation into seven consecutive groups of four. Fold k combines group k from each stratum. Hold out k for test and (k + 1) modulo seven for calibration. Fit on the other five folds (40 people). No overlapping people in a fold's three roles. Test everyone once. Use identical splits and rows in both arms.
- Within a split sort rows by ID then sample. Compute feature means and population SDs only on fitting rows. Divide centered features by max(SD, 1e−6) for all three roles. Fit the pinned `errp.logistic_fit` with balanced class weights, L2 penalty 0.1 and an unpenalized intercept. Use only calibration scores and labels for `errp.platt_fit` with penalty 0.001, then `platt_apply` for lapse probability q. Stop if fit or calibration lacks either class or a parameter or score is nonfinite. No hyperparameter search, personalization or test-time adaptation.
- Use the fitting-row lapse fraction as threshold t. Flag a lapse if q ≥ t. Abstain when |q − t| is strictly below its calibration-set 20th percentile (linear quantile). Score every retained test row before abstention. Also report abstention fraction, sensitivity and specificity on kept rows. Report undefined secondary estimates as null.
- This is an offline forecast. If the next card exposes an `attention` event, preserve contract v1. Higher attention must never mean greater lapse risk. Keep q in the offline report. A future outcome probability needs explicit agreement on timing and semantics before live routing. Do not relabel electrode data as camera gaze or change the contract.

## Analysis and decisions

1. Report the unweighted mean of within-person ROC AUCs (average ranks for ties) for E, then E+S and the paired difference E+S minus E. Use the same people with at least 10 lapses and 10 timely responses each. Require at least 36 eligible and at least 14 in each prefix. Otherwise report insufficient evidence and no pass. Give eligibility counts and descriptive AUCs by prefix. No clinical group comparisons.
2. Form percentile 95% intervals with 10,000 paired participant resamples. Sort eligible IDs within prefix. Using one `default_rng(322)`, draw a matrix of shape (10000, eligible count) from each stratum with replacement, P then T. Concatenate across people, retaining the same indices for both arms and their difference. Use linear quantiles 0.025 and 0.975. No trial bootstrap.
3. On all retained out-of-fold rows, report prevalence, pooled Brier score, pooled expected calibration error (ECE) and reliability. Use 10 equal-width probability bins, left edges included, with 1 in the last bin. ECE weights absolute differences between mean q and observed frequency by bin fraction. Also report Brier score for the fold's fitting prevalence as a constant prediction. Suppress public bin details with fewer than 10 rows or fewer than five people. Never export individual estimates.
4. **Temporal control.** For 999 draws with one `default_rng(323)`, in draw, sorted ID, segment order, circularly shift eligible test labels within each person's segment of retained Go trials by a uniform integer from zero through length minus one. Skip empty segments. Use the same offsets across arms, fixed out-of-fold scores and unchanged eligible set. Preserve each segment's size and prevalence. Report the null mean AUC and (1 + draws at least as high as observed) / 1,000 for each arm. This is a diagnostic for event alignment, with no model refit. It does not establish causality.
5. **Primary eye screen.** Pass only if data and eligibility gates pass, E lower AUC bound > 0.50, E ECE ≤ 0.10 and E temporal tail fraction ≤ 0.05. **Separate incremental screen.** Require the same gates and screening thresholds for E+S, mean paired gain ≥ 0.02 and paired lower bound > 0. The eye result stands even if the combined model does better. Report both verdicts independently. These are research screens, with no claim of family-wise significance or live readiness.

Before scoring, use generated cases to test malformed layouts, both BDF widths, probe crossings, missing markers, response boundaries, post-cutoff signal mutation, fold isolation, matched rows, ties and null shifts. Check offline feature parity with any detector implementation. Save code and input hashes, environment versions, aggregate exclusions, metrics and verdicts for independent review. Keep signals, trial outputs and weights outside Git. Any change to these rules requires a dated, committed amendment before the affected analysis.
