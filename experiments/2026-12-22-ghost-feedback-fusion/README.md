# Does feedback EEG help detect a wrong selection?

**The three-score model beat the best single score, but the registered fusion screen failed.** Mean individual AUROC was 0.885698 for the combined model and 0.862276 for gaze, a paired gain of **+0.023423** [0.005701, 0.045657]. Machine evidence plus gaze already reached 0.885019. Adding feedback EEG to that pair gave **+0.000679** [−0.003959, 0.007518], with matched permutation p = 0.265. This replay did not establish an incremental benefit from feedback EEG.

The separate **calibration check passed**. The controls did not establish a robust gain. These are offline comparisons on a previously studied cohort.

[Registration](prereg.md) · [Input lock](freeze.json) · [Amendment 1](amendment-1.md) · [Amendment lock](amendment-1.json) · [Full-precision group results](results/aggregate.json)

## What entered the analysis

**`g7-joint-01` remains INVALID.** The original runner stopped at “no complete flash”. A marker-only check found one eight-sample opening phase in Train and one in Test without a flash or corresponding display. Their cause is unknown. The amended run `g7-joint-02` used `--amendment-1` to omit only these two intervals from phase enumeration. It preserved sample positions, the 205-sample flash window and the 176-sample choice lag.

| Role | Files | Raw phases | Opening intervals omitted | Remaining phases | Display rises | Complete flashes | Truncated flashes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 51 | 307 | 1 | 306 | 0 | 49,572 | 1,836 |
| Test | 321 | 1,927 | 1 | 1,926 | 1,926 | 64,676 | 11,556 |

**All 1,926 recorded selections were retained.** Each remaining Test phase ended at a display rise. The 1,926 held-out predictions covered all 16 people and 232 wrong selections (12.05%). Every arm used the same rows. The forecast estimated the probability of a wrong choice after feedback. Truth compared the recorded choice with the target immediately before the display rise. The choice marker supplied the time reference. Actual screen onset and whether the person noticed the error are unknown.

Each person supplied their own Train files for P300 and gaze calibration. M reconstructs machine evidence from complete pre-display flash responses. G measures pre-display gaze agreement and spread. Both can compare their evidence with the recorded choice once available. E uses about 0.8 seconds of EEG starting at the choice marker. The Test target and correctness stayed out of the feature inputs. O uses ocular and peripheral EEG proxies. P uses the preceding EEG window.

Each of 16 folds used 11 people to fit error scores, four others for probability calibration and single-score selection, and one held person for evaluation. The combined models learned from scores generated out of person within the fitting set. Gaze won the calibration comparison in all 16 folds. It also had the highest mean among the three fixed single scores M, G and E.

## Discrimination and controls

AUROC measures how often an error receives a higher score than a correct choice, counting ties as half. The primary result averages individual AUROCs equally. Pooled AUROC is secondary. Expected calibration error (ECE) and Brier loss pool selections. Lower values are better for both losses.

| Model | Mean AUROC [95% interval] | Pooled AUROC | ECE | Brier |
|---|---:|---:|---:|---:|
| G · Gaze | 0.862276 [0.785542, 0.928183] | 0.821921 | 0.040406 | 0.078109 |
| M · Machine | 0.612835 [0.536427, 0.685100] | 0.560533 | 0.019946 | 0.106634 |
| MG · Machine and gaze | 0.885019 [0.821419, 0.940563] | 0.851362 | 0.032273 | 0.076914 |
| MGE · Machine, gaze and feedback EEG | 0.885698 [0.821243, 0.941228] | 0.851036 | 0.033080 | 0.077148 |
| E · Feedback EEG | 0.482972 [0.422324, 0.536326] | 0.490049 | 0.031307 | 0.107299 |
| O · Ocular control | 0.499397 [0.443803, 0.573418] | 0.474090 | 0.037003 | 0.108278 |
| P · EEG timing control | 0.467029 [0.423398, 0.519245] | 0.486972 | 0.025289 | 0.107743 |
| MGO · MG with ocular control | 0.884064 [0.819872, 0.940343] | 0.849303 | 0.030515 | 0.077017 |
| MGP · MG with EEG timing control | 0.885405 [0.819674, 0.941402] | 0.850978 | 0.031287 | 0.076411 |
| MGOE · MG with ocular control and feedback EEG | 0.885690 [0.820745, 0.941760] | 0.850123 | 0.031558 | 0.077218 |
| constant · Calibration prevalence | 0.500000 [0.500000, 0.500000] | 0.485374 | 0.022990 | 0.107602 |

| Comparison | Paired AUROC gain [95% interval] |
|---|---:|
| MGE − chosen single | +0.023423 [0.005701, 0.045657] |
| MGE − best fixed single | +0.023423 [0.005701, 0.045657] |
| MGE − M | +0.272863 [0.157108, 0.382317] |
| MGE − G | +0.023423 [0.005701, 0.045657] |
| MGE − E | +0.402726 [0.319501, 0.487592] |
| MGE − MG | +0.000679 [−0.003959, 0.007518] |
| MGE − MGO | +0.001634 [−0.004163, 0.008844] |
| MGE − MGP | +0.000294 [−0.005534, 0.007774] |
| MGOE − MGO | +0.001626 [−0.002672, 0.007744] |
| E − 0.5 | −0.017028 [−0.077676, 0.036326] |

