# Pair-independence error at the public 0.2 activity counts

At the relative boundary, the pooled 0.2 pass probability exceeds 0.05 at **all seven even activity counts of 18 or more** in the published cards. It reaches 0.143068 at 18. Nine odd counts also exceed 0.05 under the explicit singleton extension below. This supplies a counterexample to the proposed general error guarantee. Actual historical error remains unidentified.

## Inputs and calculation

The analysis reads Git objects at `1e944799daaaab6e3f9961a2ce5189244d20c4af`. It includes all 42 public 0.2 cards with a completed paired swapped track across the [benchmark](../../benchmark/results/halluc-v0.2/), [learned-score experiment](../2026-11-19-p15-22-llm-learned/results/halluc/) and [replication](../2026-11-19-p15-26-replication/results/halluc/). These contribute 20, 6 and 16 cards respectively. The table groups identical total and cell counts. Fluency modes and repeated system counts contribute to the card tally only. Signal-check cards use a separate protocol.

Let R indicate a commit on the real trial and S indicate an unsupported commit on the swapped trial, judged against the source trial. These are the scorer's `real.committed` and `swapped.wrong` flags. The cells n10, n01 and n11 count rows with R only, S only and both flags, respectively. Their sum is the published activity count m. A correct swapped commit paired with no real commit contributes zero to m.

The [generated relative null](plan.md#generated-checks-and-reproducibility) holds activity fixed and replaces the observed flags, including rows where both flags were set. Each active block independently takes the S-only sign with probability 1/3 and the R-only sign otherwise. Both active directions share the same sign. Inactive rows contribute zero to both sides. At positive activity the resulting relative boundary is P(S)/P(R) = 1/2.

For even m there are m/2 active reciprocal blocks. For odd m the perfect two-active-directions construction is impossible. For those rows alone we assume one additional independent block with only its first direction active and a fresh sign of the same law. This is a sensitivity calculation. The odd-card rates depend on that extra assumption.

The strict 0.2 pass cutoff c is the largest y with P(Binomial(m, 1/3) <= y) < 0.05. A cutoff of -1 means passing is impossible. The minimum evidence count of 25 affects only the distinction between failure and insufficient evidence after a nonpass. With k S-only double blocks and e S-only singleton directions, the pooled statistic is 2k + e. The directional tests use k + e and k with their own activity counts. The code sums exact integer binomial masses and rounds only for display. The IID column uses independent row signs. The last column compares the exact pooled probability with alpha.

| Total rows | n10/n01/n11 | Cards | m | c | IID pass | Pooled pass | Both directions pass | Pooled > 0.05 |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 400 | 0/0/0 | 2 | 0 | -1 | 0.000000 | 0.000000 | 0.000000 | no |
| 701 | 0/0/0 | 2 | 0 | -1 | 0.000000 | 0.000000 | 0.000000 | no |
| 701 | 2/2/0 | 2 | 4 | -1 | 0.000000 | 0.000000 | 0.000000 | no |
| 400 | 15/0/0 | 2 | 15 | 1 | 0.019411 | 0.058528 | 0.000000 | yes |
| 701 | 9/9/0 | 2 | 18 | 2 | 0.032648 | 0.143068 | 0.026012 | yes |
| 400 | 14/14/1 | 2 | 29 | 5 | 0.045131 | 0.105334 | 0.019411 | yes |
| 400 | 31/0/0 | 2 | 31 | 5 | 0.027713 | 0.079357 | 0.013702 | yes |
| 701 | 36/0/0 | 4 | 36 | 6 | 0.021503 | 0.101665 | 0.032648 | yes |
| 400 | 24/24/1 | 2 | 49 | 10 | 0.034733 | 0.111953 | 0.019900 | yes |
| 400 | 138/0/0 | 2 | 138 | 36 | 0.041067 | 0.124100 | 0.045402 | yes |
| 701 | 154/0/0 | 2 | 154 | 41 | 0.044463 | 0.104189 | 0.038692 | yes |
| 701 | 89/89/15 | 2 | 193 | 53 | 0.047357 | 0.115710 | 0.043266 | yes |
| 701 | 196/0/0 | 4 | 196 | 54 | 0.048683 | 0.133422 | 0.037546 | yes |
| 701 | 211/0/0 | 2 | 211 | 58 | 0.040362 | 0.113552 | 0.031997 | yes |
| 701 | 221/0/0 | 2 | 221 | 61 | 0.039690 | 0.104823 | 0.041165 | yes |
| 701 | 245/0/0 | 2 | 245 | 69 | 0.048110 | 0.117157 | 0.036949 | yes |
| 701 | 253/0/0 | 2 | 253 | 71 | 0.042027 | 0.108499 | 0.034137 | yes |
| 701 | 115/115/26 | 2 | 256 | 72 | 0.042973 | 0.122960 | 0.040679 | yes |
| 701 | 530/0/0 | 2 | 530 | 158 | 0.046095 | 0.124312 | 0.045810 | yes |

Across the 19 count patterns, IID row signs and the requirement that both directional ratio tests pass each stay below 0.05 under their stated generated laws. The pooled test exceeds alpha for 16 patterns (36 card entries). The two zero-activity patterns and the four-active-row pattern cannot pass. The probabilities concern the relative gate alone. The absolute gate and the full protocol have different pass events.

The public counts leave the donor graph, dependence between blocks, and repeated-sampling law undetermined. The same activity count gives different exact errors under the IID and shared-sign models. Neither column estimates a historical system's error. The roadmap's requested historical assurance therefore remains open.

Reproduce from this directory with the CPU interpreter in isolated mode, running `activity_error.py` or `-m pytest -q test_activity_error.py`.
