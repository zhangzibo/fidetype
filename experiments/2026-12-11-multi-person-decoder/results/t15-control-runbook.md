> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../../README.md).

# P19-11 T15 control: runbook

- Plan: [p19-11-t15-control-preregistration.md](../p19-11-t15-control-preregistration.md) (frozen; section 12 = the accepted C5 amendment).
- Runner: [t15_control.py](../t15_control.py). Configuration: [config-t15-control.json](../config-t15-control.json). Tests: [test_t15_control.py](../test_t15_control.py).
- Kind: CPU only (`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`; the runner sets them itself). No GPU queue entry.
- Amendment 1 (check 3, 2026-12-13, owner decision D-41): [amendment-1.md](../../2026-12-13-p19-11-t15-control-repro-amendment/amendment-1.md), with the [diagnosis](../../2026-12-13-p19-11-t15-control-repro-amendment/diagnosis.md). The config pins its SHA-256; the runner refuses to start (exit 2) if the file or its sidecar differs. An item is reproduced if its top-1 text and offered list equal the HX0 log; the 2e-3 s_1 bound applies to reproduced items; flips count against the 1 % budget (34 of 3,433 per seed).
- First run: `D:\bci-data\derived\p19-11-t15-control` stopped with C-X at S31, seed 2 (one GPU-vs-CPU n-best flip). That folder is the fault record. Do not write to it, delete it or resume it. The rerun starts from the beginning in `D:\bci-data\derived\p19-11-t15-control-r2`.
- Preconditions (plan section 9): the runner, its tests and this file are committed, and an independent code review passes. Do not launch before that.

## Launch (detached)

Run from the repo root in PowerShell. The `launch` command starts `run` as a detached process (no window, own process group, break-away from the caller's job). The process survives the end of the shell and of a 10-minute tool timeout.

```powershell
& C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-multi-person-decoder\t15_control.py launch
```

After `launch` returns, confirm that the job survives the caller:

1. `launcher.log` in the output folder ends with `breakaway=True`. With `breakaway=False` the child can stop when the calling tool's job closes.
2. Wait until the calling tool call has ended, then check that `run.log` still grows (the first lines are the checks, then `timing:` after about 5 minutes).

If either check fails, stop any child that is left, then use the fallback below or a Windows Task Scheduler task with the same command.

Fallback, if `launch` cannot start the child:

```powershell
$env:OMP_NUM_THREADS='1'; $env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
New-Item -ItemType Directory -Force D:\bci-data\derived\p19-11-t15-control-r2 | Out-Null
Start-Process -FilePath C:\venvs\fidetype-rocm\Scripts\python.exe -WindowStyle Hidden -WorkingDirectory (Get-Location) -ArgumentList '-I','-u','experiments\2026-12-11-multi-person-decoder\t15_control.py','run' -RedirectStandardOutput D:\bci-data\derived\p19-11-t15-control-r2\run.out -RedirectStandardError D:\bci-data\derived\p19-11-t15-control-r2\run.err
```

The output folder is `<bci-data>/derived/p19-11-t15-control-r2/` (here `D:\bci-data\derived\p19-11-t15-control-r2`). The runner refuses any other output folder for a full run.

## Check, stop, resume

| Action | Command or file |
|---|---|
| Progress | `Get-Content D:\bci-data\derived\p19-11-t15-control-r2\run.log -Tail 20` (one line per session) |
| Running? | `tasklist /FI "PID eq <pid in run.pid>"` |
| CPU time used | `clock.json` (`used_s`; cap 24 h = 86,400 s). Saved and checked at each session boundary: a kill loses at most the time since the last save (about one session, about 20 min), and the cap can be passed by at most one session. |
| Stop | Create the file `stop` (or `pause`) in the output folder. The runner stops at the next session boundary (exit 3). |
| Resume | Delete `stop`, then launch again. The runner resumes from the pickle that `s<seed>/state.json` names (`state-NNNNN.pkl`) after it checks its SHA-256. A kill between the two writes leaves the previous pair intact. |
| Finished | `DONE` (control label inside), `FAULT` (C-X), or `CAP` (24 h cap). `summary.json` holds the aggregates. |

## Outputs

| File | Content |
|---|---|
| `results/p19-11-t15-control.json` (repo) | The aggregate summary: per seed guard counts, bounds, label, coverage floor, gate, block rule, calibration, WER, reproduction check, secondary layouts (s1; s2 = the registered pool removal, 329 / 296; s2_trained_on = descriptive, 297 / 284); the control label. No text, no item ids. |
| `<out>/summary.json` | The same summary. |
| `<out>/timing.json` | The 50-item timing of plan section 9 and the projection. |

## Cost

The 50-item timing comes first and is in `timing.json`. Trial timings on 2026-12-13 (one CPU thread) gave 4.9 s per item (50 items; 240 s decode, 5 s for both guard views) and 5.8 s per item (the review smoke). Projection: 8,486 decodes, about 12-14 h (use about 13.7 h); cap 24 h. The decode is the main cost. The run's own figure is in `timing.json`.
