# P11-06 | Proposed Toronto recording study

**Draft for review against `10cfa34a`. No registration, permission or result.**
Toronto day two and KT stay closed. The question is whether a causal decoder
can recover observed presses from whole recordings of known people on another
day, beyond the recording clock and disrupted signal. All thresholds, controls
and resource limits below are proposals.

## Admission and separation

Use the [SDK recording split](../../src/fidetype/benchmark/tracks.py#L234-L252)
and the exact published orders checked by [fit](toronto_fit.py) and
[evaluation](toronto_eval.py). Train on all 985 day-one recordings. Leave
the 493 first-per-letter day-two calibration recordings unused. Test once
on all 490 later recordings. The same 19 people span the roles. No composed
sentences, per-key windows, validation search, personalization or prior weights.
Both day-two halves have historical model exposure. The [audit](toronto.md)
found 304 more retained windows than nominal presses. Neither count supplies
truth. This exploratory comparison cannot establish free typing, unseen-user
transfer, safety or leaderboard performance.

Before registration require separate authorization for an independent verifier
to check rights, original bytes beyond SDK file sizes, physical identities,
role disjointness, electrode order, units and consecutive ADC counters.
The verifier alone must reconcile complete sessions, including shared day-two
sidecars, without releasing calibration data or test labels. Require independent
proof of sample zero, clock units, lag sign, residual units and unambiguous
event ownership. Filename seconds alone are insufficient. Stop if uncertainty
can change the assignment. Keep privately authenticated split, order, session,
recording and event digests separate from the candidate inputs.

Use [clock alignment](toronto_clock.py) in integer microseconds.
Relative time is keylog time minus filename start plus lag. Require exactly
one recording interval per event, with relative times in `[0, 500*N)` for
N original samples. Reject missing, duplicate, ambiguous, unsupported or
unexplained evidence. Keep all observed letters lowercased, including unexpected
letters, and literal spaces and repeats in order. Never infer targets from
the filename or paced script. Require a nonempty target and at least as many
frames as characters plus adjacent identical pairs. Reject any target in the
discarded suffix. No exclusions to rescue a split.

## Fixed recipe and controls

Use [Toronto conversion](toronto.py) and [RMS replay](replay.py) at 2 kHz.
Take 16 ordered float32 microvolt channels. Use only complete nonoverlapping
40-sample blocks from sample zero. Count the final `N % 40` samples without
padding. Compute float64 channel RMS then `log1p`. Reset per recording.
No filtering, session statistics, key onsets, participant features or LM.

For each fit call the [NumPy model](model.py) from scratch with 20 steps
and seed 0. Seal both fits before test signal access. Use left zero padding,
three frames through the current frame,
32 tanh units and 28 CTC outputs (blank 0, a-z, space). Keep the seeded
initialization including blank offset -1. Each step sums gradients in training
order over all 985 recordings and divides by total frames. Use bias-corrected
Adam with rate 0.03, betas 0.9 and 0.999 and epsilon 1e-8. Use the final
state only. Freeze code, NumPy, BLAS and environment versions before any fit.

| Condition | Fit | Test input |
|---|---|---|
| Signal | Original training signal | Original signal |
| Clock only | Independent noise fit with the same training targets | Independent noise |
| Shuffled | Frozen signal fit | Permute complete 40-sample blocks within each recording, all channels together |
| Zero | Frozen signal fit | Replace all samples with zero before RMS |

Keep order, sample counts, clocks, resets and references fixed. Number the
ordered train then test recordings from 0 through 1474. For ordinal i use
[SDK noise](../../src/fidetype/benchmark/timing_only.py)
`noise_samples(i, 0, N, 16, seed=0)` in sample-major order before RMS.
The clock control preserves duration and framing. No arm uses event timing.
For shuffle use `np.random.default_rng([1, i]).permutation(N // 40)`.
Discard the suffix as usual. Shuffle is an offline disruption that retains
the distribution of signal blocks and may preserve letter cues. Zero tests
the decoder's response without input variation.

## Seal, measure and decide

Use [streaming inference](streaming.py) with a fresh decoder context per
recording. Cover all N samples in consecutive packets of 37, shortening
the last. Pass only the retained prefix to the decoder. Require successful
finish, exactly `N // 40` frames
and times `40*j/2000` seconds for j starting at 1. The signal arm has
zero algorithmic lookahead at block end. This excludes acquisition and compute
delay. Require SDK `trust-ready` on every NTS, correct source and control
metadata, and agreement with offline replay on frame times, greedy text and
float32 log probabilities (absolute tolerance 1e-6, zero relative tolerance).
Mark shuffle as offline relative to the original clock.

Seal all 1,960 outputs and their model and input identities before the scorer
opens any test reference. Use [SDK greedy CTC](../../src/fidetype/eval/metrics.py#L57-L71)
without trimming or normalizing. Report aggregate frames, discarded samples,
reference characters, edits, pooled CER (total edits divided by total reference
characters) and exact recording fraction per condition. For each control
report its CER minus signal CER. Use the same [participant bootstrap](../../src/fidetype/benchmark/scoring.py#L252-L305)
draws for all arms, 2,000 draws with seed 0, resampling 19 whole people with
replacement. Recompute pooled rates and paired differences on each draw.
Report two-sided 95% percentile intervals. These describe participant variation
conditional on the two fits.

Proposed success requires signal CER at most 0.80 and **each** control gap
at least 0.05 with lower interval endpoint strictly above zero, before rounding.
This demands improvement over empty output and at least five fewer edits per
100 reference characters versus each control. Exact match is descriptive.
A complete study missing any criterion fails this rule. Flag unclear separation
from timing explicitly. No isolated contrast can establish success.

## Budget and remaining work

Propose one reserved CPU thread, GPU masked, 2 GiB peak process memory and
four cumulative hours of active wall time from setup through final checks,
including validation, checkpoints, recovery and scoring. Two fits require
39,400 recording visits. The four arms require 1,960 packet replays and as
many offline checks. These are work counts, not throughput estimates. Require
a separate resource review before launch. Stop at either cap, on missing
evidence, clock gaps, nonfinite loss, gradients or parameters, failed updates,
stream faults or uncertain recovery. Report incomplete with no study verdict.
No partial scoring, replacement, extra seed or budget extension.

The current packet bridge and evaluator declare generated inputs. The evaluator
seals one arm at a time. Still needed are authenticated real-source adapters,
control generation, joint sealing and paired scoring, checks for nonfinite values,
and a supervised runner with private checkpoints every few minutes, verified
resume and cumulative metering including lost work. Keep identifiers, text, streams and weights
private. Verify [attribution and data terms](../../LICENSES/DATA.md), training
lineage and an explicit product-use licence flag for the new weights. The
[earlier release decision](../../wiki/questions/decision-queue.md#decided)
D-60 covers a different Toronto CNN. Require independent critique, a frozen
prospective registration and execution approval. Any release needs separate
approval. The [roadmap](../../wiki/questions/roadmap-standard.md#p11-06-licence-clean-causal-convctc-on-kt-semg-and-toronto)
also requires separate KT evidence.
