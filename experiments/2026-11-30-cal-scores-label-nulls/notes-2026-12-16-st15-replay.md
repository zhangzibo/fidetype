# S-T15 derived-output replay · 2026-12-16

**The [subsequent rebuild](notes-2026-12-16-st15-rebuild.md) recovered 0.40.** This earlier sensitivity check used saved CPU outputs before the grid winner was known. It leaves the original results in place.

## Split and decoder check

The [replay](replay_st15_grid.py) follows [stage_t15](run.py) through session ordering, day matching and test exclusion. From 722 validation-selection entries it retained 616. The frozen seed-0 split assigns 154 to calibration, 231 to policy search and 231 to LTT. All 231 ordered LTT item hashes and all 231 group hashes matched the saved export. The policy search needs the other 231 decodes.

I checked 45 derived candidate cache files for the producers' binary or hexadecimal SHA-1 keys over contiguous float32 frames after the frozen frame scaler. At the original temperature (2.384950301370056), the scan found 0/231 policy keys and 0/231 LTT keys. As a positive control, the F2 cache matched 462/462 at its own temperature (2.37015800035291). Substituting those candidates would change the decoder inputs. This scan covers the cache names and formats listed in the script only.

The original [decoder](../2026-11-10-b2t25-trust/run.py) also needs the pronunciation dictionary, character LM and word counts. Its configured paths lie outside the authorized derived tree. No copies with the configured filenames were found under that tree. Recovery still needs the original policy row, a matching candidate export or access to the exact decoder assets for a policy refit.

## Additional controls

Using the saved LTT scores, labels, fallback flags and groups, I replayed the original seed streams and checked every archived null and group-control field against the [summary](results/summary.json). I then applied the largest possible floor from the [earlier audit](notes-2026-12-16-st15-grid.md). The original 60 nulls reproduced unchanged.

| Extra draws | Count | Minimum lambda | Thresholds raised at 0.50 | Commits removed across draws |
|---|---:|---:|---:|---:|
| NW, random groups of matching sizes | 10,000 | 0.45 | 77 | 167 |
| NP, size comparison | 500 | 0.52 | 0 | 0 |

Floors of 0.30 and 0.40 leave every extra draw unchanged because the step takes the maximum. At 0.50, mean randomized NW commits fall from 21.6662 to 21.6495. The 95th percentile of the 500 group means falls from 25.5575 to 25.4. Real minus randomized mean changes from −0.0662 to −0.0495 and the identity p-value from 259/501 to 258/501. The size test and the 0.91 R2 false-alarm rate stay unchanged. All three possible floors give the same decisions. These conditional results cannot identify the historical floor.

Run from the repo root with CPU masks, one thread and the original derived outputs available.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-11-30-cal-scores-label-nulls/replay_st15_grid.py
```

The script reads derived outputs and public files only. It prints aggregate checks and writes no files. To repeat the optional decoder search, append `--scan-caches` on an idle derived tree with enough memory for the largest cache file.
