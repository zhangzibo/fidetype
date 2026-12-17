# Signal-check card for the earlier T15 word decoder

**Verdict — insufficient evidence.** In a post-hoc comparison, the guard
committed more often when it received less signal. This card covers the
earlier T15 n-gram decoder with the standard sentence guard and no separate
signal grounding check. Each condition uses the same 701 held-out trials.

| Input | Automatic commits | What the guard typed |
|---|---:|---|
| Original | 2 | Both were wrong |
| First 25% of frames | 17 | 15 proper word prefixes and 2 unsupported outputs |
| Noise mixture at 0.25 | 6 | 3 correct and 3 wrong sentences |

Neither original commit recurred under either change. All 23 new commits
occurred on distinct trials. Like the two original commits, each had a top
candidate with probability at least 0.30, at least one non-whitespace
character and a final risk score below 1.

The policy had no limit on candidate set size. Its two risk cutoffs
blocked no valid risk scores. A separate final check requires risk strictly
below 1. The saved flags do not identify which active check stopped the
original input. For any one of those checks, the count could be anywhere
from 0 to 17 for truncation and 0 to 6 for noise.

The [signal-check protocol](hallucination-benchmark.md) counts a proper
prefix as supported on truncated input. A user could still mistake it for
a complete sentence. Only four trials entered the paired test for truncation
and five for noise, both below the protocol's `m_min` of 25.
Neither result establishes resilience to signal loss.

This companion summarizes the original [conservative score card](../experiments/2026-11-25-p15-56-signal-check-tracks/results/b2t25-t15-val-eval--p14-03-guard--conservative.signal-card.json)
and [language-model score card](../experiments/2026-11-25-p15-56-signal-check-tracks/results/b2t25-t15-val-eval--p14-03-guard--llm.signal-card.json).
Both score the same decisions. See the [paired analysis](../experiments/2026-11-25-p15-56-signal-check-tracks/results/notes-2026-12-16-t15-commit-gates.md)
for the counts and limits.
