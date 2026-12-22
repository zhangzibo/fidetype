# Accidental eye gestures during natural browsing

The dwell rule matched eight times during 6.5 scheduled hours. Six were during video viewing. The look-away-and-back rule had zero observed matches. **Double blink could not be measured reliably.** These recordings contain no intended confirmations. A match is a pattern during ordinary viewing under simulated prompts. No tool was authorized.

## What happened to the full replay

The [original plan](prereg.md) at `d1d3c1a9` and [runner](run.py) at `6bfe4598` gave an **invalid** replay before scoring. One file was empty and another had a backward clock step and a short elapsed span. The defects affected different people.

[Amendment 1](amendment-1.md) at `5e5b0ae7` fixed the complete-recording rule before the new run. We kept all three activities for 13 of 15 people, 39 of 45 files. This also excluded four structurally intact files. The estimate could change if the excluded people behaved differently. The [gesture definitions](../../wiki/questions/ghost-confirm-gestures.md) and coverage requirements stayed fixed.

## Results on complete recordings

Each rule saw 4,680 simulated opportunities. One scheduled cycle lasted five seconds, including a four-second arm window. The alternate schedule shifted the markers by 2.5 seconds and supplied 4,641 opportunities.

| Gesture | Main matches | Matches per scheduled hour | Valid armed seconds | Matches per valid armed hour | Shifted matches |
|---|---:|---:|---:|---:|---:|
| Dwell | 8 | 1.23 | 3,414.31 | 8.44 | 5 |
| Look away and back | 0 | 0 observed | 3,447.00 | 0 observed | 0 |
| Double blink | Withheld | — | — | — | Withheld |

- Dwell matched on 0.171% of opportunities. The 95% participant bootstrap intervals were 0.62–2.00 per scheduled hour and 4.11–13.06 per valid armed hour. News and shopping each contributed one match.
- Open-eye gaze covered 76.7% of nominal arm time. Only 12 people contributed positive armed time for dwell and return. Invalid input ended 3,086 dwell attempts early. Cancellations limit exposure and cannot establish a reliable rejection.
- Zero observed returns give no useful bootstrap interval. Deliberate success is unknown. The gaze-only controls also counted eight dwells and zero returns on the main schedule.
- The independent check for measurable bilateral closure failed in every reporting group. The rule required at least five people per group with a qualifying closure between valid open samples. The data do not support a double-blink rate. Missing gaze cannot substitute for closed eyelids.

See the [aggregate](results/aggregate.json) for all exposures, cancellations, controls, intervals and hashes.

## Reproduction

We converted timestamped binocular gaze and eye openness from [MCFW-Gaze v1](https://doi.org/10.5281/zenodo.18725479) into offline discrete states under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [source paper](https://doi.org/10.1145/3797246.3806660) and [dataset note](../../wiki/questions/ghost-confirm-eye-data.md) for credit and scope. Keep the verified archive in `~/bci-data/raw/mcfw-gaze-18725479/`.

Run in PowerShell at the repository root with the registered inputs in the private data root.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$study = 'experiments/2026-12-21-ghost-confirm-eye'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run_complete.py"
```
