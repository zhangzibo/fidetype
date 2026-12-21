> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Cards G1.1.10 + G1.1.11: fresh test of the ErrP top-up on Iwane 2023 (pre-registration)

**FROZEN 2026-12-21.** `freeze.json` holds the SHA-256 of this file, of `label_counts.py` and of the C2, C2b, G1.1.2 and G1.1.4 preregs. This file was written before any EEG sample of a trial epoch was read for this card, before any classifier was fitted and before any score, map or metric was computed. Roadmap tasks: [G1.1.10 and G1.1.11](../../wiki/questions/ghost-science-roadmap.md#g11-session-top-up-design). Parents: [C2](../2026-12-19-ghost-errp/prereg.md), [C2b](../2026-12-20-ghost-errp-recal/prereg.md), [G1.1.2](../2026-12-21-ghost-topup-curve/prereg.md), [G1.1.4](../2026-12-21-ghost-topup-shrink/prereg.md). Dataset: [Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), Zenodo 6415455, **CC BY 4.0** (licence-clean; numbers from this card are not limited to an internal benchmark). No weights are committed. Data and per-trial outputs stay in `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/`.

## 0. Motivation and exposure (honest statement)

| Item | Statement |
|---|---|
| Why this card exists | G1.1.3 and G1.1.4 ran on BNCI 013-2015 only (6 people, NC-ND). Their scoring set was seen before the G1.1.4 prereg, so the G1.1.4 clean maps (W 0.75, P 100) are **candidates**, not findings ([shrink results](../../wiki/questions/ghost-topup-shrink-results.md)). Iwane 2023 has 16 new people and 3 sessions 10–63 days apart. This is the first fresh test. |
| Earlier verdicts | **C2, C2b, G1.1.3 and G1.1.4 stand.** This card changes none of their numbers, rules or results. |
| What we saw of this dataset (G1.1.9) | File format, channel layout, trigger coding and label counts. For person a1 only, 4 GDF files: per-channel spread, the 1–10 Hz channel-correlation structure (no labels) and trigger values. The cursor path turn at the marker (behaviour data). The online decoder's flag rate by class and its latency (state bit 8 in the `.txt`; this is the authors' decoder, not ours). |
| What we did **not** see | No class-conditional EEG (no ErrP average, no epoch of any trial), no classifier score, no map, no metric. |
| Label counts before the freeze | §2b, from `label_counts.py` (reads `.txt` labels and state bits only; its SHA-256 is in `freeze.json`). |
| Settings fixed with knowledge of BNCI results | The maps (U 20 %, W 0.75, P 100, CV) and thresholds come from G1.1.2 / G1.1.4, which were tuned on BNCI. That is the point: they are now fixed and tested on data they never saw. |

## 1. Questions

**Main question.** On new people with sessions weeks apart, does what we found on BNCI hold?

- **Q1 (G1.1.3 finding).** The session-1 Platt map is overconfident in the high-p range on a later session, and a Platt top-up refitted on the first 20 % of the new session removes that overconfidence.
- **Q1b (G1.1.3 side finding).** The 20 % top-up overshoots (becomes underconfident above p ≈ 0.3).
- **Q2 (G1.1.4 candidates).** The blend W 0.75 and the pooling prior P 100 (both at 20 %) are clean.

**G1.1.10** is the adapted C2 recipe (§3). **G1.1.11** is the run (phase 2). A negative result is a complete result.

## 2. Data

### 2a. Sessions, runs, trials

