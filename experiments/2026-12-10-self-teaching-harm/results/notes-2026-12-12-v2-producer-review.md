# Independent review of the v2 producer, 2026-12-12

**FAIL against the [design draft](../preregistration-v2-draft.md).** Reviewed [producer_v2.py](../producer_v2.py) at `b20f69c027a78deac21554dd7000921d360157f7` and [test_producer_v2.py](../test_producer_v2.py) at `dd3008d78bbbcb35adb636483eae0b4923f48d82`. All 13 submitted tests passed using CPU PyTorch and generated records.

1. **Actual loader identities are checked too late for the pre-fit requirement.** The gate validates the declared roster up front. The producer validates the rows returned by each loader one session at a time. With a valid roster and a duplicate final evaluation row in S26, the producer rejected the mismatch after 60 proposals had already run. Validate actual IDs and roles across all seven sessions before the first fit, then consume those same verified snapshots. A late-session corruption test should observe zero proposals.
2. **The report drops required gate and training evidence for valid cells.** The draft calls for separate local and common-bank PER deltas and actual training drops. The gate supplies both paired check counts and the kernel supplies step/drop counts. The producer keeps step/drop counts only on failure and discards both check counts on success. In the full-grid fixture, one eligible training item per cell leaves real drops even though the failure list is empty. Retain the numeric counts keyed by session, seed and arm, and test that the local and bank deltas can be recovered independently.

For valid inputs, C0 and challengers used the same evaluation snapshots. With varying reference lengths, 396 items and 596 phones became 1,980 paired item observations and 2,980 phones per arm. The role test accounted for 400 training IDs, 216 check IDs and 396 evaluation IDs with no overlap. The serialized result contained neither the generated private token nor the ID prefix.

## Focused recheck, 2026-12-12

**PASS. Both findings are resolved.** Reviewed producer blob `53f22c976527549e4f7fc17dc51d111be2579442` and test blob `8da5b62b59050e6b413ea322a5c81554c3798761`. Four focused synthetic CPU cases passed.

1. A duplicate final S26 identity in each of the training, local-check and evaluation loaders raised the expected identity error before any proposal. The producer validates all seven sessions first and uses those same snapshots for fitting and scoring.
2. All 70 session, seed and arm combinations retained their actual step and drop counts (70 steps and 3,930 drops in total). Every cell retained separate incumbent and challenger error counts for the local check and common bank. Both deltas were recoverable as zero, with 48 and 96 reference phones respectively. The full-grid report also passed the existing aggregate privacy check.
