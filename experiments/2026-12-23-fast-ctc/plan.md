---
title: Exact CTC rescoring in the streaming EMG guard
type: experiment
task: P11-31
updated: 2026-12-23
---

# Faster exact CTC rescoring in the streaming EMG guard

Prospective registration, 2026-12-23, source base `b7373df0`. Independent review of the harness, native implementation and build, followed by the parent registration commit and release of the CPU slot, precedes any real preflight, scoring or timing. Generated tests only before those gates. No network, downloads, GPU, fitting, selection or edits to earlier runs. The emg2qwerty replay is research only under CC BY-NC-SA 4.0. It tests reproduction on known windows. It cannot establish generalization or live deployment performance.

## Question and fixed arms

Can an exact shared-prefix CTC forward pass reduce rescoring and end-of-window cost while keeping the frozen confidence decisions? The [earlier measurement](../2026-12-16-confidence-cost/results.md) is historical context only. Its 176.564 ms decision p95 and 135.208 ms rescoring p95 never supply the baseline or determine which run to retain.

Use [run_fast.py](run_fast.py) and the frozen [streaming pipeline](../2026-12-16-confidence-cost/run.py) from [P11-15](../2026-12-16-confidence-cost/plan.md). Run a paired replay in two fresh processes, **stream** first and **fast** second. Keep the same ordered windows, clocks and controls. Separate processes avoid sharing learned or decoder state and LM caches. Fixed order leaves possible machine drift. This is one descriptive pair.

- **stream** uses the unmodified batched binary64 [P11-14 CTC scorer](../2026-11-20-p11-14-emg-lm-confidence/run.py).
- **fast** uses [fast_ctc.ctc_logliks](fast_ctc.py) with blank index zero, the reviewed single-thread [native implementation](fast_ctc.c), and the same entire ordered list of sequences. Include all data preparation, dispatch and fallback in the scorer clock. No pruning, memoized hypotheses, changed beam width, candidate search or threshold changes.

Both arms use the original eight-user, 1,221-window P11-09 evaluation order, split digest `889054516bbeb637`, and ordered units in the archived L-FL decisions. Require the P11-11 LM and lexicon, P11-12 gate, P11-14 learned model digest `c71fc7ed44fa` and guard `tcfg-2351fc8f1e60b9e7`. Use the original input and feature slice checks. Verify all three saved decision arrays. The supervisor binds historical entry points, source files, build digest, runtime and supporting file metadata across attempts. File sizes and timestamps detect drift but do not independently authenticate private inputs.

## Timing and verification

Use the complete original stream arm for both processes. Warm up on the first 20 real windows and exclude those observations from timing. Measure all 1,221 real windows, then replay all 1,221 time-shuffled and 1,221 zero-input controls outside the reported timing. Start a fresh CRT, guard session, width-8 FL beam and no-LM width-64 beam per window. Keep the per-string caches. Both beams receive the same normalized guard rows in four-frame chunks. Check equality with the callback input. Keep the no-signal and OOV gates, intended-text merge, full unique sequence union, ten features, learned confidence and guard. Each process uses the saved log probabilities for decisions. As in P11-15, feature extraction on a fixed generated block and streaming u0 CRT work on corresponding session features estimate front-end cost.

- The continuous decision span D starts before front-end work on the last 1–4 frames and ends after guard return. It includes both final pushes, gating, beam finalization and the complete decision. Pool every nonfinal four-frame push through both beams for the chunk metric. Report D, chunk, CTC and all original component spans and per-window sums in ms, with active and total counts, median, linear p95 and maximum. Skipped paths cost zero. Never add percentiles.
- Both arms retain the arguments and returned vector from the timed call. After the window clocks stop, run the other scorer once on that same set. Include all scored sets, including warm-up and both controls. Require exactly one call for an analysis with status `ok`, none otherwise. Check the full output shape, binary64 dtype, order and set size. Report sets, sequence counts, matching impossible scores, largest finite absolute difference and number of violations by input kind. Require absolute log-likelihood difference ≤ 1e−8 per finite pair, no relative slack, and allow negative infinity only in matching positions. NaN, positive infinity and other mismatches fail. No shadow result enters a decision. Both processes perform one call of each scorer per scored set, in opposite order. That work can influence subsequent cache state.
- Compare aggregate ordered digests of scored inputs, candidate sets and each implementation's own outputs across processes. Each implementation must reproduce its own bytes and the two audits must agree. The implementations may differ within the registered tolerance. Compare a separate ordered digest of decisions across arms. Require zero mismatches to the archive on action, returned text, complete flag, committed word count, gate, intended top and finite top probability within 1e−3 on all three evaluation arrays. The decision digest covers the discrete fields. No raw scores, hypotheses or decision text go to disk.
- Each arm must reproduce feasible and passing frozen calibration controls, zero commits on both evaluation controls, 285 real commits, 52 wrong and ≤ 5% wrong over all prompts. Recompute certified complete-sentence safe WPM v0.1 using the original user bootstrap, 2,000 draws, seed 0. Require a positive point rounding to 6.80 and in [4.486023165888807, 9.630032216474465]. Report its interval. No new calibration draws.

