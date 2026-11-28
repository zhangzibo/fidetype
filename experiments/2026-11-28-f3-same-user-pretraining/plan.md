---
title: Same-user pretraining with controls - does pretraining on the user's own earlier sessions (time-ordered) beat from-scratch training at 3, 12 and 24 sentences per session, and does the gain survive the label-deranged control - pre-registration
type: experiment-plan
task: proposed (follow-up to P15-54, gap 219; new roadmap item to be named by the roadmap owner)
updated: 2026-11-28
---

# Same-user pretraining (arm P) with controls, time-ordered split (pre-registration)

Written and committed **before** any runner code, any training and any test reading of this experiment. This commit holds this plan, a README stub and the CPU-tested outcome rules ([`same_user_rules.py`](same_user_rules.py), [`test_same_user_rules.py`](test_same_user_rules.py)). Nothing is launched. The user approved writing this plan on 2026-11-28. **The GPU run needs a separate user approval** after the user reads this plan. It starts only after the E2 job ends. It is not in the GPU queue.

## 1. Question
P15-54 ([results](../2026-11-25-f3-small-data-falcon/results.md)) found one large gain: arm **P** (a trunk and head pretrained on other sessions of the same person, T5, with permuted electrodes) beat from-scratch training (arm **R**) at every core budget. Mean test CER at 12 sentences per session: P 0.295, R 0.704. At 24: P 0.188, R 0.325. But:

1. P had **no label-deranged control (C2)**. So the gain was not shown to come from reading the signal.
2. 12 of the 13 P source sessions were **later** than, or between, the test sessions (source = 2022-05-18, 06-08 and 11 sessions from 2022-09-01 to 2023-02-28; test = 2022-06-03 to 06-22). A real user has only **earlier** sessions. Later data can carry information that a real calibration cannot have.
3. P used 3 seeds and one pretraining run.

This plan asks: **when the decoder is pretrained only on sessions strictly earlier than the target sessions, does P beat R at 3, 12 and 24 sentences per session, does the gain survive C2, and does it need the correct labels of the earlier sessions?**

### Why this matters
| Evidence | What it says | Tag |
|---|---|---|
| P15-54 results, test CER table and wins table | P beats R by the plan rule at 3, 12 and 24 (d per seed at 12: +0.455 / +0.408 / +0.364) | our data, commit 31b9911 |
| P15-54 results, "Our take" | "For a product, the useful direction is 'pretrain on earlier sessions of the same user' ... P has no C2 runs (not planned), so its gains are descriptive" | our interpretation |
| Levin et al. 2026 ([source](../../wiki/sources/levin-cross-brain-transfer.md)) | Electrode-permuted same-user data was as good as or better than other users' data for transfer at < 200 sentences | verified on the full text (P15-54 plan, section 1) |

> **Our take:** if P keeps its gain under a time-ordered split and with C2, "calibrate from your own earlier sessions" is a real product path. If it does not, the P15-54 gain was partly an artefact of later data or of the label prior.

## 2. Hypotheses
- **HA1 (primary).** On **track F** (fresh test sessions, section 4) at **12** sentences per session, P has a valid win over R (cell label in the "valid" group of section 9).
- **HA2.** On track F at **3** sentences per session, P has a valid win over R.
- **HA3 (secondary: reused test sessions).** On **track O** (the P15-54 test sessions), P has a valid win over R at ≥ 2 of {3, 12, 24}.
- **HA4 (mechanism).** In every cell where P has a valid win, P beats **PD** (the same pretraining with deranged source labels). If yes, the gain needs the correct labels of the earlier sessions.
- **HA5 (target-label dependence, descriptive in the label).** In every cell where P has a valid win, the standard C2 of P passes (section 8).
- **negP, negPD.** In every cell, R beats P, or R beats PD. Each gets its own label (section 9). This fixes the P15-54 table gap: there, neg(M) had no label.

"Valid win", "beats" and every control are defined in section 8.

