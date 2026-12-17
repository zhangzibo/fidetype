# Can a smaller gallery or more repetitions make the A1 gate useful?

2026-12-16 · Retrospective analysis for [P16-15](../../wiki/questions/roadmap-standard.md#p16-15-a1b-image-gate-on-an-easier-decision). Sources are the [A1 plan](plan.md), [results](results.md) and [published aggregates](results/summary.json). No new scores or fits.

**Keep P16-15 open.** A four-trial experiment with smaller galleries is feasible in principle. The published ranks constrain accuracy before selection. They cannot determine errors among commits or how often the gate fires on null inputs. The numbers rule out some shortcuts, but do not justify declining the study. The original outcome remains B.

## Sharp bounds from two reported ranks

Keep each unit's 200 similarities fixed. Include the true image and sample K−1 distinct distractors uniformly from the other 199. This describes a forced choice with the answer present. It does not cover selected hard negatives, a different label taxonomy or an open gallery. Average over draws for these same units. No independence across units is needed for that expectation.

The [rank code](a1gate.py) counts strictly higher scores. Let r be one plus that count. The probability that no sampled rival beats the truth is

`p_K(r) = choose(200 − r, K − 1) / choose(199, K − 1)`.

There are 200−r eligible rivals. An impossible choice has probability zero. For two choices this reduces to (200−r)/199. Let A, B, C be the counts at rank 1, ranks 2–5 and ranks 6–200. With N = A+B+C the sharp limits are

- lower = `(A + B p_K(5) + C p_K(200)) / N`
- upper = `(A + B p_K(2) + C p_K(6)) / N`

The function is nonincreasing. Putting each bin's mass at its last or first rank attains the two endpoints. Sharpness refers only to those two reported rank totals. These are expected percentages, neither confidence intervals nor observed smaller-gallery results.

| Participant | Trials per input | A / B / C | Random 2-way | Random 10-way |
|---|---:|---:|---:|---:|
| 1 | 4 | 490 / 909 / 2,601 | 34.5182–98.2520 | 31.1072–85.4147 |
| 2 | 4 | 560 / 941 / 2,499 | 37.0521–98.3121 | 33.5211–85.9102 |
| 1 | 80 | 34 / 66 / 100 | 49.3367–98.5779 | 44.3835–88.0827 |
| 2 | 80 | 48 / 57 / 95 | 51.9271–98.6633 | 47.6493–88.8075 |

For unique maxima the table gives top-1 accuracy. With ties it gives credit whenever the truth shares the maximum. The actual gate uses first-maximum `argmax`. If gallery order is uniformly randomized, the sharp winning lower bound with unrestricted ties is the displayed lower bound divided by K. Each surviving truth wins with probability at least 1/K. Equality occurs when all non-higher rivals tie it. The upper bound remains attainable without ties. Fixed-column tie wins cannot be recovered from the two ranks. Prespecify a tie rule and avoid always placing the truth first.

Even the best ten-way **expected** accuracy falls short of 90% for an always-commit policy in all four rows. This does not exclude a lucky draw or a high-precision subset. Two-way bounds straddle 90%. Chance is 50% or 10% respectively. Higher 200-way accuracy after averaging 80 trials does not establish improvement on either smaller gallery. There is no 20-trial rank summary. Averaging EEG before a nonlinear encoder cannot be reconstructed by averaging ranks.

## What must be calibrated

The [runner](a1run.py) used 200 validation concepts and 300 separate calibration concepts, each with ten images and four recordings per image. With four-trial means this gives 2,000 validation inputs for temperature, 1,000 ordering and 2,000 certification inputs for precision, and all 3,000 calibration inputs for conformal sets. A reduced gallery can subsample the original rivals. Freeze the draws, fit the temperature and both thresholds again for that task, then apply them unchanged to evaluation. Repeated galleries on one unit do not create independent calibration samples.

The [precision test](../../src/fidetype/trust/precision_bound.py) uses the **commit count** m and wrong count w at each ordered threshold. It requires `Pr[Binomial(m, 0.10) ≤ w] ≤ 0.10` and stops at the first failure. Zero errors need 22 commits (1.1% of 2,000), one needs 38. At 100 commits it allows five errors. A1's first certification steps gave 6 wrong of 9 and 0 of 5. Neither [participant 1](results/gate_sub-01.json) nor [participant 2](results/gate_sub-02.json) has a certified threshold.

Simply retaining the old gates forces zero commits at any gallery size. Worse, both old conformal cutoffs exceed 0.99. Since the maximum probability is at least 1/K, a two- or ten-way set is then nonempty and fits the ten-image offer cap, even on nulls. Every input would get an offer. This supplies no evidence of useful selection.

Ranks leave the confidence margins unknown. For example, at T = 0.05, two cosine scores of 0.01 and 0 give the winner probability 0.550, while 0.20 and 0 give 0.982. Both have the same ordering. Assigning the larger margins to correct or incorrect winners can reverse the error rate at threshold 0.90 without changing a single rank.

## Repetition and test support

The same training partition supplies **zero** matched 20- or 80-trial averages of a single image. Pooling different images of a concept changes the target. The 200 test images each have 80 trials. Keeping all 200 for evaluation would give the following counts per participant with disjoint averages.

| Trials averaged | Units per image | Test units | Commits at 5% | Largest wrong count at that volume passing point and exact upper limits |
|---|---:|---:|---:|---:|
| 4 | 20 | 4,000 | 200 | 20 |
| 20 | 4 | 800 | 40 | 3 |
| 80 | 1 | 200 | 10 | None |

Rule (ii) requires at least 5% commits, wrong/commits ≤10%, and both one-sided 95% upper limits ≤20%. With zero errors the exact upper limit is `1 − 0.05^(1/m)`. Ten commits give 25.89%. Fourteen give 19.26%, so at 80 trials at least **14/200 (7%)** must commit even with no errors. The table omits the additional image-bootstrap check. The roadmap asks for a nonzero rate and a report. That alone would not earn A1 outcome A.

A new split could reserve some 80-trial concepts for validation, ordering and certification. At 80 trials even perfect certification with every item committed needs at least 22 certification images. At 20 trials the arithmetic minimum is six images with four units each, with dependence within image. These are optimistic counts before validation and ordering. Such a split reduces the evaluation denominator, changes the original design and reuses previously inspected concepts. The [coverage analysis](notes-2026-12-16-coverage-shift.md) explains the exchangeability limitation.

## Nulls and decision

The [three nulls](a1gate.py) were generated on four-trial units only. Each had zero commits in 4,000 inputs per participant under a disabled commit threshold. New confidence and null margins are unknown. A threshold ≤1/K would commit on every null in exact arithmetic. On the original 0.01 grid a candidate therefore needs at least 0.51 or 0.11, respectively. This is necessary only.

The most direct follow-up is to preregister four-trial reduced galleries. Pair each real unit's gallery with the same gallery on channel-wise trial shuffle (N1), time reversal (N2) and shared-phase spectrum-matched noise (N3). Keep image identities for the cluster bootstrap. For each null require commits/units ≤10% and both 95% upper limits ≤20%. Check real errors and coverage separately, the paired real versus N1 set sizes per image (one-sided Wilcoxon p < 0.01), and the original 200-way 80-trial decoder validity check. Retain the drift and cluster qualifications. Report the 80% coverage diagnostic. For larger averages regenerate all three nulls at the chosen width. The published 80-trial accuracy diagnostic has no such controls.

No candidate-level scores, new calibration results or matched reduced-gallery null counts enter this analysis. A coarser-label task would also need a mapping and a scoring rule. None of these alternatives is excluded by the aggregates. [Reproducible arithmetic and generated checks](test_2026_12_16_easier_galleries.py).
