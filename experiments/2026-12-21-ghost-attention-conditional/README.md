# Does scalp EEG help predict slow or missed responses beyond eye movements?

**No useful gain in this replay.** Adding scalp EEG reduced mean AUC by 0.00628. In 952 of 999 conditional shuffles, the model equalled or exceeded that gain. All four validity checks passed. The result failed all four requirements for a positive finding.

The [earlier analysis](../2026-12-21-ghost-attention-lapse/README.md) already ruled out the required practical gain on these recordings. We used the same observations to measure how the result compares with random reassignment of scalp features after accounting for eye movements. This follow-up provides no independent replication.

## Held-out predictions

There were 39,533 usable Go opportunities in 56 recordings. Of those, 6,805 responses were slow or missing. We held out people across seven folds. The mean gives equal weight to each of the 54 people with at least ten examples of each class (27 per prefix). AUC of 0.5 indicates chance ranking. All scores include abstentions. Intervals use 10,000 paired bootstrap draws over people within prefix.

| Features or paired contrast | Mean AUC or difference | 95% bootstrap interval |
|---|---:|---:|
| Eyes (E) | 0.50387 | 0.49050 to 0.51735 |
| Eyes and scalp (E+S) | 0.49759 | 0.48430 to 0.51086 |
| E+S minus E | −0.00628 | −0.02027 to +0.00730 |
| Scalp residuals alone (R) | 0.50515 | 0.49143 to 0.51922 |
| Eyes and residuals (E+R) | 0.49635 | 0.48329 to 0.50948 |
| E+R minus E | −0.00753 | −0.02165 to +0.00607 |

The residual control (S2) kept all 64 columns in every fold. Its interval for the gain also includes zero.

## Randomized comparisons

Each draw gives a mean paired gain over eyes alone. The range shows the 2.5th and 97.5th percentiles of those draws. The one-sided tail fraction adds one to both the count at least as large as observed and the total draw count.

| Comparison | Mean gain | Central 95% of draws | Maximum | Observed minus mean | At least observed | Tail fraction |
|---|---:|---:|---:|---:|---:|---:|
| Conditional (CP) | −0.00126 | −0.01153 to +0.00292 | +0.00948 | −0.00502 | 952/999 | 0.953 |
| Raw shuffle (S1) | −0.00065 | −0.00986 to +0.00312 | +0.00535 | −0.00564 | 191/199 | 0.960 |

- **Validity.** Input counts, eligibility, eye predictions and parent metrics passed the reproduction checks. The absolute conditional mean was below 0.02. In each role, 100% of rows were in bins with a lapse fraction from 5% to 95%, above the required 40%.
- **Conditional criteria.** The tail fraction exceeded 0.05. The observed gain fell 0.00502 below the conditional mean. The rule required a gain at least 0.02 above it.
- **Previously known criteria.** The observed gain fell below +0.02 and its lower interval endpoint fell below zero. With the registered validity bound, even the largest possible valid conditional margin was under 0.014. Neither secondary control can change the decision.

## What this comparison can tell us

Each conditional draw keeps the linear prediction of the 64 scalp features from the 28 eye features. It swaps the remaining scalp features together within each fold, role and eye-score decile. The linear fit uses the fitting rows only. The raw-shuffle control swaps the full scalp block within the same bins. Both controls refit and recalibrate the model in all seven folds for each draw.

Swaps can cross people and task segments. They can disrupt timing, person effects and nonlinear links between eye and scalp measurements. The tail fraction is approximate. This task measures slow or missed responses to Go stimuli. It cannot establish a neural source, generalize to other tasks or identify a person's thoughts. The forecast stays offline.

## Reproduce the analysis

[Pre-registration](prereg.md) and [input pins](freeze.json) at `c2f21e3f`. CPU implementation at `f76589d9`. The [aggregate report](results/aggregate.json) includes versions, hashes and gate details. The [null distributions](results/null_distribution.json) contain one mean gain per draw in seed order.

We derived features and labels from [ATTLAPSE](https://doi.org/10.5281/zenodo.17314289) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [dataset attribution and layout](../../wiki/entities/attlapse-sart-dataset.md). Use the same local files as the [parent replay](../2026-12-21-ghost-attention-lapse/README.md). Set `FIDETYPE_BCI_DATA` if the data root differs from `bci-data` in your home directory.

Run from the repository root in PowerShell. Choose an unused checkpoint name for a fresh analysis.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$study = 'experiments/2026-12-21-ghost-attention-conditional'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run.py" --checkpoint attention-example-01
```

Progress goes to stderr and aggregate JSON to stdout. Ctrl+C stops an interactive replay. After it exits, repeat the command with the same name, inputs, sources and environment to resume. The runner verifies the 224 input files and checks the parent result before permutation. Private checkpoints under the data root contain features and labels. Keep them outside Git.
