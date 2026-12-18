# NTS semantic conventions reference

Every key of the NTS semantic-convention registry, grouped by namespace or container, with its type, unit, requirement level and stability.

**Status:** Informative copy of a normative registry. It belongs to [NTS 1.0 RC4](../nts-1.0-rc4.md) (draft for public comment). The tables are generated from the registry in [`semconv/`](../semconv/). The registry is normative for key names, types, value lists and validators (rule MET-10). The full entries, with validators, rule ids and conformance checks, are in [registry.md](../semconv/registry.md). How to use the keys: [docs/semconv.md](../../docs/semconv.md). Overview: [reference/](README.md).

## How to read the tables

| Column | Meaning |
|---|---|
| Key | The key name. A key of the header `meta` has the form `<namespace>.<name>`. |
| Type | The registry type. An enumeration lists its values. |
| Unit | The unit of a physical quantity. Times are in seconds (`s`). A count, an index, a flag or a text has no unit. |
| Requirement | The requirement level per conformance level (`core`, `trust-ready`, `provenance`). "optional" means: no level requires the key. |
| Stability | The stability now, and the proposed stability for 1.0. |
| Description | The short description in the registry. |

A producer can add its own keys. A custom key uses its own namespace, for example `acme.gain`. The namespaces below, and the planned namespaces `eeg` and `fnirs`, are reserved (rule MET-3).

## 1. Header `meta`

The keys of the header object `meta`. They describe the device, the decoder, the recording and the data.

### `device`

The recording device: its modality, its maker and model, its channel count and its regulatory status.

