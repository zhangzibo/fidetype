# T12 first-word errors by session, 2026-12-06

**T12 met the coverage and per-item criteria but failed precision among commits (T-F).** Each seed committed on 103 of 700 items, above the minimum of 70. Fourteen committed first words were wrong. Errors accounted for 2.00% of all items (one-sided 95% upper bound 3.11%) and 13.59% of commits (one-sided 95% lower bound 8.41%, above the 5% limit). Seeds 2 and 3 used the same recordings and had identical session counts. [T12 aggregate](t12.json) · [Registered rules, §9](../plan.md)

| Phase-C outcome | Session numbers | Commits | Wrong |
|---|---|---:|---:|
| Uncertified, below the block commit minimum | 12, 16, 17, 18, 20, 24 | 0 | 0 |
| Certified, zero errors | 13, 14 | 16 | 0 |
| One error each | 5, 7, 8, 9, 11, 15, 19, 21, 22, 23 | 76 | 10 |
| Two errors each | 6 (4 commits), 10 (7 commits) | 11 | 4 |

Errors occurred in 12 of 14 certified sessions. Ten sessions used a threshold of 0.99 and contributed 11 errors in 62 commits. The other four used 0.97 or 0.98 and contributed 3 in 41. Certification tests wrong commits per block item and requires at least three block commits. Accuracy among subsequent commits is a separate endpoint. Neither alarm fired. All reference first words were in the route vocabulary. The descriptive nulls produced zero commits on 2,000 uniform and 2,000 shuffled streams. Word selection on real signals remains a separate question. The optional T12 word-route shadow was unavailable. [Session evidence](t12.json) · [Certification rule, §§3b–3c](../plan.md)

**The closest T15 comparison is its fixed-decoder arm.** On each seed it certified 8 of 36 sessions and missed 13 of 94 committed words (13.83%). The T15 primary arm updated its decoder with feedback on the same sessions used to design the rule. It missed 29 of 1,046 and 26 of 958 commits (2.77% and 2.71%). T12 tested transfer to another participant and decoder with the T15-fitted score, the same one-word cap, and no decoder updates. Its 45-item check block included 40 validation items previously used for decoder and language-model selection. Phase C used the final 35 pool items per session. These differences prevent assigning the T12 errors to participant, decoder, block composition or adaptation alone. [T15 results review](notes-2026-12-06-t15-cold-results-review.md) · [Plan, §§3–4 and 9](../plan.md)

**Next discriminating check.** At the fixed 0.99 cutoff, count eligible candidates and wrong first words before session certification for T12 and fixed-decoder T15. Compare check blocks with phase C, splitting T12 check blocks by validation versus pool. Higher error confined to T12 pool items would favor a block-composition explanation. Excess errors across both T12 portions relative to fixed T15 would favor poor score transfer. Report the denominators because small groups may leave this retrospective comparison inconclusive.
