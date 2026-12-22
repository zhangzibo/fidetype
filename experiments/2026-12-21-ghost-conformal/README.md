# What does a 90% prediction set cover?

Offline replay, 2026-12-21. [Registered rules](prereg.md) at `f5f62734`, [code](run.py) at `1ddffb4c`, [aggregate tables](results/aggregate.json). The STEW analysis is an **internal benchmark**.

**The overall average can conceal frequent misses on the event of interest.** In the P300 study, only 26.35% of target flashes had a set that included the target label. Coverage of non-targets was 98.57%. Overall coverage just cleared 90%. A system that needs to catch rare events cannot rely on that average.

| Signal and evaluation | Examples | Mean coverage [95% interval] | People at ≥90% | Kept | Error among kept | Observed 90% target |
|---|---:|---:|---:|---:|---:|---|
| Error, Iwane visit 2 → 3 | 3,483 | 91.71% [90.23, 93.30] | 11/16 | 74.82% | 7.27% | Met |
| P300, Study A runs 6–7 → 8–10 | 34,034 | 90.07% [89.67, 90.48] | 7/13 | 63.98% | 3.85% (12 people) | Met |
| Task vs rest, STEW, internal benchmark, held-out people | 3,552 | 88.99% [87.56, 90.34] | 29/48 | 70.02% | 15.36% | Below |

Each person has equal weight. An answer counts as kept only if the set contains one label and the detector permits an answer. The error column averages the fraction wrong among those answers per person. One P300 participant had none. Empty sets miss, two-label sets cover but abstain. The constant-half control covers everything and keeps nothing. The target applies to the unrounded mean before veto. It gives no accuracy promise for kept answers.

| Evaluation | Coverage on negatives | Coverage on positives | Error among kept positives |
|---|---:|---:|---:|
| Error | 96.18% | 76.59% | 21.73% |
| P300 | 98.57% | 26.35% | 83.42% |
| STEW, internal benchmark | 88.68% | 89.30% | 17.58% |

For error, use pre-existing held-out tails and the original visit-one model. On identical late visit-three cases with equal calibration budgets, the earlier part of that visit gave 89.40% coverage versus 91.51% with visit-two labels. The paired difference was −2.11 percentage points [−4.35, −0.12]. Task mix also changes. The separate visit-two half split gave 89.90%. For P300, coverage for runs 8, 9 and 10 was 90.17%, 90.02% and 90.04%. Only error has a visit change here.

The intervals resample whole people, or the eight linked six-person blocks for STEW (internal benchmark), 10,000 times with fixed fits and cutoffs. They describe these data. Temporal dependence, overlapping training sets and shifts limit generalization. No actions were taken. See [how the rule works](../../wiki/questions/ghost-conformal-application.md).

## Reproduce

Follow the [input instructions and masked command](prereg.md#execution-gate) with a fresh output name. This run used `g56-conf-01`. All integrity checks passed. The JSON contains group totals, pooled rates, equal-person means, contributor counts, controls, intervals and class breakdowns. Individual counts and input receipts stay private. The independent code review passed 20 generated tests and checked all six split configurations.
