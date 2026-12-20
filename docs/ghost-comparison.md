# Comparing confirmation budgets — internal benchmark

Run this from a checkout with the [local BNCI inputs and dependencies](ghost-recorded.md).

```sh
python -I tools/ghost/compare_gate.py
```

BNCI 013-2015 is a non-commercial **internal benchmark**. Each of six people
contributes ten held-out runs. Follow the [same split and markers](ghost-action-gate.md).
This offline comparison measures how well a score ranks errors for review.
It sends no commands and assumes no outcome for human confirmation.

## What is matched

Of 3,330 previews, 1,447 failed signal quality and 589 more had a detector
abstention. All conditions hold those 2,036 previews. A 5% total hold budget
would violate this rule. Instead, vary the additional budget from 5% to 40%
of the 1,294 eligible previews. Match the number held within each person.
The horizontal axis below includes mandatory holds. The vertical axis is
wrong unheld previews divided by **all 3,330 previews**. Lower is better.

This measures the value of ranking **after** a common screen. The random
baseline also benefits from the screen. It cannot measure the full value
of EEG over a system that never reads EEG. Unlike the fixed thresholds
in the gate replay, this analysis has only two bins, held and unheld.
It uses the complete batch to find the cutoffs. It is not a live policy.

## Machine confidence

Both confidence-only and combined curves are **unavailable** for this
internal benchmark. All 120 training and test runs contain EEG and
headers with event positions and codes. None contains the machine's
confidence before the observed action. Using correctness codes as
confidence would give the answer to the comparator. The scorer accepts
aligned probabilities of machine correctness when available. It ranks
by one minus that probability for confidence alone, and by the mean of
that error estimate and the EEG probability for the combined method.

## Internal benchmark results

The chart shows real EEG, shuffled EEG and random holds in that order.
The table gives percentages and 95% intervals. Counts in parentheses
are wrong unheld previews. The plotted points correspond to five budgets,
not equally spaced increments in the total hold rate.

```mermaid
xychart-beta
    title "Internal benchmark — wrong unheld previews"
    x-axis "Total held (%)" ["63.00", "64.95", "68.83", "72.70", "76.61"]
    y-axis "Wrong / all (%)" 0 --> 9
    line [6.58, 5.05, 2.85, 1.62, 1.17]
    line [7.87, 7.36, 6.49, 5.92, 5.05]
    line [7.90, 7.51, 6.73, 5.71, 4.98]
```

| Eligible budget | Total held | Real EEG | Shuffled EEG | Random |
|---:|---:|---:|---:|---:|
| 5% | 63.00% (2098) | 6.58 [3.01, 10.59] (219) | 7.87 [3.32, 12.91] (262) | 7.90 [3.38, 12.88] (263) |
| 10% | 64.95% (2163) | 5.05 [2.53, 7.94] (168) | 7.36 [3.07, 12.10] (245) | 7.51 [3.22, 12.25] (250) |
| 20% | 68.83% (2292) | 2.85 [1.67, 4.21] (95) | 6.49 [2.71, 10.65] (216) | 6.73 [2.92, 10.86] (224) |
| 30% | 72.70% (2421) | 1.62 [1.08, 2.22] (54) | 5.92 [2.56, 9.60] (197) | 5.71 [2.41, 9.26] (190) |
| 40% | 76.61% (2551) | 1.17 [0.78, 1.66] (39) | 5.05 [2.23, 8.19] (168) | 4.98 [2.14, 8.14] (166) |

### Gain from real EEG — internal benchmark

Positive values mean fewer wrong actions per 100 previews at the same
hold count. Gains are paired differences in percentage points.

| Eligible budget | Over shuffled EEG [95% interval] | Over random [95% interval] |
|---:|---:|---:|
| 5% | 1.29 [0.30, 2.37] | 1.32 [0.33, 2.41] |
| 10% | 2.31 [0.48, 4.33] | 2.46 [0.63, 4.49] |
| 20% | 3.63 [0.99, 6.49] | 3.87 [1.21, 6.80] |
| 30% | 4.29 [1.24, 7.83] | 4.08 [1.08, 7.49] |
| 40% | 3.87 [1.36, 6.81] | 3.81 [1.27, 6.84] |

We round each person's eligible quota down. We rank by descending error
probability, then use seeded random tie breaks. Shuffle the scores once
within each person and draw one independent random ordering. Hold longer
prefixes of each ordering at higher budgets. Seed 42 fixes the rankings
and a separate stream of 5,000 bootstrap samples. Resample six people
with replacement, keeping each person's previews together. Use the same
draws across curves and divide by the resampled preview count. Intervals
are the 2.5th and 97.5th percentiles. They describe variation across
people conditional on these control draws. With only six people, use
these as descriptive estimates.
