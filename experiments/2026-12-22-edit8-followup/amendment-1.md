# Amendment 1 — scheduling individual CPU families

2026-12-23, before measurement. Applies to the [registered plan](plan.md) at `f81a525d`.
Use only after independent review, parent commit and approval. The CPU slot must be available.

## Evidence

The November 17 M4-13 CPU queue recorded these full, individual edit-12 runs in
`<bci-data>/derived/trust-reruns-m4-13/`. Both stages exited 0 in `queue.log`.

| Command suffix | Archived stage log | Peak private memory | Margin below 2 GiB |
| --- | --- | ---: | ---: |
| `run precision` | `logs/p5-02.log` | 868 MiB | 1,180 MiB |
| `run updates` | `logs/p15-03.log` | 1,364 MiB | 684 MiB |

The [queue](../2026-11-17-trust-reruns-m4-13/run_queue.py) captured each process separately.
The [peak reporter](../2026-11-17-trust-reruns-m4-13/common.py) divided Windows
`PeakPagefileUsage` by 2²⁰ and truncated to whole units labelled MB.
The margins use those reported integers. The estimates do not bound the new validation
projection, edit-8 caches or library overhead. Each individual command runs one family
with no LLM load. At the minimum admission floor, subtracting the full private limit
leaves 4.5 GiB before changes in other processes. The live free-memory stop still applies.

## Scheduling change

Use the [same launch and resume commands](plan.md#operation) with one explicit family.
Select the limits once per invocation, including on resume.

| Requested run | Minimum available RAM at start | Stop at private memory | Watchdog interval |
| --- | --- | --- | --- |
| `precision` alone or `updates` alone | greater of 6.5 GiB and 20% of total | 2 GiB | 3 s |
| `all`, `m4-12` or `m4-13` | greater of 8 GiB and 25% of total | 6 GiB | 15 s |

The private limit is a sampled stop threshold. A brief overshoot is possible.
The full batch retains its original limits even during the non-LLM stages.
Keep the one-process lock, CPU masks, background priority, free-memory stop below
the greater of 4 GiB and 12.5%, 2 GiB disk floor, 36-hour limit, 60-second stale
status threshold, stop requests and checkpoint checks. No automatic retries.
Inputs, ordering, calibration, reference gates, edit settings and effect criteria stay unchanged.
