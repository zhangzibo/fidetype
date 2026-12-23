> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F5.4.2: pooled cross-person ErrP detector, leave-one-person-out (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `label_counts.py` and its output, of the parent prereg, the parent `label_counts.py` and `run.py`, of the parent `summary.json` (seen) and of `src/fidetype/ghost/detectors/errp.py`. This file was written before any EEG sample of the Kueper set was read, before any cross-person detector was fitted and before any cross-person score was computed. Roadmap tasks: [F5.4.2 (this prereg), F5.4.3 (the run)](../../wiki/questions/firewall-science-roadmap.md#f54-pooled-cross-person-detector). Parent recipe: [G1.1.10](../2026-12-21-ghost-iwane-fresh/prereg.md) ([results](../../wiki/questions/ghost-iwane-fresh-results.md)). Datasets (both **CC BY 4.0**, commercial use allowed with attribution): [Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), Zenodo 6415455; [Kueper 2024 orthosis](../../wiki/entities/kueper-2024-orthosis-errp.md), Zenodo 8345429. No weights are saved. Derived outputs go only to `<bci-data>/derived/2026-12-23-firewall-pooled-errp/`.

## 0. Motivation and exposure (dated statement, 2026-12-23)

| Item | Statement |
|---|---|
| Why this card exists | The [firewall](../../wiki/questions/firewall-science-roadmap.md) needs an ErrP veto that works for a new person on day one, with no labelled session of that person. Our only measured ErrP detector is within-person (S1 → S2 AUC 0.898). [Al Kork et al. 2026](../../wiki/sources/al-kork-2026-observer-errp-unseen-people.md) report unseen-person AUC per display; we do not have their per-trial scores or their main text. This card measures a pooled detector on licence-clean data with our own recipe. |
| Earlier verdicts | G1.1.10 / G1.1.11 and the F5.2.1 prereg stand. This card changes none of their numbers or rules. |
| Already seen: Iwane (G1.1.9 – G1.1.11, 2026-12-21) | Format, channel layout, trigger coding, label counts, a1 channel spread. Within-person results of the recipe: mean per-person AUC on all trials S2 0.898 [0.888, 0.907], S3 0.920 [0.911, 0.929]; nulls on S2: N1 0.522, N2 0.638, N3 0.500; the per-map calibration table on R (M0 on S2: ECE 0.031, HCE 0.056). EOG channel assignment per person; data-check flag for a4 (ρ 0.36). Parent `summary.json` hash in `freeze.json`. |
| Not seen: Iwane | No cross-person model was ever fitted. **No S1 trial of any person was ever scored** by any of our models (S1 was used only to fit and calibrate). No per-person S1 AUC exists. |
| Already seen: Al Kork | Unseen-person AUC: orthosis 0.934 [0.888, 0.973]; graded cursor (Iwane) 0.73 / 0.82 / 0.88 for 20° / 40° / 60° with a decoder trained on the same size (Table S8, p11_errmag.csv). Orthosis without the sensorimotor strip 0.97 / 0.93 (Table S3). |
| Already seen: Kueper (F5.4.1, 2026-12-23) | Zenodo metadata; `Metadata.zip` (8 per-person notes, `short_description.txt`); `readme EEG.txt`; the dataset paper (partly); the `.vhdr` headers (67 channel names, 500 Hz, resolution 0.0407 µV, DC to 131 Hz); the `.vmrk` markers through `label_counts.py` (counts and the ball-squeeze delay after each error marker). |
| Not seen: Kueper | No EEG, EOG-proxy or accelerometer sample. No ERP average. No score. |
| Choices made with that knowledge | The Kueper window end (0.50 s, §3b) was chosen from the squeeze delays (behaviour data), before any EEG sample was read. The Iwane recipe (channels, reference, window 0.70 s) was fixed on 2026-12-21 and is not changed. |

## 1. Questions

- **Q1 (primary, Iwane).** A detector fitted on 15 other people, with no data of the test person, scores the test person's S2. What is the mean per-person AUC, and how far is it below the within-person 0.898?
- **Q2 (second display, Kueper).** The same recipe, leave-one-person-out inside the 8 Kueper people (felt orthosis error). Does it reach a usable AUC? Is it consistent with Al Kork's 0.934?
- **Q3 (calibration on new people).** Is a Platt map fitted on other people calibrated for the test person (ECE, HCE)?
- **Q4 (cross-display, reported only).** Does a detector fitted on one display work on the other display?

A negative result is a complete result.

## 2. Data

### 2a. Iwane (16 people)

Everything as the parent prereg §2a: people, sessions S1 / S2 by real date, runs, trials, label (rotation ≠ 0), marker (bit-2 rise), units (stored values, amendment A1), channel names, epoch drop rule. S3 is not used.

| Split per person | Rule | Counts (all 16, from `label_counts.py`) |
|---|---|---|
| fit | S1 runs 1–8 | 5,120 trials (1,571 errors) |
| cal | S1 runs 9–10 | 1,280 (409) |
| S1 test | all S1 trials (fit + cal) | 6,400 (1,980) |
| S2 test | all S2 trials | 6,400 (1,915) |

Per person: 400 S1 trials (100–147 errors), 400 S2 trials (110–140 errors). S1 errors by size per person: 20°: 28–62, 40°: 29–51, 60°: 34–55.

### 2b. Kueper (8 people)

| Item | Rule |
|---|---|
| People | all 8: AA56D, AC17D, AJ05D, AQ59D, AW59D, AY63D, BS34D, BY74D. No person is excluded for performance. |
| Sets | the 10 `*_multi_set<N>` recordings directly in `<person>/data/`. Not used: `baseline_without_error/` (no errors), `additional sets/` (AQ59D set12, AY63D set11, BS34D set9: extra recordings), `imp/`. Set order = numeric N. |
| Trial | one `S 96` (error) or `S 48` (no-error, placed at the mean error position) marker. Label 1 for `S 96`, 0 for `S 48`. |
| Marker | the sample of that marker. |
| Counts | per set 6 errors + 24 correct; per person 300 trials (60 errors); all 2,400 (480). Error rate 20 %. |
| fit / cal | fit = the 8 lowest set numbers, cal = the 2 highest (240 / 60 trials per person). |
| Units | µV (MNE returns V; multiply by 1e6). |
| Other markers | `S 64` / `S 32` movement start, `S 80` ball squeeze, `S 1` EMG sync, `S 16` (undocumented, 4 in the main sets). Not used as trials. |

> **Contradiction:** Al Kork list 311 trials / 62 errors per orthosis person (mean). The main sets give 300 / 60. The 3 extra sets add 90 trials and 18 errors: (2,400 + 90) / 8 = 311.25 and (480 + 18) / 8 = 62.25. So Al Kork probably used the extra sets. We do not; we report the difference.

### 2c. Squeeze timing (behaviour, from `label_counts.py`)

After an error the person squeezes a ball with the **left** hand. Delay from `S 96` to the next `S 80`, 480 errors: 1st / 5th / 10th / 25th / 50th percentile 0.506 / 0.556 / 0.590 / 0.646 / 0.727 s. 4 delays < 0.50 s; 201 < 0.70 s. Per-person median 0.608–0.919 s. `S 80` counts per person 57–63.

## 3. Detector (the G1.1.10 recipe, pooled)

Everything not listed here is the parent §3: `ErrPDetector` with `xdawn-ts`, 2 filters per class, shrinkage 0.01, tangent space, L2 logistic λ = 1.0, class-balanced; linear detrend, Butterworth low-pass 10 Hz order 4 zero-phase per epoch, keep every 8th sample. Each epoch is cut before filtering.

| Item | Iwane | Kueper |
|---|---|---|
| Channels (fixed mapping) | Fz, FC1, FCz, FC2, C1, Cz, C2, CPz = `eeg:1, 3, 4, 5, 8, 9, 10, 14` | FZ, FC1, **FCz**, FC2, C1, CZ, C2, CPZ (FCz see §3a) |
| Reference | left earlobe as recorded (parent §3a) | mean(TP9, TP10) (§3a) |
| Window | (0.0, 0.70) s, 358 samples at 512 Hz | **(0.0, 0.50) s**, 250 samples at 500 Hz (§3b) |
| No-signal window (N3) | (−0.70, 0.0) s | (−0.50, 0.0) s |
| Sampling after decimation | 64 Hz | 62.5 Hz |
| Eye null (N2) | parent §3c (EOG1–3, the per-person N / A / B assignment already logged) | C2 rule: VEOG = mean(FP1, FP2), HEOG = AF8 − AF7, re-referenced as §3a |

### 3a. Kueper reference and FCz (a priori)

The recording reference is FCz, so FCz is not in the file and every channel is "site − FCz". Rule: add FCz as a channel of zeros, then subtract mean(TP9, TP10) from every channel. FCz then holds −mean(TP9, TP10). Reasons: (1) TP9 / TP10 sit next to the ear; this is the nearest match to the Iwane earlobe and to the C2 P9 / P10 reference; (2) it keeps all 8 recipe channels; (3) a common average of 64 sites is the only other option and it adds a different reference shape than Iwane. No other reference is run.

### 3b. Kueper window (a priori, from behaviour only)

A left-hand squeeze follows most errors and no correct trial. Its motor preparation and movement could enter the window and carry the label. The window ends at **0.50 s**: below the 1st percentile of the squeeze delay (0.506 s) and 56 ms below the 5th percentile. This keeps the ErrP negativity near 250 ms and part of the positivity at 300–500 ms (paper, one person). Motor preparation can start before the squeeze, so §6c adds a control. Sensitivity arm **KW70** uses the recipe window (0.0, 0.70) s (reported only).

### 3c. Pooling rules

- Fit = concatenation of the fit epochs of all training people. Cal = concatenation of their cal epochs. No per-person weighting, no per-person centring, no alignment.
- **No data of the test person is used in any step**: not labels, not unlabelled epochs, not covariance statistics, not channel statistics, not EOG assignment fitting (the Iwane N / A / B assignment is a per-person channel label fixed in G1.1.10; it is applied, not fitted, here).
- Calibration map **M0** = `platt_fit` (L2 1e-3) on the cal scores of the training people. **B** = beta (`calibration="beta"`) on the same set, reported only.

## 4. Arms

| Id | Role | Train people | Test | Window |
|---|---|---|---|---|
| **A** | primary (Q1, Q3) | 15 other Iwane people | held-out Iwane person, **S2 all trials** | 0–0.70 s |
| A-S1 | secondary | 15 other Iwane people | held-out Iwane person, S1 all trials | 0–0.70 s |
| **K** | second display (Q2, Q3) | 7 other Kueper people | held-out Kueper person, all 300 trials | 0–0.50 s |
| KW70 | reported | as K | as K | 0–0.70 s |
| W | reference (I5) | the person (parent) | same person, S2 | 0–0.70 s |
| X-IK | reported (Q4) | all 16 Iwane (S1) | each Kueper person | 0–0.50 s |
| X-KI | reported (Q4) | all 8 Kueper | each Iwane person, S1 and S2 | 0–0.50 s |
| XB | reported (Q4) | all 23 other people of both sets | each of the 24 people (Iwane S2, Kueper all) | 0–0.50 s |

**Why Kueper is a within-display arm, and cross-display is reported only.** Al Kork tables are leave-one-person-out inside each display, so arm K is the comparable number. Cross-display transfer is what the firewall finally needs (an agent preview is a new display), but here it is confounded with amplifier, reference, sampling rate, lab, task (interaction vs passive felt error) and window. So X-IK, X-KI and XB get numbers and a reading, not a verdict.

**Cross-display arms.** Kueper runs are resampled to 512 Hz before epoching (`scipy.signal.resample_poly(x, 256, 250)` on the continuous run, per channel; marker sample = round(m · 512 / 500)). Both sets then use 256 samples (0.50 s) and every 8th sample. Train sets: Iwane S1 fit + cal (cal = runs 9–10); Kueper fit + cal (§2b).

## 5. Metrics and bootstrap

| Item | Rule |
|---|---|
| AUC | per person, on that person's test trials; **primary = mean of per-person AUC** (map-free). Per size (A, A-S1): errors of size k vs all correct trials of the person. |
| CI (primary) | **person-level bootstrap**: resample people with replacement, 2,000 reps, `numpy.random.default_rng(0)`, 95 % percentile CI. |
| CI (parent style, reported) | the parent §5 stratified within-person trial bootstrap (2,000, seed 0), so the number sits next to 0.898 [0.888, 0.907]. |
| Gap to within-person | Δ_p = AUC_A,p − AUC_W,p per person; mean Δ with person-level bootstrap CI (same reps). |
| Calibration (M0 on the test trials) | ECE (10 equal-width bins, C2 `ece()` binning), HCE (bins 5–9), \|H\|, Brier, G_0.3, reliability bins; pooled over test people. CI: person-level bootstrap (resample people, pool their trials); same reps. |
| Also reported | B (beta) map metrics; balanced accuracy at τ (τ = error base rate of the training fit + cal labels); per-person AUC table; abstain rate (parent rule on the training cal set). |

## 6. Rules

### 6a. Integrity rules (fail = stop and report a bug, not a verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` matches the hashed files (SHA-256 over working-tree bytes). |
| I1 | Iwane data from the extract whose zip MD5 is `324c99737a6758c6ed996627f22416e0`; Kueper from the extract whose `EEG.zip` MD5 is `d482a403159f0dd74d729676ddcf02f9` and `Metadata.zip` MD5 `082685188c372a6d733e2742c66596f7` (download log `md5 OK`). |
| I2 | Iwane: parent I2 (marker count = `.txt` trial count per run); trial and error counts per person equal §2a. |
| I3 | Kueper: every used set has 6 `S 96` and 24 `S 48`; 10 sets per person; the same 67 channel names in every set; 500 Hz. |
| I4 | In every fold the test person id is absent from the fit and cal sets (asserted; the train person list per fold is logged). |
| I5 | Arm W reproduces the parent S2 detector AUC: mean 0.898 and CI [0.888, 0.907] to 3 decimals (parent recipe and seed on the parent epoch cache). |
| I6 | Kueper re-reference: the FCz channel after §3a equals −mean(TP9, TP10) (max \|Δ\| ≤ 1e-9 µV). |

Data check (not a stop): per Kueper person, on the set-1 recording, the parent channel-order test (Spearman ρ between 1–10 Hz channel-pair correlation after common average and −scalp distance, standard_1005, 64 EEG sites). ρ < 0.5 = flag; the main analysis keeps everyone, and K without flagged people is reported.

### 6b. Nulls (per arm A, A-S1, K)

| Id | Null |
|---|---|
| N1 | labels shuffled within each training person (fit and cal), seed 1; test with true labels; same pipeline |
| N2 | eye null: C2 N2 features (15) from VEOG / HEOG (§3), standardised, the same logistic regression and Platt map, pooled over training people |
| N3 | the same detector pipeline on the pre-marker window |
| N4 (K only) | the 3 accelerometer channels (`x_dir`, `y_dir`, `z_dir`): per channel detrended window, 4 bin means and peak-to-peak (15 features), same logistic regression |

A null CI uses the same person-level bootstrap.

### 6c. Squeeze control (K only)

**KSQ:** arm K scores, with error trials removed where the squeeze delay is < 0.65 s (about the 25th percentile); all correct trials kept. If AUC_KSQ is more than 0.05 below AUC_K (point), the K line is marked **"may carry response preparation"**.

### 6d. Pass rules (fixed here)

| Line | Pass if |
|---|---|
| **A-usable** | arm A mean per-person AUC, person-level 95 % CI lower bound **> 0.70** |
| **A-real** | arm A CI lower bound > the CI upper bound of each of N1, N2, N3 (arm A) |
| **A-calibrated** | M0 on arm A: ECE point ≤ 0.05, HCE point ≤ 0.10 and HCE CI upper bound ≤ 0.15 |
| **K-usable** | arm K CI lower bound > 0.70 |
| **K-real** | arm K CI lower bound > the CI upper bound of each of N1–N4 (arm K) |
| **K-calibrated** | as A-calibrated, on arm K |

Why 0.70: it is the lowest step of the planned quality sweep with a working veto (F5.3.2: 0.92, 0.80, 0.70, 0.57) and the reported plug-and-play level of DelPreto et al. 2018 (about 0.70).

**Card verdict (F5.4.3)** = A-usable, A-real, A-calibrated, and the gap class; then K-usable, K-real, K-calibrated, with the KSQ mark. A detector "works for new people" on a display only if usable **and** real both pass. Calibrated is a separate claim. No correction for the number of lines; each line is fixed here.

**Gap class (arm A vs W):** "close to within-person" if the mean-Δ CI lower bound > −0.05; "clear drop" if the mean-Δ CI upper bound < −0.05; else "unclear".

**Al Kork comparison (reported, not a pass):** "consistent" if the Al Kork value lies inside our person-level CI. Pairs: arm K vs 0.934; arm A-S1 per size vs 0.73 / 0.82 / 0.88 (their decoder is trained on one size, ours on all, so a difference is expected); our within-person W vs nothing (Al Kork within-person for Iwane is per size, 0.758 / 0.853 / 0.898; reported side by side).

Pre-stated reading (an expectation, not a rule):

| Result | Reading |
|---|---|
| A usable + real, gap "close" | a day-one pooled detector is near the personal one for the cursor display; F5.3.4 can use arm A AUC as its cross-person level. |
| A usable + real, gap "clear drop" | pooled works but costs AUC; F5.4.4 (personal top-up) is the next test. |
| A not usable | the recipe needs per-person data; the firewall must plan a short personal calibration. |
| K usable + real, KSQ not marked | a felt error decodes in new people with 8 channels; consistent with Al Kork if 0.934 is inside the CI. |
| K passes only with KW70 | the extra 0.20 s may carry the squeeze; we do not claim it. |
| X arms near 0.5 | the detector does not move across displays; a new display needs its own data (expected for an agent preview). |

## 7. Not run

Per-person top-up (F5.4.4); conformal checks (F5.4.5); domain alignment or Riemannian re-centring (it needs unlabelled test-person data); other references, channel sets or windows except KW70; the Kueper extra sets; Iwane S3; BNCI, Ehrlich and Alati data (licences, see the [pool page](../../wiki/entities/observation-errp-pool-datasets.md)); any EMG.

## 8. Outputs

| Output | Place |
|---|---|
| `label_counts.py` | this folder (before the freeze; hashed); output `<bci-data>/derived/2026-12-23-firewall-pooled-errp/label_counts.txt` (hashed) |
| `run.py` | this folder; written after the freeze (F5.4.3); its SHA-256 goes into `results/summary.json` |
| `results/summary.json`, `results/run.log` | this folder; aggregate numbers only |
| epoch caches, per-trial scores, fold lists, map parameters | `<bci-data>/derived/2026-12-23-firewall-pooled-errp/` (outside the repo) |
| results page | `wiki/questions/firewall-pooled-errp-results.md` |

## 9. Not changed after results

Channels and mapping, references, FCz rule, windows, sets, splits, pooling rules, arms, nulls, squeeze control, metrics, bootstrap, integrity rules, pass lines, the 0.70 limit, the gap class and the Al Kork comparison rule are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the numbers of the earlier run stay in the results.
