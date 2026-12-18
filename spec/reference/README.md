# NTS reference

The reference tables of NeuralTextStream (NTS) 1.0: every message, field, enumeration and semantic-convention key, in one place.

**Status:** Informative. It belongs to [NTS 1.0 RC4](../nts-1.0-rc4.md) (draft for public comment). The tables are generated from the machine-readable sources. The prose is written by hand.

## What this reference is

The NTS specification has rules (MUST, SHOULD, MAY) with rule ids such as `HDR-6`. This reference does not add rules. It lists the parts that the rules talk about:

- [Data model](data-model.md): every message of the protobuf schema and its fields. One message is one event type or one object inside an event.
- [Enumerations](enumerations.md): every closed list of values, with its JSON string and its proto number.
- [Semantic conventions](semantic-conventions.md): every key of the registry, with its type, unit, requirement level and stability.

Use it to look up a name. Use the [specification](../nts-1.0-rc4.md) to learn what a producer or a consumer must do.

## How the specification is organised

The NTS documents follow three models. The C standard gives the normative structure (scope, terms, conformance, numbered clauses, annexes). The Python documentation separates the reference from the tutorials and the how-to guides. The OpenTelemetry specification separates the data model, the semantic conventions and the protocol, and keeps a machine-readable source for each.

| Part | What it holds | Normative | Model | Where |
|---|---|---|---|---|
| Specification | Rules with rule ids, in numbered sections and appendices | Yes | C standard (clauses and annexes) | [nts-1.0-rc4.md](../nts-1.0-rc4.md) |
| Reference | One table per message, enumeration and key group (this folder) | No | Python library reference; OpenTelemetry semantic-convention pages | [reference/](README.md) |
| Machine-readable sources | Protobuf schema, generated JSON Schema, semantic-convention registry (YAML) | Registry: yes, for key names, types and values. Proto files and JSON Schema: no (informative draft; a decision before 1.0 Stable) | `opentelemetry-proto`; OpenTelemetry semantic-convention YAML | [proto/](../proto/), [schemas/](../schemas/), [semconv/](../semconv/) |
| Proposals | Enhancement proposals (FEPs) | No (until accepted) | Python PEPs; OpenTelemetry OTEPs | [feps/](../feps/) |
| Conformance | Test vectors, the conformance kit, levels | Yes, through the rules that they test | OpenTelemetry compliance matrix | [conformance/](../conformance/) |
| Guides | How to use NTS as a producer or a consumer | No | Python tutorials and how-to guides | [docs/](../../docs/README.md) |

**If two parts disagree:** the specification text wins for rules, field names, types and enumeration values. The registry wins for key names, types, value lists and validators (rule MET-10). The proto files and the JSON Schema are an informative draft (see [proto/README.md](../proto/README.md)): if they differ from the specification text, the specification text wins. If the proto files become normative is not decided yet; the decision comes before NTS 1.0 Stable ([release checklist](../release-1.0-rc-checklist.md)). The tables on these pages are generated from the proto files, and the check below makes the proto files, the registry and the specification text agree, so a difference is a bug. Report it with an issue.

## Contents

### Messages

