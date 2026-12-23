# Toronto shared timing control

Prospective extension of the [paired protocol](plan.md) and [EMG plan](emg-plan.md).
The [admission note](admission-2026-12-17.md) identifies six fits per arm.
The [runner](toronto_shared.py) replaces nine separate producer calls.
Before a recording run, obtain cold review, commit the registration and code,
and confirm a private storage location and an exclusive CPU slot.
Keep all inputs, checkpoints, logs, predictions, evidence and cards private.

## Admission

Use the verified local Toronto extraction, original window metadata, held-out
corpus, private truth and nine original submissions. The metadata check
opens neither the RHD signals nor the cached signal array. It checks the
registered split and every composed character and press assignment. Require
1,968 recordings, 29,824 windows, 551 test sentences, 17,087 placements and
19 test participants. Require the original ordered file list, unique file
keys, complete press indices and finite times. Repeated placements count
each time.

Within each regime require identical decoder manifests except for the
entry ID, policy and guarantee. Match each original policy to its archived
v0.2 card, regime, decoder, split, sources and control descriptions.
Check all nine pinned submission digests. Compare the first choice for
every real, shuffled and zero-input unit across policies within the regime.
Scores and actions can differ. Rerun admission before fitting and before
publishing private results.

## Paired fits

Rebuild both caches with the [original preprocessing](../2026-11-11-emg-toronto/prep.py).
The real arm uses the recorded channels. For the other arm use the seed 0
continuous float32 Gaussian trace with 4,096-row blocks and the zero-based
ordinal in the adapter's recording list. Substitute the full recording
before filtering or scaling. Preserve counters, exclusions, lags, 2 kHz
filters, decimation, session scaling and 700-sample windows. Both caches
must reproduce the original file metadata and exact file indices, labels,
times and press ordinals. Rebuild both sentence plans and require the same
ordered press IDs, group assignments and text. Stop on any mismatch.

Call the [original trainer](../2026-11-11-emg-toronto/train.py) with its
[original configuration](../2026-11-11-emg-toronto/config.json). Use its
recording splits, seeds, crop, augmentation, optimizer, validation stopping
rule and centered predictions. Fit once per row and arm except for the
four separate participant folds.

| Regime | Trainer runs | Prediction pool |
|---|---|---|
| Cross-session | `xsession` | T2 |
| Session-calibrated | `calib_a` | Later T2 recordings after training on T1 and first T2 recordings |
| Cross-subject | `xsubject_f0` through `xsubject_f3` | Both sessions of each held-out participant |

Only later T2 presses enter the test sentences. The reverse calibration fit
has no test predictions. Require exact prediction indices, finite 27-class
logits, no fold overlap and full coverage of the composed test placements.

Report top-1 key accuracy and the real minus timing-only difference. Sample
19 whole paired participants with replacement 2,000 times at seed 0.
Divide total hit differences by total placements on each draw. Report the
percentile 95% interval and flag ambiguity if its lower limit is at most
zero. Keep zero-hit participants. This describes one noise realization
and oracle timing on composed sentences. It tests neither natural typing
nor the language model, trust policy or safety.

For each regime pass the same paired counts to the v0.2 scorer three
times. Bind each evidence file separately to the reference digest,
split and exact submission. Require identical diagnostics within each
regime apart from the submission digest. Compare all nine metrics blocks
and statuses against the archived cards. Retain failed controls. Preserve
the historical files unchanged. The CPU retraining result need not
reproduce the historical GPU weights or predictions.

## Generated CPU budget, 2026-12-22

The metadata admission passed for all nine archived policies. The trainer
reproduced the historical participant assignment and all train, validation
and prediction sizes in the private `runs/emg-toronto/splits.json`.
The following pilot used only generated input tensors. No RHD signal was
opened for the pilot. CPython 3.12.16, CPU PyTorch 2.9.1, NumPy 2.5.4 and
SciPy 1.18.1 ran with one intra-op and one inter-op thread.

| Operation | Final pilot |
|---|---:|
| Train, 256 examples including crop, augmentation, backward and AdamW | 0.196 s |
| Centered predictions, 1,024 examples | 0.199 s |
| Peak process working set on Windows during the generated pilot | 626 MiB |
| Both arms at 16 epochs per fit | 0.82 h |
| Both arms at 60 epochs per fit | 3.05 h |

