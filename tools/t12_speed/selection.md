# P14-14 - Train-only decoder selection for T12

Prospective draft against `10cfa34a`. No registration, fit, certificate or
execution approval. [D-67](../../wiki/questions/decision-queue.md#L123)
does not authorize training.

Run `.venv\Scripts\python.exe -I -B tools/t12_speed/selection.py` from the
repository root under the CPU masks. It prints counts from public SDK
metadata. The [SDK](../../src/fidetype/benchmark/tracks.py#L397) enumerates
file rows by index. Its digest sorts entries, so the draft also pins the
ordered registry. Stop on drift. Never sort hashes to reconstruct order.

## Proposed allocation

Across 24 session groups, official train has 7,900 rows (140 to 480 per
group). In registry order within each group, use the following roles.

| Role | Per group | Total | Allowed use |
|---|---:|---:|---|
| Fit | 80 to 420 | 6,460 | Fit candidate decoders |
| Selection history | 20 | 480 | Raw bins only |
| Selection | 20 | 480 | Compare checkpoints and choose upstream settings |
| Calibration history | 20 | 480 | Raw bins only |
| Official calibration | 20 or 40 | 880 | SDK guard after the decoder is frozen |

The last three **train** slices take the final 60 train rows. Neither
history slice supplies labels, gradients or selection scores. Exclude all
880 official test and 1,200 competition holdout rows from this plan.

Use `selection.plan()` in memory. For each target role pass independently
reconstructed `Trial(unit, group, role, history)` records in order to
`verify_windows` before feature access. History holds SDK aliases for raw
bins, never recursively normalized trials. Follow [v2 preparation](../../experiments/2026-11-13-confirmatory-t12-v2/prep.py#L62).
Pool all bins of the preceding 20 rows in the same session. The first 20
fit targets share their own first 20 rows, so startup includes current
and sometimes future fit bins. Each later selection or calibration window
can include earlier rows of its own role. Including targets, the three
disjoint sets of raw inputs contain 6,460, 960 and 1,360 trials.

## Before use

Independently authenticate file bytes, session mapping, original indices,
fingerprints, role boundaries, block order, chronology and access to each
required raw history. Stop on unknown order, missing rows or physical
aliases. Registry hashes alone establish none of these facts.

Freeze all upstream choices before official calibration. Use
`prefix_fit.make_fit(frozen_route=..., ...)`. [A4](../../docs/trust-guarantee.md#L49)
also excludes tuning on the 200 SDK fit rows. [Earlier selection and test
exposure](refit.md) remain. Shared sessions and rolling histories still
require review of independence and exchangeability.
