# P15-69 - Does the S1 blank start cost final validation accuracy?

Prospective, validation only. No registration, run permission or result.
The [original pilot](../../experiments/2026-11-25-f3-small-data-falcon/amendment-2.md)
and [outcomes](../../experiments/2026-11-25-f3-small-data-falcon/results.md)
are known. Its 20 scratch runs stopped at step 400 of the 800-step schedule.
Reuse of those seeds and validation sessions makes this a paired follow-up.
Do not reuse weights, pool observations across studies or revisit the pilot's
three-of-ten stop decision.

## Fixed grid

Freeze the tree at `2e1e598b` for [controls.py](../../experiments/2026-12-17-training-controls/controls.py)
(blob `b2679f098aaf`), [f3s.py](../../experiments/2026-11-25-f3-small-data-falcon/f3s.py)
(`957aa0686fbf`), config (`3ee87e46659d`), session roles (`25de1815f6f5`)
and their imports. The trainer diff from `0f1562c` changes root resolution only.

Use `schedule("bias")` in emitted order. Within each budget take seeds
20 through 24 in order, then LR 0.0003 and 0.001 within seed, then S1 on
and off within LR. Keep both rates separate. Each cell gets exactly attempt
0, normal labels, scratch R. Total 30 pairs, 60 fits and 48,000 steps.

| First sentences per session | Fit trials | Steps | Final 100 steps, inclusive |
|---:|---:|---:|---:|
| 3 | 9 | 500 | 401-500 |
| 12 | 36 | 800 | 701-800 |
| 24 | 72 | 1,100 | 1,001-1,100 |

Before loading, independently verify a validation-only H2 view against the
three ordered val roles, original trial order, counts 48/36/48 and source
digests. No test-session payloads, even during preparation. Reject duplicate
or displaced trials. Reserve the last ten per session for evaluation (30
total), leave the middle unused, and use nested first-b prefixes. Compare
`prepare_trials("bias", by_date, length, tgt)` with `H2Store.split` for every
budget. Require identical ordered pools and evaluation IDs, disjoint roles,
feasible CTC lengths and positive reference lengths. Use the original
20 ms bins held twice, no crop. Fit normalization on the current pool only.

Pass `target_spec(slot, 0)` to `target_run` with no stop_at or max_steps.
On uses the configured blank logit bias 9.6. Off uses the in-memory NaN
override to retain the default initialization and records JSON null.
Verify identical starting tensors except the blank bias. Use the original
98-class head, augmentation, AdamW groups (decay 0.01), clip 1, 24,000-frame
packing, 100-step warmup and cosine schedule to 1e-6. Reset initialization
to the slot seed. Keep the zero-based step RNG key
`[seed, budget, 0, 3, step]` and original draw order for both conditions.

## Endpoints and accounting

Fix S2 before evaluation. Compute `prior_loss` from the pool's own labels
and held lengths (blank probability 1 minus tokens/frames, other probabilities
equal token counts divided by frames). Use mean per-token CTC over trials.
Trained means finite final mean training loss **<= prior + 1 nat**.
Retain the trainer's exact rule. The table gives nominal windows with
no skips. The trainer averages up to the last 100 finite losses, which can
span earlier steps after skips. Verify the actual indices and mean against
private step evidence. Report skipped steps and finite window size separately.
An empty finite history gives null and untrained. Missing evidence is an
incomplete run. Never silently replace a flag or discard a failed seed.

Use final weights only. Report greedy pooled validation CER (total edits
divided by total reference characters), including untrained fits. Never
substitute the unweighted session mean. Require the same ordered references
for every run and reconcile integer totals before projection. Submit exactly
the 18 fields in `bias_summary` as one ordered JSON array to `bias-summary`.
For each budget and LR report both trained counts and rates out of five,
both discordant counts, paired rate difference, both five-seed mean CERs
and mean paired CER difference, all differences on minus off. A positive
rate difference favors S1. A positive CER difference indicates an accuracy
cost. Zero is a tie. Descriptive only, no winner selection or threshold tuning.

## Remaining gates

The historical pilot CLI hardcodes budget 12 and the cutoff. Its store
loader opens every session in the supplied metadata and its pilot test-role
check follows evaluation. A reviewed worker must isolate inputs before
construction, preserve split checks and retain step evidence outside the
summary. Use fresh private output per slot. Verify all identities before
trusting any DONE or checkpoint. Resume only the same interrupted attempt
with intact optimizer, step, RNG recipe and loss history. No reseeds,
replacement runs, outcome stops or extensions. Stop on identity or numerical
evidence corruption. Missing fits or unavailable final CER leave the grid
incomplete. Report the reason without calculating a partial comparison.

The historical pilot's 1.5-hour cap grants no new allocation. Independent
review, prospective registration, input authorization, a fixed cumulative
clock limit including interruptions and separate queue approval are required
before any fit. No resource estimate here establishes feasibility.
