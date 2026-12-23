# Does calibration get worse with more days between visits?

**No clear increase with elapsed time.** Mean expected calibration error (ECE) rose from 0.0923 at visit two to 0.1153 at visit three. People who waited longer did not consistently have larger increases. The paired slope per 30 extra days was −0.0251 [−0.0974, +0.0525]. Permuting whole visit schedules gave an upper-tail fraction of 0.7551 across 9,999 shuffles. The registered increase screen failed.

![Group mean calibration error by days since fitting, with separate curves for visits two and three](results/curve.svg)

| Visit | People | Mean days since fit | ECE [95% interval] | Brier loss | Predicted minus observed |
|---|---:|---:|---:|---:|---:|
| 2 | 5 | 34.6 | 0.0806 [0.0614, 0.0983] | 0.0851 | 0.0089 |
| 2 | 5 | 45.4 | 0.0961 [0.0578, 0.1445] | 0.0937 | -0.0674 |
| 2 | 6 | 56.2 | 0.0988 [0.0700, 0.1276] | 0.1440 | 0.0581 |
| 3 | 5 | 59.8 | 0.1452 [0.0895, 0.2190] | 0.1184 | 0.0780 |
| 3 | 5 | 76.4 | 0.1053 [0.0705, 0.1399] | 0.0944 | 0.0313 |
| 3 | 6 | 83.8 | 0.0988 [0.0517, 0.1575] | 0.0964 | 0.0521 |

Each visit contains the same 16 people, grouped independently by elapsed time. Each dot is a group mean. The lines do not follow individual people. The slope uses each person's change between visits, with a free intercept for a common visit shift. The mean paired ECE change was +0.0231 [−0.0001, +0.0475]. The Brier slope was +0.0049 [−0.0189, +0.0278]. Intervals use 10,000 whole-person resamples. All slope draws were defined.

The original classifier and probability map stayed fixed. We scored all 3,840 and 3,483 retained cases with equal weight per person, including abstentions. This is the mean of person-level calibration errors. The [parent report](../../wiki/questions/ghost-iwane-fresh-results.md) also gives pooled results. Visit three changed the task mix. Both the feedback and sample counts can affect calibration. The data cannot tell us when to require another calibration.

## Reproduce

[Plan and sources](prereg.md) at `2b2722af`, [code](run.py) at `61a7d889`, [aggregate estimates](results/aggregate.json). Source [cursor-rotation recordings](https://doi.org/10.5281/zenodo.6415455), CC BY 4.0, [credit and task details](../../wiki/entities/iwane-2023-errp-multisession.md). This secondary analysis uses the visit folders and pinned private predictions from the original study. No raw traces or dates are released here.

Set HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES to −1 and OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS to 1. From the repository root run `.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-visit-drift/run.py --output new-drift` with an unused name. This replay used `g13-drift-01`. All gates and four generated tests passed.
