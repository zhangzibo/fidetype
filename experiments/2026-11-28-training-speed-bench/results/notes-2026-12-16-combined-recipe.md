# P15-77 · Should we validate the combined GRU recipe now?

**2026-12-16 · Decline the full comparison for now.** This is the
[numerical alternative](../../../wiki/questions/roadmap-standard.md#p15-77-speed-recipe-for-new-gru-trainings)
for new local trainings. Neither the batch-96 nor the bf16 attempt
produced a usable throughput and quality check. Even an optimistic
two-fit illustration costs 50.63 training hours and takes four subsequent
full hybrid fits to repay. That case also gives up a quarter
of the *nominal* full example budget. There is no demonstrated PER match
or commitment to that reuse here. First isolate the failing components.
No combined run, registration, adoption or change to a running recipe.
P15-76, P2-22 and the optional P2-19 remain separate.

## What transferred to a short benchmark

The [bench report](../README.md) and [configuration](../config.json)
use an RX 7800 XT, every fourth training trial per session and median
seconds per 25-step window after discarding the first window.

* Run 3 used synchronous fp32 and a batch cap of 64. The three 300-step
  runs took 1.248 s/step for native, 0.734 for hybrid and 0.674 for fused.
  The 60-step native repeat took 1.209 s/step. All were
  finite. Hybrid and fused passed gradient and short loss checks.
  Fused buys 1.85× against native but only 1.09× against hybrid
  (below the E2-specific 1.15× rule). Peak allocation fell from 7.86 to
  5.55 GB versus hybrid, down 29.4%. This does not establish batch-96 fit.
* Run 1 used native plus the asynchronous feed for batch 96 after
  other candidates failed. E had 98/100 nonfinite losses and no curve
  check. Its 1.311 s versus native synchronous 1.287 s would give
  1.47× **if both batches filled**. The roadmap's approximate 1.29×
  trials/s would imply a 1.31× mean batch ratio. The [runner](../bench.py)
  uses observed mean sizes, absent from that table. Neither ratio
  establishes a gain for synchronous fused training.
* Native and hybrid asynchronous losses failed on 199/200 and 298/300
  steps. The [second feed](nosync2/results.json) still failed on
  129/200 and 287/300. Keep synchronous input for comparisons.
  The [bf16 attempt](notes-2026-12-16-bf16-oom.md) used native, cap 64
  and the original asynchronous feed. HIP OOM left no rate or reliable
  peak. An [earlier smoke](../../2026-11-14-m4-12-decoder-retrain/plan.md)
  took 7.38 s with autocast versus 1.04 s at 64 × 900 bins.
  Neither measures fused bf16. Multiplying component gains would assume
  away both failures and interactions.

## Steps, examples and time

The [M4-13 curve](../../2026-11-15-m4-13-long-train/results/val_select_curve.jsonl)
at 57,500 and 115,000 updates gives val_select PER 12.5181% and
12.0400% (gap 0.4780 percentage points before rounding), with 20.296
and 40.560 training hours. The logged learning rates were 0.002584
and 0.000100. The midpoint still had half the schedule ahead.
A cosine ending at 57,500 after the same 1,000 warmup steps would
already be at the floor there. Its PER is unknown. The
[historical wall span](../../2026-11-15-m4-13-long-train/results.md)
was 42 h 35 min including a reported 1.7 h pause. Training time
excludes validation (234.8 s logged), checkpointing and other overhead.

The [bucket sampler](../../2026-11-15-m4-13-long-train/train.py)
limits each batch to 86,400 bins padded in multiples of 100. It shuffles
and sorts in chunks of 20 times the batch cap, with partial tails.
Microchunks share one update. The second feed benchmark's synchronous
native and hybrid means both equal 59.75 examples per update
(trials/s × median s/step), even with cap 64. Counts below assume
full batches and count presentations including repeats.

| Updates | Cap 64 | Cap 96 |
|---:|---:|---:|
| 115,000 | 7,360,000 | 11,040,000 |
| 57,500 | 3,680,000 | 5,520,000 |
| 76,667 | 4,906,688 | 7,360,032 |
| 38,334 | 2,453,376 | 3,680,064 |

Matching the full or half target at cap 96 needs a partial last
batch for exact nominal equality. For actual mean size ratio r,
budget ceil(reference updates / r) to reach the expected count.
At 900 padded bins, 96 fit. At 1,200 only 72 fit, so ignoring tails
r = 72/64 and full matching needs 102,223 steps. At 1,500 both cap
out at 57 and all 115,000 steps are needed. These are scenarios.
Record actual examples and bins, fix the stopping and warmup rules
in advance and report updates too. Equal counts can change order,
gradient noise and examples seen during warmup.

## Conditional cost decision

Model elapsed hours as updates × seconds per step / 3,600 plus
non-step hours. At run 3 rates, full / half training alone costs
39.87 / 19.93 h native, 23.45 / 11.72 h hybrid and 21.53 / 10.77 h
fused. These extrapolations assume the subset medians persist.
For a cap-96 candidate to beat full hybrid with equal overhead it
needs less than 1.468 s at 57,500 steps, 1.101 s (rounded) at
76,667 or 0.734 s at 115,000. Against a viable half-length hybrid,
57,500 steps would already require less than 0.734 s.

Charge a fresh full native reference plus one candidate per seed.
Assume equal acceptable quality, zero extra overhead and no reuse
of those validation fits. Candidate rates below are hypothetical
flat cost and 50% higher cost relative to fused fp32 at cap 64.
Future counts are full baseline fits displaced after validation.

| Steps | s/step | Candidate h | Pair h | To repay vs native | To repay vs hybrid |
|---:|---:|---:|---:|---:|---:|
| 57,500 | 0.674 | 10.77 | 50.63 | 2 | 4 |
| 57,500 | 1.011 | 16.15 | 56.01 | 3 | 8 |
| 76,667 | 0.674 | 14.35 | 54.22 | 3 | 6 |
| 76,667 | 1.011 | 21.53 | 61.40 | 4 | 33 |

Divide total validation hours by baseline minus candidate hours and
round up. Include overhead in each term. No finite payback if savings
are nonpositive or quality fails. In the last case just 1.92 extra
hours per candidate would erase the hybrid saving. At 57,500 steps
and 0.674 s, replacing half hybrid saves only 0.96 h and takes 53 fits.
These are sensitivities, not minimum costs or forecasts.

Before reconsidering, require finite synchronous fused checks at both
caps in fp32 and bf16 in fresh processes, with memory and timing.
For a new registration fix paired seeds, selection split, PER tolerance,
wall clock boundaries and expected reuse. A possible comparison adds
full fused fp32, short fused fp32 and short cap-96 fused fp32 to
the native reference and short cap-96 bf16 candidate. This separates
backend, schedule, cap at fixed updates and precision along one path.
At flat 0.674 s those three controls add 43.06 h per seed, raising
the first pair to 93.69 h and eight future full hybrid fits. Add a
matched-example arm separately to study exposure. Successful short
checks alone cannot justify a decoder change.

[Arithmetic checks](../test_2026_12_16_combined_recipe.py) use only
public summaries, configuration and constructed scenarios.
