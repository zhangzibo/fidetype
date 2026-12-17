# A1 coverage across concepts and repetitions

2026-12-16 · Retrospective numerical assessment for [P16-17](../../wiki/questions/roadmap-standard.md#p16-17-cal-to-test-shift-study-for-the-a1-gate), gap 254. Public aggregates at `0389a246` only.

**The published A1 comparison cannot separate a change of concept population from a change of repetition protocol.** Both sides average four trials per decision. They differ in how often an image was presented, how many different images represent a concept and which images compete in the gallery. The numbers below support the “why not” branch for identification from this design. A test-like recalibration is feasible in principle. No such study was registered or run here. The original [outcome B](results.md) stands.

## What was measured

The [plan](plan.md), [unit construction](a1data.py), [scoring path](a1run.py) and [gate](a1gate.py) define the following support **per participant**. An image is a particular exemplar of a concept. A unit is one input to the decoder.

| Partition and role | Concepts | Images per concept | Trials per image | Trials averaged per input | Inputs per image | Total inputs |
|---|---:|---:|---:|---:|---:|---:|
| Training partition, decoder fit | 1,154 | 10 | 4 | 1 | 4 | 46,160 per epoch |
| Training partition, validation | 200 | 10 | 4 | 4 | 1 | 2,000 |
| Training partition, calibration | 300 | 10 | 4 | 4 | 1 | 3,000 |
| Test partition, primary sets | 200 | 1 | 80 | 4 | 20 | 4,000 |
| Same test images, accuracy diagnostic | 200 | 1 | 80 | 80 | 1 | 200 |

Calibration uses the true image plus one image from each of 199 other calibration concepts sampled for that unit. Test uses one common gallery of 200 images. Concept identities are disjoint across the four roles. The two participants share the split. Repeating it on another participant does not fill a missing cell.

The conformal set covers a unit if its true image has score `1 − p_true ≤ q + 1e-12`. The [quantile](../../src/fidetype/trust/conformal.py) uses all 3,000 calibration units at alpha 0.10. Ordering (1,000) and certification (2,000) are separate jobs for the commit rule. The [first](results/gate_sub-01.json) and [second](results/gate_sub-02.json) gates have different q values. The [summary](results/summary.json) measures membership even for abstentions. Neither person received offers or commits, so these are not rates among displayed sets.

| Participant | Covered / 4,000 | Coverage | Short of nominal 90% | Early / late coverage, 2,000 each |
|---|---:|---:|---:|---:|
| 1 | 3,385 | 84.625% | 215 units (5.375 points) | 83.20% / 85.55% |
| 2 | 3,559 | 88.975% | 41 units (1.025 points) | 86.80% / 89.20% |

Both clear the registered V2 floor of 80%. Nominal coverage is a target. The calibration rank is ceiling(3,001 × 0.90) = 2,701, so the in-sample fraction covered is at least 2,701/3,000, possibly higher with ties or the tolerance. That gives descriptive gaps of at least 5.408 and 1.058 percentage points respectively, without a population guarantee. Early and late use reconstructed session halves and regroup the trials. Both halves use the same test concepts and four trials per unit. Their contrast mixes session, time and presentation history. The 80-trial top-1 accuracies of 17% and 24% supply no 80-trial set coverage. R2 reports pooled commit diagnostics, not the missing coverage cells.

## Replication support and identification

| Concept source | Four recorded trials per image | Eighty recorded trials per image |
|---|---|---|
| Training-partition calibration concepts | 3,000 images with one unit each | No images |
| Test concepts | No images recorded under this schedule | 200 images with twenty units each |

For a fixed model, gallery rule and cutoff, even an additive model with intercept, test-partition indicator and high-repetition indicator has only the rows (1,0,0) and (1,1,1). Its rank is two. Adding any amount to the concept coefficient and subtracting it from the schedule coefficient leaves both predictions unchanged. The real design also changes gallery construction and exemplar diversity. Treating all 4,000 test units as independent cannot fix that support problem.

Let t be observed test coverage and x the unknown coverage of the same concepts under a four-presentation acquisition schedule, holding the test scoring rule fixed. With only 0 ≤ x ≤ 1, the schedule contrast t − x lies in **[−15.375, 84.625]** percentage points for participant 1 and **[−11.025, 88.975]** for participant 2. Even its sign is unidentified. These are logical bounds, not confidence intervals or claims that extreme responses are plausible. Selecting four trials from an 80-trial recording cannot undo the presentation schedule.

**A narrower question has an exact answer.** At fixed q, choose one of the twenty existing units uniformly within each test image. If image i has h_i covered units, the expected coverage is the average of h_i/20, exactly the published pooled fraction. Thus merely counting fewer units per image has zero expected effect on this fixed-score mean. This says nothing about changing q, using a different averaging width or selecting early repetitions.

With independent random choices across images the conditional variance of this mean is `sum h_i(20−h_i) / 4000²`. Only the sum of the h_i is published for this endpoint. Concavity gives the smallest variance by filling images to 20 before starting another, and the largest by distributing hits as evenly as possible. The corresponding standard deviations are **0.217–2.549** and **0.109–2.210** percentage points for participants 1 and 2. These bounds use totals alone and describe random thinning, not sampling new people or concepts.

## What a different split could answer

A future plan could freeze the original encoder, temperature, scores and 200-way gallery per person. Split the 200 test concepts by a prespecified random permutation into 100 for recalibration and 100 for evaluation, using the same assignment for both people. Keep every repetition of an image on its assigned side. The gallery is shared as a fixed candidate list only. For disjoint galleries there are too few test concepts for two 200-way tasks. Reducing the gallery would change the question.

1. Compare the original q with a test-derived q on the same 2,000 evaluation units. With 2,000 calibration units the rank is 1,801. With one randomly selected unit per calibration image it is 91 of 100. Compare these two cutoffs and a size-matched draw from 100 original calibration concepts, one unit each. Prespecify repeated draws and their aggregation. Keep evaluation fixed, report coverage and set sizes by image and participant, and account for repeated draws on the same images. These contrasts probe calibration source and the number of calibration units per image. They cannot isolate exposure history.
2. The old cutoff's coverage on any half is bounded by `max(0,H−2000)/2000` and `min(H,2000)/2000` from H total hits. That is 69.25–100% and 77.95–100%. Even the half-specific original baseline is missing. For illustration, assign 1,801 old hits to the calibration half with scores well below q and place all evaluation scores above those 1,801. Then the new cutoff covers none. Alternatively put all 2,000 evaluation scores below q and the remaining old hits in calibration. Its new cutoff exceeds q and covers all evaluation units. Both constructions preserve each published primary hit total. They are generated rank examples only. Totals alone do not determine recalibrated coverage.
3. Leave-one-image-out recalibration on the same bank has a further limitation. Each fold fits on 3,980 units at rank 3,583. The lowest 3,583 pooled scores must be covered because withholding a block cannot lower that order statistic. Without ties within the gate tolerance, ranks above 3,602 cannot be covered because at most 19 lower scores disappear alongside a held-out unit. Pooled coverage would therefore be mechanically constrained to **89.575–90.050%** under that separation condition. Ties can increase the upper end. Near-nominal pooled coverage from such a rotation would be weak evidence about transfer.

The published cutoffs and totals lack image-indexed true scores and ranks. A paired analysis needs these or equivalent sufficient summaries. A smaller averaging width would need new scoring from the component trials. The historical bank has already informed this question. An analysis reusing it must disclose that exposure.

For separate effects of **acquisition** and concept population, sample multiple concepts and exemplars from each population under both schedules, randomizing comparable images to schedules within population and balancing session and order. Hold gallery composition rules, four-trial aggregation and scoring fixed. Keep calibration and evaluation concepts disjoint and compare schedules within population and populations within schedule, including their interaction. That would address a different question from thinning or rotating the existing test bank.

[Generated and aggregate checks](test_2026_12_16_coverage_shift.py) use only the two published gates, the summary and synthetic ranks. No historical scores or rules changed.
