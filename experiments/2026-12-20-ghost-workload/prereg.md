> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P21-10 (card C5): workload detector on STEW (pre-registration)

**FROZEN 2026-12-20.** `freeze.json` holds the SHA-256 of this file. Written before any workload analysis and before any code for this card. Card C5 in [ghost-layer-work-split.md](../../wiki/questions/ghost-layer-work-split.md). Dataset: [STEW](../../wiki/entities/stew-dataset.md), Creative Commons Attribution (version not yet confirmed). Until the licence version is confirmed, every number from this experiment is labelled **"internal benchmark"**. No weights are committed. Data and per-window outputs stay in `<bci-data>/derived/ghost-workload/`.

## 0. Exposure (honest statement)

| Item | What was done before the freeze |
|---|---|
| Raw zip | `<bci-data>/raw/stew/STEW Dataset.zip`, SHA-256 `539aeb2c307b267548278638b2fcba16b205ce107775b7dd5b88f639367bee1d` (checked 2026-12-20). |
| Extract | unzipped to `<bci-data>/derived/ghost-workload/extract/STEW Dataset/`. 97 files: `ratings.txt` + `subNN_hi.txt` and `subNN_lo.txt` for 48 subjects. |
| Shape check | every one of the 96 signal files has 19,200 rows × 14 columns (150 s at 128 Hz). The first row of `sub01_hi.txt` was printed: values near 4,000 (Emotiv DC offset). `ratings.txt` has 45 rows of 3 comma-separated numbers; its first 3 rows were printed. |
| Not done | no band power, no artefact feature, no statistic of any kind was computed. No hi-vs-lo comparison was looked at. |

## 1. Question

Does EEG band power **add** to an artefact-only model (blink, EOG and forehead/temple EMG features) when a model tells "hi workload" (SIMKAP multitask) from "lo workload" (rest) in new people?

A negative result (EEG adds nothing measurable) **counts as done** for card C5.

### 1a. Known confound (honest statement)

- The Emotiv EPOC has no EOG channels. AF3, AF4, F7 and F8 sit on the forehead. They record blinks, eye movements and frontalis EMG with large amplitude. T7 and T8 record temporalis (jaw) EMG.
- SIMKAP is a visual task with eye movements. Rest is not. So the two conditions differ in eye and muscle activity, not only in brain state. An EEG model on these channels can reach a high AUC from artefacts alone.
- "hi" and "lo" are two separate recordings per person. Any change between them (time on the headset, electrode drying, posture) is also a class difference. No method here can remove this confound. The artefact-only control only measures the part we can model.
- Volume conduction puts eye and muscle power into the band power of all channels, mostly delta (eyes) and beta (EMG). So a positive EEG gain is **not proof** of a brain source. The strict set (§3c) reduces this risk but does not remove it.

## 2. Data and epochs

| Item | Rule |
|---|---|
| Subjects | all 48 (`sub01`–`sub48`). Labels from the file name only: `_hi` = 1, `_lo` = 0. `ratings.txt` is **not** used. |
| Channel order | AF3, F7, F3, FC5, T7, P7, O1, O2, P8, T8, FC6, F4, F8, AF4 (STEW documentation; [entity page](../../wiki/entities/stew-dataset.md)). |
| Units | as stored (µV with DC offset). |
| Windows | 4.0 s (512 samples), no overlap. Window *k* = 0 … 36 starts at sample 256 + 512 *k*. The first 2 s are dropped. 37 windows per recording, 74 per subject, 3,552 in all. |
| Per-window preprocessing | subtract the channel mean, then linear detrend per channel. All filters run on the window alone (same code runs online). |
| Rejection | none for amplitude. A window with any non-finite value is dropped; the count is reported. |

## 3. Features (per window)

Welch PSD: `scipy.signal.welch`, fs 128, Hann, nperseg 256, noverlap 128, `detrend="linear"`. Band power = sum of PSD bins with lo ≤ f < hi, times the bin width. Every power feature is `ln(power + 1e-12)`.

