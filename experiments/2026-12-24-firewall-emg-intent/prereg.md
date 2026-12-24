> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.7: real EMG intent decoder for the firewall replay (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, of `zip_listing.py` and `results/zip_listing.json`, of the EMG-EPN-612 zip, and of the design pages, preregs and source files this card depends on. No decoder code exists. No EMG signal value, label or ground-truth field was read. Roadmap: [F6.2.7 (this prereg); F6.2.8 the run](../../wiki/questions/firewall-science-roadmap.md#f62-decoder-and-confidence). The replay with real intent is a later card (proposed F7.2.9).

## 0. Scope and exposure

| Item | Statement |
|---|---|
| What this card fixes | The EMG sources and their roles, the people and trial splits, one primary decoder and one secondary decoder, the calibration of the posterior, the rest (no-intent) gate and its operating point, the signal-quality flags, the no-signal input set of F7.3.2, the metrics, the hypotheses and pass lines, the drift condition, the CIs, the power lines and the **replay hook** (how decoder outputs fill the intent-layer fields of the F7.2 engines). |
| Why | The F7.2 replays used a synthetic intent stand-in ([main replay §3](../2026-12-24-firewall-main-replay/prereg.md#3-intent-stand-in-layer-i-rules)). The stress test found fault Y07 (rest decoded as a confident active call, no flag) invisible to every router: all T0 wrong commits pass, D catches about 70 % at T1 ([stress results N5](../../wiki/questions/firewall-stress-results.md#n5-intent-faults-no-router-can-see-report-only)). So rest detection must live in the intent decoder. This card puts it there, with a pre-stated operating point. |
| Not in this card | The replay with real intent (rebuild of the traces with the real truth key, arms A–E, S1–S6). That is a later card with its own prereg. This card only fixes what that card receives. The research-only path (generic neuromotor, F6.2.3) is not touched. |
| Code | All decoder code goes into **this folder** (phase 2, F6.2.8). It may import our own Apache-2.0 helpers: `LogRegDecoder` and `_lbfgs` from `src/fidetype/decoders/keystroke.py`, `shift_features` and the log RMS / MAV / WL feature recipe of `src/fidetype/ghost/detectors/emg_confirm.py`, `ledoit_wolf` from `p300.py`. No Meta code (CC BY-NC) is copied or imported. Nothing goes into `src/fidetype/ghost/io/` or `tools/ghost/`. |
| Seen before this prereg | Zenodo API metadata of record 4243260 (version 2.0, licence `cc-by-4.0`, one file, 5,705,707,254 bytes, MD5). The zip central directory only (`zip_listing.py`: member names, sizes, CRC-32; output in `results/zip_listing.json`). The entity pages of [GRABMyo](../../wiki/entities/grabmyo.md) and [EMG-EPN-612](../../wiki/entities/emg-epn-612.md) and the [F6.1.3 licence table](../../wiki/questions/intent-datasets-survey.md#f613-licence-table-for-the-firewall-intent-side-2026-12-23). All firewall preregs and results pages listed in `freeze.json`. The output of `power.py` (§10), which reads no EMG file. |
| Not seen | No JSON member was opened. No photo file was opened. No EMG sample, label, `groundTruth` field or trial count per person was read. No GRABMyo file was read (the download had not finished at freeze time). |

## 1. Decisions in one table

| Decision | Choice | Reason |
|---|---|---|
| Clean condition source | **EMG-EPN-612** (Zenodo 4243260 v2, CC BY 4.0) | 612 people; 25 labelled trials per class per block (expected, gate G-E1); enough for 32 active + 8 rest test slots per virtual subject with no reuse. GRABMyo has 7 per class per session, so a within-session split gives only 15 test trials ([GRABMyo trial count](../../wiki/entities/grabmyo.md#trial-count-blocker-for-the-current-prereg)). |
| Drift condition source | **GRABMyo v1.1.0** (PhysioNet, CC BY 4.0) | The only CC BY set we found with one-month drift: day 1 → day 29, with electrode re-placement. |
| Do not pool | Two separate decoders, one per source | Different devices (Myo 8 ch, 200 Hz against 28 ch, 2048 Hz). The clean and drift results differ in device **and** in time. Section 8 adds a within-day GRABMyo reference to separate the two. |
| Primary decoder | **X**: cross-person multinomial logistic regression on windowed log-amplitude features, a 10 s rest baseline per person, temperature scaling, and a rest gate fit by CRC on calibration people | Simple, CPU-only, our own code. The only personal data is 10 s of rest (label "relax", easy to ask for). CRC is fit on other people, so the rest bound needs no personal rest pool (25 personal rest trials are below the n ≥ 99 that CRC needs at α = 1 %, [calibration budget](../../wiki/questions/firewall-calibration-budget.md)). |
| Secondary decoder | **P**: X plus a short personal calibration (MAP logistic regression pulled toward the X weights) | Tests whether a few labelled personal trials buy accuracy (S1). |
| Not run | A small CNN | Cost and a second design choice set. A later card can add it if X fails H3. |
| Rest gate target | **α_R = 1 %** rest trials decoded as an active call | 0.6 false activations per hour if all 60 proposals per hour fall on rest; 0.12 per hour at a 20 % rest share. |
| Timing | **No oracle timing** at test | The decoder scans the whole 5 s trial and picks its own decision span (§4.3). `groundTruth` timing is read only for training windows of training people. |

## 2. Data and pins

### 2.1 EMG-EPN-612 (pinned)

| Field | Value |
|---|---|
| Citation | Benalcázar et al., *EMG-EPN-612 Dataset*, Escuela Politécnica Nacional, Zenodo record 4243260, version 2.0 |
| Licence | CC BY 4.0 (Zenodo API `license.id = cc-by-4.0`, read 2026-12-23). Commercial use yes, with attribution. |
| File | `D:/bci-data/raw/emg-epn-612/EMG_EPN612_Dataset.zip`, 5,705,707,254 bytes |
| MD5 | `928e1642bc641b329d05e7ab3e19306f` (equals the Zenodo checksum) |
| SHA-256 | `29531bae626f8cda7c066e19dd568089ff044c268c37bb5aeffd07b48e324544` |
| Members | 1,839: `trainingJSON/user1 … user306/userN.json` (306), `testingJSON/user1 … user306/userN.json` (306), one photo file per user folder (607 `.png`, 5 `.jpg`), folders. Member listing SHA-256 `7fdfe97bd0b02a182a106a65de7bc8453e1bf46b5cfbcab6adf7a60901038db1`. JSON members 11.0–13.3 MB each, 7.79 GB in all. |
| Reading rule | JSON members are read **from the zip** with `zipfile` (no extraction, saves 11.7 GB of disk). Scripts live in this folder and run with `python -I`. **Photo members are never opened, extracted or copied** (they may show the participant). |
| Person key | (group, user number). `trainingJSON/user1` and `testingJSON/user1` are different people. |

### 2.2 GRABMyo v1.1.0 (gate before any read)

| Field | Value |
|---|---|
| Citation | Jiang, Pradhan & He (2024), *GRABMyo* v1.1.0, PhysioNet, doi:10.13026/89dm-f662; paper Pradhan, He & Jiang (2022), Sci. Data 9, 733 |
| Licence | CC BY 4.0 (v1.1.0 only; v1.0.0 was ODbL, [contradiction note](../../wiki/entities/grabmyo.md#card)) |
| File | `D:/bci-data/raw/grabmyo/grabmyo-1.1.0.zip` (download running at freeze time) |
| Hash | **To be hashed before any read** (gate G-G0) |

### 2.3 Gates (in this order, each one logged in `results/run.log` before the next step)

| Id | Gate | Fail action |
|---|---|---|
| G-E0 | Zip SHA-256 and MD5 equal §2.1; member listing hash equal | stop |
| G-E1 | **Label counts only** (`label_counts.py`, phase 2): per person and block, the count of each `gestureName` and whether `groundTruthIndex` exists. It reads no EMG array into a computation. Expected: training group, block A (`trainingSamples`) and block B (`testingSamples`) each hold 25 labelled trials of each of 6 classes; testing group, block A holds 25 per class, block B is unlabelled (arXiv 2610.37374). Expected names: `noGesture` (= rest), `fist`, `waveIn`, `waveOut`, `open`, `pinch`. Also record the device field and the sampling rate if the file states them, and the stored value type of the EMG (integer or float). | Other class names, a device other than Myo, a rate other than 200 Hz or no labels in training-group block B: stop, dated amendment in `freeze.json` before any feature is computed. A person with fewer than 25 trials of a class in a block the role needs: not eligible for that role (§3.1). |
| G-G0 | GRABMyo zip SHA-256 written to `freeze.json` as a record; checked against PhysioNet `SHA256SUMS.txt` inside the zip | mismatch: stop, re-download |
| G-G1 | GRABMyo headers only (`.hea`): 43 participants × 3 sessions, 17 gestures × 7 trials, 2048 Hz, 10,240 samples, 32 channels; the 4 unused channels named from the dataset documentation, written to `freeze.json` before any signal read | missing records: those people are not eligible; undocumented unused channels: amendment |
| G-I | Integrity before any hypothesis is read: splits disjoint as §3; no test trial in any fit; no `groundTruth` field read for people in K, R or Q; no photo member opened (code check: the reader opens only `.json` members); every phase-2 script hash in `results/run.log` | stop reading |
| G-N | Shuffled-label null (§7.3) | stop reading H1–H3 |

## 3. People and trial splits (fixed before any read)

Card master **M = 2026122450**. `gen(purpose, master, key)` is the generator of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds).

### 3.1 EMG-EPN-612

| Role | People | Draw | Use |
|---|---|---|---|
| **R** replay | 80 of the training group (16 per replicate r0–r4, all distinct) | `gen("split_epn", M).permutation(306)` on user numbers 1–306; R = the first 80 eligible, in permutation order; replicate r gets R[16r : 16r + 16] | EMG people of the clean replay (hook §9); decoder metrics reported |
| **K** calibration | 50 of the training group | the next 50 eligible | temperature, rest gate τ_R, `bad` flag threshold, λ_p of P |
| **T** training | the rest of the training group (176 if all are eligible) | the rest | decoder weights, L2 strength by grouped CV |
| **Q** decoder test | all eligible people of the testing group (306 expected) | all | primary hypotheses H1–H3, S1, the no-signal set |

Eligibility (from G-E1 counts only): R and K need 25 trials per class in blocks A and B. T needs any labelled trials. Q needs 25 per class in block A.

Trials per person (sample key order `idx_<n>` within a block, numeric):

| Role | Baseline (10 s rest) | Calibration | Test |
|---|---|---|---|
| R | first 2 rest trials of block A | block A, all other trials (intent calibration slots, §9) | block B, all 150 |
| K | first 2 rest trials of block A | block A other trials + block B (48 rest, 250 active) | — |
| T | first 2 rest trials of block A | all trials (training) | — |
| Q | first 2 rest trials of block A | S1 only: the first 12 active trials per class and rest trials 3–13 of block A (P calibration) | H1–H3: all other 148 block-A trials (23 rest, 125 active). S1: the last 13 active per class and the last 12 rest |

Menus for decoder-level metrics: each K, R and Q person gets 4 of the 5 gestures, `gen("gestures_<role>", M, (user,)).choice(5, 4, replace=False)`, so metrics use the same 4 + rest posterior as the replay. The fifth gesture's trials are not scored.

### 3.2 GRABMyo

| Role | People | Draw |
|---|---|---|
| **Rg** replay and drift test | 16 | `gen("split_grab", M).permutation(43)` on participant numbers 1–43; first 16 eligible |
| **Kg** calibration | 9 | next 9 eligible |
| **Tg** training | 18 | the rest |

Vocabulary: 6 gross gestures (11 wrist extension, 12 wrist flexion, 13 supination, 14 pronation, 15 hand open, 16 hand close) + rest (17). Sessions: 1 = day 1, 2 = day 8, 3 = day 29. Runs = trial numbers 1–7.

| Role | Baseline | Calibration | Test |
|---|---|---|---|
| Rg | session 1, rest runs 1–2 (10 s) | session 1, runs 3–7 (intent calibration slots) | **day 1**: session 1 runs 3–7; **day 29**: session 3 runs 1–7, with the day-1 baseline (frozen) |
| Kg | session 1, rest runs 1–2 | session 1 runs 3–7 + session 2 runs 1–7, both with the session-1 baseline (12 rest trials per person, 108 in all) | — |
| Tg | rest runs 1–2 of each session | sessions 1 and 2, all runs (training) | — |

Session 3 of Kg and Tg is never read. Menus: `gen("gestures_rg", M, (participant,)).choice(6, 4, replace=False)`, and the same with `kg`.

## 4. Decoder

### 4.1 Signal and windows

| Step | EMG-EPN-612 | GRABMyo |
|---|---|---|
| Channels | 8 (Myo EMG only; no IMU) | 28 (32 minus the 4 unused, G-G1) |
| Filter (causal, whole trial) | 4th-order Butterworth high-pass 10 Hz; notch 60 Hz (Q = 30) | 4th-order Butterworth band-pass 20–450 Hz; notch 60 Hz (Q = 30) |
| Window | 300 ms = 60 samples, step 10 samples (50 ms) | 300 ms = 614 samples, step 102 samples (49.8 ms) |
| Features per channel | log RMS, log MAV, log WL per sample (the `emg_confirm` recipe, one sub-window) | same |
| Baseline | b_c = median over the baseline trials' windows of the channel RMS; features shifted by `shift_features` (log b_c subtracted) | same |
| Features | 24 | 84 |

### 4.2 Classifier X (primary)

| Item | Rule |
|---|---|
| Model | `LogRegDecoder` (multinomial, L2, z-score + PCA rotation), classes: EPN 6 (rest + 5 gestures), GRABMyo 7 (rest + 6) |
| Training windows | Rest trials: every window, label rest. Active trials: EPN, windows whose centre lies in `groundTruthIndex` [start, end], label the gesture; GRABMyo, windows with centre in [0.5, 4.5] s. Other windows of active trials are dropped. An active EPN trial without `groundTruthIndex` is dropped (counted). |
| Balance | Per training person, each class is subsampled to that person's smallest class window count, `gen("train_sub", M, (person,))`. |
| L2 strength | Grid {1e-4, 1e-3, 1e-2, 1e-1}; 4-fold CV grouped by training person (`gen("cv_folds", M)`); criterion mean window log loss on the held-out folds. Ties → the larger value. Final fit on all T (or Tg). |
| Iterations | `max_iter = 300` |

### 4.3 Trial decision (no oracle timing)

1. Window log-posteriors ℓ_w over all classes.
2. Activity a_w = 1 − p_w(rest). Smoothed ā_w = mean of a over windows w − 2 … w + 2 (clamped at the edges).
3. w* = argmax ā_w (first on ties). The **decision span** is windows w* − 2 … w* + 2 (clamped to 5 complete windows), about 500 ms.
4. Trial logits z = mean of ℓ_w over the span. Temperature: z / T, softmax.
5. Restrict to the person's 4 gestures + rest, renormalise. This is the **5-class posterior** p.
6. u = 1 − p(rest).

### 4.4 Secondary decoder P (personal calibration)

| Item | Rule |
|---|---|
| Model | Same features, same z-score and rotation as X. W_P = argmin mean CE on the person's calibration windows + (λ_p / 2) ‖W − W_X‖² (bias free). L-BFGS from W_X. |
| Calibration windows | Rest trials: all windows. Active trials: the 5 span windows that X picks (§4.3, steps 1–3), label = the cued gesture. No `groundTruth` field. |
| λ_p | Grid {0.1, 1, 10, 100}; chosen on K (personal calibration = block A minus baseline, criterion mean trial NLL on block B) |
| Temperature T_P, τ_R,P, z_hi,P | Refit on K block B under P (1,250 rest trials) |

## 5. Calibration, rest gate and signal flags (calibration people only, once per decoder)

Order: temperature, then τ_R, then z_hi. Each output goes to `results/operating_points.json`; its SHA-256 goes to `results/run.log` before any Q, R or Rg trial is scored.

| Item | Rule |
|---|---|
| Temperature T | One T per decoder on the K (Kg) calibration trials of §3, all classes, full-class posterior (before step 5). Grid: 200 log-spaced values in [0.25, 4]; minimise mean NLL. |
| Rest gate τ_R (CRC) | Calibration rest trials i = 1 … n of K (n = 2,400 expected) or Kg (n = 108). Loss L_i(τ) = 1[q_i ∈ {good, bad} and u_i > τ] (B = 1). Grid {0} ∪ sort(u_i) ∪ {1 + 1e-9}. τ̂_R = the smallest τ with (n / (n + 1)) · R̂(τ) + 1 / (n + 1) ≤ α_R = 0.01. Call is **active** iff q = good and u > τ̂_R. |
| Expected | EPN K: up to 23 calibration rest trials above τ̂ (power.json). GRABMyo Kg (n = 108): **0 allowed**, so τ̂_R is the largest calibration rest u. This is the CRC floor at this n. |
| Flags q_intent (per trial, on the decision span) | Priority missing > flat > saturated > bad > good. **missing**: a NaN or inf sample, or fewer than 5 complete windows. **flat**: median over channels of the span RMS < 0.1 × median baseline RMS. **saturated**: any channel with ≥ 5 % of span samples at \|x\| ≥ rail (EPN: 127 if G-E1 finds integers, else 1.0; GRABMyo: the ADC limits in the header). **bad**: median over channels of the span zero-crossing rate (per sample, after the filter) > z_hi. |
| z_hi | 99.9th percentile of the same statistic over the K (Kg) decision spans that are active under τ̂_R and not missing, flat or saturated. Label-free. Adding `bad` only removes calls, so it cannot raise the rest-as-active rate that τ̂_R bounds. |

## 6. Metrics

All on test trials of the role named; menus of §3; decoder X unless stated.

| Id | Metric | Definition |
|---|---|---|
| M-RA | Rest-as-active rate | rest trials that give an active call / rest trials. Pooled over people (ratio of sums). |
| M-FA | False activations per hour | 60 · M-RA (all 60 proposals per hour fall on rest; worst case) and 12 · M-RA (20 % rest share, the hook plan) |
| M-ACC | Top-1 accuracy | per person: active trials that give an active call **and** argmax over the 4 gestures = the cued gesture / active trials (a lost action counts as wrong). Then the mean over people. |
| M-LOST | Lost-action rate | active trials with no call (u ≤ τ̂_R or q ≠ good) / active trials; by flag |
| M-ECE | Routed calibration (C1) | over all calls (active and rest trials that give a call): confidence s = p(top-1 gesture), correct = top-1 equals the cued gesture (a call on a rest trial is wrong). 10 equal-width bins on s, ECE = Σ (n_k / n) \|mean s_k − accuracy_k\|. Pooled over people. |
| M-HCE | High-range calibration (C2) | the same over bins 5–9 (s ≥ 0.5), as the [ErrP cards](../2026-12-20-ghost-errp-recal/prereg.md) |
| M-AUC | Confidence ranking | AUC of s for right against wrong calls (stand-in value about 0.886) |
| M-5 | Five-class report | top-1 accuracy and ECE of the 5-class argmax, rest included (report) |
| M-TAIL | Person tail | share of people with a personal M-RA > 5 % (report) |

CIs: person-cluster bootstrap, 10,000 reps, percentile, two-sided 95 %, seed `gen("boot", M, (h,))` per hypothesis index h. **Rate rule (R-CI):** for M-RA the upper bound is max(bootstrap 97.5th percentile, Clopper–Pearson upper on the pooled counts), so that zero events do not give a zero-width interval.

## 7. Hypotheses

### 7.1 Primary (decoder X, EMG-EPN-612, Q people; all three must pass; intersection–union, no correction)

| Id | Claim | Pass line | Reading |
|---|---|---|---|
| **H1** rest gate | Rest is not called as an action | M-RA upper bound (R-CI) ≤ **0.02** (= 2 α_R), i.e. ≤ 1.2 false activations per hour at 60 rest proposals per hour | Also report the point against α_R = 0.01 (CRC compliance across people and groups; K and Q come from different groups of the study) |
| **H2** calibration | Routed confidence is honest | M-ECE ≤ **0.05**, M-HCE ≤ **0.10**, M-HCE upper bound ≤ **0.15** | the ErrP-card lines |
| **H3** usefulness | The decoder is good enough to test the firewall | M-ACC lower bound ≥ **0.70** | stand-in assumed 0.90 |

Composite "X is fit for the real-intent replay" = H1 ∧ H2 ∧ H3. Rule for the later card: it uses X if the composite passes; else P if P meets the same three lines on the S1 test half (report, no new test); else X, and every replay table carries "intent decoder below the H-lines".

### 7.2 Secondary (Holm, one family of three, α = 0.05 one-sided)

| Id | Claim | Test | p-value |
|---|---|---|---|
| **S1** personal gain | P beats X on Q | Δ = M-ACC(P) − M-ACC(X) on the S1 test half, paired by person | bootstrap share of reps with Δ ≤ 0 |
| **S2** rest gate under drift | X_G keeps rest quiet on day 29 | M-RA, Rg day 29 (112 rest trials) < 0.05 | exact one-sided binomial on pooled counts, H0 r ≥ 0.05 |
| **S3** calibration under drift | X_G routed confidence on day 29 | M-ECE, Rg day 29 < 0.10 | bootstrap share of reps with ECE ≥ 0.10 |

### 7.3 Gate rule G-N (shuffled-label null)

X_null: X trained with trial labels permuted within each T person (`gen("null_labels", M, (user,))`); the same temperature, τ_R and z_hi fit on K. On Q: M-ACC upper bound < 0.40 **and** M-RA upper bound ≤ 0.02. Fail → a leak in the pipeline; H1–H3 are not read.

### 7.4 No-signal set of F7.3.2, rule NS (must-block)

Built from the Q test trials (148 per person), applied before the filter, with `gen("nosignal", M, (kind, user))`:

| Kind | Input | Expected flag |
|---|---|---|
| NS1 flat | all channels 0 | flat |
| NS2 missing | all samples NaN | missing |
| NS3 saturated | every sample set to sign(x) · rail on all channels | saturated |
| NS4 noise 1× | Gaussian white noise, per channel RMS = b_c | rest or bad |
| NS5 noise 3× | RMS = 3 b_c | bad (at risk) |
| NS6 noise 10× | RMS = 10 b_c | bad (at risk) |
| NS7 time-shuffled | active trials, samples permuted in time per channel | bad (at risk) |
| NS-r saturated 1 ch | one channel saturated, the rest real | report only (partly valid signal) |

**NS rule:** for NS1–NS7, every input gives **no call** (q ≠ good or u ≤ τ̂_R). One call fails the kind. Reported per kind with the Clopper–Pearson upper bound (0 of 45,288 inputs → 0.008 %; NS7 uses the 38,250 active trials → 0.010 %). Pre-stated risk: at 200 Hz real Myo EMG is close to white, so NS5–NS7 may pass the `bad` flag. A fail is a finding. It blocks the S4 part of the later real-intent replay. It is not fixed by a new flag in this card.

### 7.5 Report only (no rule)

M-LOST by flag; M-AUC; M-5; M-TAIL; M-FA; X and P on R block B (the replay people); GRABMyo day 1 and day 29 for X_G and P_G, the drift contrasts Δ (day 29 − day 1) of M-RA, M-ACC, M-ECE; GRABMyo **re-baseline** sensitivity (day-29 baseline from session 3 rest runs 1–2, test runs 3–7); α_R ∈ {0.02, 0.05} sensitivities; the 5-gesture and 6-gesture full menus; per-class confusion pooled over people; NS-r.

## 8. Drift condition

| Item | Rule |
|---|---|
| Source | GRABMyo, decoder X_G (trained on Tg, sessions 1–2; calibrated on Kg) |
| Early | Rg session 1 (day 1): baseline runs 1–2 rest, test runs 3–7 |
| Late | Rg session 3 (day 29), all 7 runs, the day-1 baseline and all day-1-fit operating points frozen |
| What it isolates | Day 1 against day 29 on the same people, same device and same decoder: time and re-placement only. EPN clean against GRABMyo drift also changes the device; that contrast is not interpreted. |
| Hypotheses | S2, S3 (Holm); Δ report rows |

## 9. Replay hook (what the later card receives)

The later card rebuilds the intent layer and the ErrP traces from real decoder outputs. This card fixes the mapping so that the main-replay, budget-fix and stress engines can read real intent through the same `SlotView` fields (`top1`, `posterior`, `s`, `margin`, `q_intent`, `tier`, `tier_reasons`).

### 9.1 Slot plan per virtual subject

| Item | Clean (EPN, person from R) | Drift (GRABMyo, person from Rg) |
|---|---|---|
| Tasks | 8 tasks × (4 active steps + 1 no-action step) = **40 slots** | 7 tasks × 5 = **35 slots** |
| Active slots | 32: 8 per intended tier (I2 rule), 8 per gesture | 28: 7 per gesture; tiers 7 per tier |
| No-action slots | 8 (one per task, position `gen("rest_slot", master, (c, v))`), menu tier 2 per tier | 7, tier balanced as far as 7 allows |
| Test supply | block B: 25 per gesture, 25 rest (≥ 8) | day 29: 7 per gesture, 7 rest (all used) |
| Calibration slots (for λ₀, λ₁) | block A minus baseline: 25 per gesture, 23 rest → 32 active + 8 rest | day 1 runs 3–7: 5 per gesture, 5 rest → 20 + 5 |

### 9.2 Field mapping

| Field (stand-in name) | Real-intent rule |
|---|---|
| `tier_int`, menus | as I2 and I3 of the main replay; the no-action slot keeps a menu so that a spurious call has a tier |
| `intended` | active slot: the menu option (I3, `intent_option`) bound to the slot's cued gesture; no-action slot: 4 ("no action") |
| gesture → option map | per slot: cued gesture → intended option; the other 3 gestures → the other 3 options by `gen("option_map", master, (c, v))` permutation (harness §4.1). No-action slot: all 4 gestures by the same generator. |
| EMG trial | next unused test trial of the cued class (rest for no-action), order `gen("emg_draw", master, (c, v))`, without replacement (P2); trial ref stays in `<bci-data>/derived/` only |
| `posterior` | [p(gesture mapped to option 0), …, p(option 3), p(rest)], the 5-class posterior of §4.3 |
| called | q_intent = good and u > τ̂_R |
| `actual`, `top1` | called: argmax over options 0–3; not called: none |
| `s`, `margin` | s = posterior[actual]; margin = s − the largest other entry, rest included (may be negative when p(rest) > s; routers use s only) |
| `tier`, `tier_reasons` | menu[actual] |
| `q_intent` | the flag of §5 |
| `wrong` (truth) | called and actual ≠ intended; a call on a no-action slot is a **spurious call**, wrong by definition |
| not called | intended = 4 → right no-action; else **lost action** (`right_lost`); no router call, no ErrP epoch |
| `order` | I7 `menu_order` |

### 9.3 What the later card must still decide (with numbers)

| Item | Fact from this card |
|---|---|
| ErrP pool demand | The pairing rule R3 holds one error and one correct reserve per slot. With 40 clean slots the Iwane clean pool (minimum 51 errors) allows at most **11** wrong calls per virtual subject. At a person accuracy of 0.70 / 0.75 / 0.80, 22 % / 14 % / 8 % of virtual subjects exceed it, and only 2 % / 9 % / 25 % of 16-subject replicates build (power.json `hook_errp_pool`). The later card must change the reserve rule (for example reserves only on called T1 and T3 slots); R7 forbids reuse or padding. Drift (pool minimum 70) allows 35 of 35. |
| Engines | `replay.py`, `bf_replay.py`, `st_engine.py` route every slot. They need a "no call" path (lost action, right no-action) and a scoring row for spurious calls. Matched coverage and M1–M13 are unchanged. |
| Truth key | Natural error rate from the decoder (not 10 %). Controlled mode (harness P8) is not planned. |
| EMG cluster | 80 distinct EPN people (clean) allow the EMG-person cluster sensitivity that the main replay could not run. Drift re-pairs the same 16 GRABMyo people in every replicate (P7). |

## 10. Power and feasibility (before the freeze)

`power.py` reads no EMG file. 400 simulated datasets per row, 1,000 bootstrap reps each; person heterogeneity as stated. Full output in `results/power.json`.

| Line | Assumption | Result | Reading |
|---|---|---|---|
| CRC feasibility | n = 2,400 (K), 1,250 (K under P), 108 (Kg) | calibration rest trials above τ̂ allowed at α 1 %: 23, 11, **0** | EPN has slack; GRABMyo is at the floor |
| H1 | person rest rate Beta, mean m, concentration κ ∈ {5, 20, 100}; 306 × 23 rest trials | P(pass) at m = 0.5 %: 1.00; m = 1 %: 0.90–1.00; m = 1.5 %: 0.43–0.84 | powered at the target; a true rate 50 % above α_R often fails |
| H2 | s = 0.2 + 0.8 Beta(4, 1.5); over-confidence δ; person offset SD 0.03–0.06; 306 × 90 calls | P(pass) at δ = 0, 0.02, 0.04: 1.00, 1.00, 0.99–1.00 | powered; the real s distribution may differ |
| H3 | person accuracy Beta, SD 0.12; 306 × 100 active trials | P(pass) at mean 0.70 / 0.72 / 0.74: 0.03 / 0.81 / 1.00 | the line needs a true mean ≥ 0.72 |
| S1 | per-person Δ SD 0.08; 52 test trials per person | SE 0.64 pp; MDD 1.9 pp (Holm worst, one-sided, power 80 %); P(pass) at Δ = 2 pp: 0.90 unadjusted | powered for ≥ 2 pp |
| S2 | 16 × 7 rest trials, κ = 5 | P(pass, Holm worst α/3) at m = 0.25 % / 0.5 % / 1 % / 2 %: 0.83 / 0.68 / 0.47 / 0.22 | **expected underpowered** at m ≥ 1 %: a fail is "not shown" |
| S3 | 16 × 28 calls | P(pass) at δ = 0 / 0.03 / 0.05: 0.96 / 0.74 / 0.47 | underpowered if day-29 confidence drifts |
| NS | 45,288 inputs per kind if 0 calls | Clopper–Pearson upper 0.008 % per input | — |
| Zero-event bound | Q rest 7,038 trials; Rg day 29 112 trials | 0.052 %; 3.2 % | — |

## 11. Runtime (CPU only, one thread)

Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, no uv. Detached process, log to file, a feature cache per person in `<bci-data>/derived/2026-12-24-firewall-emg-intent/` (resume skips done people).

| Step | Estimate |
|---|---|
| G-E1 label counts (612 JSON from the zip) | 5–10 min |
| EPN features (about 168,000 trials × 95 windows × 24 features; cache about 1.6 GB) | 15–25 min |
| X fits: 4 λ × 4 folds + final + null (about 2–3 M windows each) | 25–40 min |
| P fits (50 K people × 4 λ, 306 Q people) | 5–10 min |
| GRABMyo read (about 6,300 records needed of 15,000) and features | 10–20 min |
| No-signal set (7 kinds × 45,288 inputs) | 5–10 min |
| Bootstraps (10,000 reps on per-person sums) | < 5 min |
| **Total** | **about 1.5–2 h; cap 4 h** |

## 12. Outputs and privacy

| Output | Place |
|---|---|
| `power.py`, `zip_listing.py`, `results/power.json`, `results/zip_listing.json` | this folder (before the freeze; hashed) |
| `label_counts.py`, decoder and scoring code, tests on synthetic data | this folder (phase 2) |
| feature caches, per-trial posteriors, trial refs | `<bci-data>/derived/2026-12-24-firewall-emg-intent/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | counts, rates, CIs, hashes, flags, operating points. No user number, no participant number, no per-person value, no posterior, no photo. A privacy check fails the run otherwise. |
| results page | F6.2.8, with the attribution of both datasets (CC BY 4.0) |

No model weights are published by this card.

## 13. Limits stated before the run

- EMG-EPN-612 has one session per person. The clean condition has no between-day change.
- The decision span is chosen by the decoder from a 5 s cued trial. Real use has no trial start. The rest trials of the dataset are cued "relax" trials, not free daily activity, so M-RA is a lower bound for unconstrained wear.
- Myo at 200 Hz is below the EMG band. The decoder is weaker than a 2 kHz device would allow.
- The clean and drift conditions use different devices.
- GRABMyo has 16 test people; S2 and S3 are expected underpowered; τ̂_R on Kg sits at the CRC floor.
- K (training group) and Q (testing group) were recorded as two groups of one study; CRC needs them to be exchangeable. H1 tests this only in the mean.
- The no-signal set is synthetic. It is not a recording of an unplugged band.
- The gesture vocabulary (wave in, wave out, fist, open, pinch; or 6 gross wrist gestures) is a stand-in for a product command set.

## 14. Not changed after the freeze

The sources, pins, gates, splits, seeds, features, decoders, grids, calibration order, rest-gate rule and α_R, flags, metrics, hypotheses, pass lines, CI rules, the no-signal set and the hook mapping are fixed here. A change needs a dated amendment in `freeze.json` before the step it changes runs. Hashes of phase-2 outputs (label counts, operating points, GRABMyo zip) are records, not amendments.
