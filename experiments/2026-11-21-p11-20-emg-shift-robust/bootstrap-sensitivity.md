# What could 40 more bootstrap draws decide?

P11-22 · 2026-12-16 · Post-hoc calculation from published aggregates

**The proposed comparison is feasible in principle, but the published counts cannot decide it.** Seven additional exceedances would miss the cutoff. Eight would pass. Neither number is observed. The [original result](results.md) remains “partly duplicates”, inconclusive. This note assesses the numerical alternative in [gap 169](../../wiki/questions/roadmap-standard.md#p11-22-firm-duplicates-verdict-for-the-emg-l-fl-calibration-draws). It adds no draws and makes no new safety claim.

## Which observations count?

The unit is a calibration draw of the L-FL sentence guard. A draw exceeds alpha if wrong commits divided by **all 1,221 fixed test prompts** exceeds 0.05. The first such count is 62. This differs from the fraction wrong among commits, the 0.10 allowance across draws and the 0.05 Fisher significance level.

| Source and field | Draws | Above alpha | Exactly 62 wrong |
|---|---|---:|---:|
| [P11-17](../2026-11-21-p11-17-emg-calibration-ci/results/results.json) `draws` at `a0993be1` | Bootstrap k01–k40 | 9/40 | 3 |
| [P11-18](../2026-11-21-p11-18-emg-above-alpha/results/results.json) `draws`, arm P at `0a756952` | Partition P01–P40 | 3/40 | 3 |
| [P11-20](results/results.json) `draws_P41_80` at `8cbd7b74` | Partition P41–P80 | 5/40 | 3 |

All 120 rows returned guards. Count the two partition blocks once. Exclude the pooled-session E arm, margin arms, reproduction checks and evaluation resamples. The [prefix study](../2026-11-21-p11-16-emg-prefix-confidence/plan.md) reuses the same 40 calibration samples for a different guard. It supplies no additional L-FL draws.

## Decision boundary

The original one-sided Fisher p-value for 9/40 versus 8/80 is 0.060391. Hold both counts fixed and assume exactly 40 additional comparable draws with binary outcomes. Let X count new exceedances. The proposed table has rows (9 + X, 71 − X) and (8, 72). With t = 17 + X total exceedances, sum C(80,i) C(80,t − i) / C(160,t) from i = 9 + X through t. C denotes a binomial coefficient. Include the observed table. Require p strictly below 0.05.

| X | Combined bootstrap | One-sided p | Passes |
|---:|---:|---:|---|
| 7 | 16/80 | 0.059948 | No |
| 8 | 17/80 | 0.040027 | Yes |
| 9 | 18/80 | 0.026139 | Yes |

Across all 41 possible X values the cutoff is **X ≥ 8**. The smallest passing observed difference is 17/80 − 8/80 = 11.25 percentage points. The earlier 18/80 illustration substitutes the historical rate for the unknown future rate.

The boundary is sensitive to one draw. With 7 or 9 partition exceedances instead of 8, the Fisher cutoff would be 7 or 9 additional bootstrap exceedances, respectively. These are counterfactuals. The [original decision function](run.py) also requires the partition count to be at most 8 for its duplicates label. Nine fails that extra condition regardless of Fisher significance. Six of the eight observed partition exceedances were one wrong commit above the limit. Two more partition draws had 61 wrong commits. The aggregates cannot say how many decisions would actually change on another test session.

## Conditional power and detectability

Condition on the observed table and the fixed calibration and test pools. Model only the **new** draw indicators as independent Bernoulli trials with common probability q under the same recipe. This treats future seeds as independent randomizations. The 40-draw conditional probability of passing is the binomial upper tail Pr(X ≥ 8), the sum of C(40,j) q^j (1 − q)^(40 − j) for j = 8 through 40.

| Assumed q | Conditional probability of passing |
|---:|---:|
| 0.100 | 4.19% |
| 0.150 | 24.41% |
| 0.200 | 56.29% |
| 0.225 | 70.64% |
| 0.250 | 81.80% |
| 0.300 | 94.47% |

For an illustrative 80% chance, q must reach about 0.24537 (between 0.24537 and 0.24538), about 14.54 percentage points above the observed partition rate. That design target differs from the smallest passing observed difference. At q = 9/40 the chance of still missing is 29.36%. Under the same binomial model for the older draws, the equal-tailed 95% Clopper–Pearson interval for q from 9/40 is approximately [0.1084, 0.3845]. Mapping its endpoints through the increasing tail gives about 6.2% to 99.6%. This illustrates parameter uncertainty, without assigning probabilities to possible q values.

Using only 40 new bootstrap draws against the fixed 8/80 would require 10 exceedances and give a 41.19% chance at q = 0.225. The combined calculation benefits from the already observed 9. Neither calculation is unconditional power for a new study. The decision to consider an extension followed inspection of the earlier comparisons. A nominal Fisher p-value from reusing them does not establish a 5% error rate across repeated looks. No extra participants or independent test sessions enter this calculation.

## What the comparison can identify

The [bootstrap runner](../2026-11-21-p11-17-emg-calibration-ci/run.py) partitions 1,224 calibration positions, then samples with replacement **separately in all three parts**. The [partition runner](../2026-11-21-p11-18-emg-above-alpha/run.py) and [extension](run.py) use the same part sizes without replacement. Below are distinct source positions, before eligibility filtering. Repeated text at different positions is a separate issue.

| Part | Partition count | Bootstrap mean distinct | Bootstrap range |
|---|---:|---:|---:|
| Fit | 306 | 192.425 | 179–203 |
| Policy | 459 | 289.800 | 277–301 |
| Learn then Test (LTT) | 459 | 289.875 | 275–301 |

Every bootstrap draw changes the weights and omits positions in every part. The learned confidence model is refit on eligible entries from the first 765 positions. The threshold calibration sees a different LTT sample too. The seed families differ (`p11-17|emg|cal` versus `p11-18|emg|cal`), so equal draw numbers do not match partitions or the seed-based calibration control selection. The shared validation-to-test session shift can interact with either procedure. It is not a separately randomized treatment here.

There are **zero** bootstrap draws with an intact fit and policy sample and only LTT resampled. Even avoiding repeats in just one size-459 part has probability 459! / 459^459 < 10⁻¹⁹⁷ under uniform replacement. Another 40 ordinary draws are therefore no practical substitute for a matched comparison. Mean distinct LTT positions were 2,612/9 = 290.22 for exceeding draws and 8,983/31 = 289.77 for the rest. This descriptive split cannot isolate the effect of repeats. A significant result would distinguish the two full sampling procedures under the model. Attributing it to LTT alone would require holding partitions, fitting, controls and evaluation fixed while varying LTT resampling.

## Can the public files supply the missing outcomes?

The [P11-17 plan](../2026-11-21-p11-17-emg-calibration-ci/plan.md) specifies the seed recipe. It can generate positions. The 40 published rows contain counts, thresholds and summaries. They omit the calibration windows, per-position model features and correctness labels needed by `fit_model`, and the inputs needed to apply each new fitted guard. A draw also checks 300 shuffled calibration inputs and evaluates original, shuffled and zero inputs on the test set. Forty comparable draws would require 40 refits and 40 × 3 × 1,221 = 146,520 test decisions if all guards return. Resampling 40 stored outcomes could only simulate the assumed rate.

The [historical timings](../2026-11-21-p11-17-emg-calibration-ci/results.md) sum to 8,730.4 seconds for the 40 draw rows, about 2.43 hours elapsed with one two-thread worker. This excludes setup and gives no one-thread runtime guarantee. Compute alone does not rule out a future run. The missing inputs prevent an aggregate-only replay. A future extension would need a prospective design, including how refusals and prior looks are handled. There is no new firm verdict here.

## Reproduction

With the repository CPU masks set, run `.venv\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -q experiments/2026-11-21-p11-20-emg-shift-robust/test_p11_22_sensitivity.py`. The [checks](test_p11_22_sensitivity.py) read only the three published aggregate files. They enumerate Fisher decisions, check the binomial tails and bracket the confidence limits. They import no experiment runner.
