---
title: Abstention floor (feasibility frontier for risk control)
type: concept
tags: [conformal, crc, ltt, abstention, selective-prediction, commit-guard, f1]
sources: [kotte-crc-feasibility, gorenshtein-agents-bci]
updated: 2026-11-29
---

# Abstention floor

## Definition
A selective rule commits an item or abstains (offers). Let µ be the mean loss of all candidate items, α the target for the mean loss **among commits**, and M the largest possible loss. If µ > α, any rule that keeps the risk among commits at most α must abstain on at least

**(µ − α) / (M − α)** of the items.

The proof is one line of total expectation: with commit share c, µ ≤ c α + (1 − c) M. The floor holds for every distribution-free method, including CRC, LTT, ACI and weighted (non-exchangeable) CRC. It is attained by a perfect score, so a better score can only close the gap to the floor, not pass it ([Kotte 2026](../sources/kotte-crc-feasibility.md), Prop. 3).

| Example (M = 1) | µ | α | Minimum abstention |
|---|---|---|---|
| NER, Kotte Table 1 | 0.46 | 0.10 | 40.0 % |
| QA, Kotte Table 1 | 0.62 | 0.10 | 57.8 % |
| A word-level commit with 20 % word errors (illustration) | 0.20 | 0.05 | 15.8 % |
| A sentence-level commit with WER > 0 on 80 % of sentences (illustration) | 0.80 | 0.05 | 78.9 % |

The last two rows are our illustrations, not measured values.

## Two kinds of risk
| Risk | Loss of an offer | Floor applies? |
|---|---|---|
| Selective risk: wrong commits / commits | — (offers are not counted) | Yes, as above |
| Fidetype headline risk: wrong commits / **all** items | 0 | No forced abstention: offering everything gives risk 0. The limit is on **how many** items can be committed: at most (1 − µ) + α of them, even with a perfect ranking ([commit-guard plan](../../experiments/2026-11-29-commit-guard-safety/plan.md), section 1b) |

## How Fidetype uses it
- **Pre-run vacuity check.** Before a guarded run, measure µ on the candidate unit in calibration data and compute the floor (or the commit ceiling). If the guard can commit only a few items, the run will be "safe but vacuous", as in E2 (0 of 4,495 phase-C items committed; [commit-guard follow-up](../../experiments/2026-11-29-commit-guard-safety/README.md)).
- **Lower µ, not only a new threshold.** A smaller commit unit (word prefix instead of whole sentence), a better decoder, or a narrower candidate set lowers µ. A different start guard alone cannot pass the floor.
- **Report coverage with risk.** A zero error rate at zero coverage carries no information. Report risk at matched coverage ([Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md)).

> **Our take:** this is the simplest explanation of our "certified but vacuous" results (E2, the P11-09 EMG trust config, A1). It is not a bug in the guard. It is the base error rate of the unit we try to commit.

## Related
- [Conformal risk control](conformal-risk-control.md), [Learn then Test](learn-then-test.md), [ACI](adaptive-conformal-inference.md)
- [Trust decision](trust-decision.md)
- [Kotte 2026](../sources/kotte-crc-feasibility.md), [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md)
