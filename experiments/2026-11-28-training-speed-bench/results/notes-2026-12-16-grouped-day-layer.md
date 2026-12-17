# Keep the existing day layer

2026-12-16 · [P15-78, gap 285](../../../wiki/questions/roadmap-standard.md#p15-78-optional-grouped-day-layer) · Decision for future M4-13 training

**Decision.** A grouped implementation is not worth the engineering and validation cost on the available evidence. Keep the indexed day transform. No grouped variant was built or timed. This uses the decision-note option of the roadmap criterion.

## What was measured

The [current layer](../../../src/fidetype/decoders/lookahead_gru.py) gathers a weight matrix and bias for each example by session. Grouping examples with the same session could reuse a matrix. The [roadmap estimate](../../../wiki/questions/roadmap-standard.md#p15-78-optional-grouped-day-layer) is a **9–12% reduction in the cost of this layer**. The [bench](../README.md) measured whole steps, including 0.734 s for synchronous hybrid in run 3. It did not isolate day-layer time on the GPU.

I measured a narrower quantity on generated CPU arrays at revision `f22fb254`. It is the day matrix share of a pair of dense workloads. This is a sensitivity example, with no estimate of GPU training share.

| Pair | Day matrices and gradient accumulation (ms) | GRU matrix products (ms) | Day share |
|---|---:|---:|---:|
| 1 | 60.277 | 678.312 | 8.16% |
| 2 | 47.717 | 647.045 | 6.87% |
| 3 | 47.076 | 625.184 | 7.00% |
| 4 | 53.401 | 707.108 | 7.02% |
| 5 | 60.441 | 648.851 | 8.52% |

To reproduce the workload, use Python 3.12.16, NumPy 2.5.4, CPU only, one thread for OpenMP, OpenBLAS and MKL. Use `default_rng(78)` and draw standard normal float32 arrays in the order below. Generate them once outside timing. Warm both workloads once. Time five pairs with `perf_counter`, day first on odd pairs and GRU first on even pairs.

1. Use session index `s[i] = i % 45` for 64 examples. Draw W (45 × 512 × 512), X and D (each 64 × 64 × 512). Time X times W[s] by batched matrix multiplication and X transposed on its last two axes times D. Allocate zeros shaped like W and add each example's resulting weight gradient to its session slice in input order in a Python loop.
2. For each input width I of 7,168 then 768, draw A (832 × I), B (I × 2,304) and C (832 × 2,304). Time AB, C times B transpose and A transpose times C. Use the wide block once and reuse the narrow block nine times for the other input and recurrent projections. The 832 rows represent 64 examples with 13 patches each.

These short, flattened products omit recurrent dependencies, activations, smoothing, bias, the output path, loss, feed and optimizer. Matrix reuse, the Python accumulation loop, session mix and device can all change the timing ratio. The [training audit](../audit.md) reports much longer trials (mean 875 bins).

## Whole-step sensitivity

Let f be the original fraction of step time in the affected work and r the fraction of that work saved. Amdahl's law gives time saved `f × r` and speedup `1 / (1 - f × r)` before grouping overhead. With extra overhead h as a fraction of the old step, the saving falls to `f × r - h`.

| Assumed f | Time saved at r = 9–12% | Speedup before overhead |
|---|---:|---:|
| 7.02% (median of the five CPU ratios) | 0.63–0.84% | 1.0064–1.0085× |
| 10% | 0.90–1.20% | 1.0091–1.0121× |
| 25% | 2.25–3.00% | 1.0230–1.0309× |

For a 5% reduction in step time, even the optimistic 12% saving needs a day share of at least 41.67% before overhead. This is an illustrative investment threshold. No committed profile shows such a share. In the CPU-share scenario, an extra 0.85% of step time for grouping and restoring order would erase the entire gain.

Sorting, gathering and scattering add work. A wrong inverse permutation can pair a trial with the wrong target or length. Repeated sessions must accumulate every weight and bias gradient. A different reduction order can alter rounding. Even a change of layout affected dropout in the [earlier CPU dry run](../audit.md#16-cpu-dry-run-of-the-bench-2026-11-28).

Revisit if a matched training profile shows enough recoverable time. Before adoption, compare CPU outputs and gradients with repeated and distinct day IDs, verify item order and layout, then use the same batches and seeds for the bench's [loss-curve and step-time checks](../README.md#what-it-measures). Keep any such change separate from existing registrations.