## Decision and completion

For each arm report D p95 ≤ 50 ms and chunk p95 ≤ 40 ms separately and jointly, including signed p95 minus each budget. Report fast minus stream p95 for D, chunk and CTC, regardless of quality. A verified speedup requires both arms' quality, cross-arm discrete agreement, complete numerical agreement and strictly lower CTC p95. Complete the speed measurement with a verified speedup and both arms' costs and verdicts. A quantified deadline miss leaves a performance gap. End-to-end success additionally requires strictly lower D p95 and both fast budgets. A tie fails the corresponding speed claim. Report a completed negative result without changing the criteria. Unverified agreement or no scorer speedup leaves the optimization open. Missing, partial, inconsistent or unclean evidence cannot establish a result.

## Operation

Use the reference Windows Ryzen 7 9800X3D machine. Reserve the CPU slot with no other registered job. Follow [BUILD.md](BUILD.md) for the reviewed local binary. The harness never builds on demand. From the repository root set the environment below. Run the generated checks first. A skipped native test is insufficient for launch.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$py='.venv\Scripts\python.exe'
$dir='experiments/2026-12-23-fast-ctc'
$state=Join-Path $env:TEMP 'fast-ctc-p11-31'
$scratch=Join-Path $env:TEMP ('fast-ctc-tests-'+[guid]::NewGuid().ToString('N'))
& $py -I -B -m pytest -q --noconftest -p no:cacheprovider --basetemp $scratch "$dir/test_run_fast.py" "$dir/test_fast_ctc.py"
```

Only after approval, review and commit, start the bounded supervisor in the same environment.

```powershell
$log=Join-Path $env:TEMP ('fast-ctc-supervisor-'+[guid]::NewGuid().ToString('N'))
$job=Start-Process -FilePath $py -WindowStyle Hidden -PassThru -WorkingDirectory (Get-Location).Path -ArgumentList @('-I','-B',"$dir/run_fast.py",'--run') -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id
```

Use the default isolation registry, timing class, one thread, four pinned physical cores, above-normal priority, timing lock and keep-awake. Before each attempt run the original [input and quiet checks](../2026-12-16-confidence-cost/launch.py). Require a valid all-CPU load sample strictly below 25% over 20 seconds and no other registered job or timing owner. Wait 40 seconds after busy samples, up to ten minutes per admission. Unknown load or conflicts stop work. The supervisor checks the job registry every second and limits each isolated process tree to 3,600 seconds using a private Windows job. A hard timeout or conflict stops the attempt and requires review.

Keep the first complete clean attempt per arm. Require a valid isolation receipt, other load on timing cores below 5% and sibling load below 20%. Allow one fresh repeat per arm only for documented load contamination. Preserve every attempt. Never pool attempts or select on accuracy or speed. Two contaminated attempts, unexpected exit, partial receipt or binding change stop the comparison.

Check `Get-Content "$log.out","$log.err" -Tail 10` and `Get-ChildItem $state`. To request a window-boundary stop use `New-Item -ItemType File -Path "$state/STOP"`. Wait for exit. After authorization archive that flag with `Rename-Item -LiteralPath "$state/STOP" -NewName ("STOP-"+[guid]::NewGuid())`. Repeat the launch block after a quiet timeout or confirmed stop. Only a worker stop receipt with exit 3 and no arm summary permits starting an interrupted arm again from warm-up. Leave all attempt STOP files, receipts and stale RUNNING markers for review. Never restart a partial clock series in place.

Keep private timing rows, flags, logs, receipts, aggregate traces and `comparison.json` under TEMP. No writes to earlier outputs. Only aggregate timing, agreement, controls, quality and isolation conditions may appear in results. No participant records, paths, traces or model files in Git.
