# AMD probe admission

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
handoff. Each proposed job needs its own approval. Use only the job object
in the normal queue, preserving existing ordering and guards. A pending job
ahead of it can still prevent dispatch. The smoke approval does not cover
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
