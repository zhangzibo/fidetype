# Wrist extension as a confirmation gesture

**The detector failed the accidental trigger screen.** It detected 42 of 48 held-out wrist extensions but also fired nine times during labelled rest in the gesture study and four times while one person typed in a separate study.

## Results

We used 18 people to fit the model, six for calibration and 12 for testing. The detector used the distribution of activity across eight channels without relying on a fixed channel order. Wrist extension is a prompted posture. No participant approved or rejected a tool call.

| Condition | Episodes with a trigger | Total triggers | Usable seconds | Triggers per usable hour |
|---|---:|---:|---:|---:|
| UCI extension | 42/48 | 42 | 54.5 | 2,774.31 |
| UCI flexion | 8/48 | 8 | 54.5 | 528.44 |
| UCI other movements | 29/144 | 30 | 158.2 | 682.68 |
| UCI rest | 9/48 | 9 | 56.4 | 574.47 |
| Physical Action rest | 0/4 | 0 | 234.3 | 0 observed |
| Physical Action typing | 4/4 | 4 | 237.4 | 60.66 |

- Mean detection across test people was 87.5%, above the 80% target. Median time to the initial trigger among hits was 0.7 s. The mean paired advantage over flexion was 70.83 percentage points. Two of 4,096 sign assignments matched or exceeded it (one-sided fraction 0.000488).
- Each rest and typing condition had to stay at or below one observed trigger per usable hour. UCI rest and Physical Action typing exceeded that limit. Exposure counts valid monitoring steps after warm-up, including time disarmed. Rates scale short observations to one hour.
- The transfer study has only one typist, with no deliberate extension test. The zero at rest still allows a one-sided 95% constant-Poisson reference as high as 46.03 per hour. Electrode placement, task and device effects can change transfer. These data cannot establish a population rate.

## Input correction and reproduction

The [original plan](prereg.md) at `d1d3c1a9` and [runner](run.py) at `e58e25a6` produced an **invalid** run before scoring. One UCI file ended in a truncated nine-field line. We committed [amendment 1](amendment-1.md) at `8fd78898` before a separate replay. It omits that one terminal row and retains all 4,237,907 complete rows. The threshold, model, split and checks stayed fixed. See the [aggregate report](results/aggregate.json) for counts, versions and hashes.

We aligned clocks, extracted labelled episodes and windows and calculated offline predictions from [UCI EMG Data for Gestures](https://doi.org/10.24432/C5ZP5C) and [Physical Action v2](https://doi.org/10.17632/bcv9vsxkyc.2), both [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [source table](../../wiki/questions/ghost-confirm-emg-data.md) for attribution and acquisition. Keep `uci481.zip` and `physical-action-v2.zip` in `<bci-data>/raw/g4-emg-transfer/`.

Run in PowerShell at the repository root with the registered inputs in the private data root.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$study = 'experiments/2026-12-21-ghost-confirm-emg'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run_complete.py"
```
