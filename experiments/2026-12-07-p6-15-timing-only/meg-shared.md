# Synchronous MEG timing control

This implements the [paired protocol](plan.md) and the [December 17
extension](admission-2026-12-17.md#synchronous-meg-correction-and-extension).
The recording run still needs independent review, a commit, a CPU slot
and approval for private scratch storage. Only generated fits have been
checked here.

## What is paired

- [Admission](live_bindings.py) calls the [original index selector](original_meg_index.py).
  Use the stable expanded cache as input. Only the 20 historical blocks
  enter the fit. Assign noise ordinals in retained sidecar order before
  sorting recording IDs numerically. Keep the original order within ID.
- For each block use the measured matrix or seed-0 continuous noise of
  the same dimensions, before cutting the −0.2 to +0.3 s windows into
  10 bins. Before extraction, recompute each target's normalized sentence
  split with [assign_split](../../src/fidetype/data/preprocess.py).
  Check that every integer key offset lies inside its segment and every
  segment lies inside its block. Reconstruct the historical boundaries
  from all key centres, including dropped keys. At 100 Hz, start 40
  samples before the earliest centre and end 51 samples after the latest
  (exclusive), clipping both to the block. Stop on any discrepancy or
  reuse of an eligible centre across splits in one block. Distinct
  centres can have overlapping windows. Compare each arm's trial identity,
  split, key times and labels with the same sidecar. Drop training prompts
  and trials with no eligible keys. Retain the original edge handling.
- Use the [historical stage](../2026-11-08-m2-real-keystroke/run.py),
  its pinned [configuration](../2026-11-08-m2-real-keystroke/config.json)
  and the [original trainers](../../src/fidetype/decoders/keystroke.py).
  For each ID choose the regression penalty by three-fold grouped trial
  log loss. Refit on all training trials. Stream one ID at a time into
  the shared CPU MLP. Its own 10% training-trial holdout selects the
  lowest loss over 40 epochs. Both arms use seed 0.
- Choose independently by pooled validation key accuracy, then lower
  validation NLL, then LR. Report fixed LR, fixed MLP and the two
  validation choices paired with each other. Test outcomes never enter
  selection. For each comparison pool the 11 IDs into 10 people in
  first numeric ID order. Apply [paired_accuracy](../../src/fidetype/benchmark/timing_only.py)
  to each person's test denominator and two correct counts. The 2,000
  seed-0 draws resample people and recompute the pooled difference.
  A 95% lower endpoint at or below zero flags ambiguity. The interval
  conditions on one noise realization.

## Private execution

Run from the repository root with the CPU-only PyTorch build available
to the isolated interpreter. The generated checks used PyTorch 2.9.1+cpu.
Check that pytest reports zero skips. Set `$cache` to the private
`cache/spanishbcbl/v1` directory. Set `$work` to a new sibling of other
experiment outputs in an existing access-controlled derived directory.
Keep both outside the checkout and separate from each other.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
$dir='experiments/2026-12-07-p6-15-timing-only'
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider "$dir/test_meg_shared.py"
```

On this host the shared environment lacks PyTorch. For the generated
checks, the following alternative loads only four existing CPU package
directories for this process. It runs no package manager. Use trusted
local copies only.

```powershell
$cpu = @'
import os, sys
from pathlib import Path
base = Path(os.environ['LOCALAPPDATA']) / 'uv/cache/archive-v0'
for name in ('torch-2.9.1+cpu', 'mpmath-1.3.0', 'sympy-1.14.0', 'networkx-3.7'):
    sys.path.append(str(next(base.glob('*/' + name + '.dist-info')).parent))
'@
.venv\Scripts\python.exe -I -B -c "$cpu`nimport pytest; sys.exit(pytest.main(sys.argv[1:]))" -q --noconftest -p no:cacheprovider "$dir/test_meg_shared.py"
```

After admission, use one process. Keep the cache stable. Capture stderr
in a private log for a detached run.

```powershell
.venv\Scripts\python.exe -I -B "$dir/meg_shared.py" --cache "$cache" --work "$work"
```

If using the process-local packages above, the equivalent command is

```powershell
.venv\Scripts\python.exe -I -B -c "$cpu`nimport runpy; sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')" "$dir/meg_shared.py" --cache "$cache" --work "$work"
```

Check progress with `Get-Item "$work/progress.json" | Select-Object LastWriteTime`
or inspect the private log. Stop the running process with Ctrl+C or stop its
verified PID. Repeat the same command with `--resume` once it exits.
Each completed ID regression and each complete shared fit replaces
`progress.json` atomically. A partial fit restarts from its seed. The
checkpoint holds private per-ID counts, validation trial loss sums,
penalties and best epochs. It holds no weights, text or key predictions.
The checksum detects accidental edits. A different input digest, code
or runtime binding stops resume. Preserve failed outputs for review.

`aggregate.json` contains only pooled results and historical checks.
Differences from the [historical report](../2026-11-08-m2-real-keystroke/results/decoder.json)
appear in `real_mismatches`. Compare validation and test key accuracy
both per ID and pooled, plus selection metrics, choice, penalty and
best epoch. A denominator discrepancy stops the run. The old MLP ran
on GPU. CPU results can differ. **Historical signal identity remains
unverified**, even with matching scores. Current hashes only bind
restart inputs. This diagnostic covers synchronous keys only. Keep
both files private. It makes no claim about a language model or policy.

## One-thread scheduling estimate

Generated full-width matrices (3,060 features) took 7.9 s for 1,024
keys and 12.7 s for 3,072 keys in one full grouped regression search.
A warmed CPU MLP took 1.05 s for four epochs on 4,096 generated keys.
Linear scaling to the planned training size suggests about 100 s per
MLP before input and evaluation costs. Allow **20–70 minutes total**
for 22 regressions, two shared fits, repeated block reads and hashing.
Real rank, convergence, disk speed and CPU load can change this estimate.
The shared trainer retains standardized training and holdout arrays.
Their concatenated copies alone add about 450 MiB at full size. Reserve
at least 3 GiB of free RAM for the process. No feature cache is written.
