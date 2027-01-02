# P15-63 validation frame check

Run from the repository root with the CPU environment and local Fidetype import.
The demo takes no arguments, generates all three rosters and prints aggregate
JSON only after every check passes. It reads no data files and writes no results.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/validation_noise/check.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tools/validation_noise -p test_check.py
```

## In-memory use

Call `check(doc, trials, roster_sha256=pin, signal_sha256=pins)` from
[check.py](check.py) once per independently admitted validation decoder.
Use the existing [metadata and ordered draw pin](../../experiments/weaker-noise-controls/validate_inputs.py).
Both `t15` and `m413` require 722 `val_select` trials each. `t12` requires
480 `trust_pool` trials covering `fit_a` and `calibration`.

Supply a one-pass iterable of `(opaque_trial_sha256, scores)` pairs in roster
order. Scores are float32 NumPy arrays with 41 columns and finite mass per
frame. Masked tokens may be negative infinity. Supply a separate dictionary
mapping each key to the lowercase SHA-256 hex digest of its real score bytes
(little-endian float32, C order). Obtain both pins independently of the
submitted inputs. The caller must establish split provenance before admission.
The checker cannot detect false labels backed by matching false pins.

## Pass criteria and limits

Require one PCG64 draw per trial from the decoder stream seeded with `[0, 13]`.
Check the float64 log-noise matrix against the pinned digest and independent
calculation, then require both mixtures to use that same draw. The guard in
[replay_records](../../experiments/weaker-noise-controls/replay_v2.py) must
receive byte-exact real, 5% and 10% scores in order under the
[registered arithmetic](../../experiments/weaker-noise-controls/plan.md).
Require a matching record per call and complete input and event exhaustion.
Any difference, omission or producer failure invalidates the whole check.

Memory scales with roster metadata and one trial's workspace. The guard
always withholds. Only empty internal references are used. Generated checks
provide no measured validation evidence. Held-out replay, guard scoring and
cards remain outside this tool.

## Generated guard scoring

With the CPU settings above, run the separate [scoring tests](test_score.py).

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tools/validation_noise -p test_score.py
```

[score_generated](score.py) builds its own validation inputs and references.
The integration test supplies generated guard files, a two-word lexicon,
decoder settings and a fluency table. It exercises all ten system slots,
including M4-13 `@single`, through the experiment's guard factory, CPU word
decoder, rescoring and grounding pipeline. The test checks the paired counts
and commit transitions against the SDK decision logs.

The frame probe checks the clean, 5% and 10% inputs during replay. The same
draw supplies a generated 25% endpoint for the last descriptive transition.
Both fluency modes use the same decisions. The [existing scorer](../../experiments/weaker-noise-controls/score_levels.py)
returns per-level statistics in memory. Failed guards have no partial scores.
The tests use temporary generated files and issue no cards. The fixture
settings do not identify the historical guards. Measured scoring still needs
the [registered admission checks](../../experiments/weaker-noise-controls/plan.md)
and historical flags, including the 25% endpoint.
