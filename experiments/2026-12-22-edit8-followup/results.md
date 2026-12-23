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
