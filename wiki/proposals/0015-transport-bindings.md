---
title: FEP-0015 In-process delivery and loopback gRPC replay
type: overview
tags: [nts, transport, grpc, conformance]
sources: []
updated: 2027-01-02
---

# FEP-0015 In-process delivery and loopback gRPC replay

| | |
|---|---|
| **FEP** | 0015 (provisional, check the next free number before filing) |
| **Title** | In-process delivery and loopback gRPC replay |
| **Author(s)** | To be confirmed by the owner |
| **Status** | Draft for internal review only. No filing, review period or adoption. |
| **Type** | Spec change |
| **Affects** | Future NTS §§4.1, 8, 9, 10, 11.5 and Appendix C. Release undecided. |
| **Created** | 2027-01-02 |
| **Discussion** | None opened. [Prior working note](../questions/transport-binding-proposal.md) |

## Summary

Add two optional Development bindings for ordered decoder inputs. A bounded queue completes when the reader takes `end`. A finite gRPC subscription completes only when the RPC succeeds after `end`. Reviewers can accept either binding separately. [RC5 §8.4](../../spec/nts-1.0-rc5.md#84-bindings-not-in-10) still excludes both. The [P1-05 Stable target](../questions/roadmap-standard.md#decision-transports) remains open.

## Motivation

A decoder thread can stall while the trust layer stops reading. It needs a way to wake up without losing a boundary silently. A collector replaying two utterances can receive the last frame and even `end` before the server reports an error. The first completed utterance must survive. The interrupted one must never produce a final decision.

## Proposal

Insert the following rules in a future §8 and add the roles to §9.1. Keep Arrow/Parquet, shared memory and BLE outside this change. Add the binding versions to §11.5 and the mapping below to Appendix C. Uppercase requirements apply only inside this draft. Rule IDs and names are provisional.

### Common rules

- **[TB-1] Source.** A producer MUST supply valid NTS input events in order, starting with a header. A later header before `end` starts a new stream with its own vocabulary, clock and IDs. A complete delivery MUST have one terminal `end`. The producer MUST exclude `trust_decision`, `fidetype.text_correction` and local `ws_status` items. These obligations also apply when replaying a file.
- **[TB-2] Delivery.** A receiver MUST deliver each accepted event once in order on a successful delivery. It MUST preserve source times and distinguish zero from null. On loss it MUST signal the cut and MUST NOT supply a substitute `end`. A trust consumer MUST discard the unfinished utterance without a final decision and retain earlier completed decisions ([GEN-8](../../spec/nts-1.0-rc5.md#44-end-and-stream-boundaries)). A new subscription is a new delivery with no deduplication across calls.
- **[TB-3] Validation.** Assess source validity, binding sender, binding receiver and trust handling separately. Check the reconstructed NTS rows without local status against Core and each claimed profile. A receiver MUST NOT infer source validity from clean closure. A relay can faithfully deliver an invalid source. Record a cut as incomplete even if the delivered prefix passes Core.

### In-process queue, proposed `nts-inprocess/0.1`

- **[IP-1] Writer.** Use one writer and one reader. Limits for pending events, encoded bytes per event and distinct IDs per header MUST be positive integers. The writer MUST wait for space without dropping or overwriting events. It MUST admit a detached UTF-8 JSON object with a string `type`, string keys at every depth and no nonfinite JSON numbers. Reject an encoding larger than the configured byte limit. The reader MUST wait for data or termination and return independent objects in FIFO order.
- **[IP-2] Admission.** Before enqueueing, the writer MUST check header presence and validity, the exclusions in TB-1, event field types and applicable declaration, timing and profile checks. Check dense or sparse frame width, indices and probability mass as applicable. Frame times MUST increase strictly within one header scope. Hypothesis scores MUST fit finite floating-point values. Duplicate `(kind, id)` pairs for `hypothesis` and `intent` MUST fail. Both kinds share one count limit. A new valid header resets the clock, prior control state and ID set.
- **[IP-3] Closure.** On successful writer-context exit the writer MUST send `end` if absent. An explicit `end` seals the writer. Reject subsequent sends. The reader MUST drain through that event, then report exhaustion. Once the reader takes `end`, cancellation has no effect.
- **[IP-4] Cut.** Before completion, failed admission, explicit cancellation, producer failure in the writer context or early reader exit MUST discard queued events, including any pending `end`, and wake blocked peers. Report invalid admission to the sender and loss to waiting peers. No further delivery is allowed.

### Loopback replay, proposed `nts-grpc-replay/0.1`

- **[GR-1] Service.** The server MUST listen only on IPv4 loopback. The receiver MUST accept only `127.0.0.1:<port>` with ASCII decimal digits, no leading zeros and range 1–65535. Port zero MAY request local allocation at bind time only. The receiver MUST connect directly without a proxy, retries or automatic resubscription.
- **[GR-2] Sender.** Each call to `/fidetype.experimental.replay.v0.Replay/Subscribe` with `google.protobuf.Empty` MUST start a fresh traversal of the source from the beginning. Send one `neuraltextstream.v1.Event` per response in order. No resume cursor. For serialized event files, unreadable input, a decode failure or a missing supported body MUST fail the call with `FAILED_PRECONDITION`. A server MUST NOT turn a source error into successful exhaustion.
- **[GR-3] Mapping.** For this binding only, supplement GEN-2 with a binary envelope. Apply the JSON event rules to the reconstructed object. The receiver MUST select the body case as `type`, retain field names and list order, flatten inline groups and map enums to their defined JSON strings. Preserve present zeros. Omit absent optional fields. Emit required implicit defaults and use null for an absent required nullable field such as `blank_id`. Reject missing required nonnullable fields with explicit presence. Map negative infinity in marked log probabilities and NaN in marked nullable control values to null. Reject other nonfinite typed numbers, typed integers outside GEN-10 and unmapped enums.
- **[GR-4] Extensions.** A receiver MUST reject an empty envelope. Merge `ext` into its containing object only if it does not supply a mapped key, even an absent one. Reserve inline members and the event discriminator. Inline wrapper names alone do not reserve JSON keys. For `unknown`, use its nonempty `type` and object body. Reject a name equal to any envelope case or `ws_status`, or a body with its own `type`. A valid unknown event can pass through for consumers to ignore under GEN-4.
- **[GR-5] Receiver.** The receiver MAY forward mapped rows before `end`. It MUST hold the first `end`. Only successful RPC exhaustion with that event held releases it once, followed by local `closed`. A poll timeout leaves the call pending. Missing end, any response after end, mapping failure, RPC failure or cancellation before completion MUST discard the held end and report local `lost` once. Neither status is an NTS event. A subsequent poll after termination returns no rows.

## Examples

Before transport, a generated JSON Lines source has an explicit boundary between two utterances.

```jsonl
{"type":"header","spec_version":"1.0","vocab":["_","a","b"],"vocab_type":"char","blank_id":0,"frame_period":0.125,"source":"generated","meta":{"data.derived":true}}
{"type":"frame","t":0,"log_probs":[null,0,null]}
{"type":"segment_end","t":0,"unit":"trial"}
{"type":"frame","t":0.125,"log_probs":[null,null,0]}
{"type":"end"}
```

After clean delivery both readers yield these same five objects. The queue writer can omit the last object inside its context. The replay sender encodes the second frame as `[-inf, -inf, 0]`. If the RPC fails after sending the fifth object, the collector exposes only these four NTS rows.

```jsonl
{"type":"header","spec_version":"1.0","vocab":["_","a","b"],"vocab_type":"char","blank_id":0,"frame_period":0.125,"source":"generated","meta":{"data.derived":true}}
{"type":"frame","t":0,"log_probs":[null,0,null]}
{"type":"segment_end","t":0,"unit":"trial"}
{"type":"frame","t":0.125,"log_probs":[null,null,0]}
```

The separate local status is `lost`. With the [generated collector configuration](../../tests/test_grpc_trust_delivery.py), the only final is the first COMMIT of `a`. A clean replay also produces a final COMMIT of `b`. These actions depend on the test policy.

## Compatibility

Existing producers and consumers need no new keys, event types or version negotiation. Keep `spec_version` independent of both 0.x binding versions. A minor binding revision can break compatibility under [§11.5](../../spec/nts-1.0-rc5.md#115-binding-versions). GEN-7 still ignores lines after file end. GR-5 checks RPC completion before releasing that event to an NTS consumer. GEN-8 still permits an incomplete stream.

Keep [written NTS rules authoritative](../../spec/proto/README.md#schema-authority-for-10) through 1.0 Stable. The Protobuf files and generated JSON Schema remain informative. Resolve conflicts in favor of the written rules. The proposed replay subset cannot represent every JSON extension or future enum. Limit review to representable inputs. Preserve existing [file, LSL and WebSocket rules](../../spec/nts-1.0-rc5.md#8-transport-bindings), including JSON WebSocket framing. This draft adds no remote service, continuous export, public endpoint or Stable claim.

## Reference implementation

Source baseline `1bceb288`. Keep [fidetype.streams.spec](../../src/fidetype/streams/spec.py) unchanged. Add separate transport checks beside [Core checks](../../src/fidetype/conformance/checks.py). Report binding version, role, spec draft, profiles, case ID, delivered prefix, termination, Core failures and trust output where applicable. A skipped path provides no evidence.

| Role | Reference behavior and limits |
|---|---|
| IP writer and reader | [InProcessStream](../../src/fidetype/inprocess.py) defaults to 64 pending events, 1,048,576 encoded bytes each and 65,536 ID pairs. These are implementation defaults. Encoding can allocate more. Invalid admission raises `ValueError`. A cut raises `StreamLost` for peers. |
| GR sender | [Service](../../sdk/grpc/replay.proto) and [server](../../sdk/grpc/replay.py). The 4 MiB check applies to each serialized event file. The NPZ adapter emits only header, dense frames and end. The relay checks file decoding and body presence. It leaves input policy to the producer and extension checks to the receiver. |
| GR receiver | [Collector](../../src/fidetype/collector/grpc_receiver.py) maps the [envelope](../../spec/proto/neuraltextstream/v1/event.proto) and reports [local status](../../src/fidetype/collector/receivers.py). The SDK `inspect` command prints cases immediately and cannot verify GR-5. |
| Trust consumer | [Collector trust processor](../../src/fidetype/collector/processors.py#L433) handles cuts. A [queue consumer](../../docs/inprocess.md) must call `abort_utterance` on loss. |

### Conformance mapping

Use the following generated cases as the proposed vector definitions. Test names identify existing evidence. Compare ordered objects including explicit zero values. For isolated malformed envelopes evaluate the binding alone. Do not assign a Core pass to a partial stream.

| Case and rules | Stimulus | Required observable result | Existing check |
|---|---|---|---|
| Q1 · TB-1, TB-2, IP-1, IP-3 | Capacity one, dense and sparse frames, hypotheses, normal exit. Separately mutate the sent header and use explicit end. | Match file rows and decisions. Each run ends once. Mutation leaves the frame width intact. A send after completion fails. | [test_bounded_file_parity and test_detached_and_explicit_end](../../tests/test_inprocess.py#L28) |
| Q2 · IP-1, IP-2, IP-4 | Non-string nested key, forbidden type, repeated time, bad sparse mass or overflowing score. | Reject send, discard pending rows, reader sees loss. The finite score control succeeds. | [test_score_matches_file_profile and test_invalid_input_cuts_without_end](../../tests/test_inprocess.py#L67) |
| Q3 · TB-1, IP-1, IP-2 | Start without header, exceed byte or ID limit, repeat hypothesis ID. Retry the same ID and earlier time after another header. | Reject each invalid sequence. Accept the reset sequence with one final end. | [test_limits_and_order and test_new_header_resets_clock_and_ids_before_end](../../tests/test_inprocess.py#L129) |
| Q4 · TB-2, IP-4 | Exit with a blocked writer. Separately fail the producer after a hypothesis. | Writer wakes with loss. Interrupted reader aborts. No final even on a later flush. | [test_reader_exit_wakes_full_writer and test_producer_loss_wakes_reader_without_finalizing](../../tests/test_inprocess.py#L155) |
| G1 · GR-1 | Try a hostname, wildcard, zero, 65536 and DNS URI. | Reject before opening. A generated server advertises IPv4 loopback. | [test_reject_endpoint_before_open](../../tests/test_collector_grpc.py#L45), [server fixture](../../sdk/grpc/test_replay.py#L42) |
| G2 · GR-2, GR-3 | Make three subscriptions. Corrupt the second event for the middle call only. Compare explicit zero with absent optional values in separate NPZ cases. | Restart at header. Corrupt source fails after the prefix with `FAILED_PRECONDITION`. Preserve binary presence. | [ReplayTest](../../sdk/grpc/test_replay.py#L51), [test_sdk_npz](../../tests/test_collector_grpc.py#L52) |
| G3 · GR-3, GR-4 | Map a custom marker, inline timing, wrapper names, null control slot and maximum safe tick. Inject `type`, `log_probs`, `t_emitted` or `ws_seq` via frame extensions. | Preserve legal fields. Each collision yields only loss. | [test_sdk_serialized_events through test_extensions_cannot_supply_mapped_event_fields](../../tests/test_collector_grpc.py#L65) |
| G4 · GR-3, GR-4, GR-5 | After a frame inject status spoofing, integer 2^53, shadowed key, positive infinity or unknown enum. Separately cancel an idle call. | Only the earlier frame and loss survive each mapping fault. Idle poll returns empty and explicit finish terminates the call. | [test_cut_on_incomplete_or_unrepresentable_replay and test_bounded_poll_and_cancel_idle_call](../../tests/test_collector_grpc.py#L132) |
| G5 · TB-1, TB-2, TB-3, GR-2, GR-5 | Replay the example with clean, missing_end, rpc_before_end, rpc_after_end or extra_end termination. | One subscription. Clean gives 5 items, 1 ended, 0 cut, 2 finals, 0 aborted. Every fault gives 4 items, 0 ended, 1 cut, the same first final and 1 aborted. | [test_grpc_trust_finalizes_only_complete_segments](../../tests/test_grpc_trust_delivery.py#L13) |

### Comparison with existing bindings

Use [test_transport_fields_and_core_validation](../../tests/test_transport_binding_conformance.py#L152) for TB-2 and TB-3. Run `valid` and `unnormalized` for each path. Use the [six-row fixture](../../tests/test_transport_binding_conformance.py#L20) and change only the second frame to `[0,null,0]` for the latter. All five valid paths must reproduce the input and pass Core. For delivered invalid rows the only blocking Core failure is `NTS-NORM`.

| Path | Sender and receiver observations | Unnormalized case |
|---|---|---|
| `jsonl` | Preserve the six objects in file order. | Deliver, fail Core. |
| `inprocess` (IP-2, IP-4) | Admit detached events, drain through end. | Fourth send fails. No prior reads, queue cleared, reader gets loss. No delivered Core verdict. |
| `grpc` (GR-3, GR-5) | Encode null log probabilities as negative infinity. Recover zeros, deliver end and then local `closed`. | Clean delivery, fail Core. |
| `websocket` | Sender adds consecutive `ws_seq` from 1 and finite `ws_t_sent` after the header. Receiver adds finite `ws_t_recv`. Remove these and local status for comparison. | Deliver, fail Core. |
| `lsl` | JSON marker route. Check sender clock, source ID and timestamps. Restore frame `t` from `t_source`. Count one heartbeat and one malformed marker. | Deliver, fail Core. |

Two more [fault cases](../../tests/test_transport_binding_conformance.py#L190) complete the twelve comparisons. Under GR-4 and GR-5, `unknown.type="signal_quality"` leaves only the header, first frame and loss. A WebSocket batch with sequence 1 then 3 yields `bad_batch`, close code 1007 and no batch rows. These comparisons omit numeric LSL channels and legacy NPZ file conformance.

### Remaining evidence

Package portable inputs, fault schedules and expected results separately from the Python tests. Include these additional cases in the shared kit. They have no dedicated portable vectors here.

| Rules | Additional input | Expected result |
|---|---|---|
| IP-1, IP-2 | Set the byte limit equal to the encoded header length, then one byte lower on a fresh queue. | Accept at equality. Reject and cut below it. |
| IP-2 | With valid declarations, use the same ID for a hypothesis and an intent. Set the limit to two, then one in another run. | Accept both at two. Reject the second at one. |
| IP-3, IP-4 | Cancel just before taking the queued end, then just after taking it in another run. | Loss without end in the first run. Normal exhaustion in the second. |
| GR-1 | Try port `01`. For a valid port, count subscriptions during a late error. | Refuse the first endpoint. One direct subscription on the second, no retry. |
| GR-2, GR-4 | Supply an empty envelope as an event file, then directly from a test server. | File sender fails with `FAILED_PRECONDITION`. Direct receiver reports loss. |
| GR-5 | Append a valid frame after end instead of a duplicate end. | Same prefix, loss and trust result as G5 extra_end. |

Verify direct connections and no retries. Check round trips with an independent sender and receiver, including presence, empty repeated fields, extension numbers in `Struct` and unknown enums. A typed relay can carry a prohibited input. Test producer compliance separately from receiver mapping. The [CI selection](../../.github/workflows/tests.yml#L320-L338) covers only part of this matrix.

## Alternatives

[JSON Lines](../../docs/transport-bindings.md) works for durable replay. It cannot wake a blocked writer. LSL provides lab clocks and WebSocket supports browser clients. Neither defines completion for a server-streaming RPC. Releasing end immediately would make the late-error case indistinguishable from success at the trust layer.

## Privacy and leakage

Apply [§10](../../spec/nts-1.0-rc5.md#10-security-and-privacy) to both sources. Exclude raw samples, personal identifiers, truth and target-derived fields, including in extensions. Keep corrections private. Do not log payloads on failure. The [experimental service](../../sdk/grpc/README.md) has no authentication or encryption. Other local processes can subscribe. Restrict replay to generated or explicitly shareable inputs. Protocol checks cannot establish consent or detect every leak.

## Open questions

1. Which release, if any, should include each binding? Keep the provisional names and experimental RPC package or version them differently? Should the replay subset remain separate from general service transport?
2. Which event profiles and extension values must round-trip? Should a replay receiver also reject prohibited producer inputs? Decide how to handle missing representation, including newer enums and empty repeated fields, before widening the subset.
3. Which capacity, byte counting, ID and RPC limits should be interoperable requirements? Which portable vectors and independent implementations will reviewers require? Any proposal to make a wire schema authoritative needs a separate decision under [D-50](../questions/decision-queue.md#d-50-schema-authority-at-10-stable-decided-2026-12-17).
4. Who will sponsor submission and confirm the number? After authorization, use a proposal-only PR with reference code and vectors for review. [Governance §§3–5](../../GOVERNANCE.md#3-decision-process) allows seven days for objections and a seven-day vote for unresolved objections. A Stable change requires an explicit vote. Only after acceptance would a [separate PR](../../CONTRIBUTING.md#8-spec-changes-feps) update the spec, reference code, tests and changelog. [FEP-1](../../spec/nts-1.0-rc5.md#116-change-process-and-fep-lifecycle) and the [maturity checks](../../docs/maturity-levels.md) still apply. The [two outside decoder reviews](../questions/roadmap-standard.md#exit-criteria) for 1.0 Stable remain separate.
