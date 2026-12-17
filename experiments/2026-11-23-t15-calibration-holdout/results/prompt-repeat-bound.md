# Repeated prompts and the T15 Learn then Test bound

2026-12-16 · P15-60, gap 237 · Analytical sensitivity check for [P15-48](../results.md)

**Arm A can exceed the nominal 10% test level under prompt dependence.** In a generated example, a threshold with 5.01% wrong-commit risk passes with probability 11.02% instead of 9.40%. For B and R, the upper bound below stays below 10% under the stated assumptions. These are probabilities of passing an unsafe threshold, not wrong-commit rates observed on T15.

## Inputs and scope

Use repository revision `5f1141a6`. In the [committed crossing audit](crossing-audit.json) (`d0a6a29b`), select `amendment 1 (rule 5 tune set)` and each `arm_*_group_aware_split`. [Rule 6](../amendment-1.md) keeps each normalized sentence in one part. [The audit code](../holdout.py) counts a repeated group once if it has at least two items. All 120 draws per arm had zero groups crossing parts.

| Arm | Pool items / groups / repeated groups | LTT items in draw 1 | LTT groups, mean (min–max) |
|---|---:|---:|---:|
| A | 2,688 / 2,487 / 171 | 1,008 | 932.48 (915–950) |
| B | 722 / 710 / 6 | 271 | 266.66 (261–271) |
| R | 722 / 710 / 6 | 271 | 266.62 (261–271) |

The [draw code](../draw_holdout.py) requests learned sentence scores, α = 0.05 and δ = 0.10. In [`_fit_commit_score`](../../../src/fidetype/trust/dropin.py), the score model fits on the first two parts. At a fixed grid threshold, an LTT item contributes one for a wrong commit and zero otherwise. The denominator includes **all** LTT items, including abstentions. [`_risk_curve` and `ltt_threshold`](../../../src/fidetype/trust/risk_control.py) use the binomial lower tail and stop at the first failed test.

Write F(n,k,p) for Pr[Binomial(n,p) ≤ k]. With n items and K wrong commits, the test passes when K ≤ c(n), where c(n) is the largest k with F(n,k,0.05) ≤ 0.10. For example, c(1008) = 41 and c(271) = 8.

Condition on the fitted rule, split and prompt multiplicities. Assume independent sentence groups and the same marginal loss probability p for every item at this threshold, regardless of multiplicity. Allow arbitrary dependence within each group. These assumptions isolate repeats. The audit cannot establish them. In particular, shared session effects or higher risk on frequent prompts fall outside this calculation.

## Bound using only the reported counts

1. In a pool with N items, G groups and R repeated groups, a group has at most N − G − R + 2 items. Each other repeated group needs at least one excess item. This gives maximum sizes 32 for A and 8 for B and R.
2. [`_group_split`](../../../src/fidetype/trust/dropin.py) takes the nearest group boundary to each target cut. The second cut can miss by at most half the maximum group size. Both adjacent boundaries are eligible because the target cuts and endpoints are farther apart than a group. The target LTT sizes are 1,008 and 271. Thus n ≤ 1,024 or 275, respectively. The audit reports item counts for draw 1 only.
3. Select one item per group before seeing losses. With g groups, their wrong count X has distribution Binomial(g,p). Every such wrong item counts in K, so X ≤ K in every outcome. For p ≥ 0.05, Pr[K ≤ c(n)] ≤ F(g,c(n),0.05). This retains the original item cutoff. It does not substitute a group denominator into the observed rate.
4. The cutoff cannot decrease as n increases. The lower tail at fixed k cannot increase as g or p increases. Combine the largest possible n with the smallest audited g to cover each draw separately.

| Arm | Maximum n | Minimum g | c(maximum n) | Upper bound on passing an unsafe threshold | Largest K sufficient for a 10% bound by this argument |
|---|---:|---:|---:|---:|---:|
| A | 1,024 | 915 | 41 | F(915,41,0.05) = 26.393% | 36 |
| B, R | 275 | 261 | 8 | F(261,8,0.05) = 9.177% | 8 |

For A, F(915,36,0.05) = 7.658% and F(915,37,0.05) = 10.269%. The 26.393% ceiling is loose because it drops all extra copies from the lower-tail comparison. It is not a prediction. The sufficient counts are diagnostics only.

For the fixed sequence, passing any unsafe threshold requires passing the first unsafe one in the predetermined order. The same upper bound therefore applies within one draw under these assumptions. It gives no simultaneous guarantee across the 120 overlapping draws.

## Exact generated example

Use the target n and round the mean g to the nearest integer. Construct d = n − g pairs and s = 2g − n singletons. These are hypothetical group sizes. The audit gives neither the per-draw multiplicities nor the losses. Give both members of each pair the same Bernoulli loss. Then K = S + 2D with independent S ~ Binomial(s,p) and D ~ Binomial(d,p).

| Model size | Singletons / pairs | Cutoff | Independent items at p = 0.05 | Shared pair loss at p = 0.05 | Independent items at p = 0.0501 | Shared pair loss at p = 0.0501 |
|---|---:|---:|---:|---:|---:|---:|
| A, n = 1,008 | 856 / 76 | 41 | 9.637% | 11.275% | 9.397% | 11.023% |
| B or R, n = 271 | 263 / 4 | 8 | 7.201% | 7.494% | 7.104% | 7.395% |

The 5% columns give the boundary limit. At 5.01% the threshold is strictly unsafe. The A example increases its pass probability by 1.63 percentage points. This can also occur in a fixed sequence if every earlier threshold abstains on all items. Earlier tests then pass with zero losses. The example makes no claim about which thresholds the fitted guard reaches.

To reproduce the table without sampling, start the binomial mass at b₀ = (1 − p)ⁿ. Generate successive masses with bⱼ₊₁ = bⱼ × (n − j) × p / ((j + 1) × (1 − p)). Sum through k to obtain F. For shared pairs sum bⱼ(d,p) × F(s,k − 2j,p) from j = 0 through min(d, floor(k/2)), using k = c(n). For the bound table, use the same recurrence at the listed maximum n and minimum g. No seed or trial records are needed.

The [registered analysis](../plan.md) is unchanged. Estimating actual inflation, changes in selected thresholds or safe WPM would require additional evidence. No decoder, private data or new hold-out outcome enters this note.
