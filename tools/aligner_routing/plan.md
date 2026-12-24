# P15-42 - Weak R/S aligners in F-R20

Prospective rule for a paired sensitivity study. Freeze this plan and adapter
before training. The original outcomes and lag statistics are known. No run
or new test access is authorized here.

## Fixed intervention

Use the [P15-36 configuration](../../experiments/2026-11-22-p15-36-budget-matched/config.json)
and code at `f0a8dab5`. Keep its selected recipes fixed. Repeat **all 12**
normal-label F-R20 cells in seed order 0, 1, then within seed 3, 10, 30
minutes, then within budget R, S. Use 1,200, 2,000, 4,000 steps respectively,
replacement probability 0.20 and RNG code 3524. Preserve initialization,
training subsets, text pool, blocking, augmentation and validation cadence.

For each cell use its own frozen P15-33 recipe-A final weights. Build the
forced library first from the training subset alone. Use the builder's integer
median last-character frame minus writing length, clipped to 0-100 frames.
Retain forced cuts at **1-98 inclusive**. Zero can mean no valid last frame.
With 100 tail frames the last zero-based index gives lag 99. At 0, 99 or 100
rebuild the entire library with P35b's equal-duration uniform cuts on the
same targets. No tuning by usable count, validation CER or test result.
Missing inputs, invalid statistics, failed builds or no usable texts stop
the study. Report forced lag, actual cut, failed sentences, snippet counts,
median length and usable text count per cell. Lag alone cannot certify quality.

Applying just this rule to [committed aggregate statistics](../../experiments/2026-11-22-p15-36-budget-matched/results/summary.json)
(blob `72c8a42e4987`) would switch 6/12 libraries, all at 99.
At 3, 10 and 30 minutes the counts are 2, 1, 1 for R and 1, 1, 0 for S.
This calculation gives no new snippets, accuracy or hypothesis results.

## Integration and stop rules

Only a separately reviewed queue worker may run the study. Verify source,
data, pool, aligner and reference identities first. For each tuple in
`routing.RUNS`, use a fresh private directory named by `routing.run_dir(*cell)`.
Resume only the same verified cell with its original caches and inputs.
The uniform cache key alone omits budget. Each directory is its own pause,
stop and clock root. The supervisor must forward stops there and enforce
the original eight-hour cap **across the study**, counting resumed work and
readouts. On interruption preserve state. No automatic retry.

Pass the original `p36` module and its `make_ctx(config, out, device, repo_results=None)`
context after `p36.L.clock_start(ctx)`. Use the original store and
`p36.B.stage_textpool(ctx)`. Call
`routing.train_one(p36, ctx, store, pool, *cell)` for validation only.
The candidate records the forced lag and selected cut in the trainer's
private config. Require all 12 complete at the planned step, zero skipped
losses and reviewed routes before any readout. Never call P36 selection again.

## H2-H4 readout

Subject to separate split approval, use P35b `test_readout` on each completed
cell with its P36 budget context, F-R20, matching arm and seed, normal labels.
Use final-step greedy CER only. Preserve the original 80-sentence test order.
Replace only these 12 rows in the P15-36 selected grid, keeping T/E, 100 min,
all-data and the E 30-min seed-0 derangement fixed. Require original paired
edit vectors, identical ordered item identities and reference lengths.
Stop if unavailable. Aggregate CER cannot reconstruct paired intervals.

Use P15-08 `R8.verdict` with P36's original grid and rules. Report H2 E vs R,
H3 T vs R and H4 E vs S separately. A budget wins if comparator minus first
arm mean CER exceeds both arms' absolute two-seed spreads and its paired
95% bootstrap lower bound exceeds zero (average sentence edits over seeds,
10,000 sentence resamples, seed 0). Two or three wins pass, one is partial,
zero fail. Compare each budget with its published outcome. Preserve V1
(best all-data mean CER at most 0.50), C1 (at 30 min and all, CER at most
0.70 requires shuffled CER at least 0.85) and C2 (E deranged CER at least
max(0.75, normal + 0.10)).
Withhold conclusions if controls fail. Later [P15-43](../../experiments/2026-11-23-p15-43-c2-30min/results.md)
seed failures still limit interpretation. This recheck cannot validate the
minutes-scale recipe or supply independent confirmation.

For generated CPU checks with GPU masks and one-thread limits set, run
`.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider --noconftest tools/aligner_routing/test_aligner_routing.py`.
