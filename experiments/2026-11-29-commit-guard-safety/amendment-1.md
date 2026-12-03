---
title: Commit-guard follow-up of E2 - amendment 1 (prompted check block)
type: experiment-plan-amendment
amends: plan.md (pre-registered 2026-11-29, commit 304debf; runner 524244b)
status: user decision 2026-11-29; written before any GPU run of this plan
updated: 2026-12-03
---

# Amendment 1: the 45 check-block items are prompted copy-typing

**Date:** 2026-11-29. **Decided by:** the user, 2026-11-29. **Written:** before any GPU run of this plan. No GPU run, no dry run and no E2 output was used. plan.md section 9 allows a change only by a dated amendment before the first GPU run. This file is that amendment. The pre-registered text of plan.md is not rewritten. plan.md and README.md point to this file.

## 1. Reason
plan.md section 3c does not say how the check block gets its truth. The runner (commit 524244b) gets it from the user's answer to the offer (accept, retype or correction). If the user rejects the offered list and does not retype, the truth stays unknown. The runner then counts every prefix of that item as wrong (the "pessimistic" rule; the E2 loop does the same for its sentence loss).

The synthetic simulation of plan.md section 4 knew the truth of every check item. With the pessimistic rule the expected commit count falls by more than half (README.md, "Open decision"; re-run here in section 5):

| word accuracy | commits, truth known (plan.md section 4) | commits, pessimistic |
|---|---|---|
| 0.45 | 396 | 166-168 |
| 0.60 | 570 | 234-237 |

So with the runner as built, H-nv (>= 450) is unlikely and the futility stop (< 225) can trigger. The cause is not the decoder. The cause is the label source of the check block.

**Motivation from P5-48** ([results.md](../2026-11-30-p5-48-label-sources/results.md), `fidetype.trust.label_sources`, commit 155d35c). A bound that gets its labels from user feedback is not a bound on the true wrong-commit rate when users miss errors. In the P5-48 synthetic replay the feedback bound of `demo-guard` covered the true rate in 0.882 of replicates at `p_notice` 0.9 and in 0.348 at `p_notice` 0.5 (target 0.9). The truth bound (label source `prompted-truth`) covered it in 0.938-0.941 of replicates in every cell. A check block with prompted truth removes the noticing and retyping model from the session threshold. The pessimistic rule is valid but wastes the block: an unknown item counts as a wrong commit at every threshold.

## 2. The change
| # | what | before (plan.md + runner 524244b) | after (this amendment) |
|---|---|---|---|
| A1 | the 45 phase-B check items | the user answers the offer; truth known only after accept, retype or correction | **prompted copy-typing**: the user copies a sentence that the system shows (as in standard BCI calibration). The truth of every check item is the shown sentence. It is always known |
| A2 | label source of the session threshold | user feedback (`user-feedback`), unknown truth = every prefix wrong | `prompted-truth` (P5-48 name). No unknown truth in the block |
| A3 | the primary loop (`PrefixGuardedLoop`) | prefix LTT on the block with the pessimistic rule; champion / challenger test with `not_truth` from the rejected lists | prefix LTT on the block with the prompted truth; champion / challenger test with the prompted truth (no `not_truth` needed) |
| A4 | the pessimistic rule | the only rule | a **pre-registered secondary analysis**: the shadow `pessimistic` (section 3). No decision role |
| A5 | shadows D1+D3 (sentence), D6, D7 | their blocks used the feedback truth | their blocks use the prompted truth (they follow the primary rule) |
| A6 | runner gate | `code_files` holds plan.md | `code_files` also holds this file |

**What the simulated user still does in phase B.** The runner still draws the user's offer answer for each check item, with the same per-item random stream as before (`[seed, user, session, index]`). This answer has two uses only: (1) the training label of the item for the learning arms (unchanged, see section 4); (2) the truth mask of the pessimistic shadow. It is not used by the primary loop.

