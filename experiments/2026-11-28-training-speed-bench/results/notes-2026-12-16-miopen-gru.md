# P2-21 · Stop MIOpen GRU retries on the tested Windows builds

**Decision, 2026-12-16.** Use the recorded-reason branch of
[P2-21](../../../wiki/questions/roadmap-standard.md#p2-21-miopen-gru-on-windows-rocm).
Keep the synchronous hybrid GRU for this T15 workload. Repeating either
tested build leaves the compilation blocker unchanged. A working,
numerically checked alternative already reduces step time. This decision
covers only the two configurations below. No MIOpen GRU pass is claimed.

## What failed

- The [project setup](../../../wiki/questions/compute-setup.md) and
  [installer](../../../tools/env/setup_rocm.ps1) specify Windows 11,
  RX 7800 XT (`gfx1101`, 16 GiB), torch 2.9.1 and ROCm 7.2.1.
  [Run 1](../README.md) raised `miopenStatusUnknownError` during the
  MIOpen gradient check. The [run record](../../../docs/archive/handoff-2026-11-13-to-2026-12-07.md)
  identifies a HIPRTC JIT compile failure. Both `C_miopen` (sync) and
  `D_miopen_nosync` depended on this one check. Both were skipped.
  There are no MIOpen step times or loss curves to compare.
- The same record and [gap 276](../../../wiki/questions/open-gaps.md)
  describe a separate Windows probe of torch
  `2.16.0a0+rocm10.3.0a20261128` with rocm-libraries fix #13437.
  HIPRTC still failed, this time in
  `gridwise_generic_reduction_first_call_multiblock_reduce_partial_dims.cpp`.
  This was a probe, not a second completed benchmark.

The [earlier dropout failure](../../2026-11-13-confirmatory-t12/results.md)
involved a different GRU configuration. The speed bench tested the
single-layer design directly. The [audit](../audit.md) estimated a
possible 2–4× speedup. No measurement here establishes that benefit.
The documented local setup has no tested WSL2/Linux ROCm replacement.
Moving to it would require separate environment and hardware validation.
This review did not survey external releases or probe another runtime.

## Measured alternatives

[Run 3](../README.md), 2026-11-29, synchronous fp32, batch 64. Times
are medians over 25-step windows after the first window. Memory uses
the benchmark's decimal GB.

| GRU | s/step | Peak GB | Max relative gradient error | Max relative window loss difference |
|---|---:|---:|---:|---:|
| Native A | 1.248 | 7.34 | reference | reference |
| Hybrid G | 0.734 | 7.86 | 6.8e-7 | 1.6e-6 |
| Fused I | 0.674 | 5.55 | 6.9e-7 | 1.7e-6 |

Both alternatives had zero output error, no nonfinite losses and passing
curves. Hybrid gave 1.70× native throughput. Fused used less memory but
its 1.09× speedup over hybrid fell below the [E2 adoption threshold](../../2026-11-23-e2-self-teaching-t15/README.md)
of 1.15×. The later [hybrid gradient check](nosync2/grad_checks.json)
and [synchronous G result](nosync2/results.json) also passed at 0.781
s/step. The asynchronous variants in that run failed.

## When to reconsider

Reopen for a supported stack with a relevant compiler change or a
separately validated Linux ROCm environment on compatible hardware.
Record OS, GPU, driver and exact torch/ROCm builds. Use a fresh bench
output directory so cached checks cannot carry across builds. Isolate
`C_miopen` with `A_base` and `A_repeat` on the synchronous feed.

Apply the [configured](../config.json) [bench checks](../bench.py) to
eight fixed trials with dropout off. Require matching gradient keys, relative L2
output error ≤1e-4 and every gradient error ≤1e-3 against native. Then
require the complete 200-step C run with the same seed and batches,
finite losses, first ten step losses each within 1% and every 25-step
mean within max(3%, three times the native repeat floor). A compiler
smoke test alone cannot meet these criteria.
