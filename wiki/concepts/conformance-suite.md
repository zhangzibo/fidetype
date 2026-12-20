---
title: NeuralTextStream conformance suite
type: concept
tags: [spec, neuraltextstream, conformance, testing, standard, adapters, provenance]
sources: [brain-to-text-25-copytask, toronto-semg-typing]
updated: 2026-11-18
---

> **User doc (canonical):** [Conformance](../../docs/conformance.md). This page keeps the research notes.

# NeuralTextStream conformance suite

## What it is
The **conformance suite** tests whether an implementation follows the [NeuralTextStream v0.1 spec](../../spec/neuraltextstream-v0.1.md). It has two parts:

- **Producer checks.** Is a stream that an adapter or a decoder emits valid? The suite runs every check on the stream and reports the highest **level** that the stream reaches.
- **Consumer checks.** Does a reader accept the valid streams and reject the invalid ones? The suite has **61 golden test vectors** with expected outcomes (52 for v0.1, plus V53-V61 for NTS 1.0 RC2 header versions and GEN-5).

Every check cites the spec clause that it tests. It is our own code (Apache-2.0): `src/fidetype/conformance/`. The golden vectors are committed in [`spec/conformance/v0.1/`](../../spec/conformance/v0.1/) (`manifest.json` plus small synthetic `.npz` and `.jsonl` files). This is task M5-10. It is the first step of roadmap phase P7 ([roadmap](../questions/roadmap-standard.md)).

## Levels
The levels are cumulative. A stream reaches a level only if it also reaches all lower levels.

| Level | Meaning | What it checks (spec clauses) |
|---|---|---|
| **core** | The stream is valid. A consumer MUST accept it. | All MUST rules: structure (5.1), values and normalisation (5.2), NPZ form (6.1), JSON Lines form (6.2), sparse frames (3.3), types of the defined `meta` keys (4.1, 4.2), `decoder.lookahead_s` = `latency` (4.2), Development events (3.5–3.9). Heuristic leakage (5.3) and privacy (5.4) checks. |
| **trust-ready** | A trust layer can use the stream safely. | `source` names the producer (3.2); `device.modality` (4.2); `decoder.causal` (3.2, 4.2); an offline decoder omits `latency` (3.2); `data.derived = true` (5.4.4); `calibration.applied` agrees with the calibration keys (4.2); text vocabularies state `language` (4.2); a `char` vocabulary has one character per token (3.1). |
| **provenance** | A decision can be traced to the models that made it. | `stream.id` (4.3.1); `decoder.name` and `decoder.version` (4.3.2); `decoder.weights_sha256` (4.2, 4.3.2); `adapter.name` and `adapter.version` together (4.2); `decoder.calibration_id` if calibrated (3.5.3); pseudonymous ids (5.4.2, heuristic). |
| *advisory* | Good practice. A warning only. It never blocks a level. | NPZ dtypes (6.1), namespaced keys (4.1), free-text notes (5.4.3), W3C key codes (3.1), ARPAbet / IPA phonemes (3.1), one-hot rows (2.4.4), `frame_period` agrees with the frame steps (3.2), labels in `vocab` (3.5), lines after `end` (6.2), modality keys fit `device.modality` (RC4 3.4 MET-11; P1-16), `data.research_only` is not `false` for an `NC` licence id or `LicenseRef-unknown` (RC4 3.4 MET-12, amendment 7; P5-19). |

Each check has a keyword: `MUST` or `SHOULD` copies the spec text. `PROFILE` marks a requirement that the suite adds for a level; its clause names the spec text that motivates it. Run `python -m fidetype.conformance list --markdown` for the full list of 62 checks.

