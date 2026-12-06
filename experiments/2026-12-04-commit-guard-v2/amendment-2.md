# Amendment 2 — scoring exposure to an accepted harmful update

Owner decision D-24, 2026-12-05, before the real-data run. This amendment resolves the exposure, shadow-decoder and session-39 rules in [the plan](plan.md) and [amendment 1](amendment-1.md).

1. For the HT arm, start the exposure window at the first phase-C item actually governed by the faulty decoder. Record acceptance separately. If an accepted decoder is rolled back before it governs any item and is never used, report “accepted, zero exposure” (HV for absence of a testable exposure). HR remains the label for a completed HT run with no acceptance. Existing fault and incomplete-run rules still apply.
2. Keep a frozen copy of the faulty decoder. Evaluate its shadow predictions in the registered post-exposure window to check that the fault is strong enough to test the guard. Record the live trajectory separately, including after rollback or replacement. Score actual wrong commits and detection using the live trajectory. Shadow predictions never issue commits.
3. Apply the registered minimum of six baseline-certified sessions within the post-exposure window. Count session 39 when exposure starts there and all six sessions from 39 through 44 qualify. With fewer than six qualifying sessions, report insufficient sessions to score (HV under the testability rule).

The approved core scope, registered numerical thresholds, comparison baselines and 15-hour admission cap continue to apply. Commit this dated amendment and verify the implementation before any real-data run.
