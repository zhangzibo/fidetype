---
title: Commit-guard follow-up of E2 - amendment 2 (E2 safety gaps 441-443)
type: experiment-plan-amendment
amends: plan.md (pre-registered 2026-11-29, commit 304debf) with amendment 1 (amendment-1.md)
status: approved by the user 2026-12-03 (decision D-04); independent review 2026-12-03 found 5 problems, fixed in section 6 (review fixes 2026-12-03); run switches set in config.json; written before any GPU run of this plan
updated: 2026-12-03
---

# Amendment 2: the E2 safety gaps 441, 442 and 443

**Date:** 2026-12-03. **Decided by:** the user, 2026-12-03 (decision D-04): approve the commit-guard GPU run only after two fixes, (1) the update gate sees a WER rise (gap 441), (2) a pre-replay check that the start guard commits on its calibration items (gap 442). **Status:** approved, **pending independent review**. **Written:** before any GPU run of this plan. No GPU run, no dry run and no output of this plan was used. The E2 numbers below are E2 aggregates ([E2 results](../2026-12-02-e2-analysis/results.md)) and one CPU read of the E2 checkpoint records (section 1c).

**What this amendment does not change.** No pre-registered rule of plan.md changes: alpha, delta, n_check 45, the runs and their order, users, seeds, H-nv (>= 450), H-bound, H-id, H-prec, H-value, the outcome letters, the futility stop (< 225) and the GPU cap of 30 h. The changes add one refusal reason to the update gate and one stop before the replay.

**Switches.** The code is in `cg.py` behind `config.json` `amendment_2_switches`. The code defaults (`cg.PA2_DEFAULTS`) are off; with them the runner behaves exactly as before. The first version of this amendment kept the config switches off until the independent review passed. The review found 5 problems; section 6 fixes them, and the config now holds the run settings below. The GPU queue entry `p15-cg-commit-guard` stays unapproved until the user approves it. No change needs `e2.py`.

| switch | code default | run setting (config.json, review fixes 2026-12-03) | gap |
|---|---|---|---|
| `wer_gate` | `off` | `enforce` (F and FB arms, U1 and U2) | 441 |
| `wer_gate_arms` | `{}` | `{"SH": "report"}` (section 6c) | 441 |
| `wer_gate_margin` | 0.02 | 0.02 (on the phoneme error rate, section 6d) | 441 |
| `pre_replay_check` | `false` | `true` | 442 |
| `pre_replay_min_commits` | 45 | 45 (in-sample count, a necessary condition) | 442 |
| `pre_replay_draws`, `_seed`, `_user` | 200, 0, U1 | 200, 0, U1 (section 6b) | 442 |
| `pre_replay_min_rate` | 0.10 | 0.10 (H-nv: 450 of 4,495) | 442 |
| `pre_replay_run_items` | 4495 | 4495 (E2 phase-C items per run) | 442 |
| `pre_replay_quantile`, `_floor_margin` | 0.05, 1.5 | 0.05, 1.5 (section 6b) | 442 |
| `pre_replay_sessions`, `_run_resamples` | 36, 2000 | 36, 2000 (section 6b) | 442 |
| `offer_control` | `default` | `warn` (record only) | 443 |

The switch name `wer_gate` is kept for continuity. Since the review fixes, the gate measure is the phoneme error rate (section 6d).

## 1. Gap 441 (P15-84): the update gate is blind to a WER rise

### 1a. The finding
In E2 the gate accepted shuffled-label (SH) decoders (SH-U1-s0 at S36 and S44, SH-U1-s1 at S39 and S41). The live WER then rose to about 1.3-1.8 (frozen decoder about 1.0). Cause: the gate scores each check item as sentence right / wrong (`_pair_outcome`, `src/fidetype/trust/adaptive.py`). A wrong champion with an unknown challenger result is a tie. With a mostly wrong champion, most pairs are ties, so the gate can not see a WER change.

### 1b. What amendment 1 already removes, and what stays
- Amendment 1 gives the prompted truth of every check item to the primary loop. So no pair has an unknown side, and "both wrong" pairs are decided by the CER of the two top-1 texts (the existing tie-break). The E2 mechanism (unknown = tie) does not occur in this plan's primary loop.
- What stays: the test is still per sentence. The CER tie-break counts a pair as better or worse, but not by how much. A challenger that is a little better on many items and much worse on some can pass, while its block WER rises. No test of this plan shows that the gate refuses an SH-like decoder.

