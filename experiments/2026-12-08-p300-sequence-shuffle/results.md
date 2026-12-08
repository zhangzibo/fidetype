# Why the three-sequence P300 shuffle failed

Both the shuffled decoder inputs and the fitted guard contributed. Changing the guard fit alone moved the shuffle control below its requirement of nine passing seeds. Changing the shuffled inputs alone increased false commits, but all ten seeds still passed with the two-sequence fit.

The registered comparison used all 468 Study A calibration characters from 13 people. Each seed used the same characters and a matched within-sequence shuffle. A seed passed at 23 commits or fewer. The table counts candidate commits on shuffled inputs before the guard's refusal. A refused guard produced no user decisions.

| Sequences used to fit guard | Sequences in shuffled input | Median commits (range) | Seeds passing / 10 |
|---:|---:|---:|---:|
| 2 | 2 | 11.5 (5–15) | 10 |
| 2 | 3 | 17 (14–21) | 10 |
| 3 | 2 | 22 (15–27) | 7 |
| 3 | 3 | 31.5 (27–36) | 0 |

For every seed, the third sequence in the shuffled input increased false commits at either fixed fit. The median paired increase was 5 (range 2–10) with the two-sequence fit and 9.5 (4–16) with the three-sequence fit. Changing the fit at fixed shuffled input increased false commits by a median of 10 (5–16) for two-sequence input and 13.5 (11–20) for three-sequence input. The median paired interaction was 3.5 commits (−1 to 9). These are within-seed contrasts of counts on 468 characters. A change of fit includes the entire calibrated rule.

The decoder itself also produced sharper shuffled distributions. Across the ten seeds, the median top posterior ranged from 0.492 to 0.523 at two sequences and from 0.575 to 0.595 at three. The median top-two log-posterior margin ranged from 1.407 to 1.692 and from 1.574 to 1.808, respectively. No selection could rank first. On real calibration characters, it did so on 243/468 at two sequences and 181/468 at three. The median top posterior on real inputs rose from 0.518 to 0.572.

Both original diagonal summaries reproduced, and every automatic uniform control passed. This analysis measures the shuffle component of the existing gate. The lag requirement and production policy still apply. All ten seeds reuse the same people, calibration characters and fold models. This retrospective comparison supplies no independent efficacy or individual safety estimate.

## Reproduction

The design was registered at `794d559b` before these measurements. Run the command below with CPU Python, both GPU device masks set to `-1`, and OMP, OpenBLAS and MKL thread counts set to `1`. The input directory contains the versioned `bigP3BCI-data` directory. The runner checks the published digest of each of the 65 calibration files. It reads only Train/RC recordings. The output contains aggregates only. For a generated smoke test, replace `--study-root <download-directory>` with `--generated`.

```text
python experiments/2026-12-08-p300-sequence-shuffle/compare.py --study-root <download-directory>
```

[Registered plan](plan.md) · [All four counts for each seed and score quartiles](aggregate.json) · [bigP3BCI 1.0.0, PhysioNet, CC BY 4.0](https://physionet.org/content/bigp3bci/1.0.0/)
