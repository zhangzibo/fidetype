# KT oracle timing control, prospective amendment of 2026-12-22

This amendment covers KT-sEMG only. It extends the [paired protocol](plan.md),
[EMG plan](emg-plan.md) and [admission note](admission-2026-12-17.md).
The [shared producer](kt_shared.py) replaces the two separate KT invocations.
Freeze and commit the amendment and code, obtain independent review, and
confirm a CPU slot and private scratch approval before measurement.
At registration only metadata, archived submissions and generated fixtures
have been checked. No new signal measurement or fit has been made.

## Admission and comparison

Use the full KT cross-session split. Verify the split structure, fingerprints,
groups, run assignments and every scored burst against the private truth.
Require the archived training key count and calibration and test burst
counts in the [original report](../2026-11-16-p6-02-scorer/results/kt.json).
The split records CSV sizes and key-log fingerprints. Before measurement,
independently check the 29 CSVs, 29 key logs and 29 start files against the
[public Dataverse v1.1 inventory](../../src/fidetype/benchmark/hub/manifests/kt-semg-dataverse-v1.1.json).
The earlier fit did not pin its input bytes. Matching the public release
cannot establish which bytes the earlier fit used.

Use the [guard](../../benchmark/results/v0.2/kt-semg__lda-oracle__guard.json)
and [always-commit](../../benchmark/results/v0.2/kt-semg__lda-oracle__always-commit.json)
submissions. Require each original submission SHA-256 pinned in kt_shared.py.
This covers the manifest, units and control bytes including line endings.
Check the decoder, policy, regime, split, sources and control descriptions
against each card. The two manifests must agree except for policy and
guarantee. Require full coverage, both controls, and the same first choice
and score per unit in each real, shuffled and zeros output. This follows
the [historical writer](../2026-11-16-p6-02-scorer/run.py).
Repeat admission after scoring. Any drift stops the comparison.

Enumerate all 29 runs in adapter split-builder order, by local start then
run number, starting at zero. The three calibration runs retain their
ordinals and supply no training or test features. For each of the 20
training and six test runs, count nonblank CSV rows including an
unterminated last row. Use the adapter's whole-hour UTC offset inference
and actual duration at 2 kHz. Make one numeric pass over that CSV for both
arms after the count and hash pass. Require matching hashes and lengths.
Parse 8 MiB chunks on row boundaries. Drop the Time column. Use 32
channels and the same sample indices for both arms.

Use the registered seed 0 continuous Gaussian trace per ordinal. Read
noise by absolute row range from the shared 4096-row generator. Overlapping
requests recover identical samples. Carry 400 samples across chunks and
wait for each right edge or the true recording end. Use the adapter's
clipped window from −150 to +50 ms, two log-RMS bins and separate
per-run standardization over **all** presses. Fit shrinkage LDA (0.1)
once per arm on all in-vocabulary training keys. No model choice,
calibration, guard fitting or language model enters this diagnostic.

### Two fixed denominators for the same predictions

The pre-fit metadata check found that the [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py)
and historical decoder count different keys. Preserve both comparisons.

