# E vs R at 12 sentences per session, more seeds (follow-up to P15-54): how to run it

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
$Scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
```

**Status: done (2026-12-03). Results: [results.md](results.md) (primary label E-inconclusive-noread).** The pre-registration is [plan.md](plan.md) (`d7b699b`, frozen). [amendment-1.md](amendment-1.md) (before any GPU run) records the runner details where the plan is not exact. The user approved the GPU run on 2026-11-28. It starts only after the E2 job ends, through the GPU queue (`tools/gpu_queue/queue.json`, entry `p15-70-emg-seeds`, `approved` set by the orchestrator).

| file | what it does |
|---|---|
| `plan.md` | the pre-registration: question, two groups (fresh test sessions F with 12 seeds, reused P15-54 test sessions O with 8 seeds), arms R / E / E0, controls C2(E), C2(R), C1, rules, outcome table, GPU estimate (about 7.6 GPU h expected, 9.1 h with allowances) |
| `emg_seeds_rules.py` | the pre-registered rules as pure functions: session roles, the N-seed verdict, the outcome labels |
| `emgseeds.py` | the runner: a thin wrapper over the P15-54 runner (`../2026-11-25-f3-small-data-falcon/f3s.py`, imported unchanged) |
| `config.json` | an overlay on the P15-54 config: output folder, LR, caps, smoke stand-in sessions |
| `launch.py` | starts `emgseeds.py all` detached, with no visible window, with `python -I` |
| `test_emg_seeds_rules.py`, `test_emgseeds.py` | CPU tests (no data, no GPU) |
| `results/session_roles.json` | stage 0: group roles, counts, train-pool facts (no neural value, no text) |

CPU tests (no data, no GPU):
```powershell
$env:CUDA_VISIBLE_DEVICES="-1"; $env:HIP_VISIBLE_DEVICES="-1"; C:\venvs\fidetype-rocm\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments\2026-11-28-f3-emg-vs-scratch-seeds
```

Arms E and E0 use a research-only checkpoint (emg2qwerty-derived, CC BY-NC-SA 4.0). Their weights stay on the local machine and cannot ship.

## Deviations and limits of the completed run

- The budget estimate allowed for about seven conditional C2 pairs. The registered margin triggered nine pairs, adding 18 deranged-label runs to the 100 planned slots. The job used 8.80 of the 11 allowed GPU hours. [Run counts](results.md#4-compute)
- The historical summary's `stability_rules._comment` cites `amendment-2.md` from the parent experiment. Plan B specifies the inherited S1–S4 rules in section 6.1. [Plan](plan.md)
- On resume, the runner repeated the C2 trigger message for group F’s E seeds 43 and 44 and R seed 44. The saved counts show that each conditional run executed once. [Results, section 7](results.md#7-deviations-and-open-points)
- Group F’s E0 seed 51 had test character error rate 0.367 and a paired gain of +0.334 over R. Plan B ran deranged-label controls for E and R only. This leaves the signal contribution to that E0 result unresolved. The next plan that uses E0 must include its own C2 control or explain the omission before the run. [Results, section 6](results.md#6-exploratory-notes-not-pre-registered)

## Stages
```
prep (CPU, done) -> gate: results/session_roles.json committed and on origin/main (exit code 4 until then)
  -> group F: seeds 40-51 x (R, E, E0, E-d, R-d) + conditional C2 pairs     [group-F cap 6 GPU h -> group O starts]
  -> group O: seeds 40-47 x (R, E, E0, E-d, R-d) + conditional C2 pairs     [total cap 11 GPU h]
  -> summary.json + results/summary.json (aggregates only)
```
All outputs go to `$BciData\derived\f3-emg-seeds`. The runner refuses any other folder under `derived`. The cache holds sentence texts, so never commit it.

## Commands (PowerShell, from the repo root)
Start only when no other GPU job runs (the GPU queue checks this).

Launch (hidden window, detached; it resumes if a checkpoint exists):
```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-emg-vs-scratch-seeds\launch.py
```
Check:
```powershell
Get-Content "$BciData\derived\f3-emg-seeds\run.log" -Tail 20
Get-Process -Id (Get-Content "$BciData\derived\f3-emg-seeds\run.pid") -ErrorAction SilentlyContinue
Get-Content "$BciData\derived\f3-emg-seeds\gpu_clock.json"
```
Stop (clean: the job saves `latest.pt` after the current step and exits with code 3):
```powershell
New-Item -ItemType File "$BciData\derived\f3-emg-seeds\stop"
```
Resume:
```powershell
Remove-Item "$BciData\derived\f3-emg-seeds\stop"
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-emg-vs-scratch-seeds\launch.py
```
Exit codes: 0 done (or cap; `DONE` exists), 2 refused, 3 paused (stop / pause file), 4 waiting at the gate, 5 data stop. Status files: `DONE`, `FAILED` (error; the launcher renames it to `FAILED.prev`), `STOPPED` (data stop), `run.pid`, `run.out`, `run.log`.

## Checkpoints
Every run writes `latest.pt` every 4 min and at a stop; a re-launch resumes at that step (batches depend on the step index only, so a resume is exact). A finished run (`DONE.json`) is skipped. A hard stop loses at most 4 min.

## CPU dry run (scratch folder, never the result folder)
```powershell
$env:CUDA_VISIBLE_DEVICES="-1"; $env:HIP_VISIBLE_DEVICES="-1"
C:\venvs\fidetype-rocm\Scripts\python.exe experiments\2026-11-28-f3-emg-vs-scratch-seeds\launch.py smoke --out "$Scratch"
```
It builds a cache of the 5 stand-in sessions only (amendment 1, point 9: no test session of Plan B or of the sister plan), then runs every slot of 2 + 1 seeds with 3 steps on the CPU, no gate. It writes nothing into `results/`. Smoke numbers are not results.