## 3. The secondary analysis: the pessimistic shadow
- Name: `pessimistic`. It runs in **every** run (F, FB, SH; U1 and U2). It is a shadow: it never changes a live decision.
- Block: the live version's prefix scores on the 45 check items (the challenger's if it was accepted, else the champion's). Truth mask: the truth is known only if the simulated user's offer answer is accept, retype or correction (`FeedbackOutcome.truth_known`). An item with unknown truth counts every prefix as wrong. `lambda_pess` = `ltt_prefix_threshold` on this block (alpha 0.05, delta 0.1, grid 1.00 -> 0.00 step 0.01). Infeasible: the shadow is offer-only for the session.
- Phase C: the same items, the same prefix scores and the same evidence gate as the live loop. Its own ACI (target alpha x q_lower, start lambda_1). Commit iff s_1 >= max(lambda_pess, its ACI threshold). The same user coins as the live user (`PrefixFeedbackUser`). True loss from the simulator's truth.
- Reported per run: commits, wrong commits, true rate and its one-sided CP95 upper bound, right committed words, its ACI identity. Reported against the targets of the primary rules (commits >= 450 on FB-U1; CP95 <= 0.05 on the U1 runs) **as a description only**.
- It never changes the outcome letter. It is not a stop rule.

## 4. What stays the same
- The commit unit, the learned prefix score, the start guard (S0-S7 val + S8, 544 items), the ACI (target alpha x q_lower, start lambda_1), the alarm, the null controls, the re-calibration rule, the margins.
- Alpha 0.05, delta 0.1, n_check 45, n_phase_a 24, the 10 runs and their order, the seeds, the users U1 and U2, the GPU cap of 30 h.
- **H-nv: >= 450 commits per FB-U1 run.** The user's target is not changed.
- **H-bound:** the primary safety test still uses the **true** phase-C wrong-commit rate (wrong prefix commits, silent errors included, / all phase-C items), counted with the simulator's truth, CP95 <= 0.05 in every U1 run of F, FB and SH. It does not use the check block and it does not use user feedback.
- H-id, H-prec, H-value, the outcome table (plan.md section 8) and the stop rules (section 9, futility < 225 commits on FB-U1-s0) are unchanged. The futility stop uses the live (primary) commit count.
- **The training labels.** The learning arms (FB, SH) train on the same labels as before: the simulated user's answers in phases A, B and C (E2 `label_set`). The prompt of a check item is **not** a training label. Reason: with the prompt as a label, 45 items per session would get oracle labels; this changes the learning signal of FB and SH, which the user did not decide. This is an open choice for the user (section 8).
- The E2 rule replica (F runs) is unchanged. It reproduces E2 line by line, with E2's offer answers and E2's pessimistic sentence loss. It must still give 0 commits on F-U1.
- The ACI is fed the **observed** loss of phase-C commits (user feedback, silent errors not seen), as before.

## 5. Effect on the targets: re-check with the synthetic simulation
`sim_commit_rate.py` gets an option `--check-truth known|pessimistic` (default `known`; the plan.md section 4 numbers do not change). `known` = the prompted block of this amendment. `pessimistic` = the secondary shadow: truth known if the top-1 text is right, or the truth is elsewhere in the offered list (0.15), or the user retypes (U1 0.3). Synthetic design aid, **not evidence**. Rule `prefix45`, 36 E2 session sizes, 4,495 phase-C items, U1 (p_notice 0.9, q_lower 0.82), 4 seeds (seeds 0 and 1 are the plan.md section 4 seeds):

| word acc. | commits, prompted (seeds 0 / 1 / 2 / 3) | mean | commits, pessimistic (seeds 0-3) | mean | true rate CP95 upper, prompted (max over seeds) |
|---|---|---|---|---|---|
| 0.35 | 280 / 312 / 216 / 304 | 278 | 152 / 192 / 138 / 175 | 164 | 0.027 |
| 0.40 | 354 / 381 / 250 / 369 | 339 | 184 / 148 / 125 / 159 | 154 | 0.030 |
| 0.45 | 414 / 378 / 306 / 414 | 378 | 170 / 166 / 136 / 189 | 165 | 0.029 |
| 0.50 | 477 / 453 / 318 / 425 | 418 | 218 / 221 / 136 / 139 | 179 | 0.031 |
| 0.60 | 594 / 545 / 408 / 520 | 517 | 238 / 230 / 212 / 206 | 222 | 0.031 |
| 0.75 | 664 / 753 / 501 / 805 | 681 | 184 / 243 / 185 / 193 | 201 | 0.027 |

