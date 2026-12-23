# Prospective full-manifest comparison with bounded frame collection

2026-12-22. P4-24, gap 187. Proposed at base `8bb91409`. Independent review and a parent registration commit must precede the full comparison. No real measurement is part of this proposal.

## Question and evidence

Can the bounded numeric receiver complete a new comparison for the entire frozen manifest with zero faults? Preserve the [failed comparison](../2026-12-15-lsl-frame-parity/results.md). The caller never reads that run's private checkpoint, summary, log or failure list. No selective replay, tuning on recordings, hypothesis substitution or repeat on failure.

The [generated diagnostic](README.md) reproduced incomplete accounting with 32 short pulls despite all frames being present. It could not attribute the earlier failures. Both native arms passed. The probe did not resolve fragmentation. Change only the numeric pull for this comparison. Keep cold startup and add no setup delay or probe to the payload pair.

The separate generated validation on 2026-12-22 used the five diagnostic lengths four times each. All 20 fresh pairs passed in 28.089 seconds. The receiver consumed 7,212 frames, 20 markers and zero heartbeats in 644 polls. Both tails were empty. In 17 pairs the receiver collected additional rows. It collected 109 rows across 155 additional zero-time reads including empty reads. This establishes that the new path ran. The native baseline had no failures, so these observations cannot establish improved reliability.

## Fixed intervention

[coalesce.py](coalesce.py) starts one monotonic deadline before the original timed pull. After a nonempty partial numeric result, append immediately available rows while there is room and the same deadline has not expired. Each additional read has zero timeout and requests at most the remaining capacity. Stop at the first empty read, the deadline or 1,024 rows. Reject unequal sample and timestamp counts or oversized returns. No additional wait, new poll, replay, marker change or coalescing of nonblocking reads. A native call already in progress can overrun its requested timeout. These are requested time limits, not hard real-time guarantees.

Keep 32 polls plus one per full 1,024 frames, 10 ms per poll, unchanged merge window, exact frame values and order, one constant time offset and 10 ns tolerance. Keep the original consumer checks, paired double64 and string streams, one end, no heartbeats, strict source and runner checks, nonblocking tail tests and drain without forced completion. After an incomplete verdict, one diagnostic nonblocking read per inlet may measure residual samples. It cannot repair the verdict.

Every inlet return must have equal sample and timestamp counts within the requested limit. This includes marker reads, zero-time reads and single-sample tails. Preserve available failed-attempt totals even when reception never starts. Any exception before pair setup completes leaves the peer unverified and blocks further transmission and recovery. This includes parsing errors, system errors and failures masked by cleanup. Setup ends only when both consumers pass verification.

## Frozen comparison

Use the [original registered inputs, isolation and comparison rules](../2026-12-15-lsl-frame-parity/plan.md) and the [original pins and inventory](../2026-12-15-lsl-frame-parity/replay.py). Require all 816 ordered keys across 14 days, the independent hypothesis headers, matching dense frame headers, full byte-pinned batch reference and independently reconstructed verified split A. Use the original condition, frozen trust configuration, decoder source and assets. Disable all original caches and create fresh decoders for the three routes. Require each historical reference match before transmission. Keep all 816 attempts including failures.

Use the same local Windows process isolation, pinned liblsl and ports, read-only effective firewall checks when online, IPv4 loopback discovery and verified local consumers. Recheck before each group of eight, around pair setup, after each comparison and on exit. No host configuration changes.

Pass only with 816 references, 816 complete comparisons and 816 exact matches in each of LSL versus local, LSL versus batch and local versus batch. Require zero faults, all payload rows and markers accounted for, zero heartbeats, two empty tails per pair and every poll executed. The caller records original counts and faults, aggregate transport and timing counters, and overlapping failure categories. Timing fields sum observed milliseconds. Fields prefixed with `failed_` sum only observations from failed comparisons. A skipped tail does not count as an empty check. No item records, identities, text, raw signals, hypotheses or exception details in reports. A failed or incomplete comparison cannot establish parity or identify the cause of the previous failure.

## Recovery and publication

Run [comparison.py](comparison.py) once with private output ID `2026-12-22-lsl-receiver-coalesced`. Never share the original output directory. Serial execution uses a process lock and exclusive checkpoint creation. Keep the checkpoint, summary and logs private. The binding includes all new Python sources, this plan, the historical settings, the original frame and configuration binding, production sources, installed pylsl sources and live entry points.

Mark each attempt active before comparison. Save aggregate counts, faults and attribution before the post-attempt isolation check. Keep the final checkpoint pending through network closure and final fingerprint verification. Block recovery on a failed gate, binding mismatch, bad checksum or unfinished active or checking state. An interruption inside a trial or gate does not authorize a repeat. For a planned stop, create an empty `pause` file in the new private output folder. Wait for exit 3 before removing that flag. Resume only from a verified boundary. A complete checkpoint can restore a missing summary without resending any item. Existing summaries cannot be overwritten. Exit 0 denotes a pass, 1 a completed failure and 2 an execution or admission stop.

## Generated checks

Use the CPU environment and `$exp` below. The tests use generated files and in-memory transport. The second command needs an exclusive local loopback slot and the same Windows isolation gates. Neither command runs the full comparison.

```powershell
$scratch=Join-Path $env:TEMP ('lsl-coalescing-'+[guid]::NewGuid().ToString('N'))
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider --basetemp $scratch $exp
.venv\Scripts\python.exe -I -B "$exp/coalesce.py" --native
```

## Commands after independent review and registration

Use a quiet CPU slot, one thread, a fresh Windows process with read access to effective firewall policy and the same private data root. Budget about 45–90 minutes and 3 GiB free memory as in the prior plan. Use fresh log names on resume. Check progress with the log and process ID.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$exp='experiments/2026-12-22-lsl-receiver'
$data=if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $HOME 'bci-data' }
$out=Join-Path $data 'derived/2026-12-22-lsl-receiver-coalesced'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$mode='--run'
$log=Join-Path $out ([guid]::NewGuid().ToString('N'))
$job=Start-Process -FilePath '.venv\Scripts\python.exe' -ArgumentList '-I','-B',"$exp/comparison.py",$mode -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id | Set-Content -LiteralPath "$out/run.pid"
Get-Content -LiteralPath "$log.out" -Tail 2
Get-Process -Id $job.Id
```

For resume use `$mode='--resume'` and repeat from the log assignment. A forced stop can leave an unrecoverable pending checkpoint. Preserve it for review.
