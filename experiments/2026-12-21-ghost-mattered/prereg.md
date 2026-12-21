> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost G2.2.2: "mattered" detector on ds009147, later remembered vs forgotten (pre-registration)

**FROZEN 2026-12-21.** `freeze.json` holds the SHA-256 of this file and the hash references of the dataset file lists. Written before any EEG feature, any ERP, any spectrum and any model of this card was computed. Roadmap items G2.2.2 (this prereg), G2.2.3 (run, `detectors/mattered.py`) and G2.2.4 (conditional gain) in [ghost-science-roadmap.md](../../wiki/questions/ghost-science-roadmap.md). Literature: [subsequent-memory effect](../../wiki/concepts/subsequent-memory-effect.md). Dataset: [ds009147](../../wiki/entities/ds009147-production-effect-memory.md), **CC0**. No weights are committed. Per-trial outputs stay in `<bci-data>/derived/2026-12-21-ghost-mattered/`. Only aggregate numbers go to `results/`.

## 0. Exposure (honest statement)

| Item | What was done before the freeze |
|---|---|
| Download | `<bci-data>/raw/ds009147/`, 361 files, MD5-verified (provenance card C1, 2026-12-20). An earlier agent ran `smoke_load.py` on sub-02: shapes and label counts only (entity page). |
| Read for this card | the directory listing; `participants.tsv` (all columns, incl. `included_in_analysis`); the column names of `events.tsv`; per person, the counts of study words by `condition` × `subsequent_memory` (written to `<bci-data>/derived/2026-12-21-ghost-mattered/prefreeze_label_counts.txt`); the study-word onset gaps (all 38 people: median 3.012 s, minimum 2.998 s, 112 gaps > 10 s = block breaks); the word count per word (360 words, each studied by 24–26 people); the study `response` column (all `n/a`); `channels.tsv` of sub-02 (31 names); the header and 2 rows of `stimuli/word_lists.tsv` (norms: Length, SUBTLWF, LgSUBTLWF, Concreteness_Rating, NSyll, POS; no missing values in 360 rows); README sections on the montage, trial timing and known issues; `PowerLineFrequency` (60) and `EEGReference` ("Fp1 (online reference; not stored as a data channel)") in sub-02 `eeg.json`. |
| Not opened | any `.eeg` sample; `derivatives/analysis-manuscript/` (the paper's behaviour table and ERP mean amplitudes, and its README); `sourcedata/`; `code/`. The paper (submitted) was not read. |
| Not done | no filter, no ERP, no band power, no artefact feature, no statistic of any EEG kind. No remembered-vs-forgotten comparison of any signal. |

Label counts seen (silent study words, all 38 people): 977 remember, 1,654 know, 1,867 forgotten, 62 `n/a` (sub-38). Aloud: 1,579 / 1,607 / 1,315 / 59. Five people have fewer than 10 silent "remember" words: sub-15 (9), sub-27 (8), sub-29 (8), sub-30 (6), sub-32 (7).

## 1. Question

In **new people** (person-level splits), does study-phase EEG predict which **silently read** words the person later **remembers** (vs forgets), **beyond** an artefact-only model (frontal-channel eye proxies, muscle power) and a stimulus/position-only model?

A negative result (FAIL) **counts as done** for G2.2.3.

### 1a. Known confounds (honest statement)

- **No EOG.** Fp1 is the online reference and is not stored. Eye blinks and eye movements are in every channel (through the reference). We re-reference (§2), and use Fp2, a recovered Fp1 proxy, F7 and F8 as eye proxies. These proxies also hold frontal brain activity, so the artefact model can remove some real signal (this makes the test conservative for EEG).
- **Speech muscle.** In the aloud condition the person speaks inside the 2-s word window. Speech EMG and jaw / tongue movement artefacts reach many channels. The aloud condition is also better remembered (production effect), so condition alone predicts the label. **Decision: the primary analysis uses silent words only.** Within silent words, there is no overt speech and the condition is constant, so neither the EMG of speech nor the production effect can create a gain. Aloud words are used only in secondary S2, where the metric is computed within each condition.
- **Cost of the decision:** silent words have the fewest "remember" labels (977). Five people drop out of the per-person AUC (§6). We accept the lower power for a cleaner primary.
- **Volume conduction.** Eye and muscle power spread to all channels, mostly in delta (eyes) and beta / gamma (EMG). A positive EEG gain is **not proof** of a brain source. The strict set (§3c) reduces this risk.
- **Word and position effects.** Some words are easier to remember. Serial position (primacy) changes memory and EEG state together (Li et al. 2024 needed re-sampling for it). Both are in the behaviour/stimulus baseline B (§3d).
- **No behaviour at study.** The study phase has no response (all `n/a`) and a fixed 2,000-ms word duration. So there is **no dwell time and no reaction time** per trial. The only per-trial non-EEG data at study are position, block, condition and the word itself.

## 2. Data and epochs

| Item | Rule |
|---|---|
| People | all 38 (`sub-01` … `sub-38`). The paper's exclusions are **not** applied in the primary (they depend on test-phase cell counts). |
| Rows (primary) | study words with `condition == "silent"` and `subsequent_memory` in {`remember`, `forgotten`}. Label y = 1 for `remember`, 0 for `forgotten`. `know` and `n/a` rows are not fitted or scored in the primary. |
| Study order | per person, study rows sorted by `onset`. Order index k = 0 … 239. block = k // 60 + 1, trial = k mod 60 + 1. (This also gives block numbers for sub-35.) |
| Onset sample | `round(onset × fs)`. Gate G-E (§8): it equals the `sample` column for every study row. |
| Extraction window | [−1.0, +2.5) s around word onset (1,750 samples at 500 Hz). It starts at the end of the previous word (blank 500 ms + fixation 500 ms before onset) and ends in the blank after this word. All filters run on this window alone (the same code runs online). |
| Re-reference | all 31 stored channels → subtract m = mean(TP9, TP10) (linked-mastoid-like). TP9 and TP10 are then dropped. Fp1 proxy = −m (= Fp1 − m, because Fp1 is the zero reference). 30 channels remain: 28 stored + Fp2 + Fp1proxy. |
| Units | µV as stored. Each channel minus its mean over the extraction window. |
| ERP path | Butterworth low-pass 20 Hz, order 4, zero phase (`scipy.signal.sosfiltfilt`) on the extraction window; subtract the mean of [−0.2, 0) s; crop. |
| Spectral path | re-referenced, mean-removed signal, no other filter. |
| Rejection (primary) | none for amplitude. An epoch with a non-finite value, or one that does not fit in the recording, is dropped; the count is reported. |

## 3. Features (per epoch)

ERP windows (s from onset): W1 0.3–0.5, W2 0.5–0.8, W3 0.8–1.1, W4 1.1–1.5, W5 1.5–1.9. Feature = mean of the ERP-path signal in the window.

Band power: `scipy.signal.welch` on [0.3, 1.5) s (600 samples), fs 500, Hann, nperseg 250, noverlap 125, `detrend="linear"`. Band power = sum of PSD bins with lo ≤ f < hi times the bin width. Feature = `ln(power + 1e-12)`. Bands: theta 4–8, alpha 8–13, beta 13–30 Hz. (Windows and bands come from the literature page: Dm 400–800 ms and later frontal effects; alpha/beta decreases 0.5–1.5 s; Li et al. 2024 power window 250–1350 ms. They were not chosen from this data.)

### 3a. Artefact features A (18, artefact-only model)

| # | Feature | Rule |
|---|---|---|
| 1 | blink count | VEOG = mean(Fp1proxy, Fp2). Band-pass 0.5–8 Hz, Butterworth order 2, zero phase on the extraction window. On [−0.2, 2.0) s: `scipy.signal.find_peaks` with height ≥ 40 µV above the window median, prominence ≥ 40 µV, distance 150 samples (0.3 s). Feature = ln(1 + count). |
| 2 | VEOG range | ln(peak-to-peak of the filtered VEOG on [−0.2, 2.0) s + 1e-6) |
| 3 | HEOG range | HEOG = F8 − F7, same filter and window. ln(peak-to-peak + 1e-6) |
| 4 | HEOG slope | ln(max \|first difference\| × 500 + 1e-6) of the filtered HEOG |
| 5–9 | VEOG ERP | mean of VEOG (ERP path) in W1 … W5 |
| 10 | VEOG delta | ln Welch power of VEOG, 1–4 Hz, on [0.3, 1.5) s (same Welch settings) |
| 11–18 | EMG power | ln Welch power 30–55 Hz (below the 60 Hz mains line) on [0.0, 2.0) s, nperseg 250, noverlap 125, of Fp1proxy, Fp2, F7, F8, FT9, FT10, T7, T8 |

### 3b. EEG block E (primary, 224)

Channels (28): all re-referenced channels except Fp2 and Fp1proxy: Fz, F3, F7, FT9, FC5, FC1, C3, T7, CP5, CP1, Pz, P3, P7, O1, Oz, O2, P4, P8, CP6, CP2, Cz, C4, T8, FT10, FC6, FC2, F4, F8. Per channel: 5 ERP window means + theta, alpha, beta power = 8 features. 28 × 8 = 224.

### 3c. EEG block E_strict (176)

The 22 channels of E without F7, F8, FT9, FT10, T7, T8 (forehead-side and temporal muscle sites). 22 × 8 = 176. Used for the "strict" label only.

### 3d. Behaviour / stimulus block B (8)

| # | Feature | Rule |
|---|---|---|
| 1 | block | 1 … 4 (§2) |
| 2 | trial | 1 … 60 |
| 3 | primacy | 1 if trial ≤ 3, else 0 |
| 4–7 | word norms | Length, LgSUBTLWF, Concreteness_Rating, NSyll from `stimuli/word_lists.tsv` (joined on `stimulus_list` + `list_index`) |
| 8 | word memorability | logit of (n_R + 1) / (n_R + n_F + 2), where n_R and n_F count `remember` and `forgotten` labels of that word over the **fit-split people only**, both conditions. Recomputed per fold and per null rep. A word with no fit-split label gets 0. |

There is no reaction time or dwell time at study (§1a). B is a **stimulus and position** baseline, not a behaviour baseline in the C8 sense.

### 3e. Normalisation

| Variant | Rule |
|---|---|
| **Primary: per-person baseline** | each feature of A, E, E_strict and B #1–7 is first z-scored with the mean and SD over **all 120 silent study epochs of that person** (labels not used; `know` and `n/a` rows included). Then all features are z-scored with the fit-split mean and SD. Why: absolute EEG amplitudes and powers differ a lot between people, and Dm is a within-person contrast. The per-person centre is a constant shift inside one person, so it cannot raise that person's AUC through the label mix; it uses only unlabelled data that an online detector can collect in its first minutes. B #8 is not per-person normalised. |
| Secondary S3: fit-split only | no per-person step (as C5 primary). Reported only. |

## 4. Models

| Item | Rule |
|---|---|
| Classifier | L2 logistic regression, λ = 0.1 on the mean loss, intercept not penalised, class-balanced weights, L-BFGS: `fidetype.ghost.detectors.errp.logistic_fit`. numpy + scipy only. No tuning of λ. |
| Models | B; A; E; A+B; A+E; **A+B+E (primary)**; A+B+E_strict. Same λ, splits and steps. |
| Calibration | Platt scaling (`errp.platt_fit`, λ 1e-3) on the classifier score of the **calibration split only**. |
| Threshold | τ = base rate of y over fit + calibration rows of the fold. |
| Abstain band | δ = 20th percentile of \|logit(p) − logit(τ)\| over the calibration rows. Abstain when \|logit(p) − logit(τ)\| < δ. |

## 5. Splits (person level)

| Item | Rule |
|---|---|
| Test folds | person numbers 1–38 permuted with `numpy.random.default_rng(0)`, then `numpy.array_split` into 8 folds (sizes 5, 5, 5, 5, 5, 5, 4, 4). Each person is tested once. |
| Calibration | for fold k: the other people permuted with `default_rng(100 + k)`; the first 7 are the calibration split; the rest (26 or 27) are the fit split. |
| Leakage rule | no row of a test person is used to fit, standardise (fit-split step), compute word memorability, calibrate or set δ. Only the per-person baseline (§3e) uses the test person's own unlabelled epochs. |

## 6. Metrics

| Metric | Rule |
|---|---|
| **AUC (primary)** | per-person AUC on that person's test rows; mean over the **33 eligible people** (≥ 10 rows per class in the primary rows; excluded: sub-15, sub-27, sub-29, sub-30, sub-32). |
| Pooled AUC | over all test rows of all 38 people (reported). |
| ECE | 10 equal-width bins on p, pooled over all test rows of all 38 people. |
| Reliability | per bin: count, mean p, observed fraction of y = 1 (reported table). |
| Brier, abstain | pooled Brier; abstain rate; balanced accuracy at τ on kept rows and on all rows. |
| **EEG gain Δ** | Δ = mean over eligible people of [AUC_{A+B+E}(s) − AUC_{A+B}(s)]. Also Δ_strict (A+B+E_strict), Δ_A = A+E vs A, and Δ_B = A+B vs B (reported). |
| 95 % CI | bootstrap over **eligible people**, paired (one resample for both models), 10,000 reps, `default_rng(0)`, percentile. Same for each model's mean AUC. |

## 7. Nulls

### 7a. Shuffled-label null (validity gate and E p-value)

- For each fit and calibration person, permute that person's y over that person's primary rows (`default_rng(seed)`, people in fold order). The person's base rate is kept. Test labels stay true. Word memorability is recomputed from the shuffled labels.
- 99 reps, seeds 1–99. Each runs the full §4–§6 pipeline for all models.
- Outputs: null mean AUC per model (mean, 2.5 / 97.5 %); null Δ.
- p_E = (1 + #{null mean AUC_E ≥ observed}) / 100. Same for A+B+E.

### 7b. Conditional EEG-gain test (C5c style, secondary "conditional" label)

As [C5c](../2026-12-21-ghost-workload-conditional/prereg.md) §3, with A+B in the place of A:

| Step | Rule |
|---|---|
| 1. Score | fit the A+B model of fold k (fit rows; Platt on calibration rows); s_k = its p on every row of fold k. |
| 2. Strata | per role (fit, calibration, test) of fold k: sort rows by s_k (stable argsort, rows in cache order), `numpy.array_split` into B = 10 bins. |
| 3. Residualise | OLS with intercept of each E column (after §3e) on the A+B columns, fit rows of fold k only (`numpy.linalg.lstsq(rcond=None)`). R = E − Ê. |
| 4. Permute | inside each (role, bin), permute rows of R; E_null = Ê + R_null. |
| 5. Refit and score | A+B+E_null through §4–§6; Δ_null = mean over eligible people of [AUC_{A+B+E_null} − AUC_{A+B}]. |
| Reps, seeds | 999, seeds 1–999, one `default_rng(seed)` per rep, used in the order fold 0 … 7, role fit, calibration, test, bin 0 … 9. |
| p | p_CP = (1 + #{Δ_null ≥ Δ_obs}) / 1000. |
| CP gates | CG1: mean Δ_null in [−0.03, +0.02]. CG2: per role, pooled over folds, ≥ 40 % of rows lie in bins with a y = 1 fraction in [0.15, 0.85]. If a CP gate fails, the conditional label is **INVALID** (the primary verdict is not affected). |

## 8. PASS / FAIL rules

| Check | Rule |
|---|---|
| G-E. Event gate | `round(onset × fs)` equals `sample` for every study row, and every primary epoch fits in its recording (or the drop count is ≤ 1 % of primary rows). If not: **INVALID**. |
| G. Validity gate | mean over the 99 reps of the null mean AUC of A+B+E is in [0.45, 0.55]. If not: **INVALID** (pipeline leak). |
| **M PASS** ("EEG predicts later memory beyond artefacts and stimulus/position") | G-E and G hold, **and** the 95 % CI lower bound of Δ > 0, **and** Δ ≥ **0.02** AUC, **and** p_E ≤ 0.05. |
| M PASS (strict) | M PASS, and Δ_strict CI lower > 0 and Δ_strict ≥ 0.02. Label only. |
| M PASS (conditional) | M PASS, CP gates hold, p_CP ≤ 0.05, and Δ_obs − mean(Δ_null) ≥ 0.02. Label only (G2.2.4). |
| **M FAIL** | G-E and G hold and any M PASS rule fails. Reported as "study-phase EEG does not add measurably to the artefact and stimulus/position model on ds009147 (silent words) with this method". A valid end state. |
| Detector usable (separate flag) | for the shipped model A+E: mean AUC 95 % CI lower bound > 0.5 **and** ECE ≤ 0.10. Reported with Δ_A. It does not change the verdict. |

All rules use the primary variant (silent words, per-person baseline, 33 eligible people for AUC). Secondaries never change a verdict.

## 9. Secondary analyses (reported only)

| Name | Rule |
|---|---|
| S1 know | (a) label y = 1 for `remember` or `know`, 0 for `forgotten` (silent); full pipeline; Δ and AUCs (eligibility ≥ 10 per class). (b) Primary A+B+E scores on the silent `know` rows of test people: per-person AUC of know vs forgotten and of remember vs know (people with ≥ 10 rows in each class). |
| S2 aloud + all words | (a) rows = all R / F study words, both conditions; B gets a condition indicator (aloud = 1); A unchanged (its EMG features see speech). Metric = condition-stratified per-person AUC: mean of the within-aloud and within-silent AUC, for people with ≥ 10 per class in both conditions. Also the within-aloud AUC (labelled "speech EMG present") and the unstratified per-person AUC (shows the production-effect leak). Per-person baseline over all 240 study epochs. (b) Δ in each. |
| S3 fit-split normalisation | §3e secondary, models A+B, A+E, A+B+E. |
| S4 literature ROI model | E_roi (6 features): ERP mean of CP1, CP2, P3, Pz, P4 in W2 and W3; ERP mean of Fz, F3, F4, FC1, FC2 in W3 and W4; mean alpha ln power of P3, Pz, P4, O1, Oz, O2; mean theta ln power of Fz, F3, F4, FC1, FC2. Δ_roi = A+B+E_roi vs A+B. |
| S5 amplitude rejection | drop epochs with max \|x\| > 150 µV (ERP path, [−0.2, 2.0) s) on any E_strict channel; rerun the primary; report the drop count per class. |
| S6 conditional test | §7b. |
| S7 within-person | per person, stratified 5-fold CV over that person's primary rows (`default_rng(1000 + person number)`), models A, E, A+E, fit-split z-score inside the fold, no Platt; mean AUC over eligible people. For comparison with Noh 2014 and Li 2024 (both within-person). |
| S8 paper sample | primary metrics on the 28 people with `included_in_analysis == yes`. |
| Diagnostics | per-model mean AUC and CI; per-person AUC table; the top 10 standardised weights of A+B+E (names only, no claim of source). |

## 10. What ships

`src/fidetype/ghost/detectors/mattered.py`, state `"mattered"`, sources `("eeg",)`, marker-locked epoch at word (item) onset, extraction window (−1.0, 2.5) s. It implements model **A+E** (§3a + §3b), because B needs word norms and other people's labels, which a live EEG epoch does not carry. Default `needs_baseline=True` (per-person baseline from unlabelled epochs, as `workload` and `emg_confirm`); it refuses to predict until the baseline is set; the flag is part of `calibration_id`. Platt + abstain band as §4. It ships on PASS or FAIL. Its docstring states the verdict, Δ, Δ_A and the usable flag in plain words. On FAIL it says that the signal does not add measurably to artefacts and word/position effects. On a usable-flag fail it says that p is not calibrated well enough to act on. Synthetic unit tests only; no weights.

## 11. Limits (stated before the run)

- One dataset, one task (word reading, recognition with remember / know), 31 channels, no EOG, 500 Hz. Silent words only in the primary.
- Cross-person training. Published single-trial results are within-person (AUC about 0.60, Li et al. 2024). We expect a lower AUC.
- The label comes from a test later in the same session (after all 240 study words). Test-phase factors (study-test lag, test position, response criterion) add label noise that no study-phase signal can predict. The remember / know criterion differs a lot between people (sub-27: 18 remember / 140 know).
- Multiplicity: many models and secondaries. Only §8 decides.

## 12. Not changed after results

Rows, labels, windows, channels, reference, filters, features, normalisation, λ, splits, seeds, calibration, abstain rule, metrics, eligibility, nulls, gates and the PASS / FAIL rules are fixed here. Any change needs a dated amendment before a re-run, and the first-run numbers stay in the results. `run.py` is written after the freeze. It checks the SHA-256 of this file against `freeze.json`, checks the SHA-256 of `<bci-data>/raw/ds009147.manifest.tsv` and of `<bci-data>/derived/ghost-datasets/ds009147.sha256` against `freeze.json`, checks the SHA-256 of every `events.tsv`, `.vhdr`, `.vmrk`, `.eeg` it reads against the latter list, stops on any mismatch, and writes all hashes and its own SHA-256 into `results/summary.json`.