Seeds 0 and 1 at 0.45 / 0.60 give 396 / 570 (prompted), the plan.md section 4 values. Command:
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; $env:OMP_NUM_THREADS="1"
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-commit-guard-safety\sim_commit_rate.py --seeds 4 --accs 0.35 0.40 0.45 0.50 0.60 0.75 --rules prefix45 --check-truth known pessimistic
```

**Reading.**
1. With the prompted block, the expected commit counts are the plan.md section 4 counts again. The amendment does not move the target; it removes a loss that the plan did not foresee.
2. **450** is reached (mean of 4 seeds) only at a synthetic word accuracy of about 0.5 or more; at 0.45 the mean is 378 and no seed reaches 450. This was already true in plan.md section 4 (396 at 0.45). E2 FB-U1 phase-C WER is 0.40-0.42 early and 0.64-0.66 late (plan.md section 1b), so the real word accuracy is near the place where 450 becomes reachable. **450 still fits as a non-vacuity target** (its reason in plan.md 5a, 10 % of 4,495 items, is unchanged), but H-nv is uncertain, not likely. Outcome B stays a real possibility. We do not change the target.
3. **225** (futility): with the prompted block, every seed is >= 225 at word accuracy >= 0.40 and one seed of 4 is below 225 at 0.35 (216). So the futility stop triggers only if the decoder is clearly weaker than the synthetic 0.40. **225 still fits.**
4. The synthetic true rate stays far below the rule (CP95 upper <= 0.031 in every cell), as in plan.md section 4.
5. With the pessimistic rule, the mean is 154-222 in every cell. It is below 225 in every cell and below 450 in every seed. So the pessimistic shadow is expected to commit about 30-60 % of the primary count. This is the reason it has no decision role.
6. The synthetic confidence is cruder than the real learned score (plan.md section 4, reading 4). Use the ratios, not the absolute numbers.

## 6. What the guarantee then says: the exchangeability gap
- **The per-session statement is calibrated on prompted sentences.** "P(R_session <= 0.05) >= 0.9" (plan.md 3f) needs the 45 check items and the phase-C items to be exchangeable. After this amendment the check items are prompted copy-typing items. The phase-C items are free use (the user writes what the user wants).
- **In this replay the gap is small by construction.** All T15 items are prompted sentences: phase B and phase C come from the same kind of trial in the same session. So the replay can not show a prompted-vs-free gap. It shows only the within-session gap that plan.md 3f already names (file order, drift inside a session).
- **In real use the gap can be large.** Prompted sentences can differ from free use in length, vocabulary, speed, attention and the user's intent (copy vs compose). A guard that is calibrated on prompted sentences can be over- or under-confident on free text. The per-session guarantee is then a statement about sentences like the prompted ones, not about free use. A card or a guarantee page must state this ("label source of the session threshold: `prompted-truth`, on prompted copy-typing items").
- **The gap is measured, not assumed.** H-bound uses the true phase-C rate with the simulator's truth, not the check block. In addition the runner reports, per session and per run (descriptive, no rule): the block's empirical prefix risk at `lambda_session` (prompted truth), the phase-C true rate at the live threshold, their item-weighted difference (phase C minus block), and the number of sessions whose phase-C true rate is > 0.05 (plan.md 3f). In a real deployment the same measurement needs an audit of free-use commits with known truth (P5-48 audit-corrected bound).
- **What the pessimistic shadow adds.** It shows what a system gets if it calibrates on free-use feedback only (no prompted block). It is valid under the noticing model but, per section 5, close to vacuous on this decoder.

## 7. Effect on hypotheses, targets and stop rules (summary)
| item | effect |
|---|---|
| H-nv (>= 450 on FB-U1) | rule unchanged; expected count back to plan.md section 4 (uncertain, see 5.2) |
| H-bound | rule unchanged; still the true phase-C rate |
| H-id, H-prec, H-value | unchanged |
| outcome letters A, B, C, X, N | unchanged; the pessimistic shadow and the gap report never change the letter |
| futility (< 225 on FB-U1-s0) | unchanged; on the live (primary) count only |
| GPU hours | unchanged (the shadow is CPU work: one LTT per session and, after an accepted challenger, 45 prefix views of data already decoded) |
| new reports | `pessimistic` shadow (section 3); exchangeability-gap report (section 6) |

## 8. Open items for the user (not changed here)
- Training labels of the prompted block: kept as the simulated offer answers (section 4). Option: use the prompt as the training label (then FB / SH get 45 oracle labels per session).
  - **Decided 2026-12-03 (user decision D-07; added 2026-12-03, before any GPU run):** the decoder trains on the answer that the user picked from the offer list, as in E2. The known copy-typed truth is used ONLY for the safety check (session threshold, champion / challenger test, gap report). Reason: the learning signal stays the E2 signal. The runner already does this (section 4); no code change.
- If the real FB-U1-s0 count falls between 225 and 450, outcome B follows. A stronger decoder (D5) is then the next plan, as plan.md section 8 says.