Each time is the median of three batches after a warm-up. Two earlier
pilots gave 0.167–0.174 s for training and 0.188–0.214 s for inference.
For each fit round the training and validation batch counts up per epoch,
add the final prediction batches once, then sum all twelve fits.
Sixteen epochs illustrates stopping after the initial improvement and
15 stale epochs. Sixty is the configured cap. The estimates omit imports,
RHD hashing, preprocessing, cache I/O, checkpoints and scoring. They give
no wall-clock guarantee.

One 29,824 × 16 × 700 float16 window array occupies 637 MiB.
Preprocessing temporarily holds both the individual windows and their
stack, plus one session and filter workspaces. Training loads one arm
at a time. Reserve at least 4 GiB free RAM and 4 GiB free private disk
for the two caches, attempts, checkpoints, logs and cards. Check space
again after an interruption. These are planning allowances. Peak RAM
during real preprocessing and training has not been measured.

## Commands and recovery

From the repository root use the CPU environment below. The shared
repository venv did not include PyTorch at review time. For the tests
and pilot, set `FIDETYPE_CPU_SITE` to an existing trusted CPU-only
site-packages directory if necessary. The checks used an existing
separate CPU package directory with the repo interpreter. No installation
or venv change is required.

~~~powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$py = '.venv\Scripts\python.exe'
$exp = 'experiments/2026-12-07-p6-15-timing-only'
$root = if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $HOME 'bci-data' }
$site = "import os,sys; p=os.getenv('FIDETYPE_CPU_SITE'); p and sys.path.append(p); "
$entry = $site + "import runpy; runpy.run_path(sys.argv.pop(1),run_name='__main__')"
& $py -I -B "$exp/toronto_shared.py" --root $root --check
if ($LASTEXITCODE -ne 0) { throw 'Admission failed' }
$scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString('N').Substring(0,10))
& $py -I -B -c ($site + "import pytest,torch; sys.exit(pytest.main(sys.argv[1:]))") --noconftest -p no:cacheprovider -q --basetemp $scratch "$exp/test_toronto_shared.py"
if ($LASTEXITCODE -ne 0) { throw 'Generated tests failed' }
& $py -I -B -c $entry "$exp/toronto_shared.py" --root $root --pilot
if ($LASTEXITCODE -ne 0) { throw 'Pilot failed' }
~~~

Only after the registration, review and resource gates, run one process.
Use the same CPU environment and the resolved private data drive.
Keep the work directory outside the checkout.

~~~powershell
$work = Join-Path $root 'derived/2026-12-07-p6-15-timing-only/toronto-registered-01'
New-Item -ItemType Directory -Force -Path $work | Out-Null
$log = Join-Path $work ([guid]::NewGuid().ToString('N'))
$argsCPU = "-I -B -u -c ""$entry"" $exp/toronto_shared.py --root ""$root"" --run"
$job = Start-Process -FilePath $py -ArgumentList $argsCPU -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id
~~~

Check with `Get-Content "$log.out","$log.err" -Tail 8` and
`$job.Refresh(); $job.HasExited`. Stop only this process if necessary
with `if (!$job.HasExited) { $job.Kill() }`. To resume after interruption,
verify the process has exited and repeat the launch block. A file lock
prevents concurrent attempts in the registered directory.

The run binds all RHD bytes, sidecars, composition inputs, historical
alignment, submission bindings, archived cards, code and software versions.
The historical split fixes recording sizes. No historical raw-byte
identity is claimed. Recheck the complete source binding after each arm.
Only seal and promote fresh caches after both arms pass and their sentence
allocations agree. Resume ignores unfinished preparation directories and
rejects seals from the old publication order. If interrupted between the
two renames, reuse the verified arm and rebuild the other.
Each epoch atomically saves a bound pair of best and latest checkpoints
including the trainer's optimizer, schedule and random states. Resume
uses a fresh trainer directory and restores only the verified pair.
A completed fit reuses its verified prediction indices and logits.
An interrupted attempt can retain scratch files. Never promote partial
files or use a trainer status flag as evidence of completion.

Inspect `result/comparison.json` together with the nine private card and
evidence pairs. Exit 0 requires matching historical metrics and status
for all nine policies. A completed comparison with any mismatch returns
1. Withhold the cards and review the discrepancy. An error without a
completed comparison requires investigation. Preserve the private files.
Do not change the split, noise seed, epochs or stopping rule after seeing
scores.
