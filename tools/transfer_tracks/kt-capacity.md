# KT-sEMG training capacity · 2 January 2027

**The 15 candidates contain 3,321 complete windows against a target of 150.**
This clears the [transfer duration requirement](README.md) on row counts alone.
The [whole-run draft](../causal_emg/kt-plan.md) remains blocked. Seven headers
repeat channel names. Dropping those runs would change the proposed split.

## What the audit established

The owner authorized a read-only check. This note uses independently verified
aggregates only. All 16 start files and 15 signal CSVs matched the sizes and
SHA-256 entries in the [repository manifest](../../src/fidetype/benchmark/hub/manifests/kt-semg-dataverse-v1.1.json)
for [KT-sEMG v1.1](../../wiki/entities/kt-semg-dataset.md), copyright 2021 Nokia,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No key logs or
protected, calibration or test signals were read.

Local starts were unique. The excluded start was more than 26 hours later
than any other local start. It still falls after all nominal ends when
allowing offsets from UTC−12 to UTC+14. The 15 nominal intervals did
not overlap on the local clock. Their UTC order and separation remain unverified.

| Runs in local order | Signal header | Rows | Complete windows | Tail samples | Time ties |
|---|---|---:|---:|---:|---:|
| Earlier 8 | Same 32 distinct labels | 9,080,384 | 1,131 | 32,384 | 3,763,165 |
| Next 7 | 16 labels each used twice | 17,551,360 | 2,190 | 31,360 | 10,421,104 |
| All 15 | | 26,631,744 | 3,321 | 63,744 | 14,184,269 |

Each header had `Time` plus 32 signal columns. Each data row had 32 tabs.
Printed times were finite and never decreased. Their physical resolution is
unspecified. Ties alone establish neither sample loss nor continuity.

## Reproduce the estimates

At the nominal 2,000 samples/s, 26,631,744 rows give 13,315.872 s (3.699 h).
Count nonoverlapping windows from row zero within each run. For each group,
subtract its summed tails from its rows and divide by 8,000. This gives
1,131 + 2,190 = 3,321 windows, or 13,284 s (3 h 41 min 24 s). The 63,744
tail samples account for 31.872 s. Never join tails across runs. Per-run
counts ranged from 19 to 481. The target takes 150 × 4 s = 10 min.

The causal draft uses **all rows** and resets at each run. Even 19 complete
windows give at least 7,597 frames, above its 401-frame minimum. With 64 samples
per frame, hop 20 and no padding, a run of N rows gives
`1 + floor((N − 64)/20) = floor((N − 44)/20)` frames.

For each group of k runs and S rows, sum the remainders of `(N − 44) mod 20`.
The sum lies in 0…19k and must equal `(S − 44k) mod 20` modulo 20, which is
12 in both groups. Subtract that sum from S − 44k and divide by 20.

| Group | Possible remainder sums (step 20) | Frame bounds |
|---|---:|---:|
| Earlier 8 | 12…152 | 453,994–454,001 |
| Next 7 | 12…132 | 877,546–877,552 |
| All 15 | 24…284 | **1,331,540–1,331,553** |

Both endpoints are attainable from these aggregates. Distribute each sum
among k remainders r in 0…19. Start each tail at `(r + 4) mod 20`. Both
reported tail totals are reachable by adding multiples of 20 while keeping
each tail below 8,000. This leaves all complete-window counts unchanged.

The [budget](../e1_c2/kt-budget.md) allows 2 × 384 × 2 = 1,536 bytes per
frame for the signal and noise fp16 pools together. The bounds imply
**about 1,950.5 MiB (1.905 GiB) combined**. This excludes other memory and
gives no measured peak or runtime.

## Eligibility

The [source reader](kt_source.md) rejects repeated labels. Even matching
headers cannot establish electrode order or scale. Admission still needs
independent channel mapping, continuous sampling from row zero, complete
key events, [clock alignment](kt_clock.md) and approved roles and exclusions.
The excluded run comes from historical training and has no fresh holdout
status. No later evaluation was approved. These counts supply no score,
training approval or [transfer checkpoint](../e1_c2/kt-source.md).
