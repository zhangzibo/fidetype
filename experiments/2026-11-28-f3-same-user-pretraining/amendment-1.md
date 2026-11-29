---
title: Same-user pretraining (Plan A) - amendment 1 (runner choices where plan.md is not exact)
type: experiment-plan-amendment
task: follow-up to P15-54 (gap 219)
amends: plan.md (pre-registration d7b699b); plan.md and same_user_rules.py are not changed
updated: 2026-11-28
---

# Amendment 1 to the same-user pretraining pre-registration (before any GPU run)

**Date:** 2026-11-28. **Status:** written with the runner (`f3su.py`), **before any GPU run, before any training and before any test sentence was decoded.** The user approved the GPU run on 2026-11-28. Stage 0 (CPU) ran once: it wrote `results/session_roles.json` (dates, trial counts, roles, counts of removed and overlapping trials, frames per character). No neural value was looked at. No model was trained on the real data. The CPU dry run used source sessions only, with 4-6 training steps (plan 12).

**Scope.** This file records the places where plan.md does not fix one exact choice, and the choice the runner makes. No arm, budget, seed, LR, step count, split, rule, cap or label changes. Where this file and plan.md disagree, plan.md wins; there is no known disagreement.

| # | where | ambiguity | choice |
|---|---|---|---|
| 1 | 10, 12 | output folder | `C:\Users\zhang\bci-data\derived\f3-same-user` (the name in plan 10). The runner refuses every other folder under `derived`. |
| 2 | 6 (PD) | "a derangement over all source trials of the track": before or after the removal of trials whose text equals a test sentence | **after** the removal: over the kept source trials, in date order, then trial order. Then P and PD have the same neural data and the same text set (plan 6). Stage 0 found 0 removed trials on both tracks, so the two readings give the same set. |
| 3 | 8 (C2 need) | PD-d serves two controls: C2\*(P) (against **P** normal) and C2(PD) (against **PD** normal). The extra-pair trigger names one normal CER | 2 more PD-d runs if the first PD-d run is within ±0.03 of the need of **either** control. Every deranged run of one seed and index j uses the same labels in every arm (RNG `[seed, 77 + j]`). R-d triggers on R normal, P-d on P normal. |
| 4 | 7.1 (S4), 9 | which runs are "paired" for the P cell | the P cell uses v(P, R) and v(P, PD), so it is `P-unstable` if **any** R, P or PD normal run of the cell (any seed) did not train. The PD arm label (v(PD, R)) is `unstable` if any R or PD normal run did not train. |
| 5 | 9 | C1 for the PD arm label | C1(PD) from the PD normal runs (the same C1 rule as P). |
| 6 | 7.1 | exit code of "stop: pretraining" | exit code **5** with a `STOPPED` marker (the stop class of the GPU queue). `pretrain.json` is still written (and, in the result folder, copied to `results/`), so the failure is visible. |
| 7 | 11 | what counts for the track-F cap (8 h) | GPU wall time of the track-F pretraining (P-F, PD-F) **plus** the track-F target runs, as in the plan 11 table (track F with allowances: 68,750 steps including its 20,000 pretraining steps). The cap is checked before each track-F target run, re-seed attempt and extra C2 run that has not started. Pretraining runs check only the total cap (20 h). Time between parts (summary, gate checks) counts for the total only. |
| 8 | 6 | batch order of P and PD pretraining | the same RNG keys for P and PD (init seed 0, batch key `[0, 61, step]` as P15-54 P): the same batches, augmentation and dropout; only the labels differ. Tracks F and O use the same keys on different pools. |
| 9 | 7 | batch order of target runs | the P15-54 stage-2 key `[seed, budget, j code, 2]` (f3s.target_run, unchanged): R, P and PD of one slot see the same batches (paired). Re-seed attempts add the attempt index (S3). |
| 10 | 4.2 | "source trials whose text equals the text of any test sentence of the track" | a test sentence = one of the last 10 trials of a test session of the same track. Train-pool overlap with the test sentences is counted, not removed (as P15-54). |
| 11 | 9 | a cell with a missing run (cap) or a missing conditional C2 run | the cell gets no label (`not run (cap)` / `incomplete control`); `primary`, `HA2` or `HA3` that need it are `not run (cap)`; `agree` is null. |
| 12 | 8 | secondary rule, ⌈2N/3⌉ | 4 of 5 seeds; the P15-54 `win` function with `seed_ci_min = 4`. It does not enter the labels. |
| 13 | 12 | gate 1 content | `results/pretrain.json` holds, per pretraining run: source sessions, last source date, trials, removed trials, steps, final train loss (last 100 steps), label-prior loss, S2 flag, loss curve, SHA-256 of `final.pt`. No time stamp. |
| 14 | runner policy (not a plan rule) | an `all` run without a GPU | refused (exit code 2) unless `--allow-cpu`. A smoke run must use `--device cpu` and another folder. |
| 15 | runner policy (not a plan rule) | the live training viewer | `launch.py` writes `viewer.json` once in the output folder before the start (`tools/live_view/register.py`, as Plan B): 7 stages, 154 planned runs (4 pretraining + 60 track F + 90 track O). A failed write never stops the launch. It changes no run. |
| 16 | runner policy (not a plan rule) | how the run starts | through the GPU queue entry `f3-same-user` (after Plan B, `approved: false` until the user sets it after E2 ends), or by hand with `launch.py`. The queue lists both gate files. |

## Observation from stage 0 (descriptive; no change)
- Frames per character of the train pools (10 ms frames): track F **81.87** (budget 3) and **83.75** (budget 12); track O **92.4**, **93.32**, **95.09** (budgets 3, 12, 24). Source pools: track F 111.5, track O 168.81. The plan (7.1, S1) says "b is not re-derived". The runner keeps **b = 9.6** for every new head. This is recorded here before any training, so the choice is not made after a look.
- Overlap (test sentences whose text is in the train pool): 0 on track F (both budgets); track O 0, 0 and **1** (budget 24). Counted, not removed (point 10).
- Removed source trials: 0 on both tracks (539 kept on F, 162 on O).

## Decisions still open before the GPU run (user)
- Set `approved: true` on the `f3-same-user` queue entry. Only after the E2 job ends and after Plan B (`p15-70-emg-seeds`). Plan A then takes about 14.4 GPU h (17.0 h with allowances).
- The runner stops twice by design (exit code 4): after stage 0 (already passed once `results/session_roles.json` is on `origin/main`) and after pretraining, until `results/pretrain.json` is committed and pushed. Then requeue.
- No open plan choice remains. A pretraining run that fails S2 stops the job (exit code 5) and needs a new amendment.

## What the CPU dry run proved (no test session read)
- Stand-in tracks from source sessions only: track F stand-in test 2022-10-18 and 2022-10-25 (source 2022-09-29, 2022-10-06); track O stand-in test 2022-05-25 and 2022-06-01 (source 2022-05-18, 2022-05-23). The runner raises if a smoke target run uses a real test session of either track.
- An uninterrupted real-data dry run (2026-11-29, CPU, 2 threads, seed 30 only, 6 pretraining and 4 target steps, crop 100 frames) ran every stage to `ALL DONE` with exit code 0 in about 10 min: 4 pretraining runs, all 30 target run types of both tracks and the summary with labels. Its numbers are not results.
- Exact stop and resume is proved by the CPU test `test_end_to_end_stop_resume_exact` (synthetic data): a run that is stopped by the stop file inside pretraining and target runs, then resumed, gives the same records as an uninterrupted run (every `result.json`, every pretraining `DONE.json`, `pretrain.json` and `summary.json`, without time fields).
