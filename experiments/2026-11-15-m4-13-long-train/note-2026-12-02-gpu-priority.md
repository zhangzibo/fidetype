# Note 2026-12-02: GPU priority in `t15.below_normal_priority` (P2-25, gap 282)

This folder is the record of a pre-registered run that ended on 2026-11-15. This note records one later code change.

## What changed

- `t15.below_normal_priority()` (called at import by `train.py`, `eval.py` and `decode.py`) now returns at once when
  the process is in the `gpu` isolation class (env `FIDETYPE_ISOLATION_CLASS=gpu`).
- Without that variable, the function does what it did before: BelowNormal priority on Windows, `nice 10` elsewhere.
- The `gpu` class is new in `fidetype.utils.isolation`: background CPUs, Normal priority.
  Start a GPU run in it with `python -m fidetype.utils.isolation run --class gpu -- <python> train.py ...`.

## Why

At BelowNormal priority, CPU-bound background jobs delay the kernel launches of a GPU trainer, and the GPU waits.
The launchers already start GPU runs at Normal priority, but this module lowered the priority again at import.

## What did not change

- No maths, data, configuration, seed or checkpoint logic. The M4-13 results are not affected: the run is over.
- Runs that import this module and do not set the `gpu` class (for example the E2 runner and the commit-guard
  runner) behave exactly as before. The commit-guard runner sets Normal priority itself after the import.

## Check

`tests/test_isolation.py::test_t15_priority_skips_gpu_class` runs the function in two child processes (with and
without the `gpu` class) on the CPU only.
