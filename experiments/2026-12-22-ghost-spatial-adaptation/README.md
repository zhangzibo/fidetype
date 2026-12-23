# Does updating a spatial filter improve error detection?

**With 80 personal labels and no prior personal recording, starting from other people’s data helped.** The donor model with a personal update (G) beat training from those 80 labels alone (L). Mean AUROC rose from 0.80867 to 0.86223, a paired gain of 0.05356 [0.02666, 0.08084]. Brier loss fell by 0.03084. **G vs L passed** all registered checks.

**With a prior personal recording, the spatial update failed the screen.** Spending 40 labels on the update and 40 on calibration (A) gained 0.00301 AUROC [−0.00650, 0.01426] over spending all 80 on calibration (C). Mean Brier loss increased by 0.00379, above the allowed 0.002.

The donor comparison changes the training history. Against a donor model that spent all 80 personal labels on calibration (K), G gained 0.00952 AUROC [−0.00705, 0.02631]. This leaves the added value of changing the spatial filter uncertain. G also had lower point estimates of AUROC than the models with prior personal data (A and C). Both paired intervals included zero.

[Registration](prereg.md) · [Source lock](freeze.json) · [Full-precision group results](results/aggregate.json)

## What was compared

This offline replay used 16 people, two visits each and ten populated runs per visit. A nonzero cursor rotation defined an error. All ten models scored the same **3,840 held-out events, including 1,160 errors**, with 240 events per person. The runner verified the archive roster and all three visit dates before selecting the earlier two visits.

| Block | Use | Events | Errors |
|---|---|---:|---:|
| Visit 1 (S1), runs 1–8 | Source training | 5,120 | 1,571 |
| S1, runs 9–10 | Original personal calibration | 1,280 | 409 |
| Visit 2 (S2), positions 1–80 | Personal labels | 1,280 | 376 |
| S2, positions 161–400 | Evaluation | 3,840 | 1,160 |

U covers S2 positions 1–40 and V covers 41–80. Positions 81–160 form an unused buffer. Each donor model pooled 320 S1 training events from each of the other 15 people. G, K and L had no access to the recipient’s S1.

The detector used eight EEG channels in a 358-sample window after each marker at 512 Hz. A and G blended 75% source and 25% U class means and covariance to update the spatial filter. They retained the source template, normalized scores on source training rows and fitted a Platt probability map on V. Three eye-only controls used the same procedure on three electrical eye leads.

## Model results

Higher AUROC and lower Brier loss are better. Each person has equal weight. Brackets give 95% percentile intervals from 10,000 shared whole-person bootstrap draws. Expected calibration error (ECE) pools all evaluation rows in ten equal-width bins.

| Model | Training and calibration | AUROC [95% interval] | Brier [95% interval] | ECE |
|---|---|---:|---:|---:|
| Old | Personal S1, original calibration | 0.87324 [0.82493, 0.91414] | 0.11981 [0.09734, 0.14437] | 0.05015 |
| C | Personal S1, calibrate on U + V | 0.87324 [0.82493, 0.91414] | 0.11353 [0.09415, 0.13436] | 0.03061 |
| Vonly | Personal S1, calibrate on V | 0.87324 [0.82493, 0.91414] | 0.11799 [0.09805, 0.13908] | 0.03696 |
| A | Personal S1, update on U, calibrate on V | 0.87625 [0.82780, 0.91694] | 0.11733 [0.09864, 0.13762] | 0.04664 |
| K | Donors, calibrate on U + V | 0.85271 [0.79701, 0.90078] | 0.11947 [0.09718, 0.14283] | 0.02876 |
| G | Donors, update on U, calibrate on V | 0.86223 [0.81072, 0.90509] | 0.12155 [0.10109, 0.14332] | 0.04296 |
| L | Train on U, calibrate on V | 0.80867 [0.76582, 0.85017] | 0.15239 [0.13482, 0.16939] | 0.04023 |
| eyeA | Eye leads only, same split as A | 0.58387 [0.51237, 0.63849] | 0.21038 [0.20149, 0.22000] | 0.07031 |
| eyeG | Eye leads only, same split as G | 0.60672 [0.55782, 0.65084] | 0.20569 [0.19859, 0.21348] | 0.06560 |
| eyeL | Eye leads only, same split as L | 0.58529 [0.52118, 0.63905] | 0.20769 [0.19980, 0.21590] | 0.06631 |

## Paired differences

Positive values favor the left model. AUROC gain is left minus right. Brier improvement is right minus left. The intervals use paired differences within each bootstrap draw.

