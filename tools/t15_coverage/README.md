# P6-09 option B - T15 HDF5 validation draft

This is an offline candidate for the **next** track version. It uses the
proposed 0.3 salt and the existing SDK entry layout and digest. The active
registry, scoring rules and v0.2 entries stay unchanged. The current registry
will reject the new slug until adoption. Follow [versioning](../../docs/benchmark-tracks.md#versioning)
and [governance](../../GOVERNANCE.md#3-decision-process) before registering
the split or publishing new scores.

## Reproduce

From the repository root in the editable CPU environment, run

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/t15_coverage/test_variant.py
```

`variant.build()` reconstructs the [candidate](b2t25-t15-hdf5-val-eval.json)
from two committed inputs at `f0a8dab5`, pinned by SHA-256 after LF normalization.
The tests compare every field and the SDK digest
`7125b26ab1281ea32164b828211c9c5957494a541eb6216e3267135c60cf8300`.

- The [inventory](../../src/fidetype/benchmark/splits/halluc-v0.1/b2t25-t15-val-eval.json)
  fixes session order and three unknown-label exclusions among 704 odd positions.
  All 701 eligible trials belong to the scored set. The local ID uses
  `<session>|val_eval|<i>` with the original within-half index. Group by session.
  The fingerprint binds that ID to `val|<2i+1>|<legacy reference hash>`.
  It covers roster and reference identity only, without signal authentication.
- The [audit](../../wiki/questions/t15-split-audit.md) found no physical trial
  in two partitions. Its [published counts](../../experiments/2026-11-17-t15-split-audit/results/audit-counts.json)
  show 701 evaluation keys each for M4-12 fixed0 and M4-13 long0, zero train
  hits and zero selection hits. This reuses archived evidence. The legacy
  `val` token alone cannot distinguish the two validation halves.

## Migrating the two guard entries

For each independently verified decoder inventory, call
`migration_index("m4-12", records)` or `migration_index("m4-13", records)`.
Provide pairs of original `<session>|val_eval|<i>|L0` key and independently
reproduced legacy reference hash (first 16 SHA-256 hex digits of the UTF-8
whitespace-collapsed reference). The result maps candidate unit hashes to
zero-based input offsets. Missing, repeated, extra or mismatched records fail.
The caller must verify model provenance and bind actual decoder outputs to keys.

Rebuild and rescore both entries after approval. Keep calibration and tuning
outside this roster. Never extend or relabel the 103/816 partial entries.
This target has prior evaluation exposure. Zero decoder-training trial overlap
does not establish unseen text. Repeated sentences require a separate overlap
review under [P6-11](../../wiki/proposals/future-benchmark-comparisons.md).
The old PKL overlap map cannot certify this new namespace.
