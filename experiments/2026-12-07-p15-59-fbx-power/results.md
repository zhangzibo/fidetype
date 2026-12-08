# Fixed-block power and check burden

**720 checks was the smallest tested size to meet the prospective planning screen.** With the amendment's “better” synthetic challenger, 19,998 of 20,000 sessions passed at 720 checks. At 360 checks, 14,732 passed. The 45-check design passed 22 times. This supports 720 as a planning target for a study that can supply a block of that size. The simulation cannot establish that a single session has that capacity.

| Offer-only checks | Extra checks over 45 | Minimum items in session¹ | Primary passes / 20,000 | Acceptance, % [95% MC interval] |
| ---: | ---: | ---: | ---: | ---: |
| 45 | 0 | 70 | 22 | 0.11 [0.07, 0.17] |
| 90 | 45 | 115 | 180 | 0.90 [0.77, 1.04] |
| 135 | 90 | 160 | 578 | 2.89 [2.66, 3.13] |
| 180 | 135 | 205 | 1,249 | 6.25 [5.91, 6.59] |
| 360 | 315 | 385 | 14,732 | 73.66 [73.04, 74.27] |
| 720 | 675 | 745 | 19,998 | 99.99 [99.96, >99.99] |

¹ Includes 24 adaptation items and one subsequent evaluation item. At 720 the block uses 16 times the current offer burden, an expected 360 challenger offers and 1,440 item-decodes across the two versions. Keeping the original phase-C volume costs 675 additional distinct items per proposal. Sizes between 360 and 720 were outside the fixed comparison. The minimum possible size for the planning screen is undetermined.

At 45 checks even zero observed harms cannot clear the absolute bound. With just one differing pair the absolute branch first becomes possible at 69 checks. Among the 22 primary passes at 45, 10 had identical top-1 predictions throughout and 12 passed non-inferiority. At 720, 18,676 passed non-inferiority and 1,322 passed only the absolute branch. The gate responds to disagreement even when the models' error contrast stays fixed. At 180 checks the large-gain challenger passed 79.97% of blocks with shared wrong texts versus 59.75% when wrong texts differed.

**False acceptance.** At the finite joint-null boundary there were zero false acceptances in 20,000 blocks at each size (two-sided exact 95% upper limit 0.0185% per size). In the harm regime there were 0/19,437 at 45 and 0/20,000 at 720, conditional on the realized block violating both margins. Among primary sessions at 45, just 11 realized blocks violated both margins, so 0/11 has an upper limit of 28.49%. At 720 none violated both margins and the conditional rate there is undefined. The boundary simulations support the production bound only for the designs exercised.

With the session-level mixture at 720, 10,059/10,060 acceptable blocks passed and 0/9,940 unsafe blocks passed. The marginal pass rate was 50.30% [49.60%, 50.99%]. Session type changes the usefulness of waiting for a larger block. Even the small-change regime passed 87.80% of 720-item blocks, all through the absolute branch. A pass does not establish improvement in accuracy.

The plan specifies the exposure coin, exact finite-block null, regimes, seeds and sizing screen. The CSV contains all 48 cells, branch counts, exact Monte Carlo intervals and separate denominators for acceptable and unsafe realized blocks. Blank entries denote an empty denominator. Costs are in check items and decodes. There is no measured time per check, subject-level generalization, repeated-proposal error guarantee, LTT outcome or clinical performance estimate here. A real study needs an independently reviewed and committed protocol, a suitable inventory and unchanged downstream checks. [Plan](plan.md) · [All simulation cells](simulation.csv)

Reproduce from this directory with CPU Python, HIP and CUDA visibility set to `-1`, and `OMP_NUM_THREADS=1`.

```sh
python -IB power.py > simulation.csv
python -B -m pytest -q test_power.py
```
