---
title: In-process delivery and loopback gRPC replay
type: question
tags: [nts, transport, grpc, conformance]
sources: []
updated: 2026-12-23
---

# In-process delivery and loopback gRPC replay

| [FEP template](../../spec/feps/0000-template.md) | Working draft |
| --- | --- |
| FEP | Unassigned |
| Title | In-process delivery and loopback gRPC replay |
| Author(s) | To be confirmed before submission |
| Status | Draft for owner review only. No submission or decision. |
| Type | Spec change |
| Affects | Future NTS transport and conformance sections. Target open. |
| Created | 2026-12-23 |
| Discussion | None opened |

## Summary

Propose two optional Development bindings for ordered NTS input events. Each defines when a consumer can release `end`. [RC5 §8.4](../../spec/nts-1.0-rc5.md#84-bindings-not-in-10) excludes both. The [roadmap's Stable target](roadmap-standard.md#decision-transports) remains open.

## Motivation

A decoder thread can feed a trust layer directly. A collector can replay a recorded decoder stream across local processes. A gRPC error can arrive after the last event. Acting on `end` too soon could finalize a cut utterance.

## Proposal

RFC 2119 terms apply only to this proposal. Producers MUST supply valid NTS inputs in source order starting with a header. Success requires one terminal `end`. On loss, a trust consumer MUST discard the unfinished segment without a final decision. Earlier decisions stand. See [GEN-8](../../spec/nts-1.0-rc5.md#44-end-and-stream-boundaries), [queue loss test](../../tests/test_inprocess.py#L172) and [collector handling](../../src/fidetype/collector/processors.py#L438).

### In-process queue

- **Sender.** One [writer](../../src/fidetype/inprocess.py) MUST enqueue detached JSON objects, blocking at capacity. Before admission it MUST check the header, string keys at every depth, frame order and mass, unique hypothesis and intent IDs per kind, and configured limits. It rejects `trust_decision`, `ws_status` and `fidetype.text_correction`. Normal writer-context exit supplies a missing end. Further sends fail.
- **Receiver.** One reader MUST receive independent objects in order. A new header resets the frame clock and ID scope. Invalid input, cancellation, producer failure or early reader exit MUST clear pending events and wake waiters. Python reports invalid input as `ValueError` and loss as `StreamLost`. [Queue cases](../../tests/test_inprocess.py)

### Loopback gRPC replay

- **Sender.** The [server](../../sdk/grpc/replay.py) MUST bind only to `127.0.0.1`. Each [`fidetype.experimental.replay.v0.Replay/Subscribe`](../../sdk/grpc/replay.proto) with `google.protobuf.Empty` MUST restart at the beginning and stream one `neuraltextstream.v1.Event` per response. No resume cursor. A [malformed event file](../../sdk/grpc/test_replay.py#L79) fails the call with `FAILED_PRECONDITION`.
- **Receiver.** The [collector](../../src/fidetype/collector/grpc_receiver.py) MUST accept only `127.0.0.1:<port>` with decimal port 1–65535 and no leading zeros. It MAY forward earlier events immediately. It MUST hold `end` until successful RPC exhaustion, then release it once and report `closed`. Missing end, any later message, an RPC error or a mapping failure MUST yield `lost` without releasing end. Status is local. The SDK `inspect` command only prints event kinds as they arrive.
- **Mapping.** Preserve explicit zeros and map binary log probability `-inf` to JSON `null`. The receiver MUST reject a missing body, unmapped enums, extensions shadowing mapped keys and unknown envelopes impersonating typed events or local status. The server can relay typed events without those checks. [Endpoint and mapping cases](../../tests/test_collector_grpc.py#L45)

## Examples

These generated JSON Lines show the input and expected output after removing local status.

```jsonl
{"type":"header","spec_version":"1.0","vocab":["_","a"],"vocab_type":"char","blank_id":0,"latency":0,"source":"generated","meta":{"data.derived":true}}
{"type":"frame","t":0,"log_probs":[null,0]}
{"type":"end"}
```

The queue can synthesize the last row on clean writer exit. The replay server sends three envelopes. The second carries `[-inf, 0]` in binary.

## Compatibility

No new NTS fields or changes to existing files, readers or producers. JSON Lines readers still ignore lines after `end` (GEN-7). The RPC rule applies only to subscriptions. [Protobuf and JSON Schema](../../spec/proto/README.md#schema-authority-for-10) remain informative through 1.0 Stable.

## Reference implementation

Use the Python paths above at `f81a7772`. Keep `fidetype.streams.spec` unchanged. Add transport checks alongside Core validation. Proposed conformance cases follow.

| Generated case | Expected observation and existing evidence |
| --- | --- |
| Mutate the sent header, then close normally. Repeat with an explicit end. | Original vocabulary and exactly one end. [Queue tests](../../tests/test_inprocess.py#L28) |
| Fill a one-slot queue, block the writer and exit the reader. | Writer wakes with `StreamLost`. [Cancellation](../../tests/test_inprocess.py#L155) |
| Repeat a hypothesis ID. In a fresh run insert a header between uses. | Duplicate fails within scope and succeeds after reset. [Limits and scope](../../tests/test_inprocess.py#L129) |
| Change the example frame to `[0,0]`. | Queue rejects and discards pending input. Typed replay can close normally. Core fails `NTS-NORM` on delivered rows. [Mass comparison](../../tests/test_transport_binding_conformance.py#L152) |
| Subscribe twice to the same source. Compare absent and zero blank IDs. | Both calls start at the header. Protobuf presence distinguishes absence from zero. [Sender tests](../../sdk/grpc/test_replay.py#L51) |
| Send `unknown.type="signal_quality"`, omit end, duplicate end or fail after end in separate calls. | Keep only the delivered prefix and report loss. [Extension test](../../tests/test_transport_binding_conformance.py#L190) and [collector faults](../../tests/test_collector_grpc.py#L132) |
| Finish one segment, then interrupt the next before or after the terminal event. | The [collector trust tests](../../tests/test_grpc_trust_delivery.py) preserve the earlier decision. Only a clean close finalizes the last segment. A missing or duplicate end also aborts it. |

**Gaps.** Package portable vectors with separate sender, receiver and Core verdicts. Exercise loss through independent consumers. Encoding can exceed the [queue admission cap](../../docs/inprocess.md). The sender's 4 MiB file check applies only to serialized event files.

## Alternatives

[JSON Lines](../../docs/transport-bindings.md) supports durable replay. WebSocket serves browsers. Neither specifies cancellation between threads or how the collector handles a late RPC failure.

## Privacy and leakage

Apply [RC5 §10](../../spec/nts-1.0-rc5.md#10-security-and-privacy). Exclude raw signals, personal identifiers, truth and target-derived fields, including in metadata. Keep corrections in a private sink. The [loopback service](../../sdk/grpc/README.md) has no authentication or encryption. Other local processes can subscribe. Use generated or explicitly shareable input only.

## Open questions

- Which release, if any, should include each binding? Should replay retain its experimental namespace?
- Which size limits, supported event subsets and independent implementations should be required before promotion?

[Governance §§3–5](../../GOVERNANCE.md#3-decision-process) and [CONTRIBUTING §8](../../CONTRIBUTING.md#8-spec-changes-feps) call for a proposal-only PR and seven days for consensus. Unresolved objections can lead to a seven-day vote. Stable changes require an explicit vote. After acceptance, a separate PR would update the spec, implementation, tests and changelog. [RC5 §11.6](../../spec/nts-1.0-rc5.md#116-change-process-and-fep-lifecycle) requires reference code and vectors for implementation.
