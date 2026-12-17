# Willett handwriting · What the existing splits can certify

**Post hoc, 2026-12-16.** P14-47 has a numerical explanation for both
packaged versions. Even a perfect ranker cannot certify a threshold on
their 40-item Learn then Test (LTT) sets. Neither version demonstrated
nonzero test commits or non-vacuous safe WPM. The negative conclusion
applies to the evaluated designs. **P14-133 remains open** for a new
registration and evaluation. No split, threshold, seed or model was
selected here.

## Exact obstruction

The [calibrator](../../../src/fidetype/trust/dropin.py) tests a fixed
threshold sequence using the [binomial lower tail](../../../src/fidetype/trust/risk_control.py).
For k binary losses among n LTT sentences, alpha = 0.05 and delta = 0.10,
a threshold requires

    B(n,k) = sum over j = 0,...,k of choose(n,j) × 19^(n-j) / 20^n ≤ 0.10.

The denominator includes abstentions. Since the tail increases with k,
the best possible value is B(n,0) = 0.95^n. At 40 it is **0.1285122**.
Even 44 yields 0.1046740. At 45 it falls to 0.0994403. The first sample
sizes permitting zero, one and two losses are respectively **45, 77
and 105**, by exact comparison at each boundary and its predecessor.
Adding a trial cannot increase the lower tail for fixed k.

The default split rounds one quarter to fit, then half the remainder to
LTT, ties to even. The rest goes to policy selection. At 106 the three
counts are 26/40/40. The 66 non-LTT items used to fit gates do not add
independent evidence. Seed changes preserve these sizes. At 119 the
counts are 30/45/44. At 120 they are 30/45/45. Thus the default needs
**14 more eligible calibration sentences** and then tolerates zero
losses. Passing an all-abstain threshold alone still yields no utility.
At fixed total 106, reserving 45 would leave only 61 for fitting and
policy selection. Moving five already used items after fitting would
break the separation. A different allocation needs a prospective refit.

## What actually shipped

Both [v1](../../../src/fidetype/pretrained/manifests/willett-hw.json)
and [v2](../../../src/fidetype/pretrained/manifests/willett-hw-v2.json)
use 781 training, 106 validation and 80 test sentences. Both built-in
and language-model (LM) guards in each version have infeasible LTT,
zero LTT commits, zero test commits and safe WPM v0.1 of 0.00 (vacuous).
The [original guard](../../2026-11-20-p14-41-willett-guard/results/results.json),
[first LM](../../2026-11-20-p14-48-willett-lm-readout/results.md) and
[blocked LM](../../2026-11-20-p14-49-willett-gate-blocked-lm/results.md)
share this bottleneck.

| Packaged version | Built-in real offers / 80 | LM real offers / 80 | Wrong commits per 80, each guard |
|---|---:|---:|---:|
| [v1 with direction gate](../../2026-11-23-p14-60-ship-direction-gate/results/wiring.json) | 76 | 75 | 0 |
| [v2](results.json) | 77 | 75 | 0 |

The [v2 release copies](notes-2026-12-03-release-guards.md) changed
metadata and IDs. The v2 built-in and LM top choices were correct on
2/40 and 12/40 LTT sentences and 1/77 and 21/75 test offers. These are
descriptive. The two-sided CP95 interval for zero wrong commits among
80 attempts is [0, 0.0451] for each. There are no committed sentences
on which to estimate correctness conditional on committing.

All four packaged guards report zero calibration null commits and zero
gated null offers on uniform, frame-shuffled and time-shuffled controls
(300, 300 and 106 items). Each offer check had 40/40 real LTT offers.
The passing offer controls test a different action. The commit controls
pass trivially when the guard never commits.

## Other split designs and their limits

- **Whole groups.** The existing optional `_group_split` rounds to the
  nearest group boundaries, earlier on ties. The [aggregate audit](../../2026-11-22-p5-37-fixed-threshold/results/data-audit.json)
  gives one validation block per session with sizes 5, seven 10s, 12
  and 19. Placing the three distinct sizes gives 10 × 9 × 8 = 720 size
  orders of equal multiplicity. Take the nearest eligible first cut to
  26 and the nearest later interior cut to 66. LTT ranges from 32 to 49.
  Of 720 orders, 598 fall short, 80 give 45, 12 give 46 and 30 give 49.
  All 122 large enough require zero losses. This counts sizes only.
  It gives no observed successes or license to search seeds. Grouping
  cannot itself establish independent sentence losses. Even using all
  ten sessions as independent binary units gives B(10,0) = 0.5987369
  for a different target. A per-session certificate cannot rescue the
  existing 40 items either.
- **Benchmark track.** Its [split](../../../src/fidetype/benchmark/splits/tracks-v0.2/willett-hw.json)
  has 527 train, 62 validation, 124 calibration and 254 test items.
  Validation alone would yield 23 LTT items. Calibration alone would
  yield 46, enough only at zero losses. But the [overlap audit](../../2026-11-19-p14-33-willett-hw/results.md)
  places 193 of those 254 test trials in packaged decoder training,
  34 in validation and 27 in its test blocks. Changing the track name
  cannot recover an independent test for either release.
- **Published real-time RNN.** The [actual benchmark](../../2026-11-16-p6-02-scorer/results.md)
  instead used 195 closed-loop train and validation trials from earlier
  sessions. The [scorecard](../../../benchmark/results/v0.2/willett-hw__rnn-published__guard.json)
  records 73 LTT items. B(73,0) = 0.0236496 but B(73,1) = 0.1145137.
  Despite clearing the size minimum, this different decoder produced
  zero commits, 22 offers and 59 withholds among 81 covered test trials,
  with vacuous safe WPM. The other 173 had no published output.

## Separate question · Fixed direction gate (P5-40)

The [original threshold-zero check](../../2026-11-22-p5-37-fixed-threshold/results.md)
for the built-in guard counted one reversed offer and one real offer
removed out of 781 each (limit floor(0.05 × 781) = 39). The decoder
trained on all 781. The 106 validation sentences entered calibration.
The 80 test sentences had already informed direction-gate development
before the fixed rule was registered. The later wiring check gave 1/80
and 1/80 (limit 4 each), retrospectively. The dataset excludes 33
sentences, leaving **1,000 − 781 − 106 − 80 − 33 = 0** unused eligible
sentences. Both fresh-data rates are undefined. Reversing outputs is
deterministic and cannot add trials. The [speed optimization](../../2026-11-24-p5-41-fast-builtin-direction-gate/results.md)
kept the guard configuration and checked decision identity on existing
inputs. The [December audit](../../2026-12-12-no-brain-lengthswap/results.md)
also reused the same 80 test sentences.

The [v2 built-in check](pool-builtin.json) gave 0/781 and 0/781 with
different weights on the same training pool. Its [test record](test-builtin.json)
also shows zero reversed offers and zero real offers removed on the same
80 sentences. Neither adds independent v1 evidence. The [later inventory](../../2026-12-06-p5-57-offer-activity/eligibility.md)
found no independent compatible bank. The original release supports
only its ten sessions. Fresh evidence requires an untouched compatible
bank or a newly trained and separately evaluated version with reserved
blocks. Neither later packaging nor overlapping benchmark roles supply it.

Reproduce the count checks from the repository root with the CPU masks set.

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-11-29-p14-65-willett-hw-v2/test_certification_limits.py
```
