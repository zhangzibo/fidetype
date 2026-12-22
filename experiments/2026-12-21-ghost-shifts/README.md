# Where calibration error appears across six detectors

**A small pooled error can hide differences between people and visits.** On Toronto typing, pooled expected calibration error (ECE) was 1.19 percentage points. Within score bins, the person and session terms were 61.33 and 20.78 squared percentage points, compared with 6.96 and 5.76 for random groups of the same sizes. The detector abstained on 97.39% of windows. These results describe all test scores, including abstentions.

[Registered plan](prereg.md) and [freeze](freeze.json) at `6cf6abba` · [Runner](run.py) and [analysis](shift_stats.py) at `72e63223` · [Full aggregate](results/aggregate.json)

## Held-out scores

All seven arms completed. Each opportunity has equal weight within its arm. Bias is observed frequency minus mean predicted probability in percentage points (pp). Positive bias means underprediction. ECE averages the absolute gaps across ten equal-width probability bins, weighted by bin size.

| Signal | Rows | People × visits | Observed % | Mean p % | Bias pp | ECE pp | Abstain % | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ErrP, BNCI, internal benchmark | 6,437 | 6 × 2 | 20.54 | 22.91 | −2.37 | 4.36 | 17.69 | Withheld |
| P300 | 55,692 | 13 × 1 | 11.76 | 11.95 | −0.18 | 1.64 | 36.08 | 0.0752 |
| Confirm EMG | 40,561 | 19 × 2 | 24.88 | 24.23 | +0.66 | 1.19 | 97.39 | 0.1723 |
| Workload, STEW, internal benchmark | 3,552 | 48 × 1 | 50.00 | 49.97 | +0.03 | 4.14 | 19.71 | 0.1539 |
| Memory | 1,458 | 38 × 1 | 39.03 | 38.98 | +0.04 | 9.43 | 21.26 | Withheld |
| Attention, eyes | 39,533 | 56 × 1 | 17.21 | 17.23 | −0.01 | 2.30 | 18.66 | 0.1443 |
| Attention, eyes + scalp (sensitivity) | 39,533 | 56 × 1 | 17.21 | 17.07 | +0.15 | 2.51 | 15.79 | Withheld |

## Decomposition

The unit is **pp²**. Offset is squared overall bias. Map shape measures how much the mean residual varies across bins. The next terms measure the additional variation across people within bins and across visits within each person and bin. These increments add to the finest available weighted mean of squared cell residual means, before rounding. ECE and Brier are separate measures.

| Signal | Offset | Map shape | Person | Session | Person and visit unresolved | Total |
|---|---:|---:|---:|---:|---:|---:|
| ErrP, BNCI, internal benchmark | 5.6384 | 46.75 | 140.44 | Withheld | N/A | Withheld |
| P300 | 0.0330 | 5.87 | N/A | N/A | 14.27 | 20.17 |
| Confirm EMG | 0.4336 | 4.81 | 61.33 | 20.78 | N/A | 87.36 |
| Workload, STEW, internal benchmark | 0.0008 | 24.05 | N/A | N/A | 560.07 | 584.11 |
| Memory | 0.0020 | 110.43 | N/A | N/A | Withheld | Withheld |
| Attention, eyes | 0.0002 | 11.55 | N/A | N/A | 317.68 | 329.22 |
| Attention, eyes + scalp (sensitivity) | 0.0211 | 23.38 | N/A | N/A | Withheld | Withheld |

**N/A** marks an inapplicable term. With one visit, person and visit differences cannot be separated. **Withheld** marks privacy suppression when the supporting subset or its complement fell below five people or ten rows. We also withhold the associated references, total and Brier score to prevent reconstruction.

### Reference means in pp²

Each pair gives **size-matched permutation / Bernoulli**. The permutation shuffles residuals inside each parent group while preserving exact child counts. The Bernoulli reference draws independent outcomes at the recorded probabilities with groups fixed. Only the latter applies to offset.

