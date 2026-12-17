# Asynchronous MEG timing control · 2026-12-16

The frozen decoder had lower target character error rate (CER) on real
MEG than on the timing-only input. **The difference was 24.04 percentage
points** (paired participant bootstrap 95% interval 20.53 to 28.17).
The [registered ambiguity rule](plan.md) did not trigger. Neither arm
recovered a complete target sentence exactly.

| Greedy target metric | Real | Timing only |
|---|---:|---:|
| Mean CER across 637 trials | 0.506304 | 0.746704 |
| Mean of the 19 participant means | 0.494750 | 0.745684 |
| Exact sentences | 0/637 | 0/637 |

The [runner](run.py) at `961523c1` checked all 80 cache blocks, 17
normalized test targets, the ordered labels, participant mapping, archived
greedy errors and stream alignment before scoring. The archived mean
was 0.506266. CPU inference reproduced the [historical result](../2026-11-11-m1-09-async-full/results.md)
to three decimals (0.506), although **108 of 637** greedy strings
differed. The cause of those differences is unresolved. Both columns
use this CPU replay. The difference is timing-only minus real, with
2,000 paired, whole-person draws at seed 0 and trial weighting.

The checkpoint SHA-256 was
`61eb7950215482a97bf2c3a8a8487948069a80d278ad8a22145a50dc4263bce7`.
The archive has no original checkpoint digest. These checks cannot
establish byte identity. The [plan procedure](plan.md#procedure) ran
with isolated CPU Python, PyTorch 2.9.1+cpu, one thread, both GPU
masks set to −1 and 6.978 GiB free just before replay. Exit code 0.

## Interpretation

The comparison replaced cached MEG samples with a single continuous
noise realization per block. Segment timing, shared samples in overlaps,
participant index and padding were preserved. The model received no
key events. No model was refitted. The gap shows sensitivity to the
measured input under this substitution. Independent noise also changes
the signal distribution. This comparison cannot determine whether
auxiliary key-time labels taught a shortcut, whether other shortcuts
remain, or how a free-running system would perform without supplied
segment boundaries. The interval conditions on this model, prompt set
and noise realization.
