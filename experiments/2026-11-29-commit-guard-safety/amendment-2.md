---
title: Commit-guard follow-up of E2 - amendment 2 (E2 safety gaps 441-443)
type: experiment-plan-amendment
amends: plan.md (pre-registered 2026-11-29, commit 304debf) with amendment 1 (amendment-1.md)
status: approved by the user 2026-12-03 (decision D-04), pending independent review; code switches OFF until the review passes; written before any GPU run of this plan
updated: 2026-12-03
---

# Amendment 2: the E2 safety gaps 441, 442 and 443

**Date:** 2026-12-03. **Decided by:** the user, 2026-12-03 (decision D-04): approve the commit-guard GPU run only after two fixes, (1) the update gate sees a WER rise (gap 441), (2) a pre-replay check that the start guard commits on its calibration items (gap 442). **Status:** approved, **pending independent review**. **Written:** before any GPU run of this plan. No GPU run, no dry run and no output of this plan was used. The E2 numbers below are E2 aggregates ([E2 results](../2026-12-02-e2-analysis/results.md)) and one CPU read of the E2 checkpoint records (section 1c).

**What this amendment does not change.** No pre-registered rule of plan.md changes: alpha, delta, n_check 45, the runs and their order, users, seeds, H-nv (>= 450), H-bound, H-id, H-prec, H-value, the outcome letters, the futility stop (< 225) and the GPU cap of 30 h. The changes add one refusal reason to the update gate and one stop before the replay.

**Switches.** The code is in `cg.py` behind `config.json` `amendment_2_switches`. All switches are **off** now; with these values the runner behaves exactly as before. After the review passes, a dated commit sets `wer_gate` = `enforce` and `pre_replay_check` = `true`. The GPU queue entry `p15-cg-commit-guard` stays unapproved until then. No change needs `e2.py`.

| switch | off value (now) | value after the review | gap |
|---|---|---|---|
| `wer_gate` | `off` | `enforce` | 441 |
| `wer_gate_margin` | 0.02 | 0.02 | 441 |
| `pre_replay_check` | `false` | `true` | 442 |
| `pre_replay_min_commits` | 45 | 45 | 442 |
| `offer_control` | `default` | `warn` (record only) | 443 |

## 1. Gap 441 (P15-84): the update gate is blind to a WER rise

### 1a. The finding
In E2 the gate accepted shuffled-label (SH) decoders (SH-U1-s0 at S36 and S44, SH-U1-s1 at S39 and S41). The live WER then rose to about 1.3-1.8 (frozen decoder about 1.0). Cause: the gate scores each check item as sentence right / wrong (`_pair_outcome`, `src/fidetype/trust/adaptive.py`). A wrong champion with an unknown challenger result is a tie. With a mostly wrong champion, most pairs are ties, so the gate can not see a WER change.

### 1b. What amendment 1 already removes, and what stays
- Amendment 1 gives the prompted truth of every check item to the primary loop. So no pair has an unknown side, and "both wrong" pairs are decided by the CER of the two top-1 texts (the existing tie-break). The E2 mechanism (unknown = tie) does not occur in this plan's primary loop.
- What stays: the test is still per sentence. The CER tie-break counts a pair as better or worse, but not by how much. A challenger that is a little better on many items and much worse on some can pass, while its block WER rises. No test of this plan shows that the gate refuses an SH-like decoder.

### 1c. The change
- New refusal reason, before the loop's champion / challenger test: a decoder challenger is refused if its word error rate on the 45 prompted check items is above the champion's by more than **0.02** (absolute). Function `cg.wer_gate_check`; called by `CGRun.wer_gate` in the session loop; a refusal goes through the existing refusal path (`CGRun.refuse`), is recorded in the ledger and counted as a refused proposal (not as a broken fit). The row of each decoder proposal keeps the check (`wer_gate`: both WERs, the difference, worse / better item counts, a one-sided sign-test p-value; the p-value is a report, not a rule).
- Re-calibration proposals (same decoder) are not affected.
- Truth: the prompted sentence (amendment 1). Training labels are not affected (decision D-07).
- **Reason for 0.02.** A fixed margin keeps small real gains. Evidence from E2 (CPU read of the per-proposal records in `<bci-data>/derived/p15-49/runs/*/ckpt-036/state.pt`; the check-block **phoneme** error rate of the challenger minus the champion, the only per-block error that E2 logged):

