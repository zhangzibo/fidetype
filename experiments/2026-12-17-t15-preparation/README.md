# T15 preparation only

No registration, run, new access permission or budget decision. Use isolated CPU Python with `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`. Commands below assume this directory and the repository virtual environment.

## P15-76 · Gap 278

```powershell
..\..\.venv\Scripts\python.exe -I -B budget.py
```

Print the prospective recipe and 20 validation points. Only the budget changes from [M4-13](../2026-11-15-m4-13-long-train/plan.md). Keep the bucket sampler, seed 0, batch 64, 1,000 warmup steps, causal decoder and 722 val_select trials. The cosine spans the remaining steps to 57,500. The trainer logs the next learning rate at each evaluation. The original halfway checkpoint still has a high learning rate.

After separate pre-registration, review and authorized collection, use `budget.py --compare METRICS EVIDENCE` with the short run's original aggregate metrics.jsonl and one JSON object containing exactly these fields.

| Field | Source |
|---|---|
| `recipe` | Actual effective settings in the format printed above. Exclude descriptive notes. |
| `metrics_sha256` | Lowercase SHA-256 of the exact short metrics file bytes. |
| `original_wall_s`, `short_wall_s` | Independently documented elapsed seconds for the two whole runs under the same start, end and pause convention. Never substitute train_hours or an estimate. |

The tool pins the historical config and [validation curve](../2026-11-15-m4-13-long-train/results/val_select_curve.jsonl), checks both schedules and reports quarter points, final PER difference (short minus original), seconds saved and short/original wall ratio. Inputs attest settings and duration. The tool cannot authenticate them or establish hardware equivalence. Missing comparable wall evidence blocks comparison. Pre-register the acceptable PER cost and time saving before measurement. No automatic recommendation or change to other plans.

Both curves must have nondecreasing cumulative training hours. Each wall duration must cover final training plus all separate evaluations. The lower bound allows 1.8 seconds for rounding the final training counter and 0.05 seconds per evaluation, with each duration bounded below by zero.

## P15-48 · Gap 208

D-27 remains paused. `split_guard.guarded_parts(source_version, read_text_bytes, read_mask)` is an in-memory boundary for generated fixtures. It implements the input side of the [registered writer](../2026-11-23-t15-calibration-holdout/holdout.py), without a second split algorithm or a new projection contract.

- Supply fresh stamp lists in `holdout.tune_source_version` format, canonical ASCII JSON bytes as emitted by T15 prep, and a callback returning a checked integer count and boolean list for a session and allowed part.
- The scanner walks the mixed bytes structurally. It skips evaluation, test and unknown-label strings without decoding them. This requires access to the byte stream and trusts the producer's partition labels. It provides no process isolation.
- The returned train and val_select rows preserve roster order and original indices. Use the existing `assign` and `split_tune_groups` with val_select group exclusion. The generated parity test compares rows with the registered reader.

No private reader or output writer is wired in. An independently reviewed isolated preparer must enforce the original read limits, bind stable stamps through publication and deliver the registered pair before tune-only smoke. The [amended retrain](../2026-11-23-t15-calibration-holdout/amendment-2.md) retains 115,000 steps.

## Generated checks

```powershell
..\..\.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q test_preparation.py --basetemp (Join-Path $env:TEMP ('ft-t15-'+[guid]::NewGuid()))
```
