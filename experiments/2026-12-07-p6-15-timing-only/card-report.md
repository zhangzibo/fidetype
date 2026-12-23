# Local timing-control report

Run this from the repository root **after the producers finish**. Use the
same private data root as the paired runs. The command writes one table to
the terminal. Keep the table local. It contains private measurements.

~~~powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$root = if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $HOME 'bci-data' }
$d = 'experiments/2026-12-07-p6-15-timing-only'
.venv\Scripts\python.exe -I -B "$d/card_report.py" --root $root
~~~

The [reader](card_report.py) uses the two [pinned emg2qwerty cards](../../src/fidetype/benchmark/leaderboard.py)
and the [standalone bigP3BCI observation](bigp3bci-timing-2026-12-12.json).
Under `<bci-data>/derived/2026-12-07-p6-15-timing-only/` it expects the
following completed outputs.

| Producer | Relative path | Coverage |
|---|---|---|
| [KT](amendment-kt-2026-12-22.md) | `kt-registered-01/result/` | comparison.json and two policy cards |
| [Toronto](toronto-shared.md) | `toronto-registered-01/result/` | comparison.json and nine policy cards across three regimes |
| [Synchronous MEG](meg-shared.md) | `meg-registered-01/aggregate.json` | fixed LR, fixed MLP and validation-selected comparison |

Exit 0 means the report is complete. Exit 2 withholds the table on a
missing, extra, duplicate, inconsistent or withheld card. Check the
producer summaries and registration before investigating a failure.
The reader checks identities, submission pins, full scored-unit coverage,
agreement within paired fits and historical policy metrics. The shuffled,
zeros and null-commit statuses must agree with the overall verdict and
the archive. A withheld nested comparison also blocks the report.
The reader checks count arithmetic, ambiguity flags and interval bounds.
An arm with zero or perfect accuracy keeps that value in every resample.
The reader trusts the reviewed producers for the bootstrap
samples and per-recording checks. It never opens cluster evidence,
signals, training caches or checkpoints. It leaves all cards untouched.

## Reading the table

- Gain and interval are percentage points of held-out top-1 accuracy,
  signal minus timing-only. The [paired protocol](plan.md) uses 2,000
  draws at seed 0. Ambiguity uses the unrounded lower endpoint. A YES
  or an archived policy control failure remains visible on a complete
  report. The policy controls test a different question.
- The 13 policy rows share five EMG decoder comparisons. The KT
  in-vocabulary row checks the historical denominator with the same
  hits. Toronto evaluates repeated placements in composed sentences.
  Matching old policy cards does not establish identical GPU and CPU
  decoder predictions.
- EEG and the three synchronous MEG comparisons stand alone. The MEG
  selection row gives the real choice first and the noise choice second.
  The CPU rerun has its own accuracy and mismatch flags. Never attach
  its gain to the old GPU model, a language model or an asynchronous
  card. Historical signal identity remains unverified.

To test only the generated fixtures, use the environment and `$d` above.

~~~powershell
$scratch = Join-Path $env:TEMP ('p615-' + [guid]::NewGuid().ToString('N').Substring(0,8))
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q "$d/test_card_report.py" --basetemp $scratch
~~~