These are **stream levels** (one stream). RC4 amendment 3 gives them rule ids (CNF-3 trust-ready, CNF-4 provenance) and adds **implementation levels** for a program on top of them ([below](#implementation-levels-and-self-certification-p7-02)).

> **Our take:** "trust-ready" and "provenance" are profiles, not new spec rules. The spec stays at v0.1 with no breaking change. If the profiles prove useful, a FEP can make them part of the spec.

## How a third party runs it
Install the package (`pip install -e .` in a checkout), then:

```bash
# Producer: check stream files (NPZ or JSON Lines), or a folder of them
python -m fidetype.conformance check my_stream.npz --level trust-ready
python -m fidetype.conformance check out/streams/ --json report.json
# Optional: fail if a ground-truth line appears in the header or meta (5.3.1)
python -m fidetype.conformance check my_stream.jsonl --truth truth.txt

# Consumer in any language: exit 0 = accept, non-zero = reject;
# optional JSON on stdout ({"n_frames": ..., "vocab_type": ...}) is compared too
python -m fidetype.conformance consumer --cmd "node my_reader.js {path}"
# Consumer in Python: a function that returns a value (accept) or raises (reject)
python -m fidetype.conformance consumer --impl my_pkg.reader:load

# Our own adapters on synthetic inputs (no data needed)
python -m fidetype.conformance check adapter:all
```

Output:

- a short human summary: one line per target, the failed checks with their clause, and a badge line, for example `[NeuralTextStream v0.1 conformance: TRUST-READY] core:PASS trust-ready:PASS provenance:FAIL (...)`;
- with `--json`, a machine-readable report (schema `fidetype.conformance.report/1`): per target the level, the counts and every check with id, level, keyword, clause, outcome and message. The report also holds a [shields.io endpoint](https://shields.io/badges/endpoint-badge) badge object;
- the exit code is 0 if every target reaches `--level` (default `core`).

A consumer in another language can also use the vectors without Python: read `spec/conformance/v0.1/manifest.json`, load each file, and compare with `expect` and `expected`.

## Golden vectors
61 vectors: 33 NPZ and 28 JSON Lines. They cover all 20 cases C1–C20 of spec 7.1 and these edge cases:

| Group | Examples |
|---|---|
| Size | empty stream (T = 0, NPZ and JSON Lines), single frame |
| Values | NaN, +inf, a row of only `-inf`, raw logits (unnormalised), a row that sums to 2, JSON `NaN` token |
| Forward compatibility | unknown NPZ key, unknown header / frame / `meta` keys, unknown event type (all accepted and ignored); future minor version `"0.2"` (rejected, see A6) |
| Spec versions (NTS 1.0 RC2, gap G-2) | header `"1.0"`, `"1.3"` and NPZ `"1.0"` accepted (VER-3); `"2.0"`, `"1.0.0"`, `"1.01"`, `"01.0"`, the number `1.0` rejected (VER-5) |
| `vocab_type` variants | `char` with CTC blank, `command` without blank, `key` (W3C codes), `phoneme` CTC (ARPAbet + SIL) |
| `meta` rules | valid provenance keys, bad `decoder.weights_sha256`, `decoder.lookahead_s` ≠ `latency`, unknown `device.modality`, NaN in `meta_json`, a `target_text` key (leakage) |
| Serialisation | pickled object array, missing `meta_json`, header not first, header without `vocab_type`, short frame, boolean `blank_id`, `blank_id` 0.0 (GEN-5), lines after `end`, sparse frames (valid and unnormalised) |
| Events | valid decision / hypothesis / pointer / signal_quality; C17, C18, C20; bad `clock_domain` |

The reference consumer (`fidetype.conformance.io.load_stream`) passes 61 / 61. The frame-core validator `NeuralTextStream.from_npz` agrees on all NPZ vectors except 4 `meta`-rule vectors (V30–V33). That is by design: spec 7 says the validator covers the frame core only.

## Results on our adapters
Synthetic inputs (fixed seed, no data from people). The table shows the level **before** and **after** the M5-10 fixes.

| Adapter | Stream forms | Before | After | What remains |
|---|---|---|---|---|
| SpanishBCBL MEG ConvCTC (`fidetype.adapters.spanishbcbl_meg`, used by `fidetype.decoders.infer`) | `char` CTC, offline and causal | core | **provenance** | — |
| Brain-to-Text '25 (`fidetype.adapters.b2t25`) | `phoneme` CTC; one-character symbol form | trust-ready | **trust-ready** | `PV-WEIGHTS`: the published online decoder has no weights file to hash. Advisory: the symbol form keeps `vocab_type = "phoneme"` with letter tokens (A3). |
| Toronto sEMG (`fidetype.adapters.toronto_semg`) | `key` stream; `char` CTC form; offline and with a window latency | trust-ready (core with a latency) | **provenance** (when the caller gives the weights hash and a stream id) | — |
| Willett handwriting (`fidetype.adapters.willett_handwriting`, P4-01, 2026-11-14) | `char` stream (one frame per emitted character, no blank); 32-token `char` CTC form | — | **trust-ready** | `PV-WEIGHTS`: the real-time RNN weights are not in the deposit. |
| KT-sEMG (`fidetype.adapters.kt_semg`, P4-01, 2026-11-14) | `key` stream (32 W3C key codes); causal window and offline | — | **provenance** | — |

## Bugs found and fixed
1. **MEG producer had no semantic conventions.** `fidetype.decoders.infer` wrote only flat keys (`subject`, `split`, `frame_period_s`, ...): no `device.modality`, no `decoder.causal`, no `data.derived`, no `language`, and the frame period only in `meta`. New adapter module `fidetype.adapters.spanishbcbl_meg` writes the 4.2 keys, the `frame_period` field, `latency` = lookahead × layers × frame period in causal mode, the dataset keys under `spanishbcbl.`, a weights hash of the checkpoint and an opaque `stream.id`.
2. **Toronto: a latency with `decoder.causal = false`.** `keypress_stream(..., latency=x)` kept `decoder.causal = false`. By the 4.2 definition a decoder that uses no signal after `t + latency` is causal. Now it sets `decoder.causal = true` and `decoder.lookahead_s = latency`.
3. **Calibrated streams said "not calibrated".** `TemperatureScaler.transform_stream` added only a flat `calibration_temperature`. The default of `calibration.applied` is `false`, so the stream claimed that no calibration step ran. Now it sets `calibration.applied = true`, `decoder.calibration_method = "temperature"` and `decoder.calibration_id`.
4. **NaN in `meta`.** `NeuralTextStream.to_npz` wrote NaN into `meta_json` and `from_npz` read it. NaN is not a JSON value (4.1). Both now refuse it.
5. **Provenance keys.** The B2T '25 and Toronto adapters now write `adapter.name`, `adapter.version` and `calibration.applied = false`. B2T '25 writes an opaque `stream.id` (hash of the dataset digest, trial index and logits). Toronto takes `weights_sha256` and `stream_id` as optional arguments.

## Spec ambiguities found
The suite found 10 points where the spec text is unclear. They are listed as informative open questions in [spec section 10, item 12](../../spec/neuraltextstream-v0.1.md#10-open-questions) (A1–A10). The most important: what `decoder.causal = true` means without `latency` (A1); whether custom keys may live in a defined namespace such as `decoder.*` (A2); encoded vocabularies (A3); whether a v0.1 consumer must reject a future minor version (A6); whether NPZ dtypes are normative (A7).

## Opt-in FEP profiles (M4-07, M6-09)
A profile tests one draft FEP on top of v0.1. It does not change the v0.1 levels or the v0.1 vectors.

**NTS 1.0 RC1 / RC2 (2026-11-14).** The RC gives every normative rule an id and maps it to these checks and vectors ([Appendix C](../../spec/nts-1.0-rc2.md#appendix-c-conformance-traceability); summary: [NTS specification](nts-spec.md)). The levels core / trust-ready / provenance become the RC's producer levels (section 9.2). RC2 closed gaps G-2 (1.x headers accepted by `NTS-VERSION`, `FEP2-DESC`, `FEP4-HANDSHAKE` in all three SDKs), G-3 (GEN-5 vectors) and G-4 (TD-F2 type vectors).

| Profile | FEP | Checks | Vectors | Wiki |
|---|---|---|---|---|
| `fep-0001` | [Streaming trust events](../../spec/feps/0001-streaming-trust-events.md) | 11 (`FEP1-*`; `FEP1-TD-SHOWN` is advisory) | 56 JSON Lines (18 accept, 38 reject; F41-F47: NTS 1.0 RC1 rule TD-9 and `trust_decision.spec_version`; F48-F54: RC2 1.x input headers, `seq: 1.0`, wrong types of `session` / `config_id` / `input` / `latency_s`; F55-F56: RC2 rule TD-12, blank candidates, accept with a warning for 1.x) | [Streaming trust layer](streaming-trust-layer.md#conformance-profile-fep-0001-m4-07) |
| `fep-0002` | [NTS over LSL](../../spec/feps/0002-nts-over-lsl.md) | 6 (`FEP2-*`) | 35 JSON scenarios (17 accept, 18 reject; L33-L35: RC2 `nts_header` versions) | [LSL input](lsl-input.md#conformance-profile-fep-0002) |
| `fep-0004` | [NTS over WebSocket](../../spec/feps/0004-nts-over-websocket.md) | 7 (`FEP4-*`) | 43 JSON scenarios (22 accept, 21 reject; W38: header `meta` must be an object; W39-W43: RC2 header versions, `ws_seq: 2.0`) | [WebSocket input](websocket-input.md#conformance) |
| `fep-0005` | [Control events](../../spec/feps/0005-control-events.md) | 10 (`FEP5-*`) | 42 JSON Lines (9 accept, 33 reject); Python, [TypeScript](typescript-sdk.md) and [Rust](rust-sdk.md) (gap G-1 closed 2026-11-14) | [Control events](control-events.md) |

```bash
fidetype conformance --profile fep-0001                       # reference consumer over the profile vectors
fidetype conformance consumer --profile fep-0002 --cmd "my-reader {path}"
fidetype conformance check --profile fep-0001 decisions.jsonl
fidetype conformance list --profile fep-0002
```

Code: `src/fidetype/conformance/profiles/` (`fep0001.py`, `fep0002.py`). Tests: `tests/test_fep_profiles.py`.

## Conformance kit and `nts-conform` (P7-01)
Roadmap task P7-01 (2026-11-17) adds a short entry point on top of the suite. It reuses the checks, the profile consumers and the vector manifest format. It adds no new check.

| Part | What it is |
|---|---|
| Kit | `spec/conformance/kit/`: 31 example files over every wire form of [NTS 1.0 RC4](../../spec/nts-1.0-rc4.md): JSON Lines input streams (dense, sparse, `meta` keys, events, text / intent / control), NPZ, decision logs (text, intent, control), LSL captures (frames + events, decisions), WebSocket captures (`/nts`, `/decisions`). Verdicts: 14 accept, 1 accept-with-warnings, 16 reject. Each entry lists the rule ids that it exercises and the checks that must fail or warn. |
| `nts-conform check` | Finds the wire form, runs every profile that applies, prints one line per finding: outcome, rule ids, check id, location, message. JSON report `fidetype.nts-conform.report/1`; exit 0 / 1 / 2; stdin for a live capture. |
| `nts-conform kit` | The reference run (consumer verdict and producer check both match), or an external validator (`--cmd`, `--impl`, `--verdicts`) checked against the kit. |
| Rule map | `rule-map.json`: check id -> rule ids, generated from RC4 Appendix C.1. A check that tests several rules lists them all; a message that names one rule narrows the list. |

Parity: Python = TypeScript = Rust on all 31 kit files (36 since kit 0.2.0, P7-02) (`cross-check.mjs --vectors spec/conformance/kit --rust`); the generated JSON Schema gives the SDK verdict on every kit file that it can judge (`tools/proto/parity.py`, new reject class `semconv`). Binary protobuf has no kit file, because it is not a wire form in RC4.

The rule map found one traceability gap: MET-11 (RC4 amendment 1) had no C.1 row, and its modality match had no check. It was [gap 20](../questions/open-gaps.md) (P1-16); closed by P1-16 (below).

> **Our take:** the kit is the first thing that an outside implementer runs; the golden vectors are the full regression set.

How to run it: [docs/conformance.md](../../docs/conformance.md).

## Implementation levels and self-certification (P7-02)
Roadmap task P7-02 (2026-11-17) writes the levels into the spec as RC4 amendment 3 ([spec 9.6, 9.7](../../spec/nts-1.0-rc4.md#96-implementation-levels-nts-core-nts-full-nts-trust-ready-amendment-3)). The levels are cumulative (CNF-2).

| Level | Producer (its files, `nts-conform check`) | Consumer (the kit, `nts-conform kit`) |
|---|---|---|
| **NTS Core** (frame core) | every file passes at stream level core; at least one input stream | right verdict on the 19 `v0.1` kit entries |
| **NTS Full** (all event kinds of the named profiles) | Core + per named profile a file that uses its events (hypothesis / segment_end, intent, control, or a decision log) | Core + right verdict on the entries of each named profile |
| **NTS Trust-ready** (score semantics, provenance, timing, safety) | Full + every input stream at stream level provenance | Full + the right `stream_level` of every input-stream entry |

- Bindings are added to a claim when the binding entries pass (`nts-lsl/0.1` K26–K28, `nts-ws/0.1` K29–K31).
- Kit 0.2.0 adds K32 (MET-11 warning) and K33–K36: valid streams that stop at stream level core or trust-ready (no meta; no provenance keys; offline decoder with `latency`; calibration claim without method). A Trust-ready consumer must tell them apart.
- **Finer rule mapping:** a pattern table maps the messages of broad checks to the rule of the finding. `FEP2-CONSUME` (17 rules) now reports `LSL-F2` for a wrong channel count. Of all broad findings on the 345 vectors and 36 kit files, one stays broad (I07: the intent declaration is not an object).
- **Three-SDK parity of warnings and levels:** the v0.1 consumers of Python, TypeScript and Rust return `warnings` and `level` in their summary. Vectors and kit entries pin them (`expected`), so the three runners compare the advisory warning and the stream level, not only the verdict.
- **Self-certification list:** [`spec/conformance/certified.json`](../../spec/conformance/certified.json), each entry with its `nts-conform` JSON report as evidence; `nts-conform certified --check` in CI. Pull-request process: [docs/conformance.md](../../docs/conformance.md#self-certification).

| Entry | Class | Level |
|---|---|---|
| Python, TypeScript, Rust SDKs | consumer | NTS Trust-ready (text + intent + control, both bindings) |
| text n-best adapter | producer | NTS Trust-ready (text) |
| 7 frame adapters (MEG, B2T '25, Toronto, CTC logits, Willett, KT-sEMG, emg2qwerty) | producer | NTS Core; stream level provenance (B2T '25 and Willett: trust-ready, no published weights hash) |
| LSL binding (`replay_to_lsl`, `DecisionOutlet`), WebSocket binding (`WSProducer`, `/decisions` of `WSServer`) | producer | NTS Trust-ready (text) + `nts-lsl/0.1` / `nts-ws/0.1` (P7-06) |

> **Our take:** a frames-only adapter is the main input of a text trust layer, but it is only NTS Core, because it writes no event of an output profile. We keep the rule simple and show the stream level next to the level. If outside users find this confusing, a later FEP can define a "frames-only Trust-ready" claim.

> **Our take:** the list has no outside entry yet. The first one is roadmap exit criterion P7 (externally blocked).

**P1-16 (gap 20, closed):** MET-11 has its C.1 row, and the three validators give the same advisory warning `NTS-MODALITY-MATCH` when a modality key does not fit `device.modality` (V93, V94, V96 warn; V95 `opm-meg` + `meg.*` does not). `KNOWN_UNTRACED` is empty: every rule id of RC4 has a C.1 row.

## Binding producers and `nts-conform capture` (P7-06)
Roadmap task P7-06 (2026-11-17, gap 24) gives our binding code producer evidence.

- **`nts-conform capture`** ([`capture.py`](../../src/fidetype/conformance/capture.py)) records what a consumer receives from a running producer, in the scenario form that `nts-conform check` reads. `--lsl QUERY`: a frames stream and its events stream (`inlet` capture) or a decisions stream (`decisions` capture), with the raw LSL timestamps and `time_correction()`. `--ws ws://HOST:PORT/nts`: a recording server that answers like the reference server and records each open, message and close (`ingest` capture). `--ws ws://HOST:PORT/decisions`: a subscriber (`subscribe` capture).
- **`--received`** writes what the reference consumer reads from the capture (the NTS stream or the decision log). A producer level needs an input stream (spec 9.6, CNF-5), so binding evidence = capture + received stream.
- **Privacy:** the LSL stream info keeps only the FEP-0002 fields (no host name, uid, creation time or address). A WebSocket capture never records a token or the client address.
- **Our outlets** ([`binding_producers.py`](../../src/fidetype/conformance/binding_producers.py)): synthetic `ctc-logits` stream, two utterances, one process, loopback. LSL: `replay_to_lsl` -> `inlet` capture; `LSLTrustRunner` reads that capture and publishes on `DecisionOutlet` -> `decisions` capture. WebSocket: `replay_to_ws` -> recording server; the same stream to `WSServer` + `WSTrustRunner` -> `/decisions` capture. Run time about 6 s.
- **Result:** both reach **NTS Trust-ready** (text) with the binding (`binding-lsl`: `nts-lsl/0.1`; `binding-ws`: `nts-ws/0.1`); stream level provenance. CI job `live` regenerates the captures and checks them.

> **Our take:** the received stream is the consumer's view, not the producer's internal state. That is the right evidence for a binding: it shows what reaches the other side. `fidetype live` reads LSL but writes NTS only to a file, so it has no binding producer yet (gap 36, P14-16).

## Limits
- Leakage (5.3) and privacy (5.4) checks are heuristics. They find clear signs (a `target_text` key, an e-mail address). They cannot prove that a stream is clean. With `--truth`, the suite also searches the header for the real truth texts.
- The suite checks the NPZ and JSON Lines forms. WebSocket (6.3), LSL (6.4) and the HID bridge (6.5) are sketches and have no checks yet.
- The vocabulary registry (3.4) has one entry (`char.b2q-28`). Other `vocab_id` values are skipped.

## Related
- Spec: [NeuralTextStream v0.1](../../spec/neuraltextstream-v0.1.md), sections 7 and 10.
- [FEP process](fep-process.md): each FEP gets an opt-in profile here before it is Implemented (rule FEP-1).
- [`trust_decision` event](trust-decision.md): the decision rules that profile `fep-0001` tests.
- [Provenance ledger](provenance-ledger.md): the consumer side of the provenance keys.
- [Long-term standard roadmap](../questions/roadmap-standard.md): phase P7 (conformance and certification).
- [Architecture](../questions/architecture.md): where NeuralTextStream sits.
- Adapters: [Brain-to-Text '25](../entities/brain-to-text-25.md), [Toronto sEMG typing dataset](../entities/toronto-semg-typing-dataset.md), [Willett 2021 handwriting](../entities/willett-handwriting-2021.md), [KT-sEMG](../entities/kt-semg-dataset.md), [emg2qwerty](../entities/emg2qwerty.md).

## Used by
- [TypeScript SDK](typescript-sdk.md): runs the same golden vectors (all profiles) and gives the same verdict as the Python reference on every vector (`npm run cross-check`).
- [Rust SDK](rust-sdk.md): the same vectors, the same verdict and "ok" on all 167 (`cross-check.mjs --rust BIN`), and the Python verdict on 16,141 fuzz mutants.
- [Open benchmark v0.1](open-benchmark.md): every submitted stream must reach the `trust-ready` level (the entry gate).