| Item | Rule |
|---|---|
| People | all 16 (`a1`…`a9`, `b0`…`b6`). No person is excluded for performance. |
| Sessions | per person the 3 dated folders, sorted by real date (folder date is YYYYDDMM). S1 = first, S2 = second, S3 = third. |
| Runs | the run folders directly inside a session folder that hold a `.txt`. Not used: `*_calibration` folders (except for the EOG rule, §3c), `systemCheck/`, `11thBlock/`, every `unused/` folder. A run with 0 trials is dropped (b5 S1, 1 run). Run order = folder time stamp. |
| Trial | one bit-1 period of the `.txt` state column that contains a bit-2 rise. Trial order = run order, then order inside the run. |
| Label | 1 (error) if `.txt` column 3 (rotation, rad) is non-zero in that trial, else 0. |
| S3 small rotations | trials with 0 < \|rotation\| < 20° are **removed from S3 before any split** (they are neither top-up nor scored). Reported only (§8). |
| Marker | sample where `trigger:1` bit 2 rises (1 → 3; boundary crossing = rotation onset). The k-th marker of a run is the k-th trial of its `.txt`. |
| Units | GDF values as stored (µV; MNE reads them as V, so multiply by 1e6). |
| Channel names | `eeg:1`…`eeg:16` → Fz, FC3, FC1, FCz, FC2, FC4, C3, C1, Cz, C2, C4, CP3, CP1, CPz, CP2, CP4 (paper order); `eeg:17`…`eeg:19` → EOG1, EOG2, EOG3. |
| Epoch drop | an epoch that would leave the run is dropped (C2 rule). Split positions are computed on the trial list **before** drops; a dropped trial is simply missing from its set. Drops are reported. |

### 2b. Split sizes (labels only, computed before the freeze)

Trials (errors). S1 fit = runs 1–8, S1 cal = runs 9–10. For S2 and S3 (S3 after removing 3–17°): n = trials, T = first ⌈0.20 · n⌉, R = positions ⌈0.40 · n⌉ … n − 1.

| Person | S1 fit | S1 cal | S2 n | S2 T | S2 R | S3 n | S3 T | S3 R |
|---|---|---|---|---|---|---|---|---|
| a1 | 320 (84) | 80 (31) | 400 | 80 (27) | 240 (61) | 363 | 73 (9) | 217 (61) |
| a2 | 320 (86) | 80 (14) | 400 | 80 (19) | 240 (68) | 366 | 74 (16) | 219 (44) |
| a3 | 320 (101) | 80 (23) | 400 | 80 (28) | 240 (68) | 350 | 70 (12) | 210 (46) |
| a4 | 320 (89) | 80 (24) | 400 | 80 (24) | 240 (89) | 366 | 74 (22) | 219 (49) |
| a5 | 320 (99) | 80 (24) | 400 | 80 (28) | 240 (65) | 369 | 74 (26) | 221 (63) |
| a6 | 320 (97) | 80 (20) | 400 | 80 (23) | 240 (71) | 361 | 73 (18) | 216 (41) |
| a7 | 320 (105) | 80 (32) | 400 | 80 (28) | 240 (74) | 361 | 73 (13) | 216 (58) |
| a8 | 320 (116) | 80 (31) | 400 | 80 (23) | 240 (72) | 358 | 72 (14) | 214 (47) |
| a9 | 320 (95) | 80 (36) | 400 | 80 (19) | 240 (69) | 360 | 72 (20) | 216 (50) |
| b0 | 320 (113) | 80 (33) | 400 | 80 (22) | 240 (77) | 358 | 72 (19) | 214 (37) |
| b1 | 320 (86) | 80 (25) | 400 | 80 (27) | 240 (76) | 371 | 75 (27) | 222 (59) |
| b2 | 320 (99) | 80 (25) | 400 | 80 (17) | 240 (72) | 370 | 74 (19) | 222 (50) |
| b3 | 320 (102) | 80 (24) | 400 | 80 (27) | 240 (65) | 370 | 74 (18) | 222 (54) |
| b4 | 320 (103) | 80 (22) | 400 | 80 (18) | 240 (72) | 357 | 72 (16) | 214 (53) |
| b5 | 320 (98) | 80 (23) | 400 | 80 (27) | 240 (85) | 365 | 73 (22) | 219 (55) |
| b6 | 320 (98) | 80 (22) | 400 | 80 (19) | 240 (76) | 371 | 75 (19) | 222 (56) |
| All | 5,120 (1,571) | 1,280 (409) | 6,400 | 1,280 (376) | **3,840 (1,160)** | 5,816 | 1,170 (290) | **3,483 (823)** |

Known from this table: in S3, person **a1 has 9 errors in T**, so a1 falls back to M0 for U, W and CV in S3 (§4a). Every other T has ≥ 12 errors and ≥ 48 correct trials.

Online decoder feedback in R (state bit 8, from `label_counts.py`): S2: 31 trials with a flag onset < 0.70 s after the marker, 122 < 0.80 s, 44 with a flag that starts before the marker. S3: 39, 162 and 55.

## 3. Detector (G1.1.10: the C2 recipe on the Iwane layout)

