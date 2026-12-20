# NTS data model reference

Every message of the NTS protobuf schema and every field, with its JSON type and its proto number.

**Status:** Informative. It belongs to [NTS 1.0 RC5](../nts-1.0-rc5.md) (draft for public comment). The tables are generated from [`proto/neuraltextstream/v1/`](../proto/neuraltextstream/v1/). The rules are in the specification. Overview: [reference/](README.md).

## How to read the tables

An NTS stream is a sequence of events. In the JSON forms (JSON Lines, LSL markers, WebSocket messages), one event is one JSON object. Its `"type"` key names the event type, and the fields of the message are the other keys of the same object. The binary form is the protobuf message [Event](#event). The mapping between the two forms is in [proto/README.md](../proto/README.md#4-json-mapping-the-nts-json-mapping).

| Column | Meaning |
|---|---|
| Field | The JSON key and the proto field name. They are the same (snake_case). A row in *italics* is not one key: it stands for a group of keys. |
| Type | The JSON type. "or null" means that JSON `null` is allowed (rule GEN-9). Ranges and item counts come from the proto options. An enumeration links to [Enumerations](enumerations.md). |
| Required | "Yes" if the key must be present. "profile ... only" means that the field has its type only on decisions of that profile (rule PRF-5). |
| Proto | The field number and the proto type. A field number is never used again. |
| Description | The doc comment of the field in the proto file, with the rule ids that apply. |

## 1. Envelope

### Event

The envelope of all event types. Exactly one case is set. The case gives the JSON `"type"`. A consumer keeps an unknown type and ignores it (rule GEN-4).

<!-- BEGIN GENERATED message:Event (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Event` in `event.proto` · Spec: [12.1](../nts-1.0-rc5.md#121-event-types-policy-spec)

| JSON `type` | Message | Oneof number |
|---|---|---|
| `header` | [Header](#header) | 1 |
| `frame` | [Frame](#frame) | 2 |
| `segment_end` | [SegmentEnd](#segmentend) | 3 |
| `end` | [End](#end) | 4 |
| `signal_quality` | [SignalQuality](#signalquality) | 5 |
| `decision` | [Decision](#decision) | 6 |
| `hypothesis` | [Hypothesis](#hypothesis) | 7 |
| `pointer` | [Pointer](#pointer) | 8 |
| `intent` | [Intent](#intent) | 9 |
| `intent_feedback` | [IntentFeedback](#intentfeedback) | 10 |
| `control` | [Control](#control) | 11 |
| `control_enable` | [ControlEnable](#controlenable) | 12 |
| `trust_decision` | [TrustDecision](#trustdecision) | 13 |
| `gap` | [Gap](#gap) | 1000 |
| any other string | [UnknownEvent](#unknownevent) | 2047 |
<!-- END GENERATED message:Event -->

### UnknownEvent

An event whose type this version does not define: a namespaced custom type, or a type of a later minor version. It exists only in the binary form. In JSON it is the object itself.

<!-- BEGIN GENERATED message:UnknownEvent (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.UnknownEvent` in `event.proto` · Spec: [11.4](../nts-1.0-rc5.md#114-extension-rules)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `type` | string | No | `1` `string` | The JSON "type" value (a string). GEN-2. |
| `body` | object | No | `2` `Struct` | Every other key of the JSON object. Binary form only. |
<!-- END GENERATED message:UnknownEvent -->

## 2. Header and core events

### Header

The first event of a stream. It gives the version, the vocabulary, the clock and the declarations of the profiles. A later header starts a new stream.

<!-- BEGIN GENERATED message:Header (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Header` in `core.proto` · JSON `"type"`: `"header"` · Spec: [3.1](../nts-1.0-rc5.md#31-header-fields)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `spec_version` | string | Yes | `1` `string` | Version of the rules of the stream: "0.1", "1.0" or "1.\<minor\>" (minor: 0 or digits without a leading zero). HDR-1, HDR-2, VER-3, VER-4, VER-5. |
| `vocab` | list of: string, unique | Yes | `2` `repeated string` | vocab[i] is the token of column i. The order is significant. HDR-3, HDR-4 (unique tokens), HDR-12 (V MAY be 0 only without frames). |
| `vocab_type` | enum [VocabType](enumerations.md#vocabtype) | Yes | `3` `VocabType` | HDR-5, HDR-14. |
| `blank_id` | integer ≥ 0 or null | Yes | `4` `optional uint32` | Index of the CTC blank in vocab; JSON null = no blank class. HDR-6 (an integer in 0 ... V-1: the upper bound needs V, SDK check NTS-BLANK), HDR-13. GEN-5 (no 0.0) is lexical: JSON Schema cannot see it. |
| `frame_period` | number > 0 or null | No | `5` `optional double` | Nominal time between frames, seconds; finite and \> 0. HDR-9, TIM-3. JSON null = absent (GEN-9: the field table types it "or null"). |
| `latency` | number ≥ 0 or null | No | `6` `optional double` | Algorithmic lookahead of the decoder, seconds; finite and \>= 0. HDR-10, MET-4, MET-5. JSON null = absent (GEN-9: typed "or null"). |
| `source` | non-empty string | No | `7` `optional string` | Short producer name; default "unknown". HDR-7. |
| `meta` | object | No | `8` `Struct` | Semantic conventions (3.4) and custom keys. HDR-8 (a JSON object), MET-1 ... MET-6, SEC-3 ... SEC-6. The key conventions are not in this schema. |
| `clock_domain` | enum [ClockDomain](enumerations.md#clockdomain) | No | `9` `optional ClockDomain` | HDR-11. Default "trial". |
| `vocab_id` | string or null | No | `10` `optional string` | Registered vocabulary (3.3, 12.4). HDR-15. |
| `vocab_version` | string or null | No | `11` `optional string` | Version of the registered vocabulary vocab_id (3.3). |
| `decode_declaration` | [DecodeDeclaration](#decodedeclaration) | No | `12` `DecodeDeclaration` | Text profile declaration (4.7.3). |
| `intent_declaration` | [IntentDeclaration](#intentdeclaration) | No | `13` `IntentDeclaration` | Intent profile declaration (7.3.2). |
| `control_declaration` | [ControlDeclaration](#controldeclaration) | No | `14` `ControlDeclaration` | Control profile declaration (7.4.2). |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Header -->

### Frame

One probability distribution over the vocabulary at one time. A frame is dense (`log_probs`) or sparse (`top_ids` and `top_log_probs`).

<!-- BEGIN GENERATED message:Frame (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Frame` in `core.proto` · JSON `"type"`: `"frame"` · Spec: [4.2](../nts-1.0-rc5.md#42-frame)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t` | number | Yes | `1` `double` | Frame time, seconds. TIM-1, TIM-2, TIM-3. |
| `log_probs` | list of: number or null | No | `2` `repeated double` | Natural-log probabilities of the V tokens; null = -inf. GEN-3, FRM-1, FRM-3, FRM-4 (no NaN, no +inf). Binary form of JSON null: −inf. |
| `top_ids` | list of: integer ≥ 0, unique | No | `3` `repeated uint32` | Sparse form: k token indices, unique. FRM-2, FRM-5. |
| `top_log_probs` | list of: number or null | No | `4` `repeated double` | Sparse form: the k log-probabilities; null = -inf. GEN-3, FRM-4. Binary form of JSON null: −inf. |
| `rest_log_prob` | number or null | No | `5` `optional double` | Sparse form: log of the rest mass; null or absent = -inf. GEN-3, FRM-5. Binary form of JSON null: −inf. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Frame -->

### SegmentEnd

The end of a segment, for example an utterance. A consumer that decides per segment uses all events between two boundaries.

<!-- BEGIN GENERATED message:SegmentEnd (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.SegmentEnd` in `core.proto` · JSON `"type"`: `"segment_end"` · Spec: [4.3](../nts-1.0-rc5.md#43-segment_end)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t` | number | No | `1` `optional double` | Signal time of the boundary; a finite number. SEG-4. |
| `unit` | enum [SegmentUnit](enumerations.md#segmentunit) | No | `2` `optional SegmentUnit` | Default "utterance". SEG-5. An unknown value of a newer minor version is still a boundary (VER-8, registry 12.3). |
| `reason` | string | No | `3` `optional string` | Why the segment ended: a short code, no personal content (SEG-6). "gap" = an LSL transport gap (LSL-G1 mode "segment"); the gap keys of table 8.2.6 (t_start, t_end, missing_frames, stream) then travel in ext. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:SegmentEnd -->

### End

The end of the stream. A stream can also end without it, for example when a connection drops.

<!-- BEGIN GENERATED message:End (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.End` in `core.proto` · JSON `"type"`: `"end"` · Spec: [4.4](../nts-1.0-rc5.md#44-end-and-stream-boundaries)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:End -->

### SignalQuality

The quality of the input signal. It is separate from the confidence of the decoder. A consumer must not fold it into the probabilities.

<!-- BEGIN GENERATED message:SignalQuality (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.SignalQuality` in `core.proto` · JSON `"type"`: `"signal_quality"` · Spec: [4.5](../nts-1.0-rc5.md#45-signal_quality)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t` | number | Yes | `1` `double` | SQ-1. |
| `value` | number | Yes | `2` `double` | For unit "index": in [0, 1], 1 is best. SQ-1. |
| `unit` | enum [SignalQualityUnit](enumerations.md#signalqualityunit) | Yes | `3` `SignalQualityUnit` | SQ-1. |
| `channels` | list of: number | No | `4` `repeated double` | Per-channel values in the same unit. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:SignalQuality -->

### Decision

One discrete output of the decoder ("the user selected X"), with a score and the meaning of that score.

<!-- BEGIN GENERATED message:Decision (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Decision` in `core.proto` · JSON `"type"`: `"decision"` · Spec: [4.6](../nts-1.0-rc5.md#46-decision-and-score_semantics)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `label` | string | Yes | `1` `string` | The selected token. SHOULD be in vocab (advisory NTS-EVT-LABEL). |
| `t` | number | Yes | `2` `double` | Time of the decision, seconds. |
| `score` | number or null | No | `3` `optional double` | The vendor's score. DEC-2, DEC-4. |
| `score_semantics` | enum [ScoreSemantics](enumerations.md#scoresemantics) | Yes | `4` `ScoreSemantics` | DEC-1 ... DEC-5. |
| `score_range` | list of: number (2 items) | No | `5` `repeated double` | [min, max] of the score scale. DEC-3. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Decision -->

## 3. Shared field groups

These messages are not events. Their fields are keys of the events that carry them.

### Timing

Four optional times of the decoding pipeline. Any event can carry them. They give the end-to-end latency.

<!-- BEGIN GENERATED message:Timing (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Timing` in `common.proto` · Spec: [5.2](../nts-1.0-rc5.md#52-latency-fields)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t_signal_start` | number | No | `1` `optional double` | Start of the signal window that the decoder used, seconds. TIM-1, TIM-4. |
| `t_signal_end` | number | No | `2` `optional double` | End of that window, seconds. TIM-4. |
| `t_decoded` | number | No | `3` `optional double` | When the decoder finished, seconds. TIM-4. |
| `t_emitted` | number | No | `4` `optional double` | When the producer sent the event, seconds. TIM-4. |
<!-- END GENERATED message:Timing -->

### Binding

The keys that a transport binding (LSL or WebSocket) adds to an event: transport records, sequence numbers and transport time stamps. They are not part of the NTS event itself.

<!-- BEGIN GENERATED message:Binding (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Binding` in `common.proto` · Spec: [8.2](../nts-1.0-rc5.md#82-lsl-binding-nts-lsl01-proposed-stable)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `lsl` | object | No | `1` `Struct` | LSL record of a header or a decision (8.2.7). Never a host name (LSL-C3). |
| `ws` | object | No | `2` `Struct` | WebSocket record: header (WS-S2) or decision (WS-K4). The server removes the header record before the header reaches the trust layer. |
| `ws_seq` | integer ≥ 1 | No | `3` `optional uint64` | WebSocket sequence number of an input event (WS-Q1) or of a decision on the decisions channel (WS-D1): an integer \>= 1. The binding, not this schema, says when the key is required. |
| `ws_t_sent` | number | No | `4` `optional double` | Transport stamp of the sender, seconds (WS-K3, TIM-5). |
| `ws_t_recv` | number | No | `5` `optional double` | Transport stamp of the receiver, seconds (WS-K3, TIM-5). |
| `lsl_t` | number | No | `6` `optional double` | LSL timestamp of a marker event after the clock correction (LSL-C5). |
| `t_source` | number | No | `7` `optional double` | The producer's own t of a JSON frame on the LSL events stream (LSL-C2). |
| `lsl_clamped` | integer ≥ 0 | No | `8` `optional uint32` | Number of frame timestamps moved forward before this frame (LSL-C4). |
| `lsl_dropped_before` | integer ≥ 0 | No | `9` `optional uint32` | Number of frames dropped before this frame (LSL-C4). |
<!-- END GENERATED message:Binding -->

## 4. Text profile

### Hypothesis

A list of the best text candidates (n-best list) for a part of the signal. A later hypothesis can replace an earlier one.

<!-- BEGIN GENERATED message:Hypothesis (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Hypothesis` in `text.proto` · JSON `"type"`: `"hypothesis"` · Spec: [4.7](../nts-1.0-rc5.md#47-hypothesis-text-profile)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `id` | string | Yes | `1` `string` | Unique in the stream. HYP-1. |
| `nbest` | list of: [NBestItem](#nbestitem) | Yes | `2` `repeated NBestItem` | Best first. HYP-1. |
| `score_semantics` | enum [ScoreSemantics](enumerations.md#scoresemantics) | Yes | `3` `ScoreSemantics` | As in 4.6; "none" for raw log-scores. HYP-1. |
| `is_final` | boolean | Yes | `4` `bool` | false while the decoder can still change the text. HYP-1, HYP-2. |
| `revision_of` | string or null | No | `5` `optional string` | Id of the hypothesis that this one replaces. HYP-3. |
| `t_start` | number | No | `6` `optional double` | Signal time covered, seconds. |
| `t_end` | number | No | `7` `optional double` | End of the signal time covered, seconds. |
| `decode_declaration` | [DecodeDeclaration](#decodedeclaration) | No | `8` `DecodeDeclaration` | Replaces the header declaration for this event (no merge). DCL-3. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Hypothesis -->

### NBestItem

One candidate text of a hypothesis, with its score and the optional evidence fields. The evidence fields separate the neural evidence from the language model.

<!-- BEGIN GENERATED message:NBestItem (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.NBestItem` in `text.proto` · Spec: [4.7.2](../nts-1.0-rc5.md#472-evidence-fields-on-n-best-items)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `text` | string | Yes | `1` `string` | Decoded text. HYP-1, HYP-4. |
| `score` | number | Yes | `2` `double` | A finite number. HYP-1, EVD-3. |
| `spans` | list of: [Span](#span) | No | `3` `repeated Span` | Optional alignment of parts of text to signal time (4.7). |
| `char_confidences` | list of: number in [0, 1] | No | `4` `repeated double` | Per code point of text: the posterior under the neural evidence only; each in [0, 1]. EVD-1, EVD-2. |
| `logp_acoustic` | number ≤ 0 | No | `5` `optional double` | Log-probability of text under the neural evidence only; \<= 0. EVD-4. |
| `logp_lm` | number ≤ 0 | No | `6` `optional double` | Log-probability of text under the LM only; \<= 0. EVD-4. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:NBestItem -->

### Span

One part of a candidate text and the signal time that it covers. The validators do not check spans.

<!-- BEGIN GENERATED message:Span (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Span` in `text.proto` · Spec: [4.7](../nts-1.0-rc5.md#47-hypothesis-text-profile)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `char_start` | integer ≥ 0 | No | `1` `optional uint32` | First code point of the span in text. |
| `char_end` | integer ≥ 0 | No | `2` `optional uint32` | End of the span (exclusive), in code points. |
| `t_start` | number | No | `3` `optional double` | Start of the signal time of the span, seconds. |
| `t_end` | number | No | `4` `optional double` | End of the signal time of the span, seconds. |
| `score` | number | No | `5` `optional double` | Score of the span. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Span -->

### DecodeDeclaration

The decode parameters of a text producer. A trust layer compares them with its own configuration.

<!-- BEGIN GENERATED message:DecodeDeclaration (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.DecodeDeclaration` in `text.proto` · Spec: [4.7.3](../nts-1.0-rc5.md#473-decode_declaration)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `decoder` | non-empty string | Yes | `1` `string` | Id of the decoder that made the n-best list. DCL-1. |
| `decoder_version` | non-empty string | No | `2` `optional string` | DCL-1. |
| `frame_temperature` | number > 0 | No | `3` `optional double` | Temperature T applied before decoding; \> 0; absent = 1.0. DCL-1, DCL-4. |
| `params` | object | No | `4` `Struct` | Other decode parameters (beam, LM weight). A JSON object. DCL-1, DCL-7. |
| `config_id` | non-empty string | No | `5` `optional string` | Id of the frozen trust configuration. DCL-1, DCL-5. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:DecodeDeclaration -->

## 5. Intent profile

### IntentDeclaration

The intent vocabulary of a stream, in the header. It lists each intent with its risk class.

<!-- BEGIN GENERATED message:IntentDeclaration (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.IntentDeclaration` in `intent.proto` · Spec: [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `vocab_id` | non-empty string | No | `1` `optional string` | intent.* namespace (12.4). |
| `vocab_version` | non-empty string | No | `2` `optional string` | Version of the intent vocabulary vocab_id. |
| `intents` | list of: [IntentSpec](#intentspec) (at least 1) | Yes | `3` `repeated IntentSpec` | At least one intent. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:IntentDeclaration -->

### IntentSpec

One declared intent. The table of the specification names these fields `intents[].id`, `intents[].risk` and so on.

<!-- BEGIN GENERATED message:IntentSpec (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.IntentSpec` in `intent.proto` · Spec: [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `id` | string | Yes | `1` `string` | Unique (INT-D1: needs a lookup over the list; SDK check FEP3-DECL). Not blank. Convention intent.\<verb\>[.\<object\>]. |
| `risk` | enum [RiskClass](enumerations.md#riskclass) | Yes | `2` `RiskClass` | INT-D2. |
| `role` | enum [IntentRole](enumerations.md#intentrole) | No | `3` `optional IntentRole` | Default "action". INT-D1, INT-D3. |
| `label` | string | No | `4` `optional string` | Human-readable label of the intent. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:IntentSpec -->

### Intent

One discrete intent output of the decoder, with one or more scored candidates.

<!-- BEGIN GENERATED message:Intent (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Intent` in `intent.proto` · JSON `"type"`: `"intent"` · Spec: [7.3.3](../nts-1.0-rc5.md#733-intent-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `id` | non-empty string | Yes | `1` `string` | Unique in the stream. INT-E5, INT-E7. |
| `t` | number | Yes | `2` `double` | INT-E7. |
| `t_start` | number | No | `3` `optional double` | Start of the signal time covered, seconds. |
| `t_end` | number | No | `4` `optional double` | End of the signal time covered, seconds. |
| `is_final` | boolean | Yes | `5` `bool` | INT-E7. |
| `revision_of` | string or null | No | `6` `optional string` | Id of the intent event that this one replaces. |
| `score_semantics` | enum [ScoreSemantics](enumerations.md#scoresemantics) | Yes | `7` `ScoreSemantics` | INT-E3, INT-E7. |
| `candidates` | list of: [IntentCandidate](#intentcandidate) (at least 1) | Yes | `8` `repeated IntentCandidate` | At least one. INT-E2 ... INT-E4. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Intent -->

### IntentCandidate

One candidate of an intent event: a declared intent id and its score.

<!-- BEGIN GENERATED message:IntentCandidate (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.IntentCandidate` in `intent.proto` · Spec: [7.3.3](../nts-1.0-rc5.md#733-intent-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `intent` | string | Yes | `1` `string` | A declared id (INT-E2: needs the header; SDK check FEP3-INTENT). |
| `score` | number or null | No | `2` `optional double` | Number, or null / absent with score_semantics none. INT-E3. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:IntentCandidate -->

### IntentFeedback

Feedback about a decision unit from a channel other than the decoder, for example a switch or a caregiver. It never carries free text of the user.

<!-- BEGIN GENERATED message:IntentFeedback (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.IntentFeedback` in `intent.proto` · JSON `"type"`: `"intent_feedback"` · Spec: [7.3.4](../nts-1.0-rc5.md#734-intent_feedback-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `ref_unit` | integer ≥ 0 | Yes | `1` `uint64` | The decision unit. INT-F1. |
| `outcome` | enum [FeedbackOutcome](enumerations.md#feedbackoutcome) | Yes | `2` `FeedbackOutcome` | INT-F1. |
| `intent` | string or null | No | `3` `optional string` | Required for outcome "selected". A declared id. |
| `t` | number | No | `4` `optional double` | Time of the feedback, seconds. |
| `source` | string | No | `5` `optional string` | A channel (switch, touch, caregiver, eye-tracker), never a person. INT-F2. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:IntentFeedback -->

## 6. Control profile

### ControlDeclaration

The continuous-control declaration of a stream, in the header: the number of axes, the quantity, the units, the frame and the update rate.

<!-- BEGIN GENERATED message:ControlDeclaration (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlDeclaration` in `control.proto` · Spec: [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `dims` | integer in [1, 3] | Yes | `1` `uint32` | Integer 1-3. CTL-D1. |
| `quantity` | enum [ControlQuantity](enumerations.md#controlquantity) | Yes | `2` `ControlQuantity` | CTL-D1. |
| `units` | enum [ControlUnits](enumerations.md#controlunits) | Yes | `3` `ControlUnits` | CTL-D1. |
| `frame` | enum [ControlFrame](enumerations.md#controlframe) | Yes | `4` `ControlFrame` | CTL-D1. |
| `rate_hz` | number > 0 | Yes | `5` `double` | Update rate, Hz; \> 0. CTL-D1. |
| `axes` | list of: non-empty string (1–3 items), unique | No | `6` `repeated string` | dims unique non-empty names; default x, y, z. CTL-D2. |
| `uncertainty` | enum [Uncertainty](enumerations.md#uncertainty) | No | `7` `optional Uncertainty` | Default "none". CTL-3. |
| `max_speed` | number > 0 | No | `8` `optional double` | Producer hint; \> 0. |
| `latency_s` | number ≥ 0 | No | `9` `optional double` | Nominal decoder latency (end of the signal window to output), seconds; \>= 0. |
| `window_s` | number ≥ 0 | No | `10` `optional double` | Length of the signal history that the decoder uses, seconds; \>= 0. |
| `click_intent` | string | No | `11` `optional string` | The intent id that means "click". CTL-D3. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:ControlDeclaration -->

### Control

One control update (a tick): one value per axis, with optional uncertainty.

<!-- BEGIN GENERATED message:Control (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Control` in `control.proto` · JSON `"type"`: `"control"` · Spec: [7.4.3](../nts-1.0-rc5.md#743-control-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t` | number | Yes | `1` `double` | CTL-2, CTL-4. |
| `tick` | integer ≥ 0 | Yes | `2` `uint64` | Integer \>= 0; increases strictly per stream. CTL-2. |
| `values` | list of: number or null (1–3 items) | Yes | `3` `repeated double` | dims numbers; an absent axis MAY be null (binary: NaN). CTL-4. Binary form of JSON null: NaN. |
| `absent` | list of: boolean (1–3 items); or null | No | `4` `repeated bool` | true: no value for that axis; null = absent (GEN-9). CTL-4. |
| `std` | list of: number > 0 (1–3 items) | No | `5` `repeated double` | dims numbers \> 0. CTL-3, CTL-4. |
| `source` | enum [ControlSource](enumerations.md#controlsource) | No | `6` `optional ControlSource` | Default "decoder". |
| `id` | string | No | `7` `optional string` | Optional label that the producer of the event sets (7.4.3). Not unique; not a revision handle; a decision names its input by tick and SHA-256. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Control -->

### ControlEnable

Engage (`true`) or latched stop (`false`), from a channel other than the decoder.

<!-- BEGIN GENERATED message:ControlEnable (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlEnable` in `control.proto` · JSON `"type"`: `"control_enable"` · Spec: [7.4.4](../nts-1.0-rc5.md#744-control_enable-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `enabled` | boolean | Yes | `1` `bool` | CTL-E1. |
| `t` | number | No | `2` `optional double` | Time of the event, seconds. |
| `source` | enum [EnableSource](enumerations.md#enablesource) | No | `3` `optional EnableSource` | A channel, never a person. CTL-E3. |
| `reason` | string | No | `4` `optional string` | No personal text. CTL-E3, SEC-5. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:ControlEnable -->

### Pointer

Continuous movement in one to three dimensions, in the form of NTS 0.1. The newer form is the `control` event.

<!-- BEGIN GENERATED message:Pointer (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Pointer` in `control.proto` · JSON `"type"`: `"pointer"` · Spec: [4.8](../nts-1.0-rc5.md#48-pointer-control-profile-v01-form)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t` | number | Yes | `1` `double` | PTR-1. |
| `dims` | integer in [1, 3] | Yes | `2` `uint32` | Integer 1-3. PTR-1. |
| `mode` | enum [PointerMode](enumerations.md#pointermode) | Yes | `3` `PointerMode` | PTR-1. |
| `values` | list of: number (1–3 items) | Yes | `4` `repeated double` | dims numbers. PTR-1. |
| `absent` | list of: boolean | No | `5` `repeated bool` | dims booleans; true: the value MUST be ignored. |
| `score` | number or null | No | `6` `optional double` | As in 4.6. |
| `score_semantics` | enum [ScoreSemantics](enumerations.md#scoresemantics) | No | `7` `optional ScoreSemantics` | As in 4.6. DEC-1. |
| *[Timing](#timing) fields* | — | No | `900` `timing` | The fields of [Timing](#timing) are keys of this object. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Pointer -->

## 7. Trust decisions

### TrustDecision

The output of a trust layer: commit, offer, ask or abstain. One message serves the text, intent and control profiles. Some fields have their type only on decisions of one profile.

<!-- BEGIN GENERATED message:TrustDecision (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.TrustDecision` in `trust.proto` · JSON `"type"`: `"trust_decision"` · Spec: [6.1](../nts-1.0-rc5.md#61-the-trust_decision-event)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `spec_version` | string | No | `1` `optional string` | The version of the rules of this decision: "0.1" or "1.\<minor\>"; absent = "0.1". Required for 1.0 producers (VER-1, not a schema rule: a 0.1 producer omits it). TD-F3, VER-2, VER-3, VER-5. |
| `profile` | enum [Profile](enumerations.md#profile) | No | `2` `optional Profile` | Default "text". PRF-1, PRF-4. |
| `is_final` | boolean | Yes | `3` `bool` | false: a provisional preview. TD-F1, TD-1. |
| `action` | enum [Action](enumerations.md#action) | Yes | `4` `Action` | TD-F1. |
| `shown` | list of: string | No | `5` `repeated string` | Text profile: texts shown to the user; for COMMIT, shown[0] is the committed text. TD-F2, TD-8, TD-9, TD-10, TD-12, SEC-7. |
| `p_top1` | number in [0, 1] or null | Yes | `6` `optional double` | Confidence of the top candidate: a number in [0, 1] or null. TD-F1. |
| `score_semantics` | enum [ScoreSemantics](enumerations.md#scoresemantics) | Yes | `7` `ScoreSemantics` | TD-F1, TD-2. |
| `set_size` | integer ≥ 0 | No | `8` `optional uint32` | Conformal set size; integer \>= 0. TD-F2. |
| `guard_risk` | number in [0, 1] or null | No | `9` `optional double` | Number in [0, 1] or null. TD-F2. |
| `session` | string | No | `10` `optional string` | TD-F2, TD-5. |
| `seq` | integer ≥ 0 | No | `11` `optional uint64` | Integer \>= 0; increases strictly within a session. TD-F2, TD-5. |
| `utterance` | integer ≥ 0 | No | `12` `optional uint64` | Integer \>= 0; does not decrease. TD-F2, TD-5, TD-6. |
| `config_id` | string or null | No | `13` `optional string` | Content id of the trust configuration; string or null. TD-F2. |
| `input` | object | No | `14` `Struct` | Reference to the input. A JSON object (TD-F2); recommended keys: table 6.1.1 (informative). INT-S10, CTL-S8. |
| `latency_s` | number ≥ 0 | No | `15` `optional double` | Computation time of the decision, seconds; \>= 0. TD-F2. |
| `declaration` | object | No | `16` `Struct` | Result of the declaration check (DCL-5, DCL-6). A JSON object (TD-F2); recommended keys and types: table 6.1.2 (informative; consumers MUST NOT rely on them for safety). |
| `reason` | string | No | `17` `optional string` | Short reason code or text, no personal content. SEC-5. |
| `t` | number | No (profile `control` only) | `18` `optional double` | Time of a control decision, seconds (7.4.5). On other profiles a custom key (PRF-5; NTS 1.0 RC4). |
| `complete` | boolean | No (profile `text` only) | `19` `optional bool` | true: the COMMIT covers the whole top candidate; false: only a prefix. TD-F2, TD-16. |
| `n_words_committed` | integer ≥ 0 | No (profile `text` only) | `20` `optional uint64` | Number of words committed from the start of the top candidate; integer \>= 0. TD-F2, TD-16. |
| `n_words_top1` | integer ≥ 0 | No (profile `text` only) | `21` `optional uint64` | Number of words of the top candidate before the trust layer selects a prefix; integer \>= 0. TD-F2, TD-16. |
| `unit` | integer ≥ 0 | No (profile `intent` only) | `40` `optional uint64` | Decision unit; integer \>= 0. INT-T1, INT-T4. |
| `intent` | string | No (profile `intent` only) | `41` `optional string` | The committed intent (COMMIT). INT-T3. |
| `offered` | list of: string | No (profile `intent` only) | `42` `repeated string` | The offered intents (OFFER). INT-T3. |
| `risk_class` | enum [RiskClass](enumerations.md#riskclass) or null | No (profile `intent` only) | `43` `optional RiskClass` | Risk class of a COMMIT; null on other actions. INT-T3, INT-S3. |
| `threshold` | number in [0, 1] or null | No (profile `intent` only) | `44` `optional double` | Commit threshold of the class; number in [0, 1] or null. INT-S3. |
| `role` | enum [IntentRole](enumerations.md#intentrole) or null | No (profile `intent` only) | `45` `optional IntentRole` | Role of the intent; JSON null if none. INT-S1. |
| `confirm_required` | boolean | No (profile `intent` only) | `46` `optional bool` | true: an arm of an irreversible intent (7.3.1). INT-S4. |
| `confirmation_of` | integer ≥ 0 | No (profile `intent` only) | `47` `optional uint64` | The unit of the armed OFFER that this COMMIT executes. INT-S4. |
| `confirmed_via` | enum [ConfirmedVia](enumerations.md#confirmedvia) | No (profile `intent` only) | `48` `optional ConfirmedVia` | INT-S4. |
| `undo_of` | integer ≥ 0 | No (profile `intent` only) | `49` `optional uint64` | The unit of the COMMIT that this undo reverses. INT-S5. |
| `pending_cleared` | string | No (profile `intent` only) | `50` `optional string` | Why an armed intent was dropped. |
| `vocab_id` | string | No (profile `intent` only) | `51` `optional string` | Intent vocabulary id. INT-S10. |
| `tick` | integer ≥ 0 | No (profile `control` only) | `60` `optional uint64` | The input tick; integer \>= 0. CTL-T1, CTL-T5. |
| `state` | enum [ControlState](enumerations.md#controlstate) | No (profile `control` only) | `61` `optional ControlState` | CTL-T3. |
| `velocity` | list of: number (1–3 items) | No (profile `control` only) | `62` `repeated double` | Commanded velocity, 1-3 finite numbers. CTL-T4, CTL-T6, CTL-S1, CTL-S3. |
| `raw` | list of: number | No (profile `control` only) | `63` `repeated double` | Decoder output before the gate, one value per axis. CTL-S6, CTL-S8. |
| `gain` | number in [0, 1] | No (profile `control` only) | `64` `optional double` | In [0, 1]. CTL-T4, CTL-S1. |
| `units` | string | No (profile `control` only) | `65` `optional string` | Units of velocity. CTL-T4. |
| `v_max` | number > 0 | No (profile `control` only) | `66` `optional double` | Speed limit; \> 0. CTL-T4, CTL-S3. |
| `ttl_s` | number > 0 | No (profile `control` only) | `67` `optional double` | Time to live of the command, seconds; \> 0. CTL-T4, CTL-T6, CTL-S4. |
| `engagement` | integer ≥ 0 | No (profile `control` only) | `68` `optional uint64` | Engagement counter; integer \>= 0. CTL-T4, CTL-S5, CTL-S7. |
| `radius` | number ≥ 0 | No (profile `control` only) | `69` `optional double` | Conformal radius; \>= 0. CTL-S6. |
| `level` | number in (0, 1) | No (profile `control` only) | `70` `optional double` | Conformal level; in (0, 1). CTL-S6. |
| `authority` | number in [0, 1] | No (profile `control` only) | `71` `optional double` | Decoder share of the commanded velocity; in [0, 1]. CTL-S5. |
| `reasons` | list of: string | No (profile `control` only) | `72` `repeated string` | Reason codes: an open list (registry 12.3). Any string is valid; an unknown code is never read as "ok" (CTL-T9). CTL-S2, CTL-S8. |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:TrustDecision -->

## 8. Binding extension events

### Gap

A gap in an LSL frames stream. Only the LSL binding sends it. It is not an event of the core.

<!-- BEGIN GENERATED message:Gap (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Gap` in `core.proto` · JSON `"type"`: `"gap"` · Spec: [8.2.6](../nts-1.0-rc5.md#826-gaps-loss-and-the-decisions-stream)

| Field | Type | Required | Proto | Description |
|---|---|---|---|---|
| `t_start` | number | No | `1` `optional double` | Time of the last frame before the gap, seconds. |
| `t_end` | number | No | `2` `optional double` | Time of the first frame after the gap, seconds. |
| `missing_frames` | integer ≥ 0 or null | No | `3` `optional uint32` | Number of missing frames; null if the stream has no nominal rate. |
| `stream` | string | No | `4` `optional string` | Name of the LSL stream. Never a host name (LSL-C3). |
| *[Binding](#binding) fields* | — | No | `1000` `binding` | The fields of [Binding](#binding) are keys of this object. |
| *other keys* | any JSON value | No | `2047` `ext` | Custom keys and keys of a later minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |
<!-- END GENERATED message:Gap -->
