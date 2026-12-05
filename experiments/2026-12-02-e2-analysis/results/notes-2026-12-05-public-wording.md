# E2 public wording audit (P15-87, gap 445)

The [reviewed result](../results.md) at `5514397` reports an offline replay of 36 sessions from one T15 participant. The primary comparison used simulated feedback and measured phase-C word error rate (WER) over the last 12 sessions for the main simulated user (U1). Each interval below is a 95% session-cluster bootstrap interval. Differences are in absolute WER units.

| Comparison | Seed 0 | Seed 1 | Reading |
|---|---|---|---|
| Feedback minus frozen (FB − F) | −0.347 [−0.476, −0.234] | −0.370 [−0.492, −0.257] | The primary learning test passed on both seeds. |
| Simpler Card rule minus feedback (CR − FB) | +0.021 [−0.006, +0.051] | +0.018 [−0.013, +0.052] | The observed gains were close. Both intervals include zero. The plan set no equivalence margin. |
| Self-training minus frozen (ST − F) | −0.050 [−0.064, −0.035] | −0.046 [−0.058, −0.034] | Small descriptive gains on both seeds. Both intervals exclude zero. The plan had no WER pass rule for self-training. |

All 24 runs had zero phase-C text commits out of 4,495 items per run. The word errors above concern decoder output. The absence of commits leaves the safety of committed text across updates unanswered.

## Surfaces checked

| Surface | Finding and disposition |
|---|---|
| [README](../../../README.md) and [docs](../../../docs/) | No claim about learning in this replay. The [trust guarantee](../../../docs/trust-guarantee.md) uses the same simulated user in a separate label-source test. |
| [Research page](../../../RESEARCH.md) | Added the completed T15 comparison. Scoped the earlier bound and gate findings to their own tests. |
| [Site sources](../../../tools/site/build.js) | The builder renders the research page from `RESEARCH.md`. The templates, including the home page, have no separate claim about the result. The research diagrams describe the goal. The progress dashboard is an internal record. |
| [Wiki overview](../../../wiki/overview.md) | Dated the T15 result to 2026-12-02. Replaced the stale run status and the description of zero commits as certification. Kept the earlier T12 pilot and gate tests separate. |

In the [T12 pilot](../../2026-11-16-f1-e2-selfimprove-pilot/results.md), each of the seven guarded arms met the 5% target across 16 daily updates. S1 divided true wrong commits by all 6,720 replay items per arm. Each arm committed only 32 to 87 times. S2 tested daily phase-C risk separately and allowed one day above 5%.