Everything not listed here is C2 prereg §3–§4 unchanged: `ErrPDetector` with `xdawn-ts`, 2 filters per class, shrinkage 0.01, tangent space, L2 logistic λ = 1.0, class-balanced; linear detrend, Butterworth low-pass 10 Hz order 4 zero-phase per epoch, keep every 8th sample (64 Hz); τ = error base rate of fit + cal labels; abstain band rule (20th percentile).

| Item | C2 (BNCI) | Here (Iwane) | Why |
|---|---|---|---|
| Channels | Fz, FC1, FCz, FC2, C1, Cz, C2, CPz | **the same 8** (`eeg:1, 3, 4, 5, 8, 9, 10, 14`) | all exist; keeps the recipe the same |
| Reference | mean of P9, P10 | **left earlobe, as recorded** (`reference=()`, no re-reference) | see §3a |
| Window | (0.0, 0.8) s, 410 samples | **primary (0.0, 0.70) s = 358 samples** (round(0.70 · 512)); 45 samples after decimation | see §3b |
| No-signal window (N3) | (−0.8, 0.0) s | (−0.70, 0.0) s, 358 samples | same length as the window |
| Eye null (N2) | VEOG = mean(Fp1, Fp2), HEOG = AF8 − AF7 | from EOG1–3 by the rule in §3c | Fp / AF sites do not exist |
| N2b (frontal full pipeline) | reported only | **not run** | no frontal EEG sites; 3 EOG channels cannot hold 4 xDAWN filters |
| Error rate | about 20 % | about 30 % | τ follows the S1 labels by the C2 rule |

### 3a. Reference choice (a priori)

We keep the recorded **left-earlobe** reference. Reasons: (1) it is a lateral site far from FCz, the same kind of reference as C2's mastoid-like P9/P10, so the ErrP at FCz/Cz keeps its usual shape and size; (2) the only other option, a common average of the 16 recorded sites, averages sites that are all fronto-central or centro-parietal, so it would subtract a large part of the ErrP itself; (3) it adds no new parameter. A single earlobe is not symmetric; this is a known limit and it is the same for all sessions. No other reference is run.

### 3b. Window choice and the online feedback

In S2 and S3 the authors' decoder changed the cursor colour when it detected an ErrP: on about 57 % of error trials and about 5 % of correct trials, with a median latency of 837 ms (5th percentile 759 ms) on error trials (G1.1.9). A response to the colour change would carry the decoder's own label guess into our window. So the **primary window ends at 0.70 s**: below the 5th percentile of the error-trial feedback latency, and a visual response needs further time to start. Each epoch is cut before filtering, so nothing after 0.70 s leaks back through the zero-phase filter. Sensitivity arms (reported only, §8): **SW** = the C2 window (0.0, 0.80) s for the whole pipeline; **FBX** = primary maps rescored on R without the trials that have a flag onset before 0.70 s or a flag that starts before the marker.

### 3c. EOG eye null (N2), fixed before any label is used

The paper places 3 EOG electrodes above the nasion and below the outer canthi; the files do not say which channel is which. Rule, per person, on that person's **S1 `*_calibration.gdf`** (an eye-movement recording with no trials and no labels):

1. Take EOG1–EOG3, linear detrend, Butterworth band-pass 0.5–10 Hz, order 4, zero phase.
2. For each channel, q = 99.9th percentile of x − median of x (the size of the positive excursions; blinks are large and positive above the nasion against an earlobe reference).
3. **N = the channel with the largest q** (the nasion electrode). A, B = the other two, in channel order.
4. VEOG = N − mean(A, B); HEOG = A − B. Each detrended per epoch. Features exactly as C2 N2 (15 features: VEOG peak-to-peak, max, variance, 4 bin means; HEOG peak-to-peak, max \|slope\|, 4 bin means), standardize, the same logistic regression. HEOG sign does not matter: the features are either sign-free or linear.
5. The same N, A, B are used for all 3 sessions of the person. N, the 3 q values and the ratio of the largest q to the second are logged per person.

## 4. Splits and maps (G1.1.11)

| Split | Rule |
|---|---|
| Classifier | per person, fitted on **S1 runs 1–8** only (C2 subject-specific). Never sees S1 runs 9–10, S2 or S3. |
| Session-1 calibration | **S1 runs 9–10** |
| Test sessions | **S2 (primary)** and **S3** (≥ 20° and correct trials). In each: T = first 20 %, R = last 60 % (§2b). No T trial is ever in R. |

