# P4-40 · Deliberate mains interference on continuous EEG

**Keep the 0.5 residual threshold for the research EEG preset.** At
0.25 the paired miss rate fell by 20.95 percentage points in the registered
large-residual comparison. The lower threshold also added 4,494 warnings
in unexposed channel-seconds. This failed the requirement of no extra
warnings after an addition ended.

## Decision checks

The [plan](plan.md) defines a miss as no warning during a scheduled
addition. A paired miss counts only pairs where the untouched channel
was unflagged. The high and low strata use the RMS of the added signal
after filtering, measured independently of the flag.

| Check | 0.5 | 0.25 |
|---|---:|---:|
| Paired misses after onset with added RMS ≥10 µV | 3,311/12,480 (26.53%) | 697/12,480 (5.58%) |
| Flags on untouched EEG, all scored times | 0/29,536 (0.00%) | 0/29,536 (0.00%) |
| Flags on untouched EEG, matched exposure times | 0/14,976 (0.00%) | 0/14,976 (0.00%) |
| Flags in mixed copies during unexposed seconds | 323/87,360 (0.37%) | 4,817/87,360 (5.51%) |
| Flags during additions with added RMS ≤1 µV | 0/51,792 (0.00%) | 0/51,792 (0.00%) |

Both extreme strata had support after onset. The low stratum contributed
49,920 later channel-seconds. **Only the varying 500 µV condition**
contributed to the high stratum after onset. The improvement cleared
the ten-point minimum in that condition. All extra unexposed warnings
occurred in the first second after offset. Filter transients can persist
there. The decision rule counted them even if they reflected real
residual energy.

## Misses during digital additions

Each cell gives misses / exposed channel-seconds and the rate. The
untouched arm had no flags at either threshold, so all paired denominators,
miss counts and rates equal the unconditional ones. In every row the
four paired counts are therefore misses in neither-flagged pairs, zero
untouched-only, denominator minus misses in mixed-only, and zero both.
The [complete paired table](results/paired.csv) gives these counts and
both rates for each window crossed with each RMS stratum. Low means
≤1 µV, middle means >1 and <10 µV, and high means ≥10 µV.
NA indicates an empty denominator. The all rows include the strata.

| Cut | Shape and peak µV | All exposed | First second | Later seconds |
|---|---|---:|---:|---:|
| 0.5 | steady 20 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.5 | steady 100 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.5 | steady 500 | 14,696/14,976 (98.13%) | 2,216/2,496 (88.78%) | 12,480/12,480 (100.00%) |
| 0.5 | varying 20 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.5 | varying 100 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.5 | varying 500 | 5,693/14,976 (38.01%) | 2,382/2,496 (95.43%) | 3,311/12,480 (26.53%) |
| 0.25 | steady 20 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.25 | steady 100 | 14,885/14,976 (99.39%) | 2,405/2,496 (96.35%) | 12,480/12,480 (100.00%) |
| 0.25 | steady 500 | 12,557/14,976 (83.85%) | 77/2,496 (3.08%) | 12,480/12,480 (100.00%) |
| 0.25 | varying 20 | 14,976/14,976 (100.00%) | 2,496/2,496 (100.00%) | 12,480/12,480 (100.00%) |
| 0.25 | varying 100 | 14,745/14,976 (98.46%) | 2,401/2,496 (96.19%) | 12,344/12,480 (98.91%) |
| 0.25 | varying 500 | 774/14,976 (5.17%) | 77/2,496 (3.08%) | 697/12,480 (5.58%) |

Across the six equally scheduled conditions, the all-exposure and paired
miss rates were 80,293/89,856 (89.36%) at 0.5 and 72,913/89,856 (81.14%) at 0.25.
The schedule includes additions that the notch largely removed. For
example, all later steady-tone blocks fell in the low stratum. Missing
an input addition does not establish that a damaging residual escaped.

## False flags relative to the digital schedule

The untouched rates above count the original recording once per cut.
Each mixed copy below has six first seconds after offset and 29 other
unexposed seconds per channel. These counts use the scheduled absence
of the addition as the negative label. The original signal may already
contain interference.

| Cut | Shape and peak µV | First second after offset | Other unexposed seconds |
|---|---|---:|---:|
| 0.5 | steady 20 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.5 | steady 100 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.5 | steady 500 | 260/2,496 (10.42%) | 0/12,064 (0.00%) |
| 0.5 | varying 20 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.5 | varying 100 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.5 | varying 500 | 63/2,496 (2.52%) | 0/12,064 (0.00%) |
| 0.25 | steady 20 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.25 | steady 100 | 94/2,496 (3.77%) | 0/12,064 (0.00%) |
| 0.25 | steady 500 | 2,361/2,496 (94.59%) | 0/12,064 (0.00%) |
| 0.25 | varying 20 | 0/2,496 (0.00%) | 0/12,064 (0.00%) |
| 0.25 | varying 100 | 38/2,496 (1.52%) | 0/12,064 (0.00%) |
| 0.25 | varying 500 | 2,324/2,496 (93.11%) | 0/12,064 (0.00%) |

## Reproduction and limits

One isolated CPU run of [run.py](run.py) at `034a052e` exited successfully.
The pinned readers, file hashes, 256 Hz clock, physical units, report
alignment, flag comparisons and independent linear filter checks passed.
The 13 continuous [bigP3BCI Study A](https://doi.org/10.13026/0byy-ry86)
recordings each supplied 32 channels and 71 complete scored seconds
after 65 seconds of warm-up. Each mixed copy had six six-second bursts.
The carrier and notch stayed at 60 Hz. Only the digital addition varied.

These are pooled descriptive counts. The conditions reuse the same
EEG and adjacent seconds share filter history. The experiment cannot
establish sensitivity or specificity for physical device faults,
decoder effects or performance on other presets. No library settings
changed.
