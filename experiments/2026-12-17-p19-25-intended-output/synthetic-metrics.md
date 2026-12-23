# Paired commit checks with generated flags

The [study plan](plan.md) is still a draft. This exercise checks arithmetic
only. It reads no recordings and produces no study result.

From the repository root, with the CPU environment in [AGENTS.md](../../AGENTS.md),
run the generated cases with

```powershell
.venv\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -q experiments/2026-12-17-p19-25-intended-output/test_intended_metrics.py
```

## Inputs and outputs

Call [score_synthetic](intended_metrics.py) once per simulated participant,
decoder tier and fixed candidate setting. Each synthetic trial supplies one
duration in milliseconds and four Boolean decisions. The baseline and gated
decisions each have a matched noise decision. The caller supplies all four
flags together. This checks the pairing arithmetic only. A future producer
must verify the noise generation, duration and pipeline settings.

The report keeps intended, unintended and instructed inner trials separate.
Each group reports counts, commits per trial and commits per minute of total
exposure, including trials with no commit.

| Field | Meaning |
|---|---|
| `baseline_minus_gated` | Net reduction. For intended trials this is the net cost. |
| `lost`, `gained` | Baseline commits removed and new commits added. Both can occur even if the net change is zero. |
| `fraction_of_baseline_lost` | Removed commits divided by baseline commits. |
| `gated_to_baseline_ratio` | Gated commits divided by baseline commits. For intended trials this describes the observed ratio at the supplied setting. |
| `baseline_minus_noise`, `gated_minus_noise` | Signed difference from the same setting on duration-matched noise. |

## Provisional interval convention

Supply the draw count, central interval level and random seed explicitly.
For each activity independently, sample its contributing blocks with
replacement. Keep all decisions and exposures together within each block.
Compute paired differences in each draw before taking the two percentiles.
These marginal intervals do not estimate joint uncertainty across activities.

An absent activity or undefined ratio gives `None`. A single block yields
points only. Any draw with a zero denominator withholds that ratio interval.
Constant draws can give identical endpoints, including zero for no commits.
Such endpoints give no evidence of a safety bound.

## Remaining dependencies

The [waiting note](../../wiki/questions/decision-queue.md#p19-25-waiting-note-2026-12-18)
estimates Dryad access around 2027-01-08. The next input is the minimal set
from §2 of the draft in `<bci-data>/raw/kunz-inner-speech/`. Check only its
README and headers for feature compatibility, session dates, trial labels and
task coverage (C1–C4). The plan still needs independent review and a freeze.

The exercise does not set the split, fit a projection, choose a threshold
for 95% of baseline intended commits, compute word error rates, or perform
the one-sided test. The study must specify calibration, handling of ties
and sparse blocks, interval and test rules, and noise replication before use.
