---
title: Wrist-EMG trunk (arm E) vs from-scratch (arm R) at 12 sentences per session - more seeds, label-deranged control, fresh test sessions - pre-registration
type: experiment-plan
task: proposed (follow-up to P15-54, gap 219; new roadmap item to be named by the roadmap owner)
updated: 2026-11-28
---

# E vs R at 12 sentences per session, 12 + 8 seeds, with C2 (pre-registration)

Written and committed **before** any runner code, any training and any test reading of this experiment. This commit holds this plan, a README stub and the CPU-tested outcome rules ([`emg_seeds_rules.py`](emg_seeds_rules.py), [`test_emg_seeds_rules.py`](test_emg_seeds_rules.py)). Nothing is launched. The user approved writing this plan on 2026-11-28. **The GPU run needs a separate user approval** after the user reads this plan. It starts only after the E2 job ends. It is not in the GPU queue.

## 1. Question
In P15-54 ([results](../2026-11-25-f3-small-data-falcon/results.md)), at 12 sentences per session:

| seed | R test CER | E test CER | d = R − E | C2(E): deranged / need |
|---|---|---|---|---|
| 0 | 0.716 | 0.629 | +0.088 | 0.813 / 0.750 pass |
| 1 | 0.701 | 0.614 | +0.088 | 0.785 / 0.750 pass |
| 2 | 0.693 | 0.721 | −0.027 | mean 0.798 / 0.821 **fail** |

The plan rule (d > 0 on all 3 seeds) failed on seed 2 only, and C2 failed on seed 2 only. Three seeds cannot tell a real gain with a bad seed from no gain with two lucky seeds.

This plan asks: **at 12 sentences per session, does the wrist-EMG trunk (arm E, the emg2qwerty generic checkpoint) give a valid gain over from-scratch training (arm R), with enough seeds for a verdict? If it does, is the gain in the trunk or in the copied character head (arm E0)?**

## 2. Hypotheses
- **HB1 (primary).** On **group F** (fresh test sessions, section 4), E has a valid win over R at budget 12 (label E-trunk or E-head, section 9).
- **HB2 (mechanism, inside the label).** Where HB1 holds: E0 (E trunk, new head) also wins over R → **E-trunk**; else → **E-head**.
- **HB3 (secondary: reused test sessions).** On **group O** (the P15-54 test sessions, new seeds only), the same rule.
- **negE, E0 label.** R beats E → **E-neg**. E0 against R gets its own generic label in both groups (including **neg**). This fixes the P15-54 table gap (there, neg(M) had no label).