Maps, per person and test session, all scored on the same R:

| Id | Role | Map |
|---|---|---|
| M0 | baseline | C2 Platt (`platt_fit`, L2 1e-3) on S1 cal |
| B | baseline (shipped default) | C2b beta (`ErrPDetector` default `calibration="beta"`) on S1 cal |
| **U20** | Q1 | `platt_fit` refitted on T, with the minimum-error rule (§4a) |
| **W0.75** | Q2 | blend (a, c) = 0.75 · U20 + 0.25 · M0 (G1.1.4 §3) |
| **P100** | Q2 | pooling prior, n0 = 100, on T + S1 cal (G1.1.4 §3, exact loss and optimizer); no minimum-error rule, needs ≥ 1 error and ≥ 1 correct trial in T |
| CV | reported | G1.1.4 §3b: w from {0, 0.25, 0.50, 0.75, 1} by 5-block inner CV on T |
| W0.50 | reported | the G1.1.4 primary blend, for comparison |

### 4a. Minimum-error rule and fallback

As G1.1.2 §3a: T is usable only with ≥ 10 errors and ≥ 10 correct trials; no extension; otherwise U20 = M0 for that person and session, and so W = M0 and CV = M0. Known now (§2b): this happens for a1 in S3 only. Abstain band δ: C2 rule on each map's own fit set (S1 cal for M0, B; T for U, W, CV and P, as G1.1.4 §2); fallback uses M0 δ.

## 5. Metrics and bootstrap

| Item | Rule |
|---|---|
| Metrics on R | G1.1.2 prereg §4 exactly: ECE (10 equal-width bins, C2 `ece()` binning), HCE (bins 5–9 under the scored map), \|H\|, Brier, AUC (mean of per-person AUC), G_0.3, G_H, reliability bins, balanced accuracy at τ, abstain rate. Pooled over the 16 people unless stated. |
| Bootstrap | paired, stratified: in each rep resample each person's R trials with replacement within that person; the same indices score every map; 2,000 reps; `numpy.random.default_rng(0)`; 95 % percentile CI. CIs for each metric and for Δ = map − M0, map − B and map − U20. Reps with undefined HCE / G_0.3 are dropped for that metric and counted. |
| Detector AUC (gate) | C2 prereg §6: mean of per-person AUC on **all** trials of the test session (map-free; maps do not change ranking), stratified bootstrap within person, 2,000 reps, seed 0. |

## 6. Rules

### 6a. Integrity rules (fail = stop and report a bug, not a verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` matches this file, `label_counts.py` and the 4 parent preregs (SHA-256 over working-tree bytes). |
| I1 | The data come from the extracted zip whose MD5 is `324c99737a6758c6ed996627f22416e0` (download log shows `md5 OK`). |
| I2 | In every used run, the number of `trigger:1` bit-2 rises equals the number of `.txt` trials with a bit-2 rise. |
| I3 | Trial and error counts of S1 fit, S1 cal, T and R (before epoch drops) equal §2b. |
| I4 | W at w = 1 equals U20 and W at w = 0 equals M0 exactly; M0 p equals `ErrPDetector(calibration="platt")` p on R (max \|Δp\| ≤ 1e-9). |

Data check (not a stop): per person, on the S1 calibration file, Spearman ρ between 1–10 Hz channel-pair correlation (common average of the 16 EEG) and −scalp distance (standard_1005). A person with ρ < 0.5 is flagged; the main analysis keeps everyone, and a sensitivity without flagged people is reported.

### 6b. Detector-quality gate (first)

**Gate:** S1 → S2 detector AUC (§5), 95 % CI lower bound **> 0.60**. If the gate fails, every calibration line below is still computed and reported, but the card verdict is **LOW-POWER**: no replication claim either way. The S3 gate (same rule) is reported; if it fails, the S3 lines are marked low-power.

Also reported (C2 §7a, not a gate): the S1 → S2 detector against N1 (labels shuffled within S1 fit and cal, seed 1), N2 (EOG, §3c) and N3 (pre-marker window): pass if the detector AUC lower CI is above the upper CI of each null.

