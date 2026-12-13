# Independent review of the first P19-08 replay

**PASS for the registered U result. P19-08 remains in progress under the latest recorded scope.** The original done-when explicitly allows “or numbers say why not.” This run supplies that answer for the tested gate on greedy phoneme error rate (PER). The roadmap and handoff retain a follow-up on other T15 sessions with a tighter margin, a larger or pooled check set, and a wrong-commit endpoint. [Roadmap](../../../wiki/questions/roadmap-standard.md#p19-08-label-free-self-teaching-behind-the-update-gate) · [Handoff](../../../HANDOFF.md)

| Registered test | Independent check of the public aggregate | Result |
|---|---|---|
| H1. Does ungated poison cause measurable harm? | Fully swapped labels added 2,574 net errors per 114,330 evaluation phonemes pooled across seeds. The PER increase of 0.02251 exceeds 0.02. Its one-sided 95% lower bound is +0.00329. | Pass |
| H2. Does the gate refuse the harm? | It refused 1,827 of 3,021 added errors (60.48%) and 5 of 15 cells with a PER increase above 0.02 (33.33%). Both targets were 90%. It admitted 1,194 added errors. | Fail |
| H3. Do accepted clean updates help? | All 60 passed the gate. Across these cells, 855 errors removed and 257 added give 598 fewer errors overall. Pooled PER fell by 0.00523. Its one-sided 95% upper bound is −0.000154. | Pass |

S9 and S30 each admitted all five poisoned updates. On S9 the mean check PER increase (+0.0164) fell inside the 0.02 margin while evaluation PER rose by 0.0422. On S30 the check PER improved by about 0.020 while evaluation PER rose by 0.031. The reported exploratory 0.01 margin still missed both refusal targets (81% of added errors and 10 of 15 harmful cells). These results quantify failure on this check set. They leave the proposed gate and wrong-commit outcome untested. [Results](../results.md)

**Verification.** At `3f0f0a1b`, the runner separates the S10 learning-rate pilot, the labelled phase-B gate check, and the alternating training and evaluation items. The summariser implements the registered pooled ratios and thresholds. I reconstructed integer session totals from the published session rates and reproduced H1 and H3 with 10,000 seed-0 session bootstrap draws, keeping each session’s five seeds together. The 12 confirmatory sessions belong to one participant. Git first records the plan and results together. The report records a pre-fit hash check whose timestamp the public aggregate cannot independently establish. [Plan §§3–5](../preregistration.md) · [Runner](../run.py) · [Summariser](../summarise.py) · [Aggregate](summary.json)

**Implementation finding.** Section 3d requires refusal for any non-finite loss or weight. The runner uses CTC with `zero_infinity=True` and checks only final weights and bias for finiteness. The published zero broken-update count therefore verifies only the implemented check. The aggregate gives no evidence that this discrepancy affected a gate decision.
