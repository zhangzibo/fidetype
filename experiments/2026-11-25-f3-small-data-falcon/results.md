---
title: P15-54 F3 at small data (FALCON H2-style few-shot, per-session input layers) - results
type: experiment
task: P15-54 (gap 219)
updated: 2026-11-28
---

# P15-54: F3 at small data on FALCON H2 (results)

Pre-registration: [plan.md](plan.md) (`19ec6c5`). Amendments, both written before any GPU run: [amendment-1.md](amendment-1.md) (`4d31f8e`: session-role fallback, core budgets {3, 12, 24}, outcome details 3.18) and [amendment-2.md](amendment-2.md) (`cfbd128`: stability rules S1-S4 and the val-only pilot). Runner: [f3s.py](f3s.py), [config.json](config.json). Gates: [results/session_roles.json](results/session_roles.json) (`83da5d1`), [results/selection.json](results/selection.json) (`ea1c834`), [results/selection-ext.json](results/selection-ext.json) (`64be04c`). Aggregates: [results/summary.json](results/summary.json). Weights, logs, per-sentence outputs and caches stay local in `C:\Users\zhang\bci-data\derived\p15-54\`.

## Short answer
- **Pre-registered outcome: "none (C2 partly invalid)".** No outcome label of plan 9 applies. This is the fallback label of amendment 1, 3.18.
- **No pretrained trunk from another person, another body signal or another species gave a valid gain over training from scratch** at 3, 12 or 24 sentences per session. H1 (E, wrist EMG), H2 (I, T15 speech implant) and H4 (M, monkey motor cortex) fail.
- E beats R at 3 sentences per session (and at 6, an extended budget) by the plan's win rule. That win is **not valid**: the label-deranged control C2 fails for E at 3 on all 3 seeds.
- The monkey trunk **costs** accuracy: R beats M at 12 and 24 (neg(M) passes). The T15 trunk costs accuracy at 12 (one budget only, so neg(I) fails).
- Same-user pretraining with permuted electrodes (arm P, an upper bound) beats R at every core budget by a large margin (mean CER 0.295 vs 0.704 at 12).
- The from-scratch model with per-session input layers **reads the signal** at 12 and 24 sentences per session: C2 passes for R on all seeds at both budgets.
- Every one of the 138 stage-2 runs trained (rule S2). No re-seed was used. The pilot showed S1 removes the stuck mode at H2 scale (S1 on: 0 of 10 untrained; off: 3 of 10).
- GPU use: **14.052 h** main run + **0.724 h** pilot. No cap was reached.

## Why the label is "none (C2 partly invalid)" (rules recomputed independently)
All rule values were recomputed from the 138 per-run `result.json` files with separate code (own paired bootstrap, 10,000 resamples; run with bootstrap seeds 0, 1 and 2). The stored pooled CERs equal the values recomputed from the per-sentence edit counts in every run. The S2 flag recomputed from `final_train_loss` and `prior_loss` matches in every run. The set of passing wins, every C2 cell and the outcome match `summary.json` exactly, for all three bootstrap seeds.

**Check C2** (plan 8): a label-deranged run (every train sentence gets the text of another train trial) must have a test CER ≥ max(0.75, normal CER + 0.10) on **every** seed. If the first deranged run is within ±0.03 of that need, 2 more deranged runs are made; then the mean must meet the need and ≥ 2 of 3 runs must meet it. C2 shows that the model reads the neural signal and does not only output the label prior.

Walk through the outcome table (plan 9, amendment 1 3.18, amendment 2 S4):

| Label | Condition | Status here | Applies? |
|---|---|---|---|
| A-trunk / A-head / A-text | H1 passes | H1: valid wins of E at 0 of {3, 12, 24} (win at 3, but C2(E, 3) fails) | no |
| I-only | H2 passes, H1 fails | H2: 0 valid wins (no plan win at any core budget) | no |
| M-only / M-also | H4 passes | H4: 0 valid wins | no |
| C | neg(E) or neg(I) | neg(E): 0 budgets; neg(I): 1 budget (12) of the 2 needed | no |
| N | a would-be winner (E, I or M with a win over R at ≥ 2 core budgets) fails C2 at ≥ 2 core budgets, **or** no C2-tested arm passes C2 at 24 | no would-be winner (E has a win at 1 core budget); E, I and R pass C2 at 24 | no |
| D | no H passes, **no neg passes**, and C2 at 24 passes for every C2-tested arm (E, I, M) | **neg(M) passes** (R beats M at 12 and 24); **C2(M, 24) fails** (seed 2) | no (two reasons) |
| fallback | no label applies | | **"none (C2 partly invalid)"** |

- **Which cells make C2 invalid for the label:** M at 24 (seed 2: deranged 0.818 < need 0.860), which blocks D. C2 also fails for every arm at 3 and 12 (E, I, M), which is why the E win at 3 is not valid.
- **The runner applied the rules as written.** We found no misapplication. The conditional deranged pairs were triggered exactly where the deranged CER was within 0.03 of the need (6 pairs: E 12 s2, E 24 s1, E 24 s2, I 12 s1, M 12 s1, M 12 s2; no other seed was within 0.03).
- **Label name vs cause.** The fallback text says "C2 partly invalid". D is also blocked by neg(M), and the outcome table has no label for negative transfer of M (label C covers only E and I). So the label text names one of the two causes only. This is a coverage gap of the pre-registered table, not a runner error.
- **Secondary as-is analysis** (plan rules on attempt 0, no "trained" requirement): the same label. `agrees_with_primary` is true, because every attempt 0 trained.

## Test CER per arm and budget (primary readout)
Test = last 10 trials of each of the 5 test sessions (2022-06-03, 06-06, 06-13, 06-15, 06-22): 50 sentences. Pooled CER, greedy CTC, no LM, final step. Budget = train sentences per session (the first n trials; 5 sessions, so the total is 5 n). Values are rounded to 3 decimals from `summary.json`. Every cell: 3 seeds, **3 of 3 runs trained** (S2), 0 re-seeds (S3), no untrained run in any win (S4).

| Arm | 3 (seeds 0 / 1 / 2) | 6 (ext.) | 12 | 24 |
|---|---|---|---|---|
| **R** (from scratch) | **0.822** (0.830 / 0.797 / 0.840) | **0.811** (0.819 / 0.813 / 0.800) | **0.704** (0.716 / 0.701 / 0.693) | **0.325** (0.351 / 0.321 / 0.303) |
| **E** (wrist-EMG trunk + head) | **0.773** (0.759 / 0.786 / 0.775) | **0.766** (0.746 / 0.769 / 0.784) | **0.654** (0.629 / 0.614 / 0.721) | **0.338** (0.308 / 0.359 / 0.347) |
| **E0** (EMG trunk, new head) | 0.912 (0.943 / 0.858 / 0.936) | 0.886 (0.914 / 0.870 / 0.873) | 0.648 (0.713 / 0.762 / 0.468) | 0.250 (0.206 / 0.353 / 0.191) |
| **I** (T15 speech trunk) | 0.815 (0.823 / 0.790 / 0.833) | 0.818 (0.844 / 0.797 / 0.813) | 0.831 (0.789 / 0.847 / 0.858) | 0.432 (0.407 / 0.618 / 0.271) |
| M (monkey trunk, ext.) | 0.834 (0.827 / 0.829 / 0.845) | - | 0.778 (0.779 / 0.775 / 0.778) | 0.572 (0.444 / 0.513 / 0.760) |
| T (text-only trunk, ext.) | 0.831 (0.825 / 0.774 / 0.892) | - | 0.794 (0.806 / 0.786 / 0.789) | 0.739 (0.721 / 0.750 / 0.745) |
| P (same user, permuted electrodes, ext.) | 0.782 (0.805 / 0.747 / 0.794) | - | 0.295 (0.262 / 0.293 / 0.329) | 0.188 (0.172 / 0.195 / 0.196) |
| X-R (R, shared stem, ext.) | 0.960 (0.957 / 0.960 / 0.961) | - | 0.856 (0.869 / 0.828 / 0.872) | 0.561 (0.511 / 0.533 / 0.638) |
| X-E (E, shared stem, ext.) | 0.878 (0.872 / 0.870 / 0.892) | - | 0.792 (0.783 / 0.804 / 0.789) | 0.730 (0.728 / 0.733 / 0.729) |

FALCON-style mean WER (no LM) is 0.965-1.033 for every arm at budgets 3-12, except P at 12 (0.775). At 24 it is 0.842 (R), 0.906 (E), 0.754 (E0), 0.886 (I) and 0.649 (P). These numbers are not comparable with the FALCON leaderboard (other sessions, our own test split, no LM).

## Wins (plan 8: d = CER of B − CER of A per seed; pass if d > 0 on all 3 seeds and the CI95 is above 0 on ≥ 2 seeds)
| Comparison | 3 | 6 (ext.) | 12 | 24 |
|---|---|---|---|---|
| E vs R | **pass** (+0.072 / +0.010 / +0.065; CI above 0 on 2) | **pass** (+0.072 / +0.044 / +0.016; 3) | fail (+0.088 / +0.088 / −0.027) | fail (+0.043 / −0.039 / −0.044) |
| E0 vs R | fail (−0.112 / −0.061 / −0.096) | fail (−0.095 / −0.057 / −0.073) | fail (+0.004 / −0.061 / +0.225) | fail (+0.145 / −0.032 / +0.112) |
| I vs R | fail (+0.007 / +0.007 / +0.007; CI above 0 on 0) | fail | fail (−0.073 / −0.145 / −0.164) | fail (−0.056 / −0.297 / +0.032) |
| M vs R | fail (+0.003 / −0.033 / −0.005) | - | fail (−0.063 / −0.074 / −0.085) | fail (−0.093 / −0.192 / −0.457) |
| P vs R | **pass** (+0.025 / +0.049 / +0.046) | - | **pass** (+0.455 / +0.408 / +0.364) | **pass** (+0.179 / +0.126 / +0.107) |
| X-R vs R, X-E vs R, T vs R | fail at every budget; X-R and X-E are worse than R on every seed | | | |
| **neg:** R vs I | fail | - | **pass** (+0.073 / +0.145 / +0.164) | fail (+0.056 / +0.297 / −0.032) |
| **neg:** R vs M | fail | - | **pass** (+0.063 / +0.074 / +0.085) | **pass** (+0.093 / +0.192 / +0.457) |
| **neg:** R vs E | fail | - | fail | fail |
| E vs T (H5 input) | fail | - | pass | pass |

H3 and H5 are not evaluated (they need a budget where H1 has a valid win). No win has an untrained run in it (`untrained_confounded_wins` is empty).

## Controls
### C2 (label-deranged runs, test CER)
| Arm, budget | Seed 0: deranged / need | Seed 1 | Seed 2 | C2 |
|---|---|---|---|---|
| E, 3 | 0.793 / 0.859 | 0.807 / 0.886 | 0.795 / 0.875 | fail (0 of 3) |
| E, 12 | 0.813 / 0.750 | 0.785 / 0.750 | mean 0.798 (0.791, 0.806, 0.797) / 0.821 | fail (2 of 3) |
| E, 24 | 0.819 / 0.750 | mean 0.775 (0.769, 0.777, 0.780) / 0.750 | mean 0.769 (0.772, 0.760, 0.776) / 0.750 | **pass** |
| I, 3 | 0.835 / 0.923 | 0.859 / 0.890 | 0.865 / 0.933 | fail (0 of 3) |
| I, 12 | 0.811 / 0.889 | mean 0.902 (0.956, 0.845, 0.904) / 0.947 | 0.847 / 0.958 | fail (0 of 3) |
| I, 24 | 0.845 / 0.750 | 0.819 / 0.750 | 0.793 / 0.750 | **pass** |
| M, 3 | 0.841 / 0.927 | 0.840 / 0.929 | 0.828 / 0.945 | fail (0 of 3) |
| M, 12 | 0.841 / 0.879 | mean 0.835 (0.855, 0.848, 0.801) / 0.875 | mean 0.858 (0.863, 0.864, 0.847) / 0.878 | fail (0 of 3) |
| M, 24 | 0.848 / 0.750 | 0.834 / 0.750 | 0.818 / 0.860 | **fail** (2 of 3) |
| R, 12 (ext.) | 0.983 / 0.816 | 0.985 / 0.801 | 0.961 / 0.793 | **pass** |
| R, 24 | 0.993 / 0.750 | 0.979 / 0.750 | 0.987 / 0.750 | **pass** |

- reads(R, 24) passes and reads(R, 12) passes (plan 9 design check).
- At budget 3, every deranged run of E, I and M is within −0.017 to +0.069 of its own normal run (need: +0.10 or more). The decoders at 3 sentences per session output mostly the label prior.

### C1 (time-shuffled test input, for normal runs with CER ≤ 0.70)
27 normal runs apply. 26 pass (shuffled CER 0.857-0.977). One fails: R at 24, seed 2 (CER 0.303, shuffled 0.844 < 0.85). C1 of R is not part of any pre-registered rule (C1 applies to the winning arm A of a valid win). It has no effect on the outcome.

## Stability record (amendment 2)
| Part | Slots | Attempt 0 untrained | Re-seeds used | Never trained |
|---|---|---|---|---|
| Normal R, E, E0, I (budgets 3, 6, 12, 24; 3 seeds) | 48 | 0 | 0 | 0 |
| Deranged E (15), I (11), R (6: at 12 and 24) | 32 | 0 | 0 | 0 |
| Normal M, T, P, X-R, X-E (budgets 3, 12, 24; 3 seeds) | 45 | 0 | 0 | 0 |
| Deranged M | 13 | 0 | 0 | 0 |
| **Total** | **138** | **0** | **0** | **0** |

Stage 1 and stage 1-ext: all 8 cells trained on attempt 0. Chosen LR 1e-3 for R, E, I and M (lower val CER in every arm).

### Pilot (val sessions only, arm R, budget 12, stop at step 400, seeds 20-24, LR 3e-4 and 1e-3)
| Blank bias | Runs | Did not train (S2) | Train loss, steps 301-400 | Val CER at step 400 |
|---|---|---|---|---|
| **on** (S1, b = 9.6) | 10 | **0** | 2.300-2.703 | 0.906-1.000 |
| off (plan init) | 10 | **3** (seed 23 at both LRs: 105.219, 106.679; seed 24 at 1e-3: 4.341) | 0.504-3.540 for the 7 that trained | 0.817-0.895 (trained), 0.839-0.858 (untrained) |

Pre-registered reading: fewer than 3 of 10 S1 runs untrained → **go**. Pilot GPU time: 0.724 h (own clock, cap 1.5 h).

## Run integrity and compute
- GPU clock (`gpu_clock.json`): **50,588.1 s = 14.052 h** over 3 launches (2026-11-27 22:47:59 to 2026-11-28 12:53:35). The two gaps between launches are the commit gates for `selection.json` and `selection-ext.json`. Pilot: 2,604.6 s (0.724 h). Total with the pilot: about 14.78 GPU h.
- The core ended at GPU clock 6.86 h (cap 9 h). The total stayed below the 20 h cap. No run was cut by a cap.
- Pretraining: I 10,000 steps (8,065 T15 train trials, 45 sessions, blank bias 7.9); M 10,000 steps (M1-A 4 sessions, MC_Maze, MC_RTT); P 10,000 steps (312 trials of 13 source sessions, 0 removed for text overlap). 0 skipped (non-finite) steps in every pretraining and every run.
- Stage-0 overlap (counts only, plan 4.3): 1 test sentence has a text that also occurs in the train pool at budget 24; 0 at budgets 3, 6 and 12.
- Run order and gates worked as planned: `selection.json` and `selection-ext.json` were committed and pushed before stage 2 and the extended stage read any test number.

### Retrospective CPU smoke2 check (2026-12-16, passed on resume)

The full smoke2 check was still outstanding when the pilot and main run began. The retry used the runner, configuration and four imported experiment files verified against `0f1562c`, PyTorch 2.9.1+cpu, one thread and the default smoke settings in a temporary workspace. It reused prepared derived caches. It did not repeat raw preparation. An initial bootstrap could not load the CPU package and exited before entering the runner.

The monitored retry completed the smoke pilot, I pretraining and core selection. At 215.8 s the memory guard requested a pause with 6.761 GiB free. The runner saved `latest.pt` at step 3 of `s2/I-b3-s0-d0` and exited 3 at 217.3 s. The monitor had measured the launcher’s memory. After switching the monitor to the Python worker, the unchanged runner logged a resume at that same step. It finished in another 235.9 s with peak worker memory 2.964 GiB, exit 0, `ALL DONE`, a `DONE` marker and summary status `done`. All 42 distinct stage-2 runs completed on attempt 0 at three steps each (19 core, 23 extended).

The smoke summary returned **N** because no arm passed C2 at 24. This checks execution through the outcome rules. Cropped inputs, three steps, one stage-2 seed, disabled commit gates and the smoke training margin cannot establish model quality or exercise the real re-seed rule. The check came after the main run and cannot satisfy the original pre-launch timing. The main outcome **none (C2 partly invalid)** stands.

## What this means for F3 ("small-data adaptation from cross-body pretraining")
**What the result says (facts):**
- In the regime where the literature predicts a transfer gain (< 200 target sentences, trainable per-session input layers; [Levin et al. 2026](../../wiki/sources/levin-cross-brain-transfer.md)), no trunk from another body signal (E), another person and task (I) or another species (M) gave a valid gain over from-scratch training at 15, 60 or 120 train sentences in total.
- At 3 sentences per session no arm passes C2. So no valid transfer test is possible at the FALCON few-shot point with this model.
- The only large gain comes from more data of **the same person** (P).

> **Our take:** For the two core transfer arms (E and I), the evidence has the shape of outcome D: no H passes, neg(E) and neg(I) fail, and C2 at 24 passes for both. The label is not D only because of the extended arm M (negative transfer, and C2 fails on one seed at 24). We do not relabel. The pre-registered label stays "none (C2 partly invalid)".

> **Our take:** The E win at 3 and 6 looks like an output-prior effect, not trunk transfer. Evidence: (1) E's deranged runs at 3 (0.793 / 0.807 / 0.795) are about as good as R's normal runs (0.830 / 0.797 / 0.840), so the copied character head alone explains most of E's lead; (2) E0 (same EMG trunk, new head) is worse than R at 3 and 6 on every seed. This is the "A-head" pattern of plan 9, but H1 did not pass, so that label is not formally reached.

> **Our take:** The per-session input layer is the part of the design that matters most here. X-R and X-E (one shared stem, the old E1a design) are worse than R on every seed at every budget, and R with per-session layers reads the signal at 60 train sentences (C2 passes). This agrees with Levin et al. 2026 and supports the plan's diagnosis of the earlier minutes-scale failures.

> **Our take:** For a product, the useful direction is "pretrain on earlier sessions of the same user" (P: 0.295 at 12 vs 0.704 for R), not "pretrain on another body signal". P has no C2 runs (not planned), so its gains are descriptive.

**What the result does NOT mean:**
- It does not show that F3 is false in general. It is one target person (T5), one task (attempted handwriting), 50 test sentences, 3 seeds, no LM and short schedules (500-1,100 steps).
- It does not test a licence-clean EMG trunk, or an EMG trunk pretrained with per-session layers. E and T come from checkpoints pretrained with a shared stem (plan 13 asymmetry).
- It is not comparable with the FALCON leaderboard or with Chen et al. 2026 ([source](../../wiki/sources/chen-falcon-h2-fewshot.md)): other sessions, our own split, CER without an LM.
- It does not separate cross-person from cross-modality effects. Every arm except P differs from the target in person (E: person and signal; I: person and task; M: species and task).
- E, E0, T and X-E weights are research only (emg2qwerty-derived, CC BY-NC-SA 4.0). They cannot ship. R, I, M and P are on the clean track.

## Limits
- At 3 and 12 sentences per session, C2 fails for E, I and M. So "no gain" at those budgets is partly "no valid test".
- 50 test sentences and 3 seeds. Seed spread is large at 12 and 24 (for example E0 at 12: 0.468-0.762; I at 24: 0.271-0.618). A real gain of a few CER points may not pass.
- The blank-bias value b = 9.6 was set from the val sessions only; it was not checked on test data (amendment 2, 9).
- The pilot shows S1 runs were slower early: at step 400 they had a higher val CER (0.906-1.000) than the bias-off runs that trained (0.817-0.895). This is descriptive. Whether S1 costs final accuracy on the short budget-3 schedule (500 steps) is not tested.
- The M pretraining uses 3 small NHP datasets and a regression task. A larger or sentence-level NHP corpus may behave differently.

## Proposed follow-ups (new gaps; the gap owner decides)
| Proposed gap | Why | Done when |
|---|---|---|
| F3 outcome-table coverage for future plans | The table has no label for neg(M) or for "core arms meet D, an extended arm blocks it"; the fallback text names only C2 | A rule note (or the next F3 pre-registration) defines a label for neg of every tested arm and reports D for the core arms and for all arms separately; a CPU test enumerates all H / neg / C2 combinations and each maps to a named label |
| EMG trunk with per-session input layers | E and T were pretrained with a shared stem; this asymmetry favours I, M and P | An EMG trunk pretrained with per-session input layers (research track, local only) runs E and E0 vs R at {3, 12, 24} with C2, 3+ seeds, under a new pre-registration |
| Same-user pretraining as the calibration path (P with controls) | P is the only large gain; it has no C2 runs | A pre-registered P run with C2 at {3, 12, 24}, 3+ seeds, and a time-ordered source/target split, reports whether P's gain is valid |
| S1 ablation at full schedules (val only) | The pilot shows slower early learning with S1 at step 400 | A val-only comparison S1 on / off at budgets 3, 12 and 24 with full schedules, 5 seeds, reports the trained rate and the val CER |
| More seeds for E vs R at 12 | E wins on seeds 0 and 1 by +0.088 and loses on seed 2; C2(E, 12) fails on seed 2 only | A pre-registered rerun with 5+ seeds at budget 12 gives a win/no-win verdict with C2 |

> **Our take:** The open low-data-recipe gap (gap 120, P15-33) needs a decision. Plan 9 says that reads(R, 24) plus a pass at 12 meets its done-when. Both pass here. The roadmap's done-when for gap 120 is worded for the Willett E1a setup (30 min, rerun of E1a H1-H4). The gap owner must decide whether this result closes it or only gives evidence.
