# Cold review of the exposed handwriting bank

**Pass for the retrospective comparison.** The ten session rows sum to 80 intended attempts, 76 baseline offers, 76 retained offers and zero lost offers. Four attempts had no baseline offer. Relative loss was 0/76, within the 10% utility ceiling. The absolute decrease was 0/80, or zero percentage points. Every session had zero losses. These are finite-bank counts from repeated attempts. [Aggregate](retrospective.json) · [Results](results.md)

Each control denominator includes all 300 generated segments, including baseline withholds. Independent inversion of the binomial tails reproduced the two-sided exact 95% Clopper–Pearson intervals below.

| Synthetic kind | Baseline offers | Baseline rate (95% CI) | Gated offers | Gated rate (95% CI) |
|---|---:|---:|---:|---:|
| Rest | 0/300 | 0% (0–1.22%) | 0/300 | 0% (0–1.22%) |
| Other movement | 135/300 | 45% (39.28–50.82%) | 0/300 | 0% (0–1.22%) |
| Other modality | 24/300 | 8% (5.19–11.67%) | 0/300 | 0% (0–1.22%) |

For each kind the one-sided upper bound is `1 − (0.05/3)^(1/300)` = 1.35551%, strictly below 5%. The three upper bounds jointly have at least 95% coverage conditional on these templates. The evaluator pairs both guards on each matrix and checks the frozen draw order for seed 57. The aggregate records zero invariance failures across 980 pairs. Its evaluator and software archive digests matched independently computed digests. [Registered plan](plan.md) · [Evaluator](retrospective.py)

Keep the disclosure that an earlier invocation scored 80 target pairs and 73 rest pairs before evaluator review. The results report quarantine and a fresh complete run. This review checked the aggregate and source code only. The independent utility study still requires 300 previously unused eligible attempts. Measuring real non-target offer rates requires independently labelled recordings of each kind. [Run history](results.md) · [Eligibility](eligibility.md)
