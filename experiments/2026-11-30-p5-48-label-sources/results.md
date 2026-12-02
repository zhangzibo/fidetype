---
title: P5-48 the bound under two label sources - stage 1 results (synthetic replay)
type: experiment
task: P5-48
gap: 266
updated: 2026-12-02
---

# P5-48 stage 1: synthetic replay with noisy feedback

Plan: [plan.md](plan.md) (committed in f6ed8c0 before the code and before this run). Run: `run.py` (CPU, one core, 51 s). Outputs: [results/results.json](results/results.json), [results/run.log](results/run.log), per-item flags `results/items-*.json` (synthetic, no text).

Items: 2 644 (661 demo phrases x 4 signal levels). δ = 0.1, n = 400 per replicate, audit 100, 2 000 replicates. Bound = one-sided Clopper-Pearson upper bound of wrong commits / items. Coverage = share of replicates with bound ≥ the true rate of the 2 644 items (target ≥ 0.9).

| System | Commits | Wrong commits | True rate |
|---|---|---|---|
| `demo-guard` | 754 | 64 | 0.0242 |
| `always-commit` | 2 644 | 770 | 0.2912 |

## Mean bound and coverage per feedback model

`p_notice` = probability that the user notices and corrects a wrong commit (else a silent error). `ε` = probability that the user rejects a right commit by mistake.

| System | `p_notice` | `ε` | Truth bound (cov.) | Feedback bound (cov.) | Feedback − truth | Audit-corrected (cov.) | Corrected vacuous |
|---|---|---|---|---|---|---|---|
| demo-guard | 1.0 | 0 | 0.0372 (0.941) | 0.0372 (0.941) | +0.0000 | 0.326 (1.000) | 9.9 % |
| demo-guard | 1.0 | 0.02 | 0.0372 (0.941) | 0.0433 (0.985) | +0.0061 | 0.362 (1.000) | 13.5 % |
| demo-guard | 0.9 | 0 | 0.0372 (0.941) | 0.0341 (0.882) | −0.0031 | 0.386 (1.000) | 17.1 % |
| demo-guard | 0.9 | 0.02 | 0.0372 (0.941) | 0.0405 (0.970) | +0.0033 | 0.412 (1.000) | 18.0 % |
| demo-guard | 0.7 | 0 | 0.0372 (0.941) | 0.0284 (0.678) | −0.0088 | 0.508 (1.000) | 31.7 % |
| demo-guard | 0.7 | 0.02 | 0.0372 (0.941) | 0.0347 (0.876) | −0.0025 | 0.547 (1.000) | 34.2 % |
| demo-guard | 0.5 | 0 | 0.0372 (0.941) | 0.0223 (0.348) | −0.0149 | 0.663 (1.000) | 48.9 % |
| demo-guard | 0.5 | 0.02 | 0.0372 (0.941) | 0.0288 (0.694) | −0.0084 | 0.690 (1.000) | 53.6 % |
| always-commit | 1.0 | 0 | 0.3224 (0.938) | 0.3224 (0.938) | +0.0000 | 0.368 (1.000) | 0.0 % |
| always-commit | 1.0 | 0.02 | 0.3224 (0.938) | 0.3369 (0.985) | +0.0145 | 0.384 (1.000) | 0.0 % |
| always-commit | 0.9 | 0 | 0.3224 (0.938) | 0.2926 (0.512) | −0.0298 | 0.398 (0.999) | 0.0 % |
| always-commit | 0.9 | 0.02 | 0.3224 (0.938) | 0.3069 (0.765) | −0.0155 | 0.418 (1.000) | 0.0 % |
| always-commit | 0.7 | 0 | 0.3224 (0.938) | 0.2316 (0.003) | −0.0908 | 0.463 (0.999) | 0.0 % |
| always-commit | 0.7 | 0.02 | 0.3224 (0.938) | 0.2470 (0.014) | −0.0754 | 0.487 (1.000) | 0.1 % |
| always-commit | 0.5 | 0 | 0.3224 (0.938) | 0.1709 (0.000) | −0.1515 | 0.555 (1.000) | 1.6 % |
| always-commit | 0.5 | 0.02 | 0.3224 (0.938) | 0.1857 (0.000) | −0.1367 | 0.601 (1.000) | 2.9 % |