| Signal | Offset | Map shape | Person | Session | Unresolved |
|---|---:|---:|---:|---:|---:|
| ErrP, BNCI, internal benchmark | 0.2092 | 2.09 / 2.46 | 11.89 / 11.53 | Withheld | N/A |
| P300 | 0.0156 | 0.12 / 0.28 | N/A | N/A | 3.29 / 3.52 |
| Confirm EMG | 0.0370 | 0.37 / 0.38 | 6.96 / 6.37 | 5.76 / 6.06 | N/A |
| Workload, STEW, internal benchmark | 0.4335 | 3.90 / 4.28 | N/A | N/A | 203.50 / 208.38 |
| Memory | 1.6140 | 11.89 / 7.64 | N/A | N/A | Withheld |
| Attention, eyes | 0.0339 | 0.14 / 0.18 | N/A | N/A | 4.10 / 4.18 |
| Attention, eyes + scalp (sensitivity) | 0.0335 | 0.18 / 0.24 | N/A | N/A | Withheld |

All 13 disclosed increments beyond offset exceeded both central 95% reference ranges. Each upper-tail fraction was 0.001 with 999 draws. The [aggregate](results/aggregate.json) gives ranges, signed excesses, tails, occupied cell counts and supported row fractions. Neither reference preserves full temporal dependence. These are descriptive comparisons. Fold-specific fits, sparse cells and differing score distributions can contribute. The order of splitting assigns interactions to later terms. The study provides no causal attribution, detector ranking or live calibration guarantee.

## Known shifts and limits

The [earlier curves](../../wiki/questions/ghost-calibration-report.md) and [visit inventory](../../wiki/questions/ghost-multisession-inventory.md) give context. A score-dependent gap alone cannot establish drift over time.

### Error · BNCI, internal benchmark

Earlier high-score overprediction persisted in part under [beta calibration](../../wiki/questions/ghost-errp-recal-results.md). Here the beta model held out each person across both visits. The person increment exceeded both references. Calibration person, task and error prevalence can differ. A [separate study](../../wiki/questions/ghost-iwane-fresh-results.md) found different recalibration behavior across visits. Six people give little evidence about other devices.

### Surprise · P300

Earlier curves underestimated midrange target frequency. The present person-specific models tested later runs of the same visit. Flash design, target frequency and electrode layout limit transfer. A target flash does not establish felt surprise.

### Confirm · EMG

Earlier high-score bins were sparse. The two-visit analysis found variation at both levels despite low pooled ECE. Electrode placement and typing mix may change. The baseline used the whole session retrospectively. Space presses cannot validate a designed confirmation gesture.

### Workload · STEW, internal benchmark

The earlier residual changed sign near the decision region. The large unresolved term combines person and visit. Rest and task recordings define the labels. Recording order and artefacts may contribute. The study cannot estimate day effects or graded workload.

### Memory

Mean bias was near zero despite substantial map-shape error. The [past-only memory screen](../2026-12-21-ghost-mattered-online/README.md) failed. This replay fixed history at 60 silent trials. Study position, history and recall prevalence may change. Later recall does not establish personal importance.

### Attention

[Both lapse screens failed](../2026-12-21-ghost-attention-lapse/README.md) despite low pooled ECE. The eye-only and scalp-augmented arms used the same opportunities. Time on task, earlier responses and probe context may differ. This single-visit analysis gives no basis for alerts.

## Reproduction

From the repository root, use the registered local inputs and a fresh output name. The runner sets one CPU thread and hides GPUs. Outputs stay under the private data root.

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-12-21-ghost-shifts/run.py --output new-shift-replay
```

The run used Python 3.12.16, NumPy 2.5.4 and SciPy 1.18.1. The runner checks frozen files and parent metrics. Aggregate agreement cannot independently authenticate every historical score or fit.
