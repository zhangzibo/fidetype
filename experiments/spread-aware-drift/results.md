# Fixed-split drift detection on generated scores

**The 90/10 split passed all nine registered gates across 2,800 replicates.** When the standard deviation doubled, it detected the change in 196/200 runs. Its other four first alarms came before the change and earned no primary detection credit. At a mean shift of −0.25 SD, it detected 126/200 changes, compared with 125/200 for the mean baseline and 92/200 for the equal-weight comparator. The result qualifies the fixed split for a separate decision about the default. The shipped default is still `spread=False`. [Registered protocol](plan.md)

## False alarms

Each cell used 1,000 independent null episodes of 2,000 live scores. Counts are episodes with any alarm. The last two columns count discordant episodes for the fixed split and mean baseline on the same draws.

| Total level | Mean baseline | Equal weight | Fixed split | Registered maximum for fixed split | Split only | Mean only |
|---|---:|---:|---:|---:|---:|---:|
| 0.01 | 12 | 11 | 10 | 19 | 0 | 2 |
| 0.05 | 35 | 29 | 36 | 70 | 3 | 2 |

## First alarms on changed streams

Each cell used 200 paired replicates. Entries give **early / post-change / absent** counts. Early covers items 1–500, and post-change covers 501–5,500. The primary convention credits only post-change alarms. The historical convention also credits early alarms.

| Change | Mean baseline | Equal weight | Fixed split | Primary split-only / mean-only | Historical split-only / mean-only |
|---|---:|---:|---:|---:|---:|
| SD 1 → 2 | 4 / 0 / 196 | 4 / 196 / 0 | 4 / 196 / 0 | 196 / 0 | 196 / 0 |
| Mean −0.25 SD | 1 / 125 / 74 | 2 / 92 / 106 | 0 / 126 / 74 | 1 / 0 | 0 / 0 |
| Mean −0.5 SD | 1 / 199 / 0 | 1 / 199 / 0 | 1 / 199 / 0 | 0 / 0 | 0 / 0 |
| Mean −1.0 SD | 1 / 199 / 0 | 6 / 194 / 0 | 1 / 199 / 0 | 0 / 0 | 0 / 0 |

The widening gate required at least 190 post-change detections. At −0.25 SD the allowed loss was 20 detections. The fixed split gained one by the primary convention and tied the mean baseline at 126/200 by the historical convention. Both detectors missed 74 of these 200 episodes entirely.

## Delay

Each median includes all 200 replicates. An absent alarm has infinite delay. An early alarm has infinite delay under the primary convention and zero delay under the historical convention. Item 501 has delay one. Ratios below compare fixed-split to mean-baseline median delay. They are rounded for display. The gates used unrounded medians.

| Change | Convention | Mean baseline (items) | Equal weight (items) | Fixed split (items) | Split / mean |
|---|---|---:|---:|---:|---:|
| SD 1 → 2 | Primary | ∞ | 75.5 | 95 | undefined |
| SD 1 → 2 | Historical | ∞ | 75 | 93 | undefined |
| Mean −0.25 SD | Primary | 549.5 | ∞ | 600 | 1.092 |
| Mean −0.25 SD | Historical | 532 | ∞ | 600 | 1.128 |
| Mean −0.5 SD | Primary | 110 | 124 | 115.5 | 1.050 |
| Mean −0.5 SD | Historical | 110 | 123.5 | 115 | 1.045 |
| Mean −1.0 SD | Primary | 46 | 51 | 46.5 | 1.011 |
| Mean −1.0 SD | Historical | 46 | 50 | 46 | 1.000 |

The delay gate applied at −0.5 and −1.0 SD. All four ratios were within the 1.25 limit. The equal-weight comparator detected widening sooner than the split by median delay, but missed more −0.25 SD changes.

## Reproduction and scope

The registered run used plan `985037a`, runner `64455a6`, the pinned `ConformalDriftTest` blob `a1a1b56e9dad4d076a86996ccb929410390953f8`, and NumPy 2.5.4 on one masked CPU thread on 2026-12-08. The normal entry was `python -I experiments/spread-aware-drift/compare.py --registered`. Each replicate used `PCG64(SeedSequence([20261208, cell, replicate]))`, with a fresh 200-score reference and identical live draws and tie-break seed across detectors. The report covers all six registered cells. The null results check the implementation on finite generated episodes. The theoretical false-alarm bound assumes exchangeability of the reference and live scores. Participant and field performance remain unmeasured in this study. [Comparison runner](compare.py)
