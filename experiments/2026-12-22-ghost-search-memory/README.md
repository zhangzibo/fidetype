# Can EEG pick out memorable search targets?

**Both registered tests failed.** Adding EEG to artefact features and measured behaviour did not reliably improve prediction. With room for three objects per person, the detector did not reliably beat either chance or measured viewing time. Keep the detector offline.

We scored 1,450 Search targets from 29 people. Both endpoints use the 28 people who had both kinds of response. A positive is a later “Remember” response. The comparison combines “Know” and “New”. Each person contributed equally. The [group report](results/aggregate.json) includes all methods, controls and intervals.

## Does EEG add information?

| Inputs | Mean within-person AUROC | 95% interval |
|---|---:|---:|
| Artefact features only | 0.4590 | 0.4083 to 0.5089 |
| Behaviour only | 0.5281 | 0.4829 to 0.5754 |
| Detector (artefacts and EEG) | 0.4943 | 0.4447 to 0.5449 |
| Artefacts and behaviour | 0.5130 | 0.4572 to 0.5696 |
| Artefacts, behaviour and EEG | 0.4861 | 0.4299 to 0.5398 |
| Paired gain from EEG over artefacts and behaviour | −0.0269 | −0.1145 to +0.0573 |

Behaviour includes recorded fixation duration, search response time, timeout and trial position. The two shuffled-label AUROCs averaged 0.4982 and 0.4971 over 99 draws. The 199 within-person residual shifts gave a mean gain of −0.0128. Both validity checks passed. The observed gain missed the +0.02 target and fell 0.0141 below the shift mean (upper tail 0.66).

## Which three objects would we keep?

Coverage means the fraction of all later “Remember” responses captured by keeping three of 50 objects. It does not measure whether saving objects improves recall.

| Method | Coverage | Detector minus method, percentage points (paired 95% interval) |
|---|---:|---:|
| Detector | 5.75% | — |
| Exact chance | 6.00% | −0.25 (−1.19 to +0.60) |
| Longest recorded dwell | 5.27% | +0.48 (−0.62 to +1.53) |
| Artefacts and behaviour | 6.17% | −0.42 (−1.39 to +0.48) |
| Shifted detector | 6.11% | −0.36 (−1.49 to +0.63) |

Both primary lower bounds fell below zero. The separate robustness check also failed (100 shifts, upper tail 0.6535). In the [word study](../2026-12-22-ghost-memory-ranking/README.md) the detector beat chance at eight slots but fell behind simple context and artefact features. That study lacked measured dwell and response time. The tasks, reference and budgets differ. Do not pool their gains.

## What the results cover

Each model held out a person, fit on 23 others and calibrated on five. The 10,000 paired bootstrap draws resample people without refitting. The training sets overlap. Full-session normalization and object dwell across Search are retrospective. A missing fixation on a target counts as zero with tracking evidence for its scene. This cannot prove continuous gaze tracking. Epochs may include responses and display changes. The common average replaces unavailable mastoid channels. No live state, causal or clinical claim follows.

## Reproduce privately

Use the [source inventory and fetch instructions](sources.md), [fixation archive placement](prereg.md) and [analysis rules](analysis-plan.md). The [OpenNeuro recordings](https://openneuro.org/datasets/ds005189/versions/1.0.1) are CC0. The [matching OSF project](https://osf.io/esr5q/) supplies the fixation table under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We summed object durations and linked them to the encoding and recognition records. See the [experiment script](https://files.us.osf.io/v1/resources/esr5q/providers/osfstorage/6655290cd835c41fda4cddd7) for the task and [source analysis](https://files.us.osf.io/v1/resources/esr5q/providers/osfstorage/665523b1d835c41fb24cf1e8) for dwell.

The plan and implementation are `a7076c63` and `16f94912`. The join preflight stopped before fitting. [Amendment 1](amendment-1.md) at `eb94578b` corrected the scene count to five within Search. All 29 joins then passed. From the repository root, use a fresh output name.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-search-memory/fetch.py fetch
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-search-memory/run.py --search-scenes --output search-repeat
```
