# P15-76 · Prospective validation comparison

Register this rule before the short training starts. This plan grants no
compute approval. The historical curve and training log are already known.
Only the shorter schedule is prospective. Keep ongoing studies unchanged.

## Fixed comparison

Use the [M4-13 trainer](../../experiments/2026-11-15-m4-13-long-train/train.py)
at 2edf6fd2. Keep dedicated_0, seed 0, bucket batches of 64, 45 sessions,
8,065 training examples, zero lookahead and 722 val_select items. Use
1,000 warmup steps and anneal fully to 0.0001 at step 57,500. Validate
every 2,875 steps. Keep the 20 points and report the four quarters.
The primary endpoint is final greedy phoneme error rate (PER).
Never select the minimum, evaluate val_eval or reuse the original halfway
point as the shorter run. Perform no beam search or extra tuning.

For a later separately approved queue job, require a new output directory
named `m4-13-long0-p1576-short`. Trainer arguments are
`--which dedicated_0 --steps 57500 --run-suffix=-p1576-short`.
Require the same local GPU, the registered training inputs and documented
runtime versions. Independently verify the launch receipt, trainer and
input identities, and freeze the two output digests before analysis.
One uninterrupted run only. Stop on nonfinite loss, a watchdog stop,
invalid receipt or 30 hours elapsed. Report incomplete and preserve
the partial run. No automatic retry or change to existing jobs.

## Wall time and decision

Use trainer log timestamps in local standard time. Require a stable clock
and unchanged UTC offset over each run. Count from the logged model start
through the final done marker, including evaluations and checkpoint writes.
Exclude the interval from each completed pause to the next logged start.
This excludes setup before a logged start and any later decode. Also report
elapsed time including pauses. Retain one-second log resolution.

The archived run started Nov 15 at 14:56:53, paused at step 1,974
at 15:41:51, resumed from the start marker at 17:25:37 and ended Nov 17
at 09:25:34 in 2026. Elapsed time was 152,921 seconds. The pause accounts
for 6,226 seconds, leaving 146,695 active wall seconds. Historical
training resumed before the later RNG-state fix. This is an engineering
comparison on one seed. Runtime changes and different random draws limit
causal attribution.

Recommend 57,500 steps for future exploratory runs of this recipe only if
both conditions hold on the unrounded outputs.

- Final PER increases by at most 0.003 absolute. This allows at most three
  extra phoneme errors per thousand, below the observed 0.0048 gain during
  the second half of the longer run.
- Active wall time is at most 60% of the baseline (88,017 seconds).
  A nominal halving must save at least 40% including evaluation overhead.

Otherwise retain 115,000 steps. A missing comparison gives no recommendation.
Do not change any confirmatory budget or infer test accuracy from this study.

## Read-only analysis

From the checkout, with the CPU masks and one thread, run
`.venv\Scripts\python.exe -I -B tools/t15_budget/compare.py`
for the historical baseline. After a separately admitted short run, add
`--short-pins LOG_SHA256 METRICS_SHA256` with independently frozen
SHA-256 digests of the exact short file bytes. Use the original configured
runs root. Only aggregate trainer logs and curves are read. This verifies
internal consistency and file identity, leaving physical device, clock and
input provenance to the independent review. Keep the files and digests private.
