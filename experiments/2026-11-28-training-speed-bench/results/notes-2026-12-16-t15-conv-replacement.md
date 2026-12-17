# Keep the T15 GRU for now (2026-12-16)

P15-79, gap 286. **Use the numerical alternative for the current replacement
decision.** Keep M4-13 and decline a full equal-exposure comparison of the
existing F3 recipe now. Even perfect packing requires about 509,000 updates
and less than 0.2872 s per update to save native training time. The published
speech source run covers at most 1.97% of that input budget and reports no
speech accuracy. No measured saving at comparable quality supports a switch.
This is a cost screen. It establishes neither a speed ranking nor a PER
difference. A model that learns with fewer examples could reverse the decision.

## What actually ran

- [M4-13](../../2026-11-15-m4-13-long-train/results.md) trained a dedicated
  causal L0 decoder. Its [configuration](../../2026-11-15-m4-13-long-train/config.json)
  uses 512 inputs, day layers, causal smoothing, 14-bin patches at stride 4,
  five recurrent layers of width 768 and 41 outputs. The bucket sampler has
  limits of 64 trials and 86,400 padded native bins. The 115,000-step seed-0
  run took 40.56 training hours, about 42 h 35 min elapsed including a pause.
  [Greedy selection PER](../../2026-11-15-m4-13-long-train/results/val_select_curve.jsonl)
  on 722 trials fell from 12.52% halfway through to 12.04% at the final,
  best checkpoint. [Evaluation](../../2026-11-15-m4-13-long-train/results/eval.json)
  on the other 701 eligible validation trials gave 2,392 edits in 19,765
  phonemes (12.10%). This historical split has already been inspected.
- [F3 arm I](../../2026-11-25-f3-small-data-falcon/results/summary.json)
  actually trained phoneme CTC on T15 train, 8,065 trials in 45 sessions,
  10,000 updates, zero skips. The [runner](../../2026-11-25-f3-small-data-falcon/f3s.py)
  uses session adapters, a 512-channel projection, eight width-512
  [causal blocks](../../2026-11-16-p11-01-emg-decoder/emgdec.py) and a
  41-way head with initial blank bias 7.9. Kernel 5 with dilations
  1, 2, 4, 8 twice gives 1 + 4 × 30 = 121 held frames of context
  (61 native bins), versus recurrent state. Each 20 ms bin is repeated
  twice. Full-grid CTC therefore scores roughly eight times as many time
  positions as stride-4 M4-13 for a long trial. That ratio counts positions
  only. The optimizer, augmentation and learning schedule also differ.
- The [main launch](../../2026-11-25-f3-small-data-falcon/results.md)
  at Nov 27 22:47:59 to the source completion stamp Nov 28 00:17:48
  spans 5,389 s. Dividing gives 0.5389 s/update **including other work**
  if all steps ran within that interval. The stamp follows checkpoint
  saving. Neither this interval nor the whole 14.052 h multi-arm job
  isolates steady T15 throughput. Zero skips gives no PER. The reported
  0.831 at budget 12 is FALCON handwriting test CER after trunk transfer
  and a new head. The [earlier 30,000-step source record](../../2026-11-23-f3-full-data-controls/results/summary.json)
  also lacks T15 PER. These separate fits cannot be added together.

## Match useful input before pricing updates

The [preparation code](../../2026-11-13-m4-01-02-lookahead/prep.py)
counts only known, nonempty phonemizations in training duration. The
[aggregate](../../2026-11-13-m4-01-02-lookahead/results/prep.json) gives
141,105.28 s / 0.020 = 7,055,264 native bins per complete eligible pass.
The [M4-13 plan](../../2026-11-15-m4-13-long-train/plan.md) estimates
133 batches/pass, so use round(115,000 / 133) = 865 passes, 6,976,225
trial presentations and 6,102,803,360 native bins before augmentation.
This is a planning target. [Training](../../2026-11-15-m4-13-long-train/train.py)
also filters for patch/label feasibility, shuffles buckets and randomly
cuts starts. Exact retained lengths and realized exposure are unavailable
in these summaries. Multiplying 115,000 by 64 would assume every batch full.

The [F3 configuration](../../2026-11-25-f3-small-data-falcon/config.json)
caps [packing](../../2026-11-19-p15-08-e1-cross-body/e1.py) at 24,000
held frames including padding. Even the longest train trial (2,475 bins)
fits alone, so the singleton exception cannot exceed the cap. At most
12,000 useful native bins fit per update. Thus 10,000 updates cover at
most 120 million bins or 17.01 pass-equivalents. Fresh random permutations
per step do not guarantee complete passes or equal coverage of long trials.

Let u be useful native bins divided by 12,000 per step on average.
Use N = ceil(6,102,803,360 / (12,000 × u)). Break-even seconds per
update = reference hours × 3,600 / N. Native needs about 41,795 useful
bins/s. As a second sensitivity, [synchronous hybrid](nosync2/results.json)
at 0.781 s × 115,000 implies 24.95 h. That short subset benchmark is
only a projection. The last column applies the [F3 planning assumption](../../2026-11-25-f3-small-data-falcon/plan.md)
of 0.33 s before overhead. None of the scenarios measures a T15 conv fit.

| Assumed u | Updates | Native break-even (s) | Hybrid projection break-even (s) | Conv hours at 0.33 s |
|---|---:|---:|---:|---:|
| 100% | 508,567 | 0.287 | 0.177 | 46.62 |
| 80% | 635,709 | 0.230 | 0.141 | 58.27 |
| 60% | 847,612 | 0.172 | 0.106 | 77.70 |

## How much benefit would pay for a comparison?

Use the [handwriting benchmark](../../2026-11-29-conv-speed-bench/README.md)
only to choose hypothetical rates. Even 0.296 s (prefetch) would cost
41.82 h at perfect packing. Give the candidate 0.222 s (the short bf16
variant with a looser loss check) and equal PER for illustration. It
would cost 31.36 h at full utilization or 39.20 h at 80%. Both exceed
the hybrid projection. Against native, a dedicated fresh pair costing
40.56 + C hours would require ceil((40.56 + C) / (40.56 − C)) subsequent
fits to recover, **8 or 59** respectively using unrounded C. This assumes
both comparison runs are extra, zero tuning or evaluation cost and identical
future workloads. Reusing a needed reference lowers the charge. No such
series of savings is established. At C ≥ 40.56 there is no native time
payback. A quality gain could justify extra cost independently.

Revisit if a separately registered T15 pilot shows credible useful-bin
throughput above the relevant break-even or reaches competitive selection
PER on materially fewer bins. A future comparison should match eligible
trials and label mapping, count actual trial, bin and phoneme exposures,
report time to quality and full wall time including evaluation, and fix
seeds, tuning budgets, margin and selection on validation before opening
a reserved test once. For scale, 0.5 percentage points on the historical
denominator allows 98 extra edits, while 99 exceeds it. This illustrative
margin has no approval or statistical force. Aggregate edit counts alone
cannot estimate paired session uncertainty or seed variation. No new
study, selection or change to any registered run follows from this note.

[CPU aggregate checks](../test_2026_12_16_t15_conv_replacement.py) use
only tracked summaries, configurations and the published launch time.
