---
title: Inter-device clock mapping in NTS 1.1
type: overview
tags: [nts, timing, audit]
sources: []
updated: 2026-12-25
---

# Inter-device clock mapping in NTS 1.1

> **Our take:** This internal candidate addresses the [P1-01 timing gap](../progress/rc5-scope.md#original-requirements-and-follow-ups) deferred in [Appendix A.1, item 8](../../spec/nts-1.0-rc5.md#L1394). It has no adoption status. RC5 stays unchanged.

## Audit boundary

Keep an optional JSON sidecar beside the capture. Use it only for offline comparisons. Never insert it into events or rewrite headers, times, ordering or decisions. Preserve [TIM-1 through TIM-5](../../spec/nts-1.0-rc5.md#L444-L473), including the four ordered latency fields, algorithmic lookahead and native end-to-end latency.

[WebSocket](../../spec/nts-1.0-rc5.md#L1071-L1074) retains producer time. Exclude transport stamps `ws_t_sent`, `ws_t_recv` and `lsl_t`. Never subtract stamps across clocks.

Keep [LSL correction and ordering](../../spec/nts-1.0-rc5.md#L907-L919) intact. Receiver mode corrects frame times and marker JSON times with `event_clock=lsl`. Sender mode uses raw stamps. Marker JSON with `source` or absent `event_clock` retains its original times. Verify the actual field clock from provenance. Never apply a sender-to-receiver map to receiver-corrected times. Never chain maps.

## Epoch contract

The sidecar contains a nonempty `epochs` array. Each entry maps one uninterrupted source clock interval to one target clock epoch. This synthetic example uses seconds. Only `rate` is dimensionless.

```json
{
  "epochs": [{
    "source": {"stream_id":"s1","domain":"monotonic","clock_id":"c1","epoch_id":"e1"},
    "target": {"stream_id":"s2","domain":"monotonic","clock_id":"c2","epoch_id":"e2"},
    "start":10, "end":30, "target_at_start":50,
    "rate":1.00002, "error":0.002, "calibration_id":"k1"
  }]
}
```

Require all fields. Match each endpoint to [`stream.id`](../../spec/nts-1.0-rc5.md#L250), its effective §5.3 domain and independently recorded clock instance and epoch. Use nonempty opaque IDs. Exclude host names and personal identifiers. Equal domain names alone prove nothing. Identify epochs independently of timestamp values, which can repeat after a reset.

Require finite JSON numbers, `start < end`, positive rate and nonnegative error. Require independently retained calibration evidence under `calibration_id`. Paired observations must bracket the interval. Check the fit against independent pairs. Include their measurement uncertainty in each residual bound. `error` bounds absolute mapping error across the interval, including synchronization uncertainty and residual drift. Reject unsupported bounds.

## Comparison and checks

Map once with `y = target_at_start + rate × (x − start)`. Require the entire source uncertainty interval `[x−u,x+u]` inside exactly one matching `[start,end)`. Keep the mapped interval within the verified target epoch. For target reading `z ± v`, report `z − y` with bound `error + rate × u + v`. Require finite results and finite nonnegative uncertainties. If the difference interval includes zero, order is unknown. Unknown uncertainty makes comparison unavailable.

- **Pass.** At `20 ± 0.001`, the example gives `50 + 1.00002 × 10 = 60.0002`. Against `60.006 ± 0.001`, the difference is `0.0058 ± 0.00400002` seconds.
- **Fail.** Reject overlapping source intervals for the same directed epoch pair, mismatched IDs or a check residual above the bound. At 30, this map expires. Never extrapolate or bridge gaps. A missing or invalid sidecar leaves comparison unavailable without invalidating the stream.
- **Restart.** On a step, reset, sync loss or drift outside the bound, end coverage at the last verified point. Leave the uncertain span unmapped. Assign new IDs to affected epochs and recalibrate before reuse.

The [M6-13 soak](../../experiments/2026-11-13-m6-13-soak/results.md#L107-L112) observed a Windows wall-clock step of −1,361 ms. A fixed offset left bridge stamps late. [M6-10](../questions/roadmap-now.md#L155) and [paced two-host validation](../questions/roadmap-standard.md#L1397-L1402) remain open.
