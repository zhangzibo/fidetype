# Commit-guard replay results

The feedback-updated decoder met the registered 5% error bound on both T15 seeds. The frozen guard exceeded that limit on T12. The harmful-decoder tests did not establish whether the guard contains a fault. All results come from recorded sessions with simulated feedback. [Plan](plan.md) and [final scoring amendment](amendment-2.md)

| Replay | Scored items | Commits | Wrong commits | Errors among commits | Registered outcome |
|---|---:|---:|---:|---:|---|
| T15, feedback updates, seed 2 | 4,495 | 1,046 | 29 | 2.77% | P across the two seeds |
| T15, feedback updates, seed 3 | 4,495 | 958 | 26 | 2.71% | P across the two seeds |
| T12, frozen guard, same decisions on both seeds | 700 | 103 | 14 | 13.59% | T-F |

On T15, the one-sided 95% upper error bounds were 3.76% and 3.75%. Both runs exceeded the minimum of 450 commits. The frozen T15 decoder made 13 errors among 94 commits on each seed. On T12, the one-sided 95% **lower** bound was 8.41%, above the 5% limit. The two seeds used the same T12 recordings and produced identical decisions. [T15 independent review](results/notes-2026-12-06-t15-cold-results-review.md) and [T12 independent review](results/notes-2026-12-06-t12-cold-results-review.md)

For both harmful-decoder tests, seed 2 failed the pre-check. On seed 3, the frozen faulty decoder would have committed on only 101 of 2,191 items (4.61%) at the score floor. The plan required at least 10% for an informative stress test. The combined label was **HV-pre** for each test. The [T15 review](results/notes-2026-12-06-t15-cold-results-review.md) gives the exposure, error and detection counts by seed and matched baseline.

The [T15 aggregate](results/results.json) and [T12 aggregate](results/t12.json) contain the run and session measures. The core GPU job completed in 10.45 hours. T12 ran separately on CPU.