Intervals use 10,000 shared whole-person bootstrap draws with predictions fixed. The best fixed single was recomputed in each draw. Training sets overlap and some people had few errors. The intervals describe variation across people conditional on those fits.

The screen required positive lower bounds against both single-score comparisons, M and MG, plus a matched upper tail ≤ 0.05. The MG comparison and the alignment check failed. In 999 draws, the runner shuffled E logits within each person's file among selections close in MG probability. All 1,926 rows were movable. The mean shuffled gain was −0.000092. With ties included, 264 draws matched or exceeded the observed gain, giving (264 + 1) / 1,000 = 0.265. The three additional contrasts against ocular and timing controls all included zero. The evidence cannot identify a neural mechanism or establish equivalence.

## Gaze and selection mode

In **CBGazeNo**, the online speller chose using EEG alone. Adding feedback EEG to MG gave −0.003122 AUROC in this mode. In other modes the original choice could itself use gaze. The mode comparisons are descriptive and use the same fitted predictions.

| Mode | All selections / errors | Eligible people | Eligible selections / errors | G | MG | MGE | MGE − MG |
|---|---:|---:|---:|---:|---:|---:|---:|
| CBGazeNo | 492 / 75 | 13 | 403 / 75 | 0.985024 | 0.977087 | 0.973965 | −0.003122 |
| CBGaze01 | 486 / 44 | 13 | 396 / 44 | 0.899805 | 0.884377 | 0.889550 | +0.005172 |
| CBGaze10 | 468 / 46 | 13 | 378 / 46 | 0.973658 | 0.972784 | 0.974157 | +0.001374 |
| CBGazeReal | 480 / 67 | 12 | 360 / 67 | 0.593127 | 0.624759 | 0.635238 | +0.010479 |

The score columns show mean individual AUROC. Mode-specific individual and pooled AUROCs include only people with both outcomes in that mode. All selections still contribute to overall evaluation and calibration.

## Reliability of the combined score

MGE met both point-estimate criteria. ECE was 0.033080 [0.018526, 0.085317] against a limit of 0.05. Brier loss was 0.077148 [0.048703, 0.110185], below 0.107602 for the fold-specific calibration prevalence. MG had slightly lower Brier loss than MGE. The ECE interval extends above the limit, and 1,499 selections fell in the lowest bin. The pooled pass does not guarantee accurate probabilities in every bin or for each person.

| Predicted error probability | Selections | Errors | Mean prediction | Observed fraction |
|---|---:|---:|---:|---:|
| [0.0, 0.1) | 1499 | 56 | 0.0326 | 0.0374 |
| [0.1, 0.2) | 86 | 21 | 0.1459 | 0.2442 |
| [0.2, 0.3) | 66 | 24 | 0.2521 | 0.3636 |
| [0.3, 0.4) | 54 | 17 | 0.3396 | 0.3148 |
| [0.4, 0.5) | 42 | 14 | 0.4533 | 0.3333 |
| [0.5, 0.6) | 51 | 12 | 0.5448 | 0.2353 |
| [0.6, 0.7) | 34 | 17 | 0.6499 | 0.5000 |
| [0.7, 0.8) | 18 | 10 | 0.7441 | 0.5556 |
| [0.8, 0.9) | 19 | 13 | 0.8503 | 0.6842 |
| [0.9, 1.0] | 57 | 48 | 0.9632 | 0.8421 |

## Scope, disclosure and reproduction

[bigP3BCI v1.0.0, Study H](https://doi.org/10.13026/0byy-ry86) · [Source and creator attribution](../../wiki/entities/bigp3bci-study-h-dataset.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This analysis derives new scores and group comparisons from the recordings. An [earlier analysis](../../wiki/questions/ghost-deciding-results.md) used the same cohort. The replay covers one visit with personal calibration. It cannot establish prospective warning, correction benefit or live readiness.

The runner withheld the entire reliability table for E, M and O because at least one populated bin had fewer than three contributors. All rows still entered each calibration metric. For every mode, both the eligible group and its complement had at least three people. No combined subtotal of mode-eligible or excluded rows is released. Column-level missingness stays private because the aggregate does not establish contributor counts for those cells.

The registration and original runner are at `612b75fd` and `116e7d54`. The [amended runner](run.py) and [generated checks](test_feedback_fusion.py) are at `ac0189c7`. All 35 generated tests passed before the amended replay, including default rejection, clock and cutoff checks, held-truth isolation, permutation ties and complementary disclosure. The report check used the terminal aggregate and committed sources to verify hashes, row accounting, contrasts and decisions.

The recorded amended invocation used the following command from the repository root. For a separate reproduction, supply a fresh private output name. The runner refuses to overwrite a run.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-feedback-fusion/run.py --amendment-1 --output g7-joint-02
```
