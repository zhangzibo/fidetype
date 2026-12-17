# Seven-sequence P300 marker delays · 2026-12-16

All six delays passed on the observed calibration cohort. The range was
**10–22 commits per 468 null inputs (2.14–4.70%)**. The original one-flash
delay was closest to the inclusive limit of 23. One more commit would
still pass. Two more would fail.

**The seven-sequence guard is not robust to participant resampling** under
the [registered rule](plan.md). The 95% interval for the maximum across
delays was **13–36 commits (2.78–7.69%)**. The one- and four-flash
intervals also extended above 23. This uncertainty concerns the mix of
participants. No measured delay failed the gate.

## Paired calibration results

Each delay starts from the same held-out flash ratios. Within each trial
the first d ratios stay in place. Each later flash takes the ratio from
d flashes earlier, including across sequence boundaries. All commits count.
Headroom is 23 minus the count. Change is relative to one flash.

| Delay (flashes) | Commits / 468 | Rate | Headroom | Pass | Count 95% interval | Rate 95% interval | Change (95% interval) |
|---:|---:|---:|---:|---|---:|---:|---:|
| 1 | 22 | 4.70% | +1 | Yes | 9–36 | 1.92–7.69% | 0 (0–0) |
| 2 | 14 | 2.99% | +9 | Yes | 6–23 | 1.28–4.91% | −8 (−18 to +2) |
| 3 | 10 | 2.14% | +13 | Yes | 4–17 | 0.85–3.63% | −12 (−25 to −1) |
| 4 | 19 | 4.06% | +4 | Yes | 10–30 | 2.14–6.41% | −3 (−16 to +10) |
| 5 | 12 | 2.56% | +11 | Yes | 7–18 | 1.50–3.85% | −10 (−23 to +2) |
| 6 | 14 | 2.99% | +9 | Yes | 7–22 | 1.50–4.70% | −8 (−19 to +3) |

We drew 13 people with replacement 10,000 times at seed 0. Each selection
retained all 36 trials across all delays. We computed paired differences
and the maximum within each draw, then took linear 2.5th and 97.5th
percentiles. The per-delay intervals are pointwise. With just 13 people
and a shared fixed guard, these intervals exclude uncertainty from
refitting and cannot establish population safety.

## Reproduction and scope

The [plan](plan.md) at `e6c0d62e` preceded the [runner](run.py) and
[generated checks](test_lags.py) at `2b6a5177`. Nine generated checks
passed. The masked single-thread CPU run exited successfully. It verified
the pinned sources, manifest and checksums for the 65 Study A row-column
Train files from [bigP3BCI 1.0.0](https://physionet.org/content/bigp3bci/1.0.0/)
(CC BY 4.0, [attribution](../../docs/p300-speller.md)). No test runs were read.

Before longer delays, the original and reconstructed one-flash hypotheses
and commit flags matched in order. The first shuffle returned the guard
at threshold 0.84. All ten shuffles passed (median 15, range 10–19).
No attention gave 2/468. Unshifted calibration gave 260/468. Each automatic
uniform control gave 0/300. The original comparison's supplied control
agreed with the frozen guard for every delay. A separate recount from
private flags reproduced the counts and intervals in the
[aggregate](aggregate.json) using participant multiplicities.
This diagnostic changes neither the production rule nor the historical
test results.
