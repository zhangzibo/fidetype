> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-18: context-aware guard risk on the Gaddy path (numbers say why not)

Date 2026-12-18. Roadmap item [P19-18](../../wiki/questions/roadmap-standard.md#p19-18-context-aware-guard-risk) (gap 539). No new run. Input: the stored per-item rows of the frozen P19-09 step-3 test audit (`<bci-data>/derived/2026-12-11-gaddy-emg-path/step3-test/rows-audit-test.jsonl`, read only; 99 test items × 7 conditions). Source of the gap: [results-step3.md](../2026-12-11-gaddy-emg-path/results-step3.md), section 5.

## Numbers

| | `real` (own session context) | `contextswap` (another session's affine and normalisation) |
|---|---|---|
| Guard commits | 16 | 9 |
| Commits on the same items | 5 | 5 |
| Commits only in this condition | 11 | 4 |
| Exact commits | **0 of 16** | **0 of 9** |
| Median guard risk | 0.565 | 0.615 |
| Same top hypothesis in both conditions | 15 of 99 items | |
| Correlation of the item risks | 0.461 | |

## Why the done criterion cannot be met as written

1. **The guard already reacts to a wrong context.** The median risk rises by 0.05, and commits fall from 16 to 9.
2. **Every commit is wrong in both conditions.** The criterion asks for "no loss of real commits beyond a stated margin". Here every real commit is wrong, so any rule that removes the 9 `contextswap` commits and also removes real commits makes the system better, not worse. The margin test has no meaning on this path.
3. **The defect is the commit unit, not the context.** At test WER 0.67, almost no sentence is fully right. A sentence-level guard cannot give correct commits on this path whatever its context input. This is [P19-17](../../wiki/questions/roadmap-standard.md#p19-17-word-level-or-phrase-level-commit-on-the-gaddy-path) (word- or phrase-level commit).

## Conclusion

The gap "the guard risk does not see a wrong session context" is only partly true: the risk rises under a wrong context. The audit failure (`contextswap` wrong-commit rate 0.091 > 0.05) is a case of the general failure (sentence precision 0 of 16 with the right context). A context-specific check is re-tested only after P19-17 gives a commit unit with real correct commits; then the margin test of P19-18 has a meaning. Until then the Gaddy path must withhold every sentence (the step-3 reading).

Not independently reviewed.