Bands: delta 1–4 Hz, theta 4–8 Hz, alpha 8–13 Hz, beta 13–30 Hz, high 30–45 Hz. (45 Hz stays below the 50 Hz mains line and near the Emotiv internal low-pass.)

### 3a. Artefact features (14, artefact-only model "A")

| # | Feature | Rule |
|---|---|---|
| 1 | blink count | VEOG = mean(AF3, AF4). Band-pass 0.5–8 Hz, Butterworth order 2, zero phase (`sosfiltfilt`). Peaks by `scipy.signal.find_peaks` with height and prominence = median + 4 × 1.4826 × MAD of the filtered window, distance 38 samples (0.3 s). Feature = ln(1 + count). |
| 2 | VEOG range | ln(peak-to-peak of the filtered VEOG + 1e-6) |
| 3 | HEOG range | HEOG = F8 − F7, same filter. ln(peak-to-peak + 1e-6) |
| 4 | HEOG slope | ln(max \|first difference\| × 128 + 1e-6) of the filtered HEOG (saccade speed proxy) |
| 5–8 | low-frequency power | delta power of AF3, AF4, F7, F8 |
| 9–14 | high-frequency (EMG) power | high-band power of AF3, AF4, F7, F8, T7, T8 |

### 3b. EEG band power (primary set, 56)

Delta, theta, alpha and beta power of all 14 channels. Model "A+E" = 14 artefact features + 56 band-power features = 70 features. (The 4 frontal delta features appear twice. L2 handles the collinearity. Model A is nested in A+E.)

### 3c. EEG band power (strict set, 24, reported and used for the "strict" label only)

Theta, alpha and beta power of the 8 channels away from forehead and temples: F3, FC5, P7, O1, O2, P8, FC6, F4. Model "A+E_strict" = 14 + 24 = 38 features.

### 3d. Normalisation

| Step | Rule |
|---|---|
| Primary ("fit-split") | each feature is z-scored with the mean and SD of the **fit split only**. No window of a calibration or test subject is used to set the normalisation. The PASS/FAIL rules (§8) and the detector-usable flag apply to this variant. |
| Secondary ("per-subject", transductive, reported only) | each feature is first z-scored with the mean and SD over all 74 windows of that subject (both conditions, labels not used), then standardised with the fit-split mean and SD. This uses the test subject's own unlabelled windows, so it is **transductive**. It does not change any verdict. |
| Caveat on the secondary | each subject has exactly 37 hi and 37 lo windows, so per-subject centring puts zero between the two classes. This can make AUC and calibration look better than they will be online. |

## 4. Models

| Item | Rule |
|---|---|
| Classifier | L2 logistic regression, λ = 0.1 on the mean loss, intercept not penalised, class-balanced weights, L-BFGS (`fidetype.ghost.detectors.errp.logistic_fit` or an equal numpy/scipy copy). numpy + scipy only. |
| Models | A (artefact-only, §3a); A+E (primary, §3b); A+E_strict (§3c). Same λ, same splits, same steps. |
| Detector shipped | `src/fidetype/ghost/detectors/workload.py`, state `"workload"`, sources `("eeg",)`, window (0.0, 4.0) s, sliding (marker None). It implements model A+E. Its default normalisation is the fit-split mean and SD (§3d primary). It also has an optional per-user baseline path (like `emg_confirm` `needs_baseline=True`): a detector fitted that way refuses to predict until its baseline is set. The flag is part of its `calibration_id`. It ships whatever the verdict; if the verdict is FAIL, its docstring says that its signal is mostly artefact. |

## 5. Splits (leave subjects out, person level)

