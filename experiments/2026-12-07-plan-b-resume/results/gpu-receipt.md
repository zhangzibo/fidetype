# Generated checkpoint comparison on ROCm

**Pass, 2026-12-08.** The queue ran the registered comparison once at revision `7050b75` under the ten-minute limit. It started at 00:30:09 Pacific and recorded process exit 0 at 00:30:42. The comparison took 28.187 seconds on an AMD Radeon RX 7800 XT. The [aggregate](gpu-summary.json) records the software versions and the four reference losses.

Both uninterrupted controls completed four updates with Plan B arm E, budget 12 and seed 45. The interrupted leg saved its checkpoint after update one. A fresh process restored it and completed the remaining three updates. The runner checked the saved update counts, the ordered losses, 24 model tensors and 24 AdamW parameter slots. For every compared floating-point field, the maximum observed absolute difference was zero for both control B versus A and resumed versus A. Discrete state matched.

This result covers the generated fixture, this device and this software build under the [registered per-field rule](../plan.md). The generated checkpoints remain in private run storage.
