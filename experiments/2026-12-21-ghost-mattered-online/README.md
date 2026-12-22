# Can past moments alone set the personal memory baseline?

**The registered test failed.** With 60 earlier silent study trials per person, the detector's mean within-person AUC was **0.5118** (95% interval 0.4738 to 0.5528). Chance is 0.50. Neither 60 trials nor another tested history gives us a supported warm-up rule for live memory selection. Keep this signal offline.

[Protocol](prereg.md) frozen at `bdd6ca82` · [runner](run.py) and [analysis](analysis.py) at `48533e60` · [aggregate metrics](results/aggregate.json)

## What was measured

This is an offline follow-up on the [same CC0 recordings](../../wiki/questions/ghost-mattered-results.md) from 38 people. The label was whether a person later reported remembering or forgetting a studied word. This is a proxy for memory, not a measure of personal importance. Each person appeared in exactly one test fold. Personal history used no labels. Only earlier silent trials entered a past-only baseline. The offline reference deliberately used all 120 trials.

We used the same period for all arms, silent trials 61 through 120. The eight person-level folds produced 1,458 held-out scores (569 remembered, 889 forgotten). We averaged AUC over the 37 people with at least five outcomes of each kind. Calibration measures use all 1,458 scored rows. The model used artefact and EEG features except in the artefact control. All arms used the same fit and calibration recipe. The short prefixes are research comparisons below the live detector's minimum.

| Personal history | Mean AUC [95% CI] | ECE | Brier | Abstain | AUC difference vs fixed 60 [95% CI] |
|---|---:|---:|---:|---:|---:|
| Fixed 15 (exploratory) | 0.5139 [0.4816, 0.5468] | 0.0984 | 0.2460 | 21.19% | 0.0021 [−0.0299, 0.0309] |
| Fixed 30 (exploratory) | 0.5309 [0.4976, 0.5642] | 0.0959 | 0.2459 | 18.45% | 0.0191 [−0.0045, 0.0477] |
| **Fixed 60 (primary)** | 0.5118 [0.4738, 0.5528] | 0.0943 | 0.2456 | 21.26% | Reference |
| All earlier | 0.5103 [0.4723, 0.5476] | 0.0800 | 0.2450 | 20.64% | −0.0015 [−0.0445, 0.0332] |
| Latest 60 earlier | 0.5101 [0.4733, 0.5455] | 0.0778 | 0.2453 | 21.12% | −0.0017 [−0.0492, 0.0387] |
| No personal scaling | 0.5178 [0.4862, 0.5517] | 0.0884 | 0.2448 | 23.18% | 0.0060 [−0.0401, 0.0503] |
| All 120 (offline only) | 0.5382 [0.5043, 0.5717] | 0.0752 | 0.2448 | 21.47% | 0.0265 [−0.0146, 0.0654] |
| Artefacts only, fixed 60 | 0.5367 [0.5005, 0.5735] | 0.1127 | 0.2587 | 15.78% | 0.0249 [−0.0184, 0.0681] |

Intervals resample people 10,000 times, paired across arms. AUC includes scores on which the classifier would abstain. ECE is pooled expected calibration error in ten bins.

## Decision and limits

- The primary result met the participant count (37 eligible, minimum 20) and ECE limit (0.0943 against 0.10). The AUC lower bound of 0.4738 missed the strict threshold above 0.50. All three were required.
- In 999 fixed-score label shuffles within person and block, mean AUC was 0.4942. The plus-one tail probability was 0.153. This was diagnostic only.
- The 30-trial prefix had the largest mean among the past-only EEG histories. Its interval includes chance. Every paired difference from fixed 60 includes zero. These data do not establish that a shorter history is better or that any two histories are equivalent.
- The offline reference uses current and future information. Its paired advantage over fixed 60 is uncertain. The earlier whole-session study scored a different period and used a different scaling rule. Its AUC of 0.582 is not a matched comparison.
- The artefact-only control had higher mean AUC than the primary, with an uncertain difference and ECE above 0.10. These results do not establish an EEG contribution. No production threshold, baseline or detector changed.

## Reproduce

Use PowerShell from the repo root with the existing CPU environment and the frozen ds009147 data inventory available locally. The runner verifies its pins, checks the earlier data manifest and source files, and computes features in a fresh directory under the private data root. It prints only aggregate JSON on success. The tests use generated inputs. The shared report omits calibration bins because some contain one observation. The runner hash in the report identifies the original execution. Later output filtering removes those bins without changing any metric.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$study = 'experiments/2026-12-21-ghost-mattered-online'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run.py"
```
