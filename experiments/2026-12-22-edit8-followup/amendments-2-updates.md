# Amendment 2 — offline updates replay with the historical sign test

2026-12-23. Base `11927041`. This prospective correction covers only the updates
family of the [comparison](plan.md) and retains [amendment 1](amendment-1.md).
The first edit-12 reference failed. Edit 8 remained unopened. Register this
correction and obtain independent review and parent approval before any new run.
The previous failure remains evidence. No SDK policy or historical file changes.

## Observed reference failure

The original private `updates-12.json` payload passed its checksum
`065b5200050105dd92810915e1b54ce51b434b54bc5e032f573866cfe5886a4d` and
failed the registered comparator against the [P15-03 aggregate](../2026-11-17-p15-03-f1-m4-13/results/results.json)
at `053e3291`. All 28 challenger reports named noninferiority. The table gives
accepted proposals and phase-C commits/wrong commits. Each row covers seven proposals.

| Seed | Feedback | Historical accepts | Failed accepts | Historical C | Failed C |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | oracle | 3 | 3 | 28/3 | 28/3 |
| 1 | oracle | 3 | 3 | 29/3 | 29/3 |
| 0 | feedback-r0.3 | 7 | 3 | 11/3 | 28/3 |
| 1 | feedback-r0.3 | 7 | 3 | 10/2 | 29/3 |

B1 of seed 0 oracle had 1 worse-only and 18 better-only pairs historically.
The failed run had 5 and 34. The logged legacy counts **and p-values** agree
with the historical sign reports for B1 and B2 in all four runs. In both partial
feedback runs, B2, B3, B5 and B7 changed acceptance. Once B2 changes the live
champion, later proposals can have different candidates, inputs and feedback.
Do not substitute legacy counts into a completed trajectory. Repeat the entire
sequence from its initial guard, including recalibration and phase C.

## Historical method and audit of defaults

- The [original plan](../2026-11-17-p15-03-f1-m4-13/plan.md) at `97a2fc4f`
  specifies a paired sign test. Its [runner](../2026-11-17-p15-03-f1-m4-13/run.py)
  leaves the method implicit. The sole subsequent runner diff at `442c3e4f`
  edited a documentation path. [GuardedUpdateLoop](../../src/fidetype/trust/adaptive.py)
  gained the noninferiority default at `e7880294`. Explicitly select
  `challenger_test="sign"` and level 0.05 only in a freshly imported, offline
  P15-03 module. Leave the SDK constructor unchanged.
- For each 48-item block let w count candidate wrong and champion right, and
  b count the converse. Test the upper tail at w of Binomial(w+b, 0.5), with
  p = 1 for no discordance. Refuse for p ≤ 0.05. The
  [tail function](../../src/fidetype/trust/session_risk.py) is unchanged since
  registration. The original runner passes an impossible reference sentinel
  on unknown feedback. Both top choices count as wrong, so this pair contributes
  to neither discordance count. Keep the pessimistic loss for recalibration.
  Do not introduce CER tie-breaking, rejected-list evidence or an extra probe.
- An audit of source signatures against `97a2fc4f` found the existing feedback,
  loop, evidence gate, updater, calibration and word/beam defaults unchanged.
  At `0254ebc1` missing-champion protection and a separate absolute
  recalibration rule were added. The [updater](../../src/fidetype/trust/update_hooks.py)
  supplies both outputs, using the same inputs on B4/B6. The sign branch runs
  before the noninferiority margins and absolute recalibration branch. Require
  complete paired sign reports on both edits. Keep the existing null and
  evidence checks, threshold raising, rollback and ledger verification.
- The newer calibration options retain sentence-level English top-1 confidence,
  optional groups/users absent, and offer warnings. Stable decoder naming and
  ledger hash changes affect metadata. Initial config IDs differed in all four
  failed runs. Under the existing comparator the remaining oracle block fields
  outside the challenger report and reasons matched throughout, and the partial
  feedback rows first diverged in acceptance at B2. Keep the original ID reporting
  rule and require the complete edit-12 gate again. No presumption of parity.

## Execution and stopping rule

Use the [operator masks and isolated CPU interpreter](plan.md#operation).
After approval run only this entry point from the repository root. The same
command resumes this amendment. Status and stop are separate operator commands.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$dir='experiments/2026-12-22-edit8-followup'
Start-Process -WindowStyle Hidden -FilePath .venv\Scripts\python.exe -ArgumentList '-I','-B',"$dir/updates_sign.py",'run'
.venv\Scripts\python.exe -I -B "$dir/updates_sign.py" status
.venv\Scripts\python.exe -I -B "$dir/updates_sign.py" stop
```

Use only the fresh private sibling `<bci-data>/derived/2026-12-23-edit8-updates-sign/`.
Take the original runner's existing byte lock read-only and the new exclusive
lock. Never import old checkpoints. Use the original validation projection,
DONE gates, background priority, one process, single-family admission at
max(6.5 GiB, 20%), 2 GiB private stop and 3 s polling. All other resource and
stop conditions remain unchanged.

The identity adds the output ID, policy, amendment, script, tests, pinned method
sources and historical evidence to the registered binding. A changed identity
blocks reuse. Keep seed/user checkpoints, drift invalidation, all four seven-block
runs, and the exact original [reference and comparison](compare.py). Verify the
historical sign report format, paired counts, tail and refusal flag even on
resume. Require the full edit-12 reference before any edit-8 access. Stop on
failure. Keep the same edit-8-minus-12 effects, controls and undefined ratios.
This replay cannot authorize the historical acceptance behavior for live use.
