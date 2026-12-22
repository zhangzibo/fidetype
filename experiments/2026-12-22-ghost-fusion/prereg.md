# Do three scores improve flash target detection?

G7.1.1–2, 2026-12-22. Prospective secondary analysis. Freeze this plan and
[its pins](freeze.json) after independent review. Independently review and
commit the implementation too before any participant analysis. Planning used
documentation, code and recording headers only.

## Scope and known evidence

The outcome is whether the **displayed flash is a target** in
[ds006593 v1.0.0](https://doi.org/10.18112/openneuro.ds006593.v1.0.0)
(CC0). There are **no error labels** there. Train one feedback-locked ErrP
classifier on actual selection errors in
[bigP3BCI v1.0.0, Study H](https://doi.org/10.13026/0byy-ry86)
(CC BY 4.0, [credit and source](../../wiki/entities/bigp3bci-study-h-dataset.md)).
Apply that fixed projection at flash onset. Only target probability is
calibrated. The transferred score cannot establish error detection, neural
origin or a separate sensor. It uses part of the same EEG as P300, under
different timing, task, reference and equipment from training.

Reuse the [C6 protocol](../2026-12-20-ghost-deciding/prereg.md) cohort and
folds. [Earlier results](../../wiki/questions/ghost-deciding-results.md)
are known. The eye plus stimulus baseline reached about 0.994 AUC, EEG
did not improve it and Study H provided weak evidence for an error response.
Expect little headroom. This is a new comparison on previously studied
labels, with no independent replication or live, cross-visit or safety claim.

## Locked inputs and rows

Verify all LF-normalized repository SHA-256 pins and the byte hashes of the
private inventories and their files before analysis. Use the local releases
in [provenance](../2026-12-19-ghost-datasets/provenance.json) only. No prior
feature caches, predictions or model weights. Traverse in relative path order,
then time order. Stop as invalid on mismatched pins, missing or ambiguous
inputs, unexpected counts, channels, units or clocks, nonfinite EEG, failed
fits, missing classes in fitting or calibration, or incomplete predictions.
No replacement subjects, changed thresholds or fallback arms.

**External training.** Use all 321 Study H SE001 Test EDFs from 16 people
(CBGazeNo, CBGaze01, CBGaze10, CBGazeReal). Train/CB lacks feedback.
Use the pinned EDF reader at 256 Hz. Take rising DisplayResults edges
(above 0.5). For edge o, feedback f is the next SelectedTarget change,
exactly o + 176 samples. Require o > 0, 205 samples available on either
side of f and rounded grid indices in 1–72. Error = rounded SelectedTarget
at f differs from rounded CurrentTarget at o − 1. Require 1,926 selections,
232 errors. Only EEG enters the source model. No gaze, conditions, text,
indices, posterior or outcome states as predictors.

**Destination alignment.** Recompute C6 run.py sync_check on all 21
single runs before using labels. Read BrainVision with MNE in volts and
convert to µV (19 sites, 300 Hz). Take binocular NaN-ignoring means for
x, y and pupil separately, with LSL times relative to eye start.
Use C6's 3 Hz order-two zero-phase low-pass F7 minus F8 and interpolated
horizontal gaze on a 60 Hz grid. Maximize absolute correlation at lags
−3 through +3 s in 1/60 s steps on the whole run and each half, earliest
tie. Require whole |r| ≥ 0.10 and half lags within 0.10 s (+1e−9).
Add whole-run lag to eye time. Require exactly the six passes listed in
the pinned C6 results, checked privately. Alignment uses unlabeled full
recordings, so even eye-only evaluation is conditional on EEG-assisted
offline synchronization.

**Rows.** Match target/nontarget and flashed symbol by EEG sample in
events.tsv as in C6 ds_person. Use int(float(sample)), sorted, with
s ≥ 240 and s + 240 ≤ recording length. Require one class and one
displayed symbol per flash. Map the latter to its displayed coordinates
in symbol_positions.json. A gap > 1.0 s starts a new inquiry (start at
zero). Keep all 100 inquiries of 10 flashes per included run, including
no-target inquiries. Require 6,000 rows and 540 targets in total. Check
label totals for integrity only. Never infer a label from counts. Do not
use the cue, intended location, target-aware machine score, symbol identity,
row order, event type, time or inquiry position as features.

## Score definitions

All windows are half-open relative to onset. Use float64 calculations.
For both EEG datasets extract the nearest integer number of samples in
[0, 0.8) (205 or 240) in µV at native rate. Apply fourth-order Butterworth
band-pass with scipy SOS forward/backward filtering **inside each epoch**
then the pinned P300 bin_features (epoch centering, rounded equal-time
edges, channel-major means). This changes C6 continuous filtering to avoid
borrowing samples across inquiries. Overlap within an inquiry is expected.
Use the pinned fit_lda and score_features for all shrinkage LDA scores.

| Score | Fixed definition |
|---|---|
| R, transferred ErrP | Ordered Fz, Cz, C3, C4, Pz, stripping EEG_ on H. Use 1–10 Hz and eight 100 ms bins. Pool H once to fit a 40-feature error versus correct LDA. Freeze its scaling, direction (higher for errors) and weights before applying it unchanged to the same features on flashes. |
| P, P300 | Target versus nontarget LDA, all 19 destination sites in file order, 0.5–15 Hz, 16 bins. |
| O, ocular proxy | Same target LDA with only Fp1, Fp2, F7, F8 and their four C6 band_logpow values from unfiltered epochs (linear detrend, 20–45 Hz inclusive). This proxy can carry neural activity. |
| E, eye | Balanced logistic target score from the five eye features below. |

Use C6 eye distances from mean gaze to displayed position in [0, 0.3)
and [0.3, 0.8), in 0.11 cell units. Subtract the componentwise median
early gaze minus displayed position of **fitting targets only** from
both gaze means (zero offset for unavailable coordinates). Add mean
pupil [0.3, 1) minus [−0.2, 0), missing x fraction [0, 0.8) (one if
empty), and mean successive Euclidean gaze step [0, 0.5) times 60/0.11.
Ignore missing values in means. Clip the pupil baseline to start no
earlier than the preceding inquiry's last onset + 1 s where applicable.
Use no interpolation outside sync. For logistic inputs, z-score by finite
fitting mean and population SD (replace SD ≤ 1e−12 by one). Set missing
standardized values or wholly unavailable columns to zero. Use pinned
errp.logistic_fit with balanced classes, unpenalized intercept and λ = 0.01.

## Matched arms and isolation

For each person and k = 0…4, group by inquiry modulo five. Test k,
calibrate on (k + 1) mod 5, fit on the other three groups. For each
of those three groups score its rows using models fitted on just the
other two. Recompute all supervised transforms, gaze offsets, scalers
and imputation in each inner fit. Refit base scores on all three fit
groups for calibration and test predictions. R stays external throughout.

Train the same balanced logistic readout for **every** arm on standardized
cross-fitted score columns from the fit groups. Singles E, P, R use one
column each. Also fit EP (ablation), EPR (primary fusion), EO (frontal
replacement for EEG) and EPO (same-size replacement for R). Fit an
unweighted Platt map (errp.platt_fit, λ = 0.001) on that arm's
calibration logits and target labels only. Apply once to held-out logits.
This target readout may reverse the direction of R. Also report target AUC
of raw R with its original sign. Do not adapt R itself. No abstention,
selection on confidence or tuning. Seal every prediction in each outer
fold before evaluating its test labels. Each flash gets one probability
per arm. Inquiry membership never splits across roles within a fold.

Use two additional control families with the same rows, folds, number of
columns, refitted stack and Platt calibration. Use 99 replicates each.
For replicate j = 1…99 use independent NumPy PCG64 generators initialized
by [20261222, family, j]. Never permute destination labels.

1. Family 1, sham transfer. Permute source error labels within each H
   person and condition (sorted pairs, chronological within sorted files).
   Refit source LDA per replicate and replace R in EPR everywhere. This
   preserves error frequencies and tests the source supervision.
2. Family 2, broken flash alignment. Draw one integer from 1 through 9 per
   destination inquiry in sorted person then inquiry order. Circularly
   roll P and R together by that many positions within each inquiry
   before stacking, retaining E. Reuse the same offsets across folds and
   roles. No score crosses an inquiry or role. Serial carryover can
   remain. This tests alignment, not a population permutation null.

## Frozen decisions

Pool held-out predictions within each person before computing ROC AUC
(half credit for ties), then average equally over the six people.
For each control family average the 99 AUCs per person, never probabilities.
Report also the range and 95th percentile of the 99 group means and
the number at least as high as EPR. These are diagnostics, not p-values.

Use 10,000 paired whole-person draws of size six with replacement
(NumPy default_rng(20261222).integers(0, 6, (10000, 6)), sorted cohort).
Use common draws for all estimates and differences, linear percentile
95% intervals at 2.5 and 97.5%, no trial resampling or refitting.
All gates use unrounded values. Intervals describe this small cohort
conditional on the external fit and folds.

- Gain = mean AUC(EPR) minus the **maximum of the three group means**
  E, P, R. Recompute the maximum within every draw. Report all ties
  and paired contrasts. No per-person winner or deployment selection.
  G7.1.1 gain passes only if the lower endpoint exceeds zero.
- Report EPR minus EP, EO, EPO and each control family. Call a gain
  specific to the added score under these checks only if the gain passes
  and **all five** lower endpoints exceed zero. Otherwise report gain
  without specificity or no demonstrated gain, as applicable. No
  attribution to a physiological mechanism even on a pass.

## Target reliability

For E, P, R, EP, EPR, EO and EPO use all held-out probabilities. Give
ten fixed bins [j/10, (j+1)/10), j = 0…9, closing the last at one.
For each bin report pooled count, contributing people, mean prediction,
observed target fraction and observed minus predicted. Label empty
bins explicitly with undefined rates. For each person compute ten-bin
ECE (sum of absolute bin gaps weighted by their fraction of that person's
flashes, empty terms zero) and Brier score (mean squared error). Report
equal-person means and paired intervals including EPR minus EP and EPR
minus each single. Pooled bin gaps cannot replace within-person ECE.

G7.1.2 passes separately if the upper 95% endpoint of EPR mean ECE is
≤ 0.05 **and** that of EPR minus EP mean ECE is ≤ 0.02. These are fixed
study tolerances for absolute and added miscalibration, not guarantees
for any bin, individual or downstream use. Report failures regardless of
AUC. No post-test recalibration or bin changes.

## Safeguards

Before real execution test generated fixtures for input pins, label timing,
channel order and bins at both rates, split isolation (including changing
held-out labels), control restrictions, paired maximum, bin edges and
privacy. Use one masked CPU thread. Keep all records and intermediates
private outside git. Publish only group results, provenance, versions and
reviewed revisions. No identifiers, paths to private files, stimuli,
per-person or per-flash values, weights or raw traces. Withhold nonempty
bins with fewer than three people, including counts and rates. Suppress
complementary cells as needed to prevent recovery by subtraction. Keep
all rows in the private metrics. Record invalid runs and require a
prospective reviewed amendment for changes.
