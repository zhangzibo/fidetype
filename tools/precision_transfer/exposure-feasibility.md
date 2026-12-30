# P15-103 · Can T12 supply independent exposure blocks?

**No independent triple is established by the public counts.** [D-38](../../wiki/questions/decision-queue.md#decided) settled the LM tie rule on 2026-12-16. Both arms take the lowest weight maximizing visible exact sentences. The [comparison design](../../experiments/2026-12-07-precision-transfer/design.md#counterbalanced-validation-exposure) remains unregistered. It tests selection optimism by exposing A to X and B to Y, then scoring both on X, Y and untouched U within one source partition.

## Counting ceilings

[Assignment checks](../../experiments/2026-12-07-precision-transfer/prepare_selector_inputs.py#L10-L46) require matched block order, disjoint items, equal X and Y sizes **in each block** and nonempty U. In a hypothetical split of a session's n items, each selector can receive at most floor((n−1)/2). If each session is balanced separately, its smallest role can have at most floor(n/3) items.

| Roster considered separately | Items | Maximum per selector | Sum of session-wise minima when balanced separately | Maximum pooled minimum |
|---|---:|---:|---:|---:|
| Validation or pool, all 24 sessions | 4×20 + 20×40 = 880 | 416 | 284 | 293 |
| Either partition, 20 replay sessions | 20×40 = 800 | 380 | 260 | 266 |
| Late pool alone | 20×35 = 700 | 340 | 220 | 233 |

Pooling first lets the smallest role total reach floor(total items/3). Start with floor(n/3) each for X and Y and the rest for U. Move one item from U to X and another to Y in nine 40-item sessions for the first row, six 40-item sessions for the second, or thirteen 35-item sessions for the third. U stays nonempty and totals 294, 268 and 234 respectively.

Matching the historical 880-item LM budget in each arm across 24 blocks would require at least 2×880 + 24 = 1,784 items in one partition, a shortfall of 904. D-38 sets no such budget.

The [historical replay](../../experiments/2026-12-04-commit-guard-v2/plan.md#L244-L269) combined 40 validation and five pool items for certification. Neither partition alone reaches its 45-item minimum. That minimum does not govern descriptive comparisons. At [0.99](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-fixed-cutoff-comparison.md#L5-L15), the frozen E2 route yielded 117 eligible validation items and 15 + 112 pool items. Even an ideal three-way allocation gives the smallest role at most 39 or 42 eligible items respectively. These marginals cannot establish paired support for new fits.

- **Intact sessions.** At most eight disjoint triples fit in 24 sessions. The [historical pool roles](../../experiments/2026-11-13-confirmatory-t12-v2/results/prep.json) illustrate a tighter limit. Fit-A and calibration each total 240, but 4×20 + 4×40 versus 6×40 allows only four equal whole-session pairs (160 items per arm). The ten test sessions cannot repair that mismatch while retaining those roles.
- **Shared features.** With [20 preceding trials](../../experiments/2026-11-13-confirmatory-t12-v2/prep.py#L62-L85) per target, three targets with disjoint raw support need positions spanning at least 43 trials (1, 22, 43). Even 40 cannot supply one such triple. This is conditional on requiring disjoint feature histories. Separate IDs alone leave shared inputs possible.

## Evidence still needed

The [7,900 training items](../../experiments/2026-11-13-confirmatory-t12-v2/results/tables.md#L5-L13) were reserved for model fitting. [Validation informed decoder and LM choices, and the pool had prior exposure](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L17-L65), including the four sessions omitted from the later replay. Each [v2 LM grid entry](../../experiments/2026-11-13-confirmatory-t12-v2/results/lm-tune.json) used 880 validation items. The preparation counts flag two with unknown words, so at most 878 could pass the [checkpoint filter](../../experiments/2026-11-13-confirmatory-t12-v2/train_decoder.py#L77-L93). Verify eligibility before fixing the [common visible roster](../../experiments/2026-12-07-precision-transfer/fit-counterbalanced.md#L5).

Before access, [register](../../experiments/2026-12-07-precision-transfer/design.md#prospective-admission) an independently verified source, rights, matching, history policy and minimum support. Require both candidate histories and paired transitions. Duplicate seeds add no independent blocks. No access or fit is authorized.
