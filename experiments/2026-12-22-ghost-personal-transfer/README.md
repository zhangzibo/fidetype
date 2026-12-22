# Can an early eye setting improve a later scalp EEG forecast?

**Both registered screens failed.** The eye setting helped estimate the same person's scalp baseline. Using that estimate to forecast slow or missed responses gave **higher** Brier loss than scalp EEG alone (0.170807 vs 0.154340). The small gain over the same model without a personal setting fell below the registered margin and its interval included zero.

[Registration](prereg.md) · [Input lock](freeze.json) · [Full-precision group results](results/aggregate.json) · [Person model design](../../wiki/questions/ghost-person-model.md)

## What the replay tested

The replay scored **14,504 late Go opportunities in 56 people**, with 2,728 lapses (18.81%). A lapse was a qualifying press at least 500 ms after the cue or no qualifying press. Each forecast used a four-second window ending about 100 ms before the cue. Both sensors had to pass the same quality checks for every arm.

For each person, 128 early windows supplied six unlabelled eye-electrode (EOG) log-power means. A ridge regression fitted on 40 other people mapped these to 32 scalp EEG means. The transfer arm T subtracted this fixed estimate from current scalp features. It had no access to that person's early scalp features, current EOG or labels. Seven folds rotated 40 fitting, eight calibration and eight held-out people. Only middle blocks supplied labels for fitting and calibration. Late blocks were reserved for evaluation in this analysis. Earlier studies used these recordings.

## Forecasts

Lower Brier loss is better. Gain is control minus T, so a positive value favors transfer. Loss and personal absolute bias weight people equally. Expected calibration error (ECE) and signed bias pool rows. Bias is observed minus predicted probability. Personal absolute bias averages the absolute bias of each person.

| Arm | Brier | Paired gain [95% interval] | ECE | Bias | Personal absolute bias |
|---|---:|---:|---:|---:|---:|
| T · Transferred eye setting | 0.170807 | — | 0.091299 | 0.014997 | 0.157668 |
| S · Scalp alone | 0.154340 | −0.016468 [−0.035320, −0.003414] | 0.041549 | 0.025065 | 0.134932 |
| Z · T with population setting | 0.171686 | 0.000878 [−0.000006, 0.001837] | 0.094378 | 0.014464 | 0.159238 |
| S-own · Scalp with own scalp setting | 0.159315 | −0.011492 [−0.020191, −0.004273] | 0.047631 | 0.014475 | 0.143566 |
| E · Eye alone | 0.154829 | −0.015979 [−0.034443, −0.003530] | 0.040427 | 0.018449 | 0.137842 |
| E-own · Eye with own eye setting | 0.154529 | −0.016279 [−0.034682, −0.004076] | 0.043140 | 0.022960 | 0.137961 |
| E-static · Early eye setting alone | 0.152217 | −0.018591 [−0.038557, −0.003644] | 0.033643 | 0.021225 | 0.135325 |
| C · Fitting prevalence | 0.153388 | −0.017420 [−0.036283, −0.004516] | 0.021642 | 0.021642 | 0.141234 |

- **Transfer.** T needed gains of at least 0.001 over both S and Z with positive lower bounds. Neither comparison passed. Z keeps T's readout and probability map, so it isolates the contribution of the individual setting. S uses its own readout and map.
- **Calibration.** T predicted 0.173089 on average. Its absolute pooled bias met the 0.03 limit. Its ECE exceeded 0.05 and its personal absolute bias exceeded S by 0.022736 (limit 0.01).
- **Stronger comparison.** T also lost to all five additional controls, including the constant forecast. The JSON includes every loss interval and paired difference in personal absolute bias.

## Does matching the person matter?

Each person had three alternative donors in the same fold and sampling stratum. Each of 9,999 draws reassigned whole settings one-to-one without self-matches. The same donor stayed fixed across a recipient's rows. The paired gain compares correct matching with each recipient's average over all three alternatives. The draw distribution is a separate descriptive reference.

| Loss | Correct | Mean wrong | Paired gain [95% interval] | Draw mean [central 95%] | Draws ≤ correct | Lower tail |
|---|---:|---:|---:|---:|---:|---:|
| Forecast Brier | 0.170807 | 0.171915 | 0.001108 [0.000047, 0.002235] | 0.171921 [0.171257, 0.172542] | 2 | 0.0003 |
| Standardized scalp baseline MSE | 2.729323 | 2.950935 | 0.221612 [0.151510, 0.287634] | 2.951449 [2.822349, 3.116818] | 0 | 0.0001 |

Correct matching passed the wrong-person forecast check. For baseline reconstruction it also beat the fitting population mean (MSE 2.939919) by 0.210597 [0.090190, 0.375516]. Baseline MSE averages squared errors across 32 components after scaling by fitting standard deviations. Lower tails include ties and add one to numerator and denominator.

The paired intervals use 10,000 whole-person bootstrap draws within fold and stratum, conditional on fixed models and donor pools. Training sets overlap and donors are shared. The wrong-person draws exclude identity matches. These comparisons cannot establish biological specificity. Common hardware, eye artifacts or task context could carry across the two electrode groups. A fixed offset changes a linear forecast's intercept and preserves within-person ordering under the same monotone map. This single-session result leaves cross-device transfer, drift, missing sensors and live use open. EOG measures electrical activity around the eyes, distinct from gaze position.

## Reproduction and disclosure

[ATTLAPSE](https://doi.org/10.5281/zenodo.17314289) · [Source and creator attribution](../../wiki/entities/attlapse-sart-dataset.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This analysis derives new baseline estimates and aggregate comparisons from the recordings.

The [registration](prereg.md) and freeze are from `9bca9ef7`. The [runner](run.py), [analysis](personal_transfer.py) and [nine generated tests](test_personal_transfer.py) are from `74cb178f`. All nine passed before replay, including held-person mutation checks, an independent fold calculation, matched draws and disclosure tests. The terminal source and freeze hashes match those revisions. The report check reproduced both decisions and the contrast arithmetic from the terminal aggregate alone.

With the registered inputs available, run from the repository root with a fresh private output name.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-personal-transfer/run.py --output g7-transfer-02
```

The runner verifies the 224-file manifest and uses one complete matching parent cache or extracts all inputs afresh. Keep the input receipt private. The published aggregate contains group results, versions and source hashes. A populated reliability bin with fewer than five people or ten rows suppresses its arm's entire table to prevent subtraction. Seven tables are withheld. C's only populated bin spans [0.1, 0.2) and contains all rows and all people. No fold or stratum breakdowns are released.
