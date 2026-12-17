# All-ten leave-one-subject-out decision · 2026-12-16

**P16-08 decision. Decline the full run at the present evidence level.** The [roadmap](../../wiki/questions/roadmap-standard.md#p16-08-a1-leave-one-subject-out-on-all-10-subjects) permits a numerical decision. At A1 throughput the proposed training volume corresponds to about 65 local GPU-process hours, equivalent to 45 successful two-person A1 workloads. It buys ten held-out reports but leaves no independent source users for certification of any one nine-user fit. The two existing within-user gates never committed. I would first establish a useful commit denominator and a source-only calibration strategy before spending that much on transfer. A descriptive ten-fold study is possible in principle. This decision makes no claim about available disk, permission, or the performance of an untested decoder.

This is a retrospective cost analysis using the [A1 plan](plan.md), [results](results.md) and public code. A1 remains a two-subject within-user study with outcome B. No new scores, protocol or ranking.

## What ten folds would measure

Hold out each of the ten people once. Train a fresh joint decoder on the other nine. Keep A1's fit, validation, ordering, certification and test concepts separate across people. For a zero-target-calibration result, freeze the decoder, epoch, temperature, confidence threshold and conformal cutoff without the held-out person's data. Target labels for threshold fitting would answer a personal calibration question. Never use the outer results to choose the rule for subsequent folds. Two people already contributed to the published A1 findings. Disclose that prior exposure even if each new fit omits its target.

The [runner](a1run.py) loops over separate within-user fits. Passing ten subject IDs would still train ten separate single-user models. The [encoder](a1model.py) uses a learned subject embedding and keeps its token. A held-out row learns nothing from that user's EEG. The default ten rows also use indices 0–9, while the runner passes subject IDs directly. A new plan would need a safe ID mapping and a trained strategy for unseen users, for example a common token used throughout training and evaluation.

| Quantity assuming the A1 recipe | One fold | Ten folds |
|---|---:|---:|
| Source-user contributions to training | 9 | 90 |
| Training trials per epoch, 1,154 concepts × 10 images × 4 trials per source | 415,440 | 4,154,400 |
| Trial presentations over 40 epochs | 16,617,600 | 166,176,000 |
| Optimizer steps if pooled in batches of 1,024 with the final batch retained | 16,240 | 162,400 |
| Validation units scored over 40 epochs if all nine contribute 2,000 each epoch | 720,000 | 7,200,000 |
| Source ordering / certification units if pooled | 9,000 / 18,000 | 90,000 / 180,000 |
| Real four-trial test units | 4,000 | 40,000 |
| N1 shuffled, N2 reversed, N3 spectrum-matched, each | 4,000 | 40,000 |

These are processing counts. The same source users recur in nine folds. The four test tracks total 160,000 unit decisions before other diagnostics. A future report needs each held-out person's V1 (80-trial top-1 ≥10%), coverage, commits, wrong commits and all three nulls separately. A1's 5% utility threshold would mean 200 real commits per person. The [future set rule](../../wiki/questions/beyond-words.md#set-informativeness-for-future-gates) compares real sets with each null.

## Which certification is available?

- **A1 tests precision among committed images.** At a fixed threshold, zero errors in 21 commits gives a one-sided binomial p-value of 0.9²¹ > 0.10. The first possible pass is 22 error-free commits at the registered 90% target and delta 0.10 ([precision test](../../src/fidetype/trust/precision_bound.py)). The 18,000 source certification units could supply enough commits. A1 did not require 22 users. Its [two original gates](results/summary.json) passed V1 at 17% and 24% but each committed on 0 of 4,000 real units. Those observations do not predict the joint model's confidence tail.
- **Transfer needs a separate argument.** Holding out concepts within nine known users leaves correlated images and repeated users. The gate sees known subject embeddings during calibration and an unseen user on test. Neither pooled precision testing nor the conformal quantile supplies an automatic new-user guarantee. Image resampling within the target cannot address between-user uncertainty.
- **Independent users for a fixed fitted system.** Nine training users plus one untouched test user leave zero additional users. Reserving some of the nine for calibration reduces the training pool. Inner leave-one-out scores would use different eight-user fits, with overlapping training sets. They can inform a transfer rule but do not provide nine independent evaluations of the final fitted system.
- **Scale check for a stronger claim only.** Suppose a separate study wanted to bound the fraction of users failing a prespecified criterion at 10% with 90% one-sided confidence. Even granting independent users and zero failures, the exact upper limit is `1 - 0.10^(1/n)`. It is 22.57% for nine users and 20.57% for ten. It first falls below 10% at 22 users. The ten overlapping outer fits do not meet that fixed-system sampling assumption. This illustration adds no acceptance condition to P16-08.

## Resource assumptions

**Time.** The [measured RX 7800 XT process intervals](results.md#compute) total 2,629 + 2,583 + 14 = 5,226 seconds for the two successful subject paths. Exclude idle waits and the initial failed launch (the historical total including that launch was about 1.56 GPU-hours). The full proposal has 45 times A1's training presentations. Charging all successful time at that ratio gives 65.325 hours. The intervals include validation, scoring and gate work. A simple sensitivity model charges a fraction `f` by source volume and the rest by model count, giving `(5226 / 3600) × (45 f + 5 (1 − f))` hours. At 80% volume-dependent time this is 53.71 hours. At twice the throughput throughout, the 65.325-hour scenario becomes 32.66 hours. These are scenarios, not measured limits. A1's six-hour stop applied to that study alone.

**Storage in decimal GB.** The [pinned manifest](download.py) lists 8,336,163,007 training bytes and 2,016,003,002 test bytes for each of the first two people. Extrapolating equal sizes gives 103.52 GB for ten raw EEG pairs, consistent with the plan's approximate 104 GB. Eight additional pairs would be 82.82 GB if the original two remain available. The manifest verifies only the first two. The 23.6 GB original download also included shared features and reference files.

The [float32 conversion](a1data.py) would add `10 × (16,540 × 4 + 200 × 80) × 63 × 250 × 4` bytes, or 51.76 GB. Keeping both representations once per person gives 155.28 GB of EEG payload before headers, shared features, checkpoints, intermediate scores and temporary space. Folds can reuse those arrays. Materializing nine fit slices together would use another 26.17 GB of host memory for those tensors alone. Streaming can reduce residency. None of these figures measures free space.

**Revisit** if source-only validation supports a non-silent gate and a pilot fold shows acceptable cost, or if ten descriptive reports alone justify that investment. Before a new registration, verify all ten input manifests and decide whether the aim requires an independent user sample. A cheaper trial budget or reserving users for calibration changes the modeled workload. Neither would be a measured all-ten result.

[CPU arithmetic checks](test_2026_12_16_all_ten_loso.py) use generated fold assignments, committed metadata and the public aggregate only.
