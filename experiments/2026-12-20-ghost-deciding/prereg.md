# Pre-registration: the ghost deciding experiment (card C6, P21-11)

Written 2026-12-20, before any model was fitted and before `run.py` read any test label. Frozen in `freeze.json` (SHA-256 of this file). `run.py` refuses to run if this file changes. Amendments go in a new dated file, committed before the affected run.

## 1. Question

Does EEG add information beyond **(A)** the machine's own confidence and **(B)** eye and behaviour features, when we detect **(i)** machine errors and **(ii)** target ("surprise" / relevance) events?

## 2. Caveat (stated before results)

In speller tasks the person looks at the target. So the eye arm B may explain most of the signal. A result here speaks to **overt-attention screen tasks**. It does not tell us whether EEG helps in free desktop work, where the relevant item is often not the fixated one. All data sets have one recording per person, except Stage 3. So the intervals are over people, not over sessions, for Stages 1 and 2.

## 3. Models (nested, same folds, same rows)

| Model | Features |
|---|---|
| A | Machine / stimulus features only |
| B | A + eye and behaviour features |
| C | B + one EEG score (EEG block reduced to one score by a sub-model, see 6) |
| A+EEG (secondary) | A + the same EEG score. It tells whether the EEG has any label information at all |
| Null N1 artefact-only | B + a score from artefact-dominated channels instead of the EEG block |
| Null N2 shuffled | B + an EEG score whose sub-model was fitted on labels permuted within the fit split |
| Null N3 pre-event | B + an EEG score from the window before the event (no event response yet) |

## 4. Stage 1 (primary for errors): bigP3BCI Study H

Data: `<bci-data>/raw/bigp3bci/bigP3BCI-data/StudyH/`, 16 people, 1 session, CC BY 4.0. Train = `CB` files (no feedback). Test = all four conditions `CBGazeNo`, `CBGaze01`, `CBGaze10`, `CBGazeReal`, pooled (the condition is a feature of A, because it changes the machine).

**Event.** One online selection = one `DisplayResults` rising edge. Feedback time t_fb = the first sample after that edge at which `SelectedTarget` changes (constant 176 samples = 0.6875 s after the edge in every file, see 10).

**Label.** Error = `SelectedTarget` at t_fb ≠ `CurrentTarget` at the sample just before the `DisplayResults` edge.

**A (machine).** Per person, rebuild the speller classifier from that person's Train files only: `fidetype.adapters.bigp3bci.flash_features` + `FlashLda` (fitted on all Train flashes); its Gaussian score model is fitted on 2-fold cross-fitted Train scores (folds = alternate Train files). On each Test trial: `item_log_posteriors`. Features: log posterior of the online-selected item; maximum item log posterior; top-1 minus top-2 margin; flag (rebuilt arg-max = online selection); "no selection" log posterior; log number of flashes in the trial; condition dummies (3).

**B (eye; no reaction behaviour exists in this set).** Per person, an affine map from key (column, row) to gaze (x, y), least squares on Train trials (median valid gaze during `PhaseInSequence = 2` vs the target key). Valid gaze sample = both-eye mean of eyes with `ET*EyeValid = 1` and gaze > -0.05. On Test, invert the map to key units. Features: (1) distance, in key units, from the median gaze during the trial's flashing phase to the selected key; (2) flag (nearest key to that gaze = selected key); (3) gaze spread (mean of x and y inter-quartile ranges, key units) during the last 2 s of flashing; (4) distance from median gaze in [t_fb, t_fb + 0.8 s] to the selected key; (5) gaze shift between [t_fb − 0.5, t_fb] and [t_fb, t_fb + 0.8]; (6) pupil change, mean valid pupil [t_fb + 0.2, t_fb + 0.8] minus [t_fb − 0.5, t_fb]; (7) invalid-sample fraction in [t_fb, t_fb + 0.8] (blink proxy); (8) invalid fraction during flashing. Missing values become 0 after z-scoring.

**EEG block (C).** Continuous zero-phase Butterworth band-pass 1–10 Hz (order 4) per file. Window [t_fb, t_fb + 0.8 s]. Channels Fz, Cz, C3, C4, CP3, CP4, Pz. `fidetype.ghost.detectors.p300.bin_features` with 8 bins (100 ms): 56 features.