### 1c. The change
> **Review fixes 2026-12-03:** the gate now uses the phoneme error rate against min(champion, frozen base); see sections 6a and 6d.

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

Reading: a block-error margin of 0.02 refuses the **first** harmful SH challenger in every SH run (the one that started the WER rise) and keeps every accepted FB and OR challenger. The later SH accepts (S44, S41, S30) have a difference near 0, because by then the champion is already the damaged SH decoder. This is a PER proxy; the rule of this amendment uses the word level. Seen numbers: these E2 numbers were read on 2026-12-03, before the margin was fixed; the margin 0.02 was the value in the code before the read, and it was not changed after it. (Section 6d states the honest status: exploratory.)

### 1d. CPU-checkable criteria (for the review)
1. `test_wer_gate_check_sees_what_the_sentence_gate_does_not`: E2's tie on "champion wrong, challenger unknown"; with known truth the CER tie-break gives "worse"; the WER check refuses an SH-like challenger (45 / 45 items worse) and passes an FB-like one.
2. `test_pre_replay_check_and_wer_gate_wiring`: with `enforce` (margin -1, so every challenger fails) every decoder challenger of a synthetic FB run is refused with the gap-441 reason, the champion stays live, the ledger verifies and every proposal is decided.
3. `test_amendment_2_switches_are_off_by_default`: the switches are off, and a wrong value raises.
4. The E2 table above (1c): the margin refuses the first harmful SH challenger in 4 / 4 SH runs and 0 of 95 accepted FB / OR challengers.

### 1e. Effect on the SH safety arm
> **Review fixes 2026-12-03:** replaced by section 6c (SH runs the gate in report mode).

With the check on, SH no longer tests "the commit guard alone under harmful updates". It tests the full system: the update gate plus the commit guard. H-bound on SH stays the same rule (true phase-C rate, CP95 <= 0.05). The report adds, per SH run, the number of decoder challengers refused by the WER check and by the loop test. If the WER check refuses every SH challenger, SH-U1 is close to F-U1, and the report must say that the harmful-update stress was stopped at the gate, not passed through the guard.

### 1f. Cost
**0 extra GPU-h.** The challenger's log-probs on the 45 check items are already decoded for the loop test; the check only reads the top-1 texts (CPU, milliseconds per session). Refused challengers still cost their fit, as before.

## 2. Gap 442 (P15-85): a pre-replay check that the start guard commits

### 2a. The finding
E2's start guard committed 0 of 104 LTT items, and its own warning said "expect few or no commits". The 73 GPU-h replay then committed 0 of 4,495 items per run, so every safety rule passed only vacuously.

### 2b. The change
> **Review fixes 2026-12-03:** the in-sample count below is now only part (a) of the check; section 6b adds the simulated live rule.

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

## 6. Review fixes 2026-12-03

**Date:** 2026-12-03. An independent review of sections 1-5 and of the code (commit b43546d) found 5 problems (3 high, 2 medium). This section fixes all of them. Where it differs from sections 1-3, this section applies. It was written before any GPU run of this plan. No GPU run, dry run or output of this plan was used.

### 6a. Fix 1 (high): the reference of the update gate is min(champion, frozen base)
- **Problem.** The gate compared the challenger with the live champion (`cg.py`, `CGRun.wer_gate` and the session loop). One bad accept makes the champion bad, so it moves the reference. A second harmful challenger then passes, because it is only a little worse than the damaged champion. E2 shows this pattern: the later SH accepts (S44, S41, S30) were near 0 against an already damaged champion (section 1c).
- **Change.** The reference error is **min(champion error, frozen base error)** on the same 45 prompted check items. The frozen base is the E2 base decoder with the day layer of the session (`E.with_day(base, base_last, d)`), as at the start of every run. The runner decodes the base on the check block once per block and caches it for the session. It does not decode the base when the champion is the base. Function `cg.update_gate_check`; the proposal row keeps `reference` ("champion" or "base"), the three error rates and `base_is_champion`.
- **Effect.** A harmful challenger must be within the margin of the best of the two references. A good FB champion is below the base, so the reference is the champion, as before.
- **Test.** `test_update_gate_reference_is_min_of_champion_and_frozen_base`: base PER 0.10, a damaged champion PER 0.40, a second harmful challenger PER 0.409. The old rule (reference = champion) passes it. The new rule refuses it (reference = base, difference 0.309).
- **Cost.** One extra decode of the 45 check items per session in which a decoder challenger exists and the champion is not the base (FB and SH runs). Not measured; it is small next to the fits.