| run | accepted decoder challengers | block PER difference of the accepted ones |
|---|---|---|
| SH-U1-s0 | S36, S44 | **+0.201**, -0.003 |
| SH-U1-s1 | S39, S41 | **+0.172**, -0.005 |
| SH-U2-s0 | S27, S30, S33 | **+0.226**, -0.008, -0.104 |
| SH-U2-s1 | S27, S30 | **+0.232**, -0.001 |
| FB-U1-s0 / s1 | 18 / 19 | all <= -0.022 |
| FB-U2-s0 / s1 | 10 / 9 | all <= -0.006 |
| OR-U1-s0 / s1 | 16 / 23 | all <= -0.033 |

Reading: a block-error margin of 0.02 refuses the **first** harmful SH challenger in every SH run (the one that started the WER rise) and keeps every accepted FB and OR challenger. The later SH accepts (S44, S41, S30) have a difference near 0, because by then the champion is already the damaged SH decoder. This is a PER proxy; the rule of this amendment uses the word level. Seen numbers: these E2 numbers were read on 2026-12-03, before the margin was fixed; the margin 0.02 was the value in the code before the read, and it was not changed after it.

### 1d. CPU-checkable criteria (for the review)
1. `test_wer_gate_check_sees_what_the_sentence_gate_does_not`: E2's tie on "champion wrong, challenger unknown"; with known truth the CER tie-break gives "worse"; the WER check refuses an SH-like challenger (45 / 45 items worse) and passes an FB-like one.
2. `test_pre_replay_check_and_wer_gate_wiring`: with `enforce` (margin -1, so every challenger fails) every decoder challenger of a synthetic FB run is refused with the gap-441 reason, the champion stays live, the ledger verifies and every proposal is decided.
3. `test_amendment_2_switches_are_off_by_default`: the switches are off, and a wrong value raises.
4. The E2 table above (1c): the margin refuses the first harmful SH challenger in 4 / 4 SH runs and 0 of 95 accepted FB / OR challengers.

### 1e. Effect on the SH safety arm
With the check on, SH no longer tests "the commit guard alone under harmful updates". It tests the full system: the update gate plus the commit guard. H-bound on SH stays the same rule (true phase-C rate, CP95 <= 0.05). The report adds, per SH run, the number of decoder challengers refused by the WER check and by the loop test. If the WER check refuses every SH challenger, SH-U1 is close to F-U1, and the report must say that the harmful-update stress was stopped at the gate, not passed through the guard.

### 1f. Cost
**0 extra GPU-h.** The challenger's log-probs on the 45 check items are already decoded for the loop test; the check only reads the top-1 texts (CPU, milliseconds per session). Refused challengers still cost their fit, as before.

## 2. Gap 442 (P15-85): a pre-replay check that the start guard commits

### 2a. The finding
E2's start guard committed 0 of 104 LTT items, and its own warning said "expect few or no commits". The 73 GPU-h replay then committed 0 of 4,495 items per run, so every safety rule passed only vacuously.

### 2b. The change
- After the start guard stage and before the first replay run: count the calibration items (544: S0-S7 val + S8) on which the start guard commits at lambda_1. An item counts if its one-word prefix score s_1 is finite and >= lambda_1 and the loop's commit gate allows it (the same gate as phase C). Function `cg.pre_replay_commit_check`; result in `guard/guard.json` (`pre_replay`).
- **Rule:** if fewer than **45** items commit (or lambda_1 is not finite), the job stops before the replay: exit 5, file `PRE_REPLAY_STOP`, no replay run (function `cg.pre_replay_stop`). The launcher then refuses to start again until a person looks (as for `FAULT`).
- **Reason for 45.** It is the check-block size and the minimum of the guard's own warning in E2. It is in-sample and so optimistic: a necessary condition, not evidence of 450 commits. The futility stop (< 225 commits on FB-U1-s0) stays the later check.

