# P15-08 · KT source and transfer budget

**Hold launch.** Static audit at `10cfa34a` of local drafts `kt-plan.md` and `percentage-plan.md`. Neither cap is approved. No KT throughput or peak has been measured here. The [earlier K estimate](../../experiments/2026-11-23-f3-full-data-controls/plan.md#L92-L100) was three GPU-hours for one fit. [K never ran](../../experiments/2026-11-23-f3-full-data-controls/config.json#L32).

## KT · 24 active hours, 12 GiB peak host RAM

The KT draft applies the [30,000-update K recipe](../../experiments/2026-11-23-f3-full-data-controls/plan.md#L39-L42) to signal and noise separately. Together that is 60,000 × 64 windows × 400 frames = 1.536 billion frame presentations. With H hours for preparation, checkpoints, replay, scoring and lost work, the mean update time must be < (24 − H) × 3,600 / 60,000 seconds. At H = 0 this requires < 1.44 s/update. At H = 4, average under ten hours per fit and **< 1.20 s/update** (21,334 frames/s rounded up).

The [P11-01 GPU pilot](../../experiments/2026-11-16-p11-01-emg-decoder/results.md#L12-L19) took 0.364 s/update on a different model. Generic training averaged about 0.374 s over 150,000 updates. The local KT model requires CPU. Its rate remains unknown. The [blocks](../../experiments/2026-11-16-p11-01-emg-decoder/emgdec.py#L211-L232) and [head](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L159-L169) imply 384×512 + 8×(5×512 + 2×512×1,024) + 512×98 = 8,655,872 multiply-accumulates per frame. At two operations each and training cost roughly triple forward, both fits need ~80 PFLOP (~1.11 TFLOP/s sustained over 20 h) before CTC, normalization and AdamW.

**Replay reserve.** For N held rows, F = 1 + floor((N − 64)/20). `kt_controls.py` runs signal, noise and zero online and recomputes each in batch. Offline shuffle reuses signal features. Count six power passes and **3F + 4 ceil(F/32)** model calls, each up to 152 frames. A hypothetical 60 seconds gives 5,997 frames and 18,743 calls. Allocating one hour of H gives ~192 ms/call including overhead. [Duration lower bounds](../../wiki/log.md#L2644-L2649) do not size this holdout.

**Peak contributors.** The 12 GiB host limit stops work when reached and reserves no RAM. Leave margin below both time and memory limits. Both float16 pools together take 1,536 bytes per training frame (~527 MiB per recorded hour). One float32 batch takes 37.5 MiB. One fit’s 8,682,082 parameters, gradients and two Adam moments take ~132.5 MiB together in float32. One saved width-1,024 activation per block alone totals 800 MiB. Replay retains four score arrays (1,568 bytes per frame) plus sample copies. Check each phase’s peak including other activations, CTC workspace, allocator and checkpoints. [P11-01 memory estimates](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md#L86-L99) assumed mapped caches and GPU training.

## Percentage grid · 45 GPU-hours, stages ≤12 hours

Four arms × two seeds × five conditions × four budgets give 160 fits and 40 × (1,500 + 2,000 + 2,500 + 3,000) = 360,000 updates. The [packing limit](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L310-L322) bounds this at 8.64 billion padded frames with the draft’s per-sentence length check. One full float32 input batch is 17.58 MiB. Budget 160 final passes plus 32 shuffles over [80 sentences](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md#L44-L48), or 15,360 predictions before the second readout on shared logits. Size CPU decoding separately. The [historical LM run](../../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/results.md#L10-L15) took 533 s including setup on cached outputs.

Assume authenticated T/E. Targets alone require **< 0.45 s/update** before overhead. Allow additional margin for overhead. Apply [historical E1a GPU rates](../../experiments/2026-11-23-f3-full-data-controls/plan.md#L92-L100) uniformly only to show sensitivity. Cells show GPU-hours used / left for setup, evaluation and lost work (rounded).

| GPU scope | Updates | 0.31 s/update | 0.36 s/update |
|---|---:|---:|---:|
| Targets only, CPU sources | 360,000 | 31 / 14 | 36 / 9 |
| Draft includes signal K | 390,000 | 33.58 / 11.42 | 39 / 6 |
| Both sources charged | 420,000 | 36.17 / 8.83 | 42 / 3 |

Only signal transfers [68 tensors](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L250-L269) (32.37 MiB in float32). Reuse that fit across all 40 K targets. Count it once overall and against each applicable cap. The caps do not add. GPU source scenarios require a separately verified port.

**Next gate.** Resolve [P15-33](../../wiki/questions/roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms), eligibility, clocks, rights and source pins. Before registration, seek separate approval to time generated full-size updates, replay and interrupted recovery on the intended backend with host and device peak monitoring. Reconcile both caps including overhead and lost work. Require critique, registration and execution approval. Stop incomplete on any fault or when a cap is reached.
