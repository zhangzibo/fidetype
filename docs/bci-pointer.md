# Receive relative BCI pointer reports in a local application

Use `BciPointerExporter` when a consenting application owns a relative screen cursor and an authenticated Collector decision channel. Its synchronous callback receives one Apple report 3 byte string and a private copy of the final NTS decision that produced it. It accepts a one-axis screen sweep or a two-axis screen pointer with calibrated velocity decisions. The application supplies the conversion from pixels to its own relative counts.

```python
from fidetype.collector.bci_pointer import BciPointerExporter

pointer = BciPointerExporter(
    "cursor", log=local_log, stream=trusted_source, session=fresh_session,
    config_id=approved_config_id, declaration=approved_control_declaration,
    counts_per_px=cursor_counts_per_pixel, max_age_s=maximum_decision_age,
    clock=now_on_decision_clock, sink=receive_in_memory,
)
try:
    # In the independent host enable handler, after opt-in:
    pointer.enable(authorized_engagement)
    for batch in trusted_decision_batches:
        pointer.deliver(batch)
finally:
    pointer.stop()
```

The host authenticates the source, obtains the session and configuration from its own trust layer, and binds the destination before enabling. A copied identifier or input digest cannot authenticate a sender. Supply a validated velocity declaration with `frame="screen"`, `units="px/s"`, `uncertainty="std"`, a positive update rate and axes x or x/y. Set the scale for the host's relative target. Workspace, spatial, absolute and normalized coordinates require different mappings.

Deliver complete ordered decision batches on the creating thread. Call `disable()` immediately on switch release. To resume, use a fresh independently authorized engagement counter matching the trust layer. A STOP latches even on a repeated tick. On opt-out, loss of destination or disconnect, call `stop()` and discard the binding. A subsequent opt-in uses a fresh session. A raw decoder event cannot enable the bridge. If the product requires licence filtering, call `refuse_research_only()` before enabling.

The clock callback must return current seconds in the same monotonic time base and epoch as the decision's `t`. The bridge checks age at dispatch, the local age limit and the decision TTL. On each eligible tick it converts velocity to a single displacement using the smaller of one declared update period and the remaining permitted lifetime. It multiplies by counts per pixel, truncates toward zero and clamps each present axis to −127 through 127. Sub-count deltas carry no residual to later ticks. At 8 Hz and one count per pixel, a fresh (24, −16) px/s decision gives the bytes `03 03 fe 80`. The final byte marks z absent. Zero on a present axis means zero displacement. [Apple report 3 and relative descriptor](https://developer.apple.com/documentation/accessibility/brain-computer-interface-hid-reference-for-connecting-to-apple-platforms?changes=_3__2)

Each emitted delta reserves its conversion interval on the dispatch clock, including across engagement changes. The bridge skips early ticks. At the interval boundary it allows up to one floating-point clock step, capped at 1/1024 of the conversion interval. A tick accepted within this allowance starts its reservation at the previous deadline, so repeated early ticks cannot advance the schedule. The TTL cutoff remains strict. A shorter remaining TTL shortens the reservation.

If rounded producer velocity slightly exceeds the speed limit within the NTS tolerance, the bridge scales it back to the limit before converting to counts. At full authority the raw decoder speed also bounds the displacement. A larger excess suppresses the tick.

The sink applies each delta once and immediately. HOLD, STOP, expiry and idle time add zero displacement. The bridge has no timer, pending velocity or repeat delivery. The sink must also avoid queuing, replaying or holding a velocity. If a callback delivers another bound control decision during dispatch, the bridge closes immediately. A nested STOP before the sink prevents the pending report. A STOP inside the sink prevents subsequent reports. A callback failure also permanently closes the binding because the sink may already have applied the delta. Handle the accompanying decision privately. Calibration, no-signal checks and independent enable authorization remain with the trusted producer and host. [NTS control decision and safety rules](../spec/nts-1.0-rc5.md#745-control-trust_decision)

Verification uses generated NTS control events and an in-memory callback. Native descriptor registration, platform delivery, host acceleration and physical device interoperability remain unverified.
