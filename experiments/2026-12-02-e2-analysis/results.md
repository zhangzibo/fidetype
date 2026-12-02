# E2 (P15-49) final results: self-teaching on T15

**Status: final.** The run ended 2026-12-02 14:18:05 with 24 / 24 runs done. This page reports the pre-registered verdict as the runner computed it. It does not change the verdict. It adds the vacuity finding that the plan did not test.

Sources (aggregates only, no text):
- Runner output: [../2026-11-23-e2-self-teaching-t15/results/results.json](../2026-11-23-e2-self-teaching-t15/results/results.json) (`e2.verdict`).
- Read-only re-analysis: [results/analysis.json](results/analysis.json) and the tables in [results/analysis.md](results/analysis.md), made by [analyze.py](analyze.py). The recomputed verdict equals the runner's `summary.json` (cross-check: match).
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
| **SH - F (P4)** | **+0.499** [+0.331, +0.626] | **+0.157** [+0.027, +0.346] | control, pass (shuffled labels do not "learn"; they make WER worse) |
| ST - F | -0.050 [-0.064, -0.035] | -0.046 [-0.058, -0.034] | descriptive |
| OR - F | -0.420 [-0.535, -0.311] | -0.472 [-0.595, -0.356] | descriptive (upper bound) |
| OR - FB | -0.073 [-0.111, -0.026] | -0.102 [-0.121, -0.081] | descriptive (gap to the oracle) |
| U2: FB - F | -0.183 [-0.277, -0.110] | -0.157 [-0.236, -0.087] | descriptive (stress user) |

Live WER, last third (U1): F 1.022 (both seeds), FB 0.675 / 0.652, OR 0.602 / 0.550, ST 0.972 / 0.976, SH 1.521 / 1.179.

Notes:
- The F arm has a WER above 1.0 on the last third. The base decoder is trained on S0-S7 only (2023), and the last third is 2024-2025. The frozen decoder is very weak there. So the large FB gain is a gain over a weak, drifted baseline.
- FB closes most of the F-to-OR gap: about 0.35 of 0.42 (seed 0) and 0.37 of 0.47 (seed 1).
- ST improves a little (about -0.05). This is smaller than FB and the plan names ST as a confirmation-bias control. We report it as is.
- The U2 user (little feedback, many silent errors) also learns, but less (about -0.16 to -0.18).

## Secondary arms (amendment 2; not part of P1-P5)

| run | decoder updates accepted | minus F | minus FB |
|---|---|---|---|
| CR-U1-s0 | 33 | -0.326 [-0.460, -0.205] | +0.021 [-0.006, +0.051] |
| CR-U1-s1 | 30 | -0.352 [-0.485, -0.222] | +0.018 [-0.013, +0.052] |
| FBX-U1-s0 | 0 | +0.000 | +0.347 [+0.234, +0.476] |
| FBX-U1-s1 | 0 | +0.000 | +0.370 [+0.257, +0.492] |

- CR (the simpler Card-rule baseline) gets almost the same gain as FB. The CI of CR - FB includes 0 on both seeds. So this run gives no evidence that the FB gate adds WER benefit over the simpler rule.
- FBX accepted 0 decoder updates, so its live output equals F. Amendment-2 prediction "FBX IPW pass share <= 5 %": 0 / 72 (pass). Prediction "champion_right = 0 in every plan run": pass.

## Vacuity: what E2 does not show

- **The self-teaching worked.** FB lowered the live WER by about 0.35 against the frozen decoder, on both seeds. The shuffled-label control did not.
- **The commit guard never committed.** Every one of the 24 runs has 0 phase-C commits (0 of 4,495 items per run). The observed and true wrong-commit rates are 0 / 4,495. The CP95 upper bound is 0.0008.
- **So the safety rules hold trivially.** P2a, P2b, P2b_q and P3 say nothing about a decoder that commits. Safe WPM v0.2 is 0.00 (`vacuous`) in every run. Silent errors are 0 because no text was committed.
- **Consequence:** E2 gives no evidence about wrong-commit safety across updates. Any public claim that "the bound holds through every update" is not supported by E2. Only the learning claim (P1, with the P4 control) has evidence.
- Likely cause, from the follow-up design: the E2 score path gives the loop a score of -inf unless the start guard already commits, and the whole-sentence commit unit has a high base error.
- **Planned follow-up:** the commit-guard safety experiment, [../2026-11-29-commit-guard-safety/](../2026-11-29-commit-guard-safety/README.md). It commits word prefixes, fixes the score path and targets >= 450 commits per FB-U1 run, so that the bound can fail. It is pre-registered and not run yet.

## Limits

- **Simulated users.** U1 and U2 are `FeedbackUser` models with fixed `p_retype` and `p_notice`. No real person gave feedback. Real users can behave differently (fatigue, inconsistent corrections).
- **Replay, not live use.** The runs replay recorded T15 sessions in time order. The decoder output did not change what the participant attempted.
- **One participant**, one dataset (T15). The T12 stage 2 did not run.
- **Weak baseline.** The base decoder sees only 8 sessions. Gains against F are large partly because F drifts badly.
- **Stream order.** Inside a session, trials run in file order (train, then val); the true recording order is not fully known.
- **Not computed by the runner:** eWPM uses an exploratory time model; some per-run values are "not recorded by the runner" (see `analysis.json`).

## Next steps

1. Independent critique of this write-up and of `analyze.py` (RUNBOOK step 1).
2. Commit-guard safety follow-up (RUNBOOK step 17; needs user approval). It reuses the E2 base checkpoint.
3. E2 replay with two label sources (RUNBOOK step 11).
4. Keep public wording to the learning result. Do not state the safety bound as shown by E2.
