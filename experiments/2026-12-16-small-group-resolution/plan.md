# How much resolution remains for a whole grouping of small groups?

Prospective pre-registration, 2026-12-16. Synthetic CPU study. Review and commit this plan before writing the runner, calculating any outcomes or inspecting any results.

## Question and scope

The [small-group decision](../2026-11-30-cal-scores-label-nulls/results.md#small-groups-p13-23) screens individual tests by counting distinct within-group binary assignments. It retains small groups in the whole-group comparison. When every group falls below the 20-assignment screen, can an exact test of the grouping still reject at 5%? How often does it reject when error odds are elevated in the smallest group?

The primary measure of resolution is the minimum attainable inclusive upper-tail p-value. Report the full attainable distribution, exact conditional type I error and conditional power. The statistic here measures differences in error rates. It does not reproduce the earlier commit-count statistic or change its decision rule. Make no individual decisions and no claims about participants, decoders, safety or other group sizes.

## Fixed design

Use ten distinct synthetic items numbered 1 through 10. All are eligible and committable. The fixed observed roster assigns items 1–2 to A, 3–5 to B and 6–10 to C. The labels are distinct and their sizes stay 2, 3 and 5 respectively. Each item carries one binary error flag. Exactly four flags equal one. There are no additional covariates, exclusions, blocks, pairs, splits, fitting steps or data files.

For a group of size n with k errors, its within-group support is C(n,k), where C denotes the binomial coefficient. Counting correct flags gives the same support. Require support strictly below 20 in every group for every placement. Keep all three groups intact in the observed roster. Never merge, drop or select groups based on their flags.

## Exact group-identity test

For each possible four-item error subset, treat that placement on the fixed roster as the observation. Write n_g for the size and k_g for the error count in group g. Use the size-weighted between-group squared deviation

    T = sum_g n_g (k_g / n_g - 4/10)^2.

Large T favors group structure. For exact comparisons let L be the least common multiple of the three sizes. Compare the integer

    S = sum_g (L / n_g) (10 k_g - 4 n_g)^2.

This is T multiplied by the same positive factor 100 L for every grouping. Use integer division only for exact quotients. Do not round rates or use a tolerance for ties.

Under the null all ten items are exchangeable conditional on the error total. For each observation hold the same ten items and their flags fixed. Enumerate every two-item subset for A, every three-item subset of the remaining items for B and assign the rest to C. These are all equally likely labeled groupings. Include the observed grouping once. Recompute S for each grouping with the identical rule. Do not condition on the observed group error counts. The pooled error rate is only the center of T.

Let M = C(10,2) C(8,3). Count E groupings with S at least the observed S, including all ties. The exact p-value is E/M. Reject exactly when 20 E ≤ M. Use no random tie breaking, mid-p adjustment or extra count. This is one omnibus test. The direction of the alternative below does not change the statistic or the reference distribution.

## Exact operating characteristics

Enumerate all N = C(10,4) error placements on the observed roster once each. Apply the full inner grouping test above to every placement. The outer enumeration evaluates a decision rule, without selecting a placement to report as a discovery.

- Under the conditional null each placement has weight one. Type I error is the number rejected divided by N.
- Under the sole alternative the error odds in A are eight times those in B and C, which share common odds before conditioning on four errors. Conditional on the total, assign each distinct placement weight w = 8^k_A. Power is the sum of rejected weights divided by the sum of all weights. Do not weight the inner reference distribution. Count each placement even when others have the same group counts.

Use exhaustive enumeration without a seed, simulation, interim decisions or retries on unfavorable outcomes. Stop after all placements and checks. Compare all fractions by integer cross-products.

## Checks and verdict

1. Check distinct item IDs, roster sizes, four flags set, no omissions or duplicates, N outer placements and M unique inner assignments per placement. Check that each observed assignment occurs once. Verify the individual screen above.
2. For each feasible triple of error counts summing to four, independently compute its outer frequency as the product of C(n_g,k_g) over groups. Match the observed frequencies and their sum. Weight the same frequencies by 8^k_A to check the alternative denominator.
3. Independently compute T with rational arithmetic. Check the scale identity for S. Group outer placements by S. For every observation require E times N to equal M times the number of outer placements with S at least the observed S. This checks the uniform reference and inclusive ties. Require equal scores to give equal tails, strictly decreasing tails across ascending distinct scores, and the lowest score to have tail one.
4. Reconstruct both rejection fractions from the score histogram. Check that both denominators are positive, both fractions lie in [0,1], type I error is at most 1/20 and rejection is possible exactly when the minimum p-value is at most 1/20.

Apply these mutually exclusive verdicts in order.

| Verdict | Rule |
|---|---|
| `inconclusive` | Enumeration is incomplete, the screen fails or any self-check fails. Stop and report the reason. |
| `no-resolution` | Minimum p-value exceeds 1/20. The group test cannot reject at this level. |
| `resolution-only` | Rejection is attainable but power is at most the exact type I error. |
| `limited-power` | Power exceeds the exact type I error but is below 4/5. |
| `high-power` | Power is at least 4/5. |

The 4/5 threshold is a descriptive design target for this one alternative. Report the exact fractions regardless of the valid verdict. An attainable rejection alone does not imply useful power.

## Reproduction and registered output

After review and commit, implement a standard-library runner. From the repository root use PowerShell with the CPU environment below.

```powershell
$env:HIP_VISIBLE_DEVICES = "-1"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:OMP_NUM_THREADS = "1"
.venv\Scripts\python.exe -I experiments/2026-12-16-small-group-resolution/run.py
```

Write only `results/summary.json` relative to this plan. Use a JSON object with the following fields. A fraction is an object with integer `numerator` and `denominator` retaining the original counts. Store no item rows.

| Field | Content |
|---|---|
| `design` | Object with `sizes` in A, B, C order, `errors`, `screen_min`, `alpha` (fraction), `odds_ratio`, `target_power` (fraction) and integer `score_scale` equal to 100 L |
| `placements`, `assignments_per_placement` | Integer N and M |
| `max_support` | Maximum observed within-group support for each of A, B, C in order |
| `tails` | One row per distinct S in ascending order with integers `score`, `extreme_count`, `placement_count`, `alternative_weight` (sum at this score) and Boolean `reject`. The p-value is extreme_count divided by M. |
| `min_p`, `type_i`, `power` | Exact fractions |
| `checks` | Boolean fields `enumeration`, `screen`, `frequencies`, `scale`, `tails`, `rates` |
| `verdict`, `reason` | Registered verdict string and a failure explanation, or null for the reason on success |

On an incomplete or failed check, exit nonzero. Mark unrun checks null and suppress numerical findings by setting all fields except `design`, `checks`, `verdict` and `reason` to null. Otherwise exit zero. No historical experiment is an input.