<!-- BEGIN GENERATED semconv:header.meta/device (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `device.modality` | enum: `emg`, `eeg`, `meg`, `opm-meg`, `ecog`, `intracortical`, `fnirs`, `other` | — | trust-ready: required | development (proposed stable) | The signal modality of the recording device. |
| `device.vendor` | `string` | — | optional | development (proposed stable) | The maker of the recording device. |
| `device.model` | `string` | — | optional | development (proposed stable) | The model of the recording device. |
| `device.channel_count` | `int` | — | optional | development (proposed stable) | The number of input channels that the decoder used (integer \>= 1). |
| `device.invasive` | `boolean` | — | optional | development (proposed stable) | true for implanted electrodes. |
| `device.regulatory_status` | `string` | — | optional | development (proposed stable) | The regulatory status of the device. Information only, not a claim of approval. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/device -->

### `decoder`

The decoder (model) that made the frames or events. Rules MET-4 and MET-5 tie `decoder.causal` and `decoder.lookahead_s` to the header field `latency`.

<!-- BEGIN GENERATED semconv:header.meta/decoder (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `decoder.name` | `string` | — | provenance: required | development (proposed stable) | The name of the decoder or model. |
| `decoder.version` | `string` | — | provenance: required | development (proposed stable) | The version of the decoder or model. |
| `decoder.causal` | `boolean` | — | trust-ready: required | development (proposed stable) | true if frame t uses no signal after frame_times[t] + latency (an absent latency reads as 0). A full-sequence (offline) decoder sets false and omits latency. |
| `decoder.lookahead_s` | `double` | s | optional | development (proposed stable) | The algorithmic lookahead of the decoder (number \>= 0). It equals the header field latency when both are present. |
| `decoder.calibration_id` | `string` | — | provenance: conditionally required (calibration.applied is true) | development (proposed stable) | The identifier of the calibration that was applied. |
| `decoder.calibration_method` | `string` | — | trust-ready: conditionally required (calibration.applied is true; the value is then not none) | development (proposed stable) | The calibration method. |
| `decoder.weights_sha256` | `string` | — | provenance: required | development (proposed stable) | The SHA-256 of the weights file, 64 lowercase hex characters. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/decoder -->

### `adapter`

The adapter that converted the output of a device or a dataset into NTS.

<!-- BEGIN GENERATED semconv:header.meta/adapter (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `adapter.name` | `string` | — | provenance: conditionally required (adapter.version is present) | development (proposed stable) | The name of the adapter. adapter.name and adapter.version SHOULD be both present or both absent. |
| `adapter.version` | `string` | — | provenance: conditionally required (adapter.name is present) | development (proposed stable) | The version of the adapter. adapter.name and adapter.version SHOULD be both present or both absent. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/adapter -->

### `stream`

The stream itself.

<!-- BEGIN GENERATED semconv:header.meta/stream (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `stream.id` | `string` | — | provenance: required | development (proposed stable) | An opaque unique id of the stream. It MUST NOT contain personal data. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/stream -->

### `lm`

The language model inside the decoder, if there is one.

<!-- BEGIN GENERATED semconv:header.meta/lm (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `lm.name` | `string` | — | optional | development (proposed stable) | The language model inside the decoder; "none" if there is none. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/lm -->

### `user`

The adaptation of the decoder to the user.

<!-- BEGIN GENERATED semconv:header.meta/user (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `user.personalized` | `boolean` | — | optional | development (proposed stable) | true if the decoder was adapted to this user. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/user -->

### `session`

The recording session.

<!-- BEGIN GENERATED semconv:header.meta/session (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `session.id` | `string` | — | optional | development (proposed stable) | A pseudonymous session id (10.3). The mapping to real people MUST NOT be in the stream. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/session -->

### `subject`

The person who was recorded. The identifier is a pseudonym. A stream never carries a name or other direct identifiers.

<!-- BEGIN GENERATED semconv:header.meta/subject (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `subject.id` | `string` | — | optional | development (proposed stable) | A pseudonymous subject id (10.3). The mapping to real people MUST NOT be in the stream. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/subject -->

### `calibration`

The calibration steps after the decoder.

<!-- BEGIN GENERATED semconv:header.meta/calibration (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `calibration.applied` | `boolean` | — | optional | development (proposed stable) | true if a calibration step changed the probabilities after the decoder. A producer MUST NOT set true unless a calibration step ran. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/calibration -->

### `data`

The kind of data in the stream and its licence.

<!-- BEGIN GENERATED semconv:header.meta/data (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `data.derived` | `boolean` | — | trust-ready: required (the value is true) | development (proposed stable) | true if the stream holds only data derived from neural signals, no raw samples. SHOULD be true. |
| `data.licence` | `string` | — | provenance: recommended (the producer knows the licence of the data) | development (proposed stable) | The licence of the recorded data that the stream was made from: an SPDX licence id, or a LicenseRef- id for a licence that SPDX does not list. Not legal advice; a consumer reads it with data.research_only. |
| `data.research_only` | `boolean` | — | provenance: recommended (data.licence is present) | development (proposed stable) | true if the stream may be used for research only: the data licence, or the licence of another input that made the stream (for example the training data of the decoder), does not allow commercial use or is unknown. MUST be true when data.licence does not allow commercial use (MET-12). The advisory check NTS-LICENCE-MATCH warns when it is false with an NC licence id or LicenseRef-unknown (amendment 7). |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/data -->

### `consent`

A reference to a consent record. The record stays outside the stream.

<!-- BEGIN GENERATED semconv:header.meta/consent (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `consent.ref` | `string` | — | optional | development (proposed stable) | An opaque reference to a consent record kept elsewhere. No consent text, no personal data. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/consent -->

### `language` (flat key)

The language of the decoded text. This key has no namespace part.

<!-- BEGIN GENERATED semconv:header.meta/language (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `language` | `string` | — | trust-ready: conditionally required (vocab_type is char, word or phoneme) | development (proposed stable) | The BCP 47 tag of the decoded text. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/language -->

### `emg`

The surface EMG recording. These keys go with `device.modality` `emg` (rule MET-11).

<!-- BEGIN GENERATED semconv:header.meta/emg (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `emg.placement` | `string` | — | optional | development (proposed development) | Where the surface EMG electrodes are on the body. |
| `emg.derivation` | `string` | — | optional | development (proposed development) | How each channel is derived from the electrodes. bipolar (also called differential): the difference of two electrodes; monopolar: one electrode against a common reference. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/emg -->

### `meg`

The MEG recording. These keys go with `device.modality` `meg` or `opm-meg` (rule MET-11).

<!-- BEGIN GENERATED semconv:header.meta/meg (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `meg.sensor_types` | `string[]` | — | optional | development (proposed development) | The kinds of MEG sensors that the decoder used, one entry per kind. An OPM sensor is a magnetometer. |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/meg -->

### `implant`

The recording from implanted electrodes. These keys go with `device.modality` `intracortical` or `ecog` (rule MET-11).

<!-- BEGIN GENERATED semconv:header.meta/implant (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `implant.array_type` | `string` | — | optional | development (proposed development) | The type of the implanted electrode arrays. utah = Utah (silicon microelectrode) array. |
| `implant.array_count` | `int` | — | optional | development (proposed development) | The number of implanted arrays that the decoder used (integer \>= 1). |
| `implant.features` | `string[]` | — | optional | development (proposed development) | The neural features that the decoder used, one entry per kind. |
| `implant.bin_s` | `double` | s | optional | development (proposed development) | The width of one feature bin in seconds (for example 0.02 for 20 ms bins). |
| `implant.areas` | `string[]` | — | optional | development (proposed development) | The brain areas of the arrays, as free text (for example "precentral gyrus", "6v", "M1"). |

Container: `header.meta`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:header.meta/implant -->

## 2. Trust decision objects

The recommended keys of two objects of a `trust_decision`. They are audit data. A consumer ignores keys that it does not know and never acts on these keys (rule TD-13).

### `trust_decision.input`

The reference to the input of a trust decision: the input route, the input event and its hash.

<!-- BEGIN GENERATED semconv:trust_decision.input (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `kind` | `string` | — | trust-layer: recommended | development (proposed development) | The input route. |
| `frame_range` | `int[2]` | — | trust-layer: recommended (kind is frames) | development (proposed development) | The frame indices [start, end) of the segment. |
| `t_range` | `double[2]` | s | trust-layer: recommended (kind is frames) | development (proposed development) | The signal times of the first and the last frame. |
| `hypothesis_id` | `string` | — | trust-layer: recommended (kind is hypothesis) | development (proposed development) | The hypothesis that the decision used. |
| `revision_of` | `string` | — | trust-layer: recommended (kind is hypothesis) | development (proposed development) | The revision_of value of the hypothesis that the decision used. |
| `is_final` | `boolean` | — | trust-layer: optional (kind is hypothesis) | development (proposed development) | The is_final value of the hypothesis that the decision used. |
| `t_start` | `double` | s | trust-layer: optional (kind is hypothesis) | development (proposed development) | The t_start value of the hypothesis that the decision used (signal time). |
| `t_end` | `double` | s | trust-layer: optional (kind is hypothesis) | development (proposed development) | The t_end value of the hypothesis that the decision used (signal time). |
| `stream_id` | `string` | — | trust-layer: optional (kind is hypothesis and the input stream has stream.id) | development (proposed development) | The stream.id of the input stream that holds the hypothesis (3.4). Only when the stream declares stream.id. |
| `intent_id` | `string` | — | trust-layer: recommended (kind is intent) | development (proposed development) | The id of the intent event. |
| `label` | `string` | — | trust-layer: recommended (kind is decision) | development (proposed development) | The label of the decision event. |
| `tick` | `int` | — | trust-layer: recommended (kind is control) | development (proposed development) | The input tick. |
| `ref_unit` | `int` | — | trust-layer: recommended (kind is feedback) | development (proposed development) | The ref_unit of the intent_feedback that caused the decision. |
| `outcome` | `string` | — | trust-layer: recommended (kind is feedback) | development (proposed development) | The outcome of the intent_feedback that caused the decision. |
| `source` | `string` | — | trust-layer: recommended (kind is feedback) | development (proposed development) | The source of the intent_feedback that caused the decision. |
| `score_semantics` | `string` | — | trust-layer: recommended (intent routes) | development (proposed development) | The semantics of the input scores. |
| `sha256` | `string` | — | trust-layer: recommended (event routes) | development (proposed development) | The SHA-256 of the input event (canonical JSON), 64 lowercase hex characters. |
| `hypothesis_sha256` | `string` | — | trust-layer: recommended (event routes) | development (proposed development) | The SHA-256 of the input hypothesis (canonical JSON), 64 lowercase hex characters. |
| `research_only` | `boolean` | — | trust-layer: recommended (the input or the lineage declares a licence) | development (proposed development) | true if the decision depends on research-only data: the input stream declares it (data.licence, data.research_only) or the layer's provenance lineage is research only (FEP-0010). |

Container: `trust_decision.input`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:trust_decision.input -->

### `trust_decision.declaration`

The result of the declaration check: does the decode declaration of the producer match the configuration of the trust layer.

<!-- BEGIN GENERATED semconv:trust_decision.declaration (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `status` | enum: `match`, `mismatch`, `absent` | — | trust-layer: recommended | development (proposed development) | The result of the check. A consumer reads an unknown value as mismatch. |
| `mode` | `string` | — | trust-layer: recommended | development (proposed development) | The check mode of the trust layer (the registered values are the modes of the reference layer). |
| `where` | enum: `header`, `hypothesis` | — | trust-layer: recommended | development (proposed development) | Where the checked declaration was. |
| `decoder` | `string` | — | trust-layer: recommended | development (proposed development) | The declared decoder id. |
| `mismatches` | `string[]` | — | trust-layer: recommended | development (proposed development) | One short text per mismatch. No user text. |

Container: `trust_decision.declaration`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:trust_decision.declaration -->

## 3. Trust decision fields

Typed fields of the `trust_decision` event itself, outside `input` and `declaration`. Only the fields that a FEP added to the field table of spec 6.1 are listed here. For these fields the spec table 6.1 and rule TD-F2 are normative, and this table is an informative copy. The other fields of 6.1 (`action`, `shown`, `p_top1`, ...) are in the [data model](data-model.md#trustdecision).

### `trust_decision`

The commit extent of a text decision ([FEP-0013](../feps/0013-commit-extent.md)): is the commit the whole top candidate or only a prefix, and how many words it holds. The fields have their type only when `profile` is absent or `"text"`. On other profiles they are custom keys (rule PRF-5). A consumer acts on the first `n_words_committed` words of `shown[0]` (rule TD-16).

<!-- BEGIN GENERATED semconv:trust_decision (tools/spec/specdocs.py; do not edit) -->
| Key | Type | Unit | Requirement | Stability | Description |
|---|---|---|---|---|---|
| `complete` | `boolean` | — | trust-layer: recommended (final text COMMIT) | development (proposed development) | true: the COMMIT covers the whole top candidate. false: it covers only a prefix. Typed only when profile is absent or "text"; on other profiles a custom key (PRF-5). |
| `n_words_committed` | `int` | — | trust-layer: recommended (final text COMMIT) | development (proposed development) | The number of words committed from the start of the top candidate. A word is a maximal run of characters that are not white space (1.4). A consumer acts on the first n_words_committed words of shown[0] (TD-16). |
| `n_words_top1` | `int` | — | trust-layer: recommended (final text COMMIT) | development (proposed development) | The number of words of the top candidate before the trust layer selects a prefix. n_words_committed \<= n_words_top1, and complete is (n_words_committed = n_words_top1). |

Container: `trust_decision`. Full entries (validators, rules, checks): [registry.md](../semconv/registry.md).
<!-- END GENERATED semconv:trust_decision -->
