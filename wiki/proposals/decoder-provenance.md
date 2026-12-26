---
title: Decoder provenance in NTS 1.1
type: overview
tags: [nts, provenance, trust]
sources: []
updated: 2026-12-25
---

# Decoder provenance in NTS 1.1

> **Our take:** This unnumbered internal draft addresses the [P1-01 training input gap](../progress/rc5-scope.md#original-requirements-and-follow-ups) in the [data model deliverables](../questions/roadmap-standard.md#L148-L154). It has not been adopted. RC5 stays unchanged.

## What RC5 carries

[Header metadata](../../spec/nts-1.0-rc5.md#L243-L270) identifies the decoder and calibration. `data.licence` describes the recording. The [provenance level](../../spec/nts-1.0-rc5.md#L1112-L1116) does not enumerate training sources. [PRV-1 through PRV-3](../../spec/nts-1.0-rc5.md#L580-L584) cover separate decision records.

## Candidate for 1.1

Add one optional JSON object `provenance` beside `meta` in the header. Start a new stream when the decoder or calibration changes. If the block is present, require `meta["stream.id"]` and the fields below. All scalar fields in the block are non-empty strings. Both digests use 64 lowercase SHA-256 hex digits.

| Fields | Proposed rule |
|---|---|
| `name`, `version`, `weights_sha256` | Require exact copies of the three corresponding `decoder.*` values in `meta`. Hash the weights file bytes. |
| `training` | Non-empty array of objects with unique `source_id`, `digest` of the exact input snapshot bytes and `licence` (SPDX or `LicenseRef-` identifier). Include each source once, including inherited inputs. |
| `ledger_id`, `context_id`, `weights_artifact_id` | Reference one P5 ledger, context and weights artifact. |
| `calibration_id`, `calibration_artifact_id` | Require both only when `meta["calibration.applied"]` is true. Copy `decoder.calibration_id` and reference the calibration artifact. Otherwise omit both and the metadata ID. |

## Match the ledger

1. Check [`verify`](../../src/fidetype/trust/provenance.py#L1183-L1198) against an independently retained head. Match the genesis `ledger_id` and the [context entry](../../src/fidetype/trust/provenance.py#L604-L652) by `context_id`. Require each referenced `artifact_id` in `context.lineage`.
2. Match the `weights` artifact's `name`, `version` and `sha256`. Follow [`derived_from`](../../src/fidetype/trust/provenance.py#L727-L784) recursively from those weights. Match the full set of [sources](../../src/fidetype/trust/provenance.py#L656-L706) to `training` by `source_id`, `source.digest` and `source.licence`. Keep `context.stream_sources` separate.
3. For a `calibration` artifact, require `artifact.details.calibration_id` to equal `meta["decoder.calibration_id"]`. This mapping is proposed. The [pipeline calibration ID](../../src/fidetype/trust/provenance.py#L371-L395) has a separate meaning.
4. For a final decision, use [`LedgerView.lineage(decision_id)`](../../src/fidetype/trust/provenance.py#L1427-L1466). Match the decision's `context_id` and [`input.stream_ref`](../../src/fidetype/trust/provenance.py#L827-L856) to the block and `meta["stream.id"]` respectively. `input.stream_id` normally holds a content hash. Missing links remain unverified.

## Synthetic header

```json
{
  "type": "header", "spec_version": "1.1",
  "vocab": ["<blank>", "a", "b"], "vocab_type": "char", "blank_id": 0,
  "meta": {
    "stream.id": "demo-stream-7", "decoder.name": "demo-ctc", "decoder.version": "2.1",
    "decoder.weights_sha256": "6a53de66eead486eb28c40d24e5a34a13b0cfad1ad48c2752a337253614c4621",
    "calibration.applied": true, "decoder.calibration_method": "temperature",
    "decoder.calibration_id": "temp-7", "data.licence": "CC0-1.0", "data.research_only": true
  },
  "provenance": {
    "name": "demo-ctc", "version": "2.1",
    "weights_sha256": "6a53de66eead486eb28c40d24e5a34a13b0cfad1ad48c2752a337253614c4621",
    "ledger_id": "demo-run-7", "context_id": "ctx-32f75b2f647ce7ba50d8527c",
    "weights_artifact_id": "art-88e32574efa78436dca457ea",
    "calibration_id": "temp-7", "calibration_artifact_id": "art-21ce65fa5f321de47f1713f7",
    "training": [{
      "source_id": "src-124f6028770990dd6e08c407", "licence": "CC-BY-NC-4.0",
      "digest": "1fda883e3ea8cec92b19aa1b3fa84e0f1bb6627af97c3edf4aa02af742e05466"
    }]
  }
}
```

The recording is CC0. The training source is NC, so the producer sets `data.research_only` to true. Set it for [`LicenseRef-unknown`](../../src/fidetype/trust/licence.py#L29-L32) or any P5 `research_only` input too. A conflicting `false` cannot lift a restriction. Missing evidence gives no clearance. Keep [`input.research_only`](../../spec/nts-1.0-rc5.md#L551) audit-only. No trust choice changes.

## Compatibility cases

| Input | RC5 reader | Proposed 1.1 reader |
|---|---|---|
| Valid 1.0 header without the block | Accept | Accept, lineage unknown |
| Example above | Accept and ignore the block ([VER-3](../../spec/nts-1.0-rc5.md#L1222), [GEN-4](../../spec/nts-1.0-rc5.md#L285)) | Accept, check lineage separately |
| Example with `training: null`, a missing digest or a `version` different from `decoder.version` | Ignore the block | Reject the malformed header |
| Valid header, unavailable ledger or conflicting source licence | No block check | Report unverified or conflicting lineage. Withhold clearance. |

If disclosure is unsafe or inputs are incomplete, omit the whole block and retain restrictions. Never include raw samples, text or personal identifiers. A [redacted decision](../../src/fidetype/trust/provenance.py#L1435-L1436) stays unavailable. Do not reconstruct it from the header.
