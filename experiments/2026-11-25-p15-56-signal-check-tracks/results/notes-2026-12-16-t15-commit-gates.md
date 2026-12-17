# T15 M4-12 degraded-input commits (P15-64)

**Post hoc, 2026-12-16.** The ordinary sentence guard accepted 17 new items
after truncation and 6 after noise mixing. Neither set included either real
commit. The two sets were also disjoint. The guard had no separate signal
grounding veto. The saved flags cannot identify which input to the sentence
rule changed enough to admit any of these 23 items.

## Paired counts

I compared the [conservative flags](b2t25-t15-val-eval--p14-03-guard--conservative.signal-outcomes.json)
and [language-model flags](b2t25-t15-val-eval--p14-03-guard--llm.signal-outcomes.json)
from `ce15bfa`. Both identify M4-12 fixed0, guard `tcfg-09baa8a632ade86e`,
seed 0. They score the same decisions. The two fluency modes agree on
every non-fluency flag. Count each trial once per track.

For each of 701 positions, pair the real and altered `committed` bits.
The [exporter](../../../src/fidetype/benchmark/hallucination.py) sorts by
item and checks for a complete index sequence. Both real commits were wrong.

| Input | Real only | Both | Altered only | Neither | Net change | Unsupported among altered commits |
|---|---:|---:|---:|---:|---:|---:|
| First 25% of frames | 2 | 0 | 17 | 682 | +15 | 2/17 |
| Noise mixture at 0.25 | 2 | 0 | 6 | 693 | +4 | 3/6 |

Of the 17 truncated commits, 15 were proper word prefixes and none matched
the full reference. The other two were unsupported. Of the six noise commits,
three matched the reference. The conservative scorer counted all five
unsupported commits as fluent and the language-model scorer counted zero.
Fluency is scored after the decision. It cannot explain a change in commits.

## Which checks passed?

At `ce15bfa`, [run_system](../run.py) loads the [baseline definition](../../2026-11-16-p15-07-halluc-bench/run.py)
with `grounded=False`. It sends all three conditions through the same
`guard.decide` call. The [saved gate settings](../../2026-11-16-p14-03-replay-validation/results/guard-t15-a0.05.json)
match the config ID in both exports.

**Three policy checks blocked zero items on every track.** The
[policy](../../../src/fidetype/trust/policy.py) has no set-size cap
(`commit_max_set = null`). The [guard](../../../src/fidetype/trust/guard.py)
clips finite risk to [0, 1]. No valid risk reaches the abstention cutoff
of 1.01 or exceeds the policy commit ceiling of 1.0. Risk equal to 1
passes both comparisons but fails the **separate final gate**. The
[streaming layer](../../../src/fidetype/trust/streaming.py) applies
[that gate](../../../src/fidetype/trust/content.py) after the policy.

| Check | Original | First 25% | Noise at 0.25 |
|---|---:|---:|---:|
| Candidate list present | At least 2 | At least 17 | At least 6 |
| Top candidate probability (`p_top1 >= 0.3`) | At least 2 | At least 17 | At least 6 |
| At least one non-whitespace character | At least 2 | At least 17 | At least 6 |
| Final risk strictly below 1 | At least 2 | At least 17 | At least 6 |
| Passed together and committed | 2 | 17 | 6 |

The 25 commits prove 25 passes of each active check across these three
conditions. A noncommit can pass some checks. For each active check,
the flags bound the number of original rejections it could explain at
0 to 17 among the truncation-only commits and 0 to 6 among the noise-only
commits. These bounds are not additive. For the 699 original noncommits,
the exports omit candidate lists, scores, content flags, risks and rejection reasons.
No paired gate traces identify the first failing check.

The [final guard](../../../src/fidetype/trust/dropin.py) had no separate
grounding veto. Its absence does not establish how many commits one would
prevent. The benchmark classified the 15 proper prefixes only after the
guard committed.

The paired rule uses the union of real commits and **unsupported** altered
commits. The denominators are 2 + 2 = 4 and 2 + 3 = 5, both below the
registered `m_min` of 25. Both cards
report insufficient evidence. This analysis changes no verdict, threshold
or score. See the [public companion card](../../../docs/t15-signal-check-card.md).
