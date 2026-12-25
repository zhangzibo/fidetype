# P19-10 | What could fit in five GPU hours?

**The two raw arms alone would leave 463 seconds** in an optimistic projection.
This uses the fastest historical training epoch throughout and the earliest
normal plateau stop. Even one slow start like the historical one would use
that margin. [D-53](../../wiki/questions/decision-queue.md#decided) says
*about* five GPU hours. We use 18,000 seconds for illustration. This is a
planning estimate for the [draft](protocol.md), with no U1 or U2 measurement.

## One observed raw fit

At revision `7473f69f`, the [M1-15 full-r1 log](../../experiments/2026-11-09-m1-15-sentence-context/results/train_log-full-r1.txt)
covers 3,990 seconds from the first log entry to finish. The
[run report](../../experiments/2026-11-09-m1-15-sentence-context/results-full-r1-r3.md)
gives 66.5 active minutes. This pooled fit used 4,026 training and 437
validation instances, 252 steps per epoch and 19,908 steps in 79 epochs.

Sum the 79 `epoch ... done in` durations for 3,787.1 seconds. The
[SDK timer](../../src/fidetype/decoders/train_sentence.py) ends before
validation. Epoch 0 took 303.2 seconds. Epochs 0-12 took 1,020.9 seconds
(1,065 by log timestamps). Startup or a cold cache could contribute to the
slow start. The log cannot separate them. The fastest epoch took 35.5 seconds.
For a steady comparison, the final 15 epochs took 568 seconds between the
completion messages for epochs 63 and 78, including validation.

## Conditional projections

The [config](../../experiments/2026-11-09-m1-15-sentence-context/config-full-r1.json)
uses batches of 16 and validates every epoch. In SDK `plateau_update`, the
first finite typed CER sets the best smoothed value. An improvement requires a drop
above 0.002 in the smoothed value (EMA weight 0.3). With no improvement, the learning rate halves
at evaluations 6 and 11. The two reductions and 12 misses first allow a stop
at evaluation 13. The 300-step learning-rate warm-up adds no extra epochs.

Count raw and raw timing separately. Each fit trains both heads. In each arm,
U1 uses all 4,026 instances. U2 excludes each person's training instances
once across 19 folds, so one pass costs `19 x 4,026 - 4,026 = 72,468`
instance visits. Thus 40 raw fits represent `2 x (1 + 18) = 38` pooled
passes per epoch. Assume time scales with visits and both arms follow the
same profile. Sequence lengths, partial batches, fixed costs, hardware and
stopping times can all change the estimate.

| Assumed profile for both raw arms | U1 seconds | U2 seconds | Total hours |
|---|---:|---:|---:|
| 13 epochs at 35.5 s, training only | 923 | 16,614 | 4.87 |
| 13 epochs at 568/15 s, steady elapsed | 985 | 17,722 | 5.20 |
| Slow start repeated (1,065 s for 13 epochs) | 2,130 | 38,340 | 11.24 |
| Full 79-epoch elapsed profile repeated | 7,980 | 143,640 | 42.12 |

Even charging the slow start only once gives
`38 x 13 x 35.5 + (1,020.9 - 13 x 35.5) = 18,096.4` training seconds.
At 13 epochs, raw alone needs `38 x 13 x 4,026 / 18,000 = 110.49`
training instances/s across all billed time, or at most 36.44 s per pooled
epoch. The fastest training-only rate was 113.41/s. These projections omit
40 UBM initial fits and 304 adaptations (19 people x 4 arms x 4 positive
budgets). Each adaptation lasts 10 epochs. Zero-shot adds scoring only.

## Before U2

Apply the [existing sizing decision](protocol.md#gates-and-cost) to actual
U1 GPU seconds. At the fastest 13-epoch rate, U2 raw alone leaves
`18,000 - 16,614 = 1,386` seconds for all U1 and all other GPU work.
If U1 exceeds that, even this scenario overruns. Recalculate with each
arm's measured U1 epoch count and steady training seconds per instance.
Multiply each rate by 72,468 and the arm's epoch count. Sum all four arms,
then add U2 startup, validation, checkpoint, adaptation and scoring costs
charged to the GPU. Compare with the balance after U1. Keep CPU Base sizing
separate. An overrun calls for the existing prospective decision. Unmeasured
costs remain open. This estimate establishes neither a capacity limit nor
[roadmap completion](../../wiki/questions/roadmap-standard.md#p19-10-frozen-ubm-front-end-on-spanishbcbl).