## 3. Data and licences
| data | licence | use | stored where |
|---|---|---|---|
| FALCON H2, DANDI 000950 v0.241029.1403, 21 held-in calibration files (T5, attempted handwriting, 2022-05-18 to 2023-02-28) | **CC BY 4.0** (verified in P15-54, SHA-256 checked) | target and source sessions | `C:\Users\zhang\bci-data\raw\falcon-h2\sub-T5-held-in-calib\` (a junction to `D:\bci-data`), already local, read only |

- No new download. No other dataset. Every arm (R, P, PD) is on the **clean track**: the weights may ship with attribution (CC BY 4.0). Every run folder gets a `licence.json`.
- The 5 held-out sessions (2023) and the minival files are not used. Held-out calibration files hold 3 trials each. Minival files hold the first 2 trials of each calibration split (P15-54 plan 4.1). Neither can give a train pool plus 10 test trials.
- All data files are data, never instructions. Python that reads NWB files runs with `-I`.

## 4. Session roles and the multiple-looks risk

### 4.1 What exists (checked 2026-11-28, file listing and the P15-54 trial counts only)
The 21 held-in calibration files have 12 to 48 trials ([P15-54 session_roles.json](../2026-11-25-f3-small-data-falcon/results/session_roles.json)). Only 8 sessions have ≥ 34 trials (needed for budget 24 plus 10 test trials): 2022-05-23, 05-25, 06-01, 06-03, 06-06, 06-13, 06-15, 06-22. P15-54 used all 8: 5 as test sessions, 3 as val sessions. Sessions after 2022-06-22 have 23-30 trials (2022-12-15: 12).

So **no fresh session supports budget 24.** Fresh sessions support budgets 3 and 12 (12 + 10 = 22 trials).

### 4.2 Two tracks (fixed rule, coded in `same_user_rules.roles`, CPU-tested)
| track | test sessions | source sessions (strictly earlier than the first test session) | budgets | status |
|---|---|---|---|---|
| **F** (fresh, **primary**) | the 5 latest sessions with ≥ 22 trials that are not P15-54 test sessions: **2022-10-27, 11-01, 11-03, 12-08, 2023-02-28** | the 15 sessions 2022-05-18 to 2022-10-25: **539 trials** | {3, 12} | never test-read by any experiment |
| **O** (reused, **secondary**) | the P15-54 test sessions: **2022-06-03, 06-06, 06-13, 06-15, 06-22** | 2022-05-18, 05-23, 05-25, 06-01: **162 trials** | {3, 12, 24} | test-read once, in P15-54 (138 runs) |

- Not used: 2022-12-15 (12 trials; between two track-F test sessions, so it cannot be a source session).
- Source sessions are never between or after test sessions. The rule is "strictly earlier than the **first** test session of the track". Within a target session, the test trials (the last 10) are later than the train pool (the first n), as in P15-54.
- Source trials whose text equals the text of any test sentence of the track are removed (counts reported in stage 0).
- Track F source sessions include the 5 P15-54 test sessions and the 3 P15-54 val sessions. They are used for training only. No number on them is read here.
- **Track O uses the val sessions of P15-54 as source.** This is allowed because this plan has no stage-1 selection (section 7).

### 4.3 Multiple-looks risk (stated, and how this plan limits it)
- The track-O test sentences (50) were already read in P15-54. The choice of this follow-up came **from** those numbers (P's large gain). A second test on the same 50 sentences, with a design chosen after the first look, has a higher false-positive risk than its nominal level.
- So track O is **secondary**. Its label is reported, but it never changes the primary label. The primary question (HA1) is answered on **track F**, whose test sentences no experiment has read.
- Track O is kept for one reason: it is the only way to test budget 24, and the only way to compare a time-ordered P directly with the P15-54 P on the same sessions (descriptive, different seeds).
- Track F differs from track O in more than freshness: later sessions (5 to 9 months after the first session), 24-trial calibration files, and a larger, older source set. A difference between the tracks is reported, not explained away.
- The sister plan [2026-11-28-f3-emg-vs-scratch-seeds](../2026-11-28-f3-emg-vs-scratch-seeds/plan.md) uses 5 other fresh sessions (2022-09-01 to 10-25) as its test sessions. The two plans have **disjoint** fresh test sessions. Here, those 5 sessions are source sessions of track F (training only).

### 4.4 Splits inside a target session (as P15-54 plan 4.3)
Train pool = the first n trials (n = budget). Test = the last 10 trials. Budgets are nested. One run trains on all 5 test sessions of its track at once, with one input layer per session. Test set per track: 5 × 10 = **50 sentences**.

## 5. Model (unchanged from P15-54 plan 5 and amendment 1)
- Input: H2 20 ms threshold crossings held to 10 ms; per-session z-score from the train-pool frames; SD floor 0.1; symbol map `>` -> space, `~` -> `.`.
- Architecture: per-session input layer A_s (softsign, C × C, init identity) -> P_in `Linear(192 -> 512)` -> the causal E1a trunk (8 blocks, d 512) -> LayerNorm -> `Linear(512 -> 98)` head, CTC, greedy decoding, no LM.
- At the target, P and PD copy **trunk, LayerNorm and head** from their pretraining (the P15-54 `TRUNK_HEAD` rule). A_s and P_in are new (P_in is the same random matrix in every arm at a seed, amendment 1, 3.8). All weights train. No source replay.

## 6. Arms
| arm | init at the target | pretraining | track |
|---|---|---|---|
| **R** | random (seed rule of amendment 1, 3.8) | none | clean |
| **P** | trunk + LayerNorm + head of P-pretraining of the track | character CTC on the track's source sessions (section 4.2), channels permuted by `default_rng(12345).permutation(192)` (as P15-54), one A_s per source session, 10,000 steps, seed 0, the P15-54 pretraining settings | clean |
| **PD** | as P, from PD-pretraining | as P, but every source trial gets the text of another source trial: a derangement over all source trials of the track, RNG `[12345, 77]` (the e1 `derangement` function). The neural data, the text set, the character prior and the step count are the same as P | clean |

- Two pretraining runs per track (P, PD): **4 pretraining runs** in total. One pretraining seed per arm and track (as P15-54). This is a limit (section 13).
- The permutation is kept for continuity with P15-54. With a new P_in and a full C × C A_s at the target, it has little effect.
- PD separates two sources of a gain: (a) the correct signal-to-text mapping of earlier sessions (only P has it) and (b) everything else that earlier sessions give: neural statistics, a trained trunk, a blank-dominated head with the user's character prior (P and PD both have it).

### Target runs per (track, budget, seed)
| run | checkpoint | target labels | role |
|---|---|---|---|
| R | none | correct | baseline |
| P | P | correct | test arm |
| PD | PD | correct | mechanism arm (HA4) |
| R-d | none | deranged | C2(R): does the baseline read the signal |
| P-d | P | deranged | **standard C2(P)** (as P15-54): does the result depend on the target labels |
| PD-d | PD | deranged | **pipeline C2\*(P)**: no correct signal-text pair anywhere in the pipeline |

Target derangement: over the train pool of the run (all sessions pooled), RNG `[seed, 77 + j]` (P15-54 plan 7.3). R-d, P-d and PD-d at one seed use the **same** deranged labels.

## 7. Recipe, selection and seeds
- Target recipe: P15-54 plan 7.1 without change. AdamW, weight decay 0.01, warmup 100, cosine to 1e-6, clip 1.0, max 24,000 frames per batch, E1a augmentation. Steps: **3: 500, 12: 800, 24: 1,100**. Final step is the reported model.
- **No new selection.** LR = **1e-3** for every arm and every run. This is the P15-54 val-only selection for R ([selection.json](../2026-11-25-f3-small-data-falcon/results/selection.json), commit `ea1c834`, committed before any P15-54 test reading). P15-54 used the LR of R for P. PD uses the same. No val session is needed, so no session is spent on tuning.
- **Seeds: 30, 31, 32, 33, 34** (5 seeds; not used by P15-54, which used 0-2, 10 and 20-24). A seed changes the init of new layers, the batch order and the augmentation. Train pools do not change with the seed.
- Pretraining: one run per (arm, track), seed 0, 10,000 steps, AdamW LR 1e-3, warmup 1,000, cosine to 1e-6, weight decay 0.01, clip 1.0 (P15-54 plan 6).

### 7.1 Stability rules (amendment 2 of P15-54, S1-S4, applied without change)
| rule | what it does here |
|---|---|
| **S1** blank-bias start | every new CTC head starts with `bias[blank] = 9.6` (R target runs; P and PD pretraining heads). Copied heads (P and PD target runs) are not changed. b is not re-derived: stage 0 reports the frames per character of the new train pools (descriptive only) |
| **S2** "did it train" | a target run trained if the mean training CTC loss of its last 100 steps is ≤ its own label-prior loss + 1.0 (with the labels it trains on). The same check is reported for each pretraining run |
| **S3** re-seed | a run that did not train is re-seeded up to 2 times (init seed + 1000 a; same labels). The first trained attempt is the slot's result |
| **S4** effect on rules | a verdict counts only if every paired run (both arms, all seeds) trained; else the cell label is `P-unstable`. A C2 seed whose deciding deranged run did not train fails C2 |

A pretraining run that does not train by S2 (its own label-prior rule on its source pool) stops the run before stage 2 (exit "stop: pretraining"). A new amendment is then needed.

## 8. Metric and rules (fixed now; coded in `same_user_rules.py`)
- **Primary metric:** pooled test CER over the 50 test sentences of the track, greedy CTC, no LM, final step.
- Descriptive: per-session CER and WER, the CER-vs-budget curve, the per-session CER against days since the last source session (track F), and the P15-54 P values next to the track-O values.

| id | rule |
|---|---|
| **d_s** | for "A vs B" at one seed: CER_B − CER_A (> 0: A is better) |
| **CI95** | two-level paired bootstrap of the mean over seeds of d_s: each of 10,000 resamples draws 5 seeds with replacement and, for each drawn seed, the 50 sentences with replacement (paired); percentile CI; RNG seed 0 |
| **verdict(A, B)** | **WIN** if CI95 > 0 and d_s > 0 on ≥ ⌈0.7 N⌉ seeds (4 of 5); **NEG** if CI95 < 0 and d_s < 0 on ≥ 4 of 5; **NULL** if neither and CI95 ⊂ (−0.03, +0.03) (0.03 = smallest effect of interest); **INC** otherwise |
| **C2 need** | deranged test CER ≥ max(0.75, normal CER + 0.10), per seed; if the first deranged run is within ±0.03 of the need, 2 more deranged runs (RNG `[seed, 78]`, `[seed, 79]`); then the mean meets the need and ≥ 2 of 3 runs meet it (P15-54 plan 7.3 and 8) |
| **C2(R, b)** "reads(R)" | R-d against R normal: the need is met on **every** seed |
| **C2(P, b)** standard | P-d against P normal: the need is met on every seed |
| **C2\*(P, b)** pipeline | PD-d against **P normal**: the need is met on every seed. Also used as C2(PD, b) against PD normal for the PD arm label |
| **C1(P, b)** | time-shuffled test CER ≥ 0.85 for each P normal run with CER ≤ 0.70 (shuffle RNG 12345); passes if no run applies |
| **secondary rule** | the P15-54 win rule generalised to N seeds (d_s > 0 on every seed, and the per-seed sentence CI95 > 0 on ≥ ⌈2N/3⌉ seeds), reported for continuity; it does not enter the labels |

**Why C2\* is the validity gate for P, and C2 is not.** P's trunk and head already learned a signal-to-text mapping from earlier sessions. After a short target run on deranged labels, P-d can still decode well, because the source mapping survives. Then the standard C2 fails, but not because P outputs a label prior: a label prior cannot give a low CER on unseen test sentences. C2\* has no correct pair anywhere (deranged source labels **and** deranged target labels). If C2\* passes, the result needs correct labels somewhere. The standard C2 stays in the label, as "target-label dependent" (pass) or "source-carried" (fail).

**Why 0.7 N and a two-level CI, not the P15-54 rule.** The P15-54 rule needs d > 0 on **every** seed. With 5 seeds, one unlucky seed blocks any win, and a "no" from that rule is not a "no effect". The two-level CI includes the seed spread and the sentence spread. The seed-fraction guard keeps a few large seeds from making a win alone. NULL needs a CI inside ±0.03, so "no useful gain" is a positive finding, not only a failed win.

## 9. Outcome table (every combination has a named label; CPU test enumerates all 256 inputs)
Cell label for arm P in one (track, budget) cell. Inputs: v = verdict(P, R); C2\*(P); C1(P); m = verdict(P, PD); C2(P); S4 flag.

| v(P, R) | C2\*(P) and C1(P) | m = v(P, PD) | C2(P) | **cell label** | meaning |
|---|---|---|---|---|---|
| any | any | any | any, **S4 flag set** | **P-unstable** | a paired run never trained; no verdict |
| WIN | both pass | WIN | pass | **P-own-labels** | the user's earlier labelled sessions give a valid gain; correct source labels matter; the target labels matter too |
| WIN | both pass | WIN | fail | **P-own-labels-source-carried** | as above, but the model still decodes after target training on wrong labels: the earlier sessions carry the decoding |
| WIN | both pass | NULL, INC or NEG | pass | **P-no-label-need** | a valid gain, but deranged source labels give the same: the gain comes from earlier neural data or the character prior, not from the source labels |
| WIN | both pass | NULL, INC or NEG | fail | **P-no-label-need-source-carried** | as above, and the result does not depend on the target labels |
| WIN | C2\* fails or C1 fails | any | any | **P-invalid-win** | P leads, but the lead does not need correct labels (label prior or artefact) |
| NEG | any | any | any | **P-neg** | earlier own data make the decoder **worse** (for example, drift between sessions) |
| NULL | C2\* passes | any | any | **P-null** | valid test; no gain of 0.03 or more |
| NULL | C2\* fails | any | any | **P-null-noread** | no gain, and the pipeline does not read the signal |
| INC | C2\* passes | any | any | **P-inconclusive** | the data cannot decide |
| INC | C2\* fails | any | any | **P-inconclusive-noread** | the data cannot decide, and the pipeline does not read the signal |

"Valid group" = P-own-labels, P-own-labels-source-carried, P-no-label-need, P-no-label-need-source-carried.

**Every arm against R gets a label in every cell** (the P15-54 fix). PD gets the generic arm label (`arm_label`: valid-win, invalid-win, **neg**, null, null-noread, inconclusive, inconclusive-noread, unstable) with C2(PD) = C2\* runs against PD normal. R gets the qualifier `R-reads` / `R-no-read` from C2(R). The qualifier is reported with every cell label.

**Experiment outcome:**
| field | from | labels |
|---|---|---|
| **primary** (HA1) | cell (F, 12) | one P cell label |
| HA2 | cell (F, 3) | one P cell label |
| HA3 (secondary) | track O cells (3, 12, 24): **O-unstable** if any cell is P-unstable; else **O-win** if ≥ 2 cells are in the valid group; else **O-neg** if ≥ 2 cells are P-neg; else **O-mixed** | one O label |
| HA4 | m in every valid cell | inside the cell label |
| agree | primary in the valid group ⇔ HA3 = O-win | true / false; the write-up must state a disagreement in its summary |

The CPU test ([`test_same_user_rules.py`](test_same_user_rules.py)) checks: (a) all 256 P-cell inputs map to exactly one label of the 11 above; (b) each of the 11 labels is reachable; (c) every arm-label input maps to one of its labels, and NEG always gives `neg`; (d) all 11³ combinations of track-O cell labels map to an O label. There is **no fallback label**.

### What each primary label would mean for the roadmap
| primary label | next step (proposal, not a rule) |
|---|---|
| P-own-labels | "calibrate from your own earlier sessions" becomes a candidate product path; next: unpermuted channels, more source sessions, an LM, and a larger target set |
| P-own-labels-source-carried | as above; also test calibration with fewer or no new labels (unsupervised adaptation of A_s only) |
| P-no-label-need(-source-carried) | the gain does not need labelled earlier sessions; next: self-supervised pretraining on the user's unlabelled data |
| P-invalid-win, P-null-noread, P-inconclusive-noread | the pipeline does not read the signal at this budget; do not build on the P15-54 P gain |
| P-neg | earlier sessions hurt; next: a drift study (gain against days since the source) |
| P-null, P-inconclusive | P15-54's P gain depended on later sessions or on chance; report it as such |
| P-unstable | fix the optimisation first (a new amendment) |

## 10. Relation to other runs
- This plan reads no new number of P15-54. It uses only P15-54's committed session counts, its LR selection and its step-time record.
- It does not touch `C:\Users\zhang\bci-data\derived\p15-54`, `derived\p15-49` (E2) or any other derived folder. Outputs go only to `C:\Users\zhang\bci-data\derived\f3-same-user\`. Stage 0 builds its own H2 cache from the raw files.
- Track-O P values are shown next to the P15-54 P values (same test sessions; P15-54 used mostly later sessions as its source). This comparison is descriptive: other seeds, other source sets.

## 11. Compute (local RX 7800 XT)
**Measured base (P15-54, the same model, frame rate, batch size and data):** 50,588.1 GPU seconds for 147,100 optimiser steps (138 target runs, 110,700 steps; 3 pretraining runs, 30,000 steps; 8 stage-1 runs, 6,400 steps) = **0.344 s per step, all-in** (training, evaluation, C1 and checkpoints). The pure training step was 0.31-0.33 s. This plan uses 0.344 s per step with no further margin.

| part | runs | steps | GPU h |
|---|---|---|---|
| track F pretraining (P, PD) | 2 | 20,000 | 1.91 |
| track F target runs (6 per seed and budget; budgets 3, 12; 5 seeds) | 60 | 39,000 | 3.73 |
| track O pretraining (P, PD) | 2 | 20,000 | 1.91 |
| track O target runs (budgets 3, 12, 24; 5 seeds) | 90 | 72,000 | 6.88 |
| **expected total** | 154 | 151,000 | **14.4** |
| allowance: conditional C2 pairs (P15-54 rate: 6 pairs in 33 deranged seed-cells, about 18 %; here 6 pairs on track F, 8 on track O) | 28 | 20,600 | 1.97 |
| allowance: S3 re-seeds (5 % of slots; P15-54 used 0) | about 8 | 5,950 | 0.57 |
| **total with allowances** | | 177,550 | **17.0** |

- **Caps:** track F 8 GPU h; total 20 GPU h. Caps are checked before each run (a started run finishes). At the track-F cap, the remaining track-F runs are "not run (cap)" and track O starts. At the total cap, all remaining runs are "not run (cap)". A cell with a missing run gets no label; the summary lists it.
- With 3 seeds instead of 5, the expected total would be about 10.2 h. Track F with all allowances: 68,750 steps, about 6.6 h (below its 8 h cap). 5 seeds fit the 20 h limit, so this plan uses 5.
- Disk: H2 cache about 1.5 GB; final weights only (34 MB per run, about 190 runs including re-seeds and conditional pairs) about 6.5 GB; total below 10 GB.

## 12. Order, gates and what is read when
| step | what runs | what is read | what is **not** read | gate before the next step |
|---|---|---|---|---|
| 0 | this commit (plan, rules, CPU test) | nothing new | | user approval of the GPU run |
| 1 | runner commit: a thin wrapper over the P15-54 runner (`f3s.py`: roles, PD pretraining, the 6 run types, N seeds, these rules) and its CPU tests | | | committed and pushed |
| 2 | stage 0 (CPU): cache, roles, overlap counts, removed source trials, frames per character | trial tables, texts of source and train-pool trials (for overlap and S1 report) | no neural value, no test decoding | `results/session_roles.json` committed and pushed (runner exit code 4 until then) |
| 3 | pretraining P-F, PD-F, P-O, PD-O | source sessions only | no target session | `results/pretrain.json` (trials, removed, final loss, S2 flag, SHA-256 of each `final.pt`) committed and pushed |
| 4 | track F target runs (seed order 30-34; per seed: budgets 12 then 3; R, P, PD, then R-d, P-d, PD-d) | track-F train pools; test CER at the end of each run | | none (rules are frozen in this commit) |
| 5 | track O target runs (same order; budgets 24, 12, 3) | track-O train pools and test sentences | | |
| 6 | `results/summary.json` (aggregates only), `results.md` | | | |

- The runner's CPU smoke test uses **source sessions** as stand-in target sessions. It never reads a test session.
- No early stop on a value. No change of arms, budgets, seeds, rules or splits after this commit. A needed fix is an amendment, committed before the affected step and before any test number of that step.
- Long-running job rules: one detached process, checkpoint every 4 min, exact resume (batch k depends on seed, budget, run type and k only), log to `derived\f3-same-user\run.log`, one GPU job at a time, a `stop` file for a clean stop.
- The repo gets code, CPU tests, `session_roles.json`, `pretrain.json`, `summary.json` and `results.md`. No weights, signals or sentence texts.

## 13. Where it may honestly fail
- One pretraining run per arm and track. A seed effect of the pretraining is not measured; the 5 target seeds do not cover it.
- Track F sessions are 2-126 days after the last source session. If the gain falls with time, track F shows a smaller gain than a real user with daily sessions would see.
- Track O has only 162 source trials (P15-54 P: 312). A smaller gain on track O can come from less source data, not from the time order. This is not separated.
- 50 test sentences per track. 5 seeds. The CI includes the seed spread, so wide CIs give INC.
- At 3 sentences per session every arm failed C2 in P15-54. HA2 may give a noread label for this reason.
- The pipeline control C2\* uses PD-d. If PD pretraining itself learns a strong text prior, C2\* is harder to pass. This is the conservative direction.
- One person (T5), one task, no LM, short schedules. Not comparable with the FALCON leaderboard.
