# Generated target checkpoint recovery

This opt-in CPU check exercises [the target schedule](target_run.py) and
[private storage](target_store.py) under [plan §6](../../experiments/2026-12-16-f3-session-emg/plan.md#6-execution-gates-limits-and-reporting).
It uses invented evidence for 87 completed slots, tiny generated trials and
synthetic optimizer state near the last update. It grants no data access or
execution approval.

## Run from the repository root

Set `P1567_CPU` in the calling shell to the existing isolated package directory
containing CPU Torch 2.9.1. Use a private system temporary directory outside the
repository. The check uses the repository environment and installs nothing.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
.venv\Scripts\python.exe -I -B -c "import os, sys, runpy; sys.path.insert(0, os.environ['P1567_CPU']); import torch; torch.set_num_threads(1); torch.set_num_interop_threads(1); assert torch.__version__ == '2.9.1+cpu'; runpy.run_path('tools/f3_outcomes/check_target_publication.py', run_name='__main__')"
```

The parent retains the accepted pin across sequential child processes. A retry
pauses after a skipped update and exits 3. Two children then exit deliberately,
one after replacing the working checkpoint and one after writing the next
boundary but before external acceptance. A fresh child resumes the accepted
retry. Only unaccepted work repeats. The check compares the complete archive,
JSON and Markdown byte for byte with the uninterrupted simulation. The recovered
clock includes both simulated lost intervals. The parent removes both temporary
trees on exit.

## Caller contract

- Use one trusted writer and a fresh `Store` context per invocation in the same
  private study directory. Pass `store.path_for` and `store.publish` directly to
  `target_run.run`. Verify the study, source release, committed receipts,
  immutable inputs and code separately.
- `retain(pin, previous_sha256)` must independently and atomically record the
  pin only if the predecessor matches, then acknowledge that exact pin. The
  test parent stands in for durable custody. On uncertainty, stop and reconcile
  with that authority. Never select a checkpoint by directory contents.
- Call `store.resume(expected_sha256)` before restarting. Pass the returned
  boundary and the same external pin to the scheduler. Reconcile active time
  lost to crashes, exclude downtime and honor the caps. For offline reports
  use `target_run.render` with the authenticated boundary, including its
  evaluation failure flag. Keep tensors, receipts and trial evidence private.
