# P11-06 | KT whole-run causal keystroke draft

**BLOCKED and UNREGISTERED.** Proposal against `10cfa34a`. No access, compute
or release approval. This addresses one typist and one model family. The
[roadmap](../../wiki/questions/roadmap-standard.md#p11-06-licence-clean-causal-convctc-on-kt-semg-and-toronto)
also requires Toronto. The existing [50 Hz demo](README.md) cannot supply K.
[P15-50](../../experiments/2026-11-23-f3-full-data-controls/plan.md#L33-L42)
missed its dependency deadline. Its [unrun K arm](../../experiments/2026-11-23-f3-full-data-controls/config.json#L32)
stays unrun.

## Freeze before outcomes

Keep [SDK calibration 21-23 and test 24-29](../../experiments/2026-12-17-kt-causal/plan.md#L7-L18)
closed. Respect prior exposure and the activity-gate no-retry rule. Exclude
the entire [guard pool](../../experiments/2026-12-17-kt-order-offers/plan.md#L25-L36)
14, 15, 16, 19, 22, 23, including reserved recheck material. Preserve the
audit hold and any [fresh calibration](../kt_offer_evidence/calibration.md) reservation.

Only 1-13, 17, 18 and 20 remain candidates. Require independent permission
for all 16, review prior use and coordinate exclusions with
[transfer work](../transfer_tracks/README.md). Order by authenticated UTC
start, require disjoint intervals, train on the first 15 and hold the last
whole run for one evaluation. No tuning, substitutions or fallback split.
Stop on conflict. This is an internal holdout from historical training.
Prior exposure rules out a fresh-test claim. Leave the SDK track unchanged. The [164-window lower bound](../../wiki/log.md#L2644-L2649)
after any one omission concerns duration alone. Even 8,000 samples give
only 397 frames. Require at least 401 frames per training run (8,064 samples).

## Admission and frozen recipe

Independently pin original bytes, roles, sample zero, continuity, scale,
32-channel order and complete typed key-downs. Resolve the [millisecond
description](../../wiki/entities/kt-semg-dataset.md) against [decimal Unix
seconds](../../src/fidetype/adapters/kt_semg.py#L13-L32). Require exact integer
microseconds, one [UTC offset](../transfer_tracks/kt_clock.md), verified
drift and unambiguous bins. For sample s = floor((event_us - origin_us)/500)
use frame max(0, ceil((s - 64)/20)). Preserve repeats, spaces and case.
Use blank 0, printable ASCII in order 1-95, Backspace 96 and Enter 97
(join split CRLF once). Reject collisions, disorder, unknowns, empty runs,
uncovered events or infeasible CTC including repeats. No sorted, filtered
or key-code substitutes. Keep held signals sealed through fitting and truth with the verifier until scoring.

- Reset per run. Use [P11-01 power](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md#L54-L70)
  from contiguous 2 kHz packets, 64 samples every 20, count unused samples and never pad.
  Pool float64 training sums and squares before float16 storage. Round-trip all arms through float16, then standardize
  in float32 per channel and band with population variance floored at 1e-8.
- Flatten channel then band. Linear 384 to 512, no rings, rotations or jitter.
  Use [E1a blocks and readout](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L219-L259)
  with eight causal width-512 blocks, kernel 5, dilations (1,2,4,8) twice,
  Torch convolution, FF multiplier 2, dropout 0.1, output LayerNorm and
  98-way log-softmax head. Only the signal blocks, output norm and head
  (68 pinned tensors) could transfer under separate review. Discard stem, statistics and optimizer.
- Seed 0 from scratch. [WindowSampler](../../experiments/2026-11-16-p11-01-emg-decoder/emgdec.py#L131-L158)
  with 64 windows of 400 frames per update, jitter zero, no augmentation.
  Keep silence and half-open frame labels. Reseed dropout with step k.
  Mean float32 CTC, clip norm 1, [AdamW](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L96-L100)
  decay 0.01, [lr_at](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L209-L214)
  (k, 30000, 0.001, 0.000001, 2000), k = 0 through 29999. Final only.

## One paired check

Repeat that fit with independent [noise_samples](../../src/fidetype/benchmark/timing_only.py)
(i, 0, N, 32, seed=0), zero-based chronological ordinal i, original
length and labels, noise-only moments. Independently pin both final states,
code, normalization, ordered inputs and step histories before replay. Compare signal,
matched noise model on held noise, and signal model on zero samples and
offline shuffled power frames (one `default_rng(1)` time permutation shared by all channels).

Require matching packet and batch greedy IDs and log probabilities within
1e-6 absolute, prefix causality for online arms and SDK `trust-ready` NTS
at (64 + 20k)/2000 seconds. Mark shuffle offline.
Seal all outputs before opening truth. No onset input or LM.
[Greedy CTC](../../src/fidetype/eval/metrics.py#L57-L65) over each full stream.
Propose signal token edits/reference length <= 0.80 and each control rate
minus signal >= 0.05 before rounding. Otherwise fail. Aggregate counts only.
No population inference or safety claim.

Propose caps of 24 active hours and 12 GiB peak host RAM from setup through
scoring, including both fits (3.84 million sampled windows) and lost work.
Require resource review, device limits and verified checkpoint recovery.
Stop incomplete at either cap, missing evidence, nonfinite arithmetic or
any fault. Require independent critique, registration
and execution approval. Keep KT-only lineage, Nokia 2021 CC BY 4.0 attribution,
modification notice and an independently reviewed product-use licence
flag for the weights. No research weights.
[D-60](../../wiki/questions/decision-queue.md#decided) grants no KT release.
