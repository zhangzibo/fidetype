---
title: RC4 data model and binding scope
type: overview
tags: [progress, review]
sources: []
updated: 2026-12-12
---

# RC4 scope and the original P1 criteria

**2026-12-12 · Both items remain in progress.** RC4 defines the draft conformance target. Appendix A records which earlier proposals it adopted, deferred or declined. The original roadmap asks for a broader data model and Stable transport bindings. This assessment uses existing local evidence. [Roadmap deliverables and transport targets](../questions/roadmap-standard.md#deliverables) · [RC4 Appendix A.1](../../spec/nts-1.0-rc4.md#a1-spec-v01-section-10)

## P1-01 · Data model

| Original criterion | RC4 coverage and remaining work |
|---|---|
| Event kinds, confidence, segments | RC4 §§2–4 define the core events and profiles, including hypotheses, pointers and signal quality. DEC-1 through DEC-6 and MET-6 govern score meaning and calibration. SEG-1 through SEG-6 cover utterance, word and trial boundaries. Appendix A.1 item 5 cites F01–F06. [RC4 event and rule inventory](../../spec/nts-1.0-rc4.md#L216) |
| Provenance block linked to the ledger | §6.5 PRV-1 through PRV-3 define decision audit records. §9.2 CNF-4 checks stream, decoder, weights, adapter, calibration and pseudonym metadata. These cover parts of the original deliverable. The roadmap still lists the structured provenance block, including training-data identities and licences, as deferred. Appendix A.2 item 4 concerns only a weights hash in the decode declaration. [Roadmap status and original fields](../questions/roadmap-standard.md#p1-spec-to-10) · [RC4 audit rules](../../spec/nts-1.0-rc4.md#L648) |
| Timing and clock mapping | §5 defines the clock and four ordered timestamps (TIM-4). Appendix A.1 item 8 accepts LSL correction and the WebSocket source clock and defers general cross-host domain mapping to 1.1. |
| Revisions and multi-head output | Appendix A.1 items 4 and 6 retain hypothesis replacement (HYP-3), prohibit frame revision (FRM-6), allow multiple event profiles and defer multiple frame vocabularies to 1.1. Frame revision is a deliberate scope decision. Items 2 and 3 also defer embeddings and lattices. [Appendix A dispositions and vectors](../../spec/nts-1.0-rc4.md#L1452) |

Header version handling has local evidence. VER-3 and Appendix A.1 item 12-A6 cite F45 for decisions and V54/W40 for headers. Appendix C.2 records G-2 closed in RC2. The seven Python guide cases cover JSONL and in-process version handling. The recorded matrix matched 358/358 expected outcomes per SDK across six profiles for Python, Rust and TypeScript. Those checks cover the draft vectors. They cannot establish implementation of deferred fields or cross-device mapping. [Version tests](../../tests/test_stream_compatibility.py#L15) · [Recorded matrix](../questions/roadmap-standard.md#p1-spec-to-10) · [RC4 gap history](../../spec/nts-1.0-rc4.md#L1854)

## P1-05 · Transport bindings

The original targets are Stable in-process, files (including Arrow/Parquet and read-only NPZ), LSL, WebSocket and protobuf-streaming gRPC. Shared memory and BLE have a separate Development target. RC4 §§8.1–8.3 cover JSON Lines, legacy NPZ reads, LSL and JSON WebSocket. LSL and WebSocket are proposed Stable. §8.4 explicitly excludes in-process, gRPC, Arrow/Parquet, shared memory and BLE. Appendix A.1 item 1 defers the binary wire protocol. The later protobuf schema work recorded in Appendix A.7 does not adopt a transport. [Roadmap transport table](../questions/roadmap-standard.md#decision-transports) · [RC4 bindings](../../spec/nts-1.0-rc4.md#L880) · [Explicit exclusions](../../spec/nts-1.0-rc4.md#L1157)

Local tests exercise bounded in-process delivery, JSONL parity, loss and cancellation, SDK loopback gRPC through two collector branches, and ordered decision parity over file, LSL and WebSocket. The roadmap records 17 reviewed in-process cases. These establish specific implementation behavior. Closing the original criterion still requires adoption and conformance coverage for the outstanding bindings and the specified stability levels. RC4 §11.6 gives the change process. The RC tag and two outside decoder reviews are separate phase exit gates. [In-process tests](../../tests/test_inprocess.py#L28) · [gRPC CLI test](../../tests/test_collector_grpc_cli.py#L23) · [Transport parity test](../../tests/test_hub_transport_parity.py#L19) · [Roadmap exit criteria](../questions/roadmap-standard.md#exit-criteria)