| Item | Rule |
|---|---|
| Test folds | subject IDs 1–48 permuted with `numpy.random.default_rng(0)`, cut into 8 folds of 6. Each subject is tested exactly once. |
| Calibration | for test fold *k*: the other 42 subjects permuted with `default_rng(100 + k)`; the first 8 are the calibration split, the other 34 are the fit split. |
| Fit | the classifier and the standardisation see the fit split only. |
| Platt | Platt scaling (`errp.platt_fit`, λ 1e-3) on the classifier score of the **calibration split only**. |
| Threshold | τ = 0.5 (the classes are balanced by design). |
| Abstain band | δ = 20th percentile of \|logit(p)\| over the calibration split. Abstain when \|logit(p)\| < δ. Target abstain rate about 20 %. |

In the primary variant, no window of a test subject is used to fit, standardise, calibrate or set δ. Only the transductive secondary variant (§3d) uses the test subject's own windows, without labels.

## 6. Metrics and the EEG-gain statistic

| Metric | Rule |
|---|---|
| AUC (primary) | per-subject AUC on that subject's 74 test windows; mean over the 48 subjects. |
| Pooled AUC | over all test windows (reported). |
| ECE | 10 equal-width bins on p, pooled over all test windows. |
| Abstain | abstain rate over test windows; balanced accuracy at τ on kept windows; balanced accuracy on all windows. |
| Brier | pooled (reported). |
| **EEG gain Δ** | Δ = mean over subjects of [AUC_{A+E}(s) − AUC_A(s)]. Same for Δ_strict with A+E_strict. |
| 95 % CI | bootstrap over **subjects** (paired: one resample used for both models), 10,000 reps, `default_rng(0)`, percentile interval. Same for each model's mean AUC. |

The unit of resampling is the subject. Windows in one recording are strongly correlated, so a window-level bootstrap would give a too-narrow CI.

## 7. Shuffled-label null

| Item | Rule |
|---|---|
| Shuffle | labels belong to recordings, so the shuffle is at recording level: for each fit and calibration subject, swap the hi/lo labels of both recordings with probability 0.5. Test labels stay true. |
| Reps | 99 permutations, seeds 1–99 (`default_rng(seed)`), each run through the full §5 pipeline for A, A+E and A+E_strict. |
| Outputs | null mean AUC of each model (mean and 2.5 / 97.5 percentiles over reps); null Δ and Δ_strict. |
| Permutation p | p = (1 + #{Δ_null ≥ Δ_obs}) / 100. Same for Δ_strict. |

## 8. PASS / FAIL rules

| Check | Rule |
|---|---|
| G. Validity gate | the mean over the 99 reps of the null mean AUC of A+E is in [0.45, 0.55]. If not, the run is **INVALID** (pipeline leak). It is reported as INVALID, and a fix needs a dated amendment before a re-run. |
| **C5 PASS** ("EEG adds to artefacts") | G holds, **and** the 95 % CI lower bound of Δ > 0, **and** permutation p ≤ 0.05, **and** Δ ≥ 0.02 AUC. |
| C5 PASS (strict) | C5 PASS, and the same three rules hold for Δ_strict. Reported as a label; it does not change the verdict. |
| **C5 FAIL** | G holds and any PASS rule fails. Reported as "EEG band power does not add measurably to the artefact-only model on STEW with this method". This is a valid end state of the card. |
| Detector usable (separate flag) | A+E mean AUC 95 % CI lower bound > 0.5 and ECE ≤ 0.10. Reported; it does not change the C5 verdict. |

All rules in this table use the primary (fit-split) variant. The per-subject (transductive) variant (§3d) and the pooled AUC are reported with the same numbers but do not change any verdict.

## 9. Not changed after results

Windows, channels, bands, features, normalisation, λ, splits, seeds, Platt, abstain rule, metrics, null and the PASS/FAIL rules are fixed here. Any change needs a dated amendment before a re-run, and the first-run numbers stay in the results. `run.py` is written after the freeze. It checks the SHA-256 of this file against `freeze.json` and the zip SHA-256 above, stops on a mismatch, and writes both hashes and its own SHA-256 into `results/summary.json`.
