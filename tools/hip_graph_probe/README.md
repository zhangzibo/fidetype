# P2-20 · Windows HIP graph probe

**Prospective only.** No GPU result or launch approval. The CPU self-check uses
generated doubles and the standard library. From the repository root in PowerShell
run the following with the CPU masks set.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/hip_graph_probe/test_hip_probe.py -v
```

## Future queue integration

There is no GPU CLI. After a reviewed preregistration and approval, a fresh
[queue](../gpu_queue/README.md) worker must import `probe.py` and call
`run_queued(allowed)` once. The worker supplies a zero-argument guard that
returns `True` only while admission, resources, time budget and stop checks
permit work. Enforce the hard timeout externally. A guard cannot interrupt a
running capture or window. The trainer import sets its own thread and priority
defaults. Reserve capacity for them and the benchmark inputs before admission.

Save the returned aggregate dictionary in the worker's own fresh output area.
Keep error stage, build, exception type and recognized diagnostic. Unknown
exceptions stay unclassified. A crash or timeout needs a separate worker
failure record. No retries, shared benchmark output, checkpoints or raw traces.

## Proposed comparison

Use the [speed bench](../../experiments/2026-11-28-training-speed-bench/README.md)
on Windows, torch `2.9.1+rocm7.2.1`, gfx1101, MIOpen off. Keep its stride-four
training subset, 45 sessions, 5 × 768 native GRU, synchronous fp32 step,
batch 64, seed, bucket order, augmentation and learning rate schedule.

1. Check the middle eight sorted trials with dropout off. Repeat on negated
   signals using the same captured layers. Require changed outputs, finite
   losses, relative L2 output error ≤ 1e-4 and every trainable gradient present
   with relative L2 error ≤ 1e-3 against eager on both passes. Report loss error.
2. Run fresh short `A_base` (75 steps), `A_repeat` (60) and graph (75).
   Select the most frequent (batch, frames) shape after baseline warm-up,
   breaking ties by first appearance. Capture only that shape to limit memory.
   Torch graphs each GRU forward and backward with three warm-ups. All other
   shapes run eagerly. Dropout, CTC, transfers, clipping and AdamW stay outside.
   Require matching shape schedules and at least two timed graph chunks across
   all five layers. A capture error ends the probe.
3. Require finite trajectories. Use the bench's strict curve check. Each of
   the first ten losses must be within 1% of baseline. Each complete 25-step
   mean must be within max(3%, 3 × the largest repeat window deviation).
   The repeat supplies the floor. Its final ten steps count for finiteness only.
4. Synchronize before and after each timed window. Report capture separately.
   Divide baseline median seconds per step by candidate median after dropping
   the first window from both. Only a gated measurement gets a ratio. Above
   one means faster for this mixed workload. Two timed windows and one captured
   shape cannot establish an all-shape gain or a benefit over the hybrid GRU.
