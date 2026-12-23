# Does memory ranking beat chance and simpler controls?

**At eight slots, the detector covered 8.79% of later “remember” responses.** Exact chance covered 6.67%. The paired gain was **+2.12 percentage points** (95% interval +0.17 to +4.20). The detector passed the chance test and failed the robustness test. Artifact proxies plus item and study context covered 12.68% at the same budget.

**The conditional EEG test failed.** Adding scalp features to artifact proxies and context raised mean AUC by 0.01688, below the required 0.02000. This replay provides no basis to claim better recall or an advantage over measured dwell time.

[Preregistration](prereg.md) · [Input pins](freeze.json) · [Full group results](results/aggregate.json) · [Runner](run.py)

## What was measured

This retrospective replay uses [OpenNeuro ds009147 v1.0.0](https://doi.org/10.18112/openneuro.ds009147.v1.0.0), released under CC0. It reuses the [parent study](../2026-12-21-ghost-mattered/prereg.md) cohort and methods. The earlier primary failure was known. This checks reproducibility and adds a selection task on the same recordings.

The runner checked 38 recordings with 240 study items each. It scored all 4,560 silent items, 120 per person, using eight held-out folds. Fit, calibration and test people were disjoint within each fold. Models learned to distinguish “remember” from “forgotten” responses. Scores used label-free normalization over each person's full silent session. The detector matched the parent model within 1e−9 in probability and exactly on abstentions. This design requires the full session and does not test prospective use.

| Feature set | Information available to the model |
|---|---|
| O | Ten blink and frontal eye-movement proxies from EEG |
| A | All 18 eye and muscle proxies, including O |
| B | Study position, item norms and memorability estimated from other people in the fit split |
| E | 224 scalp features, reduced to 176 in the strict check |

**A+E** is the existing detector. Other people's responses to the same items can inform B. This makes B useful for this repeated-item study. Such estimates may be unavailable for new material. All paired 95% intervals use 10,000 whole-person bootstrap draws with fixed predictions.

## Selection at a fixed budget

The [recall protocol](../../wiki/questions/ghost-recall-test-protocol.md#matched-budget) supplies the selection fraction of 24/360. Here each method kept 8 of 120 items. The 37 evaluable people had complete later labels and both outcomes. Requiring complete records can bias the sample. A hit means the item later received a “remember” response in the same session. “Know” and “forgotten” count as non-hits. The score is not a calibrated probability of a hit across these three outcomes.

Coverage averages each person's hits divided by their total “remember” responses. Precision divides hits by slots. Each ranked list used the same seeded order for ties and any necessary fills from abstentions, which ranked last. Differences below are detector coverage minus comparator coverage in percentage points.

| Method | Hits / slots | Coverage | Precision | Paired difference [95% interval] |
|---|---:|---:|---:|---:|
| A+E | 81 / 296 | 8.79% | 27.36% | — |
| Exact chance | — | 6.67% | Withheld | +2.12 [+0.17, +4.20] |
| One seeded random order | 55 / 296 | 5.92% | 18.58% | +2.87 [−0.01, +5.78] |
| Evenly spaced | 52 / 296 | 4.63% | 17.57% | +4.16 [+1.79, +6.65] |
| O | 65 / 296 | 6.80% | 21.96% | +1.99 [−0.44, +4.45] |
| O+B | 106 / 296 | 11.67% | 35.81% | −2.88 [−5.56, −0.10] |
| A | 75 / 296 | 9.04% | 25.34% | −0.25 [−2.66, +1.92] |
| B | 108 / 296 | 11.90% | 36.49% | −3.12 [−6.22, +0.05] |
| A+B | 111 / 296 | 12.68% | 37.50% | −3.90 [−6.37, −1.21] |
| A+B+E | 101 / 296 | 11.73% | 34.12% | −2.94 [−5.82, −0.48] |
| Shifted A+E, mean | — | 6.53% | 21.01% | +2.26 [+0.29, +4.37] |

The primary chance test uses the exact expected coverage of 8/120. The interval against a single random draw includes zero. In 100 temporal controls, scores and abstentions moved together by 10–110 items within each person. One shifted mean reached or exceeded observed coverage (add-one upper tail 0.0198). The robustness rule also required positive lower bounds against A, O+B and A+B. All three comparisons missed that requirement.

The sensitivity budgets gave 43/148 hits at four slots and 146/592 at sixteen. Coverage gains over exact chance were +1.20 [−0.06, +2.55] and +2.41 [−0.21, +5.28] points, respectively. Both intervals include zero.

## Does EEG add information beyond artifacts and context?

The AUC analysis averaged 33 people with at least ten silent items in each binary class. A+E had mean AUC 0.58236 [0.55391, 0.61164]. Across 2,844 pooled silent “remember” or “forgotten” rows, ten-bin expected calibration error was 0.05367, Brier score 0.22701 and abstention 19.80%. The separate offline discrimination and calibration check passed.

| Comparison | Paired AUC gain [95% interval] |
|---|---:|
| A+E over O | +0.07539 [+0.02619, +0.12726] |
| A+E over A | +0.02363 [−0.00932, +0.05627] |
| A+B over B | +0.00211 [−0.00661, +0.01095] |
| A+B+E over A+B | +0.01688 [+0.00309, +0.03071] |
| A+B+strict E over A+B | +0.01253 [+0.00056, +0.02475] |

Mean AUC rose from 0.62759 for A+B to 0.64447 for A+B+E. Both the primary and strict gains missed the minimum effect. The conditional decision requires the primary test to pass, even when the residual controls separate from the observed gain.

| Control | Draws | Mean under control | At least observed | Add-one upper tail |
|---|---:|---:|---:|---:|
| Shuffled labels, E AUC | 99 | 0.50050 | 0 | 0.010 |
| Shuffled labels, A+B+E AUC | 99 | 0.50349 | 0 | 0.010 |
| Residuals shuffled within role and A+B score bin, AUC gain | 999 | −0.01166 | 0 | 0.001 |
| Residuals shifted within person, AUC gain | 199 | −0.01209 | 0 | 0.005 |

The label, bin-mixing and null-mean checks passed. The observed gain exceeded the shuffled-residual mean by 0.02853. Shuffling across people can disrupt individual and temporal structure. The within-person shift is a sensitivity check. Neither control establishes a neural cause.

## Limits and disclosure

The display time was fixed at two seconds. The study had no eye tracker, dedicated EOG or timed encoding response. Study response and reaction time fields were empty or marked unavailable. Recognition responses occurred later. Neither the display duration nor the frontal proxies measure dwell. A direct comparison needs synchronized gaze or encoding response times and later item outcomes. This simulation measures selection coverage only. It did not test an intervention, work log, search or next-day recall.

The [aggregate](results/aggregate.json) retains the runner's disclosure checks for selected and unselected outcomes and differences between nested budgets. Chance precision and its interval are withheld at every budget because the selection cohort is incomplete. Exact chance coverage depends only on the budget. No person, item, bin or exclusion breakdown is released.

## Reproduction and integrity

The completed run used plan commit `a493331529efb15e60ff99767ad736b341292ffc` and implementation commit `76e05f30c5c703158d3893c8ca65a76b901ff795`. See the [source inventory](../2026-12-19-ghost-datasets/provenance.json) and [study description](../../wiki/entities/ds009147-production-effect-memory.md). The runner checked input hashes before scoring and again before writing. The aggregate records the input digests and software versions.

The recorded command was run from the repository root. Each run requires a fresh private output directory. Choose an unused tag for a reproduction.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-memory-ranking/run.py --output g13-recall-01
```

| File | SHA-256 with LF line endings |
|---|---|
| `prereg.md` | `de14edc4dae832a085b2a4a97be6d96f68571bfdbfeb1ca8cbf09a73549f0e77` |
| `freeze.json` | `b26282455196ba63e2976df152b733d9be1ae0168d9e504be0cd7c037ab24989` |
| `run.py` | `bd948d21aece32d4db911587c9383f7c7e8f81efb5dc42037967b3ffbab11bd8` |
| `results/aggregate.json` | `c08e7b865efeba9e510d9a544a140e71e733ff8c2b2f2f100d3d04649ce502d1` |
