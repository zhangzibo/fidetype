---
title: Spread-aware score drift with a fixed false-alarm budget
type: experiment
task: P5-12
updated: 2026-12-08
---

# Can a spread alarm preserve small mean-shift sensitivity?

**Prospective protocol.** Commit and independently review this plan before running any comparison. A later implementation and run require separate authorization. The endpoint is the first score-drift alarm in one uninterrupted monitoring episode. [Roadmap criterion](../../wiki/questions/roadmap-standard.md#p5-12-spread-aware-drift-test-without-the-small-shift-cost)

In the published comparison, the five-bet detector found widening from SD 1 to 2 in 200/200 runs. At a mean shift of −0.25 SD it detected 89/200 runs versus 122/200 for the original detector. The 0.165 loss exceeded the 0.10 margin. Those published cells included pre-change alarms as detections at delay zero. [P5-09 plan](../2026-11-16-p5-09-drift-spread/plan.md) · [Results at `9277177`](../2026-11-16-p5-09-drift-spread/results.md)

## Detectors and false-alarm budget

Use the shipped `ConformalDriftTest` with two-sided bets, jump rate 0.01, and the existing smoothed online ranks. At total level α, run these on each identical stream:

| Detector | First alarm |
|---|---|
| Mean baseline (P5-01) | `spread=False` at α |
| Equal-weight mean and spread bets (P5-09, descriptive comparator) | `spread=True` at α |
| Fixed split (sole candidate) | First crossing by either `spread=False` at 0.90α or `spread=True` at 0.10α |

The split reserves most of the level for the original mean test. Its mean branch needs only `log(1/0.90)` more log capital than the baseline. The other branch uses the existing five-bet detector. Freeze the allocation before generating inputs. Each branch sees every item in the same order with the same tie-break seed. Use the first inclusive threshold crossing, count simultaneous crossings once, and never reset after an alarm. [Detector source](../../src/fidetype/trust/drift.py), blob `a1a1b56e9dad4d076a86996ccb929410390953f8`.

Under exchangeability of the reference and live scores, the smoothed ranks give each branch a nonnegative test martingale of initial capital one. The probability of ever crossing a branch threshold is at most its allocated level. The union bound gives at most α for the candidate, including when both branches use identical ranks. This bound is over a fresh reference and live stream; the finite null sweep below checks the implementation.

## Paired synthetic streams

Use NumPy `Generator(PCG64(SeedSequence([20261208, cell, replicate])))`, with replicates numbered from zero. Generate a fresh reference of 200 independent standard normal scores first. For cells 1–2, draw 2,000 further standard normals. For cells 3–6, draw 500 standard normals then 5,000 independent normals with the indicated mean and SD. Finally draw one tie-break seed with `int(rng.integers(1 << 30))`. Reuse the complete draws and seed across all detectors within that replicate. Each cell has its own streams.

| Cell | Live condition | α | Replicates | Candidate criterion, inclusive |
|---|---|---:|---:|---|
| 1, 2 | No change | 0.01, 0.05 respectively | 1,000 each | At each level, any-alarm fraction ≤ α + 3√(α(1−α)/1000), the P5-09 Monte Carlo tolerance (at most 19 and 70 alarms respectively) |
| 3 | Mean 0, SD 2 after change | 0.01 | 200 | At least 190 first alarms in the post-change window |
| 4 | Mean −0.25, SD 1 after change | 0.01 | 200 | Candidate detected count ≥ paired baseline detected count − 20 |
| 5, 6 | Mean −0.5, −1.0 respectively, SD 1 | 0.01 | 200 each | In **each** cell, candidate median delay ≤ 1.25 × baseline median delay |

Keep all replicates in the denominator. Classify the first crossing as early (live items 1–500), post-change (501–5,500), or absent. For the primary comparison an early or absent crossing receives infinite delay and zero detection credit. A post-change crossing at live item 501 has delay 1. Compute each median over all 200 runs as the average of the two middle ordered delays. A nonfinite baseline median leaves that delay comparison inconclusive; a nonfinite candidate median against a finite baseline fails.

Also report cells 3–6 under the published P5-09 convention (early alarms receive credit and delay zero). Require the cell 4–6 margins under both conventions so early alarms cannot create a pass or hide a loss against the historical metric. Use unrounded counts and medians to decide.

## Reporting and decision

Report counts and denominators for every cell and detector, early/post-change/absent counts for each changed cell, paired candidate-only and baseline-only detections, and the two median delays and their ratio for each delay gate. State the plan and implementation revisions, NumPy version and seed scheme. Label nonfinite summaries explicitly. A pass requires all primary and historical-margin gates. Record any failed gate; an incomplete run or undefined required comparison cannot establish a pass. Keep the allocation, seed set and horizons fixed even if a gate misses narrowly.

This comparison uses generated scalar scores. P5-09's published T12 permutation and chronological results are historical context; this protocol makes no new participant-data or field-performance claim. A pass qualifies the candidate for a separate default-change decision and changelog entry. Drafting or running this protocol leaves the shipped default at `spread=False`.
