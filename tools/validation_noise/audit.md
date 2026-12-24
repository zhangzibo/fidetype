# P15-63 validation cache audit

The [frame checker](README.md) can now read the original validation caches.
Run only after independent review, permission and CPU availability checks.
The data root follows the original producers' `FIDETYPE_BCI_DATA` setting or
their home-directory default. No cache is generated or repaired here.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B -m unittest discover -s tools/validation_noise
```

Only the following commands read validation caches. Choose one decoder.
For the externally bound modes, pipe the approved private dictionary as JSON
on stdin. Keep the dictionary outside the checkout and out of reports.

```powershell
Get-Content -Raw -LiteralPath $approvedSessionPins | .venv\Scripts\python.exe -I -B tools/validation_noise/audit.py m413 --pins-stdin
Get-Content -Raw -LiteralPath $approvedFixedPins | .venv\Scripts\python.exe -I -B tools/validation_noise/audit.py t15 --pins-stdin
Get-Content -Raw -LiteralPath $approvedPoolPins | .venv\Scripts\python.exe -I -B tools/validation_noise/audit.py t12 --pins-stdin
```

## Evidence required before replay

| Mode | Ordered validation roster | Candidate and independent signal binding |
|---|---|---|
| `m413` | 722 `val_select` entries | [CPU decoder](../../experiments/2026-11-17-trust-reruns-m4-13/decode_cpu.py) merged archive checked against its original checkpoint-specific session parts |
| `t15` | 722 `val_select` entries | [M2-19 fixed0](../../experiments/2026-11-15-m2-19-trust-retune/decode.py) mixed archive, external pins required |
| `t12` | 480 `pool` entries from `fit_a` and `calibration` | [Confirmatory v2](../../experiments/2026-11-13-confirmatory-t12-v2/decode.py) mixed archive, external pins required |

Checkpoint identifiers come from M4-12 fixed0 accuracy, M4-13 evaluation and
the confirmatory v2 configuration at `1cd06a71`. The adapter verifies the
published preparation file hashes and follows [P14-03 order](../../experiments/2026-11-16-p14-03-replay-validation/run.py).
It derives frame counts from eligible upstream feature headers with stride 4,
patch 14 for M4 and patch 32 with short-input padding for the pool. These
counts determine the ordered draw pin independently of candidate logits.
Only exact validation members are opened. Prompts are never loaded.

For M4-13 supply a private object with `checkpoint_sha256` and `parts`.
The latter lists the SHA-256 of each complete upstream NPZ in original
session order. An independent reviewer must verify and pin these source
archives before opening the merged candidate for replay. Check the original
producer, checkpoint, run history, order, and custody. Current part hashes
alone do not authenticate an earlier decode. Keep all pins out of Git.

The other modes use the existing `signal_sha256` dictionary. Hash the UTF-8
string `mode:checkpoint_sha256:member` for each key, using the original member
name without `.npy`. Values hash little-endian float32 score bytes in C order.
Both hashes are lowercase SHA-256 hex. Require a trusted prior inventory or
independently verified source. Never compute pins from the submitted archive.
Verify the origin of the session parts before relying on them. The comparison
detects merge drift and cannot establish that the original decode was correct.

Require complete membership, matching provenance, all three byte-exact guard
inputs and complete replay for every trial. Success prints aggregate counts
only. Missing evidence or any mismatch exits nonzero. No held-out replay,
prediction, scoring or cards. Passing one decoder leaves the others open.
