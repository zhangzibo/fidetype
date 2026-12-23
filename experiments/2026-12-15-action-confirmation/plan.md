# One offline confirmation channel on EEGMMI

Pre-registration dated 2026-12-22 for [P12-09](../../wiki/questions/roadmap-standard.md#p12-09-guard-for-actions).
This finalizes the 2026-12-15 draft before scoring. Run once after
independent review and commit of this plan and its code.
The question is how often a fixed confirmation filter passes an unintended
response as its retention of intended responses increases.

## Source and attribution

The [PhysioNet EEGMMI v1.0.0 page](https://physionet.org/content/eegmmidb/1.0.0/),
checked 2026-12-15, lists the Open Data Commons Attribution License v1.0.
Before any release, verify compliance with the attribution terms and include
all three citations PhysioNet requests for the dataset, the original
publication and PhysioNet itself. [Access was cleared](../../wiki/questions/roadmap-standard.md#p12-10-owner-clearance-for-eegmmi-access).
Use the [verified local extraction](../../wiki/entities/eegmmidb-dataset.md#local-copy-2026-12-19)
only. Keep all outputs private.

## Freeze before use

Use only unilateral fist imagery runs R04, R08 and R12 for the binary proxy task.
Exclude baseline, motor execution and bilateral runs. In the selected runs,
`T0` marks rest and contributes no trial. Map `T1` (imagined left fist)
to no confirmation and `T2` (imagined right fist) to intended confirmation.
Use one decision per cue with one hypothetical pending
offer. A negative cue represents a benign alternative response. Neither
cue establishes a person's consent. This tests the shape of a tradeoff.
It cannot establish numeric replication of a different trial protocol.

1. Enumerate all 109 participants S001 through S109 by decimal number.
   Read each selected EDF+C once with [read_edf](../../src/fidetype/adapters/edf.py).
   Use all 64 unique channels in S001R04 header order, in microvolts
   (`uV`). Stop for missing or unreadable files, changed channels, units
   or format, unknown annotations or negative or nonfinite onsets.
2. Before splitting, exclude a whole participant if any selected run
   differs from 160 Hz, has fewer or more than 15 movement cues, has
   duplicate sample onsets or has a window crossing the next annotation
   (including rest). Record the first reason in run order, then in the
   order above.
   Round onset seconds times 160 to nearest sample, ties to even.
   Use samples [80, 400) from the rounded cue onset (0.5 to 2.5 seconds).
   Number each trial as 100 times run number plus zero-based movement
   index in time order. This gives 45 opportunities per included person.
   A short tail or nonfinite window is unavailable. Stop on any unavailable
   fit window. Retain unavailable held-out windows as missing scores.
3. Stop if fewer than three people remain or a participant lacks either
   class at label join. No substitutions or score-dependent exclusions.
   Keep annotation values separate from windows. For inventory selection
   distinguish movement from rest only.

Sort eligible participants by SHA-256 of the UTF-8 string
`action-confirmation-v1/<decimal subject number>` (ascending hex digest,
numeric ID as tie breaker). For N participants take the first floor(N/3)
for fitting, the next floor(N/3) for calibration and the rest for test.
Keep sessions, repeated cues and all derived windows with their person.
Freeze the complete keyed trial inventory before extracting scores.

Use [producer.py](producer.py). For each window take
log(1 + population variance) per channel in float64. Standardize with fit
means and population standard deviations (replace zero scales with one).
Fit one centroid per class. Use equal priors and softmax of negative half
squared Euclidean distances. No other preprocessing, scaling or tuning.
Every available cue has a final decision and its own pending offer.
Use `Gates(0.5, None, None)` with no signal-quality or entropy cutoff.
The confirmation probability must exceed 0.5 to win against null.

Fit the decoder on fit participants alone. Lock the producer before
calibration. No test-driven exclusions, threshold choice or refitting.
Keep the test labels sealed until the score ledger and rule are fixed.
Report all grid points once. The scorer checks declared split disjointness.
It cannot detect relabelled people, missing rows on both sides, training
leakage or forged flags. Independently check the frozen inventories and
producer history before any empirical claim.

## Offline interface

Call `frontier` in [frontier.py](frontier.py) with `fit_subjects` and
separate `calibration`, `calibration_scores`, `test` and `test_scores`
iterables. Only aggregate counts, rates and thresholds are returned.

- `Trial(subject, trial, intended)` is a frozen opportunity with a Boolean
  label. Trial numbers must be unique within person across runs.
- `Score(subject, trial, eligible, confidence)` carries a Boolean gate
  and a finite confirmation probability in [0, 1], even when ineligible.
  Use the confirmation class probability, never a winning null probability.
- Follow the [intent layer](../../src/fidetype/trust/intent.py) semantics.
  Eligibility requires a final top confirmation for the same still-pending
  irreversible OFFER, the fixed policy gates and the pending intent's
  threshold. A stale, cancelled, superseded or unrelated offer fails.
  Derive the flag without the cue label. Exclude the separate feedback
  route from this design. The scorer assumes the flag and adds a filter.
  It neither runs the state machine nor issues commands.
- Join by exact integer pair. Duplicate, extra or missing keys invalidate
  the analysis. For a known unavailable decision record `False, None`
  explicitly. On test, count it as a non-accept and report missing scores
  separately for negative and intended cues. On calibration, the scorer
  reports missing scores only for negative cues. Intended calibration
  scores do not affect the threshold or the report. Never discard an
  unmatched opportunity to improve a rate.

## Calibration and reporting

For each calibration participant take the maximum confirmation probability
over **all** negative cues, including ineligible trials. Substitute 1 for
a missing negative score. This conservatively bounds the eligible subset.
Use [conformal_quantile](../../src/fidetype/trust/conformal.py) on those
maxima at alpha 0.005, 0.01, 0.025, 0.05 and 0.10. With m participants,
use ascending rank ceil((m + 1)(1 - alpha)). Above m the threshold is
infinite. Report it as null with `support_limited=true` and accept none.
For example, 0.005 needs at least 199 calibration people for a finite
threshold. A forced zero is uninformative about discrimination.

Pass only an eligible scored trial **strictly above** the threshold.
Ties abstain. Plot all points with false accepts on the horizontal axis
and utility on the vertical axis. Primary rates are the mean of individual
participant rates. False accept divides passed negative cues by all negative
cues. Utility divides passed intended cues by all intended cues. Also give
pooled numerators and denominators, unscored counts, participant counts
and the fraction of test participants with any false accept.

Within-person trials may be dependent. Do not compute independent-trial
error bars. Under exchangeable participant blocks with the same opportunity
protocol, the rank argument targets any null exceedance in one new block
at a fixed alpha. It gives no simultaneous guarantee over the grid, no
conditional guarantee for a particular person and no protection against
distribution shift. Noisy negative cues do not test deliberate prompt
injection, replay, routing changes or tampering. This is no action safety
certification.

## Execution and review

The [decoded action provenance proposal](../../spec/decoded-action-provenance.md)
and the [guard guide's threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions)
document the design and its limits. A provenance link alone cannot
authenticate input or consent. This is a descriptive frontier. There is
no pass threshold or test for differences between people. With all 109
people the split is 36/36/37. Even then the first three grid points lack
support. Report all five, including any zero utility at finite thresholds.

Use CPython 3.12.16, NumPy 2.5.4 and the Fidetype 0.2.0 checkout at
the registration commit. From the repository root, synthetic checks only:

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider experiments/2026-12-15-action-confirmation
```

Only after review and commit, in the same CPU environment:

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-12-15-action-confirmation/run_eegmmi.py --run
```

[The runner](run_eegmmi.py) uses `FIDETYPE_BCI_DATA` or `~/bci-data`.
It reads `raw/eegmmidb/extracted/files` and requires a new directory
`derived/2026-12-15-action-confirmation`. It freezes `inventory.json`
before fitting and `scores.json` before joining held-out labels. Inspect
`frontier.json` and `frontier.svg` together. If a check fails, preserve
partial files and stop for review. Never commit recording-derived output.
