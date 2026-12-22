# Amendment 1 · File-start phase markers

2026-12-22 · Prospective, before a new replay · [Original registration](prereg.md) · [Original freeze](freeze.json) · [Amendment lock](amendment-1.json)

The original run `g7-joint-01` remains **invalid**. The runner at `116e7d54` stopped at the “no complete flash” gate under registration `612b75fd`. A phase with no flash cannot provide machine evidence. The original rule also required every Test phase to end at a display rise.

## Timing diagnosis

For this amendment we checked only EDF format metadata and three marker channels (PhaseInSequence, StimulusBegin and DisplayResults) across the registered inventory. We did not inspect targets, selections, errors, EEG, gaze or predictions. Counts below concern phase-2 intervals and flashes starting inside them.

| Role | Files | Raw phases | Empty file-start intervals | Remaining phases | Display rises | Complete flashes | Truncated flashes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 51 | 307 | 1 | 306 | 0 | 49,572 | 1,836 |
| Test | 321 | 1,927 | 1 | 1,926 | 1,926 | 64,676 | 11,556 |

Both empty intervals span samples [0,8) at 256 Hz. Neither contains a stimulus rise or ends at a display rise. All other phases have a complete flash. In every Test file the remaining phase ends equal the display rises in order. The cause of the file-start state is unknown.

## Sole rule change

Only under `--amendment-1`, omit a maximal phase-2 interval from phase enumeration if it is exactly [0,8), has no StimulusBegin above 0.5 in [0,8), and has no DisplayResults above 0.5 in [0,8] including the boundary. Use the same predicate in both roles, before consulting choice or target states. Never remove samples or shift the clock. Omit this interval also from Train gaze calibration. It contributes no flash, selection or display. Do not replace, impute or drop any selection.

Require exactly the aggregate counts above, including one such omission in each role, before selection-level fitting. All original gates still apply to the remaining phases. In particular, no other empty, truncated-only or unpaired phase is admissible. Keep the 205-sample flash cutoff, exact phase-end/display equality and 176-sample choice lag. Leave every source, outcome check, split, feature, model, control, seed, threshold and disclosure rule unchanged.

The default command retains the original behavior. Independently review and commit the amendment and amended code before using the explicit option with a fresh private output name. Record the amendment digest and aggregate timing counts alongside the original freeze digest. Report the original invalidity with any amended outcome. A mismatch stops the replay without an outcome.
