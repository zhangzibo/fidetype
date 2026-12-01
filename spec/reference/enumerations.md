# NTS enumerations reference

Every closed list of values in NTS, with its JSON string, its proto name and number, and what a consumer does with an unknown value.

**Status:** Informative. It belongs to [NTS 1.0 RC4](../nts-1.0-rc4.md) (draft for public comment). The tables are generated from [`proto/neuraltextstream/v1/`](../proto/neuraltextstream/v1/) and from the registries in section 12 of the specification. Overview: [reference/](README.md).

## How to read the tables

- In the JSON forms, a value is the string in the column "JSON value". In the binary form, it is the number.
- Value 0 (`..._UNSPECIFIED`) has no JSON form. It is never valid.
- In data of a version that the consumer implements, an unknown value is an error (rule VER-7). In data of a newer minor version, the consumer accepts it and uses the safe fallback under the table (rules VER-8, VER-10).
- A new value comes only with a new spec version (registry policy "Spec"), or through a FEP for the profile names.

## 1. Core

### VocabType

The kind of token in `vocab`. It describes the meaning of the tokens, not their spelling.

<!-- BEGIN GENERATED enum:VocabType (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.VocabType` in `core.proto` · Spec: [3.2](../nts-1.0-rc4.md#32-vocab_type-values) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `VOCAB_TYPE_UNSPECIFIED` | 0 |
| `char` | `VOCAB_TYPE_CHAR` | 1 |
| `key` | `VOCAB_TYPE_KEY` | 2 |
| `word` | `VOCAB_TYPE_WORD` | 3 |
| `phoneme` | `VOCAB_TYPE_PHONEME` | 4 |
| `command` | `VOCAB_TYPE_COMMAND` | 5 |
| `other` | `VOCAB_TYPE_OTHER` | 6 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Read as `other`. A consumer MUST NOT turn the tokens into typed text unless it knows the vocabulary (for example by `vocab_id`). INT-D5 does not apply.
<!-- END GENERATED enum:VocabType -->

### ClockDomain

The clock of all times in a stream. A consumer compares times only within one clock domain.

<!-- BEGIN GENERATED enum:ClockDomain (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ClockDomain` in `core.proto` · Spec: [5.3](../nts-1.0-rc4.md#53-clock-domains) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CLOCK_DOMAIN_UNSPECIFIED` | 0 |
| `lsl` | `CLOCK_DOMAIN_LSL` | 1 |
| `unix` | `CLOCK_DOMAIN_UNIX` | 2 |
| `monotonic` | `CLOCK_DOMAIN_MONOTONIC` | 3 |
| `trial` | `CLOCK_DOMAIN_TRIAL` | 4 |
| `other` | `CLOCK_DOMAIN_OTHER` | 5 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Read as `other`: do not compare the times with times of another clock.
<!-- END GENERATED enum:ClockDomain -->

### SegmentUnit

The unit of a segment that a `segment_end` closes.

<!-- BEGIN GENERATED enum:SegmentUnit (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.SegmentUnit` in `core.proto` · Spec: [4.3](../nts-1.0-rc4.md#43-segment_end) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `SEGMENT_UNIT_UNSPECIFIED` | 0 |
| `utterance` | `SEGMENT_UNIT_UTTERANCE` | 1 |
| `word` | `SEGMENT_UNIT_WORD` | 2 |
| `trial` | `SEGMENT_UNIT_TRIAL` | 3 |

Unknown value in data of a newer minor version (safe fallback, 12.3): A boundary as any other (SEG-2).
<!-- END GENERATED enum:SegmentUnit -->

### SignalQualityUnit

The unit of a `signal_quality` value.

<!-- BEGIN GENERATED enum:SignalQualityUnit (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.SignalQualityUnit` in `core.proto` · Spec: [4.5](../nts-1.0-rc4.md#45-signal_quality) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `SIGNAL_QUALITY_UNIT_UNSPECIFIED` | 0 |
| `index` | `SIGNAL_QUALITY_UNIT_INDEX` | 1 |
| `snr_db` | `SIGNAL_QUALITY_UNIT_SNR_DB` | 2 |
| `impedance_ohm` | `SIGNAL_QUALITY_UNIT_IMPEDANCE_OHM` | 3 |
| `other` | `SIGNAL_QUALITY_UNIT_OTHER` | 4 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Read as `other`: never evidence of good signal.
<!-- END GENERATED enum:SignalQualityUnit -->

### ScoreSemantics

What a score means. A consumer treats a score as a probability only for the two probability values (rule DEC-1).

<!-- BEGIN GENERATED enum:ScoreSemantics (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ScoreSemantics` in `common.proto` · Spec: [4.6](../nts-1.0-rc4.md#46-decision-and-score_semantics) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `SCORE_SEMANTICS_UNSPECIFIED` | 0 |  |
| `calibrated_prob` | `SCORE_SEMANTICS_CALIBRATED_PROB` | 1 | Probability in [0, 1], calibrated on held-out data. |
| `uncalibrated_prob` | `SCORE_SEMANTICS_UNCALIBRATED_PROB` | 2 | Probability in [0, 1], not calibrated. |
| `power` | `SCORE_SEMANTICS_POWER` | 3 | Non-negative magnitude, not a probability. |
| `strength` | `SCORE_SEMANTICS_STRENGTH` | 4 | Ordinal strength on a fixed scale. |
| `none` | `SCORE_SEMANTICS_NONE` | 5 | No score. |

Unknown value in data of a newer minor version (safe fallback, 12.3): The score is not a probability (DEC-1); INT-S2 applies as for `none`.
<!-- END GENERATED enum:ScoreSemantics -->

## 2. Trust decisions

### Action

The action of a trust decision. The intent and control profiles use a subset.

<!-- BEGIN GENERATED enum:Action (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Action` in `trust.proto` · Spec: [6.1](../nts-1.0-rc4.md#61-the-trust_decision-event) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `ACTION_UNSPECIFIED` | 0 |
| `COMMIT` | `ACTION_COMMIT` | 1 |
| `OFFER` | `ACTION_OFFER` | 2 |
| `ASK` | `ACTION_ASK` | 3 |
| `ABSTAIN` | `ACTION_ABSTAIN` | 4 |
| `OFFER_WORDS` | `ACTION_OFFER_WORDS` | 5 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Non-acting, as `ABSTAIN` (no commit, no actuation, zero velocity, no candidate shown); counts for `seq`.
<!-- END GENERATED enum:Action -->

### Profile

The output profile of a decision. An absent `profile` means `text`.

<!-- BEGIN GENERATED enum:Profile (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Profile` in `trust.proto` · Spec: [7.1](../nts-1.0-rc4.md#71-profile-model) · Registry: [12.2](../nts-1.0-rc4.md#122-profile-names-policy-fep)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `PROFILE_UNSPECIFIED` | 0 |  |
| `text` | `PROFILE_TEXT` | 1 | Default when the key is absent. |
| `intent` | `PROFILE_INTENT` | 2 |  |
| `control` | `PROFILE_CONTROL` | 3 |  |

Unknown value in data of a newer minor version (safe fallback, 12.2): Never acted on (PRF-4).
<!-- END GENERATED enum:Profile -->

## 3. Intent profile

### RiskClass

The risk class of an intent, from the producer. A consumer can raise it but never lower it.

<!-- BEGIN GENERATED enum:RiskClass (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.RiskClass` in `intent.proto` · Spec: [7.3.2](../nts-1.0-rc4.md#732-intent_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `RISK_CLASS_UNSPECIFIED` | 0 |  |
| `safe` | `RISK_CLASS_SAFE` | 1 | A wrong action costs little. |
| `undoable` | `RISK_CLASS_UNDOABLE` | 2 | A wrong action can be reversed by undo. |
| `irreversible` | `RISK_CLASS_IRREVERSIBLE` | 3 | A wrong action cannot be reversed. INT-S4. |

Unknown value in data of a newer minor version (safe fallback, 12.3): Declared `risk`: treated as `irreversible`. Decision `risk_class`: the COMMIT is not actuated.
<!-- END GENERATED enum:RiskClass -->

### IntentRole

The role of an intent. The role `null` means "no intent": a trust layer never commits it.

<!-- BEGIN GENERATED enum:IntentRole (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.IntentRole` in `intent.proto` · Spec: [7.3.2](../nts-1.0-rc4.md#732-intent_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `INTENT_ROLE_UNSPECIFIED` | 0 |  |
| `action` | `INTENT_ROLE_ACTION` | 1 |  |
| `null` | `INTENT_ROLE_NULL` | 2 | The rest intent. Note: the JSON string "null", not JSON null. |
| `confirm` | `INTENT_ROLE_CONFIRM` | 3 |  |
| `cancel` | `INTENT_ROLE_CANCEL` | 4 |  |
| `undo` | `INTENT_ROLE_UNDO` | 5 |  |

Unknown value in data of a newer minor version (safe fallback, 12.3): As `null` for acting: never committed, never a confirm, cancel or undo. A COMMIT that carries it is not actuated.
<!-- END GENERATED enum:IntentRole -->

### FeedbackOutcome

The outcome that an `intent_feedback` event reports.

<!-- BEGIN GENERATED enum:FeedbackOutcome (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.FeedbackOutcome` in `intent.proto` · Spec: [7.3.4](../nts-1.0-rc4.md#734-intent_feedback-event) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `FEEDBACK_OUTCOME_UNSPECIFIED` | 0 |
| `confirmed` | `FEEDBACK_OUTCOME_CONFIRMED` | 1 |
| `cancelled` | `FEEDBACK_OUTCOME_CANCELLED` | 2 |
| `selected` | `FEEDBACK_OUTCOME_SELECTED` | 3 |
| `undone` | `FEEDBACK_OUTCOME_UNDONE` | 4 |
| `correct` | `FEEDBACK_OUTCOME_CORRECT` | 5 |
| `wrong` | `FEEDBACK_OUTCOME_WRONG` | 6 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Never confirms, selects, undoes or labels; drops an armed intent as `cancelled`.
<!-- END GENERATED enum:FeedbackOutcome -->

### ConfirmedVia

How the user confirmed an irreversible intent before the trust layer committed it.

<!-- BEGIN GENERATED enum:ConfirmedVia (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ConfirmedVia` in `trust.proto` · Spec: [7.3.5](../nts-1.0-rc4.md#735-intent-trust_decision) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CONFIRMED_VIA_UNSPECIFIED` | 0 |
| `intent` | `CONFIRMED_VIA_INTENT` | 1 |
| `feedback` | `CONFIRMED_VIA_FEEDBACK` | 2 |

Unknown value in data of a newer minor version (safe fallback, 12.3): The COMMIT is not actuated.
<!-- END GENERATED enum:ConfirmedVia -->

## 4. Control profile

### ControlQuantity

What the values of a `control` event are: a velocity or a position.

<!-- BEGIN GENERATED enum:ControlQuantity (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlQuantity` in `control.proto` · Spec: [7.4.2](../nts-1.0-rc4.md#742-control_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CONTROL_QUANTITY_UNSPECIFIED` | 0 |
| `velocity` | `CONTROL_QUANTITY_VELOCITY` | 1 |
| `position` | `CONTROL_QUANTITY_POSITION` | 2 |

Unknown value in data of a newer minor version (safe fallback, 12.3): No motion on the stream.
<!-- END GENERATED enum:ControlQuantity -->

### ControlUnits

The units of the control values. The units must fit the quantity: the first five are velocities, the last five are positions.

<!-- BEGIN GENERATED enum:ControlUnits (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlUnits` in `control.proto` · Spec: [7.4.2](../nts-1.0-rc4.md#742-control_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CONTROL_UNITS_UNSPECIFIED` | 0 |
| `norm/s` | `CONTROL_UNITS_NORM_PER_S` | 1 |
| `px/s` | `CONTROL_UNITS_PX_PER_S` | 2 |
| `mm/s` | `CONTROL_UNITS_MM_PER_S` | 3 |
| `m/s` | `CONTROL_UNITS_M_PER_S` | 4 |
| `deg/s` | `CONTROL_UNITS_DEG_PER_S` | 5 |
| `norm` | `CONTROL_UNITS_NORM` | 6 |
| `px` | `CONTROL_UNITS_PX` | 7 |
| `mm` | `CONTROL_UNITS_MM` | 8 |
| `m` | `CONTROL_UNITS_M` | 9 |
| `deg` | `CONTROL_UNITS_DEG` | 10 |

Unknown value in data of a newer minor version (safe fallback, 12.3): No motion on the stream.
<!-- END GENERATED enum:ControlUnits -->

### ControlFrame

The coordinate frame of the control values.

<!-- BEGIN GENERATED enum:ControlFrame (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlFrame` in `control.proto` · Spec: [7.4.2](../nts-1.0-rc4.md#742-control_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `CONTROL_FRAME_UNSPECIFIED` | 0 |  |
| `screen` | `CONTROL_FRAME_SCREEN` | 1 | x right, y down, origin top-left. |
| `workspace` | `CONTROL_FRAME_WORKSPACE` | 2 | x right, y up, z towards the user; the producer documents the origin. |

Unknown value in data of a newer minor version (safe fallback, 12.3): No motion on the stream.
<!-- END GENERATED enum:ControlFrame -->

### Uncertainty

The kind of uncertainty that the control events carry.

<!-- BEGIN GENERATED enum:Uncertainty (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.Uncertainty` in `control.proto` · Spec: [7.4.2](../nts-1.0-rc4.md#742-control_declaration-header) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `UNCERTAINTY_UNSPECIFIED` | 0 |
| `none` | `UNCERTAINTY_NONE` | 1 |
| `std` | `UNCERTAINTY_STD` | 2 |

Unknown value in data of a newer minor version (safe fallback, 12.3): No motion on the stream.
<!-- END GENERATED enum:Uncertainty -->

### ControlSource

Who made a `control` event: the decoder or a human.

<!-- BEGIN GENERATED enum:ControlSource (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlSource` in `control.proto` · Spec: [7.4.3](../nts-1.0-rc4.md#743-control-event) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CONTROL_SOURCE_UNSPECIFIED` | 0 |
| `decoder` | `CONTROL_SOURCE_DECODER` | 1 |
| `human` | `CONTROL_SOURCE_HUMAN` | 2 |

Unknown value in data of a newer minor version (safe fallback, 12.3): The event moves nothing.
<!-- END GENERATED enum:ControlSource -->

### EnableSource

The channel that sent a `control_enable` event. It names a channel, never a person.

<!-- BEGIN GENERATED enum:EnableSource (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.EnableSource` in `control.proto` · Spec: [7.4.4](../nts-1.0-rc4.md#744-control_enable-event) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `ENABLE_SOURCE_UNSPECIFIED` | 0 |
| `switch` | `ENABLE_SOURCE_SWITCH` | 1 |
| `caregiver` | `ENABLE_SOURCE_CAREGIVER` | 2 |
| `ui` | `ENABLE_SOURCE_UI` | 3 |
| `voice` | `ENABLE_SOURCE_VOICE` | 4 |
| `eye-tracker` | `ENABLE_SOURCE_EYE_TRACKER` | 5 |
| `watchdog` | `ENABLE_SOURCE_WATCHDOG` | 6 |
| `other` | `ENABLE_SOURCE_OTHER` | 7 |

Unknown value in data of a newer minor version (safe fallback, 12.3): `enabled = false` is a stop; `enabled = true` is not an engage.
<!-- END GENERATED enum:EnableSource -->

### ControlState

The state of a control decision. It must fit the action.

<!-- BEGIN GENERATED enum:ControlState (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.ControlState` in `trust.proto` · Spec: [7.4.5](../nts-1.0-rc4.md#745-control-trust_decision) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number |
|---|---|---|
| — (never valid) | `CONTROL_STATE_UNSPECIFIED` | 0 |
| `act` | `CONTROL_STATE_ACT` | 1 |
| `attenuate` | `CONTROL_STATE_ATTENUATE` | 2 |
| `hold` | `CONTROL_STATE_HOLD` | 3 |
| `stop` | `CONTROL_STATE_STOP` | 4 |

Unknown value in data of a newer minor version (safe fallback, 12.3): Zero velocity; not engaged for CTL-S7 until a known state.
<!-- END GENERATED enum:ControlState -->

### PointerMode

The mode of a `pointer` event: a change since the last event, or a position.

<!-- BEGIN GENERATED enum:PointerMode (tools/spec/specdocs.py; do not edit) -->
Proto: `neuraltextstream.v1.PointerMode` in `control.proto` · Spec: [4.8](../nts-1.0-rc4.md#48-pointer-control-profile-v01-form) · Registry: [12.3](../nts-1.0-rc4.md#123-enumerations-policy-spec)

| JSON value | Proto name | Number | Description |
|---|---|---|---|
| — (never valid) | `POINTER_MODE_UNSPECIFIED` | 0 |  |
| `relative` | `POINTER_MODE_RELATIVE` | 1 | Change since the last event. |
| `absolute` | `POINTER_MODE_ABSOLUTE` | 2 | Position normalised to [0, 1]. |

Unknown value in data of a newer minor version (safe fallback, 12.3): The event moves nothing.
<!-- END GENERATED enum:PointerMode -->
