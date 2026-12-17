---
title: Full same-size group rank for E-S and E-SL
type: experiment
task: P13-24
updated: 2026-12-16
---

# P13-24 · Full E-S and E-SL rank

Prospective extension of the [P13-17 control](../2026-11-30-cal-scores-label-nulls/results.md).
The real-group means and the first draw for 20 random groupings are known.
This is a post-hoc check of a previous finding. Commit and review before
running new draws. CPU only. Research only (emg2qwerty, CC BY-NC-SA 4.0).
No raw recordings, test items, model training or changes to the source caches.

## Statistic and randomization

For each of S and SL separately, sum **in-sample LTT commits** over the
20 NW recalibrations of the real users. Rank this against the same sum for
each of 500 random groupings. This is equivalent to ranking the means.
Use descending rank including ties, (1 + number of random sums ≥ real
sum) / 501. Report the numerator, strict exceedances, ties, means and
5th/95th percentiles of the 500 means (linear). Apply the original
per-arm identity rule p < 0.01. No combined test or claim about new users.
A refusal contributes zero. Missing or mismatched evidence stops the test.
Do not rank single runs, treat 10,000 runs as independent groupings or
substitute the NW versus NP comparison.

- Reuse the [pooled check](../2026-11-25-pooled-guard-check/plan.md)
  seed streams. Real NW and NP replay seed 1 through 20, default_rng
  entropy [20261125, seed, null code, arm code], NW 2, NP 3, S 1, SL 2.
- Follow [P13-17](../2026-11-30-cal-scores-label-nulls/run.py) at
  d6b93e4. For each j = 1..500 and arm initialize default_rng with
  [20261201, j, 2, arm code]. Permute user tags **once** on the 976
  committable calibration items, preserving the eight sizes and leaving
  other items untouched. Keep this grouping for 20 successive NW draws
  from that generator. Each draw starts with the original right flags,
  permutes within the fixed groups, then builds texts using the same
  generator and **original** users for wrong replacements. Assert the
  label reconstruction. Draw 1 must reproduce the old random control for
  j ≤ 20. The old stage had no draws 2–20. Use the continuous stream
  convention of P13-17 group_control. No extra NP draws enter the rank.

## Full recalibration and replay gate

Use the archived src-8dde818 SDK (verify Git blobs), P11-09 calibration
rows and cached logits, P11-11 beam, LM and lexicon, P11-12 gate and
pooled saved base data. Use the original E2Q.calibrate arguments. Each
draw refits the 306/459/459 seed-0 split, including sentence temperature,
conformal sets, the complete 1,980-policy simulated-user search with
historical tie order and fallback, LTT and gate. SL also refits the
learned commit score on 765 items and runs its own LTT. Count actual
post-gate LTT commits. Run the uniform, frame-shuffled and supplied
shuffled controls (300 each) on every fitted guard. Keep refusal logic.
Never reuse labels, fitted scores, policies, thresholds or control outcomes.

[Runner](run.py) amortizes only invariant work. Cache the original streams
and decoded n-best lists within one process. Replay the SDK's deterministic
control inputs. Use its final n-best decision path without frame event
serialization. Evaluate the full policy grid by indexing the original
one-attempt simulated outcomes for commit, abstain and each offer/fallback
setting. Preserve item order, Python sums and the original selector. Verify
the optimized search on generated cases against the original grid.
Before extending **either** arm, require replay of both real-label
baselines, all 80 archived NW/NP draws and 40 first-draw random checks.
Match every recorded scientific field including config IDs when present,
feasibility, thresholds, counts, controls and certification. Ignore runtime.
Cross-check totals NW/NP/random (448/333/298 and 503/398/332).
Any divergence requires investigation before proceeding.

## Feasibility before registration

Only known draws were probed. All 185 Python files in the saved SDK
matched the Git snapshot. Both base files, the 1,224 calibration manifest
rows, the required session arrays, gate, lexicon, LM, cached beam outputs
and 122 prior records were available. Summing the saved rows reproduced
the six totals above. This inventory is separate from the replay gate.

The 20 historical random-group records per arm report 897.5 s for S
and 1,269.9 s for SL in total. Scaling these elapsed times to 10,000
draws each gives 301.03 serial hours. The earlier 20-hour estimate per
arm does not fit these logs. Process contention and caching can change
elapsed time.

A bounded one-thread probe replayed **only** the archived NW seed 1
and first random grouping's first draw in each arm. All four matched
every available scientific field, with no beam cache miss. Elapsed
seconds including label construction and comparison were 11.075 and
1.701 for S, 2.884 and 2.963 for SL, respectively. S NW populated
the process cache. At the two warm random-draw times, the rank stage
would take (1.701 + 2.963) × 10,000 / 3,600 = 12.96 serial hours, plus
verification, startup and checkpoints. This estimate rests on one
random draw per arm. Re-estimate after verification. No new grouping
or rank result was examined. The run remains conditional on full replay.

## Execution and evidence

After coordination, in an isolated single-thread CPU shell at the repo root,
set OMP_NUM_THREADS, MKL_NUM_THREADS and OPENBLAS_NUM_THREADS to 1 and
HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES to -1. Use a new private
TEMP directory. Keep the isolation registry shared. Use a detached process
with private logs and keep-awake for each long stage. Run serially.

```powershell
$py='.venv\Scripts\python.exe'
$exp='experiments/2026-12-16-es-rank'
$dir=Join-Path $env:TEMP ('es-rank-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $dir | Out-Null
& $py -I -B -m pytest -q -p no:cacheprovider --noconftest "$exp/test_rank.py"
if ($LASTEXITCODE) { throw 'Generated tests failed' }
foreach ($stage in 'verify','S','SL','summary') {
    & $py -I -B "$exp/run.py" $stage $dir *> "$dir/$stage.log"
    if ($LASTEXITCODE) { throw 'Stopped' }
}
```

Check the stage log and completed JSON checkpoints. Create STOP under
the attempt directory to stop between draws. Remove that marker before
resuming the same stage. Restart incomplete groupings from the same seed.
Keep indexed per-control commit and offer flags and LTT outcomes in
private TEMP checkpoints under the read-only derived restriction. Verify
counts from stored flags. Publish only aggregate rank statistics, replay
agreement, refusal counts, resource use, scope and limitations. No
per-item data, labels, local paths or private identifiers in Git.