* The card counts all 28,863 known W3C codes in 172 test bursts. It
  excludes only the unknown marker. Thirteen of these codes are outside
  the [adapter's 32 classes](../../src/fidetype/adapters/kt_semg.py).
  Both arms necessarily miss those keys. Include them in their original
  run denominators with zero hits. Bind the exact benchmark codes,
  including the unknown markers, to their units and groups. Never relabel
  a code to make it unknown.
* The original decoder comparison counts the 28,850 in-vocabulary keys.
  Report this paired result separately and compare its real accuracy
  exactly to the historical test_key_accuracy. Both comparisons use the
  same hits. No passes or predictions are added.

For each denominator use top-1 accuracy and the registered real minus
timing-only paired difference. Resample six whole runs with replacement
2,000 times at seed 0. Divide the sampled total hit difference by the
sampled total keys. Report the percentile 95% interval and flag ambiguity
if its lower limit is at most zero. Report both outcomes even if the flags
differ. They describe one typist and one noise draw. The two cards share
one decoder observation. Neither policy acquires a new safety claim.

Use the normal v0.2 score function with a separate evidence file and
submission binding per policy. Require identical timing results apart from
submission SHA-256. Compare both complete metrics blocks and status strings
with the archived cards. A failed policy control must remain visible.
Exit 0 means the historical checks passed. Exit 1 retains a private
comparison with a mismatch flag. Withhold both cards on mismatch and
report the discrepancy before any further action. A validation error
stops the run. Only the completed result folder is authoritative.
Keep all outputs private, including features, counts, digests, cards and
comparison. Leave the old submissions and cards untouched.

## Commands from the repository root in Windows PowerShell

The read-only check stats CSVs without opening them. The focused tests
generate all their own inputs.

~~~powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$py = '.venv\Scripts\python.exe'
$exp = 'experiments/2026-12-07-p6-15-timing-only'
$root = if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $env:USERPROFILE 'bci-data' }
& $py -I -B "$exp/kt_shared.py" --root $root --check
if ($LASTEXITCODE -ne 0) { throw 'Admission failed' }
$tempdir = Join-Path $env:TEMP ('kt-' + [guid]::NewGuid().ToString('N').Substring(0,9))
& $py -I -B -m pytest -q -p no:cacheprovider --basetemp $tempdir "$exp/test_kt_shared.py" "$exp/test_emg_card.py::test_kt_bursts_through_score_command"
if ($LASTEXITCODE -ne 0) { throw 'Generated checks failed' }
~~~

Only after the gates above, reserve one process. Check free RAM and
disk first. Allow the [admission estimate](admission-2026-12-17.md)
of 0.5–1.5 hours plus time for I/O and scoring. Two 64-column float64
feature arrays take 1,024 bytes per press. Allow space for checkpoints,
training concatenation and LDA working arrays. No whole CSV, continuous
noise recording or saved weights are needed in memory or on scratch.

~~~powershell
$tag = 'registered-01'
$work = Join-Path $root "derived/2026-12-07-p6-15-timing-only/kt-$tag"
New-Item -ItemType Directory -Path $work -Force | Out-Null
$log = Join-Path $work ([guid]::NewGuid().ToString('N'))
$arguments = "-I -B -u $exp/kt_shared.py --root ""$root"" --run $tag"
$job = Start-Process -FilePath $py -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id
~~~

Check with `Get-Content "$log.out","$log.err" -Tail 10` and
`$job.Refresh(); $job.HasExited`. Stop only this process if necessary
with `if (!$job.HasExited) { $job.Kill() }`. After it exits, check
`$job.ExitCode`. To resume an interrupted run, repeat the launch
block with the same tag and environment after confirming no process is
active. Each completed recording saves both feature arrays together.
Resume verifies the checkpoint file hash, split, ordinal, sample count,
offset, CSV, key log, start file, NumPy version and feature code before
reuse. Hash the exact bytes parsed for alignment and compare them with
admission and disk before saving or reusing features. A changed or
damaged checkpoint stops the run. Preserve it for
investigation. Interrupted temporary files are ignored. A finished result
cannot be overwritten.

The result folder holds guard-card.json, always-commit-card.json, their
matching evidence files and comparison.json. To check either or both
cards independently with the CLI after completion, use fresh destinations.

~~~powershell
$archive = Join-Path $root 'derived/p6-02-scorer'
foreach ($policy in 'guard','always-commit') {
    $sub = Join-Path $archive "submissions/kt-semg__lda-oracle__$policy"
    $out = Join-Path $work ([guid]::NewGuid().ToString('N') + '.json')
    & $py -I -B -m fidetype.benchmark score kt-semg $sub --truth "$archive/truth/kt-semg.jsonl" --timing-evidence "$work/result/$policy-evidence.json" --B 2000 --seed 0 --out $out
    $expected = if ($policy -eq 'guard') { 0 } else { 1 }
    if ($LASTEXITCODE -ne $expected -or !(Test-Path -LiteralPath $out)) { throw 'Unexpected policy result' }
}
~~~

The CLI's exit 1 for always-commit reflects the original policy controls.
The shared producer uses exit 1 for a historical mismatch.
