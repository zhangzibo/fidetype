# Wrong-commit bounds under prompted truth and simulated feedback

**2026-12-07.** Simulated feedback gave a lower wrong-commit upper bound than prompted truth in all ten completed T15 commit-guard runs. In the two primary feedback-updated runs (FB-U1), the simulated user missed 6 of 57 errors and 9 of 66 errors. These misses lowered the upper bounds by 0.1448 and 0.2161 percentage points. In the four U2 stress runs the reductions ranged from 0.6121 to 0.8909 points. These are descriptive differences between two upper limits. They do not give a confidence interval for the difference or a measured human error-noticing rate.

## Per-run comparison

Each truth or feedback numerator counts wrong commits among **all 4,495 phase-C items** of that run. Each upper limit is one-sided 90% Clopper–Pearson (δ = 0.1). Both difference columns subtract truth from feedback, in percentage points. The final column gives the four cells among **commits only**, in the order both wrong / truth alone wrong / feedback alone wrong / neither wrong.

| Run | Commits | Truth wrong | Feedback wrong | Truth upper (%) | Feedback upper (%) | Upper difference (pp) | Rate difference (pp) | Paired commit counts |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| F-U1-s0 | 169 | 52 | 46 | 1.3892 | 1.2438 | -0.1454 | -0.1335 | 46 / 6 / 0 / 117 |
| F-U1-s1 | 161 | 44 | 39 | 1.1952 | 1.0732 | -0.1220 | -0.1112 | 39 / 5 / 0 / 117 |
| FB-U1-s0 | 1157 | 57 | 51 | 1.5098 | 1.3650 | -0.1448 | -0.1335 | 51 / 6 / 0 / 1100 |
| FB-U1-s1 | 1240 | 66 | 57 | 1.7259 | 1.5098 | -0.2161 | -0.2002 | 57 / 9 / 0 / 1174 |
| SH-U1-s0 | 172 | 35 | 31 | 0.9750 | 0.8764 | -0.0987 | -0.0890 | 31 / 4 / 0 / 137 |
| SH-U1-s1 | 182 | 43 | 40 | 1.1708 | 1.0976 | -0.0732 | -0.0667 | 40 / 3 / 0 / 139 |
| F-U2-s0 | 185 | 48 | 22 | 1.2924 | 0.6518 | -0.6406 | -0.5784 | 22 / 26 / 0 / 137 |
| F-U2-s1 | 171 | 52 | 27 | 1.3892 | 0.7770 | -0.6121 | -0.5562 | 27 / 25 / 0 / 119 |
| FB-U2-s0 | 849 | 77 | 40 | 1.9886 | 1.0976 | -0.8909 | -0.8231 | 40 / 37 / 0 / 772 |
| FB-U2-s1 | 856 | 80 | 48 | 2.0600 | 1.2924 | -0.7676 | -0.7119 | 48 / 32 / 0 / 776 |

## Registration and evidence

The original stage-2 registration specifies phase C, prompted truth from the true commit loss, user feedback from the simulated observed commit loss, and δ = 0.1. It named E2, which produced zero commits. Before the follow-up GPU replay, the roadmap explicitly designated P15-81 as an eligible replay and required per-run bounds for repeated items. This is a retrospective application of that method to the entire registered ten-run roster. It adds no new decision rule. Seeds and arms reuse recordings from one participant, so each row stands alone. The replay's own primary safety test used a 95% upper bound. [P5-48 registration](../2026-11-30-p5-48-label-sources/plan.md) · [P5-58, gap 454](../../wiki/questions/roadmap-standard.md#p5-58-two-label-source-bounds-on-a-replay-that-commits) (already present at launch revision `165e1c2`) · [Commit-guard plan §§3b, 5, 6](../2026-11-29-commit-guard-safety/plan.md)

The public aggregate contains two jointly defined event counts. A `correction` is a wrong commit the user noticed (both labels wrong). A `silent` event is a wrong commit the user missed (truth alone wrong). For a correct partial prefix, the simulator sets both commit losses to zero even if the remaining offer is rejected. For complete commits, the simulator keeps correct text and either corrects or misses wrong text. These branches assign both labels to every commit and cannot produce a feedback-only wrong commit. The counts satisfy `corrections + silent == wrong` on every run. The fourth cell is the number of correct commits. The analysis uses the recorded joint events directly. Shadow policies, prompted calibration items and offers contribute no commits to these tables. [Prefix simulator and phase-C counters](../2026-11-29-commit-guard-safety/cg.py) · [Complete-commit simulator](../../src/fidetype/trust/adaptive.py) · [Aggregate source](../2026-11-29-commit-guard-safety/results/results.json)

To reproduce the rates at full precision, run `python experiments/2026-12-07-p5-58-committing-replay/compare.py` from the repository root with Fidetype installed. It reads only the published aggregate (Git blob `1c25b522de6a3d766f4cc855ca55b9287abaab3d`), checks the ten run identities and all 36 session totals in each run, and writes aggregate JSON to stdout. The generated test compares the calculation with the original paired-label function. [Comparison script](compare.py) · [Generated checks](test_compare.py)
