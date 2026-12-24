# SpanishBCBL block input for P11-02

From the repository root, run the generated example with NumPy and the installed SDK.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/meg_personalization/blocks.py --demo
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/meg_personalization/test_blocks.py
```

The CLI accepts only `--demo`. It prints generated aggregate counts and key errors. It reads no recordings and writes no artifacts.

## In-memory use

Supply a frozen `Plan` and three ordered iterables of SDK [CachedBlock](../../src/fidetype/data/preprocess.py) objects. Each object contains the NPZ arrays and matching JSON sidecar. Pass a lazy iterable for evaluation.

```python
from tools.meg_personalization.blocks import compare_blocks

report = compare_blocks(plan, source_blocks, calibration_blocks, test_blocks)
```

Declare at least two distinct source people and a separate target. In `Plan.blocks`, list both blocks in numeric order for each source in `sources` order (ses1), then both target ses1 blocks, then both target ses2 blocks. Each `Expected` pins the subject/session/block tuple, complete trial count including practice, output sample count and three SHA-256 digests. Pin the ordered (name, type) channel pairs, raw Hz, default SDK preprocessing version (100 Hz output), MNE version, calibration budget and exact test trial count.

A trusted publisher must verify raw recording parts, log identity, trial inventory and preprocessing lineage independently. Require the common head destination to come from the first training block. At publication, `fingerprints(block)` supplies the source descriptor, full metadata and signal digests in that order. Keep the approved manifest private and separate from candidate caches. Recomputing expectations from candidates would defeat the check. The digests detect drift but cannot authenticate raw inputs or prove how filtering was done.

The producer rejects every directory the SDK lists as a duplicate. Each output device-to-head transform must match the pinned common destination within one float32 epsilon per entry (about 1.2e-7, zero relative tolerance). This allows rounding near unit scale and at most 0.12 micrometres of translation per axis.

The demo uses the SDK's [align_block](../../src/fidetype/data/spanishbcbl.py) on generated triggers. The producer checks that event totals, unmatched MEG counts and match fractions agree. All keys must match. Word and block triggers may be unmatched if the counts allow it.

## Selection and prospective criteria

Use all nonpractice source train trials, the first `shots` target train trials and every target test trial. The SDK sentence split applies across people. Validate even unused blocks and trials. Require contiguous trial indices, matched key triggers, original log assignments and complete windows. Reject the comparison if a selected 200 ms before to 300 ms after window touches samples in any excluded segment. Never trim or replace trials. [compare](run.py) completes all fits before requesting test blocks.

Before any approved study, lock the cohort, manifest, budgets, exclusions and analysis. Compare personal key error with frozen and target-only error on identical keys per target. Report paired differences and uncertainty across people. A lower error than both controls would support adaptation and transfer at that budget.

This requires known key times. SDK filtering and scaling use whole blocks, so disjoint windows do not establish trial-independent preprocessing. The comparison holds feature matrices in memory. Real typing sessions, permissions, provenance review and measured outcomes remain open. Generated scores provide no evidence of MEG performance.
