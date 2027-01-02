# P13-24 · Attempt 002 recovery review

**Hold.** The S stage ended on 2026-12-17 at 16:32:01 PST. The supervisor
confirmed termination of its owned job. The initiating guard is unresolved.
A separate runner byte mismatch now blocks recovery.

## Recovery check, 2027-01-02

With owner approval, we restored only the plan and runner outside the
checkout. Both matched the registration and launch trees byte for byte.
Independent review confirmed the match. The documented original supervisor
and scratch locations contained no files. No matching Recycle Bin entries
were found. We could not verify the pin inventory or the 155 checkpoints
reported in the archived handoff. The reason the files are absent is
unknown. Recover original evidence from a trusted backup before using
the checks below. Never generate replacements or treat the source match
as a completed run. No attempt was launched.

## Earlier evidence

- The attempt claim matches the pin inventory. The three Python wrapper
  digests match it. The worker start marker matches the admission handshake.
  The last heartbeat and cleanup list the same three processes. There is no
  recorded worker failure, stage return, acknowledgement or clean exit.
  No worker result or checkpoint content was read for this review.
- The private monitor at lines 15–16 raises `SystemExit(77)` for any failed
  assertion. Lines 366–368 discard its code and traceback. The recorded
  `SystemExit None` ends with the Windows error attribute. It does not tell
  us which assertion failed. The supervisor caught its own exception before
  recording a launcher exit. The [runner's STOP branch](../../experiments/2026-12-16-es-rank/run.py#L450)
  executes in another process.
- No stop request or resource-stop message appears. In isolated generated
  checks of the monitor's guard, RAM, peak memory and deadline failures
  logged a resource stop. Timing ownership, a registered job and the disk
  floor each reproduced the unlabelled exit (lines 215–225). The priority
  check at line 284 also uses the same assertion. These are indistinguishable
  possibilities. The logs cannot identify an offending process or a cause.
- The registered runner at `b9530874` has LF in Git. On 2026-12-24 its
  working copy had CRLF and a modification time after the stop. Converting
  CRLF to LF **in memory** reproduces the pinned SHA-256 exactly. The
  verifier normalizes line endings for the Git comparison but uses raw
  bytes for the inventory and verification keys (lines 47–63). The runner
  also checks [raw-byte stamps](../../experiments/2026-12-16-es-rank/run.py#L394).
  A clean Git diff can therefore coexist with a resume refusal. The current
  mismatch does not explain the earlier mid-stage interruption.

## Recover the runner from local Git only

The registration (`b9530874`) and launch (`b4bbb455`) both identify blob
`086dc00a8ff9a7391110e65a8fa0a41eff7cce61` for the runner. Its 21,227
bytes contain 473 LF and no CR. The raw SHA-256 is
`c752e811e6502a47642f34e09ec7c0288dc82442276c6dcfc66395677bbfb205`.
This is the Git digest. The earlier diagnosis links those LF bytes to the
attempt pin. This check does not independently read the private inventory.

From the repository root, with both commits available locally, run

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/es_rank_recovery/test_recover_runner.py
.venv\Scripts\python.exe -I -B tools/es_rank_recovery/recover_runner.py
```

[`recover()`](recover_runner.py) verifies both tree entries and returns the
exact blob in memory after checking its raw SHA-256. It never reads the
working runner, imports it or writes a copy. The command prints a summary
only. Exit 0 means the Git bytes match, 1 means a mismatch and 2 means
invalid usage or missing local evidence. All attempt gates below still apply.

## Read-only check of private metadata

From the checkout root use an isolated CPU shell. The first command after
the masks uses only generated fixtures. The second checks the R-100 supervisor
metadata and runner bytes. It never imports the private wrapper, reads stage
logs or opens trial files.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/es_rank_recovery/test_es_rank_recovery.py
.venv\Scripts\python.exe -I -B tools/es_rank_recovery/diagnose.py
```

Exit 1 means runner drift. Exit 2 means the evidence needs review. Exit 0
confirms only the observed shutdown pattern and exact runner pin.

## Before any separately approved attempt

1. Preserve both claims, the original wrapper, scratch, environment and all
   evidence. Do not synthesize a receipt or change the pins. No clean exit
   exists for receipt recovery.
2. With separate authorization, prepare an isolated checkout with the
   registered runner's exact LF bytes. Confirm its raw digest against the
   original inventory. Leave the frozen working copy unchanged.
3. Require an independent check of the full inventory and existing groups
   under the original verifier. The [R-102 record](../../docs/archive/handoff-2026-12-08-to-2026-12-19.md#L117)
   reports 155 validated S groups. This review did not revalidate them.
4. Coordinate exclusive CPU availability, recheck the timing and resource
   guards, and obtain explicit approval before attempt 003. Only then use
   the reviewed recovery procedure and a fresh attempt claim. Follow the
   [registered plan](../../experiments/2026-12-16-es-rank/plan.md) for any
   partial group. No rank conclusion is available.
