---
title: Plan B (P15-70) results - wrist-EMG trunk (E) vs from-scratch (R) at 12 sentences per session, 12 + 8 seeds
type: experiment-results
task: P15-70
updated: 2026-12-03
---

# Plan B results: E vs R at 12 sentences per session

Pre-registration: [plan.md](plan.md) (`d7b699b`) and [amendment-1.md](amendment-1.md). Rules: [emg_seeds_rules.py](emg_seeds_rules.py).
Data: [results/summary.json](results/summary.json) (runner output, aggregates only) and [results/results.json](results/results.json) (this analysis).
The run ended on 2026-12-03 01:24 with status `done`. All 118 runs trained (S2). No run needed a re-seed (S3). No run is missing.

## 1. Verdict (pre-registered)

| hypothesis | group | rule result | label |
|---|---|---|---|
| **HB1** (primary): E has a valid win over R | **F** (fresh test sessions, 12 seeds) | verdict(E, R) = **INC**; C2(E) **fails** (7 of 12 seeds); C1(E) passes | **E-inconclusive-noread** |
| **HB2** (mechanism) | F | not applicable: HB1 has no valid win | (E0 label: inconclusive-no-control) |
| **HB3** (secondary): the same rule on the P15-54 test sessions | **O** (reused, 8 seeds) | verdict(E, R) = **INC**; C2(E) **fails** (5 of 8 seeds); C1(E) passes | **E-inconclusive-noread** |
| R qualifier | F and O | C2(R) passes on every seed | **R-reads** (both groups) |
| outcome | | primary = secondary | `agree` = true |

**Primary label: E-inconclusive-noread.** The 12 seeds cannot decide whether E is better than R. E is not shown to beat its deranged-label control (C2) on 7 of 12 seeds in group F and on 5 of 8 seeds in group O. C1 (time-shuffled test) passes for E in both groups. A C2 failure means "not shown to read the signal", not "does not read the signal". For example, F seeds 45 and 48 fail C2 but pass C1 (shuffled CER 0.959 and 0.945). Plan 9 gives the meaning of the label: E is not shown to read the signal reliably at 12 sentences per session. Close the E-at-12 question for this checkpoint.

HB1 is **not supported**. HB2 is not tested (it needs a valid win). HB3 is **not supported**. The groups agree.

The secondary P15-54 win rule (plan 8; for continuity only) fails for E vs R and for E0 vs R in both groups.

## 2. Test CER per arm

Pooled test CER over the 50 test sentences of a group, final step (800), greedy CTC, no LM. Mean and seed SD over the seeds of the group.

| group | arm | n seeds | mean CER | seed SD | min | max |
|---|---|---|---|---|---|---|
| F | R (from scratch) | 12 | 0.671 | 0.029 | 0.620 | 0.715 |
| F | E (EMG trunk + EMG head) | 12 | 0.680 | 0.068 | 0.550 | 0.751 |
| F | E0 (EMG trunk, new head) | 12 | 0.764 | 0.171 | 0.367 | 0.943 |
| O | R | 8 | 0.719 | 0.029 | 0.669 | 0.762 |
| O | E | 8 | 0.713 | 0.054 | 0.633 | 0.767 |
| O | E0 | 8 | 0.790 | 0.102 | 0.636 | 0.918 |

Paired contrasts. d_s = CER(R) − CER(A) per seed (d > 0: A is better). CI95 = the two-level paired bootstrap of the mean (plan 8).

| group | contrast | mean d | CI95 | seeds d > 0 / d < 0 | seeds needed | verdict |
|---|---|---|---|---|---|---|
| F | E vs R | −0.008 | [−0.054, +0.037] | 6 / 6 | 9 of 12 | **INC** |
| F | E0 vs R | −0.093 | [−0.187, +0.014] | 3 / 9 | 9 of 12 | **INC** |
| O | E vs R | +0.006 | [−0.024, +0.041] | 3 / 5 | 6 of 8 | **INC** |
| O | E0 vs R | −0.071 | [−0.129, −0.010] | 3 / 5 | 6 of 8 | **INC** |

- E vs R is not NULL: neither CI is inside (−0.03, +0.03).
- F, E0 vs R: 9 of 12 seeds have d < 0, which is the count that NEG needs. The verdict is INC only because the CI upper bound is +0.014 (above 0). The seed-51 outlier (d = +0.334; section 6) alone causes this. The primary label does not change: HB2 needs a WIN of E0, and a NEG would not give one.
- O, E0 vs R: the CI is below 0, but only 5 of 8 seeds have d < 0 (6 needed). By the rule this is INC, not NEG.

## 3. Controls

### C2 (label-deranged control)
Rule: deranged test CER ≥ max(0.75, normal + 0.10) on **every** seed. A margin inside ±0.03 adds 2 more deranged runs.

| group | arm | seeds that fail | extra deranged pairs run | result |
|---|---|---|---|---|
| F | E | **7 of 12** (40, 41, 45, 47, 48, 49, 50) | 6 seeds (43, 44, 45, 46, 48, 51) | **fail** |
| F | R | 0 of 12 | 1 seed (44) | pass |
| O | E | **5 of 8** (41, 43, 44, 46, 47) | 2 seeds (42, 47) | **fail** |
| O | R | 0 of 8 | 0 | pass |

