# P5-26 preparation review

**Finding.** Against registration `0ffedd44`, the preparer accepts ambiguous source evidence. The source contract requires JSON objects keyed by trial or draw. In `assemble`, the three `dict(...)` conversions also accept arrays of key/value pairs. A generated CLI check supplied the same key twice, first with position −1 and then with its expected position. The preparer silently discarded the conflicting record and published a candidate in each of three separate checks, one per evidence table. Require each table to be a JSON object before conversion. Add a regression that checks rejection before publication for all three tables.

All nine existing generated tests passed on masked, single-thread CPU. The seed-zero partition uses 180 fit, 271 policy and 271 certification positions. Evaluation retains 701 positions and each null retains 300 draws in source order. A separate five-row check counted two eligible commits among five rows, both wrong and fluent, covering cutoff equality, missing fluency and all four actions. The fit partition alone supplies the median. Candidate and truth identity determine exactness. Missing grounding maps to infinite deficit.

The preparer checks the supplied bundle digest, pinned metadata and native scores. Historical roster identity, zero-cutoff actions, loss derivation, original null draws and release authority require independent source verification. Replay requires separate attestation of the exact projection. This review used generated inputs only.

Reviewed Git blobs for `prepare_t15.py`, `test_prepare_t15.py` and `t15-preparation.md` were `6feb40c8bf7e`, `b8ea863dce5e` and `fad1cf2e5730`, respectively.

## Object-table recheck

**PASS.** Verified `prepare_t15.py` at `07c4c2636b3d` and `test_prepare_t15.py` at `d269484476ae`. Each of the three evidence tables rejected a plain array of pairs, an array with a conflicting repeated key, and a JSON object with a duplicate key before writing a candidate. The valid generated CLI control published its candidate. All 10 focused cases passed on masked, single-thread CPU. This closes the finding above.