**N1 artefact-only.** Study H has no Fp or EOG channels. Proxy: T7, T8 bin features (same filter, window, 8 bins) plus log band power 20–45 Hz of F3, F4, T7, T8 in the same window (EMG proxy). Limit: T7/T8 can hold some neural signal.

**N3 pre-event.** Same channels and filter, window [t_fb − 0.8 s, t_fb]. It holds the end of the flashing phase.

**Folds.** The rule set before counting errors: within-person CV is primary only if every person has ≥ 8 errors and ≥ 8 correct selections; else pooled leave-one-person-out (LOPO) is primary. The count (section 10) fails the rule, so **LOPO is primary**. Per LOPO fold: of the 15 training people, 3 (seeded draw) form the calibration split and 12 the fit split. If the 3 hold fewer than 5 errors, the draw is repeated with the next seed. Continuous features are z-scored within each person over all of that person's Test selections (label-free), then with fit-split mean and SD.

**Secondary.** The same LOPO predictions evaluated on the `CBGazeNo` rows only (the machine there uses EEG only).

## 5. Stage 2 (primary for targets): OpenNeuro ds006593

Data: `<bci-data>/raw/ds006593/`, 21 people, 1 run, CC0. DSI-24 dry EEG 300 Hz, Tobii Pro Nano 60 Hz. Event = flash (`events.tsv` rows with `trial_type` target / nontarget). Label = target. Inquiry = run of flashes with gaps ≤ 1.0 s.

**Sync (pre-specified check).** Base alignment = recording start (eye time = `lsl_timestamp` minus its first value). Check: cross-correlate the horizontal EOG proxy (F7 − F8, zero-phase low-pass 3 Hz) with mean horizontal gaze (60 Hz grid, gaps linearly interpolated), lags −3 to +3 s in 1/60 s steps, on the whole run and on each half. The person **passes** if the two half-run lags agree within 0.1 s and the whole-run |r| ≥ 0.10. Then the whole-run lag is applied (EEG time = eye time + lag). People who fail are excluded from the primary Stage 2 analysis and listed.

**A (stimulus; the calibration task has no online classifier, and the machine score that knows the target is excluded by design).** Position in the inquiry (dummies for positions 2–10) and flash time / run length.

**B (eye).** Per fold, a gaze offset (median gaze minus symbol position over fit-split target flashes in [0, 0.3] s) is subtracted. Symbol positions from `sourcedata/bcipy_metadata/symbol_positions.json`; distances in cell units (0.11). Features: (1) distance from mean gaze in [0, 0.3] s to the flashed symbol; (2) same in [0.3, 0.8] s; (3) pupil change, mean pupil [0.3, 1.0] s minus [−0.2, 0] s; (4) invalid fraction [0, 0.8] s; (5) mean gaze speed in [0, 0.5] s.

**EEG block (C).** Zero-phase band-pass 0.5–15 Hz (order 4), all 19 channels, window [0, 0.8] s, `bin_features` 16 bins: 304 features.

