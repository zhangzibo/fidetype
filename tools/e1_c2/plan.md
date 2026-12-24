# P15-46 · Paired C2 supplement for E+ at the full E1a budget

**Proposed 2026-12-24, before computing these intervals.** Freeze by independent review and commit before measurement. The historical aggregates are known. This is a prospective analysis of existing runs, with no new training. It cannot make a new rule predate the original outcomes.

## Decision fixed for the supplement

For each training seed let N be normal final pooled test character error rate (CER) and D the arithmetic mean of the three deranged final pooled CERs. Lower CER is better. Set T = max(0.75, N + 0.10).

* Retain the original P15-50 C2 decision. Require D ≥ T and at least two of the three deranged CERs ≥ T.
* **Supplement pass** requires the original decision and a lower endpoint ≥ 0.10 for the paired two-sided 95% interval of D − N. Use unrounded values and inclusive comparisons. Require all five seeds to pass for an overall pass. Report every seed, including failures. Any missing, invalid or unpaired input gives no verdict for the study. No substitutions or early stopping.
* For each sentence, average its three deranged edit counts. Resample 80 sentence positions with replacement, shared across all four runs. In each sample divide the sum of mean deranged edits minus normal edits by the sum of reference characters. Take the linear 2.5th and 97.5th percentiles over 10,000 samples, resetting NumPy default_rng(0) for each seed. Use the existing [paired scorer](../../experiments/2026-12-17-alignment-controls/controls.py) from 25e293b6 unchanged.

## Scope and provenance

The [original E1a plan](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md) used one shuffled run at 30 minutes, seed 0. [P15-43](../../experiments/2026-11-23-p15-43-c2-30min/plan.md) also tested single derangements. The [P15-50 plan](../../experiments/2026-11-23-f3-full-data-controls/plan.md) at 29c1dc9 registered three for E+ and paired intervals for arm contrasts. Its C2 rule used the mean and individual counts. The [published report](../../experiments/2026-11-23-f3-full-data-controls/results.md) at 5069baf8 already reports five passing E+ seeds and 15 individual passes. It supplies no prespecified C2 gap interval. The new decision leaves those results, outcome B and the minutes-scale findings unchanged.

Use stage 2 E+ only. The [selection](../../experiments/2026-11-23-f3-full-data-controls/results/selection.json) at 3bb55f0 fixed LR 0.001 and 6,000 steps. Use E1a budget `all` (781 pool sentences, 506.027 minutes), training seeds 0–4, greedy CTC without LM, final step. Use the last block per session for test, 80 sentences and 3,448 reference characters. Exclude all other arms, tuning runs, calibration, best-validation estimates and other budgets.

At 88a3ab8, [stage2_plan and derangement_rng](../../experiments/2026-11-23-f3-full-data-controls/f3.py) assign E, E-d0, E-d1 and E-d2. Within each seed the [E1a budget ordering](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py) sorts pool rows by salted budget rank. For j = 0, 1, 2 take the first fixed-point-free permutation of the 781 positions from default_rng([seed, 77 + j]). Position i receives the label of position permutation[i]. The adapter reconstructs these assignments and checks distinctness. These are direct E1a fine-tunes. No F-R20 aligner or snippet library is involved.

The [original writer](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py) passes the saved test split to eval_set. It sorts internally for batching and gathers edits and reference lengths back in that split's order. Pair by recorded position, conditional on this common producer order. Require the same entire reference vector across all 20 files. Match each run's metadata, final CER and recomputed integer total to its own [committed row](../../experiments/2026-11-23-f3-full-data-controls/results/summary.json). The three shuffled files share an internal name per seed. Directory index and distinct published CERs disambiguate them.

The files lack sentence IDs and realized permutation logs. Positions are pairing indices only. Equal lengths and totals cannot detect every within-vector reorder or establish original custody. Review archive origin and the producer order before use. If either is in doubt, withhold the supplement. The interval conditions on fixed runs and ignores training, permutation and session uncertainty. It does not establish generalization or a fresh confirmatory P15-46 result. Register the same rule before future E1 outcomes and retain order and assignment evidence at production.

## Operation

From the checkout root with CPU capacity available, apply these settings and run the generated tests.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/e1_c2/test_supplement.py
```

Only after review, commit and authorization for numeric counts, use the same environment and run `.venv\Scripts\python.exe -I -B tools/e1_c2/supplement.py measure`. The root follows FIDETYPE_BCI_DATA or its usual home-directory default. Only the 20 specified stage-2 result files under derived/p15-50 are eligible. No discovery, examples, models, raw signals or text inputs. The command writes no files. Retain the aggregate report, including the input snapshot digest, privately for independent review. The digest identifies what was read and cannot authenticate past execution.
