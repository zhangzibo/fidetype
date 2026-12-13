# Pageable and asynchronous fp32 feeds

The [benchmark report](README.md) records 129 non-finite losses in 200 native-GRU B2 steps and 287 in 300 hybrid H2 steps. The transfer stress probe found zero mismatches even in its old-feed control. Those observations leave the cause open.

The B2 host collator pads into fp16. The trainer pads into fp32. Wider inputs can therefore change before the model sees them, although the benchmark describes its stored inputs as fp16. B2 also converts each detached chunk loss to a Python float separately after backward. Deferring these conversions still requests one scalar transfer per chunk.

`bench_pageable.py` adds a native-GRU variant called `B3_pageable_fp32`. It uses the original sampler, chunk order and trainer padding, keeps CTC lengths on the host and batches the loss readback into one transfer per optimizer step. Loss weighting and summation still use the original chunk order and Python floats. Each device transfer uses blocking pageable input. This removes the prefetch thread and pinned-slot lifetime dependency. Blocking input transfers can reduce throughput.

`B4_async_fp32` uses the same collation, augmentation, CTC and optimizer step as B3. For each chunk it creates four private pinned sources (features, input lengths, session IDs and targets) and submits nonblocking copies on the current stream. The step keeps each source alive and untouched until its single blocking read of the stacked losses. On an exception before that read completes, it drains the submitting stream before releasing sources. A failed drain terminates the benchmark process. The feed adds no per-chunk host wait. Timing still includes the model, CTC implementation and ordinary benchmark window synchronization.

Pinned source storage grows with one optimizer batch: the sum of its padded fp32 feature matrices and three integer vectors per chunk. There is no next-batch prefetch or reusable slot. PyTorch may cache released pinned allocations. The generated fixture exercises late reads from weak source references, partial submission failure and readback failure. Real backend behavior remains unmeasured.

## Deferred validation

From the checkout root, run the generated tests in the CPU environment:

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -m pytest -q experiments/2026-11-28-training-speed-bench/test_bench_pageable.py
```

For a future scheduled benchmark, select the entry and dedicated output directory below. Use the same selection on both launches.

| Entry arguments | Variant | Directory under the benchmark output root |
|---|---|---|
| `bench_pageable.py` | B3 diagnostic control | `runs/pageable-fp32-v1` |
| `bench_pageable.py --async-pinned` | B4 asynchronous candidate | `runs/async-fp32-v1` |

When the candidate is unsaved and either control file is missing at launch, the harness can measure the missing controls. If it reaches candidate dispatch, it pauses with exit 3. Launch the same entry in a fresh process to measure the candidate for the existing B2 step budget. Both launches share the harness clock and cap. Inspect the candidate's completion status, non-finite count, original curve check and reported speed-up in the resulting summary. A cap skip leaves the comparison outstanding. Generated CPU comparisons cannot establish ROCm stability or speed.

Before timing either candidate, the resumed entry requires all 300 A_base losses and all 60 A_repeat losses to be finite, with completed records and zero reported non-finite steps. It recomputes the repeat floor with the original curve check and verifies that the saved finite comparison covers all 60 steps and records the same finite window maximum. A zero floor is valid. A finite repeat can exceed the minimum tolerance and still supply the noise floor. Failed control validation at candidate dispatch gives exit 5. The candidate uses the verified floor and the existing curve limits.

If the candidate was saved before the harness wrote `DONE`, the next launch validates the controls before publishing the summary. Missing or invalid controls give exit 5. Valid controls allow the harness to finish using the saved candidate. If `DONE` already exists, the harness refuses the launch with exit 2.
