---
title: End-of-window cost of learned EMG confidence
type: experiment
task: P11-15
updated: 2026-12-16
---

# P11-15 · Pre-registration

Can we keep the certified L-FL value and finish within the CPU budget by
moving the second beam into the arriving chunks? This is a timing replay
of a known test set. It cannot provide new evidence of generalization.
Research only, emg2qwerty CC BY-NC-SA 4.0. Commit and review this plan
before a smoke measurement, decoding or scoring. Wait for P15-65 to finish.

## Fixed inputs and arms

Use the [P11-14 runner](../2026-11-20-p11-14-emg-lm-confidence/run.py)
and [public aggregate](../2026-11-20-p11-14-emg-lm-confidence/results/results.json)
at `03ce019c`. Read local derived outputs only. Use all 1,221 P11-09
track-test prompts in saved order (eight users, digest `889054516bbeb637`).
Check the ordered units against the stored L-FL decisions. Reuse the
P11-11 LM and lexicon, P11-12 gate, P11-14 learned model `c71fc7ed44fa`
and guard `tcfg-2351fc8f1e60b9e7`. No fitting or selection.

Both arms stream FL (width 8, LM weight 0.25, bonus 1, OOV penalty 8)
on the normalized guard rows. Use the original no-signal and OOV gates,
intended merge, union of unique key sequences, exact batched CTC forward
scores, ten features, learned two-item confidence and frozen guard.
No saved hypotheses, window memo or saved scores enter the decoder.
Keep the original per-string LM and lexicon caches, separate by process.

1. **end** runs the original no-LM vector beam (width and n-best 64)
   from scratch after the window closes on every window reaching it.
2. **stream** constructs the same competitors incrementally on every
   chunk, even for windows later withheld. Finalize only if needed. Keep
   exact rescoring at the end. This tests cheaper construction at the
   deadline. Total work can increase. No other candidate or width sweep.

## Cost and quality rules

Follow the [P3-12 model and clock](../2026-11-20-p3-12-emg-latency-budget/plan.md).
On the reference Ryzen 7 9800X3D use isolation class `timing`, four pinned
physical cores, above-normal priority, one thread. Each fresh process
warms up on the first 20 real windows before measuring the full set.
Start a fresh CRT, session and beams per window. Feature extraction on
the fixed seed-0 synthetic block and the u0 streaming CRT on the matching
session features are cost stand-ins. Use the saved P11-09 log probabilities
for decisions. This is neither raw acquisition nor a live model validation.

- One continuous performance-counter span D starts before feature work on
  the last 1–4 frames and ends after the decision returns. Include CRT,
  session push, beam pushes, gating, confidence and guard completion.
  Pool nonfinal four-frame chunk times through both active pushes. Report
  the last push separately. No sum of percentiles. Report milliseconds
  p50, p95 (linear), max and counts. Include decoder callback, second beam
  at end, exact rescoring, their per-window sum and earlier second-beam
  work. Include zero costs on skipped paths and give active counts.
- Budget per arm requires D p95 ≤ 50 ms **and** chunk p95 ≤ 40 ms.
  Cheaper means strictly lower D p95 for stream than end. Report both
  budgets even if quality fails. These cutoffs describe this machine.
- In each arm check action, returned text, complete flag, committed word
  count, gate and intended top against archived decisions on every real,
  time-shuffled and zero input. Require finite top-1 probabilities within
  1e−3. Check callback rows against the beam input. Rerun both test
  controls outside the measured spans. Require zero control commits and
  passing frozen calibration controls. No new calibration null draws.
- Rescore each arm with the original complete-sentence safe WPM v0.1
  (user bootstrap, 2,000 draws, seed 0). Require certified, positive
  value, wrong commits ≤ 5% of all prompts and point inside the inclusive
  original interval [4.486023165888807, 9.630032216474465]. Also require
  the historical 285 commits, 52 wrong and 6.80 to two decimals in both
  arms because the decision rule is unchanged. This is a reproduction
  check, not a statistical equivalence test.
- Success requires both quality checks, a cheaper stream and both stream
  timing cutoffs. Report the baseline budget independently. Give misses
  and measured component costs on failure. Missing inputs, incomplete
  windows or no clean pair mean inconclusive. Use the first complete clean
  run per arm. Repeat a contaminated timing once in a fresh directory,
  never select by speed. Keep both isolation records. Do not pool attempts.

## Procedure and evidence

Run [generated tests](test_cost.py) with isolated CPU Python and pytest.
After registration, run detached on a quiet machine with keep-awake and
private logs. From the repo root, in order, set the masks and use a new
private directory under TEMP. The isolation utility uses its normal shared
lock and job registry. Do not redirect them or write to any source cache.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$py='.venv\Scripts\python.exe'
$script='experiments/2026-12-16-confidence-cost/run.py'
$root=Join-Path $env:TEMP ('confidence-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
foreach ($arm in 'end','stream') {
    & $py -I -B -m fidetype.utils.isolation run --class timing --threads 1 --env-json "$root/$arm.iso.json" -- $py -I -B $script $arm $root *> "$root/$arm.log"
    if ($LASTEXITCODE) { throw 'Incomplete attempt' }
}
& $py -I -B $script compare $root $root
```

Check the log and local JSONL progress. Create `STOP` under that root to
cancel at a window boundary. Retain partial evidence. Restart an interrupted
arm from warm-up in a fresh directory. Compare takes the end root then
the stream root. Never resume a partial clock series. Retain private
rows by arm, kind and local index with decision flags and timing in TEMP
under the read-only derived restriction. Verify control counts from disk.
Only publish aggregate cost summaries, isolation conditions, agreement,
control totals, values, intervals and verdicts in results.md / results/.
No text, per-window data or machine paths in Git.
