# Wrist extension replay, amendment 1

2026-12-21 · Prospective change to [Locked inputs and clocks](prereg.md#locked-inputs-and-clocks). The [original freeze](freeze.json) and implementation remain unchanged. Commit and independently review this amendment and the generated checks before running the amended replay.

## Original outcome

**Invalid.** The original replay at `e58e25a6` stopped while parsing a UCI signal table (`run.py`, line 72), before producing results. The structural diagnostic counted 4,237,907 complete ten-field data rows and one nine-field terminal data row. That row had a valid clock, nine present tokens and no terminating newline. There is no original detector estimate or screen verdict to carry forward.

## Sole exception

Use the identical verified ZIP bytes. Across the 72 UCI signal tables, excluding headers, require exactly 4,237,907 ten-field rows and exactly one nine-field row. Require the latter to be the final line in its member with no terminating CR or LF. All nine tab-separated tokens must be nonblank. Its timestamp must be finite and at least the preceding complete timestamp. Reject any other field count, location, missing token, clock violation or count mismatch.

Omit that one line in memory. Use its clock only for structural validation. Do not infer a class, use its channels, fill a gap or extend observation time to its timestamp. The original 5 ms grid stops at or before the preceding complete timestamp. Keep every complete row in original order. The omission can shorten a terminal episode. Apply the existing duration and coverage rules even in that case.

[Amendment pins](amendment-1.json) bind this plan to the original plan, freeze, runner and detector. Reuse all original archive checks, parsing of complete rows, Physical Action mapping and clocks, splits, features, calibration, triggers, denominators, controls and decisions. No exception applies to Physical Action. Report the original invalid status, amendment number, aggregate line counts and amended outcome separately. No member names or individual outputs.

Test missing, additional, embedded, terminated and malformed exceptions on generated tables. Check the endpoint against an all-complete reference. Exercise workbook folder numbers, activity labels and repeated valid timestamps on generated Physical Action files. Do not inspect new participant data before approval.
