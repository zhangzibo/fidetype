---
title: Plan B (P15-70) amendment 1 - runner details where the plan is not exact
type: experiment-amendment
task: P15-70 (gap 263)
updated: 2026-11-28
---

# Amendment 1: runner details (2026-11-28, before any GPU run)

Written with the runner commit, **before any GPU run and before any test reading of this experiment**. The plan ([plan.md](plan.md), `d7b699b`) and the rules ([emg_seeds_rules.py](emg_seeds_rules.py)) do not change. This file records the points where the plan is not exact, and the choice the runner makes. No point changes an arm, a seed, a session role, a step count, an LR, a rule, a threshold or a cap.

| # | plan text | ambiguity | choice in the runner |
|---|---|---|---|
| 1 | 10: "Outputs only to `derived\f3-emg-seeds\`" | the orchestrator brief gave `derived\p15-70\` as an example name | the plan wins: `C:\Users\zhang\bci-data\derived\f3-emg-seeds\`. The runner refuses every other folder under `derived` |
| 2 | 4.2: seeds 40-47 in both groups | the plan does not say whether one seed gives the same init in group F and group O | as in P15-54 (one seed, one init across budgets): seed s gives the same init of new layers and the same batch-index stream (RNG key `[s, 12, j code, 2]`) in both groups. The groups use different sessions, so the batches hold different trials. Each verdict is inside one group, so this does not couple the two verdicts |
| 3 | 5: "Runs per (group, seed): R, E, E0, E-d, R-d"; 8: the ±0.03 band adds 2 deranged runs | where the conditional C2 pair runs | right after its j = 0 run, before the next slot (the P15-54 order). The trigger uses the accepted (S3) normal and deranged results |
| 4 | 11: "group F 6 GPU h ... total 11 GPU h" | when the cap is checked | on the run's own GPU clock (`gpu_clock.json`, wall time while the runner works, the P15-54 clock), before each slot that is not done and before each S3 re-seed. A run that has started is finished, so a cap can be passed by at most one run (about 5 min). At the group-F cap, group O starts; at the total cap, the summary is written with status `cap` and `DONE` |
| 5 | 9: "Every label is reported with the R qualifier" | C2(R) cannot be computed (a run is missing because of a cap) | the qualifier is then `R-not-tested`. A missing C2(E) run, or a missing R, E or E0 normal run, gives the group **no label** (plan 11); the summary lists the missing runs and the reasons |
| 6 | 9: "primary = group-F label; secondary = group-O label" | `emg_seeds_rules.outcome` needs both labels | if both exist, the runner calls `outcome`; if one is missing, it reports the other label, `agree` = null and a note |
| 7 | 9: S4 flag | which runs set the flag for E and for E0 | E label: an accepted E or R normal run did not train (the `e_label` docstring). E0 label: an accepted E0 or R normal run did not train. A deranged run that did not train fails its C2 seed (P15-54 `c2_rule`, S4) |
| 8 | 8: "secondary: the P15-54 win rule for N seeds" | which per-seed CI | the P15-54 per-seed paired sentence bootstrap (`e1.bootstrap_delta`, 10,000 resamples, RNG seed 0), as in P15-54 `win`. Reported for E vs R and E0 vs R; not in the labels |
| 9 | 12: "The CPU smoke test of the runner uses non-test sessions as stand-in targets" | which sessions | group F stand-in: 2022-05-18, 05-23, 05-25 (seeds 40, 41); group O stand-in: 2022-06-01, 06-08 (seed 40). They are a test session of neither Plan B nor the sister plan (P15-54 val and source sessions). In smoke mode the cache holds these 5 sessions only, so the smoke run cannot read a test session; a guard checks it |
| 10 | 4.2 / 12 step 2: stage 0 | what `session_roles.json` holds | the group roles from `emg_seeds_rules.roles` (from trial-table counts), the counts, and per group the train-pool size, the test-set size, the overlap count and the frames per character. No neural value and no sentence text. The runner refuses to start if the file's groups differ from `roles(counts)` |

## Observation from stage 0 (descriptive; no change)
- Frames per character of the train pools (10 ms frames): group F **85.35**, group O **93.32**. The P15-54 stage-1 pool had 159.2 (the same code gives 159.23 on that pool). So `ln(97 (F − 1))` would be 9.01 (F) and 9.10 (O) instead of 9.6.
- The plan (6.1, S1) says "b is not re-derived". The runner keeps **b = 9.6** for every new head (R, E0). This is reported here before any training, so the choice is not made after a look.
- Overlap (test sentences whose text is in the train pool): 0 in group F, 0 in group O.
