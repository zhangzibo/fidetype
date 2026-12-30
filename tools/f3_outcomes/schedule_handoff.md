# Generated source-to-target handoff

Run [the opt-in check](check_schedule_handoff.py) from the repository root.
Set `P1567_CPU` to the existing isolated package directory containing CPU Torch
2.9.1. The system temporary directory must be private and outside the repository.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
.venv\Scripts\python.exe -I -B -c "import os, sys, runpy; sys.path.insert(0, os.environ['P1567_CPU']); import torch; torch.set_num_threads(1); torch.set_num_interop_threads(1); assert torch.__version__ == '2.9.1+cpu'; runpy.run_path('tools/f3_outcomes/check_schedule_handoff.py', run_name='__main__')"
```

The [source fixture](check_source_run.py) calls `source_run.run` at a synthetic
29,999-update checkpoint. It runs the last update on two generated 16-frame
windows, reloads the saved tensors and checks the aggregate against a generated
confirmation. The fixture uses one causal block on each side and keeps the
512-wide trunk and original ring dimensions required for transfer.

Only a ready result supplies `result.handoff` to `target_run.run`. Pass
`result.receipt["source_sha256"]` as the source identity. This digest covers the
source snapshot and differs from the private file checksum. The caller must
bind it to the confirmed receipt before starting scratch work. R takes no
source tensors, so the initializer checks the source pin only on E0 and E.

R starts with empty history. Separate E0 and E cases seed the earlier results
for that budget and seed. Each runs a genuine first optimizer update and
checks every starting tensor against the saved source or matched scratch
model. Simulated time crosses the 24-hour cap only when the target retains
the source time, including confirmation after the last save. The incomplete
attempt earns no credit. A stale source pin blocks E0 before the update.
Stopping before the final source update returns exit 3 without a handoff.

These checks cover [plan §§2–6](../../experiments/2026-12-16-f3-session-emg/plan.md)
on generated inputs only. They establish no recording provenance, full-depth
fit, durable pin custody, independent commitment or approval for execution.
