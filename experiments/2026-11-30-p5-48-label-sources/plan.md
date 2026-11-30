---
title: P5-48 the wrong-commit bound under two label sources (pre-registration)
type: experiment
task: P5-48
gap: 266
updated: 2026-11-29
---

# P5-48: the bound under two label sources (pre-registration)

Written and committed **before** the code of `fidetype.trust.label_sources` and before any run. No result of this plan exists at this commit. CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `OMP_NUM_THREADS=1`). No shipped guard, score card or published number changes.

## Why
The wrong-commit bound is only as good as the labels that say which commit was wrong. Liu et al. 2026 ("Certified Against Which Oracle?", text-to-SQL) found that a change of the correctness oracle raised the held-out risk by 2.73 to 10.23 points over what the certificate's own labels said. In our use two label sources exist:

| Label source | Name | What says "wrong" |
|---|---|---|
| Prompted ground truth | `prompted-truth` | The committed text is not the prompt text (copy task, benchmark) |
| User feedback | `user-feedback` | The user corrects, undoes or rejects the commit. A wrong commit that the user does not notice counts as right (a silent error). A right commit that the user rejects by mistake counts as wrong |

## Definitions
- Wrong-commit rate: wrong commits / **all** items (as the [trust guarantee](../../docs/trust-guarantee.md), section 1).
- Bound of a label source: one-sided Clopper-Pearson upper bound at confidence 1 − δ of `k / n`, `k` = wrong commits under that source, `n` = items (δ = 0.1, the default of the guard sheet). A commit without a label counts as wrong (conservative).
- Difference: bound(`user-feedback`) − bound(`prompted-truth`), and the same for the point rates. Also the 2 × 2 table of the commits (wrong under both / only under A / only under B / under neither).
- **Audit-corrected feedback bound** (new). Let `m` = P(the feedback says right | the commit is wrong) (the miss rate). Then P(wrong) ≤ P(feedback says wrong) / (1 − m), because P(feedback wrong and truly wrong) = P(truly wrong)(1 − m), and a false rejection only adds to P(feedback says wrong). An audit subset with prompted truth gives `m̄` = one-sided Clopper-Pearson upper bound at δ/2 of (wrong commits that the feedback missed) / (wrong commits in the audit). The bound is `min(1, cp_upper(k_feedback, n, δ/2) / (1 − m̄))`; by the union bound it holds with probability ≥ 1 − δ if the audit items are a random part of the items. With no wrong commit in the audit, `m̄` = 1 and the bound is 1 (vacuous).

## Stage 1 (now, CPU): synthetic replay with noisy feedback
- Items: all 661 phrases of `fidetype.demo.demo_phrases()`, each at the four signal levels (`strong`, `good`, `medium`, `weak`), stream seed `30000 + 4 i + level index`: N = 2 644 items. Decisions are fixed once (no feedback changes them):
  1. `demo-guard`: the shipped demo trust config and decoder (as in `fidetype demo`, one attempt, no partial decisions).
  2. `always-commit` (reference): the top-1 text of the same decoder, committed if it is not empty.
- Prompted truth: the phrase. The true population rate `p_true` = wrong commits / N (the items are the population).
- Feedback: the E2 simulated user `fidetype.trust.adaptive.FeedbackUser(p_notice)` (read only, `respond_commit`): a wrong commit is corrected with probability `p_notice`, else it is a silent error. Plus a false rejection of a right commit with probability `ε` (drawn in this replay; the simulated user has no such error). Grid: `p_notice` ∈ {1.0, 0.9, 0.7, 0.5}, `ε` ∈ {0.0, 0.02}.
- Replicates `r` = 0..1 999. Per replicate: a calibration sample of `n` = 400 items without replacement (`default_rng([0, 41, r])`), the feedback draws in sample order (`default_rng([0, 43, r, cell])`: first the notice coin of `FeedbackUser`, then the false-rejection coin, per committed item), and an audit subset of `a` = 100 of the 400 items (`default_rng([0, 47, r])`).
- Reported per system and grid cell: mean of each bound (`prompted-truth`, `user-feedback`, audit-corrected), mean difference (feedback − truth), **coverage** = share of replicates with bound ≥ `p_true` (target ≥ 1 − δ = 0.9), share of vacuous corrected bounds.

## Stage 2 (after E2 ends): the E2 replay
- Input: the per-item records of E2 (`<out>/runs/<run>/items/<session>.jsonl`, `out` from the E2 config; read only, after the job is DONE). Phase C items only. `prompted-truth` = `true_loss`, `user-feedback` = `observed_loss` (the E2 simulated user with its own `p_notice`), per commit.
- Reported per run and pooled per arm: both bounds at δ = 0.1, their difference, the 2 × 2 table. Descriptive; no pass rule.
- Runner: `replay_e2.py` in this folder (prepared, not run). It writes flags-only counts to `results/` (no text).

## Expectations (stated before the run; not pass rules)
- `prompted-truth` bound: coverage ≥ 0.9 in every cell (it is the exact bound of the true labels).
- `user-feedback` bound with `ε` = 0: lower than the truth bound when `p_notice` < 1; coverage below 0.9 for `always-commit` at `p_notice` ≤ 0.9 (it has many wrong commits). For `demo-guard` the gap is small if it has few wrong commits.
- Audit-corrected bound: coverage ≥ 0.9 in every cell (by construction); often vacuous for `demo-guard` (few wrong commits in an audit of 100).

## Outputs
- Code: `fidetype.trust.label_sources` (a new module; `fidetype.trust` does not import it), tests `tests/test_label_sources.py`, docs: a new section in `docs/trust-guarantee.md`. Cards of the hallucination benchmark get an optional `label_source` field (a publisher field; re-scoring ignores it, as `scope` and `rerun`).
- Repo (flags and counts only): `results/` of this folder.

## Done when (gap 266)
The bound reports can compute the wrong-commit bound under two label sources; at least one replay reports both and their difference (stage 1 synthetic; stage 2 E2); each new card states its label source. Existing committed cards get the field only by a separate publisher step that changes no number.
