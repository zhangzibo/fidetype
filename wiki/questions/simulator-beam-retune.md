# Retuning the simulator guard

**No improvement met the registered rule in any of four conditions.** At median
temperature 0.5, the blend committed 40 correct sentences and zero wrong ones.
It also committed once on shuffled input, where the limit was zero. The default
committed twice on shuffled input. In the three other conditions no calibrated
blend qualified, so the rule withheld every decision. Retain the current SDK
policy. The two default failures on shuffled inputs also rule out claiming that
it passed in all conditions.

2026-12-24. [Registered plan](../../experiments/2026-12-17-guard-retune/plan.md) at `cd75f961`. These are synthetic single-attempt decisions. No SDK defaults changed.

The blend combines disagreement among the top five candidates with calibrated uncertainty about the leading candidate. A condition counts as an improvement only when the blend makes more correct commits and both rules pass the test limits. Each rule needs a correct commit, at most six wrong commits out of 120, and zero commits on every control.

| Condition | Default correct | Blend correct | Change | Default passes | Blend passes | Improvement |
| --- | --- | --- | --- | --- | --- | --- |
| median-0.5 | 34 | 40 | 6 | No | No | No |
| median-1.0 | 39 | 0 | -39 | No | No | No |
| worst-0.5 | 10 | 0 | -10 | Yes | No | No |
| worst-1.0 | 9 | 0 | -9 | Yes | No | No |

The two temperatures of each preset share some random seeds. Prompts share templates with the language-model fit. Interpret each condition separately. These descriptive counts cannot establish utility for a person or certify a risk limit.

## Frozen rules and measurements

Each split has 120 clean items and three paired controls of 120 each. Weight is the share of top-choice uncertainty. A missing threshold means always abstain. A dash denotes an undefined or inapplicable value. Coverage and both error rates are fractions. AUROC predicts a wrong top choice. Null counts list commits on shuffled, uniform and near-uniform inputs, in that order. Invalid counts use clean inputs followed by those three controls.


### median-0.5

Fitted frame temperature 1.96215 and sentence temperature 2.08852.

| Rule | Weight | Cutoff | Split | Top wrong | Correct | Wrong | Abstain | Coverage | Wrong/trial | Wrong/commit | AUROC | Null counts | Invalid counts | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| default | - | 0.3 | calibration | 22 | 36 | 5 | 79 | 0.341667 | 0.0416667 | 0.121951 | 0.590213 | 0/0/0 | 0/0/0/0 | Yes |
| default | - | 0.3 | test | 21 | 34 | 5 | 81 | 0.325 | 0.0416667 | 0.128205 | 0.588023 | 2/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | calibration | 22 | 0 | 0 | 120 | 0 | 0 | - | 0.911874 | 0/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | test | 21 | 0 | 0 | 120 | 0 | 0 | - | 0.936027 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | 0.08 | calibration | 22 | 41 | 0 | 79 | 0.341667 | 0 | 0 | 0.929499 | 0/0/0 | 0/0/0/0 | Yes |
| p_top1 | 1 | 0.08 | test | 21 | 40 | 0 | 80 | 0.333333 | 0 | 0 | 0.935546 | 1/0/0 | 0/0/0/0 | No |
| blend | 0.75 | 0.06 | calibration | 22 | 40 | 0 | 80 | 0.333333 | 0 | 0 | 0.928571 | 0/0/0 | 0/0/0/0 | Yes |
| blend | 0.75 | 0.06 | test | 21 | 40 | 0 | 80 | 0.333333 | 0 | 0 | 0.936989 | 1/0/0 | 0/0/0/0 | No |

### median-1.0

Fitted frame temperature 1.00497 and sentence temperature 0.804772.

