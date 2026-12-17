# P4-40 · Known digital mains interference on continuous EEG

2026-12-16. Prospective engineering stress test. Freeze and independently
review this plan and the implementation before measuring any outputs.
No tuning on the recordings. Report every condition, including failures.
Any change needs a dated amendment before the affected measurement.

## Question and scope

Does the public residual line flag at 0.5 warn when known added interference
survives a correctly configured notch? How often does it warn without the
addition? [P4-31](../2026-12-01-p4-31-preset-validation/results.md)
found raw power misleading when the notch worked. Its wrong-frequency
check does not answer these questions. [P4-44](../2026-12-16-research-eeg/results.md)
established the continuous files and clock but had no mains labels.

Here the known fault is a digital addition to a real recording. Its
schedule defines exposure independently of the detector. An untouched
copy is clean **with respect to that addition only**. Native interference
can exist in either copy. This can measure misses of deliberate additions
and false flags against the digital schedule. It cannot measure the
specificity of a device fault diagnosis, establish the prevalence of
physical faults or establish downstream harm.

## Fixed recordings and pairing

Use all 13 first Train files from PhysioNet bigP3BCI 1.0.0 Study A
row/column ([source](https://doi.org/10.13026/0byy-ry86), CC BY 4.0).
Reuse the [P4-44 reader](../2026-12-16-research-eeg/check.py) at 9d162eee,
including release README and manifest pins, EDF file checksums, continuity,
nominal 256 Hz, 32 physical EEG channels in µV and finite values. No
selection by severity, spectrum, event or flag. Require 136 complete
seconds per file. Drop only the final incomplete second. Keep the original
channel order. Do not concatenate files.

For each file process an unchanged copy and six separate copies with
additions. Start each fresh at sample zero. Use the public eeg-research
preset with unit uV and line_hz 60 throughout. Keep the default notch,
band-pass, reference, scaling and artifact settings. Read full-precision
one-second reports before rounding. Require one report for every aligned
second and channel, and exact agreement of line_noisy with residual ≥0.5.
No exclusion for other flags. Discard the first 65 seconds from counts.

## Exposure labels fixed before filtering

Six bursts start at seconds 65, 77, 89, 101, 113 and 125. Each lasts
exactly six seconds, left inclusive and right exclusive. Add to every
channel. For elapsed sample time t in seconds from burst start, burst
index b from 0 and channel index j from 0, set

    phase = 2π ((j + 7b) mod 32) / 32
    carrier = A sin(2π 60 t + phase)
    steady = carrier
    varying = carrier × (1 + cos(2π 0.5 t)) / 2

Cross both shapes with A = 20, 100 and 500 µV peak envelope, spanning
weak through severe stress in fivefold steps. The varying envelope
models intermittent coupling over a two-second cycle. Both have the
same nominal carrier and peak envelope, with different total energy.
The phase rotation covers different onset phases. Hard boundaries are
intentional. No remapping, clipping or retuning. These are constructed
challenges with no assumed distribution of real-world amplitudes.

Use all 36 exposed channel-seconds per channel. Also separate the six
onset seconds from the 30 later exposed seconds. Report the six first
seconds after offset separately from the other 29 unexposed seconds.
Keep filter state across transitions. Offset responses can include
ringing. No washout claims.

## Independent residual check

An effective filter can remove a known addition. Preserve every exposure
in the primary counts. Separately measure the added component by subtracting
the untouched from the injected signal immediately after the actual
notch and band-pass, before common average or scaling. Use the ordinary
signal path, never the flag's spectral calculation. Verify this difference
against filtering the addition alone with fresh identical linear stages
(absolute tolerance 0.00001 µV, relative tolerance 0.000001). Stop on
disagreement. For each exposed channel-second take the root mean square
of this difference in µV, including any transient. Predefine strata
≤1, >1 to <10, and ≥10 µV. The endpoints distinguish a small perturbation
from one at least an order of magnitude larger. They are engineering
stress levels, with no clinical or decoder interpretation. A large
transient may be broadband. The strata never define exposure or select
recordings and do not use the flag, its frequency bins or power ratio.

## Counts and decision

The observation is a channel-second. Pool integer counts, then divide.
Report numerator and denominator for each rate. Zero denominator means
unavailable. No independence assumption, tests, intervals or population
inference. Neither files nor phases are comparison groups.

- On untouched EEG give flags / all 71 scored seconds per channel once,
  and separately at the matched exposure times. These are false-flag
  rates relative to the known addition. For each shape and level give
  flags / unexposed blocks in the mixed copy for both offset strata.
- At matched exposed times give the four flag counts (neither, untouched
  only, mixed only, both). Report missed flags / all exposed blocks
  (neither plus untouched only over total), and paired misses conditional
  on an unflagged untouched block (neither over neither plus mixed only).
  A pre-existing flag gives no evidence of new detection. Give the same
  breakdown separately for onset, later exposure and each RMS stratum.
- Evaluate 0.5 and one predeclared alternative, 0.25, on the same residuals
  with inclusive comparisons. The alternative halves the required share
  of filtered power. No grid search. Keep 0.5 unless 0.25 reduces the
  paired conditional miss rate by at least ten percentage points on
  pooled later exposures with ≥10 µV added RMS, with no additional flags
  on any untouched block or any unexposed mixed block, and no additional
  flags in the ≤1 µV exposed stratum. Require both extreme RMS strata
  represented on later exposures and a nonempty paired denominator for
  the comparison. Otherwise keep 0.5 and identify missing support.
  The minimum benefit is one extra warning per ten eligible challenges.
  Zero extra warnings on negatives or small changes is a conservative
  tradeoff because frequent warnings can make the flag unusable.
  If all conditions pass, recommend 0.25 for independent confirmation
  on this preset only. Leave library defaults unchanged either way.

## Execution boundary

One masked CPU thread, one file and one mixed condition at a time.
No real-data evaluation until review and coordination. Use isolated
repository Python with bytecode writes disabled. Inputs stay read-only.
Keep arrays in memory and publish aggregate counts only. No paths to
local recordings, identifiers, per-file rows, trial labels or signals.
Stop on input, alignment, filter, count or integrity failures. Use only
generated fixtures in implementation tests.
