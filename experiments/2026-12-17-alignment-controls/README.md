# Prospective alignment controls

CPU helpers only. No experiment plan, pass threshold or study result is established here.
From the repository root in PowerShell, with generated inputs or after approval of a future plan, run

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$d='experiments/2026-12-17-alignment-controls'
.venv\Scripts\python.exe -I -B "$d/controls.py" route libraries.json
.venv\Scripts\python.exe -I -B "$d/controls.py" c2 counts.json
```

Both commands print JSON. Keep private inputs and outputs outside Git. See
[test_controls.py](test_controls.py) for complete generated inputs.

## R/S library selection (P15-42)

Supply integer `min_lag`, `max_lag` in frames and a `libraries` array.
Each row has a unique `library_id` (identify budget, arm, seed and label permutation),
`arm` (R or S), `align` ("forced") and integer `lag` from forced library stats.
The proposed selector retains forced cuts inside the inclusive bounds and requests
uniform cuts outside them. Invalid stats stop processing. Check the full library
roster against the plan before use.

[P15-36](../2026-11-22-p15-36-budget-matched/results.md) reports saturation at 99.
[The builder](../2026-11-21-p15-35b-synthetic-on-top/p35_lib.py) clips at 100 by
default and returns zero if no valid last frames exist. Zero alone cannot establish
alignment quality. Pre-register both bounds and treatment of these cases before use.

For a future runner, pass `select_library` a callback such as
`lambda mode: L.get_library(bc, store, mode, arm, seed, ls)` plus both keyword bounds.
Use the returned library for both the usable-text check and training, and record the
returned forced lag and actual cut. P15-36 checks a library and P35b loads one again
in `train_b`. Changing only the check would leave training unchanged. Isolate caches
and checkpoints by policy, budget and permutation. The old label-shuffle boolean
cannot distinguish repeated derangements. H2–H4 still require a registered rerun.

## Repeated C2 (P15-46)

Use one file per fixed E1 arm, recipe, test split and budget. Set `seeds` (integer list),
`derangements` (ordered list of distinct run names), `bootstrap_n`, `bootstrap_seed`
and `runs`. Each row needs `seed`, `run` ("normal" or a listed name), ordered
`sentence_ids` (stable opaque IDs), `test_ref` (positive character counts) and
`test_edits_final` (nonnegative edit counts). Verify IDs from the split and actual
evaluation order. Equal lengths alone cannot prove pairing. Require a complete grid.
Run names alone cannot prove distinct permutations. Verify permutation provenance
and use each run's own aligner and library as in [P15-43](../2026-11-23-p15-43-c2-30min/p43.py).

Within each seed, average edits across fixed derangements per sentence. Subtract
normal pooled CER from mean deranged pooled CER. Resample whole sentences with
replacement using identical indices across runs and recompute the ratio of sums.
The percentile CI95 follows [E1](../2026-11-19-p15-08-e1-cross-body/e1.py)
with the supplied RNG seed reset per training seed. It covers sentence sampling
conditional on the runs. Individual CERs follow the supplied name order.

[F3](../2026-11-23-f3-full-data-controls/plan.md) uses a mean and run count for
E+ C2, with paired intervals for arm comparisons. Its decision rule does not
settle this E1 question. Fix the roster, aggregation, bootstrap settings and
per-seed pass rule before any evaluation. The command reports estimates only.
A registered application and per-seed verdicts remain outstanding.
