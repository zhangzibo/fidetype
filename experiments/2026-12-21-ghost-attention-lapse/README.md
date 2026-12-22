# Can eye and scalp signals predict a slow or missed response?

**Neither model passed the registered test.** Eye movements alone ranked later lapses about as well as chance. Adding scalp EEG changed mean AUC by **−0.0063** (paired 95% interval **−0.0203 to +0.0073**). The interval includes zero and falls short of the planned gain of 0.02. This result does not support live alerts.

[Pre-registration](prereg.md) and [input manifest](freeze.json) at `aa7fb7b4` · [Offline detector](../../src/fidetype/ghost/detectors/attention.py) and [runner](run.py) at `3b21689f` · [Aggregate results](results/aggregate.json)

## What we tested

We replayed all 56 recordings in [ATTLAPSE](https://doi.org/10.5281/zenodo.17314289), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [dataset credit and original study](../../wiki/entities/attlapse-sart-dataset.md). This analysis derives new features and forecasts from those recordings.

Each prediction used four seconds ending about 100 ms before a Go stimulus. A lapse meant a response at 500 ms or later, or no qualifying response in the 1.5 s window. We compared electrical measurements of eye movement (EOG, 28 features) with the same measurements plus eight scalp EEG sites (92 features in total). Seven folds each used 40 people for fitting, eight for calibration and eight for testing. Each person appeared in the test set once.

| Check | Result |
|---|---:|
| Go stimuli | 40,317 |
| Excluded after the final probe | 56 |
| Excluded for insufficient history within a segment | 728 |
| Excluded for incomplete response windows | 0 |
| Excluded for nonfinite, constant physical or constant bipolar signals | 0 / 0 / 0 |
| Scored opportunities in both arms | 39,533 |
| Timely / slow / missed | 32,728 / 6,356 / 449 |
| Trials with anticipations / multiple qualifying responses | 0 / 0 |
| Total lapses | 6,805 (17.21%) |

We verified 224 files against the locked manifest. The loader handled 49 recordings with 73 channels and seven with 80. All recordings met the quality threshold. For within-person AUC, 54 people had at least ten examples of each outcome, 27 per identifier prefix. The prefixes are sampling strata. No diagnosis was inferred.

## Held-out results

| Metric | EOG | EOG + EEG |
|---|---:|---:|
| Mean within-person AUC | 0.5039 | 0.4976 |
| 95% participant bootstrap interval | 0.4905–0.5173 | 0.4843–0.5109 |
| AUC by prefix P / T | 0.5012 / 0.5065 | 0.4964 / 0.4988 |
| Mean AUC after temporal shifts | 0.4986 | 0.4969 |
| Temporal tail fraction | 0.178 | 0.459 |
| Expected calibration error | 0.0230 | 0.0251 |
| Brier score | 0.1443 | 0.1448 |
| Abstained | 18.66% | 15.79% |
| Sensitivity on retained predictions | 52.44% | 50.30% |
| Specificity on retained predictions | 47.26% | 56.51% |

AUC of 0.5 means chance ranking. AUC includes abstentions. We resampled eligible people 10,000 times within prefix, keeping both arms paired. The temporal control used 999 circular label shifts within each person's task segments. Both models missed the lower AUC bound above 0.50 and the temporal tail threshold of at most 0.05. The combined model also missed both gain requirements.

Both arms met the pooled calibration error limit of 0.10. Yet both had higher Brier error than predicting the fitting prevalence alone (0.1427). A low pooled calibration error can coexist with poor identification of individual lapses. The aggregate file gives the retained reliability bins, with small bins and a complementary bin withheld for privacy. Calibration measures include every scored opportunity.

## Scope and reproduction

The target is task performance at a known stimulus time. These measurements cannot tell us whether a person was mind-wandering or attentive to other content. The paired comparison cannot establish that EEG lacks useful information in other tasks. The conditional EEG test is separate. The detector reports an offline probability of a future lapse. It emits no live attention event and authorizes no action.

Use PowerShell at the repo root with the frozen ATTLAPSE inputs in the local data root. The default is the user's `bci-data` directory. Set `FIDETYPE_BCI_DATA` to override it. The [aggregate](results/aggregate.json) lists source hashes and library versions.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$study = 'experiments/2026-12-21-ghost-attention-lapse'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study tests/test_ghost_detectors_attention.py
.venv\Scripts\python.exe -I -B "$study/run.py"
```

The replay verifies the full manifest before extraction. Progress goes to stderr and the aggregate JSON goes to stdout. For optional private checkpoints, append `--checkpoint` and a new local run name. Stop an interactive run with Ctrl+C. To resume after it exits, repeat the same command with that name and unchanged sources. Checkpoints contain private derived features and labels. Keep them outside Git. Omit the option for an independent replay.