| Comparison | AUROC gain [95% interval] | Brier improvement [95% interval] |
|---|---:|---:|
| A vs C | 0.00301 [-0.00650, 0.01426] | -0.00379 [-0.00960, 0.00235] |
| A vs Vonly | 0.00301 [-0.00650, 0.01426] | 0.00067 [-0.00496, 0.00651] |
| A vs Old | 0.00301 [-0.00650, 0.01426] | 0.00248 [-0.00641, 0.01260] |
| A vs eyeA | 0.29238 [0.22949, 0.36149] | 0.09305 [0.07274, 0.11239] |
| G vs L | 0.05356 [0.02666, 0.08084] | 0.03084 [0.02014, 0.04153] |
| G vs K | 0.00952 [-0.00705, 0.02631] | -0.00208 [-0.01177, 0.00662] |
| G vs A | -0.01402 [-0.03026, 0.00312] | -0.00422 [-0.01397, 0.00471] |
| G vs C | -0.01101 [-0.03216, 0.00907] | -0.00802 [-0.02151, 0.00476] |
| G vs eyeG | 0.25551 [0.19939, 0.30598] | 0.08414 [0.06507, 0.10103] |
| L vs eyeL | 0.22339 [0.15454, 0.30031] | 0.05530 [0.03858, 0.07300] |
| eyeG vs eyeL | 0.02143 [-0.04007, 0.08683] | 0.00201 [-0.00795, 0.01016] |

## Registered checks

Each comparison had to pass every applicable check. Bounds below are lower endpoints of paired 95% AUROC intervals.

| Requirement | A vs C | G vs L |
|---|---:|---:|
| Mean AUROC gain ≥ 0.01 | 0.00301 fail | 0.05356 pass |
| Lower bound > 0 | −0.00650 fail | 0.02666 pass |
| Event shuffle upper tail ≤ 0.05 | 0.208 fail | 0.001 pass |
| Mean Brier increase ≤ 0.002 | 0.00379 fail | −0.03084 pass |
| Candidate ECE ≤ 0.10 | 0.04664 pass | 0.04296 pass |
| Lower bound over matched eye model > 0 | 0.22949 pass | 0.19939 pass |
| Lower bound over Vonly > 0 at equal calibration size | −0.00650 fail | Inapplicable |

**Event alignment.** Each of 999 shuffles permuted labels within person and original evaluation run. Predictions, pairing and class counts stayed fixed. The upper tail includes ties and adds one to numerator and denominator.

| Comparison | Mean shuffled gain | Central 95% of shuffled gains | Draws at least observed |
|---|---:|---:|---:|
| A vs C | 0.00012 | [−0.00700, 0.00665] | 207 |
| G vs L | −0.00133 | [−0.01919, 0.01567] | 0 |

**Person matching failed.** For A, each of 9,999 random assignments replaced U and its labels with another person’s entire U. Each donor served once per assignment. S1, V and evaluation stayed with the recipient. Observed AUROC was 0.87625 against a wrong-person mean of 0.86899 and central 95% range [0.85835, 0.87801]. Of these assignments, 641 reached or exceeded the observed result. The descriptive upper tail was 0.0642. Matching required both an A vs C pass and a tail of at most 0.05.

**Feedback sensitivity.** Excluding events flagged before the marker or with feedback onset in [0, 700) ms, without refitting, gave AUROC gain and Brier improvement of 0.00272 and −0.00347 for A vs C, and 0.05468 and 0.03136 for G vs L. These are all-person point estimates. The release omits flag counts, subgroup denominators, reliability cells and individual results. The registered minimum for a released subset and any nonempty omitted complement was five people and ten events.

## Limits

This small cohort has been studied before. Donors overlap across folds. The intervals condition on the fitted models and do not capture uncertainty from training on new donors. The two exploratory screens have no family-wise error guarantee. Eye-only comparisons and the feedback check cannot isolate a neural mechanism or rule out movement effects. The results do not establish live utility or safety.

## Source and reproduction

[Cursor rotation recordings, Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455) · [Attribution and acquisition notes](../../wiki/entities/iwane-2023-errp-multisession.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This study derives new group estimates from the recordings. It uses the [parent label parser](../2026-12-21-ghost-iwane-fresh/label_counts.py). The runner verified archive size and digest, extracted member sizes and CRCs, trigger alignment, role counts and unchanged input stamps.

The registration and lock are at `ca93adc1`. The [runner](run.py) and [generated tests](test_spatial_adaptation_g13.py) are at `562dc001`. The recorded run used Python 3.12.16, NumPy 2.5.4, SciPy 1.18.1 and MNE 1.13.2 on one CPU thread.

| Artifact | SHA-256 |
|---|---|
| Original archive | `6cb26343780c88a8af623fa86a961d85145b7eac14a5fe7ff98172a0850b15fd` |
| `freeze.json` (LF) | `1ade2c0ae8981eb698c2ad8150be3c4bd3f5b37dc25887fb38cac36e18430011` |
| `run.py` (LF) | `5d339bd641f835074aadb192ef03e0b25cf038a736aaa22d0342e009bcc80018` |
| `results/aggregate.json` (LF) | `f014a059bcf0bc428867ab770c0c363c12d71b09dbaf3d38e749b41c503a6b86` |

The recorded command follows. A reproduction requires the registered archive and extracted files under `<bci-data>/raw/iwane2023` and a fresh output name. The runner writes only `aggregate.json` under the study’s private derived directory and refuses to overwrite an existing run.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-spatial-adaptation/run.py --output g13-spatial-01
```
