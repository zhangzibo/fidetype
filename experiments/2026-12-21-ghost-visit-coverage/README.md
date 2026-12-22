# Do prediction sets transfer to another visit?

**Both studies missed the 90% target.** On the later visit the sets covered the true label on average 84.65% of the time for P300 and 77.94% for task difficulty. The [companion study](../2026-12-21-ghost-conformal/README.md) tested later runs or new people for those signals. This analysis tests later visits directly.

[Plan](prereg.md) at `24598b94`, [implementation](run.py) at `0901c056`, [aggregate tables](results/aggregate.json). Both input and integrity checks completed. The cohort, task, equipment and model fit differ across studies. Compare visits within each row.

| Study | Visit 1 tail | Visit 2 coverage [95% interval] | Paired change in percentage points [95% interval] | People at ≥90% on visit 2 |
|---|---:|---:|---:|---:|
| P300, 8 people | 89.73% | 84.65% [78.65, 89.17] | −5.08 [−10.30, −1.09] | 0/8 |
| Task difficulty, 15 people | 88.12% | 77.94% [70.69, 84.56] | −10.17 [−18.56, −0.10] | 4/15 |

| Visit 2 | Examples | Negative coverage | Positive coverage | Kept | Error among kept |
|---|---:|---:|---:|---:|---:|
| P300 | 30,240 flashes | 93.73% | 12.02% | 36.16% | 11.53% (6 people) |
| Task difficulty | 4,470 epochs | 87.74% | 68.14% | 66.55% | 15.78% (15 people) |

Coverage includes every example before the detector veto. A two-label set covers but cannot give an answer. Only a single label allowed by the detector counts as kept. Each person has equal weight. Two people had no retained P300 answers. The intervals use 10,000 paired whole-person resamples with fixed cutoffs. No conditional estimate or paired contrast had only one or two contributors. Undefined rates stay null.

## Interpretation and sources

- [bigP3BCI Study N](https://doi.org/10.13026/0byy-ry86), PhysioNet, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [source notes](../../wiki/questions/ghost-dry-wet-data.md). The P300 detector fits the early runs in visit one. Held-out target membership is the label. Every person switched electrode types across visits. The change combines equipment and time. The [paired dry/wet analysis](../2026-12-21-ghost-dry-wet/README.md) uses the same recordings for a separate question.
- [MATB-II competition dataset](https://zenodo.org/records/5055046), Zenodo, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We used the released two-second EEG epochs for easy and difficult blocks in sessions one and two, a week apart. These labels describe task difficulty. They differ from the task-versus-rest label in the companion study. Saved order, block structure and processing can create dependence. No live assurance follows.

## Reproduce

Use the [paired inventory](../2026-12-21-ghost-dry-wet/prereg.md) under `raw/g5-dry-wet` and all 15 original archives under `raw/g6-matb-5055046` in the private data root. Keep archive names intact. The software verifies the [pins](freeze.json). Use a fresh output name. The original run used `g56-visit-01`. The full aggregate stays private until the contributor check. The public copy drops the private storage flag. No raw signals or fitted parameters are included.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-21-ghost-visit-coverage/run.py --output new-visit-replay
```

Eight generated tests passed. Independent checks covered 240 count vectors and 15 paired differences with intervals.
