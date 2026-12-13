# T15 preparer cold review, 2026-12-12

Review requires changes. The reference is the [registered plan](../plan.md) at `43c88bacf8870c8c65b276fef3fc046e81d83e71`. The plan and scorer match that commit. This review used generated inputs only.

| Reviewed file | Git blob |
|---|---|
| [T15 preparer](../prepare_t15.py) | `537518a4a9953c6217b220d462f21b3c47479870` |
| [T12 helper](../prepare_t12.py) | `1d8d95181d989b3748548192837bd3c75c3c212d` |
| [T15 tests](../test_prepare_t15.py) | `91c590b8f067fb97a36b83631e5be2fdc8868d2a` |
| [T15 guide](../t15-inputs.md) | `9467e33c416417e688f5aed5e0361b4d0c940952` |

1. **Ambiguous source join.** In `prepare_t15.py`, `validation_trials` reads the mask and feature headers by ZIP member name without checking uniqueness. An independent probe inserted a contradictory `val_eval_known.npy` before the original member in the generated session cache. Both masks had the expected shape and OOV count but excluded different trials. Candidate creation succeeded because the last member won. Reject duplicate mask names and duplicate selected feature names before using either. Add negative tests that require rejection before publication. The independent digest still binds the resulting projection.
2. **Admission schema mismatch.** In `prepare_t15.py`, `main` compares the decoded manifest count using numeric equality. Admission accepted a synthetic manifest whose JSON `n_trials` was `3.0` when the fixture required integer `3`. The guide specifies an integer. Check the exact type and add a malformed-manifest test. This does not change the number of rows scored.

All 16 experiment-directory tests passed on CPU. The historical prep and writers agree with the ordinary join on odd sorted validation positions, session order and numeric split indices. The preparer orders the joined stream by session, block and trial. Timing uses original neural bins at 20 ms. The generated commit at the inclusive cutoff has an offer fallback. The admission tests cover a common edit to a masked score, and the T12 caller retains its original pool prefix and candidate-file behavior. Real-cohort admission still requires purpose-specific authorization and an independent attestation.

## Recheck of findings 1 and 2, 2026-12-12

**PASS for both findings.** Reviewed prepare_t15.py blob `26138a33f01f2a905c046ce5bdd7ec7c252fbf1b` and test_prepare_t15.py blob `89029746d7a815d40e7b92a219d76e16c2da1a9f`. Three focused synthetic CPU tests passed, with five unrelated cases deselected.

1. Four independent cases placed a conflicting mask or selected feature before or after its original ZIP member. The preparer rejected all four before creating a candidate. The two masks had equal shape and OOV count but excluded different trials.
2. On a generated three-trial fixture, admission accepted integer `3` and rejected `3.0`, `true`, `"3"`, `null` and integer `4`. Each manifest had its own matching digest. The candidate remained byte-identical in all six cases.
