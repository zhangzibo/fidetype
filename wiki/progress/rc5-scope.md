---
title: RC5 data model readiness
type: overview
tags: [progress, review]
sources: []
updated: 2026-12-23
---

# P1-01 data model readiness at RC5

> **Our take:** Keep P1-01 **in progress**. The tested RC5 cases pass. The [original deliverables](../questions/roadmap-standard.md#L143-L149) extend beyond the [current RC scope](../questions/roadmap-standard.md#L135). The [RC4 review](rc4-scope.md) remains historical.

## Compatibility evidence

Tag `spec-v1.0-rc5` points to `3d102a2f` ([D-55](../questions/decision-queue.md#L107)). [P1-26 and P1-27](../questions/roadmap-standard.md#L314-L332) added three optional text decision fields at [Development](../../spec/nts-1.0-rc5.md#L160). Under [TD-16](../../spec/nts-1.0-rc5.md#L570-L578), the reference consumer acts only on the committed prefix and withholds text without a count. F67–F69 test accepted cases and F70–F76 reject invalid types.

At `0efc4199`, Python, TypeScript and Rust each matched **368/368** [golden vectors](../../spec/conformance/) and **36/36** separate [kit cases](../../spec/conformance/kit/). The golden set had 136 expected accepts and 232 expected rejections. Totals for v0.1 then FEP-0001 through FEP-0005 were 104, 76, 37, 51, 44 and 56. I compared IDs, verdicts and expected-value checks using the [three consumer entry points](../../sdk/typescript/scripts/cross-check.mjs#L72-L96).

Python and TypeScript reported 0.2.0. Both local Rust binaries reported 0.1.0. The [SDK matrix](../../spec/nts-1.0-rc5.md#L1277-L1288) updated in `adcd8cea` assigns RC5 support to 0.2.0. The [Rust source](../../sdk/rust/src/) matches tag `rs-v0.2.0` (`ada39b4c`). These local runs do not establish the binary version.

The [hosted Rust job](https://github.com/zhangzibo/fidetype/actions/runs/51424380980/job/158901847821) at 6255f2b0 compiled fidetype 0.2.0 and passed 368/368 golden vectors and 36/36 kit cases. The core SDK matches rs-v0.2.0. Deferred features and outside feedback remain open. The two suites passed in groups of 104, 76, 37, 51, 44 and 56 and of 19, 4, 3, 4, 3 and 3 respectively. The only Rust tree difference from the release tag is the separate ghost crate. This establishes a hosted source build, without certifying either older local binary.

[VER-3–5](../../spec/nts-1.0-rc5.md#L1219-L1224) accept 0.1 and well-formed 1.x versions. Other majors and malformed versions fail. All 41 Python [header](../../tests/test_conformance.py#L291), [file and queue](../../tests/test_stream_compatibility.py) and [decision](../../tests/test_sdk_decisions.py) checks passed. The [schema check](../../tools/proto/parity.py) matched 252/252 applicable cases. It excluded 111 other checks and 41 NPZ cases.

## Original requirements and follow-ups

| Requirement | RC5 disposition |
|---|---|
| Events, confidence, segments and revisions | [§§2–4](../../spec/nts-1.0-rc5.md#L137-L149) cover the event kinds, score semantics, calibration metadata and word, utterance and trial boundaries. HYP-3 permits hypothesis replacement. FRM-6 makes frames final by design. |
| Ledger-linked provenance | [PRV-1–3](../../spec/nts-1.0-rc5.md#L580-L584), [CNF-4](../../spec/nts-1.0-rc5.md#L1116), [P5-03](tracker.json#L1745) and [P5-13](../questions/roadmap-standard.md#L1770) cover audit records, stream metadata, ledger and licence flags. The full block linking training-data IDs and licences remains deferred under P1-01. [G-10](../../spec/nts-1.0-rc5.md#L1788) records the decision-log audit gap. |
| Timing | [§5](../../spec/nts-1.0-rc5.md#L444-L471) defines four timestamps and binding clocks. [M6-10](../questions/roadmap-now.md#L143) and [P4-23](../questions/roadmap-standard.md#L1381) address two-host timing. General clock mapping remains a 1.1 proposal. |
| Multi-head frames | [Appendix A.1](../../spec/nts-1.0-rc5.md#L1384-L1394) allows multiple event profiles with one frame vocabulary. Multiple frame vocabularies, embeddings and lattices remain 1.1 deferrals under P1-01. |

Appendix A.1 item 1 predates the [informative Protobuf definitions](../../spec/proto/README.md#schema-authority-for-10). P1-21 retains the written specification as authority. [P1-05](../../docs/transport-bindings.md) tracks transport adoption separately.

Reconcile outside feedback against these dispositions. [P1-28](../questions/roadmap-standard.md#L334-L337) still awaits adoption evidence. [P1-07](../questions/roadmap-standard.md#L196-L200) separately requires review by at least two outside decoder groups for Stable.
