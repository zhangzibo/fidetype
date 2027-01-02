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
.venv\Scripts\python.exe -I -B tools/validation_noise/audit.py t12 --historical-archive
```

## Evidence required before replay

| Mode | Ordered validation roster | Candidate and independent signal binding |
|---|---|---|
| `m413` | 722 `val_select` entries | [CPU decoder](../../experiments/2026-11-17-trust-reruns-m4-13/decode_cpu.py) merged archive checked against its original checkpoint-specific session parts |
| `t15` | 722 `val_select` entries | [M2-19 fixed0](../../experiments/2026-11-15-m2-19-trust-retune/decode.py) mixed archive, external pins required |
| `t12` | 480 `pool` entries from `fit_a` and `calibration` | [Confirmatory v2](../../experiments/2026-11-13-confirmatory-t12-v2/decode.py) mixed archive, external member pins or the published whole-file digest |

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

For `t15` and `t12` with `--pins-stdin`, use the existing `signal_sha256` dictionary. Hash the UTF-8
string `mode:checkpoint_sha256:member` for each key, using the original member
name without `.npy`. Values hash little-endian float32 score bytes in C order.
Both hashes are lowercase SHA-256 hex. Require a trusted prior inventory or
independently verified source. Never compute pins from an unchecked archive.
Verify the origin of the session parts before relying on them. The comparison
detects merge drift and cannot establish that the original decode was correct.

## T12 historical archive

Use `t12 --historical-archive` only with permission to read the complete
mixed container as raw bytes. This mode accepts no stdin pins, alternate
digest or archive path argument. Three committed records agree on the SHA-256
of the original `logprobs.npz` file.

| Published record | Immutable commit | Line |
|---|---|---|
| [Commit guard v2 plan](../../experiments/2026-12-04-commit-guard-v2/plan.md) | `1f6936fb66a0aaea64d69928584d57eafd898fa6` | 251 |
| [Commit guard v2 configuration](../../experiments/2026-12-04-commit-guard-v2/config.json) | `b11d83362125a5b3bbfdf66204f10af6a611ff8e` | 84 |
| [Input controls plan](../../experiments/2026-12-17-input-controls/plan.md) | `f7a9ff4d9b34367b757e50e773c2d8748c3b9ceb` | 142 |

The audit reads one immutable snapshot of at most 32 MiB and checks the
SHA-256 of every raw byte before any ZIP parsing. This includes bytes
outside validation. The same snapshot supplies the ZIP directory, the
validation member hashes and the replay inputs. Only the 480 roster members
are opened. No held-out array is extracted or parsed. The existing
checkpoint, provenance, roster, order, draw and frame checks still apply.
This establishes byte identity with the historical file. It cannot establish
whether the original decoder was correct.

## Historical validation result, 2027-01-02

The owner authorized hashing the complete mixed container, including
the raw bytes outside validation. The checksum matched the historical
value. Only the 480 validation arrays were opened. The audit verified
35,277 frames per track and 1,440 matrices across the three tracks.
An independent reviewer repeated the check. There was no prediction,
held-out scoring or card publication. This result does not supply either
T15 binding or verify the identities of historical guards.

## Saved settings and original cards, 2027-01-02

The approved read-only check covered the two tracked guards and eight
local configurations. All ten IDs matched the successful entries at
ce15bfa. The loader also checked the codec, offer gates and saved commit
gate against the configured selection. Three grounding gates were active,
one was off and six were absent. The separate single-test system was
included. Independent verification reproduced the settings result.

All 20 historical aggregate cards matched the pinned release. Both modes
agreed on real counts and noise commit totals across 6,107 system-trial
pairs per mode. The real track had 368 commits including 58 wrong.
At 25%, 50% and 75% noise the historical totals were
6, 0 and 0 commits respectively. These are repeated systems on shared
trials. Do not pool the two modes or treat these as independent trials.

No private outcome, signal or score cache was opened for this check.
No decoder or grounding callback ran. The settings check cannot establish
runtime parity or authorize scoring. The new 5% and 10% results still
require the [admission checks](../../experiments/weaker-noise-controls/admission.md)
and measured replay. Leave the historical cards unchanged.

## Completion criteria

Require complete membership, matching provenance, all three byte-exact guard
inputs and complete replay for every trial. Success prints aggregate counts
only. Missing evidence or any mismatch exits nonzero. No held-out replay,
prediction, scoring or cards. Passing one decoder leaves the others open.