- The deranged E runs give an almost constant test CER: F 0.750-0.811, O 0.770-0.811. The normal E runs vary more (F 0.550-0.751). C2(E) fails on the seeds where normal E is above about 0.69.
- The deranged R runs give test CER 0.795-1.000. R reads the signal on every seed.

### C1 (time-shuffled test, E)
Applies to E runs with CER ≤ 0.70: 7 runs in F, 3 runs in O. Every shuffled CER is ≥ 0.933 (need ≥ 0.85). **C1 passes** in both groups.

## 4. Compute

| part | GPU h | plan |
|---|---|---|
| group F | 5.50 | 4.59 expected, cap 6.0 |
| group O | 3.30 | 3.06 expected |
| **total** | **8.80** | 7.6 expected, 9.1 with allowances, cap 11.0 |

- 118 runs: 100 planned + 18 extra deranged runs (9 conditional C2 pairs; the plan allowed for about 7 pairs). No cap was reached.
- The GPU clock counts only the time while the runner works (2 launches: 8,805.6 s + 22,889.9 s).

## 5. Pause and resume

- The job was paused once by a pause / stop file: 2026-12-02 17:22:40 to 19:03:07 (about 1.7 h). It was not counted on the GPU clock.
- Only one run was in progress: **F/E-b12-s45** (group F, arm E, seed 45, normal labels). It saved `latest.pt` at step 372 and resumed at step 372.
- The checkpoint holds the model, the optimizer state, the step and the loss window. The batch, augmentation and torch seeds are keyed by the step index. So the resume is exact by design. We did **not** verify this bit for bit: no second run of this configuration exists. GPU non-determinism can make small differences in any run, paused or not.
- The resumed run looks normal against the 11 other group-F E runs:

| | F/E-b12-s45 (resumed) | other group-F E runs (range) |
|---|---|---|
| loss, step 300 block (before the pause) | 2.370 | 2.068-2.556 |
| loss, step 400 block (crosses the pause) | 1.763 | 1.404-2.169 |
| final train loss | 0.858 | 0.559-1.271 |
| test CER | 0.695 | 0.550-0.751 |

- Group O seed 45 (arm E) has the same init and the same batch-index stream, but different sessions. It is not a replicate, so we do not use it as a check.
- **The pause cannot change a label.** Group F, E vs R: 6 of 12 seeds have d > 0 and 6 have d < 0; WIN or NEG needs 9. Any value of seed 45 leaves the verdict INC. The NULL branch is also out of reach for any seed-45 value: NULL needs the CI inside (−0.03, +0.03), and the CI half-width of about 0.045 comes from the other seeds. C2(E) in group F fails on 6 other seeds without seed 45. Group O was not affected.

## 6. Exploratory notes (not pre-registered)

These are our interpretation. They do not change a label.

> **Our take:** With 12 seeds, the P15-54 gain at 12 sentences (d = +0.088, +0.088, −0.027 on seeds 0-2) does not repeat. The group-F mean is −0.008. The P15-54 gains on seeds 0 and 1 are consistent with seed noise.

> **Our take:** E0 (EMG trunk with a new head) is worse than R in both groups (F −0.093, O −0.071) and has a large seed spread (SD 0.17 in F). E itself gives no measurable gain over R here (mean d ≈ 0). The trunk with a new head (E0) does worse than R. This agrees with the P15-54 "head" reading, but it is not a test of HB2.

> **Our take:** One E0 run is an outlier: group F, seed 51, test CER 0.367 (final train loss 0.175). This is the lowest CER of all 118 runs; the next E0 run in group F is 0.560 (seed 48). E0 has no C2 run (plan 5), so we cannot say whether this run reads the signal or gets this CER through the character prior and a lucky init. In group F, E0 vs R has 9 of 12 seeds with d < 0; this run (d = +0.334) alone puts the CI upper bound above 0 (+0.014), so the verdict is INC, not NEG (section 2). One run is not a finding; it is a reason to look at E0 seed spread in a later plan.

> **Our take:** Deranged E converges to an almost fixed CER near 0.77. This looks like the output prior of the copied EMG character head. Normal E beats that floor by 0.10 only on its better seeds. So E is a high-variance decoder at this data size: some seeds read the signal, some stay near the head prior.

> **Our take:** The two groups agree. The fresh sessions (F) are 2-5 months later and shorter than the P15-54 sessions (O). R is better on F (0.671) than on O (0.719). E changes less (0.680 and 0.713).

## 7. Deviations and open points
- The pause / resume (section 5) is not in the plan. The runner design covers it.
- 9 conditional C2 pairs ran instead of the estimated 7. GPU 8.80 h is inside the 9.1 h allowance and the 11 h cap.
- At the resume, the log printed "C2 margin within ±0.03: 2 more deranged runs" again for three finished seeds (F s43, s44 E; F s44 R). The run counts show no duplicate run (F: 24 E-deranged runs = 12 + 6 × 2; 14 R-deranged runs = 12 + 2). Only the log line repeats.
- `summary.json` (`stability_rules._comment`) cites `amendment-2.md`. This is the P15-54 amendment 2 (inherited from the base config), not a file of this experiment.
- Per-sentence edits stay local (they come from the test sentences). So this analysis checks the labels from the CI values in `summary.json` (match: yes) but does not recompute the two-level bootstrap.
