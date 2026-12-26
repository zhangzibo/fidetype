# P11-06 Toronto causal replay

Internal proposal against `f3ad0230`. No registration, approval or new measurement.

## What the counts cover

The [SDK split](../../src/fidetype/benchmark/splits/tracks-v0.2/toronto-semg.json#L9-L25) assigns [recordings by day and letter order](../../src/fidetype/benchmark/tracks.py#L453-L475). All three roles share the same 19 people. Calibration and test share day-two sessions.

| Role | Recordings | Historical press windows | Composed sentences |
|---|---:|---:|---:|
| Train, day one | 985 | 14,895 | 0 |
| Cal, first per letter on day two | 493 | 7,510 | 570 |
| Test, later on day two | 490 | 7,419 | 551 |

The [CNN totals](../../experiments/2026-11-11-emg-toronto/results/decoder.json#L218-L360) include 13,505 training and 1,390 internal validation windows on day one. [Cross-fitting](../../experiments/2026-11-11-emg-toronto/train.py#L98-L105) adds first recordings to day one for `calib_a`, predicting later recordings. Reverse fit `calib_b` predicts first recordings. Together they cover 14,929 day-two windows. Both halves have prior model exposure.

The [paced protocol](../../wiki/sources/toronto-semg-typing.md#L19-L33) implies 1,968 x (5 spaces + 10 repeated letters) = 29,520 intended presses. The 29,824 [retained windows](../../experiments/2026-11-11-emg-toronto/prep.py#L114-L138) contain 10,093 spaces and 19,731 letters (+253 and +51). The [adapter](../../src/fidetype/adapters/toronto_semg.py#L368-L397) filters by timing, space and designated letter. Net excess cannot establish complete typed sequences.

The [benchmark](../../src/fidetype/benchmark/tracks.py#L234-L252) scores [compositions](../../src/fidetype/benchmark/prepare.py#L178-L216). Test yielded 18 groups of 30 and one of 11. [Admission](../../experiments/2026-12-07-p6-15-timing-only/admission-2026-12-17.md#L20) reports 17,087 placements. [Placement checks](../../experiments/2026-12-07-p6-15-timing-only/toronto_shared.py#L258-L274) require later day-two windows. Conditional on the same 7,419-window inventory, at least 9,668 placements (56.6%) repeat a window. Public aggregates alone cannot verify that join.

## Proposed recording endpoint

- Fit from scratch on all 985 training recordings. Leave calibration unused. Seal greedy outputs for all 490 test recordings before truth release. Score pooled character edits per observed key and exact recordings, resampling whole participants for intervals. This tests known people on previously studied data, outside the composed leaderboard.
- Independently verify sample-zero alignment using keylog time minus file start plus lag. Take every logged letter (lowercase, including unexpected letters) and space in recording order within `[0, N/2000)`. Preserve leading spaces and repeats. Never fill missing presses from the protocol. Stop on missing or ambiguous evidence, unsupported keys, empty targets or [impossible CTC alignments](model.py#L29-L38).
- Transpose [SDK microvolts](../../src/fidetype/adapters/toronto_semg.py#L259-L267) to samples by 16 channels at 2 kHz. Reset per recording. Feed only the first `40 * floor(N/40)` samples to [20 ms RMS replay](replay.py#L30-L84). Count discarded samples and stop if any target falls in that suffix. No oracle timing, session scaling or [historical filtering](../../release/weights/toronto-semg-cnn.model-card.md#L51-L55).

Before registration verify bytes beyond SDK file sizes, sidecars, channel order, counters and target coverage. Freeze training, criteria, controls and budget for review. Require authorization before execution, real-source stream provenance, `trust-ready` checks and weight licence evidence with CC BY attribution.
