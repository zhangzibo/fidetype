# Calibration replay for competing KT keys

This is an offline engineering check of the [single candidate](README.md).
It has no test, held-out, training, threshold search or manifest mode.

## Generated example

From the repository root in PowerShell with the editable CPU environment:

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'; $env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/kt_offer_evidence/calibration.py --demo
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/kt_offer_evidence
```

The demo uses four generated bursts, the SDK key renderer and an always-offer
stub. Three offers survive. Four are required. These are software checks only.

## Later authorized calibration input

Use only after separate registration, approval and provenance review.
Provide one trusted local UTF-8 JSONL file (at most 32 MiB). The first line
is the JSON serialization of this header, where `N` is a positive integer:

```python
from fidetype.adapters.kt_semg import KEY_VOCAB
header = {"schema": "kt-offer-calibration/1", "columns": list(KEY_VOCAB), "bursts": N}
```

Follow with exactly N lines in the independently frozen order. Each line is
one bare nonempty array of rows, each row 32 numeric log probabilities.
Use the [gate's normalization and range rules](README.md). Include no text,
identifiers, recording metadata or controls. The file contains only the
fresh selection phase. Do not pass the old 173 bursts and ask for a split.

```powershell
.venv\Scripts\python.exe -I -B tools/kt_offer_evidence/calibration.py --calibration $phase --sha256 $phaseDigest --guard $originalGuard --expected-offers $real $flat $shuffled $legacy
```

The digest covers the exact file bytes. The four integers are independent
**ungated offer counts** in that order from the approved baseline replay.
Use the original [KT guard](../../src/fidetype/pretrained/manifests/kt-semg-lda.json).
The command verifies its pinned digest, configuration and historical sheet,
and disables offer gates. Each original withhold and retained offer must be
unchanged. Only a veto to a clean withhold is allowed. The frozen KT guard
has zero expected commits. Any commit, asset mismatch, invalid matrix,
missing item, SDK error or baseline drift refuses the replay (exit 2).
Exit 0 means a complete aggregate report on stdout. Keep the report private.

## Reading the counts

- Real, flat and shuffled matrices use the same `gate.paired_decision`
  path and fixed 0.25 s spacing. For 300 flat matrices, draw burst indices
  with replacement and fill each matching shape with `-log(32)`. Separately,
  draw one shuffled matrix per real burst in order, sampling its frame count
  of rows with replacement from the concatenated phase pool. Both generators
  start at NumPy seed 3305. Inside each burst the unchanged candidate restarts
  seed 34 for 99 order permutations. No alternate draws or retuning.
- `legacy_equal_score_ungated_only` uses the SDK n-best control with the
  same seed and 300 draws. It retains rendered alternatives, sets their
  scores to zero and drops confidences. This diagnostic has no matching
  posterior matrix. It supplies no gated result and cannot satisfy a frame
  control. The [older calibration](../../experiments/2026-12-17-kt-order-offers/plan.md)
  also used rendered string lengths and a pool shared across phases.
- `vetoed` counts original offers suppressed. `withheld` also includes
  original withholds. Unsupported inputs remain in all burst denominators.
  Length buckets show original and retained offers. Retention requires
  positive original real offers m and at least `(85*m + 99) // 100`
  retained. For example 108 needs 92, and 65 needs 56.
- The [SDK rule](../../experiments/2026-11-21-p5-31-offer-control/results.md)
  uses filtered offers over **all** bursts in each arm. Each null rate must
  be at most half the real rate and either have at most `floor(n/20)` offers
  or one-sided Fisher p ≤ 0.05 for a lower rate. The SDK compares before
  rounding. Both null checks can hold with no surviving offers. Inspect
  retention separately. Shared windows limit independence.

## Remaining work

Freeze code, environment, sample sizes, asset and baseline identities,
matrix provenance and recording order before access. Independently confirm
that selection and any later held-out calibration use disjoint recordings
and pools, excluding previously used inputs, the reserved recheck and test
data. A file digest cannot establish those facts. Stop if fresh inputs or
either control are unavailable. Review calibration evidence before any
separately authorized single locked recheck. This tool establishes neither
LTT retention nor the original list-control result for the candidate.
Reconcile those requirements before any release review or manifest change.
