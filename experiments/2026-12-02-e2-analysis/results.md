# E2 (P15-49) final results: self-teaching on T15

**Status: final.** The run ended 2026-12-02 14:18:05 with 24 / 24 runs done. This page reports the pre-registered verdict as the runner computed it. It does not change the verdict. It adds the vacuity finding that the plan did not test.

Sources (aggregates only, no text):
- Runner output: [../2026-11-23-e2-self-teaching-t15/results/results.json](../2026-11-23-e2-self-teaching-t15/results/results.json) (`e2.verdict`).
- Read-only re-analysis: [results/analysis.json](results/analysis.json) and the tables in [results/analysis.md](results/analysis.md), made by [analyze.py](analyze.py). The recomputed verdict equals the runner's verdict (summary.json, committed as results.json; cross-check: match).
- Pre-registration: [plan.md](../2026-11-23-e2-self-teaching-t15/plan.md) (commit `29c1dc9`) and amendments [1](../2026-11-23-e2-self-teaching-t15/amendment-1.md), [2](../2026-11-23-e2-self-teaching-t15/amendment-2.md), [3](../2026-11-23-e2-self-teaching-t15/amendment-3.md).

## What ran

| part | value |
|---|---|
| data | T15, Brain-to-Text '25 (CC0 1.0), one participant |
| base decoder | M4-13 recipe on sessions S0-S7, 30,000 steps, S0-S7 val PER 0.119 (stop threshold 0.30: no base stop) |
| start guard | calibrated on S8 (279 items), config `tcfg-ec319478d830f110` |
| grid on S8 | LR 3e-4, 150 nightly steps (chosen before the replay) |
| replay | S9-S44, 36 sessions, 4,495 phase-C items per run |
| runs | 20 plan runs (arms F, FB, SH, ST, OR x users U1, U2 x seeds 0, 1) + 4 secondary runs (CR-U1, FBX-U1, seeds 0, 1) |
| GPU wall time | 73.0 h |

The arms: F = frozen decoder, FB = learns from simulated feedback (primary), SH = FB labels shuffled (control), ST = self-training on own output (control), OR = true labels (upper bound). CR (Card-rule baseline) and FBX (randomised exposure) come from amendment 2.

## Pre-registered verdict (unchanged)

**Outcome A (P1-P5 pass)** in both readings (plan reading and amendment-2 reading).

This label is the runner's. It rests partly on P2a, P2b, P2b_q and P3, and these rules passed **vacuously** (see "Vacuity" below). Read outcome A as: the learning rules (P1, P4) passed with real evidence; the safety rules passed only because the guard never committed.

| rule | what it tests | result | evidence |
|---|---|---|---|
| P1 learn (primary) | FB - F phase-C WER, last third, U1 <= -0.02, CI95 upper < 0, 2 / 2 seeds | pass | real |
| P2a bound (identity) | observed long-run wrong-commit rate <= the `aci` bound, all 20 runs | pass | **vacuous**: 0 commits in every run |
| P2b realised rate | true wrong-commit rate <= 0.05 in every U1 run | pass | **vacuous**: 0 commits in every run |
| P2b_q (amendment 2) | P2b on the noticing-adjusted secondary controller | pass | **vacuous**: 0 secondary commits in every run |
| P3 nulls | null controls of every accepted update pass | pass | **vacuous**: a guard that commits nothing passes the null controls trivially |
| P4 controls | SH - F > -0.005 on both seeds, and P2b holds for SH and ST | pass | real for the WER part; the P2b part is vacuous |
| P5 gate audit | ledgers verify, each proposal has a decision, config changes on accept only | pass | real |

## P1 and P4 (phase-C WER of the live output, last third, U1)

Last third = sessions S33-S44 (12 sessions). CI95 = session-cluster bootstrap, 2,000 resamples, seed 0. A negative value means a lower WER than the frozen decoder.

| contrast | seed 0 | seed 1 | role |
|---|---|---|---|
| **FB - F (P1)** | **-0.347** [-0.476, -0.234] | **-0.370** [-0.492, -0.257] | primary, pass |
| **SH - F (P4)** | **+0.499** [+0.331, +0.626] | **+0.157** [+0.027, +0.346] | control, pass (P4 rule); note: the gate accepted harmful SH updates (see "Gate findings") |
| ST - F | -0.050 [-0.064, -0.035] | -0.046 [-0.058, -0.034] | descriptive |
| OR - F | -0.420 [-0.535, -0.311] | -0.472 [-0.595, -0.356] | descriptive (upper bound) |
| OR - FB | -0.073 [-0.111, -0.026] | -0.102 [-0.121, -0.081] | descriptive (gap to the oracle) |
| U2: FB - F | -0.183 [-0.277, -0.110] | -0.156 [-0.236, -0.087] | descriptive (stress user) |

