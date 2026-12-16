# One offline confirmation channel on EEGMMI

Draft dated 2026-12-15 for [P12-09](../../wiki/questions/roadmap-standard.md#p12-09-guard-for-actions).
Software design only. No registration, data use, fitted decoder or measurements.
The question is how often a fixed confirmation filter passes an unintended
response as its retention of intended responses increases.

## Source and attribution

The [PhysioNet EEGMMI v1.0.0 page](https://physionet.org/content/eegmmidb/1.0.0/),
checked 2026-12-15, lists the Open Data Commons Attribution License v1.0.
Before any release, verify compliance with the attribution terms and include
all three citations PhysioNet requests for the dataset, the original
publication and PhysioNet itself. This metadata check grants no approval
to access data, run the study or release material.

## Freeze before use

Use only unilateral fist imagery runs for the proposed binary proxy task.
Exclude baseline, motor execution and bilateral runs. In the selected runs,
`T0` marks rest and contributes no trial. Map `T1` (imagined left fist)
to no confirmation and `T2` (imagined right fist) to intended confirmation.
Use one decision per cue with one hypothetical pending
offer. A negative cue represents a benign alternative response. Neither
cue establishes a person's consent. This tests the shape of a tradeoff.
It cannot establish numeric replication of a different trial protocol.

Before access, verify the licence, permitted use and annotation mapping.
Before scoring, obtain independent review and commit a final plan fixing
the run list, window, exclusion rules, score producer, quality gates,
software versions and subject inventory. Stop if the labels or dependency
structure do not support the design. No selection using observed scores.
Keep all identifiers, trial flags and probabilities local.

Assign each participant one stable nonnegative integer across all runs.
Sort eligible participants by SHA-256 of the UTF-8 string
`action-confirmation-v1/<decimal subject number>` (ascending hex digest,
numeric ID as tie breaker). For N participants take the first floor(N/3)
for fitting, the next floor(N/3) for calibration and the rest for test.
Keep sessions, repeated cues and all derived windows with their person.
Use the same fixed opportunities per person. Freeze the complete keyed
trial inventory before extracting scores. Resolve repeated or overlapping
windows before the freeze. Require both classes per person.

Fit all transforms, decoder parameters, probability scaling and any
eligibility settings on fit participants alone. Lock the producer before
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

## Review and remaining work

The [decoded action provenance proposal](../../spec/decoded-action-provenance.md)
and the [guard guide's threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions)
document the design and its limits. A provenance link alone cannot
authenticate input or consent. Independent review passed for the offline
design and generated scorer only. The CPU evaluation on EEGMMI remains
pending.

Generated check from the repository root with CPU masks set:

```powershell
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider experiments/2026-12-15-action-confirmation/test_frontier.py
```
