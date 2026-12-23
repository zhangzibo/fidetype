# Listening direction with a dark screen

**The joint test failed.** Fixed posterior alpha did not reliably separate left from right. Adding it to eye signals changed mean AUC by +0.0014. The paired interval includes no gain.

| Direction score | Mean AUC or difference | 95% listener interval |
|---|---:|---:|
| Fixed alpha, right minus left | 0.4682 | 0.4237 to 0.5122 |
| Eye signals | 0.5379 | 0.4867 to 0.5912 |
| Eyes and alpha | 0.5393 | 0.4890 to 0.5908 |
| Alpha after subtracting the eye prediction | 0.4684 | 0.4232 to 0.5115 |
| Combined minus eyes | +0.0014 | −0.0125 to +0.0123 |

The [group results](results/aggregate.json) cover 13 listeners, 26 trials and 1,456 windows. Fixed AUC was 0.4884 when the target started on the right and 0.4479 when it started on the left. The one-sided tail over 8,192 schedule inversions was 0.8988. We kept the registered sign. The intervals resample listeners in pairs across methods, holding the fitted folds fixed.

## State decision

Keep direction as a research note. Do not emit a state or change an action. The task specifies the side of a moving sound source. The listeners had instructions to fixate, but we cannot verify that they did. The ear swap also coincides with a fixed time and changes the physical stimulus. These data cannot establish a general direction signal or rule one out.

## Reproduce

Use [AV-GC-AAD](https://doi.org/10.5281/zenodo.11058711) and its [study](https://doi.org/10.1088/1741-2552/ad2214). See [source terms and setup](../../wiki/questions/ghost-covert-data.md). Adapted group statistics from the two no-visual conditions use [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The [original plan](prereg.md) and [amendment 1](amendment-1.md) both stopped before a score. The earlier header count was incorrect. One recording had 67 labels for 67 columns, missing P9. [Amendment 2](amendment-2.md) at `22738498` retained everyone with the same 63-channel reference. From the repository root, choose a fresh private output name.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-covert-alpha/run.py --common-reference --output listening-repeat
```
