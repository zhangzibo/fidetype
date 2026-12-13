# Prepare the original synchronous MEG cohort index

The [historical decoder](../2026-11-08-m2-real-keystroke/run.py) recorded the NPZ names used for each participant in the `blocks` field of its report. The builder reads that field from Git revision `074c3b01094443fb8b0af5dc8718aebc590e63cc` and verifies report blob `5ce59901f60daf29ec24548ad2ed87e503d2c090`. The [cache writer](../../src/fidetype/data/preprocess.py) at that revision sorted the sidecar paths before writing the index. The historical report groups by participant, so its top-level key order cannot supply the global noise ordinals.

The builder requires the original 20 distinct paths across 11 participants. It filters the expanded cache index by exact path and checks that the retained sequence agrees with the reconstructed sidecar order. It checks both siblings exist and checks subject, session and block against the sidecar and cache row. The output gives the existing [timing runner](run.py) absolute NPZ paths in that order. The runner enumerates the list from zero. Each row also records that ordinal for inspection.

For a later authorized preparation, run from the repository root against a stable private cache. Its root must contain a regular `_index.json` file that resolves to that exact path. The builder checks this before reading the index. Set `$cache` to the cache root and `$output` to a **new** directory in an existing access-controlled parent outside the cache and checkout.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-07-p6-15-timing-only/original_meg_index.py --cache $cache --output $output
```

Keep `$output/_index.json` private. It contains local paths and participant identifiers. The builder reads cache and sidecar metadata and leaves the NPZ files in place. Use `$output` as the timing runner's data root only after admission. The historical report authenticates membership and order. It supplies no historical signal-file digests, so byte-level identity requires separate evidence. Both grouped-CV fits remain pending.