### 6c. Per-map lines (every map, each test session, on R)

As G1.1.4 §4b, with P4 scaled to R:

| Line | Rule |
|---|---|
| Beats M0 | P1 ΔHCE (map − M0) upper CI < 0; P2 ΔECE point ≤ +0.010; P3 ΔBrier point ≤ +0.002; P4 \|H\| ≥ ⌈0.03 · \|R\|⌉ with \|R\| from §2b (S2: 116; S3: 105). |
| Target | HCE point ≤ 0.10 and HCE upper CI ≤ 0.15, plus P2–P4. |
| Overshoot flag | G_0.3 point ≤ −0.05 and G_0.3 upper CI < 0. |
| Overconfidence flag | G_0.3 point ≥ +0.05 and G_0.3 lower CI > 0. |
| **Clean** | beats M0 and target and no overshoot flag and no overconfidence flag. |
| Against B, U20 | P1–P3 with B in place of M0 (plus P4); Δ\|G_0.3\| and ΔHCE against U20 with CIs. Reported. |

### 6d. Replication rules (on S2; S3 is the second test)

| Id | Replicated if | Not replicated if |
|---|---|---|
| **C (precondition)** | M0 has the overconfidence flag on R | — (if M0 has no flag, Q1 is **N/A: no high-p overconfidence to fix**; all lines still reported) |
| **Q1** | C holds **and** U20 beats M0 (P1–P4) **and** U20 has no overconfidence flag | C holds and any of these fails |
| **Q1b** | U20 has the overshoot flag | U20 has no overshoot flag |
| **Q2-W** | W0.75 is clean | W0.75 is not clean |
| **Q2-P** | P100 is clean | P100 is not clean |

**Card verdict (G1.1.11)** = the S2 results of C, Q1, Q1b, Q2-W and Q2-P, or **LOW-POWER** if the S2 gate fails. The same lines on S3 are reported as "holds on S3: yes / no / low-power". A finding is called **robust** only if it holds on S2 and S3. No correction for the number of lines; each line is fixed here.

Pre-stated reading (an expectation, not a rule):

| Result | Reading |
|---|---|
| Q1 replicated, Q2-P replicated | a 20 % top-up with a 100-trial pooling prior is the default for the G1.2 update gate; licence-clean evidence. |
| Q1 replicated, Q1b not | the BNCI overshoot came from that data (or its 6 people), not from the top-up itself. |
| C not met | weeks-apart sessions with 400 trials do not make the S1 map overconfident here; the BNCI problem may be specific to its long gaps (50–643 d) or its task. |
| Gate fails | the C2 recipe does not transfer well to 8 channels with an earlobe reference in an interaction task; a new detector card comes first. |

## 7. Not run

Leave-one-subject-out and pooled splits; a beta or isotonic top-up; top-up sizes other than 20 %; the S3 → later sessions chain; any update gate. These are later cards.

## 8. Reported only (no verdict)

- Sensitivity **SW**: the full pipeline with the C2 window (0.0, 0.80) s: gate, nulls, all maps and lines.
- Sensitivity **FBX**: primary maps rescored on R without trials with decoder feedback before 0.70 s or before the marker.
- **S3 small rotations**: per person and pooled, AUC of the S1 detector score for all S3 trials of 3–17° against the S3 correct trials in R; the same by rotation size (3–9°, 12–17°; ≥ 20° = the R errors).
- Data-check sensitivity (§6a) if any person is flagged.
- N2 EOG channel assignment per person.

## 9. Outputs

| Output | Place |
|---|---|
| `label_counts.py` | this folder (before the freeze; hashed) |
| `run.py` | this folder; written after the freeze (phase 2); its SHA-256 goes into `results/summary.json` |
| `results/summary.json`, `results/run.log` | this folder; aggregate numbers only |
| epoch cache, per-trial p for each map, map parameters, CV weights, fallbacks, EOG assignment, label counts | `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/` (outside the repo) |
| results page | `wiki/questions/ghost-iwane-fresh-results.md` |

## 10. Not changed after results

Channels, reference, windows, the EOG rule, sessions and splits, the S3 small-rotation rule, the maps and their parameters, the minimum-error rule, the metrics, the bootstrap, the integrity rules, the gate, the flags, the P4 scaling and the replication rules are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the first-run numbers stay in the results.
