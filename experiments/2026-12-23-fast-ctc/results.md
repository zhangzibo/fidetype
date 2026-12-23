# Shared prefixes cut decision time in half on the typing replay

2026-12-23. The [comparison](plan.md) registered at `c9d84df6` verified a speedup and missed the 50 ms deadline. It compared two fresh runs of the streaming guard on 1,221 recorded windows from eight users. The decision time at the 95th percentile fell from 161.49 to 79.39 ms. All decisions agreed. The scorer runs in the experiment only.

The [follow-up](../2026-12-23-ctc-range/results.md) tested a different scorer and secondary beam finalization together in a separate run.

## Timing

| Metric at p95 | Reference, ms | Shared prefixes, ms | Change, ms |
|---|---:|---:|---:|
| Exact CTC rescoring | 121.7950 | 40.5944 | −81.2006 |
| Decision D | 161.4925 | 79.3944 | −82.0981 |
| Nonfinal chunk | 3.8397 | 3.9688 | +0.1291 |

Decision time exceeded 50 ms by 111.4925 and 29.3944 ms respectively. Chunk times stayed below 40 ms by 36.1603 and 36.0312 ms. The new scorer reuses common prefixes without removing candidates. End-of-window rescoring and the secondary beam still account for much of the remaining work. Component percentiles do not add.

## Agreement

Both arms evaluated the same inputs. All 74,337 paired scores in 1,085 active evaluation windows agreed within the registered absolute tolerance of 1e-8. Maximum error was 6.751e-14 or less. There were 1,070 additional paired warm-up scores in 15 active windows. The two control sets never reached rescoring. All discrete decisions matched, with zero archived decision mismatches, including the probability check.

Both arms passed calibration checks and reproduced 285 commits, 52 wrong (4.26% of all evaluation items), zero commits on 1,221 shuffled and 1,221 zero inputs each, and 6.8031 certified safe words per minute (user bootstrap interval 4.4860 to 9.6300). This reproduces a prior result on known data. It gives no new evidence of generalization.

## Conditions and scope

One CPU thread per arm on a Ryzen 7 9800X3D. Both initial attempts passed timing isolation. Other load on the pinned cores was 4.59% and 4.60%. Sibling load was 5.27% and 5.51%. Wall times were 945.048 and 968.569 seconds. Both arms also ran the alternate scorer after the timed span to check every score. Independent review reproduced the component summaries and verified receipts, aggregate agreement and quality.

The reference ran before the candidate. This fixed-order comparison used saved log probabilities, with front-end work as a cost estimate. It does not measure live acquisition or an installed keyboard. Research only, emg2qwerty CC BY-NC-SA 4.0.

## Component costs

Times in ms. D runs from the final front-end work through decision return. Inactive substeps count as zero. Only nonfinal pushes contribute chunk times.

| Arm | Component | Count | Active | Median | p95 | Maximum |
|---|---|---:|---:|---:|---:|---:|
| stream | D | 1221 | 1221 | 67.0173 | 161.4925 | 780.1529 |
| stream | last push | 1221 | 1221 | 2.8451 | 3.5633 | 5.2165 |
| stream | callback inclusive | 1221 | 1221 | 62.5715 | 154.8614 | 768.7421 |
| stream | callback beam | 1221 | 1085 | 15.9489 | 32.6215 | 102.9731 |
| stream | callback beam plus ctc | 1221 | 1085 | 59.8228 | 151.5738 | 765.6413 |
| stream | last second push | 1221 | 1221 | 0.0188 | 0.0249 | 0.2068 |
| stream | earlier beam | 1221 | 1221 | 12.3066 | 20.7296 | 48.6959 |
| stream | end beam | 1221 | 1221 | 15.9689 | 32.6445 | 102.9921 |
| stream | ctc | 1221 | 1085 | 42.5707 | 121.7950 | 662.6682 |
| stream | beam plus ctc | 1221 | 1221 | 59.8331 | 151.5891 | 765.6603 |
| stream | chunk | 212805 | 212805 | 3.1762 | 3.8397 | 9.5715 |
| fast | D | 1221 | 1221 | 24.5512 | 79.3944 | 309.2808 |
| fast | last push | 1221 | 1221 | 3.0713 | 3.7840 | 4.9084 |
| fast | callback inclusive | 1221 | 1221 | 19.7034 | 73.9793 | 297.7202 |
| fast | callback beam | 1221 | 1085 | 15.8871 | 32.9218 | 103.4663 |
| fast | callback beam plus ctc | 1221 | 1085 | 16.8508 | 71.1790 | 295.3526 |
| fast | last second push | 1221 | 1221 | 0.0186 | 0.0250 | 0.2232 |
| fast | earlier beam | 1221 | 1221 | 12.3062 | 20.8010 | 48.5714 |
| fast | end beam | 1221 | 1221 | 15.8994 | 32.9418 | 103.4849 |
| fast | ctc | 1221 | 1085 | 0.8756 | 40.5944 | 191.8863 |
| fast | beam plus ctc | 1221 | 1221 | 16.8664 | 71.1935 | 295.3712 |
| fast | chunk | 212805 | 212805 | 3.3343 | 3.9688 | 9.3411 |
