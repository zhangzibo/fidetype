# T12 stage 2 amendment draft (unregistered)

Status on 2026-12-12: engineering draft for independent critique. It grants no authority to access participant inputs, schedule training or issue a verdict.

## Inherited design

Use the T12 chronology in the [pilot plan](../2026-11-16-f1-e2-selfimprove-pilot/plan.md) with the [v2 decoder recipe](../2026-11-13-confirmatory-t12-v2/preregistration.md). Train the base from scratch on S0-S6 train partitions, using only their validation partitions for early stopping. The historical 24-session checkpoint includes future sessions. S7 is reserved for tuning. Replay S8-S23 chronologically in within-day train, val, pool order. S19-S23 are the five primary sessions.

The [E2 registration](plan.md) specifies F, FB, SH, ST and OR, simulated users U1 and U2, seeds 0 and 1, and the guarded day and nightly updates. Preserve the phase-B holdout, both negative controls, observed versus true errors (including silent wrong commits), and the original P1-P5 thresholds. The primary comparison is live phase-C word error for FB minus F under U1, paired within each seed, with session-cluster resampling of the five primary sessions. Report the T12 result separately alongside T15. The pilot's PER and the trainer's validation PER cannot supply this endpoint.

## Decisions and evidence needed before registration

- Admit the exact 24 chronological session identities and partition hashes, eligible labels, feature dimensions and within-day ordering. Define handling of short sessions, missing labels and empty evaluation denominators before outcome access. The dry-run fixture has at least one phase-C item every day.
- Specify the T12 decoder-to-word and offer path, phoneme labels, calibration on S7 and the permissible fit grid. Resolve which day-layer initialization and nightly parameter mapping apply to the v2 GRU. Freeze the complete replay adapter and check that future sessions and phase-B items cannot train the model being tested. The seven-session base adapter alone cannot establish these facts.
- State how amendments 1-3 apply to T12, including the secondary CR/FBX runs, shadow controller, fit timing and budget accounting. The T15 S8 tuning result, day indices and hybrid backend are specific to T15. Resolve the roadmap's third user setting versus the two registered settings before any broader claim.
- Record completion of the T15 U1 runs and the actual remaining GPU budget (at least eight hours), obtain the applicable safety approval, independently review the wrapper, and commit the final amendment before any T12 run. A generated check supplies neither admission nor run evidence.
