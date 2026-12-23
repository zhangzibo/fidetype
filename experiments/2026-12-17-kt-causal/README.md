# KT-sEMG full-run decoder and v0.2 scoring

P14-13 uses the archived live LDA, its causal scaler and the original D-lin detector. See the [preregistration](plan.md) for prior test exposure, asset history, the fixed scoring intervals and stop rules. This is a separate benchmark. The stopped P4-12 activity-gate study stays closed to further replay. No new fit, gate, release or board submission is part of this runner.

## Generated checks and metadata audit

Use PowerShell from the repository root. The tests build small generated CSVs, key logs, a split and asset manifests. They exercise the normal CLI, [decoder](decode.py), file checks, submission writer and [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py). They reduce bootstrap draws only for tests.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$d='experiments/2026-12-17-kt-causal'
$root=Join-Path $HOME 'bci-data'
$derived=Join-Path $root 'derived'
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q $d --basetemp (Join-Path $env:TEMP ('kt-score-'+[guid]::NewGuid()))
if ($LASTEXITCODE -ne 0) { throw 'Generated checks failed' }
.venv\Scripts\python.exe -I -B "$d/provenance.py" $derived
if ($LASTEXITCODE -ne 0) { throw 'Asset audit failed' }
```

[The audit](provenance.py) checks packaged metadata, file digests and development rosters. It reads no recording, key file, start file or activity-gate artifact. A match alone cannot authorize evaluation or prove the original fitting process. Detector hashes are retrospective. No fresh training is needed for this descriptive benchmark.

## Benchmark after independent review and commit only

Use the environment above. Record the reviewed revision privately. Run once in a detached, logged CPU slot with no concurrent heavy work. Keep all inputs read-only. Reserve **8 GiB free RAM** before launch. Allow **4 GiB peak working set** for the scoring process and **60 minutes** wall time. Monitor the actual Python worker, including any child of the Windows virtual environment launcher. Stop incomplete at either limit. The command below is the worker payload. The supervisor supplies monitoring and logging.

These are planning estimates. The [inventory](../../src/fidetype/benchmark/hub/manifests/kt-semg-dataverse-v1.1.json) gives about 5.1 GB of test CSVs and a 1.52 GB largest file. The [worker](score.py) reads one recording at a time using the [adapter's row parser](../../src/fidetype/adapters/kt_semg.py). Its float32 chunks and contiguous channel copy can coexist. Allow about 2–3 GiB including parser buffers and Python. The controls reuse one signal buffer. Budget roughly **10–30 minutes** for hashing, parsing, 18 passes and scoring, based on the scale of the [earlier CPU processing](../2026-11-17-p4-10-onset/results/run.log). Neither estimate is a measurement of this runner.

```powershell
$data=Join-Path $root 'raw/kt-semg'
$out=Join-Path $derived 'p14-13-kt-causal'
$card=Join-Path $derived 'p14-04-live/kt/kt-semg-lda.model.json'
$detector=Join-Path $derived 'p4-10-onset/d-lin.onset.json'
.venv\Scripts\python.exe -I -B "$d/score.py" $data $out --model $card --onset $detector --detector-fit run1 run2 run3 run4 run8 run10 --detector-tune run21
```

Use a new private output directory outside the repository. The [worker](score.py) repeats the audit before reading signals. It requires the archived detector's untuned file and tuning record alongside it. It checks the six CSVs up front and hashes the exact bytes parsed before each decode. Start files and key logs are checked only after all three streams for every run are complete. The worker parses each test clock from verified bytes in memory and checks the SDK's burst boundaries, durations and references against that clock and the pinned split. It rechecks the inputs before writing.

Keep `submission/` and `report.json` private. The report includes provenance, alignment, counts outside scoring intervals and the score card. Exit 0 means the controls passed. Exit 1 with a complete report means the controls failed. Exit 2 indicates invalid inputs or a scoring error. Treat any missing report or incomplete arm as incomplete. Preserve logs and partial files. There is no automatic restart. Do not rerun after exposure without review.