**N1 artefact-only.** Fp1, Fp2, F7, F8 bin features (same filter, window, bins) plus log 20–45 Hz power of these 4 channels. **N3 pre-event.** All 19 channels, [−0.8, 0] s (it holds the previous flashes' responses).

**Folds.** Within person: 5 outer folds by inquiry index modulo 5. For outer fold k: calibration split = fold (k + 1) mod 5; fit split = the other 3. AUC per person on the pooled out-of-fold predictions.

## 6. Shared method (numpy / scipy only)

- **EEG sub-model.** Shrinkage LDA (`P300Detector.fit_lda`, Ledoit-Wolf). Its score enters the final model. On fit rows, the score is cross-fitted (Stage 1: 4 folds by person; Stage 2: 3 folds by fit fold), so the final model never sees in-sample LDA scores. Calibration and test rows get the score of the LDA fitted on all fit rows. Same for N1, N2, N3.
- **Final model.** L2 logistic regression, class-balanced, `fidetype.ghost.detectors.errp.logistic_fit`, lam = 0.01, fit split only.
- **Calibration (detector rule).** Platt scaling (`errp.platt_fit`) on the calibration split only. tau = base rate of fit + calibration labels. Abstain band: |logit(p) − logit(tau)| below its 20 % quantile on the calibration split (nominal coverage 80 %).
- **Metrics.** AUC (Mann-Whitney, from the Platt-calibrated probability, because test rows from different folds are pooled). ECE (10 equal bins, Platt probabilities). Test abstain rate and balanced accuracy of kept rows (decision p ≥ tau) at the matched nominal 80 % coverage. Secondary: mean log-loss of Platt probabilities.
- **Aggregation.** Stage 1: one pooled value over all LOPO test rows. Stage 2: the value per person, then the mean over people.
- **Intervals.** 10,000 bootstrap draws over people (seed 20261220). Stage 1: pooled LOPO AUC recomputed on each draw of people (paired across models). Stage 2: mean of per-person AUCs. Report 95 % percentile intervals.

## 7. Hypotheses and pass / fail rules (per stage)

- **H1:** ΔAUC = AUC(C) − AUC(B) > 0.
- **PASS (EEG adds information):** the 95 % CI of ΔAUC is above 0, **and** for each null N1, N2, N3 the 95 % CI of AUC(C) − AUC(N) is above 0.
- **NOT SPECIFIC:** ΔAUC CI above 0, but at least one null comparison CI includes 0.
- **FAIL (no detectable EEG gain over eyes + machine):** ΔAUC CI includes 0 or is below 0.
- Secondary (no verdict): AUC(B) − AUC(A), AUC(A+EEG) − AUC(A), ECE of C, abstain rates, Δlog-loss.

## 8. Stage 3 (two or more sessions rule): Eye-BCI P300 4-letter (Zenodo, CC0)

Pre-registered now; runs only when `<bci-data>/raw/ghost-c6.download.log` contains `DONE` and all 31 zips are verified. Same A / B / C / null structure as Stage 2: A = flash position and row / column code; B = Tobii gaze distance to the flashed item, pupil, blinks (`_sync.csv` `Blinks`); C = 62-channel P300 bin features (0.5–15 Hz, 0–0.8 s, 16 bins, decimated to 250 Hz first); N1 = Fp1, Fp2, F7, F8, HEO; folds within session by trial (5-fold). Interval: bootstrap over people, sessions resampled inside each person. **Extra rule:** PASS also needs C > B and C > N1 (point estimates) in at least two sessions of a majority of the people with ≥ 2 sessions. The file parser (event codes, gaze columns) is not written yet. It will be added in a dated amendment that changes parsing only, before Stage 3 is run.

## 9. Not used

bigP3BCI Study C is not used for error labels. In our trace `FakeFeedback` equals `CurrentTarget` at each feedback onset, so the shown feedback may differ from the classifier choice by design. We have not confirmed the feedback rule in Mainsah et al. 2015. Until then, Study C labels are not trusted.

## 10. Exploration done before this freeze (allowed; described here)

1. **Study H states** (file `H_01_SE001_CBGazeNo_Test01`): `PhaseInSequence` 1 → 2 (flashing) → 3; `DisplayResults` = 1 during phase 3 (3.0 s); `SelectedTarget` set 176 samples after the `DisplayResults` edge; `CurrentTarget` is 0 during phase 3. Train `CB` files have no `DisplayResults` edges (no feedback).
2. **Study H label count** (all 372 files; selections and errors only, no EEG or eye features): 1,926 Test selections, 232 errors (12.0 %). The lag of 176 samples holds in every file. Errors per person: 28, 22, 13, 21, 9, 15, 19, 4, 35, 1, 3, 8, 16, 6, 14, 18 (H_01 … H_16); `CBGazeNo` 75 errors. Many people have < 8 errors, so the fold rule in 4 selects LOPO. The rule was written before the count.
3. **ds006593 sync** on sub-S001 and sub-S002 (no labels used): eye run 919.3 s vs EEG 920.3 s (S001); 1,039.2 s vs 1,051.5 s (S002). Cross-correlation lag of F7 − F8 vs gaze x: 0.567 s (S001, r = −0.41, halves 0.567 / 0.567) and 0.567 s (S002, r = −0.10, halves 0.583 / 0.550). So start alignment is off by about 0.57 s, and the lag must be applied. The thresholds of the check in 5 (0.1 s, |r| ≥ 0.10) were set after these two people.
4. No model was fitted. No EEG or eye feature was compared between classes.
