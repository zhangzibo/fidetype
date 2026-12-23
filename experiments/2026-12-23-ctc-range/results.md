# Streaming decisions met the 50 ms target in offline replay

2026-12-23. Aggregate results for the [registered comparison](plan.md) at `bb4d2628`. One CPU thread on the reference Windows PC. This offline replay uses saved log probabilities and front-end cost estimates. It does not measure a live keyboard. Research use only, emg2qwerty CC BY-NC-SA 4.0.

After the run the owner authorized publication of aggregate summaries for this comparison and the [earlier scorer](../2026-12-23-fast-ctc/results.md). This changes disclosure only. The measurements, criteria and private files remain unchanged.

## Decision

The decision time at the 95th percentile fell from 160.21 ms to 12.56 ms. Both timing targets passed in the candidate. This was a drop of 92.16% relative to the fresh reference. The new scorer shares prefix and suffix work. The secondary beam skips unused confidence calculations. Both changes were measured together. The individual contributions cannot be separated.

| Measure | Reference p95 (ms) | Candidate p95 (ms) | Change (ms) | Budget (ms) | Reference minus budget (ms) | Candidate minus budget (ms) |
|---|---:|---:|---:|---:|---:|---:|
| D | 160.2072 | 12.5605 | -147.6467 | 50 | +110.2072 | -37.4395 |
| chunk | 3.8449 | 3.9284 | +0.0835 | 40 | -36.1551 | -36.0716 |
| ctc | 120.1604 | 1.5642 | -118.5962 | None | N/A | N/A |

## Agreement

The discrete decisions matched across arms. The calibration controls passed. Both arms reproduced the frozen decisions with zero mismatches. Both made 285 commits including 52 errors among 1,221 real windows. Neither committed on time-shuffled or zero inputs. The certified safe words per minute estimate in each was 6.8031 with a user bootstrap interval of 4.4860 to 9.6300. This checks reproduction on known data.

| Kind | Windows | Sets | Scores | Impossible | Violations | Max absolute error | Beam pairs | Beam mismatches |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| warm | 20 | 15 | 1070 | 0 | 0 | 4.2632564e-14 | 960 | 0 |
| real | 1221 | 1085 | 74337 | 0 | 0 | 4.2632564e-14 | 69440 | 0 |
| shuffled | 1221 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| zeros | 1221 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Independent review recomputed the timing summaries, beam comparisons, agreement and quality checks from the local evidence. The reviewer checked the build receipt but lacked read access to the installed binary. The orchestrator separately rehashed the installed DLL and matched the independent CPU build.

## Costs

The reference ran before the candidate. Both initial attempts passed isolation. Reciprocal checks ran outside each timing span and may affect later cache state. Each total comes from measured windows. Skipped work counts as zero. Warm-up and controls are excluded. D covers the final front-end work through decision return. Earlier pushes form the chunk sample.

| Arm | Component | Count | Active | Median (ms) | p95 (ms) | Maximum (ms) |
|---|---|---:|---:|---:|---:|---:|
| stream | D | 1221 | 1221 | 66.3374 | 160.2072 | 775.8942 |
| stream | last push | 1221 | 1221 | 3.0450 | 3.5961 | 5.6443 |
| stream | callback inclusive | 1221 | 1221 | 62.3235 | 155.5335 | 764.1583 |
| stream | callback beam | 1221 | 1085 | 15.8821 | 32.5527 | 102.4368 |
| stream | callback beam plus ctc | 1221 | 1085 | 59.4601 | 151.8693 | 761.7741 |
| stream | last second push | 1221 | 1221 | 0.0187 | 0.0250 | 0.2067 |
| stream | earlier beam | 1221 | 1221 | 12.2158 | 20.6493 | 49.4834 |
| stream | end beam | 1221 | 1221 | 15.9010 | 32.5631 | 102.4558 |
| stream | ctc | 1221 | 1085 | 42.4713 | 120.1604 | 659.3373 |
| stream | beam plus ctc | 1221 | 1221 | 59.4708 | 151.8840 | 761.7931 |
| stream | chunk | 212805 | 212805 | 3.2818 | 3.8449 | 9.5880 |
| fast | D | 1221 | 1221 | 8.9763 | 12.5605 | 24.2255 |
| fast | last push | 1221 | 1221 | 3.0699 | 3.7418 | 5.2920 |
| fast | callback inclusive | 1221 | 1221 | 4.3735 | 6.3900 | 20.7201 |
| fast | callback beam | 1221 | 1085 | 0.8550 | 1.3611 | 16.9665 |
| fast | callback beam plus ctc | 1221 | 1085 | 1.5954 | 2.9719 | 17.6002 |
| fast | last second push | 1221 | 1221 | 0.0186 | 0.0249 | 0.2216 |
| fast | earlier beam | 1221 | 1221 | 12.2980 | 20.6905 | 48.6953 |
| fast | end beam | 1221 | 1221 | 0.8720 | 1.3801 | 16.9769 |
| fast | ctc | 1221 | 1085 | 0.7198 | 1.5642 | 5.6714 |
| fast | beam plus ctc | 1221 | 1221 | 1.6100 | 2.9985 | 17.6106 |
| fast | chunk | 212805 | 212805 | 3.3413 | 3.9284 | 9.0802 |

## Isolation

- stream used AMD Ryzen 7 9800X3D 8-Core Processor. Other pinned load was 4.37%, sibling load 5.19%, machine load 23.13% and wall time 951.389 s.
- fast used AMD Ryzen 7 9800X3D 8-Core Processor. Other pinned load was 4.57%, sibling load 5.02%, machine load 22.98% and wall time 959.295 s.
