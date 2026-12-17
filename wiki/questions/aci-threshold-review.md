---
title: Does ACI still set the live commit threshold?
type: question
tags: [commit-guard, aci, ltt, replay, monitoring]
sources: [adaptive-conformal-inference, learn-then-test]
updated: 2026-12-16
---

# Does ACI still set the live commit threshold?

**No.** In the second commit-guard replay, the session threshold controls live commits. [Adaptive conformal inference (ACI)](../sources/adaptive-conformal-inference.md) records a separate decision. The runner checks both the ACI accounting identity and the independence of the live decision from ACI. These checks answer different questions.

## Why the earlier threshold rarely mattered

The [first runner](../../experiments/2026-11-29-commit-guard-safety/cg.py) counted a binding item when the ACI threshold exceeded the session threshold in commit mode. In the [first aggregate](../../experiments/2026-11-29-commit-guard-safety/results/results.json), `runs.*.aci_binds` was zero in 8 of 10 runs. The exceptions were SH-U1-s1 (144 items) and FB-U2-s0 (43). All ten passed H-id. The [independent review, M2](../../experiments/2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md) (`e953eb1`) and [reported limits](../../experiments/2026-11-29-commit-guard-safety/results.md) give the final ACI threshold as 0.0 in seven runs and at most 0.048 in the other three.

**Cause C4.** Under the session [Learn then Test](../sources/learn-then-test.md) rule, FB-U1 seeds 0 and 1 recorded 51 and 57 observed errors across 4,495 phase-C items each (0.0113 and 0.0127 per item). ACI counts only monitored items, including those without a commit. Its observed rates were 51 / 4,475 (0.0114) and 57 / 4,495 (0.0127), both below the 0.041 target. The update is `0.05 * (observed loss - target)`. Starting at 0.9, constant mean drift without clipping would bring the threshold to zero after about 608 and 636 monitored items, respectively. These are estimates. The aggregate reports a final threshold of 0.0 for both seeds but does not record when either first reached zero. [Design analysis §2c](next-commit-guard-design.md#2c-cause-c4-aci-does-not-bind-problem-3)

## Decision and implementation

On **2026-12-04**, [plan §3f](../../experiments/2026-12-04-commit-guard-v2/plan.md#3f-c-aci-as-monitor-only) (`c023f34`) removed ACI from the live threshold and retained G1 as a code check. [Owner decision D-23](decision-queue.md) on the same date approved the core scope with a 15 GPU-hour cap, the harm thresholds, HX0 baseline and T12 check. [Amendment 1 §1](../../experiments/2026-12-04-commit-guard-v2/amendment-1.md#1-owner-approval-decision-d-23-2026-12-04) records that approval. Optional FB-U2 was outside scope.

The [configuration](../../experiments/2026-12-04-commit-guard-v2/config.json) sets `aci` to `monitor`. The [runner](../../experiments/2026-12-04-commit-guard-v2/cg2.py) at `47a01174` separates the live decision from two checks.

- `threshold`, `decide` and `observe` (lines 459–496) use `lambda_session` in commit mode. The gate and score determine the live decision. ACI receives the effective score and updates on its own ticket. The live alarms use live feedback. The separate `old_rule_item` shadow still uses ACI for the historical comparison.
- `aci_identity` (lines 575–580) checks the monitor's observed mean loss against its certificate with tolerance `1e-12`. It passes trivially with zero observations. Every summary below has observations.
- T15 recomputes the expected decision without ACI and checks the threshold on each commit (lines 1413–1417). Zero violations sets `h_id.aci_never_sets_threshold` true (line 1653). [T12 replay](../../experiments/2026-12-04-commit-guard-v2/t12_replay.py) checks decision agreement in `checks.aci_threshold` (lines 232–235) and G1 separately (lines 260–261).

The [monitor regression test](../../experiments/2026-12-04-commit-guard-v2/test_cg2.py) sets ACI to 0.999. It requires a live commit at score 0.95 while the monitor declines, and a refusal at 0.89 below the session threshold.

## Committed evidence

Both summaries were committed in `9096f817`. The [T15 aggregate](../../experiments/2026-12-04-commit-guard-v2/results/results.json) records true for `h_id.aci_never_sets_threshold`, `h_id.aci_identity`, `aci.holds`, `h_id_pass` and the corresponding `core.H_id` entry in **all eight completed runs**. Counts below come from each run's `commits` and `aci_commits`.

| T15 arm | Seed | Phase-C items | Live commits | ACI commit tickets |
|---|---:|---:|---:|---:|
| F-U1 | 2 | 4,495 | 94 | 94 |
| F-U1 | 3 | 4,495 | 94 | 94 |
| FB-U1 | 2 | 4,495 | 1,046 | 1,044 |
| FB-U1 | 3 | 4,495 | 958 | 958 |
| HX0-U1 | 2 | 2,191 | 26 | 26 |
| HX0-U1 | 3 | 2,191 | 28 | 28 |
| HX-U1 | 3 | 2,191 | 28 | 28 |
| HT-U1 | 3 | 2,191 | 372 | 372 |

FB-U1 seed 2 recorded two more live commits than positive monitor tickets. The [T15 review](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t15-cold-results-review.md) confirms that the pre-check stopped HX and HT on seed 2. Neither has a run result.

In the [T12 aggregate](../../experiments/2026-12-04-commit-guard-v2/results/t12.json), both `per_seed` entries have `checks.aci_threshold`, `checks.aci_identity`, `aci.holds` and `code_ok` true. Each has 490 monitor observations and 103 live commits on 700 items. Final monitor thresholds differed (0.4955 and 0.5455, rounded), while the live decisions were identical. The two seeds reused the same recordings. The [T12 review](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-cold-results-review.md) confirms both code checks passed.

> **Our take:** The evidence meets [P15-93](roadmap-standard.md#p15-93-aci-threshold-almost-never-binds) through the dated removal of ACI from live decisions. This conclusion concerns the replay implementation only. G1 gives no guarantee about errors among live commits. T12 still had 14 wrong commits out of 103 and retained outcome T-F. [Registered replay outcomes](../../experiments/2026-12-04-commit-guard-v2/results.md)
