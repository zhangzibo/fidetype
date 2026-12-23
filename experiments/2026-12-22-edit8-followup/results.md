# Word-decoder sensitivity on T15

2026-12-23. Partial results under the [registered plan](plan.md) at `f81a525d` and the [scheduling amendment](amendment-1.md) at `e98d3e49`. Each family must pass its own historical reference check before comparison. A passing reference matches published aggregates. It does not establish identical inputs or decisions on every item.

The tables report edit 8 minus edit 12. Rates are fractions. Effects use the registered edit-12 reference half-width and unrounded numbers. Undefined ratios have no effect verdict. This is a sensitivity analysis on known data.

## Precision

At the 0.80 target the refitted guard committed 64 of 701 sentences with edit 8, of which five were wrong. That gives 59/64 correct, or 92.19%. Edit 12 committed none, so a precision difference is undefined. Both commitment rate and wrong commits per evaluation item increased beyond the reference half-width.

The base guard could commit on 694/701 items with edit 12 and 469/701 with edit 8. Eligibility differs from an actual commit. Neither setting produced a commit at the 0.90 or 0.95 target. The four targets passed both uniform and shuffled controls with zero commits. Five reference configuration IDs changed despite agreement on the required aggregates.

Independent review verified the aggregate checkpoints and recomputed the comparison. Three of 11 defined changes met the effect rule. Three more were undefined.

| Metric | Edit 12 | Edit 8 | Change | Reference half-width | Effect |
|---|---:|---:|---:|---:|---|
| `base/held_out_can_commit` | 0.990014 | 0.669044 | -0.320970 | 0.007811 | Yes |
| `base/held_out_top1_right` | 0.366619 | 0.348074 | -0.018545 | 0.035582 | No |
| `0.5/commit_rate` | 0.148359 | 0.141227 | -0.007133 | 0.026311 | No |
| `0.5/wrong_commit_rate` | 0.024251 | 0.021398 | -0.002853 | 0.011649 | No |
| `0.5/precision` | 0.836538 | 0.848485 | 0.011946 | 0.070814 | No |
| `0.8/commit_rate` | 0.000000 | 0.091298 | 0.091298 | 0.002725 | Yes |
| `0.8/wrong_commit_rate` | 0.000000 | 0.007133 | 0.007133 | 0.002725 | Yes |
| `0.8/precision` | undefined | 0.921875 | undefined | undefined | Undefined |
| `0.9/commit_rate` | 0.000000 | 0.000000 | 0.000000 | 0.002725 | No |
| `0.9/wrong_commit_rate` | 0.000000 | 0.000000 | 0.000000 | 0.002725 | No |
| `0.9/precision` | undefined | undefined | undefined | undefined | Undefined |
| `0.95/commit_rate` | 0.000000 | 0.000000 | 0.000000 | 0.002725 | No |
| `0.95/wrong_commit_rate` | 0.000000 | 0.000000 | 0.000000 | 0.002725 | No |
| `0.95/precision` | undefined | undefined | undefined | undefined | Undefined |

## Updates

The initial reference check stopped before edit 8. The current default uses noninferiority. The historical experiment used a sign test. Eight of 28 acceptance decisions differed. The [offline correction](amendments-2-updates.md) at `4c182294` specified the historical test before either corrected arm ran. The failed reference remains separate. No live default changed.

The corrected edit-12 reference matched. Eight configuration IDs differed. Independent review verified 11 checksums, all eight seed and feedback checkpoints and the comparison. Each row below covers 365 phase-C items. Both settings accepted 20 of 28 proposals, including the broken challenger in both feedback runs. All 112 null controls passed.

| Seed and simulation | Edit 12 commits | Wrong | Edit 8 commits | Wrong |
|---|---:|---:|---:|---:|
| 0 oracle | 28 | 3 | 31 | 4 |
| 0 feedback | 11 | 3 | 12 | 3 |
| 1 oracle | 29 | 3 | 28 | 3 |
| 1 feedback | 10 | 2 | 16 | 6 |

One of 16 changes met the effect rule. With seed 1 and simulated feedback, wrong commits per item rose from 0.548% to 1.644%. The difference of 1.096 percentage points exceeded the reference half-width of 0.913 points. This replay cannot establish safety for the current policy.

| Metric | Edit 12 | Edit 8 | Change | Reference half-width | Effect |
|---|---:|---:|---:|---:|---|
| `s0-oracle/commit_rate` | 0.076712 | 0.084932 | 0.008219 | 0.027515 | No |
| `s0-oracle/wrong_commit_rate` | 0.008219 | 0.010959 | 0.002740 | 0.010542 | No |
| `s0-oracle/precision` | 0.892857 | 0.870968 | -0.021889 | 0.117420 | No |
| `s0-oracle/acceptance_rate` | 0.428571 | 0.428571 | 0.000000 | 0.295661 | No |
| `s0-feedback-r0.3/commit_rate` | 0.030137 | 0.032877 | 0.002740 | 0.018121 | No |
| `s0-feedback-r0.3/wrong_commit_rate` | 0.008219 | 0.008219 | 0.000000 | 0.010542 | No |
| `s0-feedback-r0.3/precision` | 0.727273 | 0.750000 | 0.022727 | 0.234092 | No |
| `s0-feedback-r0.3/acceptance_rate` | 1.000000 | 1.000000 | 0.000000 | 0.177165 | No |
| `s1-oracle/commit_rate` | 0.079452 | 0.076712 | -0.002740 | 0.027945 | No |
| `s1-oracle/wrong_commit_rate` | 0.008219 | 0.008219 | 0.000000 | 0.010542 | No |
| `s1-oracle/precision` | 0.896552 | 0.892857 | -0.003695 | 0.114018 | No |
| `s1-oracle/acceptance_rate` | 0.428571 | 0.428571 | 0.000000 | 0.295661 | No |
| `s1-feedback-r0.3/commit_rate` | 0.027397 | 0.043836 | 0.016438 | 0.017371 | No |
| `s1-feedback-r0.3/wrong_commit_rate` | 0.005479 | 0.016438 | 0.010959 | 0.009126 | Yes |
| `s1-feedback-r0.3/precision` | 0.800000 | 0.625000 | -0.175000 | 0.226578 | No |
| `s1-feedback-r0.3/acceptance_rate` | 1.000000 | 1.000000 | 0.000000 | 0.177165 | No |
