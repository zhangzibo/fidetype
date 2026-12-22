# G4.1.3 amendment 1 | Replay restricted to complete recordings

2026-12-21. The [original replay](prereg.md) at `6bfe4598` remains **invalid**. It stopped at the clock check in [decode](run.py#L75) before gesture outcomes. The subsequent clock-only audit found one empty recording and one short recording with a backward step, from different people. The other 43 clocks passed. No gesture outcomes informed this amendment.

Commit and independently review this amendment, [its pins](amendment-1.json), the new runner and generated checks before a separate replay. Do not repair files, rerun the original as valid or combine the two results.

## Fixed inclusion rule

Verify the pinned original runner, [freeze](freeze.json), documents and archive. Require the original 15 folders, each with one file for each of the three tasks. Check all 45 members, including CRCs, before scoring. Select by structure and device time only.

1. Exactly one member has no sample rows. Accept an empty member or a valid header alone. Blank data rows, malformed headers and single-sample files do not qualify.
2. Exactly one other member has a single negative step, all remaining steps strictly positive, last minus initial timestamp below 5,000,000 microseconds, and median step including the reversal in [7,000, 10,000] microseconds. Require a different folder from the empty member.
3. All other 43 members must pass the original structure and clock rules. Missing openness remains subject to the original fallback. Any different inventory or fault pattern invalidates this replay before gesture scoring.

Exclude both affected people in full, including their four otherwise usable files. Retain **13 people and 39 files**, with all three tasks per person. Never choose replacements or drop anyone else. Report these counts and both exclusion reasons only in aggregate.

## Analysis and limits

Apply every original measurement and reporting rule to the retained set. This includes the lid fallback, both schedules, one-shot thresholds, denominators, 50% coverage checks and the five-person closure check. If any group fails, suppress outcomes across all five groups of that track, including pooled zeros, active exposure and intervals.

Sort the 13 retained folder keys lexically. Use one `numpy.random.default_rng(413).integers(0, 13, size=(10000, 13))` draw. Keep all tasks together for each sampled person and use the same indices for every group and track. Retain the original ratio, percentile, zero-match and undefined-denominator rules. No other change.

The estimates apply only to people with complete recordings. Recording failure could be related to behavior or tracking conditions. Excluding whole people preserves pairing but could bias the rates in either direction. The bootstrap cannot correct this selection. This remains offline replay without intent labels or authorization.
