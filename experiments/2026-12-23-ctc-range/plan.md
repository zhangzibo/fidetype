---
title: Exact CTC and secondary beam finalization in streaming replay
type: experiment
task: P11-31
updated: 2026-12-23
---

# Second prospective comparison

Base `859cddbe`. Review and commit the plan, runner, native implementation and generated checks before any measured replay. This is a separate offline CPU experiment. Never open or reuse a previous timing receipt. Keep all outputs private.

## Fixed comparison

Can exact CTC rescoring and omission of unused secondary beam confidence calculations together reduce the final decision cost while preserving the guard? Run one fresh pair in fixed order with [run_range.py](run_range.py). Each arm starts in a separate process with fresh caches. The same order of inputs supports a paired comparison. Machine drift can affect the comparison. The design cannot isolate the causal contribution of each change.

1. **stream** uses the [frozen stream arm](../2026-12-16-confidence-cost/run.py), its full secondary finalization and the original [batched CTC recurrence](../2026-11-20-p11-14-emg-lm-confidence/run.py).
2. **fast** uses [range_ctc.ctc_logliks](range_ctc.py) with blank zero and the [CPU kernel](range_ctc.c). Include all preparation, dispatch and exact fallback inside the CTC clock. Only the no-LM incremental secondary beam uses `frame_only=True, confidence="frame"`. Keep alignment disabled. This omits the n-best marginal computation. The caller uses only ordered text and acoustic log probability. No runtime choice between implementations.

Use the [frozen inputs, isolation and quality checks](../2026-12-23-fast-ctc/run_fast.py) by reference. Preserve the P11-09 split, evaluation order, every feature slice, L-FL learned model and guard, gate, vocabulary, LM, lexicon and all three archived decision arrays. Require the original input checks before each attempt. Keep fresh sessions per window, stream the primary FL beam of width eight and the secondary vector beam of width 64 on the identical normalized rows in chunks of four. Retain the original search, merging, sequence union, score features, caches, thresholds and selection. No tuning or training.

## Clocks and audits

Warm up on the first 20 real windows. Then measure all 1,221 real windows and replay the same number each of shuffled and zero controls. Exclude warm-up and controls from timing summaries. Use the frozen front-end cost model and saved decision inputs. The continuous D interval begins before front-end work on the final one to four frames and ends after guard return. Pool all earlier four-frame pushes through both beams for the chunk metric. Keep every component and per-window sum from the frozen runner. Report active and total counts, median, linear p95 and maximum in milliseconds, with zero cost for skipped paths. Never add percentiles.

For every window, including warm-up and controls, require exactly one secondary finalization and CTC call for an active analysis and none for a skipped analysis. After all clocks close, perform both checks below. The extra work can influence the next window's cache state. Neither check supplies a decision.

- Finalize the same streamed no-LM beam state in the opposite mode. Share the search state and input chunks, clear the final-result cache and alignment memo on the copy, and perform no new pushes. Compare the full ordered pair lists including length, exact text and binary64 acoustic value via `float.hex()`. Require zero mismatched calls. Record call, pair and mismatch counts by input kind. Require the ordered digests of both modes to match within and across arms.
- Run the opposite CTC implementation on every identical ordered score set. Apply the [registered numerical checks](../2026-12-23-fast-ctc/plan.md) to every output. Require equal shapes and binary64 dtype, finite absolute differences at most 1e-8 with no relative allowance, or matching negative infinity. Reject NaN and positive infinity. Report counts, matching impossible paths, violations and largest finite absolute error by kind. Require the ordered inputs, sequence sets, each implementation's own output bytes and aggregate score audits to reproduce across processes.

Require identical ordered discrete decisions between processes. Require zero disagreements with the frozen real and control arrays on action, returned text, completion flag, committed word count, gate and intended top choice. Require finite top probability within 1e-3. Apply the unchanged calibration, commit and wrong-count checks, wrong rate limit, zero control commits and certified safe WPM v0.1 retention tests in the [original summarizer](../2026-12-16-confidence-cost/run.py). Preserve the original user bootstrap with 2,000 draws and seed zero. Report the estimate and interval privately.

