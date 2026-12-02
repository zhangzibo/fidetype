---
title: P14-110 accept audit - coverage on synthetic data
type: experiment
task: P14-110
updated: 2026-12-01
---

# Accept audit: coverage on synthetic data

Run: `run.py --reps 1000` (CPU, 739 s). Outputs: [results/results.json](results/results.json), [results/run.log](results/run.log). Synthetic sentences only; no participant data.

Each run drives the real typing-page session with check items on (rate 0.2, 1 000 decisions) and writes a real feedback file. The simulated user accepts a wrong commit with probability `m` (else corrects 0.8 / deletes 0.2). On a right commit the user accepts 0.70, leaves it alone 0.25, deletes by mistake 0.05. True wrong-commit rate per item: 0.135. δ = 0.1.

| Scenario | silent as accept | m (daily) | m (check) | miss-upper coverage (target 0.95) | bound coverage (target 0.90) | mean m upper | mean bound | vacuous |
|---|---|---|---|---|---|---|---|---|
| random subset | no | 0.10 | 0.10 | 0.997 | 1.000 | 0.264 | 0.524 | 0.000 |
| random subset | no | 0.30 | 0.30 | 0.970 | 1.000 | 0.496 | 0.718 | 0.063 |
| random subset | no | 0.50 | 0.50 | 0.969 | 1.000 | 0.687 | 0.921 | 0.552 |
| random subset | yes | 0.10 | 0.10 | 0.998 | 1.000 | 0.266 | 0.251 | 0.000 |
| random subset | yes | 0.30 | 0.30 | 0.969 | 1.000 | 0.490 | 0.316 | 0.000 |
| random subset | yes | 0.50 | 0.50 | 0.973 | 1.000 | 0.689 | 0.443 | 0.019 |
| copy effect | no | 0.30 | 0.15 | **0.571** | 1.000 | 0.326 | 0.532 | 0.000 |
| copy effect | yes | 0.30 | 0.15 | **0.587** | 1.000 | 0.326 | 0.232 | 0.000 |

- When check items behave like daily use, the exact bound of the miss rate covers at or above target.
- The audit-corrected bound always covers, but it is wide (about 2x the true rate with silent-as-accept, 4x to 7x without). Bound coverage of 1.000 shows that it is conservative, not that it is tight.
- If users miss fewer errors on check items (copy effect), the miss-rate bound fails in about 4 of 10 runs. This is the main limit of prompted check items.
