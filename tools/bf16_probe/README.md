# P2-22 · Synchronous bf16 hybrid GRU probe

Prospective only. The [historical OOM](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-bf16-oom.md) remains unexplained. The [speed bench](../../experiments/2026-11-28-training-speed-bench/bench.py) supplies the data loader, gradient gate, sampler, synchronous step, timer, memory measurement and curve check. This module has no launcher or file writer.

## Generated checks

From the repo root in PowerShell, run only the lightweight doubles. They exercise the original timing loop and curve function without importing Torch or loading data.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/bf16_probe/test_probe.py
```

## Future queue contract

After pre-registration, review and queue approval, an adapter must provide exclusive admission, resource guards, two separate fresh interpreters and one shared wall clock capped at 55 minutes or less. Import the pinned training bench by path in each worker before GPU initialization. Call `run_phase(bench, phase, manifest_sha256=..., seconds_left=...)` once per worker. The verified manifest must bind the attempt, code, configs, device and ordered input snapshot. The callback returns remaining seconds across both workers, or zero for pause/stop. The adapter owns hard termination. The probe estimates admission with the bench's 10% margin and polls at window boundaries.

1. Use phase `controls`. Require a clean exit and `controls_ready`. Preserve the returned JSON bytes privately in fresh, write-once attempt storage outside the checkout and existing runs. Pin their SHA-256 independently in the queue record.
2. Use phase `candidate` with the same manifest, exact `controls=` bytes and pinned `controls_sha256=`. The probe rejects a reused PID, initialized device, changed setup, incomplete controls or inconsistent floor. Store this receipt separately. Treat exceptions, missing receipts, stops and errors as incomplete. Never retry automatically or reuse the old F outputs.

## Criteria and limits

Both phases use feed `base`, seed 0, batch cap 64, stride 4 and zero lookahead. First require the bench's fp32 hybrid gradient gate on eight items (output relative error ≤ 1e-4, gradients ≤ 1e-3). Native fp32 A_base and A_repeat require 300 and 60 finite losses. The repeat floor is the largest relative mean difference across the two full 25-step windows.

The candidate runs 100 steps with bf16 autocast, explicit bf16 hybrid cell inputs and biases, fp32 master parameters and fp32 CTC. Require observed bf16 GRU outputs, all finite losses and all four window deviations from A_base ≤ 3 × max(3%, 3 × floor). The loose check waives the first-ten tolerance. Report the median seconds per step after excluding the first window, speed ratio to A_base and peak allocated GPU memory in decimal GB including warm-up. A curve failure rules out a passing comparison. The ratio combines backend and precision changes.

An OOM receipt identifies the observed operation, step (one-based, zero before training), requested allocation if reported, and best-effort allocated, reserved, free and peak bytes. A delayed device error may surface after its originating operation. Neither outcome establishes the original failure's cause, long-run accuracy or training suitability.