## Prospective decisions

Report both arms' D p95 against 50 ms and chunk p95 against 40 ms, separately and together. Equality passes a budget. Report signed excess over each limit and candidate minus reference p95 differences for D, chunk, CTC and secondary finalization (`callback_beam`). Require complete clean evidence, both quality checks, all numerical and decision checks, exact beam agreement and strictly lower CTC p95 for a verified scorer speedup. End-to-end success also requires strictly lower D p95 and both candidate budgets. A tie fails a speed claim. Report a quantified miss even if scoring is faster. Keep a deadline miss open as a performance gap. Keep a complete negative result. Never retry based on agreement, quality or speed. Make no deployment claim.

## Operator procedure

Use the reference Windows Ryzen 7 9800X3D host and the reviewed local CPU build. No automatic build or download. From the repository root, check the CLI and generated cases. A skipped native test blocks launch. Also require the scorer's independent generated checks.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$py='.venv\Scripts\python.exe'
$dir='experiments/2026-12-23-ctc-range'
$state=Join-Path $env:TEMP 'ctc-range-p11-31'
$scratch=Join-Path $env:TEMP ('range-tests-'+[guid]::NewGuid().ToString('N'))
& $py -I -B "$dir/run_range.py" --help
if ($LASTEXITCODE) { throw 'CLI failed' }
& $py -I -B -m pytest --noconftest -p no:cacheprovider --basetemp $scratch -q -rs "$dir/test_run_range.py" "$dir/test_range_ctc.py"
if ($LASTEXITCODE) { throw 'Generated checks failed' }
```

Only after review, commit and approval, use the same environment for this separate supervisor.

```powershell
$log=Join-Path $env:TEMP ('range-supervisor-'+[guid]::NewGuid().ToString('N'))
$job=Start-Process -FilePath $py -WindowStyle Hidden -PassThru -WorkingDirectory (Get-Location).Path -ArgumentList @('-I','-B',"$dir/run_range.py",'--run') -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id
```

Use the default registry, timing lock, four pinned physical cores, one thread, above-normal priority and keep-awake. Before each attempt require no other registered job or timing owner and all-CPU load strictly below 25% over 20 seconds. Wait 40 seconds after a busy sample. Bound admission to ten minutes. Unknown load or a conflict stops the supervisor. Monitor the registry every second and bound each isolated process tree to 3,600 seconds. Require review after a hard timeout or conflict.

Keep the first complete clean attempt per arm. Require foreign load below 5% on the timing cores and idle sibling load below 20%. Allow one repeat per arm only for documented load contamination. Preserve all attempts. Bind the plan, code, DLL, runtime and supporting input metadata across attempts. File sizes and timestamps detect changes without authenticating private files. Stop on changed method, partial or malformed receipts, unexpected exit or two contaminated attempts. Every completed arm must record a bootstrap interval with exactly two finite numeric endpoints in nondecreasing order.

Before launching, check both arms for consecutive attempt directories starting at one. Stop on gaps, attempts after a clean result or candidate history without a clean reference. Never fill a missing attempt. A stopped attempt requires matching admission, worker start and STOP markers, the row log (possibly empty) and the exact worker command with exit 3. Verify the timing class, lock, job object, host, core assignment, affinity, priority, load record and wall limit. Reject conflicting summary, audit or completion files. A confirmed stop preserves prior contamination history and contributes no timing observations.

Check `Get-Content "$log.out","$log.err" -Tail 10` and `Get-ChildItem $state`. Request a window-boundary stop with `New-Item -ItemType File -Path "$state/STOP"`. Wait for exit. On authorized resumption archive the supervisor flag with `Rename-Item -LiteralPath "$state/STOP" -NewName ("STOP-"+[guid]::NewGuid())`. Repeat the launch block after a quiet timeout or confirmed stop. Require a worker STOP receipt with exit 3 and no arm summary before repeating an interrupted arm from warm-up. Preserve attempt flags, stale RUNNING markers and partial evidence for review. Keep receipts, logs, timing rows, digests and `comparison.json` under the separate TEMP location. Never publish private or derived results.
