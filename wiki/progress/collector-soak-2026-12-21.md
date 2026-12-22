---
title: Collector endurance test on Windows
type: overview
tags: [collector, progress, validation]
sources: [experiments/2026-12-07-collector-soak/plan.md]
updated: 2026-12-21
---

# Collector endurance test on Windows

**Pass.** One collector ran for 86,400.344 seconds, from Dec 20 to Dec 21 at about 16:02 PST. The run used one CPU core and revision `6a4863bb2f019d4abe9e8549a8f620c8d9200d9f`. It completed the [registered workload](../../experiments/2026-12-07-collector-soak/plan.md) in one epoch. No samples from the interrupted Dec 8 attempt enter this result.

Every ten seconds, the harness sent a generated window over WebSocket and another over Lab Streaming Layer (LSL). The guard processed both. The harness compared each WebSocket output with its file record after removing the transport sequence. It checked the final decision, committed letter, sequence, session and utterance ID. It also checked the producer and exporter counts at shutdown.

| Check | Required | Observed |
|---|---|---|
| Uninterrupted pairs | 8,640 | 8,640 |
| Matching decisions | 17,280 per output | 17,280 per output |
| Missing, repeated or misnumbered finals | 0 | 0 |
| WebSocket producer and client resumes | 95 each | 95 each |
| LSL outlet replacements | 47 cycles | 47 cycles |
| Added latency p95 | Under 50 ms | 14.613 ms |
| Memory samples | 1,440 | 1,440 |
| Lifetime peak working set | At most 768 MiB | 60.48828125 MiB |
| Maximum growth after ten minutes | At most 128 MiB | 4 MiB |

The collector measured all 17,280 decisions from receiver arrival or inlet pull through the last exporter return. The median was 1.085 ms. WebSocket p95 was 16.772 ms and LSL p95 was 1.156 ms. The maximum was 649.842 ms. The limit applies to p95. This measure excludes acquisition and display delay. Disconnects occurred between utterances. The result applies to this synthetic workload on one host.

## Check, stop and resume

Use PowerShell at the repo root. Keep the run directory private. The saved checkpoint is terminal. Use only the read commands on this result.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$run = Join-Path $env:LOCALAPPDATA 'Fidetype\CollectorSoak\20261220-1602-6a4863bb\run'
$soak = 'experiments/2026-12-07-collector-soak/soak.py'
.venv\Scripts\python.exe -I -B $soak status $run
Get-Content -Raw (Join-Path $run 'epoch-1\summary.json') | ConvertFrom-Json
```

For a different, active run, set `$run` to its own private directory. To stop at a pair boundary, run `.venv\Scripts\python.exe -I -B $soak pause $run`. For a paused run, use the original revision and run `.venv\Scripts\python.exe -I -B $soak resume $run` for diagnostics only. Resume starts another epoch. Only a new attempt in a fresh directory can qualify after a pause.

## Verification

Independent review checked all saved decision identities and memory samples. WebSocket equality and timing percentiles rely on the live [harness checks](../../experiments/2026-12-07-collector-soak/soak.py) and saved aggregates. The private files remain outside Git.
