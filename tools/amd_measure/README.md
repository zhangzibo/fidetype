# AMD probe admission

## Interrupted measurement and memory guard

The December 30 graph run at `d1dc824b` produced no phase result or exit
receipt. Host memory fell to 0.01 GiB available at the last recorded
sample. The system restarted after a Windows power watchdog failure.
Neither the failing operation nor a causal link is known. The precision
probe stayed off. Keep both entries disabled and preserve the failed
attempt. A source change does not authorize another run.

The AMD controller now checks available physical RAM during every child
poll (normally about 100 ms apart). It requires at least 8 GiB or 25% of
physical RAM, whichever is larger. Higher configured start or watch floors
still apply. One low or unreadable sample latches the stop for that run.
The worker leaves its Windows Job context, which drains the child tree.
The stock queue watchdog remains in place.

Before requesting device access, each phase interpreter joins a nested
[Windows job](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs).
It verifies membership and reads back the 4 GB decimal limit rounded down
to a page. A failed check stops the phase. The limit covers
[committed memory charged to that job](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information),
including its descendants. It cannot bound total physical RAM use, GPU
memory or all driver allocations. A CPU child verified allocation refusal
with a reduced limit. Hardware behavior remains unverified.

The [recovery proposal](recovery.md) describes a smaller diagnostic using
generated inputs. It grants no permission to run. Keep the old proposals
disabled. They refer to an earlier worker.

## Generated recovery diagnostic

Only the [small check](recovery.md) has separate approval for one attempt.
The graph and precision jobs stay disabled. Use the isolated CPU Python
with the CPU masks to run `tools/amd_measure/job.py draft tiny` for a fresh
comparison with the private proposal. This reads no training inputs.
Use the dedicated `tiny.json` next to the private benchmark queue.
It copies that queue exactly, inserting one disabled diagnostic entry
immediately before the failed graph job.

Before admission, check host stability, the idle queue, the absence of
a prior attempt and at least 16 GiB available RAM. Require all guards
and match the entire proposal against the reviewed source. Enable only
this entry for dispatch. Use `job.py dispatch tiny` with its manifest
digest through the CPU interpreter. The controller checks the stock
queue and process identities and runs the generated model under the
Windows limit. Disable the entry after dispatch finishes. Preserve all
receipts. Never reset or retry. Have an independent reviewer check the
private stage markers, manifest, result, DONE and queue exit. Even a
successful diagnostic leaves both original measurements open.

## Preparing proposals

See the [measurement plan](plan.md) and the [queue handbook](../gpu_queue/README.md).
From the repository root, these commands only read training inputs and print
unapproved job proposals. Each pass hashes the same subset in order, one
array chunk at a time. They do not load Torch or write the queue.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
.venv\Scripts\python.exe -I -B tools/amd_measure/job.py draft graph
.venv\Scripts\python.exe -I -B tools/amd_measure/job.py draft bf16
```

Keep both outputs local. Compare the train fields exactly. A different digest
or count means stop and check the inputs. When reviewing an older proposal,
rebuild it from the reviewed checkout and compare the entire job object.

Wait for both CPU comparisons, the one-shot AMD check and independent
verification of its result. Keep the existing queue unchanged during that
handoff. Each proposed job needs its own approval. Use the exact
job objects in the shared runner's private configuration at
`<bci-data>/derived/amd-measure/queue.json`, leaving the published queue
unchanged. Copy every default field, inserting graph then bf16 immediately
before the deferred stable-head job. Keep that job disabled. Enable only
one approved probe per dispatch. Recheck the earlier receipt, reservations
and free memory before enabling bf16. Use the controller's `dispatch` mode with the kind and reviewed pin.
It calls the normal runner with the private queue file and shared state,
holds the Windows launcher open and binds the receipt to the running
supervisor and the queue the runner actually read. An earlier pending job can
still prevent dispatch. The smoke approval does not cover
these measurements.

Only the foreground Windows queue supervisor may start a measurement.
The controller checks the job, state, process identities, previous smoke
exit and resource limits. It takes a CPU reservation, verifies the pin and
starts the isolated worker. The two precision phases run serially in fresh
interpreters. The queue's hard deadline covers both. Use the proposal's
pause_file to stop. Keep the partial output for review. Never reuse an
output folder or restart a failed attempt automatically.

Inspect the private output_dir and the queue exit together. Require exit
zero, DONE, the matching manifest and complete phase receipts for a
successful measurement. A failed verdict or unsupported capture can still
produce diagnostic evidence. Record only reviewed aggregates in the roadmap.
