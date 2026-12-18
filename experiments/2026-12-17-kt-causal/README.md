# KT-sEMG full-run decoder and v0.2 scoring

Engineering draft for P14-13. Generated checks only. There is no benchmark result, conformance finding, registration or approval to run a study here.

## Generated checks

From the repository root in PowerShell, use the CPU environment below. The integration tests create small CSVs, key logs, an LDA card and a matching synthetic split. They exercise the CLI entry point, [decoder](decode.py), submission writer and normal [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py). They reduce the bootstrap count for tests only.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$d='experiments/2026-12-17-kt-causal'
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q "$d/test_score.py" --basetemp (Join-Path $env:TEMP ('kt-score-'+[guid]::NewGuid()))
```

## Local interface

The following syntax uses placeholders. Supply a complete local KT directory, a **new private output directory outside the checkout**, a live KeyWindowModel card and its weights, and either an onset JSON file or `envelope`. Use an independently checked list of run IDs for each detector roster. Never substitute guesses for unknown history.

```powershell
.venv\Scripts\python.exe -I -B "$d/score.py" $data $out --model $card --onset $detector --detector-fit $fitRuns --detector-tune $tuneRuns
```

- Each roster is a space-separated sequence of IDs such as `run1`. For an envelope detector with no fit, supply the empty option explicitly as `--detector-fit --detector-tune $tuneRuns`. A linear detector requires fit runs. Tuning history must be nonempty. If the history is unavailable, stop.
- Before reading signals, the CLI matches CSV names to the public v0.2 run hashes. It calls `decode.check_split` on the resulting train, calibration and test partitions, the card's `training.model_runs` and the declared detector rosters. Fits must be on training runs. Tuning may use training or calibration runs. The historical onset work used calibration for tuning. Its segment-end information and guard are excluded here.
- This checks declarations only. Independently verify the model, scaler, detector and all selection records against their actual assets. Confirm the raw files separately. The track fingerprint uses CSV size and a key-log digest, so it cannot detect a same-size signal substitution. Keep inputs unchanged throughout scoring. This CLI does not train, tune or certify assets.
- The output contains private per-burst submission rows in `submission/` and a local `report.json` with the normal score card, declared run IDs and counts outside scored intervals. Keep both local. Exit 0 means the scorer's controls passed, 1 means they failed or were incomplete, and 2 means invalid inputs or scoring failure. Use a fresh output directory after any failure.

## Inference and scoring boundary

1. For every test run, call the decoder separately on raw EMG, shuffled EMG and zeros. The shuffle permutes complete 32-channel rows across the full recording with NumPy seed 0 reset per run. Zeros have the same shape as the signal. Each pass starts at sample zero with fresh detector and scaler state. No key files, run start times, burst boundaries or desired key counts enter inference. Warm-up occurs once per pass. The detector can estimate an earlier onset after seeing a peak and must wait for the full feature window. An onset is not an output availability time.
2. After **all** runs and controls finish, verify the local units against the pinned split. The adapter aligns each recording clock using the start file, key log and signal duration. Use official test bursts (at least five keys, split at gaps over two seconds). For this draft, assign detections in `[first key - 0.25 s, last key + 0.25 s)` to each burst. This fixed scoring choice needs review before evaluation. The intervals cannot overlap. Keep repeated and extra detections. Count detections outside the intervals separately for each input. The burst score excludes those detections and cannot measure all false activations in idle periods.
3. Commit the sequence of per-detection top-1 key codes, or abstain with an empty prediction when no detector fires. Retain every scored burst on all three inputs. Silence incurs deletion errors. There is no learned guard or risk guarantee. The scorer uses the official key references and durations, run-level resampling, paired error gaps for both controls, and the zero-input commit check. Identical silent outputs fail the gap checks.
4. This is an offline burst score for one typist. JSONL rows do not establish stream conformance. The separate decoder timing-only control, authenticated training overlap evidence, live latency and continuous-use safety evidence are absent. No board entry is created.