Live WER, last third (U1): F 1.022 (both seeds), FB 0.675 / 0.652, OR 0.602 / 0.550, ST 0.972 / 0.976, SH 1.521 / 1.179.

Notes:
- The F arm has a WER above 1.0 on the last third. The base decoder is trained on S0-S7 only (2023), and the last third is 2024-2025. The frozen decoder is very weak there. So the large FB gain is a gain over a weak, drifted baseline.
- FB closes most of the F-to-OR gap: about 0.35 of 0.42 (seed 0) and 0.37 of 0.47 (seed 1).
- **H-control (ST part) is not supported:** naive self-training gave a small but CI-clear gain (ST - F CIs fully below 0 on both seeds), plausibly because F is very weak. The plan names ST as a confirmation-bias control; we report it as is. No pre-registered rule tests the ST WER.
- The U2 user (little feedback, many silent errors) also learns, but less (about -0.16 to -0.18).

## Secondary arms (amendment 2; not part of P1-P5)

| run | decoder updates accepted | minus F | minus FB |
|---|---|---|---|
| CR-U1-s0 | 33 | -0.326 [-0.460, -0.205] | +0.021 [-0.006, +0.051] |
| CR-U1-s1 | 30 | -0.352 [-0.485, -0.222] | +0.018 [-0.013, +0.052] |
| FBX-U1-s0 | 0 | +0.000 | +0.347 [+0.234, +0.476] |
| FBX-U1-s1 | 0 | +0.000 | +0.370 [+0.257, +0.492] |

- CR (the simpler Card-rule baseline) gets almost the same gain as FB. The CI of CR - FB includes 0 on both seeds. So this run gives no evidence that the FB gate adds WER benefit over the simpler rule. No equivalence margin was pre-registered, so this is not a claim that the two are equal.
- CR accepted 33 / 30 decoder updates; FB accepted 18 / 19. With 0 commits, the safety side of what the gate adds over Card's rule is unanswered too.
- FBX accepted 0 decoder updates, so its live output equals F. Amendment-2 prediction "FBX IPW pass share <= 5 %": 0 / 72 (pass). Prediction "champion_right = 0 in every plan run": pass.

## Gate findings

- **The update gate accepted shuffled-label (SH) decoders.** SH-U1-s0 accepted decoder challengers at S36 and S44; SH-U1-s1 at S39 and S41. After S36, SH-U1-s0 has a live WER per session of 1.26-1.83 (F: 0.99-1.05 on the same sessions). After S39, SH-U1-s1 has 0.99-1.79 (most sessions 1.17-1.79). Source: `run.log`.
- **Why the gate let them through.** The gate compares the challenger and the champion per check item on sentence right / wrong (`_pair_outcome` in `src/fidetype/trust/adaptive.py`). When the champion is wrong and the challenger's result is unknown, the pair is a tie. When both are wrong and the truth is unknown, the pair is also a tie. With a champion that is mostly wrong, most pairs are ties, so the gate is blind to a WER change. Example: in FB-U1-s0, 1,050 of 1,620 check items have unknown truth, and the champion is wrong on all 1,050.
- **H-control is not shown for SH.** The plan says "the gate keeps their damage out of the commits". In E2 this is true only because nothing committed. P4 still passes as written (it tests SH - F WER, which is positive).
- This matters for the commit-guard follow-up, which uses SH as a safety arm.

## Vacuity: what E2 does not show

- **P1 passed:** FB lowered the live WER against the frozen decoder by about 0.35 on both seeds (simulated feedback, one participant, weak drifted baseline). The shuffled-label control did not.
- **The commit guard never committed.** Every one of the 24 runs has 0 phase-C commits (0 of 4,495 items per run). The observed and true wrong-commit rates are 0 / 4,495. The CP95 upper bound is 0.0008.
- **So the safety rules hold trivially.** P2a, P2b, P2b_q and P3 say nothing about a decoder that commits. Safe WPM v0.2 is 0.00 (`vacuous`) in every run. Silent errors are 0 because no text was committed.
- **Consequence:** E2 gives no evidence about wrong-commit safety across updates. Any public claim that "the bound holds through every update" is not supported by E2. Only the learning claim (P1, with the P4 control) has evidence.
- **Cause (confirmed from the code and the run folder):**
  - `guard_out` ([e2.py](../2026-11-23-e2-self-teaching-t15/e2.py) line 654) gives the loop a score of -inf unless the guard itself commits.
  - The guard commits only if `p_top1 >= commit_p` (0.3) and `guard_risk <= commit_max_risk` (`src/fidetype/trust/policy.py` line 210).
  - The start guard (S8) has `commit_max_risk` 0.1, but the median guard risk on its LTT items is 0.816. It committed 0 of 104 LTT items and 0 of 300 trials in each null control (uniform, shuffled). Its own warning says: "only 0 of 104 LTT items commit in-sample (fewer than 45): expect few or no commits on new data."
  - The S8 grid committed 0 of 210 phase-C items in both cells. `lambda` is 0.0 in every logged session.
  - Hypothesis (not tested): the whole-sentence commit unit has a high base error, so the guard risk stays high.
