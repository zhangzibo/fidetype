# Proposed recovery check for the interrupted graph measurement

Draft for review. No authorization, queue change or new attempt. The December
30 attempt is spent. Keep its evidence and the original [measurement
criteria](plan.md) intact. Neither the cause of the restart nor the operation
in progress is known.

## Question and scope

Can the pinned Windows ROCm build capture and replay one small GRU layer
with a changed input under the existing resource guards? A pass would justify
reviewing the next step. It cannot establish speed, training parity, the cause
of the restart or readiness for the precision comparison.

## Before dispatch

- Review the Windows crash evidence for unresolved driver or power issues
  before considering hardware work. Defer if the host is unstable.
- Require a new independently reviewed implementation, source manifest and
  explicit owner approval for this diagnostic alone. Use a distinct private
  output directory and a dedicated, initially disabled queue entry. Do not
  change the status, receipts or attempt counts of either benchmark.
- Require all stock queue checks and the strictest applicable RAM floor.
  Require at least 16 GiB free at admission, including room for the 4 GB
  host reservation. No other training or timing work. Keep the controller
  RAM stop and Windows job limit. Verify both before device access.
- One attempt, five minutes total including setup and cleanup, at most four
  CPU threads. Retain external supervision and process-tree termination.
  No live input, recording, dataset load, saved weights or network access.

## Diagnostic only

Use the pinned Windows build and device in the graph probe, with MIOpen
disabled. Use one generated float32 GRU with input and hidden size 32,
batch size two and eight time steps, fixed seed zero. Compare eager and
captured output and gradients using identical starting parameters on two
inputs (a seeded normal tensor and its negative). Use zero initial state,
mean squared output as loss and no optimizer. Clear gradients before each
pass. Use the graph probe's three warm-ups. Require two verified replays of
the same captured graph, one for each input. In both eager and replay paths
the relative distance between the two outputs must exceed the original
output tolerance using the graph probe's norm. Require finite outputs and gradients
for every trainable parameter, and matching values within the original
probe's relative output and gradient tolerances. Pin the tolerance source.
Synchronize before marking each device stage complete. Do not time or
scale up.

Before each step, durably record only the stage name in the private
directory. Use setup, import, device, eager, capture, replay and comparison.
Also record completion of each stage. Keep any error category and resource
aggregates private until reviewed. Never record arrays or raw exceptions.
An interrupted stage narrows the investigation but cannot prove causality.

## Decisions

Any missing check, resource stop, timeout, mismatched result, exception,
restart or incomplete receipt ends the diagnostic. Preserve evidence and
stop. Never automatically retry or escalate. A pass requires all comparison
checks, process and queue exit zero, a DONE marker, a matching manifest and
complete stage and result receipts. Require independent review of the
receipts and queue exit before accepting a pass. Leave both original items open and
both benchmarks disabled. Larger work needs its own plan and approval.
