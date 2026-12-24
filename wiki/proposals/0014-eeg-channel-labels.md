---
title: FEP-0014 Ordered EEG channel labels
type: overview
tags: [nts, eeg, semantic-conventions]
sources: []
updated: 2026-12-23
---

# FEP-0014 Ordered EEG channel labels

| | |
|---|---|
| **FEP** | 0014 (proposed) |
| **Title** | Ordered EEG channel labels |
| **Author(s)** | Fidetype maintainers |
| **Status** | Under review |
| **Type** | Semantic convention |
| **Affects** | [NTS §3.4, §12.5 and Appendix A.8](../../spec/nts-1.0-rc5.md), [SC-9](../../spec/semconv/manifest.yaml#L151-L158) |
| **Created** | 2026-12-23 |
| **Discussion** | [PR 7](https://github.com/zhangzibo/fidetype/pull/7) |

## Summary

Allow an EEG producer to include the ordered source channel labels in NeuralTextStream (NTS) metadata when they match a trusted public device layout. The optional key starts at Development.

## Motivation

Two replays can have the same channel count and different input orders. A decoder developer comparing them needs to see which source channel occupied each column.

The [bigP3BCI v1.0.0 Data Description on PhysioNet](https://physionet.org/content/bigp3bci/1.0.0/) documents the label format `EEG_<electrode>` and gives `EEG_Cz` as an example. This naming convention alone does not establish a trusted ordered list of channels.

In the [bigP3BCI adapter](../../src/fidetype/adapters/bigp3bci.py#L163-L218), `read_run` passes EDF signals and labels to `run_from_signals`. Since commit `a0c2b6d6`, it selects `EEG_` indices in source order and uses the same indices for `run.eeg` and `run.channel_names`. Only speller items are sorted. At `acb3d934`, [stream_meta](../../src/fidetype/adapters/bigp3bci.py#L410-L451) supplies EEG modality and channel count but omits the names. This establishes the mapping. It gives no assurance that any file's labels are public.

## Proposal

Define `eeg.channel_labels` in `header.meta` as NTS `string[]`, validator `non_empty_string_list`, stability and target stability `development`. Keep the rest of `eeg.*` reserved and leave `fnirs.*` planned.

- A producer MAY emit the key under the privacy rules below. Entry *i* MUST be the exact source label of EEG input column *i* after channel selection, including any prefix and original case. Producers MUST omit the key if any input lacks a one-to-one mapping. They MUST NOT sort, rename or fill in labels.
- The list MUST contain at least one entry. Labels MUST be unique by exact string equality, non-empty and contain at least one character outside JSON whitespace (space, tab, CR, LF). [device.channel_count](../../spec/semconv/attributes/device.yaml#L35-L42) MUST be present and equal the list length. Frame scores still index the vocabulary.
- Extend [MET-11](../../spec/nts-1.0-rc5.md#L269) to match `eeg.*` with `device.modality = eeg`. Producers SHOULD NOT emit EEG keys for other modalities.

## Examples

Both JSON Lines streams use an illustrative, generated layout with two EEG inputs and three possible outputs. Before the change, the reader knows only the input count and modality.

```jsonl
{"type":"header","spec_version":"1.0","vocab_type":"other","vocab":["A","B","<none>"],"blank_id":null,"source":"generated","meta":{"fidetype.vocab_note":"Two speller items and no selection","device.modality":"eeg","device.channel_count":2}}
{"type":"frame","t":0.5,"log_probs":[-0.6931471805599453,-1.3862943611198906,-1.3862943611198906]}
{"type":"end"}
```

For this example, assume the generated order matches a trusted public allowlist exactly. The second stream records Pz before Cz. This order is illustrative and makes no claim about the bigP3BCI montage.

```jsonl
{"type":"header","spec_version":"1.0","vocab_type":"other","vocab":["A","B","<none>"],"blank_id":null,"source":"generated","meta":{"fidetype.vocab_note":"Two speller items and no selection","device.modality":"eeg","device.channel_count":2,"eeg.channel_labels":["EEG_Pz","EEG_Cz"]}}
{"type":"frame","t":0.5,"log_probs":[-0.6931471805599453,-1.3862943611198906,-1.3862943611198906]}
{"type":"end"}
```

## Compatibility

Existing producers may omit the key. Files without it remain valid. Under [MET-3](../../spec/nts-1.0-rc5.md#L225-L227), older readers accept the unknown reserved key and may warn (`NTS-NAMESPACE`). New validators could reject a prior private use of this spelling with incompatible values.

## Reference implementation

This wiki draft follows the [FEP template](../../spec/feps/0000-template.md). The proposal alone went to [PR 7](https://github.com/zhangzibo/fidetype/pull/7) under [CONTRIBUTING §8](../../CONTRIBUTING.md#L205-L212). Only after acceptance would a second PR change the spec, implementation, tests and changelog.

Keep the [existing metadata dictionary](../../src/fidetype/streams/spec.py) and codecs. Add `attributes/eeg.yaml` to the [registry](../../spec/semconv/manifest.yaml), update generated references and run the [semconv CI check](../../tools/semconv/semconv.py). Update defined keys, namespace lists and modality maps in [Python](../../src/fidetype/conformance/checks.py), [TypeScript](../../sdk/typescript/src/checks.ts) and [Rust](../../sdk/rust/src/checks.rs). Apply the additional list and count rules only to this key.

Add [shared vectors](../../src/fidetype/conformance/vectors.py) for each outcome.

| Input | Expected result |
|---|---|
| Both examples | Accept without namespace warnings |
| Null, scalar, empty array, non-string item, empty or blank label, duplicate, absent or unequal count | Reject under `NTS-META-TYPES` |
| Known non-EEG modality including `other` | Accept with advisory `NTS-MODALITY-MATCH` |
| Missing modality or a valid newer-minor unknown modality | Skip the modality advisory |

## Alternatives

[EDF](../../src/fidetype/adapters/edf.py#L51-L98) carries per-signal labels, but a replay reader may lack the source file. A count loses order. Electrode coordinates, montage and reference cannot be inferred from labels alone.

## Privacy and leakage

Producers MUST verify the entire ordered list against a trusted public device montage or allowlist selected independently of the recording. A file header or `EEG_` prefix alone is insufficient. Channel labels MUST NOT include subject identifiers, free text, stimuli or targets. If trust is missing, order differs or the layout could identify someone, producers MUST omit the whole key without logging rejected values.

Generic validators cannot establish provenance. Test the [adapter output](../../src/fidetype/adapters/bigp3bci.py#L447-L473) after all metadata overrides with generated interleaved EEG and control columns. Require exact order on a match and omission for reversed, untrusted or injected lists. Readers MUST treat labels as untrusted and MUST NOT remap inputs automatically.

## Open questions

Which public device layouts have independently documented label spelling and order? How should reviewers verify each allowlist before enabling emission?

## Producer evidence for review (2026-12-23)

The [BrainFlow 5.19.0 board definition](https://github.com/brainflow-dev/brainflow/blob/5.19.0/src/board_controller/brainflow_boards.cpp#L647-L658) lists Muse 2 board 38 default EEG rows 1, 2, 3, 4 in the order TP9, AF7, AF8, TP10. This is a candidate for a version-specific layout check. It gives no evidence about the order of a bigP3BCI recording.

Four generated checks exercised [stream_desc](../../src/fidetype/adapters/brainflow_bridge.py#L267-L282) and [BrainFlowBridge.step](../../src/fidetype/adapters/brainflow_bridge.py#L420-L452) on bridge blob 9c8a7222f073. Use a fake board and outlets. Supply three samples per row with values equal to 100 times the row index plus the sample index. Check the signal outlet and the separate marker outlet.

| Descriptor | Labels | Signal at sample zero |
|---|---|---|
| Published order | TP9, AF7, AF8, TP10 | 100, 200, 300, 400 |
| Swap rows 1 and 2 only | TP9, AF7, AF8, TP10 | 200, 100, 300, 400 |
| Swap the two corresponding labels only | AF7, TP9, AF8, TP10 | 100, 200, 300, 400 |
| Omit a label | ch1, ch2, ch3, ch4 | 100, 200, 300, 400 |

The bridge preserves the supplied row and label order independently. A count check misses a swapped label. A future producer must check both sequences against the trusted layout before emitting metadata and omit the field on any mismatch. No hardware was used. The bridge sends LSL signals and does not yet emit this NTS field.
