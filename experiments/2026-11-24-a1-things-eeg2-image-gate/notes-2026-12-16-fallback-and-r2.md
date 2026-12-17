# A1 follow-up decisions, 2026-12-16

This retrospective uses the [registered plan](plan.md), the [November results](results.md) and their committed aggregates. A1 remains outcome B on both subjects. No new decoder, scores, study rules or rankings.

## P16-09 · No fallback needed for A1

**Do not implement NICE as a rescue for this run.** For this decision I would need a fallback if ATM-S failed the decoder validity check V1 on either subject, leaving no valid test there (outcome N). The plan reserved NICE for later work. It did not register an automatic decoder switch.

| Evidence | Subject 1 | Subject 2 |
|---|---:|---:|
| V1, 80-trial average top-1, required ≥10% | 17% | 24% |
| Actual four-trial unit top-1, 200 choices | 12.25% | 14% |
| First certification step, wrong / committed | 6 / 9 | 0 / 5 |
| Real commits, required ≥200 of 4,000 per subject | 0 | 0 |

V1 established enough signal to run the planned test. The gate then failed the utility requirement. At 90% target precision and one-sided 0.10 test level, even zero errors require 22 commits to certify (0.9 raised to 21 still exceeds 0.10). Neither first step had that many. The sequence stopped there. Subject 2's five correct decisions cannot establish precision. The [post-hoc temperature check](results.md#post-hoc-notes-not-pre-registered-they-do-not-change-the-outcome) also found no qualifying high-precision threshold. Zero real commits and zero offers leave the safety question unanswered.

Another decoder could concentrate correct predictions in its high-confidence tail. A different 80-trial average does not tell us whether it would do so on four-trial units. There is no matched NICE certification result here. The plan envisaged a separate ten-subject effort (about 104 GB). That scope is specific to the proposal. A1 measured only ATM-S costs. A NICE comparison would answer a new question and would need its own plan, implementation with MIT notice and the same controls. Reconsider a fallback if a future decoder fails its validity check, or a separate comparison if independent evidence supports materially better four-trial precision at useful coverage.

## P16-10 · Decline full decoder retraining for this R2

**The expected use of roughly seven to eight successful A1 workloads is disproportionate to what this control can resolve now.** A1's [R2 implementation](a1run.py) grouped all 1,854 concepts by text embeddings (eight clusters, seed 0). It excluded each cluster from gate ordering and certification, refit the commit and conformal thresholds, and pooled predictions for test concepts in the omitted cluster. The decoder still trained on all fit concepts. Validation selected the epoch and temperature once per subject. Test concepts were already disjoint from fit.

Both [subject 1](results/gate_sub-01.json) and [subject 2](results/gate_sub-02.json) had eight uncertified gates each, with 1,490–1,970 certification units per fold. The [pooled R2 results](results/summary.json) show 0 commits in 4,000 units per subject. The amended zero-commit rule gives a formal pass. The recorded upper limit for conditional error is 1.0. There is no empirical precision estimate, evidence of category transfer or evidence that training without a cluster would have the same result.

### What a new run would cost

The [RX 7800 XT timing table](results.md#compute) records successful process intervals of 43:49, 43:03 and 0:14 (minutes:seconds), or 5,226 seconds for both subjects. This includes scoring and gate work. Exclude the waits between launches and the one-time failed MIOpen launch. The original total including that failure was about 1.56 GPU-hours. There is no isolated training timer here.

Hold the 40 epochs, two subjects and eight folds fixed. Each of the 1,154 fit concepts contributes 10 images × 4 trials. Each trial remains in exactly seven folds, even for unequal clusters. Thus 16 fresh fits require 640 model epochs and 25,849,600 trial presentations versus 3,692,800 for A1. The two original fits saw all fit concepts and cannot substitute for clean folds.

| Planning assumption for the new work alone | Local GPU-process hours | Speedup to fit in 6 h |
|---|---:|---:|
| All successful time scales with retained training trials, 7 × 5,226 s | 10.16 | 1.69× |
| Repeat the full successful process cost per fold, 8 × 5,226 s | 11.61 | 1.94× |

These scenarios are estimates, not runtime bounds. Validation, checkpointing and startup can recur per model. Test scoring can be restricted to the held-out subset. Batch rounding, different throughput and changes to the galleries also affect timing. One average subject would take 5.08 h under the first scenario, losing the two-subject comparison. The [six-hour local stop rule](plan.md#order-and-stop-rules) applied only to A1. Had A1 reached it, the remaining subject would have been marked unrun. Both finished. It neither sets a universal budget nor allocates leftover time to a new study. A separately funded run could fit a larger budget.

The additional fits could reveal sensitivity to missing categories, including a change in whether the gate speaks. They cannot establish transfer of a useful operating point from the silent original gate. Even with sufficient compute, first seek a nonzero commit denominator on an easier decision as proposed in [A1b](../../wiki/questions/roadmap-standard.md#p16-15-a1b-image-gate-on-an-easier-decision). A smaller gallery could reuse the fitted encoder and avoid all 16 training runs, subject to a new plan and suitable evaluation inputs. This changes the question and supplies no R2 result. If a useful gate emerges or the decoder exclusion question becomes independently important, cost a new study with a timed fold. Predefine cluster exclusions for training, epoch selection and temperature fitting, address the 200-concept validation gallery after exclusion, and retain the gate controls.

Recheck the committed counts and arithmetic with [the CPU checks](test_2026_12_16_fallback_and_r2.py). They use public aggregates and generated counts only.
