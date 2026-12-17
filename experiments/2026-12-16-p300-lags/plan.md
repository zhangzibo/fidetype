---
title: Seven-sequence P300 marker-delay sensitivity
type: experiment-plan
task: P4-53
updated: 2026-12-16
---

# Seven-sequence P300 marker-delay sensitivity

This is a prospective sensitivity analysis of the [published Study A
demo](../../docs/p300-speller.md#null-controls). The original one-flash
result and its [thin margin](../2026-12-08-p300-sequence-shuffle/notes-2026-12-16-lag.md)
are known. Freeze this plan after independent review, then review and
commit the runner and generated tests before reading any recording or
computing a new lag. There is no new test-set evaluation.

## Inputs, pairing and provenance

Pin the source at `739530f121c41dd1fa38cfb0adf7999bf79a52e2`.
Use [compare.py](../2026-12-08-p300-sequence-shuffle/compare.py)
(`2df41e9a686dfc672df93e5338317a5974a3d4c5`) for
`calibration_subjects` and `control`. Its two- and three-sequence
collection loop does not measure this outcome. Use the original
[demo](../../src/fidetype/demo/p300_speller.py) and
[adapter](../../src/fidetype/adapters/bigp3bci.py) for seven sequences.
Check these files against the pin before running.

Read only the existing public [bigP3BCI 1.0.0](https://physionet.org/content/bigp3bci/1.0.0/)
Study A row-column Train files (CC BY 4.0, [attribution](../../docs/p300-speller.md)).
Use the comparison's pinned manifest and verify every recording SHA-256.
Require 13 people, five calibration runs each and 36 eligible character
trials per person, 468 total. Traverse in the comparison's sorted order,
then original trial order, skipping only trials with negative target index.
Check ordered labels, fold identities, trial counts and pairing. Stop on
mismatch. Process one participant at a time. No feedback or test files,
downloads, extraction into the source tree or data changes.

## Reproduction gate

Use the demo's leave-one-run-out LDA, inner score fits and original
flash features. Use seven sequences, the original no-selection prior
0.5, and five ranked hypotheses per trial. Call the original
`decode_subject` with empty test runs. Initialize the shared generator
once with seed 0 and the ten independent shuffle streams once with
`default_rng([0, 1, k])` for k = 0 through 9. Carry each stream across
people. Retain the native one-flash lag as a reference. Capture the same
held-out flash ratios in memory without changing the random streams.

Use the original pooled calibration calls with participant grouping,
seed 0, α = 0.05, δ = 0.10, 300 automatic trials, EEG modality and
decoder name `fidetype-p300-lda-baseline`. Keep the guard returned on
the first passing shuffle as in the demo. Never decide with a refused
guard. Preserve the automatic checks and at-least-nine-of-ten shuffle gate.
Require the published seven-sequence replication before evaluating any
additional delay.

- All automatic checks pass. All ten supplied shuffles pass with
  minimum/median/maximum 10/15/19 commits. The commit threshold is 0.84
  to the published precision. No-attention yields 2/468, descriptive only.
- The native lag yields exactly 22 commits of 468. Independently construct
  d = 1 below and require identical ordered hypotheses and commit flags.
  Require the same count from `compare.control` on the real seven-sequence
  hypotheses and the native lag. Any automatic failure, missing supplied
  control or changed denominator stops interpretation.

Record a failed reproduction without adjusting the roster, fit, controls,
seed, threshold or panel. Do not use a different sequence count as a proxy.

## Fixed delay panel

Use **d = 1, 2, 3, 4, 5, 6 flashes**. These consecutive positive delays
include the historical setting and probe progressively larger offsets
without selecting offsets by the results. For each trial's ordered flash
indices f, start from a fresh copy of the original log-likelihood ratios.
Keep the first d values. Assign `shifted[f[d:]] = original[f[:-d]]`.
Do not wrap, cross a trial boundary, restart at a sequence boundary,
compound shifts or move stimulus identities. Apply the same seven-sequence
posterior and n-best functions. Verify d = 0 identity on generated inputs.

Freeze the reproduced guard for every lag. Count the final action
`commit` on every null trial, regardless of which item was chosen. Cross-check
each pooled count against `compare.control` using that lag as the supplied
control. A supplied-control refusal above the limit is an outcome. Read
its count from the refusal report. Do not replace the guard or omit that
lag. On a count disagreement or unrelated control failure stop and report
the discrepancy.

## Intervals and decision

1. Report each count C(d), denominator 468, percentage, signed headroom
   23 − C(d), pass/fail and paired count change from d = 1. The primary
   descriptive interval is [min C(d), max C(d)] over the six fixed lags.
   Report its endpoints as rates too. This range describes the panel.
2. Give pointwise 95% participant-cluster percentile intervals for each
   count and paired change, and a separate interval for the maximum.
   With `default_rng(0).integers(0, 13, size=(10000, 13))`, sample 13
   participants with replacement per draw. Use one common index matrix
   for all lags. Retain all 36 trials of each selected person, including
   multiplicity. Sum by lag within each draw, then difference or maximize
   within that draw. Use linear 2.5th and 97.5th percentiles. Divide count
   limits by 468 for rates. Keep the guard fixed. These intervals describe
   participant composition conditional on this fit. They exclude refitting
   uncertainty and do not establish population safety. The 13 clusters
   and shared calibration fit limit precision. No independent-character
   or independent-lag interval.
3. Compare unrounded counts with the unchanged inclusive limit
   floor(0.05 × 468) = 23. The known 22 passes by one count, 23 still
   passes and 24 fails. No averaging across delays. If any lag exceeds
   23, explicitly state in [the demo documentation](../../docs/p300-speller.md)
   that the seven-sequence guard **is not robust across the tested
   delays**. If all pass but any absolute-count interval extends above
   23, state that the guard **is not robust to participant resampling**
   and distinguish this uncertainty from an observed gate failure.
   If all pass and all count upper endpoints are ≤ 23, report only that
   the tested panel stayed within budget. Report the thin original margin
   in all cases. A paired-change interval is not compared with 23.

## Execution and evidence

Use one masked CPU thread, isolated Python, and private TEMP scratch outside
the repository and dataset. Run generated checks first for trial boundaries,
non-wrapping shifts, native one-flash identity, inclusive 23/24 cutoffs,
refusal handling, roster errors and paired whole-person resampling.
The planned commands use a local parent containing `bigP3BCI-data`.

```powershell
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$exp='experiments/2026-12-16-p300-lags'
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider "$exp/test_lags.py"
if ($LASTEXITCODE) { throw 'Generated checks failed' }
$private=Join-Path $env:TEMP ('p300-lags-'+[guid]::NewGuid().ToString('N'))
.venv\Scripts\python.exe -I -B "$exp/run.py" --study-root "$studyRoot" --private "$private"
```

Keep private flags for each real and control input, indexed by local
participant, trial, control and draw or delay. Preserve automatic-control
indices in their own draw order. Recompute all reported control totals and
intervals from these records before publication. Only aggregate counts,
rates, intervals, reproduction checks, file SHA-256 digests and decisions
may enter results.md and aggregate.json. No recordings, individual
digests of participants, text, fitted weights or paths. Update the demo
documentation after review. Leave the production gate and historical
results unchanged.