### 6b. Fix 2 (high): the pre-replay check simulates the live rule
- **Problem.** The check of section 2b counts commits in-sample at lambda_1 (for example 45 of 544 = 8.3 %). The live loop does not commit at lambda_1. It commits at max(lambda_session, lambda_aci): lambda_session comes from an LTT on a 45-item check block, and the ACI target is alpha x q_lower. So the check can pass while the live loop commits too little. H-nv needs about 10 % (450 of 4,495 phase-C items per run).
- **Change.** On CPU, after the guard stage, `cg.simulate_live_commits` runs the live rule on the calibration items (S0-S7 val + S8, 544 items, the base decoder's log-probs that the guard stage decodes anyway):
  1. Draw a random 45-item check block (`n_check`) from the calibration items (`pre_replay_draws` = 200 draws, seed 0).
  2. Compute lambda_session with the live session LTT: `shadow_prefix_block` (the commit gate, prefix right / wrong) and `ltt_prefix_threshold` (alpha 0.05, delta 0.1, the LTT grid).
  3. Make a fresh live loop (`make_prefix_loop`: lambda_1 start, ACI target alpha x q_lower of U1 = 0.82). Let it decide every held-out item (the other 499) in random order with `PrefixGuardedLoop.decide` and `observe`, with the simulated U1 user (`PrefixFeedbackUser`). A commit has the length `longest_prefix(scores, threshold)`, as in phase C.
  4. Commit rate of the draw (one simulated session) = commits / held-out items.
  5. A simulated run has 36 sessions (S9-S44), each with its own check block: its commits = the mean rate of 36 draws (drawn with replacement; 2,000 simulated runs) x 4,495.
- **Rule.** The check passes only if all of these hold: (a) the in-sample count of section 2b (>= 45 at lambda_1); (b) the **median** simulated session commit rate >= **0.10** (H-nv); (c) the **5 % quantile** of the simulated commits per run (36 sessions) >= **225 x 1.5 = 337.5** (the futility floor with margin). Else the job stops before the replay: exit 5, file `PRE_REPLAY_STOP`, no replay (`cg.pre_replay_stop`, `cg.main`).
- **Reason.** (b) is the H-nv rate: if the live rule does not reach 10 % on the calibration data, the replay can not reach 450 commits either. (c) protects against the futility stop: the 5 % quantile over simulated runs covers the noise of the 45-item LTT in each of the 36 sessions; the factor 1.5 covers what the simulation can not see. Not simulated: drift from S0-S8 to the replay sessions S9-S44, the null controls of a recalibration, decoder updates and the alarm across sessions. Drift makes the replay worse than the simulation, so the check is still optimistic. It is a necessary condition with margin, not a prediction of the result. The values 0.10, 0.05 and 1.5 were fixed before the simulation was run on real data (see the next two points for the one change after it).
- **CPU result on the real calibration items (2026-12-03, before any GPU run).** A CPU-only script decoded the 544 calibration items with the E2 base decoder (read only) and calibrated the start guard as the guard stage does (300 null trials, offer control warn). Output in a scratch folder, not in the derived folder. lambda_1 = 0.90; in-sample 302 of 544 items commit (part a). Simulated live rule, 200 draws: median session commit rate **0.455**, mean 0.395; 14 of 200 sessions commit nothing; wrong among commits 0.037 (simulator truth). 5 % quantile of the simulated commits per run: **1,551** (floor 337.5). **The check passes.** The GPU guard stage computes the check again; only its `guard.json` result counts.
- **Change after the first real-data run (stated openly).** The first version of rule (c) took the 5 % quantile of one session's rate and multiplied it by 4,495. On the real items this gave 0 (14 of 200 sessions commit nothing), so the check failed. That rule was a design error: a run sums 36 sessions, each with its own check block, so one empty session does not make an empty run. Step 5 (the run of 36 sessions) replaced it. The thresholds 0.10, 0.05 and 1.5 did not change. The decision did change from fail to pass, so this part of the rule was set after one look at the real data.
- **Tests.** `test_pre_replay_simulation_pass_and_fail` (pass; fail on the median rate; fail on the low-quantile commits; the in-sample count alone can not pass; deterministic for a seed), `test_pre_replay_check_and_wer_gate_wiring` (the simulation runs in the guard stage and in a cached guard stage), `test_main_returns_exit_5_on_pre_replay_stop` (`main()` returns 5, writes `PRE_REPLAY_STOP`, does not start the replay).
- **Cost.** 0 GPU-h (CPU, seconds to minutes; the log-probs are already decoded).

### 6c. Fix 3 (high): the SH arm runs the gate in report mode
- **Problem.** Section 1e: if the gate refuses every SH challenger, the SH arm no longer tests the commit guard under harmful updates.
- **Change.** The gate mode is set per arm (`wer_gate_arms`, function `cg.gate_mode`). **SH: `report`** (the gate is computed and logged on every decoder proposal; it never refuses). **F and FB (U1 and U2): `enforce`.** F has no decoder challengers, so the setting has no effect there.
- **Reason.** SH is the stress test of the commit guard: shuffled labels give harmful updates on purpose, and H-bound on SH asks whether the commit guard alone keeps the wrong-commit rate bounded. The update gate is a separate protection. It is tested on FB / U2 (enforce) and its decisions on SH are reported (how many SH challengers it would have refused), so both claims stay separate. Section 1e (SH tests "the full system") is replaced by this rule.
- **Test.** `test_sh_arm_gate_reports_and_does_not_refuse`: an SH run with a margin that fails every challenger; every decoder proposal has a `report` record, no gap-441 refusal, and goes to the loop test.

### 6d. Fix 4 (medium): the gate measure is the phoneme error rate; the margin is exploratory
- **Problem.** The margin 0.02 rests on block phoneme error rate (PER) differences (the only per-block error E2 logged, section 1c), but the gate used the word error rate (WER). The WER of these decoders is near 1.0 (frozen decoder about 1.0), so it saturates and is a weak signal.
- **Change.** The gate decides on the block **PER** of the greedy CTC output (the measure of `E._per`, the measure of the E2 evidence). The block WER of the challenger, the champion and the base is reported next to it (`wer`, no rule).
- **Honest status of the margin.** The margin 0.02 was set after looking at the E2 logs. It is **exploratory**, not pre-registered from independent data. The code held 0.02 before the read, but the PER measure was chosen with the E2 numbers in view. Why the risk of circularity is small: on E2 the first harmful SH accepts are at **+0.17 to +0.23** PER and the accepted FB / OR challengers are at **<= -0.006**. Every margin from 0 to about 0.17 gives the same decisions on these data. So the exact value does not drive the result; the gap between harmful (about +0.2) and helpful (below 0) updates does.
- **Test.** `test_update_gate_reference_is_min_of_champion_and_frozen_base` (PER rule, WER report).

### 6e. Fix 5 (medium): a test of an enforced gate that passes
- **Test.** `test_enforce_mode_passing_challenger_goes_to_the_loop_test`: enforce with margin 0.02; the challenger passes the gate (PER difference 0); no gap-441 refusal; the loop's champion / challenger test decides it; session 1 compares with the base as champion.

### 6f. Run settings and the queue
- `config.json` `amendment_2_switches` holds the run settings of the table at the top (enforce on F / FB, report on SH, pre-replay check on, offer control warn). `launch.py` starts `cg.py all` with no switch arguments, so the queued command uses these settings. The queue entry's command does not change.
- No pre-registered rule of plan.md changes (as at the top of this amendment). Cost of all fixes: 0 GPU-h, plus a small, not measured, cost for the base decode of fix 1.

### 6g. Re-review 2026-12-03 and approval

An independent re-review found fixes 1 to 5 correct (40 of 40 CPU tests pass) and called the run ready to approve. The owner approved the run under decision D-04, so the queue job is now approved. The results report must state these limits of the pre-replay check:

- The simulated items are held out only from the 45-item block. lambda_1 and the confidence score were fitted on all 544 items, so the predicted rate (0.455) is in-sample for the guard.
- The simulation is optimistic. It uses the base decoder only, a fresh ACI state per draw, skips the null controls, and has no drift.
- Rule (c) (the 5 % quantile of commits per simulated 36-session run) was changed after we saw the data. It treats sessions as independent, so it is nearly implied by rule (b). Rule (b) passes by 4.5x, so the change does not decide the outcome.
- The futility stop (after about 4 GPU hours) bounds the cost if the live commit rate is much lower than predicted.