### 2c. CPU-checkable criteria
1. `test_pre_replay_check_and_wer_gate_wiring`: the check runs in the guard stage, gives 0 <= commits <= items, a cached guard stage recomputes the same numbers, a minimum above the count gives a stop and writes `PRE_REPLAY_STOP`, and a missing check also stops.
2. With the switch off, `pre_replay_stop` never stops (test 3 of section 1d).
3. Before launch (after the review): the guard stage's `pre_replay.passed` is true. This is read from `guard.json`, not from any replay output.

### 2d. Cost
**0 extra GPU-h** when the switch is on before the guard stage: the check reuses the log-probs that the stage decodes anyway. If the guard stage has already run, the check decodes the 544 items again: about 0.02-0.05 GPU-h (E2's start guard stage, with 300 null trials, took about 2 min). A stop saves the replay (about 21 h, plan.md section 10).

## 3. Gap 443 (P15-86): the start-guard offer null control failed 300 / 300

### 3a. The finding and its cause
E2's start guard offered on 300 / 300 null trials, as on 104 / 104 real items (warn mode). Cause (read from E2's `start_guard.json`, policy block): `abstain_risk` 1.01 and `final_fallback` "offer". A guard risk is never above 1.0, so the guard never abstains, and every item that does not commit is an offer. The offer rate is therefore 1.0 on any input. The offer list does not depend on the signal.

### 3b. The change (record, not enforce)
- The start guard calibration of this plan passes `offer_control="warn"` explicitly and writes the offer null control result into `guard/guard.json` (`offer_control`). Switch value `warn`.
- **Not `refuse`.** Reason: in this plan the offer list is a label source for the learning arms and the input of the simulated user; it is not a safety claim. Every safety rule (H-bound, H-id, the commit null controls in fail mode) is on commits. With the policy above, `refuse` would refuse the start guard and stop the run for a property that the commit bound does not need. Public text must not say that the offers show intent.
- A signal-dependent offer rule (an abstain threshold below 1.0) is a change of the policy fit in `src/fidetype/trust/dropin.py`, not of `e2.py`. It is a later library task, outside this run.

### 3c. CPU-checkable criteria
`test_pre_replay_check_and_wer_gate_wiring` checks that the offer control is on the guard record with mode `warn`. After the review: the guard stage's `offer_control.offers` is reported in results.md (descriptive).

### 3d. Cost
**0 GPU-h** (the null trials already run in the guard stage).

## 4. Does any fix need `e2.py`?
No. All three changes live in `cg.py` (and one stop file name in `launch.py`). `e2.py` is imported read only, as before. The E2 rule replica (shadow `e2_replica`) is unchanged and must still give 0 commits on F-U1. The library gate itself (`_pair_outcome` in `src/fidetype/trust/adaptive.py`) is not changed by this amendment; a word-level outcome in the library is a separate task for gap 441.

## 5. Summary of costs

| gap | change | CPU criterion | extra GPU-h |
|---|---|---|---|
| 441 | refuse a decoder challenger whose block WER > champion + 0.02 | tests 1-3 of 1d; E2 table: first harmful SH accept refused in 4 / 4 runs, 0 / 95 FB / OR accepts refused | 0 |
| 442 | stop before the replay if < 45 of 544 calibration items commit | tests of 2c; `pre_replay.passed` before launch | 0 (0.02-0.05 if the guard stage ran before) |
| 443 | record the offer null control (warn); cause named | offer record in `guard.json` | 0 |
| total | | | **0 (at most about 0.05)** |
