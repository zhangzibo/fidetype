# Streaming saved 21 ms at the deadline and missed the 50 ms target

2026-12-22. Research only. The emg2qwerty data carry CC BY-NC-SA 4.0.

The [registered comparison](plan.md) failed its timing target. Moving the second beam into earlier chunks reduced the 95th percentile of final decision time from 197.420 ms to 176.564 ms. Both arms met the 40 ms chunk target. In the streaming arm, exact CTC rescoring alone took 135.208 ms at the 95th percentile. It needs separate investigation before a live test.

## What we measured

This CPU replay used all 1,221 saved evaluation windows from eight users. Feature and network work served as cost estimates. Decisions used saved log probabilities. The comparison checks reproduction on a known test set. It cannot establish performance on new people or live recordings.

The end arm built competitors at the end of each window. The stream arm built them during incoming chunks. Both used the same frozen gate and exact rescoring. The final span D covers the last feature work through decision return. The chunk rows cover earlier pushes. Times are in milliseconds. Skipped work counts as zero. Each combined row uses measured spans or per-window sums before computing percentiles. Rows overlap.

| Arm | Operation | Count | Active | Median | p95 | Maximum |
|---|---|---:|---:|---:|---:|---:|
| end | D | 1221 | 1221 | 81.924 | 197.420 | 911.630 |
| end | last push | 1221 | 1221 | 3.081 | 4.343 | 5.189 |
| end | callback inclusive | 1221 | 1221 | 76.796 | 191.588 | 900.230 |
| end | callback beam | 1221 | 1085 | 26.257 | 53.639 | 134.151 |
| end | callback beam plus ctc | 1221 | 1085 | 73.668 | 188.658 | 897.823 |
| end | last second push | 1221 | 0 | 0.000 | 0.000 | 0.000 |
| end | earlier beam | 1221 | 0 | 0.000 | 0.000 | 0.000 |
| end | end beam | 1221 | 1085 | 26.257 | 53.639 | 134.151 |
| end | ctc | 1221 | 1085 | 45.518 | 136.098 | 763.672 |
| end | beam plus ctc | 1221 | 1085 | 73.668 | 188.658 | 897.823 |
| end | chunk | 212805 | 212805 | 3.303 | 4.666 | 12.390 |
| stream | D | 1221 | 1221 | 73.055 | 176.564 | 867.682 |
| stream | last push | 1221 | 1221 | 3.149 | 4.460 | 5.621 |
| stream | callback inclusive | 1221 | 1221 | 68.190 | 169.995 | 854.843 |
| stream | callback beam | 1221 | 1085 | 17.082 | 36.460 | 119.905 |
| stream | callback beam plus ctc | 1221 | 1085 | 64.909 | 166.140 | 852.140 |
| stream | last second push | 1221 | 1221 | 0.020 | 0.035 | 0.207 |
| stream | earlier beam | 1221 | 1221 | 13.776 | 23.569 | 54.639 |
| stream | end beam | 1221 | 1221 | 17.112 | 36.484 | 119.927 |
| stream | ctc | 1221 | 1085 | 45.998 | 135.208 | 732.235 |
| stream | beam plus ctc | 1221 | 1221 | 64.931 | 166.157 | 852.162 |
| stream | chunk | 212805 | 212805 | 3.447 | 4.844 | 9.325 |

## Agreement and controls

Both arms reproduced all checked decisions with zero mismatches. Each made 285 commits, including 52 errors (4.26% of all prompts). Each made zero commits on time-shuffled and zero-input controls. Both passed the frozen calibration checks. Both reproduced the certified 6.80 safe words per minute, with the original user bootstrap interval of 4.49 to 9.63. Reproducing the archived value does not establish statistical equivalence on future inputs.

## Isolation

The [supervisor](operator.md) ran the two arms separately on a Ryzen 7 9800X3D under timing isolation with one thread, four pinned physical cores and 20 warm-up windows. Both attempts were clean. No repeat was needed.

| Arm | Other load on timing cores | Sibling load | Wall time in seconds |
|---|---:|---:|---:|
| End | 4.72% | 10.80% | 988.329 |
| Stream | 4.53% | 10.66% | 1031.904 |

The plan was frozen at `dfcf4189`. The timing runner was committed at `174c2904` and the supervisor at `ad62bd5e`. Only aggregate results appear here.
