# Consumer EEG clamp replay · 2026-12-16

**Keep the ±5 clamp. Report changed samples separately from artifact
flags.** Across both recordings the robust scaler states agreed after
each second, the default output exactly equalled the unclamped output
clipped to ±5, and no upstream flag changed. This meets the
[decision rule](clamp-plan.md) (e6c0d62e). A downstream observer did
flag repeated extremes introduced by the clamp. Those flags alone
cannot establish a recording fault.

The [replay](clamp_replay.py) at 4a48c0c4 ran once on one masked CPU
thread using the command in the plan. Both original file hashes, checked
sample indices, channel counts, clocks, mains choices and prior contact
counts matched. The P4-31 GUI loader supplied microvolts. Each preset
started at sample zero with fresh state. The replay kept complete seconds
within the first 180 s and excluded the first 65 s from counts. No further
tail frames were discarded by [measure](clamp_effect.py).

| Recording | Hz | Channels | Notch Hz | Seconds kept / scored | Channel-seconds | Channel-samples |
|---|---:|---:|---:|---:|---:|---:|
| GUI sample | 250 | 8 | 60 | 89 / 24 | 192 | 48,000 |
| Mendeley | 125 | 16 | 50 | 180 / 115 | 1,840 | 230,000 |

## Paired counts

Off disables only the final clamp. On uses the default. The first four
measures per file count channel-seconds. The last two count individual
channel-samples. The separate output observer marks a nonflat channel
when its minimum or maximum occurs in at least 5% of that second's
samples. Only samples at a qualifying extreme count toward the fifth
measure. Limit contact means within 1e-9 of either −5 or +5.

| Recording | Measure | Both | Off only | On only | Neither |
|---|---|---:|---:|---:|---:|
| GUI sample | Input clipped | 0 | 0 | 0 | 192 |
| GUI sample | Input flat | 0 | 0 | 0 | 192 |
| GUI sample | Input line noisy | 0 | 0 | 0 | 192 |
| GUI sample | Output clipped | 0 | 0 | 32 | 160 |
| GUI sample | Output extreme samples | 0 | 0 | 1,706 | 46,294 |
| GUI sample | Limit contact samples | 0 | 0 | 1,844 | 46,156 |
| Mendeley | Input clipped | 6 | 0 | 0 | 1,834 |
| Mendeley | Input flat | 109 | 0 | 0 | 1,731 |
| Mendeley | Input line noisy | 6 | 0 | 0 | 1,834 |
| Mendeley | Output clipped | 0 | 0 | 104 | 1,736 |
| Mendeley | Output extreme samples | 0 | 0 | 5,270 | 224,730 |
| Mendeley | Limit contact samples | 0 | 0 | 5,513 | 224,487 |

| Recording | Changed samples | Share of channel-samples | Changed without any input flag in that channel-second | Changed outside output extreme mask |
|---|---:|---:|---:|---:|
| GUI sample | 1,844 | 3.84% | 1,844 | 138 |
| Mendeley | 5,513 | 2.40% | 5,511 | 243 |

The last two columns can overlap. Upstream flags describe the input
before scaling. The output observer misses changes when a limit occurs
too rarely to qualify. For exact counts use the paired sample difference.
These two file checks leave decoder effects and performance on other
recordings unknown.
