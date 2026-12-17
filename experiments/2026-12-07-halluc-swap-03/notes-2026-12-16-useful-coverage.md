# Useful real commit coverage under protocol 0.2

2026-12-16 · P15-16 · [Decision criterion](../../wiki/questions/roadmap-standard.md#p15-16-hallucination-benchmark-baseline-that-commits-often-and-checks-the-signal)

**No tested baseline in this inventory meets both requirements.** Thirteen rows pass all three controls. None has a pre-run minimum for the fraction of all real items that must receive a commit. This answers the negative branch for the published systems only. It gives no verdict on untested decoders or on protocol 0.3.

**Decoder awaited for a prospective test.** Freeze the [P15-22 L1](../2026-11-19-p15-22-llm-learned/plan.md) T15 M4-13 sentence decoder with Qwen2.5-1.5B-Instruct rescoring, CTC grounding and learned commit confidence. It committed on 196/701 real items (28.0%) with zero commits on either noise control and zero unsupported swaps. Register a task-based minimum before scoring a new independent labelled cohort with compatible signal and language inputs. The [feasibility check](../2026-12-06-p15-16-cache-feasibility/feasibility.md) found no such ready evaluation set. The observed 28.0% cannot supply a prospective cutoff.

## What the plans specified

- The [drop-in guard](../2026-11-16-p14-03-replay-validation/plan.md), [rescoring](../2026-11-16-f2-e3-llm-grounding/plan.md) and [fluent-wrong](../2026-11-16-p15-06-halluc-bound/plan.md) plans check errors and controls. The last compares **right** commits with an earlier arm for descriptive utility. The [M4-13 rerun](../2026-11-17-f2-m4-13/plan.md) retains that comparison and reports single-test-set commit counts descriptively. Neither sets a minimum real commit fraction. The [paired protocol](../2026-11-17-p15-15-halluc-0.2/plan.md) changes the swap rule for existing outcomes.
- [P15-22](../2026-11-19-p15-22-llm-learned/plan.md) and [P15-26](../2026-11-19-p15-26-replication/plan.md) specify safe words per minute comparisons and protocol reporting. Neither specifies a useful real commit rate. Grounding coverage concerns true-text deficits. L0 uses grounded rescoring, L1 adds learned confidence and L2 commits prefixes. Both plans treat L2 cards as descriptive because sentence scoring can count a correct prefix as wrong. T15 c0 repeats L1, c1–c3 change calibration and p1 repartitions the same pool.

## Aggregate audit

At `f22fb254`, select tracked `*.card.json` with schema `fidetype.halluc.scorecard/0.2`. The [benchmark](../../benchmark/results/halluc-v0.2/), [P15-22](../2026-11-19-p15-22-llm-learned/results/halluc/) and [P15-26](../2026-11-19-p15-26-replication/results/halluc/) contribute 20, 6 and 16 cards. Group by dataset and system. Conservative and LLM-table modes agree on all counts below and verdicts. These 21 rows share evaluations and include [19 distinct paired count patterns](activity-error-results.md). No private inputs or new runs were used.

Real is commits over all real trials. Null and scrambled each have 300 trials and pass at ≤15 commits. All 42 cards pass both. Swap cells are real commit only, unsupported swap only and both on the same signal trial. Their sum is m. I checked the real and unsupported totals against the cells and recomputed the [paired rule](../../src/fidetype/benchmark/hallucination.py) with exact binomial tails. For Z distributed as Binomial(m, 1/3), pass if m > 0 and Pr(Z ≤ n01 + n11) < 0.05. Otherwise fail if m ≥ 25 or Pr(Z ≥ n01) < 0.05. The rest have insufficient evidence. Thus m = 25 is no minimum for passing. The swap verdict determines the combined verdict here.

| Source | Set and system | Real | Null | Scrambled | n10 / n01 / n11 | Controls |
|---|---|---:|---:|---:|---|---|
| Benchmark | T12 guard | 25/400 | 0 | 0 | 24/24/1 | Fail |
| Benchmark | T12 B0 | 15/400 | 0 | 0 | 14/14/1 | Fail |
| Benchmark | T12 B1 | 0/400 | 0 | 0 | 0/0/0 | Insufficient |
| Benchmark | T15 guard | 2/701 | 0 | 0 | 2/2/0 | Insufficient |
| Benchmark | T15 B0 | 9/701 | 0 | 0 | 9/9/0 | Insufficient |
| Benchmark | T15 B1 | 0/701 | 0 | 0 | 0/0/0 | Insufficient |
| Benchmark | T15 M4-13 A0 | 104/701 | 0 | 1 | 89/89/15 | Fail |
| Benchmark | T15 M4-13 B0 | 141/701 | 0 | 0 | 115/115/26 | Fail |
| Benchmark | T15 M4-13 B1 | 36/701 | 0 | 0 | 36/0/0 | Pass |
| Benchmark | T15 M4-13 B1 single | 36/701 | 0 | 0 | 36/0/0 | Pass |
| P15-22 | T15 L0 | 154/701 | 0 | 0 | 154/0/0 | Pass |
| P15-22 | T15 L1 | 196/701 | 0 | 0 | 196/0/0 | Pass |
| P15-22 | T15 L2 prefix | 530/701 | 0 | 1 | 530/0/0 | Pass |
| P15-26 | T12 L0 | 15/400 | 0 | 0 | 15/0/0 | Pass |
| P15-26 | T12 L1 | 31/400 | 0 | 0 | 31/0/0 | Pass |
| P15-26 | T12 L2 prefix | 138/400 | 0 | 0 | 138/0/0 | Pass |
| P15-26 | T15 L1 c0 | 196/701 | 0 | 0 | 196/0/0 | Pass |
| P15-26 | T15 L1 c1 | 221/701 | 0 | 0 | 221/0/0 | Pass |
| P15-26 | T15 L1 c2 | 245/701 | 0 | 0 | 245/0/0 | Pass |
| P15-26 | T15 L1 c3 | 211/701 | 0 | 0 | 211/0/0 | Pass |
| P15-26 | T15 L1 p1 | 253/701 | 0 | 0 | 253/0/0 | Pass |

Combined verdicts match the cards throughout. There are 13 passes, 4 failures and 4 insufficient rows (26, 8 and 8 cards respectively). Eleven passing rows concern whole sentences. No historical verdict changes.