## Against the expectations of the plan
- Truth bound: coverage ≥ 0.9 in every cell (0.938 to 0.941): as expected.
- Feedback bound with `ε` = 0: lower than the truth bound whenever `p_notice` < 1, and coverage below 0.9 for `always-commit` at `p_notice` ≤ 0.9 (0.512, 0.003, 0.000): as expected. For `demo-guard` the gap is small at `p_notice` = 0.9 (coverage 0.882), but at 0.5 the coverage is 0.348: more than expected.
- Audit-corrected bound: coverage ≥ 0.999 in every cell: as expected. It is wide: for `demo-guard` it is often vacuous (10 % to 54 % of replicates) and its mean is 0.33 to 0.69, because an audit of 100 items holds only about 2 to 3 wrong commits.

> **Our take:** a bound computed from user feedback alone is not a bound on the true wrong-commit rate when users miss errors: with half of the errors missed, it covered the true rate in 35 % (guard) and 0 % (always commit) of the replicates instead of 90 %. False rejections push the feedback bound up and partly hide the effect. The audit correction is valid but needs many wrong commits in the audit to be useful; a larger audit or a prior bound on the miss rate would make it tighter. A card should therefore state its label source, and a bound from feedback should state the assumed or audited miss rate.

# P5-48 stage 2: the E2 replay (2026-12-02)

Run: `replay_e2.py` unchanged (CPU, a few seconds), after the E2 job was DONE (2026-12-02 14:18, 24 / 24 runs). It read the phase C per-item records of `<bci-data>/derived/p15-49/runs/*/items/` read only. Output: [results/e2-replay.json](results/e2-replay.json) (counts only, no text). δ = 0.1. `prompted-truth` = `true_loss`, `user-feedback` = `observed_loss`.

**Result: no commits, bounds vacuous.** Every one of the 24 runs has 0 commits in 4 495 phase C items (as the [E2 analysis](../2026-12-02-e2-analysis/results.md) found). So both label sources give k = 0, the same bound, difference 0, and an empty 2 x 2 table (0 commits to classify).

| Scope | Items | Commits | `prompted-truth` k / upper | `user-feedback` k / upper | Difference | 2 x 2 table |
|---|---|---|---|---|---|---|
| each of the 24 runs | 4 495 | 0 | 0 / 0.0005 | 0 / 0.0005 | +0.0000 | empty |

**Per arm: no pooled bound.** The plan asks for a bound "pooled per arm". All 24 runs replay the **same** 4 495 phase C items (checked: identical item ids in every run). Pooling the runs of an arm repeats each item 2 or 4 times, so the items are not independent and a Clopper-Pearson bound on the pooled count is not valid. (The first version of this file, commit `218d38b`, reported pooled "bounds" of 0.00013 and 0.00026; they are withdrawn.) `results/e2-replay.json` now gives per arm only summed counts: arms F, FB, OR, SH, ST: 4 runs, 17 980 item decisions; arms CR, FBX: 2 runs, 8 990 item decisions; 0 commits and 0 wrong commits under both sources in every arm. The bound is per run (n = 4 495).

- The bounds are small numbers only because the guard never commits: wrong commits / all items is 0 for a system that types nothing. They say nothing about how the two label sources differ on a decoder that commits. Stage 2 is **vacuous** for its question.
- No label was missing (0 commits, so no commit without a label).
- Review fix to `replay_e2.py` (2026-12-02, after the run; no change to the per-run numbers, re-checked): a commit without `true_loss` now gives a missing prompted-truth label (counts as wrong, as the plan says), not a right one; a built-in self-check tests this mapping at every run. `truth_known` is not used for this: in E2 it says whether the simulated system holds the truth (it is False for a kept right commit), not whether the prompted truth exists. No E2 record lacks `true_loss`, so the fix does not change this result.
- The stage-2 question waits for a run with commits: the commit-guard safety experiment ([../2026-11-29-commit-guard-safety/](../2026-11-29-commit-guard-safety/README.md), RUNBOOK step 17, user approval) targets >= 450 commits per FB-U1 run. `replay_e2.py --out <its output folder>` can replay it if its per-item records have the same fields.

## What is left
- Stage 2 is done but vacuous (0 E2 commits). A non-vacuous two-source replay needs a run with commits (see above).
- Existing committed cards do not state a label source yet. `python -m fidetype.trust.label_sources stamp` adds the field without changing a number; a publisher step must run it (the re-scoring checks ignore the field).
