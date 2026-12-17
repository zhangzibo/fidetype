# T12 replication · frozen sentence scores

Independently reviewed on 2026-12-17. This is the T12 replication
of the [registered comparison](plan.md) (`43c88bac`). The primary T15
comparison remains pending.

**Neither window method improved safe WPM.** Both prevented two wrong
commits. The sliding window also withheld three correct commits and
adaptive-window ACI withheld two. ACI and marginal bandit ACI made the
same commits as the fixed guard. Every online arm could only remove
commits from the offline set.

## Admission and replay

One participant, ten test sessions, 400 trials in original order. The
[historical guard](../2026-11-18-p5-23-learned-confidence/results.md)
used 300 score-fit and 180 certification items. Its threshold stayed at
0.28 as the offline floor. No refit or session reset occurred.

The [T12 source checks](t12-inputs.md) matched the original archive,
trial order, references and measured 20 ms bin counts. An independent
CPU reconstruction used the original producer and SDK at `d42548b2`,
pinned logits, the tuned word decoder with the T12 trigram and the saved
learned guard. All 400 binary64 scores matched both historical records
bit for bit, including scores masked in the projection. Trial identities,
choices, eligibility, fallback and exactness also matched. The earlier
memory stop contributed no rows. The complete retry started from zero.
Both generated comparison tests and the private admission check passed
before [replay](replay.py).

## Outcomes

Wrong rate uses all 400 trials. Coverage is commits divided by 400.
The final bound applies to realized wrong commits per trial under the
registered feedback simulation. Each online controller recorded 400
updates. The plain window has no distribution-free numerical bound.

| Method | Commits | Correct | Wrong | Wrong rate | Coverage | Final online bound | Safe WPM v0.2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed offline | 31 | 16 | 15 | 3.75% | 7.75% | — | 1.821 |
| ACI | 31 | 16 | 15 | 3.75% | 7.75% | 5.4625% | 1.821 |
| Sliding window | 26 | 13 | 13 | 3.25% | 6.50% | None | 1.582 |
| Adaptive-window ACI | 27 | 14 | 13 | 3.25% | 6.75% | 3.2500% | 1.675 |
| Marginal bandit ACI | 31 | 16 | 15 | 3.75% | 7.75% | 5.4625% | 1.821 |

Every arm used 36.537 neural minutes for 2,381 reference words. Safe WPM
credits only words in exactly correct commits. Version 0.2 adds reading
time for every commit, including errors, to neural and rewrite time.
The historical offline v0.1 result reproduced at 1.868 safe WPM without
reading time.

| Method | Credited words | Reading (min) | Rewrite (min) |
|---|---:|---:|---:|
| Fixed offline, ACI and marginal bandit ACI, each | 79 | 1.078 | 5.763 |
| Sliding window | 67 | 0.912 | 4.907 |
| Adaptive-window ACI | 71 | 0.940 | 4.907 |

The scorer returned `certified` for each arm and the historical check.
This status inherits the fixed guard's marginal LTT assumptions
(alpha 0.05, delta 0.10), including calibration and deployment
exchangeability. The replay cannot establish exchangeability. Among the
31 offline commits, 15 were wrong. The 5% target concerns all trials.

Feedback followed each decision immediately. The bandit observed labels
only on shown items, with zero exploration. Fallback offers typed nothing.
Each finite online bound covered its observed loss within numerical
tolerance. These results describe one simulated trajectory. They do not
predict future-session risk or establish performance with missed human
corrections.
