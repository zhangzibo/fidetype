# Dry and wet P300 recordings in paired visits

**The wet setup gave clearer target separation on these recordings.** Dry visits also had more extreme waveforms. The cap, preparation and visit changed together. These eight pairs cannot isolate electrode material or establish how another headset performs.

[Study N, bigP3BCI on PhysioNet](https://doi.org/10.13026/0byy-ry86), CC BY 4.0. See the [source and credit table](../../wiki/questions/ghost-dry-wet-data.md). This reanalysis uses the 80 calibration recordings. [Plan](prereg.md) at `d4c5a641`, [implementation](run.py) at `e454fb85`, [aggregate estimates](results/aggregate.json). All inventory and analysis gates passed.

| Measure | Dry | Wet | Paired dry minus wet [95% interval] |
|---|---:|---:|---:|
| Held-out flash AUC | 0.608 | 0.778 | −0.170 [−0.219, −0.123] |
| Any flag | 65.30% | 3.88% | +61.43 pp [40.84, 80.01] |
| Large range | 62.80% | 3.30% | +59.50 pp [39.91, 76.62] |
| Flat range | 6.89% | 0.35% | +6.55 pp [0.75, 14.06] |
| Digital rail | 16.01% | 0.77% | +15.24 pp [3.84, 28.86] |
| Median of maximum site range (µV) | 121.18 | 48.19 | +72.99 [43.91, 105.95] |

A flag means at least one site had a range ≥100 µV, a range ≤0.5 µV or a sample at a digital rail. The three flags can overlap. They measure extremes in the recording. They do not measure impedance. All held-out flashes count, including flagged ones. Differences use unrounded values. pp means percentage points.

Each setup contributed 18,144 training flashes (2,016 targets), unchanged by count matching, and 12,096 held-out flashes (1,344 targets). The two later runs have equal weight within each person. The eight people have equal weight. Intervals resample whole paired people 10,000 times. The 999 shifted-label controls gave median AUC 0.500 for dry and 0.499 for wet. These are descriptive checks.

## Reproduce

With the [registered inputs](prereg.md#inputs-and-gates) in the private data root, run from the repository root in PowerShell. The command prints aggregate JSON. All 20 generated tests passed. A separate review checked all 18 estimates and paired intervals. A second execution reproduced the aggregate.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-21-ghost-dry-wet/run.py
```
