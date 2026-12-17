# S-T15 policy grid recovery · 2026-12-16

**The rebuilt policy grid selected `commit_p = 0.40`.** The LTT threshold was 0.51. The shipped maximum remains 0.51. This resolves the missing value in the [grid audit](notes-2026-12-16-st15-grid.md) and [cache replay](notes-2026-12-16-st15-replay.md). The value comes from rebuilding the grid, not from inverting the shipped maximum.

## Build evidence

[rebuild_st15_grid.py](rebuild_st15_grid.py) reads revision `da2981a0f18a42b4cef877e39564660a1078ce00` into memory for the SDK, [original word decoder](../2026-11-10-b2t25-trust/run.py), its tune and the [decode wrapper](../2026-11-16-p14-03-replay-validation/run.py). It reads the local pronunciation dictionary, character LM and cached word counts from that build's config. It never calls the corpus fallback. The build's split manifest and guard JSON match the checkout. Local asset availability permits this rebuild but does not independently prove historical byte identity.

- Repeated the [entry builder](../2026-11-17-p6-02b-v02-entries/run.py) ordering and day/text test exclusion on the derived M4-13 validation-selection outputs. Of 722 entries, 616 remained. Seed 0 assigned 154 to fit, 231 to the policy grid and 231 to LTT. All 231 ordered LTT item and group hashes matched the saved export.
- Restored the fit components from [guard](../2026-11-17-p6-02b-v02-entries/results/guard-t15-m4-13.json) `tcfg-995e4aad89eb96aa`, including frame temperature 2.384950301370056, sentence calibration, conformal set and guard. Decoded only the 462 policy and LTT inputs, eight at a time. The original harness evaluated its default 11 × 5 × 6 × 3 × 2 grid on the policy part only. It keeps the first feasible maximum within its 1e−12 tie tolerance.
- The selected row scored **18.78500777 eWPM** with **11/231 wrong commits (4.7619%)**, within 5%. On the separate LTT part the original max rule reproduced 0.51. Every final policy configuration field matched the frozen policy. No training, new test evaluation or guard update took place.

## Null replay with the recovered floor

The [label-null runner](run.py) on its saved S-T15 LTT scores, wrong labels, offer flags and groups reproduced every archived [null summary](results/summary.json) field with the 0.40 floor. This is a post-hoc replay. It retains the original conclusions.

| Null | Seeds certified | Minimum threshold | Median commits |
|---|---:|---:|---:|
| NX | 20/20 | 0.58 | 12.5 |
| NW | 20/20 | 0.51 | 23.5 |
| NP | 20/20 | 0.55 | 14.5 |

R1 failed, its NP reference exception applied and R2 failed. The overall null check still fails. The 500 matched-size groupings × 20 NW draws and 500 NP size draws also reproduced every archived control field. The prior sensitivity replay found minima of 0.45 and 0.52 respectively. Neither binds at 0.40. The hypothetical changes at 0.50 do not apply. NW real mean 21.6 versus randomized 21.6662 gives identity p = 259/501. The size effect remains and the R2 false-alarm rate remains 0.91.

## Reproduction

Run at the repo root with the original derived outputs, configured local decoder assets and build revision available. The child uses the historical SDK for scoring. The parent uses the label-null runner for the replay. Caches stay in memory. On Windows the script checks for at least 2 GiB free before each batch. Output contains aggregate checks only.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-11-30-cal-scores-label-nulls/rebuild_st15_grid.py
```
