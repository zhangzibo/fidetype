# S-T15 policy grid and label nulls · 2026-12-16

**[P13-27](../../wiki/questions/roadmap-standard.md#p13-27-s-t15-grid-commit_p-recovered) remains open.** The original grid value is one of 0.30, 0.40 and 0.50. All three leave the 60 reported NX, NW and NP thresholds unchanged. The public build outputs inspected here do not identify the winner. No rerun or change to the [post-hoc results](results.md).

## Where the value was lost

Use the files at build commit `da2981a0` for the following trace. The [entry builder](../2026-11-17-p6-02b-v02-entries/run.py) calls `calibrate` in `stage_t15_model("m4-13")`. It keeps 616 of 722 validation-selection inputs after excluding track test units. The seed-0 split is 154 fit, 231 policy search and 231 LTT. The two 231-item sets have different jobs.

1. [Drop-in calibration](../../src/fidetype/trust/dropin.py) uses the [v4 harness settings](../../src/fidetype/trust/frozen.py) with no policy-grid override. The [harness](../../src/fidetype/eval/harness.py) fits the [default policy grid](../../src/fidetype/trust/policy.py) and records the selected row in memory as `pipe.fit_report["policy_config"]`. The grid's `commit_p` entries are 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.98 and 1.01. The 0.01 spacing printed in the guard recipe belongs to LTT.
2. [Risk control](../../src/fidetype/trust/risk_control.py) replaces the policy threshold with `max(grid_p, lambda_hat)`. The frozen configuration stores the resulting policy and selected risk-control fields. It omits the earlier policy row. The [guard](../2026-11-17-p6-02b-v02-entries/results/guard-t15-m4-13.json) gives 0.51 for both lambda and the final threshold. The [stage entry](../2026-11-17-p6-02b-v02-entries/results/stages.json) and the later [edit-8 reference](../2026-11-17-p14-21-edit8-rows/results/p14-21.json) report the final threshold for this build.
3. Therefore `grid_p ≤ 0.51`. Exactly three grid entries survive. Holding the other fitted fields fixed, each produces identical frozen JSON and the same ID `tcfg-995e4aad89eb96aa`. The ID cannot distinguish the original rows. The real LTT counts (28 commits, 6 wrong) concern the other split and do not rank the policy candidates.

## What the published nulls establish

At `d6b93e44`, [the null runner](run.py) used a floor of minus infinity when the shipped threshold equalled the real lambda. This sentinel means the floor was omitted. For each relabeling the LTT step computes lambda before the floor is applied. The commit count uses scores greater than or equal to the resulting threshold. The function `null_block` saves the distinct thresholds over every seed without rounding finite values.

| [S-T15 summary](results/summary.json) | Seeds | Minimum lambda | Largest possible grid floor |
|---|---:|---:|---:|
| NX | 20 | 0.58 | 0.50 |
| NW | 20 | 0.51 | 0.50 |
| NP | 20 | 0.55 | 0.50 |

For every listed run, `max(grid_p, lambda) = lambda`. This proves equality of the decisions, counts and tests based on those counts for the fixed-score, fixed-grid extension. No primary null needs rerunning to resolve a floor effect. The original R2 group-identity interpretation remains withdrawn.

**Limit.** The additional same-size random groupings (500 × 20 NW draws) and 500 additional NP draws in `group_control` have no published threshold minima. Their means cannot establish that every lambda was at least 0.50. No invariance claim for those extra draws, a new seed or a refitted grid follows from this proof.

**Missing evidence.** To finish recovery, obtain a public, build-matched export of the pre-combination `policy_config.commit_p` or a reproducible policy-grid selection table with the original ordering, feasibility and objective values. The public artifacts checked here lack that information. If the recovered floor could affect the additional draws, check those thresholds or rerun the affected control before extending the conclusion.

[CPU checks](test_2026_12_16_st15_grid.py) reproduce the configuration ID, check all reported threshold sets and show a generated lower-lambda counterexample. No calibration items or private files were used.