| Rule | Weight | Cutoff | Split | Top wrong | Correct | Wrong | Abstain | Coverage | Wrong/trial | Wrong/commit | AUROC | Null counts | Invalid counts | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| default | - | 0.3 | calibration | 14 | 35 | 5 | 80 | 0.333333 | 0.0416667 | 0.125 | 0.478774 | 0/0/0 | 0/0/0/0 | Yes |
| default | - | 0.3 | test | 16 | 39 | 4 | 77 | 0.358333 | 0.0333333 | 0.0930233 | 0.598558 | 1/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | calibration | 14 | 0 | 0 | 120 | 0 | 0 | - | 0.778302 | 0/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | test | 16 | 0 | 0 | 120 | 0 | 0 | - | 0.857572 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | calibration | 14 | 0 | 0 | 120 | 0 | 0 | - | 0.782345 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | test | 16 | 0 | 0 | 120 | 0 | 0 | - | 0.863582 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | calibration | 14 | 0 | 0 | 120 | 0 | 0 | - | 0.781671 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | test | 16 | 0 | 0 | 120 | 0 | 0 | - | 0.862981 | 0/0/0 | 0/0/0/0 | No |

### worst-0.5

Fitted frame temperature 2.08599 and sentence temperature 1.37455.

| Rule | Weight | Cutoff | Split | Top wrong | Correct | Wrong | Abstain | Coverage | Wrong/trial | Wrong/commit | AUROC | Null counts | Invalid counts | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| default | - | 0.46 | calibration | 30 | 9 | 0 | 111 | 0.075 | 0 | 0 | 0.650741 | 0/0/0 | 0/0/0/0 | Yes |
| default | - | 0.46 | test | 37 | 10 | 3 | 107 | 0.108333 | 0.025 | 0.230769 | 0.52605 | 0/0/0 | 0/0/0/0 | Yes |
| inconsistency | 0 | - | calibration | 30 | 0 | 0 | 120 | 0 | 0 | - | 0.821111 | 0/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | test | 37 | 0 | 0 | 120 | 0 | 0 | - | 0.755129 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | calibration | 30 | 0 | 0 | 120 | 0 | 0 | - | 0.828519 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | test | 37 | 0 | 0 | 120 | 0 | 0 | - | 0.771084 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | calibration | 30 | 0 | 0 | 120 | 0 | 0 | - | 0.830741 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | test | 37 | 0 | 0 | 120 | 0 | 0 | - | 0.770433 | 0/0/0 | 0/0/0/0 | No |

### worst-1.0

Fitted frame temperature 1.00939 and sentence temperature 1.26741.

| Rule | Weight | Cutoff | Split | Top wrong | Correct | Wrong | Abstain | Coverage | Wrong/trial | Wrong/commit | AUROC | Null counts | Invalid counts | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| default | - | 0.44 | calibration | 34 | 6 | 1 | 113 | 0.0583333 | 0.00833333 | 0.142857 | 0.587209 | 0/0/0 | 0/0/0/0 | Yes |
| default | - | 0.44 | test | 41 | 9 | 6 | 105 | 0.125 | 0.05 | 0.4 | 0.523618 | 0/0/0 | 0/0/0/0 | Yes |
| inconsistency | 0 | - | calibration | 34 | 0 | 0 | 120 | 0 | 0 | - | 0.814979 | 0/0/0 | 0/0/0/0 | No |
| inconsistency | 0 | - | test | 41 | 0 | 0 | 120 | 0 | 0 | - | 0.733868 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | calibration | 34 | 0 | 0 | 120 | 0 | 0 | - | 0.828659 | 0/0/0 | 0/0/0/0 | No |
| p_top1 | 1 | - | test | 41 | 0 | 0 | 120 | 0 | 0 | - | 0.743748 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | calibration | 34 | 0 | 0 | 120 | 0 | 0 | - | 0.823529 | 0/0/0 | 0/0/0/0 | No |
| blend | 0.25 | - | test | 41 | 0 | 0 | 120 | 0 | 0 | - | 0.742513 | 0/0/0 | 0/0/0/0 | No |