<!-- BEGIN GENERATED summary:messages (tools/spec/specdocs.py; do not edit) -->
| Message | JSON `type` | Proto file | Spec |
|---|---|---|---|
| [Event](data-model.md#event) | — | `event.proto` | [12.1](../nts-1.0-rc5.md#121-event-types-policy-spec) |
| [UnknownEvent](data-model.md#unknownevent) | — | `event.proto` | [11.4](../nts-1.0-rc5.md#114-extension-rules) |
| [Header](data-model.md#header) | `header` | `core.proto` | [3.1](../nts-1.0-rc5.md#31-header-fields) |
| [Frame](data-model.md#frame) | `frame` | `core.proto` | [4.2](../nts-1.0-rc5.md#42-frame) |
| [SegmentEnd](data-model.md#segmentend) | `segment_end` | `core.proto` | [4.3](../nts-1.0-rc5.md#43-segment_end) |
| [End](data-model.md#end) | `end` | `core.proto` | [4.4](../nts-1.0-rc5.md#44-end-and-stream-boundaries) |
| [SignalQuality](data-model.md#signalquality) | `signal_quality` | `core.proto` | [4.5](../nts-1.0-rc5.md#45-signal_quality) |
| [Decision](data-model.md#decision) | `decision` | `core.proto` | [4.6](../nts-1.0-rc5.md#46-decision-and-score_semantics) |
| [Gap](data-model.md#gap) | `gap` | `core.proto` | [8.2.6](../nts-1.0-rc5.md#826-gaps-loss-and-the-decisions-stream) |
| [Timing](data-model.md#timing) | — | `common.proto` | [5.2](../nts-1.0-rc5.md#52-latency-fields) |
| [Binding](data-model.md#binding) | — | `common.proto` | [8.2](../nts-1.0-rc5.md#82-lsl-binding-nts-lsl01-proposed-stable) |
| [Hypothesis](data-model.md#hypothesis) | `hypothesis` | `text.proto` | [4.7](../nts-1.0-rc5.md#47-hypothesis-text-profile) |
| [NBestItem](data-model.md#nbestitem) | — | `text.proto` | [4.7.2](../nts-1.0-rc5.md#472-evidence-fields-on-n-best-items) |
| [Span](data-model.md#span) | — | `text.proto` | [4.7](../nts-1.0-rc5.md#47-hypothesis-text-profile) |
| [DecodeDeclaration](data-model.md#decodedeclaration) | — | `text.proto` | [4.7.3](../nts-1.0-rc5.md#473-decode_declaration) |
| [IntentDeclaration](data-model.md#intentdeclaration) | — | `intent.proto` | [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header) |
| [IntentSpec](data-model.md#intentspec) | — | `intent.proto` | [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header) |
| [Intent](data-model.md#intent) | `intent` | `intent.proto` | [7.3.3](../nts-1.0-rc5.md#733-intent-event) |
| [IntentCandidate](data-model.md#intentcandidate) | — | `intent.proto` | [7.3.3](../nts-1.0-rc5.md#733-intent-event) |
| [IntentFeedback](data-model.md#intentfeedback) | `intent_feedback` | `intent.proto` | [7.3.4](../nts-1.0-rc5.md#734-intent_feedback-event) |
| [ControlDeclaration](data-model.md#controldeclaration) | — | `control.proto` | [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header) |
| [Control](data-model.md#control) | `control` | `control.proto` | [7.4.3](../nts-1.0-rc5.md#743-control-event) |
| [ControlEnable](data-model.md#controlenable) | `control_enable` | `control.proto` | [7.4.4](../nts-1.0-rc5.md#744-control_enable-event) |
| [Pointer](data-model.md#pointer) | `pointer` | `control.proto` | [4.8](../nts-1.0-rc5.md#48-pointer-control-profile-v01-form) |
| [TrustDecision](data-model.md#trustdecision) | `trust_decision` | `trust.proto` | [6.1](../nts-1.0-rc5.md#61-the-trust_decision-event) |
<!-- END GENERATED summary:messages -->

### Enumerations

<!-- BEGIN GENERATED summary:enums (tools/spec/specdocs.py; do not edit) -->
| Enumeration | Values | Spec |
|---|---|---|
| [VocabType](enumerations.md#vocabtype) | `char`, `key`, `word`, `phoneme`, `command`, `other` | [3.2](../nts-1.0-rc5.md#32-vocab_type-values) |
| [ClockDomain](enumerations.md#clockdomain) | `lsl`, `unix`, `monotonic`, `trial`, `other` | [5.3](../nts-1.0-rc5.md#53-clock-domains) |
| [SegmentUnit](enumerations.md#segmentunit) | `utterance`, `word`, `trial` | [4.3](../nts-1.0-rc5.md#43-segment_end) |
| [SignalQualityUnit](enumerations.md#signalqualityunit) | `index`, `snr_db`, `impedance_ohm`, `other` | [4.5](../nts-1.0-rc5.md#45-signal_quality) |
| [ScoreSemantics](enumerations.md#scoresemantics) | `calibrated_prob`, `uncalibrated_prob`, `power`, `strength`, `none` | [4.6](../nts-1.0-rc5.md#46-decision-and-score_semantics) |
| [PointerMode](enumerations.md#pointermode) | `relative`, `absolute` | [4.8](../nts-1.0-rc5.md#48-pointer-control-profile-v01-form) |
| [Action](enumerations.md#action) | `COMMIT`, `OFFER`, `ASK`, `ABSTAIN`, `OFFER_WORDS` | [6.1](../nts-1.0-rc5.md#61-the-trust_decision-event) |
| [Profile](enumerations.md#profile) | `text`, `intent`, `control` | [7.1](../nts-1.0-rc5.md#71-profile-model) |
| [RiskClass](enumerations.md#riskclass) | `safe`, `undoable`, `irreversible` | [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header) |
| [IntentRole](enumerations.md#intentrole) | `action`, `null`, `confirm`, `cancel`, `undo` | [7.3.2](../nts-1.0-rc5.md#732-intent_declaration-header) |
| [FeedbackOutcome](enumerations.md#feedbackoutcome) | `confirmed`, `cancelled`, `selected`, `undone`, `correct`, `wrong` | [7.3.4](../nts-1.0-rc5.md#734-intent_feedback-event) |
| [ConfirmedVia](enumerations.md#confirmedvia) | `intent`, `feedback` | [7.3.5](../nts-1.0-rc5.md#735-intent-trust_decision) |
| [ControlQuantity](enumerations.md#controlquantity) | `velocity`, `position` | [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header) |
| [ControlFrame](enumerations.md#controlframe) | `screen`, `workspace` | [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header) |
| [Uncertainty](enumerations.md#uncertainty) | `none`, `std` | [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header) |
| [ControlUnits](enumerations.md#controlunits) | `norm/s`, `px/s`, `mm/s`, `m/s`, `deg/s`, `norm`, `px`, `mm`, `m`, `deg` | [7.4.2](../nts-1.0-rc5.md#742-control_declaration-header) |
| [ControlSource](enumerations.md#controlsource) | `decoder`, `human` | [7.4.3](../nts-1.0-rc5.md#743-control-event) |
| [EnableSource](enumerations.md#enablesource) | `switch`, `caregiver`, `ui`, `voice`, `eye-tracker`, `watchdog`, `other` | [7.4.4](../nts-1.0-rc5.md#744-control_enable-event) |
| [ControlState](enumerations.md#controlstate) | `act`, `attenuate`, `hold`, `stop` | [7.4.5](../nts-1.0-rc5.md#745-control-trust_decision) |
<!-- END GENERATED summary:enums -->

### Semantic-convention groups

<!-- BEGIN GENERATED summary:semconv (tools/spec/specdocs.py; do not edit) -->
| Group | Container | Keys |
|---|---|---|
| [device](semantic-conventions.md#device) | `header.meta` | 6 |
| [decoder](semantic-conventions.md#decoder) | `header.meta` | 7 |
| [adapter](semantic-conventions.md#adapter) | `header.meta` | 2 |
| [stream](semantic-conventions.md#stream) | `header.meta` | 1 |
| [lm](semantic-conventions.md#lm) | `header.meta` | 1 |
| [user](semantic-conventions.md#user) | `header.meta` | 1 |
| [session](semantic-conventions.md#session) | `header.meta` | 1 |
| [subject](semantic-conventions.md#subject) | `header.meta` | 1 |
| [calibration](semantic-conventions.md#calibration) | `header.meta` | 1 |
| [data](semantic-conventions.md#data) | `header.meta` | 3 |
| [consent](semantic-conventions.md#consent) | `header.meta` | 1 |
| [language](semantic-conventions.md#language-flat-key) | `header.meta` | 1 |
| [emg](semantic-conventions.md#emg) | `header.meta` | 2 |
| [meg](semantic-conventions.md#meg) | `header.meta` | 1 |
| [implant](semantic-conventions.md#implant) | `header.meta` | 5 |
| [trust_decision.input](semantic-conventions.md#trust_decisioninput) | `trust_decision.input` | 19 |
| [trust_decision.declaration](semantic-conventions.md#trust_decisiondeclaration) | `trust_decision.declaration` | 5 |
| [trust_decision](semantic-conventions.md#trust_decision) | `trust_decision` | 3 |
<!-- END GENERATED summary:semconv -->

## How the pages are made

Each page has prose and generated regions. A generated region starts and ends with an HTML comment:

```markdown
<!-- BEGIN GENERATED message:Header (tools/spec/specdocs.py; do not edit) -->
| Field | Type | Required | Proto | Description |
...
<!-- END GENERATED message:Header -->
```

The generator rewrites only the text between the two comments. Write the prose before the region, in the same section. Do not edit a region by hand: the next run replaces it.

| Region | Source |
|---|---|
| `message:<Name>` | The message in [`proto/neuraltextstream/v1/`](../proto/neuraltextstream/v1/). The description column is the doc comment of each field. |
| `enum:<Name>` | The enumeration in the proto files; the safe fallback comes from the specification, section 12.3. |
| `semconv:<container>[/<namespace>]` | The registry in [`semconv/`](../semconv/) (`manifest.yaml` and `attributes/*.yaml`). |
| `summary:*` | All of the above. |

Commands (Python 3.10 or later; the semantic-convention part needs PyYAML):

```bash
python tools/spec/specdocs.py            # fill the generated regions of spec/reference/*.md
python tools/spec/specdocs.py --check    # all agreement checks; exit 1 on an error
```

The CI job `semconv` runs the check with `--require-semconv`, and the test file `tests/test_spec_docs.py` tests it.

## What the check compares

| Check | It fails when |
|---|---|
| docs | A message, a field or an enumeration of the proto files has no doc comment. |
| prose | A proto field or an enumeration value is not named in the specification section that defines it. A field table of the specification gives another type, "required" or "null" than the proto file. A row of the registries 12.1, 12.2 or 12.3 lists other values than the proto files. |
| semconv | A key of a reserved namespace in the prose (the specification, `docs/semconv.md`, these pages) is not in the registry. A registry key is not named in the specification. The key tables of the specification disagree with the registry. |
| regions | A message, an enumeration or a registry group has no region, or has two. A region has no prose before it. A region is not up to date. A page shows an internal project code. |

## How to change the reference

1. Change the source first: the specification (through a [FEP](../feps/0000-template.md)), then the proto file or the registry YAML.
2. Run `python tools/spec/specdocs.py`. A new message, enumeration or key group gets a stub section at the end of its page.
3. Move the stub to its place and replace the placeholder sentence with one or two sentences of prose.
4. Run `python tools/spec/specdocs.py --check`.
