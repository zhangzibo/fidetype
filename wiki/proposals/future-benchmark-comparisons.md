---
title: Future benchmark comparisons on matching units
type: overview
tags: [benchmark, governance]
sources: []
updated: 2026-12-23
---

# Future benchmark comparisons on matching units

**Under discussion.** [Proposal 5](https://github.com/zhangzibo/fidetype/issues/5) covers partial rankings only. The owner confirmed the proposed rule on 2026-12-23 ([D-68](../questions/decision-queue.md#decided)). Check objections after 2026-12-25 07:31:47 UTC under the [consensus process](../../GOVERNANCE.md#3-decision-process). Current rankings stay unchanged. The notes about repeated text and trials are separate.

## Proposed rules

- Show covered and total units for every supported submission. Compare
  full coverage separately. Rank partial entries only against peers with
  exactly the same scored units on the same track, split and target.
  Equal counts, equal reasons for a subset and a nonempty intersection
  are insufficient. Never recompute scores on an intersection.
- Restrict reuse of a test trial for training, tuning or calibration.
  Hold possible matches for review. For a track that repeats prompts by
  design, show a warning and the number of units with repeated text when
  the trial checks establish distinct trials. The initial proposal covers
  [the B2T '25 copy task](../../docs/benchmark-tracks.md#train--test-overlap-b2t25-t15-and-the-hdf5-files).
  Other tracks get no automatic exemption.
- Reserve claims about new sentences for a separate unseen-text track.
  It needs a defined split and complete text checks. A warning on the
  ordinary track cannot support that claim.

## Partial ranking discussion draft

**Should future partial entries rank only against peers scored on
exactly the same units?**

A system that covers fewer units can skip difficult examples. Equal
coverage percentages alone do not make scores comparable. We propose
keeping the full leaderboard separate and showing the number of scored
units and the total beside each partial score.

Consider five submissions for one split with four units. Assume all
other eligibility checks pass. The letters below are invented.

| Submission | Scored units | Coverage | Proposed comparison |
|---|---|---|---|
| A | a, b, c, d | 4/4 | Full leaderboard |
| B | a, b, c | 3/4 | Compare with C |
| C | c, a, b | 3/4 | Compare with B |
| D | a, b, d | 3/4 | No matching peer |
| E | Unverified | 3/4 claimed | No rank |

The scorer must establish the same track, split, target and exact unit
set from trusted records. It must reject duplicate unit identifiers.
Keep identifiers private. Show a group label and coverage only. Never
rescore a common intersection. Keep existing submissions unchanged.

Reviewers should consider whether a group of two is sufficient and
whether unmatched scores should appear without a rank. This proposal
does not change which training data are allowed.

## Private offline preview

Use only original trusted scoring inputs for proposed future submissions.
Run the [preview](../../tools/benchmark/preview_rules.py) with one
`--future` pair per candidate. A dash instead of a folder leaves that row
unranked. No official scorer, board or result file consumes this output.

```powershell
.venv\Scripts\python.exe -I -B tools/benchmark/preview_rules.py --future a.json folder-a --future b.json folder-b
```

The report uses input positions. Group numbers apply only within one
invocation. Eligible peers sort by descending eWPM with equal scores
sharing a rank (1, 1, 3). Singletons, missing scores, failed or missing
controls and uncertain evidence get no rank. These conservative preview
choices do not settle other eligibility rules. Use `--unseen-text` in a
separate invocation to preview the stricter screen. It creates no track
and cannot establish external text disjointness.

The tool uses the [reviewed comparator](../../tools/benchmark/compare-coverage.md)
for context and complete real-output keys, including prompt indices.
It trusts the scorer's overlap report and checks inline declarations.
An explicit text-hash list needs corresponding trial IDs for the same use.
The HDF5 map must report strict and possible trial checks alongside text.
Unresolved sources and declarations requiring a private auxiliary file
stay unranked. Counts by kind can overlap. Never add them to estimate
distinct units. Inconsistent evidence can stop the preview with exit 2.

The v0.2 cards do not cryptographically bind rows or declarations. This
tool cannot detect a substituted folder with matching metadata or an
omitted training source. Keep inputs private and verify provenance before
comparison. The output includes no unit keys, hashes, paths or free text.
