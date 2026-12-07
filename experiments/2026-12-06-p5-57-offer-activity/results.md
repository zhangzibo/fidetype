# Retrospective handwriting offer-gate comparison

The exposed-bank comparison returned **pass** under the registered rule. The shipped guard offered choices on 76 of 80 intended handwriting attempts. With the activity gate, it retained 76 and lost 0. The loss was 0.00% of baseline offers, against the registered ceiling of 10%. Across all 980 pairs, the runner counted 0 decision invariance failures. The gate kept the synthetic offer count at zero for rest and reduced it from 135 to zero for other movement and from 24 to zero for other modality. Results await independent outcome review.

## Synthetic controls on the exposed bank

Each row covers 300 independent generator draws conditional on these 80 previously evaluated templates. Parentheses give two-sided exact 95% Clopper–Pearson intervals. Each gated upper bound uses one-sided tail probability 0.05/3. A kind passes when its upper bound is strictly below 5%. A lower bound strictly above 5% indicates failure. The aggregate JSON includes both one-sided bounds.

| Synthetic kind | Baseline offers | Baseline rate (95% CI) | Gated offers | Gated rate (95% CI) | Adjusted upper bound | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Rest | 0/300 | 0.00% (0.00% to 1.22%) | 0/300 | 0.00% (0.00% to 1.22%) | 1.36% | pass |
| Other movement | 135/300 | 45.00% (39.28% to 50.82%) | 0/300 | 0.00% (0.00% to 1.22%) | 1.36% | pass |
| Other modality | 24/300 | 8.00% (5.19% to 11.67%) | 0/300 | 0.00% (0.00% to 1.22%) | 1.36% | pass |

## Intended handwriting attempts

Session numbers follow first appearance in the frozen target order. Each denominator includes all attempts in that session. Relative loss uses baseline offers as its denominator. Absolute loss uses all attempts and gives the decrease in offer rate. Repeated attempts within one session contribute to its counts.

| Session | Attempts | Baseline offers | Retained offers | Lost offers | Relative loss | Absolute loss |
|---|---:|---:|---:|---:|---:|---:|
| All | 80 | 76 | 76 | 0 | 0.00% | 0.00% |
| 1 | 10 | 9 | 9 | 0 | 0.00% | 0.00% |
| 2 | 7 | 7 | 7 | 0 | 0.00% | 0.00% |
| 3 | 10 | 10 | 10 | 0 | 0.00% | 0.00% |
| 4 | 6 | 6 | 6 | 0 | 0.00% | 0.00% |
| 5 | 7 | 7 | 7 | 0 | 0.00% | 0.00% |
| 6 | 7 | 7 | 7 | 0 | 0.00% | 0.00% |
| 7 | 6 | 6 | 6 | 0 | 0.00% | 0.00% |
| 8 | 7 | 7 | 7 | 0 | 0.00% | 0.00% |
| 9 | 10 | 10 | 10 | 0 | 0.00% | 0.00% |
| 10 | 10 | 7 | 7 | 0 | 0.00% | 0.00% |

## Run provenance and limits

The reviewed evaluator and tests were published in `a5e3b89`. The completed run used an empty checkpoint database, the software from `479ef80`, NumPy 2.5.4, seed 57, blank 0 and one masked CPU thread. Both guards received each identical matrix. The digest covers the generated segments in registered order. [Plan](plan.md), [frozen inputs](eligibility.md) and [aggregate results with hashes](retrospective.json).

An earlier invocation scored 80 target pairs and checkpointed 73 synthetic rest pairs before review of the new evaluator. It stopped without an aggregate report. Its private checkpoint was quarantined. The published run recomputed every pair after review, using the original inputs, seed, thresholds and denominators.

The target loss describes the original 80 exposed attempts. The three control rates describe generated inputs. The independent study still requires 300 eligible, previously unused target attempts. Rates on actual non-target activity require separately labelled recordings.
