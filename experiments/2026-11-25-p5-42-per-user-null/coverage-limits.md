# P5-45 | What can 459 calibration items certify?

**Post hoc, 2026-12-16.** Under the P5-42 shared threshold rule, the
certified grid choices yield at most **2, 8 and 8** commits on this test set.
The eight separate certificates can accommodate at most **three** wrong
calibration commits combined. Each pooled choice made **16**. This explains
the constraint on coverage. Whether a different score or user-specific
thresholds can materially improve coverage remains untested.

## Evidence and target

The [aggregates](results/e2q.json) at `be13835` cover the same 459 Learn
then Test (LTT) items and 1,221 test prompts per arm. The [plan](plan.md)
targets wrong commits per **all prompts for that user**, including abstentions
in the denominator. Alpha is 5%. The calibration error budget is 10% per
user for `each` and 10% across eight users for `all`. The former gives
no joint 90% guarantee. Both concern calibration users under the original
sampling assumptions.

| Arm | LTT commits / wrong, pooled → each | Test commits / wrong, pooled → each | Test commits retained | Users over 5% on test, pooled → each |
|---|---:|---:|---:|---:|
| E-S | 71 / 16 → 0 / 0 | 167 / 35 → 2 / 0 | 1.20% | 1 → 0 |
| E-SL | 80 / 16 → 2 / 0 | 194 / 31 → 8 / 0 | 4.12% | 2 → 0 |
| E-LFL | 108 / 16 → 5 / 0 | 285 / 52 → 8 / 0 | 2.81% | 1 → 0 |

## Exact limits

For a fixed candidate, let n count one user's LTT items and k count binary
losses. The [binomial test](../../src/fidetype/trust/risk_control.py) passes
when the lower tail at the boundary is at most the allocated level d.

    B(n,k) = sum over j = 0,...,k of choose(n,j) 19^(n-j) / 20^n <= d

Every wrong commit costs one loss. The [user test](../../src/fidetype/trust/user_check.py)
can also charge a wrong fallback offer. Thus a loss budget is an upper
bound on wrong commits. Adding a Bernoulli trial cannot increase this tail
for fixed k. Checking n and n−1 therefore proves each minimum.

| Allowed losses k | Minimum n at d = 0.10 | Minimum n at d = 0.0125 |
|---:|---:|---:|
| 0 | 45 | 86 |
| 1 | 77 | 125 |
| 2 | 105 | 160 |

**Separate bounds.** Success of `each` implies every n ≥ 45. The refusal
of `all` explicitly reports eight of eight below 86. No user can absorb
two losses. Supporting one loss costs at least 32 items above 45, so at
most floor((459 − 8 × 45) / 32) = 3 users can absorb even one. At least
five need zero. This bound is tight for the size constraints alone since
3 × 77 + 4 × 45 + 48 = 459. Actual sizes are unpublished. To tolerate one
loss for every user would require at least 616 items, 157 more, distributed
appropriately.

**Simultaneous bounds.** Equal Bonferroni allocation needs at least 688
items even at zero losses, a deficit of 229. Unequal allocations cannot
rescue all eight either. Each needs d at least 0.95^n. Since this function
is convex, moving one item from a larger group to a smaller one when sizes
differ by at least two reduces the sum. Even the balanced minimum is
5 × 0.95^57 + 3 × 0.95^58 = 0.421808 (rounded), above 0.10. This concerns
separate exact tests with a summed error budget.

## What this implies for coverage

With the original scores and only removals from pooled decisions, at
least 13 of 16 wrong LTT commits must disappear in each arm. Even perfect
selection of those removals leaves at most 58, 67 and 95 LTT commits.
Those loose ceilings alone say little about test coverage.

The stronger result follows from the [threshold implementation](../../src/fidetype/trust/dropin.py)
at `41e050b`. On the descending 1.00 to 0.00 grid (step 0.01), each
test stops at its first failure. Lowering the threshold only adds commits.
The binary loss can stay fixed or rise because fallback loss is at most
commit loss. Thus each passing set is a prefix. The smallest threshold
in their intersection, including the pooled constraint, is the maximum
of the individual minima. That is exactly `each`. Any higher threshold
can only remove test commits, and any lower grid point fails a required
check. The observed 2, 8 and 8 are therefore ceilings for this rule on
this split, without selecting anything on test.

**How demanding is the evidence?** As a sensitivity calculation, assume
independent binary losses with the same probability p on every item for
one fixed candidate. A zero-loss allowance contributes (1−p)^n to its
chance of passing. Allowing one loss multiplies that by 1 + np/(1−p).
For all eight separate checks to pass, the probability is at most
(1−p)^459 × (1 + 85p/(1−p))^3. This is below 6.37% at p = 1% and below
0.20% at p = 2%, even before a pooled check. These illustrative
probabilities apply only to the fixed candidate under this extra assumption.

## Scope of the answer

The [original synthetic case D](results.md#synthetic-validation-4-users-x-300-items-20-runs-per-case)
tested `all` on four users with 300 input items each. It met its registered
alpha + 0.01 check in 20/20 runs. Median commits fell from 1,711 to 141.5.
That result does not validate a new method at strict alpha.

Separate offsets could spare other users when one user's threshold binds.
The aggregates omit user thresholds and the test score counts between
thresholds, so they cannot quantify that gain. A better ranking could
retain many correct commits at zero loss. Shrinking rates toward the pool
would need a separate justification for per-user protection. No alternative
has been shown here to meet both the synthetic and coverage goals. This
answers the numerical limitation branch only. No original criterion,
result or guard changed.

Reproduce the arithmetic and table checks from the repository root with
the CPU masks set. The checks read only the committed aggregate JSON.

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-11-25-p5-42-per-user-null/test_coverage_limits.py
```
