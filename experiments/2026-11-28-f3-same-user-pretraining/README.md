# Same-user pretraining with controls (follow-up to P15-54): how to run it

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
$Scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
```

The pre-registration is [plan.md](plan.md) (commit `d7b699b`, frozen). [amendment-1.md](amendment-1.md) (before any GPU run) records the runner choices where the plan is not exact. The user approved the GPU run on 2026-11-28. It starts only after the E2 job ends (GPU queue entry `f3-same-user`, `"approved": false` until the queue owner sets it). No result exists yet.

| file | what it does |
|---|---|
| `plan.md` | the pre-registration: question, two tracks (fresh test sessions F, reused P15-54 test sessions O), arms R / P / PD, controls C2, C2\*, C1, rules, outcome table, GPU estimate (about 14.4 GPU h expected, 17.0 h with allowances) |
| `same_user_rules.py` | the pre-registered rules as pure functions: session roles (time-ordered), the N-seed verdict, the outcome labels (frozen) |
| `test_same_user_rules.py` | CPU tests of the rules |
| `f3su.py` | the runner: a thin wrapper over the P15-54 runner `../2026-11-25-f3-small-data-falcon/f3s.py` (imported, unchanged) |
| `config.json` | the plan values in one place (the CPU test checks the shared values against the P15-54 config) |
| `launch.py` | starts `f3su.py all` detached, with no visible window, with `python -I`; refuses while another GPU job of the queue guard list runs; writes `viewer.json` once (live training viewer) |
| `test_f3su.py` | CPU tests of the runner (synthetic data): roles, time order, run order, PD derangement, C2 trigger, labels, caps, gates, and an end-to-end run with an exact stop / resume |
| `results/session_roles.json` | stage 0 output (committed; gate 0) |

## Stages
```
prep (CPU) -> gate 0: results/session_roles.json committed and pushed
  -> pretraining P-F, PD-F, P-O, PD-O (10,000 steps each, source sessions only)
  -> pretrain.json; any pretraining run that did not train (S2) -> exit 5 (STOPPED; new amendment needed)
  -> gate 1: results/pretrain.json committed and pushed (exit code 4 until then)
  -> track F: seeds 30-34 x budgets 12, 3 x (R, P, PD, R-d, P-d, PD-d) (+ conditional C2 pairs)   [track-F cap 8 h]
  -> track O: seeds 30-34 x budgets 24, 12, 3 x the same 6 run types                             [total cap 20 h]
  -> summary.json + results/summary.json (aggregates only)
```
All outputs go to `$BciData\derived\f3-same-user`. The runner refuses any other folder under `derived`. The cache holds sentence texts, so never commit it. Every source session is strictly earlier than every test session of its track; the runner checks this in stage 0, before each pretraining and before each P or PD target run.

GPU estimate (plan 11, 0.344 s per step all-in from P15-54): 14.4 GPU h expected, 17.0 h with the C2 and re-seed allowances; track F about 6.6 h with allowances (cap 8 h); total cap 20 h.

## Commands (PowerShell, from the repo root)
Start only when no other GPU job runs (the E2 job first). Through the GPU queue: set `"approved": true` on the `f3-same-user` entry of `tools/gpu_queue/queue.json`, commit and push, and the next `tick` starts it.

Launch by hand (hidden window, detached; it resumes if a checkpoint exists):
```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-same-user-pretraining\launch.py
```
Check:
```powershell
Get-Content "$BciData\derived\f3-same-user\run.log" -Tail 20
Get-Process -Id (Get-Content "$BciData\derived\f3-same-user\run.pid") -ErrorAction SilentlyContinue
Get-Content "$BciData\derived\f3-same-user\gpu_clock.json"
```
Stop (clean: the job saves `latest.pt` after the current step and exits with code 3):
```powershell
New-Item -ItemType File "$BciData\derived\f3-same-user\stop"
```
Resume:
```powershell
Remove-Item "$BciData\derived\f3-same-user\stop"
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-same-user-pretraining\launch.py
```
After exit code 4 (`run.log`: "[gate] ... waits"): commit and push the named file under `results/`, then launch again (through the queue: `gpu_queue.py requeue f3-same-user --note "..."`).

Status files: `DONE` (finished or total cap), `FAILED` (error; the launcher renames it to `FAILED.prev`), `STOPPED` (data stop or pretraining stop, exit code 5), `run.pid`, `run.out`, `launcher.log`. Exit codes: 0 done / 2 refused / 3 paused / 4 gate / 5 data stop.

## Checkpoints
Every training part writes `latest.pt` every 4 min and at a stop; a re-launch resumes at that step (batches depend on the step index only, so a resume is exact). A finished run (`DONE.json`) is skipped. A hard stop loses at most 4 min.

## Tests and dry run (CPU, never the result folder)
```powershell
$env:CUDA_VISIBLE_DEVICES="-1"; $env:HIP_VISIBLE_DEVICES="-1"   # an empty value does not hide the GPU here
C:\venvs\fidetype-rocm\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments\2026-11-28-f3-same-user-pretraining
C:\venvs\fidetype-rocm\Scripts\python.exe -I -B experiments\2026-11-28-f3-same-user-pretraining\f3su.py smoke --out "$Scratch" --device cpu --smoke-crop 100 --smoke-max-frames 400 --smoke-c2-band 10
```
The smoke run reads the real H2 files but trains and decodes only on **source** sessions (stand-in tracks; it raises if a real test session would be a target). Tiny settings: 6 pretraining steps, 4 target steps, seed 30 only, no gates. `--smoke-c2-band 10` runs every conditional C2 pair. `--smoke-stop-after N` writes the stop file after N optimiser steps (stop / resume proof). Smoke numbers are not results.
