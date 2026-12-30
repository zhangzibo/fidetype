# P15-76 · Proposed learning-rate clarification

Draft for review before registration. The [comparison plan](plan.md#fixed-comparison) and trainer remain unchanged. This grants no launch approval.

**Proposed wording.** Keep the original 1,000-update warmup and cosine schedule. For a budget of `N` updates, “anneal fully to 0.0001” means the rate **logged after update N**. The final optimizer update uses index `N - 1`. Stop at `N` without an extra update.

At `2edf6fd2`, the [trainer](../../experiments/2026-11-15-m4-13-long-train/train.py#L363-L383) sets the rate before the optimizer step. The [loop](../../experiments/2026-11-15-m4-13-long-train/train.py#L438-L456) then increments the counter before logging progress and validation. Both schedules use this convention.

| Budget | Final applied index | Final applied rate | Final logged rate |
|---|---:|---:|---:|
| Proposed short | 57,499 | `0.00010000000378738038` | `0.0001` |
| Historical long | 114,999 | `0.00010000000093030674` | `0.0001` |

Reproduce the scheduled values with Python binary64 arithmetic using the [configuration](../../experiments/2026-11-15-m4-13-long-train/config.json#L29-L36) and [budget override](../../experiments/2026-11-15-m4-13-long-train/train.py#L314-L324).

```python
import math

for N in (57500, 115000):
    for i in (N - 1, N):
        q = (i - 1000) / (N - 1000)
        print(N, i, 0.0001 + (0.005 - 0.0001) * 0.5 * (1 + math.cos(math.pi * q)))
```

Neither final update applies the exact minimum. Requiring that would change the schedule and need separate review. Keep all controls, stop rules and the [final PER and wall-time decision](plan.md#wall-time-and-decision) unchanged. Agree on the interpretation before registration. Separately verify inputs, trainer, device, clock and stop enforcement, and obtain execution approval.
