# Repeated label controls at the full E1a budget

2026-12-24. All five training seeds passed the [supplemental rule](plan.md)
committed at `1af2ff6e` before computing these intervals. Assigning labels
to different training sentences raised the character error rate (CER) by
58.71 to 63.35 percentage points. All 15 individual controls met the original
0.75 threshold. Each paired lower limit exceeded 0.10.

| Seed | Normal CER | Mean of three controls | Gap | Paired 95% interval | Original C2 | Supplement |
|---|---:|---:|---:|---:|---|---|
| 0 | 0.183585 | 0.770688 | 0.587104 | 0.561855 to 0.614255 | Pass | Pass |
| 1 | 0.162123 | 0.767015 | 0.604892 | 0.581672 to 0.629909 | Pass | Pass |
| 2 | 0.164733 | 0.782193 | 0.617459 | 0.596899 to 0.639517 | Pass | Pass |
| 3 | 0.156903 | 0.780259 | 0.623357 | 0.603386 to 0.644639 | Pass | Pass |
| 4 | 0.150522 | 0.784029 | 0.633507 | 0.617057 to 0.651110 | Pass | Pass |

Each gap is mean control CER minus normal CER. The 20 historical E+ runs
used 781 training sentences (506.027 minutes) and the same 80 test
sentences with 3,448 reference characters. We paired counts by the
producer's original split order and checked all reference lengths and
published totals. The intervals use 10,000 shared sentence draws per seed
with NumPy 2.5.4, seed 0. They condition on these runs and ignore
variation between sessions, training seeds and other permutations.

The [original results](../../experiments/2026-11-23-f3-full-data-controls/results.md)
were known. No model was trained here. The archived files lack sentence
IDs and realized permutation logs, so the pairing assumes intact producer
order. This supports sensitivity to training labels at full budget on
one target. It leaves short-budget results, causal attribution to sensor
versus person, and transfer to other people unresolved. Future E1 checks
should lock the repeated rule before training and retain pairing evidence.
