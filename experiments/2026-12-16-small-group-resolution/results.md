# Exact resolution of a grouping of small groups

**Verdict — `limited-power`.** The whole-group test can reject at 5% even
though every group falls below the 20-assignment screen. With eightfold
error odds in the smallest group, it rejects only 7.54% of the time.

The [plan](plan.md) was committed in `97de5293` before analysis.
The [CPU runner](run.py) evaluated all 210 placements of four errors on
ten synthetic items. For each placement it compared the observed statistic
with all 2,520 labeled groupings of sizes 2, 3 and 5, including ties.
Maximum within-group support was 2, 3 and 10 respectively.

| Registered measure | Exact fraction | Percent |
|---|---:|---:|
| Minimum attainable p-value | 24 / 2,520 | 0.95% |
| Conditional type I error | 5 / 210 | 2.38% |
| Conditional power | 208 / 2,758 | 7.54% |

Only scores 5,200 and 5,700 reached the rejection threshold. Their five
placements carried 208 units of alternative weight. Power exceeded the
exact type I error but fell below the 80% target. All six checks passed.
The [aggregate summary](results/summary.json) gives all nine attainable
scores and their tails. This result concerns only the registered synthetic
design and makes no individual inference.