## 3. Scope: what this plan does **not** change
- **Arm E stays the P15-54 arm E:** the existing checkpoint, pretrained with one shared stem (no per-session input layers in the EMG pretraining). At the target, E has per-session A_s like every arm.
- The **shared-stem asymmetry** (E was pretrained with a shared stem; P15-54's I, M and P were pretrained with per-session layers) is a **separate question**. A fix needs a new EMG pretraining (emg2qwerty, per-user input layers, about 30,000 steps) and makes a new arm. Mixing it in would make the verdict on the P15-54 arm E impossible. It is listed as a follow-up (section 13). Not in this plan.
- No other budget. Budget 3 already has a P15-54 answer (E wins by the rule, C2 fails on all 3 seeds: not valid). Budget 24 has no fresh session (section 4.1).

## 4. Data, session roles and the multiple-looks risk

### 4.1 Data
| data | licence | use |
|---|---|---|
| FALCON H2, DANDI 000950 v0.241029.1403, held-in calibration files (local, read only, `C:\Users\zhang\bci-data\raw\falcon-h2\sub-T5-held-in-calib\`, a junction to `D:\bci-data`) | **CC BY 4.0** | target sessions |
| emg2qwerty-derived generic checkpoint `derived\p11-01-emg-decoder\train\generic\best.pt` (step 30,000), read only | derived from CC BY-NC-SA 4.0 data: **research only** | arms E, E0 init |

- No new download. The E checkpoint and every E, E0 weight **stay on the local machine**. Results of E and E0 are research results only; no weight can ship.
- The held-out calibration files (3 trials each) and the minival files (the first 2 calibration trials) cannot give a 12-trial train pool plus 10 test trials. Not used.

### 4.2 Two groups (fixed rule, coded in `emg_seeds_rules.roles`, CPU-tested)
Budget 12 needs ≥ 22 trials per session. 15 held-in sessions have ≥ 22 trials ([P15-54 session_roles.json](../2026-11-25-f3-small-data-falcon/results/session_roles.json)).

| group | test sessions | seeds | status |
|---|---|---|---|
| **F** (fresh, **primary**) | the 5 latest sessions with ≥ 22 trials that are not a test session of P15-54 or of the sister plan: **2022-09-01, 09-29, 10-06, 10-18, 10-25** | **40-51** (12 seeds) | never test-read by any experiment |
| **O** (reused, **secondary**) | the P15-54 test sessions: **2022-06-03, 06-06, 06-13, 06-15, 06-22** | **40-47** (8 seeds) | test-read once, in P15-54 |

- No P15-54 seed (0, 1, 2, 10, 20-24) is reused. The P15-54 seeds 0-2 are **not pooled** into the group-O verdict: they generated the hypothesis.
- The sister plan [2026-11-28-f3-same-user-pretraining](../2026-11-28-f3-same-user-pretraining/plan.md) uses 2022-10-27, 11-01, 11-03, 12-08 and 2023-02-28 as its fresh test sessions. The two plans have **disjoint** fresh test sessions. The sister plan trains (never tests) on the group-F sessions of this plan. Arms E, E0 and R here use no checkpoint of the sister plan, so this is no leak.
- Splits inside a session: train pool = the first 12 trials; test = the last 10 trials (P15-54 plan 4.3). One run trains on all 5 sessions of its group at once (60 train sentences), one A_s per session. Test set per group: **50 sentences**.

### 4.3 Multiple-looks risk
- The group-O test sentences were read in P15-54, and this plan exists because of the seed pattern seen there. A second test on the same sentences has a higher false-positive risk than its nominal level. So group O is **secondary**. Its label never changes the primary label.
- Group O is kept because the P15-54 question was literally "more seeds on these sessions". It answers that question on new seeds.
- Group F is the confirmatory test. It differs from group O in session date (2 to 5 months later) and in calibration length (23-30 trials per file instead of 36-48). A difference between the groups is reported, not explained away.

## 5. Model and arms (unchanged from P15-54 plan 5-6 and amendments 1-2)
| arm | init at the target | pretraining | track |
|---|---|---|---|
| **R** | random (amendment 1, 3.8) | none | clean |
| **E** | emg2qwerty generic checkpoint: trunk, LayerNorm **and** 98-token head | forearm sEMG, 100 users (existing) | research only |
| **E0** | as E, but the head is new (the same init as R at the seed, with the S1 blank bias) | as E | research only |

Per-session A_s (identity init), a new P_in per run, all weights train, greedy CTC, no LM.

Runs per (group, seed): **R, E, E0** (normal), **E-d** (C2(E)), **R-d** (C2(R)). Derangement over the train pool of the run, RNG `[seed, 77 + j]`; E-d and R-d at one seed use the same deranged labels. E0 has no C2 run (it enters only through HB2; its generic label says "no control").

## 6. Recipe, selection, seeds
- Recipe: P15-54 plan 7.1 without change; budget 12 = **800 steps**; final step reported.
- **No new selection.** LR = **1e-3** for R, E and E0: the P15-54 val-only selection ([selection.json](../2026-11-25-f3-small-data-falcon/results/selection.json), `ea1c834`, committed before any P15-54 test reading; E0 uses the LR of E).
- Seeds as section 4.2. A seed changes the init of new layers, the batch order and the augmentation.

### 6.1 Stability rules (P15-54 amendment 2, S1-S4, without change)
| rule | here |
|---|---|
| **S1** | every new CTC head (R, E0) starts with `bias[blank] = 9.6`; the copied head of E is not changed. Stage 0 reports the frames per character of the new train pools (descriptive; b is not re-derived) |
| **S2** | a run trained if the mean training loss of its last 100 steps ≤ its own label-prior loss + 1.0 |
| **S3** | an untrained run is re-seeded up to 2 times (init seed + 1000 a, same labels) |
| **S4** | a verdict counts only if every paired run trained (else label **E-unstable**); a C2 seed whose deciding deranged run did not train fails C2 |

## 7. Power (honest estimate from P15-54)
- P15-54 d at 12: mean +0.050, seed SD 0.066. With 12 seeds the seed part of the standard error of the mean is about 0.019; the sentence part adds to it.
- If the true mean gain is +0.05, the WIN rule (CI95 > 0 **and** d > 0 on ≥ 9 of 12 seeds) passes with a probability of **roughly one half**. An INC label is a real possibility. INC with its CI is then the verdict: "a gain, if it exists, is below what 12 seeds can show".
- If the true gain is 0, the NULL rule (CI95 inside ±0.03) needs a CI half-width below 0.03. That is near the limit with 12 seeds. So both "WIN" and "NULL" need a clear effect; the rest is INC.
- 16 seeds would cost about 1.5 GPU h more on group F. We keep 12: the gain of 4 seeds is small, and the cost of an INC verdict is low (it closes the question for this design).

## 8. Rules (fixed now; coded in `emg_seeds_rules.py`, the same verdict and arm-label code as the sister plan, checked by a CPU test)
| id | rule |
|---|---|
| **d_s** | for "A vs B" at one seed: CER_B − CER_A (> 0: A is better) |
| **CI95** | two-level paired bootstrap of the mean of d_s over the N seeds of the group (10,000 resamples: N seeds with replacement, then the 50 sentences with replacement, paired; percentile CI; RNG seed 0) |
| **verdict(A, B)** | **WIN** if CI95 > 0 and d_s > 0 on ≥ ⌈0.7 N⌉ seeds (F: 9 of 12; O: 6 of 8); **NEG** the mirror; **NULL** if neither and CI95 ⊂ (−0.03, +0.03); **INC** otherwise |
| **C2(E)** | E-d against E normal: deranged test CER ≥ max(0.75, normal + 0.10) on **every** seed; the ±0.03 band triggers 2 more deranged runs (RNG `[seed, 78]`, `[seed, 79]`; mean meets the need and ≥ 2 of 3 runs meet it) |
| **C2(R)** "reads(R)" | the same rule for R-d against R; a qualifier on every label |
| **C1(E)** | time-shuffled test CER ≥ 0.85 for each E normal run with CER ≤ 0.70; passes if no run applies |
| **secondary** | the P15-54 win rule for N seeds (d_s > 0 on every seed and the per-seed CI95 > 0 on ≥ ⌈2N/3⌉ seeds), reported for continuity; not in the labels |

- **C2 stays "every seed".** With 12 seeds this is stricter than with 3. We keep it on purpose: a softer C2 after P15-54's seed-2 failure would move the goal after the look. The number of failing seeds is reported.
- **Why a two-level CI.** The P15-54 rule asks every seed to agree. With more seeds that rule becomes harder to pass for a real effect, and its failure does not mean "no effect". The two-level CI uses the seed spread and the sentence spread; NULL makes "no useful gain" a positive finding.

## 9. Outcome table (every combination has a named label; the CPU test enumerates all 128 inputs)
Group label. Inputs: v = verdict(E, R); C2(E); C1(E); v0 = verdict(E0, R); S4 flag.

| v(E, R) | C2(E) and C1(E) | v0 = v(E0, R) | **label** | meaning |
|---|---|---|---|---|
| any | any | any, **S4 flag set** | **E-unstable** | a paired run never trained; no verdict |
| WIN | both pass | WIN | **E-trunk** | the EMG trunk gives a valid gain, also with a new head |
| WIN | both pass | NULL, INC or NEG | **E-head** | a valid gain, but not without the copied character head: an output-prior effect |
| WIN | C2 or C1 fails | any | **E-invalid-win** | E leads, but it is not shown to read the signal |
| NEG | any | any | **E-neg** | the EMG trunk makes the decoder worse |
| NULL | C2 passes | any | **E-null** | valid test; no gain of 0.03 or more |
| NULL | C2 fails | any | **E-null-noread** | no gain; E does not read the signal on every seed |
| INC | C2 passes | any | **E-inconclusive** | 12 (or 8) seeds cannot decide |
| INC | C2 fails | any | **E-inconclusive-noread** | cannot decide; E does not read the signal on every seed |

Every label is reported with the R qualifier **R-reads** / **R-no-read** (C2(R)). E0 gets its own generic label against R in each group: win-no-control, **neg**, null-no-control, inconclusive-no-control or unstable.

**Experiment outcome:** primary = group-F label (HB1, HB2); secondary = group-O label (HB3); `agree` = both or neither in {E-trunk, E-head}; the write-up must state a disagreement in its summary. There is **no fallback label**: the CPU test ([`test_emg_seeds_rules.py`](test_emg_seeds_rules.py)) checks that all 128 inputs map to one of the 9 labels, that each label is reachable, that every E0 and R input has a label, and that this plan's verdict and arm-label code equal the sister plan's.

### What each primary label would mean
| label | meaning for F3 and the roadmap (proposal) |
|---|---|
| E-trunk | a narrow F3 result at 60 train sentences: a research-only wrist-EMG trunk helps an implant decoder. Next: a licence-clean EMG trunk, and the per-session-stem EMG pretraining (follow-up) |
| E-head | the P15-54 "A-head" reading is confirmed at 12: the help is the character prior. Next: test a text-only head prior on R (cheaper than any body signal) |
| E-invalid-win, E-null-noread, E-inconclusive-noread | E does not reliably read the signal at 12; close the E-at-12 question for this checkpoint |
| E-null | no useful trunk transfer at 12 with this checkpoint; F3 at small data then rests on the per-session-stem follow-up only |
| E-neg | the EMG trunk costs accuracy at 12 |
| E-inconclusive | the gain, if any, is below what this design can show; report the CI; no further seeds without a new reason |
| E-unstable | fix the optimisation first (new amendment) |

## 10. Relation to other runs
- Reads no new number of P15-54; uses its session counts, its LR selection and its step-time record.
- Does not touch `derived\p15-54`, `derived\p15-49` (E2) or any other derived folder except reading the E checkpoint file. Outputs only to `C:\Users\zhang\bci-data\derived\f3-emg-seeds\`. Stage 0 builds its own H2 cache.

## 11. Compute (local RX 7800 XT)
Measured base (P15-54, same model and data): **0.344 s per step all-in** (50,588.1 GPU s for 147,100 steps, including evaluation, C1 and checkpoints; pure training 0.31-0.33 s per step).

| part | runs | steps | GPU h |
|---|---|---|---|
| group F: 5 runs × 12 seeds × 800 steps | 60 | 48,000 | 4.59 |
| group O: 5 runs × 8 seeds × 800 steps | 40 | 32,000 | 3.06 |
| **expected total** | 100 | 80,000 | **7.6** |
| allowance: conditional C2 pairs (P15-54 rate about 18 %: 7 pairs) | 14 | 11,200 | 1.07 |
| allowance: S3 re-seeds (5 % of slots; P15-54 used 0) | 5 | 4,000 | 0.38 |
| **total with allowances** | | 95,200 | **9.1** |

- No pretraining and no stage 1. Caps: group F 6 GPU h (group F with allowances: about 5.4 h); total 11 GPU h. At the group-F cap, group O starts; at the total cap, the remaining runs are "not run (cap)". A group with a missing run gets no label; the summary lists it.
- Disk: H2 cache about 1.5 GB; final weights about 4 GB; below 6 GB.

## 12. Order, gates and what is read when
| step | what runs | what is read | gate before the next step |
|---|---|---|---|
| 0 | this commit (plan, rules, CPU test) | nothing new | user approval of the GPU run |
| 1 | runner commit: a thin wrapper over the P15-54 runner (`f3s.py`): new roles, arms R / E / E0 / E-d / R-d at 12, N seeds, these rules; CPU tests | | committed and pushed |
| 2 | stage 0 (CPU): cache, roles, overlap counts, frames per character | trial tables, train-pool texts (overlap, S1 report); no neural value, no test decoding | `results/session_roles.json` committed and pushed (exit code 4 until then) |
| 3 | group F (seeds 40-51; per seed R, E, E0, E-d, R-d) | group-F train pools; test CER at the end of each run | none (rules frozen in this commit) |
| 4 | group O (seeds 40-47, same order) | group-O train pools and test sentences | |
| 5 | `results/summary.json` (aggregates only), `results.md` | | |

- The CPU smoke test of the runner uses non-test sessions as stand-in targets. It never reads a test session.
- No early stop on a value. No change after this commit except by an amendment committed before the affected step.
- Long-running job rules: one detached process, checkpoint every 4 min, exact resume, log to `derived\f3-emg-seeds\run.log`, a `stop` file, one GPU job at a time.
- The repo gets code, CPU tests, `session_roles.json`, `summary.json`, `results.md`. No weights, signals or texts.

## 13. Where it may honestly fail, and follow-ups kept out
- Power is about one half for a true +0.05 gain (section 7). INC is a likely label.
- C2 on every seed of 12 is strict. A real but small reader can fail it on one seed.
- Group F sessions are later and shorter than the P15-54 test sessions. The E head's character prior may fit them differently.
- One person (T5), one task, no LM, 800 steps.
- **Follow-up, out of scope (proposed):** an EMG trunk pretrained **with per-session input layers** (research track, local only), then E and E0 vs R at {3, 12, 24} with C2, under its own pre-registration. This removes the shared-stem asymmetry of P15-54 plan 13.
- **Follow-up, out of scope (proposed):** a text-only head prior on R (if the label is E-head).
