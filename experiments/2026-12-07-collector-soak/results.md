# Registered Collector endurance attempt

**Interrupted in epoch 1.** The December 12 handoff at 15:29 PST records that all three launch PIDs were absent. The final saved checkpoint still read `running`. It was last saved on December 8 at 23:25 PST. These figures come from that recorded observation. [Handoff](../../HANDOFF.md) · [Registered workload and gates](plan.md)

| Epoch 1 checkpoint evidence | Recorded count |
| --- | ---: |
| Verified pairs | 3,721 of 8,640 |
| WebSocket source resumes | 41 |
| WebSocket client resumes | 41 |
| LSL resumes | 20 |

The lifetime memory peak and the uninterrupted 24-hour result are unavailable. The checkpoint covers completed pairs. It cannot establish terminal decision totals, full-run latency or memory gates. Retain the private epoch files, including any partial pair after the checkpoint.

## Check

From the repository root in PowerShell, use the private launch record to select the run. The inspection reads the checkpoint and the current epoch's summary if available. By default it does not query any process.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$py='.venv\Scripts\python.exe'
$folder='experiments/2026-12-07-collector-soak'
$r=Get-Content -Raw -LiteralPath (Join-Path $env:TEMP 'fidetype-p3-11-active.json') | ConvertFrom-Json
& $py -I -B "$folder/inspect_run.py" $r.root
```

To check the controller observed at launch for **this root, epoch and machine**, supply its recorded PID, epoch and full revision. For the first registered attempt those values were:

```powershell
& $py -I -B "$folder/inspect_run.py" $r.root --controller-pid 46048 --epoch 1 --revision e95577e8517f4489447f8c7a4ededae0d1ef38af
```

If available, also pass `--birth TOKEN` from the trusted launch observation. Windows tokens are `windows-` followed by the process creation time as a decimal UTC FILETIME. Linux tokens are `linux-<boot UUID>-<start ticks>` using field 22 of the controller's proc stat. Use the controller's identity, distinct from the launcher and collector. Never derive the expected token from the PID currently occupying the slot.

An absent controller or a confirmed reused PID establishes interruption for a checkpoint that still says running. A present PID without a verified birth token, unavailable process information or a mismatched epoch or revision leaves liveness unknown. A matching identity shows presence at the instant of the query. It cannot prove progress or uninterrupted operation. A null epoch peak means no usable peak was read. The registered `soak.py status` command prints saved state only.

If the checkpoint changes during inspection, repeat the command to read the latest saved pair and resume counts. The check rejects a status inconsistent with the mode, epoch or pair count. Only a positive finite lifetime peak counts as a measurement.

## Stop, resume or start again

- **Orderly stop.** After confirming the active controller belongs to the intended run, use `& $py -I -B "$folder/soak.py" pause $r.root`. Wait for the pair boundary, a saved paused state and controller exit. An already interrupted epoch needs no stop request. Leave a reused PID alone.
- **Diagnostic resume.** First confirm the old controller and collector have exited, the timing slot is available and the checkout matches the recorded full revision and reviewed dependencies. With the CPU environment above, run `& $py -I -B "$folder/soak.py" resume $r.root` from that checkout and retain console logs privately. Resume starts a new collector in a new epoch at the first uncheckpointed pair. Retain each epoch separately. A failed checkpoint is terminal.
- **Fresh endurance attempt.** Reserve an idle timing slot and verify the registration and independent review. Set `$newRoot` to a fresh private directory path outside the checkout that does not yet exist, and `$revision` to the reviewed full HEAD. Run `& $py -I -B "$folder/soak.py" registered $newRoot --reviewed-revision $revision` under the plan's CPU and disk limits. Record the new controller identity and retain private console logs. Only a fresh, uninterrupted run can supply the registered 24-hour evidence.