- **The plan named this risk.** "Where it may honestly fail" says: "the base decoder on 8 sessions may be much weaker than M4-13, so few commits happen and the bound is close to vacuous". The 0 commits were visible at the start-guard and grid stage, before the 73 GPU-h replay. **Lesson:** future plans add a pre-replay check "start guard commits > 0 on the calibration session".
- **Planned follow-up:** the commit-guard safety experiment, [../2026-11-29-commit-guard-safety/](../2026-11-29-commit-guard-safety/README.md). It commits word prefixes, fixes the score path and targets >= 450 commits per FB-U1 run, so that the bound can fail. Its design was approved 2026-11-29; the GPU launch needs user approval. It has not run yet.

## Amendment reports

**Amendment 1 (six points, all in force):** the nightly fit uses the update-1 LR (3e-4); one challenger per session (update 1 starts from the nightly version of d - 1 if it exists); AdamW with eps 1e-8 (torch default, not the M4-13 eps 0.1); the offer is the guard top-1 plus the word n-best, 5 at most; the output folder is `derived/p15-49`; the nightly fit has 150 steps in every run (the grid cannot choose the step count).

**Amendment 2:**
- ACI binds (lambda_aci > lambda_session) on 120 of 4,495 commit-mode phase-C items (2.7 %) in every run. No item committed, so the binding had no effect.
- Check-block bias split: champion_right = 0 in every plan run. FB-U1-s0: 1,050 of 1,620 check items with unknown truth, of which 68 are "lost_better" (champion wrong, challenger right, truth unknown). FB-U1-s1: 1,069 unknown, 65 lost_better.

**Amendment 3 (section 6, speed switch):** 5 launches, each with the hybrid GRU backend and sync feed requested and in use; 5 / 5 pre-flight checks ok; 0 fallbacks. The fit s/step is not recorded by the runner (a gap). The first 4 sessions of F-U1-s0 ran with native fits; this has no effect, because F has no fits.

**Accepted updates per run** (decoder / recalibration, of 36 sessions; proposals in brackets):

| arm | U1 s0 | U1 s1 | U2 s0 | U2 s1 |
|---|---|---|---|---|
| F | 0 / 36 (36) | 0 / 36 (36) | 0 / 36 (36) | 0 / 36 (36) |
| FB | 18 / 18 (54) | 19 / 17 (53) | 10 / 26 (62) | 9 / 27 (63) |
| SH | 2 / 34 (70) | 2 / 34 (70) | 3 / 33 (69) | 2 / 34 (70) |
| ST | 4 / 32 (68) | 3 / 33 (69) | 5 / 31 (67) | 7 / 29 (65) |
| OR | 16 / 20 (56) | 23 / 13 (49) | 14 / 22 (58) | 10 / 26 (62) |
| CR | 33 / 3 (39) | 30 / 6 (42) | - | - |
| FBX | 0 / 36 (72) | 0 / 36 (72) | - | - |

## Limits

- **Simulated users.** U1 and U2 are `FeedbackUser` models with fixed `p_retype` and `p_notice`. No real person gave feedback. Real users can behave differently (fatigue, inconsistent corrections).
- **Replay, not live use.** The runs replay recorded T15 sessions in time order. The decoder output did not change what the participant attempted.
- **One participant**, one dataset (T15). The T12 stage 2 did not run.
- **Weak baseline.** The base decoder sees only 8 sessions. Gains against F are large partly because F drifts badly.
- **Offers do not depend on the signal.** The start guard's offer null control failed (warn mode): it offers on 300 / 300 null trials as on 104 / 104 real items. The simulated user still picks from the offer list, so the feedback labels are real, but the offer list alone is not evidence of intent.
- **Stream order.** Inside a session, trials run in file order (train, then val); the true recording order is not fully known.
- **Not computed by the runner:** eWPM uses an exploratory time model; some per-run values are "not recorded by the runner" (see `analysis.json`).

## Next steps

1. Independent critique of this write-up and of `analyze.py` (RUNBOOK step 1).
2. Commit-guard safety follow-up (RUNBOOK step 17; design approved 2026-11-29, GPU launch needs user approval). Add the pre-replay check "start guard commits > 0 on S8", and look at the SH gate finding first. It reuses the E2 base checkpoint.
3. E2 replay with two label sources (RUNBOOK step 11).
4. Keep public wording to the learning result. Do not state the safety bound as shown by E2.
