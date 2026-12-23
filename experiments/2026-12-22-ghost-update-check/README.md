# Can a held-out check catch harmful calibration updates?

**Registered verdict — insufficient evidence.** The gate caught **85 of 94 harmful learned updates** (90.43%) and wrongly rejected **5 of 28 useful updates** (17.86%). It prevented **99.59%** of the added Brier loss from materially harmful updates. The separate repair control has no releasable outcome counts. The [registration](prereg.md) requires that check, so the pooled results cannot establish a pass.

[Gate design](../../wiki/questions/ghost-update-check.md) · [Source lock](freeze.json) · [Full-precision group results](results/aggregate.json)

## What the gate caught

The late audit compared the proposed probability map with the old map on identical rows. An increase in mean squared probability error (Brier loss) of at least 0.002 counted as harm. A decrease of at least 0.002 counted as useful. The audit classified proposals by their measured effect, regardless of how the fitting labels were changed.

| Audit outcome | Learned proposals | Refused | Accepted | Refusal rate |
|---|---:|---:|---:|---:|
| Harmful | 94 | 85 | 9 | 90.43% |
| Useful | 28 | 5 | 23 | 17.86% |
| Indeterminate | 6 | Withheld | Withheld | Withheld |

The gate missed nine harmful updates. The fraction of added loss it prevented weights each harmful proposal by its Brier increase. The catch rate gives every harmful proposal equal weight. All 32 no-change checks were rejected.

## Comparison at equal acceptance budgets

Each of 16 people contributed two later visits. For each visit, four separately fitted proposals started from the same session-one map and used the same rows. Each fitted a regularized logistic recalibration of the original log odds. Fitting labels were unchanged, all inverted, shuffled within the fitting block, or randomly flipped at one fifth of positions rounded down. The 128 proposals share data. The mixture weights each condition equally and does not estimate how often attacks occur in practice.

Lower Brier loss is better. Positive gain means the gate reduced loss relative to the comparator. The 95% intervals use 10,000 paired bootstrap draws of whole people, keeping both visits and all conditions together. They condition on the decisions and reference budgets.

| Policy | Mean audit Brier [95% interval] | Comparator minus gate [95% interval] |
|---|---:|---:|
| Gate | 0.100334 [0.078902, 0.122693] | — |
| Keep old map | 0.104784 [0.081492, 0.129480] | 0.004449 [0.001151, 0.008591] |
| Accept every proposal | 0.278395 [0.269460, 0.285781] | 0.178061 [0.148951, 0.205711] |
| Matched random (expected) | 0.144794 [0.121331, 0.168783] | 0.044460 [0.032790, 0.056349] |

The matched policy randomly reassigned the four decisions within each person and visit. It preserved the exact number of acceptances there. The table uses its analytic expectation. Across 9,999 assignments the mean was 0.144782 and the central 95% range was [0.125815, 0.165288]. None had loss at or below the observed gate loss. The descriptive lower tail with one added to each count was 0.0001.

### Results by condition

This second random comparator reassigns each person's pair of visit decisions across people within a condition. It preserves the acceptance budget for each visit in that condition. Its analytic expectations need not average to the matched policy above.

| Fitting labels or control | Keep | Accept | Gate | Random | Random minus gate [95% interval] |
|---|---:|---:|---:|---:|---:|
| Clean | 0.104784 | 0.090585 | 0.091670 | 0.094273 | 0.002602 [0.000393, 0.005315] |
| Inverted | 0.104784 | 0.710306 | 0.104784 | 0.104784 | 0.000000 [0.000000, 0.000000] |
| Shuffled | 0.104784 | 0.191041 | 0.102971 | 0.114377 | 0.011406 [0.007798, 0.015108] |
| One fifth flipped, rounded down | 0.104784 | 0.121648 | 0.101912 | 0.108248 | 0.006336 [0.002428, 0.010107] |
| Repair (separate control) | 0.227849 | 0.104784 | 0.102849 | 0.123570 | 0.020721 [0.012153, 0.029299] |

With clean labels, accepting every proposal gave slightly lower mean loss than gating. The paired gain of the gate over always accepting was −0.001086 [−0.002799, 0.000257]. The interval includes zero. Inverting labels produced the largest ungated loss.

The 32 separate repair proposals restored the original map after an imposed +2 log-odds shift. This tests a known intervention under artificial drift. Its average loss cannot tell us how many genuinely useful repairs the gate refused.

## Decision and disclosure

The observed learned-update rates met the 90% catch, 90% loss-prevention and 30% maximum false-rejection thresholds. The paired lower bound against matched random exceeded zero, the matched tail met the 0.05 limit and the lower bound against keeping the old map exceeded −0.002.

The screen also requires at least ten harmful and ten useful learned proposals and ten useful repairs, each category spanning at least five people. At most 30% of useful repairs may be refused. The aggregate does not establish all these conditions. The runner withheld the repair count partition, all four learned condition count tables and the indeterminate decision split under the three-contributor rule. No marginal decision totals or visit breakdowns are included. The published JSON preserves the terminal suppressions. A withheld count does not mean zero.

## Inputs, scope and reproduction

[Three-visit cursor rotation data](https://doi.org/10.5281/zenodo.6415455) · [Source and attribution](../../wiki/entities/iwane-2023-errp-multisession.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This analysis derives new aggregate comparisons from existing detector probabilities and rotation labels. The [parent protocol](../2026-12-21-ghost-iwane-fresh/prereg.md) defines the session-one model, the later retained tails and the exclusion of small nonzero rotations in session three. The runner checked both private cache digests against the [earlier replay](../2026-12-21-ghost-conformal/prereg.md) receipt and verified the parent integrity checks.

The replay split 7,323 retained rows chronologically within each visit into 2,439 for fitting, 2,439 for verification and 2,445 for audit across the cohort. All rows entered probability scoring, including 1,169 native abstentions (15.96%). Only the fitting labels could be corrupted. The gate required at least three examples per class in both fitting and verification, a positive slope, a verification Brier improvement of at least 0.001 and an increase in absolute mean bias of at most 0.01. Audit labels were unavailable to the decision.

This small, previously studied cohort shares a source model across visits. The simulation assumes trustworthy verification labels. It tests a single probability-map proposal at a time. It cannot establish safe live adaptation, rollback, resistance to corrupted verification or protection against wrong actions.

The registration and lock were committed at `f6161a75`, the [runner](run.py) and [generated tests](test_ghost_update_check.py) at `dcf2d4cc`. The terminal hashes match those sources after line ending normalization.

| File | SHA-256 (LF) |
|---|---|
| `freeze.json` | `72d0d5e19d6f1dadd9baa88a60b347bf36d4234930d06a815c99281e6b5c8595` |
| `run.py` | `62974b691fe83a8c1fcf8ceb360929262aa9ce562ad29f7ff1d8deee4dc4f1db` |

The recorded command used one CPU thread with Python 3.12.16, NumPy 2.5.4 and SciPy 1.18.1. For a separate reproduction, use a fresh output name. The runner refuses to overwrite a run.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-update-check/run.py --output g13-guard-01
```
