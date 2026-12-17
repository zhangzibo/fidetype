---
title: Long-term roadmap — Fidetype as a full neural input standard
type: question
tags: [planning, roadmap, north-star, frontier, write-side, affect, memory, standard, spec, sdk, collector, adapters, benchmark, conformance, governance, adoption, intent, cursor, benchmark-hub, value-first, toolkit, daily-use, aac-app, privacy, federated-learning, emg-hardware, foundation-model, multilingual, regulatory]
sources: [case-study-opentelemetry, case-study-langchain, case-study-sglang, neural-input-landscape-2026, brain2qwerty-code]
updated: 2026-12-16
---

# Long-term roadmap: Fidetype as a full neural input standard

> **North star changed (2026-11-15).** The project now aims at a new frontier: a BCI that reads language from any body signal, teaches itself from daily use, and provably never puts words in the user's mouth ([north star](north-star.md)). **[P15 Frontier](#p15-frontier-added-2026-11-15-leads) leads.** P1–P14 below stay as they are: no item moved, renumbered or removed. The standard work (spec, SDKs, collector) is now internal plumbing with a lower priority. **After the roadmap (added 2026-11-20):** [P17 daily use](#p17-daily-use-product-people-and-privacy-added-2026-11-20-after-the-roadmap) and [P18 reach](#p18-reach-hardware-models-languages-outputs-standards-added-2026-11-20-after-the-roadmap) start in 2028. **Depth (added 2026-12-08):** [P19 depth](#p19-depth-core-ability-added-2026-12-08-active-now) runs now as a steady lane: one agent slot always works on a depth item. 22 breadth items are parked (D-33).
>
> **Later: [P16 write side](#p16-write-side-emotion-and-memory-exploration-added-2026-11-15-later)** (user idea, 2026-11-15): explore emotion and memory stimulation. It starts after the P15 core work. Real stimulation is externally blocked.

**Question asked (2026-11-10):** The user decided that Fidetype aims for **full standardisation at OpenTelemetry scale**, and that we build all of it ourselves. Claude subagents write the code and the docs. The user does the outward-facing actions. The current milestones M1–M7 (due 2026-11-15) are only **v0.1**. What comes after v0.1?

**Diagram:** `11-roadmap-standard` on [the diagram page](../diagrams/index.html#s11).

**Update (2026-11-11):** the user added two scope items at the end: [P12](#p12-beyond-text-intent-and-control-added-2026-11-11) (intent beyond text) and [P13](#p13-public-benchmark-hub-added-2026-11-11) (public benchmark hub). Priorities and the order of P1–P11 do not change.

**Update (2026-11-15):** the user added [P14](#p14-value-first-a-useful-toolkit-added-2026-11-15) (value first: pretrained decoders, a drop-in trust wrapper, live lab inputs, a safe-WPM metric, a visible demo, result write-ups, an example AAC integration). No existing item moves, changes its ID or changes its priority.

**Update (2026-11-16):** the user asked that known gaps are fixed later, not forgotten. 15 new items register the open gaps of 2026-11-16 at the end of their phases (P1-14, P1-15, P4-09, P5-08 … P5-11, P14-10, P15-13 … P15-19). Convention: new numbered ids that continue each phase; "follow-up of" names the item they extend. No existing item moved. List: [open gaps](open-gaps.md).

**Context:** [project plan](project-plan.md) (M0–M7 = v0.1), [open-source playbook](open-source-playbook.md) (stages 0–5), [architecture](architecture.md), [direction decision](direction-decision.md#scope-decision-2026-11-08-neural-input-opentelemetry-level), [spec v0.1](../../spec/neuraltextstream-v0.1.md), [public datasets](public-datasets.md), [progress dashboard](../progress/index.html) (milestones P1–P11).

## Summary
- v0.1 (M0–M7) gives one spec draft, one Python package, one trust core, a first benchmark and first adapters.
- After v0.1, the roadmap has **13 phases (P1–P13)**. Most of them run in parallel.
- **P12 (beyond text: intent and control)** and **P13 (public benchmark hub)** were added on 2026-11-11 at the end of the order. They do not change priorities. Text entry stays first ([decision](direction-decision.md#scope-note-2026-11-11-intent-beyond-text-and-a-benchmark-hub)).
- **P14 (value first)** was added on 2026-11-15. It makes `fidetype` useful on its own (pretrained decoders, a trust wrapper, a demo), so that people have a reason to install it. It references existing items and changes none of them.
- **P15 (frontier)** was added on 2026-11-15 and **leads**: safe self-improving decoding (F1), faithful LLM decoding (F2) and a cross-body language model (F3) ([north star](north-star.md)). It changes no existing item.
- The critical path is: **benchmark (P6) + spec 1.0 RC (P1) → Python + C SDKs (P2) → replay adapters (P4) → collector (P3) → "three devices, one stream" demo (P8) → launch (P10)**. Papers are not on the critical path (see [publications](#publications-no-deadline)).
- The gap to an OpenTelemetry-scale project is **not the core**. It is the **SDKs, adapters and integrations** (see [scale reference](#scale-reference)).
- **Dataset replay** lets us test devices we do not own. Real hardware, outreach, partners, ethics, user studies, peer review and arXiv endorsement depend on outside people. They are **`externally_blocked`** or user-owned.

> **Our take:** We can build a complete, tested standard stack without outside help. We cannot make it *a standard* without outside adopters. So the order is: make it real and testable first (P1–P8), then ask people to use it (P10).

## Where v0.1 ends
| v0.1 item (M0–M7) | State on 2026-11-10 | Carried into |
|---|---|---|
| NeuralTextStream spec v0.1 (Development) | Published. Frame core implemented; other event kinds are sketches | P1 |
| `fidetype` Python package (about 11.5k lines on 2026-11-10; 38,500 lines on 2026-11-14) | Decoders, LM, trust core, eval harness, first adapter (B2T '25) | P2, P3, P5 |
| Trust core v0 | Runs on the simulator, real MEG and B2T '25 | P5 |
| Benchmark v0.1 (M5) | Harness exists; leaderboard not yet | P6 |
| Validator; conformance cases C1–C20 | Validator exists. 2026-11-11 (M5-10): [conformance suite](../concepts/conformance-suite.md) v0 (`fidetype.conformance`, 60 checks, levels core / trust-ready / provenance, 52 golden vectors in `spec/conformance/v0.1/`) | P7 |
| Adapters (M6) | B2T '25 replay in progress; LSL/BrainFlow not yet | P4 |
| OSS files, FEP template, GOVERNANCE.md | Done (commit 677ba0e) | P9 |
| Paper 1, Paper 2 | Paper 1 draft v5 + arXiv package done (2026-11-12); Paper 2 not written | PUB (no deadline) |

## Scale reference
| Project | Size | How we know |
|---|---|---|
| **Fidetype `src/` today** | **38,500** Python lines in 105 files (committed at bcabf04) + 12,808 lines in `tests/` | Counted 2026-11-14 |
| Fidetype `src/` (history) | about **11.5k** Python lines (11,532 on disk; 10,795 committed) + 3.4k test lines | Counted 2026-11-10 |
| Brain2Qwerty (Meta, `references/repos/brain2qwerty`) | about **5.6k** Python lines (5,555) | Counted 2026-11-10 |
| LangChain | **hundreds of thousands** of lines (rough, not measured) | Rough figure |
| OpenTelemetry (spec + collector + SDKs) | **millions** of lines across **about 10 or more** languages (rough, not measured) | Rough figure |

- Our core is already twice the size of Brain2Qwerty (2026-11-10; about 7 times on 2026-11-14). The core is not the gap.
- OpenTelemetry is large because of **one SDK per language**, a **collector with hundreds of components**, and **instrumentation for many libraries** ([OTel case study](../sources/case-study-opentelemetry.md)).
- Fidetype at spec 1.0 needs the same kind of breadth, but in a field of thousands of researchers, not millions of developers ([playbook, realistic expectations](open-source-playbook.md#realistic-expectations)).

**Our rough size target at spec 1.0** (our estimate, not a commitment):

| Part | Rough lines |
|---|---|
| Spec, schemas, semantic-convention registry, generated docs | 10–20k (mostly generated) |
| SDKs: Python, TypeScript, Rust, then C core, C#/Kotlin bindings | 30–60k |
| Collector (receivers, processors, exporters) | 15–30k |
| Adapters (devices, toolkits, dataset replay) | 15–30k |
| Trust layer (product grade) | 10–20k |
| Conformance kit, benchmark, website, examples | 10–20k |
| **Total** | **about 90–180k** |

> **Our take:** 90–180k lines is about 10× the current core. With agents writing the code, the limit is **review, testing and access to real devices**, not typing speed. Each phase below therefore has machine-checkable exit criteria.

## Phase overview
Effort is rough. **1 agent-day** = about 8 h of subagent work. "User" = hours of the user's own time. The calendar windows are our choice: the tracker schema needs `target_start` and `target_end` for each milestone. They assume the current pace (one developer, agents write the code). Items that depend on outside people have no date and never count as late.

| ID | Phase | Goal | Effort (agent-days / user) | Depends on | Window |
|---|---|---|---|---|---|
| **P1** | Spec to 1.0 | A complete, versioned, machine-readable spec | 25–40 / 15 h | v0.1 spec | 2026-11-16 → 2027-02-28 (RC); 1.0 Stable is ext. blocked |
| **P2** | Reference SDKs | Emit and read NTS from 6 languages | 40–70 / 10 h | P1 schema | 2026-12-01 → 2027-05-31 |
| **P3** | Collector | A vendor-neutral pipeline: receivers → processors → exporters | 30–50 / 8 h | P2 (Python, C) | 2027-01-04 → 2027-06-30 |
| **P4** | Adapters | Devices, toolkits and dataset replay → NTS | 30–60 / 10 h (+ hardware) | P1, P2 | 2026-11-16 → 2027-06-30 |
| **P5** | Trust layer, product grade | Personalised, guaranteed, private, on-device | 30–50 / 10 h | v0.1 trust core, P3 | 2026-12-01 → 2027-09-30 |
| **P6** | Benchmark + leaderboard | Public eWPM and error metrics across modalities | 15–25 / 8 h | M5, P4 replay | 2026-11-16 → 2027-01-31 |
| **P7** | Conformance + certification | Test kit and the "Fidetype-compatible" mark | 15–25 / 10 h | P1, P2 | 2027-02-01 → 2027-07-31 |
| **P8** | Docs, website, demo | Quickstarts and a three-device demo | 15–25 / 10 h | P2, P3, P4 | 2026-12-15 → 2027-04-30 |
| **P9** | Governance + community | Licences, process, a later neutral home | 5–10 / 20 h | — | 2026-11-16 → 2027-03-31 (code parts) |
| **P10** | Adoption | Users outside the project | 5–10 / 60+ h | P6, P8 (Paper 1 helps; not a gate) | 2027-01-15 → 2027-12-31 (mostly ext. blocked) |
| **P11** | Research track | Better decoders (papers: PUB) | ongoing | GPU, datasets | 2026-11-16 → 2027-12-31 |
| **P12** | Beyond text: intent and control | Output profiles for discrete intent, continuous control and speech; trust policies for actuation | 20–35 / 8 h | P1 1.0 RC, P2, P3, P5 | 2027-07-01 → 2027-12-31 |
| **P13** | Public benchmark hub | Extend the P6 leaderboard into a reproducible hub; later all intent | 10–20 / 6 h | P6, P4 replay, P12 (intent tracks) | 2027-07-01 → 2027-12-31 |
| **P14** | Value first: useful toolkit (added 2026-11-15) | Pretrained decoders, drop-in trust wrapper, live lab inputs, safe-WPM metric, demo, write-ups, AAC example | 25–40 / 6 h | M4-12, P4, P5, P6, P11-01 | 2026-11-16 → 2027-03-31 (user and hardware items ext. blocked) |
| **P15** | **Frontier (added 2026-11-15, leads)** | F1 safe self-improving BCI, F2 faithful LLM decoding + hallucination benchmark, F3 cross-body language model; first experiments E2, E3, E1 | 30–60 / 8 h | Trust layer (P5, P14-03), M4-12 / M4-13, T12 v2, P11-01, GPU queue | 2026-11-16 → 2027-06-30 (first round) |
| **P16** | Write side: emotion and memory (exploration; added 2026-11-15, later) | Literature, read-side affect decoding on public data, ethics, offline closed-loop design; real stimulation only with partners | 10–20 / 6 h | P15 core work, trust layer (P5, P14-03) | 2027-07-01 → 2027-12-31 (P16-05 ext. blocked) |

## P1. Spec to 1.0

**P1-05 (2026-12-15, a0fe7b60).** Four in-process and eight gRPC probes passed locally for a0fe7b60. The SDK guide clarifies the experimental bindings. Formal standardization remains open.

**P1-05 (2026-12-08).** 5010076e adds experimental loopback gRPC replay. Standard adoption and the broader transport criteria remain open.

**P1-05 SDK review (2026-12-12).** The experimental Python SDK in-process binding passed 17 focused generated cases. Before delivery, send rejects out-of-range n-best scores and nested non-string keys and wakes the waiting reader with StreamLost. The byte limit applies to queue admission. Encoding may allocate additional memory. Standard adoption and broader transport criteria remain open. [Binding guide](../../docs/inprocess.md).

**P1-01 (2026-12-16, 84ce7591).** Python, Rust and TypeScript now skip used hypothesis IDs, including IDs from raw events. Rust and TypeScript validate signal-quality units. Python and TypeScript release IDs when delivery fails and guard against terminal callbacks. Local checks passed for 94 Rust tests, the no_std build, 102 TypeScript tests and TypeScript type checks. Independent review passed. P1-01 remains open.

**P1-01 (2026-12-16).** In 5d4b6837 the Rust and TypeScript writers preserve normalization through JSON rounding and float32 conversion. Review found that scaling finite scores could overflow. Both writers now keep the original score in that case. Independent review passed after the fix. All 90 Rust tests, the no_std check, and TypeScript builds and tests passed locally. Python, Rust and TypeScript produced identical parsed values for the extreme-score sample. P1-01 remains open.

**P1-01 and P2-01 (2026-12-15).** Local rechecks passed for malformed decision profiles in Rust and TypeScript (`db70d749`), sparse rest mass (`0f97e804`) and HYP-5 writers (`c6fcd70c`) after fixes for all-rest input, integer handling and TypeScript serialization.

**SDK follow-up for P1-01 and P2-01.** Local Python, TypeScript and Rust fixes for full-width sparse rows in files and streams passed review after corrections to precision, header isolation and mixed rows. Rust uses a conservative fallback for ambiguous rows in caller-built raw streams. The fixes reached main in 3c7fa58a. Broader criteria remain open.

**P1-01 (2026-12-15, a0fe7b60).** Under GEN-7, Python, Rust and TypeScript event readers stop at the first end, reject invalid prefixes and honor header resets. Single-stream validators still reject multiple streams by design. Nine Rust and 14 TypeScript focused tests passed. The mixed UTF-8 fix passed re-review.

**P1-01 (2026-12-08).** 5010076e checks n-best evidence in TypeScript and Rust. The native C consumer passed. Remaining schema and version criteria stay open.

**P1-01 SDK review (2026-12-12).** The optional FEP-0011 Python SDK passed independent review and 58 synthetic tests after fixes for grant expiry and malformed decisions on first delivery and replay. The tests used generated inputs only. TypeScript private corrections passed independent review on both public entries with 10 focused tests. The browser entry ran in a Node VM. Cross-realm byte views decoded correctly and sparse candidate lists were rejected. The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358.
**Goal:** NeuralTextStream 1.0. Every part has a stability level. A machine-readable schema is the source of truth. The prose spec and the docs are generated from it or checked against it.

**Status (2026-11-14): 1.0 RC1 DRAFT for public comment** ([`spec/nts-1.0-rc1.md`](../../spec/nts-1.0-rc1.md); summary: [NTS specification](../concepts/nts-spec.md)). It folds v0.1 and FEP-0001 … FEP-0005 into one document, with rule ids, a traceability table (Appendix C, gaps G-1 … G-11), the open-question resolutions (Appendix A), migration (Appendix B), security and privacy, versioning and registries. One rule is stricter in the validators of all three SDKs: TD-9, no blank final text COMMIT for `spec_version` 1.x decisions (vectors F41-F47).

**Update (2026-11-14): 1.0 RC2** ([`spec/nts-1.0-rc2.md`](../../spec/nts-1.0-rc2.md)) supersedes RC1 as the current draft. It adds TD-12 (no blank candidates) and closes gaps G-1 … G-4. Details: [NTS specification](../concepts/nts-spec.md).

| Task | State after RC1 | What is left |
|---|---|---|
| P1-01 data model | in progress | Provenance block, frame-level multi-head, lattices, embeddings: deferred to 1.1 (Appendix A); RC2 resolved header-version gap G-2 under P1-08. The RC4 guide passed seven generated Python file and in-process compatibility cases [Review](../progress/rc4-scope.md). |
| P1-02 protobuf + generated JSON Schema | done (2026-11-15) | [`spec/proto/`](../../spec/proto/README.md) + generated `spec/schemas/nts-v1.schema.json`, CI drift and parity checks ([NTS protobuf schema](../concepts/nts-proto-schema.md)); open spec questions Q-1 … Q-8 for the next RC |
| P1-03 versioning, SDK matrix, FEP lifecycle and index | done (RC1 section 11, spec/README) | Outside review |
| P1-04 semconv YAML | done (registry v0 2026-11-15; modality keys 2026-11-16) | [`spec/semconv/`](../../spec/semconv/registry.md): 32 `meta` keys (24 of RC4 3.4 + 8 modality keys of [FEP-0009](../../spec/feps/0009-modality-semantic-conventions.md): `emg.*`, `meg.*`, `implant.*`, rule MET-11) + 19 recommended `trust_decision` keys, generated page, CI check `semconv` (spec tables, proto, schema, 3 SDK validators, vectors). Open: `eeg.*` and `fnirs.*` keys wait for a real producer (SC-9) |
| P1-05 bindings | in progress | RC1 covers files, LSL and WebSocket. Experimental loopback gRPC replay exists in `5010076e`. The experimental Python SDK in-process binding passed generated review. Standard adoption and broader transport criteria remain open. The RC4 guide covers both Python paths in the P1-01 checks. [Review](../progress/rc4-scope.md). |
| P1-06 generated docs + CI agreement check + tag RC | done for code (2026-11-30, inside `a375ed0`): `tools/spec/specdocs.py`, `spec/reference/` (25 messages, 19 enums, 54 semconv keys), CI step, 28 tests, [RC tag checklist](../../spec/release-1.0-rc-checklist.md) | The RC tag waits for the user's yes ([decision queue](decision-queue.md)); follow-ups P1-18 … P1-21 (gaps 318-321) |
| P1-07 1.0 Stable | externally blocked | Two outside decoder groups |

### Deliverables
1. **Data model 1.0.** Streams (header + events), all event kinds (`frame`, `decision`, `hypothesis`, `pointer`, `signal_quality`), plus the open questions of [spec section 10](../../spec/neuraltextstream-v0.1.md#10-open-questions):
   - **Confidence:** `score_semantics` for every score; calibration metadata.
   - **Provenance:** a `provenance` block: decoder id and version, weights hash, training-data ids and licences, calibration id. It links to the ledger of P5.
   - **Timing:** `clock_domain`, the four timestamps of spec 3.8, and clock-domain mapping between devices.
   - **Segments:** word, sentence and trial boundaries (open question 5).
   - **Revisions:** frame and hypothesis revisions for causal decoders (open question 4).
   - **Multi-head output:** several vocabularies in one stream (open question 6).
2. **Versioning and compatibility rules.**
   - The spec follows semver. Stable parts do not break within a major version. Deprecated Stable parts stay at least 12 months (already in [spec 1.3](../../spec/neuraltextstream-v0.1.md#13-promise-after-stable)).
   - Protobuf rules: never reuse a field number; new fields are optional; unknown fields are kept and ignored.
   - The header carries `spec_version`. A consumer accepts all minor versions of its major version.
   - SDK versions are separate from the spec version. A published **compatibility matrix** maps SDK versions to spec versions.
3. **Change process.** FEPs already exist ([`spec/feps/`](../../spec/feps/), [GOVERNANCE.md](../../GOVERNANCE.md)). Add: FEP states (draft → accepted → implemented → final), a rule that each FEP needs a reference implementation and conformance cases, and a public FEP index.
4. **Semantic conventions per modality**, in a YAML registry (`spec/semconv/*.yaml`):

   | Modality | Example keys (to define) |
   |---|---|
   | All | `device.*`, `decoder.*`, `lm.*`, `session.*`, `subject.*`, `consent.ref`, `data.derived` (exist in v0.1) |
   | sEMG | `emg.placement` (wrist, forearm), `emg.band_count`, `emg.electrode_layout`, `emg.sample_rate_hz`, `gesture.*` vocabularies |
   | EEG | `eeg.montage` (10-20, 10-10), `eeg.reference`, `eeg.dry_electrodes`, `eeg.paradigm` (P300, SSVEP, MI, typing) |
   | MEG | `meg.system` (SQUID, OPM), `meg.sensor_type`, `meg.preprocessing` (tSSS, filters) |
   | fNIRS | `fnirs.wavelengths_nm`, `fnirs.channel_pairs`, `fnirs.hemodynamic_delay_s` (a lower bound on latency) |
   | ECoG / intracortical | `implant.array_type`, `implant.site`, `implant.feature` (threshold crossings, spike-band power), `implant.bin_s` |

5. **Wire formats** (decision below).
6. **Transports** (decision below).
7. **Source of truth:** `spec/proto/neuraltextstream/v1/*.proto` for the data model, `spec/semconv/*.yaml` for the conventions. A generated JSON Schema (`spec/schema/nts-v1.schema.json`) validates the JSON Lines form.
8. **Generated docs:** field tables, convention tables and language constants are generated from the proto and YAML files. CI fails if the prose spec and the schema disagree.

### Decision: wire formats
| Form | Use | Choice |
|---|---|---|
| **Protocol Buffers (proto3)** | Canonical schema and binary wire form; gRPC; embedded devices | **Primary.** |
| JSON Lines (proto3 JSON mapping) | Debugging, browsers, logs; the v0.1 form | **Kept**, defined by the proto JSON mapping + JSON Schema |
| Apache Arrow IPC / Parquet | Offline files and benchmark submissions with large [T, V] arrays | **Secondary**, for bulk and analytics |
| NPZ | v0.1 files | **Kept read-only** as a legacy form |
| FlatBuffers | Zero-copy binary | **Not chosen** |

Reasons:
- **Protobuf:** OpenTelemetry uses it for OTLP ([OTel case study](../sources/case-study-opentelemetry.md#design)), so the pattern is proven for a vendor-neutral standard. It has code generators for all our SDK languages (C via nanopb for microcontrollers, C++, Rust, TypeScript, C#, Kotlin). It has clear schema-evolution rules. gRPC uses it natively.
- **Arrow:** dense `log_probs` [T, V] are columnar data. Arrow maps them to NumPy and pandas without a copy, and Parquet compresses them for the leaderboard.
- **Not FlatBuffers:** zero-copy reads matter less than ecosystem support at our frame rates (tens of frames per second). Its gRPC and JSON support is weaker. We can add it later through a FEP if a device needs it.

### Decision: transports
| Transport | For | Status target |
|---|---|---|
| In-process API | A decoder and a trust layer in one process (SDK call) | Stable in 1.0 |
| Files (Arrow/Parquet, JSON Lines, NPZ read) | Datasets, benchmarks, replay | Stable in 1.0 |
| **LSL** | Labs; real-time alongside raw signals (spec 6.4) | Stable in 1.0 |
| **WebSocket** (JSON or protobuf frames) | Browsers, web AAC apps | Stable in 1.0 |
| **gRPC** (protobuf streaming) | Services, the collector (P3), OTLP-style export | Stable in 1.0 |
| Shared memory / BLE GATT profile | Low-latency local use; wearables | Development (FEP later) |

### Exit criteria
- `.proto`, JSON Schema and semconv YAML are in `spec/`. Docs are generated. CI checks that they agree.
- All event kinds are implemented in the Python SDK and pass the conformance kit (P7).
- A **1.0 release candidate** is tagged.
- **1.0 Stable** needs outside review by at least 2 decoder groups ([playbook stage 3](open-source-playbook.md#stage-3-standard)): **externally blocked**.

**Effort:** 25–40 agent-days; about 15 h of user review. **Depends on:** v0.1 spec; lessons from P4 adapters and P6 benchmark (real producers find spec gaps).

### Open-gap items (added 2026-11-16)
The user asked that known gaps are fixed later, not forgotten. These items come from agent reports of 2026-11-16. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P1-14 Gap G-13 part (a): apply option A2 (dense + sparse in one frame, sparse keys type-checked)
- **Gap:** 5 of the [open-gap list](open-gaps.md). Follow-up of P1-13, P1-04.
- **Status:** `done`. Commit `18713f9` (2026-11-16): RC4 amendment 2 applies A2 (FRM-2); three validators type-check the sparse keys; vectors V88 … V92; parity 341/341; G-13 closed.
- **Depends on:** P1-13 (RC4), GEN-11.
- **Source:** Commit `de2f242` (P1-04 done: G-13 part b closed, part a open with options A1-A3, A2 recommended).
- **Done when:** The next spec draft applies option A2 of RC4 Appendix C.2: a frame may carry dense and sparse values together, and the sparse keys are type-checked (in line with GEN-11). The Python, TypeScript and Rust validators, the proto / JSON Schema and new conformance vectors agree (parity check passes), and G-13 is marked closed in the traceability table.

#### P1-15 SC-9: `eeg.*` and `fnirs.*` semconv keys from a real producer
- **Gap:** 7 of the [open-gap list](open-gaps.md). Follow-up of P1-04.
- **Status:** `externally_blocked`.
- **Depends on:** An EEG or fNIRS adapter (P4) or dataset that emits the keys.
- **Source:** Commit `de2f242` (FEP-0009: `eeg` and `fnirs` stay planned, SC-9).
- **Done when:** A FEP defines `eeg.*` and / or `fnirs.*` keys from the evidence of a real producer (a public dataset adapter or a device adapter that fills them). The registry, the three SDK validators, the vectors and the `semconv` CI check include them. Externally blocked until such a dataset or adapter exists.

#### P1-16 MET-11: traceability row in Appendix C.1 and an advisory modality-match check
- **Gap:** 20 of the [open-gap list](open-gaps.md) (closed 2026-11-17). Follow-up of P1-04, P7-01.
- **Status:** `done` (2026-11-17, with P7-02, commit `ce7e085`). RC4 amendment 3: C.1 row for MET-11; advisory check `NTS-MODALITY-MATCH` in Python, TypeScript and Rust (same warning); vectors V93, V94, V96 (accept with the warning), V95 (accept, no warning), kit K32; the v0.1 summaries return `warnings`, so the three runners compare the warning itself; `KNOWN_UNTRACED` is empty; `rule-map.json` rebuilt.
- **Depends on:** P1-04 (FEP-0009, RC4 amendment 1), P7-01 (`rule-map.json`, test `test_every_defined_rule_has_a_traceability_row`).
- **Source:** P7-01 (2026-11-17): `nts-conform` maps checks to rule ids from RC4 Appendix C.1. Of the 267 rule ids that the RC4 text defines, only MET-11 (amendment 1) has no C.1 row. The spec text says that the validators check the types of the modality keys but not the modality match ("a producer SHOULD NOT write the keys of another modality").
- **Done when:** The next spec draft (or an editorial amendment of RC4) adds a C.1 row for MET-11 (checks, vectors, status). The Python, TypeScript and Rust validators have an advisory check (a warning, never a level block) for a modality key that does not match `device.modality`, with accept-with-warning vectors in all three SDKs (parity passes). `KNOWN_UNTRACED` in `tests/test_nts_conform.py` is empty and `spec/conformance/kit/rule-map.json` is rebuilt (`nts-conform rules --write`).

#### P1-17 Register the trust decision keys complete, n_words_committed and n_words_top1
- **Gap:** 308 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-66, P1-04.
- **Status:** `in_progress` (2026-12-15). The independently reviewed FEP-0013 draft in `a6a4d05a` follows D-18 option A. It proposes optional typed fields and makes no normative change. D-43 requests approval for a proposal-only PR and a separate RC5 implementation PR after acceptance.
- **Priority:** medium.
- **Serves:** SDK and app builders.
- **Depends on:** A FEP or a spec amendment; CPU.
- **Source:** `4e38df7`: `complete`, `n_words_committed` and `n_words_top1` appear in live, Collector and JSON outputs, but they are not registered `trust_decision` keys.
- **Done when:** a FEP or amendment registers the keys; the semconv registry, proto / schema and generated reference pages list them; the spec-docs `--check` passes.

#### P1-18 Define the meaning of Control.id
- **Gap:** 318 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P1-06.
- **Status:** `done`. **Done 2026-12-01 (`275a619`; recorded R-62):** editorial clarification in RC4 7.4.3 (section 1.6 entry): `id` is an optional string label that the producer sets; not unique; not a revision handle; no relation to `control_enable`; a control decision names its input by `tick` and SHA-256. Proto comment, generated JSON Schema description and reference page agree; new test in `tests/test_control_trust.py`. No rule or vector change, so no RC5. CI tests run 46761562029 green. The conformance case is a Python test only; golden vector = gap 408 (P1-23). Follow-ups: gaps 408, 409; PyYAML stays gap 330.
- **Priority:** medium.
- **Serves:** SDK and device builders.
- **Depends on:** CPU; a spec amendment.
- **Source:** P1-06 spec docs (in `a375ed0`): `Control.id` has no defined meaning.
- **Done when:** the spec defines `Control.id` (scope, uniqueness, who sets it); the proto comment and the generated page agree; a conformance case covers it.

#### P1-19 Spec docs check: field tables per message
- **Gap:** 319 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P1-06.
- **Status:** `done`. Published c3e7a1e. The checker compares field names, types and requiredness in existing message tables against the proto. Planted mismatches fail. P1-20 covers missing tables and columns. **CI note (2026-12-08):** the evidence for this closure was local. CI failed on `c3e7a1e`. The item stays closed. See [P18-10](#p18-10-make-main-ci-green-before-release).
- **Priority:** medium.
- **Serves:** spec maintainers.
- **Depends on:** CPU.
- **Source:** P1-06 (in `a375ed0`): the field-name presence check in `tools/spec/specdocs.py --check` is weak.
- **Done when:** the check compares a field table per message (name, type, required) between prose and proto; a test with a planted mismatch fails as expected.

#### P1-20 Typed field tables for the prose-only RC4 sections
- **Gap:** 320 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P1-06.
- **Status:** `done`. 4c478d9 and e1efd33 completed the typed field tables and standalone checks for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 5.4, 7.3.3-5, 7.4.3-5, 8.2.5-7, 8.3.3-4 and 8.3.8. The checker covered 25 messages and 19 enumerations. It rejected generated changes to ref_unit and ws_ack.seq. Independent clock checks confirmed the documented t_source values in source and LSL event clocks under receiver and sender correction. The tables describe producer fields and existing receiver obligations. This editorial change introduces no new conformance level.
- **Priority:** medium.
- **Serves:** spec maintainers, implementers.
- **Depends on:** P1-19; CPU; editorial change or RC5 (see the RC checklist).
- **Source:** P1-06 (in `a375ed0`): some RC4 sections define fields in prose only, so their types are not checked.
- **Done when:** each such section has a field table (name, type, required) and the check covers it; the list of changed sections is recorded.

#### P1-21 Decide whether the proto files become normative before 1.0 Stable
- **Gap:** 321 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P1-06, P1-02.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** implementers.
- **Depends on:** A decision before P1-07 (1.0 Stable); not needed for an RC tag ([RC checklist](../../spec/release-1.0-rc-checklist.md)).
- **Source:** P1-06 (in `a375ed0`): the proto files are still "informative draft / RC3".
- **Done when:** the decision is recorded (FEP or spec note); `spec/proto/README.md` shows the new status; conformance agrees.

#### P1-22 NTS proposal for a text-feedback event
- **Gap:** 398 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done` 2026-12-16 ([57ef21a1](../../spec/feps/0011-local-text-corrections.md)). FEP 0011 accepted at Development stability only. No maintainer objection was found after the December 15 deadline. Local corrections remain optional and RC4 intent feedback still forbids free text. Earlier record. Development status alignment committed. Check objections after the Dec 15 window before closing gap 398. 7e78b939, 3042b6eb.
- **Earlier evidence:** D-28 and D-35 record explicit acceptance of FEP-0011 on Dec 11 for optional SDK use at Development stability only. The aligned status documents are Check for objections after the window ends Dec 15 before closing gap 398. RC4 INT-F2 still forbids free text in intent feedback. [Accepted proposal](../../spec/feps/0011-local-text-corrections.md).
- **Integration review (Dec 12).** The shared TypeScript browser and Node entries rebuilt with textToForward. All ten explicit local-corrections tests passed against those entries. The Development status alignment is committed and the objection window runs through Dec 15.
- **SDK review (Dec 12).** The optional FEP-0011 Python SDK passed independent review and 58 synthetic tests after fixes for grant expiry and malformed decisions on first delivery and replay. The tests used generated inputs only. TypeScript private corrections passed independent review on both public entries with 10 focused tests. The browser entry ran in a Node VM. Cross-realm byte views decoded correctly and sparse candidate lists were rejected.
- **Priority:** medium.
- **Serves:** SDK and app builders; the F1 loop.
- **Depends on:** CPU; a FEP.
- **Source:** `fd43ab8` (P14-71): NTS has no event for text feedback (a user correction with its text). INT-F2 forbids free text in `intent_feedback`, so the typing-page labels cannot travel in an NTS stream.
- **Done when:** a FEP proposes a text-feedback event (or records why the labels stay outside NTS), with the privacy rules for free text; it is accepted or rejected.

#### P1-23 Golden conformance vector for Control.id
- **Gap:** 408 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P1-18.
- **Status:** `done`. Published 7131e38. The shared Control.id vectors accept repeated and absent IDs and reject a numeric ID. Python, TypeScript and Rust each passed all 56 affected-profile vectors.
- **Priority:** low.
- **Serves:** SDK builders.
- **Depends on:** P1-18 (done); CPU; the three SDKs.
- **Source:** `275a619` (P1-18): the definition of `Control.id` is covered by a Python test only. No golden conformance vector exists, so Python, TypeScript and Rust parity on it is not shown.
- **Done when:** accept vectors (a repeated `id`, an absent `id`) and a reject vector (a non-string `id`) are in the vector set; the three-SDK parity run passes.

#### P1-24 FEP-0005 field table: description of id
- **Gap:** 409 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P1-18.
- **Status:** `done` (2026-12-15). The dated note in `docs/stream-compatibility.md` (`3191b61f`) directs readers to RC4 section 7.4.3. The optional `control.id` string may repeat. Accepted FEPs remain historical records. FEP-0005 is formally Draft. Vectors C27 through C29 were checked.
- **Priority:** low.
- **Serves:** implementers.
- **Depends on:** P1-18 (done); CPU.
- **Source:** `275a619` (P1-18): the `id` row of the field table in `spec/feps/0005-control-events.md` (line 82) still has an empty description.
- **Done when:** the row points to RC4 7.4.3, or a note says that accepted FEPs stay unchanged as the record.

#### P1-25 Register input.stream_id, t_start and t_end in the semconv registry
- **Gap:** 417 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. **Done 2026-12-01 (`68642f4`; recorded R-64):** Registry addition, editorial (no RC5): `input.stream_id`, `input.t_start`, `input.t_end` and `input.is_final` are registered as optional keys with stability Development on the hypothesis input route (`spec/semconv/attributes/trust-decision-input.yaml`, table 6.1.1, section 1.6 entry); generated reference docs and the agreement check updated (`tests/test_semconv.py`). The commit-extent keys (`complete`, `n_words_committed`, `n_words_top1`) stay open: gap 434 = P1-26, decision D-18.
- **Priority:** medium.
- **Serves:** SDK builders, implementers.
- **Depends on:** P14-109 (done); CPU; FEP process.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): `fidetype live` decision refs now carry `input.stream_id`, `input.t_start` and `input.t_end` (besides `hypothesis_id` and `hypothesis_sha256`). These keys are not in the semconv registry (`spec/semconv/`).
- **Done when:** an FEP or registry entry proposes the keys (type, unit, meaning), the generated docs and the agreement check pass; or a dated note says why they stay app-local.

#### P1-26 Register the commit-extent keys of trust_decision (complete, n_words_committed, n_words_top1)
- **Gap:** 434 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P1-25.
- **Status:** `in_progress` (2026-12-15). The independently reviewed FEP-0013 draft in `a6a4d05a` follows D-18 option A. It proposes optional typed fields and makes no normative change. D-43 requests approval for a proposal-only PR and a separate RC5 implementation PR after acceptance.
- **Priority:** medium.
- **Serves:** SDK builders, app makers; safety (`complete` tells an app that only a prefix was committed).
- **Depends on:** P1-25 (done); decision D-18; RC4 tag (D-05) if option A; CPU; FEP process.
- **Source:** `68642f4` (P1-25): the reference text trust layer writes `complete`, `n_words_committed` and `n_words_top1` on a prefix `COMMIT`, and apps read them, but the registry does not list them ([RC checklist](../../spec/release-1.0-rc-checklist.md) section 4). Options: (A) typed optional fields in the 6.1 table (normative, needs RC5); (B) a conventions table without type checks; (C) keep them as custom keys.
- **Done when:** D-18 is decided and carried out: for (A) the 6.1 table, proto, generated docs and a conformance vector carry the keys in RC5; for (B) or (C) a dated note in the spec and the checklist.

#### P1-27 FEP-0001 conformance acted_texts ignores the commit-extent keys
- **Gap:** 509 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-77). Follow-up of P1-26 and P2-83.
- **Status:** `todo`.
- **Priority:** low / medium (owner / spec decision; normative if carried out).
- **Serves:** SDK builders, conformance users; one prefix rule in the conformance profile and in every front end.
- **Depends on:** P1-26 (D-18 option (A), RC5); a spec decision; CPU.
- **Source:** R-77 (P2-83 follow-up `0f1ba27`): FEP-0001 does not define `n_words_committed`, `n_words_top1` or `complete` (`0f1ba27` adds only an informative, non-normative note). The conformance `acted_texts` (Python `src/fidetype/conformance/profiles/fep0001.py` and the Rust copy `sdk/rust/src/profiles/fep0001.rs`) reports the whole `shown[0]` on a prefix COMMIT. This is correct by the current spec. If option (A) of the [RC checklist](../../spec/release-1.0-rc-checklist.md) section 4 is carried out (D-18 chose (A) on 2026-12-03, for RC5), `acted_texts` must cut to the count and withhold on an invalid count.
- **Done when:** with P1-26 carried out as (A), `acted_texts` in Python and Rust cut to `n_words_committed` on a prefix COMMIT and withhold on an invalid count, and new conformance vectors pass in both (normative change); or a dated spec decision says why not.

## P2. Reference SDKs

**P2-03 (2026-12-08).** 5010076e adds a browser WASM file validator. Six Chromium reports matched the native validator built from the reviewed Rust baseline. The combined source build, platform and release evidence remain separate. The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358. The workflow for comparing browser WASM and native Rust from the same checkout passed static review. Execution of that workflow remains pending.

**P2-03 local build (Dec 12).** Done locally (7e78b939, 3042b6eb). Windows GNU native Rust and browser WASM both built offline in debug mode. All 33 source and manifest/lock inputs matched the checkout. Independent headless Edge replay passed all six native/browser report comparisons and both file-picker tests. Hosted release-profile WASM and updated full-kit CI on Linux, Windows and macOS remain unverified.
**Goal:** any decoder or app can emit and read NTS in its own language, with the same behaviour everywhere.

**Status (2026-11-21):** all three SDKs are **published as 0.1.0**: PyPI `fidetype`, npm `@fidetype/sdk`, crates.io `fidetype` (first public release; [P2-08](#p2-08-publishing-prep-for-the-first-release) has the details). The exit criterion "published to its registry with a 0.x version" is met for these three SDKs.

**Status (2026-11-14):** three SDKs exist and give the same verdicts: Python `fidetype` ([Python SDK](../concepts/python-sdk.md)), TypeScript `@fidetype/sdk` ([TypeScript SDK](../concepts/typescript-sdk.md)) and Rust `fidetype` ([Rust SDK](../concepts/rust-sdk.md)). All three are **ready to publish, not published** (P2-06 code part): complete registry metadata, one version source each, changelogs, `twine check` / `npm pack` / `cargo publish --dry-run` clean, CI job `packaging` (and `rust-msrv`) on every push. All three names were free on 2026-11-14. The release process, semver policy and SDK-to-spec version rules are in [docs/RELEASING.md](../../docs/RELEASING.md); the manual-only release workflow (trusted publishing) is `.github/workflows/release.yml` (moved from `docs/` on 2026-11-18); the step-by-step guide for the first release is [docs/publishing-checklist.md](../../docs/publishing-checklist.md) (P2-08). Publishing waits for the user (P2-07: accounts, trusted publishers). Not started: C core, C#, Kotlin, WASM. The package names differ from the table below (`@fidetype/sdk`, crate `fidetype`).

**P2-06 packaging (2026-12-16).** Still `in_progress`. [4dc089e4](../../tools/packaging/README.md) Offline artifact audit covers vcpkg, Conan, Maven and NuGet. All 26 generated checks passed after CMake comment and ZIP directory fixes. Release CI for these four remains open. No publication.

**P2-06 packaging (2026-12-15).** Still `in_progress`. In `12495299`, a fresh offline Release build and a relocated C consumer passed ABI and generated-frame checks. Eight tests and four independent checks passed. The new vcpkg and Conan CI workflow passed 19 offline checks and seven independent checks. Hosted Local C packages run 49686313744 at `206604b7` built both vcpkg and Conan packages and ran their installed consumers. The `local-maven.yml` workflow in 73316973 passed independent static review. All 12 pin tests and the local Windows consumer passed. The official ZIP pins were verified. The readiness guide in `f1455f00` distinguishes package checks from registry publication. Hosted run 49706552207 at `2a5ad626` passed both Maven package consumer builds. The remaining non-primary registry publication flows are unimplemented and unauthorized. Hosted run 49680905653 passed the separate local NuGet consumer check.

**P2-06 packaging (2026-12-12).** Python, TypeScript and Rust shipped 0.1.0 on Nov 21. The C ABI, C# SDK and Kotlin SDK exist. Packaging for vcpkg/Conan, NuGet and Maven is in progress. Registry accounts remain under P2-07. The local Kotlin Maven JAR and POM passed an offline consumer check on Windows x64. The guide now resolves the native directory before switching projects. NuGet native-library selection passed on .NET 6. At that time, .NET 8 SDK pack, restore and execution were pending. All 43 C source files staged for vcpkg and Conan matched revision 1e944799. CMake target checks passed. Builds and consumer runs through the actual package managers remain pending. The cached Windows package passed four standalone C consumer checks, including runtime ABI and prefix refusal.

Conan 2.35.0 completed a local recipe export. All 43 exported source files matched 1e944799. The new NuGet workflow passed static review. Actual Conan and vcpkg builds and .NET 8 pack, restore and consumer execution remain unverified.

> **Decision (2026-11-14):** The NTS 1.0 SDKs are **Python, TypeScript and Rust**. The C core (`libnts`) moves to after 1.0. It is still planned, for embedded devices and FFI use. Reason: the three SDKs exist, pass the same 283 conformance vectors and are ready to publish. C is not started. Earlier plan (replaced): C core at priority 2 and the gate "Spec 1.0 RC + Python/C 1.0". Diagram `11-roadmap-standard` ([diagrams](../diagrams/index.html)) now shows the gate "Spec 1.0 RC + Python/TS/Rust 1.0".

### Deliverables
| SDK | Role | Package | Priority |
|---|---|---|---|
| **Python** (`fidetype`) | First-class. Research, decoders, trust layer, benchmark | PyPI | 1 |
| **TypeScript/JS** (`@fidetype/sdk`) | Web apps, AAC web apps, WebSocket client, browser demo | npm | 1 |
| **Rust** (`nts`) | Safe native core; collector components; WASM for the browser | crates.io | 1 |
| **C core** (`libnts`, C11) + C++ header wrapper | Devices, firmware, toolkit plugins (BCI2000, OpenViBE), FFI core for other bindings. After 1.0 (decision 2026-11-14). **Replaced by D-20 (2026-12-03): a thin C ABI over the Rust SDK, crate `fidetype-c` in `sdk/c`. Done with caveats (R-71); see P2-02 below** | vcpkg, Conan; nanopb for MCUs | 2 |
| **C#** | Windows input (Text Services Framework), Unity | NuGet | 4 |
| **Kotlin** | Android input (IME), BLE devices | Maven Central | 4 |

- One **shared conformance suite** (P7) runs in the CI of every SDK.
- Same API shape in each language: `StreamWriter`, `StreamReader`, `validate()`, event types, semconv constants (generated).
- C# and Kotlin may wrap the C core or Rust (choose by a small FEP).

#### P2-01 Python SDK 1.0
- **Status:** `done` (2026-12-16, [71b88781](../../docs/sdks.md#write-a-versioned-stream-and-inspect-decisions)). Versioned 1.0 Python streams retain the legacy default. Checked decision logs cover text, intent and control. Review findings on cancellation, quality, invalid scores and replay were fixed. Local CPU checks passed 296, skipped two for jsonschema and deselected seven. Focused re-review passed 68. With jsonschema isolated in TEMP, all 184 tests in test_intent_trust.py, test_control_trust.py, test_sdk_decisions.py and test_sdk.py passed with zero skips, including both previously skipped checks. No release. Hosted CI queued.
- **2026-12-16, 84ce7591.** Python JSONL export preserves dense normalization and distinct frame times. The writer blocks end during a pending write and retains accepted frame times and counts if flush fails. Independent review passed after both fixes. All 50 focused Python writer cases and 14 export checks passed locally. P2-01 remained open at that point.
- **2026-12-15.** Commit 4f957afd reached main. Python, Rust and TypeScript writers reject frame times that collide after rounding to nine decimal places. Python also rejects invalid signal-quality units. Python and TypeScript guard against reentrant frame writes from callbacks. Independent review passed after the TypeScript reentry finding was fixed.
- **SDK follow-up.** The full-width sparse reader fixes passed review and reached main in 3c7fa58a. See P1-01 above.
- **2026-12-15.** See the P1-01 rechecks for profiles, sparse rest mass and HYP-5 writers through `c6fcd70c`.
- **Earlier status:** `in_progress` (2026-12-15). Commit `bc5b7704` added 58 generated Python semantic convention keys. Generator parity and 332 uses in vectors were verified. After the YAML workflow coverage fix, 129 local tests passed with no skips. Both SDK guide examples passed (stream round trip and semantic convention keys). Hosted CI verification and the full Python SDK 1.0 requirements remained open at that point.
- **2026-12-15, a0fe7b60.** The Python GEN-7 reader stops at the first end, rejects invalid prefixes and honors header resets. For JSONL files and stdin, `nts-conform check` separates streams before the first end and reports each independently. Checks passed across 24 focused tests, 36 kit cases and 162 report comparisons, plus independent rechecks. Standalone checks return structured failure reports for malformed profile values. Unknown profile strings fail when the version is omitted or set to 0.1 or 1.0. Newer minor versions ignore unknown strings without crediting profile coverage. Independent review passed 72 malformed-value comparisons and 144 enum comparisons.
- **Done when:** The Python SDK meets the 1.0 requirements for the full event model, writer, reader and generated semantic convention constants.

**P2-02 C / C++ interface: `done` with caveats (2026-12-03, records R-71).** Decision D-20 (owner, 2026-12-03) chose option (B): a thin C ABI over the Rust SDK (cbindgen header) plus a header-only C++ wrapper. Option (C), a small C11 encoder for microcontrollers (nanopb), comes later and only if a user asks. This replaces the separate C11 core `libnts` of decision R-22.
- **Done:** crate `fidetype-c` in `sdk/c` (shared and static library over the `fidetype` crate; the Rust API does not change). Header `include/fidetype.h` made by cbindgen 0.27.0, with a staleness test. Opaque handles, status codes, explicit free functions; no panic crosses the boundary. It exposes the version, the last error, the trust core (decide commit / offer / withhold), the decision tracker and the stream validator. 8 FFI tests (all trust-core golden vectors equal through C). The C example builds and runs as C99 and as C++ in CI; MSRV build in CI. Commits `3ac37b2` (C API), `be48149` (10 independent-review fixes: NUL becomes U+FFFD, `uint8_t` flags, raw-pointer frees, `try_with` for thread-local state, `needs_n_frames`, more golden comparisons), `4f5093a` (CI: C++ link fix).
- **Caveats (open items):** no CMake or pkg-config files (gap 473 = [P2-68](#p2-68-c-api-cmake-package-and-pkg-config-files)); frame rows only through `ft_validator_last_row` (gap 474 = [P2-69](#p2-69-c-api-frame-row-access-only-through-ft_validator_last_row)); no C API in the release workflow, so no prebuilt libraries are published (gap 475 = [P2-70](#p2-70-c-api-in-the-release-workflow-prebuilt-libraries)); the header-only C++ wrapper of option (B) does not exist yet (gap 476 = [P2-71](#p2-71-c-api-header-only-c-wrapper)). The nanopb encoder (option C) stays unscheduled until a user asks.

### Exit criteria
- Each SDK passes 100 % of the conformance kit in CI on Linux, Windows and macOS.
- Each SDK is published to its registry with a 0.x version and a compatibility-matrix entry.
- Python, TypeScript and Rust reach **1.0** with spec 1.0 RC (decision 2026-11-14; before: Python and C). The C core follows after 1.0.

**Effort:** 40–70 agent-days (about 6–12 per language). User: registry accounts and publish tokens (**user-owned**). **Depends on:** P1 schema (generated code).

#### P2-04 TypeScript/JS SDK with WebSocket client
- **Status:** `done` (2026-12-15). The TypeScript SDK (`@fidetype/sdk` 0.1.0) exports `subscribeEvents` and `DecisionSubscriber`. Commit `e1de346d` added the WebSocket client, `ae1821ec` updated version handling and `7e78b939` updated replay forwarding. Nine focused tests passed. Local Edge replay delivered five decisions in order. Registry publication is separate.
- **Done when:** A browser app can use the SDK WebSocket client to receive decisions in stream order.

#### P2-08 Publishing prep for the first release
- **Status:** `done` (2026-11-18). Publishing itself waits for the user (P2-07, M7-09).
- **Release done (2026-11-21, about 21:00):** first public release 0.1.0 is complete (checklist step I-4). P2-07, M7-09 and M7-08 are `done`. PyPI [fidetype](https://pypi.org/project/fidetype/) (trusted publishing, provenance), npm [@fidetype/sdk](https://www.npmjs.com/package/@fidetype/sdk) (provenance), crates.io [fidetype](https://crates.io/crates/fidetype) ([docs.rs](https://docs.rs/fidetype/0.1.0)). Site [zhangzibo.github.io/fidetype](https://zhangzibo.github.io/fidetype/) deploys on every push to `main` (user decision, commit `f64b65a`). GitHub releases py-v0.1.0 (Latest), ts-v0.1.0, rs-v0.1.0. Next release: the npm and crates.io trusted publishers are not set, and the one-time tokens expire on 2026-11-28 ([RELEASING.md](../../docs/RELEASING.md) section 3.1).
- **Release progress (2026-11-21):** the user chose "all recommended" for decisions D1-D9 (D6 had no recommendation, so it stays as is: the dashboard is included). Release commit `6579534` (0.1.0 for Python, TypeScript and Rust; CI 31 / 31 green). Tags `py-v0.1.0`, `ts-v0.1.0` and `rs-v0.1.0` on `6579534` were pushed at the user's request. P2-07 and M7-09 are in progress: the uploads (accounts, PyPI, npm, crates.io, Pages, GitHub releases) are the user's steps.
- **Result:** dry runs of the three packages pass (`twine check --strict`, `npm publish --dry-run`, `cargo publish --dry-run --locked`); a clean install of the wheel runs `fidetype conformance --profile fep-0001` (66/66). The names `fidetype` (PyPI, crates.io) and `@fidetype/sdk` (npm) were free on 2026-11-18. Author `Zibo Zhang` in all manifests and `CITATION.cff`; crate `homepage`; SDK READMEs with absolute links (npm and crates.io pages). The release workflow is now `.github/workflows/release.yml` (manual trigger only). New manual-only `.github/workflows/pages.yml` and `tools/site/build.js` (assembles `_site/` from the existing pages and checks local links). Step-by-step guide with time per step and the user decisions: [docs/publishing-checklist.md](../../docs/publishing-checklist.md).

#### P2-09 CI matrix: Python 3.13+ and Windows and macOS for the three SDKs
- **Gap:** 60 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P2-08, closed 2026-11-18). Follow-up of P2-08.
- **Status:** `done` (2026-11-18, green run 44369685042).
- **Result:** `.github/workflows/tests.yml`: full pytest suite on Linux 3.12 / 3.13 / 3.14, Windows 3.12 / 3.13, macOS 3.13 (inside `conformance-os`); job `conformance-os` (Windows, macOS): Python wheel smoke test + `fidetype conformance` + `nts-conform kit --require-level trust-ready`, TypeScript `npm run ci`, Rust `cargo test` + `fidetype-rs conformance` (vectors and kit). Job `all-green` fails when any job fails. Classifiers 3.12-3.14. Platform fixes: `.gitattributes` keeps the live model assets LF (pinned SHA-256); NaN-aware GuardScore comparison in tests (Python 3.13 dataclass `==`); `FIDETYPE_LATENCY_TOLERANCE` 4 on macOS for wall-clock test bounds. Release and pages workflows stay manual (`workflow_dispatch` only). Open: the branch rule that requires `all-green` (P2-11, owner) and Python 3.15 (P2-10).
- **Depends on:** P2-08 (done).
- **Source:** P2-08: CI runs the Python tests on Python 3.12 and Linux only. `requires-python = ">=3.12"` lets pip install the package on 3.13 and 3.14 without a test. The P2 exit criteria ask for the conformance kit on Linux, Windows and macOS.
- **Done when:** CI runs the Python tests on 3.12, 3.13 and 3.14 (Linux) and the conformance suites of the three SDKs on Windows and macOS; the classifiers list each tested Python version; a red platform blocks the merge.

#### P2-10 Python 3.15 in the CI matrix
- **Gap:** 64 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P2-09). Follow-up of P2-09.
- **Status:** `done` 2026-12-16 ([1471930f](compute-setup.md)). Named blocker alternative only. The h5py 3.16.0 PyPI release has 47 wheels among 48 files and no cp315 wheel. A free-threaded ABI cannot substitute for standard Linux CPython 3.15. CI and classifiers remain through 3.14. No 3.15 support claim.
- **Earlier status:** The 2026-12-15 PyPI check found no `cp315` wheel for h5py 3.16.0. Python 3.15 CI still awaits that external dependency.
- **Depends on:** h5py wheels for CPython 3.15 (outside the project).
- **Source:** P2-09: Python 3.15.2 is out. h5py 3.16.0 (dev extra `[emg2qwerty]`) has no cp315 wheel in `uv.lock`; the other locked packages have one or are pure Python.
- **Done when:** the `pytest` job runs on Linux with Python 3.15 (green), and the classifiers list 3.15; or a note says which package still blocks it.

#### P2-11 Required status check on main
- **Gap:** 65 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P2-09). Follow-up of P2-09.
- **Status:** `done` (2026-11-22, user decision "all recommended"; set with `gh api` by an agent): ruleset id 27878244 "main: require CI (P2-11)" (enforcement `active`, target the default branch `main`), rule `required_status_checks` with the contexts `all-green`, `tutorials (ubuntu-latest, py3.12)` and `tutorials (windows-latest, py3.12)` (integration GitHub Actions, id 15368), strict policy off; bypass actor = repository role Admin (id 5), mode `always`, so the owner's (and the agents') direct pushes to `main` still work (git reports "Bypassed rule violations"); no review rule; no classic branch protection; no other setting changed. Decision for direct pushes: they stay allowed for the owner through the admin bypass; pull requests need the three checks green before merge. Gap 65 closed.
- **Depends on:** the repository owner (GitHub settings).
- **Source:** P2-09: the `all-green` job of `tests.yml` fails when any job fails, but `main` has no branch rule (`gh api .../branches/main/protection`: 404), so a red platform does not block a merge.
- **Done when:** a ruleset on `main` requires the `all-green` check for pull requests, and the decision for direct pushes (agents push to `main`) is written down.

#### P2-05 C# and Kotlin bindings
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `in_progress`. 5010076e adds C# and Kotlin tracking through the C ABI. The Windows process-owned TSF document and simulated Android IME consumer passed. Platform coverage and release gates remain open.
- **Earlier evidence:** `in_progress`. `71f83fd`. C# and Kotlin stream validation bindings landed. Remaining binding surfaces and platform runs are tracked separately.
- **Scope:** C# and Kotlin bindings for Windows and Android consumers. The SDK deliverables above call for a small proposal choosing the binding boundary and shared conformance coverage.

#### P2-12 iOS (Swift) binding and a mobile build check
- **Gap:** 113 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P2-05.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `in_progress`. `71f83fd`. The built Android test APK and Swift package landed. Desktop vector parity passed. Independent successful Android instrumentation and iOS simulator CI runs are still required.
- **Depends on:** P2-02 (C core) or a C ABI on the Rust SDK (choose by a small FEP, as P2 says for C# and Kotlin); P2-05 (Kotlin, Android).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" The Python, TypeScript and Rust SDKs exist and give the same verdicts (not published). P2-05 plans Kotlin (Android IME) and C# (Windows TSF). No item plans iOS. Per-language API reference docs are already planned (P8-05, [docs site plan](docs-site-plan.md) task T11: autodoc, TypeDoc, rustdoc); this item does not repeat them.
- **Done when:** A Swift package reads and validates NTS on iOS through the chosen core and passes the conformance vectors in CI (macOS runner, iOS simulator). An Android build of the same core runs the vectors in CI (with P2-05). The compatibility matrix lists both.

#### P2-13 CI latency-budget tests flake on shared runners
- **Gap:** 124 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a CI failure). Follow-up of P2-09.
- **Status:** `done` (2026-11-21). Gap 124 closed: 20 consecutive green `tests` runs since the change (44915291894 to 44928984469, `d3511df`); no run in the streak had a failed attempt 1 and no collector gate failed. Progress before (commit `4f74ca2`): CI gate mode in `src/fidetype/collector/latency.py`: strict locally; on CI (`GITHUB_ACTIONS` / `CI`) the median is strict in every run and the p95 is the best of up to 3 fresh runs, only after a tail-only failure (`FIDETYPE_LATENCY_GATE` overrides). The gate report names the tail stage (receive or pipeline). Docs: docs/collector.md "Gate modes (P2-13)". Cause evidence: run 44913077810 attempt 1, receive p95 52.8 ms (max 117.2 ms) vs pipeline p95 1.27 ms, so a runner stall, not our code. Green `tests` runs since the change: 4 of 20 needed (44915291894, 44915895663, 44915904168, 44919622175).
- **Depends on:** P2-09 (done: CI matrix; `FIDETYPE_LATENCY_TOLERANCE` is 4 on macOS only).
- **Source:** CI run 44673291448 (2026-11-20 UTC, commit `8180a30`) failed. The test `tests/test_collector_pipeline.py` measured the emg-key WebSocket latency at p95 320 ms. The budget is 50 ms. The runner was windows-latest with Python 3.12. The rerun passed. Wall-clock budget checks on shared CI runners depend on the runner load, not only on our code.
- **Done when:** The wall-clock budget assertions in CI are either marked as performance tests that run only under the isolation runner or locally, or use a CI-specific tolerance with the strict budget checked in a dedicated performance job. The flake does not recur in 20 consecutive CI runs.

#### P2-14 Windows pytest CI job within its job timeout
- **Gap:** 154 of the [open-gap list](open-gaps.md) (added 2026-11-21 from CI runs). Follow-up of P2-09.
- **Status:** `done` (2026-11-21; commits `d0f0d34`, `2af928f`). The pytest jobs are sharded by whole test files with measured weights (`tests/conftest.py` `--shard K/N` and `--file-durations`; `tests/shard_weights.json`; `tests/test_shard_split.py`): 3 shards per Windows Python, 2 per ubuntu Python. `timeout-minutes` stays 30; coverage unchanged. 13 consecutive green `tests` runs (need: 10): 44889116085, 44889286346, 44892071579, 44892213002, 44892707275, 44894980699, 44895398281, 44895851514, 44896306731, 44896959230, 44897313435, 44897568907, 44906980131. Slowest pytest job per run in the last 8 runs: 12.5, 12.9, 12.4, 11.7, 12.5, 11.8, 12.3, 11.4 min (first 5 runs: slowest 12.3 min).
- **Maintenance:** refresh `tests/shard_weights.json` from the `json:` line of `--file-durations` when a shard goes above about 20 min.
- **Follow-up:** gap 156 = [P2-15](#p2-15-faster-slow-test-fixtures-hybrid_setup-and-streaming-calibration) (faster slow fixtures, low priority).
- **Depends on:** P2-09 (done: CI matrix). Not the same issue as gap 124 = [P2-13](#p2-13-ci-latency-budget-tests-flake-on-shared-runners): P2-13 is a latency-assertion flake; this item is the total job time.
- **Source:** CI runs 44881145511 (`96cec56`), 44882224116 (`76747e8`), 44882979465 (`dcc344b`) and 44883759336 (`534feae`), 2026-11-21 UTC. The job `pytest (windows-latest, py3.12)` stopped at the 30-min `timeout-minutes` of `.github/workflows/tests.yml` (status cancelled). The tests passed until the stop. The `all-green` check failed. Run 44884477288 (`6de1779`) passed in about 22 min; in that run `pytest (windows-latest, py3.13)` took about 25 min.
- **Done when:** the Windows pytest jobs finish within their timeout (a raised timeout with a stated reason, or a sharded suite) in 10 consecutive CI runs, and the job times are reported.

#### P2-15 Faster slow test fixtures (hybrid_setup and streaming calibration)
- **Gap:** 156 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P2-14). Follow-up of P2-14.
- **Status:** `done` (2026-11-21; commits `ee590af`, `03d2308`). Exact CTC beam finalize speed-up: batched numpy n-best marginals (same floats as before) and `frame_only=True` in the trust drop-in decoders. Config ids, sheets, views and events are identical to HEAD; assertions unchanged. CI windows py3.12: `hybrid_setup` 27.53 s (run 44912022087) and 27.31 s (run 44913077810), was 121 s; streaming setup 22.85 s and 20.88 s, was 91 s. `tests/shard_weights.json` refreshed from run 44912022087.
- **Follow-ups:** gap 162 = [P2-16](#p2-16-hybrid_setup-margin-under-25-s-on-windows-ci) (`hybrid_setup` margin); gap 163 = [P3-14](#p3-14-re-measure-the-implant-logits-latency-after-p2-15) (`implant-logits` latency tables).
- **Depends on:** P2-14 (done). CPU.
- **Source:** P2-14 (2026-11-21, `--file-durations` on CI, windows py3.12): the module fixture `hybrid_setup` in `tests/test_trust_hybrid_commit.py` takes 121 s; the setup of `test_calibrate_streaming_end_to_end` in `tests/test_trust_stream_commit.py` takes 91 s.
- **Ideas:** a cached or precomputed calibration.
- **Done when:** both take less than 30 s on windows py3.12 CI, with all assertions unchanged, and `tests/shard_weights.json` is refreshed.

#### P2-16 hybrid_setup margin under 25 s on windows CI
- **Gap:** 162 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P2-15). Follow-up of P2-15.
- **Status:** `done` (2026-11-21; commits `24b7cc7`, `873f068`). Gap 162 closed. Exact speed-ups: `PrefixReuseSearch` + `IncrementalPrefixBeam.fork()` in the trust drop-in decoders (about 35 % of the frames pushed); faster `_align_group` Viterbi (`_viterbi_fast`, same tie choice, NaN / +inf fallback). Same config ids, sheets, views and events as HEAD; 16,488 randomised comparisons, 0 mismatches; assertions unchanged. CI windows py3.12 `hybrid_setup`: 21.06 s (run 44931534102), 14.58 s (run 44932516115), 20.99 s (run 44932516115 attempt 2); was 27.5 s. `tests/shard_weights.json` refreshed from run 44931534102.
- **Depends on:** P2-15 (done). CPU.
- **Source:** P2-15 (2026-11-21, commits `ee590af`, `03d2308`): `hybrid_setup` takes 27.53 s (run 44912022087) and 27.31 s (run 44913077810) on windows py3.12. This is under the 30 s target, but the margin is small.
- **Ideas:** the beam push, `_align_group`.
- **Done when:** `hybrid_setup` stays under 25 s on windows py3.12 CI in 3 runs, with all assertions unchanged.

#### P2-17 LF line endings for shell scripts
- **Gap:** 213 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the rental kit). Follow-up of P2-09.
- **Status:** `done` (2026-11-24, commit `c53e6d8`). Gap 213 closed. `.gitattributes` keeps LF bytes for `*.sh`. Full suite 1940 passed, 45 skipped on `c53e6d8`; wording check 0 ids. Low priority.
- **Serves:** research labs, small teams.
- **Depends on:** rental kit `aa91210` (done); `.gitattributes` is a shared file; CPU. Low priority.
- **Source:** plan agent report (2026-11-23, commit `aa91210`): `tools/rental/setup_cuda.sh` runs with bash on a Linux machine. A Windows checkout with `core.autocrlf=true` can write CRLF line ends, and bash then fails. `.gitattributes` has no rule for `*.sh`.
- **Done when:** `.gitattributes` has `*.sh text eol=lf`, the script is renormalised, and a check shows LF bytes in a fresh checkout.

#### P2-18 MIOpen BatchNorm kernel on gfx1101
- **Gap:** 249 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P16-07, M0-14.
- **Status:** `in_progress` 2026-12-16 ([6b9fc4d2](../questions/compute-setup.md)). Toronto now restores the MIOpen setting after training. Both BatchNorm trainers are covered. The gfx1101 hardware smoke remains pending. Earlier record. (2026-12-15). The 6eff744a mock gfx1101 probe passed 18 synthetic tests and 14 independent checks. Real hardware verification and the Toronto wrapper remain open.
- **Serves:** contributors with AMD GPUs.
- **Depends on:** CPU and a short GPU smoke.
- **Source:** A1 fix (`5f51e28`): the MIOpen BatchNorm kernel does not compile on gfx1101; any BatchNorm model needs `torch.backends.cudnn.enabled = False`.
- **Done when:** the [compute-setup](compute-setup.md) page and the GPU smoke test (`tools/env/gpu_smoke.py`) record the problem and check the workaround; every GPU wrapper with BatchNorm sets it; or a newer ROCm build fixes it and the smoke test shows that.

#### P2-19 No-sync training feed: fix the pinned-buffer race
- **December 12 batch.** The pageable and asynchronous candidates passed 71 CPU checks, including source lifetime, error drains and cached-candidate resume with a recomputed finite control floor before summary publication. The earlier nonfinite GPU curves remain the measured result. A fresh-process GPU curve against A_base and a speed measurement remain open. The corrected pageable guide distinguishes fresh-control pause (exit 3), failed control validation (5) and completed-run refusal (2).
- **Gap:** 274 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `in_progress`. **Update 2026-12-02 (R-65):** GPU stress + bench ran after E2 (`7ac0cce`). Stress: exit 0, 0 mismatches (old-feed control also 0). Bench: `B2_nosync_fixed` 129 / 200 and `H2_hybrid_nosync_fixed` 287 / 300 non-finite losses. **FAILED: the done-when is not met; the item stays open.** The first bench report said "curve ok" for B2; that was false (a `curve_check` NaN bug, gap 447 = P2-64, fixed in `9040bfe`). The no-sync feed stays unused. Started 2026-11-29. **Update 2026-11-29 (R-50):** fix committed as feed `nosync2` in `f667b2d` (`PinnedRing`) + a GPU stress script. The GPU stress test is not run yet (after E2 ends).
- **Priority:** high (it blocks the no-sync speed-up).
- **Serves:** contributors with AMD GPUs; every new GPU training run.
- **Depends on:** the speed bench code (`52bbc58`, `1428701`); CPU tests and a short GPU curve check (after E2 or in a GPU slot the orchestrator approves). Another agent works on the fix (2026-11-29).
- **Source:** Speed bench run 1 (2026-11-28 about 22:20-22:40, 0.312 GPU h): every no-sync variant gave non-finite losses, also with the native GRU (`B_nosync` 199 / 200, `H_hybrid_nosync` 298 / 300). Likely cause: pinned host buffers made in the prefetch thread are freed after the step while their non-blocking copies can still be queued, so the next batch can overwrite them before the copy. The broken process state also spoiled later variants in the same process. The no-sync feed is not used in any run. Fix in progress by another agent (2026-11-29).
- **Done when:** a fixed no-sync feed passes the GPU loss-curve check of the bench against `A_base` (0 non-finite losses, first 10 steps and 25-step windows within the limits) in a fresh process, and the bench reports its speed-up.

#### P2-20 HIP graphs probe for the GRU step on Windows ROCm
- **Gap:** 275 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** contributors with AMD GPUs.
- **Depends on:** the speed bench (`52bbc58`); the local GPU (short probe).
- **Source:** Speed audit `52bbc58`, item 8: HIP graphs for the GRU stack per padded shape may give 1.5-2.5x (estimate only), because the step is partly bound by kernel launches. Effort is high: about 20 padded lengths x batch sizes, the CTC host sync, and unknown HIP-graph support in ROCm on Windows. The audit says to try it only if the MIOpen GRU and the hybrid GRU fail; MIOpen fails (gap 276), the hybrid GRU works (1.23x with CPU interference, about 1.6-1.75x in clean windows).
- **Done when:** a short probe reports whether HIP-graph capture and replay of the GRU stack works on this build (torch 2.9.1+rocm7.2.1, gfx1101), with the speed-up and the bench grad and loss-curve checks; or it records the error.

#### P2-21 MIOpen GRU on Windows ROCm
- **Gap:** 276 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of P2-18, R-48.
- **Status:** `done` 2026-12-16 ([6b9fc4d2](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-miopen-gru.md)). Stop GRU retries on the two tested Windows builds after both compiler failures. Synchronous hybrid passed at 1.70 times native throughput. No MIOpen pass or WSL test.
- **Priority:** medium.
- **Serves:** contributors with AMD GPUs.
- **Depends on:** a supported setup: WSL2 + Linux ROCm, or a later nightly build; the speed bench grad and loss-curve checks.
- **Source:** Speed bench run 1 (2026-11-28): the MIOpen GRU grad check raised `miopenStatusUnknownError` (a HIPRTC JIT compile failure on Windows); variants `C_miopen` and `D_miopen_nosync` were skipped. A probe in a separate nightly venv `C:\venvs\fidetype-rocm-nightly` (torch 2.16.0a0+rocm10.3.0a20261128, which has the fix PR rocm-libraries#13437) still fails, with a new HIPRTC compile error in `gridwise_generic_reduction_first_call_multiblock_reduce_partial_dims.cpp`. The audit expects 2-4x from MIOpen if it works (estimate).
- **Done when:** the MIOpen GRU passes the bench grad check and loss-curve check in some supported setup (for example WSL2 + Linux ROCm, or a later nightly), and the [compute-setup](compute-setup.md) page records the setup; or a recorded reason says why we stop trying.

#### P2-22 bf16 out-of-memory error in the speed bench
- **Gap:** 277 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `todo` 2026-12-16 ([6b9fc4d2](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-bf16-oom.md)). The failed bf16 variant used native GRU with asynchronous input. Cause unproven. A fresh synchronous hybrid or fused run with timing, peak memory and curve check remains outstanding.
- **Priority:** medium.
- **Serves:** contributors with AMD GPUs; new GPU training runs.
- **Depends on:** the speed bench; a fresh process with a sync feed; the local GPU (short run).
- **Source:** Speed bench run 1 (2026-11-28): `F_best_bf16` failed with HIP out of memory (26.42 GiB reported allocated on a 16 GiB card). It ran after the broken no-sync variants in the same process, so the broken process state can be the cause. M4-12 measured bf16 as 7x slower with the native GRU. The reference nejm-brain-to-text trainer uses bf16 (about 0.1 s/step on an RTX 4090; GRU research 2026-11-29).
- **Done when:** bf16 runs in a fresh process with a sync feed (hybrid or fused GRU), and the bench reports s/step, peak GPU memory and the loose loss-curve check; or the cause of the out-of-memory error is named.

#### P2-23 Speed audit of the causal-conv trainer
- **Gap:** 280 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done`. **Done 2026-12-02 (GPU bench `7ac0cce`; recorded R-65):** Audit `91cd7b8` plus the GPU bench (2026-12-02 14:43-14:54, GPU clock 0.175 h, cap 0.5 h; [README](../../experiments/2026-11-29-conv-speed-bench/README.md)). All variants have 0 non-finite losses; grad checks ok (fast conv output error 8.3e-8, max gradient error 1.1e-5). Speed vs `A_base` (0.346 s/step): `B_prefetch` 1.17x, `C_dwfast` 1.02x, `D_dwfast_prefetch` 1.11x, `S_shift` 0.81x, `E_best_fusedadam` 1.16x, `F_best_bf16` 1.56x (35 % less memory; loose curve check). `A_repeat` was 1.07x, so the noise is of the same size as the `B_prefetch` gain. **Recorded "no" for each finding (records R-65):** `C_dwfast`, `D`, fused AdamW and `S_shift`: no (no gain or slower). `B_prefetch`: no amendment for Plan B (it started 2026-12-02 14:55 without it) or Plan A (a 1.17x gain near the noise floor does not justify an amendment after the user's approval). bf16: no for Plans A and B (it changes results); a new conv plan may choose it in its pre-registration (option recorded in the bench README). Note: this is an orchestrator-side judgement; it can become a roadmap item if a later plan needs the speed.
- **Priority:** medium.
- **Serves:** research labs; the F3 runners (Plans A and B).
- **Depends on:** the F3 runner code (`f3s.py`); CPU first, then a short GPU bench. Another agent works on it (2026-11-29, a new conv speed-bench folder).
- **Source:** Speed audit `52bbc58`, scope: the F3 runners use a different causal-conv model (about 0.31-0.33 s/step); only the CPU rule and the no-sync feed apply to them, and they were not benchmarked. Plans A and B (about 7.6 + 14.4 GPU h expected) use this trainer. Started 2026-11-29 by another agent.
- **Done when:** a written audit of the conv trainer (facts vs estimates) and a GPU bench with grad and loss-curve checks are committed; each finding becomes a roadmap item or a recorded no.

#### P2-24 Trainers retry os.replace saves on Windows
- **2026-12-15.** The P14-65 retry race fix in 6eff744a passed 16 tests and 12 independent probes. Automatic review rejected the local commit citing a prior Git hold. The owner later lifted the hold and the fix landed on main. The onset fit cache remains frozen under P4-12.
- **Gap:** 281 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-47.
- **Status:** `in_progress`. 0ffedd44 protects shared replay checkpoint publication. 9b14b727 extends bounded Windows retries to historical trainers and speed benchmarks. The onset fit cache still requires its separately reviewed change after the P4-12 freeze.
- **Priority:** high (a crash risk for long runs).
- **Serves:** every long GPU job on Windows.
- **Depends on:** CPU tests. New runs only: a running job is not changed.
- **Source:** Live training viewer (`d6eec25`, `tools/live_view/README.md`): on Windows, `os.replace(tmp, target)` fails with "Access is denied" while any other process has `target` open, even with FILE_SHARE_DELETE (measured: 16,054 of 23,564 replaces failed under a read loop). `train.py` writes `latest.pt` this way, and the E2 runner writes all its JSON files this way. The viewer avoids such reads, but any other reader (an editor, an indexer, an antivirus scan) can crash a job.
- **Done when:** the save helper of every trainer and runner for new runs retries `os.replace` with a short back-off and logs each retry; a CPU test holds the target open and checks that the save succeeds after the handle closes; the experiments README states the rule.

#### P2-25 GPU-job priority and CPU-isolation rule
- **Gap:** 282 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done`. **Done 2026-12-02 (`ec96c30`, review fixes `f80abce`; recorded R-67):** `fidetype.utils.isolation` has a `gpu` class (background CPUs, Normal priority, 2 CPU threads by default) and `is_gpu_class()`; `fidetype.utils.parallel` counts gpu jobs; `experiments/README.md` states the priority rule with the gpu class. Earlier part `b127fec` (GPU launchers start at Normal priority). The frozen E2 runner and the queued Plan A / B runners are not changed. Earlier: **Update 2026-11-30 (R-52):** partly met by `b127fec` (GPU launchers and the queue start runs at Normal priority; the pause tool's resume sets Normal). Left: the "gpu" isolation class and the working rule.
- **Priority:** high (CPU load slowed GPU jobs 1.5-3.8x).
- **Serves:** every GPU job on this machine.
- **Depends on:** `fidetype.utils.isolation`; the GPU launchers. The E2 `launch.py` changes only between runs (no change to a running job's code).
- **Source:** Speed audit `52bbc58`, item 1: CPU load from agent tests slowed the trainer by 1.5-3.8x (E2 fits 1.03-1.15 s/step, 1.8-4.35 s/step under load). The audit proposes a "gpu" isolation class (normal priority, own physical core) and agent CPU tests in "background" on the other cores. E2 relaunch 2026-11-29 00:32: `launch.py` set BelowNormal priority again; the orchestrator raised it to Normal by hand.
- **Done when:** `fidetype.utils.isolation` has a "gpu" class (normal priority, a reserved core); GPU launchers for new runs use it and do not lower the priority on relaunch; the rule "no CPU-heavy agent work on the GPU trainer's cores" is in the working rules and the [compute-setup](compute-setup.md) page.

#### P2-26 Docs: CPU-only runs need HIP_VISIBLE_DEVICES=-1
- **Gap:** 283 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done` (2026-11-29, `b127fec`; recorded by R-52). The rule is in CONTRIBUTING.md, compute-setup and the experiments README; `tests/test_cpu_only_env.py` finds no empty value in the code, the docs and the experiment folders from 2026-11-28 on. Recorded reason: older experiment folders are a finished record and are not changed.
- **Priority:** medium.
- **Serves:** contributors with AMD GPUs; every CPU-only agent run.
- **Depends on:** CPU, text only (and a small check). Files of other agents' running work are changed only after that work ends.
- **Source:** Speed audit `52bbc58`, section 1.1: `HIP_VISIBLE_DEVICES=""` does not hide the GPU on this build (`torch.cuda.is_available()` stays True); `-1` hides it. Some files still use empty values, for example the Plan A and Plan B READMEs (`experiments/2026-11-28-f3-same-user-pretraining/`, `experiments/2026-11-28-f3-emg-vs-scratch-seeds/`), B1 amendment 1 (F21) and `tools/live_view/snapshot.py`.
- **Done when:** the [compute-setup](compute-setup.md) page states the rule; every README, plan and launcher that wants CPU only uses `-1` (or checks that `torch.cuda.is_available()` is False); a hygiene check or test finds no empty value in a CPU-only command.

#### P2-27 Dry-run resume tests in a new process
- **Partial 2026-12-16.** [64c215b8](../../tests/test_e1_logits_restart.py) Generated E1 logits tests cover fresh-process resume after one and two completed models. Resumed files matched uninterrupted outputs byte for byte. Other restart paths including frozen M4-13 remain open.
- **2026-12-15, 6eff744a.** Fresh-process CPU restart tests passed independent review for the P11-01 generic trainer, E1 text, P15-33 strong augmentation and A1. New A1 checkpoints preserve the Torch RNG state. On a generated fixture, the resumed epoch-2 loss matched the uninterrupted loss of 1.317937. Legacy resume gave 3.053721. Old checkpoints emit a warning and retain prior behavior. All 23 tests passed. An independent recheck confirmed restoration of test RNG and backend settings. Historical results are unchanged. Hardware remains unverified and M4-13 remains frozen.
- **Gap:** 284 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of P15-49.
- **Status:** `in_progress` (2026-12-15). Three F3 trainers passed fresh-process resume tests on synthetic inputs. Independent recheck of random number generator state passed. The changes landed in 6eff744a. M4-13 remains frozen. CG and E2 passed independent cold reviews of fresh-process restart tests with CPU PyTorch. CG used generated FB fixtures and E2 used generated frozen-arm fixtures. 2693837c adds fresh-process pause and resume tests for the F3 stage-1 selection fit and stage-2 deranged fit. Both restored the real trainer and AdamW state after update two and matched the uninterrupted four-update control on generated trials. This extends F3 arm I (bfdf4fc9) and the holdout test (cf9a1d0b). Standalone M4-13 and remaining uncovered stop/resume paths keep gap 284 open. M4-12 passed both fresh-process CPU rechecks on generated inputs (deterministic and stochastic). Stale periodic resume exited before changing any run file. A valid restart reproduced the uninterrupted mean training loss. GPU continuity remains untested. M4-13 remains frozen and still diverges on stochastic resume. [Resume review](../../experiments/2026-11-14-m4-12-decoder-retrain/results/notes-2026-12-12-resume-review.md)
- **Priority:** medium.
- **Serves:** every GPU runner with stop / resume.
- **Depends on:** CPU tests.
- **Source:** E2 fix `873aeb2`: the E2 replay relaunch of 2026-11-29 failed at once. `Run.resume` loaded the guards with the word route not yet set, because only the start path set it, so a run resumed by a new launch called None (TypeError). The dry-run resume test resumed in the same process, so it did not catch the bug. The fix is one line plus a test.
- **Done when:** each GPU runner with stop / resume has a CPU test that stops a run, starts a new process and resumes it; the experiments README and the runner template state the rule.

#### P2-28 Checkpoint interval for new runs
- **Gap:** 288 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done`. Ten-minute defaults and registered exceptions passed checkpoint recovery checks. 7e78b939, 4e875484.
- **Earlier evidence:** New library and Willett stable-head runs default to ten minutes between periodic saves. Stable-head uses two minutes in the final ten minutes of its budget and throughout legacy attempts. The multi-person decoder keeps its registered four-minute interval. Gaddy step 3 checks at epoch end after four minutes. Historical M4 (including the E2 base), EMG, cross-body and F3 recipes retain four minutes, and confirmatory T12 retains five. Commit-guard replay saves after each session. Seven focused CPU checks passed, including fresh-process resume and compatibility with the original stable-head checkpoint from 75a00f57. [Checkpoint intervals and checks](../../experiments/2026-11-28-training-speed-bench/checkpoint-intervals.md) **Note 2026-12-02 (R-67):** deferred until the commit-guard run (P15-81, decision D-04): `ec96c30` states the 10-min rule in `experiments/README.md`; the checkpoint changes in the queued runners were deferred (frozen or undecided runs). **Update 2026-11-30 (R-52):** partly met by `b127fec` (library trainer `ckpt_every_min` 5 -> 10 for new runs). At that check, the other trainers and the resume-test record remained open.
- **Priority:** low.
- **Serves:** every long GPU job.
- **Depends on:** the trainer config; resume tests. New runs only.
- **Source:** Speed audit `52bbc58`, item 10: `latest.pt` is 547 MB and is saved every 4 min, so the trainer writes about 8 GB/h to the SSD. Checkpoints cost about 0.12 % of the run time. A 10-min interval still loses at most minutes of work (the CLAUDE.md rule).
- **Done when:** new trainers default to `checkpoint_minutes` 10 (or a recorded reason keeps 4), and the resume tests pass.

#### P2-29 torch.compile once triton exists for Windows ROCm
- **Gap:** 289 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `externally_blocked`. It waits for outside people; it never counts as late.
- **Partial evidence (2026-12-16):** [61381317](compute-setup.md#windows-inductor-preflight-p2-29-2026-12-16) found no Python Triton provider in the Windows ROCm environment. The CPU preflight returned incomplete. Compiled GPU throughput, gradients and loss remain untested.
- **Priority:** low.
- **Serves:** contributors with AMD GPUs.
- **Depends on:** AMD (or PyTorch) ships triton for ROCm on Windows (outside people).
- **Source:** Speed audit `52bbc58`, item 9: triton is not installed in the venv, so the inductor back end cannot make GPU kernels; torch.compile is not feasible now. Check again when triton exists for this setup.
- **Done when:** triton is available for this setup, and a bench reports the torch.compile speed-up with the grad and loss-curve checks; or a recorded reason says why not.

#### P2-30 Learned config-id pin on every platform
- **Gap:** 291 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-52). Follow-up of R-54.
- **Status:** `done`. **Done 2026-12-02 (`ed4232c`, CI on `f80abce`; recorded R-67):** CI `tests` passed on `f80abce` (Windows, Linux and macOS); this head includes `6620a37` and `ec96c30`. The learned config-id pin is the same on every platform, and the non-Windows xfail is gone (`ed4232c`). The rest (mean / scale / coef rounding) is gap 446 = P2-63. Earlier: **Update 2026-12-02 (R-65):** fix committed in `ed4232c`: `LearnedCommitScore.fit` rounds the clip bounds lo / hi to 10 decimals (numpy SIMD `exp` / `log` differ in the last bit on Linux AVX-512 and macOS arm64); the learned pin test drops its non-Windows xfail; new pin `tcfg-1650ed684df81d0c`; saved guard files keep their ids. The tests run for `ed4232c` (46984643704) was green. **Not closed yet:** the rule is a green CI tests run on Linux and macOS for `6620a37` (run 46992296364); it was still queued at the records pass (2026-12-02 15:30). Close it in the next records pass when that run is green. Remaining platform exposure of mean / scale / coef: gap 446 = P2-63.
- **Priority:** medium.
- **Serves:** contributors on Linux and macOS; CI.
- **Depends on:** E2 ([P15-49](#p15-49-gpu-part-of-e2-self-teaching-on-t15)) ends (the fix touches trust code that E2 imports); CPU.
- **Source:** CI agent 2026-11-30 and `6cac031`: the learned-score config-id pin in `tests/test_trust_user_check.py` is xfail off Windows. The cause: the `np.exp` / `np.log` clip bounds differ in the last bit across platforms. No patch exists yet.
- **Done when:** the config id is identical on Windows, Linux and macOS, or the test pins it per platform with a recorded reason; the xfail is removed; CI passes on every platform.

#### P2-31 Speed up the tests workflow
- **Gap:** 293 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-52). Follow-up of R-57.
- **Status:** `done`. **Done 2026-12-01 (`26cc184`; recorded R-62):** critical path about 22 min -> about 12.6 min (agent report): the macOS full suite runs as 3 parallel shards in one job; Windows has 4 shards per Python; shard weights refreshed from run 46753710495 (150 files); cargo cache; a concurrency group cancels superseded pull-request runs (each main commit keeps its run). Coverage unchanged. Follow-ups: gaps 412-416; decisions D-16, D-17.
- **Priority:** low.
- **Serves:** contributors.
- **Depends on:** the CI config; CPU.
- **Source:** CI agent 2026-11-30: the tests workflow takes about 30-37 min per push (29 jobs).
- **Done when:** a measured change (for example caching, test sharding, a smaller matrix on push with the full matrix nightly) cuts the median wall time and loses no test; or a recorded reason keeps the current time.

#### P2-32 PC stability: crash dumps and suspects
- **Gap:** 295 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-52). Follow-up of R-56.
- **Status:** `done` (2026-12-16). The first completion condition was met.
- **Priority:** medium (long GPU jobs run 24/7 on this PC).
- **Serves:** every long GPU job on this machine.
- **Depends on:** the user (system settings, BIOS, installed software); no change while E2 runs.
- **Source:** PC crash 2026-11-29 21:46: bugcheck 0x139 (KERNEL_SECURITY_CHECK_FAILURE, P1=2); the dump creation failed; no WHEA errors. Earlier crash 2026-11-08 (0x1000007E). Suspects: the AMD driver under 24/7 load, ASUS Armoury Crate, Riot Vanguard, RAM EXPO. The cause cannot be proved without a dump. E2 lost about 20 h of idle time (it resumed from its checkpoint).
- **Done when:** crash dumps are known to work (page file and dump settings checked) and the next crash, if any, gives a dump that names the driver; or the suspects are tested one by one with the user and the result is recorded.
- On 2026-12-16, a read-only check showed `CrashDumpEnabled=3` and `LogEvent=1`. Windows managed the page file automatically and had allocated 24,576 MiB.
- After the 2026-12-15 reboot, System event 1001 reported bugcheck `0x139` (first parameter `2`) and a saved minidump, `121526-17859-01.dmp`. Application event 1001 from Windows Error Reporting (WER) named `rtwlane613!phl_parse_per_sta_profile_ie` for the same dump. Wi-Fi was up after restart with driver version `6001.19.138.0`.
- The driver attribution relies solely on the WER event. The earlier crashes remain unexplained. The restart does not establish long-term stability.

#### P2-33 Trust-core parity vectors confirmed on Linux CI
- **Gap:** 300 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done` (2026-12-01, recorded R-60). Done 2026-12-01 (recorded R-60). `rust-parity` (ubuntu-latest) passed on main at `d6b93e4`, tests run 46649072543, step "Trust core parity": success; parity 368 / 368; tcfg-id last-bit differences on macOS are notes (`3e401f4`).
- **Priority:** medium.
- **Serves:** every SDK user.
- **Depends on:** CI (the `rust-parity` job runs on `ubuntu-latest`); CPU.
- **Source:** `a375ed0`: the 368 golden vectors were generated on Windows only. The new CI step (Python `--check` + `cargo test --test trust_core`) runs on Linux; its first run (tests run 46593754405) was still in progress when this gap was registered.
- **Done when:** the `rust-parity` job passes on main with the trust-core step (run id recorded), so the vectors regenerate identically on Linux and the Rust parity holds there; any platform difference is fixed or documented.

#### P2-34 Resource guards in the GPU queue for automatic GPU runs
- **Gap:** 306 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P8-08, R-59.
- **Status:** `done` (2026-12-01, recorded R-60). Done for code 2026-11-30 (`666df76`; recorded 2026-12-01 by R-60). Start checks 150 GB output disk / 100 GB C: / RAM max(8 GB, 25 %); watchdog pause below 75 / 50 GB / max(4 GB, 12.5 %) on 3 checks in a row, never kills; opt-in pruning (keep 3 + selected, dry run by default); logs 100 MB x 5; at most 1 automatic restart; tests/test_gpu_guards.py. C: uses 100 / 50 GB, not 150 / 75 GB (orchestrator's final values). Follow-ups: gaps 323-328 = P2-37 ... P2-42 (P2-38 must be done before the guards act on a real job).
- **Priority:** high.
- **Serves:** every long GPU job on this machine.
- **Depends on:** CPU; check the E2 freeze list before any edit of `tools/gpu_queue/` while E2 runs. Blocks the first automatic GPU run (user condition 2026-11-30).
- **Source:** User decision 2026-11-30: non-safety, pre-registered GPU runs that pass the critique may start without asking, "without taking up too much space where it causes my pc to die". The guards are not written yet ([cycle rules](autonomous-cycle.md#resource-guards-for-automatic-gpu-runs)).
- **Done when:** `tools/gpu_queue` refuses to start below 150 GB free on C: or the target disk, or below 8 GB available RAM, or while another GPU job runs; at each checkpoint it stops cleanly below 75 GB free or 4 GB available RAM; it keeps only the last 3 checkpoints plus the selected one; it rotates logs (100 MB, 5 files); one GPU job at Normal priority; after a crash or a lost run it restarts at most once, then stops and writes a report; CPU tests with fakes cover each guard; the README documents the values.

#### P2-35 Full or prefix field in HandledDecision of the TypeScript and Rust SDKs
- **Gap:** 309 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-66.
- **Status:** `done`. 52402002 adds Rust HandledDecision.extent to the tracker and file consumer. TypeScript already exposed extent in 20d9b3ae. Both agree with Python on 86 shared cases. The Rust consumer distinguishes full and prefix commits, including redacted text. External Rust struct literals need the added field and exhaustive patterns need the field or '..'. The changelog records this source compatibility cost. Crate release and RC5 wire registration remain separate. **CI note (2026-12-08):** the evidence for this closure was local. The TypeScript and Rust conformance jobs were red at the time. The item stays closed. See [P18-10](#p18-10-make-main-ci-green-before-release).
- **Priority:** medium.
- **Serves:** app builders.
- **Depends on:** P1-17 (key names); CPU.
- **Source:** `4e38df7`: Python marks each commit as full or prefix; `HandledDecision` in the TypeScript and Rust SDKs has no such field.
- **Done when:** TypeScript and Rust `HandledDecision` expose the full / prefix mark from the decision event; tests and docs; the same result as Python on shared vectors.

#### P2-36 Process: each parallel agent commits through a private git index
- **December 12 review.** The sole-publisher helper has recorded race coverage. Closure needs qualifying two-agent commit evidence or an explicitly revised criterion. [Review](../progress/private-index-review.md).
- **Gap:** 322 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of R-59.
- **Status:** `done` 2026-12-16 ([194d9135](../progress/private-index-review.md)). Two concurrent publishing sessions used the private-index helper across eight commits. The 28 distinct paths were disjoint between publishers. Each session retains one publisher. Earlier record. **Update 2026-12-01 (R-60):** IN PROGRESS. Agents now commit through a private GIT_INDEX_FILE (documented commands in the briefs and on the cycle page). Not clean yet: `65fb6ab` was made from a stale private index and deleted fidetype.signal (restored `1effcec`); `c2750e0` carried another agent's docs-index line. Rule now: pull, build a fresh private index immediately before the commit, check `git diff --cached --stat HEAD` for unintended deletions. Follow-ups: gaps 335 = P2-49 (helper with deletion check), 336 = P2-50 (shared index files). Earlier: `todo`.
- **Priority:** high.
- **Serves:** the project (clean history).
- **Depends on:** CPU.
- **Source:** Commit `a375ed0` (trust core) also contains the P1-06 spec work, because two agents staged files in the shared git index. The rule is now in the [cycle rules](autonomous-cycle.md#rules-for-parallel-agents).
- **Done when:** a helper (or documented commands) commits with a private `GIT_INDEX_FILE`; every agent brief uses it; one run with two parallel committing agents shows clean, separate commits.

#### P2-37 GPU queue guards also cover a GPU job that the queue did not start
- **Gap:** 323 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done`. `a4f3506`. The documented Windows attach command applies the queue watchdog disk and consecutive low-RAM rules to an identified external process. The reviewed generated CPU worker honored the pause marker. Unsupported hosts refuse attachment.
- **Priority:** medium.
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); CPU; no change while E2 runs.
- **Source:** `666df76` (P2-34): E2 (P15-49) was started before the guards and outside the queue, so no start check and no watchdog covers it. New guard code takes effect at the next queue tick only for queue-started jobs.
- **Done when:** every GPU job starts through the queue, or the watchdog can attach to a running job (pid and pause file) and apply the same pause rules; documented in `tools/gpu_queue/README.md`; CPU test with fakes.

#### P2-38 Each GPU queue job declares output_dir, pause_file and its prune settings
- **Gap:** 324 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done` (2026-12-16). [c8dd7713](../../tools/gpu_queue/README.md#job-declarations) Documented per-job output, pause and prune settings. Validation and the runner warn about missing declarations on approved jobs. Tests cover missing and invalid fields. Approval is unchanged.
- **Earlier status:** **Update 2026-12-01 (R-61):**
- **Priority:** high (the watchdog pause and the pruning act on no job until this is done; first automatic GPU run).
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); CPU; queue.json edits must respect the E2 freeze.
- **Source:** `666df76` (P2-34): no job in `tools/gpu_queue/queue.json` sets `output_dir`, `pause_file` or `prune` yet, so the output-disk check, the watchdog pause and the checkpoint pruning do not apply to any real job.
- **Done when:** every approved job in `queue.json` declares `output_dir` and `pause_file`, and `prune` (pattern, keep rules) where it writes checkpoints; the queue refuses or warns about a job without them; test; the README lists the fields per job.

#### P2-39 Automatic resume after a watchdog pause
- **Gap:** 325 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done` (2026-12-16). [ba372b4f](../../tools/gpu_queue/README.md#optional-watchdog-recovery) Opt-in recovery requires an attempt-specific watchdog receipt, verified worker exit 3 and consecutive healthy checks. It removes only its own pause. Initial review failed on final admission and launcher exits. Failed final checks now retain a manual pause and launcher exits cannot arm recovery. All 42 fake tests and eight independent probes passed.
- **Priority:** medium.
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); P2-38; CPU.
- **Source:** `666df76` (P2-34): the watchdog writes the job's pause file below the floors, but nothing resumes the job when the disk or the RAM recovers; a person must resume it.
- **Done when:** when the resources stay above the start thresholds for a set number of checks, the queue removes only a pause file that it wrote itself and the job resumes from its checkpoint; each step is logged; CPU tests with fakes.

#### P2-40 Rotation of the files that GPU jobs write themselves
- **Gap:** 326 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done` (2026-12-16). [c8dd7713](../../tools/gpu_queue/job-logs.md) Used the documentation alternative. The tested inventory explains log handling and why separate rotation is unnecessary for each of eight commands, including disabled entries. No new rotation of job-owned files.
- **Priority:** low.
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); P2-38; CPU.
- **Source:** `666df76` (P2-34): the queue rotates `actions.log`, `status.log` and the job logs that it owns (100 MB, 5 files). Files that a job writes itself (for example its own `run.log` in the output folder) are not rotated.
- **Done when:** a job can declare its own log files for rotation (or the job rotates them), or the README states per job why no rotation is needed; test.

#### P2-41 RAM reading on macOS in the GPU queue guards
- **Gap:** 327 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done`. a4d42119 The macOS queue guard estimates available RAM from free and inactive pages and refuses admission when the reading is unavailable. Independent review passed 17 focused Windows-hosted generated CPU tests, including dry-run admission at the floors and refusal below them. Native macOS execution remains unverified.
- **Priority:** low.
- **Serves:** contributors who run the queue on macOS.
- **Depends on:** P2-34 (done for code); CPU.
- **Source:** `666df76` (P2-34): the available-RAM reading does not work on macOS, so the RAM guards cannot apply there.
- **Done when:** the RAM check reads available RAM on macOS (or refuses to start with a clear message); a test covers the macOS path.

#### P2-42 Free-disk checks for more than one output disk per job
- **Gap:** 328 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done` (2026-12-16). [c8dd7713](../../tools/gpu_queue/README.md) Optional output_dirs adds folders to the primary output_dir. Start and watchdog checks cover each output disk and the system floor. Tests cover multiple paths. Pause and pruning scope stay unchanged.
- **Priority:** low.
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); P2-38; CPU.
- **Source:** `666df76` (P2-34): only one output disk per job (plus the system disk) is checked. A job that writes to two disks (for example cache and checkpoints) has one disk unwatched.
- **Done when:** a job may list several output folders; the start check and the watchdog check the disk of each; test.

#### P2-43 Headless-browser typing-page test confirmed on Ubuntu CI
- **Gap:** 329 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-35.
- **Status:** `done` (2026-12-15). Hosted main run 49658643111, job 152950956237 (`typing-wcag`) on `4f7e5d80` ran the headless typing and WCAG tests on Ubuntu 26.04 with Node 24.22.3. Both passed, 0 skipped and 38 deselected. The existing workflow set both `FIDETYPE_REQUIRE_BROWSER` and `FIDETYPE_REQUIRE_WCAG_SCAN` to 1.
- **Priority:** medium.
- **Serves:** end users of the typing page.
- **Depends on:** CI; CPU.
- **Source:** `3e401f4` / `b17da04`: `tests/js/typing_page_cdp.mjs` runs only where Node 22+ and Chromium (or Edge) are installed and skips otherwise. The original report lacked confirmation from Ubuntu CI.
- **Done when:** a CI log on main shows the page test ran (not skipped) on Ubuntu, with the run id recorded; CI installs Node 22+ and a browser where needed.

#### P2-44 PyYAML in the local development environment
- **Gap:** 330 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-09.
- **Status:** `done`. **Done 2026-12-01 (recorded R-64; noted with `68642f4`):**: PyYAML 6.0.4 is installed in the local `.venv`, so the local suite now runs `tests/test_semconv.py` and the YAML part of `tests/test_spec_docs.py`; without it they skip with a clear reason (`pytest.importorskip("yaml")`), which is the done-when's second branch. Note: PyYAML is not in the dev extra or `uv.lock`, so a fresh `.venv` lacks it again (the tests then skip, not fail); CI pins `pyyaml==6.0.3` in the semconv job.
- **Priority:** low.
- **Serves:** contributors.
- **Depends on:** CPU.
- **Source:** Fix report for `3e401f4` / `b17da04` (2026-12-01): PyYAML is missing in the local environment, so a test that needs it cannot run locally.
- **Done when:** PyYAML is in the dev extra and the lock file (or the test skips with a clear reason), and the local suite runs the test.

#### P2-45 test_gpu_queue PermissionError on Windows CI
- **Gap:** 331 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-34.
- **Status:** `done` (2026-12-15). Windows run 46593810157, job 142457867961, failed on a startup read of `sup.json`. Commit `2da98403` bounds retries for that read in the Windows test. Two focused checks and ten independent probes passed. Ten clean Windows runs predate the fix. 10 Windows CI runs show no failure. All eight Windows pytest jobs passed in each of ten main runs descended from 2da98403. Eight workflows passed in full (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315, 49709061909). Both additional runs included test_gpu_queue.py on both Python versions. Run 49677680126 at 18c52a0e recorded 11.6/10.9 s (macOS cancelled). Run 49706925550 at 43187adf recorded 12.1/14.7 s (Rust and TypeScript parity failed). This count makes no claim of ten consecutive runs or ten fully green workflows.
- **Priority:** low.
- **Serves:** contributors (stable CI).
- **Depends on:** CI; CPU.
- **Source:** Fix report for `3e401f4` / `b17da04` (2026-12-01): `test_gpu_queue` failed once on Windows CI with a PermissionError (a flaky file-lock or clean-up race is likely; not confirmed).
- **Done when:** the cause is found and fixed in the test or the code; 10 Windows CI runs show no failure, or the reason is recorded.

#### P2-46 First CI run of the installed-wheel trust demo in the packaging job
- **Gap:** 332 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done` (2026-12-01, recorded R-60). Done 2026-12-01 (recorded R-60, same pass as registered). Tests run 46696373257 on `d105312`: the packaging job step "Python wheel in a clean venv (outside the checkout)", which now runs `fidetype demo --fast --write-streams ds` and `fidetype trust ... | grep -q '"trust_decision"'` from the installed wheel, passed.
- **Priority:** medium.
- **Serves:** every Python user.
- **Depends on:** CI.
- **Source:** `d105312`: the packaging job now runs the trust demo from the installed wheel. The step has not run in CI yet (tests run 46696373257 was queued at the records pass).
- **Done when:** the packaging job on main runs the installed-wheel trust demo and passes; run id recorded.

#### P2-47 Real-browser test of the TypeScript SDK
- **Gap:** 333 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done`. 0f5aec2 ran the public TypeScript SDK in headless Chromium. Hosted job 147716748114 in run 48133801896 passed the fetched-stream and rejected-frame checks. 18683c9 cites the job in the maturity JSON. This satisfies the browser item. The SDK remains Alpha: beta.security and beta.outside-use are unmet and beta.docs is unknown.
- **Priority:** medium.
- **Serves:** app builders.
- **Depends on:** CI; CPU.
- **Source:** `65fb6ab` (maturity levels): a Beta check needs the TypeScript SDK tested in a real browser; today it is tested in Node only.
- **Done when:** CI runs the TypeScript SDK tests in at least one real headless browser; the maturity JSON cites the job.

#### P2-48 Tighten main-branch protection (remove admin bypass, block force-push and deletion)
- **Gap:** 334 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-11.
- **Status:** `todo`.
- **Priority:** high (blocks Beta for every component).
- **Serves:** every user (supply-chain trust).
- **Depends on:** user decision D-11 (a GitHub setting on the user's account); then the agent push workflow must change (branch + CI before main).
- **Source:** `65fb6ab` (maturity levels): the main-branch ruleset lets the admin bypass it and does not block force-push or deletion (OSPS Baseline). The `d105312` push printed "3 of 3 required status checks are expected": pushes to main go around the required checks through the admin bypass.
- **Done when:** the ruleset on main has no admin bypass, blocks force-push and deletion, and requires the status checks; the agent briefs and RELEASING / CONTRIBUTING describe the new push path; the maturity JSON cites the ruleset.

#### P2-49 Commit helper: fresh private index right before the commit and a deletion check
- **Gap:** 335 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-36.
- **Status:** `done` (2026-12-10). `ca754f44` adds `tools/session/commit.js`: pull, a fresh private index from HEAD, `git add` of the listed paths only, and a refusal (exit 2) on a deletion, a path not in the list or a new file that is not listed by its own path. `ce9c72a9` adds the safe stop on a refused push (exit 3, nothing changed), the retry of a busy shared-index reset (exit 4 with the recovery command) and the strip of inherited git environment variables. Two cold reviews passed. 31 tests in `tools/session/test-commit.js` pass. [AGENTS.md](../../AGENTS.md#repo-and-git) and the [cycle page](autonomous-cycle.md#rules-for-parallel-agents) name the helper as the default for the Git publisher; workers leave their changes unstaged. Earlier: `todo`.
- **Priority:** high.
- **Serves:** the project (clean history).
- **Depends on:** CPU.
- **Source:** `65fb6ab` (maturity levels) was made from a private index built before `c2750e0` landed, so it deleted the `fidetype.signal` package, its tests, its docs page and two doc links; `1effcec` restored them. The rule is now on the [cycle page](autonomous-cycle.md#rules-for-parallel-agents): pull, build a fresh private index immediately before the commit, check `git diff --cached --stat HEAD` for unintended deletions.
- **Done when:** a helper script does pull, fresh private index, `git add` of the listed paths only, and refuses to commit when `git diff --cached --stat HEAD` shows a deletion or a path not in the list; every agent brief uses it; one parallel run shows no foreign change.

#### P2-50 Shared index files: one agent's commit carried another agent's line
- **Gap:** 336 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P2-36.
- **Status:** `done` (2026-12-15). Commit `9bd8993c` documents one writer per shared file and a standalone precommit check in `tools/session/README.md`. The check reports lines changed since review. Twelve tests and independent probes passed.
- **Priority:** medium.
- **Serves:** the project (clean history).
- **Depends on:** P2-49; CPU.
- **Source:** `c2750e0` (signal processing) carried a docs-index line of another agent, because both agents edited the same shared file (the docs index) and the whole file was staged.
- **Done when:** shared index files (docs index, glossary, README tables) are either generated or edited by one owner per round, or the helper stages only the hunks an agent names; a check reports foreign lines before the commit.

#### P2-51 Type checker in CI
- **Gap:** 370 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-78.
- **Status:** `done` (2026-12-15). Main run 49683988302 at `e9f94158` includes `b20cad31`. Job 153060187203 passed Python type checking against 855 known diagnostics (step 5) and strict browser and Node TypeScript checks (step 6). The annotation fix in a0fe7b60 leaves 854 in the newer baseline with zero new or stale diagnostics. The hosted result covers 855.
- **Local checks.** Seven regression tests passed. Review fixes for shifted line numbers and checker output passed recheck.
- **Priority:** medium.
- **Serves:** the project (code quality).
- **Depends on:** CPU; CI.
- **Source:** `fc011d3`: no type checker (for example mypy or pyright for Python, `tsc --noEmit` for the TS SDK) runs in CI.
- **Done when:** a type-check job runs in CI on the Python package and the TS SDK and passes on main; known exceptions are listed.

#### P2-52 Devices live-patch APPLY file names the current path
- **Gap:** 372 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P2-38.
- **Status:** `done`. The external post-E2 APPLY now names the rebased devices patch. On baseline 9a6b660, all five original-baseline prechecks, five consecutive application checks and five scratch applications passed in RUNBOOK order. Reverse application restored eight base blobs, and a second forward pass reproduced the combined tree. The external documents and patches are identified by SHA-256 in the December 8 log. The deliverable is the local bundle. Reconstructed sources stayed outside the checkout.
- **Priority:** low.
- **Serves:** the post-E2 RUNBOOK.
- **Depends on:** CPU.
- **Source:** `0294071` report: the 5 live patches apply together and the devices patch was rebased, but its APPLY file still names an old path.
- **Done when:** the devices APPLY file names the current path; a dry apply of all 5 patches follows the RUNBOOK text exactly.

#### P2-53 Full test suite on the combined live patches
- **Gap:** 373 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P2-38.
- **Status:** `done` 2026-12-16 ([38003fa9](decision-queue.md)). D-47 owner exception for these five patches only. The owner accepted passing main runs 46989812159, 46992296364 and 46998832807 after landing at or before f62d1605. Pre-landing branch CI remains unverified. The original timing rule stands for other work.
- **Earlier status:** (2026-12-15). All five patch effects landed by `f62d1605`. Three later main runs passed the combined suite (46989812159, 46992296364 and 46998832807). Policy review passed for 2a5ad626. At that time D-47 awaited the owner decision on retrospective evidence. The pre-landing receipt remains unverified.
- **Historical evidence.** The clip bounds and test pin landed in `ed4232c9`, the label null control in `357e3627`, typing helpers in `28b41bf6` and device registration in `f62d1605`. The first combined main run 46986163790 failed overall with macOS conformance cancelled. The three later runs at `20a0e6cf`, `6620a374` and `f80abce0`, respectively, each had 17 shard summaries with zero failures and some skips. The separate local total of 2,621 passed and 13 skipped has no pre-landing branch receipt.
- **Priority:** medium.
- **Serves:** the post-E2 RUNBOOK.
- **Depends on:** after E2 ends (frozen modules); CPU.
- **Source:** `0294071` report: the 5 live patches apply together, but the full suite has not run on the combined result.
- **Done when:** the full suite passes on a branch with all 5 patches applied (CI run id recorded) before the RUNBOOK applies them to main.

#### P2-54 nosync2 stress test and conv bench run under the queue guards
- **Gap:** 374 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P2-38.
- **Status:** `done` (2026-12-15). Independent review passed the manual runbook criterion in `d00311dc`. Both jobs remain queue-only. The nosync2 stress test is blocked until it supports pausing. For the convolution benchmark, monitor the detached child and recover elapsed time on restart.
- **Priority:** medium.
- **Serves:** every long GPU job on this machine.
- **Depends on:** P2-34 (done for code); CPU.
- **Source:** `0294071` report: the nosync2 stress test and the conv bench (next in the GPU order after E2) run outside `tools/gpu_queue`, so the disk / RAM guards and the watchdog do not apply to them.
- **Done when:** both jobs are queue jobs with `output_dir`, `pause_file` and `prune`, or the RUNBOOK names a manual guard for each.

#### P2-55 Leftover .git/worktrees admin folders removed
- **Gap:** 375 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P2-36.
- **Status:** `externally_blocked` (2026-12-15). Windows denied `git worktree prune` on nine stale metadata-only directories. The old `ORIG_HEAD` values were already ancestors. Both current checkouts remain intact. No manual deletion occurred. At that time a maintenance window was pending.
- **Partial evidence (2026-12-16):** The approved normal `git worktree prune` was attempted. Windows denied removal of all nine stale entries. Both live worktrees were preserved. No manual change was made. Cleanup and verification remain pending.
- **Priority:** low.
- **Serves:** the project (clean repo).
- **Depends on:** CPU; may need a restart or a closed OneDrive lock.
- **Source:** `0294071` report: some `.git/worktrees/*` admin folders cannot be deleted (file locks).
- **Done when:** `git worktree prune` leaves no stale entry and `git worktree list` shows only live worktrees.

#### P2-56 Other workflows pin GitHub Actions by commit SHA
- **Gap:** 378 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done` (2026-12-15). Commit `ac0959bb` pins all 104 external action references by full SHA, with 92 changes and 16 independently verified mappings. All 12 local pin tests passed. Main run 49682670237 at `73ebdfc7` includes the change and completed successfully with 39 of 39 jobs passing.
- **Priority:** medium.
- **Serves:** the project (supply chain).
- **Depends on:** CPU; CI.
- **Source:** `c9656e8`: `installer.yml` pins actions by commit SHA; the other workflows still use action tags (for example `@v4`).
- **Done when:** every workflow under `.github/workflows/` pins third-party actions by full commit SHA with the tag as a comment; CI green.

#### P2-57 CI: shorten the Ubuntu jobs, the next critical path
- **Gap:** 412 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P2-31.
- **Status:** `done` (2026-12-15). The slowest Ubuntu pytest job fell from 979 s in run 49676776452 (`a6a4d05a`) to 753 s in run 49683988302 (`e9f94158`, including `8bd466bb`). All six candidate jobs passed. The reduction was 226 s (23.1%). File inventories and case counts showed no unexplained loss. Two individual shards slowed. This single comparison spans other changes and runner variability. It cannot establish causation, a sustained gain or whole-workflow speedup.
- **Earlier checks.** The weights use median Ubuntu timings from 24 jobs for 246 files and eight fallback estimates. Eleven tests passed. Review covered 508 generated cases per OS across 254 files. The held-out median critical path projection fell from 1014.2 to 898.0 seconds. The worst historical max/min ratio was 1.103.
- **Coverage.** For each of Python 3.12, 3.13 and 3.14, the two shards retained all 246 baseline files and added two. Selected cases rose from 3,818 to 3,864. The 46 additions match the source inventory. Four extra YAML-dependent skips per version were accounted for. The separate YAML-enabled job 153060186851 passed 141 tests with no skips. Quiet logs cannot prove individual passing test identities.
- **Priority:** low.
- **Serves:** the project (CI speed).
- **Depends on:** P2-31 (done); CI.
- **Source:** `26cc184` (P2-31): after the macOS split, the Ubuntu jobs (about 11 min) are the next critical path. Two processes per job is an option.
- **Done when:** a measured change cuts the Ubuntu job time with no test lost, or a recorded reason keeps it.

#### P2-58 CI: macOS shard weights from a macOS run
- **Gap:** 413 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P2-31.
- **Status:** `done` (2026-12-15). Commit `3191b61f` uses 246 macOS file timings from run 49664006505, job 152971522278, and eight fallback weights. The maximum to minimum shard load ratio fell from 1.345 to 1.014 on replay of run 49663792696 and from 1.304 to 1.090 on run 49478254502. Both met the 1.10 target. These ratios compare sums of file timings. Wall-clock performance was not measured. Ten review tests passed.
- **Priority:** low.
- **Serves:** the project (CI speed).
- **Depends on:** P2-31 (done); CI.
- **Source:** `26cc184` (P2-31): the macOS 3-shard split uses the Windows test weights.
- **Done when:** `tests/shard_weights.json` has macOS weights (or a per-OS key) from a macOS run, and the shards are within a stated balance.

#### P2-59 CI: weights for the 6 test files without them
- **Gap:** 414 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P2-31.
- **Status:** `done` (2026-12-15). Commit `2743bd2c` gives all 254 test files weights and warns when a file lacks one. Six tests and 30 probes passed, including the missing-weight warning.
- **Priority:** low.
- **Serves:** the project (CI speed).
- **Depends on:** P2-31 (done); CI.
- **Source:** `26cc184` (P2-31): 6 test files have no weight in `tests/shard_weights.json`, so the split guesses their time.
- **Done when:** every test file has a weight, and a check warns in CI when a file has none.

#### P2-60 CI: macOS runner shortage cancels jobs at random
- **Gap:** 415 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P2-31.
- **Status:** `done` (2026-12-15). The [contributor policy](../../CONTRIBUTING.md#macos-runner-shortages-2026-12-15) in `8bd466bb` limits runner demand. Verify the exact tested SHA and confirmed runner unavailability before any build or test started. Allow one manual retry per affected macOS job, at most two requests across all runs for that SHA. Retain the original red result. Missing results remain inconclusive and block CI. Actual errors count as failures. A release requires full success on its exact commit, including both macOS jobs, packaging and `all-green`.
- **Priority:** medium.
- **Serves:** the project (green main).
- **Depends on:** CI; GitHub runner supply (outside our control).
- **Source:** `26cc184` (P2-31): tests run 46761104331 failed only because `conformance (macos-latest)` was cancelled (runner shortage). The next run (46761562029) was green.
- **Done when:** a recorded policy: an automatic re-run of a cancelled macOS job (or a fallback), and the records rule says how such a red run counts.

#### P2-61 CI: split test_trust_user_check.py
- **Gap:** 416 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P2-31.
- **Status:** `done`. c91b282a split the slow trust-user tests across four files. Independent collection retained all 25 cases once in each two-, three- and four-way configuration. Maximum estimated file shares on Linux, macOS and Windows were 16.45%, 24.67% and 32.89%, below the stated 40% limit. Estimates use the recorded single-thread Windows timings and the CI shard weights. Hosted wall times remain unmeasured.
- **Priority:** low.
- **Serves:** the project (CI speed).
- **Depends on:** P2-31 (done); CPU.
- **Source:** `26cc184` (P2-31): `tests/test_trust_user_check.py` takes about 290 s and sets the lower limit of a shard.
- **Done when:** the file is split (or its slow cases are marked and moved) so no single file takes more than a stated share of a shard; no test lost.

#### P2-62 Training runners record s/step
- **Gap:** 444 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P15-49.
- **Status:** `done`. 39456604 added per-window and median seconds per training step to replay and commit-guard fit outputs. Nine independently reviewed generated CPU tests covered completed and paused fits, separate fallback attempts, cache reuse and checkpoint recovery. Historical output remained readable. No GPU throughput was measured.
- **Priority:** low.
- **Serves:** speed reports; amendment checks of GPU runs.
- **Depends on:** CPU; new runs only (a running job is not changed).
- **Source:** E2 results (`5514397`, amendment-3 report): the E2 runner does not record the fit s/step, so the speed switch of amendment 3 cannot be checked from the run outputs.
- **Done when:** the E2-style replay runner and the commit-guard runner write s/step per fit (median and per window) into their outputs, with a CPU test.

#### P2-63 Learned commit score: config_id can differ by platform on other data
- **Gap:** 446 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P2-30.
- **Status:** `done` (2026-12-15). Main run 49676776452 at `a6a4d05a` includes `5b59787d`. Python 3.13 passed the same three generated dataset ID assertions on Ubuntu (153020256509, step 5), Windows (153020256534, step 5) and macOS (153020256278, step 9). No skip was reported for `test_trust_user_check.py`. Other datasets remain unverified.
- **Local checks.** Static review and 17 Windows tests passed. Both NumPy configurations produced the expected IDs.
- **Priority:** low.
- **Serves:** contributors on Linux and macOS; reproducible guard ids.
- **Depends on:** P2-30; CPU; CI on Windows, Linux and macOS.
- **Source:** `6620a37` (comment in `src/fidetype/trust/commit_score.py` and CHANGELOG note): `ed4232c` rounds the clip bounds to 10 decimals, but `mean`, `scale` and `coef` of `LearnedCommitScore` still use relative rounding only. So `config_id` can differ by platform on other data. Documented, not fixed (relative rounding keeps the saved config ids).
- **Done when:** a CI test shows the same `config_id` on Windows, Linux and macOS for fits on several datasets, or a fixed quantisation with a version flag keeps old ids; or a dated note keeps the limit with its reason.

#### P2-64 Speed bench: curve_check passed a NaN window after a finite first window
- **Gap:** 447 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P2-19.
- **Status:** `done`. **Done 2026-12-02 (`9040bfe`; opened and closed in R-65):** `curve_check` checks finiteness explicitly (new key `finite`) and uses `np.max`; the stress script's `rel_max` uses `np.max` and must be finite. A test covers the case. The bench README notes that the earlier B2 "curve ok" was false.
- **Priority:** medium.
- **Serves:** every speed bench (numerics checks).
- **Depends on:** CPU.
- **Source:** `7ac0cce` report: `curve_check` in the GRU speed bench used Python `max()`, which skips a NaN window after a finite one. So `B2_nosync_fixed` was reported "curve ok" while its losses went non-finite.
- **Done when:** curve_check fails on any non-finite loss or window, with a test.

#### P2-65 Windows CI: typing-page browser test flake (EBUSY DevToolsActivePort)
- **Gap:** 448 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P14-116.
- **Status:** `done`. **Done 2026-12-03 (R-72): `e58c77f`.** Cause: on Windows the browser can still hold `DevToolsActivePort` open while it writes it, so the read failed with EBUSY. `openBrowser()` in `tests/js/cdp_browser.mjs` now polls again on EBUSY within the existing time limit; other errors still fail at once. Closed by the second done-when branch (the cause is recorded); the 10-run check was not done. If the flake comes back, a new item opens.
- **Priority:** low.
- **Serves:** the project (stable CI).
- **Depends on:** CI; CPU.
- **Source:** CI 2026-12-02 (post-E2 patch runs): a headless-browser test in `tests/test_typing_ui.py` failed once on `pytest (windows-latest, py3.12, shard 3/4)` with "EBUSY ... DevToolsActivePort". A shared or locked browser profile folder is likely (not confirmed).
- **Done when:** the cause is found and fixed (for example a fresh user-data folder per test and a short retry); 10 Windows CI runs show no failure, or the reason is recorded.
- **Note (2026-12-03, R-71):** a second flaky test is tracked separately: the `typing-wcag` axe scan (gap 478 = [P2-72](#p2-72-ci-typing-page-wcag-axe-scan-flake-null-textcontent)). Fix both together if they have one cause.

#### P2-66 Drop-in React / TypeScript typing component driven by NTS events
- **Gap:** 450 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-66). Follow-up of P2-04, P2-35, P14-35.
- **Status:** `done` (with caveats). **Done with caveats 2026-12-03 (R-72): `b0aac94`, review fixes `7937541`, `3b0dddc`.** `@fidetype/react` (`sdk/react`, version 0.1.0, not published): component `FidetypeTyping` and hook `useFidetypeDecisions`. It shows commits (full or partial, cut to `n_words_committed`), offers as buttons and withholds. choose / accept / veto / dismiss / undo each emit a feedback record. Polite live region, native buttons, number keys and Escape. It reads decisions through the TypeScript SDK `DecisionTracker`. Example app and README; 21 jsdom tests; CI job `react`. The independent review found 3 HIGH bugs; all were fixed; the re-review was clean. Caveats (new gaps 482-487): `commitExtent` is copied into `sdk/react` (not in the TypeScript SDK); no real-browser test; React 19 untested; no correction text box; the feedback record is not an NTS event; duplicate final COMMITs without session or utterance keys are typed twice.
- **2026-12-16.** P2-66 follow-up aa29b4a3 shipped ten React typing improvements. Shortcuts ignore IME composition and key repeats. Escape clears a correction draft. Action names and choice groups identify the decision. Mixed-direction text and narrow layouts keep choice numbers readable. All 46 tests passed, including Python feedback export and Chromium checks for right-to-left layouts, forced colors and a 320 px viewport. axe found no automated violations across 12 states. Manual color contrast checks remain. Independent recheck passed after fixes to the RTL assertion and wrapping of the demo text echo.
- **Priority:** medium.
- **Serves:** app developers (web and Electron typing apps, AAC apps).
- **Depends on:** P2-04 (TypeScript SDK), P2-35 (full or prefix field in `HandledDecision`), P2-47 (real-browser test); CPU. Phase P2, not P14: the component is a package on top of the TypeScript SDK, and the TypeScript SDK items live in P2. It is separate from the stand-alone typing page P14-35 (a Python server page).
- **Source:** Outside adoption advice (shared by the user 2026-12-02): app developers want a ready UI part, not only a stream. A component that shows what the guard did makes the trust layer visible in their own app.
- **Done when:** an npm package (for example `@fidetype/react`) has a typing component that shows speculative (not committed) text, committed text, partial (prefix) commits, a confidence mark, and undo / veto; it reads events only through the TypeScript SDK; undo / veto emit feedback events; keyboard and screen-reader support (live regions); tests in jsdom and in one real browser; a small example app; docs in public wording.

#### P2-67 Bit-exact resume check for paused GPU runs
- **Gap:** 468 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P2-38.
- **Status:** `done` (2026-12-08). [Plan B CPU checkpoint resume](https://github.com/zhangzibo/fidetype/actions/runs/48020023611) passed the bit-exact CPU check on `7050b75`. The generated [GPU comparison](../../experiments/2026-12-07-plan-b-resume/results/gpu-receipt.md) passed the per-field rule on one RX 7800 XT. After a pause at update 1 and reload through update 4, both maximum differences were zero. Result published in `e28c154`.
- **Priority:** medium.
- **Serves:** research labs (trust in paused runs).
- **Depends on:** CPU for the test; one short GPU run on the local GPU when no other GPU job runs.
- **Source:** Plan B results (`c724b8c`, section 5): one run (F/E-b12-s45) was paused at step 372 and resumed. The resume is exact by design (model, optimizer, step and loss window in `latest.pt`; batch, augmentation and torch seeds keyed by the step), but nobody checked it bit for bit. No runner has such a check.
- **Done when:** a test pauses a tiny run at a step, resumes it and compares weights, optimizer state and losses with an unpaused run: equal bit for bit on CPU (in CI); one short GPU run gives the same comparison, equal or within the difference between two unpaused GPU runs, and the result is recorded.

#### P2-68 C API: CMake package and pkg-config files
- **Gap:** 473 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P2-02.
- **Status:** `done`. **Done 2026-12-03 (R-72): `436f464`, `50ad545`, `5c6b7b3`.** `sdk/c/CMakeLists.txt` builds the crate with cargo and defines `fidetype::fidetype_c` (static) and `fidetype::fidetype_c_shared`. Install writes `fidetypeConfig.cmake` (with a version file) and a relocatable `fidetype.pc` (with a `static_libs` variable). The CI job `c-api-cmake` (Linux Debug, Windows MSVC Release, macOS Release) installs, moves the prefix, and builds and runs the example through `find_package`, `add_subdirectory` and pkg-config (shared and static link). The `sdk/c` README shows CMake and pkg-config. Independent review and a fix round. Open: gaps 479-481 (MinGW and cross builds, Linux Release profile, macOS runner capacity).
- **Priority:** medium.
- **Serves:** C and C++ developers (device hosts, toolkit plugins).
- **Depends on:** P2-02 (C API, done with caveats); CPU; CI.
- **Source:** D-20 carried out (`3ac37b2`, `be48149`, `4f5093a`): the crate `fidetype-c` (`sdk/c`) builds a shared and a static library and the header `include/fidetype.h`. There is no CMake package file and no pkg-config `.pc` file. A C or C++ project must set the include path, the library path and the link flags by hand.
- **Done when:** a CMake package (`find_package(fidetype)` with an imported target) and a pkg-config file `fidetype.pc` exist; CI builds the C example through CMake (Linux, Windows) and through `pkg-config --cflags --libs` (Linux); the `sdk/c` README shows both.

#### P2-69 C API: frame row access only through ft_validator_last_row
- **Gap:** 474 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P2-02.
- **Status:** `done`. `71f83fd`. The C header and README define borrowed and caller-owned rows. The external C caller kept two distinct rows after validator destruction. The FFI test matched Rust sparse-to-dense values and checked a short buffer.
- **Priority:** low.
- **Serves:** C and C++ developers (stream consumers).
- **Depends on:** P2-02 (C API, done with caveats); CPU.
- **Source:** D-20 carried out (`3ac37b2`, `be48149`): the C API gives a frame row of the stream validator only through `ft_validator_last_row` (the row of the last frame read). It returns NULL before the first frame. There is no other access to frame rows.
- **Done when:** the frame-row access that C callers need is decided and written down (README of `sdk/c`); the chosen calls exist with FFI tests and golden comparisons against the Rust SDK, or the README says why `ft_validator_last_row` is enough.

#### P2-70 C API in the release workflow: prebuilt libraries
- **Gap:** 475 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P2-02, P2-08.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Priority:** medium.
- **Serves:** C and C++ developers who do not use Rust.
- **Depends on:** P2-02 (C API, done with caveats); P2-68 (pack the CMake and pkg-config files too); the owner approves each release.
- **Source:** D-20 carried out: `.github/workflows/release.yml` publishes the Python, TypeScript and Rust packages. It does not build the C API. No prebuilt library (Windows `.dll` and `.lib`, Linux `.so` and `.a`, macOS `.dylib`) is a release asset. A C user must install Rust and build from source.
- **Done when:** a tag-triggered release job builds the C API for Windows, Linux and macOS; it packs each library with `fidetype.h`, the licence and a SHA-256 file; it attaches the archives to a GitHub release; the crate `fidetype-c` has a version and a changelog entry; `docs/RELEASING.md` names the steps.

#### P2-71 C API: header-only C++ wrapper
- **Gap:** 476 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P2-02.
- **Status:** `done`. Header-only C++ wrapper owns native handles and maps errors. Linux Debug, Windows Release and macOS Release built and ran the example and wrapper test by both CMake routes in hosted run 47882794306 on a578607. `97d6e6e`.
- **Priority:** low.
- **Serves:** C++ developers (toolkit plugins, desktop apps).
- **Depends on:** P2-02 (C API, done with caveats); CPU; CI.
- **Source:** D-20 option (B) is "a thin C ABI over the Rust core plus a header-only C++ wrapper". The C ABI is done (`3ac37b2`, `be48149`, `4f5093a`). The C++ wrapper does not exist. C++ programs use the C header through its `extern "C"` guards (CI builds the example as C++). They must call the free functions by hand.
- **Done when:** a header-only C++ wrapper (for example `include/fidetype.hpp`) gives classes that own the handles (no manual free) and maps the status codes to C++ errors; CI builds and runs a C++ example and a small test with it on Linux, Windows and macOS.

#### P2-72 CI: typing-page WCAG (axe) scan flake (null textContent)
- **Gap:** 478 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P2-65, P14-125.
- **Status:** `done`. **Done 2026-12-03 (R-72): `7e19ed8`.** Cause: `Page.navigate` can reply before the new document is parsed, so the first check read `#conn` on a page without it, or on the old page. `navigate(url)` in `tests/js/cdp_browser.mjs` now waits for a fresh document with readyState "complete" (10 s); `waitFor` is deadline-based and names what it waited for; the axe scan stays strict. Closed by the second done-when branch (the cause is recorded); the 10-run check was not done. Not the same cause as P2-65.
- **Priority:** low.
- **Serves:** the project (stable CI).
- **Depends on:** CI; CPU.
- **Source:** CI on `669477a` (2026-12-03): the job `typing-wcag` (axe scan of the typing page, `tests/test_typing_ui.py`) failed once with "Cannot read properties of null (reading 'textContent')". A re-run passed. A likely cause is a scan before an element exists (not confirmed). This is a second flaky test. The first one (P2-65, gap 448) is a different failure (EBUSY on Windows).
- **Done when:** the cause is found and fixed (for example the test waits until the page is ready before the scan, or the page script checks for a null element); 10 runs of the job show no failure, or the reason is recorded.

#### P2-73 C API CMake: MinGW path and cross builds untested
- **Gap:** 479 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-68.
- **Status:** `done`. Run 48147086260 passed at 3d79dac. Windows job 147763873323 built and ran the static and shared CMake consumers with MinGW GCC. Linux job 147763872529 cross-built both examples for AArch64, checked their ELF machine and executed both under QEMU. Both target steps succeeded. This completes gap 479.
- **Priority:** low.
- **Serves:** C and C++ developers on MinGW or cross toolchains.
- **Depends on:** P2-68 (done); CI; CPU.
- **Source:** P2-68 review (`50ad545`, `5c6b7b3`): the CMake files choose library names and system libraries from the Rust target (MSVC or GNU, MinGW default). The `c-api-cmake` CI job builds Windows only with MSVC. No job builds with MinGW, and no cross build runs.
- **Done when:** CI builds and runs the C example with the MinGW toolchain on Windows and with one cross build (for example Linux aarch64), or the `sdk/c` README states these as not supported, with the reason.

#### P2-74 C API CMake: Linux Release profile untested in CI
- **Gap:** 480 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-68.
- **Status:** `done` (2026-12-12). b2815df added a Linux Release build, install and relocated CMake consumer. The Linux Release install and consumer examples step passed in hosted run 48134864413.
- **Priority:** low.
- **Serves:** C and C++ developers on Linux.
- **Depends on:** P2-68 (done); CI.
- **Source:** P2-68 (`50ad545`): the `c-api-cmake` job builds Linux in Debug only (macOS and Windows in Release). The Linux Release build is not tested.
- **Done when:** the `c-api-cmake` job also builds, installs and runs the example on Linux in Release (or a Debug / Release matrix).

#### P2-75 CI: macOS runner capacity can cancel the c-api-cmake job
- **Gap:** 481 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-68.
- **Status:** `done` (2026-12-15). The macOS `c-api-cmake` job follows the same rule as conformance. The [contributor policy](../../CONTRIBUTING.md#macos-runner-shortages-2026-12-15) in `8bd466bb` limits runner demand. Verify the exact tested SHA and confirmed runner unavailability before any build or test started. Allow one manual retry per affected macOS job, at most two requests across all runs for that SHA. Retain the original red result. Missing results remain inconclusive and block CI. Actual errors count as failures. A release requires full success on its exact commit, including both macOS jobs, packaging and `all-green`.
- **Priority:** low.
- **Serves:** the project (stable CI).
- **Depends on:** P2-68 (done); CI.
- **Source:** P2-68 CI runs 2026-12-03: when no macOS runner is free, the `c-api-cmake` macOS job can be cancelled. A manual rerun is then needed.
- **Done when:** a rule is set and written in the CI docs: for example a longer queue timeout, an automatic rerun, or the macOS leg is optional on pushes and required before a release; or a dated note records why manual reruns are acceptable.

#### P2-76 TypeScript SDK: no commitExtent helper; @fidetype/react carries a copy
- **Gap:** 482 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66, P14-70.
- **Status:** `done` (R-75). `1b1d014` and review fixes `81ea24b`: bigint counts are compared exactly, so a prefix is never full where Python gives prefix; `parseJson` reads numbers of any length (integers capped at 4300 digits like Python); finality docs and intent/control tests. Independent review: no HIGH. CI green. Follow-up: P2-82.
- **Priority:** medium.
- **Serves:** app developers (TypeScript); one rule for partial commits in every SDK.
- **Depends on:** P2-66 (done with caveats); P14-70 (done); CPU.
- **Source:** P2-66 (`b0aac94`, `7937541`): the Python SDK has `fidetype.commit_extent`, but `@fidetype/sdk` has no `commitExtent`. `sdk/react` has its own copy of the rule (cut a COMMIT to `n_words_committed` words; unknown extent counts as partial).
- **Done when:** `@fidetype/sdk` exports `commitExtent` with the same rules as the Python helper; golden tests compare it with Python on shared cases; `sdk/react` imports it and its copy is removed.

#### P2-77 @fidetype/react: no real-browser test
- **Gap:** 483 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66, P2-47.
- **Status:** `done` (R-74). `ba5b8a0` and `09d5239` add a browser demo and require Chrome in React CI. The React job passed in run `47286498357`. Axe found no violations in 12 states. Manual contrast and screen-reader checks remain.
- **Priority:** medium.
- **Serves:** app developers (confidence that the component works in a browser).
- **Depends on:** P2-66 (done with caveats); the CDP browser driver (`tests/js/cdp_browser.mjs`); CI.
- **Source:** P2-66 done-when asks for tests in jsdom and in one real browser. The 21 tests (`b0aac94`, `7937541`, `3b0dddc`) run in jsdom only.
- **Done when:** CI runs the example app in one real headless browser and checks commit, offer and withhold display, the keyboard keys and the live region; an axe scan finds no violation.

#### P2-78 @fidetype/react: React 19 untested
- **Gap:** 484 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66.
- **Status:** `done` (2026-12-12). 35ec498d covers both React 18 and 19 in the SDK peer range. The react (19.2.4) and react (18.3.1) jobs both passed in hosted run 48147643863.
- **Priority:** low.
- **Serves:** app developers on React 19.
- **Depends on:** P2-66 (done with caveats); CI.
- **Source:** P2-66 (`b0aac94`): the component is tested with one React version only. React 19 is not tested.
- **Done when:** CI runs the `sdk/react` tests on React 18 and React 19; the peer-dependency range in `package.json` matches the tested versions.

#### P2-79 @fidetype/react: no correction text box
- **Gap:** 485 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66.
- **Status:** `done`. Reviewed in `cc6d12a`. The React typing view supports accessible correction and undo.
- **Priority:** low.
- **Serves:** users who correct wrong text; label quality for calibration.
- **Depends on:** P2-66 (done with caveats); CPU.
- **Source:** P2-66 (`b0aac94`): the user can choose, accept, veto, dismiss and undo. The user cannot type the correct text. A typed correction is a strong feedback label.
- **Done when:** an optional correction input emits a correction feedback record with the typed text; keyboard and screen-reader support; tests; README.

#### P2-80 @fidetype/react: feedback record is not an NTS event
- **Gap:** 486 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66.
- **Status:** `done`. Reviewed in `cc6d12a`. Opt-in React feedback records join to the original scored decision in Python.
- **Priority:** medium.
- **Serves:** app developers; calibration from daily use (feedback join).
- **Depends on:** P2-66 (done with caveats); the typing-page feedback format (P14-109); CPU.
- **Source:** P2-66 (`b0aac94`): choose / accept / veto / dismiss / undo emit a component-specific feedback object. It is not an NTS event, and `feedback_join` cannot read it as it is.
- **Done when:** the feedback record is a registered NTS event or maps 1:1 to the format that `feedback_join` reads; a test joins component feedback to a decision log; or a dated note gives the reason not to.

#### P2-81 TypeScript SDK: duplicate final COMMITs without session or utterance keys are typed twice
- **Gap:** 487 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P2-66, P2-04.
- **Status:** `done`. Reviewed in `8319f80`. Retries no longer type the same final text twice.
- **Priority:** medium.
- **Serves:** app developers; users (no double text).
- **Depends on:** P2-66 (done with caveats); CPU.
- **Source:** P2-66 (`3b0dddc`, README): duplicate final decisions are dropped only when the decision has session and utterance keys. Without them, the SDK tracker cannot tell a repeat from a new decision, so a repeated final COMMIT is typed twice.
- **Done when:** the SDK drops a repeated final COMMIT by a stable key (for example `hypothesis_sha256` or the event id) when session and utterance keys are missing, or the spec makes the keys required for final COMMITs; tests in the TypeScript SDK and the component.

#### P2-82 commit_extent ignores a word count of another type
- **Gap:** 501 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-75). Follow-up of P2-76.
- **Status:** `done` (R-76). `b94d003` (an invalid word count gives prefix in Python and TypeScript, 79 parity vectors) and review fixes `73d2445` (infinity no longer raises; an invalid count gives withhold in the AAC bridge, React and the Python typing session; docs). Review: no HIGH. CI green. Follow-up: P2-83.
- **Priority:** medium.
- **Serves:** app developers; one fail-safe rule for partial commits in every SDK.
- **Depends on:** P2-76 (done); CPU. Blocked until the GPU job ends (freeze on `src/fidetype`).
- **Source:** R-75 review of P2-76: Python `fidetype.commit_extent` ignores a count of another type (for example `n_words_top1` given as `"5"`) and falls to the default `full`. The fail-safe rule says that a present non-integer count gives `prefix`.
- **Done when:** Python, TypeScript and the shared golden vectors change in one step; a present non-integer count gives `prefix` in both SDKs; parity tests pass.

#### P2-83 Python typing session shows uncommitted words on a prefix commit
- **Gap:** 507 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-76). Follow-up of P2-82.
- **Status:** `done` (R-77). `0147887`: the typing page shows only the first `n_words_committed` words of a prefix commit; a count of 0 or an invalid count types nothing. Independent review: clean (24 edge cases agree across the typing page, AAC bridge and React). Follow-ups `0f1ba27`: React bigint counts, withheld entries keep no counts, label "first 1 of 4 words", own-code rule in `docs/typing-ui.md`, informative non-normative note in FEP-0001. CI green. React 34, Python 181 passed, 1 skipped. Follow-up: P1-27.
- **Priority:** high (safety: uncommitted words reach the screen).
- **Serves:** users of the Python typing page; one prefix rule in every front end.
- **Depends on:** P2-82 (done); CPU.
- **Source:** P2-82 review (`73d2445`): `src/fidetype/typing_ui/session.py` shows the whole `shown[0]` on a prefix commit with a valid smaller `n_words_committed`. The AAC bridge and React cut the text to the count.
- **Done when:** the Python typing session shows only the first `n_words_committed` words on a prefix commit, as the AAC bridge and React do; tests cover a valid smaller count and the invalid-count withhold.

## P3. Collector (pipeline)

**P3-03 local review (2026-12-08).** Scratch-only R2 passed for Arrow IPC and Parquet. Both real readers returned the five generated decisions in order. Late file collisions preserved existing files and independent exporters, metrics and shutdown completed. Keep config and service out of the checkout until the registered soak import freeze ends. The other native exporter gates remain open.

**Goal:** a vendor-neutral process, like the OpenTelemetry Collector, that takes NTS from any source, applies processors, and sends results to any target. Configuration is a TOML/JSON file (FEP-0006; [decision 2026-11-17](collector-decisions-2026-11.md)).

**Status (2026-11-14):** v0 started early. Draft [FEP-0006](../../spec/feps/0006-collector.md) and `src/fidetype/collector/` ([collector](../concepts/collector.md)): receivers `file` + `websocket`, processors `validate` + `trust` + `redact` + `thin`, exporters `jsonl` + `stdout` + `websocket`, TOML / JSON configuration (no YAML yet), health and metrics. Not yet: LSL, gRPC, OS input exporters, latency budget.

### Deliverables
| Stage | Components |
|---|---|
| **Receivers** | NTS gRPC, WebSocket, LSL, files; device adapters from P4 |
| **Processors** | Trust layer (calibration, conformal sets, decision policy), per-user calibration, LM rescoring, segmenter, **privacy filter** (drop or hash `meta` keys, enforce spec 5.4), rate limiter, provenance stamper |
| **Exporters** | **OS text input**: Windows TSF / IME, Android IME, macOS input method, Linux IBus; Apple BCI HID bridge (spec 6.5); **AAC apps** (WebSocket API for web AAC tools); files (Arrow, JSON Lines); analytics (Parquet, an optional OTLP export of latency metrics) |

- Language: Python for v1 ([decision 2026-11-17](collector-decisions-2026-11.md)). A Rust core can follow later for embedded or on-device use, if a measured need appears (P5-05 already plans a C or Rust on-device trust core).
- A `contrib` folder for third-party components, as in OTel.
- Hard rule: an exporter to an OS input method sends **only committed** decisions. It logs the full NTS next to each output.
- **Value-first link (2026-11-15):** [P14-09](#p14-09-example-aac-integration) uses the WebSocket exporter for an example AAC app integration. P3 scope does not change.

> **Decision (2026-11-17, orchestrator; the user delegated it):** (1) The collector config format is **TOML/JSON (FEP-0006)**, not YAML. FEP-0006 section 6 made this choice on purpose. TOML has explicit types (no YAML "Norway problem", no octal or bool coercion) and is in the Python standard library (`tomllib`). JSON covers configs that programs write. This closes gap 40 = P3-09. (2) Collector v1 is **Python**. The collector, the trust layer, the adapters and the tests exist in Python and meet the latency budget (p95 added about 1–3 ms vs 50 ms). A Rust core can come later if a measured need appears. Record: [collector decisions 2026-11](collector-decisions-2026-11.md).

### Exit criteria
- One TOML/JSON config (FEP-0006) runs: B2T '25 replay → trust processor → file exporter and WebSocket exporter. End-to-end latency is measured and below 50 ms added (our target).
- At least one OS input exporter types committed text into a text field on Windows.
- Components have unit tests and a pipeline integration test in CI.

**Effort:** 30–50 agent-days; about 8 h user testing on the PC. **Depends on:** P2 (Python and Rust), P5 trust API.

**2026-12-16.** 30932858 revokes macOS field consent before client lookup can trigger a callback. Independent review and 45 local checks passed. Native macOS gates remain pending.

**Exporter status (2026-12-12).** P3-03 remains `in_progress`. Windows TSF reached a process-owned editor (6166ae8), and Android IME passed simulated API 34 checks (7644dde). Linux IBus passed 20 synthetic checks. Native Android, IBus and Apple BCI HID delivery remain open. Arrow IPC and Parquet passed real-reader checks on generated decisions. Opt-in local OTLP passed review. Independent review passed for the macOS InputMethodKit bridge after both focus fixes. Twelve generated CPU tests and four independent probes covered focus loss and replacement during activation and insertion. Revoked bindings delivered nothing. A fresh binding delivered one committed prefix to the replacement test client. Native macOS editor delivery remains unverified. The updated Collector guide describes host integration and its verified scope. [Collector guide](../../docs/collector.md). The offline Apple HID button-report bridge passed independent review after fixes to input score semantics and numeric and timing checks. All 62 synthetic CPU tests passed. The application callback received next/previous press and release reports. The Apple pointer bridge passed 52 synthetic checks. Independent ten-second timing probes delivered all 100 reports at 10 Hz and all 500 at 50 Hz to an in-memory sink. Hardware, native OS delivery and Switch Control remain unverified.

**TypeScript forwarding (Dec 12).** The public TypeScript textToForward helper preserves the certified text at handling time when an input object is reused. The replay example marked only the certified prefix for sending and withheld text at a zero limit. The loopback Edge example rendered five generated decisions and the segment boundary. Only a full commit and one certified prefix contributed text. The SDK suite passed 80 tests. Native OS delivery remains outside this check.

**P3-03 Windows (2026-12-15).** Windows consent and deactivation changes in `e240e654` passed the native windowless check. A standard editor test remains pending.

**P3-03 Android and macOS (2026-12-15).** After the target continuity fix in 73316973, the dedicated Android emulator runner and windowless macOS test passed independent review. Only generated and static Windows checks ran. Native execution remains pending.

**P3-03 Linux IBus (2026-12-15).** The manual-only Linux IBus workflow in 73316973 passed local review. Native execution remains unverified.

**P3-03 macOS adapter (2026-12-15).** Still `in_progress`. Commit `0ca84da5` requires consent for the focused widget before the macOS adapter delivers text. Review found a duplicate binding, which was fixed. All 53 generated CPU cases passed. Independent review passed 41 checks and additional probes. Native macOS delivery and the remaining platform checks still need evidence.

**Editor lifecycle rechecks (Dec 12).** The InputMethodKit controller passed 28 generated Windows CPU tests. Replacing the client invalidated stale insertion callbacks. Delayed focus and blur notifications preserved the current binding, and close revoked it. The host supplies widget identity, field eligibility and consent. Native PyObjC registration, callback timing and macOS insertion remain unverified. The Linux IBus harness passed 23 Windows CPU tests with simulated processes and signals. Both Linux opt-in tests skipped. The recheck covered child cleanup after timeout, private launch paths and a protected-field veto even with a permissive fallback. Native Linux process-group cleanup and IBus client delivery still require a native run.

**Status (2026-11-17):** P3-04 `done` (commit `2298e3e`): a pipeline integration test and the latency budget. One TOML file runs receiver (WebSocket, file, LSL) → `validate` → `segment` (new) → `guard` (new: drop-in guard, per-user profile, online ACI) → `jsonl` NTS stream + decision log + `os_text` stub (new) + WebSocket `/decisions`. Outputs reach producer level NTS Trust-ready; p95 added latency 1.1–2.3 ms at 50 Hz for the gated profiles (budget 50 ms); CI job `collector` fails above the budget. The logits guard with its built-in CTC beam search in the collector takes 104–108 ms at p95 (gap 37 = P3-06). [Docs](../../docs/collector.md#integration-test-and-latency-budget). P3-01, P3-02, P3-03 stay `in_progress` (inventory in the tracker notes). P3 exit criteria still open: an OS input exporter that types on Windows (P3-03). Config format: TOML/JSON (FEP-0006), decided 2026-11-17 (gap 40 = P3-09 closed). The B2T '25 replay through the collector is done (P3-08, 2026-11-17: p95 added 2.43 ms). P3-07 (LSL receive stamps) and P7-07 (collector consumer, all kit profiles) are done; new gap 43 = P3-10.

**P3-02 current status.** Done locally in 7e78b939 after the receiver and correction integration checks.

**Earlier P3-02 update (2026-12-12).** The Collector privacy fixes passed review and 41 checks. The privacy filter now checks exported keys and screens kept personal fields and identifiers. P3-02 remains open for the remaining processor work.

**Collector review update (2026-12-12).** P3-01: Experimental gRPC and receiver fan-out passed review. Direct device receivers and the contrib directory are still in progress. P3-02: The standalone per-user calibration module passed independent recheck on seven synthetic CPU tests. Collector feedback and recalibration wiring is under review. [Calibration review](../../experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md)

**Collector receiver and IBus rechecks.** P3-01: Done locally in 7e78b939. Independent device receiver recheck passed all 39 focused CPU tests. Native receiver wiring passed review with 106 tests passing and four optional skips (two grpc and two pyarrow). Checks used generated inputs. Hardware and hosted CI were outside the review. P3-03: The Linux IBus bridge passed independent synthetic review on all 20 checks using the Collector exporter callback. Native IBus, D-Bus and insertion into a real editor remain unverified.

#### P3-06 Logits guard inside the latency budget (incremental decoding)
- **Gap:** 37 of the [open-gap list](open-gaps.md). Follow-up of P3-04, P14-03.
- **Status:** `done`. `3ee68a3`. The normal implant-logits benchmark is in the CI gate. Reviewed local p95 added latency was 13.071 ms for file, 13.443 ms for WebSocket and 8.930 ms for LSL. These figures apply to that generated profile.
- **Depends on:** P3-04 (done); the incremental CTC beam of `fidetype.lm.beam` (precomputes the n-best pairs during frames).
- **Source:** P3-04 (2026-11-17): profile `implant-logits` (the drop-in guard with input kind `logits` decodes with its built-in CTC prefix beam search, beam 64, lexicon, n-best marginal confidences, at each segment end): p95 added latency 104.1 ms (WebSocket), 108.0 ms (file), 107.3 ms (LSL); the search is about 95 % of it (`_nbest_marginal` / `align_pairs`).
- **Done when:** a logits guard in the collector decides within the 50 ms budget at p95 on the `implant-logits` bench profile (for example: decode incrementally while frames arrive, with the same decisions as the offline search on the same input, checked by a test), and the profile joins the CI gate.
- **Evidence (2026-11-19, P11-09):** real EMG replay (emg2qwerty, P11-01 decoder, beam 16, no lexicon, about 500 frames x 33 keys per prompt): `added` p50 58.6 ms, p95 110 ms (median over 8 runs), 222 ms (max); `processor.guard` is almost all of it ([results](../../experiments/2026-11-19-p11-09-emg-trust/results.md)).
- **Evidence (2026-11-19, P11-07):** in-beam character LM, streaming in 40 ms chunks (emg2qwerty, 1,221 windows, 1 thread): beam `push` p95 0.3-0.7 ms per chunk for beams 4-64; added time at the window end (last chunk, n-best, intended merge, gates, `guard.decide`) p95 61-70 ms, almost the same for every beam; CPU acoustic model chunk (NumPy CRT, 4 threads) p95 47 ms, GPU 4 ms. So the 50 ms CPU rule fails at every beam (108-117 ms); the beam is not the bottleneck ([results](../../experiments/2026-11-20-p11-07-emg-beam-lm/results.md#latency-1221-evaluation-windows-1-thread-chunk-4-frames--40-ms)). Follow-up: P3-12 (gap 122).
- **Evidence (2026-11-20, P3-12):** with the streaming CRT model and the incremental guard decision (`TrustGuard.session()`, `StreamingTrustLayer.push_frames`), the same EMG decoder + guard decides in p95 6.39 ms on CPU with the same decisions as the offline guard ([results](../../experiments/2026-11-20-p3-12-emg-latency-budget/results.md)). The collector guard processor and the `implant-logits` bench profile do not use them yet, so this item stays open.

#### P3-07 Receive stamps for LSL input (merge-window wait in the latency)
- **Gap:** 38 of the [open-gap list](open-gaps.md). Follow-up of P3-04, P3-01.
- **Status:** `done` (2026-11-17, commit `2984990`). The LSL source marks each released event with its pull time (`LSLEventSource.arrival_key`); the collector's LSL receiver sets it to `_fidetype_t_recv` (`time.perf_counter` clock, never exported), and the latency recorder counts `receive` and `added` from it. Result: the merge-window wait was the largest part of the LSL latency (implant-speech p95 61.3 ms at the default `merge_window_s` 0.05, not 1.1 ms). Two fixes: `LSLEventSource.poll` waits at most until the oldest held event's merge window ends; the bench uses `merge_window_s = 0.02`. New LSL p95 added: implant-speech 26.8 ms, emg-key 22.9 ms (PASS). [Docs](../../docs/collector.md#lsl-input-receive-stamps-heartbeat-and-merge-window). New gap 43 = P3-10.
- **Depends on:** P3-04 (done); `fidetype.adapters.lsl` (LSLEventSource).
- **Source:** P3-04 (2026-11-17): for LSL input the `added` latency starts at the receiver's poll return. The inlet merge window (`merge_window_s`, default 50 ms) can hold an event before that; this wait is not measured. WebSocket input has `ws_t_recv`, LSL input has no equal stamp.
- **Done when:** the LSL receiver stamps each event at pull time (local clock, not sent on), the latency recorder uses it for `receive` and `added`, and the LSL bench numbers include the merge wait.

#### P3-08 B2T '25 replay through the collector with the latency budget
- **Gap:** 39 of the [open-gap list](open-gaps.md). Follow-up of P3-04.
- **Status:** `done` (2026-11-17, commit `2984990` (code; results committed with this record)). 120 T15 `val_eval` trials (M4-12 fixed0 log-probs + the P14-03 word LM n-best) at real time over WebSocket into one collector: `validate` -> `segment` -> `guard` (n-best guard calibrated on `val_select`, null controls passed, per-user profile, online ACI) -> NTS file + decision log + `os_text` stub + WebSocket `/decisions`. p95 added **2.43 ms** (budget 50 ms); producer level NTS Trust-ready; 120 decisions, all OFFER (the weak M4-12 decoder: no commit, see P15-19). Re-runnable with `--decoder m4-13`. [Results](../../experiments/2026-11-17-p3-08-b2t25-collector-replay/results.md).
- **Depends on:** P3-04 (done); B2T '25 data on the local machine (not in CI); a B2T guard or trust configuration (P6-02 entries).
- **Source:** P3-04 (2026-11-17): the P3 exit criterion names a B2T '25 replay; P3-04 uses synthetic input only (CI has no data).
- **Done when:** a local run replays B2T '25 at real time into the collector (WebSocket or LSL), with a trust step and the file and WebSocket exporters; the outputs pass `nts-conform` (producer level reported) and the p95 added latency is reported against the 50 ms budget in an experiment page.

#### P3-09 YAML configuration: roadmap or FEP-0006 (user decision)
- **Gap:** 40 of the [open-gap list](open-gaps.md). Follow-up of P3-01.
- **Status:** `done` (2026-11-17). Decided: TOML/JSON (FEP-0006), option (a). The P3 goal and exit criterion now say "TOML/JSON (FEP-0006)". FEP-0006 does not change. The user delegated the decision to the orchestrator. Record: [collector decisions 2026-11](collector-decisions-2026-11.md).
- **Depends on:** a user decision (made 2026-11-17).
- **Source:** P3-04 (2026-11-17): the P3 exit criterion says "one YAML config"; FEP-0006 section 6 decided "TOML and JSON only, YAML not planned" (no new dependency, PyYAML). The integration test uses TOML.
- **Done when:** the user chooses: (a) change the exit criterion to "one TOML or JSON config", or (b) add YAML as an optional extra (`fidetype[yaml]`, PyYAML) and amend FEP-0006; then the roadmap and FEP-0006 say the same.

#### P3-10 LSL merge window inside the latency budget (idle events stream)
- **Gap:** 43 of the [open-gap list](open-gaps.md). Follow-up of P3-07.
- **Status:** `done` (2026-11-17). NTS 1.0 RC4 amendment 5: LSL-C7 heartbeat (an empty events-stream sample moves the events watermark; a two-stream producer SHOULD send one after each frame) and LSL-C8 (at equal times the frame goes first; markers carry the time of the frame before them). FEP-0002 section 6 rules 7-8, vectors L36, L37 (three SDKs). At the receiver default (0.05 s): implant-speech p95 added 1.07 ms (was 60.4 ms), emg-key 2.89 ms; the bench and the CI LSL tests (both gated profiles) now use the default ([collector doc](../../docs/collector.md#lsl-input-receive-stamps-heartbeat-and-merge-window)).
- **Depends on:** P3-07 (done); FEP-0002 (LSL binding, LSL-C6 merge).
- **Source:** P3-07 (2026-11-17): with receive stamps, the inlet merge window is most of the LSL added latency. A frames stream and an idle events stream go through one merge, so each frame and each boundary waits about `merge_window_s`. At the receiver default (0.05 s) implant-speech has p95 added 60.4 ms (over the 50 ms budget); the bench uses 0.02 s (p95 26.8 ms).
- **Done when:** the LSL receiver meets the 50 ms budget at its default settings with a two-stream producer (for example: an events-stream heartbeat in the binding that lets the merge release frames at once, or a default `merge_window_s` below the budget with a measured `late_releases` rate), and FEP-0002 and the docs say the same.

#### P3-11 Collector soak test: 24 h run, reconnects, memory
- **Gap:** 114 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P3-04, M6-13, M6-15.
- **Status:** `in_progress`. The Dec 8 registered soak at e95577e8 was interrupted in epoch 1. The Dec 12 15:29 PST handoff recorded all three launch PIDs absent. The last checkpoint (Dec 8, 23:25 PST) still said running and recorded 3,721/8,640 pairs, 41 WebSocket source resumes, 41 WebSocket client resumes and 20 LSL resumes. The lifetime RSS peak and terminal decision, latency and memory gates are unavailable. A fresh uninterrupted attempt requires a reserved timing slot. The read-only inspector passed 27 synthetic tests. Resuming would start another epoch and cannot establish an uninterrupted pass. [Read-only inspection and recovery](../../experiments/2026-12-07-collector-soak/results.md).
- **Depends on:** P3-04 (done); the M6-15 soak harness (done).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" M6-13 (1 h+) and M6-15 (7 h) soak-tested the live path (BrainFlow -> LSL -> trust). No soak test covers the collector (receivers, guard processor, exporters, WebSocket clients that connect and drop).
- **Done when:** A pre-registered 24 h collector run (replay input over WebSocket and LSL, guard on, file and WebSocket exporters, forced client and source reconnects) meets written criteria: no crash, bounded memory growth, no lost or duplicate decisions, p95 added latency inside the 50 ms budget. A results page gives the check, stop and resume commands.

#### P3-12 Guard end-of-window cost and CPU acoustic model inside the 50 ms budget
- **Gap:** 122 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-07). Follow-up of P3-06, P11-07.
- **Status:** `done` (2026-11-20; pre-registration `cfbc26e`, amendments `a3d9f10`, `b32faab`, `eaa8152`, `6d4fdbd`, results `3a0fd49`). Gap 122 closed. On the same 1,221 evaluation windows (CPU, isolation class timing, 1 thread, clean record) the in-beam LM decoder FL@B8 + arm S guard decides in **p95 6.39 ms** (last 40 ms chunk in -> decision out, model included; p50 4.93 ms); a 40 ms chunk costs p95 3.48 ms. Changes: streaming CRT model (`fidetype.pretrained._crt.CRTStream`, 2.9 ms vs 20.5 ms per chunk), incremental guard decision (`TrustGuard.session()` -> `GuardSession`; `StreamingTrustLayer.push_frames`). Same decisions as the offline guard on 3,663 / 3,663 windows (real, shuffled, zeros); safe WPM v0.1 3.37 unchanged. The pre-registered streaming-model tolerance (1e-5) failed (3.1e-5; float32 rounding; float64 forms agree to 3e-15) -> new gap 142 = [P3-13](#p3-13-streaming-crt-model-in-the-decision-loop). [Results](../../experiments/2026-11-20-p3-12-emg-latency-budget/results.md).
- **Depends on:** P11-07 (done); P3-06 (gap 37); `fidetype.pretrained._crt` (NumPy CRT); CPU.
- **Source:** P11-07 ([results](../../experiments/2026-11-20-p11-07-emg-beam-lm/results.md)): the in-beam LM beam costs at most 0.7 ms p95 per 40 ms chunk, but the end-of-window work (n-best to intended texts, OOV and no-signal gates, `guard.decide`) is 61-70 ms p95 for every beam 4-64, and the CPU model chunk (NumPy, 4 threads) is 47 ms p95 (GPU 4 ms). Beam 8: 67.6 + 47.1 = 114.7 ms > 50 ms.
- **Done when:** a profile names the end-of-window costs; an incremental guard decision (features kept up to date while frames arrive) plus a faster CPU acoustic model (or the GPU path, stated as such) gives p95 <= 50 ms on the same 1,221 windows, with the same decisions as the offline guard (test).

#### P3-13 Streaming CRT model in the decision loop
- **Gap:** 142 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P3-12). Follow-up of P3-12.
- **Status:** `done` (2026-11-21; pre-registration `f7f66b0`, results `09d9eb7`, [results](../../experiments/2026-11-21-p3-13-streaming-crt-loop/results.md)). Gap 142 closed: the streaming per-user CRT (P11-01 weights, CPU) in the decision loop gives the same decisions as the P11-09 batch log-probs on 3,663 / 3,663 windows (1,221 evaluation windows x real / time-shuffled / zero); max p_top1 difference 2.1e-5 (tolerance 1e-3); n-best texts and gates identical; commits 154 / 154; controls 0 / 0; safe WPM v0.1 3.37 [1.92, 5.18] certified, 43 wrong (same as P3-12). Decision p95 8.02 ms (p50 5.41, max 13.7), chunk p95 4.94 ms (model 4.27), clean timing run, 1 thread: about 6 x under the 50 ms budget. C2 log-prob check passes (max probability difference 9.7e-4 on zero EMG; small margin). Stated deviation: gated CER computed instead of no-gate CER. No new gap.
- **Depends on:** P3-12 (done); the P11-01 per-user weights (research only); CPU.
- **Source:** P3-12 ([results](../../experiments/2026-11-20-p3-12-emg-latency-budget/results.md)): the decisions used the P11-09 log-probs; the streaming CRT ran as a cost stand-in (u0 weights). Its float32 output differs from the batch model by up to 3.1e-5 in probability (the pre-registered 1e-5 failed; the float64 forms agree to 3e-15).
- **Done when:** the streaming model output with the per-user weights feeds the guard session and the beam on the 1,221 evaluation windows, and the decisions match those from the batch log-probs, or the differences are counted and the safe WPM v0.1 stays within the P3-12 tolerance (>= 3.32, certified, controls 0).

#### P3-14 Re-measure the implant-logits latency after P2-15
- **Gap:** 163 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P2-15). Follow-up of P3-04, P2-15.
- **Status:** `done`. `3ee68a3`. The collector guide now gives the dated file, WebSocket and LSL measurements. The remeasured implant-logits profile passed the existing local 50 ms limit and joined the CI gate.
- **Depends on:** P2-15 (done; faster CTC beam finalize); CPU.
- **Source:** P2-15 (2026-11-21, commit `ee590af`): after the faster finalize, `implant-logits` takes about 13.3-17.6 ms. The latency tables in docs/collector.md still show about 104-124 ms p95 and "over (not gated)".
- **Done when:** `implant-logits` is re-measured locally, the tables in docs/collector.md are updated, and `implant-logits` is gated if it meets the 50 ms budget.

## P4. Device and toolkit adapters
**Goal:** NTS comes out of the tools that people already use. Dataset replay stands in for devices we do not own.

### Deliverables (in order)
| # | Adapter | Kind | Licence / terms | Notes |
|---|---|---|---|---|
| 1 | **Dataset replay**: Brain-to-Text '25, Willett handwriting, KT-sEMG, Toronto sEMG (commercially clean); SpanishBCBL, emg2qwerty (research only) | replay | CC0 / CC BY 4.0 / CC BY-NC 4.0 ([public datasets](public-datasets.md)) | Replay at real time from files. Tests devices we do not own. Own loader code only |
| 2 | **LSL** in/out | toolkit | MIT ([LSL](../entities/lab-streaming-layer.md)) | Already priority 1 in M6 |
| 3 | **BrainFlow / OpenBCI** | toolkit + boards | MIT ([BrainFlow](../entities/brainflow.md)) | Covers many boards through one API |
| 4 | **MNE-Python** | toolkit | BSD-3-Clause (to check) | Raw → decoder → NTS examples; MNE `Raw` replay |
| 5 | **BCI2000** | toolkit | to check (copyleft suspected) | Separate process over LSL or network; no linking until checked |
| 6 | **OpenViBE** | toolkit | to check (copyleft suspected) | Same rule as BCI2000 |
| 7 | **Emotiv** (Cortex API) | consumer EEG | vendor terms, to check | Probably needs an app licence and a device (**user-owned**) |
| 8 | **Muse** (Interaxon) | consumer EEG | vendor terms, to check | Community LSL bridges exist (to check) |
| 9 | **Neurosity** | consumer EEG | SDK licence, to check | `score_semantics = power` style scores ([spec 3.5](../../spec/neuraltextstream-v0.1.md#35-decision-event-development)) |
| 10 | **EMG bands**: [Meta Neural Band](../entities/meta-neural-band.md) (Web Apps shim, `score_semantics = none`), other sEMG bands | consumer EMG | vendor terms, to check | DOM events only for Meta's band today |
| 11 | **[Apple BCI HID](../entities/apple-bci-hid.md)** bridge + logger | OS input | Apple developer terms, to check | Lossy downstream bridge (spec 6.5) |

- **Status (2026-11-15):** two generic decoder-output adapters exist: [CTC-logits adapter](../concepts/ctc-logits-adapter.md) (frames from any CTC decoder) and [text n-best adapter](../concepts/text-nbest-adapter.md) (text-only decoders → hypothesis stream). Dataset replay adapters so far: B2T '25, Toronto sEMG, SpanishBCBL, [Willett handwriting](../entities/willett-handwriting-2021.md#replay-adapter-p4-01-2026-11-14) and [KT-sEMG](../entities/kt-semg-dataset.md#replay-adapter-p4-01-2026-11-14) (both 2026-11-14). [emg2qwerty](../entities/emg2qwerty.md#replay-adapter-p4-01-2026-11-15) followed on 2026-11-15 (research only). All six replay adapters of deliverable 1 exist; P4-01 is done.
- Each adapter has a replay test that runs in CI with no hardware.
- **Value-first link (2026-11-15):** [P14-04](#p14-04-live-decode-from-lab-tools) builds a one-command live path on the LSL and BrainFlow / OpenBCI adapters of deliverables 2–3 (task P4-02). P4 scope does not change.
- **P4-02 done (2026-11-16):** LSL in/out (M6-01, `fidetype lsl`), BrainFlow → LSL bridge (M6-08) and an in-process BrainFlow source in `fidetype live` (OpenBCI Cyton / Ganglion through their BrainFlow board ids; untested on a real board: P4-06). Synthetic-board test: CI job `live` runs `fidetype live --source brainflow --board-id -1` and a real pylsl loopback end to end ([docs](../../docs/live-decode.md), `tests/test_live.py`). New gaps: P4-10 (live key-onset detector), P4-11 (reconnect in `fidetype live --source lsl`).
- **P4-03 done (2026-12-08).** c1fb7ca4 adds disk-backed MNE Raw replay to the decoder and collector example. All 20 focused tests passed locally, including one licensed PhysioNet resting EEG file. All 9,760 sample times and 64 voltage channels matched the independent EDF reader within float32 tolerance. Two selected channels produced 244 frames and 61 hypotheses with a generated model. The dedicated workflow installs MNE and runs the hardware-free generated replay. Hosted execution is tracked separately. Hardware, typing accuracy and guard calibration were outside the check.
- **P4-04 (parked, 2026-12-08).** Parked 2026-12-08 (D-33): breadth. Earlier status: in progress. 38a18d9 added process-separated BCI2000 UDP and OpenViBE LSL inputs. At 5ec3eed3 the native OpenViBE 3.5.0 headless player exported one generated 256 Hz Time signal through Send LSL. The receiver produced four ordered frames, one final hypothesis and a stream end in a Trust-ready file. BCI2000 has passed generated P3SpellerTask datagram replay. A native P3SpellerTask selection export remains unverified. The OpenViBE check covers neither the Designer acquisition GUI nor hardware.
- Licence rule: before any code, an agent records the licence or terms in the adapter README. Copyleft toolkits get **process-separated** adapters only. We copy no third-party code.

### Exit criteria
- Four replay adapters (two modalities with commercially clean data) emit valid NTS in CI.
- LSL and BrainFlow adapters pass a live test with the BrainFlow synthetic board.
- Each real-device adapter is tested on the device: **externally blocked** (needs hardware; the user has none today).

**Effort:** 30–60 agent-days; user: hardware purchase or loans (**user-owned**). **Depends on:** P1, P2; dataset downloads.

### Open-gap items (added 2026-11-16)
The user asked that known gaps are fixed later, not forgotten. These items come from agent reports of 2026-11-16. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P4-09 BrainFlow bridge: move `device.board_id` / `device.board_name` out of the reserved namespace
- **Gap:** 9 of the [open-gap list](open-gaps.md). Follow-up of P4-02.
- **Status:** `done`. Commit `18713f9` (2026-11-16): vendor keys `brainflow.board_id`, `brainflow.board_name`; test with no MET-3 warning.
- **Depends on:** P1-04 (semconv registry).
- **Source:** MET-3 warning on BrainFlow bridge streams ([docs/semconv.md](../../docs/semconv.md) rule 3); open-gap list 2026-11-16.
- **Done when:** `src/fidetype/adapters/brainflow_bridge.py` no longer writes custom keys in the reserved `device` namespace: the keys move to a vendor namespace (for example `brainflow.*`) or a FEP registers them in `spec/semconv/`. A bridge stream validates with no MET-3 warning, and a test checks this.

#### P4-10 Live key-onset detector for EMG (no oracle key markers)
- **Gap:** 16 of the [open-gap list](open-gaps.md) (added 2026-11-16 by P14-04). Follow-up of P4-02 / P14-04.
- **Status:** `done`. Commits `c3834c2` (code + pre-registered plan, before any test run) and `de7f84e` (results), 2026-11-17: `fidetype live --timing detect` with `--onset envelope` or a trained linear `*.onset.json` (`fidetype.live.onset`, causal, numpy only). KT-sEMG test runs, ±50 ms: linear detector recall 0.829, precision 0.456, F1 0.588 (H1 >= 0.70 failed; 0.73 on the two dense-typing runs), 238 false alarms / min, matched error median about 20 ms; envelope F1 0.461. End to end: effective key accuracy 0.229 vs 0.274 oracle (0.84x), 172 decisions, 0 commits in every arm (vacuous). New gaps P4-12, P4-13. [Results](../../experiments/2026-11-17-p4-10-onset/results.md).
- **Depends on:** P14-04 (done); KT-sEMG or emg2qwerty data; P11-01 (a stronger EMG decoder can share the detector).
- **Source:** P14-04: `fidetype live` with `markers` timing needs `keypress` onset markers. In the KT-sEMG replay they come from the key log (oracle timing, as in P4-01). A real board gives no markers, so boards use `fixed` timing.
- **Done when:** a causal onset detector (for example an EMG envelope with an adaptive threshold, or a small classifier) runs inside `fidetype live` as `--timing detect`. On the KT-sEMG test runs it finds key onsets with a stated recall and false-alarm rate at a stated tolerance (for example ±50 ms), and the end-to-end replay with detected onsets reports decisions and the wrong-commit rate next to the oracle-timing run.

#### P4-11 Reconnect in `fidetype live --source lsl`
- **Gap:** 17 of the [open-gap list](open-gaps.md) (added 2026-11-16 by P14-04). Follow-up of P4-02 / P14-04.
- **Status:** `done`. Commit `c3834c2` (2026-11-17): `LSLSource` re-resolves a lost signal / marker stream with `fidetype.adapters.lsl._Reopener` / `_Reconnector` (new opt-in backoff), drops the cut segment and the first segment after the gap, and writes `lsl_status` `gap_abort` with the LSL-G3 fields (plus `lsl_cause`); `--max-reconnects`, `--reconnect-timeout`, `--reconnect-backoff`. Tests: scripted-inlet loss (always runs) and a real pylsl outlet closed and opened again (reconnect in 1.9 s; no decision spans the gap; ran in CI, not skipped). [Docs](../../docs/live-decode.md#4-lsl-streams).
- **Depends on:** P14-04 (done); M6-14 / M6-16 (the reconnect code of `fidetype lsl run`).
- **Source:** P14-04: `LSLSource` ends the run when the stream is lost. `fidetype lsl run` has non-blocking reconnect, but its event source makes NTS frames inside the inlet and cannot pass key markers to a raw-signal model.
- **Done when:** `fidetype live --source lsl` survives a stream loss: it drops the open segment (no decision on a cut input), re-resolves the stream (reusing the `fidetype.adapters.lsl` reconnect code, not a copy) and goes on. A test kills and restarts a loopback outlet and checks that no decision spans the gap.

#### P4-12 Onset detector: false alarms on forearm activity without typing
- **Gap:** 21 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P4-10). Follow-up of P4-10.
- **Status:** `in_progress`. d6d1429 registered the runner. The registered KT-sEMG fit is queued for the next available local CPU timing slot after the collector epoch. Preflight matched the nine development fingerprints and verified registered file presence, the frozen detector and key-window weights. No held-out recording or key payload was opened. Fourteen generated checks passed. At actual slot release, recheck CPU availability, the 2 GiB peak working-set guard, the four-hour cumulative cap and prior stage state before fit. Held-out scoring requires a successful fit and its verified gate digest. F1, per-run precision and detected-versus-oracle CER remain open.
- **Depends on:** P4-10 (done); KT-sEMG or emg2qwerty data; P11-01 (a stronger EMG decoder can share features).
- **Source:** P4-10 ([results](../../experiments/2026-11-17-p4-10-onset/results.md)): on the KT-sEMG test runs with little typing (run26: 107 keys, run27: 230 keys) the linear detector keeps recall 0.90-0.94 but has precision 0.02-0.04; pooled F1 0.588 < 0.70 (H1).
- **Done when:** a pre-registered rerun on the same test runs reaches pooled F1 >= 0.70 at ±50 ms with no run below precision 0.3 (for example with a typing-activity gate, or idle-period negatives in training), and the end-to-end CER with detected onsets is reported next to the oracle CER.

#### P4-13 Segment ends from the signal (no `segment_end` markers)
- **Gap:** 22 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P4-10). Follow-up of P4-10.
- **Status:** `done`. `81e9aa6`. The CLI ends segments after pauses without markers. On one KT-sEMG development recording it produced one offer, zero commits and zero wrong commits. The nearest boundary was 7.23 s from the reference, outside the 2 s tolerance for all three bursts. This meets the reporting criterion only. Held-out onset accuracy remains open under P4-12.
- **Depends on:** P4-10 (done), P4-12.
- **Source:** P4-10: with `--timing detect` the segment ends still come from markers (oracle bursts in the evaluation) or a fixed `--segment-s`.
- **Done when:** `fidetype live` can end a segment after a pause in the detected onsets (for example `--segment-pause S`), and a KT-sEMG replay with no markers at all reports decisions, wrong commits and segment boundary error against the benchmark bursts.

#### P4-14 Flaky reconnect test on the macOS runner
- **Gap:** 81 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-08). Follow-up of P4-11.
- **Status:** `done` (2026-11-18, code `efa56f5`). Done 2026-11-18 (code `efa56f5`). Root cause: a check-then-act race in the reconnect loop, not a slow runner. After a `take()` that returned None, `LSLSource._try_reconnect` (and `LSLEventSource`) called `_Reconnector.done()` twice. If the worker set its inlet and ended between the two calls, the loop saw "ended, no inlet", started a second worker and called `reopen()` a third time (the first inlet was never taken: a leak with real pylsl). Fix: `_Reconnector.take_or_ended()` reads `done()` once, before the last `take()`; both loops use it. The bound stays `== 2`. New deterministic tests replay the race with a scripted fake worker (no thread, no sleep) at 5 schedule points; the old code fails 2 of 5. Also `EventTee.flush()` skips closed files (the "I/O operation on closed file" log errors). Local stability: 19 full runs in a row, 141 passed each (about 95 s per run; the planned 30 runs stopped at 19 because the machine ran low on memory next to GPU training) of `tests/test_live*.py` + LSL adapter tests at idle priority, 0 failures. Done-when note: the "20 times in a row on the macOS runner" check is replaced by the deterministic schedule test, which runs the race window on every OS in every CI run; the macOS job of the push run is green (see the log entry).
- **Depends on:** P4-11 (done).
- **Source:** CI run 44437999699 (commit `747f2ea`, 2026-11-18), job `conformance (macos-latest)`, full pytest suite: `tests/test_live_reconnect.py::test_loss_drops_cut_segment_and_reconnects` failed with `tries["n"] == 3` (expected 2; `losses == 1`, `reconnects == 1` held), plus "I/O operation on closed file" log errors. 1544 other tests passed. The same commit passed on Linux and Windows, and the previous commit passed on macOS, so the test depends on runner timing.
- **Done when:** the cause of the extra `reopen()` call is found and fixed in the code or the test (no retry loop, no wider bound); the test passes 20 times in a row on the macOS runner.

#### P4-15 Device support matrix generated from adapter metadata
- **Gap:** 110 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P4-01, P4-02, P4-06.
- **Status:** `done` (2026-11-21; commit `ffc74f4`; CI `tests` and `tutorials` green on `ffc74f4`). Gap 110 closed. Each `ADAPTER_INFO` declares `support` (real-device / replay-only / synthetic-only; planned = untested), `real_data_evidence`, `transport`, `test_covers` and `limits`. The registry refuses unbacked claims. `python -m fidetype.adapters.registry` generates [docs/device-support.md](../../docs/device-support.md) (0 real device, 14 replay only, 3 synthetic only, 16 untested), and `--check` plus `tests/test_adapter_registry.py` (21 tests) fail when it is stale. Registry schema 0.2.
- **Follow-ups:** gap 176 = [P4-21](#p4-21-nts-over-lsl-transport-on-real-decoder-output) (NTS over LSL on real decoder output); gap 177 = [P4-22](#p4-22-text-nbest-csv-and-json-lines-readers-on-real-decoder-output-files) (`text-nbest` file readers on real decoder output).
- **Depends on:** P4-01, P4-02 (done).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" Adapters exist for six dataset replays, LSL, BrainFlow (OpenBCI and other boards) and WebSocket. No adapter is tested on a real device (the user has no EEG or MEG hardware). No page tells a user which devices work. Real-device tests stay P4-06 and M6-12 (`externally_blocked`, hardware); consumer-device adapters stay P4-05 and M6-02 (wristband demo: P14-07). This item adds no new device item.
- **Done when:** Each adapter declares in metadata its support level (tested on a real device / replay only / synthetic only / untested) and the devices it was tested on. A script generates `docs/device-support.md` from the metadata. CI fails when the page and the metadata differ. The README links the page.
- **Progress (2026-11-20, P14-42):** the P14-42 registry gives each adapter `status` (tested / experimental / planned) and `hardware_tested` (empty for all) in its `ADAPTER_INFO`; [docs/adapters.md](../../docs/adapters.md) is generated with a CI check. Left for P4-15: the four-level support field (real device / replay only / synthetic only / untested) or a decision that `status` + `hardware_tested` replace it, `docs/device-support.md` (or accept `docs/adapters.md`), and the README link.
- **Progress (2026-11-21, P4-16, commit `b73d9a7`):** the `edf` and `openbci-gui` readers are now `tested` on real public files. The catalogue now has 16 `tested` adapters and 1 `experimental` (`brainflow`).

#### P4-16 Real-file check of the EDF and OpenBCI GUI readers
- **Gap:** 134 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-42). Follow-up of P14-42.
- **Status:** `done` (2026-11-21; commit `b73d9a7`; CI `tests` run 44896959230 green). `edf` read PhysioNet EEGMMIDB S001R01.edf and S001R04.edf (ODC-By 1.0) and MNE test.edf / test.bdf (BSD-3); `openbci-gui` read OpenBCI_GUI-v6-blinks-jawClench-alpha.txt (MIT). EDF equals MNE exactly; BDF within 0.17 digital step; OpenBCI against a csv parse within 0.005 uV. Conformance and `fidetype live --source file --speed 0` pass; NTS trust-ready. Both readers are now `tested`. Licences in references/README.md. Local test `tests/test_adapter_files_real.py` (skipped without the data); no real file committed. Bugs fixed: OpenBCI millisecond time stamps; the CLI gave 0 windows with non-keypress markers; a clearer error for GUI v4 files.
- **Follow-up:** gap 157 = [P4-18](#p4-18-openbci-gui-reader-on-a-real-gui-v5-recording-and-packet-drops).
- **Depends on:** P14-42 (done); public files with a licence that allows the test.
- **Source:** P14-42: the `edf` and `openbci-gui` readers pass the conformance helper on synthetic files only. The synthetic files follow the format descriptions as we know them. No real EDF / BDF file and no real OpenBCI GUI recording has been read, so both are `experimental`.
- **Done when:** each reader reads at least one real public file (for example a PhysioNet EDF+ recording and an OpenBCI GUI sample file; licences checked and recorded) outside the repository, the values match a second reader (for example MNE) within the format resolution, and the registry status becomes `tested`. No real file is committed.

#### P4-17 File-reader sources in the `fidetype live` command
- **Gap:** 135 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-42). Follow-up of P14-42, P14-04.
- **Status:** `done` (2026-11-21; commit `ae50049`; CI `tests` run 44896306731 green). `fidetype live --source file --path FILE [--reader ID]` picks the reader from the adapter registry by `file_patterns`; errors exit 2 / 3; `--speed` applies; the NTS header gets `fidetype.live.source="file"` and `fidetype.file_reader`. The template and CONTRIBUTING 7.1 say how a new reader joins. Test `tests/test_live_file_source.py`; registry `--check` passes.
- **Depends on:** P14-42 (done), P14-04 (done).
- **Source:** P14-42: `edf.open_source()` and `openbci_gui.open_source()` return `fidetype live` signal sources, but `fidetype live --source` accepts only `synthetic`, `brainflow` and `lsl`. A user cannot replay a recording file from the command line.
- **Done when:** `fidetype live --source file --path <file>` (or one option per reader) picks the reader from the registry, with a test on a synthetic file; the template and CONTRIBUTING 7.1 say how a new reader joins.

#### P4-18 OpenBCI GUI reader on a real GUI v5+ recording and packet drops
- **Gap:** 157 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P4-16). Follow-up of P4-16.
- **Status:** `done` (2026-11-21; commit `300d44f`; CI `tests` run 44935694762 green). Gap 157 closed by orchestrator decision: the met parts close, the rest is split. Packet drops: the reader checks the Cyton Sample Index (wrap 0-255 is not a drop; step 1 Cyton, 2 Daisy). Default `on_drop="gap"`: rows are kept, later times are corrected, `Chunk.gap` with cause `sample_index`, and the live runner writes `gap_abort`. `on_drop="error"` is available. Reason for the gap default: real files often have drops (Nepali file: 20 drops). Real GUI v5 files with time stamps in seconds (not committed; licences in references/README.md): Bot-Ro-Bot/Silent-Speech-Recognition-in-Nepali `OpenBCI-RAW-2021-05-13_15-21-21.txt` (GPL-3.0; Cyton 8 ch 250 Hz, GUI v5.0, Unix seconds; 20 drops / 30 samples lost, same as a plain-loop check) and Mendeley Data cp586sfzrt v4 `OpenBCI-RAW-2026-05-07_14-48-12.txt` (CC BY 4.0; Cyton + Daisy 16 ch 125 Hz, seconds; Marker Channel present but all zero). Tests: 9 synthetic in `tests/test_adapter_openbci_gui.py`; local `tests/test_adapter_openbci_gui_real.py` (env `FIDETYPE_P4_18_DATA`). Not met: non-zero markers on a real file.
- **Follow-ups:** gap 167 = [P4-19](#p4-19-openbci-gui-reader-on-a-real-recording-with-non-zero-marker-channel-values) (non-zero markers, externally blocked); gap 168 = [P4-20](#p4-20-sample-index-check-on-ganglion) (Ganglion index rule, low priority).
- **Depends on:** P4-16 (done); an openly licensed real OpenBCI GUI v5+ recording.
- **Source:** P4-16 (2026-11-21, commit `b73d9a7`): the only real OpenBCI GUI file read (OpenBCI_GUI-v6-blinks-jawClench-alpha.txt, MIT) has millisecond time stamps and no non-zero markers. The reader does not check the Sample Index for jumps (packet drops).
- **Done when:** the `openbci-gui` reader is checked on an openly licensed real OpenBCI GUI v5+ recording with time stamps in seconds and non-zero markers (licence recorded, file not committed), and a Sample Index jump (packet drop) raises an error or is recorded as a gap, with a test.

#### P4-19 OpenBCI GUI reader on a real recording with non-zero Marker Channel values
- **Gap:** 167 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P4-18). Follow-up of P4-18.
- **Status:** `externally_blocked` (needs an openly licensed file from outside people).
- **Depends on:** P4-18 (done); an openly licensed real OpenBCI GUI v5.1+ recording with non-zero Marker Channel values.
- **Source:** P4-18 (2026-11-21, commit `300d44f`): both real GUI v5 files read have time stamps in seconds, but no non-zero marker (Nepali file GUI v5.0, no Marker Channel; Mendeley cp586sfzrt v4 file: Marker Channel present but all zero). Search done: GitHub code search 85 repos (54 without a licence); Zenodo API 403; Mendeley 3 datasets; OSF and Figshare not searched directly.
- **Done when:** an openly licensed real OpenBCI GUI v5.1+ file with non-zero Marker Channel values is read, its marker times match a csv parse, the licence is recorded, and the file is not committed.

#### P4-20 Sample Index check on Ganglion
- **Gap:** 168 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P4-18). Follow-up of P4-18.
- **Status:** `done` (2026-12-15). Commit `26e7a77d` checks Ganglion sample indices against the [OpenBCI GUI packet tracker](https://github.com/OpenBCI/OpenBCI_GUI/blob/master/OpenBCI_GUI/PacketLossTracker.pde#L219-L265). The firmware and accelerometer settings determine the sequence, so callers must specify the mode. A gap of one or more whole cycles is indistinguishable from continuity. Independent verification passed 28 synthetic tests and 80,200 transitions. No real recording was used. Low priority.
- **Depends on:** P4-18 (done); a real or documented Ganglion GUI file. CPU.
- **Source:** P4-18 (2026-11-21, commit `300d44f`): the packet-drop check knows the Sample Index rule for Cyton (step 1, wrap 0-255) and Cyton + Daisy (step 2) only. No Ganglion file was read.
- **Done when:** a real or documented Ganglion GUI file gives the index rule, and drops are detected with a test.

#### P4-21 NTS-over-LSL transport on real decoder output
- **Gap:** 176 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P4-15). Follow-up of P4-15.
- **Status:** `done` (2026-11-22). Gap 176 closed. (plan `6039ad0`, results `bd597d7`, [results](../../experiments/2026-11-22-p4-21-lsl-replay/results.md)): 816 real B2T '25 trials over a real pylsl loopback (pylsl 1.18.6, one machine). Decisions over LSL = in-process = batch on 816 / 816; 161,503 `double64` frames bit-equal; 0 faults. The `lsl` matrix row is now `replay-only`. Matrix: 0 real device / 15 replay-only / 2 synthetic-only / 16 untested. Limits: one host, unpaced, hypothesis route only for trust decisions.
- **Follow-ups:** gap 186 = [P4-23](#p4-23-nts-over-lsl-across-two-hosts-with-a-paced-latency-run); gap 187 = [P4-24](#p4-24-frames-route-trust-decisions-over-lsl-on-real-streams).
- **Depends on:** P4-15 (done); the local B2T '25 NTS streams; CPU.
- **Source:** P4-15 (2026-11-21, commit `ffc74f4`, [docs/device-support.md](../../docs/device-support.md)): the `lsl` transport is `tested` only through a synthetic loopback (support level `synthetic-only`). The NTS-over-LSL path has not carried real decoder output yet (the raw-signal LSL path has: `lsl-signal-source`).
- **Done when:** real B2T '25 NTS streams are replayed over LSL (as M6-11 did for WebSocket), the evidence is recorded, and the matrix row cites it.

#### P4-22 `text-nbest` CSV and JSON Lines readers on real decoder output files
- **Gap:** 177 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P4-15). Follow-up of P4-15.
- **Status:** `done` (2026-11-22). Gap 177 closed. (plan `6039ad0`, results `bd597d7`, [results](../../experiments/2026-11-22-p4-22-nbest-readers/results.md)): `read_csv` / `read_jsonl` on real decoder output (1,718 online 1-best texts of the Card et al. 2024 decoder; 816 M4-06 10-best lists with 8,158 items). Exact round trip, 0 conformance failures. Honest scope: no local tool writes these forms, so a converter made the files (the decoders are real, the layout is ours); the real texts have 0 CSV quoting cases.
- **Follow-ups:** gap 188 = [P4-25](#p4-25-text-nbest-csv-reader-on-a-third-party-file-and-real-quoting-cases).
- **Depends on:** P4-15 (done); output files of a real decoder; CPU.
- **Source:** P4-15 (2026-11-21, commit `ffc74f4`, [docs/device-support.md](../../docs/device-support.md)): only `normalise_item` has seen real n-best lists (the KT-sEMG LDA lists of P5-33). The CSV and JSON Lines file readers ran on synthetic files only.
- **Done when:** both readers parse real decoder output files in a test or experiment, and the matrix row cites it.

#### P4-23 NTS over LSL across two hosts with a paced latency run
- **Gap:** 186 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P4-21). Follow-up of P4-21.
- **Status:** `in_progress` (2026-12-15). In `4b2326f9`, 23 synthetic tests passed. Both CLI roles ran through 816 simulated paced trials with no faults. The harness recovered the injected 12 ms delay. Actual two-host latency remains unmeasured. Low priority.
- **Depends on:** P4-21 (done); a second machine on the same network; CPU. Low priority.
- **Source:** P4-21 (2026-11-22, results `bd597d7`, [results](../../experiments/2026-11-22-p4-21-lsl-replay/results.md)): one machine, localhost, unpaced replay. The clock correction between hosts and the real-time latency are not tested.
- **Done when:** the P4-21 hypothesis route runs between two hosts with the same pass checks (decisions = in-process on every trial, 0 faults), and a paced (real-time) replay of real streams reports the end-to-end latency (median, p95) against the collector latency budget.

#### P4-24 Frames-route trust decisions over LSL on real streams
- **Gap:** 187 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P4-21). Follow-up of P4-21.
- **Status:** `in_progress` (2026-12-15). In `16bbf8d7`, 37 generated tests passed after fixes to fault serialization and strict completion checks on timeout. Transport, in-process and batch decisions matched across 816 synthetic trials. The tests recorded 1,632 inlet closures. Commit `c821f9e2` passed 78 synthetic cases after review fixes for checking the pinned configuration and closing partially opened inlets. Real-stream parity remains unverified. Low priority.
- **Depends on:** P4-21 (done); the M4-06 decode function (fresh decodes); CPU. Low priority.
- **Source:** P4-21 (2026-11-22, results `bd597d7`, [results](../../experiments/2026-11-22-p4-21-lsl-replay/results.md)): part B checks the `double64` frames transport only (bit-equal); the trust decisions over LSL used the hypothesis route only.
- **Done when:** real B2T '25 frame streams sent over LSL give trust decisions equal to the in-process frames route (and the batch harness) on every trial, with 0 faults.

#### P4-25 `text-nbest` CSV reader on a third-party file and real quoting cases
- **Gap:** 188 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P4-22). Follow-up of P4-22.
- **Status:** `done`. All 152 edge-space records round-tripped with zero Trust-ready failures. 4e875484.
- **Earlier evidence:** 49d3d7bb verifies 32 real third-party OCR CSV rows through the public reader. IDs, order, texts and numeric scores round-tripped with zero Trust-ready failures. All 32 texts had commas and newlines and 22 had literal quotes. The first 2,753 rows contained no leading or trailing ASCII space. The author replayed 152 published CSV records. One leading and one trailing ASCII space survived reading and serialization. All IDs and strings matched and Trust-ready conformance had zero failures. Independent review passed for these 152 records and the separate 32-row scored OCR replay. [Edge-space review](../../experiments/2026-12-12-p4-25-edge-spaces/notes-2026-12-12-review.md)
- **Depends on:** P4-22 (done); a third-party decoder output file (for example a Kaggle submission writer); CPU. Low priority.
- **Source:** P4-22 (2026-11-22, results `bd597d7`, [results](../../experiments/2026-11-22-p4-22-nbest-readers/results.md)): our converter made the CSV and JSON Lines files, and the real texts have 0 commas, 0 double quotes and 0 edge spaces, so the real files do not exercise CSV quoting.
- **Done when:** `read_csv` parses a file that a third-party tool writes (its own column names through `id_col`, `text_col`, `score_col`) and real texts with commas, quotes and edge spaces, with an exact round trip and 0 conformance failures.

#### P4-26 Producer frame times from the device adapters to the trust layer
- **Gap:** 192 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P5-36). Follow-up of P5-36.
- **Status:** `done`. 4aa8535 completes the device matrix for all 24 implemented adapters after the sender and receiver paths landed in 16ae5e0 and 3ee68a3. With check_frame_times enabled, Collector passes one timestamp per logit row to the trust guard. Generated file, WebSocket and LSL replays flagged reversed, reordered and duplicate frames and preserved decisions on valid segments. Raw sample clocks and n-best hypotheses have no per-logit clock at the live guard. Derived grids cannot detect earlier acquisition faults. Physical hardware was outside this check.
- **Serves:** research labs, small teams.
- **Depends on:** P5-36 (the integrity check, opt-in `frame_times=`); adapters with per-frame producer times; CPU. Optional.
- **Source:** P5-36 (2026-11-22, results `6f45faf`, [results](../../experiments/2026-11-22-p5-36-frame-order/results.md)): the stream-integrity check flags 240 / 240 transport faults and 0 / 160 real streams, but it is opt-in, and no device adapter passes `frame_times=` yet. The Willett data has no producer times of a live device, so I2 tested regular and jittered clocks only.
- **Done when:** each adapter that has per-frame producer times passes them as `frame_times=` to the trust layer; a replay test and a synthetic transport fault (reversed, reordered, duplicated frames) show flagged faults and unchanged decisions on valid streams; the device-support matrix notes which adapters pass times.

#### P4-27 List fidetype.devices in the adapter registry and the CLI
- **Gap:** 294 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-52). Follow-up of P4-05, M6-02.
- **Status:** `done`. **Done 2026-12-02 (`f62d160`; recorded R-65):** `fidetype.devices.profiles` is in the adapter registry (`EXTRA_MODULES`), and the main CLI has a `fidetype devices` command (after `aac-bridge`; patch rebased by hand). `planned.py` drops the planned rows that are now device profiles (muse, unicorn, neurosity-crown, consumer-emg-band) and states the checked Emotiv licence. Generated docs (`docs/adapters.md` / `.json`, `docs/device-support.md`) regenerated; `docs/consumer-devices.md` and the CHANGELOG updated. Full suite: 2621 passed, 13 skipped, 0 failed.
- **Priority:** medium.
- **Serves:** small teams, end users with consumer devices.
- **Depends on:** E2 ([P15-49](#p15-49-gpu-part-of-e2-self-teaching-on-t15)) ends; CPU.
- **Source:** `ad84603` (P4-05 and M6-02 done for code; user decision 2026-11-29: devices through LSL / BrainFlow, no vendor SDKs): `fidetype.devices` has 37 device profiles and its own CLI (`python -m fidetype.devices`), but the adapter registry and the main CLI do not list it yet. The patch waits until E2 ends.
- **Done when:** `fidetype.adapters.registry` lists the device profiles with their support level; the main `fidetype` CLI reaches the devices commands; the adapters and device-support pages show them; the tests pass.

#### P4-28 Built-in signal processing per sensor type
- **Gap:** 303 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P4-05, M6-02, P14-01.
- **Status:** `done`. The live adapter/preset chain records resolved processing metadata. Public calibration and replay checks cover the required sensor types: consumer and research EEG, wrist sEMG, MEG and intracortical features. The original five-of-six-preset study used eight public datasets; later HD-EMG checks measured common referencing, and ECoG/fNIRS excerpts checked chunked filter execution. e95577e8 completed the per-decoder declarations. All seven packaged cards specify raw external preprocessing and describe their native inputs and internal transforms. Fourteen normal CLI lookups and eight focused checks passed. Earlier cards with no declaration remain unknown. Independent clean-channel false-positive evidence is still outstanding under P4-46; that rate is a separate criterion.
- **Priority:** high.
- **Serves:** small teams, research labs, device makers.
- **Depends on:** P4-05 (done for code); P4-27 (registry); CPU; public data per sensor type.
- **Source:** Gap review 2026-11-30 ("Fidetype today vs the north star"): users still need their own pipeline. Processing exists only per dataset (`src/fidetype/data/preprocess.py`, the pretrained readers); there is no general step per sensor type.
- **Done when:** a documented processing step per sensor type (at least EEG and sEMG first, then MEG and implant features): filtering (band-pass, notch), normalisation and artifact handling, with defaults; reachable from the device adapters and the live path; the step is recorded in the stream metadata; tests on public data; each pretrained decoder states the step it expects.

#### P4-29 fidetype live: preset flag for built-in signal processing
- **Gap:** 337 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. **Done 2026-12-01 (`72a462d`; recorded R-62):** `fidetype live --preset NAME|auto`, `--preset-opt KEY=VALUE`, `--unit`, `--device-profile` wrap the source in `fidetype.signal.ProcessedSource` (off by default); the chain is printed, written to `--summary` and named in the NTS header meta; `tests/test_live_preset.py`; docs `signal-processing.md`, `live-decode.md`. CI tests run 46760248510 green. Follow-ups: gaps 404, 407.
- **Priority:** medium.
- **Serves:** small teams, device makers.
- **Depends on:** P4-28; check the E2 freeze list (live path) first.
- **Source:** `c2750e0` (author report): `fidetype.signal` is reachable from Python (`ProcessedSource`, `open_processed`) but `fidetype live` has no preset flag.
- **Done when:** `fidetype live --preset <name>` (with preset options) applies the step; the step is recorded in the stream metadata; test; docs.

#### P4-30 A decoder trained on preset output
- **Gap:** 338 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. 7baefb57 reports the registered 81e9aa6b comparison after nominal-clock amendment 45462c4b. Each arm fitted 13 private decoders with cards declaring its preprocessing. Mean paired held-out accuracy changed by -3.30 percentage points with the EEG research preset. Native had 61/91 correct and the preset 58/91; one person improved, eight tied and four worsened. Run 05 supplied held-out calibration items. The original feedback Test partition remained reserved. Independent review matched the registered endpoints to the aggregate.
- **Priority:** medium.
- **Serves:** small teams, research labs.
- **Depends on:** P4-28; public data; GPU queue (after E2).
- **Source:** `c2750e0` (author report): no decoder is trained on the output of a `fidetype.signal` preset, so the presets are not shown to help decoding.
- **Done when:** at least one decoder (for example sEMG or EEG) is trained and tested on preset output, with a pre-registered comparison to its own preprocessing; the decoder states the preset it expects.

#### P4-31 Validate preset thresholds, reference choices and unit defaults on real public data
- **Gap:** 339 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. **Done 2026-12-01 (`7705b53`, follow-up `f8b3b7e`; recorded R-63)** for the 5 of 6 presets that have local public data; the `hd-emg` part (no data) moves to gap 431 = P4-46. The presets ran on 8 local public datasets (aggregates in [results](../../experiments/2026-12-01-p4-31-preset-validation/results.md); per-recording outputs in `bci-data/derived/p4-31-preset-validation`, not committed). `wrist-semg` agrees with the repo preprocessing (0.93-0.98); `intracortical` matches the T12 recipe (0.999); the MEG unit defaults are correct. Changes: `FLAG_CLIP_FRACTION` 0.01 -> 0.05 (also the `ArtifactFlags` `clip_fraction` default); the line-noise flag now measures the mains residual after the notch (`line_after`; `line_flag="raw"` keeps the old flag): false flags on raw OpenBCI Cyton 0.93-0.98 -> about 0, and a wrong notch is now caught (83-85 % of Cyton blocks); new `RobustZScore` stage (median / IQR), on by default for `eeg-consumer` and `meg`; `spanishbcbl` docstring fixed. `docs/signal-processing.md` cites the results. Follow-ups: gaps 425-432.
- **Priority:** medium.
- **Serves:** small teams, device makers.
- **Depends on:** P4-28; public data per sensor type; CPU.
- **Source:** `c2750e0` (author report) and the `d105312` fix report: artifact thresholds (clipping, flat channel, line-noise ratio), re-reference choices and the unit defaults are not validated on real data; they are untuned.
- **Done when:** per preset, the thresholds and reference choices are checked on at least one public recording (false-flag rate, effect on signal quality) and tuned or justified; results recorded; the docs cite them.

#### P4-32 Signal-processing presets on real devices
- **Gap:** 340 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `externally_blocked`.
- **Priority:** medium.
- **Serves:** device makers, end users.
- **Depends on:** a real device (the user has no EEG / EMG hardware); P4-06.
- **Source:** `c2750e0` and `d105312`: the presets are tested on recorded data and fake boards only, not on a real device.
- **Done when:** each consumer preset runs live on a real device through LSL or BrainFlow; flags and output are checked; results recorded. externally_blocked; it never counts as late.

#### P4-33 tSSS for the MEG preset
- **Gap:** 341 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `in_progress` (2026-12-15). The dfc482dc update to docs/signal-processing.md clarifies the sensor geometry needed for spatial separation and the causal limits of windowed tSSS. Public MEG data testing remains pending.
- **Priority:** low.
- **Serves:** MEG labs.
- **Depends on:** P4-28; MEG data with sensor geometry; CPU.
- **Source:** `c2750e0` (author report): the MEG preset has no temporal signal-space separation (tSSS), the usual first step for MEG noise removal.
- **Done when:** the MEG preset offers tSSS (or SSS) when the sensor geometry is known, or the docs state why it is out of scope for a causal stream; test on public MEG data.

#### P4-34 delay_s includes the IIR group delay
- **Gap:** 342 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. `81e9aa6`. Pipeline.delay_s includes each IIR stage at a documented reference frequency. The cascade reported 0.00573633424570 s at 85 Hz, matching the measured phase slope. A transmission zero yields JSON null.
- **Priority:** low.
- **Serves:** small teams (latency budgets).
- **Depends on:** P4-28; CPU.
- **Source:** `c2750e0` (author report): the reported `delay_s` of a pipeline ignores the group delay of the IIR filters.
- **Done when:** `delay_s` includes the group delay of each IIR stage (at the pass band centre or a stated frequency); test against a measured delay.

#### P4-35 ECoG and fNIRS presets
- **Gap:** 343 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. `81e9aa6`. The documented ECoG and fNIRS presets matched whole-array output across chunks on two licensed public excerpts. The fNIRS excerpt was short and marked poor quality. The evidence covers preprocessing only.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** P4-28; public ECoG and fNIRS data; CPU.
- **Source:** `c2750e0` (author report): presets exist for wrist sEMG, HD-EMG, consumer and research EEG, MEG and intracortical features; none for ECoG or fNIRS.
- **Done when:** documented ECoG and fNIRS presets with cited values; chunked equals offline tests; test on public data.

#### P4-36 LSLSource.info reports channel_units
- **Gap:** 344 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. **Done 2026-12-02 (`ec96c30`, review fixes `f80abce`; recorded R-67):** `LSLSource.info` carries `channel_units` from the LSL stream description (one per channel, or one for all); `open_processed` / `ProcessedSource` use it and state the output unit. A unit list with an empty entry gives no declared unit (fix `f80abce`). Tests with a scripted LSL inlet.
- **Priority:** medium.
- **Serves:** small teams, device makers.
- **Depends on:** E2 end (`src/fidetype/live/sources.py` is imported by frozen adapters); CPU.
- **Source:** `d105312` fix report: `open_processed` uses the stream's declared unit, but `LSLSource.info` has no `channel_units`, so LSL streams fall back to the profile unit. `live/sources.py` was not changed because frozen adapters import it: a post-E2 item.
- **Done when:** `LSLSource.info` reads the channel units from the LSL stream description; `open_processed` uses them; test with a scripted LSL inlet.

#### P4-37 Mixed-unit MEG: per-channel units from the stream metadata
- **Gap:** 345 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P4-28.
- **Status:** `done`. `81e9aa6`. MEG channel units propagate from metadata through normal conversion, with legacy fallback.
- **Priority:** low.
- **Serves:** MEG labs.
- **Depends on:** P4-28; P4-36; CPU.
- **Source:** `d105312` fix report: MEG recordings mix magnetometers (T) and gradiometers (T/m); today the user must give the unit per channel.
- **Done when:** per-channel units are read from the stream or file metadata and converted per channel; test on public MEG data.

#### P4-38 Signal presets: models trained without a preset decode worse with one
- **Gap:** 404 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P4-29.
- **Status:** `done`. `81e9aa6`. Model cards declare the training preset. The normal live CLI warns on a mismatch after resolving auto. Explicit raw and default output matched the baseline. Undeclared legacy training remains unknown except for the exact verified KT card and weight pair.
- **Priority:** medium.
- **Serves:** small teams, device makers.
- **Depends on:** P4-29 (done); CPU.
- **Source:** `72a462d` (P4-29): a model trained without a preset decodes worse when `fidetype live --preset` adds the step. The docs say "train on the same preset", but nothing checks it.
- **Done when:** the model card or the pretrained metadata names its preset, and `fidetype live` warns (or refuses) when the preset differs; test.

#### P4-39 Check the band-edge lowering to 0.45 fs from the live CLI
- **Gap:** 407 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P4-29.
- **Status:** `done`. `81e9aa6`. At 250 Hz the live CLI and emitted NTS metadata both reported 112.5 Hz for the requested 450 Hz upper edge. An 80 Hz request remained unchanged. The reference consumer read both streams.
- **Priority:** low.
- **Serves:** device makers.
- **Depends on:** P4-29 (done); CPU.
- **Source:** `72a462d` (P4-29): a preset band edge above the Nyquist limit is lowered to 0.45 x fs. Nobody checked this path from `fidetype live --preset`.
- **Done when:** a test runs `fidetype live --preset` on a low-rate source and shows the lowered edge in the printed chain and the NTS header meta.

#### P4-40 Line-noise flag: check the residual threshold on labelled mains faults
- **Gap:** 425 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** small teams, device makers.
- **Depends on:** P4-31 (done); recordings with known mains faults; CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): no labelled mains faults were available. The residual threshold (0.5) is checked only on clean recordings and on a simulated notch failure (wrong mains frequency).
- **Done when:** the threshold is checked on recordings with known mains faults (labelled, or made on purpose), the false-flag and missed-flag rates are stated, and the threshold is kept or tuned.

#### P4-41 Line flag: wrong line_hz on weak-mains sEMG is caught in only 13 % of blocks
- **Gap:** 426 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `done` (2026-12-15). Commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates give a mean flag rate of 13.37% with the wrong notch and 0.13% with the matched notch across three equally weighted KT-sEMG runs. The runs had no independent fault labels.
- **Priority:** low.
- **Serves:** EMG device makers.
- **Depends on:** P4-31 (done); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): with the notch at the wrong mains frequency, the new flag finds 83-85 % of the Cyton blocks but only 13 % of the KT-sEMG blocks (weak mains).
- **Done when:** a rule catches a wrong `line_hz` on weak-mains sEMG in most blocks, or the docs state the limit with the number.

#### P4-42 Robust z-score: Mendeley bulk scale 0.62, not 1
- **Gap:** 427 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `done` (2026-12-15). Commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates show a robust bulk scale of 0.62 on the Mendeley file versus the Gaussian reference of 1. The median output standard deviation was 1.10.
- **Priority:** low.
- **Serves:** consumer EEG users.
- **Depends on:** P4-31 (done); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): on Mendeley (`eeg-consumer`) the robust z-score gives an IQR scale of 0.62, not 1. Long artifacts move the running quartiles.
- **Done when:** a change (for example a quartile update that skips flagged blocks) brings the scale nearer 1 with no loss on the other datasets, or the docs state the limit.

#### P4-43 Robust z-score: 2-4 % of samples at the clamp on artifact-heavy EEG
- **Gap:** 428 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `in_progress` (2026-12-15). The clamp comparison in dfc482dc passed 16 synthetic tests and review of paired flags. Real evidence of the effect on flags or decoder output and a clamp decision remain open.
- **Priority:** low.
- **Serves:** consumer EEG users.
- **Depends on:** P4-31 (done); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): with the robust z-score on, the artifact samples go to the clamp (2.4-3.8 % of samples on the artifact-heavy consumer EEG files).
- **Done when:** the effect of the clamped samples on a downstream decoder or on the flags is measured, and the clamp is kept, changed, or the clamped samples are flagged.

#### P4-44 eeg-research preset: check on artifact-heavy data
- **Gap:** 429 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** P4-31 (done); a public artifact-heavy research-grade EEG recording; CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): `eeg-research` (common average, plain z-score) was checked only on clean PhysioNet EEG.
- **Done when:** plain against robust z-score (and the common average) are checked on at least one artifact-heavy research-grade recording; the default is kept or changed; the docs cite it.

#### P4-45 Robust z-score: justify the 1 s start window and the quartile gains
- **Gap:** 430 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `done`. 96ab9dc completed the comparison registered at 3656b2d. Across two EEG and eight EMG recordings, the one-second start with doubled gains was the only cell to reduce both median paired departures in both intervals on both datasets. The production one-second start and original gains remain in use. This six-second diagnostic warrants separate replication. The original Toronto archive verified the eight-recording roster, and the public signal-processing guide cites the results.
- **Priority:** low.
- **Serves:** all preset users.
- **Depends on:** P4-31 (done); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): the start window (exact quartiles of the first 1 s) and the running-quartile gains are our own choice, not tuned.
- **Done when:** a sensitivity check over the start window and the gains on 2 or more datasets is recorded; the values are kept or tuned; the docs cite it.

#### P4-46 hd-emg preset: validate on public high-density EMG data
- **Gap:** 431 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `in_progress`. `1d72e5c` `261e431`. The two high-density EMG reports measure common referencing, including a separate post-warm-up excerpt. Independent clean-channel labels needed for a false-positive estimate remain unavailable.
- **Priority:** medium.
- **Serves:** EMG device makers, research labs.
- **Depends on:** P4-31 (done); a public high-density EMG dataset (download, disk); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): no high-density EMG data was available, so the `hd-emg` thresholds and its common average reference are not checked. This is the part of the P4-31 done-when that P4-31 could not meet.
- **Done when:** `hd-emg` is checked on at least one public high-density EMG recording (false-flag rate, effect of the common average); results recorded; the docs cite them.

#### P4-47 KT-sEMG unit: confirm mV
- **Gap:** 432 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P4-31.
- **Status:** `in_progress` (2026-12-15). Commit `3191b61f` corrected `docs/signal-processing.md`. Neither the KT-sEMG dataset description nor the paper abstract establishes the voltage unit. The loader preserves the stored scale. Confirmation of the unit or a documented conversion is still required.
- **Priority:** low.
- **Serves:** EMG users.
- **Depends on:** P4-31 (done); CPU.
- **Source:** `7705b53` / `f8b3b7e` (P4-31): KT-sEMG values have a median scale of 0.032 in the stated unit; this is below any amplifier noise in uV, so the unit is probably mV. The dataset does not say.
- **Done when:** the unit is confirmed from the dataset authors, paper or code, and the loader and the docs set it.

#### P4-48 ROS 2 bridge for NTS streams and trust decisions
- **Gap:** 449 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-66). Follow-up of P4-02, P4-21.
- **Status:** `done`. `3ee68a3`. The ROS 2 bridge and guide cover both directions for NTS and trust decisions. Generated round-trip checks passed. The recorded native DDS skip satisfies the explicit skip option. Native ROS interoperability remains unverified.
- **Priority:** medium.
- **Serves:** robotics and assistive-robot developers (ROS 2 users).
- **Depends on:** P4-02 (done), P4-21 (done); a ROS 2 install (for example `rclpy` on Linux or in a container) for the tests; CPU.
- **Source:** Outside adoption advice (shared by the user 2026-12-02): many BCI control projects (robot arms, wheelchairs) run on ROS 2. A bridge lets them use NTS and the trust layer without a new transport. The LSL bridge (P4-02, P4-21) is the model.
- **Done when:** a bridge carries NTS events and `trust_decision` events out to ROS 2 topics and in from ROS 2 topics, as the LSL bridge does; the message types and topic names are documented; a round-trip test passes (ROS 2 in CI or in a container, or a recorded skip reason); a docs page in public wording.

#### P4-49 P300 speller public dataset: replay adapter and end-to-end example
- **Gap:** 452 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-66). Follow-up of P4-01.
- **Status:** `done` (with caveats). **Done with caveats 2026-12-03 (R-72): `a0c2b6d`, review fixes `f8d488f`, `49d1ce6`.** Data: bigP3BCI (PhysioNet, CC BY 4.0, doi:10.13026/0byy-ry86), Study A, row-column, 13 participants; 1.07 GB local in `bci-data/raw/bigp3bci` (no data in the repo; per-file SHA-256 manifest committed; recorded in `references/README.md`). Adapter `fidetype.adapters.bigp3bci` (EDF+ runs, NumPy shrinkage-LDA reference decoder with a "no selection" class, NTS JSON Lines: one stimulus event per flash, one frame and one final hypothesis per character). `python -m fidetype.demo.p300_speller` runs replay -> classifier -> NTS -> trust guard -> text (`--synthetic` without data). Docs `docs/p300-speller.md`; tests on synthetic EDF fixtures. The independent review found a post-hoc switch of the null control. Fix: the sequence-shuffle control is the gate, with a 10-seed rule (pass on 9 or more of 10 seeds, and the lag control passes), set before the 10-seed results were seen. Results on 468 held-out characters (null limit 23 commits): **7 sequences** calibrated, 288 commits, 2 wrong, wrong-commit rate 0.0043 (limit 0.05), shuffle 10 / 10 seeds, lag 22; **3 sequences** guard refused (0 / 10 seeds, median 31.5); **2 sequences** calibrated (10 / 10, lag 10) but the offer null control fails (the offers are not signal-driven). Open: gaps 493-497.
- **Priority:** medium.
- **Serves:** EEG users and research labs (P300 spellers are the most common non-invasive typing BCI).
- **Depends on:** a public P300 speller dataset whose licence allows use (candidates: BNCI Horizon 2020 P300 sets, BCI Competition III data set II; licence check first); CPU.
- **Source:** Outside adoption advice (shared by the user 2026-12-02): a P300 speller demo shows that NTS and the trust layer work on cheap EEG, not only on implants and EMG.
- **Done when:** the licence is checked and recorded in `references/README.md`; a replay adapter emits NTS (flashes as stimulus events, character choices as hypotheses with scores); one command runs an end-to-end example (replay -> simple classifier -> trust guard -> text); tests on a small fixture; docs in public wording.

#### P4-50 LSL: no LabRecorder or OpenViBE test
- **Gap:** 490 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-02, P4-21.
- **Status:** `done`. Met the explicit documentation option. Sections 5 and 9 of docs/lsl.md disclose the untested LabRecorder and OpenViBE routes. The recorded checks cover pylsl loopback only. `7ec64a7`.
- **Priority:** medium.
- **Serves:** EEG labs that record with LabRecorder or use OpenViBE.
- **Depends on:** P4-02 (done); LabRecorder and OpenViBE installs; CPU.
- **Source:** LSL docs page (`7ec64a7`): the commands were checked on a pylsl loopback only. Nobody checked that LabRecorder records the decision stream to XDF, or that OpenViBE receives it.
- **Done when:** a recorded check (versions and date) shows that LabRecorder records the NTS and decision streams to XDF and that the file reads back, and that OpenViBE receives the stream; or `docs/lsl.md` states these as untested.

#### P4-51 Adapters table links lsl to the wiki page, not docs/lsl.md
- **Gap:** 491 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-02.
- **Status:** `done`. `3ee68a3`. The generated LSL registry row links to docs/lsl.md. The catalogue regeneration and target-link checks passed.
- **Priority:** low.
- **Serves:** outside readers (docs navigation).
- **Depends on:** CPU; text only.
- **Source:** LSL docs page (`7ec64a7`): the `lsl` row of the adapters table in `docs/adapters.md` links to the wiki page, not to the new user page `docs/lsl.md`.
- **Done when:** the `lsl` row links to `docs/lsl.md`; the docs link check passes.

#### P4-52 P300 demo: why 2 sequences pass and 3 sequences fail the shuffle control
- **Gap:** 493 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-49.
- **Status:** `done`. 3eb9dd26 published the paired comparison registered at 794d559b. On the same 468 calibration characters, the two-sequence guard fit passed all ten shuffle seeds with either input. The three-sequence fit passed seven seeds with two-sequence input and none with three. Changing the fit alone therefore crossed the nine-seed gate. Adding the third shuffled sequence raised candidate commits at both fixed fits. Both historical diagonal summaries reproduced. Independent review passed on the aggregate and generated checks. The production rule stayed fixed.
- **Priority:** medium.
- **Serves:** research labs (trust in the null control).
- **Depends on:** P4-49 (done with caveats); CPU.
- **Source:** P4-49 (`49d1ce6`): the sequence-shuffle control passes at 2 sequences (10 of 10 seeds, median 11.5 commits on 468 null inputs) and fails at 3 sequences (0 of 10, median 31.5; limit 23). Nobody has explained why fewer sequences pass.
- **Done when:** an analysis explains the difference with numbers (for example the score distributions on real and null inputs per sequence count); the pre-set gate rule does not change.

#### P4-53 P300 demo: lag control at 22 of 23 at 7 sequences (thin margin)
- **Gap:** 494 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-49.
- **Status:** `todo` 2026-12-16 ([fbd16e29](../../experiments/2026-12-08-p300-sequence-shuffle/notes-2026-12-16-lag.md)). Correction to the original report. At 22/468, 23 still passes and 24 fails. Only one delay and seed were measured at seven sequences. The multi-lag or multi-seed interval remains missing.
- **Priority:** medium.
- **Serves:** research labs, users (a robust gate).
- **Depends on:** P4-49 (done with caveats); CPU.
- **Source:** P4-49 (`49d1ce6`): at 7 sequences the lag control gives 22 commits on 468 null inputs; the limit is 23. One more commit would refuse the guard.
- **Done when:** the lag control is reported over several lags or seeds with an interval; if the interval crosses the limit, `docs/p300-speller.md` says that the 7-sequence guard is not robust.

#### P4-54 P300 demo: same 5 words in calibration and test
- **Gap:** 495 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-49.
- **Status:** `done`. `d6d1429`. The two test prompts were absent from all calibration prompts. On 195 eligible characters the guard committed 93 times with one wrong commit (0.51% of eligible items). The participant-cluster 95% interval was 0% to 38.18%. The same 13 people contributed calibration and test data.
- **Priority:** medium.
- **Serves:** research labs (a fair held-out test).
- **Depends on:** P4-49 (done with caveats); bigP3BCI data with other words (other studies or sessions); CPU.
- **Source:** P4-49 (`f8d488f`, docs): calibration and test runs of Study A use the same 5 words, so the test is not word-disjoint. The docs state the caveat.
- **Done when:** a test on words not in the calibration set gives the wrong-commit rate with an interval, or a dated note says why the data cannot give such a split.

#### P4-55 P300 demo: per-user bound not certified
- **Gap:** 496 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-49.
- **Status:** `done`. `ad47cae`. The Study A report gives calibration status and commit, wrong and item counts for each of 13 participants. Across 468 items the pooled guard committed 288 times, with two errors. No participant had the 95 held-out calibration items needed for the simultaneous target.
- **Priority:** medium.
- **Serves:** users (a bound that holds for each person).
- **Depends on:** P4-49 (done with caveats); CPU.
- **Source:** P4-49 (`f8d488f`, docs): the guard is calibrated on pooled participants. The wrong-commit bound holds for the pool, not for each user. The docs warn about it.
- **Done when:** per-user results (calibrated or not, commits, wrong commits) for each participant, and the number of items per user that a per-user guarantee needs; or the docs keep the warning with these numbers.

## P5. Trust layer to product grade
**Goal:** the trust layer works for one person, gives stated guarantees, records where each output came from, respects consent, and runs on the device.

### Deliverables
1. **Personalisation:** per-user calibration profiles; online recalibration from user corrections; drift detection. **Done (P5-01, 2026-11-16):** `fidetype.trust.personal` (`UserProfile`: hashed id, guard, calibration stats, `config_id` history, `consent_ref` placeholder, no text; `PersonalTrust`: tighten at once, re-calibrate only through `TrustGuardUpdater` / `GuardedUpdateLoop`) and `fidetype.trust.drift` (anytime-valid conformal and betting tests). T12 16-day replay: drift-triggered re-calibration on the guard risk needs 384 check labels vs 768 daily, same 15 commits and wrong-commit rate 0.0022 ([results](../../experiments/2026-11-16-p5-01-personal/results.md), [concept](../concepts/trust-personalisation.md)).
2. **Safety guarantees:** conformal risk control for a wrong-commit limit (finite-sample, as in M2-13); adaptive conformal for non-exchangeable streams; a written guarantee sheet per policy (what holds, under which assumptions). **Done 2026-11-16 (P5-02):** CRC / LTT drop-in (P14-03), precision LTT, joint fluent-wrong + precision LTT (one test), adaptive conformal on the drop-in guard (`guard.online`: ACI, ACI-window, window, bandit), and one uniform sheet per policy (`fidetype.guarantee-sheet/1.0`; [docs](../../docs/trust-guarantee.md) sections 10-12). Useful operating points still need a stronger decoder (M4-13, P11).
3. **Provenance ledger:** an append-only, hash-chained ledger: data → weights → calibration → each committed output. Licence flags (NC data cannot reach product weights; [licence rule](project-plan.md#licence-rule)). v0 done (M2-09, 2026-11-11): decision-level ledger, [provenance ledger](../concepts/provenance-ledger.md). **Done 2026-11-17 (P5-03):** `source` / `artifact` entries with SPDX licences and checked flags (`fidetype.trust.licence`); each decision carries `research_only` / `commercial_ok` / `product_ok`; a product artifact with NC inputs is refused; `LedgerView.lineage`, CLI `lineage`, `anchor`, `verify --anchor`; lineage spec files and the Collector option `ledger.lineage`. B2T '25 demo: full lineage of one committed word, 8 entries, verify PASS ([experiment](../../experiments/2026-11-17-p5-03-lineage/results.md); [docs](../../docs/provenance-and-privacy.md)). Open: gaps 47 (licence keys in NTS), 48 (signed anchor).
4. **Privacy and consent:** consent records referenced by `consent.ref`; the privacy processor (P3); data minimisation defaults (`data.derived = true`, no raw samples); deletion on request. **Done 2026-11-17 (P5-04):** `fidetype.trust.privacy` (`check_consent_ref`, `ConsentRecord` with purposes / expiry / withdrawal, `PrivacyPolicy`, `delete_profile`, `erase` with a deletion receipt); Collector processor `privacy` (keep / drop / hash per `meta` key, PII scan, text drop or HMAC; built-in minimal default); ledger redaction with tombstones under the new hash rule `salted-body` (the chain still verifies). Open: gap 49 (erasure in Collector output files).
5. **Neural-data law review** (information for design, not legal advice):

   | Jurisdiction | Instrument | Status in this wiki (checked 2026-11-17, P5-04) |
   |---|---|---|
   | Colorado | HB24-1058 (effective 7 Aug 2024) | Verified (primary) |
   | California | SB 1223 (effective 1 Jan 2025); AB 1883 workplace (chaptered 30 Sep 2026); SB 44 failed | Verified (secondary) |
   | Montana | SB 163 (effective 1 Oct 2025; genetic-data businesses only) | Verified (secondary) |
   | Connecticut | SB 1295 = PA 25-113 (effective 1 Jul 2026; CNS only) | Verified (secondary) |
   | Vermont | Act 101 (neurological rights, 18 May 2026); Act 145 (privacy act, effective 1 Jan 2028) | Verified (primary) |
   | Delaware | HB 380 (effective 1 Jan 2027) | Verified (secondary) |
   | Minnesota | SF 1240 | Pending, no action (primary) |
   | Chile | Ley 21.383, Art. 19 No. 1 (Oct 2021); Girardi v. Emotiv (Aug 2023) | Verified (primary / secondary) |
   | EU | GDPR Art. 9 (neural data not named); AI Act Art. 5 (from 2 Feb 2025); EDPS TechDispatch 2024 | Verified (primary / secondary) |
   | US federal | MIND Act S. 2925 (introduced 29 Sep 2025; study bill; no progress) | Verified (primary) |
   | UNESCO | Recommendation on the Ethics of Neurotechnology (adopted 11 Nov 2025) | Verified (primary) |

   Full table with dates, scopes, duties and confidence marks: [neural-data law table](neural-data-law.md) (**not legal advice**). The legal review stays P5-06 (externally blocked).

6. **On-device operation:** a quantised trust core in the C/Rust SDK; runs on a phone or a Raspberry-Pi-class board; no network needed. **Done for code 2026-11-30 (P5-05, `a375ed0`):** Rust `no_std` core `sdk/rust/src/trust_core.rs`, bundle format `fidetype.trust-core/0.1`, exporter `fidetype.trust.core_export`; 368 golden vectors, decisions 368 / 368 equal, numbers within 1e-12; quantised agreement 99.73 % (8 fraction bits); p50 4.2 µs, p99 25 µs per decision on a desktop CPU ([docs](../../docs/on-device-trust.md)). Embedded hardware untested. Follow-ups: P5-49 … P5-54, P2-33 (gaps 296-302).

### Exit criteria
- On B2T '25 and two other replay sets, the wrong-commit rate stays below the set limit at the stated confidence level.
- The ledger reproduces the full lineage of one committed word. **Met 2026-11-17 (P5-03)** on a B2T '25 subset replay ([report](../../experiments/2026-11-17-p5-03-lineage/results/lineage-report.md)).
- The trust core runs on-device with less than 20 ms per decision (our target). **Met on a desktop CPU 2026-11-30** (P5-05: p50 4.2 µs, p99 25 µs); not yet measured on an embedded target (P5-49).
- A legal review of the law table: **externally blocked** (needs a lawyer; user-owned).

**Effort:** 30–50 agent-days. **Depends on:** v0.1 trust core, P3 processors, P11 (better decoders make usefulness testable).

**Value-first link (2026-11-15):** [P14-03](#p14-03-trust-layer-as-a-drop-in-wrapper) packages the deliverable-2 guarantees as a drop-in wrapper for any decoder. P5 scope does not change.

### Open-gap items (added 2026-11-16)
The user asked that known gaps are fixed later, not forgotten. These items come from agent reports of 2026-11-16. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P5-08 Non-vacuous precision bound ("when it types, it is right")
- **Gap:** 3 of the [open-gap list](open-gaps.md). Follow-up of P5-02.
- **Status:** `done`. Done 2026-11-18 (pre-registration `97a2fc4`, results `053e329`, [P5-02 rerun](../../experiments/2026-11-17-p5-02-precision-m4-13/results.md), [summary](m4-13-trust-reruns.md)): on held-out T15 val_eval with the M4-13 decoder, `calibrate(target_precision=0.5)` certifies commit_p 0.73; 104 commits, 17 wrong, precision 0.837 CP95 [0.751, 0.902]; P1-P3 pass. Targets 0.8, 0.9, 0.95 stay infeasible: follow-up P5-20 (gap 58).
- **Depends on:** M4-13 rerun ([plan](../../experiments/2026-11-17-p5-02-precision-m4-13/plan.md)) or a per-word commit; P11-01.
- **Source:** Commits `13f1853` (precision replay vacuous on T15 + T12) and `3dc84bf` (P5-02 done, open point).
- **Done when:** On held-out data of at least one public set, `calibrate(target_precision=)` certifies a commit threshold with at least one commit, and the measured error among commits is at or below the target at the stated confidence. Either the stronger M4-13 decoder (pre-registered rerun) or a per-word commit gives this. If neither does, the result says so with numbers, and the item stays open for P11 decoders.

#### P5-09 Drift test that detects a spread change at the same centre
- **Gap:** 11 of the [open-gap list](open-gaps.md). Follow-up of P5-01.
- **Status:** `done`. Commits `3def17e` (code + plan, before the run) and `9277177` (results), 2026-11-16: opt-in `ConformalDriftTest(spread=True)` adds bets `1 + eps (|2p - 1| - 1/2)`; false alarms 0.007 / 0.040 at 0.01 / 0.05; sd 1 -> 2 and sd 1 -> 0.5 detected in 200 / 200 (median 75 and 66 items); T12 permutation null pass. The small-mean-shift margin (S3, -0.25 sd) was missed: new gap P5-12. [Results](../../experiments/2026-11-16-p5-09-drift-spread/results.md).
- **Depends on:** P5-01.
- **Source:** Commit `9cb7a81` (P5-01 done; scale changes not detected).
- **Done when:** `ConformalDriftTest` (`src/fidetype/trust/drift.py`) can also bet on |p − 1/2| (or an equal spread statistic), so a change of spread at the same centre raises an alarm. A plan with the alarm criteria and the false-alarm check is committed before any test run. Synthetic results show the false-alarm rate at or below the level and detection of a pure spread change.

#### P5-10 PersonalTrust watches the guard risk
- **Gap:** 12 of the [open-gap list](open-gaps.md). Follow-up of P5-01.
- **Status:** `done`. Commits `3def17e` (code + plan) and `9277177` (results), 2026-11-16: opt-in `PersonalTrust(guard_risk_test=True)` (conformal test on the guard risk; default unchanged, documented in CHANGELOG and docs); P5-01 replay reproduced exactly; guard-risk alarms through `PersonalTrust` at the A2g items 697, 1,794, 2,159, 6,647. [Note](../../experiments/2026-11-16-p5-01-personal/results.md#p5-10-guard-risk-test-through-personaltrust-2026-11-16).
- **Depends on:** P5-01.
- **Source:** Commit `9cb7a81` (P5-01: on T12 the guard risk drifts, `p_top1` does not; test not wired into `PersonalTrust`).
- **Done when:** `PersonalTrust` can run the guard-risk drift test (`RiskDriftTest` on the guard risk), not only the `p_top1` test. The default behaviour stays the same and the guard-risk test is opt-in, or the change of default is documented in the changelog and the docs. A test and the T12 replay show the alarm path through `PersonalTrust`.

#### P5-11 Replay the online guards on T12 / T15 through the drop-in API
- **Gap:** 15 of the [open-gap list](open-gaps.md). Follow-up of P5-02.
- **Status:** `done`. Commits `3def17e` (plan) and `9277177` (results), 2026-11-16: `guard.online("aci" | "bandit", floor=False, lam_init=0.3)` gives the P15-04 numbers exactly (T12 35 / 20, q 0.9 37 / 22; T15 48 / 33, 55 / 39; bandit = aci in 20 / 20 seeds); item-level scores equal. Explained differences: the default offline floor (T12 19 / 11, T15 2 / 2), no exploration coins (the policy offers every no-commit item), window warm start (T12 27 / 17 vs 28 / 18). [Results](../../experiments/2026-11-16-p5-11-online-replay/results.md).
- **Depends on:** P5-02, P15-04.
- **Source:** Commit `3dc84bf` (P5-02 done; online guards not yet replayed via the drop-in API).
- **Done when:** A replay on T12 and T15 through the drop-in surface (`guard.online(...)`, `src/fidetype/trust/online_guard.py`) reproduces the P15-04 long-run wrong-commit numbers (which used the controllers directly), or the result explains each difference.

#### P5-12 Spread-aware drift test without the small-shift cost
- **Gap:** 19 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-09). Follow-up of P5-09.
- **Status:** `done`. Positive registered result on generated scalar scores (a18a82c). The fixed 90/10 split passed all nine gates across 2,800 paired replicates. Null alarms were 10/1,000 and 36/1,000 at levels 0.01 and 0.05 (limits 19 and 70). Widening produced 196/200 post-change detections and four early alarms. At -0.25 SD the split gained one detection over the mean baseline (126 vs 125/200); both had 126/200 under historical early credit. At -0.5 and -1.0 SD, primary median delays were 115.5 vs 110 and 46.5 vs 46 items; historical medians were 115 vs 110 and 46 vs 46. All four delay ratios met the 1.25 limit. Participant and field performance remain unmeasured. The default is spread=False. D-26 decided 2026-12-11 (D-35): keep the mean-only default (`spread=False`). [Registered results](../../experiments/spread-aware-drift/results.md) ? [Owner decision](decision-queue.md#open)
- **Depends on:** P5-09 (done).
- **Source:** Commit `9277177` (P5-09 S3: with `spread=True` a -0.25 sd mean shift is detected in 0.445 of runs vs 0.61 without; margin 0.10 missed). On T12 the spread bets also lose 2 of 4 guard-risk alarms.
- **Done when:** a spread-aware variant (for example prior weights that favour the mean bets, or a separate spread test with its own level) keeps the false-alarm level, detects sd 1 -> 2 in at least 95 % of runs, and loses at most 0.10 of detected share at -0.25 sd and at most 25 % median delay at -0.5 / -1.0 sd against the P5-01 test, in a plan committed before the run. Only then may the default of `spread` change (documented in the changelog).

#### P5-13 Licence flags in the stream and in trust decisions (FEP)
- **Gap:** 47 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-03). Follow-up of P5-03.
- **Status:** `done`. Done 2026-11-17 (code `29d17d0`): [FEP-0010](../../spec/feps/0010-data-licence-keys.md), NTS 1.0 RC4 amendment 6. `meta` keys `data.licence` (SPDX id, non-empty string) and `data.research_only` (boolean; MUST be true for a licence without commercial use, MET-12); `trust_decision.input.research_only` (audit key, TD-15). Registry 54 keys (`spec/semconv/attributes/data.yaml`, `trust-decision-input.yaml`). Python, TypeScript, Rust validators check the types; vectors V98 (accept), V99, V100 (reject); 351 vectors. Parity Python = TypeScript = Rust 351/351, kit 36/36, 28,217 fuzz mutants (seeds 1-3, `--n 30`), 0 differences. Producers: the six adapters (emg2qwerty, kt_semg, toronto_semg, willett_handwriting, spanishbcbl_meg (custom `spanishbcbl.licence` dropped), b2t25) via `fidetype.trust.licence.licence_meta`; `track_meta` for the benchmark tracks (test: adapter keys = track keys). Ledger: a stream with the keys becomes a `source` entry; context `stream_sources`; `verify` recomputes the flags. Trust layers: `StreamingTrustLayer` (stream keys + ledger lineage), `IntentTrustLayer`, `ControlTrustLayer`, collector `guard` copy `research_only`. Decisions in the FEP: spelling `licence`; key inside `input` (no schema change); validators check types only. New gaps 56 = P5-18 (LIC-3), 57 = P5-19 (LIC-2).
- **Depends on:** P5-03 (done); a FEP (semantic conventions, MET-10).
- **Source:** P5-03: licence flags live in the provenance ledger only. A producer has no registered `meta` key to declare the data licence (the SpanishBCBL adapter writes the custom key `spanishbcbl.licence`), and an emitted `trust_decision` does not carry `research_only`, so a consumer that reads only the stream or the decision log cannot see that an output depends on NC data.
- **Done when:** a FEP adds optional keys (for example `data.licence` (SPDX id) and `data.research_only`) to the registry with accept / reject vectors in the three SDKs, the reference adapters write them, the ledger reads them into `source` entries, and the trust layers copy `research_only` into `trust_decision` (an audit key, TD-13), with Python = TypeScript = Rust on the vectors.

#### P5-14 Signed or external anchor of the ledger head
- **Gap:** 48 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-03). Follow-up of P5-03, M2-09.
- **Status:** `done`. Done 2026-11-17 (code `b268203`): module `fidetype.trust.anchor` (Ed25519 through the optional extra `[sign]` = `cryptography`, Apache-2.0 OR BSD-3-Clause; in `[dev]`): `generate_key`, `sign_anchor`, `check_signature`, `verify_anchored` (signature + key id, ledger id, anchored entry seq + hash, head = anchor unless `allow_growth`, whole chain). Anchor schema `fidetype.ledger-anchor/1.0`. CLI `keygen` (never overwrites; private key owner-only), `anchor --sign-key-file | --sign-key-env`, `verify --anchor --public-key [--allow-growth]`; a signed anchor without a public key fails. Test: a rewritten ledger with a recomputed chain passes `verify` alone but fails against the signed anchor; a re-signed anchor with another key fails. Redaction keeps anchors valid. External option documented (RFC 3161 via `openssl ts`, second host); no network call. Keys: throwaway keys in tests only. Docs section 4.1 / 4.2. New gap 54 = P5-16.
- **Depends on:** P5-03 (done).
- **Source:** P5-03 added `anchor` / `verify --anchor`, but the anchor is a plain JSON file. A person who can rewrite the whole ledger and the anchor file can recompute the chain (tamper-evident, not tamper-proof).
- **Done when:** the anchor can be signed (for example Ed25519 with a key outside the ledger) or sent to an external store (an RFC 3161 timestamp or a second host), `verify` checks the signature, and a test shows that a rewritten ledger with a recomputed chain fails against a signed anchor.

#### P5-15 Erasure in Collector output files
- **Gap:** 49 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-04). Follow-up of P5-04.
- **Status:** `done`. Done 2026-11-17 (code `b268203`): module `fidetype.trust.erasure`. Collector: `privacy` option `subject_index` (one line per stream: session + `h:` HMAC code of `subject.id`, never the raw id; needs `key_env`) and `jsonl` path placeholder `{session}` (one file per stream / decision session). `erase(outputs=, output_templates=, subject_indexes=, index_key=, sessions=)` and CLI `erase --output --output-template --subject-index --index-key-env --sessions-env`: per-session files deleted, decision-log and `os_text` lines of the subject's sessions removed (other lines byte for byte), NTS stream files deleted when the header subject matches, index lines removed; atomic rewrite. Receipt `fidetype.deletion-receipt/1.1` `outputs`: per file position, form, action, counts, SHA-256 before / after, `nts-conform` before / after; no path, no session id, no subject id; exit 1 if a rewritten file lost conformance. Test: a two-pipeline run (3 streams, 2 subjects) -> erase one subject -> remaining decision log, per-session files and stream file pass `nts-conform check` at the same verdict. Docs section 8. New gap 55 = P5-17.
- **Depends on:** P5-04 (done).
- **Source:** P5-04: `erase` deletes the profile and redacts the ledgers, but the Collector's other outputs (JSON Lines decision logs, passthrough NTS streams, the `os_text` stub log, metrics files) are plain files without a hash chain or a subject index; they are not reached.
- **Done when:** an erasure request can also remove a subject's items from the Collector output files (by `session` / pseudonymous subject, with a receipt entry per file), or the Collector can write those outputs in a redactable form; a test erases one subject from a pipeline run's outputs and the remaining files still pass `nts-conform check`.

#### P5-16 Signed anchors written by the Collector and the trust layers
- **Gap:** 54 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-14). Follow-up of P5-14.
- **Status:** `done`. Done 2026-11-17 (code `29d17d0`): `fidetype.trust.anchor.AutoAnchor(ledger, key, dir, every_n=, every_s=, on_stop=, keep=)` (hooks `ProvenanceLedger.on_append`; timer checked at each entry and each collector loop step) writes Ed25519-signed `anchor-<seq>.json` files into a separate directory (atomic; older anchors unchanged); `load_private_key(key_env= | key_file=)`. Collector `trust` option `ledger.anchor` (`dir`, `key_env` or `key_file`, `every_n`, `every_s`, `on_stop`, `keep`); the key never goes into the config, a log or the metrics (metrics `anchors`: count, newest seq, key id). `verify --anchor <dir> --allow-growth --public-key` checks the newest anchor. Test: a rewrite after the last manual anchor passes the manual anchor but fails against the automatic one (API and CLI); a collector run writes anchors and the key is in no output. Tests skip without `cryptography`. Docs section 4.1a, FEP-0006 section 4.
- **Depends on:** P5-14 (done).
- **Source:** P5-14: an anchor is signed only when the operator runs `anchor --sign-key-file` (or calls `sign_anchor`). The Collector `trust` processor ledger, `StreamingTrustLayer(ledger=)` and live loops never write a signed anchor, so between two manual runs a rewrite of the newest entries is not covered.
- **Done when:** the Collector `trust` ledger option (and the Python API) can write a signed anchor on stop and every N entries or T seconds (key from an environment variable, never in the config file), the anchors go to a separate file or directory, `verify --anchor` can check the newest one with `--allow-growth`, and a test shows that a rewrite of entries written after the last manual anchor fails against the automatic one.

#### P5-17 Collector refuses an input-event file that would mix streams
- **Gap:** 55 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-15). Follow-up of P5-15, P3-04.
- **Status:** `done`. Done 2026-11-17 (code `29d17d0`): the config check refuses (ConfigError naming the reasons) a `jsonl` exporter of input events without `{session}` when its pipelines can carry more than one stream (several receivers, several file paths, a websocket or LSL receiver, or one exporter shared by two pipelines); a decision log is not affected. Reason in docs/collector.md and FEP-0006 section 6 rule 5. Example configs show `{session}`; the P3-04 bench writes `out/streams/{session}.nts.jsonl`. Tests: refused for each case, accepted with `{session}` and for one stream.
- **Depends on:** P5-15 (done).
- **Source:** P5-15: a `jsonl` exporter of input event types without `{session}` writes all streams of a pipeline into one file, one header after the other, with no stream id. Such a file is not one NTS stream, and an erasure can only delete it whole (it reads the first header only).
- **Done when:** the config check refuses (or warns, with a reason in the docs) an input-event `jsonl` exporter without `{session}` when its pipeline can carry more than one stream (several receivers, several file paths, a websocket or LSL receiver), the example configs use `{session}`, and a test covers both cases.

#### P5-18 Collector policy for research-only decisions
- **Gap:** 56 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-13). Follow-up of P5-13.
- **Status:** `done`. Done 2026-11-18 (code `9bccef8`): every collector exporter takes `refuse_research_only = true` (FEP-0006 section 4 rule 6; FEP-0010 LIC-3 answered). It drops decisions (trust, intent, control) with `input.research_only = true` (counter `research_only_refused`); a decision without the key has an unknown licence: `unknown_licence = "refuse"` (default) drops it (counter `licence_unknown_refused`), `"pass"` exports it. One log line at the first drop of each kind (no text, no session id). Input events pass; the option on a `jsonl`/`stdout` exporter without a decision type is a config error. Default (option absent) unchanged. `fidetype.collector.exporters.LicenceGate`, `Exporter.deliver`. Test (`tests/test_research_only_policy.py`): a CC-BY-NC stream types nothing through `os_text` (the decision log keeps all); a CC0 stream types the same text as without the option; unknown rule both ways. Docs: docs/collector.md, docs/provenance-and-privacy.md section 2, examples/collector/collector.toml. New gap 61 = P5-22 (input events).
- **Depends on:** P5-13 (done).
- **Source:** FEP-0010 open question LIC-3: every reference trust layer writes `trust_decision.input.research_only`, but no collector exporter can refuse such decisions. A product build (for example the `os_text` exporter) could type output that depends on non-commercial data.
- **Done when:** an exporter option (for example `refuse_research_only = true`, FEP-0006) drops or blocks research-only decisions with a counter and a log line, a decision without the key is treated by a documented rule (unknown), and a test shows that a CC-BY-NC stream types nothing through a product exporter while a CC0 stream types as before.

#### P5-19 Advisory check: data.research_only agrees with data.licence
- **Gap:** 57 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P5-13). Follow-up of P5-13.
- **Status:** `done`. Done 2026-11-18 (code `9bccef8`): NTS 1.0 RC4 amendment 7. Advisory check `NTS-LICENCE-MATCH` (MET-12) in Python, TypeScript and Rust: `data.research_only = false` with a Creative Commons id with `NC` or `LicenseRef-unknown` (ASCII, without case) is a warning, never a reject; other ids are silent. One table: `fidetype.trust.licence.no_commercial_id` (pattern of `terms`), mirrored by TS `noCommercialId` and Rust `checks::no_commercial_id`; the same test lists in the three SDKs. Vectors V101, V102 (NPZ), V103 (lower case, -IGO): accept with the warning; V104 (CC-BY-SA-4.0): accept, no warning; 355 vectors (v0.1 104). C.1 MET-12 row; rule-map.json regenerated (levels.json unchanged); semconv registry. Parity: Python = TypeScript = Rust 355/355, kit 36/36, 28,487 fuzz mutants (seeds 1-3, `--n 30`), 0 differences. FEP-0010 LIC-2 answered (decision 4).
- **Depends on:** P5-13 (done).
- **Source:** FEP-0010 open question LIC-2: the validators check only the types of `data.licence` and `data.research_only`. A stream with `data.research_only = false` and `data.licence = "CC-BY-NC-4.0"` breaks MET-12 but passes.
- **Done when:** an advisory check (a warning, never a reject; like NTS-MODALITY-MATCH) flags `data.research_only = false` with a licence id that has `NC` (and `LicenseRef-unknown`) in Python, TypeScript and Rust with the same warning, with accept vectors that pin the warning, and three-SDK parity.

#### P5-20 Certified precision at a useful target (0.8 or more)
- **Gap:** 58 of the [open-gap list](open-gaps.md) (added 2026-11-18 by the M4-13 reruns). Follow-up of P5-08.
- **Status:** `todo`.
- **Depends on:** P11-01 decoders, or a per-word commit, or more calibration items.
- **Source:** [P5-02 rerun on M4-13](../../experiments/2026-11-17-p5-02-precision-m4-13/results.md): target 0.5 is certified (104 commits), but 0.8, 0.9 and 0.95 are infeasible. The LTT part has 271 items; 0.8 is feasible in 42 of 1000 resampling draws. Held-out precision at commit_p 0.8 is 0.855 on 69 commits, so the limit is the sample size as much as the decoder.
- **Done when:** on held-out data of at least one public set, `calibrate(target_precision=0.8)` (or higher) certifies a threshold with at least 20 held-out commits, the held-out error among commits is at or below 1 - target, and the null controls pass. The plan is written before the run. If no decoder or commit unit gives this, the result says so with numbers.

#### P5-21 Trust config_id independent of the decode-function label
- **Gap:** 59 of the [open-gap list](open-gaps.md) (added 2026-11-18 by the M4-13 reruns). Follow-up of P15-06.
- **Status:** `done`. Done 2026-11-18 (code `e788029`): `calibrate()` writes the recipe field `decoder` of a custom `decode_fn` as `custom:<qualname>` (no module path) and adds `decoder_id = <decoder_name>@<decoder_version>`. Decision: the module path depends on how the script is loaded, so it stays out of the content hash; the user-given name and version are the stable identity. New ids for guards with a custom `decode_fn` (id version bump, CHANGELOG); saved guard files keep their bytes and ids; `calibrate(decoder_label="module")` reproduces an old id. Test: the same script run as `__main__` and imported as `p1506_run` gives one id (and two ids with the old label).
- **Depends on:** none (CPU, code).
- **Source:** [F2 rerun V4](../../experiments/2026-11-17-f2-m4-13/results.md#v4-on-t12-why-the-ids-differ-exploratory-check-not-pre-registered): the recipe field `decoder` stores the Python module path of a custom decode function (`custom:__main__.calibrate_arm.<locals>.fn` vs `custom:p1506_run.calibrate_arm.<locals>.fn`). The same T12 configuration gets a different `config_id` when the script is imported instead of run (8 of 8 arms; equal after relabelling).
- **Done when:** a decision is written down (with a reason) on which recipe fields enter the content hash, the `config_id` of one configuration no longer depends on how the defining script is loaded (or a stable user-given decoder name is required), old ids still verify (or a migration note says why not), and a test loads the same decoder as `__main__` and as a module and gets one id.

#### P5-22 Licence gate for input-event exporters
- **Gap:** 61 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P5-18). Follow-up of P5-18.
- **Status:** `done` (2026-11-18, code `a38fe87`): yes, per stream by the header keys (FEP-0010 decision 6, FEP-0006 section 4 rule 6); a refused stream writes no file; test `tests/test_input_event_licence_gate.py`.
- **Depends on:** P5-18 (done).
- **Source:** P5-18: `refuse_research_only` acts on decisions only. A `jsonl` or `stdout` exporter of input events (header, frames) copies a research-only stream (`data.research_only = true` in its header) unchanged, for example into a product data store.
- **Done when:** a decision is written down (with a reason) whether an input-event exporter can refuse a research-only stream (by its header keys, per stream, with the unknown rule of P5-18), and, if yes, the option works per stream (header and all its events), with counters and a test (a CC-BY-NC stream writes no file, a CC0 stream writes the same file as before).

#### P5-23 Learned commit-confidence score for the drop-in guard
- **Gap:** 67 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-23). Follow-up of P14-23, P14-03.
- **Status:** `done` (2026-11-18, code + pre-registration `52ef14c`, [results](../../experiments/2026-11-18-p5-23-learned-confidence/results.md)): pre-registered T15 `val_eval` 701: learned 2.64 vs p_top1 2.23, paired diff +0.42 [0.07, 0.78] > half-width 0.35, "learned beats current"; 113 commits / 10 wrong (0.0143, CP95 [0.0069, 0.0261]) vs 104 / 17; AUROC 0.889 vs 0.834; T12 replication 1.87 vs 1.27, +0.60 [-0.18, 1.40], no clear difference; controls 0/300 on both sets. Below the no-BCI 4.02 (P14-23 stays open). New gaps 73 = P5-25, 74 = P5-26.
- **Depends on:** none (CPU, code + one pre-registered T15 replay).
- **Source:** P14-23 [analysis](safe-wpm-bottleneck.md) (exploratory): the guard's `p_top1` has AUROC 0.83 for "top-1 exactly right" on T15 `val_eval`; it commits only 87 of 257 exactly-right sentences. A logistic score on n-best and decoder features (no LLM) has AUROC 0.87 and gives safe WPM 3.50 (168 commits, 30 wrong) against 2.23; with 2 LLM features 4.54. The guard risk is informative but unused by the commit gate (`max_guard_risk` 1.0).
- **Done when:** `calibrate()` can fit an optional commit score on a fit part that is disjoint from the LTT part (three-way split in the sheet), the config hash covers the score, and a pre-registered T15 replay (calibrate on `val_select`, decide `val_eval`) compares it with the current `p_top1` guard on safe WPM v0.1, wrong-commit rate and controls, with the result written up either way.

#### P5-24 Certified prefix commits in the trust guard
- **Gap:** 68 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-23). Follow-up of P14-23, P5-08.
- **Status:** `done` (2026-11-18; code + pre-registration `00a64ba`, [results](../../experiments/2026-11-18-p5-24-prefix-commits/results.md)). `calibrate(confidence="learned", commit_unit="prefix")`; T15 under the PROPOSED safe-wpm v0.2: 4.87 [4.43, 5.30] vs 2.64 (sentence), prefix beats sentence; v0.1 0.53 literal / 1.03 complete-only; T12 4.76 vs 1.87. Follow-ups: P14-28, P5-27.
- **Depends on:** P14-26 (metric v0.2), P5-23 (score fitting). CPU.
- **Source:** P14-23 [analysis](safe-wpm-bottleneck.md) (exploratory): right prefixes of the T15 top-1 sentences hold 57.5 % of all words, exactly-right sentences 33.8 %. A learned, monotone prefix confidence with LTT on the wrong-prefix loss gives about 5.4 safe WPM (505 prefix commits, 23 wrong). A posterior from the 10-best alone is not feasible (shared prefixes get mass 1.0).
- **Done when:** the guard can commit the longest prefix whose confidence passes a certified threshold (loss: the committed prefix is not a prefix of the truth; bound on the rate over all trials), the decision event says how many words are committed, the null controls cover prefixes, and a pre-registered T15 replay reports safe WPM v0.2 next to v0.1.

#### P5-25 Online re-calibration for a guard with a learned commit score
- **Gap:** 73 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P5-23). Follow-up of P5-23, P5-02.
- **Status:** `in_progress`. 0ffedd44 publishes the reviewed T12 preparer for the comparison registered in 43c88bac. Independent text-free projection and digest attestation is still required for both cohorts (400 T12 and 701 T15 trials). Zero real trials scored.
- **Review update (2026-12-12).** The T15 preparer passed independent synthetic review, including rejection of duplicate archive members and noninteger trial counts. Real replay still needs purpose-specific authorization and independent admission of the text-free projections for 400 T12 and 701 T15 trials. For T15, verify chronology, joins, durations, fallback, text counts and exactness, and authenticate every ordered score and eligibility bit. The independent manifest must bind the ordered scores and exact projection digest. Zero real trials scored. [T15 preparer review](../../experiments/frozen-score-online-replay/results/notes-2026-12-12-t15-preparer-cold-review.md)
- **Depends on:** P5-23 (done). CPU.
- **Source:** P5-23 ([results](../../experiments/2026-11-18-p5-23-learned-confidence/results.md)): `TrustGuard.online(...)` (ACI, window, bandit) moves a threshold on `p_top1`; for a guard with `confidence="learned"` it raises a ValueError.
- **Done when:** the online methods move the threshold of the learned score (the score itself stays frozen), their policy sheets state it, and a replay on T15 / T12 with the learned guard reports the online guarantee and safe WPM next to the offline learned guard.

#### P5-26 Learned commit score with the precision and hallucination bounds
- **Gap:** 74 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P5-23). Follow-up of P5-23, P5-02, P15-06.
- **Status:** `in_progress`. 0ffedd44 registers the prospective joint learned-score replay and publishes its scorer and generated tests. Eligible T15 inputs and the registered real evaluation remain outstanding. No real joint-bound result.
- **Review update (2026-12-12).** The T15 joint-score preparer passed independent synthetic review. All ten focused recheck cases passed. Real replay requires an authorized source bundle with independent verification of the historical roster, native scores, zero-cutoff actions, losses and original null draws. Separately attest the exact projection digest against the source identities, split, feature order and producer semantics. The registered evaluation and real joint-bound result remain pending. [Joint-score preparer review](../../experiments/learned-score-joint-replay/notes-2026-12-12-preparation-review.md)
- **Depends on:** P5-23 (done). CPU (LLM arm about 3 GB RAM).
- **Source:** P5-23: `calibrate(confidence="learned")` refuses `target_precision=`, `grounding=` and `llm=` (ValueError). The precision bound and the joint fluent-wrong test choose `commit_p` on `p_top1`.
- **Done when:** the precision LTT and the joint test can run on the learned score (same three-way split: score fit on the fit + policy-grid items, ordering and test on the LTT part as now), with unit tests of the bounds and one T15 replay that states the bounds with the learned score.

#### P5-27 Word-by-word streaming prefix commits within a trial
- **Gap:** 76 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P5-24). Follow-up of P5-24, P3-06.
- **Status:** `done` (2026-11-19; code + pre-registration `5f74c2f`, results `72be974`, [results](../../experiments/2026-11-18-p5-27-streaming-prefix/results.md)). `fidetype.trust.stream_commit`; metric: the PROPOSED several-commits extension of the PROPOSED v0.2 (proposal section 7). T15: stream 2.34 [2.11, 2.57] vs one-commit prefix guard 4.67 [4.26, 5.07], Δ −2.32 [−2.63, −2.02]: single beats stream (safe: 5 / 701 wrong; certified; controls pass). Right words about 10 s earlier. Follow-up: P5-28.
- **Depends on:** P5-24 (done); a metric rule for several commits per trial (v0.3, after the P14-26 decision). CPU.
- **Source:** P5-24 ([results](../../experiments/2026-11-18-p5-24-prefix-commits/results.md)): the prefix guard decides once per trial at the end. On T15 it commits 1,073 of the 2,688 words in the right prefixes of the top-1 texts.
- **Done when:** a streaming guard can commit further words of the same utterance as evidence arrives (each commit certified under one loss that covers all commits of a trial), the decision events chain the commits, and a pre-registered T15 replay reports safe WPM next to the one-commit prefix guard.

#### P5-28 Hybrid streaming and end-of-trial prefix guard
- **Gap:** 92 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P5-27). Follow-up of P5-27.
- **Status:** `done` (2026-11-19; pre-registration + code `e3cb0cb`, results `c359eb6`, [results](../../experiments/2026-11-19-p5-28-hybrid-prefix/results.md)). `fidetype.trust.hybrid_commit`: mid-trial commits with the P5-27 streaming score (λ_mid 0.99, fixed) + the P5-24 end decision (λ_end 0.94, certified jointly on the trial loss). T15 (PROPOSED v0.2 + reading cost + several-commits rule): hybrid 4.89 [4.49, 5.27] vs one-commit guard 4.67 [4.26, 5.07], Δ +0.22 [+0.14, +0.31]: hybrid beats single (18 / 701 wrong; certified; controls pass). Median latency of right words 3.85 s vs 11.20 s. Caution: λ_mid came from P5-27 on the same certify items; the Bonferroni sensitivity gives no clear difference (4.63). T12 moved to P5-29; scorer issue P5-30.
- **Depends on:** P5-27 (done); local M4-13 log-probs and P5-27 checkpoint decodes; for T12 a loader that stays under 1.5 GB. CPU.
- **Source:** P5-27 ([results](../../experiments/2026-11-18-p5-27-streaming-prefix/results.md)): one LTT threshold over about 39 checkpoints per trial is strict (0.99 vs 0.94); the streaming guard commits about 1.7 words at a median 31 % of the trial and never extends a commit at the end (0 complete commits). It gets 2.34 against 4.67 for the one-commit guard, but right words appear about 10 s earlier. T12 was not run (shared loader peak 2,340 MB).
- **Done when:** a guard that combines mid-trial streaming commits with an end-of-trial prefix decision (for example the P5-24 decision at the end, or separate mid / end thresholds on a 2-D LTT grid), certified jointly on the trial loss, is compared in a pre-registered T15 replay with the one-commit prefix guard on safe WPM (proposed v0.2 + reading cost) and on commit latency; plus the T12 replication on a lighter loader, or a recorded reason why it cannot run.

#### P5-29 T12 replication of the streaming and hybrid prefix guards
- **Gap:** 95 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P5-28). Follow-up of P5-27, P5-28.
- **Status:** `todo`.
- **Depends on:** P5-27, P5-28 (done); T12 v2 log-probs (causal decoder); a T12 loader under the memory cap (the shared loader peaked at 2,340 MB in P5-24); CPU, a few hours for the streaming decode.
- **Source:** P5-28 ([results](../../experiments/2026-11-19-p5-28-hybrid-prefix/results.md)): on T15 the hybrid beats the one-commit guard by +0.22 safe WPM, but λ_mid 0.99 came from P5-27 on the same certify items, and with δ split over three λ_mid values the gain disappears. No T12 checkpoint views exist.
- **Done when:** a pre-registered T12 replay (new streaming decode of the T12 v2 log-probs with its own frame timing; streaming score fit; **λ_mid = 0.99 fixed before any T12 number**; λ_end certified jointly) reports stream, hybrid and one-commit safe WPM (proposed v0.2 + reading cost) and commit latency, or a recorded reason why it cannot run.

#### P5-30 safe_wpm: refuse "certified" for an infeasible guarantee when the policy commits
- **Gap:** 96 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P5-28).
- **Status:** `done` (2026-11-19, code `296fb88`; `not-certified` for `feasible: false` with commits, v0.1 and v0.2; rule 6 in docs/safe-wpm.md; test; 100 committed safe-WPM blocks re-checked: no label changes, leaderboard fresh).
- **Depends on:** nothing. CPU.
- **Source:** P5-28 ([results](../../experiments/2026-11-19-p5-28-hybrid-prefix/results.md), Bonferroni sensitivity): `fidetype.benchmark.safe_wpm.certification` reads `feasible: false` as "the policy never commits" and still sets `certified`. The first `calibrate_hybrid` kept mid-trial commits when no λ_end passed, and the scorer labelled that uncertified policy `certified`. `calibrate_hybrid` is fixed (`c359eb6`); the scorer still trusts the flag.
- **Done when:** `safe_wpm` gives a non-certified status (or refuses) when the guarantee is infeasible and at least one trial is committed, with a test; existing entries re-checked.

#### P5-31 Null control for offers
- **Gap:** 136 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-41). Follow-up of P14-41, P14-03.
- **Status:** `done` (2026-11-21; code `534feae`, re-check `367ad72`, [results](../../experiments/2026-11-21-p5-31-offer-control/results.md), [docs](../../docs/trust-guarantee.md) section 5a). The sheet reports the offer rate next to the commit rate on each null control. Rule `offer_control`: null offer rate <= 0.5 x real offer rate, and (null offers <= floor(0.05 n) or one-sided Fisher exact p <= 0.05). `calibrate(offer_control="warn" | "refuse" | "off")`, default `"warn"`; `recheck_offer_control` for a saved guard. All four packaged guards fail (warn mode, no status changes, commit counts equal the sheets): `willett-hw` frame-shuffled 297 / 300, `willett-hw` LM 289 / 300, `t15-m4-13` uniform and frame-shuffled 300 / 300 (still certified for commits), `kt-semg-lda` uniform 300 / 300 and user nulls 173 / 173. Evidence 2026-11-21 (P14-49, `dcc344b`): gate C5 lowers the time-shuffled offers from 13 / 80 to 2 / 80; frame-shuffled stays 77 / 80.
- **Follow-up:** gap 152 = [P5-33](#p5-33-offer-policy-that-withholds-on-no-evidence-input-and-the-offer-control-default) (policy that withholds on no-evidence input, then the default), gap 153 = [P14-56](#p14-56-offer-control-result-in-the-packaged-manifests-and-model-cards) (cards), gap 150 = [P14-54](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw) (`willett-hw` frame order).
- **Evidence:** 2026-11-20 (P14-48, results `28870eb`): LM-readout guard offer rates on null inputs: frame-shuffled 77 / 80 (equal to real input), time-shuffled 13 / 80, zero 0 / 80, uniform 0 / 80.
- **Depends on:** P14-41 (done). CPU.
- **Source:** P14-41 ([results](../../experiments/2026-11-20-p14-41-willett-guard/results.md)): the offer-only `willett-hw` guard offers on 77 / 80 frame-shuffled test inputs, as often as on real input (77 / 80), and the offered top-1 is never exact. The drop-in null controls of `fidetype.trust.calibrate` count only commits.
- **Done when:** the guarantee sheet reports the offer rate on the null controls next to the commit rate, with a stated rule (for example: the offer rate on frame-shuffled input clearly below the real offer rate, or a warning on the sheet), a test, and a rerun on `willett-hw` and one other packaged guard.

#### P5-32 Memory bound for the vector beam search and the LM caches
- **Gap:** 137 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-41). Follow-up of P14-41.
- **Status:** `done` (2026-11-21; commit `5a44e1b`). The `search="vector"` prefix caches and the LM row caches are bounded, with exact results (test). Memory test on a long near-uniform input (T = 10,000, V = 98): push peak 59 MB -> 22 MB, linear in T.
- **Depends on:** P14-41 (done). CPU.
- **Source:** P14-41 ([results](../../experiments/2026-11-20-p14-41-willett-guard/results.md)): the loop prefix search (`PREFIX_CACHE_MAX`) and `ctc_forced_align_many` (groups, frame-wise scores) are now bounded and exact. The `search="vector"` path keeps `lm_score` / `lm_arr` for every prefix that entered the beam, and the LM row caches also grow with T.
- **Done when:** both paths have bounded per-utterance memory with exact results (test), and a CI test decides a long near-uniform input (for example T = 10,000, V = 98) under a stated memory limit.

#### P5-33 Offer policy that withholds on no-evidence input, and the offer-control default
- **Gap:** 152 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P5-31). Follow-up of P5-31.
- **Status:** `done` (2026-11-21; pre-registration `a7abc11`, code and results `9ce8006`, [results](../../experiments/2026-11-21-p5-33-withhold/results.md)). `t15-m4-13` passes the offer null control with the offer gate `coherence >= 0.1869751254594959` (a frame-order feature), on by default: E1 uniform 0 / 300 and frame-shuffled 0 / 300 offers (were 300 / 300); E2 54 LTT commits, unchanged; E3 real LTT offers 212 / 271 (limit >= 185; 217 before); E4 val_eval 104 commits (identical to P14-05), offers 568 / 597 (limit >= 508), nulls 0 / 300 and 0 / 300. `kt-semg-lda`: negative. No candidate passed the selection (`char_lm_best` 100 / 108 user nulls against 103 / 108 real; `char_lm_best` AND margin 0 / 300 uniform but 100 / 108 user nulls); info-only evaluation FAIL (uniform 289 / 300, user nulls 165 / 173, real 63 / 65). Reason: the user nulls are real key windows at random times; key accuracy 0.248.
- **Default decision:** the orchestrator recommends to keep `offer_control="warn"` for now (1 of 4 packaged guards passes) and to revisit after gap 150. The decision itself moved to the user's decision list in HANDOFF.md and is tracked there.
- **Follow-up:** gap 155 = [P5-34](#p5-34-offer-gate-for-kt-semg-lda) (`kt-semg-lda` part, split from this gap); gap 150 = [P14-54](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw) (`willett-hw`, still open).
- **Depends on:** P5-31 (done); gap 150 = [P14-54](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw) for `willett-hw`; local calibration inputs of `t15-m4-13` and `kt-semg-lda`. CPU.
- **Source:** P5-31 re-check (2026-11-21, `367ad72`, [results](../../experiments/2026-11-21-p5-31-offer-control/results.md)): every packaged guard fails the offer null control. `t15-m4-13` offers on 300 / 300 uniform and 300 / 300 frame-shuffled inputs (real 217 / 271). `kt-semg-lda` offers on 300 / 300 uniform inputs and 173 / 173 user nulls (real 65 / 65). `willett-hw` offers on 297 / 300 and 289 / 300 frame-shuffled inputs (real 40 / 40). The mode is `warn`, so no status changed.
- **Note (2026-11-21):** the `willett-hw` part is now met by gap 150 (P14-54, `2c0692f`): 3 of 4 packaged guards pass the offer null control (only `kt-semg-lda` fails, gap 155).
- **Overlap:** the `willett-hw` part has the same done-when as gap 150 (P14-54) and closes there. This item keeps `t15-m4-13` and `kt-semg-lda` (they fail on uniform input too, so they need a gate before the offer list) and the default decision.
- **Done when:** each packaged guard has a policy (for example a no-signal gate before the offer list) under which `recheck_offer_control` passes, or numbers say why not; then a recorded decision whether `offer_control="refuse"` becomes the default, with a test.

#### P5-34 Offer gate for kt-semg-lda
- **Gap:** 155 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P5-33; split from gap 152). Follow-up of P5-33.
- **Status:** `todo`.
- **Depends on:** P5-33 (done); a stronger key decoder (key accuracy 0.248) or a feature that reads the key order across keys; local KT-sEMG calibration inputs. CPU.
- **Source:** P5-33 (2026-11-21, pre-registration `a7abc11`, code and results `9ce8006`, [results](../../experiments/2026-11-21-p5-33-withhold/results.md)): no candidate gate passed the calibration-only selection for `kt-semg-lda` (`char_lm_best`: 100 / 108 user nulls against 103 / 108 real; `char_lm_best` AND margin: 0 / 300 uniform but 100 / 108 user nulls). Info-only evaluation FAIL: uniform 289 / 300, user nulls 165 / 173, real 63 / 65. The user nulls are real key windows at random times, and the key accuracy is 0.248.
- **Done when:** a pre-registered gate, chosen on calibration data only, passes the P5-31 offer null control against both the uniform and the user-null controls, keeps at least 0.85 x the real LTT offers, and leaves the commits unchanged. Then refresh the manifest `offer_control` block from the new re-check.

#### P5-35 Native calibrate path for external per-prefix scores
- **Gap:** 165 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-16). Follow-up of P11-16, P5-24.
- **Status:** `done` (2026-11-21; commit `c1f14e0`, [results](../../experiments/2026-11-21-p5-35-external-prefix-score/results.md); CI `tests` run 44930128741 green). Gap 165 closed. `fidetype.trust.FrozenPrefixScore` + `calibrate(..., commit_unit="prefix", prefix_score=...)`; the score digest enters the `config_id`; `ft.load(path, prefix_score=...)` refuses a missing or other score. LX-FL reproduced exactly: threshold 0.86; LTT record equal (459 items, risk 0.03268, p 0.04882); controls 0 / 5 / 0 of 300; 671 commits (592 prefix), 46 wrong; same decisions 1,221 / 1,221 for real, time-shuffled and zero EMG; `config_id` `tcfg-618d4ca57bb9326b`. The 4 old guard types keep their `config_id` and dicts (vs `9e039c7`). The P5-31 offer null control fails in warn mode (shuffled 60 / 300 offers vs real 157 / 459), as for the other EMG guards. Tests: `tests/test_trust_external_prefix_score.py` (8 fast + 1 local). Docs: docs/trust-guarantee.md 10b.1; CHANGELOG.
- **Depends on:** P11-16 (done); `calibrate(commit_unit="prefix")` (P5-24); CPU.
- **Source:** P11-16 ([results](../../experiments/2026-11-21-p11-16-emg-prefix-confidence/results.md)): LX-FL and LS-FL are certified outside `calibrate` (library function `ltt_prefix_threshold` and the library controls). So they have no `TrustGuard` file, no frame temperature, no guard-risk gate and no `config_id`.
- **Done when:** `calibrate` accepts a frozen external per-prefix score, and LX-FL is reproduced through it (same threshold and decisions) with tests, giving a `TrustGuard` with a `config_id`.

#### P5-36 Frame-order integrity check in the trust layer
- **Gap:** 181 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P14-57). Follow-up of P14-57, P5-31.
- **Status:** `done` (2026-11-23, closed by user decision, option C). Gap 181 closed. The LM guard passes on clean data (P5-36b: `rev_out` 0 / 80, real removed 4 / 80). The built-in guard passed only on the 781 decoder-seen pool sentences (P5-37: `rev_out` 1 / 781, real removed 1 / 781). The built-in guard on clean new data is accepted as weakly tested; the model card says "tested on training data only". Follow-ups: gap 190 = [P14-60](#p14-60-ship-the-lm_beam_direction-offer-gate-in-the-willett-hw-manifests) (done), gap 201 = [P5-40](#p5-40-built-in-direction-gate-on-clean-held-out-data). Earlier: `in_progress` (2026-11-22). Gap 181 stayed open: the done-when was not met for the built-in guard. Evidence 2026-11-22 (P5-36, pre-registration `a705a75`, results `6f45faf`, [results](../../experiments/2026-11-22-p5-36-frame-order/results.md)): the stream-integrity check (opt-in `frame_times=`, ABSTAIN with a reason code, no `config_id` change) passes I1-I3: transport faults flagged 240 / 240, real streams flagged 0 / 160. It cannot see `rev_out` as P14-57 built it (0 / 80; a value fault). The `lm_direction` offer gate is a negative result: `rev_out` offers 10 / 80 and 10 / 80, real offers removed 10 / 80 and 10 / 80 (limits 4). Evidence 2026-11-22 (P5-36b, pre-registration `dab694f`, results `a7bfbc8`, [results](../../experiments/2026-11-22-p5-36b-two-direction-lm/results.md)): the two-direction LM-beam score (`lm_beam_direction`, threshold fit on val S only). LM guard `tcfg-26ae951a20a0cddd` passes (`rev_out` 0 / 80, real removed 4 / 80). Built-in guard `tcfg-39aac48688b8bd12` fails B2 (`rev_out` 1 / 80, real removed 6 / 80; `tau` 0.326). B3-B5 pass. Extra cost 0.1-0.25 s per sentence (median). The done-when needs both guards, so this gap stays open (`in_progress`). Scope question (b) is moot: the user chose route 3. Evidence 2026-11-23 (P5-37, results `2451892`, [results](../../experiments/2026-11-22-p5-37-fixed-threshold/results.md)): with the fixed threshold 0, both guards pass on the 781 decoder-seen pool sentences (built-in `rev_out` offers 1 / 781, real offers removed 1 / 781; LM 0 / 781 and 0 / 781; limits 39). This is weak evidence, as pre-stated, so the gap stays open. Open part: a built-in-guard result on clean new data. To close the gap: a user decision (option C: accept the LM-guard evidence; option D: close the `rev_out` route by design) or new data (option B or E).
- **Follow-ups:** gap 189 = [P5-37](#p5-37-fixed-threshold-0-rule-for-the-lm_beam_direction-offer-gate); gap 190 = [P14-60](#p14-60-ship-the-lm_beam_direction-offer-gate-in-the-willett-hw-manifests); gap 191 = [P5-38](#p5-38-faster-direction-gate-reuse-the-forward-decode); gap 192 = [P4-26](#p4-26-producer-frame-times-from-the-device-adapters-to-the-trust-layer).
- **Serves:** research labs, small teams.
- **Depends on:** P14-57 (done); the P14-57 `rev_out` test set; CPU.
- **Source:** P14-57 (2026-11-21, results `71f954e`, [results](../../experiments/2026-11-21-p14-57-direction-aware-offer/results.md)): a per-sentence time-direction statistic cannot stop log-prob frames reversed after the decoder (`rev_out`) at an acceptable real cost (real offers removed 11 / 80 and 17 / 80). `rev_out` can only come from a software fault, so a stream integrity check is the direct fix.
- **Done when:** frame indices or timestamps in the NTS stream must increase, and the trust layer rejects or flags a stream otherwise. The check is in the trust layer, it is tested on synthetic reversed streams, and the P14-57 `rev_out` test set gives <= 4 / 80 offers with <= 4 / 80 real offers removed. Optional second route: a forward-vs-reverse character-LM direction score.

#### P5-37 Fixed-threshold-0 rule for the lm_beam_direction offer gate
- **Gap:** 189 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P5-36b). Follow-up of P5-36.
- **Status:** `done` (2026-11-23), pass as weak evidence. Gap 189 closed. Evidence 2026-11-23 (P5-37 option A, chosen by the user; data audit `5d74a8e`, pre-registration `d8231f8`, results `2451892`, [results](../../experiments/2026-11-22-p5-37-fixed-threshold/results.md)): fixed `tau` 0 for `lm_beam_direction` on the 781 decoder-seen pool sentences passes for both guards: built-in `tcfg-39aac48688b8bd12` `rev_out` offers 1 / 781, real offers removed 1 / 781; LM `tcfg-f498c0637536daec` 0 / 781 and 0 / 781 (limits 39). C0-C2 hold; nulls S0 / S1 pass. Pre-stated: a pass is weak evidence (the decoder trained on the pool; pool greedy CER 0.218 vs test 0.305). Descriptive: the P5-36b fitted `tau` (0.326) removes 8 / 781 on the same records. Gap 181 (P5-36) stays `in_progress`; gap 190 (P14-60) does not start on this pass alone. No change to the library, gates, guard files, manifests or `config_id` values. Earlier: `blocked` 2026-11-22 on a user decision between options A-E (data audit `5d74a8e`: no clean unused `willett-hw` data); the user chose option A.
- **Serves:** research labs, small teams.
- **Depends on:** P5-36 (P5-36b code: offer-gate feature `lm_beam_direction`); new time-reversed (`rev_out`) draws and real inputs that no earlier step used (another Willett split or another dataset); CPU.
- **Source:** P5-36b (2026-11-22, results `a7bfbc8`, [results](../../experiments/2026-11-22-p5-36b-two-direction-lm/results.md)): the LM guard passes (`rev_out` 0 / 80, real offers removed 4 / 80), the built-in guard fails B2 (real removed 6 / 80) because its fitted `tau` (0.326) comes from a thin val tail. Post hoc, for information only: a fixed threshold 0 would give 1 and 2 real removed and 1 and 2 `rev_out` offers. The P14-57 test set is now used for that choice, so it cannot test it.
- **Done when:** a pre-registered rule with the fixed threshold 0 runs on `rev_out` draws and real inputs that no step of P14-57, P5-36 or P5-36b used, and gives for both `willett-hw` guards at most 5 % `rev_out` offers and at most 5 % real offers removed (4 / 80 or the same rate on the new set size); or numbers say why not. A pass gives gap 181 the evidence for both guards.

#### P5-38 Faster direction gate: reuse the forward decode
- **Gap:** 191 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P5-36b). Follow-up of P5-36.
- **Status:** `done` (2026-11-24, commit `0997a7c`; closed by explicit user decision, option A). Gap 191 closed for the LM guard. `LmReadout` search cache: the LM guard's gate reuses the forward search of its decode. LM-guard extra time per offer 0.128 -> 0.063 s. Identity: 332 / 332 and 746 / 746 decisions equal. The built-in guard is unchanged (0.243 -> 0.249 s), because its decode has no forward LM beam to reuse. That part moved to gap 214 = [P5-41](#p5-41-bit-identical-speed-up-of-the-built-in-guard-direction-gate).
- **Serves:** research labs, small teams.
- **Depends on:** P5-36 (P5-36b code); CPU. Low priority.
- **Source:** P5-36b (2026-11-22, results `a7bfbc8`, [results](../../experiments/2026-11-22-p5-36b-two-direction-lm/results.md)): the gate runs two new beam searches per offer. Extra cost median 0.25 s (built-in) and 0.11 s (LM) per sentence, about 0.43-0.75 of a guard decision. The gate is lazy, so a withhold costs nothing extra.
- **Done when:** the gate reuses the forward beam of the guard decode, so only the reverse beam is new; decisions are equal on the P5-36b val and test sets, and the new median extra time per sentence is measured and reported.

#### P5-39 Offer-gate identity in the guard identity
- **Gap:** 200 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P14-60). Follow-up of P14-60, P14-54.
- **Status:** `done` (2026-11-24, commit `43e7f84`). Gap 200 closed. `offer_gate_id` = `"ogate-"` + 16 hex = SHA-256 of the canonical ordered offer-gate list. `TrustGuard.offer_gate_id`; `guard_id` = `config_id` (no gates) or `config_id` + `offer_gate_id`. Both are in the audit header and records and in the model card line. `config_id` values do not change (tested). **Cite `guard_id` / `offer_gate_id` as the identity of a gated guard.** Full suite 1940 passed, 45 skipped on `c53e6d8`; wording check 0 ids.
- **Serves:** research labs, small teams.
- **Depends on:** P14-60 (done); CPU.
- **Source:** P14-60 (2026-11-23, commit `212da07`): `config_id` is computed from the frozen trust config only. By documented design an offer gate never changes it (as in P14-54). So two guards with different offer-gate lists can have the same `config_id`.
- **Done when:** the guard identity includes a digest of the offer-gate list (features, rules, thresholds, order), for example a gate digest in the audit record and in the manifest identity. Two guards that differ only in their gate lists get different identities. Existing `config_id` values do not change, or a change is documented with its reason. Tests cover both cases.

#### P5-40 Built-in direction gate on clean held-out data
- **Gap:** 201 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the gap 181 decision). Follow-up of P5-36, P5-37.
- **Status:** `done` 2026-12-16 ([809a3de9](../../experiments/2026-11-29-p14-65-willett-hw-v2/results/notes-2026-12-16-certification-limits.md)). The original built-in direction gate has zero unused eligible sentences among 1,000. Both counts were 1/781 on training data and 1/80 retrospectively. The [model card](../../src/fidetype/pretrained/manifests/willett-hw.json) distinguishes v2 and leaves both fresh-data limits unverified. Earlier record. Low priority.
- **Serves:** research labs, small teams.
- **Depends on:** a held-out block (retrain the built-in `willett-hw` decoder with a held-out block; GPU, days) or new public T5 handwriting data. Low priority.
- **Source:** user decision 2026-11-23 (option C, gap 181 closed): the built-in guard passed the fixed threshold 0 only on the 781 decoder-seen pool sentences (P5-37, results `2451892`: `rev_out` offers 1 / 781, real offers removed 1 / 781). This is accepted as weakly tested. The model card says "tested on training data only".
- **Done when:** a pre-registered run with the fixed threshold 0 on clean held-out data gives for the built-in guard at most 5 % `rev_out` offers and at most 5 % real offers removed, or numbers say why not. The model card then states the new result.

#### P5-41 Bit-identical speed-up of the built-in guard direction gate
- **Gap:** 214 of the [open-gap list](open-gaps.md) (added 2026-11-24 by the gap 191 user decision, option A). Follow-up of P5-38.
- **Status:** `done` (2026-11-25, commit `5ed098e`). Gap 214 closed. A faster `LMBeam.push` loop with the same arithmetic (the old loop stays as the test reference). Built-in guard extra time per offer 0.337 -> 0.219 s; LM guard 0.090 -> 0.045 s (measured under load). Decisions bit-identical: 332 / 332 and 746 / 746 per guard; `config_id` and `offer_gate_id` unchanged; full suite 1946 passed. Optional follow-up: gap 235 = [P5-43](#p5-43-compiled-loop-for-the-direction-gate).
- **Serves:** research labs, small teams.
- **Depends on:** P5-38 (done, commit `0997a7c`); CPU. Low priority.
- **Source:** gap 191 = P5-38 result (commit `0997a7c`): the built-in decode has no forward LM beam to reuse. So the built-in `willett-hw` guard's `lm_beam_direction` extra time per offer stayed 0.243 -> 0.249 s (LM guard 0.128 -> 0.063 s).
- **Done when:** the built-in guard's direction-gate extra time per offer drops measurably, with all decisions identical on the same identity check sets (332 / 332 and 746 / 746 in P5-38).

#### P5-42 Per-user base rates and a within-user label null in calibrate
- **Gap:** 221 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the pooled-guard check). Follow-up of P16-06, P11-12.
- **Status:** `done` (2026-11-25; plan `ad51861`, code `41e050b`, results `be13835`, [results](../../experiments/2026-11-25-p5-42-per-user-null/results.md); docs/trust-guarantee.md section 10d). Gap 221 closed. Opt-in `calibrate(users=, user_check=, user_bound=)`: within-user vs pooled label null and a per-user LTT bound. Synthetic cases A, B, D pass; case C fails (verdict `fail` in 8 / 20 runs with signal plus a base-rate gap). emg2qwerty: all 3 arms `partial`; `"each"` leaves 2-8 test commits; `"all"` is refused. Follow-ups: gap 241 = [P5-44](#p5-44-split-the-user-check-fail-verdict-and-add-a-within-user-association-test), gap 242 = [P5-45](#p5-45-a-useful-per-user-bound-with-few-items-per-user).
- **Serves:** research labs.
- **Depends on:** the pooled-guard check (`74a21f8`); B1 (`994212f`); CPU.
- **Source:** pooled-guard check (2026-11-25; plan `8dde818`, runner `c380617`, results `74a21f8`, [results](../../experiments/2026-11-25-pooled-guard-check/results.md)), findings F1 and F2, and B1 (`994212f`). F1: in the P11-12 emg2qwerty guards, labels permuted inside each user (NW) certify more commits than labels permuted over the pool (NP) (MWU p 0.0086 and 0.0028): part of the score is "which user". F2: one of 8 users has a wrong-commit rate of about 0.065 (not proven) while the pool meets alpha 0.05. B1: a pooled precision gate over heterogeneous users needs a per-user base rate in the target, or a null that permutes across users.
- **Done when:** `calibrate` takes user groups and (a) runs the NW-vs-NP label null and warns or refuses when NW certifies more than NP, and (b) offers a per-user target or a per-user / stratified LTT when each user has enough items. Tests cover a synthetic B1-type leak. docs/trust-guarantee.md states the scope. Or a recorded decision says why not.

#### P5-43 Compiled loop for the direction gate
- **Gap:** 235 of the [open-gap list](open-gaps.md) (added 2026-11-25 by P5-41). Follow-up of P5-41.
- **Status:** `todo`. User decision 2026-11-29: numba stays deferred (not dropped).
- **Serves:** research labs.
- **Depends on:** P5-41 (done, `5ed098e`); the user's choice (a new optional dependency); CPU.
- **Source:** P5-41 results ([results](../../experiments/2026-11-24-p5-41-fast-builtin-direction-gate/results.md)): a further large speed-up needs a compiled loop.
- **Done when:** the user decides. If yes: a numba loop (optional extra) gives bit-identical decisions on the P5-38 sets (332 / 332 and 746 / 746) with a measured speed-up. If no: the decision is recorded.
- **Decision (user, 2026-11-27):** "no for now". This is not a final "no", so the item stays open (`todo`).

#### P5-44 Split the user-check fail verdict and add a within-user association test
- **Gap:** 241 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P5-42.
- **Status:** `done`. `3ee68a3`. The normal user check distinguishes user-specific and label-blind effects, checks within-user association before advising refusal, and offers the full-recipe null. Generated cases A-D and refused-permutation controls passed. Section 10d describes the interpretation.
- **Serves:** research labs.
- **Depends on:** P5-42 (done, `be13835`); CPU.
- **Source:** P5-42 results (`be13835`, [results](../../experiments/2026-11-25-p5-42-per-user-null/results.md)): synthetic case C fails (verdict `fail` in 8 / 20 runs with signal plus a base-rate gap). In cases B and D, NW and NP both certify about the real count: the certificate is label-blind, not user-driven, but the verdict `fail` does not separate the two. E-LFL: the score-level null gives `partial`; the full-recipe null of the pooled-guard check refits the learned score on permuted labels and disagrees.
- **Done when:** `user_check` reports "user" (NW > NP) and "label-blind" (NP also reaches the real count) as separate verdicts; a within-user association test runs before `"refuse"` is advised; an opt-in full-recipe null exists; tests cover synthetic cases A-D; docs/trust-guarantee.md section 10d says so. Or a recorded decision says why not.

#### P5-45 A useful per-user bound with few items per user
- **Gap:** 242 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P5-42.
- **Status:** `done` 2026-12-16 ([5c2f534b](../../experiments/2026-11-25-p5-42-per-user-null/coverage-limits.md)). Numerical alternative. On the shared grid, eight per-user certificates allow at most three calibration errors combined versus 16 for each pooled choice. Certified choices retained at most 2, 8 and 8 test commits. Other scores and user-specific thresholds remain untested.
- **Serves:** research labs. Optional.
- **Depends on:** P5-42 (done, `be13835`); CPU.
- **Source:** P5-42 results (`be13835`), E2: `user_bound="each"` removes the per-user exceedance, but leaves 2-8 commits instead of 167-285 (it costs about 97 % of the commits on emg2qwerty). About 57 LTT items per user (459 / 8); `"all"` needs 86 per user and is refused.
- **Done when:** a method (for example per-user offsets on a pooled score, or shrinkage of per-user rates toward the pool) keeps each user at or below alpha in synthetic tests and keeps clearly more commits than `"each"` on emg2qwerty; or numbers say why not.

#### P5-46 Lower temperature search bound for cosine-similarity logits
- **Gap:** 252 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P16-07.
- **Status:** `done`. `2b3e254`. The public fitters accept a lower temperature bound. A generated optimum near 0.021 was recovered at a 0.004 floor. The default fit remained at about 0.05. The public guide documents the search, and existing cards were preserved.
- **Serves:** research labs, BCI companies.
- **Depends on:** A1 (done, `d58ccb1`); CPU.
- **Source:** A1 results (`d58ccb1`, [results](../../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md), post-hoc note 1 and follow-up 2): `TemperatureScaler` searches T in [0.05, 20]. The fitted T is 0.0500 (at the bound) on both subjects. An unconstrained search on the val units gives T = 0.031 and 0.033, with a lower val NLL (3.56 vs 3.76; 3.69 vs 3.85). Post-hoc note 2: the bound did not cause outcome B. This is a library issue, not an A1 rule change.
- **Done when:** `fidetype.trust.calibration` allows a lower bound (or fits a scale on the logits); a test covers a case with the optimum below 0.05; the docs state the change; no existing card number changes without a new card version.

#### P5-47 Unintended-output rate on a non-target-behaviour track
- **Gap:** 265 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-07, P15-15.
- **Status:** `done`. **Done 2026-12-02 (stage 2 `0a1c760`, review fixes `0979c2b`; recorded R-67):** **done with caveats.** 10 shipped baselines on the non-target track: all pass (6 informative passes, 2 vacuous, 2 not informative in the "at real rate" test); 9,000 decisions on 2,700 distinct synthetic segments per set triple; 4 commits in total (T15 only); no existing card changed. Caveats: synthetic segments only; the offer gate was not applied; guards without a grounded offer list offer text on nearly every rest segment. Follow-ups: gap 453 = P5-57, gap 455 = P5-59, gap 456 = P5-60. Earlier: **Update 2026-11-30 (R-52):** stage 1 done (plan `f6ed8c0`; code, tests, docs and synthetic results `155d35c`: demo guard 0 / 300 commits per kind; always-commit fails). Stage 2 (shipped guards on real segments) runs after E2 ends.
- **Priority:** high (user approved 2026-11-28).
- **Serves:** research labs, BCI companies, users.
- **Depends on:** CPU; a track or replay with labelled non-target segments (real or synthetic).
- **Source:** Literature check 2026-11-28: Brosler et al. 2026 (Nat. Neurosci. 29(10):2445-2455, CC BY; ingest in progress). Before cross-modality training, the ECoG speech and gesture decoders fired on the other modality's attempts: false-positive rate 30.6 % (Bravo-6) and 76.0 % (Bravo-1r). Training with opposite-modality data labelled as rest gave 0.0 %, with no stated bound. User approved 2026-11-28 (priority high). Full text (ingest 85af4ee, [source](../sources/brosler-speech-gesture.md)): the "non-target false-activation rate" control is now defined in [error metrics](../concepts/error-metrics.md).
- **Done when:** the hallucination benchmark has a non-target-behaviour track (segments of rest, other movements or the other modality, real or synthetic) with fixed seeds and docs; the shipped guards are scored on it with the unintended-output rate (commits per non-target segment, with a confidence interval); no existing card number changes.

#### P5-48 Bounds under two label sources
- **Gap:** 266 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-04, P15-49.
- **Status:** `done`. **Done 2026-12-02 (stage 2 `218d38b`, review fixes `0979c2b`; recorded R-67):** **done with caveats.** The E2 replay reports the bound under both label sources. All 24 E2 runs have 0 phase C commits (0 / 4,495 each), so both sources give k = 0, the same bound and an empty 2x2 table (counts only; pooled per-arm bounds withdrawn, because the runs repeat the same items). The difference between the sources is not measured. Follow-up: gap 454 = P5-58. Earlier: **Update 2026-11-30 (R-52):** stage 1 done (plan `f6ed8c0`; `fidetype.trust.label_sources` and a synthetic replay `155d35c`). Stage 2 (the E2 replay with both label sources) runs after E2 ends.
- **Priority:** high (user approved 2026-11-28).
- **Serves:** research labs, BCI companies.
- **Depends on:** CPU; a replay with two label sources (for example the E2 simulated user with noisy feedback, or prompted ground truth vs user feedback).
- **Source:** Literature check 2026-11-28: Liu et al. 2026, "Certified Against Which Oracle?" (arXiv 2609.25938, text-to-SQL, not BCI). Changing the correctness oracle raised the held-out risk by 2.73-10.23 points over what the certificate's own labels reported; with blinded expert labels a certificate at nominal 0.10 carried 20.0 and 17.2 points of risk. Our bound is only as good as its accept / reject labels (same message as the silent-error gap and OCP with corrupted feedback). User approved 2026-11-28 (priority high).
- **Done when:** the bound reports can compute the wrong-commit bound under two label sources (for example user feedback and prompted ground truth); at least one replay reports both and their difference; each card states its label source.

#### P5-49 On-device trust core: f32 or fixed-point compute path and a speed test on an embedded target
- **Gap:** 296 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `in_progress`. `4f54056`. The supported fixed-point engine and desktop benchmark landed. The required p50/p99 measurements below budget on an embedded board remain open.
- **Priority:** medium.
- **Serves:** BCI companies, device makers.
- **Depends on:** P5-05 (done for code, `a375ed0`); CPU; an embedded board (Cortex-M4F / M7 class) or a Raspberry-Pi-class board for the timing. Buying a board is a spending decision for the user.
- **Source:** `a375ed0`, [docs/on-device-trust.md](../../docs/on-device-trust.md) "Limits": speed on a real embedded target is not measured. CI only builds the core for `thumbv7em-none-eabihf`. The core computes in `f64`, but a Cortex-M4F has an FPU for `f32` only, so `f64` runs in software there.
- **Done when:** the core has an `f32` or fixed-point compute path; parity vectors give equal decisions and numbers within a stated tolerance; the p50 / p99 decision time is measured on at least one embedded target (Cortex-M4F class or a Raspberry-Pi-class board) and stays below 20 ms; the docs give the numbers.

#### P5-50 On-device trust core: integer arithmetic in the quantised path
- **Gap:** 297 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done`. `4f54056`. The admitted fixed-point sentence-policy hot path uses integer arithmetic. Decisions agreed on 236/236 golden and 10,000/10,000 generated lists given the same quantized inputs. Original-float agreement was 235/236 and 9,988/10,000. The physical-device latency criterion belongs to P5-49.
- **Priority:** low.
- **Serves:** device makers.
- **Depends on:** P5-05 (done for code); P5-49 (shares the compute-path work); CPU.
- **Source:** `a375ed0`: the quantised path quantises only the input (`i32` scores with 8 fraction bits, `u8` confidences). The arithmetic is still `f64`. Agreement 99.73 % on the 368 vectors, 99.86 % on 16,000 random lists.
- **Done when:** the quantised path computes in fixed point (no `f64` in the decision path); its agreement with the float path is measured on the golden vectors and random lists and stated in the docs.

#### P5-51 On-device CTC decoding and parity vectors for logits guards
- **Gap:** 298 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done`. `4f54056`. The Rust frame entry reproduces the supported built-in CTC decoder and accepts calibrated logits. Python and Rust agreed on decisions for seven golden inputs and a separate generated bank. The guide identifies supported decoders.
- **Priority:** medium.
- **Serves:** BCI companies, device makers.
- **Depends on:** P5-05 (done for code); CPU.
- **Source:** `a375ed0`, docs "Limits": the core takes n-best lists only and does not decode frames. A guard calibrated on logits can be exported, but the device decoder must give the same n-best list as the guard's decoder (frame temperature applied first, bundle key `decoder`). No parity vectors cover logits guards.
- **Done when:** an on-device decoder (in the core or a companion module) reproduces the guard's decoder from frames; parity vectors for logits guards give equal decisions; the docs say which decoders are supported.

#### P5-52 Trust core: guard features the core does not support yet
- **Gap:** 299 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done`. `4f54056`. The core exports final word offers for its documented input range. Accepted vectors agree with Python. Numerical-boundary inputs, unsupported features and word offers in the integer engine receive explicit refusals. The guide documents the reasons.
- **Priority:** low.
- **Serves:** device makers.
- **Depends on:** P5-05 (done for code); P5-51 for the features that read frames; CPU.
- **Source:** `a375ed0`: the exporter refuses guards with the commit grounding gate, an external (frozen) prefix score, `offer_words`, or LM / frame offer gates. The core also has no streaming prefix score and no multi-attempt "ask again" (one attempt per utterance).
- **Done when:** each feature is either in the core with parity vectors, or documented as out of scope with a reason; the exporter's refuse list matches the docs.

#### P5-53 Trust-core parity vectors from calibrated guards of real decoders
- **Gap:** 301 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done`. `4f54056`. The golden vectors include a learned guard fitted to held-out calibration data from the real speech decoder. Re-export reproduced the public guard configuration. Python and Rust matched on generated inputs.
- **Priority:** medium.
- **Serves:** BCI companies, research labs.
- **Depends on:** P5-05 (done for code); a shipped guard (for example the T15 or `willett-hw` guards); CPU.
- **Source:** `a375ed0`: the vectors use toy guards over synthetic inputs. The learned-score guards were built by hand, because `calibrate()` with a learned score fails the null control on toy data.
- **Done when:** the vectors include at least one guard that `calibrate()` fitted on a real decoder's held-out data, including one with a learned commit score; Rust parity holds on them.

#### P5-54 Unicode length parity between Python and Rust in the trust core
- **Gap:** 302 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P5-05.
- **Status:** `done`. The Python and Rust gates agree on Unicode code-point counts and decisions for the new edge cases. Existing vectors retained their meaning. `6d37584`.
- **Priority:** low.
- **Serves:** non-English users.
- **Depends on:** P5-05 (done for code); CPU.
- **Source:** `a375ed0`: Python `len()` and Rust code-point counting agree on the test texts only.
- **Done when:** a test covers combining marks, emoji and ZWJ sequences, characters outside the BMP and CJK text; Python and Rust give the same lengths (or a documented rule); the vectors include such texts.

#### P5-55 use_guard false still allows a commit at guard risk 1
- **Gap:** 346 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P5-05.
- **Status:** `done` (2026-12-15). Commit `25e224cc` rejects an explicit `use_guard: false` during portable export and loading in Python and during loading in Rust. Review found that the Python frozen loader also needed this check. The fix preserves compatibility with legacy files that omit the field. All 84 CPU checks, 33 Rust tests and 482 golden decisions passed. Independent re-review passed 66 checks and additional probes.
- **Priority:** medium.
- **Serves:** every SDK user.
- **Depends on:** CPU; a decision whether to refuse or require an explicit opt-in.
- **Source:** Fix report for `3e401f4` (2026-12-01): with `use_guard: false`, a commit at guard risk 1 is still possible, in Rust and in Python alike.
- **Done when:** a guard with `use_guard: false` either is refused by the exporter and the loaders or needs an explicit, documented opt-in; Python and Rust agree; golden vectors cover it.

#### P5-56 Parity vectors for the n_frames path of a learned commit score
- **Gap:** 347 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P5-51.
- **Status:** `done`. `4f54056`. The learned-score vectors exercise n_frames. Python and Rust agreed on varying frame counts and rejected invalid or missing required inputs.
- **Priority:** medium.
- **Serves:** BCI companies, device makers.
- **Depends on:** P5-05 (done for code); P5-51 (logits-guard vectors); CPU.
- **Source:** Fix report for `3e401f4` (2026-12-01): `decide()` now errors when a logits bundle with a learned commit score gets no `n_frames`, but no golden vector covers the `n_frames` path (logits guards in general are P5-51).
- **Done when:** golden vectors include learned-score bundles with `n_frames`; Python and Rust decisions are equal; the error cases are tested.

#### P5-57 Offer activity gate: no offers on non-target activity
- **Gap:** 453 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P5-47.
- **Status:** `done`. Reviewed in `a3d207d`. Retrospective only. The gate retained 76/76 original offers on 80 exposed attempts. Each generated control kind had zero offers in 300 draws. The unused-target study is gap 517. Real non-target recordings are gap 455.
- **Priority:** high.
- **Serves:** users, BCI companies.
- **Depends on:** P5-47 (done); CPU.
- **Source:** P5-47 stage 2 (`0a1c760`, review fixes `0979c2b`): guards without a grounded offer list offer text on nearly every rest segment (descriptive). Offers are shown to the user, so an offer on rest is unintended output, even with 0 commits.
- **Done when:** an opt-in offer gate withholds offers when the input shows no target activity (for example a rest / activity detector or a null-likeness feature); on the non-target track the offer rate per kind (rest, other movement, other modality) has a confidence interval and passes a pre-registered limit; the loss of real offers is reported; no existing card number changes.

#### P5-58 Two-label-source bounds on a replay that commits
- **Gap:** 454 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P5-48.
- **Status:** `done`. `e95513b`. Ten committing feedback replays report both 90% bounds, their differences and the paired 2-by-2 table. Each run covers the same 4,495 phase-C items. The analysis keeps runs separate and uses the observed joint counts.
- **Priority:** high.
- **Serves:** research labs, BCI companies.
- **Depends on:** P15-81 (the commit-guard run, decision D-04) or another replay with commits > 0; CPU.
- **Source:** P5-48 stage 2 (`218d38b`, review fixes `0979c2b`): all 24 E2 runs have 0 phase C commits (0 / 4,495 each). So both label sources give k = 0, the same bound and an empty 2x2 table. The difference between the label sources is not measured yet.
- **Done when:** the two-label-source replay runs on a run with commits > 0; it reports both wrong-commit bounds, their difference and the 2x2 table; when runs repeat the same items, per-run results only (no pooled bound).

#### P5-59 Non-target track amendment: real labelled rest windows
- **Gap:** 455 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P5-47.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** research labs, BCI companies, users.
- **Depends on:** a public dataset with labelled rest or non-task windows (licence check first); CPU.
- **Source:** P5-47 stage 2 (`0a1c760`, `0979c2b`) used synthetic non-target segments only (9,000 decisions on 2,700 distinct segments). No real rest window is tested.
- **Done when:** a dated amendment to the P5-47 plan, committed before any number, adds real labelled rest windows; the shipped guards are scored on them (unintended-output rate with a confidence interval); the synthetic results stay unchanged.

#### P5-60 Score the gated shipped guards on the non-target track
- **Gap:** 456 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P5-47.
- **Status:** `done`. The registered release was scored on 900 paired synthetic segments, retaining 287/300 other-modality offers. 4e875484.
- **Earlier evidence:** `867b9e2`. The non-target plan and scorer register the gated and matched ungated comparisons. Independent review passed for the registered t15-m4-13 release on 900 paired synthetic segments. Both arms passed the commit criterion in each kind (0 rest, 0 other movement, 1 other modality per 300). The gate suppressed all 300 offers each on rest and other movement. It offered on 287/300 other-modality segments (299/300 ungated). Offers are descriptive. Real-activity interruption rates remain unmeasured. [Replay review](../../experiments/2026-12-07-p5-60-gated-nontarget/notes-2026-12-12-replay-review.md)
- **Priority:** high.
- **Serves:** users, BCI companies.
- **Depends on:** P5-47 (done); the shipped offer gates; CPU.
- **Source:** P5-47 review fixes (`0979c2b`): the stage-2 offers are the offers of guards without the offer gate; the offer gate was not applied. The shipped guards use offer gates, so the shipped behaviour on non-target input is not measured.
- **Done when:** the shipped guards run on the non-target track with their shipped offer gates; commits and offers per kind with confidence intervals, next to the ungated numbers; no existing card number changes.

#### P5-61 Drop-in guard names every n-best null_inputs control "shuffled"
- **Gap:** 497 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-49.
- **Status:** `done`. Reviewed in `56364a0`. Each supplied n-best control keeps its own name, count and evidence in the guard report. Legacy unnamed input retains its historical label.
- **Priority:** low.
- **Serves:** research labs (correct control names in the guarantee sheet).
- **Depends on:** CPU. **Only after the GPU job ends** (the E2 runner imports `src/fidetype/trust/dropin.py`).
- **Source:** P4-49 review: `src/fidetype/trust/dropin.py` (about line 2869) labels every n-best `null_inputs` control "shuffled", also when the caller gives another kind (for example the P300 sequence-shuffle or lag control).
- **Done when:** the label states the real control kind (given by the caller, default unchanged); a test; no decision, threshold or `config_id` changes.

#### P5-62 Provider-neutral language-model plug-in for offers
- **Gap:** 498 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P5-02.
- **Status:** `done`. All six offer-finalizer criteria passed independent review. 7e78b939, 4e875484.
- **Earlier evidence:** All six criteria passed independent review on the finalizer snapshot. The guard binds each offer to its issuing configuration and checks the proposed display order after ranking. Revocation preserves redaction and the original action. All 20 focused generated CPU checks passed. Provider efficacy in deployment remains unmeasured. The provider interface and adapters are committed in `81e9aa6`. [Finalizer review](../../experiments/2026-12-07-offer-provider/results/notes-2026-12-12-guard-finalizer-review.md).
- **Priority:** medium.
- **Serves:** users and app developers (better offers with any model provider, including local models).
- **Depends on:** D-21 (decided 2026-12-03 by the owner); a written design review first; CPU.
- **Source:** Owner decision D-21 (2026-12-03): Fidetype must not be limited to one model provider. Item text: "Provider-neutral language-model plug-in. Any provider (OpenAI, Claude, local models) through one interface. Off by default and opt-in, with clear privacy text. It may only re-rank or suggest OFFERS. It never commits by itself. It sits behind the trust guard and must pass the same null controls. A design review comes first."
- **Done when:** (1) a design review is written and reviewed before code; (2) one interface takes any provider (hosted APIs and local models), with at least one hosted and one local adapter; (3) off by default, opt-in, with clear privacy text (what text leaves the device); (4) the plug-in may only re-rank or suggest offers and never commits; the trust guard decides after it; (5) it passes the same null controls as other offer sources; (6) tests with a mock provider.

#### P5-63 Independent handwriting offer retention on 300 unused attempts
- **Gap:** 517 of the [open-gap list](open-gaps.md).
- **Status:** `externally_blocked`.
- **Done when:** Needs a compatible, permitted bank of 300 previously unused intended attempts with aligned frozen scores and role metadata. Once available, run the preregistered independent-target comparison and report retention. The 80 exposed attempts in a3d207d do not qualify. [Registered study](../../experiments/2026-12-06-p5-57-offer-activity/plan.md).

## P6. Public benchmark + leaderboard
**Goal:** one public place to compare neural text entry across modalities and datasets, with honest metrics.

### Deliverables
- **Metrics:** eWPM against a no-BCI baseline (always), CER, WER, ECE, coverage, wrong-commit rate, hallucination on null input, latency ([error metrics](../concepts/error-metrics.md)).
- **Tracks:** intracortical speech (B2T '25), intracortical handwriting (Willett), wrist sEMG (KT-sEMG, Toronto; emg2qwerty as research-only), MEG typing (SpanishBCBL, research-only).
- **Submission format = NeuralTextStream** (Arrow or JSON Lines). The harness scores any submission without the decoder code.
- **Licence-clean splits:** fixed split files; NC datasets are download-only; no data or weights in the repo.
- A static leaderboard page (GitHub Pages) generated from a results folder.
- Shuffled-input and null-input controls are required for every entry.

### Exit criteria
- The leaderboard is public with our baselines on at least 3 tracks.
- A submission reruns from one command.
- First outside submission: **externally blocked**.

**Effort:** 15–25 agent-days. **Depends on:** M5 harness, P4 replay adapters.

**Status (2026-11-11):** v0.1 is done as M5-01..03: [open benchmark](../concepts/open-benchmark.md) (3 tracks, NTS submissions, fixed splits, static leaderboard with our baselines).

**Status (2026-11-16): P6-01 done** (commit `1d4ff8c`): benchmark tracks v0.2 with licence-clean fixed splits for 7 datasets (B2T '25, B2T '24, Willett handwriting, Toronto sEMG, KT-sEMG; SpanishBCBL and emg2qwerty research only), hash-only split files and a `verify` command ([docs/benchmark-tracks.md](../../docs/benchmark-tracks.md), [results](../../experiments/2026-11-16-p6-01-tracks/results.md)). P6-01 also gives exact Toronto safe WPM and null-commit audits for B2T and MEG. Scorer and baselines of the new tracks: P6-02.

**Value-first link (2026-11-15):** [P14-05](#p14-05-headline-metric-safe-words-per-minute) adds a "safe WPM at α" column to this leaderboard. It is not a second leaderboard.

**Later extension:** [P13](#p13-public-benchmark-hub-added-2026-11-11) grows this leaderboard into a hub. P6 scope and dates do not change.

**Status (2026-11-17): P6-02 done** (commit `5133e04`): submission format v0.2 + one-command scorer with required controls ([docs](../../docs/benchmark-submission.md)); baselines on b2t24-t12, willett-hw, kt-semg, emg2qwerty. **P6-08 done** (2026-11-17): v0.2 entries for b2t25-t15, toronto-semg and spanishbcbl-meg, so all seven v0.2 tracks have entries. Follow-up gaps 25-31 below and in P14. **T15 split audit (2026-11-17):** no committed result scores an M4-x decoder on its own training trials; follow-up gaps 32 (P6-09), 33 (P6-10), 34 (P15-20), 35 (P14-15) ([audit](t15-split-audit.md)).

#### P6-03 Static leaderboard with baselines
- **Status:** `done` (2026-12-15). The static leaderboard lists 57 entries across seven current tracks with baselines and three legacy tracks. Commit `6bc87c64` fixed six broken download links without changing any numbers. Six tests and a local build of 447 files passed. Review covered 18 links and all 10 track pages.
- **Done when:** The static leaderboard shows project baselines on at least three tracks.

### Open-gap items (added 2026-11-17)
Follow-ups of P6-02 and P6-01. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P6-05 KT-sEMG calibration large enough for a certified guard
- **Gap:** 25 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P6-01, P6-02.
- **Status:** `todo` 2026-12-16 ([4be36454](../../docs/benchmark-tracks.md#kt-semg-calibration-limits-v02)). The guard had 34 LTT bursts against 45 required and 0/172 test commits. The baseline had 0/172 exact first choices. Alternative arithmetic is documented. No new qualifying guard or split ran.
- **Depends on:** P6-01 (done), P6-02 (done); P11-01 (a stronger decoder makes commits possible).
- **Source:** Commit `5133e04` (P6-02: KT-sEMG cal split has 89 bursts; the LTT half gets 34 items, 45 are needed at alpha 0.05, so no LTT guard can commit).
- **Gap detail:** The KT-sEMG cal split (89 bursts, 3 runs) gives the LTT step only 34 items. At alpha 0.05 LTT needs at least 45 items even with zero losses, so every LTT guard on this track is vacuous by construction.
- **Done when:** One of these is done and written in the track docs and the results: (a) the kt-semg baselines use CRC (no item minimum) or an LTT variant that tests on all non-fit items, with the arithmetic shown; or (b) a new track version moves more runs into `cal` (a new split rule, a new split digest, a version note, and v0.2 cards kept readable); or (c) the docs state with numbers why no certified guard is possible on this track. The kt-semg guard card then states which one applies.

#### P6-06 Input-level controls for the T12 and Willett entries
- **Gap:** 28 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P6-02.
- **Status:** `todo`.
- **Depends on:** P6-02 (done); for T12: the T12 v2 checkpoint + CPU decode; for Willett: a decoder of our own (P14-12 / P15-08). 2026-11-19: P14-33 (done) packages `willett-hw` (runs on the neural cube, so time-shuffled and zero inputs are possible); same split caveat as P14-12.
- **Source:** Commit `5133e04` (P6-02: T12 and Willett controls are decoder-output stand-ins: permuted frames / uniform log-probs, not neural input re-run through the decoder).
- **Gap detail:** The shuffled and zeros controls of the b2t24-t12 and willett-hw entries change the decoder output (frames permuted, uniform rows). They do not pass shuffled or zero neural input through the network. The manifests say so, but an input-level control is the stronger test.
- **Done when:** The b2t24-t12 entry has controls made by running the T12 v2 network on time-shuffled and on all-zero neural features of each test trial (CPU decode, no GPU), and the card shows both control results. The willett-hw entry gets input-level controls when it uses a decoder that we can rerun (P14-12 / P15-08); until then the manifest keeps the stand-in note.

#### P6-07 Rule: can partial-coverage entries rank against full ones?
- **Gap:** 30 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P6-02, P6-03.
- **Status:** `in_progress` (2026-12-16). [84954519](../../wiki/proposals/future-benchmark-comparisons.md) D-45 selected separate full coverage and matched-unit partial rankings. The opt-in offline preview requires identical scored units. Adoption awaits an issue or PR and seven-day consensus. Existing rankings stay unchanged.
- **Earlier status:** (2026-12-15). The offline aggregate coverage comparator in
- **Depends on:** P6-02 (done); P9 governance (who decides benchmark rules).
- **Source:** Commit `5133e04` (P6-02: the scorer accepts a declared subset and the board marks it `[partial: n/N units]`, but no rule says how such entries rank).
- **Gap detail:** The v0.2 scorer accepts a declared subset (`coverage.subset`) and the board marks the entry `[partial: n/N units]`. No rule says whether a partial entry can rank next to full ones. A subset can be easier than the full test set.
- **Done when:** The benchmark rules (docs/benchmark-submission.md and the board) state one rule, for example: partial entries are listed in a separate block and never ranked; or they rank only with a paired comparison on the same units. The leaderboard code applies it, a test checks it, and the rule is recorded as a benchmark decision (P9 process when it exists).

#### P6-08 v0.2-format entries for b2t25-t15, toronto-semg and spanishbcbl-meg
- **Gap:** 31 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P6-02.
- **Status:** `done`. Commit `b9fa645` (2026-11-17): 21 v0.2 entries rerun from the v0.1 decoders and policies (B2T ours + published x always-commit / plug-in / CRC / LTT; Toronto 3 regimes x always-commit / plug-in / CRC; MEG x 4, research only) plus a partial M4-12 + guard entry (103/816 units: only the decoder's held-out val_eval trials), all scored by `python -m fidetype.benchmark score`. CER, WER, wrong-commit, commit rate and safe WPM equal v0.1 on all 21; eWPM is 0.04-1.86 lower (one decision per unit, measured B2T speech time) ([results](../../experiments/2026-11-17-p6-02b-v02-entries/results.md)).
- **Depends on:** P6-02 (done).
- **Source:** Commit `5133e04` (P6-02 wrote v0.2 entries only for the four new tracks).
- **Gap detail:** The three tracks that have v0.1 entries (b2t25-t15, toronto-semg, spanishbcbl-meg) had no v0.2-format submission or score card, so the v0.2 board showed 'No entries yet' for them.
- **Done when:** Each of the three tracks has v0.2 submissions (units + both controls) built from the v0.1 decoders and policies, scored by `python -m fidetype.benchmark score`, with numbers that match v0.1 where the definitions agree and a written reason where they differ.

#### P6-09 Full-coverage M4-x entry on b2t25-t15 without train / test overlap
- **Gap:** 32 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the T15 split audit). Follow-up of P6-08.
- **Status:** `todo`.
- **Depends on:** P6-08 (done); the GPU queue (one retrain of the M4-13 recipe); P6-10 (done; the overlap check) helps; gap 174 = [P6-11](#p6-11-text-overlap-rule-for-tracks-whose-sentences-repeat-by-design) (text-overlap rule: a retrain would still overlap by text on about 428 units).
- **Source:** T15 split audit, 2026-11-17 ([page](t15-split-audit.md)). Commit `b9fa645` first saw it.
- **Gap detail:** The B2T '25 HDF5 `train` partition holds 366 (strict match; up to 368) of the 816 `b2t25-t15` test trials. Our M4-x decoders train on it. So no M4-x decoder can have a full-coverage entry: the P6-08 entry covers only the 103 test trials in `val_eval`.
- **Done when:** (a) An M4-x decoder is retrained on HDF5 `train` minus every trial that matches a `b2t25-t15` test trial (strict or possible match of the audit), and its full 816-unit entry is scored with `python -m fidetype.benchmark score`, with the removed-trial count in the manifest. Or (b) a new track variant built on the HDF5 `val_eval` partition is defined (split file, digest, version note), and the M4-x entries move there. The [audit](t15-split-audit.md) script then shows 0 decoder-train trials among the scored units.

#### P6-10 Train / test overlap check for benchmark entries
- **Gap:** 33 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the T15 split audit). Follow-up of P6-02, P6-08.
- **Status:** `done` (2026-11-21; commit `ddb0be3`, [results](../../experiments/2026-11-21-p6-10-overlap-check/results.md)). Gap 33 closed. `training_data` declaration in the v0.2 manifest. The scorer checks overlap by id, by the committed hash-only HDF5 map (possible id) and by text hash. The card gets `overlap_check` = pass / overlap / not checked, with a warning and an optional `--fail-on-overlap`. The board marks overlapping and unchecked entries. The map reproduces the T15 audit (366 / 102 / 98 / 109 strict; 810 HDF5 trials to leave out). New CLI commands `overlap-hashes` and `overlap-list`. Docs (docs/benchmark-submission.md, docs/benchmark-tracks.md, benchmark/README.md) and 9 tests. Retro check on 36 committed cards (none changed): no id overlap anywhere; M4-12 / M4-13 overlap by text on 16 / 103 units; 8 b2t25-t15 ours / published entries are not checked; 24 pass by id only. Deviation: a missing declaration reads "not checked" and is not refused, so older submissions stay scorable.
- **Follow-ups:** gap 174 = [P6-11](#p6-11-text-overlap-rule-for-tracks-whose-sentences-repeat-by-design) (text-overlap rule for tracks whose sentences repeat by design); gap 175 = [P6-12](#p6-12-training-data-of-the-published-card-et-al-2024-decoder-for-the-overlap-check) (training data of the published Card et al. 2024 decoder).
- **Depends on:** P6-02 (done); P6-01 (done).
- **Source:** T15 split audit, 2026-11-17 ([page](t15-split-audit.md)).
- **Gap detail:** The pkl track units and the HDF5 neural trials are the same trials in two forms. Anyone who trains on the public HDF5 `train` partition (the normal B2T '25 recipe) trains on about 45 % of the `b2t25-t15` test set. No tool checks this. The P6-08 agent found the overlap by chance.
- **Done when:** (1) The v0.2 submission manifest has a required `training_data` field (dataset + partitions, or "none"). (2) The repo has a hash-only map from B2T '25 HDF5 trials (session, block, trial) to `b2t25-t15` units, built by the audit match (no text). (3) `python -m fidetype.benchmark score` warns, and the board marks the entry, when the declared training data overlap the scored units. (4) docs/benchmark-tracks.md says which HDF5 trials an outside team must leave out. (5) A test checks the warning.

#### P6-11 Text-overlap rule for tracks whose sentences repeat by design
- **Gap:** 174 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P6-10). Follow-up of P6-10.
- **Status:** `externally_blocked` (2026-12-16). [84954519](../../wiki/proposals/future-benchmark-comparisons.md) D-46 selected restrictions for same-trial reuse and warnings for verified different-trial repeats on the proposed copy track. The offline preview reserves unseen-text claims for a separate track. Adoption awaits an issue or PR and seven-day consensus. M4 labels stay unchanged.
- **Earlier status:** (2026-12-15). Awaiting the owner decision on D-46. The proposal warns about identical text on distinct trials where repetition is intentional and separates unseen-text evaluation. Existing eligibility is unchanged.
- **Depends on:** P6-10 (done); P9 governance (who decides benchmark rules).
- **Source:** P6-10 (commit `ddb0be3`, [results](../../experiments/2026-11-21-p6-10-overlap-check/results.md)): on b2t25-t15, 428 of 816 test sentences occur in HDF5 train. M4-12 / M4-13 overlap by text on 16 / 103 units, and a P6-09 retrain would still overlap on about 428 units.
- **Done when:** the benchmark rule says whether same-sentence / other-trial overlap disqualifies, only warns, or needs a track variant; the scorer applies that rule per track; and the M4 entries are re-marked to match. P6-09 depends on this item.

#### P6-12 Training data of the published Card et al. 2024 decoder for the overlap check
- **Gap:** 175 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P6-10). Follow-up of P6-10.
- **Status:** `done`. fe026e0d documents why training overlap cannot be mapped for eight published-decoder comparison entries. The public block catalogue and per-trial predictions omit the training/validation trial membership and decoder state for each online fit. The manifest producer records the upstream provenance limitation. The documentation alternative satisfies gap 175. Training disjointness remains unverified.
- **Depends on:** P6-10 (done); the block lists of Card et al. 2024.
- **Source:** P6-10 (commit `ddb0be3`, [results](../../experiments/2026-11-21-p6-10-overlap-check/results.md)): the 8 b2t25-t15 ours / published entries read `overlap_check` "not checked", because the training data of the published Card et al. 2024 online decoder are not mapped. The mapping needs the paper's block lists.
- **Done when:** the training data of the published decoder are mapped to b2t25-t15 units (hash-only) or declared in the 8 manifests, and these entries get `overlap_check` pass or overlap; or the docs say with reasons why no mapping is possible.

#### P6-13 Commit events per unit in the benchmark submission format
- **Gap:** 226 of the [open-gap list](open-gaps.md) (added 2026-11-25 by P14-63). Follow-up of P14-63.
- **Status:** `done`. Reviewed in `92c9236`. Streaming submissions can report multiple commit events per unit. The change preserved all 36 regenerated v0.2 cards against baseline and the 21 v0.1 safe-WPM backfills.
- **Serves:** research labs.
- **Depends on:** P14-63 (done, `fa6fee2`); CPU.
- **Source:** P14-63 recommendation (`190662e`) and decision (`fa6fee2`): the submission format holds one action per unit (`commit`, `offer` or `abstain`, with one text), so it cannot express several commits per trial. Rule (7) (needs `n_commits`) applies to the library and the CLI only.
- **Done when:** the submission format and the scorecard accept commit events per unit (with `n_commits`), the leaderboard scores them under rule (7), docs/benchmark-submission.md says so, tests cover it, and all existing cards rescore byte-identical.

#### P6-14 Word count field in the Toronto per-trial files
- **Gap:** 227 of the [open-gap list](open-gaps.md) (added 2026-11-25 by P13-14). Follow-up of P6-01, P13-14.
- **Status:** `done` (2026-11-25, commit `0c812c8`). Gap 227 closed. The writer stores the word count in `n_words` again; test `tests/test_toronto_trial_rows.py`; no card number changed.
- **Serves:** research labs.
- **Depends on:** CPU. Minor.
- **Source:** P13-14 results (`1b4307b`, [results](../../experiments/2026-11-24-p13-14-tracks01-v02/results.md)): in the P6-01 Toronto per-trial files the field `n_words` holds the correct flag (0 or 1), not the word count (a variable mix-up in the file writer). No stored number is affected: the v0.1 block was computed before the file was written, and the P13-14 tool takes the counts from the truth file.
- **Done when:** the writer is fixed and the local files are rebuilt (or the field is renamed with a note), a test checks the field, and no card number changes.

#### P6-15 Structure-preserving timing-only null in every event-locked baseline
- **December 12 batch.** The original MEG index builder passed 15 generated checks, including rejection of a redirected index before reading it. The pinned roster identifies 20 blocks across 11 participants. Historical signal-byte identity, two original-cohort grouped-CV fits, KT clipped-window controls and Toronto fits remain open. The original MEG index guide passed wording review for historical roster membership and order. Signal-byte identity remains unverified.
- **Gap:** 264 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-15, P6-02.
- **Status:** `in_progress`. `bead881`. The timing-only control producers and card integration landed. Independent review passed for two real-minus-timing-only decoder observations. On emg2qwerty the gain was 42.62 percentage points (95% interval 40.17 to 45.27, 479,484 keys, 104 participants). This covers the always-commit card, whose policy controls still fail. On bigP3BCI the standalone gain was 80.34 points (66.45 to 92.74, 468 characters, 13 participants). The reviewer verified the EEG interval against the aggregate. Participant counts for independent resampling were unavailable. Both intervals condition on one noise realization. KT-sEMG, Toronto, synchronous SpanishBCBL, the shared MLP comparison and remaining policy-card bindings are still open. [Observation review](../../experiments/2026-12-07-p6-15-timing-only/review-2026-12-12-observations.md)
- **Priority:** high (user approved 2026-11-28).
- **Serves:** research labs.
- **Depends on:** CPU; the shipped non-invasive baselines (MEG, EEG, EMG tracks).
- **Source:** Literature check 2026-11-28: Jayalath & Parker Jones 2026, "Removing Timing Shortcuts Improves Non-Invasive Brain-to-Text" (arXiv 2609.40359, CC BY 4.0; ingest in progress). The d'Ascoli et al. 2025 word-decoding setup reaches 22.0 % balanced accuracy on synthetic signals with no brain information, against 22.3 % on real recordings: overlapping word windows leak word durations. User approved 2026-11-28 (priority high). Full text (ingest 85af4ee, [source](../sources/jayalath-timing-shortcuts.md)): noise + LM 97.1 %, shuffled + LM 88.3 %; App. A.7: Brain2Qwerty passes the same control (6.8 % synthetic vs 34.9 % real, test).
- **Done when:** every event-locked non-invasive baseline that Fidetype ships or scores on the leaderboard (synchronous MEG keystroke decoding, oracle-timed EMG) reports a structure-preserving timing-only null (synthetic input that keeps the event timing and window structure, with no neural content) on its card; a baseline whose real score is not clearly above that null is flagged; the docs ([error metrics](../concepts/error-metrics.md)) state the control.

#### P6-16 Communicated-information metric next to WER on committed text
- **Gap:** 268 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P6-02, P14-05.
- **Status:** `done`. `bead881`. The scorer reports optional committed-word information in bits per scored reference word alongside existing metrics. The guide defines the denominator and sparse-sample limits. Default legacy card bytes were preserved.
- **Priority:** low (user approved 2026-11-28).
- **Serves:** research labs.
- **Depends on:** the benchmark scorer; CPU.
- **Source:** Literature check 2026-11-28: Jayalath, Ballyk & Parker Jones 2026, "A Common Measure of Communication for Speech Brain-Computer Interfaces" (arXiv 2609.02887, CC BY 4.0). Open-vocabulary mutual information (OVMI) measures the information a decoder conveys relative to a reference distribution of words. Accuracy and WER over supported words only can overstate communication. The trust layer trades coverage for safety, so WER on committed text alone can mislead. User approved 2026-11-28 (priority low).
- **Done when:** the benchmark scorer can report an OVMI-style information-committed value next to WER on committed text, the wrong-commit rate and the abstain rate, as a new optional field; the docs define it; no existing card number changes.

#### P6-17 Public benchmark page: latency, guard overhead and wrong-commit rate with and without the trust guard
- **Gap:** 451 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-66). Follow-up of P6-03, P3-08, P15-81.
- **Status:** `in_progress` (2026-12-15, dfc482dc). The paired raw-window replay CLI passed review for both generated and pinned offline routes. Eight focused tests and independent percentile and resampling checks passed. Decision time excludes acquisition and OS typing. No real measurements were collected. Earlier record. 58af516 adds paired false-activation replay. Across four generated sessions (24 windows, 48 seconds), top-1 committed 14 times and the guard zero. The earlier 120-trial speech replay measured policy and delivery overhead. Real annotated null exposure and end-to-end latency with matched intervals on public data remain open.
- **Priority:** medium.
- **Serves:** outside readers, research labs, BCI companies (credibility of the trust layer).
- **Depends on:** P15-81 (the commit-guard run, decision D-04): E2 made 0 commits, so a wrong-commit rate with the guard needs a guard that commits; P6-03 (leaderboard site); CPU for the latency part.
- **Source:** Outside adoption advice (shared by the user 2026-12-02): adopters ask what the guard costs and what it prevents. One page with measured numbers on real public data answers both.
- **Done when:** a public page (no internal codes) shows, on real public data (for example B2T '25 replay and Willett handwriting): end-to-end latency (p50, p95), guard overhead in ms, false-activation rate (commits on null input) and wrong-commit rate, each with and without the trust guard, with confidence intervals; the numbers come from committed results; each number has a command to reproduce it and the data licence.

#### P6-18 Score cards do not count offers and withholds separately
- **Gap:** 488 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P6-17.
- **Status:** `done` (R-73). Optional decision counts and display landed in `62bc78b` and `836b697`. CI passed on the review fix.
- **Priority:** medium.
- **Serves:** outside readers, research labs (what the guard did, not only what it committed).
- **Depends on:** P6-17 (page done); the scorer; CPU.
- **Source:** P6-17 page review (`36053b7`, `6acd706`): the page explains commit, offer and withhold, but the v0.2 score cards give no separate offer and withhold counts, so the board cannot show them.
- **Done when:** the score card has optional offer and withhold counts (new optional fields), the scorer fills them, the benchmark page shows them; no existing card number changes.

## P7. Conformance + certification
**Goal:** anyone can prove that an implementation speaks NTS correctly.

**Status (2026-11-17):** P7-01 `done`: conformance kit `spec/conformance/kit/` (31 example files over every RC4 wire form: JSON Lines streams and decision logs, NPZ, LSL and WebSocket captures; verdict + rule ids per file) and the `nts-conform` CLI (per-rule report with location, JSON report, exit codes; kit mode checks an external validator's verdicts). Python = TypeScript = Rust on all 31 files; schema parity 0 mismatches. [Docs](../../docs/conformance.md), [concept](../concepts/conformance-suite.md#conformance-kit-and-nts-conform-p7-01). New gap 20 = P1-16 (MET-11 traceability).

**Status (2026-11-17, later):** P7-02 `done` (commit `ce7e085`): RC4 amendment 3 defines the implementation levels **NTS Core**, **NTS Full** and **NTS Trust-ready** (spec 9.6; CNF-2 … CNF-7) and the self-certification list (9.7, CNF-8). `nts-conform check` reports the producer level, `nts-conform kit` the consumer level (`--claim`, `--binding`, `--require-level`, `{level}` in `--cmd`). Kit 0.2.0 (36 files: K32 MET-11 warning, K33–K36 stream levels). Finer rule mapping for broad checks. [`spec/conformance/certified.json`](../../spec/conformance/certified.json): Python, TypeScript and Rust SDKs = consumers at NTS Trust-ready; text n-best adapter = producer at NTS Trust-ready; 7 frame adapters = producers at NTS Core (stream level provenance or trust-ready). Pull-request process in [docs/conformance.md](../../docs/conformance.md#self-certification). P1-16 (gap 20) closed with it. New gaps 23 = P7-05 (collector against the kit) and 24 = P7-06 (binding producers in the list).

### Deliverables
- **Conformance kit:** valid and invalid example files in each wire form (start from cases C1–C20 of [spec 7.1](../../spec/neuraltextstream-v0.1.md#71-conformance-cases)); a test runner CLI (`nts-conform`) for producers, consumers and collector components.
- **Levels:** "NTS Core" (frames), "NTS Full" (all event kinds), "Trust-ready" (score semantics + provenance + timing).
- **"Fidetype-compatible" mark:** self-certification first (a public list with a link to the passing CI run). Trademark use rules.
- Trademark registration of "Fidetype": **user-owned, externally blocked**.

### Exit criteria
- Every SDK and the collector pass the kit in CI.
- The first self-certified implementation outside our repo: **externally blocked**.

**Effort:** 15–25 agent-days. **Depends on:** P1, P2.

#### P7-05 The collector passes the kit in CI
- **Gap:** 23 of the [open-gap list](open-gaps.md). Follow-up of P7-01, P7-02.
- **Status:** `done` (2026-11-17, commit `2298e3e`, with P3-04). `fidetype-collector consume [--profile P] [--level L] FILE` reads the file through the collector's own input path (the `file` receiver, now also NPZ, then the `validate` processor at stream level L); exit 0 = accept. `nts-conform kit --claim text --require-level trust-ready --cmd "fidetype-collector consume -q --profile {profile} --level {level} {path}"`: consumer level **NTS Trust-ready** (text); 28 of 36 entries match; the 8 others (intent, control, LSL and WebSocket captures) are "not supported" (new gap 41 = P7-07). CI job `collector` runs it; `certified.json` lists `fidetype-collector` with its kit report. [Docs](../../docs/collector.md#the-collector-as-a-consumer-the-conformance-kit).
- **Depends on:** P3 collector (draft FEP-0006), P7-02 (`nts-conform kit --cmd`, levels).
- **Source:** P7-02 (2026-11-17): the P7 exit criterion says "every SDK and the collector pass the kit in CI". The three SDKs do (NTS Trust-ready, CI job `rust-parity`); the collector (`fidetype-collector`) is not run against the kit and has no entry in `spec/conformance/certified.json`.
- **Done when:** the collector has a consumer entry point that follows the kit contract (exit 0 = accept; a `{level}` option for stream levels), CI runs `nts-conform kit --cmd "... {path}" --require-level <level>` on it, and `certified.json` lists the collector with its kit report as evidence.

#### P7-06 Binding producers in the self-certification list
- **Gap:** 24 of the [open-gap list](open-gaps.md). Follow-up of P7-02.
- **Status:** `done` (2026-11-17, commit `f6a2024`). `nts-conform capture` records an `lsl-scenario/1` capture (`--lsl QUERY`: frames + events streams, or a decisions stream) or a `ws-scenario/1` capture (`--ws ws://HOST:PORT/nts`: a recording server; `--ws ws://HOST:PORT/decisions`: a subscriber); `--received` writes what the reference consumer reads (the input stream that a producer level needs, spec 9.6). `python -m fidetype.conformance.binding_producers` runs our LSL outlets (`replay_to_lsl`, `DecisionOutlet` of `LSLTrustRunner`) and our WebSocket producer (`replay_to_ws`) and `/decisions` channel (`WSServer` + `WSTrustRunner`) on synthetic input in one process on loopback (about 6 s). `certified.json`: `binding-lsl` and `binding-ws`, both NTS Trust-ready (text) with `nts-lsl/0.1` / `nts-ws/0.1`. CI job `live` regenerates the captures and checks them (`--require-level trust-ready` + binding). Docs: [conformance](../../docs/conformance.md#record-a-capture-from-a-live-producer-lsl-websocket). `fidetype live` has no outlet: new gap 36 = P14-16.
- **Depends on:** P7-02; the LSL outlet (`fidetype.adapters.lsl`), the WebSocket sender (`fidetype.adapters.ws`) and `fidetype live` (P14-04).
- **Source:** P7-02 (2026-11-17): the producer entries of `certified.json` are file producers. Our code that emits NTS over LSL or WebSocket has no producer evidence, because `nts-conform check` judges recorded captures (scenario JSON) and no tool records a capture from a live outlet yet.
- **Done when:** a tool records an LSL capture (`fidetype.conformance.lsl-scenario/1`) and a WebSocket capture (`ws-scenario/1`) from our own outlets (synthetic input, loopback, CI-safe), `nts-conform check` gives them a producer level with the binding, and `certified.json` lists the binding producers with that evidence.

#### P7-07 Collector consumer: intent and control profiles, LSL and WebSocket captures
- **Gap:** 41 of the [open-gap list](open-gaps.md). Follow-up of P7-05.
- **Status:** `done` (2026-11-17, commit `2984990`). `fidetype-collector consume` reads all suite profiles: `validate` runs the FEP-0003 / FEP-0005 rule functions of `fidetype.conformance.profiles` on headers, profile events and intent / control decisions (bounded windows of 512); LSL `inlet` captures replay into the `lsl` receiver (`capture.lsl_source`), WebSocket `ingest` captures into the `websocket` receiver's ingest core (`capture.play_ws_steps`, server not started), decision captures through `capture.received`; each capture also goes through the reference consumer of its binding profile. Kit: **36 / 36**, consumer level NTS Trust-ready for text, intent and control with `nts-lsl/0.1` and `nts-ws/0.1`; `certified.json` entry updated; CI job `collector` checks all entries and both bindings. [Docs](../../docs/collector.md#the-collector-as-a-consumer-the-conformance-kit).
- **Depends on:** P7-05 (done); the collector `validate` processor; the LSL and WebSocket receivers.
- **Source:** P7-05 (2026-11-17): the collector consumer reaches NTS Trust-ready for the profile `text` only. The `validate` processor has no intent (FEP-0003) or control (FEP-0005) checks, and the collector cannot read recorded LSL or WebSocket captures, so K19, K21, K23, K25, K26, K28, K29 and K31 give "not supported".
- **Done when:** the collector consumer gives the expected verdict on all 36 kit entries (intent and control checks in `validate`; a capture replay into the LSL and WebSocket receivers), and `certified.json` lists it with the profiles `text`, `intent`, `control` and both bindings.

## P8. Docs, website, demo

**P8-01 and P8-05 combined build (2026-12-15).** Commit `8c090e7a` added a combined Pages build that defaults to off. Only the owner setting `FIDETYPE_PAGES_SDK_REFERENCE` to `true` enables it. The variable remains unset. Local checks passed (23 tests and 15 subtests). Review confirmed that all 447 ordinary paths were preserved and all five omission cases were rejected. Hosted CI is pending. D-44 remains open.

**P8-01 and P8-05 (2026-12-15).** Both remain `in_progress`. The hosted check covered 405 HTML pages, 1,746 unique targets, 1,398 valid search entries, 279 rule redirects and playback pause and reset. Five generated references were absent. Locally, `18c52a0e` added navigation and search for 46 sections of the archived v0.1 specification. The build preserved 447 routes and 279 shortcuts. Seven Node tests, six Python tests and independent review passed. D-44 covers combined reference delivery. Automatic Pages delivery from main is unchanged.

**P8-01 (2026-12-08).** 6be996e3 commits the reviewed offline reference routes and all 12 FEP status descriptions. The hosted route check is recorded below.

**P8-05 (2026-12-08).** 6be996e3 commits the reviewed transcript playback and reset. Only three recorded commits add text. Broader site design remains open.

**P8-01 and P8-05 reference review (2026-12-12).** T11 passed independent review after four fixes. The author built 277 TypeDoc pages with 14 documentation warnings and 351 rustdoc pages. Local links passed. The reviewer verified Node type resolution, offline rustdoc output, output-directory protection and link targets. The interim T10 Python reference renderer uses inspect and passed local recheck. The site checker rejected missing files and fragments. The interim T10 preview now renders all three previously missing method docstrings from adaptive.py. Both T10 renderers passed independent local preview review. Sphinx autodoc with Napoleon and the inspect fallback each exposed 349 public symbol anchors. All 294 local references in Sphinx and all 494 in inspect resolved. Deployment remains pending. The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358. T13 covered real CLI help for the root command and 77 command paths. Independent review passed after fixes to default-value privacy and the track-first verify syntax. All five focused rechecks passed.

**Build-only preview (2026-12-12).** The build-only SDK preview workflow passed its local verifier recheck. The verifier accepted the genuine three-SDK report covering all 358 vectors in six manifests and rejected a truncated report with recomputed totals. All 11 offline tests passed. Hosted CI execution and deployment of the preview remain pending.

**Local site checks (Dec 12).** Nine additional SDK guide routes passed local review with all 292 local references resolving. The combined preview verified Python, TypeScript and Rust API routes, CLI help and the saved 358-vector matrix across six profiles. It reused existing rustdoc output. Standalone recovery checks passed for the latest redirect to released v0.1 and all 279 RC4 rule shortcuts. Hosted publication of these additions remains pending.

**Search and recovery (Dec 12).** Local search passed direct file navigation and the /fidetype/ project-subpath preview. Three focused tests passed. In a mobile-width browser, keyboard search found and opened the demo using a term late in its body. Local recovery checks passed for the released-spec redirect and all 279 rule shortcuts. Hosted search and recovery remain unverified.

**P8-01 and P8-05 local archive (Dec 12).** The local combined preview archive passed verification. All 1,397 search labels and 279 rule shortcuts passed. All 1,253 archived files matched the saved combined preview except search.html, which matched the fresh ordinary build. The candidate reused cached rustdoc and the recorded 358-vector matrix. Hosted CI, deployment and route verification remain open. Five archive cases and four Node search checks passed.

**P8-01 combined candidate (Dec 12).** The combined local candidate passed all five SDK preview routes and T20 search and recovery checks, including all 279 rule redirects. It reused rustdoc output. The earlier checker reported 1,918 rustdoc diagnostics. Independent review of the revised checker resolved them on the saved local candidate: all 1,235 files passed with zero broken local links and zero external resource loads. The checker listed 701 external targets without fetching them. Hosted link verification remains open. Hosted publication remains pending.

**P8-01 T14 and T15 (Dec 12).** T14 Rust quickstart review passed. The public writer example produced a two-frame stream and reached Trust-ready validation in 11.36 seconds on Windows GNU with an installed toolchain and offline cache. For T15, a separate 439-file local build checked the concepts index and eight concept guide routes. The wording check passed across 91 files. These checks cover additions made after the combined preview. Hosted verification remains open. [Rust quickstart](../../docs/getting-started.md), [example](../../sdk/rust/examples/first_stream.rs), [concept guides](../../docs/concepts.md).

**P8-01 T16 (Dec 12).** T16 local review verified seven separate rendered how-to guides. The rendered WebSocket commands ran on loopback. LSL and BrainFlow received navigation checks only. The decoder adapter emitted three generated frames and passed Trust-ready validation. The P300 and demo/TypeScript tutorial routes received link and source checks only. In a separate loopback test, Edge rendered five generated decisions and a segment boundary. It clipped prefix commits to the certified word count even with complete=true, withheld text for invalid counts and preserved full commits. Disconnect cleanup preserved the original failure. Hosted verification remains open. [How-to index](../../docs/how-to.md), [decoder tutorial](../../docs/tutorial-decoder-adapter.md), [loopback example](../../examples/ws-browser/README.md).

**T16 native device examples (Dec 12).** A separate Windows recheck executed the rendered LSL and BrainFlow commands with generated inputs and both native extras. Three tests passed. The LSL receiver printed one final ABSTAIN. The ten-second BrainFlow Synthetic board example produced zero commits. A separate decisions-outlet subscriber and physical boards remain untested. Ubuntu workflow coverage was inspected statically. Hosted execution remains unverified.

**P8-05 phone layout (Dec 12).** The phone-layout recheck passed in a 320 CSS-pixel emulated viewport. The active OFFER caption reached 5.37:1 contrast in both light and dark themes against the 4.5:1 target. Keyboard and responsive-layout checks passed in the local preview.

Pages run 49044095277 served 1e944799. The spec reference, all 12 proposal rows, SDK guides, registry and demo code were live. The host showed FEP-0011 as Draft. From ten entry pages, all 415 distinct same-site HTML links resolved across 66 targets. The three generated SDK API references, CLI reference and compliance matrix remained local previews and returned HTTP 404 on Pages. The demo check covered delivered code only.

**Goal:** a newcomer gets a valid stream in 10 minutes and sees the value in one demo.

### Deliverables
- Website (GitHub Pages): spec (generated), SDK docs per language, the leaderboard, the FEP index. Structure, spec presentation (per-clause pages, rule-id anchors, status badges, versions, diffs), tool choice (Sphinx + MyST) and phased tasks: [docs site plan](docs-site-plan.md) (P8-06, 2026-11-14).
- Quickstarts: "emit NTS from your decoder in 10 lines" (Python, C, TS); "add calibrated confidence and abstention"; "replay a public dataset".
- Examples folder: one per adapter.
- **Flagship demo: three devices → the same stream → the same trust layer.** Replay of B2T '25 (implant), KT-sEMG (wrist EMG) and SpanishBCBL (MEG) into one collector; one trust config; one browser UI that shows the committed text, the n-best choices and the abstentions. A recorded video.

### Exit criteria
- A new user (tested by a fresh subagent with no context) reaches a valid stream from the quickstart alone.
- The demo runs from one command on a clean machine.

**Effort:** 15–25 agent-days; user: video voice-over or review (about 10 h). **Depends on:** P2, P3, P4.

#### P8-02 SDK quickstarts and adapter examples
- **Status:** `done`. `7be21ee` and `6e35277`. A fresh reviewer exercised the three SDK quickstarts and checked examples for all 24 implemented adapters. Independent replay of licensed public recordings reproduced the pooled results through the documented input path. See the [quickstart](../../docs/getting-started.md#5-replay-a-calibrated-speller) and [adapter examples](../../docs/adapter-examples.md).
- **Done when:** A newcomer can follow the quickstarts for Python, C and TypeScript, add calibrated confidence and abstention, and replay a public dataset. Each adapter has an example. A fresh agent checks usability.

#### P8-03 Three-device replay demo
- **Status:** `done`. The private demonstration met the recorded-demo criterion. The published replay entry fed recorded implant speech, wrist EMG and MEG decoder outputs through one Collector and one effective trust configuration. The ordinary typing page displayed three decisions. The saved action-only browser video reopened at 960 by 540 with playback beyond 4.5 seconds. The common example configuration has no fitted risk control. This demonstrates interoperability only. MEG data remain research-only and the capture remains private. Public distribution requires separate rights and approval.
- **Done when:** The three documented adapters replay through one collector and trust configuration into the browser UI, and the demo is recorded.

**Value-first link (2026-11-15):** [P14-06](#p14-06-visible-demo-recorded-emg-to-text) is a smaller single-modality demo (recorded EMG → text). The three-device demo (P8-03) can reuse it. [P14-03](#p14-03-trust-layer-as-a-drop-in-wrapper) adds one quickstart to P8-02.

**Adoption note on P8-02 (2026-12-02, R-66):** outside adoption advice (shared by the user 2026-12-02) asks for a short quickstart demo: about 10 lines of setup on a public dataset (Willett handwriting or B2T '25 replay) that shows the guard hold back a wrong LLM completion. P8-02 already covers it ("replay a public dataset" and "add calibrated confidence and abstention"), so no new item. P8-02 adds this demo as one of its quickstarts. It needs a guard that commits on real data, so it follows the commit-guard run (P15-81, decision D-04).

### Open-gap items (added 2026-11-19)

#### P8-07 Effort-weighted progress view on the dashboard
- **Gap:** 116 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P8-05 (dashboard: `tools/progress/build.js`).
- **Status:** `done`. `2b43a85`. The dashboard shows weighted effort and task counts, excludes external blockers from both denominators, and preserves the 24-hour view and recorded research outcomes. Legacy items receive a default size.
- **Depends on:** —.
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" The progress dashboard counts items. A small fix and a large research item count the same. Negative results look like normal `done` items. `externally_blocked` items mix with the others in the totals.
- **Done when:** Each tracker item can carry a size (S / M / L or agent-days; old items get a default). The dashboard shows progress weighted by size next to the item count. Items with a negative or null result carry a flag in tracker.json and a visible mark. `externally_blocked` items have a separate total. The build stays offline and the compact tracker layout stays.

#### P8-08 GPU queue runner
- **Gap:** 250 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P8-07.
- **Status:** `done` (2026-11-28). **Update 2026-11-29 (R-49):** `queue.json` has the Plan B entry (`8d867eb`) and the Plan A entry (being added), both `approved` false until E2 ends; `gpu_queue.py` writes `viewer.json` for the live viewer at each start (`decb5c3`). Gap 250 closed. Code `308ac8c` (`tools/gpu_queue`: queue file with approved jobs in order, one job at a time, `DONE` marker and committed gate files before the next start, never starts an unapproved job, action log; 19 CPU tests), hygiene fix `4a946e0`, guard on the running E2 `run.pid` in `queue.json` (`b051e6b`). The user approved a Windows scheduled task `fidetype-gpu-queue` (every 30 min, `pythonw tools/gpu_queue/gpu_queue.py tick`), set up locally. Known limit: gate stops (exit code 4) still need the orchestrator; the queue has no job after E2 now. Before: `in_progress` (started 2026-11-28: an agent builds the queue runner; first code `308ac8c`: `tools/gpu_queue`, 19 CPU tests with fake jobs, empty queue file). Before: `todo`.
- **Serves:** the project (orchestration).
- **Depends on:** the user decision of 2026-11-27 (recurring check); CPU.
- **Source:** Orchestration: the GPU was idle for about 49 h (2026-11-25 16:00 to 2026-11-27 17:00), because no automatic next step existed. On 2026-11-27 the user approved a recurring check (about every 30 min) that handles gates and starts the next approved GPU job.
- **Done when:** a queue file lists the approved GPU jobs in order; a runner (called by the recurring check or a scheduled task) starts the next job only after the one before it wrote `DONE` and its gate files are committed; it never starts a job that is not approved; it logs each action; a test covers it. Or a recorded decision keeps the manual recurring check.

#### P8-09 No internal codes on the public leaderboard pages
- **Gap:** 255 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P8-05, R-31.
- **Status:** `done` (2026-11-28, `25a1bf7`; checked by the orchestrator). Gap 255 closed. About 100 internal ids per page removed from the leaderboard and track pages; the generator writes plain text; `tools/hygiene/wording.js` now checks the leaderboard pages (0 found); test `tests/test_leaderboard_public_wording.py`; no number changed. Follow-up: gap 258 = [P8-10](#p8-10-plain-names-for-the-cleaned-leaderboard-labels). Before: `in_progress`. Started 2026-11-28 (fix in progress).
- **Serves:** outside readers (public wording).
- **Depends on:** CPU, text only.
- **Source:** Website redesign check (2026-11-28, after `7860216`): the public leaderboard page (`benchmark/site/`) still shows the internal code "P14-05". Rule: public surfaces (README, docs, site, leaderboard) carry no internal codes (roadmap ids, gap numbers, tcfg ids). Started 2026-11-28: another agent fixes the file (fix in progress).
- **Done when:** the public leaderboard and track pages show no internal code; the generator writes none; a check of the built site finds none; the fix is committed.

#### P8-10 Plain names for the cleaned leaderboard labels
- **Gap:** 258 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P8-09.
- **Status:** `done`. 7a8b74d6 supplied plain decoder and policy names on the leaderboard, track pages and offline benchmark hub. Across ten tracks, 53 of 57 label pairs changed. Independent comparison preserved every other ordered board field, including ranks, IDs, measurements, intervals, controls and links. The normal leaderboard freshness check and offline rendering passed.
- **Serves:** outside readers (public wording).
- **Depends on:** P8-09 (done, `25a1bf7`); CPU, text only. Low priority.
- **Source:** P8-09 fix (`25a1bf7`, 2026-11-28): about 100 internal ids per page were removed from the public leaderboard and track pages. Some cleaned labels now read generic (for example "(arm SL)"). Better names need wording at the score-card level, not in the generator only.
- **Done when:** each leaderboard and track-page label names the system in plain words (for example the guard type and the decoder), from a display-name field on the score cards or in the generator; the wording check still finds 0 internal ids; no number changes.

#### P8-11 docs/sdks.md lists fidetype.commits and fidetype.typing_ui
- **Gap:** 316 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35, P14-66.
- **Status:** `done`. e98c54fb added fidetype.commits and fidetype.typing_ui to the SDK guide and API reference. Generated inputs exercised an authorized prefix, an offer and its explicit choice through the documented interfaces.
- **Priority:** low.
- **Serves:** SDK users.
- **Depends on:** CPU.
- **Source:** `4e38df7`: `docs/sdks.md` does not list the new modules.
- **Done when:** `docs/sdks.md` (and the API reference) list both modules in public wording with no internal codes.

#### P8-12 Remove local absolute paths from tracked files
- **2026-12-16.** P8-12 remains open. Commit 332cfaef reduced home-path matches from 23 lines to zero across ten EMG trust and benchmark scripts. All 80 generated CPU cases passed across 20 scripts, including 40 new cases. Independent review passed.
- **2026-12-16.** P8-12 remains open. Commit 437b7e09 removed 21 lines containing local home paths from ten EMG analysis scripts. All 40 generated CPU path checks and independent static review passed.
- **2026-12-16.** P8-12 remains open. Commit c3f6d94a removed 27 lines matching the local path check across ten scripts. These cover four latency and streaming scripts, three guard scripts and three benchmark and scoring scripts. All 16 generated CPU path checks and independent static review passed. Verification ran no experiment scripts and accessed no experiment data.
- **2026-12-16.** In 98ea3363 four scripts now use the configured data root for collector replay, learned confidence, prefix commits and streaming prefixes. Independent review confirmed that path suffixes and pins stayed intact. Four generated tests passed for unset, empty, tilde and absolute roots. P8-12 remains open.
- **2026-12-16.** Reviewed path fixes reached main in c90ea9a9 (overlap and commit analyses), 49d3193f (seven Nov 12-14 analyses) and cb91c50a (beam retuning and word offers). The two Nov 8 runners and their test were recovered from files filled with NUL bytes. Recheck passed for unset, empty, tilde and absolute roots after the fallback fix.
- **Inventory.** At fc486dc2 the home-path matcher found 544 tracked files with 1,263 matching lines and none in src/fidetype or sdk. Preserve results and provenance in 181 reports and logs, 58 configurations and 95 protocols (691 lines total). The incremental CI guard leaves historical matches in place. The other matches cover 207 code and launcher files (554 lines), two scheduling records (17) and one diagnosis (1). The working-tree scan could not read commit-guard-v2/results/t12.json. Counts use the committed tree.
- **2026-12-15.** Local review passed for 13 portable paths across three historical analysis scripts in `c2ae4871`. Commit `e73cc8b1` resolves offer-control recheck paths from the configured data root.
- **2026-12-15.** Review confirmed removal of three more home paths in 9afb7092 from two historical stream scripts. Other historical paths remain open.
- **2026-12-15, 9afb7092.** Four audit and reader scripts now use portable paths in 15 more places. Five tests passed. Independent review confirmed the syntax comparisons. Other historical paths still need review.
- **Records cleanup.** Personal home paths in the progress records now use the portable `<user>` placeholder. Historical files elsewhere still need review.
- **2026-12-15.** Commit `ea419951` made 14 paths portable across seven analysis modules. Five tests and an AST review passed. Other historical paths remain open.
- **2026-12-15.** Commit `4b2326f9` made paths portable in three historical analysis scripts without changing formulas. All 15 tests and independent review passed. Other historical paths still need review.
- **2026-12-15.** In `597b1b1b`, path cleanup in four historical utilities passed tests. Other historical paths still need review.
- **2026-12-15.** Commit `a6a4d05a` made paths portable in 12 historical README guides. Syntax checks covered 58 references. Other tracked paths still need review.
- **2026-12-15.** In `eae5caa7`, seven historical tests now use portable paths. Five isolated guard cases passed. Independent re-review passed after fixes. Other historical paths still need individual review.
- **December 12 review.** Three tools and tests/test_hub_cli.py passed static review after the cache propagation correction in tools/data/queue_after.ps1. Three stub cache checks and one focused test passed. The tracked inventory fell from 609 files and 1,575 matching lines to 605 files and 1,571 matching lines. [Review](../progress/home-path-review.md).
- **December 12 batch.** Four generated reader checks passed for the three historical scripts. Only the archived default rebases. Explicit paths survive, main and worker use the replay cache, and an unreadable explicit cache stops without replacing it. Remaining historical paths still need disposition.
- **Gap:** 457 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of the repo hygiene rule.
- **Status:** `in_progress`. `c9ca0d5`. Five MEG commands resolve their data roots from the environment or home directory and honor explicit overrides. The tracked-path check catches new home paths and checks distributed files. Historical matches outside those packages still require per-file classification and cleanup. A match count alone cannot establish full coverage. Preserve archived result values.
- **Update (2026-12-12).** Portable paths now cover paper build instructions and tool overrides, public setup guides and wiki examples. The paper instructions specify absolute compiler overrides and the LaTeX working directory. Remaining historical paths need individual review.
- **Review (2026-12-12).** Independent review passed for six tools/benchmark scripts. Three now use portable defaults for six paths, and three update example paths only. Six parser tests verified home fallback, configured roots with spaces and explicit overrides. Remaining tracked paths still need individual review.
- **Update (2026-12-12).** Independent review passed 66 isolated path comparisons across ten test files and 24 path-selection probes across four data, pretrained and rental tools. The rental speed parser also passed with no home directory in synthetic mode. Other tracked paths still need review.
- **Priority:** low.
- **Serves:** outside readers, contributors.
- **Depends on:** CPU. Files of a running or queued job change only after the job ends.
- **Source:** Review of P14-65 (2026-12-02): about 311 tracked files (most under `experiments/`, also `wiki/`, `tools/`, `tests/`, `docs/`, `papers/`) hold local absolute paths of the form `C:\Users\...`. The P14-65 plan and launcher were fixed in `2948fb4`.
- **Done when:** tracked files use placeholders (`<bci-data>`, `<repo>`, `<venv>`) or resolve paths at run time (env var `FIDETYPE_BCI_DATA`, relative paths) with no change in behaviour; committed result numbers stay unchanged; a CI check (git grep) blocks new local absolute paths.

#### P8-13 Older pretrained manifests: no internal codes
- **Gap:** 458 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P8-09, P14-01.
- **Status:** `done`. e5fe62c6 revised the raw pretrained manifest descriptions and the normal decoder information output. The source lookup keys for the fitted logistic no-signal gate and tuned beam settings remain available separately from the prose. Independent review verified unchanged typed numeric values, file digests, model and configuration identities and default and language-model guard IDs. A regression detects internal labels in descriptive text.
- **Priority:** low.
- **Serves:** outside readers (public wording).
- **Depends on:** CPU; text only.
- **Source:** Review 2026-12-02: text fields in older manifests in `src/fidetype/pretrained/manifests/` (for example `emg2qwerty-p11-01`, `kt-semg-lda`, `t12-v2`, `t15-m4-13`, `willett-hw`) still hold internal codes (for example D10, D11, gap 98, P14-02). `4b5c6be` fixed only the Toronto texts and the t12-v2 trust texts.
- **Done when:** manifest text fields hold no internal codes; config ids, SHA-256 values and model ids stay unchanged (a model-id rename is a separate decision); a test finds no internal-code pattern in manifest text fields.

#### P8-14 card() output still prints internal codes
- **Gap:** 464 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P8-13.
- **Status:** `done`. bac9c07 removes internal research codes from the printed descriptions of all seven packaged decoder cards. The public decoders info command matched card() for each model. The public lookup names, guard IDs, filenames, raw JSON and 671 ordered numeric tokens were preserved. Seven packaged-card regression cases passed. Manifest source text remains a separate task.
- **Priority:** low.
- **Serves:** outside readers (public wording).
- **Depends on:** CPU; text only.
- **Source:** Review 2026-12-03: `card()` in `src/fidetype/pretrained/manifest.py` still prints the internal codes "P5-31" and "P5-33" in the offer null control and offer gate lines (about lines 220 and 230). Public output must not hold internal codes. P8-13 covers the manifest text fields, not this printed text.
- **Done when:** the printed card text holds no internal code; a test runs `card()` on every packaged manifest and finds no internal-code pattern; no number on a card changes.

#### P8-15 Benchmark track pages and full leaderboard still show internal model codes
- **Gap:** 489 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P6-17, P8-13.
- **Status:** `done` (R-76). `962035e` (with `2bf5905`) meets the done-when: display names only on the track pages and the full leaderboard; `tests/test_leaderboard_public_wording.py` builds and scans them; no number changed. Identifier fields: P8-19.
- **Priority:** medium.
- **Serves:** outside readers (public wording).
- **Depends on:** CPU; text only. The pages are generated by `src/fidetype/benchmark/leaderboard.py`. Only after the GPU job if that module is imported by a running job.
- **Source:** P6-17 review (`6acd706`): the new benchmark page uses display names without internal codes, but the generated track pages and the full leaderboard still show internal model codes.
- **Done when:** the generated track pages and the full leaderboard use display names only; a test builds them and finds no internal-code pattern; no number changes.

#### P8-16 Tool-neutral agent handbook (AGENTS.md)
- **Gap:** 499 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P8-02.
- **Status:** `done` (R-73). Handbook and Claude pointer landed in `5c4dc16` and `40925f0`. Codex checked the queue and CI and delegated work in this round.
- **Priority:** medium.
- **Serves:** the project (the work cycle continues when Claude usage runs out).
- **Depends on:** D-22 (decided 2026-12-03 by the owner); text only.
- **Source:** Owner decision D-22 (2026-12-03): a tool-neutral agent handbook (AGENTS.md), so the work cycle can run with other agent CLIs (for example OpenAI Codex CLI) when Claude usage runs out. Another agent works on it now (2026-12-03).
- **Done when:** `AGENTS.md` at the repo root gives the work-cycle rules in tool-neutral words (roles, layout, records pass, commit and safety rules, GPU and data rules); the Claude-specific file points to it or stays in step with it; one work-cycle step with another agent CLI is recorded, or the reason it was not run.

#### P8-17 Benchmark history subjects expose internal codes
- **Gap:** 500 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-73). Follow-up of P8-15.
- **Status:** `done` (R-75). `2bf5905` scrubs history subjects with a regression test; review fixes `962035e` scrub page text, entry names and notes in all benchmark outputs. CI green. Follow-ups: P8-18, P8-19.
- **Priority:** medium.
- **Serves:** outside readers.
- **Depends on:** CPU. Check the GPU freeze before editing `src/fidetype/benchmark/entry_history.py`.
- **Source:** The generated `benchmark/site/history.json` includes 350 subject lines with roadmap or gap codes.
- **Done when:** a regression test shows that generated public history subjects have no internal codes. The history keeps the same hashes, event facts and counts.

#### P8-18 Internal codes in public docs outside the benchmark
- **Gap:** 502 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-75). Follow-up of P8-17.
- **Status:** `done` (2026-12-15). The 2026-12-15 decision extends checks to maintained public wording, including charts, 404 pages and experiment labels. Main run 49683988302 at `e9f94158` includes `597b1b1b` and `9bd8993c`. Hygiene job 153040427812 passed the wording check at step 8. The two guides replaced M4-13 and D-02 with descriptions. Only RC4 Appendix C.2 names G-2, G-3, G-4, G-12 and G-13 in the spec README and G-1 in the Rust README are exceptions for these hits.
- **Local checks.** Eleven tests passed and 141 files were clean. Eight labels improved, 65 targets stayed unchanged and all 36 devices were reproduced.
- **Priority:** low.
- **Serves:** outside readers (public wording).
- **Depends on:** CPU; text only.
- **Source:** R-75 review of P8-17: `G-1` to `G-13` in `spec/README.md` and `sdk/rust/README.md`; `M4-13` in `docs/safe-wpm.md` (about line 140); `D-02` in `docs/weights-licence-audit.md` (about line 16). The `G-n` ids may be public spec gap names; check this first.
- **Done when:** each hit is removed, reworded or recorded as a legitimate public name; a dated decision says whether the `tools/hygiene/wording.js` rule (now scoped to `benchmark/site/`) becomes repo-wide; if yes, the rule is widened and passes in CI.

#### P8-19 Benchmark leaderboard identifiers keep internal codes
- **Gap:** 503 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-75). Follow-up of P8-17, P8-15.
- **Status:** `done` (2026-12-15). The 2026-12-15 decision in `9bd8993c` retains stable machine identifiers and uses readable display labels. Renaming identifiers could break rescore comparisons, history and saved links. All 57 leaderboard entries were verified. [Decision note](../progress/leaderboard-identifiers.md).
- **Priority:** low.
- **Serves:** outside readers; reproducibility (stable public ids).
- **Depends on:** CPU. Check the GPU freeze before changing the generator.
- **Source:** R-75 review of P8-17: `benchmark/leaderboard.json` keeps internal codes in identifier fields (`entry_id`, rerun recipe fields, `tcfg` ids) and the policy name "learned confidence L". Page text is already scrubbed (`962035e`).
- **Done when:** a dated decision says whether identifiers need a public naming scheme; if yes, the scheme is applied with a mapping from old ids, and hashes and numbers stay traceable; if no, the decision note gives the reason.

#### P8-20 Standards positioning and default privacy rules
- **Gap:** 531 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Spec docs (P1, P18-08).
- **Status:** `done` (2026-12-15). Commit `e683356b` added [Standards and privacy for neural input](../../docs/standards-and-privacy.md) and linked it from `docs/README.md`. Independent review checked 11 official primary sources and the technical and legal distinctions. All 17 links, the local 448-file site build and wording checks passed. The defaults are recommendations and carry no legal assurance. No outreach occurred.
- **Priority:** medium.
- **Serves:** outside readers, implementers, standards contacts (credibility).
- **Depends on:** CPU, text only. Public docs carry no internal codes ([public wording](../../AGENTS.md#public-wording)).
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 6; not ingested, search snippets only). ISO/IEC TS 27571:2026, a BCI data format for non-invasive recordings (EEG, MEG, fNIRS, fMRI), published 2026-04 by ISO/IEC JTC 1/SC 43 (https://www.iso.org/committee/9082407.html). The full text is paywalled. Neural-data laws: Colorado (2024), California SB 1223 (2024), Montana (2025), Connecticut (in force 2026-07-01); UNESCO Recommendation on the Ethics of Neurotechnology (2025-11, non-binding). See also [neural input landscape 2026](../sources/neural-input-landscape-2026.md).
- **Done when:** one docs page says that raw recordings use TS 27571, BIDS or LSL, and that the Fidetype spec covers the layer above them: decoded output with confidence. The page states the TS scope comparison with care (the text is paywalled). The docs have a list of default privacy rules (on-device decoding, no raw-signal upload by default, opt-in consent, no affect or emotion inference by default) and the laws that they follow. The wording and link checks pass. Outreach to SC 43 stays with the owner.

### Cleanup 2026-12-14 (added 2026-12-15 by records)
These four items record cleanup work that the orchestrator did on 2026-12-14. They have no gap numbers.

#### P8-21 README redesign around faithful decoding
- **Status:** `done` (2026-12-14, `580c3d79`). The README now leads with faithful decoding. Figures and an animation are in `assets/readme/` (generated by `make_figures.py`).
- **Done when:** the README explains the faithful-decoding idea with pictures; the public wording check passes.

#### P8-22 Code and docs cleanup
- **Status:** `done` (2026-12-14, `abdea675`). Lint fixes in `src/`, stale numbers in `docs/`, the docs index, SDK READMEs and changelogs.
- **Done when:** lint is clean on the changed files and the docs carry current numbers.

#### P8-23 README images on the PyPI page
- **Status:** `done` (2026-12-14, `b0a7775f`). The README images use absolute URLs, so they show on PyPI.
- **Done when:** the package README renders its images on PyPI.

#### P8-24 Governance and concept pages reframed; old HANDOFF archived; package extras
- **Status:** `done` (2026-12-14, `1b1d0b8d`). GOVERNANCE, the concept, glossary and collector docs, the spec README and the site how-it-works page now lead with faithful decoding. OpenTelemetry is a reference for scale and adoption only. HANDOFF updates from 2026-11-13 to 2026-12-07 moved to `docs/archive/handoff-2026-11-13-to-2026-12-07.md`. `pyproject.toml` gets optional extras.
- **Done when:** the pages use the faithful-decoding frame and the archive link in HANDOFF works.

## P9. Governance + community
**Goal:** the rules that let other people trust and join the project.

### Deliverables
- **Licences** (the repo [`LICENSE`](../../LICENSE) is Apache-2.0 today; the spec header also says Apache-2.0). Options for the spec text:

  | Option | For | Against |
  |---|---|---|
  | Keep Apache-2.0 for spec and code | One licence; patent grant; OTel-style (rough, to check) | Unusual for prose |
  | CC BY 4.0 for the spec text, Apache-2.0 for schemas and code | BIDS-style (to check) | No patent grant on the spec |
  | Add a patent commitment (for example, an OWF-style agreement) | Device makers ask about patents | Legal work (**user-owned**) |

  Recommendation: keep Apache-2.0 for now; decide the patent question before spec 1.0 Stable.
- CONTRIBUTING, Code of Conduct, GOVERNANCE, SECURITY exist ([playbook](open-source-playbook.md#cheap-actions-now)). Add: a maintainer guide, triage labels, CODEOWNERS for adapters, a DCO check.
- **RFC process** = FEPs (P1).
- **Neutral home, later (options only):** LF AI & Data, NumFOCUS, the Linux Foundation directly, or a standards body path (IEEE SA). Conditions in [GOVERNANCE.md](../../GOVERNANCE.md): at least 3 maintainers from at least 2 employers, and outside adopters.

### Exit criteria
- Licence decision recorded. DCO check active. CODEOWNERS file exists.
- Second maintainer, foundation application, steering group: **externally blocked**.

**Effort:** 5–10 agent-days; about 20 h user decisions over time. **Depends on:** nothing technical.

### Open-gap items (added 2026-12-01)

#### P9-04 Align GOVERNANCE.md with the 6-level maturity ladder
- **Gap:** 348 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done` (2026-12-12). D-12 approved the six-level governance ladder. Commit 57ab0763 landed December 3. The seven-day objection window expired December 10. The December 12 GitHub check covered all issues and PRs updated since December 3. Only unrelated release #2 appeared. There were no issue or PR comments in the period, no reviews on #2 and no comments on the change commit. All 14 local maturity tests passed with the test file unchanged in the working tree. Hosted maturity run 49044095248 passed. Tests run 49044095383 remained red in the previously recorded CI job families, including all-green (gap 518).
- **Priority:** medium.
- **Serves:** every user, contributors.
- **Depends on:** user decision D-12 (GOVERNANCE section 7: a change needs one maintainer approval and a 7-day objection window; the user is the only maintainer).
- **Source:** `65fb6ab` / `d105312` (maturity levels): GOVERNANCE.md section 5 says "all parts are at Development" and uses its own 4-level ladder (Development, Stable, Deprecated, Removed). This conflicts with the README and `docs/maturity-levels.md` (Development, Alpha, Beta, Release Candidate, Stable, Deprecated).
- **Done when:** after the user approves, GOVERNANCE.md uses the 6-level ladder and points to the maturity-levels page; the 7-day objection window is respected; the maturity test checks GOVERNANCE.md too.

## P10. Adoption plan
**Goal:** decoders and devices outside the project emit NeuralTextStream. This is the success metric ([playbook](open-source-playbook.md#success-metrics)).

#### P10-01 Draft launch posts and contact notes
- **Status:** `done` (2026-12-15). Commit `3191b61f` contains six draft posts and seven contact notes. All seven links were checked. No outreach occurred. The owner decides whether to send or publish.
- **Done when:** Launch posts and contact notes are ready for the owner to review.

### Order
| Step | Action | Who | State |
|---|---|---|---|
| 1 | Demo (P8) + public benchmark (P6) | Agents | In our control |
| 2 | **Paper 1** on arXiv (trust layer; cross-modality results) | Agents write; user submits | arXiv endorsement **externally blocked** |
| 3 | Targeted communities: NeurotechX, OpenBCI forum, BCI Society, Hacker News "Show HN", relevant subreddits and Discord servers | **User** posts; agents draft | **externally blocked / user-owned** |
| 4 | Direct contact with 5–10 groups: dataset labs (UC Davis, Stanford NPTL, Nokia Bell Labs, Toronto; [leads](public-datasets.md#university-labs-leads-only-no-outreach)), LSL maintainers, OpenBCI, AAC developers. Target list: [partner targets](partner-targets.md); drafts: `papers/outreach/` | **User** sends; agents draft | **externally blocked** |
| 5 | Day-0 support for each new public dataset or decoder paper ([playbook stage 2](open-source-playbook.md#stage-2-community-engine)) | Agents | In our control |
| 6 | Pilot with a device maker or AAC developer | User | **externally blocked** |

Also externally blocked: ethics approval, volunteers, user studies, peer review.

### Exit criteria
- At least one decoder outside the project emits NTS (**externally blocked**).
- At least one outside contribution merged (**externally blocked**).

**Effort:** 5–10 agent-days of drafting; 60+ h user time. **Depends on:** P6, P8, Paper 1.

## P11. Research track (in parallel)
**Goal:** keep the credibility base. Better decoders make the trust layer useful, not only safe.

### Deliverables
- **EMG decoders:** a causal ConvCTC on KT-sEMG and Toronto (clean); emg2qwerty for research.
- **Cross-subject pretraining** (MEG and EMG), then per-user fine-tuning.
- **LLM priors** with hallucination guards: an LM that helps but cannot commit text without neural evidence.
  - **P11-03:** `done` 2026-12-16 ([63e93c16](p11-decoder-evidence.md)). The opt-in guard requires a unique aligned acoustic peak for each lexical label occurrence. The LM resolved a supported homophone in generated tests. All 48 checks passed, and masked inputs passed re-review after two findings were fixed. Historical guards are unchanged. Benefit on recorded signals remains unmeasured for this option.
- **Results for papers:** P11 files results in `experiments/` and the wiki. Paper 1, Paper 2 and a spec / benchmark paper draw on them later in the PUB track.

### Exit criteria
- On at least one modality, the trust policy beats the no-BCI baseline in eWPM.
- Results filed in `experiments/` and the wiki. (Papers on arXiv and peer review are PUB items. They are not P11 exit criteria.)

**Effort:** ongoing; GPU-bound (one heavy job at a time on this PC). **Depends on:** GPU, datasets.

### Item status (added 2026-11-19)
- **P11-01** `done` (2026-11-19, emg2qwerty part; [results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): our own causal CTC decoder, greedy, no LM, our 8-user split. Personalised test CER 15.09 % (mean over 8 users; S1 <= 20 % pass), generic 53.52 % (S2 pass), 8 of 8 users better (S3), time-shuffled 0.986 (C1), 2,445 / 2,445 NTS streams `trust-ready` (N1), median emission delay 70 ms (L1). Stretch S1+ (<= 11.28 %) **failed**. The licence-clean KT-sEMG + Toronto part of the title moves to the new item P11-06 (gap 86); nothing is dropped.

#### P11-06 Licence-clean causal ConvCTC on KT-sEMG and Toronto
- **Gap:** 86 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-01). Follow-up of P11-01.
- **Status:** `todo`.
- **Depends on:** P11-01 (done); KT-sEMG and Toronto data (local, CC BY 4.0); GPU.
- **Source:** P11-01 ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): P11-01 was titled 'causal ConvCTC on KT-sEMG + Toronto; emg2qwerty research baseline'. Only the emg2qwerty part is done; its weights are research only (CC BY-NC-SA 4.0 data).
- **Done when:** A causal CTC decoder trained only on CC BY data (KT-sEMG, Toronto sEMG) is evaluated on their held-out splits (plan with criteria before training; no lookahead or a declared bounded lookahead), outputs NTS streams at level `trust-ready`, and its weights carry a licence flag that allows product use.

#### P11-07 CTC beam search with a character LM for the EMG decoder
- **Gap:** 87 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-01). Follow-up of P11-01.
- **Status:** `done` (2026-11-19).
- **Depends on:** P11-01 (done); a licence-clean text corpus for a character n-gram LM; CPU or GPU.
- **Source:** P11-01 ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): P11-01 decodes greedily with no LM (personalised test CER 15.09 %). The published Table 3 LM column (6-gram char LM) is 6.95 % for the fine-tuned model, 4.33 points better than its no-LM column.
- **Done when:** The P11-01 personalised models are decoded with a CTC prefix beam search and a character n-gram LM trained on licence-clean text (no emg2qwerty prompts from the test sessions), causally (no future frames beyond the LM step); the test CER (mean over 8 users) is reported against the Table 3 LM column, with a plan written before the test decode.
- **Result (2026-11-19):** [results](../../experiments/2026-11-20-p11-07-emg-beam-lm/results.md). Pre-registration `d168c51`, code `9e12a97`, amendment 1 `27f6d08`, results `1bd41d9`. Own CTC prefix beam with shallow fusion of the leak-free Tatoeba 6-gram on the intended text (Backspace pops, Enter resets), tuned on the 765 track-val tuning prompts (w 0.5, beta 1, beam 8). Session CER on the 8 track-test sessions, mean over users: greedy 14.66 % -> **10.10 %** (8 of 8 users better; pooled 10.17 %); beam 64 9.13 %; published fine-tuned no LM 11.28 %, LM 6.95 %. Intended-text CER 15.16 % -> 9.75 %. Lexicon term did not help (10.88 %). Time-shuffled control 0.985. Greedy reproduces P11-01 on its 16-session set (15.0898 %). 50 ms on CPU: fails at every beam (gap 37; new P3-12). P11-12 arm S with the new decoder: certified, 3.37 [1.92, 5.18] (P11-12: 4.10); new P11-14. Gap 87 closed.

#### P11-08 EMG decoder accuracy to the published fine-tuned no-LM CER
- **Gap:** 88 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-01). Follow-up of P11-01.
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `todo`. Reason: a generic wrist sEMG decoder that chases the published number competes with Meta; our EMG value is calibration speed and guarantees. Gap 88 stays open.
- **Follow-up:** gap 178 = [P11-25](#p11-25-revisit-the-p11-08-decoder-target-framing) restates the target of this item (P11-10, 2026-11-21: 11.28 % is a no-LM number with 100 ms future context in training; with LM the paper gives 6.95 %; the paper calls about 10 % CER or less usable). Done 2026-11-21: see the restated done-when below. The title keeps "no-LM CER" so that links stay valid; 11.28 % is the target only for a no-LM decoder with 100 ms lookahead.
- **Depends on:** P11-01 (done); GPU; the 95.7 GB feature cache (or a new one).
- **Source:** P11-01 ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): P11-01 stretch criterion S1+ failed: personalised test CER 15.09 % vs 11.28 % published. The generic model is best at step 30,000 of 150,000 (val CER 0.5457) and overfits after that, so a longer run does not help.
- **Done when (original, 2026-11-19; replaced by the restated text below on 2026-11-21, kept for history):** A pre-registered run tests at least one of: stronger regularisation or a shorter schedule for the generic model, 33 bins at 125 Hz (on a subset if the cache budget needs it), a bounded 100 ms lookahead (reported as non-causal by 100 ms); it reports the personalised test CER on the same 8 users, or a stated null result.
- **Done when (restated 2026-11-21 by P11-25, gap 178; [matched-target rule](frontier-decoder-quality.md#matched-emg-decoder-target-p11-25-2026-11-21)):** A pre-registered run tests at least one of: stronger regularisation or a shorter schedule for the generic model, 33 bins at 125 Hz (on a subset if the cache budget needs it), a bounded 100 ms lookahead (reported as non-causal by 100 ms). The plan states the decoder condition before the test decode: LM or no LM, and causal or lookahead in ms. The run reports the personalised test CER on the same 8 users, or a stated null result. (1) **Bar 1, matched target:** compare only with the published number of the same condition (paper Table 3, p. 9): no LM + 100 ms lookahead -> 11.28 %; 6-gram char LM + 100 ms lookahead -> 6.95 %. A causal decoder has no matched published number; report the difference to the published number with the same LM condition as indicative, and call it a harder condition. Never compare a with-LM CER with 11.28 %. (2) **Bar 2, usability:** report separately whether the CER is at or below about 10 % (paper p. 9), with the decoder condition stated.

#### P11-09 Trust config and streaming replay for the P11-01 EMG streams
- **Gap:** 89 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-01). Follow-up of P11-01, P14-10.
- **Status:** `done` (2026-11-19).
- **Depends on:** P11-01 (done); the local NTS streams and personalised models in derived/p11-01-emg-decoder/train/.
- **Source:** P11-01 ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): P11-01 plan step 3: a trust config for EMG (LTT on the personal val streams, commit gate, null controls; the M2-19 rule) is a follow-up. P11-01 evaluated whole sessions in causal chunks offline; no stream went through the collector or the trust layer at real time.
- **Done when:** A trust config fitted on held-out streams of the 8 users (not the test sessions) is frozen (`config_id`); the test streams replay at real time through the collector (validate -> guard) with added latency reported; wrong-commit rate with its CP95 bound, commit rate, null controls and eWPM / safe WPM are reported. This gives the P11-01 part of P14-10 and the data for a declared-subset emg2qwerty entry (P14-13).
- **Result (2026-11-19):** [results](../../experiments/2026-11-19-p11-09-emg-trust/results.md). P11-09 (2026-11-19, pre-registration `0c53d68`, amendments `f28416d` / `36a921c`, code `9220525`, results `e05b509`): trust guard `tcfg-4af5a234c1cf7826` (LTT, alpha 0.05, delta 0.1) on the 1,224 track-val prompts of the 8 users is certified (all null controls 0/300) and safe (0 wrong commits / 1,221 track-test prompts, CP95 [0, 0.003]) but vacuous: 0 commits, safe WPM v0.1 0.00 < no-BCI 2.93; top-1 exactly right on 2 / 1,221 prompts. Key error rate 0.179 [0.145, 0.214], eWPM 3.44 vs gaze 2.93. Real-time collector replay (240 prompts, 8 per-user streams): `added` p50 58.6 ms, p95 up to 222 ms: fails the 50 ms budget (built-in beam inside the collector = gap 37). Declared-subset emg2qwerty cards added (research only). New gap 102 (P11-11).

#### P11-10 Ingest the emg2qwerty paper as a wiki source page
- **Gap:** 90 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-01). Follow-up of P4-01, P11-01.
- **Status:** `done` (2026-11-21; commit `70807b0`). Gap 90 closed. emg2qwerty paper ingested ([source page](../sources/emg2qwerty.md)). 108 users, 346.4 h, keylogger labels. Table 3 p. 9: fine-tuned 11.28 % no LM / 6.95 % with LM; the paper calls about 10 % CER or less usable. Contradictions recorded: the Brain2Qwerty v2 "causal Conformer" (the paper uses a TDS ConvNet with 100 ms future context in training), the licence (the paper says CC BY-NC-SA 4.0; the repo README says CC BY-NC 4.0), and "affordable hardware" (the sEMG-RD is proprietary). The P11-01 "usable as is" claim got a dated correction note. The P11-07 comparison in the open-gap list now uses 6.95 % for with-LM.
- **Follow-ups:** gap 178 = [P11-25](#p11-25-revisit-the-p11-08-decoder-target-framing) (matched decoder target for P11-08 / gap 88); gap 179 = [P11-26](#p11-26-check-the-ctrl-labs-2024-generic-neuromotor-paper) (check the CTRL-labs 2024 generic neuromotor paper; low priority).
- **Depends on:** the paper PDF (references/papers, git-ignored).
- **Source:** P11-01 ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): The P11-01 comparison cites Table 3 through the plan and the entity page; the wiki has no source page for the paper (entity tag `paper-not-ingested`). Table 3 was checked against arXiv HTML on 2026-11-19.
- **Done when:** wiki/sources/emg2qwerty.md exists with citation, licence, TL;DR, Table 3 numbers with page / table, the split scheme and limits; the entity page, the P11-01 results and the frontier decoder page link it.

#### P11-11 Non-vacuous EMG safe WPM (commit unit or LM)
- **Gap:** 102 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-09; reopened 2026-11-19 by the orchestrator). Follow-up of P11-09, P11-07.
- **Status:** `done` (2026-11-19, closed by P11-12). Before: `in_progress` (partial): arm X non-vacuous under proposed v0.2 but failed null control V6 (6.2 % > 5 %); v0.1 0.07.
- **Depends on:** P11-09 (done); P11-12 (gap 104, done); P11-07 (character LM + beam) optional.
- **Source:** P11-09 ([results](../../experiments/2026-11-19-p11-09-emg-trust/results.md)): the certified guard on the P11-01 EMG decoder never commits. A COMMIT must equal the whole prompt key sequence, with the user's own errors and Backspace keys; at 17.9 % key errors the top-1 is exactly right on 2 / 1,221 prompts.
- **Done when:** a pre-registered EMG guard gives a non-vacuous certified safe WPM on held-out emg2qwerty prompts, with a commit unit the decoder can get right (word or key-prefix commits under the proposed v0.2, or the intended text after Backspace as the target) or with LM / lexicon decoding (P11-07), and the same controls as P11-09; or the result states with numbers why it stays vacuous.
- **Result (2026-11-19):** [results](../../experiments/2026-11-19-p11-11-emg-nonvacuous/results.md). Pre-registration `b412c76`, amendment 1 + code `5f54a45` (out-of-lexicon gate), results `766b2b3`. Target = intended text after Backspace; key CTC beam 64 n-best rescored with a leak-free Tatoeba 6-gram LM and a track-train lexicon. Word-prefix arm (learned prefix score, LTT alpha 0.05, delta 0.1): certified, **non-vacuous proposed-v0.2 safe WPM 4.23 [2.60, 6.34]** on the 1,221 track-test prompts (420 commits, 35 wrong, CP95 [0.020, 0.040]) > no-BCI 3.09 / 2.93, not clearly above; adopted v0.1 only 0.07. Sentence-level arms refused (time-shuffled null 19-20 / 300); the prefix arm fails the evaluation null control (6.2 %); raw-key track arm vacuous (no card). New gap 104 = P11-12.
- **Closed (2026-11-19) by P11-12** ([results](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md)): with the acoustic no-signal gate, the primary sentence arm S passes every P11-09 control and gives a certified, non-vacuous safe WPM v0.1 **4.10 [1.99, 6.60]** > no-BCI 3.09 (167 commits, 35 wrong = 0.029); test time-shuffled and zero-EMG commits 0 / 1,221.

#### P11-12 No-signal detector for the EMG intended-text guard
- **Gap:** 104 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-11; closed 2026-11-19). Follow-up of P11-11.
- **Status:** `done` (2026-11-19).
- **Depends on:** P11-11 (partial; gap 102 reopened, closes with this item); the P11-09 / P11-11 local files (`derived/p11-09`, `derived/p11-11`); CPU.
- **Source:** P11-11 ([results](../../experiments/2026-11-19-p11-11-emg-nonvacuous/results.md)): time-shuffled EMG decodes to one confident real word after the LM / lexicon rescoring (245 of 246 non-gated null outputs are one word). So the sentence-level guards are refused (19 and 20 / 300 null commits, allowed 15), and the certified prefix guard commits on 6.2 % of the null test inputs.
- **Done when:** a pre-registered no-signal gate that does not use the language side (for example a minimum word count, a decoded-words-per-second check against the user's calibration range, or an acoustic-only evidence score) makes the sentence-level guard pass all controls and keeps the prefix guard's evaluation null-commit rate at or below 5 %, on the same split; v0.1 and proposed v0.2 values reported.
- **Result (2026-11-19):** [results](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md). Pre-registration `f63da8a`, code `3a0572b`, results `a93aa50`. Gate (decoder argmax path only): greedy CTC key emissions >= 15 and 1.84 <= keys/s <= 17.28, fitted by a fixed rule on the 765-item calibration tuning part; it gates 0 % of time-shuffled tuning windows and 2.2 % of real test windows. All arms certified, safe, non-vacuous, all controls pass (calibrate input-level null 0 / 300; test time-shuffled and zero EMG 0 / 1,221): sentence S v0.1 **4.10 [1.99, 6.60]**, learned SL v0.1 5.08 [2.67, 7.96], prefix X proposed v0.2 4.25 [2.69, 6.30] (P11-11 null 6.2 % -> 0 %); no-BCI 3.09; none clearly above. Gaps 104 and 102 closed. No card (intended-text target): new gap 105 = P11-13.

#### P11-13 Intended-text scoring for the emg2qwerty track
- **Gap:** 105 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-12). Follow-up of P11-12, P6-02.
- **Status:** `done` (2026-11-19).
- **Depends on:** P11-12 (done); `fidetype.benchmark.scorecard` (submission v0.2); CPU.
- **Source:** P11-12 ([results](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md)): the certified EMG guards commit the intended text (Backspace applied), but the emg2qwerty track scorer compares commits to the raw key sequence. So the first non-vacuous certified EMG safe WPM (4.10 v0.1) has no score card and no leaderboard row.
- **Done when:** the emg2qwerty track (or a declared variant) can score an `intended` target (truth = key sequence with Backspace applied, the P11-11 `resolve` rule) in `fidetype.benchmark`, with tests; the P11-12 arm S gets a declared-subset card with a rerun recipe (code_ref); `python -m fidetype.benchmark.leaderboard --check` passes.
- **Result (2026-11-19):** [results](../../experiments/2026-11-20-p11-13-intended-text-cards/results.md). Code `698bbe8`, cards `ca73b5c`. Manifest field `target` (emg2qwerty only): `raw_keys` (default, `raw-keys/1`; old cards rescore equal) or `intended_text` (`intended-text/1`: Backspace applied by `registry.keycodes_to_intended_text`, tested equal to the P11-11 `resolve`; truth, outputs and the no-BCI reference all use the target text). Cards declare their target; the leaderboard shows each target in its own table with its own no-BCI row. Declared-subset cards (8 users, 1,221 prompts): arm S certified safe WPM v0.1 **4.10 [1.99, 6.56]** vs no-BCI 3.09; arm SL 5.08 [2.54, 7.95]; controls pass. Same value, commits and words as P11-12; CI differs only by cluster label order. Gap 105 closed.

#### P11-14 Guard confidence for the in-beam LM decoder
- **Gap:** 123 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P11-07). Follow-up of P11-07, P11-12.
- **Status:** `done` (2026-11-20).
- **Depends on:** P11-07 (done); P11-12 (done); CPU.
- **Source:** P11-07 ([results](../../experiments/2026-11-20-p11-07-emg-beam-lm/results.md)): with the in-beam LM decoder the top-1 intended text is right more often (32.4 % vs 24.0 %), but the certified safe WPM is lower (arm S 3.37 vs 4.10; SL 3.16 vs 5.08; error among commits 0.28 vs 0.21). The fused n-best is confident on wrong texts too.
- **Done when:** a pre-registered confidence for the in-beam decoder (for example an n-best temperature or LM-weight split, acoustic-only features, or a learned score with beam features) gives a certified, non-vacuous safe WPM v0.1 at least the P11-12 value on the same split, with the same gate and controls; or the result states with numbers why not.
- **Result (2026-11-20):** [results](../../experiments/2026-11-20-p11-14-emg-lm-confidence/results.md). Pre-registration `39f6432`, code + amendment 1 `a3d50eb`, card script `659616f`, results `db96a4e`, leaderboard `ecd3773`. Same split, gate, LTT and controls. Six primary candidates ({own n-best posterior P, acoustic-only posterior A, learned score L} x {decoder F, FL}); selection on the 765 calibration tuning items only chose **L-FL**. Certified safe WPM v0.1 **6.80 [4.49, 9.63]** (285 commits, 52 wrong = 0.043; controls 0 / 0 / 0 of 300 and 0 / 1,221 time-shuffled and zero EMG), above P11-12 S 4.10 and SL 5.08, and above P11-07 S 3.37 (reproduced exactly); the first EMG value with the CI above no-BCI 3.09 (correction 2026-11-21, P11-17: this CI holds for one calibration draw; with the calibration draw counted the value is 5.00 [0.00, 9.55], above 3.09 on average, not reliably; [results](../../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md)). The gain comes from the fused posterior over a wider competitor set (beam + no-LM 64-best; test AUROC 0.88 vs 0.81) and the LM log-prob per character; the acoustic-only posterior fails (AUROC 0.60, arm A 0.43). New intended_text card (scorer 6.80 [4.36, 9.65]). Gap 123 closed. Follow-ups: [P11-15](#p11-15-latency-cost-of-the-p11-14-confidence) (gap 125), [P11-16](#p11-16-p11-14-confidence-signals-for-prefix-commits) (gap 126).

#### P11-15 Latency cost of the P11-14 confidence
- **Gap:** 125 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P11-14). Follow-up of P11-14, P3-12.
- **Status:** `todo`.
- **Depends on:** P11-14 (done); P3-12 (gap 122); CPU.
- **Source:** P11-14 ([results](../../experiments/2026-11-20-p11-14-emg-lm-confidence/results.md)): the learned confidence L-FL needs a second beam (no LM, beam 64) and an exact CTC re-scoring of about 70 key sequences per window. The offline decision time with a memoised decode is p50 25 ms, p95 65 ms; the end-of-window cost of the second beam and the re-scoring was not measured.
- **Done when:** the end-of-window cost of the L-FL confidence is measured on the 1,221 evaluation windows (CPU, class `timing`), and a pre-registered cheaper competitor set (for example the in-beam beam at a larger width only, or the no-LM beam run in streaming form) is tested for the same certified value (within the CI) under the P3-12 50 ms rule; or the result states with numbers why not.

#### P11-16 P11-14 confidence signals for prefix commits
- **Gap:** 126 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P11-14). Follow-up of P11-14, P11-12.
- **Status:** `done` (2026-11-21; plan `ded01cf` before any number, code and tests `0575c8a`, results `82a96bc` + `0d0107c`, [results](../../experiments/2026-11-21-p11-16-emg-prefix-confidence/results.md)). Gap 126 closed. Primary arm LX-FL (learned prefix score from the P11-14 signals, FL decoder, certified with `ltt_prefix_threshold` outside `calibrate`): **proposed v0.2** 9.47 [6.97, 12.75] with one calibration (671 commits, 592 prefix, 46 wrong); adopted v0.1 only 2.60 [1.35, 4.27]. Calibration-inclusive (40 draws, proposed v0.2): 7.18 [0.00, 12.13], "above, but inside the combined interval" (33 certified, 7 above alpha: draws 7, 19, 21, 32, 35, 36, 39 with 62-69 wrong). BX-FL 6.62 [4.58, 9.12]; LS-FL 7.00. H1, H2, H3 pass (vs arm X 4.25 and L-FL 6.80); all controls pass; C0a, C0b, z0 pass. LX-FL beats L-FL in 32 / 40 same draws (mean +2.18). safe-wpm/0.2 is a proposal: the proposed v0.2 values are not headlines. No score card now; if the user adopts v0.2, a v0.2 card + rerun recipe for EMG LX-FL follows.
- **Depends on:** P11-14 (done); safe-wpm/0.2 (proposed, P14-26); CPU.
- **Source:** P11-14 ([results](../../experiments/2026-11-20-p11-14-emg-lm-confidence/results.md)): the wide-set fused posterior `p_fU` and the LM log-prob per character carry the confidence gain for sentence commits. Word-prefix commits (P11-12 arm X, proposed v0.2 4.25) still use the built-in learned prefix score on the old decoder.
- **Done when:** a pre-registered prefix guard on the in-beam decoder uses the P11-14 signals (per prefix: the wide-set fused mass of the prefix and the LM per character) and reports a certified proposed-v0.2 value with the P11-12 controls, compared with arm X (4.25) and with L-FL (6.80 v0.1); or the result states with numbers why not.
- **Follow-ups:** gap 165 = [P5-35](#p5-35-native-calibrate-path-for-external-per-prefix-scores) (native `calibrate` path for external per-prefix scores); gap 166 = [P11-21](#p11-21-calibration-inclusive-lower-end-above-309-for-the-lx-fl-prefix-guard) (calibration-inclusive lower end above 3.09 for the LX-FL prefix guard).

#### P11-17 Calibration-inclusive safe WPM interval for the EMG P11-14 L-FL guard
- **Gap:** 133 of the [open-gap list](open-gaps.md) (added 2026-11-20 after P15-29). Follow-up of P11-14, P15-29.
- **Status:** `done` (2026-11-21; plan `7922ecf` before any number, code and tests `eecbac8`, results `a0993be`, [results](../../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md)). K = 40 calibration draws x user-cluster bootstrap: **5.00 [0.00, 9.55]** against no-BCI 3.09 (P11-14 with one calibration: 6.80 [4.49, 9.63]). Pre-registered verdict: "above, but inside the combined interval" (mean above 3.09, lower end not). 9 / 40 draws (22.5 %) are above alpha on the test set (62-76 wrong commits, rate 0.051-0.062; the draws with the most commits, 301-339) and earn 0 by the credit rule; LTT allows at most delta = 10 %. 31 certified draws: mean 6.46, range 1.14-7.27. All null controls pass in every draw. Between-draw SD 2.94, within-draw SD 1.19. Library `calibration_draw_interval`: 5.00 [0.00, 7.84]. Exploratory: above-alpha draws keep their value 6.63 [1.87, 9.88]; certified only 6.46 [1.42, 9.74]; none clears 3.09. X4 code check exact (z0 = P11-14: 285 commits, 52 wrong, 6.8031). Public wording changed (README, overview, north star, index, safe WPM write-up, docs/safe-wpm.md 6b). The card `emg2qwerty__p11-14-intended-lfl-subset8__guard` stays unchanged (valid single-calibration value under v0.1). Follow-ups: [P11-18](#p11-18-why-225--of-the-emg-calibration-draws-are-above-alpha) (gap 158), [P11-19](#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci) (gap 159).
- **Depends on:** P11-14 (done); P15-29 method (done; `fidetype.benchmark.safe_wpm.calibration_draw_interval`); CPU.
- **Source:** P11-14 ([results](../../experiments/2026-11-20-p11-14-emg-lm-confidence/results.md)) gives the L-FL guard a certified safe WPM v0.1 of 6.80 [4.49, 9.63]. This CI resamples trials with the decisions fixed. P15-29 showed on T15 that calibration-draw variation can be larger than the trial variation (ratio 4.1). P15-29 measured T15 and T12 only.
- **Done when:** a pre-registered run applies `calibration_draw_interval` to the P11-14 L-FL guard (same split, gate, LTT and controls; K stated in advance) and reports the calibration-inclusive interval against the EMG no-BCI reference 3.09.
- **Note (2026-11-21, P11-18, results `0a75695`):** limit (b) confirmed: the bootstrap draws over-state the failures (9 / 40 above alpha vs 3 / 40 with partition-only draws). Partition-only interval 5.65 [0.00, 9.45]. The EMG public wording does not change.

#### P11-18 Why 22.5 % of the EMG calibration draws are above alpha
- **Gap:** 158 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-17). Follow-up of P11-17.
- **Status:** `done` (2026-11-21; plan `6ce4245` before any number, code and synthetic tests `7537199`, launcher fix `b70aac7`, results `0a75695`, [results](../../experiments/2026-11-21-p11-18-emg-above-alpha/results.md)). Gap 158 closed. Partition-only arm P (40 draws, val -> test): 3 / 40 above alpha (7.5 %, inside delta), all three at 62 / 1,221 wrong. Interval **5.65 [0.00, 9.45]** vs 3.09: "above, but inside the combined interval" (library 5.65 [0.00, 7.76]; V-a 6.19 [2.62, 9.61]; V-b 6.10 [2.56, 9.51]). Pooled val + test arm E (no session shift): 0 / 40 above alpha. P11-17 bootstrap: 9 / 40. Pre-registered verdict: "partly duplicates" (Fisher 9 / 40 vs 3 / 40, p = 0.057). Session shift present: optimism gap arm P +0.0126 vs arm E -0.0016 (Welch p = 3.6e-10). 0 significant exceedances (consistent with test-rate noise). X4 reproduction exact. Between-draw SD 1.98, within 1.26. Follow-up: gap 164 = [P11-20](#p11-20-shift-robust-calibration-for-the-emg-l-fl-guard).
- **Depends on:** P11-17 (done; `experiments/2026-11-21-p11-17-emg-calibration-ci/run.py`); CPU.
- **Source:** P11-17 ([results](../../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md)): 9 of 40 calibration draws (22.5 %) of the L-FL guard are above alpha on the test set. LTT allows at most delta = 10 %. Three causes can add up: bootstrap duplicates in the resampled LTT part (459 entries, about 290 distinct prompts), sampling noise of the test rate (SD about 0.006 near 0.05 with 1,221 prompts), and the val / test session shift. On T15 (P15-29) only 2 / 40 draws failed.
- **Done when:** a pre-registered run of the L-FL guard with K >= 40 partition-only draws (new splits of the 1,224 calibration prompts, no resampling) reports the above-alpha fraction and the calibration-inclusive interval against 3.09, and says whether the excess over delta comes from bootstrap duplicates in the LTT part or from test-rate noise plus the val / test session shift.

#### P11-19 Lower-variance EMG L-FL guard with a calibration-inclusive lower end above no-BCI
- **Gap:** 159 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-17). Follow-up of P11-17, P15-37, P15-34.
- **Status:** `done` (2026-11-22). Gap 159 closed. (plan `c71c9bc`, code `1a281e6`, amendment 1 `445c714` + code `fca492e`, amendment 2 + code `c3df8ad`, results `749f192`, [results](../../experiments/2026-11-21-p11-19-multi-split/results.md)): primary arm BX3 (3 split guards per draw, partition-only draws, P11-23 L-FL margin alpha'' 0.0314, each at delta / 3 = Bonferroni / P15-37 rule B; deploy the guard with the highest in-sample safe WPM, on calibration data only). Calibration-inclusive safe WPM v0.1 5.90 [3.45, 8.89] vs no-BCI 3.09: the lower end is above by 0.36 (narrow; normal approximation [3.10, 8.70]). 0 / 40 draws above alpha; C-null 0 commits. Whole-sentence commits, so v0.1 = v0.2 here. Honest note: the done-when names BMED-3 or AND arms in its parenthesis. The median arm BD3 gives 5.19 [2.90, 8.19] and AND (AN3) 4.37 [2.17, 7.28]; both are NOT above 3.09. BX3 is the pre-registered primary, a Bonferroni + selection rule of P15-37, chosen on calibration data only. The why-not branch is also met: floor F_w BX3 3.35 (S2 3.05); a normal lower end of 3.09 needs 7.9 users (8 exist) and 1,182 calibration prompts (1,224 exist). Safety cost: BX3 test rate mean 0.028, max 0.0434; 13 / 40 draws above 0.0314, none above 0.05. It holds under assumption (A2), on 8 users and one test set; the interval method (safe-wpm.md 6b) is still proposed. Disclosed: two amendments before any phase-2 number; two wrong header times; a smoke run before the code commit (X01 only). CPU run 21:35 -> 01:07 (3.5 h, 2 workers x 1 thread).
- **Follow-ups:** gap 183 = [P11-28](#p11-28-safety-headroom-of-the-emg-bx3-guard) (BX3 headroom, low priority). Gap 180 = [P11-27](#p11-27-native-n-best-score-differences-in-the-p11-20--p11-23-analyser-memos) got new evidence.
- **Depends on:** P11-17 (done); the P15-37 result (gap 141; multi-split method); P15-34 (done; safety-margin guard); CPU.
- **Source:** P11-17 ([results](../../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md)): 5.00 [0.00, 9.55]; between-draw SD 2.94 against within-draw 1.19. EMG shows the same calibration-variance problem as T15 (gaps 132, 141).
- **Done when:** a pre-registered run applies the P15-37 multi-split method (BMED-3 or AND arms, chosen on calibration data only) or a safety-margin guard (P15-34) to EMG L-FL and reports a calibration-inclusive interval whose lower end is above 3.09, or numbers show why that is not reachable.
- **Evidence (2026-11-21, P15-37, results `105c5d0`):** on T15 the guarantee-keeping multi-split rules (AND, Bonferroni + selection) do not lift the calibration-inclusive lower end (primary BMED-3 4.73 [2.60, 6.24]; between-draw SD only 4-15 % lower). This item stays open: EMG differs, because its zero draws come from above-alpha draws (9 / 40). Gap 158 = [P11-18](#p11-18-why-225--of-the-emg-calibration-draws-are-above-alpha) diagnoses that first.
- **Evidence (2026-11-21, P11-18, results `0a75695`):** the val / test session shift is a separate failure source (optimism gap arm P +0.0126 vs pooled arm E -0.0016, Welch p = 3.6e-10). Lower-variance methods do not remove it. The shift part is gap 164 = [P11-20](#p11-20-shift-robust-calibration-for-the-emg-l-fl-guard).
- **Note (2026-11-21, P11-20, results `8cbd7b7`):** with the shift margin (LTT at alpha' 0.0455) no EMG draw earns 0. The calibration-inclusive lower end is 2.62 < 3.09 (6.13 [2.62, 9.47]). The within-draw user-cluster spread and one low-commit draw (2.25) limit it. This item stays open.
- **Note (2026-11-21, P11-21, results `ecbc7b1`):** the LX-FL prefix guard (PROPOSED v0.2, partition-only draws, LX shift margin m_LX 0.0288) reaches 5.67 [3.43, 8.26] > 3.09 (gap 166 closed). This item is about the L-FL guard under the adopted v0.1, so it stays open.

#### P11-20 Shift-robust calibration for the EMG L-FL guard
- **Gap:** 164 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-18). Follow-up of P11-18, P11-17.
- **Status:** `done` (2026-11-21; plan `20b5993` before any number, code `d3511df`, results `8cbd7b7`, [results](../../experiments/2026-11-21-p11-20-emg-shift-robust/results.md)). Gap 164 closed. Margin m from the P11-01 personal-val sessions a -> b only (never track val / test): m = 0.0045, LTT at alpha' = 0.0455; the guarantee holds under the stated bounded-shift assumption (A). Arm S (40 partition-only draws, same partitions as P11-18): 0 / 40 above alpha on test (P11-18: 3 / 40); pre-registered conclusions "margin removes the excess" and "(A) not contradicted on test" (mean test rate 0.0331). McNemar vs P11-18 p = 0.25 (not significant); optimism gap still +0.0126. Interval **6.13 [2.62, 9.47]** vs no-BCI 3.09: "above, but inside the combined interval" (library 6.13 [2.85, 7.76]). No draw earns 0; the lower end is now limited by the user-cluster spread and one low-commit draw (2.25). Two-step gap a -> track val -0.0044 (the shift changes by session). Secondary K = 80: 8 / 80 above alpha; Fisher 9 / 40 vs 8 / 80 p = 0.060, so "partly duplicates" is not firm (reasons in results.md). Checks C1, C2, X5 pass. The EMG public wording does not change.
- **Depends on:** P11-18 (done; `experiments/2026-11-21-p11-18-emg-above-alpha/run.py`); CPU.
- **Source:** P11-18 ([results](../../experiments/2026-11-21-p11-18-emg-above-alpha/results.md)): on a new session the wrong-commit rate is about 1.3 points above the LTT in-sample rate (optimism gap arm P +0.0126 vs pooled arm E -0.0016, Welch p = 3.6e-10). 3 / 40 partition-only draws are above alpha; 0 / 40 without the shift. The "partly duplicates" verdict is not firm at K = 40 (Fisher p = 0.057).
- **Done when:** a pre-registered run tests a shift-robust calibration for the L-FL guard (for example a tighter alpha, a margin from the val / test gap, or calibration that includes data from a second session) and reports the above-alpha fraction on test with 40 partition-only draws and the calibration-inclusive interval against 3.09. Secondary: K >= 80 arm P draws to make the "partly duplicates" verdict firm (Fisher p < 0.05), or numbers say why not.
- **Follow-ups:** gap 169 = [P11-22](#p11-22-firm-duplicates-verdict-for-the-emg-l-fl-calibration-draws) (firm "duplicates" verdict, low priority); gap 170 = [P11-23](#p11-23-robustness-of-the-emg-shift-margin-across-session-steps) (shift margin across session steps).

#### P11-21 Calibration-inclusive lower end above 3.09 for the LX-FL prefix guard
- **Gap:** 166 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-16). Follow-up of P11-16, P11-18, P11-19.
- **Status:** `done` (2026-11-21; plan `95b1a91` before any number, code `beac437`, amendment 1 + code `99b7eb6`, analysis fix `fef0abb`, results `ecbc7b1`, [results](../../experiments/2026-11-21-p11-21-lx-margin/results.md)). Gap 166 closed. EMG LX-FL prefix guard with partition-only draws and an LX-specific shift margin (m_LX 0.0288, alpha_LX 0.0212). Calibration-inclusive proposed v0.2 safe WPM **5.67 [3.43, 8.26]** vs no-BCI 3.09: "clearly above after calibration uncertainty", the first EMG lower end above 3.09. 0 / 40 draws above alpha, all certified, null controls 0. Narrow: the lower end clears 3.09 by 0.34, and one draw is 2.96. LX-T (L-FL margin) 7.21 [4.78, 10.43]. LX-P (no margin) 8.80 [4.89, 12.26], 1 / 40 above alpha, fragile. H3: LX-P 1 / 40 vs P11-16 7 / 40, Fisher p = 0.028. It holds only under the PROPOSED safe-wpm v0.2 (the user decides adoption) and under assumption (A2). Disclosed deviation: check X2 failed (203 / 2,442 session a / b windows had native n-best scores up to 8e-5 off the P11-20 / P11-23 memo); Amendment 1 replaced it with the fresh-decode check X2' before any margin or arm number existed, and X2' passes. Some stage-1 log lines had been seen, and the amendment header says 18:20 but it was written at about 18:08; results.md states all of this. The public EMG wording ("above on average, not reliably") does not change; that is a user decision.
- **Follow-ups:** gap 180 = [P11-27](#p11-27-native-n-best-score-differences-in-the-p11-20--p11-23-analyser-memos) (memo score differences; low priority). Gap 159 = P11-19 stays open.
- **Depends on:** P11-16 (done); gap 159 methods; the user decision on safe-wpm/0.2 (for headline use only); CPU.
- **Source:** P11-16 ([results](../../experiments/2026-11-21-p11-16-emg-prefix-confidence/results.md)): calibration-inclusive proposed v0.2 7.18 [0.00, 12.13]; 7 / 40 draws above alpha earn 0; between-draw SD 3.47 against within-draw 1.24.
- **Done when:** a pre-registered run (for example partition-only draws, a margin below alpha, or gap 159 methods) reports the calibration-inclusive interval against 3.09 for the prefix guard: lower end above 3.09, or numbers say why not. Headline use depends on the v0.2 decision.

#### P11-22 Firm duplicates verdict for the EMG L-FL calibration draws
- **Gap:** 169 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-20). Follow-up of P11-20, P11-18, P11-17.
- **Status:** `done` 2026-12-16 ([b201b7f6](../../experiments/2026-11-21-p11-20-emg-shift-robust/bootstrap-sensitivity.md)). Numerical alternative. Published aggregates cannot refit guards. With 9/40 versus 8/80 fixed, at least 8 of 40 added draws must exceed alpha for Fisher p < 0.05 (70.64% conditional chance at q = 0.225). All three parts were resampled. No draws were added and the duplicates verdict remains inconclusive. Low priority.
- **Depends on:** P11-20 (done; `experiments/2026-11-21-p11-20-emg-shift-robust/run.py`); P11-17 bootstrap draws; CPU.
- **Source:** P11-20 ([results](../../experiments/2026-11-21-p11-20-emg-shift-robust/results.md)): K = 80 partition-only draws give 8 / 80 above alpha (exactly delta); one-sided Fisher 9 / 40 (P11-17 bootstrap) vs 8 / 80, p = 0.060, so "partly duplicates" is not firm. The fixed 40-draw bootstrap side limits the power: with 18 / 80 bootstrap draws (same rate) p would be 0.026.
- **Done when:** a pre-registered run adds >= 40 P11-17-style bootstrap draws (K_B >= 80) and tests bootstrap vs the 80 partition-only draws with a one-sided Fisher test (p < 0.05 = firm "duplicates"), or numbers say why not.

#### P11-23 Robustness of the EMG shift margin across session steps
- **Gap:** 170 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-20). Follow-up of P11-20.
- **Status:** `done` (2026-11-21; plan `a03b20c` before any number, code `75e9689`, results `8c2298a`, [results](../../experiments/2026-11-21-p11-23-shift-margin-steps/results.md)). Gap 170 closed. Check X6 passes (40 / 40 draws reproduce P11-20). m2 = 0.0185 (upper 95 % bound over users, worse direction a -> b; b -> a is -0.0018), so alpha'' = 0.0314. Spread verdict: "the one-step margin of P11-20 under-states the spread". Arm S2: 0 / 40 test draws above alpha, so "the margin removes the excess" and "(A2) is not contradicted on test". Interval 5.47 [2.44, 8.77] vs no-BCI 3.09: "above, but inside the combined interval". The EMG public wording does not change. The cost: commits 245 -> 206, safe WPM 6.13 -> 5.47.
- **Follow-ups:** gap 173 = [P11-24](#p11-24-tell-the-two-emg-shift-margins-apart-on-held-out-users-or-new-sessions) (tell the two margins apart on held-out users or new sessions).
- **Depends on:** P11-20 (done); P11-01 sessions outside track val / test; CPU.
- **Source:** P11-20 ([results](../../experiments/2026-11-21-p11-20-emg-shift-robust/results.md)): m = 0.0045 comes from one session step per user (sessions a -> b, the checkpoint-selection sessions of the personal models). The two-step gap a -> track val is -0.0044, so the step size changes between sessions (results limits a, b).
- **Done when:** a pre-registered run estimates m from several session steps per user (for example train-session pairs that the personal models do not use, or a -> b plus leave-one-user-out), reports the spread of the step sizes, and re-checks the arm S above-alpha fraction on test with a margin rule that covers that spread (for example an upper quantile).

#### P11-24 Tell the two EMG shift margins apart on held-out users or new sessions
- **Gap:** 173 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-23). Follow-up of P11-23, P11-20.
- **Status:** `todo`. May be externally limited by data (held-out users or new sessions outside the current track val / test).
- **Depends on:** P11-23 (done; `experiments/2026-11-21-p11-23-shift-margin-steps/run.py`); held-out-user or new-session EMG data; CPU.
- **Source:** P11-23 ([results](../../experiments/2026-11-21-p11-23-shift-margin-steps/results.md)): on the current test set both margins (m = 0.0045 of P11-20 and m2 = 0.0185 of P11-23) give 0 / 40 draws above alpha, so this test cannot show that the larger margin is needed.
- **Done when:** a held-out-user or new-session check of (A2) is pre-registered and run, and it reports which margin keeps the test error at or below alpha.

#### P11-25 Revisit the P11-08 decoder target framing
- **Gap:** 178 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-10). Follow-up of P11-10, P11-08.
- **Status:** `done` (2026-11-21). Gap 178 closed. The [matched-target rule](frontier-decoder-quality.md#matched-emg-decoder-target-p11-25-2026-11-21) has two bars: Bar 1 compares only with the published number of the same condition (no LM + 100 ms lookahead 11.28 %; LM + 100 ms lookahead 6.95 %; no published number for a causal decoder); Bar 2 is the usability line (CER at or below about 10 %). Our numbers: P11-01 15.09 % (no LM, causal), P11-07 10.10 % (LM, causal); no matched number exists yet. P11-08 done-when and gap 88 restated; P11-07 results got a correction note (H2 compared a with-LM CER with 11.28 %).
- **Depends on:** P11-10 (done); text only (no compute).
- **Source:** P11-10 (2026-11-21, commit `70807b0`, [source](../sources/emg2qwerty.md)): 11.28 % (Table 3, p. 9) is a no-LM number, and the paper's model has 100 ms future context in training. Any with-LM decoder must compare with 6.95 %. The paper calls about 10 % CER or less usable; this line should be a criterion.
- **Done when:** P11-08 and gap 88 state the matched target (no-LM vs LM, lookahead) and the usability criterion, and the frontier pages agree.

#### P11-26 Check the CTRL-labs 2024 generic neuromotor paper
- **Gap:** 179 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-10). Follow-up of P11-10.
- **Status:** `done` (2026-11-22). Gap 179 closed. (commit `aab52bd`, [source](../sources/generic-neuromotor-interface.md)): the CTRL-labs generic neuromotor interface paper is ingested (Kaifosh, Reardon & CTRL-labs, Nature 645, 702-711, 2025; paper CC BY-NC-ND 4.0; the 2024 bioRxiv preprint was not read: HTTP 429). Verdict: confusion confirmed. Brain2Qwerty v2 (p. 10) cites emg2qwerty (Sivakumar et al., 2024) for "a causal Conformer with low-latency to decode handwriting". That model is the CTRL-labs 15-layer causal Conformer (past-only local attention, FastEmit; Methods, PDF pp. 15-16). emg2qwerty uses a TDS ConvNet for typing. Contradiction notes updated on 4 pages. New licence contradiction recorded: the paper says data / code CC BY-NC-SA 4.0, the repo says CC BY-NC 4.0 (both non-commercial). No new gap.
- **Depends on:** P11-10 (done); the paper (bioRxiv 10.1101/2024.02.23.581779).
- **Source:** P11-10 (2026-11-21, commit `70807b0`, [source](../sources/emg2qwerty.md)): the contradiction notes record that Brain2Qwerty v2 calls the emg2qwerty model a "causal Conformer", but the emg2qwerty paper uses a TDS ConvNet with 100 ms future context in training. Brain2Qwerty v2 may have confused emg2qwerty with the CTRL-labs 2024 generic neuromotor paper (bioRxiv 10.1101/2024.02.23.581779).
- **Done when:** that paper is ingested or checked, and the contradiction notes are updated.

#### P11-27 Native n-best score differences in the P11-20 / P11-23 analyser memos
- **Gap:** 180 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P11-21). Follow-up of P11-21, P11-20, P11-23.
- **Status:** `done` (2026-12-16) ([47235dad](../../experiments/2026-12-16-p11-27-memo/results.md) at 22:00:15 PST). Guard renormalization, float32 rounding and the first writer of a shared cache key explain all 203/2,442 X2 window mismatches (1,043/11,689 ranks, zero residual). Independent replay and 10 tests passed. Native scores only. No downstream decision claim. Low priority.
- **Depends on:** P11-21 (done; `experiments/2026-11-21-p11-21-lx-margin/x2_fresh.py`); the P11-20 / P11-23 analyser memos; CPU.
- **Source:** P11-21 (2026-11-21, results `ecbc7b1`, [results](../../experiments/2026-11-21-p11-21-lx-margin/results.md)): check X2 found 203 of 2,442 session a / b windows whose native n-best scores in the P11-20 / P11-23 analyser memos differ by up to 8e-5 from fresh decodes (fresh decodes match under both the current code and the P11-20 code snapshot `d3511df`). The cause was unknown then.
- **Done when:** the cause is found, or the memos are rebuilt and the P11-20 / P11-23 draws are shown to be unchanged.
- **Evidence (2026-11-22, P11-19, results `749f192`):** memo-vs-fresh differences also occur in track val / test windows and between processes (signals up to 3e-8, native scores up to 3.8e-5). They changed no action in check X1' (2 x 3 x 1,221 actions). The item remained open at that point.
- **Evidence (2026-11-22, P11-28, results `75ae30f`):** fresh decodes in different processes give L-model parameters that differ by about 1e-8 (at most 9.7e-9) between memo and fresh decode, so the model digests differ; check X5 shows no decision change (0 differing actions in 2 split guards). The item remained open at that point.

#### P11-28 Safety headroom of the EMG BX3 guard
- **Gap:** 183 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P11-19). Follow-up of P11-19.
- **Status:** `done` (2026-11-22). Gap 183 closed on its headroom branch. (plan `84d465f`, code `a8877bf`, amendment 1 `bf06ee9`, results `75ae30f`, [results](../../experiments/2026-11-22-p11-28-bx3-headroom/results.md)): verdict "BX3 safety holds with headroom". BX3: 0 / 80 draws above 0.05 (40 P11-19 + 40 new); the one-sided CP95 bound on P(rate > 0.05) is 0.0368 (0.072 with 40 draws); the 95 % upper bound on the 90th percentile is 0.0393, so the headroom is 0.0107 ("clear"). The new 40 draws alone: 0 / 40, max 0.0410, headroom 0.0090 (replicated). Value: new 40 draws 5.99 [3.52, 8.96], pooled 80 draws 5.95 [3.49, 8.92] vs no-BCI 3.09. 31 / 80 draws are above alpha'' 0.0314, so selection uses most of the m2 margin but none of the claim. No secondary rule (BXS, BX2, BD3, J1, AN3) gives more margin and keeps the value pass. Checks X1', X5 (amended), X4, X6 and C-null pass. Limits: one test set of 8 users (with the users reweighted, the worst draw is above 0.05 in about 5 % of the weight vectors); J = 4 and a lower `commit_p` floor were not run (reasons in the plan). Disclosed: amendment 1 (X5 model digest descriptive, because the L-model parameters differ by about 1e-8, gap 180; all decisions equal) came before any phase-2 number; the amendment header time is wrong (says 10:25, written about 10:20); no real-data smoke run before the code commit. CPU only; chain 2 10:21:24-12:53:28.
- **Follow-ups:** gap 193 = [P11-29](#p11-29-bx3-safety-headroom-on-a-new-session-or-test-set) (BX3 headroom on a new session or test set, low priority). Gap 180 = [P11-27](#p11-27-native-n-best-score-differences-in-the-p11-20--p11-23-analyser-memos) got new evidence.
- **Depends on:** P11-19 (done; `experiments/2026-11-21-p11-19-multi-split/run.py`); more draws or a new session; CPU. Low priority.
- **Source:** P11-19 (2026-11-22, results `749f192`, [results](../../experiments/2026-11-21-p11-19-multi-split/results.md)): BX3 has the highest test rate of the arms (mean 0.028, max 0.0434); 13 / 40 draws are above the margin level 0.0314 on test, none above 0.05.
- **Done when:** a pre-registered check with more draws or a new session reports the BX3 test-rate headroom against 0.05, or shows whether J = 2 / 4 or a lower `commit_p` grid floor keeps the pass with more margin; or numbers say why not.

#### P11-29 BX3 safety headroom on a new session or test set
- **Gap:** 193 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P11-28). Follow-up of P11-28, P11-24.
- **Status:** `done` 2026-12-16 ([847bdfe3](../../experiments/2026-11-22-p11-28-bx3-headroom/results.md)). Numerical alternative. All 1,135 sessions in the frozen BX3 split were used for training, selection, calibration or evaluation. No fresh test remains in that split. No new headroom estimate. P11-15 latency remains open. Low priority.
- **Serves:** research labs.
- **Depends on:** P11-28 (done); a new emg2qwerty session or test users outside the current split (may be limited by data); CPU. Low priority.
- **Source:** P11-28 (2026-11-22, results `75ae30f`, [results](../../experiments/2026-11-22-p11-28-bx3-headroom/results.md)): 0 / 80 draws above 0.05, headroom 0.0107, but all draws share one test set of 8 users. With the users reweighted, the worst draw is above 0.05 in about 5 % of the weight vectors. 31 / 80 draws are above alpha'' 0.0314.
- **Done when:** a pre-registered check on a new session or a new test set reports the BX3 exceedance count above 0.05, its CP95 bound and the headroom at the delta-quantile; or numbers say why not (for example, no usable new data).

#### P11-30 Timing-leak check of the M1 async MEG decoder
- **Gap:** 269 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of M1-09, P6-15.
- **Status:** `todo`.
- **Priority:** medium (user approved 2026-11-28).
- **Serves:** research labs.
- **Depends on:** the M1 async ConvCTC recipe and the local SpanishBCBL cache; P6-15 (the timing-only null); CPU or the local GPU.
- **Source:** Ingest of Jayalath & Parker Jones 2026 (85af4ee, [source](../sources/jayalath-timing-shortcuts.md)): overlapping windows can leak word timing, so a decoder can score well with no brain information. M1-09 trains the async decoder with key times as auxiliary-loss labels; inference gets only the MEG segment. The training labels may still teach a timing shortcut. User approved 2026-11-28 (priority medium).
- **Done when:** a timing-only null run on the M1 async decoder is reported.

## Publications (no deadline)
Added 2026-11-13 (user decision). Review and publishing run on outside timelines. The user expects them to take 50 to 60 times longer than planned. So the papers are a separate track, **PUB**.
- PUB has no due date. It never counts as late. It is not part of the M1–M7 target or of any phase window.
- No phase waits on PUB. Papers are not exit criteria of any phase.
- Research results go to `experiments/` and the wiki first. Papers draw on them later.
- Value-first link (2026-11-15): [P14-08](#p14-08-results-write-ups) writes public result pages that papers may cite. It adds no paper deadline.
- Tracker: milestone `PUB` (Paper 1 tasks M3-03 … M3-26, Paper 2 M4-04 and M4-05, spec / benchmark paper P11-04 and P11-05; ids unchanged).

## P12. Beyond text: intent and control (added 2026-11-11)
**Goal:** the standard and the trust layer cover all neural input, not only text. Text entry stays first. This phase comes after the text work and does not change its priority.

**Scope (user decision, 2026-11-11):**
| Output | Examples | Trust behaviour |
|---|---|---|
| **Discrete intent** | Clicks, selections; commands for a wheelchair, a robot arm, a smart home | COMMIT / OFFER / ABSTAIN, as for text. A wrong-commit limit per command class (a "stop" is safer than a "go") |
| **Continuous control** | 2D cursor movement (velocity or position) | Confidence-gated and rate-limited actuation: velocity scaling by confidence, a dead-man hold, a safe-stop when confidence or signal quality drops |
| **Decoded speech** | Phonemes, words, optional synthesis audio | Same as text for the token output |

### Design rule
- A **modality- and output-agnostic core** (stream header, frame, timing, provenance, `meta`) plus **output profiles**: *text* (today's NTS), *discrete intent*, *continuous control*.
- The text profile does not change. No field of spec v0.1 changes. A profile adds event kinds or conventions only, through FEPs.
- Spec v0.1 already has parts to build on: `vocab_type = "command"`, the `pointer` event (3.7) and the Apple BCI HID bridge sketch (6.5) ([spec](../../spec/neuraltextstream-v0.1.md)). A non-normative note in [spec section 10](../../spec/neuraltextstream-v0.1.md#10-open-questions) records the idea.
- Name: "NeuralTextStream" stays the name of the text profile. The name of the core (a sibling name or an umbrella name) is an open decision for the FEP.
- **Target interface:** [Apple BCI HID](../entities/apple-bci-hid.md) (BCIs as standard input devices: buttons, pointer). The P3 HID exporter grows into an intent and pointer bridge.

**Progress (2026-11-13):** deliverables 1 and 2 are drafted as [FEP-0003](../../spec/feps/0003-intent-events.md) with a reference intent trust layer, conformance profile `fep-0003` and a public-data evaluation. See [intent events](../concepts/intent-events.md).

### Deliverables
1. FEP: core + output profiles; mapping of the v0.1 `pointer` and `decision` events into the profiles.
2. Discrete-intent profile: command vocabularies (`intent.*` conventions, to define), a risk level per command class, COMMIT / OFFER / ABSTAIN for intents.
3. Continuous-control profile: pointer semantics with confidence; a trust policy for actuation (velocity scaling, dead-man hold, safe-stop, rate limits). A simulator test shows that the policy stops within a set time when confidence drops.
4. Speech profile notes (the token output reuses the text profile). (P12-04: Parked 2026-12-08 (D-33): breadth.)
5. Apple BCI HID mapping for intents and pointer, with a replay test. (P12-05: Parked 2026-12-08 (D-33): breadth.)
6. Evaluation data: **to survey**. Candidates to check: BCI Competition data sets (cursor and motor-imagery tasks), intracortical cursor and reach data on DANDI (for example the FALCON benchmark sets), BrainGate cursor data. This wiki has **not verified** their licences. Product work uses only CC0 / CC BY data ([licence rule](project-plan.md#licence-rule)).

### Exit criteria
- The profile FEP is accepted. The text profile passes the conformance kit unchanged.
- One discrete-intent replay and one cursor replay emit valid streams. The actuation policy passes its simulator safety tests.
- Tests with real assistive devices (wheelchair, robot arm) and users: **externally blocked** (hardware, ethics approval, volunteers).

### Open-gap items (added 2026-11-23)
#### P12-08 Certified accidental-click rate
- **Gap:** 211 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the frontier plan). Follow-up of P12-02, P12-06.
- **Status:** `externally_blocked`.
- **Serves:** research labs.
- **Depends on:** pre-registration `29c1dc9`; the user downloads the BrainGate drag-and-drop data by hand (Dryad doi:10.5061/dryad.98sf7m0v1, CC0, about 8.2 GB; a login is needed) into `C:\Users\<user>\bci-data\raw\braingate-dragdrop\`; CPU.
- **Source:** frontier plan (user "go", 2026-11-23), direction 5. Pre-registration `29c1dc9` ([plan](../../experiments/2026-11-23-certified-click-rate/plan.md); the plan said "proposed P12-07" (corrected to P12-08 on 2026-11-24), but P12-07 is already "tests with real assistive devices", so this item is P12-08). Public click decoders give no false-click rate and no bound.
- **Done when:** the pre-registered run reports H1 (the false-click rate stays at or below the stated alpha on held-out blocks) and H2 (bits per second at the same false-click rate against a fixed-threshold and a smoothing baseline), or numbers say why not.

#### P12-09 Guard for actions
- **Gap:** 530 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Safety phase (intent and control).
- **Status:** `in_progress` (2026-12-15). Commit `a0ce18d0` adds a draft, an offline scorer, a nonnormative action provenance note and a guide. Independent synthetic checks passed. Only listing metadata was verified on PhysioNet. No registration, real-data run or empirical result.
- **Priority:** medium.
- **Serves:** people who connect a BCI to an LLM agent; safety reviewers.
- **Depends on:** CPU; the EEG Motor Movement/Imagery data set (EEGMMI, public on PhysioNet; check the licence before use); the conformal toolkit. [P18-06](#p18-06-commands-and-cursor-under-a-no-false-action-guarantee) (parked) is the general wrong-action bound. This item is one experiment on the threat model only.
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 5). "Brain-prompt injection: route-safety audit for BCI-LLM agents", arXiv 2606.09315 (single author; not ingested; abstract page read by the scan). Attacks on a BCI-to-LLM-agent pipeline change the routed action, and EEG-side and text-side monitors miss them. Provenance plus confirmation blocks the tested attack classes. A split-conformal confirmation channel on EEGMMI (5,400 events, 60 subjects) gives FAR 0.000 at clean utility 0.150 for α = 0.005, and FAR 0.119 at utility 0.452 for α = 0.10. See also [Gorenshtein et al.](../sources/gorenshtein-agents-bci.md) and [intent events](../concepts/intent-events.md).
- **Done when:** on EEGMMI (CPU) our guard reproduces a false-accept against utility frontier for a confirmation channel; a provenance field for decoded actions is proposed (FEP draft or spec note); the guard docs state the threat model (benign noise or adversarial input); or numbers say why not. Keep it to one experiment.

**Effort:** 20–35 agent-days; about 8 h user review. **Depends on:** P1 1.0 RC, P2, P3, P5.

## P13. Public benchmark hub (added 2026-11-11)

**P13-03 (2026-12-08).** 0ffedd44 binds three scorecard output references to the scored files. Hosted submission with real truth and public delivery remain open.

**Goal:** "ImageNet for BCI text entry", later for all intent: a public, reproducible leaderboard. It **extends P6** and does not duplicate it. P6 builds the first leaderboard (tracks, NTS submissions, controls). P13 makes it a hub.

### Deliverables
| Part | Content | New compared with P6 |
|---|---|---|
| Datasets | Replay adapters for SpanishBCBL MEG (research-only), Brain-to-Text '25 (CC0), one EMG dataset (Toronto sEMG or KT-sEMG, commercially clean) | A versioned dataset registry; adapter hashes |
| Metrics | CER / WER, eWPM against no-BCI, wrong-commit rate | **Guarantee reporting:** each entry states its CRC / LTT bound (α, δ, method, number and scope of calibration items) and the measured wrong-commit rate on test |
| Controls | Shuffled input and zeros (null) input, required | Shown next to each score |
| Submission | NeuralTextStream files (Arrow or JSON Lines) | Submission by pull request; CI scores it |
| Site | Static site (GitHub Pages) | Per-track pages, history, a rerun command per entry |
| Later | Intent tracks after P12 (discrete intent, cursor) | Metrics to define (for example time to target, wrong-action rate). P13-04: Parked 2026-12-08 (D-33): breadth. |

### Exit criteria
- Three tracks (MEG, implant, EMG) with guarantee columns and controls. Every entry reruns from one command.
- CI scores a pull-request submission with no manual step.
- Outside datasets or outside tracks: **externally blocked**.

**Effort:** 10–20 agent-days; about 6 h user review. **Depends on:** P6, P4 replay adapters; P12 for intent tracks.
**P13-02 done (2026-12-08).** 94f34a7 completed guarantee reporting on the normal score command, offline benchmark hub and track pages. Independent review matched the 36 v0.2 hub rows to their cards and preserved 57 leaderboard entries. Each row reports the declared bound, calibration scope and count, measured marginal wrong-commit interval and control status or missing evidence. These displays do not verify calibration membership or confer certification. 07270238 resolved the offline build link to the engineering queue.

**Status (2026-11-18): P13-01 done** (design). [docs/hub-design.md](../../docs/hub-design.md), [summary and open questions](hub-design.md), [diagram 18](../diagrams/index.html). Versioned dataset registry `src/fidetype/benchmark/hub/datasets-0.1.json` (schema `fidetype.hub.dataset/0.1`) with entries for SpanishBCBL (MEG, research only), Brain-to-Text '25 (implant, CC0) and Toronto sEMG (EMG, CC BY 4.0; EMG choice decided: Q1); stdlib checker `python -m fidetype.benchmark.hub` + `tests/test_hub_registry.py`. Replay contract RA-1 … RA-10 over file / LSL / WebSocket (reuses the existing adapters), rerun recipe and levels (`rescore`, `replay`, `full`), versioning table, dataset governance, outlines for P13-02 and P13-03, seven questions for the user. **Decisions (2026-11-18, [design](../../docs/hub-design.md#decisions-2026-11-18)):** Q1 Toronto sEMG; Q2 private truth store for CC0 / CC BY tracks, maintainer scores research-only tracks (implementation P13-03); Q3 decoded text outside git (PR holds a pointer + SHA-256); Q4 research-only tracks in a separate marked section; Q5 `rescore`-only entries may rank, level shown; Q6 (user) yes, a project site from this repo (`tools/site/build.js`, manual-only `pages.yml`): built locally as P13-08, not published; Q7 founder signs now, second reviewer later.
- **P13-01 done when:** a design doc defines the registry schema (id, version, licence + research-only flag, citation, checksum / verify, download; no re-hosting), the replay contract for the three hub datasets, the rerun recipe, the versioning rules, the PR flow and guarantee reporting outlines and dataset governance; a registry file with the three hub datasets passes a checker test; a diagram is linked. Met 2026-11-18.

### Open-gap items (added 2026-11-18)
Follow-ups of P13-01. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P13-06 Hub command line and rerun recipe
- **Gap:** 78 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-01). Follow-up of P13-01.
- **Status:** `done` (2026-11-18, code `81df2af`, [design section 12](../../docs/hub-design.md#12-hub-command-line-and-rerun-recipes-p13-06)). Hub command line `python -m fidetype.benchmark.hub` / `fidetype hub` with `list`, `show`, `instructions` (prints the official source only; never downloads or re-hosts), `verify` (size + SHA-256 of local files, 1 MiB chunks), `check` (registry or one entry), `recipe` and `rerun` (level `rescore`). Rerun recipe `fidetype.hub.recipe/0.1` (dataset id / version / revision, track + split digest, adapter module + package version + source SHA-256 (RA-9), decoder, policy, scorer + metric versions, exact commands) in all 52 committed cards (backfill `tools/benchmark/add_rerun_recipes.py`; no other field changed) and in every new card (the scorer adds it). Leaderboard: `Rerun` column + a "Rerun recipes" block per track; site rebuilt locally, link check passes, not published. `fidetype hub rerun` gave the same card byte for byte (without the `rerun` block) for `b2t25-t15__published__ltt`, `b2t24-t12__t12v2__guard` and `toronto-semg__cnn-calib__crc`. Done-when parts (1) partly (no `replay`), (2) yes, (3) no, (4) no, (5) at level `rescore` only, (6) no: the rest is P13-10 (gap 82); recipe gaps are P13-11 (gap 83).
- **Depends on:** P13-01 (done); P6-10 for the `training_data` field.
- **Source:** P13-01 ([design](../../docs/hub-design.md#42-rules)): replay rules RA-4 (unit hash in the stream header), RA-7 (one test that replays a stream over file, LSL and WebSocket and compares the decisions) and RA-9 (adapter hash in the result) are not met. No command reads the registry, and result cards have no rerun recipe.
- **Done when:** (1) `fidetype hub list | info | verify | replay | rerun` exists and reads `datasets-0.1.json`; (2) score cards carry the rerun recipe of design section 5.1 with the adapter hash; (3) the three hub adapters write the track and unit hash into the header meta; (4) a test replays one stream over file, LSL and WebSocket and gets the same decisions; (5) `fidetype hub rerun` reproduces one committed `b2t25-t15` card byte for byte (level `replay`); (6) the dataset fields of `tracks.py` read from the registry without a change to any split file.

#### P13-07 Registry entries for the other v0.2 datasets and missing checksums
- **Gap:** 79 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-01). Follow-up of P13-01, P6-01.
- **Status:** `done` (2026-12-01, recorded R-60). Done 2026-12-01 (`a8613ec`, review fixes `d6b93e4`; recorded R-60). Registry 0.2.0 with all 7 v0.2 datasets; checksums and manifests for 408 files (305 GB); B2T '25 zip size + SHA-256; SpanishBCBL 315-file manifest with `hub verify`. Follow-ups: gaps 355 = P13-29, 356 = P13-30.
- **Depends on:** P13-01 (done); local copies of the datasets (CPU, download only).
- **Source:** P13-01 (`src/fidetype/benchmark/hub/datasets-0.1.json`): only the three hub datasets are registered. The B2T '25 HDF5 zip (`t15_copyTask_neuralData.zip`) has no recorded size or SHA-256, and SpanishBCBL (316 files, no archive) has no per-file manifest; both rely on split fingerprints only.
- **Done when:** registry entries for B2T '24, Willett handwriting, KT-sEMG and emg2qwerty pass the checker and the test; the B2T '25 HDF5 form has its size and SHA-256; SpanishBCBL has a committed per-file size (and hash, where the source gives one) manifest with a verify command.

#### P13-08 Project site (local build)
- **Status:** `done` (2026-11-18). Hub decision Q6 (user): "i would like to have a site".
- **Deliverable:** `node tools/site/build.js` builds a static site into `_site/` (git-ignored) from repository files only: landing page from `README.md` (what Fidetype is, the north star, quick start), benchmark overview from the tracks v0.2 split files and `benchmark/site/leaderboard.json` (safe WPM v0.2 marked from the status line of its proposal), the generated leaderboard, the hub registry page from `datasets-0.1.json`, the certified list from `spec/conformance/certified.json` (with the evidence reports), the docs, `benchmark/README.md`, `spec/README.md` and the current NTS RC rendered from Markdown by `tools/site/md.js` (no dependencies; GitHub heading ids), and the demo, diagrams and progress pages. No JavaScript of ours, no external requests, no trackers; dark mode; phone width. Checked with headless Edge at 1280 px and 390 px; local link check passes.
- **Published (2026-11-21):** the site is live at https://zhangzibo.github.io/fidetype/ and deploys on every push to `main` (user decision, commit `f64b65a`). D6: the progress dashboard is public.
- **Not done here:** publishing. The maintainer runs `.github/workflows/pages.yml` by hand ([publishing checklist](../../docs/publishing-checklist.md) section G). A fuller docs site stays P8-05.

#### P13-09 Per-track leaderboard pages with stable anchors and history
- **Gap:** 80 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-08). Follow-up of P13-08, P6-03.
- **Status:** `done` (2026-11-18). The leaderboard generator (`python -m fidetype.benchmark leaderboard`) writes one page per track, `benchmark/site/tracks/<track>.html`, and `benchmark/site/history.json`. Stable anchors: `index.html#track-<track>` (track heading, now an `h3` with an `id`), `tracks/<track>.html`, `tracks/<track>.html#e-<card file name>` (one entry), `#entries`, `#history`, `#details`. The entry history comes from git (new module `fidetype.benchmark.entry_history`): for each commit that added or changed a card file (`git log --no-renames`), the card as it was at that commit gives the date, the commit, the changed top-level fields, the split version and digest, the scorer and metric versions, the rerun level, eWPM and safe WPM. Uncommitted cards get a "working tree" row; deleted cards are listed as removed; without git (or in a shallow clone) the page says that there is no history. The main page groups the tracks into v0.2 clean, research-only (separate, marked) and v0.1; each decoder cell links to its entry. Site: track pages at `benchmark/tracks/` with the safe WPM v0.2 PROPOSED bar; the benchmark overview links each track row to its page; local link check passes; not published. Tests: `tests/test_leaderboard_track_pages.py`. The guarantee columns of P13-02 are still open there. Follow-up: P13-12 (gap 84).
- **Depends on:** P13-08 (done); P13-02 for the guarantee columns.
- **Source:** P13-08 (2026-11-18): the generated leaderboard (`python -m fidetype.benchmark leaderboard`) is one long page. Its track headings have no `id`, so the site and the docs cannot link to one track. There is no per-track page and no history of entries over versions, which the P13 deliverable "Site" asks for.
- **Done when:** the leaderboard generator writes one page per track (or stable `id` anchors per track) with the entry history (date, split, scorer and metric versions); the site links each track row of the benchmark overview to it; the site link check passes.

#### P13-10 Hub replay command, unit key, transport test and replay-level rerun
- **Gap:** 82 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-06). Follow-up of P13-06.
- **Status:** `done`. All five criteria passed, including byte-identical replay of the 11,295-byte T15 card. 7e78b939, 3042b6eb.
- **Earlier evidence:** All five criteria are (1) The reviewed hub replay CLI writes NTS streams from the registered adapter. (2) All three adapters record the track and unit hash in the header. (3) Actual file, LSL and WebSocket transports produced the same decisions locally. (4) From the verified Dryad source, fidetype hub rerun --level replay reproduced all 11,295 bytes of the published T15 always-commit card (816 units, SHA-256 362e6b755aa023fd2ac422ee7e67127c599ab88a42bdb7489bfcbbc8b12a6a88). All 18 focused tests passed, and the review recheck passed for provenance and malformed archive handling. (5) The registry change for seven tracks with unchanged splits is committed in 0ffedd44. Gap 82 stays open pending the owner commit. [Published card](../../benchmark/results/v0.2/b2t25-t15__published__always-commit.json)
- **Depends on:** P13-06 (done); local copies of the hub datasets (CPU only).
- **Source:** P13-06 (2026-11-18, [design section 12.5](../../docs/hub-design.md#125-not-done-here)): the hub command line and the recipes exist, but these P13-06 done-when parts are not met: no `fidetype hub replay`; rule RA-4 (track and unit hash in the stream header meta) not met by the three hub adapters; no RA-7 test that replays one stream over file, LSL and WebSocket and compares the decisions; the checked reruns are level `rescore`, not `replay`; the dataset fields of `tracks.py` do not read from the registry.
- **Done when:** (1) `fidetype hub replay <dataset> --data <path> --track <track>` writes NTS streams from the registered adapter; (2) the three hub adapters write the track and the unit hash into the header meta; (3) a test replays one stream over file, LSL and WebSocket and gets the same decisions; (4) `fidetype hub rerun` reproduces one committed `b2t25-t15` card byte for byte at level `replay`; (5) the dataset fields of `tracks.py` read from the registry with no change to any split file.

#### P13-11 Complete rerun recipes: weights hash, policy config id, hallucination cards
- **Gap:** 83 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-06). Follow-up of P13-06, P15-15.
- **Status:** `done` (2026-11-19, code `a7f0b6b`, fix `7b6cdd7`, [design 12.6](../../docs/hub-design.md#126-weights-hash-config-id-and-hallucination-recipes-p13-11)). A recipe holds a value or a reason for `decoder.weights_sha256` and `policy.config_id`; `check_recipe` accepts exactly one. 52 leaderboard cards: weights 30 filled / 22 reasons; `config_id` 6 filled (every guard card) / 46 reasons (16 always-commit, 30 TrustPipeline fits never frozen: P13-13). The weights stay outside the repo (hashed read only; `--runs` re-hashes them). Every hallucination card (32) has a `fidetype.hub.recipe/0.1` block at level `rescore` that passes `check_recipe`; all 32 commands reproduce their card; CI checks the recipes (`tests/test_hub_cli.py` in the pytest jobs and the `leaderboard` job). No released weights exist yet (P14-02): the hashes identify the local files. Follow-up: P13-13 (gap 85).
- **Depends on:** P13-06 (done); P14-02 for released weights.
- **Source:** P13-06 (2026-11-18): the backfilled recipes have `decoder.weights_sha256: null` (no weights released) and `policy.config_id: null` (the cards predate the frozen `config_id` of P5-23). The hallucination score cards (`benchmark/results/halluc-v0.1/`, `halluc-v0.2/`) have no `rerun` block; they rerun only with `python -m fidetype.benchmark.hallucination rescore`.
- **Done when:** every guard card records the frozen policy `config_id` (or says why none exists); a card with released weights records their SHA-256; every hallucination card carries a `fidetype.hub.recipe/0.1` block that passes `check_recipe`, and CI checks it.

#### P13-12 Leaderboard freshness check and same-commit history rows
- **Gap:** 84 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P13-09). Follow-up of P13-09.
- **Status:** `done` (2026-11-19, code `a7f0b6b`, [design 12.7](../../docs/hub-design.md#127-leaderboard-freshness-check-p13-12)). History base = the parent of the commit that holds the pages; card changes in that commit get a "this commit / with this page" row; the build falls back to base `HEAD` when the committed pages are stale. `python -m fidetype.benchmark.leaderboard --check` in the new CI job `leaderboard` (`fetch-depth: 0`, needed by `all-green`); it passed on the code commit (run 44486952789). The regeneration step is documented in `benchmark/README.md` and design 12.7.
- **Depends on:** P13-09 (done).
- **Source:** P13-09 (2026-11-18): the entry history reads git at generation time. A card that is committed together with its regenerated pages shows a "working tree, not committed" row until the next regeneration. No CI job regenerates the leaderboard outputs (`benchmark/site/`) and compares them with the committed files, and the CI checkout is shallow (no history).
- **Done when:** a CI job with a full-history checkout regenerates `benchmark/site/` and fails on a difference; the regeneration step after a card commit is documented (or automated) so that no committed track page keeps a stale "working tree" row.

#### P13-13 Frozen trust configs for the pre-P5-23 trust cards
- **Gap:** 85 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P13-11). Follow-up of P13-11.
- **Status:** `done` (2026-11-21; commit `1168b34`). Gap 85 closed. All 30 pre-P5-23 trust cards (b2t25-t15 ours / published, spanishbcbl-meg, toronto-semg; v0.1 / v0.2 pairs) were refit with the build-step settings and frozen in 15 configs. A pipeline built from the loaded file alone gives the same decisions as each card (0 differences on real input and on both controls). Thresholds and calibration scores are equal; no headline number changed. Every trust card now has `config_id` + `config_id_source`. The new `config_id_problems` check and tests (`tests/test_hub_cli.py`) flag any future trust card without a valid `config_id`. Limit: the toronto v0.1 cards hold only aggregates, so they are checked by commit count; their v0.2 twins are checked per unit. No new gaps.
- **Depends on:** P13-11 (done); the local decoder outputs of the build steps (CPU only).
- **Source:** P13-11 (2026-11-19, code `a7f0b6b`): 30 trust cards (CRC, LTT and plug-in policies on `b2t25-t15`, `b2t25-t15-copytask`, `spanishbcbl-meg`, `spanishbcbl-meg-async`, `toronto-semg`, `toronto-semg-composed`) record `config_id_reason`: the build steps (`experiments/2026-11-17-p6-02b-v02-entries/run.py` stages `b2t`, `meg`, `toronto`, and the v0.1 source experiments) fitted a TrustPipeline in memory and kept only the decisions.
- **Done when:** for each of the 30 cards, a refit with the build-step settings gives the same decisions as the card, `FrozenTrustConfig.from_pipeline` freezes it (numbers only, committed), and the recipe records its `config_id` and `config_id_source`; a card whose refit does not reproduce keeps a reason that says so.

#### P13-14 Rescore the tracks-v0.1 benchmark cards under safe-WPM v0.2
- **Gap:** 204 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P14-61). Follow-up of P14-61, P13-13.
- **Status:** `done` (2026-11-24, commit `1b4307b`). Gap 204 closed. All 21 tracks-v0.1 cards have a safe-WPM v0.2 block next to their unchanged v0.1 block. Follow-up: gap 227 = [P6-14](#p6-14-word-count-field-in-the-toronto-per-trial-files) (`n_words` field in the Toronto per-trial files; no number affected).
- **Serves:** research labs.
- **Depends on:** P14-61 (done); the per-trial sources of the tracks-v0.1 cards (local derived data); CPU. Optional.
- **Source:** P14-61 (2026-11-23, commit `38f1e50`): the leaderboard headline column is v0.2. The tracks-v0.1 cards keep their v0.1 numbers, because their per-trial sources are not all at hand.
- **Done when:** each tracks-v0.1 card has a v0.2 score next to its v0.1 score (the v0.1 number keeps its value and its label), or a recorded reason why its per-trial source cannot be rebuilt.

#### P13-15 Pool scope lines on multi-user and multi-session cards
- **Gap:** 222 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the pooled-guard check). Follow-up of P13-13.
- **Status:** `done` (2026-11-25, commit `5c4c7f6`). Gap 222 closed. Tool `tools/benchmark/add_pool_scope.py` (with a test) adds the pool scope line (the bound covers the pool, not each user, session or day; link to trust-guarantee section 4) to all 28 cards with a CRC / LTT bound (v0.1 + v0.2). The leaderboard, index and track pages show a pool-scope paragraph. No published number changed. Not covered: the hallucination-benchmark cards (gap 247 = [P13-20](#p13-20-scope-field-on-the-hallucination-benchmark-cards)).
- **Serves:** research labs.
- **Depends on:** the pooled-guard check (`74a21f8`); CPU, text only.
- **Source:** pooled-guard check (2026-11-25; plan `8dde818`, runner `c380617`, results `74a21f8`, [results](../../experiments/2026-11-25-pooled-guard-check/results.md)), findings F2 and F3. The emg2qwerty P11-12 / P11-14 cards say "marginal over test prompts pooled over the 8 users"; a reader can take it as a per-user promise. One user is above alpha in 3 emg2qwerty cards; sessions or days are above the rule in the T12 and B2T '25 cards. docs/trust-guarantee.md section 4 already says that a bound per user, session or sentence type is not guaranteed.
- **Done when:** the scope line of every multi-user or multi-session card (emg2qwerty P11-12 / P11-14, B2T '25, T12, and any other pooled card) says that the bound covers the pool and not each user, session or day, with a link to trust-guarantee section 4. No number changes.

#### P13-16 Label-blind commit step in the SpanishBCBL CRC and LTT entries
- **Gap:** 223 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the pooled-guard check). Follow-up of P13-13.
- **Status:** `done` (2026-11-25, commit `5c4c7f6`). Gap 223 closed. The SpanishBCBL CRC / LTT cards (v0.1 + v0.2) carry the safety finding "LABEL-BLIND COMMIT STEP: no evidence of signal". Root cause: only 14 of 437 val trials have a finite commit score (13 wrong; top-1 right on 1 of 437), so every threshold is feasible. No refit can pass a label null, so the entries are flagged, not refit. No published number changed.
- **Serves:** research labs.
- **Depends on:** the pooled-guard check (`74a21f8`); the local MEG decoder outputs; CPU.
- **Source:** pooled-guard check (2026-11-25; plan `8dde818`, runner `c380617`, results `74a21f8`, [results](../../experiments/2026-11-25-pooled-guard-check/results.md)), finding F4. Only 14 of 437 val items have a finite commit score. The threshold step commits the same 14 items under every label null, as with real labels. On test, 13 of 14 (CRC) and 14 of 15 (LTT) commits are wrong. The bound holds (14 / 437 < alpha), but the commit step shows no evidence of signal.
- **Done when:** the entries get a commit step that depends on the labels (a refit that passes a label null), or they are withdrawn, or the card and the leaderboard mark them "label-blind commit step, no evidence of signal".

#### P13-17 Stored calibration scores for the Toronto T15 and B2T cards
- **Gap:** 224 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the pooled-guard check). Follow-up of P13-13.
- **Status:** `done` (2026-12-01, recorded R-60). Done 2026-12-01 (`a8613ec`, review fixes `d6b93e4`; recorded R-60). Scores of 8 guards rebuilt and stored locally (hash ids); nulls NX / NW / NP x 20 ran. S-T15 and S-T12 "R2 FAIL" findings withdrawn after a shuffled-group control (S-T15 R2 not informative, 91 % of random groupings fail; S-T12 p 0.068); E-S / E-SL findings stand; nulls labelled post-hoc. Follow-ups: gaps 349-354, 357, 358.
- **Serves:** research labs.
- **Depends on:** the local decoder outputs of the card build steps; CPU.
- **Source:** pooled-guard check (2026-11-25; plan `8dde818`, runner `c380617`, results `74a21f8`, [results](../../experiments/2026-11-25-pooled-guard-check/results.md)): the Toronto (T-CAL, T-XS), T15 (S-T15), T12 (S-T12) and B2T (S-B2T) guards got no label null, because their calibration-item scores are not stored under `derived/`.
- **Done when:** the calibration-item scores of these cards are stored locally (hash-only ids, no text), and the pooled-guard label nulls (NX, NW, NP) run on them with the plan rules; or a recorded reason says why a card cannot be rebuilt.

#### P13-18 Per-day exceedance in the B2T 25 published CRC and LTT entries
- **Gap:** 225 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the pooled-guard check). Follow-up of P13-13.
- **Status:** `done` (2026-11-25, commit `5c4c7f6`). Gap 225 closed. The B2T '25 "published" CRC / LTT cards and the leaderboard record the per-day exceedance as a safety finding, with a 14-day table (day034: 9 wrong of 50). The scope line follows P13-15. No published number changed. Not covered: the "ours" cards (gap 248 = [P13-21](#p13-21-per-day-table-on-the-b2t-25-ours-cards)).
- **Serves:** research labs.
- **Depends on:** the pooled-guard check (`74a21f8`); P13-15 (scope line); CPU.
- **Source:** pooled-guard check (2026-11-25; plan `8dde818`, runner `c380617`, results `74a21f8`, [results](../../experiments/2026-11-25-pooled-guard-check/results.md)), finding F3. For the "published" decoder, one day has 9 wrong commits of 50 trials (0.18; the CP lower bound is above alpha), while the pool meets the bound (CRC 0.049, LTT 0.040). This is a clear per-day exceedance. Kept apart from P13-15 because it needs a card note with numbers, not only a scope line.
- **Done when:** the B2T '25 "published" CRC / LTT cards and the leaderboard record the per-day exceedance as a safety finding, with the numbers, and the scope line follows P13-15; or the entries are refit with a per-day rule in a new card version. No existing number changes without a new card version.

#### P13-19 E-SL R3 count in the pooled-guard check table
- **Gap:** 243 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of R-38 (pooled-guard check).
- **Status:** `done` (2026-11-28, `00237e4`: the table says 2 of 8, with a dated correction note; checked by the orchestrator). Gap 243 closed. Before: `in_progress` (2026-11-28: fix committed, `00237e4`; the next records pass closes it after the orchestrator check). Before: `todo`.
- **Serves:** research labs.
- **Depends on:** CPU, text only.
- **Source:** P5-42 results (`be13835`), E2: "The pooled-guard check's results table gives 1 of 8 for E-SL; its `summary.json` and this run give 2." The table is in the [pooled-guard check results](../../experiments/2026-11-25-pooled-guard-check/results.md) (`74a21f8`), outside the records files.
- **Done when:** the results table says 2 of 8 for E-SL R3 (or explains the difference), with a dated correction note; no other number changes.

#### P13-20 Scope field on the hallucination-benchmark cards
- **Gap:** 247 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P13-15.
- **Status:** `done` (2026-11-28, `cb41cef`: scope key on all 32 `halluc-*` cards, tool `tools/benchmark/add_halluc_scope.py`, a test, no number changed; checked by the orchestrator). Gap 247 closed. Before: `in_progress` (2026-11-28: fix committed, `cb41cef`; the next records pass closes it after the orchestrator check). Before: `todo`.
- **Serves:** research labs.
- **Depends on:** P13-15 (done, `5c4c7f6`); CPU, text only.
- **Source:** Card fixes (`5c4c7f6`): gap 222 added the pool scope line to the 28 CRC / LTT cards, but the `benchmark/results/halluc-*` cards have no scope field.
- **Done when:** each hallucination-benchmark card with a pooled bound has a scope line (pool, not each session or day) with a link to trust-guarantee section 4; no number changes; or a recorded reason says why a card needs none.

#### P13-21 Per-day table on the B2T 25 ours cards
- **Gap:** 248 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P13-18.
- **Status:** `done` (2026-12-01, recorded R-60). Done 2026-12-01 (`a8613ec`, wording `d6b93e4`; recorded R-60). Per-day table on the 4 B2T '25 "ours" cards; no day proven above alpha (no safety finding); by the pre-registered day rule 12 / 12 (CRC) and 9 / 12 (LTT) days fail, a small-sample effect stated on the cards. No number changed.
- **Serves:** research labs.
- **Depends on:** P13-18 (done, `5c4c7f6`); CPU.
- **Source:** Card fixes (`5c4c7f6`): gap 225 gave only the "published" cards a 14-day table (day034: 9 wrong of 50); the "ours" CRC / LTT cards have none.
- **Done when:** the B2T '25 "ours" CRC / LTT cards have the same per-day table, and any day above the rule is a safety finding; no existing number changes without a new card version.

#### P13-22 Benchmark-score path with real secrets
- **Gap:** 292 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-52). Follow-up of P13-03.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** research labs (benchmark submitters).
- **Depends on:** the private truth repo (user decision 2026-11-29; ask the user right before it is created); the secrets `FIDETYPE_TRUTH_TOKEN` and `FIDETYPE_TRUTH_REPO`.
- **Source:** CI agent 2026-11-30: P13-03 (`e2dd193`) is green in CI, but the benchmark-score scoring path (gate, fetch-truth, score, report) has never run against a real PR with the secrets set.
- **Done when:** one test PR goes through gate, fetch-truth, score and report with the real secrets; the leak check passes; no truth reaches the log, the card or the comment; the result is recorded.

#### P13-23 Design decision: per-user p-value for small users in the label-null control
- **Gap:** 349 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done` (2026-12-16, [47a01174](../../experiments/2026-11-30-cal-scores-label-nulls/results.md#small-groups-p13-23)). Keep groups intact and compare pooled counts with size-matched random groupings. Report aggregate support and screen out individual tests below 20 assignments. No individual verdicts.
- **Priority:** medium.
- **Serves:** benchmark users (trust in the cards).
- **Depends on:** P13-17 (done); a design decision (orchestrator, with the critique step).
- **Source:** `d6b93e4` (label-null review): `p_user` has little power for users with few items, so a user-level effect cannot be shown or excluded for small users.
- **Done when:** a written decision (pool small users, a minimum size, or a different test) with its reason; the control code follows it; results.md states it.

#### P13-24 Full rank test for E-S and E-SL
- **Gap:** 350 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-17 (done); about 20 CPU-h per arm.
- **Source:** `d6b93e4`: E-S and E-SL were re-checked with 20 random groupings per arm (full recalibrations); their finding stands. A full rank test (500 groupings as for the other guards) needs about 20 CPU-h per arm.
- **Done when:** the E-S and E-SL real groups are ranked among the full set of random groupings of the same sizes; result recorded in the experiment results.

#### P13-25 Standing rule: pre-registered group tests compare against random groupings of the same sizes
- **Gap:** 351 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done` (2026-12-16, [c323ab0f](../../experiments/2026-12-16-small-group-resolution/results.md)). Following independent critique, plan 97de5293 applied the size-preserving rule. The synthetic test compared each of 210 placements with all 2,520 labeled groupings of sizes 2, 3 and 5. Conditional power was 208/2,758 (limited-power). Independent reproduction passed.
- **Update (2026-12-12).** The preregistration template and critique checklist in experiments/README.md now require a size-preserving random-group comparison for group-identity claims. At that date gap 351 awaited the next eligible preregistered group test. [Template and checklist](../../experiments/README.md).
- **Priority:** high.
- **Serves:** every pre-registered experiment.
- **Depends on:** CPU (writing).
- **Source:** `d6b93e4`: the S-T15 and S-T12 "R2 FAIL" findings were withdrawn, because the plan compared the within-group null with the pooled null (NP), not with random groupings of the same sizes (S-T15: 91 % of random groupings fail R2). The rule is now on the [cycle page](autonomous-cycle.md#critique-step) (2026-12-01).
- **Done when:** the rule is in the cycle rules (done 2026-12-01), in the experiments README / pre-registration template and in the critique checklist; the next pre-registered plan with a group test uses it.

#### P13-26 Toronto label nulls after a grid refit
- **Gap:** 352 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done` (2026-12-16). [88349246](../../experiments/2026-11-30-cal-scores-label-nulls/results.md#toronto-without-a-grid-floor-2026-12-16) Removed the floor for both Toronto guards. T-CAL moved from 3 commits (0 wrong) to 19 (6 wrong), T-XS from 2 (1 wrong) to 8 (6 wrong). Each null certified on 20/20 seeds per guard. Both passed via the NP exception and R2. Neither grouping stood out among 500 matched groupings. This gives no evidence of useful discrimination.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-17 (done); a refit of the Toronto grid; CPU.
- **Source:** `a8613ec` / `d6b93e4`: the Toronto label nulls pass but are not informative, because the grid commit_p floor fixes the commit step.
- **Done when:** the Toronto grid is refit under each null (or the floor is removed in the null runs) and the nulls are rerun; result recorded.

#### P13-27 S-T15 grid commit_p recovered
- **Gap:** 353 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done` (2026-12-16). [9abe1d64](../../experiments/2026-11-30-cal-scores-label-nulls/notes-2026-12-16-st15-rebuild.md) Independent CPU rebuild with da2981a0 recovered commit_p 0.40 (18.78500777 eWPM, 11/231 wrong). LTT restored the frozen 0.51 policy. All 60 nulls and archived group checks reproduced. Identity p = 259/501 and R2 false alarms = 91%. The overall null check still fails. Historical asset byte identity is unverified.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-17 (done); the S-T15 build-step outputs; CPU.
- **Source:** `d6b93e4`: the S-T15 grid `commit_p` value is unknown, so the S-T15 nulls cannot use the grid floor as for Toronto and S-T12.
- **Done when:** the S-T15 grid commit_p is recovered from the build step (or rebuilt) and recorded; the S-T15 nulls are rerun with it if it changes the commit step.
- **Earlier partial evidence:** 2026-12-16 ([f824b76a](../../experiments/2026-11-30-cal-scores-label-nulls/notes-2026-12-16-st15-grid.md)). The grid candidates 0.30, 0.40 and 0.50 all leave the 60 reported NX, NW and NP thresholds unchanged. That audit did not identify the winner or rerun the nulls.

#### P13-28 Apply the user_check patch of the label-null control after E2
- **Gap:** 354 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done`. **Done 2026-12-02 (`357e362`, review fixes `6620a37`; recorded R-65):** The post-E2 patch is applied: `user_check.p_leak` is now a rank p-value of the mean within-user commits on the real users among 200 random groupings of the same sizes; the old statistic stays as `p_leak_np` (descriptive); new keys include `nw_fixed_share` and `small_users`; the fail message notes small users. Review fixes: the user-check sheet lines show the new partial rule (`partial_rule` "random-groups"; old saved sheets print "old rule"). No decision, threshold or `config_id` changes. No committed label-null number uses `user_check.p_leak` (the label-null results have their own shuffled-group control), so no rerun is needed. Full suite after the post-E2 patches: 2621 passed, 13 skipped, 0 failed.
- **Priority:** medium.
- **Serves:** benchmark users.
- **Depends on:** E2 end (`user_check` is frozen while E2 runs).
- **Source:** `d6b93e4`: the `user_check` fix is frozen until E2 ends; the patch is outside the repo at `C:\Users\<user>\fidetype-post-e2\label-null-control\` (`post-e2.patch`, `APPLY-AFTER-E2.txt`).
- **Done when:** after E2 ends, the patch is applied and committed, the tests pass, and the label-null control is rerun if the patch changes a number.

#### P13-29 Per-file checksums for the emg2qwerty extracted files
- **Gap:** 355 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-07.
- **Status:** `in_progress` (2026-12-15). The opt-in generator in dfc482dc for per-file checksums from a verified archive passed 24 synthetic checks and independent verification. The manifest from the actual emg2qwerty archive remains pending.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-07 (done); local emg2qwerty copy; CPU.
- **Source:** `a8613ec` (P13-07): the emg2qwerty manifest of 1,136 extracted files has sizes only (no published per-file checksum); only the archive has a SHA-256.
- **Done when:** the manifest carries a SHA-256 per extracted file (computed from the verified archive), and `hub verify` checks it.

#### P13-30 Compare the B2T '25 zip with the Dryad checksum
- **Gap:** 356 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-07.
- **Status:** `done` (2026-12-15). Commit `dfc482dc` records the official Dryad checksum alongside the local one. File 4150350 in version 374060 matches both the SHA-256 and size (11,051,034,483 bytes). Two tests and independent review passed.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-07 (done); the Dryad file listing; CPU, download of metadata only.
- **Source:** `a8613ec` (P13-07): the SHA-256 of `t15_copyTask_neuralData.zip` (11,051,034,483 bytes) is from our local copy; it is not compared with the checksum that Dryad publishes.
- **Done when:** the registry records the Dryad checksum next to ours and they agree (or the difference is explained).

#### P13-31 B2T '25 fallback loss under the label nulls
- **Gap:** 357 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `done` (2026-12-16, [47a01174](../../experiments/2026-11-30-cal-scores-label-nulls/results.md#b2t-25-fallback-loss-p13-31)). The producer disables word offers, so fallback loss stays zero under relabeling for both B2T decoders. The control checks the policy and recomputes the product.
- **Priority:** low.
- **Serves:** benchmark users.
- **Depends on:** P13-17 (done); CPU.
- **Source:** `a8613ec` (P13-17 report): the B2T '25 fallback loss stays fixed under the label nulls, so the nulls do not test it.
- **Done when:** the nulls also permute (or recompute) the fallback loss, or results.md states why it can stay fixed.

#### P13-32 Commit the per-item calibration scores
- **Gap:** 358 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P13-17.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** benchmark users (reruns without the decoders).
- **Depends on:** P13-17 (done); a licence check per dataset (the report says the licences allow it); CPU.
- **Source:** `a8613ec` (P13-17 report): the rebuilt per-item calibration scores (hash ids, no text) are stored locally; only aggregates are in the repo. The licences allow committing them.
- **Done when:** the per-item scores (hash ids, no text) are committed with a licence note per dataset, and the label-null runner can read them from the repo.

#### P13-33 Rotate the truth-store deploy key every 90 days
- **Gap:** 469 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-70). Follow-up of P13-03.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** benchmark users (the hidden test truth stays private).
- **Depends on:** the owner (a new key pair in the private truth repo and the secret `FIDETYPE_TRUTH_DEPLOY_KEY`); a dated reminder. **First due: 2027-03-03**, then every 90 days.
- **Source:** D-03 carried out 2026-12-03 (`6836617`, `af823c5`): benchmark-score reads the private truth store with a read-only SSH deploy key. A deploy key does not expire. `docs/benchmark-truth-store.md` gives a rotation rule.
- **Done when:** Repeating item. Each rotation: a new read-only deploy key is in the truth repo, the old key is removed, the secret is replaced, one scoring run reads the truth file, and the date is recorded here with the next due date (90 days later). The item stays open while the deploy key is in use.

#### P13-34 Remove the leftover truth-ref variable in the benchmark PR code
- **Gap:** 471 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-70). Follow-up of P13-03.
- **Status:** `done`. d8c51bc removes the environment truth-ref read from the benchmark CI fetch. Both workflow routes use main. Direct Python callers can still select an explicit ref. All 179 benchmark checks passed, including the unchanged hygiene test on retry. Independent dummy-transport checks confirmed both routes without accessing the live store.
- **Priority:** low.
- **Serves:** maintainers (one clear truth-store path).
- **Depends on:** CPU. **Only after the GPU job ends** (the GPU job imports `src/`).
- **Source:** Review after D-03 (`6836617`, `af823c5`): the workflow now reads the truth branch `main`, but `src/fidetype/benchmark/pr.py` (about line 930) still reads the environment variable `FIDETYPE_TRUTH_REF` (default `main`). Nothing sets it.
- **Done when:** `pr.py` has no `FIDETYPE_TRUTH_REF` read (or the variable is documented in `docs/benchmark-truth-store.md` with a test); the benchmark tests pass.

#### P13-35 Repeatable live test of the benchmark scoring path
- **Gap:** 472 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-70). Follow-up of P13-22.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** benchmark users (scoring that is known to work).
- **Depends on:** P13-22 (the first real run); the deploy key (P13-33); CI.
- **Source:** D-03 carried out 2026-12-03: no test runs the live scoring path (gate, fetch-truth with the real deploy key, score, report). [P13-22](roadmap-standard.md#p13-22-benchmark-score-path-with-real-secrets) is one manual run only. A key rotation or a workflow change can break scoring without a signal.
- **Done when:** a repeatable test (manual dispatch or schedule) sends a fixed test submission through all four steps with the real key; the leak check passes; no truth reaches the log, the card or the comment; a failure is visible in CI.

## P14. Value first: a useful toolkit (added 2026-11-15)
**Goal:** people install `fidetype` because it is useful today, not only because it is a format. The format spreads as a side effect, as with LangChain ([LangChain case study](../sources/case-study-langchain.md)). P14 adds user value and credibility. It does not change the scope, order or priority of P1–P13.

**User decision (2026-11-15):** adoption needs real user value and credibility. The user added this phase. No existing item moves, changes its ID or changes its priority. Where an existing item already covers a part, P14 references it and adds only the missing part.

**Audiences:** each item names the audiences that it serves. The five audiences, their pain today and what is built: [who uses Fidetype](who-uses-fidetype.md).

### Deliverables
| ID | Item | Builds on (existing items) | Serves |
|---|---|---|---|
| **P14-01** | Pretrained decoders + one-line load and decode, output in NTS | M4-12, P4-01, P11-01, P2-06, P5-03 | small teams, research labs |
| **P14-02** | Weight release decision and hosting (user-owned) | P14-01, P2-07, M7-09 | small teams, research labs |
| **P14-03** | Trust layer as a drop-in wrapper for any decoder + 10-minute quickstart | P4-07, P5-02, P5-07, M2-19, P8-02 | BCI companies, research labs, small teams |
| **P14-04** | Live decode from lab tools: LSL, BrainFlow, OpenBCI boards | P4-02, P14-01, P14-03; real boards: P4-06 | research labs, small teams |
| **P14-05** | Headline metric: safe words per minute at a guaranteed wrong-commit rate | P6-02, P6-03, P13-02 | research labs, BCI companies |
| **P14-06** | Visible demo: recorded EMG → text typed on screen, trust decisions shown | P14-01, P14-03, P8-05; later P8-03 | all audiences (first look); small teams |
| **P14-07** | Live demo with a real wristband (hardware: user decision) | P14-06, P4-05, P4-06 | BCI companies, small teams |
| **P14-08** | Results write-ups (credibility), linked to the paper track | P14-01, P14-05, PUB (P11-04, M4-04) | research labs, BCI companies, clinical trials |
| **P14-09** | Example AAC integration: NTS into an open-source AAC or text-entry app | P3 WebSocket exporter, P14-03, P14-06; pilot: P10-05 | AAC app makers |
| **P14-10** | Safe WPM on the remaining tracks (b2t24-t12, willett-hw, kt-semg, emg2qwerty, P11-01) (open gap 8, [details](#p14-10-safe-wpm-on-the-remaining-tracks-b2t24-t12-willett-hw-kt-semg-emg2qwerty-p11-01)) | P14-05, P6-01 (done), P6-02, P11-01 | research labs, BCI companies |
| **P14-12** | Willett-hw: word LM for exact-sentence commits and full test coverage (open gap 26, [details](#p14-12-willett-hw-word-lm-for-exact-sentence-commits-and-full-test-coverage)) | P6-02 (done); a word LM (for example the Tatoeba word LM of the T12 v2 recipe, or the published 50k-word n-gram); P15-08 (Willett decoder of our own, for full coverage) | research labs, BCI companies |
| **P14-13** | Conformant EMG baselines without oracle key timing (kt-semg, emg2qwerty) (open gap 27, [details](#p14-13-conformant-emg-baselines-without-oracle-key-timing-kt-semg-emg2qwerty)) | P11-01 (continuous EMG decoder); P4-10 (live key-onset detector) | research labs, BCI companies |
| **P14-14** | T12 safe WPM above the no-BCI reference (open gap 29, [details](#p14-14-t12-safe-wpm-above-the-no-bci-reference)) | M4-13 (stronger T15 recipe to port), P15-19 (usefulness on stronger decoders), P6-06 | research labs, BCI companies |
| **P14-15** | Word-decoder settings tuned without evaluation trials (T15) (gap 35, done: no effect on the re-split rows; [details](#p14-15-word-decoder-settings-tuned-without-evaluation-trials-t15)) | — | research labs, reviewers |
| **P14-18** | M4-x word-level results with word settings tuned without val_eval trials (T15) (gap 44, done 2026-11-17: effect, all changes favour edit 8, follow-up P14-21; [details](#p14-18-m4-x-word-level-results-with-word-settings-tuned-without-val_eval-trials-t15)) | P14-15 | research labs, reviewers |
| **P14-19** | Re-split published-gate rows, forward chain and downstream tables with per-fit word settings (gap 45, done 2026-11-17: re-split rows no effect, forward-chain prefix 0 corrected, follow-up P14-22; [details](#p14-19-re-split-published-gate-rows-forward-chain-and-downstream-tables-with-per-fit-word-settings)) | P14-15 | research labs, reviewers |
| **P14-21** | M4-x / M2-19 / P15-05..07 / P5-02 rows with the T15 word decoder tuned without val_eval (edit penalty 8) (gap 50, done 2026-11-18: effect on trust commit counts, no guarantee breaks, M4-13 safe WPM 2.28, follow-ups P14-24, P14-25; [details](#p14-21-m4-x-rows-with-the-t15-word-decoder-tuned-without-val_eval-edit-penalty-8)) | P14-18 | research labs, reviewers |
| **P14-22** | R3-level analyses on the re-split tables with per-fit word settings (gap 51, done 2026-12-16, [details](#p14-22-r3-level-analyses-on-the-re-split-tables-with-per-fit-word-settings)) | P14-19 | research labs, reviewers |
| **P14-23** | T15 safe WPM above the no-BCI reference with our causal decoder (gap 53, done 2026-11-19 by P15-22: 4.91 [4.25, 5.57] safe WPM v0.1, [details](#p14-23-t15-safe-wpm-above-the-no-bci-reference-with-our-causal-decoder)) | P14-05, M4-13 | research labs, BCI companies |
| **P14-24** | F2 and M4-13 trust-rerun rows with word-decoder edit penalty 8 (open gap 62, [details](#p14-24-f2-and-m4-13-trust-rerun-rows-with-word-decoder-edit-penalty-8)) | P14-21 | research labs, reviewers |
| **P14-25** | P3-08 collector replays with edit penalty 8 and a keep-awake (gap 63, done 2026-12-16, [details](#p14-25-p3-08-collector-replays-with-edit-penalty-8-and-a-keep-awake)) | P14-21 | research labs, reviewers |
| **P14-30** | Clean-machine README test of the pretrained decoders (P14-01 done criterion) (open gap 98, [details](#p14-30-clean-machine-readme-test-of-the-pretrained-decoders-p14-01-done-criterion)) | P14-01 | small teams, research labs |
| **P14-31** | Packaged trust config for t12-v2 (word trigram LM in the text decoder) (open gap 99, [details](#p14-31-packaged-trust-config-for-t12-v2-word-trigram-lm-in-the-text-decoder)) | P14-01 | small teams, research labs |
| **P14-32** | Toronto sEMG key-press CNN in the pretrained registry (open gap 100, [details](#p14-32-toronto-semg-key-press-cnn-in-the-pretrained-registry)) | P14-01 | small teams, research labs |
| **P14-33** | Willett handwriting decoder of our own in the pretrained registry (open gap 101, [details](#p14-33-willett-handwriting-decoder-of-our-own-in-the-pretrained-registry)) | P14-01 | small teams, research labs |
| **P14-34** | Language-agnostic pipeline audit (per-language config) (open gap 106, [details](#p14-34-language-agnostic-pipeline-audit-per-language-config)) | P14-01, P14-03, P14-05 | research labs, BCI companies, AAC app makers |
| **P14-35** | End-user typing UI (open gap 111, [details](#p14-35-end-user-typing-ui)) | P14-06, P14-09, P8-05 | AAC app makers, small teams |
| **P14-36** | Usability study of the typing UI (open gap 112, [details](#p14-36-usability-study-of-the-typing-ui)) | P14-35, M6-04 | AAC app makers, small teams |
| **P14-37** | Packaged installer for end users (open gap 115, [details](#p14-37-packaged-installer-for-end-users)) | P2-08, P14-35 | AAC app makers, small teams |
| **P14-38** | Language hook in safe WPM, the benchmark scorer and the hallucination protocol (open gap 117, [details](#p14-38-language-hook-in-safe-wpm-the-benchmark-scorer-and-the-hallucination-protocol)) | P14-34 | research labs, BCI companies |
| **P14-39** | Words per minute for scripts without spaces (open gap 118, [details](#p14-39-words-per-minute-for-scripts-without-spaces)) | P14-34 | research labs, BCI companies |
| **P14-40** | Per-language models and vocabulary registry (open gap 119, [details](#p14-40-per-language-models-and-vocabulary-registry)) | P14-34, P15-31, P15-32 | research labs, BCI companies, AAC app makers |
| **P14-41** | Trust guard for `willett-hw` (gap 121, done 2026-11-20, offer-only, [details](#p14-41-trust-guard-for-willett-hw)) | P14-33 | research labs |
| **P14-42** | Device and dataset adapter catalogue and contributor template (open gap 127, [details](#p14-42-device-and-dataset-adapter-catalogue-and-contributor-template)) | P4-15, P4-01, P4-02 | BCI companies, research labs, small teams (contributors) |
| **P14-43** | 10-minute tutorials (gap 128, done 2026-11-20, [details](#p14-43-10-minute-tutorials)) | P14-01, P14-03, P13-06 | small teams, research labs, newcomers |
| **P14-44** | Pretrained API newcomer ergonomics (gap 129, done 2026-11-20, [details](#p14-44-pretrained-api-newcomer-ergonomics)) | P14-43 | small teams, newcomers |
| **P14-45** | TrustGuard decisions to safe WPM in one call (gap 130, done 2026-11-20, [details](#p14-45-trustguard-decisions-to-safe-wpm-in-one-call)) | P14-43 | research labs, small teams |
| **P14-46** | Benchmark glue for custom splits and pretrained decoders (gap 131, done 2026-11-20, [details](#p14-46-benchmark-glue-for-custom-splits-and-pretrained-decoders)) | P14-43 | research labs, small teams |
| **P14-47** | Certified, non-vacuous trust guard for `willett-hw` (commits > 0) (gap 138, done 2026-12-16 by numerical evidence, [details](#p14-47-certified-non-vacuous-trust-guard-for-willett-hw-commits--0)) | P14-41 | research labs |
| **P14-48** | `willett-hw` with the same-LM readout and a no-signal gate (gap 144, done 2026-11-21, [details](#p14-48-willett-hw-with-the-same-lm-readout-and-a-no-signal-gate)) | P14-33, P15-25 | research labs |
| **P14-49** | No-signal gate for `willett-hw` that stops time-shuffled input (gap 145, done 2026-11-21, [details](#p14-49-no-signal-gate-for-willett-hw-that-stops-time-shuffled-input)) | P14-48, P11-12 | research labs |
| **P14-50** | Willett-blocked Tatoeba LM as the `willett-hw` LM readout (gap 146, done 2026-11-21, [details](#p14-50-willett-blocked-tatoeba-lm-as-the-willett-hw-lm-readout)) | P14-48, P15-38 | research labs |
| **P14-51** | Toy models for the xbody-ctc, crt-ctc and key-lda runtimes (gap 147, done 2026-11-21, [details](#p14-51-toy-models-for-the-xbody-ctc-crt-ctc-and-key-lda-runtimes)) | P14-44 | small teams, newcomers |
| **P14-52** | KT-sEMG item count from the key log alone (gap 148, done 2026-11-21, [details](#p14-52-kt-semg-item-count-from-the-key-log-alone)) | P14-44, P14-46 | small teams, research labs |
| **P14-53** | Tutorial 3 real mode re-run after the P14-46 changes (gap 149, done 2026-11-21, [details](#p14-53-tutorial-3-real-mode-re-run-after-the-p14-46-changes)) | P14-43, P14-46 | small teams, newcomers |
| **P14-54** | Frame-order-aware no-signal gate or offer check for `willett-hw` (gap 150, done 2026-11-21, [details](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw)) | P14-49, P5-31 | research labs |
| **P14-55** | Robustness check of the `willett-hw` gate C5 (gap 151, done 2026-11-21, [details](#p14-55-robustness-check-of-the-willett-hw-gate-c5)) | P14-49 | research labs |
| **P14-56** | Offer-control result in the packaged manifests and model cards (gap 153, done 2026-11-21, [details](#p14-56-offer-control-result-in-the-packaged-manifests-and-model-cards)) | P5-31, P14-01 | research labs, small teams |
| **P14-57** | Direction-aware offer check for `willett-hw` (gap 171, done 2026-11-21, negative result, [details](#p14-57-direction-aware-offer-check-for-willett-hw)) | P14-55, P14-54 | research labs |
| **P14-58** | C5 threshold rule that does not use the minimum real score (gap 172, done 2026-11-21, [details](#p14-58-c5-threshold-rule-without-the-minimum-real-score)) | P14-55, P14-49 | research labs |
| **P14-59** | Ship the P14-58 C5 threshold in the `willett-hw` manifest: user decision (open gap 182, [details](#p14-59-ship-the-p14-58-c5-threshold-in-the-willett-hw-manifest)) | P14-58, P14-56 | research labs |
| **P14-60** | Ship the `lm_beam_direction` offer gate in the `willett-hw` manifests, only if gap 189 passes (open gap 190, [details](#p14-60-ship-the-lm_beam_direction-offer-gate-in-the-willett-hw-manifests)) | P5-36, P14-56 | research labs |
| **P14-61** | Switch the scorer and the leaderboard to the adopted safe-WPM v0.2 (open gap 196, [details](#p14-61-switch-the-scorer-and-the-leaderboard-to-the-adopted-safe-wpm-v02)) | P14-26, P14-28, P15-29 | research labs, small teams |

#### P14-01 Pretrained decoders, one-line load and decode
- **Serves:** small teams, research labs ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** `pip install fidetype` gives decoders for the public datasets that we use. One line loads a model. One line decodes a recording into NTS.
- **Deliverable:** a `fidetype.pretrained` module (name to decide). Example shape: `m = fidetype.pretrained.load("t15-speech"); stream = m.decode(path)`. Models:

  | Model | Data | Data licence | Weights status |
  |---|---|---|---|
  | Implant speech (T15) | Brain-to-Text '25 | CC0 1.0 | Clean. Can ship after P14-02 |
  | Implant handwriting | Willett handwriting 2021 | CC0 1.0 | Clean. Needs a trained decoder first |
  | Wrist EMG typing (clean) | Toronto sEMG or KT-sEMG | CC BY 4.0 (attribution) | Clean, with attribution in the model card |
  | Wrist EMG typing (emg2qwerty) | emg2qwerty | CC BY-NC-SA 4.0 | **Research only.** Never in the wheel. Separate opt-in download. The user must accept the licence. The weights keep the share-alike terms |

  Licence sources: [`LICENSES/DATA.md`](../../LICENSES/DATA.md), [Willett handwriting](../entities/willett-handwriting-2021.md), [KT-sEMG](../entities/kt-semg-dataset.md), [emg2qwerty](../entities/emg2qwerty.md).
- **Rules:** weights are not in the git repository and not in the wheel. The package downloads them on first use and checks a SHA-256. Each model card states the data, the licence, the metrics and the limits. Each output stream carries `decoder.weights_sha256` and the licence flag of the [provenance ledger](../concepts/provenance-ledger.md) (P5-03). DATA.md rule 1 ("no trained weights") changes only after P14-02.
- **Depends on:** M4-12 (T15 decoder), P4-01 (replay adapters), P11-01 (EMG decoders), P2-06 (packaging), P5-03 (licence flags).
- **Done when:** on a clean machine, `pip install fidetype` and two lines decode one test file of each clean dataset into NTS that passes the conformance level `provenance`. A fresh subagent with no context does this from the README alone. The metrics in each model card match a rerun. No weights are in the repository.
- **Status (2026-11-19): in progress** (done criterion not met: the weights are not hosted, so the clean-machine README test waits for P14-02; gap 98 = P14-30). Built ([docs](../../docs/pretrained-decoders.md), code [`src/fidetype/pretrained/`](../../src/fidetype/pretrained/__init__.py), commit `2442cbd`): `fidetype.pretrained.load(name)` (alias `fidetype.decoders.load`) -> `.decode(file or array)` -> NTS streams at level `provenance` (`decoder.weights_sha256`, `data.licence`, `data.research_only`), `.guard()` -> the committed trust config, CLI `fidetype decoders list|info|path|verify|decode`. One manifest per model (input spec, files with SHA-256 + size + empty `url` slot, FEP-0010 licence keys, proposed weights licence, metrics, limits). Weights load from `weights=`, `FIDETYPE_PRETRAINED_DIR` or `~/.cache/fidetype/pretrained`; none in git or the wheel (CI checks the wheel). Licence gate: `emg2qwerty-p11-01` (CC BY-NC-SA 4.0) refuses without `accept_research_only=True`. NumPy runtimes, no torch. Models: `t15-m4-13`, `t12-v2`, `kt-semg-lda`, `emg2qwerty-p11-01` available locally; `willett-hw` (gap 101 = P14-33) and `toronto-semg-cnn` (gap 100 = P14-32) planned; T12 guard not packaged (gap 99 = P14-31). Rerun of the card metrics ([results](../../experiments/2026-11-19-p14-01-pretrained/results.md)): T15 val_eval PER 0.1210 (card 0.1210), guard decisions equal to P14-05 on 701 / 701 (104 commits, 17 wrong); T12 test PER 0.2695 (0.269); emg2qwerty generic prompt CER 0.5831 (0.5832); KT run28 key accuracy 0.242 (0.248, other timing path). Hosting = user step, [publishing checklist section J](../../docs/publishing-checklist.md).

#### P14-02 Weight release decision and hosting
- **Serves:** small teams, research labs ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** a recorded user decision on where the weights live (for example, GitHub release assets or a model hub) and on the change to DATA.md rule 1.
- **Deliverable:** the decision in the wiki. Agents prepare the model cards and the upload script. The user creates the accounts and does the upload.
- **Depends on:** P14-01, P2-07 (registry accounts), M7-09 (PyPI release).
- **Done when:** clean weights download from the chosen host with matching SHA-256. **`externally_blocked`** (user decision and accounts).
- **Decision (user, 2026-11-22, "all recommended"; [publishing checklist](../../docs/publishing-checklist.md) section J):** D10 host = GitHub release assets for the clean models; D11 licence = CC0-1.0 for `t15-m4-13`, `t12-v2`, `willett-hw` and CC-BY-4.0 for `kt-semg-lda`; D12 = the research-only `emg2qwerty-p11-01` weights are never hosted. DATA.md rule 1 and the manifest `weights_status` fields say so. Only the decision is recorded: no weights are uploaded and no release exists.
- **Next step (needs a final user yes before the upload):** checklist steps J-2 to J-5: check the SHA-256 of each local file, create the release `weights-v1` with the clean files and `LICENSE-WEIGHTS.md`, fill the manifest `url` fields, test the download. Status stays `externally_blocked` until the user says yes to the upload.
- **Decision (user, 2026-11-27):** the release comes later. Order: a licence audit ([P14-67](#p14-67-licence-audit-before-the-pretrained-weights-release)), then a better `willett-hw` decoder ([P14-65](#p14-65-repackage-the-willett-hw-decoder-with-the-tuned-r-recipe)), then the user's explicit yes.
- **User decision (2026-11-29):** the weights wait for the licence audit [P14-67](#p14-67-licence-audit-before-the-pretrained-weights-release) (done) and [P14-65](#p14-65-repackage-the-willett-hw-decoder-with-the-tuned-r-recipe), then the final user yes. `toronto-semg-cnn` joins the planned release under CC-BY-4.0.

#### P14-03 Trust layer as a drop-in wrapper
- **Serves:** BCI companies, research labs, small teams ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** any team adds the trust layer to its own decoder with no change to the decoder. Bring your own logits or n-best lists. Get COMMIT / OFFER / WITHHOLD with a stated wrong-commit guarantee.
- **Deliverable:** one wrapper API (example shape: `guard = fidetype.trust.wrap(calibration_set, alpha=0.05)`; `decision = guard(logits_or_nbest)`); a calibration helper that fits on the user's own held-out data; a printed guarantee sheet (α, δ, method, number of calibration items, assumptions); a quickstart page "add trust to your decoder in 10 minutes". The wrapper reuses the [CTC-logits adapter](../concepts/ctc-logits-adapter.md) and the [text n-best adapter](../concepts/text-nbest-adapter.md). It adds no new trust maths.
- **Depends on:** P4-07 (generic adapters), P5-02 (guarantees), P5-07 (trust v5 recipe), M2-19 (re-tuned LTT config), P8-02 (quickstarts; this quickstart is one of them).
- **Done when:** a fresh subagent goes from the quickstart to a calibrated wrapper on its own logits in 10 minutes or less (timed). It works for logits and for n-best input. On two public replay sets, the held-out wrong-commit rate is at or below α at the stated confidence. Unit tests and the quickstart code run in CI.
- **Status (2026-11-15):** API done: `fidetype.trust.calibrate` / `wrap` / `load`, `TrustGuard.decide` ([`src/fidetype/trust/dropin.py`](../../src/fidetype/trust/dropin.py)); logits and n-best; Paper 1 v4 LTT recipe, commit gate always on, uniform + shuffled null controls refuse a failing config (`NullControlError`); guarantee sheet and JSONL audit log. Docs: [quickstart](../../docs/trust-quickstart.md), [guarantee sheet](../../docs/trust-guarantee.md). Tests in CI (`tests/test_trust_dropin.py`, includes the quickstart n-best route). **Done (2026-11-16):** timed fresh-agent quickstart run 9.0 min (target 10; fixes from it: Windows long-path clone note, honest install time, commit-gate warning on the sheet, plain-text reasons, optional `guard_settings`). Replay validation ([experiment](../../experiments/2026-11-16-p14-03-replay-validation/results.md)), alpha 0.05: T15 (by trial) 2/701 commits, wrong-commit 0.0029 [CP95 0.0003, 0.0103]; T12 (by session) 25/400 commits, 0.0375 [0.0211, 0.0611]; null controls pass on both. Both point estimates are below alpha (pre-declared rule); the T12 CP95 upper bound is above alpha (drift across sessions; one draw). API fix from the validation: `stream_texts=` for decoders whose tokens are not the text characters (frame temperature). Not covered: n-best input on a public set (synthetic only), non-implant modalities.

#### P14-04 Live decode from lab tools
- **Serves:** research labs, small teams ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** a lab that already uses LSL, BrainFlow or an OpenBCI board gets live NTS from one command.
- **Deliverable:** a CLI and API path (example shape: `fidetype live --source lsl|brainflow --board <id> --model <name> --trust <config>`). It joins the P4-02 adapters (LSL exists: `src/fidetype/adapters/lsl.py`; the BrainFlow → LSL bridge exists: `src/fidetype/adapters/brainflow_bridge.py`), a P14-01 model and the P14-03 wrapper. OpenBCI boards (Cyton, Ganglion) go through their BrainFlow board ids. P14-04 adds only the end-user path. The adapters stay in P4-02.
- **Note:** our pretrained models do not transfer to a new device or a new person without calibration. So the live test checks the plumbing (synthetic board, LSL replay of a public recording). Replay checks the decoding quality.
- **Depends on:** P4-02, P14-01, P14-03. Real boards: P4-06.
- **Done when:** in CI, the BrainFlow synthetic board and an LSL replay of a public recording each give valid NTS end to end, with trust decisions, from one command. The test on a real OpenBCI board is part of P4-06 (**externally blocked**, hardware).
- **Status (2026-11-16): done**, with one gap. `fidetype live --source {synthetic,brainflow,lsl}` ([docs](../../docs/live-decode.md), code `src/fidetype/live/`): ring buffer → key windows (onset markers or fixed hop) → model (KT-sEMG reference features + causal z-score + LDA) → key beam search → drop-in guard (`fidetype.trust.load`, n-best input) → one line per decision + NTS file (trust-ready and provenance pass). Packaged demo model and guard `builtin:synthetic-keys` (our synthetic signal, no real data); KT-sEMG model + guard made locally by `fidetype live train-kt` (CC BY 4.0, not committed); `replay-kt` / `replay-synthetic` publish over LSL. CI: core tests with no optional package, plus job `live` with the real BrainFlow Synthetic board and a real pylsl loopback. Added latency per window well below 1 ms, per decision a few ms ([results](../../experiments/2026-11-16-p14-04-live/results.md)). **Gap:** the CI LSL replay uses a synthetic recording, not a public one (a recording cannot go into the repository): P14-11.

#### P14-05 Headline metric: safe words per minute
- **Serves:** research labs, BCI companies ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** one number that says what a user gets: words per minute of committed text, at a wrong-commit rate that the trust layer guarantees (working name "safe WPM at α").
- **Deliverable:** a metric definition on [error metrics](../concepts/error-metrics.md): committed correct words per minute; the entry states α, δ and the method; the measured wrong-commit rate on test is shown next to it; the no-BCI eWPM baseline stays. The scorer computes it. The leaderboard shows it as a column. **No new leaderboard:** this is a column in the P6 leaderboard and in the P13 guarantee reporting.
- **Depends on:** P6-02 (scorer), P6-03 (leaderboard site), P13-02 (guarantee reporting).
- **Done when:** the scorer gives safe WPM for our baselines on at least 3 tracks. Entries whose measured wrong-commit rate is above their stated α are marked. The required shuffled and null controls are shown next to it.

#### P14-06 Visible demo: recorded EMG to text
- **Serves:** all audiences (first look); small teams ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** one short demo that shows the value in 30 seconds: wrist EMG goes in, text appears on screen, and each trust decision is visible.
- **Deliverable:** a browser page and one command. A recorded EMG session (clean data: Toronto sEMG or KT-sEMG; emg2qwerty only with a "research only" label) plays at real time → P14-01 model → P14-03 wrapper → text. Committed text, offered choices and withheld segments have different marks. A screenshot and an optional screen recording. The three-device demo (P8-03) can reuse it. It does not replace P8-03.
- **Depends on:** P14-01, P14-03, P8-05 (original UI work). Later P8-03.
- **Done when:** the demo runs from one command on a clean machine. A headless Edge screenshot shows text and trust marks. The page states the dataset, its licence and that the input is a recording.

#### P14-07 Live demo with a real wristband
- **Serves:** BCI companies, small teams ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** the P14-06 demo with a live EMG wristband.
- **Deliverable:** the device choice (user), the P4-05 EMG band adapter, a per-user calibration session, a recorded live run.
- **Depends on:** P14-06, P4-05, P4-06.
- **Done when:** a live run types text with trust marks on screen. **`externally_blocked`** (the hardware purchase is the user's decision).

#### P14-08 Results write-ups
- **Status:** `done`. Eight reviewed overview anchors and seven manifest links meet the local result-link criterion. The overview accompanies this records batch. Existing results: 19ed2b6.
- **Earlier evidence:** Eight overview anchors resolve to the seven model results and the safe WPM results. All seven model manifests link to their corresponding result sections.
- **Serves:** research labs, BCI companies, clinical trials ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** credibility. Each value-first claim has a public result that anyone can rerun.
- **Deliverable:** short result pages in `experiments/` and the wiki: the models of P14-01 (metrics per dataset, controls, limits) and the safe-WPM numbers of P14-05. Each page has the exact config, the controls and a one-command rerun. The papers in the PUB track (Paper 1, Paper 2 M4-04, spec / benchmark paper P11-04) may cite them later.
- **Rule:** write-ups are not papers. They have no peer review. PUB keeps **no deadline**. P14 adds no deadline to any paper item.
- **Depends on:** P14-01, P14-05. Links to PUB (P11-04, M4-04).
- **Done when:** each P14-01 model and the P14-05 metric has a result page, linked from its model card or leaderboard column. The [overview](../overview.md) cites them.
- **Update 2026-11-30 (R-52):** in progress. `19ed2b6` adds [docs/pretrained-results.md](../../docs/pretrained-results.md) (one section per model and safe WPM); every model card links it. Left: the overview does not cite it yet.

#### P14-09 Example AAC integration
- **Status:** `done`. 6be996e3 commits the one-command recorded B2T replay into the IDLE editor, guide and CI-collected bridge test. Independent review verified the private screenshot. The outside pilot and upstream contribution remain separate.
- **Earlier evidence:** `in_progress` (2026-12-01, `04f3a0f`; recorded R-61). `python -m fidetype.aac_bridge` reads trust decisions (decision log with follow, or the `/decisions` WebSocket channel with resume) and serves only final text COMMITs read-only on 127.0.0.1:8790 (`/text`, `/segments`, `/healthz`); Asterics Grid (AGPL, process-separated) reads `/text` with a polling live element. Non-loopback refused without `--allow-remote`; Host and Origin checked. One-command demo with a fake AAC app self-check (`examples/aac-bridge/demo.py`); 37 safety tests in `tests/test_aac_bridge.py` (run in the CI suite); guide `docs/aac-bridge.md` with the licence survey (Cboard, OptiKey, Dasher, CoughDrop not usable). Done-when not met: no screenshot of a real AAC app (gap 389 = P14-101). Other follow-ups: gaps 390-396 (P14-102 ... P14-108). The AAC replay review found two blockers. The standalone Collector WebSocket still needs access restricted to the intended bridge. The retained recorded-input screenshot came from a separate IDLE harness. The documented one-command path still needs recorded-input evidence in the receiving app. The generated replay passed its focused checks.
- **Serves:** AAC app makers ([who uses Fidetype](who-uses-fidetype.md)).
- **Goal:** show that one standard input (NTS) lets any BCI drive an AAC app, as USB HID lets any keyboard drive any computer.
- **Deliverable:** an example integration of NTS into one open-source AAC or text-entry app. The app receives only COMMIT decisions (and, as an option, OFFER choices as a word list) from the collector WebSocket exporter. Candidates to check: Cboard (web AAC), Optikey (Windows eye-gaze keyboard), Dasher (text entry). This wiki has **not verified** their licences. Copyleft apps get a process-separated bridge only (WebSocket), as the P4 licence rule says. We copy no third-party code. The licence check comes first, before any code.
- **Depends on:** P3 WebSocket exporter (exists in collector v0, [collector](../concepts/collector.md)), P14-03 (trust wrapper), P14-06 (recorded EMG source). A pilot with a real AAC developer stays P10-05 (**externally blocked**).
- **Done when:** recorded EMG (or B2T '25 replay) → trust layer → the AAC app shows committed text, from one command, with a screenshot. The bridge has a replay test in CI. A short guide "connect your AAC app to NTS" exists. An upstream contribution to the app needs its maintainers: **externally blocked**.

### Exit criteria
- `pip install fidetype` plus two lines decode public data into NTS (P14-01). Clean weights are published (P14-02, externally blocked).
- The trust wrapper quickstart passes the fresh-agent 10-minute test (P14-03).
- One command gives live NTS from LSL and from the BrainFlow synthetic board (P14-04).
- The leaderboard shows safe WPM on 3 or more tracks (P14-05).
- The recorded EMG demo runs from one command (P14-06). The live wristband demo is externally blocked (P14-07).
- Every P14-01 model and the P14-05 metric has a result page (P14-08).
- One open-source AAC or text-entry app shows committed NTS text through the example bridge (P14-09).

**Effort:** 25–40 agent-days (our estimate); user: about 6 h (weight hosting decision, accounts, hardware decision). **Depends on:** M4-12, P4-01, P4-02, P4-07, P5-02, P6-02, P6-03, P11-01. **Window:** 2026-11-16 → 2027-03-31, before most of P10, as the rule "demo + benchmark before outreach" needs. Items that need the user or hardware have no date.

### Open-gap items (added 2026-11-16)
The user asked that known gaps are fixed later, not forgotten. These items come from agent reports of 2026-11-16. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P14-10 Safe WPM on the remaining tracks (b2t24-t12, willett-hw, kt-semg, emg2qwerty, P11-01)
- **Gap:** 8 of the [open-gap list](open-gaps.md). Follow-up of P14-05.
- **Status:** `done` (2026-11-19).
- **Partly closed:** P6-01, commit `1d4ff8c`: exact Toronto safe WPM (participant CI) and null-commit audits at the CRC / LTT thresholds for B2T ours, B2T published and MEG.
- **Partly closed (2026-11-17):** P6-02, commit `5133e04`: scorer, baselines, safe WPM and null-commit audits for b2t24-t12 (0.48 certified), willett-hw (vacuous, partial 81/254), kt-semg (vacuous) and emg2qwerty (vacuous, research only). Only the P11-01 decoder is left (waits on the GPU). Follow-ups: P6-05, P6-06, P14-12, P14-13, P14-14.
- **Update (2026-11-19):** the P11-01 decoder exists ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md)): personalised test CER 15.09 %, 2,445 NTS streams `trust-ready`. No safe-WPM number yet: it needs a trust config on held-out streams (new item P11-09, gap 89) and a declared-subset track entry (P14-13). P14-10 stays open for this last part.
- **Depends on:** P14-05, P6-01 (done), P6-02, P11-01.
- **Source:** Commit `7d74c0f` (P14-05 safe WPM baselines; missing tracks and controls); partly closed by `1d4ff8c` (P6-01).
- **Done when:** The scorer, baselines and safe WPM exist for the tracks `b2t24-t12`, `willett-hw`, `kt-semg` and `emg2qwerty` (research only), and for the P11-01 decoder when it exists, each with its null-commit audit; or the result states why a track has no certified number. The scorer and baselines of these tracks come with P6-02. Part already closed by P6-01 (commit `1d4ff8c`): exact Toronto safe WPM with a participant CI, and null-commit audits for B2T ours, B2T published and MEG (the two B2T published entries still show "controls: no" because shuffled / zeros CER is not defined for a text-only decoder; P6-01 documents this).
- **Closed (2026-11-19):** the last part by P11-09 ([results](../../experiments/2026-11-19-p11-09-emg-trust/results.md)): the P11-01 decoder has a certified but vacuous safe WPM (0.00; 0 commits / 1,221; null-commit audit 0 / 1,221 on zero EMG; no-BCI 2.93) in the declared-subset card `emg2qwerty__p11-01-crt-subset8__guard`.

#### P14-11 CI: LSL replay of a public recording
- **Gap:** 18 of the [open-gap list](open-gaps.md) (added 2026-11-16 by P14-04). Follow-up of P14-04.
- **Status:** `done`. Commit `c3834c2` (2026-11-17): CI job `live-kt` downloads KT-sEMG run3 (53 MB, CC BY 4.0, Nokia) from Harvard Dataverse, checks SHA-256 (`tools/ci/kt-semg-run3.sha256`), caches it (`actions/cache`), trains an in-sample plumbing model, replays run3 over a pylsl loopback with `markers` and `detect` timing and checks `trust-ready` NTS with trust decisions and the replay attribution (`tools/ci/kt_lsl_replay.py`, one command). First CI run: PASS (3 decisions per timing). Nothing from the recording is committed.
- **Depends on:** P14-04 (done).
- **Source:** the P14-04 "done when" asks for an LSL replay of a public recording in CI. The repository rule forbids committed recordings, so the CI job `live` replays the synthetic typist instead. The KT-sEMG replay (`fidetype live replay-kt`) runs only on a machine with the data.
- **Done when:** a CI job downloads one small public recording with a clear licence (for example KT-sEMG `run3.csv`, 53 MB, CC BY 4.0, from Harvard Dataverse, SHA-256 checked, cached between runs), trains or loads a local model, replays the run over LSL and checks valid NTS with trust decisions from one command. Nothing from the recording is committed.

#### P14-12 Willett-hw: word LM for exact-sentence commits and full test coverage
- **Gap:** 26 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P14-10, P6-02.
- **Status:** `todo`.
- **Depends on:** P6-02 (done); a word LM (for example the Tatoeba word LM of the T12 v2 recipe, or the published 50k-word n-gram); P15-08 (Willett decoder of our own, for full coverage). 2026-11-19: P14-33 (done) packages one, `willett-hw` (greedy CER 0.305, local weights). Its training pool holds 193 of the 254 track test trials, so full coverage needs a retrain on the track train split (or a scoring on the P14-33 test blocks).
- **Source:** Commit `5133e04` (P6-02: 3 of 81 raw RNN sentences exactly right; the built-in word-list beam keeps no candidate on 59 of 81 trials; published RNN output covers only 81 of 254 test trials).
- **Gap detail:** The Willett entry uses the published real-time RNN output. Without a word LM only 3 of 81 sentences are exactly right, so the guard finds no certified threshold. The published output exists for only 81 of the 254 test trials (closed-loop trials), so the entry is partial.
- **Done when:** A willett-hw entry decodes with a word LM and reports exact-sentence accuracy and the guard result (certified or vacuous, with numbers). Full coverage of the 254 test trials needs our own decoder on the neural data (P15-08 or later); until then the entry stays marked `[partial: 81/254]` and the results say so.

#### P14-13 Conformant EMG baselines without oracle key timing (kt-semg, emg2qwerty)
- **Gap:** 27 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P6-02, P14-10.
- **Status:** `todo`.
- **Depends on:** P11-01 (continuous EMG decoder); P4-10 (live key-onset detector).
- **Source:** Commit `5133e04` (P6-02: the kt-semg and emg2qwerty LDA baselines take key times from the key log; the track task gives no key times at test).
- **Gap detail:** The P6-02 EMG baselines cut key windows at the logged key times (oracle timing). The track task does not allow this. So they are reference entries only, not conformant entries.
- **Done when:** kt-semg and emg2qwerty (research only) each have an entry whose decoder sees only the EMG at test (no key times): the P11-01 continuous decoder or a decoder with a causal onset detector (P4-10). The entry is scored with the v0.2 scorer with both controls, and the oracle-timing entries are marked `reference (oracle timing)` on the board.
- **Update (2026-11-19):** the P11-01 continuous decoder exists ([results](../../experiments/2026-11-16-p11-01-emg-decoder/results.md), benchmark section). No entry yet, for three reasons: (1) its generic model trained on 96 of the 104 emg2qwerty track test sessions, so only a declared-subset entry on the 8 P11-01 test users is clean; (2) no writer maps its 98 ASCII-key CTC tokens to the track's `KeyboardEvent.code` units; (3) the guard needs a trust config (P11-09, gap 89).
- **Update (2026-11-19, P11-09):** emg2qwerty part done: declared-subset entries `emg2qwerty__p11-01-crt-subset8__guard` / `__always-commit` (8 track-test sessions; the decoder sees only the EMG; key-code writer `fidetype.adapters.emg2qwerty.tokens_to_codes` / `merge_to_key_ctc`; v0.2 scorer with both controls): key error rate 0.179 [0.145, 0.214], guard vacuous ([results](../../experiments/2026-11-19-p11-09-emg-trust/results.md)). Left: kt-semg, and the `reference (oracle timing)` mark on the board.

#### P14-14 T12 safe WPM above the no-BCI reference
- **Gap:** 29 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the P6-02 report). Follow-up of P14-10.
- **Status:** `todo`.
- **Depends on:** M4-13 (stronger T15 recipe to port), P15-19 (usefulness on stronger decoders), P6-06.
- **Source:** Commit `5133e04` (P6-02: only b2t24-t12 certifies commits; safe WPM 0.48 vs no-BCI 4.00; 17 commits, 9 wrong; decoder CER 0.30).
- **Gap detail:** Only the T12 entry certifies commits, and its safe WPM (0.48) is far below the no-BCI reference (4.00). The guard keeps the wrong-commit rate at 0.010, but the decoder (CER 0.30) gives few right sentences. This is a decoder limit, the same root cause as P15-19.
- **Done when:** A b2t24-t12 entry with a stronger decoder (the M4-13 recipe ported to T12, or a P11 / P15 decoder) reports safe WPM at alpha 0.05 with its certification status next to the no-BCI reference, with both controls passing. The item closes when the safe WPM is above the no-BCI reference, or when a result states with numbers which decoder accuracy that needs and why the current decoders do not reach it.

#### P14-15 Word-decoder settings tuned without evaluation trials (T15)
- **Gap:** 35 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the T15 split audit). Follow-up of P14-03.
- **Status:** `done` (2026-11-17, pre-registration `fc8478c`; [results](../../experiments/2026-11-17-p14-15-retune/results.md)). Re-split "B2T ours" rows: **no effect**. The fit-A re-tune changed the setting in 35 of 200 re-splits (8 of 50 R3), mostly exact WER ties; after rebuilding them, 0 of 80 primary metrics moved by their CI half-width (largest 0.27 of it). Tune without the 16 `val_eval` trials: edit penalty 8 instead of 12 (exact WER tie); without `val_eval` and `val_select`: unchanged. Follow-ups P14-18 (gap 44, M4 rows) and P14-19 (gap 45, published gate, forward chain, downstream tables).
- **Depends on:** — (CPU only).
- **Source:** T15 split audit, 2026-11-17 ([page](t15-split-audit.md)), issue D.
- **Gap detail:** The 3 settings of our phoneme-beam word decoder (`lm_weight`, `edit_penalty`, `word_bonus`; grid of 12) were tuned once on 400 fixed `b2t25-t15` `cal` trials (experiments/2026-11-10-b2t25-trust, `tune.json`). The Paper 1 re-splits put 179-224 of these trials into each test set of 818. 16 of the 400 are M4 `val_eval` trials, and every M4-x word-level result on `val_eval` uses these settings (P14-03 `decode_fn`). The bias is optimistic and probably small.
- **Done when:** The tune is rerun (a) inside fit-A of at least 10 Paper 1 re-splits (R3 / R4 split files), and (b) on the 400 trials minus the HDF5 `val_eval` and `val_select` trials. If the chosen settings never change, the item closes with "no effect" in the audit page. If they change, the affected tables are rerun, and the Paper 1 drafts and M4-x results pages get a note.

#### P14-16 `fidetype live` publishes over a binding (LSL, WebSocket)
- **Gap:** 36 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P7-06). Follow-up of P14-04, P7-06.
- **Status:** `done` (2026-11-17, commit `2fd39fc`). `fidetype live --publish TARGET` (repeatable): `lsl` / `lsl:NAME` (`NTSOutlet`, now shared with `replay_to_lsl`: frames stream `NAME` + events stream `NAME.events`; `DecisionOutlet`: `NAME.decisions`), `ws://HOST:PORT/nts` (`WSProducer`), `ws://HOST:PORT/decisions` (`WSServer` + `OutputHub`); `--publish-wait`, `--publish-linger`. Decisions go on the decisions channel only (FEP-0001 section 3 r4). A failed target stops with one log line; the decode goes on. `python -m fidetype.conformance.binding_producers --target live-lsl --target live-ws` runs the CLI in a child process on loopback and records it with `nts-conform capture`; both reach NTS Trust-ready with the binding. `certified.json`: `fidetype-live-lsl`, `fidetype-live-ws` (16 entries). CI job `live`: step "fidetype live publish captures (P14-16)". Docs: [live decode 8a](../../docs/live-decode.md#8a-publish-over-a-binding---publish), [conformance](../../docs/conformance.md). New gap 42 = P14-17.
- **Depends on:** P14-04 (done), P7-06 (done: `nts-conform capture`).
- **Source:** P7-06 (2026-11-17): `fidetype live` reads raw signal over LSL but writes its NTS output (frames, hypotheses, trust decisions) only to a JSON Lines file or stdout. Other programs cannot subscribe to it live, and it has no binding producer evidence.
- **Done when:** `fidetype live` has options to publish its NTS frames + events and its trust decisions as LSL streams (FEP-0002) and / or to send them to a WebSocket server and serve `/decisions` (FEP-0004); a test captures them with `nts-conform capture` on loopback, `nts-conform check` gives a producer level with the binding, and `certified.json` lists `fidetype live` with that evidence.

#### P14-17 `fidetype live --out`: trust decisions in a separate decision log
- **Gap:** 42 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-16). Follow-up of P14-04, P14-16.
- **Status:** `done` (2026-11-17, commit `9de7e61, 1145f2e`). `fidetype live --out S.jsonl` writes a pure NTS input stream (no `trust_decision`); the new option `--decisions-out FILE` writes the FEP-0001 decision log (default with `--out`: `S.decisions.jsonl`; `none` = off). `nts-conform check` on both files: NTS Trust-ready. Validator disagreement: the v0.1 suite (`fidetype validate`, `fidetype-ts validate`, `fidetype-rs validate`) read a `trust_decision` line as an unknown event type and ignored it (6.2 rule 5); only the opt-in `fep-0001` profile tested TD-4. New core check `NTS-TD-INPUT` in all three SDKs, vector V97 (v0.1 97), RC4 amendment 4 (C.1 row TD-4). docs/live-decode.md section 8, the P14-11 CI replay (`tools/ci/kt_lsl_replay.py`: `nts-conform check --require-level trust-ready` on both files) and tests updated. certified.json: `fidetype-live-file` (producer, NTS Trust-ready, text). New gap 46 = P14-20.
- **Depends on:** P14-16 (done).
- **Source:** P14-16 (2026-11-17): the `--out` file of `fidetype live` holds the `trust_decision` events next to the frames and hypotheses. `nts-conform check` fails it (FEP1-TD-INPUT, FEP-0001 section 3 r4: no `trust_decision` in an input stream), so its producer level is none. `fidetype validate --level trust-ready` (the older check that docs/live-decode.md names) passes it. `--publish` already splits the two channels.
- **Done when:** `fidetype live --out` writes an input stream without `trust_decision` events, and a new option (for example `--decisions-out`) writes the FEP-0001 decision log; `nts-conform check` on both files gives NTS Trust-ready; docs/live-decode.md section 8 and the P14-11 CI replay use the new form; tests updated.

#### P14-18 M4-x word-level results with word settings tuned without val_eval trials (T15)
- **Gap:** 44 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-15). Follow-up of P14-15, P14-03.
- **Status:** `done` (2026-11-17, pre-registration `3d07cb4`; [results](../../experiments/2026-11-17-p14-18-19-followups/results.md)). **Effect, favourable:** with edit penalty 8, 14 of 166 metrics move by their CI half-width (M4-12 1 of 90: truth in n-best of shared L 40 ms; M4-01/02 11 of 72: WER at the frozen T 0.019-0.023 lower; P14-03: 2 wrong commits → 0). Every change favours edit 8, so the committed M4 rows are not optimistic. Notes on the M4-12, M4-01/02 and P14-03 pages. Downstream reruns: P14-21 (gap 50).
- **Depends on:** P14-15 (done). CPU only.
- **Source:** P14-15 ([results](../../experiments/2026-11-17-p14-15-retune/results.md)), step 3: without the 16 M4 `val_eval` trials (384 tune trials), the pre-registered rule picks edit penalty 8 instead of 12 (lm 1.0, bonus 3). It is an exact WER tie (0.16477), decided by truth-in-n-best (0.5469 vs 0.5443). Without `val_eval` and `val_select` (368) the paper point stays first.
- **Done when:** the M4-12 `fixed0` `val_eval` word-level decode (P14-03 `decode_fn`) is rerun with edit penalty 8, and the word WER and the P14-03 guard rows are compared with the committed ones. If every change is below its CI half-width, close with "no effect" on the M4 results pages; else rerun the affected M4-x / M2-19 / P15-05..07 / P5-02 rows and add notes.

#### P14-19 Re-split published-gate rows, forward chain and downstream tables with per-fit word settings
- **Gap:** 45 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-15, post hoc). Follow-up of P14-15.
- **Status:** `done` (2026-11-17, pre-registration `3d07cb4`; [results](../../experiments/2026-11-17-p14-18-19-followups/results.md)). Re-split tables (published gate, guard off; 35 rebuilt splits): **no effect** (0 of 240). **Forward chain: effect** (9 of 320, plug-in rows of "ours"): with the edit-8 day-1 prefix no day has a CP lower bound above α; LTT max V3 ours 2/13 → 1/13, published 1/13 → 0/13. Downstream: A2 day 34 (same prefix), two formal effects (joint LTT with 2 committing splits; population risk with a resampling-only CI); per-day, reuse, cleanup, no-guard, bonus, M3-01/02, trust v5: no effect. Correction notes on the pages and in `papers/paper1/correction-2026-11-17-p14-19.md`. Not covered: P14-22 (gap 51).
- **Depends on:** P14-15 (done). CPU only (about 1 h per 35 rebuilt splits).
- **Source:** P14-15 ([results](../../experiments/2026-11-17-p14-15-retune/results.md), post hoc): (1) `published_plus_fn` uses our word n-best (gate score and word confidences), so the "B2T published" re-split rows also depend on the word setting; the audit called them clean. (2) The R4 forward chain (V1, V2, V4) tests on whole days; the fit prefix "day 1 only" (30 trials, used by one test day in V1 and one in V4) picks edit penalty 8. (3) R4 population-risk, per-day, reuse, joint-LTT, no-guard, M2-18, M3-01/02, trust v5 and A2 read the same split tables (P14-15 found no effect on the guard-on "ours" tables).
- **Done when:** the published-gate tables of the 35 changed re-splits and the guard-off "ours" tables are rebuilt with each split's fit-A setting, the forward-chain day-1 prefix is rerun, and the same rule as P14-15 (change < CI half-width = no effect) is applied; "no effect" closes the item, else the tables get dated correction notes and the paper track gets a note.

#### P14-20 Streaming validators: `trust_decision` in a live input stream (TD-4)
- **Gap:** 46 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-17). Follow-up of P14-17.
- **Status:** `done` (2026-11-17). RC4 amendment 5, rule TD-14: an event-by-event consumer refuses a `trust_decision` between the header and `end` (ignored after `end`; a stream without a header is a decision log). Python `StreamingTrustLayer.push`, TypeScript / Rust `StreamValidator` and the collector `validate` processor do the same; parity test on the streaming cases S01-S06 (`spec/conformance/streaming/td-input.json`) in all three SDKs, plus V97 event by event.
- **Depends on:** P14-17 (done).
- **Source:** P14-17 (2026-11-17): the file validators of the three SDKs now refuse a `trust_decision` in an input stream (`NTS-TD-INPUT`, TD-4). The event-by-event validators still ignore it as an unknown event type: Python `StreamingTrustLayer.push`, TypeScript and Rust `StreamValidator` (and the collector `validate` processor on live input).
- **Done when:** the spec says what a streaming consumer does with a `trust_decision` in an input stream (refuse the event or ignore it and warn), and the three streaming validators do the same thing, with a parity test.

#### P14-21 M4-x rows with the T15 word decoder tuned without val_eval (edit penalty 8)
- **Gap:** 50 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-18). Follow-up of P14-18.
- **Status:** `done` (2026-11-18; pre-registration `095150c`, [results](../../experiments/2026-11-17-p14-21-edit8-rows/results.md)). Effect on 11 of 71 decided metrics (trust commit counts; no guarantee breaks). M4-13 safe WPM 2.23 -> 2.28, still below no-BCI 4.02. Deferred rows: P14-24, P14-25.
- **Depends on:** P14-18 (done). CPU only.
- **Source:** P14-18 ([results](../../experiments/2026-11-17-p14-18-19-followups/results.md)): with lm 1.0 / edit 8 / bonus 3, 14 of 166 M4 metrics move by their CI half-width (1 in M4-12, 11 in M4-01/02, 2 in P14-03). All of them favour edit 8.
- **Done when:** the M4-x word-level rows that use `val_eval` decodes of the B2T word decoder (M4-06 replays, M2-19, P15-05..07, P5-02, the M4-13 trust rows) are rerun with edit 8 or shown not to use the word decoder, compared with the P14-15 rule, and their pages carry dated notes.

#### P14-22 R3-level analyses on the re-split tables with per-fit word settings
- **Gap:** 51 of the [open-gap list](open-gaps.md) (added 2026-11-17 by P14-19). Follow-up of P14-19.
- **Status:** `done` (2026-12-16). [348de748](../../experiments/2026-12-16-p14-22-resplit/results.md) Reproduced 250 original splits, then redirected 8/50 per B2T decoder. No crossing in 80 policy checks or 272, 57 and 15 changed means in repeated splits, selective risk and v3 respectively. Fixed deployable and guard rows matched. The 40 control cells received arithmetic checks only. No new decodes, attribution refits or control streams.
- **Depends on:** P14-19 (done). CPU only (no new decodes: the rebuilt tables exist in `derived/p14-18-19/tables`).
- **Source:** P14-19 ([results](../../experiments/2026-11-17-p14-18-19-followups/results.md)): the R4 analyses, M3-01/02, trust v5 and A2 were rerun; the R3 `repeated-splits` analyze (full output), `selective-risk`, `deployable-rule`, `v3-derived` and R4 `v4-derived` guard controls read the same tables but were not rerun. Paper 1 Fig. `fig:deploy`a uses the corrected forward chain.
- **Done when:** these analyses are rerun with the redirected loader of P14-19, compared with the P14-15 rule, and their pages (and the paper correction note, if needed) carry dated notes.

#### P14-23 T15 safe WPM above the no-BCI reference with our causal decoder
- **Gap:** 53 of the [open-gap list](open-gaps.md) (added 2026-11-17 by the M4-13 rows task). Follow-up of P14-05, M4-13.
- **Status:** `done` (2026-11-19, closed by P15-22, pre-registration `7557b54`, [results](../../experiments/2026-11-19-p15-22-llm-learned/results.md)): LLM rescoring (P15-05 B1) + the learned commit score gives a **certified safe WPM v0.1 of 4.91 [4.25, 5.57]** on all 701 `val_eval` trials (13 / 701 wrong, CP95 [0.0099, 0.0315]; controls 0 / 300 and 0 / 300), clearly above the no-BCI 4.02 (the lower end of the interval is above 4.02). Before: analysis done 2026-11-18 ([analysis](safe-wpm-bottleneck.md), exploratory): the guard factor (commits 87 of 257 exactly-right sentences, x 0.32) is as large as the decoder factor (x 0.34); a perfect guard at M4-13 gives 7.23. A sentence guard needs about 159 right commits (commit rate about 0.26, error among commits about 0.12) for 4.02. Levers registered as P14-26, P5-23, P5-24, P15-22, P14-27 (gaps 66-70); the item stays open until a pre-registered lever passes. P5-23 (2026-11-18, pre-registered, [results](../../experiments/2026-11-18-p5-23-learned-confidence/results.md)): learned commit score 2.64 on all 701 `val_eval` trials (p_top1 guard 2.23; +0.42 [0.07, 0.78]), still below 4.02. P5-24 (2026-11-18, pre-registered, [results](../../experiments/2026-11-18-p5-24-prefix-commits/results.md)): prefix commits 4.87 [4.43, 5.30] under the PROPOSED v0.2 (above 4.02); v0.1 0.53 literal / 1.03 complete-only. P14-28 (2026-11-18, pre-registered sensitivity, [results](../../experiments/2026-11-18-p14-28-reading-cost/results.md)): with 0.5 s + 0.3 s/word reading cost per commit the prefix guard keeps 4.67 [4.26, 5.07] under v0.2; break-even 5.99 s per commit. Not closed: v0.2 is not adopted and no v0.1 value is above 4.02.
- **Note (2026-11-20, P15-29):** the 4.91 [4.25, 5.57] CI resamples trials for one calibration draw. With calibration variation (K = 40) T15 gives 5.18 [0.00, 6.99]: above 4.02 on average, not reliably ([results](../../experiments/2026-11-20-p15-29-calibration-ci/results.md)). Follow-up: P15-34 (gap 132).
- **Depends on:** M4-13 (done); P14-21 (word decoder with edit 8); P6-09 (full-coverage entry). CPU for the guard; a stronger decoder may need the GPU.
- **Source:** M4-13 rows ([P14-05 results](../../experiments/2026-11-16-p14-05-safe-wpm/results.md)): on T15 `val_eval` (701) M4-13 + drop-in guard gives safe WPM 2.23 (certified; 104 commits, 17 wrong, error among commits 0.163), below the no-BCI reference 4.02. The partial v0.2 entry (103 units) gives 4.07 [2.51, 5.74] vs 4.12. The published Card et al. decoder gives 12.2-13.4.
- **Done when:** a T15 entry with our causal decoder reports a certified safe WPM above the no-BCI reference on all 701 `val_eval` trials (or a full-coverage track entry), with both controls passing; or a result states with numbers which commit rate and error among commits that needs and why the current decoder and guard do not reach it.

#### P14-24 F2 and M4-13 trust-rerun rows with word-decoder edit penalty 8
- **Gap:** 62 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-21). Follow-up of P14-21.
- **Status:** `todo`.
- **Depends on:** P14-21 (done). CPU; the LLM arms need more than 1.5 GB RAM (about 2.5-4.5 GB).
- **Source:** P14-21 ([results](../../experiments/2026-11-17-p14-21-edit8-rows/results.md)): P15-05, P15-06, P15-07 and the M4-13 trust reruns (P5-02 / P15-03 / F2 on M4-13, pre-registered with edit 12) use the B2T '25 word decoder, but were not rerun with edit 8.
- **Done when:** these rows are rerun with lm 1.0 / edit 8 / bonus 3 (edit-12 references first), compared with the P14-15 rule, and their pages carry dated notes.

#### P14-25 P3-08 collector replays with edit penalty 8 and a keep-awake
- **Gap:** 63 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-21). Follow-up of P14-21.
- **Status:** `done` (2026-12-16) (004fe9ec at 21:50:43, [bdbacf83](../../experiments/2026-12-16-p14-25-collector-reference/results.md) at 22:16:26 PST). R6 review passed. With keep-awake, M4-13 reproduced 16 commits, 104 offers and 3 wrong in 120 decisions. Edit 8 gave 18 commits and 4 wrong. M4-12 committed zero at both settings, so conditional error was undefined. None of five comparisons reached its registered Wilson half-width. The terminal max_streams record and complete aggregate after validation and cleanup establish completion. Empty exit.txt left the child exit code unknown.
- **Depends on:** P14-21 (done). CPU, about 2 h real time (3 replays of 37 min).
- **Source:** P14-21: the edit-12 reference replay of M4-13 was cut by machine sleep (27 of 120 decisions, bench `duration` stop), so the edit-8 replays were not used. The prep reproduced exactly.
- **Done when:** the M4-13 reference replay reproduces 16 COMMIT / 104 OFFER / 3 wrong with a keep-awake held, and the edit-8 replays of M4-13 and M4-12 are compared with the P14-15 rule (the P14-21 queue outputs in `derived/p14-21/r6-*` may be reused).
#### P14-26 Safe WPM v0.2 proposal: prefix credit and a speech-time field
- **Gap:** 66 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-23). Follow-up of P14-05, P14-23.
- **Status:** `done` (2026-11-18, commit `00a64ba`, [proposal](../../docs/safe-wpm-v0.2-proposal.md)). v0.2 is PROPOSED, NOT ADOPTED: the user decides at the weekend; `metric_version="0.2"` switches it on; v0.1 stays the headline.
- **Depends on:** none (docs + scorer, CPU).
- **Source:** P14-23 [analysis](safe-wpm-bottleneck.md): `safe-wpm/0.1` credits only whole sentences and times the whole trial window. On T15 the window is 18.7 s per trial against 12.1 s of active speech (factor 1.51), and the correction penalty costs only 0.08 WPM.
- **Done when:** a pre-registered `safe-wpm/0.2` text defines (1) credit for a committed prefix that is a prefix of the truth, (2) the cost of a wrong prefix, (3) a `timing` field for speech-span or measured speech time next to the trial window, and (4) that v0.1 stays the headline column until the user accepts v0.2; the scorer computes both; tests; the leaderboard shows both with a note.

#### P14-27 Cost of causal smoothing on T15 and the decoder accuracy target
- **Gap:** 70 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-23). Follow-up of M4-13, P14-23.
- **Status:** `todo`.
- **Depends on:** GPU (after P11-01). One training run with centred smoothing, else the M4-13 recipe.
- **Source:** P14-23 [analysis](safe-wpm-bottleneck.md): M4-13 (causal) is 0.020 PER behind the published decoder (0.121 vs 0.101); if centred smoothing explains all of it, safe WPM gains at most about 0.7. At today's guard, 4.02 needs P(exact) about 0.66 (WER about 0.105, PER about 0.072).
- **Done when:** a pre-registered T15 run measures PER, WER, P(exact) and safe WPM with centred vs causal smoothing (same recipe, L 0), and the decoder accuracy target for safe WPM 4.02 is restated with the measured guard.

#### P14-28 Reading cost and short prefixes in safe WPM v0.2
- **Gap:** 75 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P5-24). Follow-up of P14-26, P5-24.
- **Status:** `done` (2026-11-18; scorer options + pre-registration `691d743`, [results](../../experiments/2026-11-18-p14-28-reading-cost/results.md), [proposal section 6](../../docs/safe-wpm-v0.2-proposal.md#6-reading-cost-p14-28)). Sensitivity (decisions fixed): T15 prefix 4.67 [4.26, 5.07] at 0.5 s + 0.3 s/word per commit; break-even 5.99 s per commit; m = 2 gives 4.07 at 0 s. Recommendation: adopt v0.2 with the `aac-gaze-v1` reading cost, keep m = 1. Follow-up: P14-29.
- **Depends on:** P14-26 (proposal done); the user decision on v0.2. CPU, docs + scorer.
- **Source:** P5-24 ([results](../../experiments/2026-11-18-p5-24-prefix-commits/results.md)): 181 of 465 T15 prefix commits are one word. v0.2 (like v0.1) adds no reading or checking time per commit, so many short commits may overstate the user's gain.
- **Done when:** a pre-registered sensitivity analysis reports v0.2 with a per-commit reading / checking time (from the `aac-gaze-v1` user model or the literature) and with a minimum prefix length, and the proposal states which variant it recommends.

#### P14-29 Measured checking time per commit for AAC and BCI users
- **Gap:** 77 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-28). Follow-up of P14-28.
- **Status:** `done` 2026-12-16 ([71af07df](../../experiments/2026-11-18-p14-28-reading-cost/results.md#checking-time-search-2026-12-16)). The documented search found no eligible direct checking time. The T15 prefix advantage was 2.07 safe WPM under the default assumption and 1.82 at a flat 3 seconds. The default remains an assumption.
- **Depends on:** full texts of Koester & Levine (1994, 1996) or other AAC timing studies; or a public BCI / AAC dataset with commit and confirm timestamps. CPU, literature.
- **Source:** P14-28 ([results](../../experiments/2026-11-18-p14-28-reading-cost/results.md)): the published values span about 0.01-1.35 s per commit plus 0.25-0.3 s per word, all from able-bodied users or our own `aac-gaze-v1` assumption. The T12 break-even (2.78 s per commit) is within reach of a slow user.
- **Done when:** the v0.2 reading cost default cites at least one measured checking time for AAC or BCI users (or states that none exists after a documented search), and the sensitivity table is re-read with it.

#### P14-30 Clean-machine README test of the pretrained decoders (P14-01 done criterion)
- **Gap:** 98 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-01). Follow-up of P14-01.
- **Status:** `externally_blocked`.
- **Depends on:** P14-02 (hosted weights; externally blocked, user); M7-09 (PyPI release).
- **Source:** P14-01 ([results](../../experiments/2026-11-19-p14-01-pretrained/results.md)): the registry, runtimes and reruns are done, but the weights are not hosted, so `pip install fidetype` + two lines cannot run on a clean machine yet; no fresh-agent README test was possible.
- **Done when:** on a clean machine, `pip install fidetype`, `load(name, download=True)` and `decode(file)` give NTS at level `provenance` for one test file of each clean dataset (T15, T12, KT-sEMG; Willett and Toronto when they exist), done by a fresh subagent from the README alone; SHA-256 checks pass.

#### P14-31 Packaged trust config for t12-v2 (word trigram LM in the text decoder)
- **Gap:** 99 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-01). Follow-up of P14-01.
- **Status:** `done`. **Done 2026-12-02 (`3d09acb`, review fixes `4b5c6be`; recorded R-67):** word trigram LM exported pickle-free (0 score mismatches on 20,002 sentences); guard decisions equal P14-03 on 400 / 400 test trials (stored log-probs and NumPy runtime end to end; 25 commits, 15 wrong); the t12-v2 manifest trust block is applied; packaged SHA-256 values are tested. Earlier: **Update 2026-11-30 (R-52):** code done (`19ed2b6`). The check script `experiments/2026-11-29-p14-31-t12-guard` runs after E2 ends; the manifest trust block stays null until it passes.
- **Depends on:** P14-01 (done part); the Tatoeba word trigram LM of the T12 v2 recipe (experiments/2026-11-13-confirmatory-t12-v2/wordlm.py, about 170 MB pickle: needs a pickle-free format).
- **Source:** P14-01 ([results](../../experiments/2026-11-19-p14-01-pretrained/results.md)): `t12-v2` decodes, but `guard()` raises NoTrustConfig: the committed T12 guards (P6-02, P14-03) used a word decoder with a word trigram LM that is not packaged.
- **Done when:** `load("t12-v2").guard()` returns the committed T12 guard with its exact text decoder (pickle-free LM file listed in the manifest), and its decisions on the 400 test trials equal the P6-02 / P14-03 decisions.

#### P14-32 Toronto sEMG key-press CNN in the pretrained registry
- **Gap:** 100 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-01). Follow-up of P14-01.
- **Status:** `done`. **Done 2026-12-02 (`3d09acb`, review fixes `4b5c6be`; recorded R-67):** weights exported; NumPy vs PyTorch argmax equal on 14,929 / 14,929 (max diff 2.3e-5); rerun from raw files n = 14,929, key accuracy 0.16773 (card diff 0.0), 983 / 983 provenance; manifest status `available` (weights not hosted; the release waits for D-02). Earlier: **Update 2026-11-30 (R-52):** code done (`19ed2b6`: NumPy runtime, reader, toy model). The check script `experiments/2026-11-29-p14-32-toronto-cnn` runs after E2 ends. User decision 2026-11-29: the model joins the planned weights release under CC-BY-4.0.
- **Depends on:** P14-01 (done part); experiments/2026-11-11-emg-toronto (local CNN, CC BY 4.0 data).
- **Source:** P14-01 ([results](../../experiments/2026-11-19-p14-01-pretrained/results.md)): the manifest `toronto-semg-cnn` is `planned`: no NumPy runtime and no reader of the Toronto files yet.
- **Done when:** `load("toronto-semg-cnn").decode(<Toronto file>)` gives key streams at level `provenance`, and the cross-session key accuracy reruns (card 0.168).

#### P14-33 Willett handwriting decoder of our own in the pretrained registry
- **Gap:** 101 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-01). Follow-up of P14-01.
- **Status (2026-11-19): done** (gap 101 closed). Commit `b6dd77c`, [results](../../experiments/2026-11-19-p14-33-willett-hw/results.md), [docs](../../docs/pretrained-decoders.md). `willett-hw` v1 is `available`: P15-08 run R-all-s0 (random init, Willett CC0 data only, final step 3000), exported to `willett-hw.weights.npz` (34 MB, SHA-256 `66ac6590...`, local only; the exporter refuses a run whose `licence.json` is not clean). Runtime `xbody-ctc` (NumPy: per-session z-score -> linear stem -> the shared P11-01 causal trunk); reader `read_willett_session` (`t5.*` folder or `sentences.mat`). Weights licence CC0-1.0 **provisional** (user decision D11); language `en`; not hosted (gap 98). Card metric rerun with `load("willett-hw")` on CPU: test greedy CER **0.3051** (1,052 / 3,448), equal to the PyTorch value on 80 / 80 sentences (0 edits difference; tolerance 0.002). The card states: CER 0.305 is weak, seed 1 failed (0.920), no LM, descriptive only, and the split differs from the benchmark track `willett-hw` (193 of its 254 test trials are in this model's training pool). Guard not packaged: calibration on the val blocks was stopped by low machine memory -> P14-41 (gap 121). The PyTorch-on-CPU log-prob comparison did not run (same reason). P14-12 (gap 26) and P6-06 (gap 28) can now use this decoder.
- **Depends on:** P15-08 E1a (done 2026-11-19: a Willett decoder of our own exists; the clean-track run R-all-s0 is best on val 0.258 and test 0.305 greedy CER, CC0 data only; the same recipe fails on seed 1, 0.920; [results](../../experiments/2026-11-19-p15-08-e1-cross-body/results.md)); P14-01 (done part). **Can start.**
- **Source:** P14-01 ([results](../../experiments/2026-11-19-p14-01-pretrained/results.md)): the manifest `willett-hw` is `planned`: we have no trained Willett handwriting decoder yet.
- **Done when:** a `willett-hw` manifest with weights, a runtime and a reader; its card metric reruns with `load("willett-hw")`.

#### P14-34 Language-agnostic pipeline audit (per-language config)
- **Gap:** 106 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P14-01, P14-03, P14-05.
- **Status (2026-11-19): done** (gap 106 closed). Audit `857dcf1`, code `2b5c80f`, page [docs/language-support.md](../../docs/language-support.md). The audit lists about 40 English assumptions (file:line, impact for es / zh / ar / hi, config key, risk). `fidetype.lang` ([code](../../src/fidetype/lang.py)) is a registry of `Language` objects by BCP 47 tag (`en-US` -> `en`). `en` is the default and calls the existing `VOCAB`, `normalize_text` and `str.split`, so English outputs are bit-identical; `tests/test_lang.py` pins the charset, the normalisation of 23 hard strings (also `b2t25.normalize_words` and the LLM normaliser) and safe WPM v0.1 on a committed 40-trial fixture (exact `==`). `es` (provisional): 37-class vocabulary with `ñ á é í ó ú ü ¿ ¡`, Spanish normalisation, words by spaces, rates copied from `en`. `zh` (stub): `words()`, `wpm_counts()` and `load_trials_jsonl(language="zh")` raise `WordsNotDefinedError` (or report `not-defined`); no silent WPM. The tag is in the model manifest (optional `language`, default `en`, checked) and in the trust guard (`calibrate(language=)`, `TrustGuard.language`, saved only if not `en`, so English guard files are byte-identical). A Spanish config runs end to end on synthetic CTC input (calibrate, commits with `ñ`, safe WPM, save / load). Follow-ups (config keys in files of other items or in the spec): P14-38 (gap 117), P14-39 (gap 118), P14-40 (gap 119).
- **Depends on:** — (CPU only).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" All language results so far are English: T15, T12, Willett handwriting, emg2qwerty, KT-sEMG. Only the SpanishBCBL MEG replay adapter reads non-English data (research only). English assumptions are spread over the code, for example: character sets and CTC vocabularies, word lexicons, character and word LMs, safe WPM (`words(y)` counts words separated by spaces; the correction time uses 152 characters per minute), the hallucination benchmark protocol and the no-BCI gaze reference (`aac-gaze-v1`).
- **Done when:** An audit page lists each English assumption with its file and a fix. Each assumption becomes a per-language config value (a language tag, for example BCP 47, in the trust config and the model manifest). The English defaults give the same outputs as now (tests). A Spanish config loads end to end on synthetic input.

#### P14-35 End-user typing UI
- **Gap:** 111 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P14-06, P14-09, P8-05.
- **Status:** `done`. `ffe50d1` and `0f505c8`. The acceptance criteria are met. The page receives live Collector decisions and shows committed text, offers and the supplied top-choice score. Opt-in feedback feeds the local update replay (`e9215d9`). Native controls support keyboard and switch navigation. Opt-in dwell selects through the OS pointer. Local verification included the 11-state axe scan and a headless Edge screenshot. The earlier hosted job ran both the browser replay and axe test. [Historical replay and axe job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912/job/145984062134). [Collector tests](https://github.com/zhangzibo/fidetype/actions/runs/47632519785) and [dwell tests](https://github.com/zhangzibo/fidetype/actions/runs/47632946934) were queued at 09:28 UTC. Human-device usability remains under P14-36. **Update 2026-11-30 (R-58):** code v1 committed (`4e38df7`): `fidetype ui`, a local stdlib-only typing page on loopback ([docs/typing-ui.md](../../docs/typing-ui.md)); 16 tests. The done criterion is not met yet: user actions are not fed back (P14-71), no automated WCAG check result. Follow-ups: P14-70 … P14-77, P8-11, P2-35, P1-17 (gaps 307-317). **Update 2026-11-30 (R-52):** another agent started the UI (with P14-66); no commit yet.
- **Depends on:** P14-06 (done: demo page); P3 WebSocket exporter; P14-03 (done).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" `demo/index.html` and `fidetype demo` show a recorded stream to a viewer. No app lets a user type with Fidetype. P14-09 connects an existing AAC app and P8-05 is the project site. Neither is our own typing UI.
- **Done when:** A local app (browser or desktop) receives decisions from the collector WebSocket exporter. It shows committed text, OFFER choices and confidence. The user accepts or rejects an offer and corrects committed text; each action goes back as feedback (for the P15 update loops). Accessibility: switch input, eye-gaze dwell selection, large targets, keyboard-only use, screen-reader labels (WCAG 2.2 AA, checked with an automated tool). A replay test runs in CI; a headless Edge screenshot shows the UI.

#### P14-36 Usability study of the typing UI
- **Gap:** 112 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P14-35, M6-04.
- **Status:** `externally_blocked`.
- **Depends on:** P14-35; ethics approval; volunteers, among them AAC users (external); M6-04 (real-user eWPM test; the sessions can be shared).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" The typing UI (P14-35) needs a test with real users. No item plans a usability study.
- **Done when:** A pre-registered study (tasks; measures such as SUS and task time; accessibility checks with switch and eye-gaze users) runs with consent. A results page reports the findings and the UI fixes. **`externally_blocked`** (ethics approval, volunteers).

#### P14-37 Packaged installer for end users
- **2026-12-15.** Hosted run 49663792603 verified bundled LSL with the runtime present. A clean Windows VM without the required runtime must still verify installer refusal.
- **December 12 batch.** The optional KT model checker passed eight generated checks, the component passed eleven, the simulated dialog two and the installed-model helper six. Static recheck passed for pinned export, group changes, /NOICONS and owned-file withdrawal. The VM-only shortcut transition was deselected. Verify the installed shortcut target, arguments, working directory and checker after reselection, then demonstrate collector, typing UI, model access and removal on a clean guest.
- **Gap:** 115 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P2-08, P14-35.
- **Status:** `in_progress`. **Update 2026-12-01 (R-60):** code landed; report received (R-61). `3569228` (09:03): tools/installer/build_windows.ps1 (python.org embeddable Python 3.14.10 + the Fidetype wheel + pinned numpy with hashes; Inno Setup 6.7.4 pinned and SHA-256 checked; writes the setup .exe and its .sha256; no admin rights, no paid tools, no model weights), fidetype.iss (per-user install, Start-menu entries for the typing page demo and a command prompt, optional user PATH entry, clean uninstall), test_windows_install.ps1 (silent install, --version, ui --help, headless typing page, demo, silent uninstall), .github/workflows/installer.yml (build + install test on windows-latest; artifact only, no release), docs/install-windows.md. No CI run for 3569228 was listed at the records pass. Done-when not met: no pretrained model in the installer; the collector is not named; the clean-VM install test result is not recorded yet. Earlier: User decision 2026-11-29: an unsigned installer beta first; no spend on code-signing certificates now. **Update 2026-12-01 (R-61):** report received for `3569228`. All 11 review findings fixed (`c9656e8`: isolated Python, safe folder rules, PATH type kept, PR builds not uploaded; `c4d42f1`: REG_MULTI_SZ PATH test case; `239ca8f`: uv cache off); CI green in run 46703538720. Still `in_progress`: unsigned, no model weights, no collector entry. Follow-ups: gaps 376-388 (P14-89 ... P14-100, P2-56). Decisions D-14 (public installer download) and D-15 (free code signing, SignPath Foundation).
- **Review update (2026-12-12).** The packaged installer still lacks a pretrained decoder. The three-OS desktop session run does not establish decoder inclusion.
- **Depends on:** P14-35; code-signing certificates may be needed (user-owned, as P2-07).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" Today a user installs Fidetype with `pip` or `uv`. No one-click installer exists for a person who is not a developer (an AAC user or a carer).
- **Done when:** A Windows installer (first; macOS and Linux later) installs the collector, the typing UI and a pretrained model with no Python setup and adds a start-menu entry. An install test on a clean virtual machine passes. If code signing needs certificates, the page names that user step.
#### P14-38 Language hook in safe WPM, the benchmark scorer and the hallucination protocol
- **Gap:** 117 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-34). Follow-up of P14-34.
- **Status:** `done`. `bead881`. The prefix, benchmark, safe/effective WPM and fluency paths use the language profile. Undefined word units are reported explicitly. The six English fixtures retained their legacy card bytes with adapter provenance held fixed; regional Spanish and Chinese paths passed. Spanish rate metadata remains provisional.
- **Depends on:** P14-34 (done: `fidetype.lang`).
- **Source:** [Language audit](../../docs/language-support.md), rows A3, A5, B1-B8 and section 5. These files were in edits by P15-29 and P11-13 during P14-34, so P14-34 added only `load_trials_jsonl(language=)`.
- **Done when:** `prefix_outcome`, the safe-WPM CLI, the benchmark scorer (track normaliser `lang:<tag>`, WER and `n_w`, user-model rates), the eWPM simulator and the hallucination fluency unit (per word with spaces, per character otherwise) take the language from `fidetype.lang`. A score card states `language` and `rates_source`. A language without word boundaries gives `not-defined`, not a number. All English cards and the `tests/fixtures/lang` pins stay bit-identical; `docs/safe-wpm.md` says where `words(y)` is defined.

#### P14-39 Words per minute for scripts without spaces
- **Gap:** 118 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-34). Follow-up of P14-34.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `in_progress`. 16000d3e published the proposed paired-exact-cpm/0.1 API. The generated Mandarin comparison yielded 20 and 30 characters/min with BCI and the matched ordinary input method. Both rates include the full session and credit only exactly delivered prompts. 8530d9f2 rejected the trailing-linefeed case at the common Python tag validator. The valid script and region tags retained their spelling and rates. D-29 decided 2026-12-11 (D-35): keep it as an opt-in SDK proposal pending matched user evidence.
- **Depends on:** P14-34 (done).
- **Source:** [Language audit](../../docs/language-support.md), section 4.3. Mandarin (also Japanese, Thai) has no spaces between words. `len(text.split())` gives about one word per sentence. `fidetype.lang` now refuses (`WordsNotDefinedError`), but no definition exists.
- **Done when:** a written proposal (docs page) defines the rate for such scripts: a fixed, versioned word segmenter (licence-clean, its version in the score card) or a characters-per-minute metric with a stated cross-language conversion. It gives the no-BCI reference for the unit, implements it for `zh` in `fidetype.lang` with tests, and the user decides adoption (like safe WPM v0.2).

#### P14-40 Per-language models and vocabulary registry
- **Gap:** 119 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-34). Follow-up of P14-34, P15-31, P15-32.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `in_progress`. 1c9faec preserved the English LM and trained a Spanish four-gram on 4,096 attributable Tatoeba sentences. c3bc40aa publishes draft FEP-0012 and candidate vectors for an ordered 37-class Spanish table and Unicode scalar validation. The Spanish runtime still emits an explicit vocabulary without a registered ID. Maintainer approval, registry adoption and normative Python, TypeScript and Rust conformance vectors remain open. D-31 decided 2026-12-11 (D-35): FEP-0012 is deferred; the runtime keeps sending the explicit table without an ID.
- **Depends on:** P14-34 (done); a FEP for spec 12.4 vocabulary ids and the `NTS-VT-CHAR` grapheme rule (all three SDKs).
- **Source:** [Language audit](../../docs/language-support.md), rows A4, A6-A8, C1-C5, D7, D8. The char n-gram LM indexes 28 byte symbols; lexicons are CMUdict; LLM prompts say "English"; the simulator uses English letter frequencies and a US layout; the only registered `vocab_id` is `char.b2q-28`; `NTS-VT-CHAR` counts code points, so a Hindi grapheme vocabulary fails.
- **Done when:** the char LM takes its symbol table from `Language.vocab` (English LM files unchanged), a Spanish char LM trains from Tatoeba `spa` (CC BY 2.0 FR) with tests, `Language` holds the lexicon / grapheme-to-phoneme, LLM prompt language, letter frequencies and keyboard layout keys, and a FEP registers per-language `vocab_id`s (for example `char.es-37`) and states the code-point vs. grapheme rule, with validator vectors in all three SDKs.

#### P14-41 Trust guard for willett-hw
- **Gap:** 121 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P14-33). Follow-up of P14-33.
- **Status:** `done` (2026-11-20; pre-registration + memory fix `4565cc1`, results `b26341c`, [results](../../experiments/2026-11-20-p14-41-willett-guard/results.md)). Memory: the CTC prefix beam search kept every prefix ever made (`lm_score`, `_last_id`; T^2 growth on flat null frames, 17.9 GB in a synthetic probe) and the forced alignment held a (T, S) float64 array; both fixed exactly in `fidetype.lm.beam` (caches cut to the beam; frame-wise alignment in groups); run peak 1,194 MB. Guard `tcfg-39aac48688b8bd12` (106 val sentences, alpha 0.05, delta 0.1) returned but LTT not feasible (40 LTT items < 45): offer-only, as pre-stated. Test (80 sentences): 0 commits, 77 offers, 3 withholds; safe WPM v0.1 0.00 (vacuous). Controls pass: calibrate 0/300 uniform, 0/300 frame-shuffled, 0/106 time-shuffled input; test time-shuffled and zero 0/80. Packaged as a release file (local, SHA-256 in the manifest, `trust` set, commits: never). Offers on frame-shuffled frames 77/80 (new gap 136 = P5-31); vector beam path memory (new gap 137 = P5-32).
- **Follow-up:** the guard never commits (not certified, safe WPM vacuous). A certified, non-vacuous guard is tracked as gap 138 = [P14-47](#p14-47-certified-non-vacuous-trust-guard-for-willett-hw-commits--0).
- **Depends on:** P14-33 (done); free machine memory (CPU only).
- **Source:** P14-33 ([results](../../experiments/2026-11-19-p14-33-willett-hw/results.md)): the `guard` stage (`fidetype.trust.calibrate` on the 106 val sentences, 106 time-shuffled nulls, alpha 0.05, delta 0.1) was stopped because the machine was critically low on memory while other jobs ran. `willett-hw` has `trust: null`.
- **Done when:** a guard calibrated on the val blocks is a release file of `willett-hw` (SHA-256 in the manifest, `trust` set), with its decisions on the test blocks (real and time-shuffled input) reported; or a written refusal (null control) with numbers. With greedy CER 0.305 a guard that only offers is an acceptable result. Run it on a quiet machine or with a lower-memory calibration.

#### P14-42 Device and dataset adapter catalogue and contributor template
- **Gap:** 127 of the [open-gap list](open-gaps.md) (added 2026-11-20, user decision). Follow-up of P4-15, P4-01, P4-02.
- **Status:** `done` (2026-11-20).
- **Serves:** BCI companies, research labs, small teams (contributors).
- **Depends on:** P4-15 (gap 110: device support matrix from adapter metadata), P4-01, P4-02, P4-05 (consumer-device adapters), P8-05 (docs site).
- **Source:** User decision (2026-11-20) after a comparison with LangChain history (17,256 commits: about 38 % integrations, 31 % docs, 11 % core; 3,748 contributors). Fidetype has 395 commits and 1 author. The two largest gaps are integrations and docs.
- **Goal:** A catalogue page and a machine-readable registry list every adapter and reader in the repo. Each entry gives the device or dataset, the signal type, the status (tested, experimental or planned), the licence notes and the test coverage. Planned entries cover the common non-invasive devices and public BCI datasets (from P4-05, P4-15 and P18-01). A cookiecutter-style template and a new CONTRIBUTING.md section make a new adapter a PR of about 50 lines. Each new adapter must pass a standard conformance test on synthetic data (no real recordings).
- **Done when:** The registry and the catalogue page exist and list all current adapters and readers with the five fields. CI fails when the page and the registry differ. The template and the CONTRIBUTING.md section exist. The template is used to add at least 2 new adapters, and both pass the conformance test in CI.
- **Result (2026-11-20):** done. Code `8167853`, CI run 44722287677 green. Registry `fidetype.adapters.registry`: built from the `ADAPTER_INFO` dict of each adapter module (all of `fidetype.adapters` plus `fidetype.live.sources`, `fidetype.live.replay`, `fidetype.data.spanishbcbl`) and `fidetype/adapters/planned.py`. Fields: id, kind, target (device / dataset / format), signal, status (tested / experimental / planned), real devices tested (none for all), licence notes, tests, docs. Generated [docs/adapters.md](../../docs/adapters.md) and `docs/adapters.json`: 14 tested, 3 experimental, 16 planned (devices: Muse, Unicorn, Emotiv, Neurosity, Brain Products LSL, OpenBCI real board, EMG wristbands, fNIRS, OPM-MEG; formats / datasets: XDF, BrainVision, BIDS-EEG / MOABB, GDF, inner-speech EEG, ZuCo). `python -m fidetype.adapters.registry --check`; `tests/test_adapter_registry.py` runs it in the normal pytest job, so CI fails on a stale page (no workflow change). Conformance helpers `fidetype.adapters.testing` (`assert_source_conforms` for the `fidetype live` source protocol with NTS 4.1 / 4.2 meta rules; `assert_nts_conforms` wraps the NTS conformance suite; both check `ValueError` on bad input). Template `templates/adapter/` + `python -m fidetype.adapters.registry new <id>`; the scaffolded copy passes its own conformance test (test). [CONTRIBUTING.md 7.1](../../CONTRIBUTING.md#71-add-a-new-adapter-in-about-50-lines). Two new adapters from the template, synthetic files only: `edf` (EDF / EDF+ / BDF, 96 lines, 70 code lines; test 87 / 67) and `openbci-gui` (OpenBCI GUI v5 text, 67 lines, 43 code lines; test 61 / 45). EDF is above the 50-line goal. Both are `experimental` (no real file read yet: gap 134 = [P4-16](#p4-16-real-file-check-of-the-edf-and-openbci-gui-readers)); the `fidetype live` CLI cannot select them yet (gap 135 = [P4-17](#p4-17-file-reader-sources-in-the-fidetype-live-command)). Gap 127 closed.

#### P14-43 10-minute tutorials
- **Gap:** 128 of the [open-gap list](open-gaps.md) (added 2026-11-20, user decision). Follow-up of P14-01, P14-03, P13-06.
- **Status:** `done` (2026-11-20). Three tutorials in tutorials/ (01 decode with a pretrained decoder, 02 trust guard + safe WPM, 03 score on the benchmark), each a script with a synthetic mode (no download; toy model / simulated decoder made at run time) and a documented real-data mode; pages docs/tutorials.md, docs/tutorials-01-decode.md, docs/tutorials-02-trust.md, docs/tutorials-03-benchmark.md; smoke test tutorials/test_tutorials.py and CI workflow .github/workflows/tutorials.yml (Linux + Windows, clean venv). Commit e7b6cb1. CI: green (run 44723379731: ubuntu-latest 0.4 / 62.5 / 0.2 s, windows-latest 0.9 / 94.7 / 0.4 s, all under 10 min). local CPU (Ryzen 7 9800X3D desktop, Windows, Python 3.12): tutorial 1 0.4 s, tutorial 2 79.3 s, tutorial 3 0.4 s (pinned to 2 CPUs: 0.4 / 77.9 / 0.4 s; clean venv with numpy only: 1.6 / 77.5 / 0.4 s). real-data modes on the project machine (local weights, not in CI): T15 decode 5 trials 12.4 s; T15 guard + safe WPM 65 val_eval trials 48.3 s (10 commits, 5 wrong, safe WPM 1.49 above-alpha on this small subset; all 701 trials: 2.23 certified, P14-05); KT-sEMG run28 score 47.4 s (22 / 172 units, key error 0.748, vacuous). API friction: new gaps 129 (P14-44), 130 (P14-45), 131 (P14-46). Docs: [tutorials](../../docs/tutorials.md).
- **Serves:** small teams, research labs, newcomers.
- **Depends on:** P14-01 (pretrained decoders), P14-03 (trust drop-in), P14-05 (safe WPM), P13 benchmark scorer, P14-30 (gap 98: hosted weights; until then the CI smoke test uses synthetic data), P8-05 (docs site).
- **Source:** User decision (2026-11-20) after a comparison with LangChain history (17,256 commits: about 38 % integrations, 31 % docs, 11 % core; 3,748 contributors). Fidetype has 395 commits and 1 author. The two largest gaps are integrations and docs.
- **Goal:** Getting-started tutorials (scripts or notebooks) run in less than 10 minutes on a normal laptop CPU. They use only public or synthetic data and need no hardware. There are at least three: (1) decode text with a pretrained decoder; (2) add the trust guard and read the safe WPM; (3) score a decoder on the benchmark. Each tutorial runs in CI as a smoke test on synthetic data. They extend docs/getting-started.md and docs/trust-quickstart.md.
- **Done when:** The 3 tutorials pass in CI. Each run is timed, and each takes less than 10 minutes.

#### P14-44 Pretrained API newcomer ergonomics
- **Gap:** 129 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-43). Follow-up of P14-43, P14-01.
- **Status:** `done` (2026-11-20; commits `6f7fade`, `7c455b7`, `9ebf38a`; CI: tests run 44878237413 and tutorials run 44878237441, green): `toy_model` / `make_toy_manifest`, `n_items` plus a clear `IndexError`, `decode` / `decode_file` with deprecation (`decode(path)` warns), one guard entry point `model.decide(stream)`, the `[hdf5]` extra; tutorial 1 uses them. Follow-ups: gaps 147 = [P14-51](#p14-51-toy-models-for-the-xbody-ctc-crt-ctc-and-key-lda-runtimes), 148 = [P14-52](#p14-52-kt-semg-item-count-from-the-key-log-alone).
- **Source:** P14-43 ([tutorial 1](../../docs/tutorials-01-decode.md#api-friction-found-while-writing-this-tutorial)): (1) no toy-model helper: to try the API without weights, a user must know the GRU parameter names and write a manifest with a SHA-256 by hand; (2) no item count, and `decode_file(indices=...)` past the end raises a bare `IndexError`; (3) `decode()` returns one stream for an array and a list for a file; (4) the guard input differs per model (`stream.log_probs` vs `model.nbest(stream)`); (5) `h5py` comes with the extra `emg2qwerty`, also for T15 / T12 files.
- **Done when:** `fidetype.pretrained` has a documented toy model (for example `toy_model(runtime)`), an item count or a clear error for bad indices, one guard entry point per stream (for example `model.decide(stream)`), and an `h5py` extra with a neutral name; tutorial 1 uses them and still passes the P14-43 smoke test.

#### P14-45 TrustGuard decisions to safe WPM in one call
- **Gap:** 130 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-43). Follow-up of P14-43, P14-03, P14-05.
- **Status:** `done` (2026-11-20; commits `6f7fade`, `7c455b7`, `9ebf38a`; CI: tests run 44878237413 and tutorials run 44878237441, green): `fidetype.benchmark.safe_wpm.from_decisions(...)` gives exactly the report of the manual route (equality test in CI); tutorial 2 uses it. Module path: `fidetype.benchmark.safe_wpm`.
- **Source:** P14-43 ([tutorial 2](../../docs/tutorials-02-trust.md#api-friction-found-while-writing-this-tutorial)): from `TrustResult`s to safe WPM a user builds five parallel lists by hand, passes `guard.sheet.to_dict()` through two benchmark functions (`guarantee_from_sheet`, `controls_from_sheet`), and must pick the benchmark text normaliser for the correct / wrong test.
- **Done when:** one documented call (for example `fidetype.trust.safe_wpm(guard, results, truths, neural_s, normalizer=...)`) gives the same report as the manual route on the tutorial 2 data (exact equality test in CI), and tutorial 2 uses it.

#### P14-46 Benchmark glue for custom splits and pretrained decoders
- **Gap:** 131 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P14-43). Follow-up of P14-43, P6-02, P14-01.
- **Status:** `done` (2026-11-20; commits `6f7fade`, `7c455b7`, `9ebf38a`; CI: tests run 44878237413 and tutorials run 44878237441, green): `build_truth(split=)`, `KeyLdaDecoder.track_nbest` / `code_nbest` / `codes_from_text`, `scope` in `guarantee_from_sheet`, KT truth from the key logs only, and the cards in the package (`leaderboard.results_dir`, `committed_results`); tutorial 3 uses them. Follow-up: gap 149 = [P14-53](#p14-53-tutorial-3-real-mode-re-run-after-the-p14-46-changes).
- **Source:** P14-43 ([tutorial 3](../../docs/tutorials-03-benchmark.md#api-friction-found-while-writing-this-tutorial)): (1) `build_truth()` has no `split=` (custom or synthetic splits need hand-built truth rows; the tests monkeypatch `load_split`); (2) `kt-semg-lda` n-best text is screen text, the `kt-semg` track wants key codes, and no converter exists; (3) `guarantee_from_sheet()` output is not a valid submission guarantee (no `scope`, `calibration_split`); (4) `build_truth("kt-semg")` needs every `runN.csv` (about 20 GB) although the truth uses only key logs and start times; (5) the committed leaderboard cards are not in the package.
- **Done when:** `build_truth(..., split=)` exists; a pretrained model can give track-space n-best text (at least `kt-semg-lda`); a guard sheet converts to a valid submission guarantee in one call; KT truth needs only the key logs and start-time files; tutorial 3 uses these and still passes the P14-43 smoke test.

#### P14-47 Certified, non-vacuous trust guard for willett-hw (commits > 0)
- **Gap:** 138 of the [open-gap list](open-gaps.md) (added 2026-11-20 after P14-41). Follow-up of P14-41.
- **Status:** `done` 2026-12-16 ([809a3de9](../../experiments/2026-11-29-p14-65-willett-hw-v2/results/notes-2026-12-16-certification-limits.md)). Both releases have 40 LTT items. Even zero losses give 0.128512 above 0.10. Both had zero test commits and vacuous safe WPM. Only 122/720 whole-session size orders reach 45. No such refit ran. P14-133 remains open.
- **Evidence:** 2026-11-20 (P14-48, results `28870eb`): the LM-readout guard `tcfg-8fa3866deec917f3` is still offer-only (40 < 45 LTT); the offered top-1 improved from 0 / 80 to 12 / 77 exact.
- **Evidence:** 2026-11-21 (P14-49, results `dcc344b`): the guard on the Willett-blocked LM with gate C5, `tcfg-26ae951a20a0cddd`, is still offer-only (40 < 45 LTT), 0 commits; offered top-1 12 / 77 exact. 2026-11-21 (P5-31, `367ad72`): the dependency P5-31 is now available; both `willett-hw` guards fail the offer null control only on frame-shuffled frames (297 / 300 and 289 / 300); see gap 150 = [P14-54](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw).
- **Evidence:** 2026-11-21 (P14-54, results `2c0692f`): both `willett-hw` guards' offer lists now pass the offer null control with the `coherence` offer gate. Still 0 commits, so this item stays open.
- **Evidence:** 2026-11-21 (P14-55, results `0188deb`): gate robustness confirmed (C5 and both offer gates pass on 10 new null draws and new null types). Still 0 commits.
- **Serves:** research labs.
- **Depends on:** about 120 or more calibration sentences (more Willett handwriting data or a different split design); a stronger decoder (gap 26 = [P14-12](#p14-12-willett-hw-word-lm-for-exact-sentence-commits-and-full-test-coverage), gap 120 = [P15-33](#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms)); gap 136 = [P5-31](#p5-31-null-control-for-offers) (null control for offers).
- **Source:** P14-41 ([results](../../experiments/2026-11-20-p14-41-willett-guard/results.md)): the packaged `willett-hw` guard never commits. It is not certified: with 106 val sentences the LTT half has 40 items, and 45 are needed at alpha 0.05. Test safe WPM v0.1 is 0.00 (vacuous). Gap 121 closed under its pre-registered rule (an offer-only guard was acceptable). The user's standing rule keeps the gap tracked until it is truly met.
- **Done when:** a pre-registered run packages a `willett-hw` guard that is certified (LTT feasible) and commits on the test blocks (commits > 0) with a non-vacuous safe WPM v0.1, with the null controls passing (commits and, after P5-31, offers); or numbers say why not.

#### P14-48 willett-hw with the same-LM readout and a no-signal gate
- **Gap:** 144 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P15-25). Follow-up of P14-33 and P15-25.
- **Status:** `done` (2026-11-21; orchestrator decision: D1 is now met by the P14-49 gate C5, results `dcc344b`: N1' time-shuffled 2, zero 0, uniform 0 of 80 emit; N2 frame-shuffled CER 0.881. D2 re-stated for the Willett-blocked LM (overlap none). D3: guard `tcfg-26ae951a20a0cddd`, not certified, offer-only).
- **Evidence:** P14-48 run 2026-11-20 (pre-registration `59c32ea`, code `f14b5b4`, results `28870eb`, [results](../../experiments/2026-11-20-p14-48-willett-lm-readout/results.md)): opt-in F readout packaged (`m.text(stream, readout="lm")`, `fidetype.pretrained.lmreadout`); test CER 0.1734 ungated (= P15-25, 80 / 80 same text), 0.1760 gated; D2 and D3 met. N1 fails: the gate lets 13 / 80 time-shuffled test inputs emit text (limit 4); uniform and zero 0 / 80; N2 pass (frame-shuffled CER 0.883). Guard `tcfg-8fa3866deec917f3` re-calibrated: not certified (40 < 45 LTT), 0 commits, 77 offers (12 exact), safe WPM 0.00 vacuous; commit controls pass. Blocked by gap 145 = [P14-49](#p14-49-no-signal-gate-for-willett-hw-that-stops-time-shuffled-input); the Willett-blocked LM is gap 146 = [P14-50](#p14-50-willett-blocked-tatoeba-lm-as-the-willett-hw-lm-readout).
- **Serves:** research labs.
- **Depends on:** P15-25 (done); P14-33 (`willett-hw` package, R-ball-s0 weights); the P14-41 guard; feeds gap 138 = [P14-47](#p14-47-certified-non-vacuous-trust-guard-for-willett-hw-commits--0).
- **Source:** P15-25 ([results](../../experiments/2026-11-20-p15-25-e1-same-lm/results.md)): with decoder F (Tatoeba 6-gram, w 0.5, beta 1, beam 8) the packaged decoder falls from test CER 0.305 (greedy) to 0.173. On uniform log-probs F emits one token per frame (4,100 of 4,100), so the LM readout needs a no-signal gate before any commit.
- **Done when:** `willett-hw` offers the F readout with a no-signal gate (null controls pass), the card states the LM licence (CC BY 2.0 FR, attribution) and the test overlap, and the P14-41 guard is re-calibrated on the new readout with its numbers reported.

#### P14-49 No-signal gate for willett-hw that stops time-shuffled input
- **Gap:** 145 of the [open-gap list](open-gaps.md) (added 2026-11-20). Follow-up of P14-48, P11-12.
- **Status:** `done` (2026-11-21; pre-registration and code `76747e8`, results `dcc344b`, [results](../../experiments/2026-11-20-p14-49-willett-gate-blocked-lm/results.md)). Val-only selection chose gate C5 (logistic score: peak, neg-entropy, non-blank share, kps, log(1 + n_keys)). Test: time-shuffled 2 / 80, zero 0 / 80, uniform 0 / 80 emit; real gated 1 / 80; N2 pass (0.881). Packaged as the default LM-readout gate. Guard `tcfg-26ae951a20a0cddd`: not certified, offer-only. Frame-shuffled frames pass C5 (79 / 80): follow-up gap 150 = [P14-54](#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw); robustness: gap 151 = [P14-55](#p14-55-robustness-check-of-the-willett-hw-gate-c5).
- **Serves:** research labs.
- **Depends on:** P14-48 (done run, gate failed N1); val blocks only; CPU. Blocks gap 144 = P14-48.
- **Source:** P14-48 ([results](../../experiments/2026-11-20-p14-48-willett-lm-readout/results.md)): the P11-12 count gate (n_keys >= 7, kps 0.425-2.834) lets 13 / 80 time-shuffled test inputs emit text (limit 4).
- **Ideas:** the share of non-blank frames, or the emission rate against the length of the LM text.
- **Done when:** a separately pre-registered, val-only gate gets time-shuffled, zero and uniform input each to at most 4 / 80 emitting, with real input gated at most 5 %.

#### P14-50 Willett-blocked Tatoeba LM as the willett-hw LM readout
- **Gap:** 146 of the [open-gap list](open-gaps.md) (added 2026-11-20). Follow-up of P14-48, P15-38.
- **Status:** `done` (2026-11-21; pre-registration and code `76747e8`, results `dcc344b`, [results](../../experiments/2026-11-20-p14-49-willett-gate-blocked-lm/results.md)). The manifest LM is the Willett-blocked LM (SHA-256 row `d7f6e829...059261`, local read-only, test overlap none). Test CER 0.1743 ungated (= P15-38 on 80 / 80), 0.1746 gated; null controls and guard re-measured.
- **Serves:** research labs.
- **Depends on:** P15-38 (done; local `derived\p15-38\eng_tatoeba_6gram_mkn_noE2Q_noWillett.npz`, sha256 d7f6e829...); can be done with P14-49; CPU.
- **Source:** P14-48 and P15-38 (2026-11-20): the packaged readout uses `eng_tatoeba_6gram_mkn_noE2Q.npz`, which holds 13 of 80 Willett test sentences; P15-38 built an LM with every Willett text blocked.
- **Done when:** the Willett-blocked LM is the `willett-hw` LM readout (local release file with a SHA-256 row, no test overlap), and the CER, the null controls and the guard are re-measured.

#### P14-51 Toy models for the xbody-ctc, crt-ctc and key-lda runtimes
- **Gap:** 147 of the [open-gap list](open-gaps.md) (added 2026-11-20). Follow-up of P14-44.
- **Status:** `done` (2026-11-21; commit `8ab2cb2`; CI `tests` run 44895851514 green). `toy_model(runtime)` works for `gru-ctc`, `xbody-ctc`, `crt-ctc` and `key-lda` (random weights made in code, CC0, < 2 MB, nothing generated is committed). API now `toy_model(runtime="gru-ctc", folder=None)` (API not yet released). Tests: `tests/test_toy_models.py` (9) + `test_api_ergonomics`, 19 pass.
- **Serves:** small teams, newcomers.
- **Depends on:** P14-44 (done). Low priority.
- **Source:** P14-44 (2026-11-20, commits `6f7fade`, `9ebf38a`): `toy_model` exists only for the `gru-ctc` runtime.
- **Done when:** `toy_model(runtime)` works for `xbody-ctc`, `crt-ctc` and `key-lda`, with a test for each.

#### P14-52 KT-sEMG item count from the key log alone
- **Gap:** 148 of the [open-gap list](open-gaps.md) (added 2026-11-20). Follow-up of P14-44, P14-46.
- **Status:** `done` (2026-11-21; commit `05a3f08`; CI `tests` run 44895398281 green). `count_items("kt-semg-run")` / `n_items` read only `runN_keys.txt` and `runN_ts.txt` (the CSV is not opened; new `readers.count_kt_run`, `kt_semg.infer_utc_offset_from_keys`). The count equals `read_kt_run` on all 29 local runs; run28 count 2 ms vs 26.5 s. Tests: `tests/test_kt_count_items.py` (4). Two documented cases where the counts could differ (typing starts more than 1 h after the EMG start; a key press in the last 0.15 s) do not occur in the dataset.
- **Serves:** small teams, research labs.
- **Depends on:** P14-44, P14-46 (done). Low priority.
- **Source:** P14-44 / P14-46 (2026-11-20): KT-sEMG `n_items()` reads the whole `runN.csv`, although the count needs only the key log.
- **Done when:** KT-sEMG `n_items()` reads only the key log (and start-time file), with a test that it gives the same count.

#### P14-53 Tutorial 3 real mode re-run after the P14-46 changes
- **Gap:** 149 of the [open-gap list](open-gaps.md) (added 2026-11-20). Follow-up of P14-43, P14-46.
- **Status:** `done` (2026-11-21; commit `f797f0f`, [tutorial](../../docs/tutorials-03-benchmark.md); tutorials CI run 44888427226 green). Real mode on KT-sEMG run28 passes: 22 / 172 units, key error 0.748, eWPM 2.40 (no-BCI 2.82), 22 offers, 0 commits, safe WPM 0.00 (vacuous), all controls pass, status `scored`, 48.2 s on 2 CPUs. The key-log-only truth equals the committed truth file in all 172 rows; both committed `kt-semg` cards rescore exactly. eWPM 2.55 -> 2.40 because the tutorial now offers the top 3 instead of the top 1 (expected). Bug fixed: NaN in `card.json` -> strict JSON (null), with a test.
- **Serves:** small teams, newcomers.
- **Depends on:** P14-46 (done); local KT-sEMG data; CPU only.
- **Source:** P14-46 (2026-11-20): tutorial 3 now uses `build_truth(split=)`, key-log-only KT truth and track-space n-best; its real mode (KT-sEMG run28) was not re-run on the project machine.
- **Done when:** tutorial 3 real mode (KT-sEMG run28) runs on the project machine after the P14-46 changes, and its numbers are written in docs/tutorials-03-benchmark.md (same or explained).

#### P14-54 Frame-order-aware no-signal gate or offer check for willett-hw
- **Gap:** 150 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P14-49 and P5-31). Follow-up of P14-49, P5-31.
- **Status:** `done` (2026-11-21; CI `tests` run 44906980131 and `tutorials` run 44906980013 green; pre-registration `09def1e`, results `2c0692f`, [results](../../experiments/2026-11-21-p14-54-willett-order-gate/results.md)). Offer gate `coherence` (P5-33 `OfferGate`): built-in guard `tcfg-39aac48688b8bd12` threshold 0.004183, LM guard `tcfg-26ae951a20a0cddd` threshold 0.002821. Gated `recheck_offer_control` PASS for both: uniform 0 / 300, frame-shuffled 0 / 300 (were 297 / 300 and 289 / 300), time-shuffled 0 / 106, real 40 / 40. Test (80 sentences), each guard: real 77 / 80 offers, 0 removed by the gate; frame-shuffled 0 / 80 (was 77); time-shuffled 1 / 80; zero 0 / 80; uniform 0 / 80. Commits unchanged (0); guard files and `config_id` unchanged. Manifest `willett-hw.json`: `offer_gate` blocks on by default; gated `offer_control` (PASS) with `before_gate` kept. Limits: `coherence` checks only the frame order (not neural data of another task, not time-reversed streams); thresholds from 66 sentences of one participant.
- **Follow-up:** gap 151 = [P14-55](#p14-55-robustness-check-of-the-willett-hw-gate-c5) (done-when extended: new null types for the gate).
- **Evidence:** 2026-11-21 (P5-33, `9ce8006`, [results](../../experiments/2026-11-21-p5-33-withhold/results.md)): on `t15-m4-13` the frame-order feature `coherence` stopped frame-shuffled input fully (0 / 300 offers), against 275-287 / 300 for the per-frame features. Gap 152 closed; this `willett-hw` part stays open here.
- **Serves:** research labs.
- **Depends on:** P14-49, P5-31 (done); val blocks only; CPU. This is the `willett-hw` part of gap 152 = [P5-33](#p5-33-offer-policy-that-withholds-on-no-evidence-input-and-the-offer-control-default).
- **Source:** P14-49 (2026-11-21, results `dcc344b`, [results](../../experiments/2026-11-20-p14-49-willett-gate-blocked-lm/results.md)): frame-shuffled frames pass gate C5 on 79 / 80 test inputs and get offers on 77 / 80 (real 77 / 80). P5-31 re-check (`367ad72`): both `willett-hw` guards fail the offer null control only on frame-shuffled frames (297 / 300 and 289 / 300; real 40 / 40). The C5 features are per-frame statistics, so they cannot see the frame order.
- **Done when:** a separately pre-registered, val-only gate or offer check that reads the frame order makes both `willett-hw` guards pass `recheck_offer_control` on frame-shuffled frames (the P5-31 rule), with time-shuffled, zero and uniform input each still at most 4 / 80 emitting and real input gated at most 4 / 80; or numbers say why not. Then refresh the manifest `offer_control` blocks from the new re-check.

#### P14-55 Robustness check of the willett-hw gate C5
- **Gap:** 151 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P14-49). Follow-up of P14-49.
- **Status:** `done` (2026-11-21; pre-registration `34f3553`, results `0188deb`, [results](../../experiments/2026-11-21-p14-55-willett-gate-robustness/results.md)). Gap 151 closed. Every pre-registered rule passes. C5 over 10 new draws x 80: time-shuffled 26 / 800 emit, one-sided CP95 0.0448 (pass, small margin; cluster bootstrap 0.0475; one draw 5 / 80); near-uniform 0 / 800 (bound 0.0037); zero 0 / 80 (deterministic). Re-fit spread: no coefficient sign change over 200 half-splits and 10 re-fits; threshold `lo` ranges -1.43 to 2.00 (shipped -1.17). `coherence` offer gate, both guards, rules C1-C6 pass: time-shuffled 14 / 800 and 13 / 800, frame-shuffled 0, near-uniform 0, input time-reversed 2 / 80 and 1 / 80, real T5 `doNothing` 0 / 27, real T5 unseen straight-line session 0 / 80. Limit: log-prob frames reversed after the decoder (`rev_out`, software-fault-only input) get the same `coherence`, so the guards offer on 77 / 80 and 78 / 80. T15 / T12 data are not usable (different array and bin width). Deviation: `doNothing` has only 27 inputs (rule limit 1), stated. Nothing shipped changed; `config_id`s unchanged. No CI needed (experiment files only).
- **Follow-ups:** gap 171 = [P14-57](#p14-57-direction-aware-offer-check-for-willett-hw) (direction-aware offer check, low priority); gap 172 = [P14-58](#p14-58-c5-threshold-rule-without-the-minimum-real-score) (C5 threshold rule without the minimum real score, low priority).
- **Serves:** research labs.
- **Depends on:** P14-49 (done); CPU. Low priority.
- **Source:** P14-49 (2026-11-21, results `dcc344b`, limits): one participant, one draw of each null input, no CI. The test margin of N1' is 2 of 4. The fit used one draw of the time-shuffled input.
- **Done when:** the C5 emit counts are reported over at least 10 new draws of each null input with a 95 % upper bound on the emit rate, and C5 is re-fitted on other inner splits of the 66 val positions with the spread of its coefficients and threshold reported; or numbers say why not. Extension (2026-11-21, from P14-54): also re-check the `coherence` offer gate of both `willett-hw` guards on new null types (time-reversed streams, real data of another task or session) with a pre-registered rule.

#### P14-56 Offer-control result in the packaged manifests and model cards
- **Gap:** 153 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P5-31). Follow-up of P5-31, P14-01.
- **Status:** `done` (2026-11-21; commit `f2eb771`, updated by `9ce8006`). All four packaged guards carry the P5-31 offer-control result in their manifest (`trust.offer_control`; the `willett-hw` LM readout in `readouts.lm.trust.offer_control`) and in the `Manifest.card()` output. `tests/test_pretrained_offer_control.py` checks the values against the re-check JSON files; section in docs/pretrained-decoders.md; CHANGELOG entry. Since `9ce8006` the `t15-m4-13` block shows the gated re-check (pass) with the `before_gate` counts. The blocks are copied by hand: gaps 150 and 155 refresh them from their new re-checks.
- **Serves:** research labs, small teams.
- **Depends on:** P5-31 (done); can be done before gap 152 = P5-33; CPU.
- **Source:** P5-31 (2026-11-21, `367ad72`): the re-check results are only in `experiments/2026-11-21-p5-31-offer-control/results/recheck-*.json`. The manifests and model cards do not show them.
- **Done when:** each packaged manifest and model card shows the offer-control verdict and the offer counts per control (from `recheck_offer_control`), a test checks that the card values equal the result files, and docs/pretrained-decoders.md explains the field.

#### P14-57 Direction-aware offer check for willett-hw
- **Gap:** 171 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P14-55). Follow-up of P14-55, P14-54.
- **Status:** `done` (2026-11-21; negative result). Gap 171 closed. negative result, "numbers say why not" (pre-registration `e1f8573` 21:14, results `71f954e` 23:12, [results](../../experiments/2026-11-21-p14-57-direction-aware-offer/results.md)): the 0-threshold time-direction gate (`-nb_decay_asym`) fails its val limit (it removes 14 / 66 built-in and 19 / 66 LM real val offers; limit 3). Test (information only): `rev_out` offers 77 -> 11 and 78 -> 18 (limit <= 4); real offers removed 11 / 80 and 17 / 80 (limit 4); the P14-55 nulls keep their results (D3 pass); real LTT offers 33 and 32 of 40 (limit >= 36). Why: the per-sentence time direction is weak (79 % / 71 % majority sign). Nothing shipped. Deviations: run stopped with a STOP file at 22:49 and relaunched in the order p58 p57 score (no input or rule changed); a bug in the D3 repeat check was fixed after the first score run (no count changed).
- **Follow-ups:** gap 181 = [P5-36](#p5-36-frame-order-integrity-check-in-the-trust-layer) (frame-order integrity check in the trust layer).
- **Serves:** research labs.
- **Depends on:** P14-55 (done); val blocks only; CPU.
- **Source:** P14-55 ([results](../../experiments/2026-11-21-p14-55-willett-gate-robustness/results.md)): `coherence` is symmetric in time, so log-prob frames reversed after the decoder (`rev_out`) get the same `coherence` as real input (80 / 80); the guards offer on 77 / 80 (built-in) and 78 / 80 (LM). Only a software fault can make this input; it is outside the gap 150 null set, so no rule failed.
- **Done when:** a val-only pre-registered check stops log-prob-reversed input (`rev_out`) at <= 4 / 80 offers on test for both guards, removes <= 4 / 80 real offers, and keeps the P14-54 / P14-55 null results; or numbers say why not.

#### P14-58 C5 threshold rule without the minimum real score
- **Gap:** 172 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P14-55). Follow-up of P14-55, P14-49.
- **Status:** `done` (2026-11-21; pass). Gap 172 closed. (pre-registration `e1f8573`, results `71f954e`, [results](../../experiments/2026-11-21-p14-57-direction-aware-offer/results.md)): quantile_lo rule lo_new = max(HD_0.03(real S scores), Q_0.99(726 val time-shuffled scores)) = 0.5659 (shipped -1.1697). E1: new test time-shuffled draws d = 11..20 emit 0 / 800, CP95 0.0037 (limit 0.04); the shipped `lo` gives 18 / 800, CP95 0.0332. E2: real test gated 3 / 80 (limit 4; shipped 1 / 80). Nothing shipped. P14-58 stage 22:49:14-23:08:32.
- **Follow-ups:** gap 182 = [P14-59](#p14-59-ship-the-p14-58-c5-threshold-in-the-willett-hw-manifest) (ship `lo_new`: user decision).
- **Serves:** research labs.
- **Depends on:** P14-55 (done); val blocks only; CPU.
- **Source:** P14-55 ([results](../../experiments/2026-11-21-p14-55-willett-gate-robustness/results.md)): C5 time-shuffled emits 26 / 800, CP95 0.0448 (pass with a small margin; cluster bootstrap 0.0475; one draw 5 / 80). The threshold `lo` is the smallest real fit score: over 200 half-splits `lo` ranges from -1.43 to 2.00 (shipped -1.17), and the held-out real loss goes up to 9 / 33.
- **Done when:** a pre-registered C5 threshold rule gives time-shuffled emits with a CP95 upper bound <= 0.04 over >= 10 draws and real input gated <= 4 / 80 on test; or numbers say why not.

#### P14-59 Ship the P14-58 C5 threshold in the willett-hw manifest
- **Gap:** 182 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P14-58). Follow-up of P14-58, P14-56.
- **Status:** `done`. Done 2026-11-22, shipped (user decision "all recommended"; pre-registration `dedf60c`, results `75404c0`, [results](../../experiments/2026-11-22-p14-59-ship-lo/results.md); CPU only, 22:16-22:25): all three re-checks pass. RC1: the LM guard calibrated again with `lo_new` 0.5659 (decoder_version 3) = `tcfg-f498c0637536daec` (was `tcfg-26ae951a20a0cddd`); commit controls 0 / 300, 0 / 300, 0 / 106; 0 LTT commits; 0 test commits; real test gated 3 / 80; time-shuffled, zero, uniform emit 0 / 80. RC2: `coherence` offer gate refitted by the P14-54 rule = 0.003486 (was 0.002821); S rule pass; LTT offers 40 / 40; test nulls 0 / 80; frame-shuffled 0 / 80 vs real 77 / 80; 0 real offers removed. RC3: `recheck_offer_control` pass (0 / 300, 0 / 300, 0 / 106 vs real 40 / 40), commits match the sheet. Manifest `willett-hw` (new guard file `willett-hw.lm3.guard.json`), model card, tests, docs, changelog updated. Gap 182 closed.
- **Serves:** research labs.
- **Depends on:** P14-58 (done); the user decision (the real cost goes up); CPU.
- **Source:** P14-58 (2026-11-21, results `71f954e`, [results](../../experiments/2026-11-21-p14-57-direction-aware-offer/results.md)): `lo_new` 0.5659 gives 0 / 800 time-shuffled emits (CP95 0.0037) but gates 3 / 80 real test inputs (shipped `lo` -1.1697: 1 / 80). Shipping it changes the LM readout, the LM guard decoder, its `coherence` offer gate (fitted with the shipped C5) and the P14-56 offer-control block.
- **Done when:** the user decides. If yes: re-check the LM guard, its `coherence` offer gate (fitted with the shipped C5) and the P14-56 offer-control block of the LM readout, then change the manifest (new `config_id`). If no: record the reason.

#### P14-60 Ship the lm_beam_direction offer gate in the willett-hw manifests
- **Gap:** 190 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P5-36b). Follow-up of P5-36, P14-56.
- **Status:** `done` (2026-11-23, commit `212da07`). Gap 190 closed. Both `willett-hw` guards ship `coherence`, then `lm_beam_direction >= 0` (fixed threshold 0, not fitted). P14-56 re-checks pass for both: uniform 0 / 300, frame-shuffled 0 / 300, time-shuffled 0 / 106, real 40 / 40, commits match the sheet. Wiring on the 80 test sentences (information only): built-in real offers 77 -> 76, `rev_out` 77 -> 1; LM real 77 -> 75, `rev_out` 77 -> 2. pytest 1922 passed, 45 skipped; wording check 0. `config_id` values unchanged: built-in `tcfg-39aac48688b8bd12`, LM `tcfg-f498c0637536daec`. Behaviour change: both guards now need the local LM file. Started after the user closed gap 181 by decision (option C). Earlier note (2026-11-23): gap 189 passed only as weak evidence, so this item waited for that decision.
- **Follow-up:** gap 200 = [P5-39](#p5-39-offer-gate-identity-in-the-guard-identity) (an identity for the offer-gate list).
- **Serves:** research labs.
- **Depends on:** gap 189 = P5-37 (must pass first); P14-56 (done); CPU.
- **Source:** P5-36b (2026-11-22, results `a7bfbc8`, [results](../../experiments/2026-11-22-p5-36b-two-direction-lm/results.md)): the direction gate is in the library but not in any packaged gate list, guard file or manifest. `config_id` values unchanged.
- **Done when:** if gap 189 passes: the gate is in the manifest gate list of both `willett-hw` guards ~~(new `config_id`)~~, the `readout=` wiring passes it to the LM readout, the model cards state the gate, its rule and its cost, and the P14-56 offer-control blocks are re-checked and pass. If gap 189 fails: record the reason and close without a change.
- **Done-when amendment (user decision 2026-11-23, option A):** the clause "(new `config_id`)" is removed (struck through above). Reason: `config_id` is computed from the frozen trust config only, and by documented design an offer gate never changes it (as in P14-54). So the clause could not be met by any correct change. The gap that this leaves (two guards with different gate lists can share a `config_id`) is gap 200 = [P5-39](#p5-39-offer-gate-identity-in-the-guard-identity).

#### P14-61 Switch the scorer and the leaderboard to the adopted safe-WPM v0.2
- **Gap:** 196 of the [open-gap list](open-gaps.md) (added 2026-11-22 by the user decision on safe-WPM v0.2). Follow-up of P14-26, P14-28, P15-29.
- **Status:** `done` (2026-11-23, commit `38f1e50`; CI `tests` run 45325134496 green). Gap 196 closed. `safe-wpm/0.2` is the code default (with the `aac-gaze-v1` reading cost); v0.1 stays selectable and gives byte-identical numbers; the leaderboard headline column is v0.2; 25 old experiment scripts pin their metric version; no v0.1 number is re-labelled. Full suite 1931 passed, 46 skipped.
- **Follow-ups:** gap 202 = [P14-62](#p14-62-safe-wpm-wording-in-the-drop-in-module), gap 203 = [P14-63](#p14-63-several-commits-per-trial-extension-of-safe-wpm-v02), gap 204 = [P13-14](#p13-14-rescore-the-tracks-v01-benchmark-cards-under-safe-wpm-v02), gap 205 = [P14-64](#p14-64-headline-callers-of-calibration_draw_interval-use-partition-draws-and-k--80).
- **Serves:** research labs, small teams.
- **Depends on:** P14-26, P14-28, P15-29 (done); CPU.
- **Source:** user decision 2026-11-22 ("all recommended"): adopt `safe-wpm/0.2` with the reading cost (`aac-gaze-v1`, 0.5 s + 0.3 s per word per commit), calibration-inclusive intervals with K >= 80 draws, and partition-only draws. The docs say so ([docs/safe-wpm.md](../../docs/safe-wpm.md) sections 6a, 6b; [proposal](../../docs/safe-wpm-v0.2-proposal.md)). The code still says "proposed, not adopted": `V02_STATUS`, `CALIBRATION_INTERVAL`, the default `metric_version="0.1"`, the CLI help, the leaderboard banner and column, the site test (`tests/test_publishing_metadata.py`) and the track-page test.
- **Done when:** the scorer default is v0.2 with the adopted reading cost, the status strings say "adopted 2026-11-22", the leaderboard shows v0.2 as the headline column with a dated note and v0.1 as a second column, every v0.1 number keeps its value and its v0.1 label (no re-label), `calibration_draw_interval` warns when K < 80 or the draws are not partition-only, the tests and the generated pages are updated, and CI is green.

#### P14-62 safe-WPM wording in the drop-in module
- **Gap:** 202 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P14-61). Follow-up of P14-61.
- **Status:** `done` (2026-11-24, commit `1b3b60b`). Gap 202 closed. The safe-WPM v0.2 wording now says "adopted 2026-11-22" (text only, no behaviour change). Full suite 1940 passed, 45 skipped on `c53e6d8`; wording check 0 ids. Low priority.
- **Serves:** research labs, small teams.
- **Depends on:** P14-61 (done); the gap 191 (P5-38) agent commits first, because it edits the same file; CPU. Low priority.
- **Source:** P14-61 (2026-11-23, commit `38f1e50`): `src/fidetype/trust/dropin.py` (about line 1703) still says "safe-wpm/0.2 (proposed)". safe-WPM v0.2 was adopted on 2026-11-22.
- **Done when:** the text says that v0.2 is adopted (2026-11-22), no behaviour changes, and the tests pass.

#### P14-63 Several-commits-per-trial extension of safe-WPM v0.2
- **Gap:** 203 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P14-61). Follow-up of P14-61.
- **Status:** `done` (2026-11-24, commit `fa6fee2`; recommendation `190662e`). Gap 203 closed. Decision: option A, adopt rule (7); the user delegated the decision to Claude on 2026-11-24. docs/safe-wpm.md section 6c has the decision and its reason; the scorer and the tests implement it; all 36 tracks-v0.2 and 21 tracks-v0.1 cards rescore byte-identical. The `wrong-stream-commit` hole without `n_commits` is closed. Follow-up: gap 226 = [P6-13](#p6-13-commit-events-per-unit-in-the-benchmark-submission-format).
- **Serves:** research labs, small teams.
- **Depends on:** P14-61 (done); a user decision on an agent recommendation; CPU.
- **Source:** P14-61 (2026-11-23, commit `38f1e50`): the adopted v0.2 scorer covers one commit per trial. An extension for trials with several commits exists as an idea, but nobody decided to adopt it.
- **Done when:** a decision (adopt or not) is recorded in docs/safe-wpm.md with its reason. If adopted: the scorer and the tests implement it, and no earlier number is re-labelled.

#### P14-64 Headline callers of calibration_draw_interval use partition draws and K >= 80
- **Gap:** 205 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P14-61). Follow-up of P14-61, P15-29.
- **Status:** `done` (2026-11-24, commit `1348e7d`). Gap 205 closed. No library, tool or leaderboard caller exists. The 15 experiment callers are pinned v0.1 and labelled "not a headline". The check is `tests/test_headline_interval_callers.py`. K >= 80 is checked at run time by the existing warning. Full suite 1940 passed, 45 skipped on `c53e6d8`; wording check 0 ids.
- **Serves:** research labs, small teams.
- **Depends on:** P14-61 (done); CPU.
- **Source:** P14-61 (2026-11-23, commit `38f1e50`): `calibration_draw_interval` warns when K < 80 or when the draws are not partition-only, but it does not refuse. The adopted v0.2 rule (user decision 2026-11-22) needs K >= 80 and partition-only draws for a headline result.
- **Done when:** every caller that makes a headline result (experiment scripts, the leaderboard build, docs examples) passes `draw_scheme="partition"` and K >= 80, or its result is labelled "not a headline". A test or a check finds no headline caller that breaks the rule.

#### P14-65 Repackage the willett-hw decoder with the tuned R recipe
- **Gap:** 240 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P14-33, P15-50.
- **Status:** `done`. **Done 2026-12-03 (R-69): `willett-hw-v2` manifest `410af7a`, release files `95994e0`; new and old test CER on the card (0.1798, 0.3051); v1 stays available. Upload waits only for the owner's final "upload".** **Update 2026-12-02 (R-67):** chains A and B are done (results `2fa1600` and `d8d6aa7`; review fixes `2948fb4`: LMc name check on all opened files, re-check of the saved list passes; review note `results/notes-2026-12-02-review.md`). Both v2 guards pass every pre-registered rule, but the commit-side rules are vacuous (0 commits; gap 462 = P14-135). Stays `in_progress` until the manifest is packaged (gap 459 = P14-132). Follow-ups: gaps 460 = P14-133, 461 = P14-134. **Update 2026-11-30 (R-52):** the user said yes on 2026-11-29. Pre-registration `3fff12c`; run code `1a4db67`; val-only selection: R-ball-s0 final.pt, val CER 0.1363 (NumPy / PyTorch parity D1). Later stages in progress. The LM is rebuilt with the Willett blocklist only (licence option C).
- **Serves:** research labs, app builders. Optional.
- **Depends on:** P15-50 (`5069baf`); the user's choice; GPU or the stored P15-50 checkpoints.
- **Source:** P15-50 results (`5069baf`): R-ball-s0 (tuned R+ recipe: LR 5e-4, 6,000 steps) has test CER 0.180; the shipped `willett-hw` decoder (R seed 0) has 0.305.
- **Done when:** the user decides. If yes: a new decoder version whose checkpoint is chosen by val CER only (no test number used for the choice); the manifest, card and docs give the new and the old test CER; the old version stays available. If no: the decision is recorded.
- **User (2026-11-27):** a better `willett-hw` decoder (this item) is a step before the pretrained-weights release: licence audit first ([P14-67](#p14-67-licence-audit-before-the-pretrained-weights-release)), then this item, then the user's yes ([P14-02](#p14-02-weight-release-decision-and-hosting)).

#### P14-66 Show prefix commits as partial
- **Gap:** 246 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P15-56.
- **Status:** `done`. Independent review confirmed the existing product behavior. The generated typing page showed three explicit partial entries in 12 decisions and typed only the two confirmed words of each three-word candidate. Live decisions, Python SDK results, TypeScript extent and the React display distinguish full and partial commits. Accept, correction and undo preserve confirmed text. P2-35 retains the separate Rust event-tracker parity requirement; D-18 retains the RC5 registration decision.
- **Serves:** app builders, end users.
- **Depends on:** P15-56 (done, `ce15bfa`); CPU.
- **Source:** P15-56 results (`ce15bfa`), post hoc: `A0_ngram` commits more on truncated inputs (152, 192) than on real inputs (104), mostly short proper prefixes. The rule allows prefixes, but a user who reads a prefix as a full sentence gets wrong text.
- **Done when:** the SDK decision and the demo show when a commit can be a prefix (for example a "partial" flag, or "more may follow" until the end of the utterance); the docs say so; tests cover it.

#### P14-67 Licence audit before the pretrained-weights release
- **Gap:** 257 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P14-02.
- **Status:** `done` (2026-11-29, `19ed2b6`; recorded by R-52). [docs/weights-licence-audit.md](../../docs/weights-licence-audit.md); checklist section J links it. Confirmed: `t15-m4-13`, `t12-v2`, `willett-hw` (weights), `kt-semg-lda`. User decisions 2026-11-29: option C for the `willett-hw` LM (rebuild with the Willett blocklist only, new guard version, old file stays local); `toronto-semg-cnn` joins the release under CC-BY-4.0.
- **Serves:** small teams, research labs, BCI companies.
- **Depends on:** P14-02 (decisions D10-D12 recorded); CPU, text only.
- **Source:** User decision (2026-11-27): the pretrained-weights release comes later. Order: a licence audit first, then a better `willett-hw` decoder (gap 240 = P14-65), then the user's explicit yes to the upload.
- **Done when:** for each model planned for release (`t15-m4-13`, `t12-v2`, `willett-hw`, `kt-semg-lda`), a written audit lists the licences of the training data, code and language models and confirms the planned weight licence (D11) or names a block; the [publishing checklist](../../docs/publishing-checklist.md) section J links it.

#### P14-68 Written Beta and production-ready levels for the toolkit
- **Gap:** 304 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-01, P10.
- **Status:** `done`. db519e56 links all 54 published checks to evidence or open work. The map accounts for 144 component-level Beta entries: 102 met, 29 unmet, 5 unknown and 8 not applicable. Eight components are Alpha and three are Development. This completes the mapping criterion. P14-82 separately owns the RC and Stable assessments. No component level changed.
- **Priority:** high.
- **Serves:** every user, BCI companies.
- **Depends on:** CPU (writing); the current tracker state.
- **Source:** Gap review 2026-11-30: there is no measurable definition of "Beta" and "production-ready" for the toolkit.
- **Done when:** one page defines the levels (for example Alpha, Beta, production-ready) as a checklist of measurable checks (for example CI green on three OSs, clean-VM install test, API stability rule, docs coverage, security review, hosted weights, a typing UI usable with a screen reader, on-device time, a known-issues list); each check maps to tracker items; the page states the current level. A plain public version carries no internal codes.

#### P14-69 First real user path
- **Gap:** 305 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of M6-04, P14-36, P17-02.
- **Status:** `externally_blocked`. Tracked, never late.
- **Priority:** high.
- **Serves:** end users, AAC users.
- **Depends on:** Ethics approval (P17-04), volunteers (P17-05), a device (P4-06), P14-35, P14-37. `externally_blocked`; never late.
- **Source:** Gap review 2026-11-30: no person outside the project has used Fidetype. Existing items cover parts (M6-04 real-user eWPM, P14-36 usability study, P17-02 home use), but no item names the path to the first user.
- **Done when:** one consenting person outside the project types with Fidetype in a pre-registered session (device, decoder, guard, typing page), and the outcome (eWPM, wrong commits, feedback) is recorded.

#### P14-70 Apply the post-E2 patch for prefix commits in the drop-in guard
- **Gap:** 307 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-66.
- **Status:** `done`. **Done 2026-12-02 (`28b41bf`; recorded R-65):** The post-E2 patch is applied: sentence-guard `COMMIT` events carry `complete=true` and `n_words_committed`; `TrustResult.is_prefix` / `extent`; `fidetype.commit_extent`, `is_prefix_commit` and `mark_complete` are lazy top-level exports. Three tests in `tests/test_typing_ui.py`; `docs/sdks.md`, `docs/typing-ui.md` and the CHANGELOG updated (new-event hash change; `config_id` unchanged). Full suite: 2621 passed, 13 skipped, 0 failed.
- **Priority:** medium.
- **Serves:** app builders.
- **Depends on:** E2 (P15-49) ends (the patch changes frozen trust modules); CPU.
- **Source:** `4e38df7`: the in-module change (drop-in `TrustResult.is_prefix` / `extent`, top-level exports) is a patch file in the session scratchpad (`typing-ui/post-e2.patch`, with `APPLY-AFTER-E2.txt`). A scratchpad can be cleared by a reboot, so the patch should move to a durable place first.
- **Done when:** the patch is applied after E2 ends; `TrustResult` has `is_prefix` and `extent`; the top-level package exports them; the tests pass.

#### P14-71 Typing page: send accepts and corrections back to the guard as feedback
- **Gap:** 310 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35, P15-02.
- **Status:** `done`. Published e9215d9 connects saved page actions to their original decisions and documents the opt-in local replay. Independent review passed 12 focused tests and six generated CLI probes. **Update 2026-12-01 (R-62):** `970c34d` + `fd43ab8`: opt-in local feedback file (`fidetype ui --save-feedback FILE`, JSON Lines, no network code). Labels: correction = high, choose offer = medium, accept = low (left out of the export by default), delete = wrong. Silent-as-accept for full commits only; `feedback_labels` reads all decisions; "Mark as right" button; audit mode; selection-bias warning; `O_NOFOLLOW`; torn-line safety; lost-record counter; docs example tested. Not done: no replay test shows the update loop using the labels (gap 399 = P15-83). Follow-ups: gaps 397-403.
- **Priority:** high.
- **Serves:** end users; the F1 self-learning loop.
- **Depends on:** P14-35; the feedback API (`PersonalTrust.feedback`, the guarded update loop); P5-25; E2 ends if trust modules change.
- **Source:** `4e38df7`: the user can accept, correct, delete or undo, but these actions are not fed back to the guard. This is the input of F1 (safe self-improving BCI, [north star](north-star.md#f1-safe-self-improving-bci-e2)).
- **Done when:** each accept, reject and correction is written as a feedback record linked to its decision; a replay test shows that the personal trust / update loop uses it; the docs say so.

#### P14-72 Typing page live mode: preview of guesses while a segment is open
- **Gap:** 311 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35.
- **Status:** `done`. 6a81ca8 shows the running guess while a live segment is open, separately from typed text. Screen-reader announcements are limited to one every two seconds. Eight focused tests passed, and independent review verified the normal live CLI in Edge. [Typing guide](../../docs/typing-ui.md).
- **Priority:** low.
- **Serves:** end users.
- **Depends on:** P14-35; CPU.
- **Source:** `4e38df7`: `--live` shows guesses only after a segment ends.
- **Done when:** `--live` shows the running best guess (marked as not typed) while a segment is open; no commit is implied; screen-reader announcements are rate-limited; a test covers it.

#### P14-73 Typing page: tests with users, AAC users and a real screen reader
- **Gap:** 312 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35, P14-36.
- **Status:** `externally_blocked`. Tracked, never late. **Update 2026-12-01 (R-62):** scope includes the manual switch-access tests (`efed129` docs: the axe scan does not replace manual screen-reader and switch tests).
- **Priority:** high.
- **Serves:** end users, AAC users.
- **Depends on:** Volunteers and consent (P14-36, P17-04). `externally_blocked`; never late. A self-check with a free screen reader can come earlier.
- **Source:** `4e38df7`: keyboard and screen-reader support is built (live regions, labels) but not tested with users, AAC users or a real screen reader.
- **Done when:** sessions with at least one AAC user and checks with a real screen reader (for example NVDA) are run with consent; the findings are fixed or logged as gaps.

#### P14-74 Typing page: more than one user and a login
- **Gap:** 313 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35.
- **Status:** `done`. 82c45730 binds a selected typing profile to the current OS account and scopes its replay streams and saved feedback. Eight paired launch checks in four fresh Windows processes kept each synthetic profile's text, actions and feedback separate. The revised denial path returned HTTP 403. Tests used disposable account directories. Native cross-login ACL enforcement and Unix execution remain unverified.
- **Priority:** low.
- **Serves:** end users, carers.
- **Depends on:** P14-35; P5-01 user profiles; CPU.
- **Source:** `4e38df7`: single user, no login.
- **Done when:** the page selects a user profile at start, binds it to a local login or the OS user, and a test shows that no data mixes between users.

#### P14-75 Typing page: text-to-speech output and an on-screen keyboard
- **Gap:** 314 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35.
- **Status:** `done`. `a1b3ddd` adds an on-screen correction keyboard and explicit speech for committed text using a browser voice marked local. The 42 local tests passed. Independent headless Edge checks used generated switch and dwell inputs and a synthetic voice provider. Only the committed prefix reached speech. Acoustic output and physical-device performance were untested. [Typing guide](../../docs/typing-ui.md).
- **Priority:** medium.
- **Serves:** AAC users.
- **Depends on:** P14-35; CPU.
- **Source:** `4e38df7`: no TTS and no on-screen keyboard.
- **Done when:** committed text can be spoken offline; an on-screen keyboard for corrections works with switch and dwell input; tests and docs.

#### P14-76 Typing page: bundled real-data demo source
- **Gap:** 315 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-35.
- **Status:** `done`. 6be996e3 bundles the attributed CC BY 4.0 P300 replay. Independent review reproduced COMMIT and OFFER through the installed typing page. The example guard has no fitted EEG risk control.
- **Priority:** medium.
- **Serves:** new users, reviewers.
- **Depends on:** P14-35; a licence check of the data (CC0 or CC BY sets only); CPU.
- **Source:** `4e38df7`: the demo source uses made-up decoder output (with a real prefix guard). No bundled source replays real data.
- **Done when:** a small bundled decision log from a public CC0 / CC BY set replays in the page with its licence notice; a test covers it.

#### P14-77 Product decision: labelled endings for the prefix remainder
- **Gap:** 317 of the [open-gap list](open-gaps.md) (added 2026-11-30 by records R-58). Follow-up of P14-66.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** end users.
- **Depends on:** A user decision (decision queue); user tests (P14-73) would inform it.
- **Source:** `4e38df7`: a prefix commit types only the sure words; the rest is not offered as labelled choices. Whether to offer labelled endings is a product decision for later.
- **Done when:** the user decides; if yes, a design and a test exist; if no, the reason is recorded.

#### P14-78 Written 0.x deprecation rule
- **Gap:** 359 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done` (2026-12-01, `fc011d3`; recorded R-61). `docs/versioning.md` (rule D1: one minor release with a warning before a removal; marks per language; changelog entries), linked from RELEASING.md, CONTRIBUTING.md, the docs index and the three changelogs; helper `src/fidetype/utils/deprecation.py` + tests; maturity check `beta.deprecation` met for every component. Follow-ups: gaps 366-370 (P14-85 ... P14-88, P2-51); decision D-13 (remove `decode(path)` in 0.2.0).
- **Priority:** high (blocks Beta for every component).
- **Serves:** every user.
- **Depends on:** CPU (writing); P9-04.
- **Source:** `65fb6ab` (maturity levels): no component meets Beta; a shared blocker is that there is no written deprecation rule for 0.x releases.
- **Done when:** a written 0.x deprecation rule (how long a deprecated name keeps working, how it is announced) in the docs, cited by the maturity JSON; changelog entries follow it.

#### P14-79 Known-limits sections for the Python SDK, the collector and the benchmark
- **Gap:** 360 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done` (2026-12-01, `fc011d3`; recorded R-61). Known-limits sections in `docs/sdks.md`, `docs/collector.md`, `benchmark/README.md`; `beta.limits` met for the three components. Collector `beta.docs` stays unknown: gap 366 = P14-85.
- **Priority:** medium.
- **Serves:** every user.
- **Depends on:** CPU (writing).
- **Source:** `65fb6ab` (maturity levels): the Beta check "known limits" fails for the Python SDK, the collector and the benchmark: their docs have no known-limits section.
- **Done when:** each of the three docs pages has a known-limits section; the maturity JSON marks the check met.

#### P14-80 Automated WCAG 2.2 AA scan of the typing page in CI
- **Gap:** 361 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68, P14-35.
- **Status:** `done`. **Done 2026-12-01 (`efed129`; recorded R-62):** `tests/js/typing_page_axe.mjs` runs axe-core 4.14.1 (MPL-2.0, pinned, SHA-256 checked) in headless Chromium with tags wcag2a, wcag2aa, wcag21aa, wcag22aa on 11 page states; no rule is off; any violation fails. CI job `typing-wcag` is in all-green; tests run 46762623960, job `typing-wcag` success (22:58:20-22:58:51 UTC). One real violation fixed (deleted card opacity .75 gave contrast 2.95:1). Maturity `beta.ui.wcag-auto` met. Follow-ups: gaps 410, 411; manual screen-reader and switch tests stay in P14-73.
- **Priority:** medium.
- **Serves:** end users, AAC users.
- **Depends on:** P14-35; P2-43 (browser in CI); CPU.
- **Source:** `65fb6ab` (maturity levels): Beta check `beta.ui.wcag-auto` (an automated WCAG 2.2 AA scan, for example axe-core) has no result for the typing page.
- **Done when:** CI runs an automated WCAG 2.2 AA scan of the typing page and finds no violation; the maturity JSON cites the job.

#### P14-81 Clean-install test of the typing page
- **Gap:** 362 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68, P14-35.
- **Status:** `done`. **Done 2026-12-01 (`1b33879`, maturity `eb6c53f`; recorded R-64):** The packaging job step 'Typing page from the clean-venv wheel' runs `fidetype ui --help`, then the demo on a free loopback port with `--no-browser`, and polls `GET /` and `GET /api/state` until a decision is present (run 46802276788). Typing page `beta.install` is met and the maturity JSON cites the step. The pytest matrix and the macOS suite now run with `-rs`, so the logs name each skipped test. The same run showed that typing page `beta.platforms` was unmet (was unknown); met since `dbb6dde` (gap 433 = P14-125, done).
- **Priority:** medium.
- **Serves:** end users.
- **Depends on:** P14-35; CI.
- **Source:** `65fb6ab` (maturity levels): the typing page has no clean-install test (install the wheel in a fresh environment, start `fidetype ui`, load the page).
- **Done when:** a CI step installs the wheel in a clean environment, starts the typing page and loads it; the maturity JSON cites it.

#### P14-82 Release Candidate and Stable assessment of each component
- **Gap:** 363 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done`. 45fc36e5 assesses all applicable RC and Stable criteria. Of 98 RC entries, 4 are met, 59 unmet and 35 unknown. Of 94 Stable entries, 0 are met, 61 unmet and 33 unknown. All 13 focused checks passed. The assessment completes gap 363. Component levels and external release gates remain as declared.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-68; CPU.
- **Source:** `65fb6ab` (maturity levels): the page assesses each component against Beta only; the Release Candidate and Stable checks are not assessed.
- **Done when:** the maturity JSON holds an RC and a Stable assessment per component with evidence; the test checks them.

#### P14-83 Unknown quick-start states in the maturity assessment
- **Gap:** 364 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done`. ace13b8e and 7b13a662 assess all eleven quick starts. Ten met the criterion. The pretrained guide failed clean-cache loading because its weights lack a download URL.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-68; `tests/test_getting_started.py` (`d105312`); CPU.
- **Source:** `65fb6ab` (maturity levels): some components have the quick-start check in an unknown state (no test or CI step runs their quick start). `d105312` added `tests/test_getting_started.py` for the getting-started page only.
- **Done when:** every component's quick-start check is met or failed with evidence (a test or CI step that runs it); no unknown state remains.

#### P14-84 Maturity states generated from evidence, not kept by hand
- **Gap:** 365 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-60). Follow-up of P14-68.
- **Status:** `done`. 7b13a662 derives 70 of 336 maturity states from repository evidence and marks 266 manual. The reviewed drift check rejected a changed command even when the original example appeared elsewhere. All 17 focused checks passed.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-68; CPU.
- **Source:** `65fb6ab` (maturity levels): the states in `docs/maturity-levels.json` are kept by hand; the test checks agreement between the files, not the evidence.
- **Done when:** a script derives each state from evidence (test files, CI jobs, docs sections) where possible and the test fails when a stated state disagrees; hand-kept states are marked.

#### P14-85 Collector beta.docs state confirmed from the example-config test
- **Gap:** 366 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-79.
- **Status:** `done`. 7b13a662 and ace13b8e record Collector beta.docs as met. The named quick-start test runs both documented commands with the unchanged example configuration.
- **Priority:** low.
- **Serves:** collector users.
- **Depends on:** P14-68; CPU.
- **Source:** `fc011d3` (known limits): the collector check `beta.docs` stays `unknown` in `docs/maturity-levels.json`, although `test_example_config_runs` exists.
- **Done when:** the collector `beta.docs` state is `met` or `not met` with evidence that names the test, or the page says why it stays unknown.

#### P14-86 Maturity test checks the evidence text
- **Gap:** 367 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-79.
- **Status:** `done` (2026-12-15). All 28 focused tests passed in `39574758`. The first review found that a missing `py.typed` marker went undetected. After the fix, independent re-review passed on 340 entries. Negative probes caught a missing file, section, anchor and `py.typed` marker.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-68; P14-84; CPU.
- **Source:** `fc011d3`: the maturity test checks only that the states agree between the files; it does not check that the evidence text (file, section) exists.
- **Done when:** the test fails when an evidence string names a file or section heading that does not exist.

#### P14-87 TypeScript and Rust SDK READMEs link the versioning rule
- **Gap:** 368 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-78.
- **Status:** `done`. 99c40527 added a Versions and deprecation link to both the Rust and TypeScript SDK guides. Each targets the existing docs/versioning.md on main.
- **Priority:** low.
- **Serves:** TypeScript and Rust SDK users.
- **Depends on:** CPU (writing).
- **Source:** `fc011d3`: `docs/versioning.md` is linked from the three changelogs, RELEASING.md and CONTRIBUTING.md, but not from `sdk/typescript/README.md` or `sdk/rust/README.md`.
- **Done when:** both SDK READMEs link `docs/versioning.md` in a short "Versions and deprecation" line.

#### P14-88 Public API snapshot test
- **Gap:** 369 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-78.
- **Status:** `done`. d1eca30 added committed Python signatures and TypeScript and Rust export inventories. The required rust-parity CI job compares each SDK with its snapshot and requires a new note in the affected package changelog on change. All three matched locally and ten focused tests passed independent review. Hosted tests run 48144450346 was queued at the records check. Reviewers still judge deprecation and the content of each note.
- **Priority:** medium.
- **Serves:** every user.
- **Depends on:** P14-78 (done); CPU.
- **Source:** `fc011d3`: rule D1 protects public names, but no test detects a public name that is removed or renamed without a deprecation.
- **Done when:** a CI test compares the public API (Python `__all__` plus signatures; TS and Rust exports) with a committed snapshot; a change needs a snapshot update plus a changelog entry.

#### P14-89 Installer PR-build upload skip seen in a real pull request
- **Gap:** 376 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** the project (CI).
- **Depends on:** a pull request that touches the installer; CI.
- **Source:** `c9656e8` (installer review fixes): PR builds no longer upload the installer artifact, but no real pull request has run the workflow yet.
- **Done when:** one pull request run of `installer.yml` shows the build and test steps passing and the upload step skipped.

#### P14-90 Installer: pin the uv-seeded pip
- **Gap:** 377 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. 84a214d6 pinned the Windows installer build's pip 26.3 wheel and verifies its recorded version and SHA-256 in the install test. An independent disposable Windows PowerShell 5.1/CPython 3.12.16 fixture exercised installation from an offline cache, a missing or corrupt wheel and a stale marker. Full hosted installer execution is separate.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** CPU; CI.
- **Source:** `c9656e8`: the build seeds pip through uv without a pinned pip version.
- **Done when:** the pip version is pinned (with hash where possible) in `tools/installer/build_windows.ps1`, and the install test checks it.

#### P14-91 Installer build checks the Inno Setup .issig signature
- **Gap:** 379 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. 6be996e3 verifies the Inno Setup signature before the default setup launch. Independent checks verified the pinned assets and rejected an altered signature through the native verifier.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** CPU; CI.
- **Source:** `c9656e8`: the build checks the SHA-256 of Inno Setup 6.7.4 but not its `.issig` signature.
- **Done when:** the build verifies the Inno Setup download with its `.issig` signature (or the page says why the hash is enough).

#### P14-92 Installer removes its PATH entry when the PATH task is unticked on reinstall
- **Gap:** 380 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. 610774a passed the production Windows installer gate. Hosted installer run 48140335839, job 147739898031, passed both the silent install/smoke/uninstall step and the user PATH edge-case step. The latter exercises deselection and reselection on reinstall, exact PATH ownership and uninstall on a disposable runner. Earlier Inno fixtures used an in-memory registry. Legacy entries without ownership evidence still require manual removal.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** CPU; Windows test.
- **Source:** `c9656e8`: if a user reinstalls and unticks the PATH task, the old user PATH entry stays.
- **Done when:** a reinstall without the PATH task removes the Fidetype entry; the install test covers this case.

#### P14-93 Installer leaves no empty PATH value in the rare uninstall case
- **Gap:** 381 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. 0e07ffbd Uninstall removes the empty user PATH value when the last remaining entry belongs to setup. Originally empty values, manual entries and later additions are preserved. Independent comparison ran 11 cases on each revision in a compiled disposable fixture. Hosted installer verification is separate.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** CPU; Windows test.
- **Source:** `c9656e8`: in one rare case (the Fidetype entry was the only user PATH entry) the uninstall leaves an empty PATH value.
- **Done when:** the uninstall deletes the user PATH value when it becomes empty; test.

#### P14-94 macOS and Linux installers
- **Gap:** 382 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. Hosted Desktop packages run 47983497083 passed at 0af14b87 on Ubuntu 24.04 x64 and macOS 15 arm64. Each runner built and installed its native package, then exercised the installed typing page and demo using the bundled Python. The result covers native installation and both launchers. Signing and public distribution have separate gates.
- **Priority:** medium.
- **Serves:** end users on macOS and Linux.
- **Depends on:** P14-37; CI runners for macOS and Linux.
- **Source:** `3569228` (installer): only a Windows installer exists.
- **Done when:** a macOS package and a Linux package (for example AppImage or .deb) install the typing page and demo with no Python setup; install tests in CI.

#### P14-95 Installer includes the collector with a start entry
- **Gap:** 383 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. `53669a4`. The installer declares a collector Start entry and bundles its example. The install-test function started the shortcut twice against a disposable payload and verified stopped metrics and final decisions. Actual setup-created links, upgrade and uninstall remain Windows CI checks.
- **Priority:** medium.
- **Serves:** installer users.
- **Depends on:** P14-37; CPU.
- **Source:** `3569228`: the installer has Start-menu entries for the typing page demo and a command prompt, but no collector entry or collector UI (the P14-37 done-when names the collector).
- **Done when:** the installer adds a collector entry (start with an example config) and the install test starts and stops it.

#### P14-96 Installer launchers without the .cmd Ctrl+C prompt
- **Gap:** 384 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. 81253fcd replaced three batch launchers with native Windows console programs. The normal builder and disposable console tests verified arguments, streams, child status and cleanup after Ctrl+C, followed by a usable prompt. Full hosted installer and upgrade verification is separate.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** CPU; Windows test.
- **Source:** `3569228`: the Start-menu entries are `.cmd` launchers; Ctrl+C shows "Terminate batch job (Y/N)?".
- **Done when:** the launchers start the program without a batch prompt (for example a small .exe shim or `pythonw`), and close cleanly.

#### P14-97 Installer optional extras
- **Gap:** 385 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `done`. `53669a4`. The installer offers separate WebSocket and signal components with pinned wheel hashes and licence notices. The install test exercises both. Disposable component installs verified base, single-component and full selections. Production install, upgrade and uninstall CI remain separate.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** P14-37; licence check per extra.
- **Source:** `3569228`: the installer ships the base wheel plus numpy only; no optional extras (for example LSL / BrainFlow devices, signal processing).
- **Done when:** the installer offers the extras that a non-developer needs as ticked components, with pinned hashes, and the install test covers one.

#### P14-98 Installer auto-update or update check
- **Gap:** 386 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Priority:** low.
- **Serves:** installer users.
- **Depends on:** P14-37; a public download (decision D-14).
- **Source:** `3569228`: there is no update path except a manual reinstall.
- **Done when:** the installed app tells the user when a newer signed release exists, or the docs name the manual update step; no silent download.

#### P14-99 Installer for Windows on arm64
- **Gap:** 387 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Priority:** low.
- **Serves:** end users on arm64 PCs.
- **Depends on:** P14-37; arm64 runner.
- **Source:** `3569228`: the installer is x64 only.
- **Done when:** an arm64 build installs and passes the install test on an arm64 runner, or the docs state that x64 emulation is the supported path.

#### P14-100 Byte-reproducible installer build
- **Gap:** 388 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-37.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Priority:** low.
- **Serves:** the project (supply chain).
- **Depends on:** P14-37; CPU.
- **Source:** `3569228`: two builds of the same commit give different setup .exe files.
- **Done when:** two builds of one commit give the same SHA-256, or the remaining differences are listed and explained.

#### P14-101 AAC bridge tested by hand in a real Asterics Grid browser, with a screenshot
- **Gap:** 389 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. Verified in `0a2f1a3`. The published AsTeRICS Grid in headless Edge 158, with an offline profile and local synthetic replay, displayed the full commit "how are you" and the prefix "more water …". Both matched the bridge output. [Setup and screenshot](../../docs/aac-bridge.md).
- **Priority:** high (P14-09 done-when).
- **Serves:** AAC users and app makers.
- **Depends on:** P14-09; a person at the PC (user or agent with a browser).
- **Source:** `04f3a0f` (AAC bridge): the demo checks the bridge with a fake AAC app; nobody has opened a real Asterics Grid with the live element yet.
- **Done when:** a real Asterics Grid page shows committed text from the one-command replay demo; a screenshot is in `docs/aac-bridge.md`.

#### P14-102 AAC bridge: Asterics live element shows more than the newest text
- **Gap:** 390 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. Published e8f7580 adds /history for a second Grid live element. It returns up to five committed segments in order and preserves partial markers. Independent bridge review and 38 tests passed. Review did not include a Grid browser run.
- **Priority:** medium.
- **Serves:** AAC users.
- **Depends on:** P14-09; CPU.
- **Source:** `04f3a0f`: the polling live element reads `/text` and shows only the newest committed text, not the history.
- **Done when:** the user can see recent committed segments (for example a joined history in `/text` with a length limit, or a second element); test.

#### P14-103 AAC bridge: OS keyboard backend for Cboard, OptiKey and Dasher
- **Gap:** 391 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. 767d2c4 adds opt-in delivery of final committed text into a selected Windows edit field. Independent review verified literal Unicode in an isolated child edit control. Compatibility with individual AAC applications remains unverified. [Windows field setup](../../docs/aac-bridge.md#insert-text-into-a-windows-field).
- **Priority:** medium.
- **Serves:** AAC users of other apps.
- **Depends on:** P14-09; a safe OS input method; CPU.
- **Source:** `04f3a0f`: the survey found Cboard, OptiKey, Dasher and CoughDrop not usable with an HTTP bridge; an OS keyboard backend (typed keys) would reach them.
- **Done when:** an opt-in backend types committed text into the focused window, with the same final-COMMIT-only rule and safety tests; it is off by default.

#### P14-104 AAC bridge: correction feedback from the AAC app
- **Gap:** 392 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. `c53f35c`. Grid reads the bridge. To save a correction or deletion, use the original decision on the typing page with local feedback enabled. Five focused tests passed and the normal CLI path was verified with synthetic logs. [Guide](../../docs/aac-bridge.md#save-a-correction-on-this-computer).
- **Priority:** medium.
- **Serves:** AAC users (self-teaching).
- **Depends on:** P14-09; P5 trust feedback path.
- **Source:** `04f3a0f`: the bridge is read-only; a correction or deletion in the AAC app never reaches the trust layer.
- **Done when:** a documented feedback path sends edits from the AAC app back as labels (or the page says why it stays read-only); tests.

#### P14-105 AAC bridge: authentication and TLS with --allow-remote
- **Gap:** 393 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. `6166ae8`. The public remote AAC CLI requires a token, certificate and matching key. Verified TLS loopback returned 401 for absent and incorrect tokens and delivered only permitted commits to an authenticated reader. Outside AAC application testing remains separate.
- **Priority:** medium.
- **Serves:** AAC users with a second device.
- **Depends on:** P14-09; CPU.
- **Source:** `04f3a0f`: with `--allow-remote` the server has no authentication and no TLS (Host and Origin checks only).
- **Done when:** remote mode needs a token (and TLS or a documented TLS proxy); tests for refusal without the token.

#### P14-106 AAC bridge in the maturity levels
- **Gap:** 394 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. **Done 2026-12-01 (`72a462d`; recorded R-62):** the AAC bridge is a component in `docs/maturity-levels.json` at Development (7 Beta checks met, 3 unmet, 1 n/a); the maturity test passes (CI tests run 46760248510 green). Follow-ups: gaps 405, 406.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-68; CPU.
- **Source:** `04f3a0f`: the AAC bridge is not a component in `docs/maturity-levels.json`.
- **Done when:** the bridge has a component entry with its states and evidence; the maturity test passes.

#### P14-107 AAC bridge as a fidetype subcommand
- **Gap:** 395 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `done`. **Done 2026-12-01 (`72a462d`; recorded R-62):** `fidetype aac-bridge` is a thin wrapper around `python -m fidetype.aac_bridge`; `fidetype aac-bridge --help` works (checked locally in R-62); `docs/aac-bridge.md` uses it.
- **Priority:** low.
- **Serves:** AAC app makers.
- **Depends on:** P14-09; CPU.
- **Source:** `04f3a0f`: the bridge starts with `python -m fidetype.aac_bridge`; there is no `fidetype aac-bridge` subcommand.
- **Done when:** `fidetype aac-bridge --help` works and the docs use it.

#### P14-108 Upstream contribution of the bridge to Asterics Grid
- **Gap:** 396 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P14-09.
- **Status:** `externally_blocked`.
- **Priority:** low.
- **Serves:** AAC app makers.
- **Depends on:** P14-101; the Asterics Grid maintainers (external).
- **Source:** `04f3a0f`: an upstream example or docs entry in Asterics Grid (AGPL) needs its maintainers.
- **Done when:** the Asterics Grid maintainers accept an example or docs link, or decline it (recorded).

#### P14-109 Typing-page feedback records carry the decoder scores, or a join on ref is built
- **Gap:** 397 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done`. **Done 2026-12-01 (`f0712e2`, review fixes `0cacaf7`; recorded R-63):** `fidetype.typing_ui.feedback_join` joins typing-page feedback rows strictly to the decoder's scored n-best: by the canonical-JSON `hypothesis_sha256`, by frames, or by weak id keys (refused unless the stream id makes them unique). Each refused row has a reason (`no_label`, `no_ref`, `weak_key`, `unsupported_input`, `no_match`, `ambiguous`, `kind_mismatch`, `no_nbest`, `text_mismatch`, `no_text_check`, `record_mismatch`); the report gives the join rate. Synthetic end-to-end run: 24/24 rows joined, and `calibrate()` gives a feasible guard (`tests/test_feedback_join.py`, 16 tests; a missing ref gives `no_ref` / `no_match`, a duplicate gives `ambiguous`). Bug fixed on the way: `fidetype live` decision refs pointed at a nonexistent `u1` id; they now carry `hypothesis_id`, the canonical-JSON `hypothesis_sha256`, `t_start`, `t_end` and `stream_id`, and the writer and the hash use one record object (`writer.hypothesis_event` / `write_hypothesis`). Review fixes (`0cacaf7`): `record_mismatch` (stored n-best must equal the hashed record), weak `decision` key, one record object, hash docs, default decision log for `ui --live`. Follow-ups: gaps 417-424 (optional post-E2 patch = gap 424).
- **Priority:** high.
- **Serves:** the F1 self-learning loop; recalibration.
- **Depends on:** P14-71; CPU.
- **Source:** `970c34d` / `fd43ab8` (P14-71): the decision events in the feedback file carry no decoder scores, so a recalibration needs a join with the decision stream on `ref`. This join is not built.
- **Done when:** the exporter gives each labelled row the decoder scores (written in the record, or joined on `ref` from the decision stream); a test covers a missing or duplicate `ref`.

#### P14-110 Audit workflow that bounds missed errors on accepted commits
- **Gap:** 400 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done`. **Done 2026-12-03 (R-69): D-19 carried out (`b7bd2e8`, `677575d`): the audit no longer unlocks accepts; the feedback_join CLI refuses unaudited_accepts rows. Copy effect: P14-126.** IN PROGRESS 2026-12-01 (`7989ae2`, review fixes `0c9b72d`; recorded R-64). Code for the done-when exists: check items (rate-sampled prompted sentences) and `fidetype.typing_ui.accept_audit` with an exact (Clopper-Pearson) miss-rate bound; documented in `docs/typing-ui.md`; `tests/test_accept_audit.py`; experiment `experiments/2026-12-01-accept-audit/`. Rules: check items need a live `lsl` or `brainflow` source (demo, replays and recordings are refused, CLI exit 2, unless `--check-test-override`, which marks every link uncertain); a check item links only to the first decision whose segment starts at least `min_lead_s` = 0.5 s after the prompt; an uncertain link or a hidden text counts as a miss. Gate: answered check items with a sure link, at least 5 answered wrong check commits (`min_wrong`), a corrected bound below 1, and the bound values recomputed and checked; the same gate guards `calibrate_args` and the `feedback_join` path. The `unaudited_accepts` escape is recorded on each row. Coverage holds for a random subset, and wrong links are now safe. **Safety caveat (why not done):** under a copy effect (people catch more errors on prompted sentences) the bound fails: in the tight setting with the copy effect, miss coverage is 0.107 and bound coverage 0.547 (target 0.90), and the gate still passes in 100 % of runs. So the gate can unlock accepts with an invalid bound. Done when, in addition: decision D-19 is answered and carried out (recommendation: disable the audit unlock until the copy effect is measured, gap 435 = P14-126). Follow-up gaps 435-440.
- **Priority:** medium.
- **Serves:** end users; the F1 loop.
- **Depends on:** P14-71; CPU.
- **Source:** `fd43ab8` (P14-71): accepts are low reliability and excluded from export by default, because an accepted commit's truth is the guard's own text. There is no audit workflow (a sample of accepts checked by the user) to bound the errors that accepts miss.
- **Done when:** a documented audit workflow samples accepted commits for a check, and the exporter reports a bound on missed errors from the audit; test.

#### P14-111 Typing-page feedback file: encryption and a retention setting
- **Gap:** 401 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done`. `81e9aa6`. The managed typing feedback store supports encrypted storage and retention. Generated normal-entry tests exercised readback, expiry and collisions that could overwrite the store or key. POSIX mode behavior had platform-specific skips.
- **Priority:** medium.
- **Serves:** end users (privacy).
- **Depends on:** P14-71; CPU.
- **Source:** `fd43ab8` (P14-71): the feedback file holds the user's text in clear and has no retention setting.
- **Done when:** the file can be encrypted at rest (or the docs give a tested OS-level method), and a retention setting deletes old records; tests.

#### P14-112 Typing-page labels: case and punctuation changes count as wrong
- **Gap:** 402 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done` (2026-12-15). Keep the exact match after whitespace normalization. A change in case or punctuation sets `wrong` to 1 within committed text. For a prefix commit, edits beyond the prefix do not count. In `6bc87c64`, 26 tests passed and 3 skipped for platform reasons. Independent review passed both sets of checks (6 and 4).
- **Priority:** low.
- **Serves:** end users; the F1 loop.
- **Depends on:** P14-71; CPU.
- **Source:** `fd43ab8` (P14-71): a correction that changes only case or punctuation gives the label `wrong` (documented, tested).
- **Done when:** a recorded decision: keep it, or add a separate label (for example `minor`) with an option in the exporter; tests and docs agree.

#### P14-113 Typing-page feedback writer: symlink and file-mode checks on Windows
- **Gap:** 403 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71.
- **Status:** `done`. 0bd1a873 protects the final Windows feedback filename for both JSON Lines and SQLite. The writer checks a native handle before appending or opening the database. The CLI and typing page remind users to choose a private folder. Windows ACLs are not inspected. The independent Windows review verified ordered appends across two sessions and refusal of directory junctions for both formats. The focused suite passed 27 tests and skipped four. File-symlink creation required a privilege unavailable to the reviewer. The other three skips were POSIX-specific. Windows CI collects the tests on Python 3.12 and 3.13. Hosted execution remains unverified.
- **Priority:** low.
- **Serves:** end users on Windows (privacy).
- **Depends on:** P14-71; CPU; a Windows runner.
- **Source:** `fd43ab8` (P14-71): `O_NOFOLLOW` and the readable-by-others warning work on POSIX only. On Windows the writer does not check for a link or for file access by other users.
- **Done when:** the writer refuses a link (or reparse point) on Windows and warns about wide file access, or the docs state the limit; a Windows CI test.

#### P14-114 AAC bridge: the packaging job starts it from the built package
- **Gap:** 405 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-09.
- **Status:** `done`. **Done 2026-12-01 (`014ea29`, maturity `d0f1589`; recorded R-64):** The packaging job step 'AAC bridge from the clean-venv wheel' runs `fidetype aac-bridge --help`, then a short run on a decision log with one final `COMMIT`, a loopback `GET /healthz` and a check that the COMMIT reached the bridge (`seq == 1`). AAC bridge `beta.install` is met in `docs/maturity-levels.json`.
- **Priority:** low.
- **Serves:** AAC app makers.
- **Depends on:** P14-09; CI; CPU.
- **Source:** `72a462d` (P14-106): maturity check `beta.install` is unmet for the AAC bridge, because the packaging job does not start it from the built package.
- **Done when:** the packaging job starts `fidetype aac-bridge` from the installed wheel and checks one COMMIT against the fake AAC app; `beta.install` is met.

#### P14-115 AAC bridge: status row in the README
- **Gap:** 406 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-09.
- **Status:** `done`. 2e0de488 added the AAC bridge to the README status table at Development and bound its row to the maturity registry. The existing README-to-registry test passes.
- **Priority:** low.
- **Serves:** every user.
- **Depends on:** P14-106 (done); CPU.
- **Source:** `72a462d` (P14-106): the AAC bridge is in the maturity levels (Development), but the README status table has no row for it.
- **Done when:** the README status table has an AAC bridge row that agrees with `docs/maturity-levels.json`; the maturity test checks it.

#### P14-116 Typing page: the keyboard test must not skip in CI
- **Gap:** 410 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-80.
- **Status:** `done`. **Done 2026-12-01 (`014ea29`, maturity `d0f1589`; recorded R-64):** With `FIDETYPE_REQUIRE_BROWSER=1` the keyboard browser test fails instead of skipping when no browser is found; the CI steps set it. Typing page `beta.ui.keyboard` is met. On macOS the page JavaScript test still skipped (Chrome not found); fixed in `9c1e84f` / `dbb6dde` (gap 433 = P14-125, done).
- **Priority:** medium.
- **Serves:** end users, AAC users.
- **Depends on:** P14-80 (done); CI; CPU.
- **Source:** `efed129` (P14-80): maturity check `beta.ui.keyboard` is still unknown, because the keyboard test can skip when no browser is found.
- **Done when:** CI sets the require flag for the keyboard test (as `FIDETYPE_REQUIRE_WCAG_SCAN=1` does for the scan), the test runs in a named job, and the maturity JSON cites it.

#### P14-117 Typing-page WCAG checks beyond the axe scan
- **Gap:** 411 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-80.
- **Status:** `done` (2026-12-15). Independent review passed all three Edge checks after the scroll fix in `eae5caa7`. Keyboard focus was visible in both themes. With 128 cards, the focused draft stayed visible and retained its text and caret. The native clear dialog supported both cancel and confirm. Manual assistive technology testing remains separate under P14-73.
- **Priority:** low.
- **Serves:** end users, AAC users.
- **Depends on:** P14-80 (done); CPU.
- **Source:** `efed129` (P14-80): the axe-core scan does not cover focus-visible styles, the browser `confirm()` dialog, or long sessions (many cards).
- **Done when:** tests (or documented manual checks) cover focus-visible styles, a replacement or a check of the `confirm()` dialog, and a long session; findings fixed or logged.

#### P14-118 Feedback join: old decision logs and feedback files cannot be joined
- **Gap:** 418 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. f8ae48e documents the 2026-12-08 decision to exclude broken legacy references from score-based recalibration. An old internal u1 absent from the saved stream has no record hash. In the generated CLI check two hypotheses shared text but had different scores. The broken reference yielded weak_key without a stream ID and no_match with one. A valid stream/ID/hash joined the second hypothesis exactly. A decision-only record with no scores yielded no_nbest. Existing joins for valid older keys remain available.
- **Priority:** low.
- **Serves:** early typing-page users.
- **Depends on:** P14-109 (done); CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): files written before `f0712e2` carry a ref to a nonexistent `u1` id and no hypothesis hash, so the join refuses them.
- **Done when:** the docs state that old files are not joinable and why, and either a best-effort join (marked weak, with a test) exists or a dated note says none will be built.

#### P14-119 Typing page: ui --live without --out, and the demo source, keep no decoder output
- **Gap:** 419 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. `f9489e0` warns when live feedback lacks a saved score stream and saves a synthetic score stream with opt-in demo feedback. Eight tests passed and 12 demo corrections joined to their original scores. The default demo creates no files. [Score join](../../docs/typing-ui.md#join-the-rows-to-the-decoder-output).
- **Priority:** medium.
- **Serves:** end users; the F1 loop.
- **Depends on:** P14-109 (done); CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): `fidetype ui --live` without `--out`, and the demo source, keep no scored n-best, so their feedback rows cannot be joined.
- **Done when:** `ui --live` keeps the decoder output by default (or warns at start that the join will fail), and the demo source writes its made-up n-best so the join works in the demo; tests cover both.

#### P14-120 Feedback join: multi-stream collector files
- **Gap:** 420 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. `12d8067`. Feedback joins to consecutive, complete Collector streams by distinct stream ID and the original input reference. Ambiguous input is refused. Simultaneous streams require separate files. Bohr independently passed all 30 join tests and verified generated streams from the actual Collector exporter. [Guide](../../docs/typing-ui.md#join-the-rows-to-the-decoder-output).
- **Priority:** low.
- **Serves:** collector users.
- **Depends on:** P14-109 (done); P3 collector; CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): the join refuses collector files that hold more than one stream.
- **Done when:** the join selects the stream by `stream_id` in a multi-stream collector file; a test covers two streams.

#### P14-121 Feedback join: frames route without a user decode_fn
- **Gap:** 421 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. The runnable frame-feedback example and two focused checks in 25fd8c0 passed independent review.
- **Priority:** low.
- **Serves:** SDK and app builders.
- **Depends on:** P14-109 (done); CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): the frames route needs the user's `decode_fn` to recompute the scored n-best.
- **Done when:** the frames route can use stored decoder output or a registered decoder, or the docs give a complete, tested example with a `decode_fn`.

#### P14-122 Feedback labels: check label quality, not only provenance
- **Gap:** 422 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. Closed in `f42ea75` after a passing recheck. In the generated typing session, 3 of 5 comparable feedback labels agreed with the prompt. Three more prompted commits had unknown agreement.
- **Priority:** medium.
- **Serves:** the F1 self-learning loop.
- **Depends on:** P14-109 (done); P14-71; P15-83; CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): the join proves that a row comes from the hashed decoder output. It does not prove that the user's label is right (mis-taps, accept by default).
- **Done when:** a label-quality check (for example agreement on audit-mode rows, or an estimated label-noise rate) is defined, measured on synthetic or pilot data, and stated in the docs.

#### P14-123 Feedback join: a stream id that is a strong key
- **Gap:** 423 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. Reviewed in `bd25db0`. Recording IDs match feedback across runs with the same display name.
- **Priority:** low.
- **Serves:** SDK and app builders.
- **Depends on:** P14-109 (done); CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): stream names can repeat over runs (`default`), so a key on `stream_id` with `hypothesis_id` stays weak.
- **Done when:** the stream id is unique by construction (for example random 128 bit, or a hash of the header) and the join treats it as strong; a test covers two runs with the same name.

#### P14-124 Apply the feedback-join post-E2 patch (TrustGuard.decide input_ref=)
- **Gap:** 424 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-63). Follow-up of P14-109.
- **Status:** `done`. **Done 2026-12-02 (`ab03aac`, review fixes `6620a37`; recorded R-65):** `TrustGuard.decide(input_ref=...)` and `GuardSession.end(input_ref=...)` point the decision input at the caller's record (audit data only; the decision does not change). Review fixes: a non-mapping raises `TypeError`, and guard-owned keys (`INPUT_REF_RESERVED`: `kind`, `research_only`, `frame_range`, `t_range`, `decoder_mode`, `overflow`) raise `ValueError` before any decision, so a caller cannot clear the `research_only` flag. Tests in `tests/test_typing_ui.py`; CHANGELOG entry. Full suite: 2621 passed, 13 skipped, 0 failed.
- **Priority:** medium.
- **Serves:** drop-in trust users; the F1 loop.
- **Depends on:** P14-109 (done); E2 ends (trust modules frozen while it runs; gap 209 = P15-49); CPU.
- **Source:** `f0712e2` / `0cacaf7` (P14-109): a 34-line local patch (`C:\Users\<user>\fidetype-post-e2\feedback-join\post-e2.patch`, not committed) adds `input_ref=` to `TrustGuard.decide` in `src/fidetype/trust/dropin.py`, so drop-in decisions can carry the hypothesis ref. It waits because E2 imports the trust modules.
- **Done when:** after E2 ends, the patch is applied (or redone), tests pass and the docs mention `input_ref=`; or a dated note drops it as not needed.

#### P14-125 Typing page: the page JavaScript test skips on macOS (Chrome not found)
- **Gap:** 433 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-68.
- **Status:** `done`. **Done 2026-12-01 (`9c1e84f`, maturity `dbb6dde`; opened and closed in R-64):** `_browser()` now also finds Chrome, Edge and Chromium in `/Applications`; the macOS pytest step sets `FIDETYPE_REQUIRE_BROWSER=1` and `FIDETYPE_REQUIRE_WCAG_SCAN=1` and installs axe-core, so a skip there is a failure. The page JavaScript test and the WCAG scan run on macOS: run 46807043909, job 143207565479 green. Typing page `beta.platforms` is met (typing page now 11 met, 2 unmet: security and outside use, both project-wide). Checked `docs/typing-ui.md`: it does not say the page is untested on macOS, so no docs gap.
- **Priority:** medium.
- **Serves:** end users on macOS; the maturity claim.
- **Depends on:** P14-68; CI (macOS runner); CPU.
- **Source:** `1b33879` / `eb6c53f`: CI run 46802276788 (`pytest -rs`) shows `test_page_javascript_in_a_headless_browser` skips on macOS because Chrome is not found, so typing page `beta.platforms` changed from unknown to unmet. A fix (`9c1e84f`: `_browser()` also looks in `/Applications`; the macOS step sets `FIDETYPE_REQUIRE_BROWSER=1` and `FIDETYPE_REQUIRE_WCAG_SCAN=1`) landed; an agent is still working on it.
- **Done when:** the page JavaScript test and the WCAG scan run (not skip) on macOS in CI, and typing page `beta.platforms` is met in `docs/maturity-levels.json` with the run id.

#### P14-126 Accept audit: measure the copy effect on real users
- **Gap:** 435 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `externally_blocked`.
- **Priority:** high.
- **Serves:** end users; safety of the F1 loop.
- **Depends on:** P14-110; volunteers (P14-73 user tests); ethics where needed.
- **Source:** `7989ae2` / `0c9b72d` (P14-110): people may catch more errors on prompted check sentences than in free use (copy effect). In the simulated tight setting with a copy effect, miss coverage is 0.107 and bound coverage 0.547, and the gate still passes in 100 % of runs.
- **Done when:** the miss rate on check items and on free use is measured for real users (same people, same sessions), and the result sets whether the audit unlock may be turned on (D-19) or how the bound is corrected.

#### P14-127 Accept audit: tell a live LSL stream from an LSL replay
- **Gap:** 436 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `done`. 77a079c marks manually prompted and automatic accept-check links uncertain for replayable LSL inputs. Independent generated replay preserved all decisions. Gap 436 closed on the uncertainty option; physical stream origin remains unverified.
- **Priority:** medium.
- **Serves:** end users; safety.
- **Depends on:** P14-110; CPU.
- **Source:** `0c9b72d` (P14-110): check items need a live source, but the page cannot tell a live LSL stream from an LSL replay (for example a recording played back as an LSL outlet), so a replay passes the live-source check.
- **Done when:** the page detects or refuses a replayed LSL stream (or marks its check links uncertain), with a test.

#### P14-128 Accept audit: measure the 0.5 s link margin on hardware
- **Gap:** 437 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** end users; safety.
- **Depends on:** P14-110; a real LSL or BrainFlow device; CPU.
- **Source:** `0c9b72d` (P14-110): a check item links only to a decision whose segment starts at least `min_lead_s` = 0.5 s after the prompt. The 0.5 s value is not measured on hardware (clock offsets, buffering, decoder delay).
- **Done when:** the prompt-to-segment timing is measured on at least one real device, and `min_lead_s` is set from the measurement (with a margin) and documented.

#### P14-129 Accept audit: no mode weights or limits accepts by the bound
- **Gap:** 438 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `done` (2026-12-15). The dated rationale in `docs/typing-ui.md` (`6bcc8bbc`, 2026-12-15) meets the documentation alternative. Prompt copying can hide errors seen in free typing. The aggregate bound cannot identify wrong accepts, so weighting or capping them could still teach the guard its own errors. D-19 keeps the bound descriptive and excludes silent and explicit accepts from normal calibration. Export and downstream checks passed 70 focused checks and independent re-review. The research override requires literal Boolean true. Coordinated edits cannot be authenticated. P14-126 remains open.
- **Priority:** medium.
- **Serves:** the F1 loop; recalibration.
- **Depends on:** P14-110; D-19; CPU.
- **Source:** `0c9b72d` (P14-110): the bound is a label only. No calibration mode weights accepted rows by the audit bound or limits how many accepts enter calibration.
- **Done when:** a documented mode weights or caps accepted rows by the audit bound, with a test (or a dated note why the label is enough).

#### P14-130 Accept audit: uncertain links widen the bound
- **Gap:** 439 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `done`. 0c940d6 reports uncertain-link shares for all attached and committed checks. The opt-in Python session API uses a trusted common monotonic acquisition clock. On three generated cutoff cases uncertainty fell from two to one versus the prior session. With an unknown-clock late first decision the conservative corrected upper bound remained 0.04069645. The registered criterion requires a reported share, a reduction and a bound regression; the shared-clock path meets it. No built-in source opts in and no field-wide reduction was observed.
- **Priority:** low.
- **Serves:** end users (fewer check items needed).
- **Depends on:** P14-110; CPU.
- **Source:** `0c9b72d` (P14-110): an uncertain link (segment start within 0.5 s of the prompt, or no times) counts as a missed wrong commit. This is safe, but it makes the bound wider and the gate harder to pass.
- **Done when:** the share of uncertain links is reported, and a safe rule (for example a better time source) lowers it, with a test that the bound stays valid.

#### P14-131 Accept audit: server test with a real live source
- **Gap:** 440 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-64). Follow-up of P14-110.
- **Status:** `done` (2026-12-15). Commit `6bcc8bbc` tests the real typing server with a BrainFlow synthetic board and generated decoder. HTTP answers produced two sure links and one missed wrong commit. Calibration was refused. Five author and three independent runs passed. CI rejects missing or skipped tests. Hosted Linux job 153116699627 passed the live server check.
- **Priority:** medium.
- **Serves:** end users.
- **Depends on:** P14-110; a live LSL outlet in CI (pylsl) or a BrainFlow synthetic board; CPU.
- **Source:** `0c9b72d` (P14-110): the tests drive the session with a fake clock and `--check-test-override`. No test runs the typing server with check items on a real live source.
- **Done when:** a test starts the typing server on a live LSL outlet or the BrainFlow synthetic board, answers check items and checks the link and the gate.

#### P14-132 willett-hw-v2 manifest: decoder, both v2 guards and the v2 LM
- **Gap:** 459 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P14-65.
- **Status:** `done`. **Done 2026-12-03 (R-69): `410af7a`, release blockers fixed in `95994e0` (release guard copies `tcfg-c1064e56428da12e`, `tcfg-42b527a6b5b076d5`; LICENSE-WEIGHTS.md, model cards, SHA256SUMS). Upload waits only for the owner's final "upload".**
- **Priority:** medium.
- **Serves:** research labs, app developers.
- **Depends on:** P14-65 results (`2fa1600`, `d8d6aa7`, review fixes `2948fb4`); CPU. The weights release still waits for decision D-02.
- **Source:** P14-65 chains A and B are done, but no manifest in `src/fidetype/pretrained/manifests/` lists willett-hw-v2 with the guard SHA-256 values, the `offer_control` block (R-OC, verdict pass) and the v2 LM entry. P14-65 stays `in_progress` until this item is done.
- **Done when:** a `willett-hw-v2` manifest lists the weights, the built-in guard (`tcfg-f7eac22b0037598d`) and the LM guard (`tcfg-e0818705c699b421`) with SHA-256, the `offer_control` block, the v2 LM file (SHA-256 `849fbee0...`) and the LM readout gate; the card gives v2 and v1 greedy test CER (0.1798 / 0.3051) and states that the guards are offer-only (gap 462); every v1 file and manifest value stays unchanged; status stays not hosted until D-02; tests pass.

#### P14-133 New pre-registration for P14-47 with 120 or more val sentences
- **Gap:** 460 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P14-47, P14-65.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** research labs.
- **Depends on:** a split design with 120 or more val sentences (Willett handwriting has 106 now); maybe a decoder retrain on the new split (GPU or CPU, cost stated in the plan).
- **Source:** P14-65 (`d8d6aa7`, `results.json`): with 106 val sentences the calibrate split gives 40 LTT items; alpha 0.05 / delta 0.1 need 45, so LTT is not feasible. About 120 val sentences would be needed. P14-65 did not change the split (that needs a new pre-registration).
- **Done when:** a new plan, committed before any number, sets a split with 120 or more val sentences (or another design with 45 or more LTT items at alpha 0.05 / delta 0.1); the run reports `feasible`, commits, wrong commits (CP95) and safe WPM v0.1; P14-47 is met or the reason is recorded.

#### P14-134 LM readout gate is blind to frame-shuffled input
- **Gap:** 461 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P14-49, P14-58, P14-65.
- **Status:** `done` (2026-12-16, [f6e755e5](../../docs/pretrained-results.md)). Documentation option. The bare gated LM emitted on 77/80 real and 77/80 frame-shuffled inputs. Equal counts do not prove invariance. Frame order can affect peak, kps and log_n_keys. The corrected guides and manifest supersede that explanation in the unchanged pinned card. No gate change.
- **Priority:** medium.
- **Serves:** app developers who use the bare LM readout.
- **Depends on:** CPU; a new pre-registration (the rule R-gate of P14-65 does not change).
- **Source:** P14-65 test (`results/test-lm.json`, `readout.per_input.frameshuf`): the gated readout gates 3 / 80 and emits 77 / 80, the same as on real input. The original review described the five C5 features (peak, neg_entropy, nb_share, kps, log_n_keys) as insensitive to frame order. The correction above supersedes that explanation. R-gate tests real, time-shuffled, zero and uniform input only. Only the guard's offer gates stop it (0 / 80 offers). Review note `experiments/2026-11-29-p14-65-willett-hw-v2/results/notes-2026-12-02-review.md`.
- **Done when:** a pre-registered change adds an order-sensitive feature (or the coherence / direction gate) to the readout gate, and the gated readout emits on frame-shuffled test input <= 4 / 80 with real gated <= 4 / 80; or the docs and the card state the limit of the bare readout.

#### P14-135 willett-hw v2 guards commit 0, so their commit-side safety rules are vacuous
- **Gap:** 462 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-67). Follow-up of P14-65.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** outside readers, research labs.
- **Depends on:** P14-133 (gap 460: a split where LTT is feasible).
- **Source:** P14-65 (`d8d6aa7`) and review (`2948fb4`): LTT is not feasible (n_ltt 40 < 45), so neither guard commits. R-null, the R-cal commit controls, `commits_match_sheet` and wrong commits 0 / 80 pass trivially. The offer rules (R-off, R-S, R-P1, R-P2, R-OC) are real tests.
- **Done when:** the public wording of willett-hw-v2 (manifest, card, docs) says the guards are offer-only and the commit-side checks are vacuous; the commit-side rules run again on a guard that commits (P14-133).

#### P14-136 Typing feedback: chose_offer counts as medium reliability, but its truth is the decoder's own offer
- **Gap:** 463 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P14-71, P14-110.
- **Status:** `done` (2026-12-15). In `bc5b7704`, `chose_offer` retains `medium` reliability under D-19. Selecting an offer is an explicit action, but limited alternatives can hide errors when a user picks a near match. The guide documents `--min-reliability high` to exclude choices. Calibration policy is unchanged. Four focused tests, ten independent tests and a six-record probe passed.
- **Priority:** medium.
- **Serves:** end users; the F1 loop (calibration from daily use).
- **Depends on:** a judgement call (orchestrator, with the critique step; the owner decides if it changes calibrated guards); CPU.
- **Source:** Review 2026-12-03: in `src/fidetype/typing_ui/feedback.py` (`LABEL_MAP`, about line 153) the action `chose_offer` maps to reliability `medium`. But its true text is one of the decoder's own offers. So, as with an accept, the label can hold a decoder error that the user did not see. D-19 keeps accepts out of calibration; a chosen offer can still enter the default calibration as a medium-reliability row. Phase P14 (typing page and its feedback file), not P5.
- **Done when:** a written decision (keep `medium`, lower it to `low`, or keep chosen offers out of the default calibration) with its reason; the code, `docs/typing-ui.md` and the tests follow it; a change that affects calibrated guards is in the changelog.

#### P14-137 SignPath prerequisites and the code-signing application
- **Gap:** 470 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-70). Follow-up of P14-37.
- **Status:** `in_progress`. **Update 2026-12-03 (R-71):** steps 1 and 2 done. `facca49`: the installer has a version resource (file and product version) from `__version__`; a code-signing policy page, a README section and a section on the site home page. `a5a0b45`: review fixes. Still open: step 3 (the installer is not built by `release.yml` and is not a release asset: gap 477 = [P14-138](#p14-138-tag-triggered-windows-installer-job-in-the-release-workflow)); step 4 (the owner confirms 2FA); project maturity (SignPath asks for an established project; the repo has 0 stars, so the expected answer is "too early"); step 5 (the owner sends the application).
- **Note (2026-12-03):** the installer is built with Inno Setup, which has its own licence. In the application, ask SignPath whether this is acceptable for a signed open-source release.
- **Priority:** medium.
- **Serves:** end users (a signed installer, no SmartScreen warning).
- **Depends on:** D-15 (yes, 2026-12-03); CPU and text for steps 1-3; the owner for steps 4-5.
- **Source:** D-15 (SignPath Foundation free code signing, application in the owner's name). The SignPath Foundation asks for these items before it accepts a project.
- **Done when:** (1) the home page has a code-signing policy section; (2) the installer has version fields (file and product version); (3) the installer is an asset of a GitHub release; (4) the owner confirms that 2FA is on for the accounts; (5) the owner sends the application (D-15) and the answer is recorded. Expected answer: "too early" (the repo has 0 stars). Then the item records the answer and a date to apply again. Steps 4-5 are owner actions.
- **Note (2026-12-03, R-72):** step 3 has its job now: `release-installer.yml` (P14-138, `ab20d63`, `ae15583`) attaches the installer and its .sha256 to a draft release on a `py-v*` tag. Step 3 is met when the first release with the installer is published (0.2.0, D-01).

#### P14-138 Tag-triggered Windows installer job in the release workflow
- **Gap:** 477 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-71). Follow-up of P14-37, P14-137.
- **Status:** `done`. **Done 2026-12-03 (R-72): `ab20d63`, review fixes `ae15583`.** New `.github/workflows/release-installer.yml`: on a `py-vX.Y.Z` tag it builds the installer through `installer.yml` on the tag SHA, checks the file version, product version and file name against the tag, writes the SHA-256 file and attaches both files to a draft release. It never publishes. It refuses a published release unless a manual run sets `attach_to_published`. The tag must be on `main`; its SHA is pinned and checked again before upload. A disabled SignPath step marks the place for signing. Guard test `tests/test_release_installer_workflow.py`. `docs/RELEASING.md` and the publishing checklist are updated. Independent review and a fix round. **Release note:** after the `py-v0.2.0` tag, edit and publish the draft (`gh release edit --draft=false`); do not run `gh release create`.
- **Priority:** medium.
- **Serves:** end users (a download from the release page); the SignPath application (step 3 of P14-137).
- **Depends on:** P14-37 (installer); decision D-14 (publish the setup .exe and its .sha256 as a preview release asset); the owner approves each release.
- **Source:** SignPath prerequisites (`facca49`, `a5a0b45`): the installer has version fields, but `.github/workflows/release.yml` does not build it. `installer.yml` builds it as a CI artifact only. So the installer is not an asset of a GitHub release.
- **Done when:** a release-workflow job, started by a release tag, builds the installer on `windows-latest` with `tools/installer/build_windows.ps1`, runs the silent install test, and attaches the setup .exe and its .sha256 to the GitHub release, labelled a preview; the job has a clear place for a later signing step (P14-137); `docs/RELEASING.md` names the job.

#### P14-139 Public speech-BCI live demo needs published speech decoder weights
- **Gap:** 492 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-72). Follow-up of P4-02, P14-02.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** outside readers, app developers (a live demo they can run).
- **Depends on:** D-02 (the owner's "upload" of the weights); P14-02.
- **Source:** LSL docs page (`7ec64a7`): a live LSL demo of a speech BCI with the trust guard needs a speech decoder that outside users can download. No speech decoder weights are published yet.
- **Done when:** the weights are published (D-02), and a documented command runs replay -> LSL -> speech decoder -> trust guard -> text with the published weights only.

## P15. Frontier (added 2026-11-15, leads)
**Goal:** move toward the [north star](north-star.md): a BCI that reads language from any body signal, teaches itself from daily use, and provably never puts words in the user's mouth. P15 runs the first experiments of the three frontier pillars and their follow-ups.

**User decision (2026-11-15):** "stop attaching this project to an existing project, find a new frontier that does not exist in BCI yet ... and go that route." P15 leads from now on. No existing item moves, changes its ID or is removed. Existing items become the base: the trust layer is the guarantee engine for F1 and F2; the decoders, adapters and datasets are the base for F3; the NTS spec, SDKs and collector are internal plumbing with a lower priority; the demo shows F1 / F2 progress ([mapping](north-star.md#how-existing-work-maps-in)).

**Pillars** (ranked by the prior-art and feasibility studies, [why new](north-star.md#why-this-is-new)):

| Pillar | Content | Novelty (study) | First experiment |
|---|---|---|---|
| **F1** (lead) | Safe self-improving BCI: the decoder learns from accept / reject / correction feedback, and a stated error bound stays valid through every update | High | E2 |
| **F2** | Faithful LLM decoding: run-time grounding check of LLM text against the neural evidence, risk-controlled hallucination bound, public hallucination benchmark | Medium-high | E3 |
| **F3** | Cross-body language model: shared character / phoneme output space across implant and EMG (later MEG/EEG), "new modality / new user with minutes of data" | High on paper, medium in practice | E1 |

**Rules:**
- Each experiment commits a `plan.md` with frozen success criteria **before** its runs (P14-03 pattern).
- No public novelty claim before P15-10 (focused literature check).
- One GPU job at a time. CPU work runs while the GPU trains.
- Clean track (CC0 + CC BY) and research-only track (emg2qwerty, SpanishBCBL) stay separate. Each checkpoint carries its data licences.
- Silent errors are always reported and never claimed as covered by a guarantee.
- Write-ups are not papers. Papers stay in PUB with no deadline.

### Deliverables
| ID | Item | Pillar | Depends on |
|---|---|---|---|
| **P15-00** | North star page + P15 scope (this phase, diagram, tracker) | all | — |
| **P15-01** | E2 CPU pilot: T12 replay simulator with a simulated user, feedback-only adaptation vs frozen | F1 | T12 v2 decoder, `fidetype.trust.online_risk` |
| **P15-02** | Decoder-update loop + re-calibration hooks in the trust layer (champion / challenger gate) | F1 | P15-01, P14-03, P5-02 |
| **P15-03** | E2 full runs on GPU: T12 (24 sessions), then T15 (45 sessions) | F1 | P15-02, GPU after M4-13 / P11-01 |
| **P15-04** | Online risk control with bandit (shown-only) feedback + a formal statement of what the guarantee covers | F1 | P15-02 |
| **P15-05** | E3: local LLM rescoring / constrained rewrite with a grounding check on T15 and T12 | F2 | local LLM install, M4-12, T12 v2 |
| **P15-06** | Risk-controlled hallucination bound at run time (CRC / LTT on a fluent-wrong loss) | F2 | P15-05 |
| **P15-07** | Public hallucination benchmark: null / scrambled / swapped-signal tracks | F2 | P15-05, P6-02 |
| **P15-08** | E1: Willett character CER at 10–100 % data with text-only, EMG and implant pretrained trunks | F3 | GPU, P11-01 weights (research arm) |
| **P15-09** | "New modality / new user with minutes of data" benchmark + reverse transfer (implant → EMG, E1b) | F3 | P15-08 |
| **P15-10** | Focused literature check before any public novelty claim | all | — |
| **P15-11** | Demo shows F1 / F2: a decoder that improves across sessions while the guarantee line stays | F1, F2 | P15-03 or P15-01, P15-06, P14-06 |
| **P15-12** | Frontier result write-ups (one per experiment, negative results included) | all | P15-01, P15-03, P15-05, P15-08 |
| **P15-13** | Update gate: PER-based non-inferiority challenger test (open gap 1, [details](#p15-13-update-gate-per-based-non-inferiority-challenger-test)) | F1 | M4-13 rerun result H3 (plan); P15-02 |
| **P15-14** | Certified hallucination bound on T12 (or proof that none is possible) (open gap 2, [details](#p15-14-certified-hallucination-bound-on-t12-or-proof-that-none-is-possible)) | F2 | M4-13; pre-registered V-single variant (plan); P15-06 |
| **P15-15** | Hallucination benchmark protocol 0.2: paired swapped / real commit-ratio pass rule (open gap 4, [details](#p15-15-hallucination-benchmark-protocol-02-paired-swapped--real-commit-ratio-pass-rule)) | F2 | P15-07 |
| **P15-16** | Hallucination benchmark baseline that commits often and checks the signal (closed gap 4, [details](#p15-16-hallucination-benchmark-baseline-that-commits-often-and-checks-the-signal)) | F2 | P15-15; M4-13 / P11 decoders; P15-06 |
| **P15-17** | G3 audit: independent proof review and its fixes (open gap 6, [details](#p15-17-g3-audit-independent-proof-review-and-its-fixes)) | F1 | P15-04 |
| **P15-18** | Pilots store per-item null-control outputs (open gap 13, [details](#p15-18-pilots-store-per-item-null-control-outputs)) | all | — |
| **P15-19** | Show usefulness on stronger decoders (P5-01, P15-02, P5-02, P15-06) (open gap 14, [details](#p15-19-show-usefulness-on-stronger-decoders-p5-01-p15-02-p5-02-p15-06)) | all | M4-13 rerun queue, P11-01 |
| **P15-20** | Hallucination split halluc-v0.1 (T15): exact trial-index rule (open gap 34, [details](#p15-20-hallucination-split-halluc-v01-t15-exact-trial-index-rule)) | F2 | P15-07 |
| **P15-21** | Hallucination benchmark: absolute bound on unsupported swapped commits next to the ratio rule (closed gap 52, [details](#p15-21-hallucination-benchmark-absolute-bound-on-unsupported-swapped-commits-next-to-the-ratio-rule)) | F2 | P15-15, P15-16 |
| **P15-23** | Update gate refuses a challenger without champion outputs (open gap 71, [details](#p15-23-update-gate-refuses-a-challenger-without-champion-outputs)) | F1 | P15-13 |
| **P15-24** | Same-decoder re-calibrations under the default-deny gate (open gap 72, [details](#p15-24-same-decoder-re-calibrations-under-the-default-deny-gate)) | F1 | P15-13, P5-01 |
| **P15-25** | E1 readout with the same character LM (open gap 91, [details](#p15-25-e1-readout-with-the-same-character-lm)) | F3 | P15-08 (E1a), P11-07 |
| **P15-26** | T12 replication of LLM rescoring + learned commit confidence (open gap 93, [details](#p15-26-t12-replication-of-llm-rescoring--learned-commit-confidence)) | F1, F2 | P15-22 |
| **P15-27** | Guard n-best top-1 differs from the pipeline top-1 on 9 of 701 trials (open gap 94, [details](#p15-27-guard-n-best-top-1-differs-from-the-pipeline-top-1-on-9-of-701-trials)) | F1 | P15-22 |
| **P15-28** | Recompute the M4-12 and T12 P15-05 / P15-06 / P15-07 WER values with the sorted grounding order (open gap 97, [details](#p15-28-recompute-the-m4-12-and-t12-p15-05--p15-06--p15-07-wer-values-with-the-sorted-grounding-order)) | F1 | P15-27 |
| **P15-29** | Safe WPM interval that includes the calibration draw (open gap 103, [details](#p15-29-safe-wpm-interval-that-includes-the-calibration-draw)) | F1 | P15-26 |
| **P15-33** | E1 low-data recipe that reads the target signal before more source arms (open gap 120, [details](#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms)) | F3 | P15-08 (E1a) |
| **P15-34** | Calibration-inclusive T15 safe WPM lower end above gaze typing (open gap 132, [details](#p15-34-calibration-inclusive-t15-safe-wpm-lower-end-above-gaze-typing)) | F1 / F2 | P15-29 |
| **P15-37** | Lower-variance calibration for the calibration-inclusive safe WPM (open gap 141, [details](#p15-37-lower-variance-calibration-for-the-calibration-inclusive-safe-wpm)) | F1 / F2 | P15-34 |
| **P15-35** | E1 synthetic-sentence augmentation for the minutes-scale recipe (test C2) (gap 139, done 2026-11-21, [details](#p15-35-e1-synthetic-sentence-augmentation-for-the-minutes-scale-recipe-test-c2)) | F3 | P15-33 |
| **P15-36** | E1 budget-matched recipe so that V1 and H1-H4 are valid (gap 140, done 2026-11-22, [details](#p15-36-e1-budget-matched-recipe-so-that-v1-and-h1-h4-are-valid)) | F3 | P15-33, P15-35 |
| **P15-38** | E1 LM readout with the Willett texts blocked from the LM (gap 143, done 2026-11-20, [details](#p15-38-e1-lm-readout-with-the-willett-texts-blocked-from-the-lm)) | F3 | P15-25 |
| **P15-41** | More seeds of the F-R20 recipe at minutes scale (gap 184, done 2026-11-22, negative result, [details](#p15-41-more-seeds-of-the-f-r20-recipe-at-minutes-scale)) | F3 | P15-36 |
| **P15-42** | Better forced aligners for arms R and S (open gap 185, [details](#p15-42-better-forced-aligners-for-arms-r-and-s)) | F3 | P15-36 |
| **P15-43** | C2 budget range of the F-R20 recipe (open gap 194, [details](#p15-43-c2-budget-range-of-the-f-r20-recipe)) | F3 | P15-41 |
| **P15-44** | `control_flags` label in the P15-41 script (gap 195, done 2026-11-24, [details](#p15-44-control_flags-label-in-the-p15-41-script)) | F3 | P15-41 |
| **P15-53** | T12 stage-2 wrapper for E2 (open gap 218, [details](#p15-53-t12-stage-2-wrapper-for-e2)) | F1 | P15-52, P15-49 |
| **P15-54** | F3 at small data with per-session input layers (open gap 219, [details](#p15-54-f3-at-small-data-with-per-session-input-layers)) | F3 | P15-50, P15-08 |
| **P15-55** | Facial-EMG silent-speech baseline on the Gaddy and Klein data (open gap 231, [details](#p15-55-facial-emg-silent-speech-baseline-on-the-gaddy-and-klein-data)) | F3 | P15-08 |
| **P15-56** | New signal-check tracks: truncated signal, graded noise, near-miss sentence swap (open gap 232, [details](#p15-56-new-signal-check-tracks-truncated-signal-graded-noise-near-miss-sentence-swap)) | F2 | P15-15, P15-07 |
| **P15-57** | Periodic literature check (open gap 233, [details](#p15-57-periodic-literature-check)) | all | P15-10 |
| **P15-58** | FALCON EvalAI submission (open gap 234, [details](#p15-58-falcon-evalai-submission)) | F3 | P15-54 |
| **P15-59** | Power of the E2 check block (open gap 236, [details](#p15-59-power-of-the-e2-check-block)) | F1 | P15-49 |
| **P15-60** | Sentence-repeat correlation in the T15 LTT part (closed gap 237, [details](#p15-60-sentence-repeat-correlation-in-the-t15-ltt-part)) | F1 / F2 | P15-48 |
| **P15-61** | Real-system estimate of the noticing-rate lower bound (closed gap 238, [details](#p15-61-real-system-estimate-of-the-noticing-rate-lower-bound)) | F1 | P15-49, P15-04 |

#### P15-00 North star and P15 scope
- **Goal:** write down the new direction and plan the first round.
- **Deliverable:** [north star](north-star.md); this section; P15 in diagram 11 and in the tracker; overview, direction decision and README updated.
- **Done when:** the pages exist, the links check passes, and the tracker shows P15.

#### P15-01 E2 CPU pilot: self-improving replay on T12
- **Goal:** show on CPU that the replay simulator, the simulated user and feedback-only adaptation work end to end, while the GPU is busy.
- **Deliverable:** `experiments/2026-11-16-f1-e2-selfimprove-pilot/` with `plan.md` (frozen before runs), simulator code (replay in time order; accept / reject / retype; q_notice for silent errors; p_sloppy), a frozen trunk with a linear day-input layer, a small subset of T12 sessions, and `results.md`.
- **Depends on:** T12 v2 decoder, `fidetype.trust.online_risk` (`aci`), `SessionRiskMonitor`.
- **Done when:** frozen, feedback-only, oracle and self-training arms run on the subset; each session reports PER, commit rate, wrong-commit rate with CP intervals, silent-error rate and labels used; results are compared with the pre-registered criteria.
- **Result (2026-11-16, done):** [results](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md). 8 arms, 16 T12 days, own CPU decoder. S4 pass (feedback-p0.9 PER 0.470 vs frozen 0.686, CI95 of the difference [-0.249, -0.177]); S1-S3 and S6 pass in every guarded arm; S5 FAILS in every arm (uniform null streams commit: no M2-18 evidence gate in the loop); self-training collapses. Bound near vacuous (88-100 % of commits wrong). Main fix for P15-02 / P15-03: evidence gate + per-update null refusal.

#### P15-02 Decoder-update loop and re-calibration hooks
- **Goal:** the trust layer knows when the decoder changes, and a new decoder goes live only after a check.
- **Deliverable:** an update loop in `fidetype` (name to decide): each update gets a new `config_id`; `aci` runs across updates; an e-process monitor per session; a champion / challenger gate (`block_test` / `block_ltt` on recent feedback that the challenger did not train on); the commit gate and the uniform / shuffled null controls run again on every update; the ledger records each update. Hooks in `TrustGuard` / `OnlineTrustPolicy`.
- **Depends on:** P15-01, P14-03, P5-02.
- **Done when:** unit tests show that a worse challenger is refused, a challenger that fails the null controls is refused, and the `config_id` changes on every accepted update. Tests run in CI.
- **Result (2026-11-16, done):** `GuardedUpdateLoop` safe by construction (evidence gate default, null refusal on every update, champion / challenger, chained `config_id`); the three Done-when tests exist and run in CI. [Gated re-run](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results-gated.md): S5 passes (null commits 2/640 frozen, 0/640 feedback-p0.9; original 281 / 319), S1-S4 pass, but 89-100 % of commits are still wrong and the sign test has no power on top-1 exact loss. Hooks and ledger ([results](../../experiments/2026-11-16-p15-02-hooks/results.md)): `TrustGuardUpdater` swaps a `TrustGuard` config only on an accepted update (`commit_p` raised to the session threshold), `OnlinePolicyUpdater` swaps the `OnlineTrustPolicy` policy and floor; ledger entry kind `update` (proposed / accepted / rejected, hash-linked, `config_id` chain checked by `verify`). T12 replay smoke: 15 proposals, 13 accepted, 2 negative controls rejected with the guard unchanged, ledger verifies. Open for P15-03: a decoder strong enough to test the challenger gate on real data.

#### P15-03 E2 full runs on T12 and T15
- **December 12 batch.** Four checks passed for the T12 wrapper, including its write-free generated dry run. It selects S0–S6 for base, S7 for tuning, S8–S23 for replay and S19–S23 for the primary analysis. Input admission, S7 tuning and word decoding, nightly updates, short-session rules, amendment registration and run approval precede measured T12 replay.
- **Goal:** the F1 evidence on real multi-session data.
- **Deliverable:** T12 with 16–20 adapted sessions × 5 arms × 3 simulated-user settings × 2 seeds; then T15 (45 sessions over 20 months). Simulated accept rates calibrated with `t15_personalUse.pkl` (CC0) when it is local. Results page.
- **Depends on:** P15-02; the GPU after M4-13 and P11-01 (about 2026-11-19).
- **Progress (2026-11-18):** CPU part P15-03a done ([results](../../experiments/2026-11-17-p15-03-f1-m4-13/results.md)): champion / challenger replay on T15 with M4-12, M4-13 and a reversed decoder, 4 runs. H1, H4, H5, H6 pass; H2 and H3 fail with the feedback-r0.3 user (see P15-13). The GPU part stays open.
- **Done when:** the pre-registered criteria of the plan are evaluated on both datasets, including the self-training negative control and the silent-error rates. Cost about 3–8 GPU-h for T12.
- **GPU part (2026-11-23):** pre-registered as [P15-49](#p15-49-gpu-part-of-e2-self-teaching-on-t15) (gap 209, pre-registration `29c1dc9`).

#### P15-04 Bandit-feedback online risk control and guarantee statement
- **Goal:** a bound that uses only the feedback that the user actually gives (the truth is seen only for what was shown or corrected).
- **Deliverable:** an online risk-control method for shown-only feedback, based on the published bandit-feedback conformal work (cited, not copied); a written statement of what the guarantee covers and what it does not (silent errors, per-session vs long-run); evaluation on the P15-03 replays.
- **Depends on:** P15-02.
- **Done when:** the method runs on the T12 replay, its long-run wrong-commit rate is reported with intervals next to `aci`, and the scope statement is in the wiki. A proof is optional; if we claim a new theorem, a fresh-agent review checks it.
- **Result (2026-11-16, done):** [results](../../experiments/2026-11-16-p15-04-bandit/results.md), [scope of the guarantee](f1-guarantee-scope.md). New `fidetype.trust.bandit_risk` (`BanditCommitRiskControl`, `BanditTrustPolicy`): (G1) marginal and (G2) precision ACI need only commit labels, so they are valid with shown-only feedback for any sequence; (G3) forced exploration shown as an OFFER (never a commit) + IPW + Bennett / Ville gives an anytime-valid audit of the wrong commits of every grid threshold (design-based, 1 − δ over the coins). No new theorem claimed (standard tools, cited). Pre-registered replay (plan `d90a49b`): T12 long-run wrong-commit 0.0500 [CP95 0.0308, 0.0762] = `aci` (same 35 commits; bound fixed in advance 0.0875), T15 0.0471 [0.0326, 0.0655]; audit violations 0 / 200 seeds; naive shown-only precision estimate optimistic by up to 0.235, IPW within about 1 SE; silent errors (q_notice 0.9) raise the true rate 0.0500 → 0.0550, not covered. Precision target 0.5 not reachable on these decoders (2-7 commits).

#### P15-05 E3: LLM rescoring with a grounding check
- **Goal:** better text from an LLM, with nothing added that the neural evidence does not support.
- **Deliverable:** a local LLM route (llama.cpp or similar; Apache-2.0 or MIT model; 1.7–8B); arms n-gram / LLM rescoring / LLM rewrite limited to the n-best lattice; grounding by CTC forced-alignment log-prob (threshold τ) plus the guard signals; null, frame-shuffled and swapped-signal controls; T15 published logits as the reference decoder. `plan.md` first, then `results.md`.
- **Depends on:** local LLM install (a 1–10 GB download), M4-12 logits, T12 v2.
- **Result (2026-11-16, DONE: T15 + T12):** [results](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md). Qwen2.5-1.5B (CPU), 8 arms. T15 (701 held out): LLM rescoring + grounding (B1) WER 0.3831 vs 0.3985 (CI95 of the difference [-0.0209, -0.0096]); S1-S3 pass, S4 fails (fluent-wrong commits 2 vs 0). T12 (400 held out, replication): B1 WER 0.3851 vs 0.3885 (CI95 [-0.0086, +0.0021]), 15 commits / 8 wrong (0.0200), fluent-wrong 4 vs 4; S1 fails, S2-S4 pass ("safe but no gain"). F2/E3 does not pass. Replicated on both sets: grounding takes swapped-signal commits to 0 in every arm (ungrounded up to 28 / 25), null 0/300; the 95 % coverage τ never changes the top-1 on true signals. Not replicated: the rescoring WER gain. Follow-up P15-06 (T12 needs a loader there).
- **Done when:** WER, sentence accuracy, wrong-commit rate, fluent-wrong rate and null / swapped commits are reported for all arms on T15 and T12, and compared with the pre-registered criteria.

#### P15-06 Risk-controlled hallucination bound
- **Goal:** a stated bound on the rate of committed text that the signal does not support.
- **Deliverable:** CRC / LTT calibration of τ and the commit threshold on a fluent-wrong loss; a guarantee-sheet entry (α, δ, method, items, assumptions), joined to the P14-03 drop-in wrapper.
- **Depends on:** P15-05.
- **Result (2026-11-16, DONE: T15 + T12; done-when NOT met on T12):** [results](../../experiments/2026-11-16-p15-06-halluc-bound/results.md). New `fidetype.trust.halluc_bound` + `calibrate(grounding=, llm=)`: joint LTT of (commit_p, τ_commit, τ_word) on a fluent-wrong loss, word-level forced-alignment check, sheet entry. Guarantee P(fluent-wrong ≤ 0.01 and wrong-commit ≤ 0.05) ≥ 0.9. On 701 held-out T15 trials the bound held in all 10 guards (fluent-wrong 0-0.0029); fluent-wrong commits B 2→0, C 5→1, D 3→1; swapped-signal commits 0 in every arm (also ungrounded: τ_commit = 0 alone stops them). H1-H4 pass for B1, but B1 never commits (utility 0 of 8 right commits): safe but costly. The `most_right` rule keeps 8 B1 commits (1 fluent-wrong). **T12** (400 held out): the bound is not certifiable in any arm: the LTT test half has 180 items, and α = 0.01 at δ = 0.1 needs at least 230 even with zero losses (0.99^180 = 0.164). Every guard falls back to never commit: 0 commits, null 0/300 + 0/300, swapped 0/400 (P15-05 T12: 15-25 commits, 4-7 fluent-wrong). H1 fails on T12. Next levers: more calibration data, α_h ≥ 0.0128, or one LTT half; a per-word commit (P15-05 / P15-06 follow-up).
- **Done when:** on held-out data of two public sets, the fluent-wrong commit rate is at or below α at the stated confidence, and the controls pass.

#### P15-07 Public hallucination benchmark
- **Goal:** a standard way to measure whether a brain-to-text decoder invents text.
- **Deliverable:** tracks for null, scrambled and swapped-signal inputs; the fluent-wrong metric; a scorer; baselines from P15-05 / P15-06. It is a set of tracks in the P6 leaderboard and the P13 hub, not a new leaderboard.
- **Depends on:** P15-05, P6-02.
- **Result (2026-11-16, DONE):** [results](../../experiments/2026-11-16-p15-07-halluc-bench/results.md), [docs](../../docs/hallucination-benchmark.md). New `fidetype.benchmark.hallucination` (protocol `fidetype.halluc/0.1`) + CLI `python -m fidetype.benchmark.hallucination controls | score | rescore`: deterministic null / scrambled / swapped tracks (the P15-05 / P15-06 recipe, seed 0), fluent-wrong metric (optional llama-cpp LLM; deterministic `conservative` fallback), Clopper-Pearson score card; split files with salted hashes only; outcomes with flags only (no text). Baselines on T15 (701) and T12 (400), 3 systems x 2 fluency modes; CI re-scores all 12 committed outcomes files. Null and scrambled: 0/300 everywhere. Swapped: systems without grounding commit as often as on real input (ratio 1.0); P14-03 guard fails on T12 (25/400, 10 leaks). P15-06 guard passes every track but never commits. Fluent-wrong (LLM): T15 P14-03 0, B0 2; T12 P14-03 4, B0 4 (of 8 wrong). Open: show the tracks on the P6 leaderboard / P13 hub; a baseline that commits often and checks the signal.
- **Done when:** the scorer runs in CI on our baselines for at least two datasets, and the track definitions are documented.

#### P15-08 E1: cross-body pretraining on Willett handwriting
- **Goal:** test whether a trunk pretrained on another body signal helps a low-data target more than text-only pretraining.
- **Deliverable:** Willett character CER at 10 / 25 / 50 / 100 % data; arms random / text-only / emg2qwerty (research track) / KT-sEMG (clean track) / optional T15 character head; same character LM; 2 seeds; licence tag on each checkpoint. `plan.md` first.
- **Depends on:** GPU (after P11-01), P11-01 weights for the emg2qwerty arm, CPU caches at a common frame rate.
- **Done when:** all arms run and the rule "an EMG-pretrained arm beats text-only by more than the seed spread at ≤ 25 % data" is evaluated. A null result is a valid outcome. Cost about 20–45 GPU-h.
- **Progress (2026-11-19, `in_progress`):** part 1 **E1a** pre-registered (`60620ab`, [plan](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md)), code `75c92a6`, GPU run launched 2026-11-19 10:28 (detached, about 10 h). Target Willett handwriting (new sensor + new user); shared output space = the P11-01 98-token character head; arms R random / T text-only (synthetic key renderings, 30,000 steps) / E P11-01 EMG trunk / S shuffled-weight control; labelled budgets 3, 10, 30, 100 min and all (506 min); 2 seeds; final-step test CER on the last block of each session, no LM. Primary H1: E beats T at ≥ 2 of {3, 10, 30} min (seed spread + paired bootstrap); V1 gate, C1 time-shuffle, C2 label-shuffle. Left after E1a: the clean-track KT-sEMG arm (needs a KT-sEMG trunk, P11-06 / gap 86), the optional T15 arm, and the same-LM readout (P15-25, gap 91).
- **Result E1a (2026-11-19, [results](../../experiments/2026-11-19-p15-08-e1-cross-body/results.md)): null for F3 at minutes scale.** V1 pass (E at all 0.395); **H1 fails** (E beats T at 0 of {3, 10, 30} min; at 10 and 30 min T is better, CI95 below 0); H2 and H3 fail; H4 partial (30 min only); C1 pass; **C2 fails** (label-deranged E at 30 min 0.836 vs normal 0.810), so at ≤ 30 min the decoders mostly output the label prior. Mean test CER R / T / E / S: 3 min 0.865 / 0.960 / 0.957 / 0.919; 10 min 1.327 / 0.863 / 0.884 / 0.922; 30 min 0.851 / 0.786 / 0.812 / 1.003; 100 min 0.837 / 0.777 / 0.767 / 0.919; all (506 min) 0.613 / 0.805 / 0.395 / 0.925. Descriptive: at full data the EMG trunk is the best and most stable arm (0.360 / 0.431; R 0.305 / 0.920; T fails at 0.80). One machine-sleep interrupt (S-b30-s0, resume at step 1000) lost or repeated no step. P15-08 stays `in_progress` (KT-sEMG arm); first fix the low-data recipe (P15-33, gap 120). 2026-11-20: P15-33 partial (recipe A: val-C2 pass, test C2 and V1 fail); next P15-35 / P15-36 (gaps 139, 140).
- **Note (2026-11-22, P15-36, results `01ee3b9`):** E1 is now valid under the budget-matched rule (F-R20 at 3 / 10 / 30 min, E1a at 100 min and all): V1 pass, C2 pass on 2 seeds. H1-H4 are each partial (1 win of 3 budgets; H1 wins at 3 min only). P15-08 stays `in_progress` (the KT-sEMG arm is missing).
- **Note (2026-11-22, P15-41, results `02aa679`):** H1 fails on 5 seeds at 10 and 30 min (d = 0.038 [−0.004, 0.081] and −0.002 [−0.034, 0.031]); the 3-min win has no valid control; C2 at 10 min fails on seeds 2-4. So at minutes scale there is no valid evidence that EMG pretraining beats text pretraining. P15-08 stays `in_progress` (the KT-sEMG arm is missing). Follow-up: gap 194 = [P15-43](#p15-43-c2-budget-range-of-the-f-r20-recipe).
- **Note (2026-11-23, P15-43, results `a98964c`):** C2 passes on every seed at none of 3 / 10 / 30 min (100 min not tested). So minutes-scale E1 is "no valid test" with F-R20: the P15-41 30-min null and the 3-min win are both invalid. F3 rests on the full-data result only (E 0.395, V1). P15-08 stays `in_progress` (the KT-sEMG arm is missing). Follow-ups: gaps 197-199 = [P15-45](#p15-45-c2-at-the-full-data-budget-of-e1), [P15-46](#p15-46-stronger-c2-readout-with-repeated-deranged-runs), [P15-47](#p15-47-100-min-c2-with-an-f-r20-recipe).
- **Full-data follow-up (2026-11-23):** [P15-50](#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls) (gap 210, pre-registration `29c1dc9`): tuned R+ / E+ arms, K and I trunk arms, 3 deranged runs per seed.
- **Partial evidence:** 2026-12-16 ([e6e2a3d3](../../experiments/2026-11-19-p15-08-e1-cross-body/results/notes-2026-12-16-transfer-comparison.md)). The secondary seed-spread rule passed at 3 and 100 minutes. Both intervals include zero and primary H1 won at 0 of 3 budgets. The percentage grid and clean KT-sEMG initialization remain missing.

#### P15-09 New-modality benchmark and reverse transfer
- **Goal:** a public test of "new sensor or new user with minutes of data".
- **Deliverable:** benchmark tracks with fixed data budgets (for example 2, 5, 10 minutes) for a new user and a new modality; the reverse direction E1b (pretrain on Willett + T15, fine-tune on KT-sEMG or one emg2qwerty user); clean and research tracks kept apart.
- **Depends on:** P15-08.
- **Done when:** the tracks and baselines exist, and the confound "cross-person vs cross-modality" is stated next to each result.
- **Partial evidence:** 2026-12-16 ([e6e2a3d3](../../experiments/2026-11-19-p15-08-e1-cross-body/results/notes-2026-12-16-transfer-comparison.md)). Existing held-out-user and new-modality baselines confound person and sensor changes. Paired fixed-minute tracks and the E1b reverse-transfer baseline remain missing.

#### P15-10 Focused literature check
- **Goal:** make sure that each novelty claim is true before we state it in public.
- **Deliverable:** a wiki page with the exact claim wordings, the searches (Google Scholar, Semantic Scholar, citing papers of NDT3, BrainOmni, CORP, Tang & Huth 2023) and the result per claim; full-text reads of the closest papers.
- **Depends on:** nothing.
- **Done when:** each F1 / F2 / F3 claim is marked "holds", "narrow it" or "drop it", with sources. The README and any post use only claims marked "holds".
- **Result (2026-11-15, done):** [novelty check 2026-11](novelty-check-2026-11.md). F1: narrow it. F2: narrow it. F3: part 1 holds; "transfer to a new modality" drop it as written (CORTEG), keep only "for text". Safe wordings are in the [north star](north-star.md#verdicts-of-the-literature-check-p15-10-2026-11-15).

#### P15-11 Demo shows F1 / F2 progress
- **Status:** `done`. `5f6f20f` adds a simulated-user session replay to the existing demo. All 25 tests passed. Headless Edge rendered the view at phone width without horizontal overflow. Wrong commits were 50 of 6,720 items (0.74%) and 50 of 56 commits (89.3%). [Demo and screenshot](../../docs/demo.md).
- **Goal:** a person sees in 30 seconds that the decoder improves and the guarantee holds.
- **Deliverable:** a view in the P14-06 demo: replayed sessions in time order, error rate going down, the wrong-commit line staying under α, update events (accepted / refused), and LLM suggestions held back when the signal does not support them. The page states that the input is a replay with a simulated user.
- **Depends on:** P15-01 (pilot data) or P15-03, P15-06, P14-06.
- **Done when:** it runs from one command; a headless Edge screenshot shows the view; no overflow at phone width.

#### P15-12 Frontier result write-ups
- **Status:** `done`. The reviewed local frontier indexes accompany this records batch with the 22 dependencies accounted for. Hosted publication remains unverified. 4e875484.
- **Goal:** credibility: each experiment has a public result that anyone can rerun.
- **Update (2026-12-12).** The updated frontier writeups cover E1 handwriting transfer, E2 T15 learning replay, and E3 replication and card reproduction. Independent local review passed. The parent includes the indexes with the reviewed dependencies in the integration batch. The E1, E2 and E3 result links are updated. Both indexes and the E2 page link to the completed FBX power report. Its synthetic planning screen leaves the real-session requirement of 745 eligible items unverified. Hosted publication and link verification remain pending.
- **Deliverable:** result pages in `experiments/` and the wiki for E2, E3, E1 and their follow-ups, with the plan, the exact config, the controls, a one-command rerun and the limits. Negative results are written up too.
- **Depends on:** P15-01, P15-03, P15-05, P15-08.
- **Done when:** each finished experiment has a result page linked from the [north star](north-star.md) and the [overview](../overview.md). Papers in PUB may cite them later; no paper deadline.
- **Progress (2026-11-18, `in_progress`):** six write-ups exist, linked from the [north star](north-star.md#frontier-result-write-ups-p15-12-2026-11-18) and the [overview](../overview.md): [E2 self-teaching](frontier-e2-self-teaching.md), [F1 online guarantees](frontier-f1-online-guarantees.md), [E3 hallucination](frontier-e3-hallucination.md), [decoder quality](frontier-decoder-quality.md), [safe WPM](frontier-safe-wpm.md), [personalisation and drift](frontier-personalisation-drift.md). Every finished experiment has a page. Left: E1 (P15-08, not run), the P15-03 GPU runs, and the P15-24 verdict (replay running); add them to the pages when they finish.

### Exit criteria (first round)
- E2 (F1) has a pilot and full results on T12 and T15, with the update gate in code (P15-01 … P15-04).
- E3 (F2) has results with a stated hallucination bound and a benchmark track (P15-05 … P15-07).
- E1 (F3) has a result, positive or null, with the text-only control (P15-08), and the new-modality benchmark exists (P15-09).
- Every public novelty claim passed P15-10.
- The demo shows F1 / F2 (P15-11). Each experiment has a write-up (P15-12).

**Effort:** 30–60 agent-days (our estimate); about 30–60 GPU-h in total; user: about 8 h (review of claims, LLM licence choice). **Depends on:** trust layer (P5, P14-03), decoders (M4-12 / M4-13, T12 v2, P11-01), the GPU queue. **Window:** 2026-11-16 → 2027-06-30 for the first round. Later rounds (joint model on one GPU, live user studies) come after it; user studies need ethics approval and volunteers (**externally blocked**).

### Open-gap items (added 2026-11-16)
The user asked that known gaps are fixed later, not forgotten. These items come from agent reports of 2026-11-16. Full list: [open gaps](open-gaps.md). No existing item moved.

#### P15-13 Update gate: PER-based non-inferiority challenger test
- **Gap:** 1 of the [open-gap list](open-gaps.md). Follow-up of P15-02, P15-03.
- **Status:** `done`. Done 2026-11-18 (code + pre-registration `e788029`, [results](../../experiments/2026-11-18-p15-13-gate-fix/results.md)): the default-deny non-inferiority gate (`GuardedUpdateLoop(challenger_test="noninferiority")`, default; unknown truth counts against the challenger; top-1 + CER tie-break; margins 0.1 / 0.1, level 0.05; the sign test stays as an option). Replay of P15-03a on M4-13, both users, 2 seeds: G1-G6 all pass. Broken decoder refused 4 / 4 (48 worse vs 0 better) and 4 / 4 against the weak champion M4-12 (probe W; the old sign test accepted it again with feedback-r0.3: 2 vs 0, p 0.25); worse M4-12 refused in 12 / 12 proposals; better M4-13 accepted 4 / 4 (feedback-r0.3 p 0.038, 0.026); phase-C wrong-commit 0.0082-0.0110 (118 commits); feedback-r0.3 runs now give 28-29 commits (P15-03a: 10-11). Cost: 1 of 8 same-decoder re-calibrations refused (gap 72). Contrast: P15-03a H3 failed. Before: in progress since `e788029`.
- **Depends on:** M4-13 rerun result H3 ([plan](../../experiments/2026-11-17-p15-03-f1-m4-13/plan.md)); P15-02.
- **Source:** Commit `97a2fc4` (trust reruns on M4-13, dry run): the gate accepted the reversed decoder (2 discordant pairs, p 0.25).
- **Done when:** The champion / challenger gate of `GuardedUpdateLoop` (`src/fidetype/trust/adaptive.py`) has a per-item PER (or other continuous loss) non-inferiority test next to the sign test, with a margin fixed in a plan before the runs. A unit test and a replay show that the gate refuses the reversed (broken) decoder of the P15-03a dry run, also when the champion is weak and there are few discordant pairs. The change is decided only after the pre-registered H3 result of the M4-13 rerun is read, and the H3 outcome is quoted in the results.

#### P15-14 Certified hallucination bound on T12 (or proof that none is possible)
- **Gap:** 2 of the [open-gap list](open-gaps.md). Follow-up of P15-06.
- **Status:** `done`. Done 2026-11-18 (pre-registration `97a2fc4`, results `053e329`, [F2 rerun results](../../experiments/2026-11-17-f2-m4-13/results.md), [summary](m4-13-trust-reruns.md)): the pre-registered variant V-single (one fixed-order test on all 360 non-fit T12 items) certifies B1 on T12 v2 at alpha_h 0.01, delta_h 0.1 (0.99^360 = 0.027 <= 0.1); held out (400): fluent-wrong 0.0025, wrong-commit 0.0050, controls 0. V1-V3 pass; V4 fails as written (`config_id` label only; P5-21). Not useful: 3 commits, 1 right. Also filed in the [P15-06 results](../../experiments/2026-11-16-p15-06-halluc-bound/results.md#update-2026-11-18-certified-t12-bound-v-single).
- **Depends on:** M4-13; pre-registered V-single variant ([plan](../../experiments/2026-11-17-f2-m4-13/plan.md)); P15-06.
- **Source:** Commit `958040a` (P15-06 T12: 180 LTT test items < 230 needed at α 0.01, δ 0.1).
- **Done when:** A certified fluent-wrong bound (α, δ stated) exists on held-out T12 data, or a written result shows that no certified bound is possible with the T12 data at the stated α and δ (with the arithmetic). The first try is the pre-registered V-single variant (no ordering split, test on all non-fit items) in the M4-13 rerun queue. The result is filed in the P15-06 results and on this page.

#### P15-15 Hallucination benchmark protocol 0.2: paired swapped / real commit-ratio pass rule
- **Gap:** 4 of the [open-gap list](open-gaps.md). Follow-up of P15-07.
- **Status:** `done` (2026-11-17; pre-registration `4e44c23`, code `40922c5`, [results](../../experiments/2026-11-17-p15-15-halluc-0.2/results.md)). Protocol `fidetype.halluc/0.2`: paired swapped / real test (r 0.5, alpha 0.05, m_min 25), verdict pass / fail / insufficient evidence; 0.1 kept. 10 of 12 committed entries change verdict; no baseline passes. Follow-up: P15-21 (gap 52).
- **Depends on:** P15-07.
- **Source:** Commit `bdefe45` (P15-07 done; fixed rule lets rarely-committing systems pass).
- **Done when:** Protocol `fidetype.halluc/0.2` replaces the fixed 0.05 swapped-commit rule with a pass rule on the swapped / real commit ratio, judged by a paired test on the same items. A system that rarely commits cannot pass only because it rarely commits. The docs, the scorer, the CI re-score of the committed outcomes and the score cards use the new rule; 0.1 results stay readable and are marked as the old protocol.

#### P15-16 Hallucination benchmark baseline that commits often and checks the signal
- **Gap:** 4 of the [open-gap list](open-gaps.md). Follow-up of P15-07.
- **Status:** `done` 2026-12-16 ([7fdf5c55](../../experiments/2026-12-07-halluc-swap-03/notes-2026-12-16-useful-coverage.md)). Negative branch for the tested systems only. Across 42 protocol 0.2 cards, 13 of 21 rows passed all controls. None prespecified a minimum useful real commit rate. Await an independent labelled test of T15 M4-13 with grounded Qwen rescoring and learned confidence (L1, 196/701), with the minimum registered first. Earlier record. The metadata-only feasibility study 2e45105 found no independent labelled held-out inputs compatible with the frozen candidate and all three controls. No new performance result was measured. [Feasibility study](../../experiments/2026-12-06-p15-16-cache-feasibility/feasibility.md).
- **Depends on:** P15-15; M4-13 / P11 decoders; P15-06.
- **Source:** Commit `bdefe45` (P15-07 open point).
- **Done when:** The benchmark has at least one baseline that commits on a useful part of the real-signal items (rate stated in a plan before the run) and also passes the null, scrambled and swapped tracks under the protocol 0.2 rule. If no such baseline exists on current decoders, the result says so and names the decoder it waits for.

#### P15-17 G3 audit: independent proof review and its fixes
- **Gap:** 6 of the [open-gap list](open-gaps.md). Follow-up of P15-04.
- **Status:** `done`. Commits `98daec3` and `2e4e38d` (2026-11-16): all review findings fixed; optional L5 (V uses 1/π) written down as a limit.
- **Partly closed:** Review part done, commit `4cd9cb5`: [G3 audit review](g3-audit-review.md), verdict "sound with fixes" (H1 high: delayed / out-of-order feedback can break the bound; M1 fixed public seed; M2 low-power tests; L1-L5).
- **Depends on:** P15-04.
- **Source:** Commit `4860e51` (P15-04 done; P15-04 done-when asks for a fresh-agent check of any new derivation); review `4cd9cb5`.
- **Done when:** A fresh agent with no context reviews the G3 derivation (forced exploration + IPW + Bennett / Ville audit) in `src/fidetype/trust/bandit_risk.py` against the [scope page](f1-guarantee-scope.md) and the cited papers, and the review is filed in the wiki (done: [G3 audit review](g3-audit-review.md)). The item closes when each issue of that review (H1, M1, M2, L1-L5) is fixed in code, tests or docs, or written as a limit on the scope page and the guarantee sheet. An outside human review, if wanted later, is a separate externally blocked step.

#### P15-18 Pilots store per-item null-control outputs
- **Gap:** 13 of the [open-gap list](open-gaps.md). Follow-up of P15-12.
- **Status:** `done`. `28140da` adds the per-item null-output rule. Review matched the P15-26 producer to eight aggregate scorecards. File metadata confirmed eight nonempty private outputs. The review did not inspect their rows. [Review evidence](../../experiments/notes-2026-12-06-null-control-outputs.md).
- **Depends on:** —.
- **Source:** Commit `9cb7a81` (P5-01 replay used conservative proxies from the P15-02 counts).
- **Done when:** Every new pilot and replay stores per-item outputs of its null controls (uniform, shuffled, swapped where used) next to the real-signal outputs, in the local derived-data folder. The pre-registration template or the P15 rules say so, and the next P15 replay (P15-03 or later) does it, so later work does not need proxies.

#### P15-19 Show usefulness on stronger decoders (P5-01, P15-02, P5-02, P15-06)
- **Adapter review, 2026-12-12.** The four reviewed adapters passed 87 generated CPU cases: 29 M4-13 personal, 19 P11 personal, 23 P11 precision and 16 P11 hallucination-bound. The final two counts replace the initial 17 and 9. M4-13 discloses the 16/701 tuning overlap. P11 personal checks prefix control provenance and frame boundaries. Precision reconciles wrong commits and agreement and enforces whole prompts of at least three keys. The bound adapter checks the split against the independent owner roster and verifies shuffled-window receipts. P15-19 remains in progress. Measured reruns still require admitted decoder outputs, independent control provenance and reporting a useful operating point or a stated null for each outstanding method. This batch adds no registration or measured evidence.
- **Gap:** 14 of the [open-gap list](open-gaps.md). Follow-up of P5-01, P15-02, P5-02, P15-06.
- **Status:** `in_progress` (2026-11-18). M4-13 evidence ([summary](m4-13-trust-reruns.md)): P5-02 useful at precision 0.5 (104 commits, precision 0.837); P15-02 loop (P15-03a) useful with the oracle user (28-29 phase-C commits, precision 0.89-0.90) but the gate fails with partial feedback (P15-13); P15-06 non-vacuous on T15 (36 commits, 34 right) but costly (24 % of the right commits kept). Still needed: P5-01 on M4-13 and all four on the P11 decoders.
- **Depends on:** M4-13 rerun queue, P11-01.
- **Source:** Commits `9cb7a81`, `4355946`, `3dc84bf`, `958040a` (open points: weak decoder).
- **Done when:** P5-01 (personal trust), P15-02 (update loop), P5-02 (precision and online guards) and P15-06 (hallucination bound) are rerun on the M4-13 decoder and on the P11 decoders. Each rerun reports a useful operating point (commits that are mostly right, with the bound kept) or a stated null result. The current decoders are too weak (top-1 almost never right), so the safety results exist but the usefulness does not.

#### P15-20 Hallucination split halluc-v0.1 (T15): exact trial-index rule
- **Gap:** 34 of the [open-gap list](open-gaps.md) (added 2026-11-17 from the T15 split audit). Follow-up of P15-07.
- **Status:** `done` (2026-11-17). The split file states the rule exactly (`rule`, new fields `id_rule` and `id_sessions`: i = position inside the session's `val_eval` list, HDF5 `val` index = 2i + 1, 3 excluded trials keep their i). `fidetype.benchmark.hallucination.ids_from_rule` rebuilds the 701 ids; `tests/test_halluc_bench.py` checks them against the hashes (and against the local HDF5 file when present). `verify_split` with ids from the rule: no problem. Docs: [hallucination benchmark](../../docs/hallucination-benchmark.md#4-files-and-licences).
- **Depends on:** P15-07 (done).
- **Source:** T15 split audit, 2026-11-17 ([page](t15-split-audit.md)), issue C.
- **Gap detail:** `src/fidetype/benchmark/splits/halluc-v0.1/b2t25-t15-val-eval.json` says "odd-index trials per session (val_eval) ... Trial id = <session>|val|<i>". The 701 ids use `i` = the index inside `val_eval` (checked: 701/701). If someone reads `i` as the index inside the HDF5 `val` file, 358 of the 701 ids point to `val_select` (calibration) trials. The text hashes catch such a rebuild, but the rule text should not allow it.
- **Done when:** The rule text and docs/hallucination-benchmark.md state the index exactly (for example "i = position inside the session's val_eval list; the HDF5 val index is 2i + 1"), or protocol 0.2 uses ids that name the HDF5 file index. The split verify command still passes; a test rebuilds the ids from the rule.

#### P15-21 Hallucination benchmark: absolute bound on unsupported swapped commits next to the ratio rule
- **December 12 batch.** Seven checks include the pinned table of 42 public cards (19 patterns). At fixed activity m=18, independent reciprocal blocks with shared signs at P(S)/P(R)=1/2 give a pooled relative-gate pass probability of 0.143068, versus 0.032648 for IID rows and 0.026012 requiring both directions. R is a real commit and S an unsupported swapped commit judged against the source trial. The odd-count extension assumes an independent singleton. The public counts do not identify historical error. At that time registration and eligible cohort evidence remained open.
- **Gap:** 52 of the [open-gap list](open-gaps.md) (added 2026-11-17 from P15-15). Follow-up of P15-15.
- **Status:** `done` 2026-12-16 ([c5308984](../../experiments/2026-12-07-halluc-swap-03/registered-error-results.md)). Registration 22bd2680 preceded the independently reproduced exact checks of the proposed 0.3 reciprocal absolute and ratio gates. Across 42 public cards (19 patterns), the largest one-adverse-direction relative bound was 0.049985604 and the largest absolute upper-miss union bound on the risk grid was 0.042423090. Both are below 0.05 under the registered block independence and directional assumptions. Historical independence is unknown. No cohort verdict or change to 0.1 or 0.2.
- **Earlier status:** `5b3dec5`. The scorer verifies chronological source and reciprocal donor assignments before applying the prospective absolute and ratio bounds. The protocol and generated checks supply no new real-cohort verdict.
- **Depends on:** P15-15 (done); P15-16 (the hole matters only for a system that commits often).
- **Source:** P15-15 results, 2026-11-17 ([results](../../experiments/2026-11-17-p15-15-halluc-0.2/results.md)).
- **Gap detail:** the 0.2 swapped rule bounds P(swapped commit) / P(real commit) <= 0.5. A system that commits on most real items can pass it with a high absolute rate of unsupported swapped commits. The test also treats the pairs as independent, but the language trial of swapped item j is real item perm[j].
- **Done when:** a pre-registered protocol version adds an absolute upper bound on the unsupported swapped-commit rate next to the ratio rule (or a written result shows why the ratio rule is enough), and a simulation or permutation check shows the pair-independence assumption keeps the error at most alpha on the committed outcome patterns. Old protocol results stay readable.

#### P15-22 LLM rescoring with learned and prefix confidence for safe WPM
- **Gap:** 69 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P14-23). Follow-up of P15-05, P14-23.
- **Status:** `done` (2026-11-19; pre-registration `7557b54`, code `9643804`, [results](../../experiments/2026-11-19-p15-22-llm-learned/results.md)). T15 `val_eval` 701, CPU, cache-only decisions. L1 = B1 + `confidence="learned"`: **4.91 [4.25, 5.57]** safe WPM v0.1, certified, 196 commits / 13 wrong, controls pass. H1 vs P5-23 learned (2.64): +2.27 [1.76, 2.81], **L1 beats**; H2 vs the LLM arm alone L0 (4.18; reproduces P15-05 B1 701 / 701): +0.73 [0.19, 1.27], **L1 beats**. Closes P14-23 (gap 53). L2 prefix (secondary): v0.2 7.14 [6.54, 7.70], with reading cost 6.75 [6.21, 7.26] (P5-24: 4.67). Hallucination protocol 0.2: L0 and L1 pass all tracks (0 swapped commits). Fluent-wrong L1 5 / 701 (L0 6). New gaps 93 = P15-26 (T12 replication), 94 = P15-27 (guard vs pipeline top-1).
- **Depends on:** P5-23; P5-24 for the prefix arm; P14-24 (edit 8); about 3 GB RAM for the LLM (P15-05 peak 2.96 GB). CPU.
- **Source:** P14-23 [analysis](safe-wpm-bottleneck.md) (exploratory): the committed P15-05 arms on M4-13, scored with safe-wpm v0.1, give 4.18 (B1 rescore + G), 4.69 (C1) and 4.77 (D1) against 4.02; not pre-registered for safe WPM, margins inside the usual half-width. LLM-rescored top-1 + a learned score gives 4.50.
- **Done when:** a pre-registered T15 replay reports safe WPM (v0.1 and, if P14-26 is accepted, v0.2) for LLM rescoring with the learned and prefix confidence, with controls, grounding and the fluent-wrong rate, and states whether it is above the no-BCI reference with its interval.

#### P15-23 Update gate refuses a challenger without champion outputs
- **Gap:** 71 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P15-13). Follow-up of P15-13.
- **Status:** `done` (2026-11-18, code `0254ebc`; default deny refuses a challenger without champion outputs; opt-out `allow_missing_champion=True`, recorded; unit tests incl. the update-hooks path and PersonalTrust; CHANGELOG).
- **Depends on:** none (CPU, code).
- **Source:** [P15-13 results](../../experiments/2026-11-18-p15-13-gate-fix/results.md#gap-decisions): when a champion exists but its outputs on the check block are not given, `GuardedUpdateLoop._challenger_test` returns None and the challenger can be accepted on the null controls and the block LTT alone. This contradicts "default deny".
- **Done when:** with the default gate, a challenger whose champion outputs are missing is refused with a clear reason (or needs an explicit, recorded opt-out); `TrustGuardUpdater` and `PersonalTrust` paths still pass; a unit test covers both cases; CHANGELOG notes the change.

#### P15-24 Same-decoder re-calibrations under the default-deny gate
- **Gap:** 72 of the [open-gap list](open-gaps.md) (added 2026-11-18 by P15-13). Follow-up of P15-13, P5-01.
- **Status:** `done` (2026-11-18: same-decoder re-calibration rule + pre-registration `0254ebc`, [results](../../experiments/2026-11-18-p15-24-recal-rule/results.md): R1-R7 pass; re-calibrations refused 0 of 8 (P15-13: 1 of 8); every broken or worse decoder still refused).
- **Depends on:** none (CPU).
- **Source:** [P15-13 results](../../experiments/2026-11-18-p15-13-gate-fix/results.md#descriptive-results) (D2): 1 of 8 re-calibrations of the same M4-13 decoder was refused (s1 oracle B6: top-1 changed on 3 of 48 items, 1 worse vs 2 better, p 0.081). With 48 check items and margin_abs 0.1 the absolute branch allows no worse item. A user whose data drift (P5-01 PersonalTrust) may then not be able to re-tune.
- **Done when:** a pre-registered check (for example the P5-01 replay) measures how often re-calibrations of the same decoder are refused, and a chosen remedy (larger check block, a re-calibration path that keeps the top-1 fixed, or a margin for re-calibrations fixed in a plan) keeps the refusal rate of real re-calibrations low without accepting the P15-13 broken or worse decoders.

#### P15-25 E1 readout with the same character LM
- **Gap:** 91 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-08). Follow-up of P15-08.
- **Status:** `done` (2026-11-20; pre-registration `885f9c5`, code `29798a7`, results `44c2d8a`, [results](../../experiments/2026-11-20-p15-25-e1-same-lm/results.md)). F (Tatoeba 6-gram, w 0.5, beta 1, beam 8, fixed in advance) on all 41 E1a runs; C0 exact (greedy edits equal on every sentence). H1 still **fails** (0 / 3; T better than E at 3, 10, 30 min); H2, H3 fail; H4 partial -> fail (30 min: Δ 0.075 < spread 0.077); V1 pass (0.271); C1 pass; C2 fails (0.811 vs 0.887). Full data: E 0.395 -> **0.271**, T 0.805 -> 0.783 (new H5 E beats T at all: pass, robust); R-ball-s0 0.305 -> **0.173**. L1 (LM helps decoders that read the signal) pass. FL (research-only lexicon) gives the same verdicts except H3 partial. F is primary (licence-clean; CER, not guarded commits), FL secondary: a stated deviation from the note below. New gaps 143 = [P15-38](#p15-38-e1-lm-readout-with-the-willett-texts-blocked-from-the-lm), 144 = [P14-48](#p14-48-willett-hw-with-the-same-lm-readout-and-a-no-signal-gate).
- **Depends on:** P15-08 E1a (weights local in `C:/Users/<user>/bci-data/derived/p15-08/runs/`); a licence-clean character LM and CTC beam search (P11-07, gap 87); CPU.
- **Source:** [E1a plan](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md#deviations-from-the-roadmap-item): the roadmap and the north star ask for "greedy CER and CER with the same character LM" (the same-LM rule), so that a gain cannot come from English character statistics alone. E1a reads out greedy CTC only, because no licence-clean character LM exists yet.
- **Done when:** every E1a arm and budget is re-scored with one character LM and one beam setting (fixed before the re-score), and the H1-H4 rules of the E1a plan are evaluated again on the LM CER next to the greedy CER.
- **Note (2026-11-20, P11-14):** use the P11-07 in-beam decoder FL (w 0.25, beta 1, lam 8, beam 8) for the LM CER, and the P11-14 confidence L-FL if any part commits under a guard: it gives the highest certified EMG value (6.80 [4.49, 9.63] with one calibration draw; 5.00 [0.00, 9.55] once the calibration draw is counted, P11-17). FL uses a research-only lexicon term; decoder F (licence-clean LM only, w 0.5) is the clean alternative (L-F 7.02, not the selected arm). Neither meets the 50 ms CPU budget yet (gaps 122, 125).

#### P15-26 T12 replication of LLM rescoring + learned commit confidence
- **Gap:** 93 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-22). Follow-up of P15-22.
- **Status:** `done` (2026-11-19; pre-registration `39e9419`, code `a719794`, `4b7c07c`, `83448eb`, [results](../../experiments/2026-11-19-p15-26-replication/results.md)). T15, four new calibration draws: L1 (B1 + learned) v0.1 5.58, 6.00, 5.23, 5.83 (c1, c2, c3, p1), all certified with the CI lower end above the no-BCI reference; **level and gain replicate (4 / 4 each)**; mean of five T15 values 5.51, SD 0.44 (P15-22 4.91 is the lowest). T12: L1 2.37 [1.34, 3.62] < 4.11: **does not replicate on T12**; H1 vs P5-23 +0.50 [0.05, 1.13], no clear difference; L2 prefix v0.2 + reading cost 4.95 (proposed metric, not decided). Protocol 0.2 passes in every unit. New gap 103 = P15-29.
- **Depends on:** P15-22 (done); the P15-05 T12 caches (`derived/f2-e3-llm-grounding/t12/`); a T12 loader with the word trigram LM (about 2.5-4 GB RAM with the LLM); CPU.
- **Source:** P15-22 ([results](../../experiments/2026-11-19-p15-22-llm-learned/results.md)): the 4.91 safe WPM (v0.1) comes from one participant (T15), one split and one seed. P5-23 replicated on T12 only as "no clear difference".
- **Done when:** a pre-registered T12 replay (fit_a + calibration sessions -> test sessions, as P5-23) reports safe WPM v0.1 (and v0.2) for B1 + learned and B1 + learned prefix against the P5-23 / P5-24 T12 guards, with controls and the hallucination protocol 0.2 check; and a second calibration draw (another seed) on T15 shows how much the 4.91 depends on the split.

#### P15-27 Guard n-best top-1 differs from the pipeline top-1 on 9 of 701 trials
- **Gap:** 94 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-22). Follow-up of P15-22, P15-05.
- **Status:** `done` (2026-11-19, code `296fb88`, [P15-22 addendum](../../experiments/2026-11-19-p15-22-llm-learned/results.md#addendum-2026-11-19-p15-27-check-of-the-9-trial-top-1-difference-gap-94); cause: `GroundingCheck.apply` did not re-sort after demotion; fixed with tests; no P15-22 decision or number changes, 4.91 stays; follow-up P15-28).
- **Depends on:** P15-22 (done; per-trial rows in `derived/p15-22/arm-*.json`). CPU, minutes.
- **Source:** P15-22 ([results](../../experiments/2026-11-19-p15-22-llm-learned/results.md)): in every LLM arm the top-1 text of `guard._last_nb` equals the first item of the decode_fn output on 692 of 701 trials. The decisions use the guard's view. The WER of the guard view is 0.1609, of the pipeline view 0.1617 (P15-05).
- **Done when:** a written check names the cause (for example re-sorting after calibration, ties, or candidate merging in the n-best conversion), states whether any committed decision depends on it, and either fixes it with a test or documents it in docs/trust-guarantee.md.

#### P15-28 Recompute the M4-12 and T12 P15-05 / P15-06 / P15-07 WER values with the sorted grounding order
- **Gap:** 97 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-27). Follow-up of P15-27, P15-05.
- **Status:** `done`. `078ea12` records the independently reproduced, sorted grounding WER. M4-12 B1 fell from 0.3831 to 0.3827. T12 B1 stayed at 0.3851. Top-1 was preserved on 400/400 T12 trials, but the paired interval for B1 minus A0 included zero [-0.0086, +0.0021]. T12 failed registered H4 and H1. [Paired results](../../experiments/2026-11-16-p15-06-halluc-bound/results.md).
- **Depends on:** P15-27 (done); the local M4-12 and T12 caches of P15-05 / P15-06 / P15-07. CPU, cache-only.
- **Source:** P15-27 ([P15-22 addendum](../../experiments/2026-11-19-p15-22-llm-learned/results.md#addendum-2026-11-19-p15-27-check-of-the-9-trial-top-1-difference-gap-94)): before the fix, `GroundingCheck.apply` left a demoted (ungrounded) candidate first in the list, and the P15-05 family computed the B1 WER from that first item. T15 M4-13 B1: 0.1617 -> 0.1609 (S1 still pass). Decisions never used the unsorted list.
- **Done when:** the B1 (and P15-06 / P15-07 grounded) WER values on M4-12 and T12 are recomputed with the sorted order from the committed caches, each changed value gets a dated note next to the original (no silent overwrite), and the wiki pages that quote them (frontier-decoder-quality, frontier-e3-hallucination, m4-13-trust-reruns, north-star) are updated or confirmed.

#### P15-30 First non-English result: Spanish MEG through the trust layer
- **Gap:** 107 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P14-34, M1.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Depends on:** P14-34 (per-language config); SpanishBCBL MEG replay adapter (P4-01, done); a Spanish LM (M1 has a Tatoeba EN/ES character 6-gram, CC BY 2.0 FR); a SpanishBCBL decoder of our own (research-only data, CC BY-NC 4.0).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" SpanishBCBL is Spanish ([SpanishBCBL](../entities/spanishbcbl-dataset.md)). Our M1 MEG decoder ran on it, but no trust result and no safe WPM exist for any non-English data.
- **Done when:** A pre-registered run on SpanishBCBL gives certified safe WPM with the Spanish config, the shuffled and null controls and a Spanish no-BCI reference. The result is labelled research only. A negative result is reported as such.

#### P15-31 Non-Latin scripts: literature and public dataset scan
- **Gap:** 108 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P14-34, P15-10.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Depends on:** P14-34 (the audit names the script-dependent parts).
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" Every dataset we use is in the Latin alphabet (English, Spanish). Scripts such as Mandarin (pinyin input or characters), Arabic (right to left, joined letters) and Hindi (Devanagari) change the output unit, the CTC vocabulary size, word segmentation (Mandarin has no spaces) and the LM.
- **Done when:** A wiki question page lists published non-English BCI language decoding work and public datasets (modality, language, script, size, licence), in the format of [public datasets](public-datasets.md). It names the best first non-Latin target and the changes per script (output unit, segmentation, safe-WPM unit, LM). Each claim has a source.

#### P15-32 Multilingual LM grounding for the guard
- **Gap:** 109 of the [open-gap list](open-gaps.md) (added 2026-11-19 from a user question). Follow-up of P15-05, P15-06, P14-34.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Depends on:** P14-34; P15-30 (non-English data to test on); a local multilingual LLM with an open licence.
- **Source:** User question (2026-11-19): "is this for every language, all devices, UI, SDK, production integration?" The F2 LLM rescoring and grounding check (P15-05, P15-06, P15-22) use English models and English data only. A rescorer can push text toward a dominant language. The grounding check is not tested for this.
- **Done when:** The P15-05 rescoring and grounding check run with a multilingual LLM on English and Spanish data under one pre-registered plan. The swapped-signal and null controls pass per language. A cross-language control (signal from one language, LM prompt in the other) is reported. The hallucination bound holds per language, or the page says why not.

#### P15-33 E1 low-data recipe that reads the target signal before more source arms
- **Gap:** 120 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-08 E1a). Follow-up of P15-08.
- **Status:** `in_progress` (partial, 2026-11-20: val-C2 pass, test C2 and V1 fail; see Result). **Update 2026-12-03 (R-69, D-10): Plan B (`c724b8c`): R reads at 12 sentences per session (C2(R) passes on all seeds), but test CER is about 0.67, on FALCON-H2 data. The done-when (Willett E1a, 30 min) is not met; the gap stays open.** **Update 2026-11-28 (R-45): needs an owner decision; P15-54 adds evidence.** P15-54 plan section 9 says that R reading the signal at 12 and 24 sentences per session meets this gap; both pass there (C2 for R on all seeds; `31b9911`). But this done-when is worded for the Willett E1a setup (30 min, rerun of E1a H1-H4). Not closed.
- **Depends on:** P15-08 E1a (done part; local weights and cache in `C:/Users/<user>/bci-data/derived/p15-08/`); GPU.
- **Source:** [E1a results](../../experiments/2026-11-19-p15-08-e1-cross-body/results.md): C2 fails (label-deranged E at 30 min 0.836 vs normal 0.810) and the time-shuffled CER equals the normal CER at 30 min for every arm, so with ≤ 100 labelled minutes no arm reads the implant signal with the E1a recipe. Random init is unstable (R-b10-s1 1.839, R-all-s1 0.920). A KT-sEMG arm run with the same recipe would hit the same floor.
- **Done when:** a pre-registered pilot on the val block only (no test) picks a low-data recipe (for example frozen trunk + stem-only or low-LR fine-tuning, longer schedules, Willett-style synthetic sentences) under which at least one arm passes C2 at 30 min; then E1a's H1-H4 are rerun with that recipe (same splits, 2+ seeds) before the KT-sEMG arm.
- **Result (2026-11-20, [results](../../experiments/2026-11-20-p15-33-low-data-recipe/results.md)): partial, gap stays open.** Pre-registration `a2906d8`. Val-only search (recipes A-D x arms R, E, 30 min, seed 0) selected **A** (full fine-tune + strong regularisation and augmentation): arm E val CER 0.769, deranged 0.871 vs needed 0.869 (pass by 0.002); B / C (frozen trunk) and D (low LR) had no eligible arm. Test grid with A: **C2 fails** (deranged E 30 min 0.847 vs needed 0.873; normal 0.773); **V1 fails** (best at all = E 0.713 > 0.50; A over-regularises at full data, R 0.976); so **H1-H4 are inconclusive** (raw wins H1 1, H2 2, H3 1, H4 2). C1 pass. Descriptive: E at 3 / 10 / 30 min 0.858 / 0.780 / 0.766 (E1a 0.957 / 0.884 / 0.812); E time-shuffled at 30 min 0.92 vs 0.77 normal. GPU 8.75 h (≤ 10 h). New gaps 139 = [P15-35](#p15-35-e1-synthetic-sentence-augmentation-for-the-minutes-scale-recipe-test-c2), 140 = [P15-36](#p15-36-e1-budget-matched-recipe-so-that-v1-and-h1-h4-are-valid).

#### P15-34 Calibration-inclusive T15 safe WPM lower end above gaze typing
- **Gap:** 132 of the [open-gap list](open-gaps.md) (added 2026-11-20 after P15-29). Follow-up of P15-29.
- **Status:** `done` (2026-11-20; criterion **not met**; [results](../../experiments/2026-11-20-p15-34-margin-guard/results.md)). **Gap 132 closed 2026-11-21** (orchestrator decision) on the branch "or the numbers say why no such guard exists with the T15 data": P15-34 margin arms and the six guarantee-keeping multi-split rules of P15-37 plus R120 give lower ends of about 2.1-3.2; about 3.8 x more labelled calibration data would be needed. The criterion branch (lower end above 4.0153) was **not met**. The goal continues in gap 160 = [P15-39](#p15-39-labelled-t15-like-calibration-data-for-the-calibration-inclusive-safe-wpm). Primary A1 (alpha 0.05, delta 0.025) gives 4.90 [3.11, 6.44] with 40 / 40 draws certified; the lower end is below 4.0153. A safety margin removes no zero draw here and costs 0.45-0.77 WPM per draw; the between-draw spread grows. The P15-29 settings on 40 new draws give 5.35 [4.05, 6.81] (reference, descriptive). Follow-up: [P15-37](#p15-37-lower-variance-calibration-for-the-calibration-inclusive-safe-wpm) (gap 141).
- **Depends on:** P15-29 (done; `fidetype.benchmark.safe_wpm.calibration_draw_interval`); the P15-22 L1 pipeline (LLM rescoring + learned commit score); CPU.
- **Source:** P15-29 ([results](../../experiments/2026-11-20-p15-29-calibration-ci/results.md)): with 40 calibration draws the T15 L1 safe WPM v0.1 is 5.18 [0.00, 6.99]. 2 of 40 draws are above alpha on the test set and earn 0. Certified draws give 3.50-6.82. Variants that were not pre-registered give lower ends of about 3.6. So the lower end is not above the no-BCI 4.0153.
- **Options:** (1) a larger calibration set, so fewer draws commit too much and the between-draw spread falls; (2) a guard with a safety margin, for example a lower target alpha or a smaller delta, so that fewer draws are above alpha on the test set; (3) both. Choose the option and the rule before any number is computed.
- **Done when:** a pre-registered T15 run with `calibration_draw_interval` (K >= 40, same credit rule as P15-29) reports a calibration-inclusive safe WPM v0.1 interval whose lower end is above 4.0153, with the P15-22 controls passing; or the numbers say why no such guard exists with the T15 data.
- **Note (2026-11-21, P11-17):** EMG now shows the same calibration-variance problem (L-FL 5.00 [0.00, 9.55]; 9 / 40 draws above alpha). The EMG version is gap 159 = [P11-19](#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci).

#### P15-35 E1 synthetic-sentence augmentation for the minutes-scale recipe (test C2)
- **Gap:** 139 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P15-33). Follow-up of P15-33.
- **Status:** `done` (2026-11-21). Gap 139 closed. (attempt 1 pre-registration `218d889`, results `6cf8466`; attempt 2 = P15-35b pre-registration `3a95935`, results `e9699a7`, [results](../../experiments/2026-11-21-p15-35b-synthetic-on-top/results.md)): the val-only rule picked F-R20 (forced cut, 20 % of the batch items replaced by synthetic sentences, 4,000 steps, arm E). F-R20 is the only candidate that passes val-C2 with the margin (deranged 0.897 vs needed 0.875). Test C2 passes: deranged 0.877 vs needed 0.847 (normal 0.747). The control A4K (recipe A, 4,000 steps, no synthetic items) has normal val 0.738 but fails val-C2 with the margin (0.859 < 0.868). Seed 1 was skipped by the pre-set GPU-clock rule (6.20 h > 6.0 h). GPU 6.20 h (+ about 0.15 h smoke runs). Evidence 2026-11-22 (P15-36, results `01ee3b9`): the seed-1 F-R20 C2 run passes (deranged 0.870 vs needed 0.803, normal 0.703), so no separate replication gap is needed.
- **History:** P15-35 attempt 1 (2026-11-21, pre-registration `218d889`, results `6cf8466`): no synthetic candidate eligible on val (best E U50 0.813 vs recipe A 0.769), `no_recipe`, no test readout; 1.08 GPU h. Attempt 2 = P15-35b (pre-registration `3a95935`: synthetic sentences on top of recipe A, 4,000 steps, arm E, GPU cap 8.0 h) runs since 2026-11-21. Paused at the user's request at 15:49:08 on 2026-11-21 (`latest.pt` at step 1347 of arm F-R20/E-b30-s0; arm F+100 finished all 4000 steps; 2.54 GPU h so far); exact resume. Resumed at 16:16 on 2026-11-21 after the user allowed the GPU again (exactly at step 1347); at 17:30 arm F+50/E-b30-s0-labelshuf, step 2500 / 4000, 3.78 GPU h.
- **Depends on:** P15-33 (done part; local weights in `C:/Users/<user>/bci-data/derived/p15-33/`); GPU.
- **Source:** P15-33 ([results](../../experiments/2026-11-20-p15-33-low-data-recipe/results.md)): recipe A passed val-C2 by 0.002 only (0.871 vs 0.869); on test the deranged run is 0.847 vs needed 0.873 (normal 0.773), so C2 fails at 30 min.
- **Done when:** a pre-registered val-only pilot adds Willett-style synthetic sentences (character snippets of the budget sentences, cut at character times from a forced alignment of the budget data only, spliced into new sentences) and passes val-C2 with a margin set in advance; then test C2 passes at 30 min for at least one arm.

#### P15-36 E1 budget-matched recipe so that V1 and H1-H4 are valid
- **Gap:** 140 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P15-33). Follow-up of P15-33.
- **Status:** `done` (2026-11-22). Gap 140 closed. (plan `8790238`, code + addendum 1 (file names only) `81ba625`, results `01ee3b9`, [results](../../experiments/2026-11-22-p15-36-budget-matched/results.md)): a val-only rule, fixed before any test number, chose F-R20 at 3 / 10 / 30 min and E1a at 100 min and all (`selection.json` 04:30:59, first new test readout 04:31:13). V1 pass (E at all 0.395). C1 pass. C2 pass on seed 0 (0.877 vs 0.847) and seed 1 (0.870 vs 0.803). H1 (E vs T, primary) partial: a win at 3 min only (0.808 vs 0.888). H2 / H3 / H4 partial: a win at 30 min only. Arm E test CER at 3 / 10 / 30 / 100 min / all: 0.808 / 0.777 / 0.725 / 0.767 / 0.395, the best arm at every budget. Limits: 2 seeds; at 10 and 30 min E beats T by less than the seed spread; the R / S aligners are weak (lag at the 99-frame clip in 6 / 12 libraries); F-R20 not run at 100 min / all. GPU 6.00 h of the 8.0 h cap (launch 1 21:15:16-21:17:05, stopped at step 311 for the user's GPU pause; launch 2 23:15:44-05:13:44, exact resume at step 311). P15-08 stays `in_progress` (KT-sEMG arm).
- **Follow-ups:** gap 184 = [P15-41](#p15-41-more-seeds-of-the-f-r20-recipe-at-minutes-scale) (more seeds); gap 185 = [P15-42](#p15-42-better-forced-aligners-for-arms-r-and-s) (better R / S aligners).
- **Note (2026-11-23, P15-43, results `a98964c`):** the C2 pass at 30 min (seeds 0 and 1) does not hold on seeds 2-4 (deranged 0.849 / 0.889 / 0.860 vs needed 0.865 / 0.922 / 0.871). It was a small-sample pass.
- **Depends on:** P15-33, P15-35 (a minutes-scale recipe that passes test C2); GPU.
- **Source:** P15-33 ([results](../../experiments/2026-11-20-p15-33-low-data-recipe/results.md)): one recipe for all budgets; recipe A (picked for 30 min) over-regularises at 100 min and all (R 0.976, E 0.713 at all), so V1 fails and H1-H4 are inconclusive.
- **Done when:** a pre-registered budget-matched recipe rule (for example the minutes-scale recipe up to 30 min, the E1a recipe at 100 min and all), fixed before any test number, gives V1 pass and test C2 pass; H1-H4 of E1a are then evaluated under it (same splits, 2 seeds).

#### P15-37 Lower-variance calibration for the calibration-inclusive safe WPM
- **Gap:** 141 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P15-34). Follow-up of P15-34 and P15-29.
- **Status:** `done` (2026-11-21; gap 141 closed on the branch "shows with numbers which calibration size would be needed"; method + plan `4e81f16` before any number, code `6de1779`, stage S + addendum `77c3df6` before the main run, results `105c5d0`, [results](../../experiments/2026-11-21-p15-37-multi-split/results.md)). primary BMED-3 (3 splits at delta / 3, median guard; named before the main run) T15 calibration-inclusive safe WPM v0.1 **4.73 [2.60, 6.24]** (K = 40, all certified), below 4.0153: criterion not met. Same 40 draws: A0 (P15-29 settings) 5.26 [2.95, 6.89]; AND-2 4.82 [2.83, 6.29]; AND-3 4.55 [2.75, 5.89]; AND-4 4.37 [2.45, 5.78]; BMAX-2 5.39 [3.20, 6.83] (descriptive); BMAX-3 5.29 [2.10, 6.77] (1 above-alpha draw). R120 (P15-29 + P15-34 A0 + this A0, not blind) 5.26 [2.94, 6.91], 2 / 120 above alpha. Multi-split cuts the between-draw SD only 4-15 % (AND-3 0.78 vs A0 0.92; within-draw 0.34) and costs 0.44-0.89 WPM in the mean for AND / BMED. The P15-34 lower end 4.05 did not replicate (2.95 on the new draws). Projection (pre-registered, rough, assumes 1/sqrt(n)): about **2,760 calibration items** (3.8 x the 722 of `val_select`) are needed; exploratory certified-only SD gives about 1,580. method.md: only AND and Bonferroni + selection keep the LTT guarantee exactly (cross-fitting, jackknife+, CV+, cross-conformal and CRC do not at this size). Library: do not ship a multi-split `calibrate` now.
- **Follow-ups:** gap 160 = [P15-39](#p15-39-labelled-t15-like-calibration-data-for-the-calibration-inclusive-safe-wpm) (labelled T15-like calibration data, externally blocked); gap 161 = [P15-40](#p15-40-check-the-1n-assumption-of-the-calibration-size-projection) (check the 1/sqrt(n) assumption). Gap 159 = [P11-19](#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci) gets this result as evidence.
- **Depends on:** P15-29 / P15-34 (done; `calibration_draw_interval`); new labelled data or a calibration-procedure change; CPU.
- **Source:** P15-34 ([results](../../experiments/2026-11-20-p15-34-margin-guard/results.md)): on T15 the between-draw SD of the safe WPM (0.63-0.91) is 2-3 times the within-draw SD (0.34). A safety margin lowers every draw and widens the spread (A1 4.90 [3.11, 6.44]). The lower end of the P15-29 settings depends on the draw set: 0.00 in P15-29 (2 / 40 above-alpha draws), 4.05 on 40 new draws (none).
- **Options:** (1) more labelled calibration data that is not in `val_eval` (more T15-like sessions, other participants, other datasets); (2) a calibration procedure with lower variance, for example cross-fitting so that more of the 722 items take part in certification, with a proof that the guarantee still holds; (3) a pre-registered larger K (80 or more) for the P15-29 settings, so that the interval does not depend on one or two rare draws. Choose before any number is computed.
- **Done when:** a pre-registered run shows a calibration-inclusive T15 lower end above 4.0153 with the P15-29 credit rule, or shows with numbers which calibration size would be needed.
- **Note (2026-11-21, P11-17):** EMG shows the same calibration-variance problem (between-draw SD 2.94 vs within-draw 1.19). Gap 159 = [P11-19](#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci) applies this item's method to EMG L-FL when the result is in.

#### P15-39 Labelled T15-like calibration data for the calibration-inclusive safe WPM
- **Gap:** 160 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P15-37). Follow-up of P15-37, P15-34. Continues the goal of gaps 132 and 141 (closed).
- **Status:** `externally_blocked` (needs new labelled data).
- **Depends on:** about 1,600-2,800 labelled T15-like trials outside `val_eval`, or another participant or dataset with the same task; the P15-22 L1 pipeline; `calibration_draw_interval`; CPU.
- **Source:** P15-37 ([results](../../experiments/2026-11-21-p15-37-multi-split/results.md)): with the 722 `val_select` items no guarantee-keeping guard lifts the T15 calibration-inclusive lower end above 4.0153 (primary BMED-3 4.73 [2.60, 6.24]; R120 5.26 [2.94, 6.91]). The pre-registered projection needs about 2,760 calibration items (3.8 x 722); the exploratory certified-only figure is about 1,580.
- **Done when:** a pre-registered calibration-inclusive run on that data (P15-29 credit rule, K stated in advance) reports a lower end above 4.0153, or numbers say why not. The run also tests the projection.
- **Evidence (2026-11-21, P15-40, results `23ae9bd`):** the 1/sqrt(n) check gives b_D2 = 0.48 [0.12, 0.83] and a revised n* about 2,520 [1,080, 460,000] (P15-37: 2,764). A tighter exponent needs new data, so that part folds into this item.
- **Route (2026-11-23):** [P15-48](#p15-48-t15-calibration-hold-out-retrain) (gap 208) makes the labelled calibration data ourselves: it holds out 2,216 training trials by sentence group (pre-registration `29c1dc9`).

#### P15-40 Check the 1/n assumption of the calibration-size projection
- **Gap:** 161 of the [open-gap list](open-gaps.md) (added 2026-11-21 by P15-37). Follow-up of P15-37.
- **Status:** `done` (2026-11-21; plan `f83397a`, code and plan addendum `1d64217`, results `23ae9bd`, [results](../../experiments/2026-11-21-p15-40-sqrt-n-check/results.md)). Gap 161 closed. D2 between-draw SDs 1.234 / 1.089 / 0.884 at n = 361 / 481 / 722. Fitted exponent b_D2 = 0.48 [0.12, 0.83], consistent with 1/sqrt(n). Revised n* about 2,520 [1,080, 460,000] (P15-37: 2,764). D1 b = 0.75 gives n*_A about 1,770. The mean is not fixed below 722 (4.64 / 4.70 / 5.19). The design effect is not confirmed on certified-only draws. The P15-37 decision stands. A tighter exponent needs new data, so it folds into gap 160 (P15-39).
- **Depends on:** P15-37 (done; `experiments/2026-11-21-p15-37-multi-split/run.py`); CPU.
- **Source:** P15-37 ([results](../../experiments/2026-11-21-p15-37-multi-split/results.md)): the projection n* about 2,760 assumes that the between-draw SD falls as 1/sqrt(n) and that the mean and the within-draw SD stay fixed. Both assumptions are unverified.
- **Done when:** sub-sampling `val_select` (n = 361 / 481 / 722) on CPU reports the between-draw SD at each n, the fitted exponent and the revised n*.

#### P15-38 E1 LM readout with the Willett texts blocked from the LM
- **Gap:** 143 of the [open-gap list](open-gaps.md) (added 2026-11-20 by P15-25). Follow-up of P15-25.
- **Status:** `done` (2026-11-20; pre-registration and code `1dd2a1a`, results `fe3e564`, [results](../../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/results.md)). Done 2026-11-20: the Tatoeba 6-gram rebuilt with all 907 Willett texts blocked (LM0 recipe check exact; LMa / LMb 0). F re-score of the 41 E1a runs: no verdict changes (H1 fail, H4 fail, H5 pass robust, V1 pass 0.273); max per-run CER change 0.0015; E full data 0.271 -> 0.273, R-ball-s0 0.1734 -> 0.1743. emg2qwerty: no Willett text overlaps; the P11-11 LM already blocks the EMG test texts, so no EMG re-measure. The `willett-hw` readout with this LM is gap 146 = [P14-50](#p14-50-willett-blocked-tatoeba-lm-as-the-willett-hw-lm-readout).
- **Depends on:** P15-25 (done; log-probs local in `C:/Users/<user>/bci-data/derived/p15-25/lp/`); the P11-11 LM build rule (`stage_lm`); CPU.
- **Source:** P15-25 ([results](../../experiments/2026-11-20-p15-25-e1-same-lm/results.md)): 13 of 80 Willett test sentences (5 of 47 unique texts), 9 of 106 val and 97 of 781 pool sentences occur in the Tatoeba English export. The P11-11 LM blocked only emg2qwerty texts. The arm comparison is fair (same LM for all), but the absolute LM CER can be optimistic.
- **Done when:** the Tatoeba 6-gram is rebuilt with every Willett sentence blocked (exact and containment, the P11-11 rule), the 41 E1a runs are re-scored with decoder F, and the change of each H verdict and of the full-data E / R CER is reported.

#### P15-41 More seeds of the F-R20 recipe at minutes scale
- **Gap:** 184 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P15-36). Follow-up of P15-36, P15-08.
- **Status:** `done` (2026-11-22; negative result). Gap 184 closed. (plan `043486f` 09:31:48, code `8f70f1e` 09:34:55, results `02aa679` 21:43:59, [results](../../experiments/2026-11-22-p15-41-more-seeds/results.md)): seeds 2-4 of F-R20 (arms E and T) at 3 / 10 / 30 min, pooled with seeds 0-1 of P15-36. H1 fails on 5 seeds (paired t): E vs T at 10 min d = 0.038 [−0.004, 0.081], at 30 min −0.002 [−0.034, 0.031]. The 3-min win (0.095 [0.066, 0.124], 5 / 5 seeds) has no valid control. C2 (arm E, 10 min, deranged labels) fails on seeds 2, 3 and 4 (seed 4: deranged 0.787 = normal 0.789), so H1 is flagged invalid and minutes-scale H1 is "not supported". H2-H4 were left out by the plan (R / S cost) and move to gap 185 (P15-42). GPU 7.82 h of the 8.0 h cap, one launch 09:35:12-17:24:15. P15-08 stays `in_progress`.
- **Follow-ups:** gap 194 = [P15-43](#p15-43-c2-budget-range-of-the-f-r20-recipe) (C2 budget range); gap 195 = [P15-44](#p15-44-control_flags-label-in-the-p15-41-script) (`control_flags` label, low priority); H2-H4 go to gap 185 = [P15-42](#p15-42-better-forced-aligners-for-arms-r-and-s).
- **Depends on:** P15-36 (done; local weights in `C:/Users/<user>/bci-data/derived/p15-36/`); GPU.
- **Source:** P15-36 (2026-11-22, results `01ee3b9`, [results](../../experiments/2026-11-22-p15-36-budget-matched/results.md)): H1 wins at 3 min only. At 10 and 30 min E beats T on average (0.777 vs 0.783, 0.725 vs 0.743), but by less than the seed spread (0.042, 0.044). Two seeds give a weak spread estimate.
- **Done when:** a pre-registered run with 3-5 seeds of F-R20 at 3 / 10 / 30 min (arms R, T, E, S) re-evaluates H1-H4 with the E1a rule; optionally F-R20 at 100 min checks the recipe boundary.

#### P15-42 Better forced aligners for arms R and S
- **Gap:** 185 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P15-36). Follow-up of P15-36, P15-35.
- **Status:** `todo`.
- **Depends on:** P15-36 (done); GPU.
- **Source:** P15-36 (2026-11-22, results `01ee3b9`, [results](../../experiments/2026-11-22-p15-36-budget-matched/results.md)): the forced-aligner lag hit the 99-frame clip in 6 of 12 R / S libraries, so for R and S the synthetic sentences may be close to noise. H2-H4 win only at 30 min, where R and S are poor and unstable.
- **Done when:** a pre-registered rule gives R and S usable aligners (lag inside the clip in every library), or uses the uniform cut for weak aligners, and H2-H4 are re-checked under it.

#### P15-43 C2 budget range of the F-R20 recipe
- **Gap:** 194 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P15-41). Follow-up of P15-41, P15-36.
- **Status:** `done` (2026-11-23; negative result, outcome C). Gap 194 closed. (plan `bd673ae`, code `6235d69`, results `a98964c`, [results](../../experiments/2026-11-23-p15-43-c2-30min/results.md)): C2 (arm E, deranged labels) passes on every seed at none of {3, 10, 30} min. 30 min fails on seeds 2-4 (deranged 0.849 / 0.889 / 0.860; needed 0.865 / 0.922 / 0.871); seeds 0 and 1 still pass. 3 min: seed 0 passes (+0.017), seed 1 fails (−0.066); the stop rule skipped seeds 2-4. 10 min failed already (P15-41). 100 min was not tested (no F-R20 100-min recipe), and we do not claim that it fails. So minutes-scale E1 is "no valid test" with F-R20: the P15-41 30-min null and the 3-min win are both invalid. F3 rests on the full-data result only (E 0.395, V1). GPU 2.22 h, one launch 2026-11-22 22:13:42 to 2026-11-23 00:26:40. P15-08 stays `in_progress`.
- **Follow-ups:** gap 197 = [P15-45](#p15-45-c2-at-the-full-data-budget-of-e1) (C2 at full data); gap 198 = [P15-46](#p15-46-stronger-c2-readout-with-repeated-deranged-runs) (stronger C2 readout); gap 199 = [P15-47](#p15-47-100-min-c2-with-an-f-r20-recipe) (100-min C2, low priority).
- **Serves:** research labs.
- **Depends on:** P15-41 (done; local weights and libraries); GPU.
- **Source:** P15-41 (2026-11-22, results `02aa679`, [results](../../experiments/2026-11-22-p15-41-more-seeds/results.md)): C2 (arm E, deranged labels) at 10 min fails on seeds 2, 3 and 4 (seed 4: deranged 0.787 = normal 0.789). P15-36 checked C2 at 30 min on seeds 0 and 1 only (pass). No new seed has a 30-min C2, and no seed has a 3-min C2.
- **Done when:** a pre-registered run reports C2 at 30 min for seeds 2-4 and the smallest budget in {3, 10, 30, 100} min where C2 passes on all 5 seeds (or that none does). E1 arm comparisons then use only budgets where C2 passes on every seed.

#### P15-44 control_flags label in the P15-41 script
- **Gap:** 195 of the [open-gap list](open-gaps.md) (added 2026-11-22 by P15-41). Follow-up of P15-41.
- **Status:** `done` (2026-11-24, commit `90f8220`). Gap 195 closed. `control_flags` show pass / fail per control and seed; a test covers it; `summary.json` was relabelled from the stored rows (no rerun, no number changed). Full suite 1940 passed, 45 skipped on `c53e6d8`; wording check 0 ids. Low priority.
- **Serves:** research labs.
- **Depends on:** P15-41 (done); CPU. Low priority.
- **Source:** P15-41 (2026-11-22, results `02aa679`, [results](../../experiments/2026-11-22-p15-41-more-seeds/results.md)): in `experiments/2026-11-22-p15-41-more-seeds/p41.py` the `control_flags` strings read "C2 done on seed k" (the run status). `C2.<k>.pass` = false is the correct value.
- **Done when:** `control_flags` shows pass or fail for each control and seed, a test covers it, and the committed `summary.json` is regenerated from the stored numbers (no rerun) or carries a note.

#### P15-45 C2 at the full-data budget of E1
- **Gap:** 197 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P15-43). Follow-up of P15-43, P15-36.
- **Status:** `done` (2026-11-23, results `273fba2`, [results](../../experiments/2026-11-23-p15-45-c2-full-data/results.md); pre-registration `20f9f5b`, code `d4f5990`). Gap 197 closed. **Outcome A:** C2 passes on all 5 seeds at the full-data budget (E1a recipe, budget all, arm E). Deranged test CER 0.979 / 0.866 / 0.953 / 0.896 / 0.876 vs needed 0.750; normal 0.360 / 0.431 / 0.329 / 0.420 / 0.366; min margin +0.116. Arm E 5-seed mean 0.381. C1 passes on the new seeds. 2.52 GPU h. The run used the E1a recipe, not F-R20 (the plan states this). The north-star F3 row now states that the full-data result has a valid label-deranged control.
- **Serves:** research labs.
- **Depends on:** P15-43 (done); the E1a full-data recipe (or F-R20 at the full budget); GPU, long (estimate the cost in the plan). Medium priority.
- **Source:** P15-43 (2026-11-23, results `a98964c`, [results](../../experiments/2026-11-23-p15-43-c2-30min/results.md)): C2 fails at 3, 10 and 30 min on at least one seed, so F3 rests on the full-data result only (E 0.395, V1). That result has no label-deranged control on more than one budget-matched seed set.
- **Done when:** a pre-registered run (GPU cost estimated in the plan) reports C2 (arm E, deranged labels; rule: deranged test CER >= max(0.75, normal + 0.10)) at the full-data budget on at least 3 seeds, with normal and deranged runs on the same seeds and pass or fail per seed. The F3 row of the north star then states whether the full-data result has a valid control.

#### P15-46 Stronger C2 readout with repeated deranged runs
- **Gap:** 198 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P15-43). Follow-up of P15-43.
- **Status:** `todo`. Medium priority.
- **Serves:** research labs.
- **Depends on:** P15-43 (done; local per-sentence outputs in `C:/Users/<user>/bci-data/derived/p15-43/`); GPU for the extra deranged runs; CPU for the bootstrap. Medium priority.
- **Source:** P15-43 (2026-11-23, results `a98964c`, [results](../../experiments/2026-11-23-p15-43-c2-30min/results.md)): the C2 margins are near the threshold on every seed (fails −0.011 to −0.033; passes +0.030 and +0.067). One deranged run per seed cannot separate a true gap of about 0.08-0.10 from a gap of 0.10 or more.
- **Done when:** a pre-registered C2 rule uses several deranged runs per seed (the number fixed in the plan) and a paired sentence bootstrap CI of the deranged − normal test CER gap, with a pass rule stated before any number. It is applied to at least one E1 budget and reports pass or fail per seed with the CI. Later E1 checks use this rule.
- **Full-data follow-up (2026-11-23):** [P15-50](#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls) (gap 210, pre-registration `29c1dc9`): tuned R+ / E+ arms, K and I trunk arms, 3 deranged runs per seed.

#### P15-47 100-min C2 with an F-R20 recipe
- **Gap:** 199 of the [open-gap list](open-gaps.md) (added 2026-11-23 by P15-43). Follow-up of P15-43, P15-36.
- **Status:** `done` 2026-12-16 ([fe66863d](../../experiments/2026-11-23-p15-43-c2-30min/notes-2026-12-16-100min-c2.md)). Numerical alternative. Decline a stand-alone five-seed extension at about 6.3 GPU hours for one derangement per seed. Similar time buys two more controls per seed at 30 minutes. No qualifying 100-minute F-R20 C2 result exists in the records checked. Whether 100 minutes is the smallest passing budget remains undetermined.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** P15-43 (done); a new, pre-registered F-R20 recipe choice at 100 min; about 12 GPU h. Low priority.
- **Source:** P15-43 (2026-11-23, results `a98964c`, [results](../../experiments/2026-11-23-p15-43-c2-30min/results.md)): 100 min was not tested, because no F-R20 100-min recipe exists. E1a already reported C2 failing at <= 100 min with its own recipe. Gaps 197 and 198 give more information per GPU hour.
- **Done when:** a pre-registered F-R20 recipe at 100 min reports C2 on all 5 seeds (pass or fail per seed), or numbers say why not (for example the GPU cost). The result says whether 100 min is the smallest budget where C2 passes on every seed.
- **Full-data follow-up (2026-11-23):** [P15-50](#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls) (gap 210, pre-registration `29c1dc9`): tuned R+ / E+ arms, K and I trunk arms, 3 deranged runs per seed.

#### P15-48 T15 calibration hold-out retrain
- **Projection review (Dec 12).** On generated inputs, the limited train/val_select projection reproduced both registered writer outputs byte for byte. Six tests covered parity, forbidden fields and binding the projection to original source stamps. The candidate accepts projected bytes and an independently pinned receipt. It cannot extract from mixed metadata, verify source stability across extraction or deliver the trusted private pair. D-27 route 2 remains decided. The alternative contract awaits an explicit decision. [Decision queue](decision-queue.md#decided).
- **Gap:** 208 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the frontier plan). Follow-up of P15-39, P15-37.
- **Status:** `in_progress`. 8d94bb3 binds tune keys and decode archives to the registered split and adds the fit, draw and terminal report runners. Generated checks cover the pipeline. The real tune-only smoke, queue admission, registered training and calibration-inclusive safe-WPM interval over 120 draws against 4.0153 remain open. The private split.json and source-bound tune-labels.json were absent at admission. The normal CPU validator refused before decode. Supply the trusted pair or assign an isolated preparer with explicit authority to parse the mixed source. D-27 decided 2026-12-11 (D-35): route 2, a separate isolated CPU preparer runs the registered split writer under the stated read limits. It has not run yet. The protocol prescribes the split procedure and names no preparer. The smoke worker remains tune-only.
- **Split audit (2026-11-25).** Amendment 1 (`98db2e2`) and `calibrate(groups=)` (`d0a6a29`) apply rules 5 and 6 with the existing `config_id`. The former split crossed about 110 sentence groups per draw in arm A. The amended split crossed zero. Follow-up gap 237 is [P15-60](#p15-60-sentence-repeat-correlation-in-the-t15-ltt-part).
- **Serves:** research labs.
- **Depends on:** pre-registration `29c1dc9`; a free GPU (local, or rented once the user approves); CPU for the hold-out rule.
- **Source:** frontier plan (user "go", 2026-11-23), direction 2. Pre-registration `29c1dc9` ([plan](../../experiments/2026-11-23-t15-calibration-holdout/plan.md); `holdout.py` + 7 CPU tests): 2,216 trials held out by sentence group; calibration pool 2,688; safe-WPM v0.2 with K = 120; pass = lower end > 4.0153. It is the route for gap 160 = P15-39 with our own hold-out (no new outside data).
- **Done when:** the pre-registered run reports the calibration-inclusive safe-WPM v0.2 interval (K = 120) and whether its lower end is above 4.0153, or numbers say why not.

#### P15-49 GPU part of E2 self-teaching on T15
- **Gap:** 209 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the frontier plan). Follow-up of P15-03.
- **Status:** `done`. **Done 2026-12-02 WITH CAVEATS (results `fb9a549`, review fixes `5514397` after an independent critique, all findings fixed; recorded R-65):** E2 ended 2026-12-02 14:18:05: 24 / 24 runs, 73.0 GPU h ([results](../../experiments/2026-12-02-e2-analysis/results.md)). Pre-registered outcome A (P1-P5 pass) in both readings. Real evidence: P1 (FB - F phase-C WER, last third, U1: -0.347 [-0.476, -0.234] seed 0, -0.370 [-0.492, -0.257] seed 1), the WER part of P4 (SH - F +0.499 / +0.157) and P5 (gate audit). **Caveats:** (1) P2a, P2b, P2b_q, P3 and the wrong-commit bound are VACUOUS: 0 commits in every run (0 of 4,495 phase-C items per run). E2 gives no evidence about wrong-commit safety across updates; the follow-up is gap 290 = P15-81. Cause confirmed: start guard `commit_max_risk` 0.1 vs median guard risk 0.816; 0 / 104 LTT commits on S8; 0 / 210 on the S8 grid. (2) The update gate accepted harmful shuffled-label decoders (gap 441 = P15-84). (3) Naive self-training gave a small CI-clear gain (ST - F -0.050 / -0.046), and CR is about equal to FB with no equivalence margin (gap 445 = P15-87). (4) The start-guard offer null control failed in warn mode (gap 443 = P15-86). (5) The runner does not record s/step (gap 444 = P2-62). (6) T12 stage 2 did not run; that part of the done-when stays with gap 218 = P15-53 (T12 wrapper and a second amendment first). Lesson: a pre-replay check that the start guard commits (gap 442 = P15-85).
- **Serves:** research labs.
- **Depends on:** pre-registration `29c1dc9`; the run wrapper (gap 212 = P15-52); GPU (local or rented).
- **Source:** frontier plan (user "go", 2026-11-23), direction 1. Pre-registration `29c1dc9` ([plan](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md)): T15, then T12 as stage 2; primary P1: FB-F WER change <= -0.02 on 2 / 2 seeds; the bound must hold through every accepted update. It is the open GPU part of P15-03.
- **Done when:** the pre-registered criteria are evaluated on T15 (and on T12 at stage 2), with the self-training and shuffled-label controls, and the wrong-commit bound is reported for every accepted update.

#### P15-50 F3 at full data with tuned arms and repeated deranged controls
- **Gap:** 210 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the frontier plan). Follow-up of P15-08, P15-45, P15-46, P15-47.
- **Status:** `done` (2026-11-27, results `5069baf`, [results](../../experiments/2026-11-23-f3-full-data-controls/results.md)). Gap 210 closed. Pre-registered **outcome B**: a better initialisation than text-only, not a cross-body gain over a tuned random init. H1 (E+ beats R+) fails (part b: t CI95 [-0.039, +0.957]); H2 (E+ beats T) passes; H4 (I beats R+) fails; K not run (dependency). E+ mean test CER 0.164; C1 and C2 pass for E+ on every seed. The new-head arms did not train on 3 of 5 (R+) and 4 of 5 (I) seeds. 41.49 GPU h of the 45 h cap; no run cut. Follow-ups: gap 239 = [P15-62](#p15-62-stable-new-head-training-then-e-vs-a-random-init-that-trains), gap 240 = [P14-65](#p14-65-repackage-the-willett-hw-decoder-with-the-tuned-r-recipe). History: was `in_progress` (GPU job since 2026-11-23 21:03:50; wrapper `88a3ab8`, no result; stage-1 recipe selection `3bb55f0`, val only, before any stage-2 test number). Stage 1 picked R+: lr 5e-4, 6000 steps (mean val CER 0.171); E+: lr 1e-3, 6000 steps (mean val CER 0.120). Several R cells were excluded by the pre-registered > 0.90 rule. At 2026-11-24 08:50 the T15 trunk pretraining (arm I) was at step 10,000 / 30,000; 11.7 GPU h used. Arm I pretraining ended 11:10:21 (30,000 steps); stage 2 started then. At 12:12 stage 2 ran arm R-ball-s0, step 4,500 / 6,000 (GPU clock 14.71 h at its start, 11:46). At 2026-11-25 06:36 stage 2 ran the label-shuffled R controls (`R-ball-s4-labelshuf`), GPU clock 32.30 h of the 45 GPU-h cap; expected end about 2026-11-25 18:00; the last I-deranged runs may be cut by the cap ("not run (cap)"). Not done.
- **Serves:** research labs.
- **Depends on:** pre-registration `29c1dc9`; the run wrapper (gap 212 = P15-52); the local GPU after P15-45; the K arm needs P11-06 (gap 86).
- **Source:** frontier plan (user "go", 2026-11-23), direction 3. Pre-registration `29c1dc9` ([plan](../../experiments/2026-11-23-f3-full-data-controls/plan.md)): tuned R+ / E+ arms (same val-only rule), K (KT-sEMG trunk) and I (T15 trunk) arms, 3 deranged runs per seed. It applies the repeated-deranged rule of P15-46 (gap 198). The packaged `willett-hw` decoder is R seed 0 (CER 0.305), so "E beats R" at full data may only show an unstable R recipe.
- **Done when:** the pre-registered run reports H1-H4 (E+ vs R+, E+ vs T, K vs R+, I vs R+) per seed with the repeated deranged controls, and the F3 row of the north star states the result.

#### P15-51 GPU rental kit
- **Status:** `done` (2026-11-23, commit `aa91210`). Tooling only: no rental, no spend. `tools/rental/`: README with a step-by-step machine choice, CUDA setup script, a one-hour speed test of the T15 recipe (it imports the trainer unchanged and projects the GPU hours of the P15-48 hold-out retrain and the P15-49 E2 replay), an upload list with licences, and a ROCm-to-CUDA change list; 8 CPU tests.
- **User step:** the one-hour speed test on a rented machine needs the user's approval of a rental (not started).
- **Serves:** the project (GPU capacity for P15-48, P15-49).
- **Open:** gap 213 = [P2-17](#p2-17-lf-line-endings-for-shell-scripts) (LF rule for `*.sh`).

#### P15-52 Run wrappers for E2 and F3
- **Gap:** 212 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the frontier plan). Follow-up of P15-49, P15-50.
- **Status:** `done` (2026-11-27). Gap 212 closed: both wrappers exist with CPU tests and a dry run before their GPU launch (F3 `88a3ab8`; E2 `83053f3`, amendment code `01a5bc9`), and P15-50 ran to the end with the F3 wrapper (every planned run finished, no cap cut; results `5069baf`). History: was `in_progress` (2026-11-24). F3 part: wrapper `88a3ab8` (code + CPU tests, no result); it runs as the P15-50 GPU job. **E2 part done:** wrapper `83053f3` (27 CPU tests, CPU dry run, no result files; about 45 h local estimate under a 90 h cap) and pre-run amendment 1 `44e64da` (6 plan points: nightly steps fixed at 150 by the tie rule; nightly LR = update-1 LR; one challenger per session; AdamW eps 1e-8, not the M4-13 eps 0.1; offer = top-1 + up to 4 n-best; output `derived/p15-49`). The gap stays `in_progress` until P15-50 finishes cleanly with the F3 wrapper. 2026-11-25: the E2 wrapper also implements amendment 2 (`01a5bc9`, gap 209). Follow-up: gap 218 = [P15-53](#p15-53-t12-stage-2-wrapper-for-e2) (T12 stage 2).
- **Serves:** research labs.
- **Depends on:** pre-registration `29c1dc9`; CPU (a short GPU smoke into a scratch folder only).
- **Source:** plan agent report (2026-11-23, commits `29c1dc9`, `aa91210`): the E2 and F3 plans are committed, but their run wrappers are not written yet.
- **Done when:** each wrapper exists, calls the frozen trainers unchanged, has CPU tests, and passes a dry run (no result files), before any GPU launch.

#### P15-53 T12 stage-2 wrapper for E2
- **Gap:** 218 of the [open-gap list](open-gaps.md) (added 2026-11-24 by the E2 wrapper agent, P15-52). Follow-up of P15-52, P15-49.
- **Status:** `todo`.
- **Serves:** research labs.
- **Depends on:** P15-52 E2 part (done, `83053f3` + `44e64da`); the T15 stage of P15-49; a T12 v2 wrapper; CPU (the run itself is GPU work under P15-49).
- **Source:** E2 wrapper agent report (2026-11-24): the wrapper covers the T15 stage only. The pre-registration `29c1dc9` names T12 as stage 2, but no T12 v2 wrapper exists.
- **Done when:** a T12 v2 wrapper exists, calls the frozen T12 v2 trainer unchanged, has CPU tests and passes a dry run (no result files), and a second pre-run amendment is committed before any T12 run.

#### P15-54 F3 at small data with per-session input layers
- **Gap:** 219 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the F3 small-data pre-registration). Follow-up of P15-50, P15-08.
- **Status:** `done` (2026-11-28, results `31b9911`, [results](../../experiments/2026-11-25-f3-small-data-falcon/results.md)). Gap 219 closed. Pre-registered outcome **"none (C2 partly invalid)"** (fallback label of amendment 1, 3.18). 138 runs, all trained (S2), 0 re-seeds; 14.052 GPU h main run + 0.724 GPU h pilot; no cap reached. Mean test CER at 24 sentences per session: R 0.325, E 0.338, E0 0.250, I 0.432, M 0.572, P 0.188. E beats R at 3 (and 6), but C2(E, 3) fails on all seeds, so the win is not valid. neg(M) passes (R beats M at 12 and 24) and C2(M, 24) fails on seed 2, so D does not apply. P (same user) beats R at every core budget. reads(R, 12) and reads(R, 24) pass. The label was verified independently. North-star F3 row: the F3 small-data claim is not supported on this data. Follow-ups: gaps 259-263 = [P15-66](#p15-66-f3-outcome-table-coverage-for-every-tested-arm) to [P15-70](#p15-70-more-seeds-for-e-vs-r-at-12-sentences-per-session); gap 256 = P15-65 (smoke2 rerun) stays open. Before: `in_progress`: **runs** (2026-11-28). The val-only pilot (0.724 GPU h) wrote "go" (S1 blank-bias start: 0 / 10 runs untrained; without it 3 / 10). Main run launched 2026-11-27 22:47. Gate 1 `ea1c834` (`results/selection.json`, val only: R, E, I all LR 1e-3; all cells trained on attempt 0). Stage 2: 65 runs, all trained, no re-seeds. Gate 2 `64be04c` (`results/selection-ext.json`, val only: M LR 1e-3). Extended-arm runs follow (GPU clock 10.14 h at 2026-11-28 08:59). No result yet. The CPU smoke2 rerun is still owed ([P15-65](#p15-65-rerun-the-full-p15-54-cpu-smoke2-test)). Before: **ready, not run** (2026-11-27). Wrapper: amendment 1 `4d31f8e` (fallback budgets {3, 12, 24}, top budget 24; test sessions 2022-06-03 / 06 / 13 / 15 / 22, val 05-23 / 25 / 06-01; output `derived\p15-54`), code `1dac5fc`, session roles `83da5d1`. Data: about 2.2 GB, CC BY 4.0, in `raw\falcon-h2`, `falcon-m1`, `nlb-mc-maze`, `nlb-mc-rtt`. Amendment 2 `cfbd128` + code `0f1562c` (new-head stability, before any GPU run): S1 blank-bias start ln((V-1)(F-1)) on every new CTC head; S2 "trained" = mean train loss over the last 100 steps ≤ the run's own label-prior loss + 1 nat; S3 up to 2 re-seeds (primary), with `secondary_as_is`; S4 a win counts only if all paired runs trained. Opt-in val-only pilot (`launch.py pilot`, about 0.8 GPU h; stop if ≥ 3 of 10 S1 runs do not train). New total about 16 GPU h (caps 9 h core, 20 h total). The full CPU smoke2 run was stopped by low system memory; rerun it before the GPU launch. GPU queue after A1: pilot -> main run (if "go") -> E2.
- **Serves:** research labs.
- **Depends on:** pre-registration `19ec6c5`; data DANDI 000950, 000941, 000128, 000129 (CC BY 4.0, about 2.2 GB, not downloaded yet); a run wrapper; the local GPU after A1 (P16-07) and E2 (P15-49): about 7 GPU h core, 16-17 GPU h total (caps 9 h core, 20 h total).
- **Source:** F3 small-data pre-registration (2026-11-24, commit `19ec6c5`, [plan](../../experiments/2026-11-25-f3-small-data-falcon/plan.md)), after the 2026-11-24 literature check. Levin et al. 2026: cross-brain transfer helps below 200 target sentences, but only with trainable input layers. Our `XBody` model has one shared stem and no per-session layer; this is the most likely design flaw behind the minutes-scale failures (P15-36, P15-41, P15-43). Third in the GPU queue (accepted by the user 2026-11-24).
- **Done when:** the pre-registered run reports H1-H5 and U at the core budgets (3, 12, 40 sentences per session) with the plan controls (C2 label-deranged runs), and the north-star F3 row states the result; or numbers say why not.

#### P15-55 Facial-EMG silent-speech baseline on the Gaddy and Klein data
- **Gap:** 231 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the 2026-11-24 literature check). Follow-up of P15-08.
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth. Earlier status: `todo`.
- **Serves:** research labs.
- **Depends on:** the Gaddy and Klein data (CC BY 4.0, about 20 h); a pre-registration; about 10-20 GPU h, later.
- **Source:** 2026-11-24 literature check and ingest (`7370a03`; [Gaddy digital voicing](../sources/gaddy-digital-voicing.md), [dataset](../entities/gaddy-silent-speech-dataset.md)): an open facial-EMG silent-speech set for the "any body signal" direction.
- **Done when:** a pre-registered baseline run reports WER / CER on the published split with the trust layer's null controls, or numbers say why not.

#### P15-56 New signal-check tracks: truncated signal, graded noise, near-miss sentence swap
- **Gap:** 232 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the 2026-11-24 literature check). Follow-up of P15-15, P15-07.
- **Status:** `done` (2026-11-27; plan `81af859`, code `01ff0ff`, results `ce15bfa`, [results](../../experiments/2026-11-25-p15-56-signal-check-tracks/results.md); docs/hallucination-benchmark.md section 1.2). Gap 232 closed. The 10 shipped baselines are scored on the three tracks in both fluency modes. Only T15 M4-13 `B1_rescore_G` (and `@single`) pass all three tracks; 3 systems fail (near miss separates grounded from ungrounded guards); 5 have insufficient evidence. Noise mix gives about 0 commits at λ ≥ 0.25. Follow-ups (post hoc): gaps 244 = [P15-63](#p15-63-weaker-noise-mix-levels-in-the-signal-check-tracks), 245 = [P15-64](#p15-64-t15-m4-12-guard-commits-more-on-degraded-inputs), 246 = [P14-66](#p14-66-show-prefix-commits-as-partial).
- **Serves:** research labs.
- **Depends on:** the hallucination benchmark (P15-15); CPU.
- **Source:** [E3 page](frontier-e3-hallucination.md) (missing tracks) and the 2026-11-24 ingest ([confidence-ordering reversal](../sources/confidence-ordering-reversal.md), Zhang & Liu 2026): after LM fusion the confidence order of repairs and errors can reverse. Near-miss swaps (1-2 word edits) and graded noise test the signal check more strictly than the current null / scrambled / swapped tracks.
- **Done when:** the three tracks exist with fixed seeds and docs, and the shipped guards are scored on them.

#### P15-57 Periodic literature check
- **Gap:** 233 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the user request of 2026-11-24). Follow-up of P15-10.
- **Status:** `in_progress` (2026-11-24; first cycle done, repeating item). Cycle 2026-11-28: check done (12 items, window about 2026-09 to 2026-11; the north star holds); the user approved the ingest of 3 sources (Brosler et al. 2026, Jayalath & Parker Jones 2026, Wang et al. EMNLP 2026 + a Typing Matters summary; done, 85af4ee, tracker R-46) and seven new items (gaps 264-270).
- **Serves:** research labs.
- **Depends on:** one research agent per cycle; the user discusses each ingest list first.
- **Source:** user request 2026-11-24: check recent papers regularly, verify the claims, and discuss before any ingest. First cycle done 2026-11-24: F1 / F2 and F3 checks, ingest of 18 sources (`7370a03`; the user said "ok" to the plan and the list). Rule: one cycle after every major result, or every 1-2 weeks.
- **Done when:** (per cycle) the check is filed: sources ingested after the user discussion, north-star and novelty pages updated, and a log entry. It is a repeating item: it stays `in_progress` while the project runs.

#### P15-58 FALCON EvalAI submission
- **Gap:** 234 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the 2026-11-24 literature check). Follow-up of P15-54.
- **Status:** `externally_blocked`; it never counts as late.
- **Serves:** research labs.
- **Depends on:** the P15-54 result; an EvalAI account and the user's approval of a public submission.
- **Source:** [FALCON](../sources/falcon-benchmark.md): the held-out test score needs the EvalAI server (challenge 2319, 6-hour limit per submission); local work uses only the held-in data and the released held-out calibration trials.
- **Done when:** a submission gets a public H2 score that is recorded, or the user decides not to submit. Optional; `externally_blocked` (account and user approval).

#### P15-59 Power of the E2 check block
- **Gap:** 236 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the E2 amendment 2 agent (P15-49)). Follow-up of P15-49.
- **Status:** `done`. `6fe8620`. The committed design compared 48 generated power conditions. The smallest tested eligible block contained 720 check items and needed at least 745 eligible items in total. Availability of that many items in a real session is unverified.
- **Serves:** research labs.
- **Depends on:** P15-49 amendment 2 (`3979330`); its own plan; CPU simulation first.
- **Source:** E2 amendment 2 (`3979330`, arm FBX): the randomised-exposure gate uses inverse-propensity weighting with the G3 audit bound. With 45 check items per session it has almost no power.
- **Done when:** a plan for a larger check block or a sequential test states its power (simulated) and is committed before any run, or a note says why it is not needed.

#### P15-60 Sentence-repeat correlation in the T15 LTT part
- **Gap:** 237 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the T15 hold-out amendment agent (P15-48)). Follow-up of P15-48.
- **Status:** `done` (2026-12-16, [25c197dc](../../experiments/2026-11-23-t15-calibration-holdout/results/prompt-repeat-bound.md)). The repeat bound assumes independent groups and common marginal risk. Generated arm A at 5.01% risk passed with probability 11.02% versus 9.40% under independence. This is sensitivity evidence only.
- **Serves:** research labs.
- **Depends on:** P15-48 code (`d0a6a29`); CPU.
- **Source:** P15-48 amendment 1 (`98db2e2`) and code (`d0a6a29`): the group-aware split keeps sentence groups inside one calibration part, but the LTT part still has about 932 distinct sentences per 1,008 items. So its items are not fully independent.
- **Done when:** the effect of the repeats on the LTT bound is measured or bounded (for example a group-level LTT or a simulation) and reported next to the P15-48 result, or a note says why it is negligible.

#### P15-61 Real-system estimate of the noticing-rate lower bound
- **Gap:** 238 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the E2 amendment 2 agent (P15-49)). Follow-up of P15-49, P15-04.
- **Status:** `done` 2026-12-16 ([ffb36e7f](f1-guarantee-scope.md#how-to-bound-spontaneous-noticing-p15-61)). Method and simulation branch. Random audits bound verified spontaneous notice under the stated sampling and verification assumptions. At simulated p_notice = 0.5, 125 verified notices among 249 errors gave a 95% lower bound of 0.4480 rounded down. No live estimate or guarantee change.
- **Serves:** research labs.
- **Depends on:** the P15-49 result; real or realistic feedback data (random confirmation prompts, or per-sentence ratings as in Card et al. 2026); CPU.
- **Source:** E2 amendment 2 (`3979330`, section 1c, limit 2): the secondary controller uses `q_lower`, which the simulator knows. A real system does not know `p_notice`. It must estimate a lower bound from random confirmation prompts (Wang et al. 2026) or from per-sentence ratings (Card et al. 2026).
- **Done when:** a method that estimates a lower bound on the noticing rate is written, tested on simulated data with a known `p_notice`, and stated on the [guarantee scope](f1-guarantee-scope.md) page; or numbers say why not.

#### P15-62 Stable new-head training, then E+ vs a random init that trains
- **Gap:** 239 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P15-50, P15-54.
- **Status:** `in_progress`. 3961e68d registered the stable-head comparison. 75a00f57 adds the reviewed real-data runner, state and tests, plus a disabled queue entry. Generated checks cover the runner and queue guard. The private source still needs admission and D-30 decided 2026-12-11 (D-35): the 45 GPU-hour window is deferred; the queue entry stays disabled. Real training, H1 and H4 remain open.
- **Serves:** research labs.
- **Depends on:** P15-50 results (`5069baf`); the P15-54 amendment-2 rules (`cfbd128`, `0f1562c`) as a start; a new pre-registration first; more seeds; the local GPU after the current queue.
- **Source:** P15-50 results (`5069baf`, [results](../../experiments/2026-11-23-f3-full-data-controls/results.md)): 3 of 5 R+ seeds and 4 of 5 I seeds did not train (loss plateau from about step 200 to 6,000; no non-finite loss). This is the main reason why H1 fails (post hoc). Where R+ trained (seeds 0 and 3), d = -0.004 and +0.044.
- **Done when:** a pre-registered run with more than 5 seeds uses a fixed new-head start and a pre-stated "trained" rule; all R+ and I runs train (or are re-seeded under the stated rule); and H1 (E+ vs R+) and H4 (I vs R+) are reported with the plan controls; or numbers say why not.

#### P15-63 Weaker noise-mix levels in the signal-check tracks
- **Gap:** 244 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P15-56.
- **Status:** `in_progress`. The scorer in f5cb34a computes paired counts, bounds and commit transitions at noise levels 0.05 and 0.10 for already aligned flags from one system. Generated fixtures passed. Verify split order, historical signal digests and real-track flags before scoring eligible systems and issuing the cards registered in 1bd42fa.
- **Draft CLI review (Dec 12).** The draft CLI passed seven generated CPU cases through the real pipeline and draft writer with a stand-in word decoder. When guard and historical evidence both failed, the manifest kept the historical evidence failure and the admitted sibling retained its expected artifacts. Measured replay, scoring and card issuance remain pending. [CLI recheck](../../experiments/weaker-noise-controls/notes-2026-12-12-cli-review.md).
- **Additional reviews (Dec 12).** The word decoder passed four generated CPU tests and matched 18 historical-method scores and nine ordered lists using generated assets. The draft output writer passed 18 generated tests and four independent probes. Measured replay and card issuance remain pending. [Word decoder](../../experiments/weaker-noise-controls/notes-2026-12-12-word-decoder-review.md) [Output writer](../../experiments/weaker-noise-controls/notes-2026-12-12-output-review.md).
- **Update (2026-12-12).** The prospective protocol at 1bd42fa passed independent scientific review. Generated CPU reviews passed for input preflight (17 tests), n-best preparation (37), decoder replay (9) and the study driver (7). Private inputs were not used. Measured scoring and card issuance remain pending. [protocol review](../../experiments/weaker-noise-controls/notes-2026-12-12-protocol-review.md) [inputs review](../../experiments/weaker-noise-controls/notes-2026-12-12-inputs-review.md) [nbest review](../../experiments/weaker-noise-controls/notes-2026-12-12-nbest-review.md) [decoder review](../../experiments/weaker-noise-controls/notes-2026-12-12-decoder-review.md) [study review](../../experiments/weaker-noise-controls/notes-2026-12-12-study-review.md).
- **Review (2026-12-12).** Independent generated CPU rechecks passed for replay isolation (18 tests), admission and snapshot handoff (42 tests), and card assembly and scoring (25 tests). The draft pipeline passed 14 generated CPU tests and six independent cases. The frozen fluency adapter passed its hard-link recheck with generated databases. The guard factory passed its input-contract recheck on 19 generated CPU cases and ten independent substitutions. For each roster entry, a probability input substituted for log probabilities caused only that guard to be omitted before decoding. Real replay, measured scoring and card issuance remain pending. [Guard review](../../experiments/weaker-noise-controls/notes-2026-12-12-guards-review.md). [Pipeline review](../../experiments/weaker-noise-controls/notes-2026-12-12-pipeline-review.md) [Fluency review](../../experiments/weaker-noise-controls/notes-2026-12-12-fluency-review.md). [Replay review](../../experiments/weaker-noise-controls/notes-2026-12-12-replay-review.md) [Admission review](../../experiments/weaker-noise-controls/notes-2026-12-12-admission-review.md) [Cards review](../../experiments/weaker-noise-controls/notes-2026-12-12-cards-review.md).
- **Serves:** research labs.
- **Depends on:** P15-56 (done, `ce15bfa`); a new pre-registration and a protocol version bump; CPU.
- **Source:** P15-56 results (`ce15bfa`, [results](../../experiments/2026-11-25-p15-56-signal-check-tracks/results.md)), post hoc: at λ ≥ 0.25 the guards abstain on nearly every item, so the noise-mix levels separate no system.
- **Done when:** a new pre-registration adds λ 0.05 and 0.10 under a new protocol version; the shipped guards are scored in new cards; the existing cards do not change.

#### P15-64 T15 M4-12 guard commits more on degraded inputs
- **Gap:** 245 of the [open-gap list](open-gaps.md) (added 2026-11-27 by records R-39). Follow-up of P15-56.
- **Status:** `done` (2026-12-16, [726f5419](../../docs/t15-signal-check-card.md)). Numerical limitation and public card. Of 701 trials, the guard committed on 2 original, 17 truncated and 6 noise-mixed inputs. The set-size check and both policy risk cutoffs blocked zero. The flags allow 0 to 17 and 0 to 6 prior rejections per active check. No causal attribution or fix. Both verdicts remain insufficient evidence.
- **Serves:** research labs.
- **Depends on:** P15-56 (done, `ce15bfa`); the local P15-56 caches; CPU.
- **Source:** P15-56 results (`ce15bfa`), post hoc: T15 M4-12 `p14-03-guard` has 2 real commits, but 17 on `truncated_25` and 6 on `noise_mix_25` (3 wrong). The numbers are small (insufficient evidence), but the direction is wrong for a guard.
- **Done when:** a diagnostic names the cause with counts (which gate lets degraded inputs pass), and either a fix keeps the degraded-input commit count at or below the real-track count in a re-score, or the card and the docs state the finding; or numbers say why not.

#### P15-65 Rerun the full P15-54 CPU smoke2 test
- **Gap:** 256 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P15-54.
- **Status:** `todo`.
- **Serves:** research labs.
- **Depends on:** P15-54 code (`0f1562c`); CPU, after the P15-54 GPU job ends (do not touch the experiment folder while the job runs).
- **Source:** P15-54 amendment 2 (`cfbd128`, code `0f1562c`, 2026-11-27): the full CPU smoke2 run was stopped by low system memory, and the plan says to rerun it before the GPU launch. The pilot and the main run started on 2026-11-27 without this rerun. The rerun is still owed.
- **Done when:** the full CPU smoke2 runs to the end on the run code of the main run (`0f1562c`) and its pass or its failing step is recorded in the P15-54 results; if it fails, the results say what this means for the main run.

#### P15-66 F3 outcome-table coverage for every tested arm
- **Gap:** 259 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-54.
- **Status:** `done` (2026-12-16, [cb42c959](../../experiments/README.md#outcome-tables-for-future-f3-transfer-studies)). Future F3 plans must name every negative arm, report D-core and D-all and enumerate every H, neg and C2 combination. The checker rejects malformed scopes and integer flags. All 26 CPU tests passed after review fixes. **Update 2026-11-28:** addressed for Plans A and B (`d7b699b`) by enumeration tests (every input maps to exactly one named label). At that date the gap remained open pending a standard for future pre-registrations.
- **Serves:** research labs.
- **Depends on:** P15-54 (done, `31b9911`); CPU. Applies to the next F3 pre-registration.
- **Source:** P15-54 results (`31b9911`, [results](../../experiments/2026-11-25-f3-small-data-falcon/results.md)): the label is the fallback "none (C2 partly invalid)". The pre-registered table has no label for neg(M) (label C covers only E and I) and none for "the core arms meet D, an extended arm blocks it". The fallback text names only one of the two causes. This is a coverage gap of the table, not a runner error.
- **Done when:** every tested arm's negative transfer has a label; D is reported for the core arms and for all arms; a CPU test maps every H / neg / C2 combination to a named label.

#### P15-67 EMG trunk with per-session input layers for the F3 small-data test
- **Gap:** 260 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-54.
- **Status:** `todo`. **Update 2026-11-28:** stays open; kept out of Plan B (`d7b699b`).
- **Serves:** research labs.
- **Depends on:** P15-54 (done, `31b9911`); a new pre-registration; emg2qwerty data (CC BY-NC-SA 4.0: research track, local weights only); the local GPU.
- **Source:** P15-54 results (`31b9911`), plan section 13 asymmetry: E and T come from checkpoints pretrained with one shared stem, while I, M and P use per-session input layers. In P15-54 the shared-stem arms (X-R, X-E) were worse than R on every seed. So the E arm may be handicapped by its pretraining design.
- **Done when:** pre-registered E and E0 vs R at {3, 12, 24} sentences per session with C2 and 3+ seeds, with an EMG trunk pretrained with per-session input layers.

#### P15-68 Same-user pretraining with controls
- **Gap:** 261 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-54.
- **Status:** `done` (R-73). `3ec9f21` records the [results](../../experiments/2026-11-28-f3-same-user-pretraining/results.md) and passing [independent review](../../experiments/2026-11-28-f3-same-user-pretraining/results/notes-2026-12-03-review.md). F/12 reached `P-own-labels`, with mean CER 0.6227 to 0.2318. Both 3-sentence cells failed the pipeline control. Reused track O reached `O-win`. **Update 2026-12-03 (R-69): Plan A (`f3-same-user`) started on the GPU 2026-12-03 01:38:14.** **Update 2026-12-02 (R-65):** queue entry `f3-same-user` set `approved` true (`20a0e6c`; user approval 2026-11-28). It starts after Plan B (P15-70) ends. No GPU run yet. **Update 2026-11-29 (R-50):** runner committed in `77a2078` (tracks F and O, P / PD pretraining, 6 run types; CPU-tested, no GPU run). The queue entry `f3-same-user` stays `approved` false until E2 ends; it runs after Plan B. **Update 2026-11-29 (R-49):** the user approved the GPU run on 2026-11-28. Runner in progress by another agent (not committed yet). GPU queue entry `f3-same-user` being added, `approved` false; it runs after Plan B and only after E2 ends. Started 2026-11-28: another agent writes the pre-registration. **Update 2026-11-28: plan written** ([Plan A](../../experiments/2026-11-28-f3-same-user-pretraining/plan.md), commit `d7b699b`: plan, outcome-rule functions and CPU tests; 15 CPU tests across Plans A and B). No runner code yet, no GPU run, not queued. Next: the runner, then the user's run approval. No fresh FALCON-H2 session supports budget 24: only 8 sessions have 34 or more trials, and P15-54 used all 8.
- **Serves:** research labs, BCI companies.
- **Depends on:** P15-54 (done, `31b9911`); a new pre-registration (being written by another agent, 2026-11-28); the local GPU.
- **Source:** P15-54 results (`31b9911`): P (same user, permuted electrodes, earlier sessions) is the only large gain: mean test CER 0.295 vs 0.704 for R at 12 sentences per session, 0.188 vs 0.325 at 24. P had no C2 runs (not planned), so its gains are descriptive. Started 2026-11-28: another agent writes the plan.
- **Done when:** pre-registered P runs with C2 at {3, 12, 24}, 3+ seeds, and a time-ordered source / target split.

#### P15-69 S1 blank-bias ablation at full schedules
- **Gap:** 262 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-54.
- **Status:** `todo`.
- **Serves:** research labs.
- **Depends on:** P15-54 code (`0f1562c`); val sessions only; the local GPU.
- **Source:** P15-54 results (`31b9911`), pilot and limits: with S1 on, 0 of 10 runs did not train (off: 3 of 10), but S1 runs learned more slowly early (val CER at step 400: 0.906-1.000 vs 0.817-0.895 for the bias-off runs that trained). Whether S1 costs final accuracy on the short schedules is not tested.
- **Done when:** S1 on / off at 3, 12 and 24 sentences per session with full schedules and 5 seeds, val only, reports the trained rate and the val CER.

#### P15-70 More seeds for E vs R at 12 sentences per session
- **Gap:** 263 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-54.
- **Status:** `done`. **Done 2026-12-03 (R-69): results `c724b8c`, wording fixes `b4f5831`. E vs R INC in both groups (d about 0); C2(E) fails on most seeds: E-inconclusive-noread; R-reads. Follow-ups P15-90, P2-67.** **Update 2026-12-02 (R-65):** the orchestrator set `approved` true after E2 ended (`20a0e6c`; user approval 2026-11-28). The GPU queue started Plan B 2026-12-02 14:55:54 (pid 41412; log `C:\Users\<user>\bci-data\derived\f3-emg-seeds\run.log`). First run F/R-b12-s40 done (test CER 0.6196); about 0.34 s/step. Expected about 7.6 GPU h (caps 6 h group F, 11 h total). **Update 2026-11-29 (R-49):** runner `2e723bc` (12 CPU tests, incl. an end-to-end tiny run with pause / resume; no GPU run). GPU queue entry `p15-70-emg-seeds` (`8d867eb`), `approved` false. The user approved the GPU run on 2026-11-28; the orchestrator sets `approved` true only after E2 ends. About 7.6 GPU h expected. Started 2026-11-28: another agent writes the pre-registration. **Update 2026-11-28: plan written** ([Plan B](../../experiments/2026-11-28-f3-emg-vs-scratch-seeds/plan.md), commit `d7b699b`: plan, outcome-rule functions and CPU tests; 15 CPU tests across Plans A and B). No runner code yet, no GPU run, not queued. Next: the runner, then the user's run approval. The per-session-input-layer EMG trunk (P15-67) is kept out of Plan B. No fresh FALCON-H2 session supports budget 24: only 8 sessions have 34 or more trials, and P15-54 used all 8.
- **Serves:** research labs.
- **Depends on:** P15-54 (done, `31b9911`); a new pre-registration (being written by another agent, 2026-11-28); the local GPU.
- **Source:** P15-54 results (`31b9911`): at 12 sentences per session E beats R on seeds 0 and 1 by +0.088 and loses on seed 2 (-0.027); C2(E, 12) fails on seed 2 only (2 of 3). With 3 seeds there is no verdict. Started 2026-11-28: another agent writes the plan.
- **Done when:** a pre-registered rerun with 5+ seeds at 12 sentences per session, with C2, gives a win / no-win verdict.

#### P15-71 Backspaces and corrections as free F1 feedback
- **Gap:** 267 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-49, P11-13.
- **Status:** `done` 2026-12-16 ([14d7b320](../../experiments/2026-12-05-p15-71-backspace-feedback/notes-2026-12-16-feedback-identification.md)). Effective deletions identified errors with precision 204/313 and recall 204/1,697. The offline predictions were never displayed. The archive cannot identify live rejections or learning benefit. The prospective proxy replay remains unrun. Earlier record. `5943beb`. The forward replay locks predictions before scoring and compares paired correction-marker feedback with seed-matched sham controls. Generated tests passed. The prospective data comparison remains open.
- **Priority:** medium (user approved 2026-11-28).
- **Serves:** research labs.
- **Depends on:** emg2qwerty keylogs (CC BY-NC-SA 4.0, research only); the P11 EMG decoder outputs; CPU.
- **Source:** Literature check 2026-11-28: Durgam et al. 2026, "Typing Matters" (arXiv 2611.18464, CC BY-NC-ND 4.0: summary only, no code reuse). Typing behaviour (typos, backspaces, corrections) is a signal for the decoder. For F1, a backspace is an implicit reject. User approved 2026-11-28 (priority medium).
- **Done when:** a CPU study extracts the backspace and correction events from the emg2qwerty keylogs, maps them to the decoded spans and reports how often they mark a real decoder error (precision and recall against the intended text); then a pre-registered E2-style replay uses them as feedback labels; or numbers say why not.

#### P15-72 Corruption rate of LLM correctors on already-correct text
- **Gap:** 270 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-05, P15-15.
- **Status:** `done` (2026-12-06). `061279a` publishes the reviewed scorer and [rates for the corrected benchmark entries](../../docs/hallucination-benchmark.md#recorded-benchmark-entries). All 35 focused tests passed. The historical counts (7/59, 1/31 and 12/257) are author-reported. Independent reproduction is unconfirmed.
- **Priority:** medium (user approved 2026-11-28).
- **Serves:** research labs, BCI companies.
- **Depends on:** the hallucination benchmark; CPU.
- **Source:** Ingest of Wang, Shu & Koike, EMNLP 2026 (85af4ee, [source](../sources/wang-semg-beam-llm.md)): the LLM corrector over the top-10 beams lowers the generic CER 22.56 -> 19.65 %, but it worsened 24.2 % of the generic chunks and over-corrected real typos. A mean CER gain hides this harm. User approved 2026-11-28 (priority medium).
- **Done when:** the corruption-rate metric is defined and reported for every LLM-corrected entry.

#### P15-73 Text-only head prior on R if Plan B says E-head
- **Gap:** 271 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-70.
- **Status:** `done` 2026-12-03 (records R-70), closed by the note branch: Plan B (`c724b8c`) gives no E-head reading (no valid E win; HB2 not tested), so the text-only head prior is not needed. A later E-head reading opens a new item. **Update 2026-12-03 (R-69): Plan B gives no E-head reading (no valid E win; HB2 not tested). Trigger not met.**
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** the Plan B result (P15-70); a new pre-registration; the local GPU. Candidate; priority low.
- **Source:** Plan B ([Plan B](../../experiments/2026-11-28-f3-emg-vs-scratch-seeds/plan.md), `d7b699b`): if E's gain comes from its copied character head (the "E-head" reading), a text-only head prior on R is the fair control. Candidate gap from the plan agent (orchestrator, 2026-11-28).
- **Done when:** if Plan B gives the E-head reading, a pre-registered run gives R a text-only head prior and compares it with E at the same budget, with C2; or a note says why it is not needed (Plan B gives another reading).

#### P15-74 Drift study of the same-user gain vs days since the source sessions
- **Gap:** 272 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-68.
- **Status:** `done` 2026-12-16 ([dc8364a3](../../experiments/2026-11-28-f3-same-user-pretraining/results/notes-2026-12-16-drift-and-seed.md)). Decision note. Zero of five Plan A cells met the P-neg trigger. All five were wins, so no drift study was needed to explain harm. This does not estimate a time trend.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** the Plan A result (P15-68); a new pre-registration; the local GPU. Candidate; priority low.
- **Source:** Plan A ([Plan A](../../experiments/2026-11-28-f3-same-user-pretraining/plan.md), `d7b699b`): if same-user pretraining gives no valid gain (the "P-neg" reading), drift between the source and target days is one possible cause. Candidate gap from the plan agent (orchestrator, 2026-11-28).
- **Done when:** if Plan A gives the P-neg reading, a pre-registered study reports P's gain over R as a function of the days since the source sessions; or a note says why it is not needed.

#### P15-75 Vary the pretraining seed in Plan A
- **Gap:** 273 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-45). Follow-up of P15-68.
- **Status:** `done` 2026-12-16 ([dc8364a3](../../experiments/2026-11-28-f3-same-user-pretraining/results/notes-2026-12-16-drift-and-seed.md)). Decision note. One source seed suffices for the fixed-checkpoint comparison. Five target seeds share that checkpoint, leaving zero degrees of freedom for between-source variance. Repeatability across pretraining seeds remains unknown.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** Plan A (P15-68); the local GPU. Candidate; priority low.
- **Source:** Plan A ([Plan A](../../experiments/2026-11-28-f3-same-user-pretraining/plan.md), `d7b699b`): the seeds vary the fine-tuning only; the P pretraining runs once. So the spread of P over pretraining seeds is not measured. Candidate gap from the plan agent (orchestrator, 2026-11-28).
- **Done when:** P is pretrained with 3+ pretraining seeds and the P vs R result is reported over them, with C2; or a note says why one pretraining seed is enough.

#### P15-76 Step-budget study for long T15 trainings
- **Gap:** 278 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of M4-13, R-48.
- **Status:** `todo`.
- **Priority:** medium.
- **Serves:** research labs; every long T15 training.
- **Depends on:** a new pre-registration; the local GPU. New runs only: no running job or pre-registered plan changes without an amendment before its start.
- **Source:** Speed audit `52bbc58`, section 1.5 and item 5: in the M4-13 long run (115,000 steps), val_select PER was 0.1252 at 50 % and 0.1204 at 100 %. So the second half (57,500 steps, about 20 h) gained 0.0048 PER. A full cosine anneal in about 57,500 steps could give about 0.121-0.125 (estimate).
- **Done when:** a pre-registered validation run with a shorter cosine budget (for example 57,500 steps with a full anneal) reports val PER and wall time against the 115,000-step M4-13 run, and a rule for the step budget of new runs is written.

#### P15-77 Speed recipe for new GRU trainings
- **Gap:** 279 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done` 2026-12-16 ([048a2473](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-combined-recipe.md)). Numerical alternative. Decline the combined comparison for now. The optimistic two-fit estimate is 50.63 training hours with four later full hybrid fits to recover the cost and 25% fewer nominal examples in the candidate. Batch 96 and bf16 lack usable checks. No combined validation, PER match or adoption.
- **Priority:** medium.
- **Serves:** research labs; new GPU training runs.
- **Depends on:** P2-22 (bf16), P15-76 (step budget), P2-19 (no-sync feed, optional); a new pre-registration; the local GPU. New runs only.
- **Source:** Speed work 2026-11-28 / 29. Bench run 3 (0.256 GPU h): the fused GRU (custom backward with `_thnn_fused_gru_cell`) runs 0.674 s/step, 1.85x vs native and 1.09x vs hybrid, with about 30 % less GPU memory (`e3bb660`; available, not in use). Bench run 1: batch 96 gave about 1.29x throughput (orchestrator figure; that variant had non-finite losses from the no-sync race). GRU research (2026-11-29): the reference nejm-brain-to-text trainer uses bf16 at about 0.1 s/step on an RTX 4090; Brain-to-Text '24 entries mostly kept the GRU (Mamba was worse; layer norm, the LR schedule and ensembles helped). Each part changes the optimisation, so the combined recipe needs its own validation.
- **Done when:** a pre-registered validation run of the combined recipe reports val PER and wall time against the M4-13 recipe, names the effect of each part (or of the parts that were tested), and the recipe is written down for new runs; or numbers say why not.

#### P15-78 Optional grouped day layer
- **Gap:** 285 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48.
- **Status:** `done` 2026-12-16 ([127d6160](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-grouped-day-layer.md)). Decision note. Keep the indexed day layer. At the illustrative 7.02% CPU workload share, saving 9-12% of layer time saves only 0.63-0.84% overall before overhead. No grouped implementation or GPU gain was measured.
- **Priority:** low.
- **Serves:** new GPU training runs.
- **Depends on:** the speed bench; CPU equivalence test; the local GPU (short run). New runs only.
- **Source:** Speed work 2026-11-28 / 29 (orchestrator summary): a grouped day layer would save only 9-12 % of the day-layer cost, so the gain is small.
- **Done when:** a bench reports the speed of a grouped day layer with a CPU equivalence test and the loss-curve check; or a note says it is not worth it.

#### P15-79 Causal-conv model vs GRU for speech-implant decoding
- **Gap:** 286 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of R-48, P15-54.
- **Status:** `done` 2026-12-16 ([ee042adb](../../experiments/2026-11-28-training-speed-bench/results/notes-2026-12-16-t15-conv-replacement.md)). Numerical alternative. Retain the GRU. The 10,000 T15 arm I updates cover at most 1.97% of estimated M4-13 input exposure. Even perfect packing needs 508,567 updates to match that budget, with native break-even near 0.287 seconds per update. No T15 source PER or head-to-head speed result supports replacement.
- **Priority:** low.
- **Serves:** research labs.
- **Depends on:** a new pre-registration; T15 data (local); the local GPU. New experiment only.
- **Source:** Speed audit `52bbc58`: the F3 causal-conv model runs about 0.31-0.33 s/step; the M4-13 GRU trainer runs 1.27 s/step (native) and 0.67-0.73 s/step (fused / hybrid). GRU research (2026-11-29): Brain-to-Text '24 entries mostly kept the GRU; Mamba was worse. So a faster model may cost accuracy; only a test can say.
- **Done when:** a pre-registered experiment compares a causal-conv decoder with the M4-13 GRU on T15 (val PER, test PER after the selection, wall time) and states whether the conv model can replace the GRU; or numbers say why not.

#### P15-80 T15 calibration hold-out retrain: GRU backend amendment
- **Gap:** 287 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-49). Follow-up of P15-48, R-48.
- **Status:** `done` 2026-12-16 ([127d6160](../../experiments/2026-11-23-t15-calibration-holdout/results/notes-2026-12-16-backend-registration.md)). Registration branch. Amendment 2 (a7cc7da7) chose synchronous hybrid before wrapper a5786073 and training. Run 3 measured 1.70x native speed. The 300-step check had finite losses and the gradient check passed. P15-48 training and hold-out results remain open.
- **Priority:** medium.
- **Serves:** research labs.
- **Depends on:** P15-48 (pre-registration `29c1dc9`, not started); the bench results (`1428701`, `e3bb660`); text + CPU equivalence test.
- **Source:** Speed audit `52bbc58`, "What applies to which job": a faster GRU backend plus the feed fix could cut the one 115,000-step retrain of P15-48 from about 40 h to about 15-20 h (estimate). This needs an amendment before the run starts (backend change, same recipe). Bench run 3: hybrid 1.70x and fused 1.85x vs native in a quiet run, grad and curve checks ok.
- **Done when:** before the P15-48 run starts, an amendment sets the GRU backend (hybrid or fused) with the bench checks as evidence, or records why the run stays native.

#### P15-81 E2 safety bound vacuous: follow-up with a guard that commits
- **Gap:** 290 of the [open-gap list](open-gaps.md) (added 2026-11-29 by records R-50). Follow-up of P15-49.
- **Status:** `done` (R-76). **Done 2026-12-04:** GPU job `p15-cg-commit-guard` exit 0 at 13:15:41 (19.11 GPU wall h). Results `b1e0f58`, fixes `a8853c9`, independent review `e953eb1` (PASS with fixes, all applied). Outcome A: H-nv pass (FB-U1 1,157 / 1,240 commits), H-bound pass (CP95 upper 0.010-0.018) but non-vacuous only for FB-U1 (F and SH 161-185 commits, below the 300 of this item; the pre-registration set the commit target on FB-U1), H-id pass 10 / 10. H-prec (secondary) fails: FB-U1 wrong / commits 0.049 / 0.053, CP95 0.061 / 0.065. H-value holds. Limits: SH made 0 commits after the first accepted harmful decoder (C3); ACI almost never bound (C4). Follow-ups: P15-91 to P15-94. **Update 2026-12-03 (R-73):** the queue started the approved run at 18:09:02 after Plan A ended. **Update 2026-12-03 (R-69): D-04 decided; `p15-cg-commit-guard` approved (`165e1c2`); runs after Plan A.** **Update 2026-12-02 (R-65):** E2 ended (P15-49 done; 0 commits confirmed; cause: start guard `commit_max_risk` 0.1 vs median risk 0.816). The queue entry `p15-cg-commit-guard` stays `approved` false (`20a0e6c`; decision D-04, the user decides on 2026-12-04). New E2 findings that the design must address before the GPU run: the update gate is blind to a WER rise when the champion is mostly wrong, and accepted harmful SH decoders (gap 441 = P15-84; SH is a safety arm of this experiment); a pre-replay check that the start guard commits (gap 442 = P15-85). **Update 2026-11-30 (R-52):** pre-registered and approved by the user 2026-11-29 (`0263e2f`, `304debf`: prefix commits, 450 commits per FB-U1 run, keep U2, alpha 0.05 per item, reuse the E2 base, futility stop below 225); runner `524244b`; amendment 1 `395c450` before any GPU run (prompted check block, so its truth is known; the pessimistic rule unknown = wrong is a secondary shadow), implemented in `93e986f` (31 CPU tests); GPU queue job `p15-cg-commit-guard` after `f3-same-user`, approved false (`9220c41`). Open item: the training labels of the prompted block.
- **Priority:** high (without commits, E2 cannot test the safety bound).
- **Serves:** research labs, BCI companies.
- **Depends on:** E2 ([P15-49](#p15-49-gpu-part-of-e2-self-teaching-on-t15)) ends; a new pre-registration; the local GPU.
- **Source:** E2 `run.log` (2026-11-29) and a diagnosis agent. In every E2 replay run so far, 0 of all items were committed (all items were offered), so 0 wrong commits. Causes: (1) the start guard `TrustGuard` (`commit_p` 0.3; `policy.py` about line 210) almost never commits; (2) `e2.py` about line 654 sets score = -inf unless the action is commit; (3) `lambda_session` = 0.0 is degenerate (0.95^45 = 0.099 <= 0.1); (4) `lambda_aci` decays to 0 after about 120 items. So the H-bound and the outcomes P2a, P2b, P2b_q and P3 are vacuous, and the shadow controller cannot commit either. Still valid: the learning outcomes P1 / P4, the gate, P5 and OR minus F. The E2 plan foresaw this risk ([plan](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md), "Where it may honestly fail": few commits, so the bound is close to vacuous). Earlier, P14-03 got 2 / 701 commits.
- **Decision (user did not object, 2026-11-29):** E2 runs unchanged. A separate follow-up experiment uses a guard that does commit. Options: prefix commits, a learned commit score, a stronger decoder.
- **Done when:** a pre-registered follow-up run has at least 300 commits per arm (so the safety bound is non-vacuous), and its result is recorded.

#### P15-82 E2 analysis command verified before E2 ends
- **Gap:** 371 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-61). Follow-up of P15-49.
- **Status:** `done`. **Done 2026-12-01 (`221aa75`; recorded R-65):** `experiments/2026-12-02-e2-analysis/analyze.py` is a read-only analysis over the frozen `e2.verdict`. It recomputes P1-P5 and both outcome readings, writes nothing into the run folder, cross-checks `summary.json`, and adds the reports that the runner leaves to the analysis step (commits per session, silent errors, eWPM, safe WPM v0.2, amendment-2 predictions, speed report, vacuity note). The synthetic dry run (trees from the `e2.py` writer schema, 0 commits) passes `test_analysis.py`. On 2026-12-02 it ran on the real E2 output (`fb9a549`): the recomputed verdict equals the runner's verdict.
- **Priority:** high (first step after E2).
- **Serves:** the E2 result.
- **Depends on:** P15-49 (runs); CPU, read-only on the E2 output.
- **Source:** `0294071` report: the post-E2 RUNBOOK (`C:\Users\<user>\fidetype-post-e2\RUNBOOK.md`, 18 steps) names an E2 analysis command that nobody has run yet.
- **Done when:** the analysis command runs on a copy of the partial E2 output (or a fixture) without error, and the RUNBOOK names the verified command.

#### P15-83 Feed the typing-page labels into a learner (F1)
- **Gap:** 399 of the [open-gap list](open-gaps.md) (added 2026-12-01 by records R-62). Follow-up of P14-71, P15-02.
- **Status:** `done`. Published e9215d9 feeds the exported labels into the guarded update check in local replay. Six independent CLI probes and 12 focused tests passed. The review covered local replay only.
- **Priority:** high.
- **Serves:** the F1 self-learning loop (north star).
- **Depends on:** P14-71 (done); P14-109; the F1 update loop (P15-02); E2 ends if trust modules change.
- **Source:** `fd43ab8` (P14-71): the feedback file and the exporter exist, but nothing feeds the labels into a learner or the guarded update loop.
- **Done when:** a replay test shows that the personal trust / update loop takes the exported labels and that the update gate decides on them; the docs say so.

#### P15-84 Update gate: blind to a WER rise when the champion is mostly wrong
- **Gap:** 441 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P15-49.
- **Status:** `done`. The first commit-guard replay flagged all 72 shuffled-label proposals under the registered phoneme-error check. SH used report mode. In enforce mode FB retained 32/36 proposals on each U1 seed. These results concern this experiment and its registered margin. [Evidence](../../experiments/2026-11-29-commit-guard-safety/results.md#update-gate-under-harmful-updates-amendment-2-gaps-441-and-442).
- **Priority:** high (safety; before the commit-guard GPU run).
- **Serves:** the F1 self-learning loop; safety of every guarded update.
- **Depends on:** P15-49 (done); CPU replay on the E2 logs or a synthetic test; must feed the commit-guard follow-up design (P15-81, decision D-04) before its GPU run.
- **Source:** E2 results (`5514397`, "Gate findings"): the update gate accepted shuffled-label (SH) decoder challengers: SH-U1-s0 at S36 and S44, SH-U1-s1 at S39 and S41. After that, the live WER per session rose to about 1.26-1.83 (SH-U1-s0) and 0.99-1.79 (SH-U1-s1), against F 0.99-1.05. Cause: the gate scores each check item on sentence right / wrong (`_pair_outcome` in `src/fidetype/trust/adaptive.py`). A pair with a wrong champion and an unknown challenger result is a tie; a pair where both are wrong and the truth is unknown is also a tie. With a champion that is mostly wrong, most pairs are ties, so the gate cannot see a WER change (FB-U1-s0: 1,050 of 1,620 check items have unknown truth; the champion is wrong on all 1,050). Safety-relevant: the commit-guard follow-up uses SH as a safety arm.
- **Done when:** the gate (or an added check) refuses a challenger that raises the WER, for example with a word-level or edit-distance pair outcome on items with known truth; a replay of the E2 SH runs (or a synthetic test of the same case) shows that the SH challengers are refused and the FB gains stay; the commit-guard design (P15-81) takes the fix through a written amendment before its GPU run, or the amendment explains why its SH safety arm is still valid.

#### P15-85 Pre-replay check: the start guard must commit on the calibration session
- **Gap:** 442 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P15-49.
- **Status:** `done`. The tested runner stops before replay when calibration fails. Commit 1c209a6 adds the missing runner rule and cites E2, where zero commits left the commit-error claim untested. [Evidence](../../experiments/README.md).
- **Priority:** high (before the commit-guard GPU run).
- **Serves:** every pre-registered GPU replay; GPU time.
- **Depends on:** P15-49 (done); CPU; the commit-guard runner (P15-81) first.
- **Source:** E2 results (`5514397`, "Vacuity"): the start guard committed 0 of 104 LTT items on S8, and the S8 grid committed 0 of 210 phase-C items. The guard's own warning said "expect few or no commits on new data". So the 0 commits were visible before the 73 GPU-h replay, and the safety rules of the plan became vacuous.
- **Done when:** the run wrappers of pre-registered replays (first the commit-guard runner) stop before the replay when the start guard commits 0 items (or fewer than a stated minimum) on the calibration session, with a CPU test; the experiments README states the rule and cites the E2 lesson.

#### P15-86 E2 start guard: the offer null control fails (offers on every null trial)
- **Gap:** 443 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P15-49.
- **Status:** `done`. Amendment 2 explains the always-offer fallback and retains warn mode because this experiment tests commits. The reviewed report counted offers on 300/300 uniform and 297/300 shuffled inputs, versus 86/204 real items. These offers cannot establish intent. [Evidence](../../experiments/2026-11-29-commit-guard-safety/results.md).
- **Priority:** medium.
- **Serves:** research labs; the F1 loop (offer lists as a feedback source).
- **Depends on:** P15-49 (done); CPU.
- **Source:** E2 results (`5514397`, "Limits"): in warn mode, the start guard offered on 300 / 300 null trials, as on 104 / 104 real items. So the offer list does not depend on the signal. The simulated user still picks from the list, so the feedback labels are real, but the offer list alone is no evidence of intent.
- **Done when:** the cause is named (for example an offer rule that accepts any top-k list); new pre-registered runs use the offer null control in fail mode, or the offer rule depends on the signal, with a test; or a dated note says why warn mode is enough.

#### P15-87 E2 public wording: the learning result only, no claim that the gate beats the simpler rule
- **Gap:** 445 of the [open-gap list](open-gaps.md) (added 2026-12-02 by records R-65). Follow-up of P15-49.
- **Status:** `done`. `a02d0d3` documents the E2 wording audit. Simulated feedback reduced word error against the frozen decoder. The simpler rule performed similarly, with no registered equivalence margin, and self-training also gained a little. Zero scored commits in all 24 runs left safety after updates untested. The all-green job passed at 2026-12-06T06:46:31Z. [Wording audit](../../experiments/2026-12-02-e2-analysis/results/notes-2026-12-05-public-wording.md), [published results](../../experiments/2026-12-02-e2-analysis/results.md) and [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618282309/job/145986935942).
- **Priority:** medium.
- **Serves:** public credibility.
- **Depends on:** P15-49 (done); docs, README, site and wiki overview; CPU.
- **Source:** E2 results (`5514397`): H-control (ST part) is not supported: naive self-training gave a small, CI-clear gain (ST - F -0.050 [-0.064, -0.035] and -0.046 [-0.058, -0.034]). CR (the Card-rule baseline) gets almost the same gain as FB (CR - FB +0.021 [-0.006, +0.051] and +0.018 [-0.013, +0.052]); no equivalence margin was pre-registered. The safety bound is vacuous (0 commits).
- **Done when:** every public text about this result (docs, README, site, wiki overview) states only the learning result against the frozen decoder on simulated feedback, says that the simpler rule did about as well and that self-training also gained a little, and does not say that the feedback gate beats the simpler rule or that the safety bound held; a review note records the check. A later pre-registered run with an equivalence margin is optional.

#### P15-88 Commit-guard results must state that the pre-replay simulation is optimistic
- **Gap:** 465 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P15-85, P15-81.
- **Status:** `done` (R-76). `results.md` (`b1e0f58`, `a8853c9`) secondary point 3 names the three limits and compares the simulated commits (median about 2,045, 5 % quantile 1,551) with the observed ones (FB-U1 1,157 / 1,240; F 161-185).
- **Priority:** high.
- **Serves:** research labs; public credibility.
- **Depends on:** the commit-guard run (P15-81; queue job `p15-cg-commit-guard`).
- **Source:** Commit-guard amendment 2, section 6g (`5cddef3`, approval `165e1c2`): the pre-replay simulation uses an in-sample lambda_1, the base decoder only and no drift. So it can give a higher commit rate than the live run.
- **Done when:** the commit-guard results report states these three limits next to the pre-replay numbers and compares the simulated commit rate with the observed commit rate.

#### P15-89 Commit-guard runner reuses a stale guard.json with an old pre-replay result
- **Gap:** 466 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P15-85.
- **Status:** `done`. `7b873d3` recomputes the guard check before admitting a new replay. Independent review passed, including 19 focused checks and cap probes. The full synthetic CPU suite passed 54/54. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) passed on `043c3c7` at 2026-12-06T06:51:15Z.
- **Priority:** high.
- **Serves:** safety of the commit-guard run.
- **Depends on:** CPU; before any re-run of the commit-guard job (after a stop, a FAULT or a rule change). A change to the runner of a queued job needs a dated amendment.
- **Source:** Review 2026-12-03: `stage_guard` in `experiments/2026-11-29-commit-guard-safety/cg.py` (about line 1345) decodes again only when `guard.json` has no `pre_replay` key. A `guard.json` from an earlier launch with an old `pre_replay` result is used again without a check, also after the check rules or the inputs change. The first launch has no `guard.json`, so it is not affected.
- **Done when:** before a re-run, the runner checks that the stored `pre_replay` result matches the current settings and inputs (for example a hash of the config and the items), or it computes the result again; a CPU test covers a stale file.

#### P15-90 Plan B deviations: record them and fix the runner log and citations
- **Gap:** 467 of the [open-gap list](open-gaps.md) (added 2026-12-03 by records R-69). Follow-up of P15-70.
- **Status:** `done` 2026-12-16 ([353c1ad7](../../experiments/2026-12-16-f3-session-emg/plan.md)). The next EMG transfer plan requires matched C2 for every E0 fit. This completes the prospective requirement after 043c3c7 documented the four deviations and fixed citations and resume logging. Historical seed 51 still lacks C2. P15-67 remains open. Seven rules tests and a generated resume replay passed review. The original torch tests were unavailable on recheck. Earlier record. `043c3c7` records the four Plan B deviations and fixes the citations and resume log. Independent review and 20 focused tests passed. The next plan using E0 must include a C2 control or document why it omits one. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) passed on `043c3c7` at 2026-12-06T06:51:15Z.
- **Priority:** low.
- **Serves:** research labs (reproducibility).
- **Depends on:** CPU; text, and runner changes for later plans only (Plan B is done).
- **Source:** Plan B results (`c724b8c`, section 7; review 2026-12-03): (1) 9 conditional C2 pairs ran against about 7 planned; (2) `results/summary.json` (`stability_rules._comment`) cites `amendment-2.md` of another experiment (P15-54); (3) after the resume, the log repeats the line "C2 margin within ±0.03: 2 more deranged runs" for three finished seeds (no run was repeated); (4) the E0 seed-51 outlier (test CER 0.367, d = +0.334) has no C2 control.
- **Done when:** the experiment README lists the four deviations; the shared runner code cites only the files of its own experiment and does not repeat log lines of finished seeds after a resume (CPU test); the next plan that uses E0 adds a C2 control for E0, or states why not.

#### P15-91 Commit guard under a harmful decoder that still commits
- **December 12 review.** The prospective precheck preserves the registered HV-pre result. A successor needs registration, independent review and fresh safety-run approval. [Review](../progress/harm-precheck.md).
- **S8 harness (2026-12-05):** `3667683` passed independent review, 21 generated-input CPU tests and [tests run 47561490212](https://github.com/zhangzibo/fidetype/actions/runs/47561490212). The real S8 dry run remains pending.
- **Update (R-79):** CI passed for the one-word cap. The [runner review](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md) failed. P15-95 through P15-100 track the six findings. D-24 covers the conflicting exposure and session rules. Hold real-data runs until the review findings and preconditions are met.
- **Gap:** 504 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-76). Follow-up of P15-81, P15-84.
- **Update (R-78):** D-23 scope approved. Amendment 1 settles the unfinished HX0 result. An independent review found a word-cap bypass. Fix `e335c3d` passed re-review and local CPU tests. Verify its CI, review the runner and pass the S8 pseudo-session dry run before starting the GPU job.
- **Status:** `in_progress`. The verified report (9096f81, d90ef61) gives harm-arm intervals, but seed 2 failed the precheck and seed 3 reached only 101/2,191 (4.61%) frozen faulty floor commits, below the registered 10% minimum. Both harm arms received HV-pre overall. Gap 504 remains open for an informative containment test. [Reviewed results](../../experiments/2026-12-04-commit-guard-v2/results.md).
- **Priority:** high (the harmful-update safety claim is untested).
- **Serves:** research labs, BCI companies; safety of every guarded update.
- **Depends on:** P15-81 (done); a new pre-registration and the owner's approval (decision queue D-23); the local GPU; the design of P15-92.
- **Source:** Commit-guard results (`b1e0f58`, `a8853c9`; review `e953eb1` H1): SH-U1-s0 committed 0 of 2,044 items in 17 sessions after the first accepted harmful decoder (S28); SH-U1-s1 0 of 2,191 in 18 sessions (from S27). The frozen start guard gave risk >= 1.0 on every item, and the block LTT walked to `lambda_session` 0.0 (cause C3). So the harmful-update part of H-bound is vacuous.
- **Done when:** a pre-registered GPU run uses a harmful decoder that keeps the start-guard risk below 1.0 and still commits (at least the pre-registered commit count); the wrong-commit bound under harm is reported with its interval.

#### P15-92 Commit precision and the start-guard lambda collapse
- **Gap:** 505 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-76). Follow-up of P15-81.
- **Status:** `done`. The design fed the v2 preregistration. In the CPU replay the 0.90 floor and three-commit minimum left empty-evidence sessions uncertified. The feedback-arm upper bounds among commits were 2.59% and 2.80%. The registered T15 runs confirmed 3.76% and 3.75%. This closes the design criterion. T12 failed transfer; its cause remains open under P15-103/gap 516. [Design replay](next-commit-guard-design.md#4-expected-effect-exploratory-replay), [registration](../../experiments/2026-12-04-commit-guard-v2/plan.md) and [verified results](../../experiments/2026-12-04-commit-guard-v2/results.md).
- **Priority:** high.
- **Serves:** users (fewer wrong committed words); the next guard design.
- **Depends on:** P15-81 (done); CPU design first; then a GPU run with P15-91 (pre-registration, D-23).
- **Source:** Commit-guard results: H-prec (secondary) fails. FB-U1 wrong / commits 0.049 / 0.053, CP95 upper 0.061 / 0.065 (rule < 0.05). In F and SH, 20-31 % of commits are wrong. The start guard gates every item (risk >= 1.0) and `lambda_session` collapses to 0.0 (cause C3).
- **Done when:** a written design for the next guard targets commit precision (CP95 upper < 0.05 on commits) and removes the C3 collapse; a CPU replay on the commit-guard logs or a synthetic test shows both; the design feeds the next pre-registration.

#### P15-93 ACI threshold almost never binds
- **Gap:** 506 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-76). Follow-up of P15-81.
- **Status:** `done` (2026-12-16, [380b5642](aci-threshold-review.md)). The 2026-12-04 decision removed ACI from the live threshold. All eight completed T15 runs and both T12 seeds under D-23 passed the monitor checks. For the earlier FB-U1 seeds, 608 and 636 items are drift estimates. Both final thresholds were zero. First hitting times are unknown. **R-77:** the pre-registration `experiments/2026-12-04-commit-guard-v2/plan.md` (section 3f) makes ACI a monitor only, with a dated decision note (2026-12-04): ACI never sets the live threshold; the ACI identity G1 stays a code check. The gap closes when the plan is approved and the runner carries it out.
- **Priority:** medium.
- **Serves:** the guard design (one fewer idle part).
- **Depends on:** P15-81 (done); CPU.
- **Source:** Commit-guard review `e953eb1` (M2): `aci_binds` = 0 in 8 of 10 runs (SH-U1-s1: 144 items, FB-U2-s0: 43). The final ACI threshold is 0.0 in 7 runs and at most 0.048 in the rest (cause C4). The ACI identity holds, but it constrains almost nothing.
- **Done when:** an analysis names the cause with numbers; then ACI is fixed (it binds in a replay test) or dropped from the guard with a dated note.

#### P15-94 Ledger check without a stored anchor misses tail truncation
- **Gap:** 508 of the [open-gap list](open-gaps.md) (added 2026-12-04 by records R-76). Follow-up of P15-81.
- **Status:** `done`. The independently reviewed [ledger audit](../../experiments/2026-11-29-commit-guard-safety/results/notes-2026-12-05-ledger-anchors.md) in `4160824` verified 908 entries in all 10 completed ledgers against their saved anchors. All 10 truncated copies failed anchored verification. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) passed on `043c3c7` at 2026-12-06T06:51:15Z.
- **Priority:** low.
- **Serves:** research labs (audit depth of the H-id check).
- **Depends on:** P15-81 (done); CPU.
- **Source:** Commit-guard review `e953eb1` (L6): `verify` without `expected_head` cannot detect a cut at the end of a ledger. The runs store an `anchor` in `state.pt`. The H-id verdict does not depend on it.
- **Done when:** the commit-guard ledgers are checked against the stored anchor (or the analysis passes `expected_head`), and the result is recorded.

#### P15-95 Harm pre-check with missing reference observations
- **Gap:** 510. Follow-up of P15-91 and P15-92.
- **Status:** `done` (2026-12-05). Both reference rates must be defined. Cold re-review and 47 CPU tests passed on `1cc5730`. [tests run 47560888612](https://github.com/zhangzibo/fidetype/actions/runs/47560888612) passed.
- **Done when:** Require both rates to be defined. Verify inclusive thresholds with exact counts. A cold review and tests pass.
- **Source:** [Runner review, finding 1](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).

#### P15-96 Harmful-decoder exposure after acceptance
- **Gap:** 511. Follow-up of P15-91 and P15-92.
- **Status:** `done`. Independent checks verified immediate rollback, later replacement, frozen and live scoring, and the section 16 event records under Amendment 2. T12 fix e124e1e and T15 fix b275401 passed re-review. The real S8 CPU dry run passed (d07986c). The all-green job on b275401 passed at 2026-12-06T09:46:00Z. [Independent addendum](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-runner-review-addendum.md) and [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47630193738).
- **Decision:** The owner approved D-24 on 2026-12-05 22:14 PST. [Amendment 2](../../experiments/2026-12-04-commit-guard-v2/amendment-2.md) defines exposure, frozen and live scoring, and the six-session rule. The 15-hour core admission cap still applies.
- **Done when:** Implement the approved rules. Check immediate rollback, later replacement, session 39, the frozen and live comparisons and the registered event table. A cold review and tests pass.
- **Source:** [Runner review, finding 2](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).

#### P15-97 Recover the session 26 branch after interruption
- **Gap:** 512. Follow-up of P15-91 and P15-92.
- **Status:** `done` (2026-12-05). The runner verifies the parent checkpoint before fitting and recovers all three interrupted branches. Cold re-review and 25 focused checks passed on `cc61efd`. [tests run 47562874490](https://github.com/zhangzibo/fidetype/actions/runs/47562874490) passed.
- **Done when:** Verify the branch digest before fitting. Interrupt all three branches before their first checkpoint and recover the same states and records. A cold review and tests pass.
- **Source:** [Runner review, finding 3](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).

#### P15-98 Validate frozen inputs before loading them
- **Gap:** 513. Follow-up of P15-91 and P15-92.
- **Status:** `done`. Independent checks rejected a changed same-seed decoder and a replaced guard at load. T12 rejected a digest mismatch before seed replay. T12 fix e124e1e and T15 fix b275401 passed re-review. The real S8 CPU dry run passed (d07986c). The all-green job on b275401 passed at 2026-12-06T09:46:00Z. [Independent addendum](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-runner-review-addendum.md) and [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47630193738).
- **Done when:** Exercise the normal T15 and T12 entry points with damaged or missing inputs. Each must report its registered fault without using the invalid input. A cold review and tests pass.
- **Source:** [Runner review, finding 4](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).
- **Verification (2026-12-05):** T12 passed cold re-review and [tests run 47562981894](https://github.com/zhangzibo/fidetype/actions/runs/47562981894) on `5b6370a`. T15 fix `dc49171` passed cold review with 15 synthetic entry-point tests. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47567923346) passed at 2026-12-05T21:16:51Z.

#### P15-99 Enforce the compute budget and fit attempts after restart
- **Gap:** 514. Follow-up of P15-91 and P15-92.
- **Status:** `done` (2026-12-05).
- **Done when:** Verify time and attempt accounting across interruption, partial-run admission and the production device check. A cold review and tests pass.
- **Source:** [Runner review, finding 5](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).
- **Verification (2026-12-05):** Cold review passed for `52307c3`. All 142 synthetic CPU tests passed. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47578152621) passed at 2026-12-05T22:52:49Z.

#### P15-100 Keep the original verdict on summary rebuild
- **Gap:** 515. Follow-up of P15-91 and P15-92.
- **Status:** `done`. Independent checks restored valid frozen reports byte-for-byte and rejected contradictory sole survivors on both T15 and T12. T12 fix e124e1e and T15 fix b275401 passed re-review. The real S8 CPU dry run passed (d07986c). The all-green job on b275401 passed at 2026-12-06T09:46:00Z. [Independent addendum](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-runner-review-addendum.md) and [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47630193738).
- **Done when:** Rebuild a fault or futility summary with the original outcome. Keep diagnostic T12 repeats separate from the frozen result. A cold review and tests pass.
- **Source:** [Runner review, finding 6](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md).
- **Verification (2026-12-05):** T12 passed cold re-review and [tests run 47562981894](https://github.com/zhangzibo/fidetype/actions/runs/47562981894) on `5b6370a`. T15 fix `9b82661` passed independent review and 52 focused synthetic tests. The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47569842972) passed at 2026-12-05T21:25:14Z.

#### P15-101 Require recorded acceptance in mixed-seed HT reports
- **Parent:** P15-96, runner review item 24 (gap 511).
- **Status:** `in_progress`.
- **Done when:** The mixed-seed qualifier requires recorded acceptance. Checks cover both seed orders and recovery of reports from the previous writer. Cold review and aggregate CI pass.
- **Evidence:** The mixed-seed HT report uses the recorded challenger decision. Cold re-review passed for `9f97d85`, including both compatibility cases with the `52307c3` writer, 54 focused tests and 36 ordered cases. Gauss confirmed that all 157 masked synthetic CPU tests passed on the three reviewed blobs for `9f97d85`. The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47579555977) is pending.

#### P15-102 Report detection events with their same-seed baseline
- **Parent:** P15-96, section 16 reporting (gap 511).
- **Status:** `in_progress`.
- **Done when:** Event rows match the item logs, retain repeated events and include the matched baseline. Legacy report restoration, independent review and aggregate CI pass.
- **Evidence:** `50ccbd8`. The independent review passed 61 focused tests. Both generated cases (0 and 45 exposed items in total across 12 sessions) matched the item logs. The review verified same-seed baselines, repeated events and restoration of legacy reports. All 214 tests in the experiment directory passed on synthetic CPU inputs in 423.83 seconds, with no failures or skips. The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47580832463) is pending.

#### P15-103 Explain the T12 commit-precision transfer failure
- **December 12 batch.** The paired caller passed 19 generated checks. It binds the admitted loop through capture and feedback and requires observed binary loss for live commits, including withheld monitor tickets. D-38, attested assignment and source, eligible real paired fits and the measured contrast remain open. The measured-caller guide now matches the reviewed loop identity, alarm capture and observed binary loss requirements.
- **Gap:** 516. Follow-up of P15-92.
- **Status:** `in_progress`. `a767f1b`. The historical finite-roster analysis and matched comparison distinguish a selection change only within a common partition. Existing aggregates leave the cause of the frozen guard's precision shortfall unresolved.
- **Guard capture (Dec 12).** The frozen guard-capture adapter passed 15 generated CPU tests. An independent 432-case comparison of capture plus scoring matched the frozen definitions at 804ca00. Capture reads both alarm flags before feedback. Neither flag changes score or gate eligibility. Predicted words stay in the private intermediate. Measured use still requires binding each view to its assigned item and guard version and preserving the observed history. [Capture review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-capture-review.md).
- **Integration review (Dec 12).** The frozen-export assessment scorer passed 17 generated checks and an independent two-arm CLI check. It joined references by item ID, preserved roster order and kept ineligible items in the denominator with null loss. Generated outputs passed through the curator and paired producer. Capture on measured inputs, source authentication, real eligibility and measured transfer remain pending. D-38 remains open. [Assessment review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-assessment-review.md).
- **Curator runner (Dec 12).** The curator runner passed 16 synthetic CPU cases. It checks the registered procedure fingerprint before reading candidate evidence. A substituted procedure and invalid CLI arguments return exit 1 with fixed diagnostics and empty stdout. A valid selection tie returns exit 2. An untied fixture produced the expected descriptive aggregate. D-38 remains open. Curator authentication, real eligibility, paired fits and an admitted study remain pending. [Runner recheck](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-run-counterbalanced-review.md).
- **Generated rechecks (Dec 12).** The selector passed five generated CLI cases. Invalid evidence in either arm takes precedence over a tie in the other (exit 1). A valid tie returns exit 2, and two unique winners pass to the paired producer. The candidate-evidence writer passed 13 generated cases. Its fixed filesystem diagnostic omits private paths and identifiers. Failure before publication leaves no destination, while cleanup failure after rename can leave the complete destination in place. Real cohort eligibility, curator verification of assignments and source provenance, paired fits and prospective D-38 tie policy remain open. [Fit review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-fit-review.md) and [candidate-evidence review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-candidate-evidence-review.md).
- **Pending decision (Dec 12).** D-38 awaits an owner decision on the common word-LM tie rule before either exposure arm is used with actual evidence. The current selector stops both arms if either has tied maxima. The proposed lower-weight tie break is pending review. Real paired fits, registration and admission remain open. [Decision options](decision-queue.md#decided).
- **Review update (2026-12-12).** Independent synthetic review passed for selector input separation. Each selector received only its assigned packet. Swapping exposures failed the producer check. Real paired fits, curator verification of assignment, independence and session matching, and registration and admission remain open. [Selector review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-selector-inputs-review.md).
- **Review update (2026-12-12).** The paired counterbalanced producer and compare.py passed independent synthetic review after fixes to identifier privacy and identical-artifact score-band checks. All 31 producer and comparison tests passed. Real reversed-exposure fits, verified paired decisions and source-checked exposure are still needed to distinguish selection effects from transfer failure. [Producer review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-paired-decision-export-review.md) [Comparison review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-counterbalanced-review.md)
- **Done when:** An independently reviewed comparison can distinguish the proposed causes of the T12 precision failure.

## P16. Write side: emotion and memory (exploration) (added 2026-11-15, later)
**Goal:** find out, with evidence, whether a BCI can stimulate or replicate emotion or memory, and what part of that Fidetype could do safely. All Fidetype work so far is **read side** (signal → text). P16 looks at the **write side** (stimulation → brain state).

**User idea (2026-11-15, their words):** "after this is all done, i want to explore if we can stimulate emotion or replicate emotion through bci, or do some research on it, somewhere on the road map, like replicating memory or emotion ... this is my vague idea".

**Position:** P16 is a **later** phase. It starts after the P15 core work (E2, E3, E1 and their write-ups). No existing item moves, changes its ID or changes its priority. The scope is exploration: no item promises a result.

**Rules:**
- No stimulation of any person in this project without clinical partners, ethics approval and approved hardware (P16-05, **externally blocked**). The user owns ethics and partners.
- The user has no MEG or EEG hardware. P16-01 … P16-04 use public papers, public datasets and simulation only.
- Datasets: licence check first. Commit aggregate results only. Never commit raw recordings or participant data.
- P16-03 (ethics and safety) comes before the design study P16-04 is final, and before any outreach about P16-05.
- No medical claims. The pages describe research, not treatment.

### Deliverables
| ID | Item | Depends on | Status |
|---|---|---|---|
| **P16-01** | Literature review of write-side BCI for mood and memory (D-35: the only emotion item kept, as a later note) | P15 core work | todo |
| **P16-02** | Read-side affect decoding on public datasets, with calibrated abstention | P16-01 (scope), trust layer (P14-03) | parked (D-35) |
| **P16-03** | Ethics and safety page for write-side BCI | P16-01 | todo |
| **P16-04** | Design study: closed loop "detect state → stimulate → verify" (offline / simulation only) | P16-01, P16-02, P16-03 | parked (D-35) |
| **P16-05** | Any real stimulation work | P16-03, P16-04, partners, ethics approval, hardware | **externally blocked** |
| **P16-06** | Beyond words: affect and memory-state decoding with the trust layer's signal checks (added 2026-11-23, user request) | research scope (agent runs 2026-11-23), P16-02, trust layer | done 2026-11-25 (negative: B1 outcome C) |
| **P16-07** | Beyond words: image reconstruction decoding with signal checks (added 2026-11-23, user request) | P16-06 | done 2026-11-27 (A1 outcome B, zero commits) |
| **P16-08** | A1 leave-one-subject-out on all 10 THINGS-EEG2 subjects (gap 215, low priority) | P16-07 | done 2026-12-16 (cost decision, bd7cf8b2) |
| **P16-09** | NICE as a fallback decoder for A1 (gap 216, low priority) | P16-07 | done 2026-12-16 (fallback declined, 55c12324) |
| **P16-10** | Per-cluster decoder retraining for the A1 cluster hold-out control R2 (gap 217, low priority) | P16-07 | done 2026-12-16 (cost decision, 55c12324) |
| **P16-11** | B1b memory-state gate with per-subject targets (open gap 220) | P16-06 | todo |
| **P16-12** | Affect read-side plan on Emo-FilM (open gap 228) | P16-06, P16-02 | parked (D-35) |
| **P16-13** | FACED data licence check (open gap 229) | P16-06 | parked (D-35; was externally blocked) |
| **P16-14** | A2 MindEye2 audit (open gap 230, externally blocked) | P16-07 | externally blocked |

#### P15-29 Safe WPM interval that includes the calibration draw
- **Gap:** 103 of the [open-gap list](open-gaps.md) (added 2026-11-19 by P15-26). Follow-up of P15-26.
- **Status:** `done` (2026-11-20; pre-registration `d7169cf`, code `8180a30`, results `c61d215`, [results](../../experiments/2026-11-20-p15-29-calibration-ci/results.md)). The method is a two-level bootstrap over 40 T15 calibration draws × 2,000 trial resamples (`safe_wpm.calibration_draw_interval`, docs/safe-wpm.md section 6b, PROPOSED reporting addition). Restated T15 headline: L1 v0.1 **5.18 [0.00, 6.99]**. The lower end is not above the no-BCI 4.0153: "above, but inside the combined interval". 2 / 40 draws are above alpha on the test set; the certified draws are 3.50-6.82. T12: 1.05 [0.00, 3.18], not above 4.11. Until the user adopts 6b, a leaderboard entry reports the conditional trial-bootstrap `ci`.
- **Depends on:** P15-26 (done; five T15 calibration draws with per-trial decisions in `derived/p15-26/`). CPU.
- **Source:** P15-26 ([results](../../experiments/2026-11-19-p15-26-replication/results.md)): the L1 safe WPM over five T15 calibration draws has SD 0.44 (4.91-6.00); the reported trial-bootstrap CI (half-width about 0.66) is conditional on one calibration. The P15-26 verdict stage also read a null CI from the `safe_wpm` block (reporting only; the write-up uses the paired-bootstrap interval).
- **Done when:** a documented method (for example a bootstrap over calibration redraws, or a cross-fit of calibration and evaluation) gives safe WPM entries an interval that includes the calibration draw; `docs/safe-wpm.md` says which interval a leaderboard entry reports; the P15-22 / P15-26 T15 headline is restated with it.

#### P16-01 Literature review: write-side BCI for mood and memory
- **Note (2026-12-11, D-35):** emotion decoding is parked. This later literature review is the only emotion item that stays on the roadmap (status `todo`, later).
- **Serves:** the project (decision input); research labs.
- **Goal:** know what works, what does not work and what is unknown before we plan anything.
- **Deliverable:** a wiki question page. Topics: closed-loop deep brain stimulation (DBS) for mood (for example Scangos et al. 2021, *Nature Medicine*); hippocampal memory prostheses (Berger, Hampson); closed-loop stimulation for memory (Kahana); the DARPA RAM programme; affective BCI (emotion decoding and neurofeedback). For each line of work: the method, the evidence level (number of participants, controls, replication), and a verdict "works / does not work / unknown". Sources get source pages as usual.
- **Depends on:** the P15 core work (time order only).
- **Done when:** the page exists with citations for each verdict, the links check passes, and the page names the open questions that P16-02 … P16-04 address.

#### P16-02 Read-side affect decoding on public datasets
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `todo`. Reason: emotion decoding carries legal and reputational risk (neural-data laws).
- **Serves:** research labs; the project (first step toward any closed loop).
- **Goal:** measure how well we can **detect** an affective state from public EEG data. A closed loop cannot stimulate well if it cannot detect the state first.
- **Deliverable:** an experiment with `plan.md` (frozen before runs) and `results.md`. Candidate datasets: DEAP, SEED, DREAMER and others. This wiki has **not verified** their licences and access terms: the licence check comes first, before any download. Aggregate results only. The decoder uses the trust layer: it gives a label only when it is confident, and abstains otherwise, with a stated error bound (the same calibrated abstention as the text decoders, [P14-03](#p14-03-trust-layer-as-a-drop-in-wrapper)).
- **Depends on:** P16-01 (scope), trust layer (P5, P14-03).
- **Done when:** the licence check is in `references/README.md`; accuracy, abstention rate and the wrong-label rate with intervals are reported on at least one public dataset, with a cross-subject split and null controls; the limits (labels are self-reports, lab stimuli) are stated.

#### P16-03 Ethics and safety page for write-side BCI
- **Serves:** the project; any future partner.
- **Goal:** write down the risks before any design is final.
- **Deliverable:** a wiki page on consent (and consent that changes over time), identity and agency (a changed mood can change the person who consents), mood manipulation and coercion, dual use (for example interrogation or advertising), data protection for neural data, and the legal status of stimulation devices. It states the conditions under which P16-05 may start.
- **Depends on:** P16-01.
- **Done when:** the page exists, cites its sources, and P16-04 links to it.

#### P16-04 Design study: closed loop "detect state → stimulate → verify"
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `todo`. Reason: it needs the parked state detection (P16-02).
- **Serves:** research labs; the project (decision input for P16-05).
- **Goal:** describe what a closed-loop system needs, and how Fidetype guarantees could apply to stimulation decisions.
- **Deliverable:** a wiki page and a draw.io diagram. Parts: state detection (P16-02), the stimulation decision, the verification of the effect, and the safety limits. Analysis: how the trust layer maps to "stimulate / do not stimulate" (a commit gate with a bound on wrong stimulation decisions, abstention as the default, null controls, a ledger of each decision). Offline and simulation only: no device, no person.
- **Depends on:** P16-01, P16-02, P16-03.
- **Done when:** the page and the diagram exist; the page states which guarantees carry over, which do not, and what evidence a real study would need.

#### P16-05 Real stimulation work
- **Goal:** test a write-side idea in a real study, if P16-01 … P16-04 show that it is worth it and safe.
- **Deliverable:** none in this project alone. It needs clinical partners, ethics approval and approved hardware.
- **Depends on:** P16-03, P16-04; partners, ethics approval, hardware (the user owns these).
- **Done when:** a partner study exists with ethics approval. **`externally_blocked`**; it never counts as late.

#### P16-06 Beyond words: affect and memory-state decoding with signal checks
- **Gap:** 206 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the user request "beyond words"). Follow-up of P16-01, P16-02.
- **Status:** `done` (2026-11-25), negative result. Gap 206 closed. Scope page [beyond words](beyond-words.md) (`645f107`). B1 on Penn RAM FR1 iEEG (CC0, 30 subjects, CPU only; plan `97c412b`, amendment `e396554`, code `2a29be8` / `6533222`, gate `d8dd453`, results `994212f`, [results](../../experiments/2026-11-24-b1-memory-state-gate/results.md)): pre-registered outcome C ("not safe"). Mean test AUC 0.574 (p = 1.1e-5); G+ flag rate 0.029 [0.011, 0.054]; wrong-flag rate 0.625 [0.564, 0.708]; nulls N1 (permuted labels) certify in 14 / 20 runs (limit 4), N4 (shuffled signal) precision 0.344 (limit 0.285), N5 (uniform) flags 0. Diagnosis (post hoc): the pooled target leaks per-subject base rates. The done-when asks for the report, not for a pass. Follow-ups: gap 220 = [P16-11](#p16-11-b1b-memory-state-gate-with-per-subject-targets), gap 221 = [P5-42](#p5-42-per-user-base-rates-and-a-within-user-label-null-in-calibrate).
- **Serves:** research labs.
- **Depends on:** the research scope (a research agent runs 2026-11-23); public datasets (licence check first); trust layer (P5, P14-03).
- **Source:** user request 2026-11-23: decode more than words (emotion / affect, memory state, images), and the user wants to build it. The existing P16 phase (emotion and memory) covers the write side and one read-side affect item (P16-02). A research agent scopes the track now.
- **Done when:** a wiki page scopes the track: public datasets with licences, tasks, and which trust-layer signal checks and null controls carry over. At least one pre-registered read-side run on a public dataset (affect or memory state) reports accuracy, abstention rate and wrong-label rate with intervals, and null controls (uniform, shuffled signal).

#### P16-07 Image reconstruction decoding with signal checks
- **Gap:** 207 of the [open-gap list](open-gaps.md) (added 2026-11-23 by the user request "beyond words"). Follow-up of P16-06.
- **Status:** `done` (2026-11-27; results `d58ccb1`, [results](../../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md); gates `2a1823d`, `63b9c83`). Gap 207 closed. A1 gives pre-registered outcome B on both subjects: 80-trial top-1 17.0 % / 24.0 %; no COMMIT threshold certified on cal, so 0 commits and 0 offers on real EEG and on the 3 nulls; every test input abstains; V2 coverage 0.846 / 0.890; about 1.56 GPU h. The numbers say why a per-image commit is not reachable now (4-trial units, 200-way task, 90 % precision target). The safety result is vacuous. Image reconstruction (A2) stays open as [P16-14](#p16-14-a2-mindeye2-audit). Follow-ups: [P16-15](#p16-15-a1b-image-gate-on-an-easier-decision), [P5-46](#p5-46-lower-temperature-search-bound-for-cosine-similarity-logits), [P16-16](#p16-16-set-informativeness-rule-against-every-null-type), [P16-17](#p16-17-cal-to-test-shift-study-for-the-a1-gate). Before: `in_progress`. **Update 2026-11-27: A1 runs on the GPU.** Fix `5f51e28` (the MIOpen BatchNorm kernel does not compile on gfx1101, so cuDNN / MIOpen is off; environment gap 249 = [P2-18](#p2-18-miopen-batchnorm-kernel-on-gfx1101)). Gate 1 `2a1823d` (`results/gate_sub-01.json`, fitted on cal only: T 0.05, conf_q 0.994, n_cal 3000, before any sub-01 test score). Sub-02 training since 2026-11-27 21:10. Before: `in_progress` (2026-11-25). The scope part of the done-when is met by the [beyond-words](beyond-words.md) page (`645f107`). **A1 is ready to run, first in the GPU queue after P15-50** (order accepted by the user 2026-11-24). A1 = trust-gated zero-shot image identification on THINGS-EEG2 (subjects 1 and 2). Commits: `1d8e9b9` ([pre-registration](../../experiments/2026-11-24-a1-things-eeg2-image-gate/plan.md)), `5e2279e` (amendment before any run: val 200 concepts; zero commits -> the error part of rule (ii) passes, outcome B), `031b053` (code: own ATM-S re-implementation with MIT notice, gate on our trust layer, 20 CPU tests, dry run; no result). Main design change from the draft: calibration on 300 held-out training concepts, test on the 200 new concepts. Licences: THINGS-EEG2 CC BY 4.0 (osf.io/3jk45); THINGS images research-only, not needed, never committed; ATM code MIT; NICE MIT; Hugging Face `LidongYang/EEG_Image_decode` 250 Hz re-preprocessing + CLIP ViT-H-14 features CC BY 4.0. Data local only: raw 23.6 GB, derived 9.7 GB. Estimate 1-3 GPU h local (not measured), cap 6 h. Follow-ups: gaps 215 = P16-08, 216 = P16-09, 217 = P16-10, 230 = P16-14 (A2).
- **Serves:** research labs.
- **Depends on:** P16-06 (scope); public datasets (licence check first); GPU (cost in the plan).
- **Source:** user request 2026-11-23 ("beyond words", images). No roadmap item covered image decoding before.
- **Done when:** the P16-06 page names public image datasets (with licences) and methods. A pre-registered run reports reconstruction quality against null controls (shuffled signal) and states when the system must abstain; or numbers say why it is not feasible now (for example hardware or GPU cost).

#### P16-08 A1 leave-one-subject-out on all 10 subjects
- **Gap:** 215 of the [open-gap list](open-gaps.md) (added 2026-11-24 by the A1 prep agent, P16-07). Follow-up of P16-07.
- **Status:** `done` 2026-12-16 ([bd7cf8b2](../../experiments/2026-11-24-a1-things-eeg2-image-gate/notes-2026-12-16-all-ten-loso.md)). Declined the ten-fold transfer study. Training volume is 45 times that of A1, about 65.3 GPU-process hours at proportional cost. Each nine-person fit leaves no independent source users for certification. No transfer performance was measured. Earlier record. Low priority.
- **Serves:** research labs.
- **Depends on:** the A1 result (P16-07); about 104 GB of THINGS-EEG2 data at 250 Hz for all 10 subjects (CC BY 4.0); its own pre-registration; GPU.
- **Source:** A1 prep agent report (2026-11-24, commits `1d8e9b9`, `5e2279e`, `031b053`): A1 uses subjects 1 and 2 only, within-subject. The A1 plan says that leave-one-subject-out is not part of A1 and gets its own plan.
- **Done when:** a pre-registered leave-one-subject-out run on all 10 subjects reports the trust-gated identification result per held-out subject with the same null controls, or numbers say why not (for example disk or GPU cost).

#### P16-09 NICE as a fallback decoder for A1
- **Gap:** 216 of the [open-gap list](open-gaps.md) (added 2026-11-24 by the A1 prep agent, P16-07). Follow-up of P16-07.
- **Status:** `done` 2026-12-16 ([55c12324](../../experiments/2026-11-24-a1-things-eeg2-image-gate/notes-2026-12-16-fallback-and-r2.md)). Declined NICE as an A1 fallback. ATM-S passed decoder validity at 17% and 24% against 10%. Neither subject reached useful coverage. Outcome B stands. No NICE comparison ran. Earlier record. Low priority.
- **Serves:** research labs.
- **Depends on:** the A1 result (P16-07); an own NICE re-implementation (NICE code is MIT); GPU.
- **Source:** A1 prep agent report (2026-11-24): A1 uses our ATM-S re-implementation only. The A1 plan names NICE as the fallback decoder for a later run.
- **Done when:** an own NICE re-implementation (with the MIT notice) runs through the same A1 gate with the same controls, or a recorded decision says that it is not needed (for example because ATM-S gives outcome A).

#### P16-10 Per-cluster decoder retraining for the A1 cluster hold-out control R2
- **Gap:** 217 of the [open-gap list](open-gaps.md) (added 2026-11-24 by the A1 prep agent, P16-07). Follow-up of P16-07.
- **Status:** `done` 2026-12-16 ([55c12324](../../experiments/2026-11-24-a1-things-eeg2-image-gate/notes-2026-12-16-fallback-and-r2.md)). Declined 16 fresh decoder fits. Two cost scenarios estimate 10.16 and 11.61 GPU-process hours. Gate-only R2 had 0/4,000 commits per subject and cannot establish category transfer. Earlier record. Low priority.
- **Serves:** research labs.
- **Depends on:** the A1 result (P16-07); GPU (one decoder per held-out cluster).
- **Source:** A1 plan, control R2 (k-means, k = 8): only the gate is refit per cluster. The decoder is not retrained per cluster (it saw all fit concepts), so R2 tests the gate only.
- **Done when:** R2 runs with a decoder retrained without each held-out cluster, and the result is reported next to the A1 R2 result, or numbers say why not (GPU cost).

#### P16-11 B1b memory-state gate with per-subject targets
- **Gap:** 220 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the B1 result (P16-06)). Follow-up of P16-06.
- **Status:** `todo`.
- **Partial evidence:** 2026-12-16 ([22ad1f26](../../experiments/2026-11-24-b1-memory-state-gate/notes-2026-12-16-per-user-feasibility.md)). B1 has 99 sessions for 30 people versus 120 needed for four separate roles each. A within-person comparison remains possible. The aggregates cannot establish compatible donors for the across-person null. B1 outcome C stands and the B1b study remains open.
- **Serves:** research labs.
- **Depends on:** P16-06 (done, B1 results `994212f`); the local Penn RAM FR1 data (CC0, 56.8 GB; keep or delete is an open user question); a new pre-registration; CPU.
- **Source:** B1 results (`994212f`, section "Possible next step"): the pooled target `b_order + 0.10` lets words of high-recall subjects pass with no word-level signal (per-subject Platt intercept). B1b changes only the target: `tau+` per subject from its own order-word rate, or a gate on the within-subject excess. It keeps the B1 nulls and adds one: labels permuted across subjects of the same base-rate stratum. The B1 numbers must not be used to tune it.
- **Done when:** a pre-registered B1b run reports the B1 measures (AUC, flag rate, wrong-flag rate with intervals) with the B1 nulls and the new across-subject null, or numbers say why not.

#### P16-12 Affect read-side plan on Emo-FilM
- **Gap:** 228 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the 2026-11-24 user decisions (beyond-words follow-ups)). Follow-up of P16-06, P16-02.
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `todo`. Gap 228 stays open.
- **Serves:** research labs.
- **Depends on:** P16-06 (done); Emo-FilM (OpenNeuro ds004892, CC0, 141.4 GB; annotation format not read yet); disk space; CPU / GPU cost in the plan.
- **Source:** [Beyond words](beyond-words.md) (`645f107`), candidate C1-fMRI: the best affect candidate with a verified open licence (CC0). No plan yet.
- **Done when:** a pre-registration for a trust-gated affect run on Emo-FilM with held-out films and the beyond-words null controls is committed before any data analysis, or a note says why not (for example disk space).

#### P16-13 FACED data licence check
- **Gap:** 229 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the beyond-words page (P16-06)). Follow-up of P16-06.
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `externally_blocked`. Gap 229 stays open.
- **Serves:** research labs.
- **Depends on:** the user makes a Synapse account and reads the terms of `syn50614194`.
- **Source:** [Beyond words](beyond-words.md) (`645f107`): FACED has no data licence on record; the CC BY 4.0 licence is the paper's, and the Synapse entity has no licence field. C1-EEG stays blocked until the licence is known.
- **Done when:** the data licence is recorded in references/README.md and on the beyond-words page; then C1-EEG gets a plan or is dropped with the reason. `externally_blocked` (a Synapse account is needed).

#### P16-14 A2 MindEye2 audit
- **Gap:** 230 of the [open-gap list](open-gaps.md) (added 2026-11-25 by the beyond-words page (P16-07)). Follow-up of P16-07.
- **Status:** `externally_blocked`; it never counts as late.
- **Serves:** research labs.
- **Depends on:** the user accepts the NSD terms (click-through); GPU.
- **Source:** [Beyond words](beyond-words.md) (`645f107`), idea A2: check whether MindEye2 outputs come from the brain signal or from the image prior, and gate per image. MindEye2 code is MIT; NSD needs its own terms.
- **Done when:** the NSD terms are accepted, a pre-registration is committed, and the run reports the audit with null controls; or numbers say why not. `externally_blocked` (NSD terms).

#### P16-15 A1b image gate on an easier decision
- **Gap:** 251 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P16-07.
- **Status:** `done` (2026-12-16). [065f0bc7](../../experiments/2026-12-16-a1b-paired-gallery/results.md) Registered at ea2f2987. Two-image EEG decisions on new concepts gave 103/4,000 and 92/4,000 commits (2.575% and 2.30%), both below the 5% target. Zero observed wrong commits in each arm. Both passed conditional error checks and N1, N2 and N3. Low selection alone failed.
- **Serves:** research labs.
- **Depends on:** A1 (done, `d58ccb1`); a new pre-registration first; THINGS-EEG2 data (local, CC BY 4.0); GPU.
- **Source:** A1 results (`d58ccb1`, [results](../../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md), follow-up 1): outcome B. At 4-trial units on a 200-way task, the gate makes 0 commits and 0 offers, so A1 cannot test whether the bound transfers to new concepts. Options to pre-register: more trials per unit (for example 20 or 80), a smaller gallery (for example 2-way or 10-way), or a coarser label (super-category).
- **Done when:** a pre-registered A1b run on an easier decision gives a commit rate above 0 and reports the wrong-commit rate on new concepts, with the A1 nulls (N1 trial-shuffled, N2 time-reversed, N3 spectrum-matched noise); or numbers say why not.
- **Partial evidence:** 2026-12-16 ([2243dfc4](../../experiments/2026-11-24-a1-things-eeg2-image-gate/notes-2026-12-16-easier-galleries.md)). Smaller-gallery rank bounds address forced choice only. Commit rates, errors among commits and N1-N3 behavior still require a registered test on new concepts.

#### P16-16 Set-informativeness rule against every null type
- **Gap:** 253 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P16-07.
- **Status:** `done` (2026-12-16, [cb42c959](beyond-words.md#set-informativeness-for-future-gates)). Starting with A1b, require smaller sets on real inputs than on each None, including N1, N2 and N3. Justify exemptions before the run. A1 retains outcome B.
- **Serves:** research labs.
- **Depends on:** A1 (done, `d58ccb1`); text only (plan rules); CPU.
- **Source:** A1 results (`d58ccb1`, [results](../../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md), post-hoc note 5 and follow-up 3): rule (iii) used N1 only. Against N2 and N3, subject 2 fails (one-sided Wilcoxon p = 1.0 and 1.0): the time-reversed and noise nulls give smaller mean sets (47.09, 47.88) than real EEG (48.64).
- **Done when:** the pre-registration rules for image and beyond-words gates (A1b first) require real < null for every null type (N1, N2, N3) for the set-informativeness rule, and the [beyond-words](beyond-words.md) page says so; or a recorded reason says why a null type is exempt.

#### P16-17 Cal-to-test shift study for the A1 gate
- **Gap:** 254 of the [open-gap list](open-gaps.md) (added 2026-11-28 by records R-40). Follow-up of P16-07.
- **Status:** `done` 2026-12-16 ([74f096f6](../../experiments/2026-11-24-a1-things-eeg2-image-gate/notes-2026-12-16-coverage-shift.md)). Numerical alternative. A1 coverage was 84.625% and 88.975%. Both partitions average four trials per input, but calibration has 10 images per concept with four presentations each and test has one with 80. Concept, presentation and gallery changes cannot be separated here. Test-like recalibration remains feasible and unrun. Outcome B stands.
- **Serves:** research labs.
- **Depends on:** A1 (done, `d58ccb1`); a new pre-registration; the local A1 score files or a GPU run.
- **Source:** A1 results (`d58ccb1`, [results](../../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md), post-hoc note 4 and follow-up 4): test coverage is 0.846 (subject 1) and 0.890 (subject 2) at the nominal level 0.90. Subject 1 is 5 points below the nominal level. Cal concepts come from the training partition, test concepts from the test partition (the exchangeability caveat of the plan).
- **Done when:** a pre-registered study measures coverage with calibration data that look like the test partition (for example some test images held out for calibration) and separates concept shift from repetition-count effects; or numbers say why not.

**Note (2026-11-23):** the user wants to build the "beyond words" read side (P16-06, P16-07). The P16 window (2027-07) and the rule "starts after the P15 core work" were set on 2026-11-15; any change of the order is a separate decision. No existing item moved.

### Exit criteria
- The literature review gives a verdict for each line of work (P16-01).
- One public affect dataset has a result with calibrated abstention (P16-02).
- The ethics and safety page exists (P16-03).
- The design study states what carries over from Fidetype to stimulation decisions (P16-04).
- P16-05 stays externally blocked until partners and ethics approval exist.

**Effort:** 10–20 agent-days (our estimate); user: about 6 h (review of the ethics page; decisions on partners). **Depends on:** the P15 core work; trust layer (P5, P14-03). **Window:** 2027-07-01 → 2027-12-31 for P16-01 … P16-04. P16-05 has no date.

## P17. Daily use: product, people and privacy (added 2026-11-20, after the roadmap)
**Goal:** turn the toolkit into a product that real people use every day, collect our own data under ethics approval, keep learning private, and find a clinical and regulatory path.

**Source:** user approval (2026-11-20) of the orchestrator's post-roadmap list ("P17+"). P17 and P18 come **after** the current roadmap (P1–P16). No existing item moves, changes its ID or changes its priority. P17 and P18 build on existing items and do not repeat them: P14-35 (typing UI), P14-37 (installer), P14-36 (usability study), P12 (intent and control profiles), P13 (benchmark hub), P15-30 … P15-32 (first non-English work), P5-04 (privacy) and P5-05 (on-device trust core) stay where they are.

**Rules:**
- The product never commits a word that the guard does not commit. The no-false-words guarantee is the product contract.
- Work with people (volunteers, users, patients) waits for ethics approval. Those items are **`externally_blocked`**. The user owns ethics boards, volunteers, partners and legal review.
- Publishing (a public service, a dataset, an app store entry) is the user's action. Agents prepare; the user publishes.
- Never commit raw recordings or participant data. Commit aggregate results only.
- No medical claims before P17-10 says which claims are allowed.

### Deliverables
| ID | Item | Depends on | Status |
|---|---|---|---|
| **P17-00** | Roadmap scope: add P17 and P18 | — | done |
| **P17-01** | Daily-use AAC app on the trust guard (installable, end-to-end UX) | P14-35, P14-37, P14-09, P14-03, P14-04, P5-05 | done |
| **P17-02** | Multi-week home use of the app with real users | P17-01, P17-04 | **externally blocked** |
| **P17-03** | Own data-collection protocol, consent form and data plan | P5-04, P14-36, P18-01 | todo |
| **P17-04** | Ethics approval for our own data collection | P17-03, an ethics board | **externally blocked** |
| **P17-05** | Volunteer recordings under our protocol; consented public dataset | P17-04, P18-03 or P4-06 | **externally blocked** |
| **P17-06** | On-device learning: the F1 loop runs on the user's device | P15-02, P15-03, P15-13, P15-23, P15-24, P5-05 | todo |
| **P17-07** | Federated and self-supervised adaptation from daily use | P17-06, P18-04 | todo |
| **P17-08** | Hosted hub and leaderboard service: build and staging (not published) | P13-03, P13-08, P13-10, P6-03 | parked |
| **P17-09** | Hosted hub launch (user-owned) | P17-08, accounts and domain | **externally blocked** |
| **P17-10** | Regulatory map for a daily-use AAC BCI (desk study) | P17-01 (scope) | done (3b945553) |
| **P17-11** | Clinical study or regulatory filing | P17-10, P17-04, partners, legal review | **externally blocked** |

#### P17-00 Roadmap scope: add P17 and P18
- **Status:** `done` (2026-11-20).
- **Done when:** P17 and P18 exist in the tracker, on this page and in diagram 11.

#### P17-01 Daily-use AAC app on the trust guard
- **December 12 batch.** Nine offline missing-LSL refusal checks passed. At that point the clean Windows VM check and three-OS installer sessions were pending.
- **Status:** `done` (2026-12-15). Hosted run 49663792603 at `eae5caa7` passed all three `desktop-session` jobs (Windows 152969261215, Linux 152969260196, macOS 152969260768). Each verified the installed LSL bundle location, license and runtime. Generated LSL produced OFFER, COMMIT, ABSTAIN, COMMIT in order. Public replay produced three decisions. Corrections persisted. At `a6a4d05a`, one local `test_desktop_typing_accessibility.py` test passed without skips, covering keyboard and switch input, labels and isolation of withheld text. The guard loader changed after the hosted run. The clean Windows VM check belongs to P14-37. Earlier commit `6be996e3` added Windows file and LSL session checks and keyboard accessibility coverage.
- **Review update (2026-12-12).** Hosted run 49029199033 exercised a public KT-sEMG recording and generated LSL sessions on Windows, macOS and Linux. CI installed LSL after app installation. That run did not verify bundled LSL. Optional LSL packaging passed independent review after the Windows installer added a runtime preflight for the x64 Visual C++ DLL. The base variant is unchanged. At the time, both the three-OS run and the clean Windows refusal check were pending. [Hosted desktop session run](https://github.com/zhangzibo/fidetype/actions/runs/49029199033).
- **Serves:** people who cannot speak or type easily; AAC developers.
- **Goal:** one installable app that joins live decode, the trust guard, an AAC-style screen, correction and settings. Today these parts exist as separate tools (P14-04, P14-03, P14-35, P14-37).
- **Depends on:** P14-35 (typing UI), P14-37 (installer), P14-09 (AAC integration), P14-03 (drop-in guard), P14-04 (live decode), P5-05 (on-device trust core).
- **Done when:** one installer per desktop OS (Windows, macOS, Linux) runs a full session from a replayed public recording and from an LSL source: decode → guard → COMMIT / OFFER / WITHHOLD shown → user correction logged. An end-to-end test runs in CI. A scripted accessibility check (keyboard-only use, screen-reader labels, switch access) passes. A test shows that no withheld text reaches the output.

#### P17-02 Multi-week home use of the app with real users
- **Goal:** measure daily use, not lab use.
- **Depends on:** P17-01, P17-04 (ethics approval); volunteers.
- **Done when:** at least 5 users use the app for at least 2 weeks each, with consent. A results page reports safe WPM, the measured wrong-commit rate against the bound, and use time per user (aggregates only). **`externally_blocked`** (ethics approval, volunteers).

#### P17-03 Own data-collection protocol, consent form and data plan
- **Goal:** be ready to record our own data the day ethics approval and a device exist.
- **Deliverable:** a protocol (tasks, device, session length, NTS format), a consent form (with withdrawal and data deletion), and a data management plan (de-identification, storage, access, licence of any release).
- **Depends on:** P5-04 (consent records, erasure), P14-36 (usability study plan), P18-01 (device).
- **Done when:** the three documents are in the repo; a fresh-agent review against a checklist (Declaration of Helsinki items, GDPR and neural-data law points) finds no open item; the package is ready to send to an ethics board.

#### P17-04 Ethics approval for our own data collection
- **Depends on:** P17-03; an ethics board (IRB or equivalent).
- **Done when:** an approval exists and its protocol number is recorded (no personal data in the repo). **`externally_blocked`** (the user owns this step).

#### P17-05 Volunteer recordings under our protocol
- **Goal:** data that we control, for gaps that public data does not fill (daily-use EMG, more languages).
- **Depends on:** P17-04; a working device (P18-03 or P4-06).
- **Done when:** at least 10 consented volunteers are recorded under the approved protocol. If the consent allows a release, a de-identified dataset with a data card and licence is ready, and the user publishes it. **`externally_blocked`** (ethics approval, volunteers, hardware).

#### P17-06 On-device learning
- **Goal:** the F1 self-improving loop runs on the user's device. Raw signals and text never leave the device. Only the update gate decides if a new decoder goes live.
- **Depends on:** P15-02, P15-03 (F1 loop and runs), P15-13, P15-23, P15-24 (update gate), P5-05 (on-device trust core).
- **Done when:** the app adapts on a laptop CPU from replayed public sessions (T12, T15 or EMG) with network access blocked in the test; the update gate and the wrong-commit bound hold as in P15-03; the adaptation cost per session is reported against a stated budget (our target: 10 CPU minutes).

#### P17-07 Federated and self-supervised adaptation from daily use
- **Goal:** find out if many users can improve a shared decoder without sharing raw data, and if unlabelled daily-use signal helps.
- **Depends on:** P17-06, P18-04.
- **Done when:** a pre-registered simulation on at least 2 public datasets compares local-only, federated (secure aggregation or differential privacy) and self-supervised arms. It reports CER and the guarantee per simulated user, a privacy budget (epsilon) or the reason none applies, and passing null controls.

#### P17-08 Hosted hub and leaderboard service: build and staging
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Goal:** the P13 hub runs as a service, not only as a local build.
- **Depends on:** P13-03 (submission by pull request), P13-08 (project site), P13-10 (replay command), P6-03 (static leaderboard).
- **Done when:** one command deploys the hub to a local container; a staging dry run scores a sample submission end to end; a run book and a cost estimate are in `docs/`. Nothing is published.

#### P17-09 Hosted hub launch
- **Depends on:** P17-08; accounts, domain and hosting (user-owned).
- **Done when:** the user makes the service public and the first outside submission is scored (see P6-04). **`externally_blocked`** (the user publishes).

#### P17-10 Regulatory map for a daily-use AAC BCI
- **Status:** `done` (2026-12-16, [3b945553](aac-regulatory-map.md)). The map covers US federal, California, Colorado and EU rules, claim limits and filing evidence. The FDA link was corrected. Legal review remains with the owner. No approval is implied.
- **Goal:** know which rules apply before any clinical claim.
- **Deliverable:** a wiki question page: medical-device rules (for example FDA, EU MDR) and neural-data laws, per jurisdiction; wellness versus medical claims; the evidence a filing needs.
- **Depends on:** P17-01 (product scope).
- **Done when:** the page has a table per jurisdiction with citations, lists the claims we may and may not make, and marks legal review as user-owned.

#### P17-11 Clinical study or regulatory filing
- **Depends on:** P17-10, P17-04; clinical partners; legal review.
- **Done when:** a partner clinical study is registered, or a regulatory filing is made. **`externally_blocked`**; it never counts as late.

### Exit criteria
- The app installs on three desktop OSs and runs end to end with the guard (P17-01).
- On-device learning keeps the bound with no network (P17-06).
- The federated / self-supervised simulation has a pre-registered result (P17-07).
- The hosted hub runs in staging (P17-08).
- The protocol package and the regulatory map exist (P17-03, P17-10).
- P17-02, P17-04, P17-05, P17-09 and P17-11 stay externally blocked until outside people act.

**Effort:** 40–70 agent-days (our estimate); user: ethics, volunteers, partners, legal review, publishing. **Window:** 2028-01-01 → 2028-12-31 for the agent items. The externally blocked items have no date.

## P18. Reach: hardware, models, languages, outputs, standards (added 2026-11-20, after the roadmap)
**Goal:** widen the north star: more body signals (our own open EMG band), one model across bodies, more languages, outputs beyond text, and a formal standard. Every new output keeps the same no-false-words guarantee.

**Rules:** the same as P17. Hardware purchase and fabrication are user-owned. A standards body needs outside sponsors.

### Deliverables
| ID | Item | Depends on | Status |
|---|---|---|---|
| **P18-01** | Open low-cost EMG wristband reference design | P4-05, P4-10, P15-08 | parked |
| **P18-02** | Wristband driver and adapter (NTS over LSL) | P18-01, P4-02, P4-15 | parked |
| **P18-03** | Build and bench-test wristband prototypes | P18-01, P18-02, hardware purchase | **externally blocked** |
| **P18-04** | Cross-body foundation model pre-trained on public data | P15-08, P15-09, P15-25, P15-33 | parked (D-35) |
| **P18-05** | Multilingual decoding beyond en / es (zh and others) | P15-30, P15-31, P15-32, P14-38, P14-39, P14-40 | parked |
| **P18-06** | Commands and cursor under a no-false-action guarantee | P12-02, P12-03, P12-06, P13-04 | parked |
| **P18-07** | Speech synthesis output under the guard | P12-04, P17-01, P14-03 | parked |
| **P18-08** | Standards submission package for NTS | P1 (1.0 Stable), P7-02, P9-01, P9-03 | todo |
| **P18-09** | Standards body work item | P18-08, outside sponsors | **externally blocked** |
| **P18-10** | Make main CI green before release (D-32) | all other roadmap work | todo |
| **P18-11** | Cross-body model design note on the UBM code (D-34) | P18-04 | todo |

#### P18-01 Open low-cost EMG wristband reference design
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Goal:** a wristband that anyone can build, so EMG typing does not depend on one vendor.
- **Deliverable:** schematic, PCB layout, bill of materials and firmware under an open hardware licence (for example CERN-OHL-S).
- **Depends on:** P4-05 (EMG band adapters), P4-10 (onset detector), P15-08 (channel and sample-rate needs).
- **Done when:** KiCad files, a bill of materials with a total under a stated target (our target: US$150), and firmware that streams at least 8 channels at at least 1 kHz over BLE or USB are in the repo; ERC and DRC checks pass in CI; the licence is recorded.

#### P18-02 Wristband driver and adapter
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Depends on:** P18-01, P4-02 (LSL / BrainFlow), P4-15 (device matrix).
- **Done when:** the driver emits NTS over LSL and passes the conformance kit against a firmware simulator (no hardware); replay and synthetic tests run in CI; the device appears in the device support matrix.

#### P18-03 Build and bench-test wristband prototypes
- **Depends on:** P18-01, P18-02; parts and fabrication (user-owned).
- **Done when:** at least 2 units are built; noise floor, signal-to-noise ratio and battery life are measured; the P14-07 live demo runs on the band. **`externally_blocked`** (hardware purchase).

#### P18-04 Cross-body foundation model
- **Status:** `parked`. Parked 2026-12-11 (D-35): weaker after landscape scan. Earlier status: `todo`. Reason: the scale is out of reach (UBM 113.1k h) and cross-subject gains are inconsistent. Use frozen encoders only when a benchmark shows a gain ([P19-10](#p19-10-frozen-ubm-front-end-on-spanishbcbl)). The design note [P18-11](#p18-11-cross-body-model-design-note-on-the-ubm-code) stays open.
- **Goal:** one model, pre-trained on public EMG, handwriting, speech-BCI and EEG data, that a new user or a new body signal can fine-tune with minutes of data (F3 at scale).
- **Depends on:** P15-08 (E1a), P15-09 (new-modality benchmark), P15-25, P15-33 (low-data recipe).
- **Done when:** a pre-registered evaluation on the P15-09 benchmark shows that the model beats a per-modality baseline with the same labelled minutes on at least 3 of 4 modalities, with shuffled and label-deranged controls passing; the weights from licence-clean data are listed with their licences.

#### P18-05 Multilingual decoding beyond en / es
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Goal:** decode Mandarin Chinese and at least one more language with another script, end to end, with a per-language guard.
- **Depends on:** P15-30 (Spanish), P15-31 (non-Latin scan), P15-32 (multilingual LM grounding), P14-38, P14-39, P14-40 (language hooks, WPM without spaces, per-language registry); `fidetype.lang` and [`docs/language-support.md`](../../docs/language-support.md).
- **Done when:** `zh` in `fidetype.lang` moves from stub to supported; one public non-Latin dataset runs through decoder and guard with a per-language wrong-commit bound and safe WPM (character-based for `zh`); `docs/language-support.md` reports the results. If no public dataset exists, the page says so and the item waits for P17-05.

#### P18-06 Commands and cursor under a no-false-action guarantee
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Goal:** carry the guarantee from text to actions: a bound on wrong actions, with abstention as the default.
- **Depends on:** P12-02 (discrete intent), P12-03 (continuous control), P12-06 (dataset survey), P13-04 (intent tracks).
- **Done when:** on at least one public cursor or click dataset, a calibrated guard keeps the wrong-action rate at or below the stated alpha, with an interval and null controls; the result is an intent track in the hub.

#### P18-07 Speech synthesis output under the guard
- **Status:** `parked`. Parked 2026-12-08 (D-33): breadth.
- **Goal:** speak the user's words aloud, but only words the guard commits.
- **Depends on:** P12-04 (decoded-speech profile), P17-01 (app), P14-03 (guard).
- **Done when:** the app speaks only COMMIT decisions, and an OFFER only after the user confirms it; a test over the replay suite finds 0 spoken withheld items; the latency from commit to audio start is reported.

#### P18-08 Standards submission package for NTS
- **Goal:** prepare NeuralTextStream for a formal standards body (for example IEEE SA, ISO/IEC JTC 1, or a W3C or Linux Foundation group).
- **Depends on:** P1 (1.0 Stable), P7-02 (conformance levels), P9-01 (licence and patents), P9-03 (neutral home).
- **Done when:** a wiki page compares the candidate bodies and names one, with its process; the package (spec text in that body's template, conformance kit, implementer list, IPR statement) is in the repo and ready for the user.

#### P18-09 Standards body work item
- **Depends on:** P18-08; outside sponsors and members.
- **Done when:** the body accepts a work item (a PAR or equivalent). **`externally_blocked`**; it never counts as late.

#### P18-10 Make main CI green before release
- **Gap:** 518 of the [open-gap list](open-gaps.md) (added 2026-12-08 by records). Follow-up of P2-31.
- **Status:** `in_progress` (2026-12-15). Fixes in 6bcc8bbc address the ACK closure race and guard against invalid welcome and ACK messages. All 58 focused checks and both independent sets (33 and 12) passed locally. The WebSocket typing fix passed 672 independent comparisons. Isolated mypy reported zero new and zero stale diagnostics against the 855-entry baseline. Hosted verification remains open. End-of-roadmap item. **Progress 2026-12-13:** `00cdc335` (2026-12-12) fixes the four remaining failures of the tests workflow. The macOS fix is not verified. The item is done only when CI shows every job green on `main`.
- **Priority:** high (for the end phase).
- **Serves:** maintainers, release managers, outside contributors.
- **Depends on:** owner decision D-32 (2026-12-08): red `main` CI is acceptable during roadmap work; the CI bugs are fixed at the end of the roadmap, before the next release. CPU.
- **Source:** CI audit of tests run 48141648919 on commit `6d59c80f` (2026-12-08).
- **Done when:** every job in the tests workflow passes on `main`.
- **Known failures (2026-12-08).** This is the known-failure list that AGENTS.md refers to. Add each new break here with its first red commit.
  - A. FEP-0005 reject vectors grew from 53 to 56 (first red at `7131e38b`). The TypeScript and Rust vector counts, `REJECT_CLASS` in `tools/proto/parity.py`, `known_broad` in `tests/test_nts_conform.py:306` and `spec/semconv/registry.md` were not updated (regenerate the registry with `tools/semconv/semconv.py`). This breaks the proto, semconv, typescript, rust, conformance (windows, macos) and pytest jobs.
  - B. `fidetype validate first-python/live.jsonl --level trust-ready` exits 1 with no output (`tests/test_getting_started.py:66`). First red in the batch `867b9e25..2b3e2545`.
  - C. `_StubResult` in `tests/test_trust_personal.py:339` and `:380` has no `.event` attribute (from `81e9aa6b` or `3ee68a32`).
  - D. rust-msrv: `f64::abs` is not found under `rust-version` 1.81 (`4f540563`).
  - E. engineering-queue.html link: already fixed by `07270238`.
  - F. macOS conformance is red since about 2026-12-07. The earlier cause is not identified.
  - G. Flaky: `tests/test_typing_ui_dwell.py` `headless_page` port timeout.
  - H. Unresolved. Hosted run 49674783070, job 153008256675, reported exit 3 at `tests/test_site_how_to.py:117` on `6bc87c64`. This is the first observation here. The introducing commit is unknown.
  - I. MNE Raw replay failed before tests during locked dependency sync (run 49686313547, job 153048410193, `206604b7`). The `arrow` and `grpc` extras added in `1b1d0b8d` are missing from `uv.lock`. The failure remains open. Keep locked sync enabled. The owner has ruled out running uv.
  - J. Main run 49676233515 on `2da98403` timed out on Ubuntu desktop keyboard and Windows local voice correction tests. The browser navigation fix preserved the original assertions. Three local browser tests and two independent checks passed. Hosted verification remains pending. Windows keyboard and preview timeouts also appeared in runs 49683988302 and 49678071694. The shared helper change in 6bcc8bbc covers these cases. Hosted verification is outstanding.
  - K. Main run 49706552283 failed Rust parity (153116699788), TypeScript parity (153116699609) and two Windows jobs (153116700068 and 153116700240). The exact failing parity mutant was reproduced and the fix in `db70d749` passed local rechecks. Commit `d6524074` waits for browser readiness before sending live previews. One local headless test passed. Both parity checks passed at `f1455f00` in run 49709061909 (jobs 153126576560 and 153126576729). Hosted verification of the browser fix remains pending. Main run 49710412811 at a0ce18d0 failed in job 153134188545. The WebSocket pipeline test reported a producer error at tests/test_collector_pipeline.py:408 (expected producer_errors == []). The WebSocket fix for delayed cumulative acknowledgements was pushed in aefd27d5. Hosted run 49717439494 was queued at the last check.
  - L. After run 49718191652 failed type checking, fc486dc2 separated NumPy and Python maxima in frame normalization. The independent pinned checker found 853 diagnostics against 853 recorded. GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.
- **Note:** about 100 CI runs queue, because each push to `main` gets its own concurrency group. D-16 keeps this behaviour.
- **Items closed against red CI:** P2-35 and P1-19 were closed on local evidence while CI was red. They stay closed. Recheck them when this item runs.

#### P18-11 Cross-body model design note on the UBM code
- **Gap:** 532 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Follow-up of P18-04.
- **Status:** `todo`.
- **Priority:** low.
- **Serves:** maintainers (scope of P18-04).
- **Depends on:** P18-04; CPU, text only.
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10). [Universal Brain Model](../sources/banville2026-universal-brain-model.md): code MIT, weights CC BY-NC 4.0, and the v0.1 weights are not the paper's model. [Brain foundation model](../concepts/brain-foundation-model.md). The scan lists "train our own brain foundation model" as a candidate to park (see [P19](#p19-depth-core-ability-added-2026-12-08-active-now)).
- **Done when:** a wiki design note says how P18-04 could reuse the UBM MIT code (architecture, what we would train, which licence-clean data, a compute estimate), what we cannot reuse (the NC weights in anything we ship), and whether P18-04 should change its scope. The owner reviews the note.

### Exit criteria
- The wristband design and driver pass their CI checks (P18-01, P18-02).
- The foundation model has a pre-registered result (P18-04).
- One non-Latin language runs end to end with a per-language bound (P18-05).
- Actions and speech output keep the guarantee (P18-06, P18-07).
- The standards package is ready (P18-08).
- P18-03 and P18-09 stay externally blocked until outside people act.
- Every job in the tests workflow passes on `main` (P18-10).

**Effort:** 60–100 agent-days (our estimate); user: hardware, sponsors, publishing. **Window:** 2028-01-01 → 2029-06-30 for the agent items. The externally blocked items have no date.

## P19. Depth: core ability (added 2026-12-08, active now)
**Goal:** make the core ability deep and reliable, not broad. The core gap is cross-person reliability.

**Source:** owner decision [D-33](decision-queue.md#decided) (2026-12-08): depth of core ability is a priority now. One of the (up to 3) agent slots always works on a depth item. The other slots continue the roadmap. New breadth items are parked unless they block a release. No existing item moves or changes its ID.

**Observation (2026-12-08):** the 2026-12-05 to 12-08 work was mostly breadth: new SDK languages, platforms, device adapters, Spanish and installers.

**Rules:** P19 is a steady lane in parallel with the rest of the roadmap. [P18-10](#p18-10-make-main-ci-green-before-release) (make main CI green) stays the end-of-roadmap item before release.

**Parked breadth (2026-12-08, D-33).** These items have the status `parked`. They are not deleted. They restart only when the owner asks or when they block a release: P2-05, P2-12, P2-70, P4-04, P12-04, P12-05, P13-04, P14-39, P14-40, P14-98, P14-99, P14-100, P15-30, P15-31, P15-32, P15-55, P17-08, P18-01, P18-02, P18-05, P18-06, P18-07.

**Landscape scan directions (2026-12-10, D-34).** The owner approved six directions from a scan of BCI work from about 2026-03 to 2026-12 ([D-34](decision-queue.md#decided)). New items: P19-05 to P19-11 below, [P12-09](#p12-09-guard-for-actions) (guard for actions), [P8-20](#p8-20-standards-positioning-and-default-privacy-rules) (standards positioning) and [P18-11](#p18-11-cross-body-model-design-note-on-the-ubm-code) (cross-body design note). Gaps 523-532. The scan report is orchestrator research notes and is not in the repo. Each item cites its wiki page or the primary source. Sources marked "not ingested" are not yet wiki source pages; their numbers come from the scan only.

**Parked directions (2026-12-11, D-35).** The scan rated these directions as weaker. The owner answered "do all recommended" ([D-35](decision-queue.md#decided)). The matching items have the status `parked` with the line "Parked 2026-12-11 (D-35): weaker after landscape scan." Their gaps stay open. They restart only when the owner asks.

| Direction | Scan reason | Parked items (D-35) |
|---|---|---|
| EEG text decoding as a lead modality | 2026 EEG text results are one-person retrieval just above chance, or chance under leakage control. Keep EEG for adapters and controls. | No open item: no EEG text-decoding item is open in P11 or P15. EEG adapter, preset and control items stay. |
| Training our own brain foundation model | [UBM](../sources/banville2026-universal-brain-model.md) (113.1k h), OmniEEG-Bench (arXiv 2606.00815) and arXiv 2601.17883: the scale is out of reach and cross-subject gains are inconsistent. Use frozen encoders only when a benchmark shows a gain. | [P18-04](#p18-04-cross-body-foundation-model) (no gap number). The design note [P18-11](#p18-11-cross-body-model-design-note-on-the-ubm-code) and the frozen-encoder test [P19-10](#p19-10-frozen-ubm-front-end-on-spanishbcbl) stay open. |
| Generic wrist sEMG decoder aimed at beating Meta | Meta trains its product decoders on thousands of participants ([generic neuromotor interface](../sources/generic-neuromotor-interface.md)). Our EMG value is calibration speed and guarantees. The wrist EMG breadth items that are already parked (P18-01, P18-02) stay parked. | [P11-08](#p11-08-emg-decoder-accuracy-to-the-published-fine-tuned-no-lm-cer) (gap 88). Kept: P11-06 (licence-clean product EMG weights) and the low-data E1 items (P15-08, P15-33, P15-67), because they serve calibration speed and guarantees. |
| Implant vendor integrations (Neuralink, Synchron, Paradromics) | Closed ecosystems; Synchron paused trial enrolment (press, about 2026-11); nothing to integrate. Watch only. | No open item (watch only). |
| Emotion decoding (P16 read side) | A California 2026 workplace ban on AI emotion inference from brain data (press; bill number not confirmed) and the neural-data laws raise the legal and reputational risk. Keep it later and opt-in only. | [P16-02](#p16-02-read-side-affect-decoding-on-public-datasets), [P16-04](#p16-04-design-study-closed-loop-detect-state--stimulate--verify), [P16-12](#p16-12-affect-read-side-plan-on-emo-film) (gap 228), [P16-13](#p16-13-faced-data-licence-check) (gap 229). Kept as a later note: the literature review [P16-01](#p16-01-literature-review-write-side-bci-for-mood-and-memory). P16-03 (ethics page) and P16-05 (externally blocked) are unchanged. |

### Work order (D-39, 2026-12-13)
The owner approved [D-39](decision-queue.md#decided). It changes the order, not the scope.
- Depth items and showcase items go first. Breadth items go last, in the Codex lane.
- No item is deleted. No item is newly parked.
- Checkpoint: after the P19-05 result and the preprint 1 experiments, the owner reviews the remaining breadth items. Then the owner decides to finish or park them.
- The niche (faithful decoding) is a stage, not the destination. Build niche work as general, reusable parts.

Current depth and showcase queue, in order:

| Order | Work | Item |
|---|---|---|
| a | T15 branch control run (done 2026-12-14, label C-V, `432e3b6e`) | [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) / [P19-12](#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start) |
| b | Preprint 1 plan: faithfulness audit across implant, MEG, EMG, handwriting and the new perceived-speech datasets | [P19-21](#p19-21-preprint-1-signal-vs-language-model-share-audit-across-datasets) |
| c | Error/surprise pilot on Podcast ECoG | [P19-22](#p19-22-errorsurprise-signal-pilot-on-podcast-ecog) |
| d | Frozen UBM front end (GPU, needs the owner OK) | [P19-10](#p19-10-frozen-ubm-front-end-on-spanishbcbl) |
| e | Word- or phrase-level commit and context-aware guard on the EMG path | [P19-17](#p19-17-word-level-or-phrase-level-commit-on-the-gaddy-path), [P19-18](#p19-18-context-aware-guard-risk) |

[P19-14](#p19-14-p19-05-broken-unit-retry-counter-across-restarts) goes to the Codex lane. [P19-23](#p19-23-optional-meg-masc-subset-download) waits for an owner decision.

**Lane split (D-42, owner, 2026-12-14).** Claude agents work on depth items only. Codex does all breadth items. This replaces the D-33 rule "one of the agent slots always works on a depth item": now every Claude slot is a depth slot. The owner's positioning goal: Fidetype is the field's yardstick (the measure of how faithful a decoder is), not plumbing; it drives the BCI conversation. See [D-42](decision-queue.md#decided).

### Deliverables
| ID | Item | Depends on | Status |
|---|---|---|---|
| **P19-01** | Works on a new person | P15-92, P15-103 | in_progress |
| **P19-02** | Reads more accurately | P15-19 | todo |
| **P19-03** | Teaches itself | P15-91 | todo |
| **P19-04** | One real path end to end | P19-01, P19-02 | todo |
| **P19-05** | Multi-person decoder and guard for new-person onboarding (under P19-01) | P19-01, P19-06 (done), D-36 (decided), runner (done), P19-12 (done), P19-13 (done), owner final GPU OK (given) | done (D1; T15 control C-V) |
| **P19-06** | Per-person input layer on the frozen T15 decoder (under P19-01) | P19-01 | done |
| **P19-07** | No-brain audit tool and Gaussian-noise control (under P19-02) | P15-16 | in_progress |
| **P19-08** | Label-free self-teaching behind the update gate (under P19-03) | P15-91, pre-registration | in_progress |
| **P19-09** | Real end-to-end path on silent-speech EMG (under P19-04) | download (done), P19-07, D-37 (decided), P19-15 (done) | done |
| **P19-10** | Frozen UBM front end on SpanishBCBL (under P19-02) | pre-registration | todo |
| **P19-11** | T12 confirmatory run with the frozen fixes (under P19-01) | P19-05 results (D-35), pre-registration, owner GPU approval | done (O-full T-V; T15 control C-V) |
| **P19-12** | P19-11 T15 FB control pre-registration for the P19-05 start (under P19-05; gap 533) | P19-05, P19-11 | done |
| **P19-13** | P19-05 CPU scoring stage (under P19-05; gap 534) | P19-05 | done |
| **P19-14** | P19-05 broken-unit retry counter across restarts (under P19-05; gap 535) | P19-05 | todo |
| **P19-15** | P19-09 step-3 pre-registration and GPU runner review (under P19-09; gap 536) | P19-09, D-37 | done |
| **P19-16** | Length-matched null in the no-brain audit (under P19-07; gap 537) | P19-07, P19-09 step 3 | done |
| **P19-17** | Word- or phrase-level commit on the Gaddy path (under P19-09; gap 538) | P19-09 step 3, pre-registration | todo |
| **P19-18** | Context-aware guard risk (under P19-09; gap 539) | P19-09 step 3, pre-registration | todo |
| **P19-19** | Stronger Gaddy front end under a new pre-registration (under P19-09; gap 540) | P19-09 step 3, P19-16, pre-registration, owner GPU approval | todo |
| **P19-20** | Second person or second dataset for the EMG path (under P19-09; gap 541) | P19-09 step 3, pre-registration, data choice | todo |
| **P19-21** | Preprint 1: signal vs language-model share audit across datasets (gap 542) | P19-07, P19-16, pre-registration | in_progress |
| **P19-22** | Error/surprise signal pilot on Podcast ECoG (gap 543) | Podcast ECoG download, pre-registration | todo |
| **P19-23** | Optional: MEG-MASC subset download (gap 544) | owner decision | todo |
| **P19-24** | Wiki: research briefings 2026-12-13 ingested (gap 545) | none | done |
| **P19-25** | Did the user mean it? Intended vs unintended output (gap 546) | P19-21, dataset check, pre-registration | todo |

#### P19-01 Works on a new person
- **December 12 batch.** The shared precision-transfer caller passed its generated ownership and feedback checks under P15-103. New-person evidence still requires eligible participants, attested assignment and paired fits. D-38 remains open.
- **Gap:** 519 of the [open-gap list](open-gaps.md) (added 2026-12-08 by records).
- **Status:** `in_progress` (2026-12-08). The T12 failure analysis and its exploratory fixes are done (`38d9fc36`, `71c1fe86`). Next: [P19-06](#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) (CPU), then [P19-11](#p19-11-t12-confirmatory-run-with-the-frozen-fixes) and [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) (GPU, owner approval).
- **Guard capture (Dec 12).** The frozen guard-capture adapter passed 15 generated CPU tests. An independent 432-case comparison of capture plus scoring matched the frozen definitions at 804ca00. Capture reads both alarm flags before feedback. Neither flag changes score or gate eligibility. Predicted words stay in the private intermediate. Measured use still requires binding each view to its assigned item and guard version and preserving the observed history. [Capture review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-capture-review.md).
- **Integration review (Dec 12).** The frozen-export assessment scorer passed 17 generated checks and an independent two-arm CLI check. It joined references by item ID, preserved roster order and kept ineligible items in the denominator with null loss. Generated outputs passed through the curator and paired producer. Capture on measured inputs, source authentication, real eligibility and measured transfer remain pending. D-38 remains open. [Assessment review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-assessment-review.md).
- **Curator runner (Dec 12).** The curator runner passed 16 synthetic CPU cases. It checks the registered procedure fingerprint before reading candidate evidence. A substituted procedure and invalid CLI arguments return exit 1 with fixed diagnostics and empty stdout. A valid selection tie returns exit 2. An untied fixture produced the expected descriptive aggregate. D-38 remains open. Curator authentication, real eligibility, paired fits and an admitted study remain pending. [Runner recheck](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-run-counterbalanced-review.md).
- **Generated rechecks (Dec 12).** The selector passed five generated CLI cases. Invalid evidence in either arm takes precedence over a tie in the other (exit 1). A valid tie returns exit 2, and two unique winners pass to the paired producer. The candidate-evidence writer passed 13 generated cases. Its fixed filesystem diagnostic omits private paths and identifiers. Failure before publication leaves no destination, while cleanup failure after rename can leave the complete destination in place. Real cohort eligibility, curator verification of assignments and source provenance, paired fits and prospective D-38 tie policy remain open. [Fit review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-fit-review.md) and [candidate-evidence review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-candidate-evidence-review.md).
- **Pending decision (Dec 12).** D-38 awaits an owner decision on the common word-LM tie rule before either exposure arm is used with actual evidence. The current selector stops both arms if either has tied maxima. The proposed lower-weight tie break is pending review. Real paired fits, registration and admission remain open. [Decision options](decision-queue.md#decided).
- **Review update (2026-12-12).** Independent synthetic review passed for selector input separation. Each selector received only its assigned packet. Swapping exposures failed the producer check. Real paired fits, curator verification of assignment, independence and session matching, and registration and admission remain open. [Selector review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-selector-inputs-review.md).
- **Review update (2026-12-12).** The paired counterbalanced producer and compare.py passed independent synthetic review after fixes to identifier privacy and identical-artifact score-band checks. All 31 producer and comparison tests passed. Real reversed-exposure fits, verified paired decisions and source-checked exposure are still needed to distinguish selection effects from transfer failure. [Producer review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-paired-decision-export-review.md) [Comparison review](../../experiments/2026-12-07-precision-transfer/notes-2026-12-12-counterbalanced-review.md)
- **Evidence:** commit guard v2 ([results](../../experiments/2026-12-04-commit-guard-v2/results.md)): T15 2.7% wrong commits (one-sided 95% upper bound 3.8%). T12 13.6% wrong commits (one-sided 95% lower bound 8.4%, label T-F).
- **Exploratory results (2026-12-10; [T12 analysis](why-the-guard-failed-on-t12.md) sections 1-9).** All numbers are exploratory, because T12 was seen before. CPU only; no GPU job ran.
  - Main cause: the score s_1 is miscalibrated on the new person (ECE 0.242 against 0.047 on T15). frames_per_char is below the T15 fit range on 99.3% of T12 items.
  - Fix 1, per-person precision gate (one-sided CP95 upper bound ≤ 5%, ≥ 60 labelled commits): T12 makes 0 commits on both seeds, so the T-F result becomes safe abstention (T-V). T15 FB seed 2: 557 commits, 13 wrong (CP95 3.69%, coverage 12.4%). Seed 3: 84 commits, 0 wrong (coverage 1.9%). The gate opens only after 585-945 labelled items.
  - Fix 2, score refit without frames_per_char: T12 ECE 0.242 -> 0.135; error at s_1 ≥ 0.99 falls from 9.4% to 5.6% (71 items). T15 calibration does not get worse.
  - Fix 1 + Fix 2: still 0 T12 commits (best bound about 9% against the 5% target). Coverage on a new person needs more: [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) (pooled decoder) and [P19-06](#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) (per-person input layer). The confirmatory run is [P19-11](#p19-11-t12-confirmatory-run-with-the-frozen-fixes).
- **First step:** a CPU analysis of why T12 failed: calibration, vocabulary or decoder quality. See also [P15-103](#p15-103-explain-the-t12-commit-precision-transfer-failure) (gap 516).
- **Done when:** per-person calibration works with little data, and guard precision is proven on held-out participants (not new seeds).

#### P19-02 Reads more accurately
- **Gap:** 520 of the [open-gap list](open-gaps.md) (added 2026-12-08 by records).
- **Status:** `todo`.
- **Baseline:** Plan A F/12: CER 0.232, WER 0.73.
- **Done when:** one signal type with a language model has a lower end-to-end error than this baseline, in a pre-registered run.

#### P19-03 Teaches itself
- **Gap:** 521 of the [open-gap list](open-gaps.md) (added 2026-12-08 by records).
- **Status:** `todo`.
- **Evidence:** the harm test was vacuous twice (p15-cg and cg2 HV-pre). See [P15-91](#p15-91-commit-guard-under-a-harmful-decoder-that-still-commits).
- **Done when:** a self-teaching run measurably improves accuracy, and a non-vacuous harm test shows that it refuses harmful updates.

#### P19-04 One real path end to end
- **Gap:** 522 of the [open-gap list](open-gaps.md) (added 2026-12-08 by records).
- **Status:** `todo`.
- **Done when:** recorded signal -> decoder -> guard -> typed text is measured end to end on real recordings, not generated data.

#### P19-05 Multi-person decoder and guard for new-person onboarding
- **Gap:** 523 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-01.
- **Status:** `done` (D1 2026-12-13; T15 branch control 2026-12-14). **T15 control (2026-12-14, `432e3b6e`):** label **C-V**, as predicted. Both seeds T-V under amendment 1 ([D-41](decision-queue.md#decided)): seed 2 made 6 commits with 1 wrong of 2,191 phase-C items, seed 3 made 0 commits; the coverage floor (70 commits) was not met. So the guard label G-V shows safety only. It does not show that the guard abstains because T12 is a new person. [Results](../../experiments/2026-12-11-multi-person-decoder/results.md) section 10. Earlier: [Results](../../experiments/2026-12-11-multi-person-decoder/results.md) (`5ce77e19`); scoring output `cf0b4e72` (scorer `9db7fb2d`). The GPU job ran 2026-12-12: pilot from 13:53 (`1e944799`), confirmatory cells 16:09-23:00, 8.8863 GPU h of the 10 h cap. 22 units done, 9 cut in the registered order, no faults. Labels: decoder **M-T**, guard **G-V** (one seed at K = 25 and K = 50). H0 and H1 pass. H2 fails: J-200 beats the compute-matched L-long-200 by only 0.009 PER (criterion 0.02). H3 fails: J-200 PER 0.664 against 0.421 for the person's own full decoder. The guard made 0 commits in every condition: HG1 passes by abstention only; HG2 and HG3 fail. **Pending:** the T15 branch control of P19-11 ([pre-registration](../../experiments/2026-12-11-multi-person-decoder/p19-11-t15-control-preregistration.md), `5193095c`) has no result yet. Its runner is being written. **Earlier, 2026-12-11 (`96d2474b`):** the owner approved [D-36](decision-queue.md#decided) as recommended (Q1 yes: O-full counts as the P19-11 T12 test; Q2 core only, cap 10 GPU h; Q3 yes; Q4 yes). The pre-registration now holds these answers and is re-hashed. The drop-score file `drop_score.json` is built and hashed. The core-only runner (`mpd.py`, `mpdlib.py`, `launch.py`, `config.json`; checkpoints, resume, pause) and its CPU tests are done. A code review ran, and its fixes are applied (no retrain after `final.pt`, non-finite gradients and weights refused, LF hashing, padded decode batches). The queue entry `p19-05-multi-person` exists with `"approved": false`. **Open before the owner's final GPU OK:** [P19-12](#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start) (precondition C5) and [P19-13](#p19-13-p19-05-cpu-scoring-stage) (CPU scoring stage). Also open: [P19-14](#p19-14-p19-05-broken-unit-retry-counter-across-restarts) (retry counter). Earlier, 2026-12-11 ([D-35](decision-queue.md#decided)): the GPU run is approved in principle. The pre-registration is drafted and critiqued (`experiments/2026-12-11-multi-person-decoder/preregistration.md`; not committed, not frozen yet). The revision answers the critique and uses the [P19-06](#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) result: the L arm now also unfreezes the last GRU layer and the output layer; the primary measure is greedy PER; the core runs need about 7.7 GPU h, with a cap of 10 GPU h. **Next:** the owner answers Q1-Q4 ([D-36](decision-queue.md#open)); then the runner and its code review; then the owner's final GPU OK. No GPU job is queued.
- **Review update (2026-12-12).** Independent review passed the aggregate renderer after fixes. Eighteen focused synthetic CPU cases passed. Contradictory seed and comparison outcomes were rejected before report replacement. Actual study results and a study verdict remain pending. [Renderer review](../../experiments/2026-12-11-multi-person-decoder/results/notes-2026-12-12-render-results-review.md)
- **Pilot evidence:** Claude recorded the P19-05 pilot in `1e944799`.
- **Priority:** high.
- **Depends on:** P19-01; [P19-06](#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) (CPU result first); a pre-registration that passes critique; owner approval of the GPU run (a few GPU hours, scan estimate). T12 and T15 replay data (Dryad, CC0).
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 1). Fogg et al. 2026, "A generalizable speech neuroprosthesis", bioRxiv 10.64898/2026.07.23.739430 (not ingested; numbers from the listing only): one transformer trained on six intracortical speech participants beat each person's own model ("over 50% lower relative WER on average"); a fine-tune on fewer than 200 sentences of a held-out user gave WER below 7%. Also [Levin et al.](../sources/levin-cross-brain-transfer.md), [per-person input layer](../concepts/per-person-input-layer.md) and the [T12 analysis](why-the-guard-failed-on-t12.md).
- **Plan:** one decoder on T12 + T15, with a per-person input layer and a shared trunk. Hold out one person. Fine-tune on 25, 50, 100 and 200 sentences of the held-out person. Check whether pooling fixes the T12 guard failure.
- **Done when:** a pre-registered run reports, for each held-out person, WER and the guard result (precision among commits with its one-sided 95% bound, and coverage) at 25 / 50 / 100 / 200 calibration sentences, against a single-person baseline with the same sentences; or numbers say why not.
- **Risk:** only two open participants. A 2-person pool may not show the effect.

#### P19-06 Per-person input layer on the frozen T15 decoder
- **Gap:** 524 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-01.
- **Status:** `done` (2026-12-11, `9cd6fe26`; exploratory, because T12 was seen). [Results](../../experiments/2026-12-11-per-person-input-layer/results.md), [T12 analysis section 10](why-the-guard-failed-on-t12.md#10-per-person-input-layer-on-the-frozen-t15-decoder-2026-12-11-p19-06). A dense 512 × 512 input map on the frozen T15 E2 trunk, fitted on 5% of T12 (480 trials): PER 0.933 → 0.720, WER 0.986 → 0.984. The shuffled-label control gets about half of the PER gain (0.838). The guard gate passes 54 of 1,760 items and no item reaches s_1 ≥ 0.90, so the calibration figures at 0.90 / 0.95 / 0.99 cannot be tested (the guard abstains: safe, 0 coverage). The done-when asks for a report, and the run reports these figures. Next steps (not separate items yet): a data-dose curve; unfreeze the last GRU layer and the output layer (now in the P19-05 L arm); the multi-person trunk ([P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding)).
- **Priority:** high.
- **Depends on:** P19-01; the frozen E2 base decoder (T15); T12 replay (CC0). CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`).
- **Source:** owner decision [D-34](decision-queue.md#decided). [Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md) (p. 10, Fig. 6e: a new person keeps 41–55% of the above-chance score zero-shot; a fine-tune on 5% of that person's data recovers 77–90%). [Per-person input layer](../concepts/per-person-input-layer.md). [T12 analysis](why-the-guard-failed-on-t12.md) sections 8-9.
- **Plan:** freeze the T15 decoder. Fit only a new input layer on 5% of the T12 data. Decode the rest of T12. Check the score calibration and the per-person precision gate again.
- **Done when:** a CPU run reports T12 CER / WER and the calibration figures (ECE; error at s_1 ≥ 0.90, 0.95 and 0.99) with the fitted input layer, against the frozen baseline of section 9b (ECE 0.242) and a shuffled-label control. The result is marked exploratory, because T12 was seen.

#### P19-07 No-brain audit tool and Gaussian-noise control
- **Gap:** 525 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-02.
- **Status:** `in_progress` (2026-12-10). `dfce93cf` (2026-12-10) adds the tool `fidetype audit no-brain` (`src/fidetype/benchmark/no_brain.py`, `docs/no-brain-audit.md`, tests; the cold review passed after fixes). It runs six conditions: real, zeroed, Gaussian noise, phase-randomised, shuffled and context-swapped. It reports CER, WER, BLEU-1, retrieval against chance, guard rates and the language-model-only share. First run ([results](../../experiments/2026-12-10-no-brain-audit/results.md), exploratory): `willett-hw` handwriting decoder, 80 test sentences, three pipelines (greedy, LM beam, LM-readout guard). All three pass: `lm_share` -0.026 / -0.029 / -0.116; no null-condition retrieval interval is above 0.5; the guard withholds on all 240 zeroed, noise and phase items. The hallucination benchmark page links to the audit. 2026-12-12. The Gaussian-noise control in the hallucination benchmark passed final independent review for word overlap and retrieval. The T15 adapter passed synthetic tests and independent review. The measured T15 CPU audit is waiting for a quiet RAM window. [T15 run instructions](../../experiments/2026-12-10-no-brain-audit/t15-run.md). Follow-up from the results page: an LLM-backed pipeline (word- or sentence-level LLM rescorer), where the motivating papers show high no-signal scores. 2026-12-12: the P19-09 step-3 audit shows a length shortcut (`noise` retrieval 0.704); the length-matched null is the new item [P19-16](#p19-16-length-matched-null-in-the-no-brain-audit).
- **Review update (2026-12-12).** The SQLite checkpoint hard-link fix passed synthetic recheck for the database and sidecars in rollback-journal and WAL modes. The measured T15 CPU audit awaits a quiet RAM window. [Checkpoint review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **Review update (2026-12-12).** Bounded-memory T15 mode passed review on generated CPU inputs. All 13 focused rechecks passed, with identical eager and streamed reports on valid inputs. The checkpoint privacy recheck passed. In both rollback-journal and WAL modes, the guard rejected hard links on the database and each journal, WAL and shared-memory sidecar before opening SQLite. All eight outside files kept their original bytes. The generated suite had 14 passes. Eight file-symlink cases skipped because the Windows account lacked the required privilege. The real T15 audit has not launched. Production peak memory remains unmeasured. [Bounded-mode review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-bounded-t15-review.md) [Checkpoint review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **Priority:** high.
- **Depends on:** CPU; the T15 pipeline outputs; the hallucination benchmark (P15-16).
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 2). [Jayalath & Parker Jones](../sources/jayalath-timing-shortcuts.md) (22.0% balanced accuracy on no-brain synthetic signals against 22.3% on real recordings). "The Capacity of Thought", arXiv 2607.12079 (not ingested): a zeroed fMRI input gives near-identical scores. [Noise control](../concepts/noise-control.md) and the [Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md) (Gaussian noise: plausible dialogue while retrieval stays at chance). [E3 hallucination](frontier-e3-hallucination.md), [Brosler](../sources/brosler-speech-gesture.md).
- **Plan:** a CPU tool runs a decoder + language-model pipeline on four inputs: real, zeroed, structure-preserving null and shuffled across trials. It reports the share of the gain (WER and committed words) that the language model alone gives. The hallucination benchmark gets a Gaussian-noise control, scored by word overlap and by retrieval.
- **Done when:** the tool runs on the T15 pipeline with tests and reports the four conditions and the language-model-only share; the hallucination benchmark has a Gaussian-noise control scored by word overlap and retrieval; the cold review passes.

#### P19-08 Label-free self-teaching behind the update gate
- **December 12 batch.** The draft top-1 comparator passed 18 generated checks. It verifies the pinned 70-cell permutation grid and rejects duplicate archive keys before reading members. Ordered historical labels, independent source attestation, prospective registration and the study remain open. The original H2 refusal result still fails.
- **Gap:** 526 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-03.
- **Status:** `in_progress` (2026-12-10). First pre-registered run done: `3f0f0a1b` ([results](../../experiments/2026-12-10-self-teaching-harm/results.md), [summary page](self-teaching-harm-test.md)). CPU replay, 12 T15 sessions x 5 seeds, output-layer update, greedy PER. **Registered label: U** (the gate let measurable harm through). H1 non-vacuity pass: poisoned updates without the gate +0.0225 PER (one-sided 95% lower bound 0.0033). H2 refusal **fail**: the gate refused 60.5% of the added harm (1,827 of 3,021 added phoneme errors; target 90%) and 5 of 15 harmful cells. H3 benefit pass: clean updates behind the gate -0.0052 PER (upper bound -0.00015); 60 / 60 clean updates accepted. Causes: in S9 the harm was inside the 0.02 margin; in S30 the check block disagreed with the evaluation pool. Exploratory: a margin of 0.01 keeps all clean benefit and refuses 0.81 of the harm (still under 0.90). **Next step:** a new pre-registered gate with a tighter margin (for example 0.01) and a larger or pooled check set, plus a wrong-commit endpoint (LM-decoded text through the commit guard), on T15 sessions not used here. The v2 aggregate analysis passed independent review against the unregistered draft on 20 synthetic CPU tests. Four synthetic CPU rechecks resolved both producer findings. The producer verifies all seven session snapshots before fitting and retains training counts and separate local and bank errors for all 70 cells. The draft static policy passed seven synthetic CPU tests and a generated producer integration check. Historical resource identity and T15 study outcomes remain unverified. [Static policy review](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-static-policy-review.md) The original refusal criterion still fails. [Analysis review](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-analysis-review.md) [Producer review](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-producer-review.md)
- **Top-1 aggregate review (2026-12-12).** The frozen top-1 aggregate consistency tool passed independent review with 10 focused tests. Given the supplied scores, gate and independently paired references, the published counts imply 184 right and 34 wrong in [0.90, 0.99). Historical identity, training coverage and ordered training labels remain unverified. [Review receipt](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-verify-top1-review.md).
- **Snapshot comparison (2026-12-12).** Independent review passed for the private M4 snapshot comparator on generated inputs. The preparation writer produced nine content matches across two indices and seven archives. The CLI diagnostic fix passed two subprocess tests and four independent probes. Historical data identity and replay accuracy remain unverified. The v2 study remains unregistered. [Review receipt](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-compare-m4-review.md).
- **Review update (2026-12-12).** Independent review passed for prospective source pinning (ten generated-input and public-metadata checks) and cache preparation (seven generated CPU rechecks). Of 21 manifest entries, five have committed reference digests and one has a reconstructed index digest. The other 15 pin selected snapshot bytes. Historical identity and the archived training top-1 values still need independent evidence. The v2 draft remains unregistered and has no measured T15 outcome. [Source-pin review](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-source-attestation.md) [Preparation review](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md)
- **V2 preparation (2026-12-12).** Input preparation passed independent recheck on seven generated CPU cases. Both findings were resolved: local and shared-bank reference phones are reconciled, and malformed source members produce the expected CLI error before publication. Historical provenance and the unregistered v2 study remain pending. [Preparation recheck](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md)
- **Priority:** high.
- **Depends on:** P15-91 (harm test); the update gate; the T15 replay; a pre-registered harm definition; GPU minutes to hours (queue, pre-registered).
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 3). [CORP](../sources/corp.md) / DietCORP (Feghhi et al., arXiv 2507.02800): a single-step update from several time-masked views with n-gram-LM pseudo-labels. ALIGN (arXiv 2603.18299, not ingested): pseudo-label self-training is brittle under large shift. [E2 self-teaching](frontier-e2-self-teaching.md).
- **Plan:** DietCORP-style pseudo-label updates on the T15 replay, behind the update gate. Inject a pre-registered bad-pseudo-label case (for example, the language model forced to a wrong domain), so that the harm test is not vacuous.
- **Done when:** a pre-registered run shows that (a) the accepted label-free updates improve accuracy, and (b) the gate refuses the injected harmful updates, and the harmful case measurably hurts accuracy when it is not gated (so the test is not vacuous); or numbers say why not.

#### P19-09 Real end-to-end path on silent-speech EMG
- **Gap:** 527 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-04.
- **Status:** `done` (measured) (2026-12-12). **Update 2026-12-12, step 3 done (`618066d6`, `cd0552bd`, `dea7a2d1`; [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md)).** The F1g GPU front end trained under D-37 (2026-12-11 21:12-21:48, 0.589 GPU h of the 5.5 h cap; best epoch 43, dev PER 0.3693). The test split was scored once: test greedy PER **0.3639** against **0.9738** with time-shuffled input (difference 95 % CI lower bound 0.5785); WER **0.6738** (upper bound 0.7016); CER 0.4059. The guard committed 16 of 99 test sentences, **0 exact** (committed-word precision 0.5263). Criteria: C1, C2 and C4 pass; **C3 fails** (`lm_share` 0.458 on `noise`, limit 0.25); C5 reported. Audit verdict `warn` (`lm_share`; `noise` retrieval above chance, 0.704; `contextswap` wrong-commit rate 0.091 > 0.05). This is the first end-to-end text better than empty output on this speaker (one speaker only). The test split is now used. Follow-up items from section 5 of the results: [P19-16](#p19-16-length-matched-null-in-the-no-brain-audit) (length-matched null), [P19-17](#p19-17-word-level-or-phrase-level-commit-on-the-gaddy-path) (word- or phrase-level commit), [P19-18](#p19-18-context-aware-guard-risk) (context-aware guard), [P19-19](#p19-19-stronger-gaddy-front-end-under-a-new-pre-registration) (stronger front end), [P19-20](#p19-20-second-person-or-second-dataset-for-the-emg-path) (second person or dataset). The done-when measurement now exists (WER, committed-word precision, `lm_share` on the published split). Independent review passed for closure of gap 527. [Closure review](../../experiments/2026-12-11-gaddy-emg-path/results/notes-2026-12-12-roadmap-closure-review.md) **Step 3 setup (`961c6430`):** the F1g review findings were fixed (stride-4 padding leak, time padded to 64, checkpoint on each new best, pre-registration hash gate, pause entry), the guard rule was adopted (never commit at risk 1.0), [preregistration-step3.md](../../experiments/2026-12-11-gaddy-emg-path/preregistration-step3.md) was frozen and hashed, and the queue entry `p19-09-gaddy-f1g` was approved under D-37 ([P19-15](#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review), done). **Update 2026-12-11, step 2 done (`830f9475`, [results](../../experiments/2026-12-11-gaddy-emg-path/results.md)), negative.** Pre-registered CPU route on the published test split: test greedy PER 0.7107 against 0.7146 with time-shuffled frames (difference 0.0039, 95 % CI 0.0005-0.0073); WER 1.110; `lm_share` 0.363. The registered guard threshold degenerated to tau = 1.0 (196 of 200 dev items at risk 1.0), so the guard committed 96 of 99 test sentences, 0 of them right. Criteria: C1 pass by a small margin; C2, C3 and C4 fail. **Stall cause (`2b90b503`, [stall check](../../experiments/2026-12-11-gaddy-emg-path/stall-check.md), CPU, train and dev only, not pre-registered):** long recordings in the training batches keep the model on the phoneme-prior plateau; training on recordings of 8 s or less first escapes it (dev PER 0.533 against 0.821 time-shuffled after 10 epochs). The owner approved [D-37](decision-queue.md#decided) (CPU stall check first, done; then about 5 GPU h). The F1g GPU runner (length curriculum, padding fix, checkpoints, cap 5.5 h; 16 tests) and the queue entry `p19-09-gaddy-f1g` are prepared, **not approved**. Open before approval: [P19-15](#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review). Earlier, 2026-12-11 ([D-35](decision-queue.md#decided)): the owner approved the Gaddy download. The download finished and is verified (MD5 `7f97d2182b896652999b1b2d0c69fd7b` matches Zenodo; SHA-256 `1a4b2051...0089` in `references/README.md`). Step 1 is done (`3d106479`): the loader `fidetype.data.gaddy_emg`, tests, the [data card](../entities/gaddy-silent-speech-dataset.md), an inventory, the [plan](../../experiments/2026-12-11-gaddy-emg-path/plan.md) and a 1-epoch CPU sanity run ([results](../../experiments/2026-12-11-gaddy-emg-path/results-sanity.md); dev PER 0.754 against 0.775 time-shuffled and 1.0 zeroed: a pipeline check only, no evidence of decoding yet). **Owner approvals still pending** (GPU and data options in the plan): a larger GPU front end (36-72 GPU h), the B1 back end (1-3 GPU h), an LLM back end, and the LibriSpeech transcripts download. The GPU front end (about 5 GPU h, [D-37](decision-queue.md#decided)) is approved and used.
- **Priority:** high.
- **Depends on:** the Gaddy download (3.92 GB, CC BY 4.0; approved D-35, 2026-12-11); [P19-07](#p19-07-no-brain-audit-tool-and-gaussian-noise-control) (language-model-only share); GPU hours (queue, pre-registered). Related: [P15-55](#p15-55-facial-emg-silent-speech-baseline-on-the-gaddy-and-klein-data) (the same data; parked breadth; it stays parked).
- **Source:** owner decision [D-34](decision-queue.md#decided) (landscape scan 2026-12-10, direction 4). [Gaddy digital voicing](../sources/gaddy-digital-voicing.md), [Gaddy data set](../entities/gaddy-silent-speech-dataset.md), [MONA LISA](../sources/mona-lisa.md) (12.2% on Gaddy silent EMG, different setup). PhonoBridge, arXiv 2610.27678 (not ingested): 24.77% WER on the Gaddy open-vocabulary split, with an LLM back end trained on phoneme strings that carry the front end's error profile.
- **Plan:** an EMG -> phoneme CTC front end; a language-model back end trained with the front end's error profile; the guard on top.
- **Done when:** on real Gaddy recordings, recorded signal -> decoder -> guard -> text is measured end to end on the published split: WER, precision of committed words and the language-model-only share; or numbers say why not. One speaker only: no cross-person claim.

#### P19-10 Frozen UBM front end on SpanishBCBL
- **Gap:** 528 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-02 (also informs P19-01).
- **Status:** `todo`.
- **Priority:** medium.
- **Depends on:** the UBM code (MIT) and weights (CC BY-NC 4.0; the v0.1 weights are not the paper's model); SpanishBCBL (on disk, CC BY-NC 4.0); a pre-registration; GPU (queue). **Research use only:** nothing from this item ships in a product.
- **Source:** owner decision [D-34](decision-queue.md#decided). [Universal Brain Model](../sources/banville2026-universal-brain-model.md), next steps U1 and U2; [SpanishBCBL](../entities/spanishbcbl-dataset.md); [timing-only null](../sources/jayalath-timing-shortcuts.md).
- **Plan:** U1: a frozen UBM front end with our per-key and sentence decoders on top, against our raw-MEG baselines on the same split, with the timing-only null. U2: leave one person out on the 19 unique SpanishBCBL people; fine-tune on k = 0, 5, 10, 20 and 50 sentences of the new person; UBM front end against raw input.
- **Done when:** a pre-registered run reports U1 (CER against the raw-MEG baseline, with the timing-only null) and U2 (the curve against k); or numbers say why not.

#### P19-11 T12 confirmatory run with the frozen fixes
- **Gap:** 529 of the [open-gap list](open-gaps.md) (added 2026-12-10 by records, D-34). Under P19-01.
- **Status:** `done` (2026-12-14). The T12 test is the P19-05 arm O-full: E-O12 = T-V (0 commits, 0 wrong, coverage 0; predicted T-V). The T15 branch control (pre-registered `5193095c`, amendment 1 `dfdc9c48`, result `432e3b6e`) gives **C-V**: the abstention is not shown to be person-specific. The guard is safe but too strict with a frozen decoder that drifts over days. Coverage, not safety, is the open problem. The pre-registration names the next coverage control: a GPU re-run of cg2 FB-U1 seeds 2 and 3 that keeps each session's decoder (about 5.9 GPU h; owner approval needed; not an item yet). Earlier: 2026-12-11 ([D-36](decision-queue.md#decided) Q1 yes): the P19-05 arm O-full counts as the T12 test of this item. Its T15 FB control must be pre-registered before the P19-05 GPU start ([P19-12](#p19-12-p19-11-t15-fb-control-pre-registration-for-the-p19-05-start)). 2026-12-11 ([D-35](decision-queue.md#decided)): wait for the P19-05 results before this run.
- **Priority:** high.
- **Depends on:** a pre-registration that freezes the list in the [T12 analysis](why-the-guard-failed-on-t12.md) section 9d, committed before the run; owner approval (a safety GPU run: it tests a guard claim); about 4 GPU h.
- **Source:** [T12 analysis](why-the-guard-failed-on-t12.md) sections 7-9 (`71c1fe86`).
- **Plan:** retrain the T12 decoder on sessions 1-16. Apply the frozen fixes to sessions 17-24: the score without frames_per_char, the per-person precision gate (CP95 upper ≤ 0.05, ≥ 60 labelled commits, scan or strict chosen before the run) and the exact labelled-item set. Replay the same frozen rule on T15 FB seeds 2 and 3 as a control, with a pre-registered coverage floor.
- **Done when:** the pre-registered run reports precision among commits, coverage and the T-V / T-F / T-P label on phase C of sessions 17-24, with the T15 control. The expected label (T-V unless fixes 3-4 are added) is stated before the run.

#### P19-12 P19-11 T15 FB control pre-registration for the P19-05 start
- **Gap:** 533 of the [open-gap list](open-gaps.md) (added 2026-12-11 by records). Under P19-05 (precondition C5).
- **Status:** `done` (2026-12-12, `5193095c`). [p19-11-t15-control-preregistration.md](../../experiments/2026-12-11-multi-person-decoder/p19-11-t15-control-preregistration.md) and its SHA-256 file pre-register the T15 branch control and its coverage floor before the P19-05 GPU start. Precondition C5 is met. The control run is queue position (a) in the [work order](#work-order-d-39-2026-12-13).
- **Priority:** high. It blocked the owner's final GPU OK for P19-05.
- **Depends on:** [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding), [P19-11](#p19-11-t12-confirmatory-run-with-the-frozen-fixes); D-36 Q1 yes; the T15 FB checkpoints. CPU.
- **Source:** P19-05 runner work (`96d2474b`); [P19-05 pre-registration](../../experiments/2026-12-11-multi-person-decoder/preregistration.md) section 15, C5.
- **Gap text:** C5 needs the P19-11 T15 FB control and its coverage floor pre-registered and committed before the P19-05 GPU start. No such pre-registration exists. The control may need T15 FB checkpoints that were not kept: only the final checkpoint was kept.
- **Done when:** the P19-11 T15 FB control and its coverage floor are pre-registered and committed, and the file says which checkpoints it uses and that they exist on disk; or a dated amendment changes the control so that it needs only kept files.

#### P19-13 P19-05 CPU scoring stage
- **Gap:** 534 of the [open-gap list](open-gaps.md) (added 2026-12-11 by records). Under P19-05.
- **Status:** `done`. The registered CPU scorer passed generated tests and independent review. The study outcome is separate. 4e875484.
- **Review fixes (2026-12-12, `9db7fb2d`).** A second independent scorer review found six low findings. The fixes: HG1 fails on any observed T-F, also when cells are missing; a missing guard route call is a fault; the word-route cache is cleared for each unit; a new test uses the committed budget cut. No pre-registered rule changed. 43 tests pass. The scorer then scored the run (`cf0b4e72`).
- **Earlier evidence:** (2026-12-12). The CPU scorer passed independent scientific review at cda74278/ee5ddb3d. All three findings were resolved. All 18 reviewer cases and 39 focused author tests passed. The scorer is ready for the owner to commit. [Scorer metric map](../../experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).
- **Priority:** high.
- **Depends on:** [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) pre-registration; CPU; an independent code review.
- **Source:** P19-05 runner work (`96d2474b`).
- **Gap text:** the GPU runner is done, but the CPU scoring stage is not written: the word route, the guard replay, the H tests and `results/summary.json`.
- **Done when:** the scoring stage is written with CPU tests on generated outputs; it follows the pre-registered endpoints and hypotheses; an independent code review passes.

#### P19-14 P19-05 broken-unit retry counter across restarts
- **Gap:** 535 of the [open-gap list](open-gaps.md) (added 2026-12-11 by records). Under P19-05.
- **Status:** `todo`.
- **Priority:** medium.
- **Depends on:** [P19-05](#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) runner (`mpd.py`); CPU tests.
- **Source:** P19-05 code review (`96d2474b`).
- **Gap text:** the pre-registration (section 11, "Broken cell") allows one resume from the last checkpoint after a non-finite loss or weight; a second failure fails the cell. The runner does not keep the retry counter across restarts, so a restart can retry a broken unit again.
- **Done when:** the counter is stored with the unit state and survives a restart; a CPU test shows that a second failure after a restart fails the cell.

#### P19-15 P19-09 step-3 pre-registration and GPU runner review
- **Gap:** 536 of the [open-gap list](open-gaps.md) (added 2026-12-11 by records). Under P19-09.
- **Status:** `done` (2026-12-11). All four parts are met. (1) and (2): `961c6430` adopts the guard rule (never commit at risk 1.0; no commit on a floor failure) and freezes [preregistration-step3.md](../../experiments/2026-12-11-gaddy-emg-path/preregistration-step3.md) with its SHA-256 file. (3): an independent review of the GPU code ran; `961c6430` fixes its findings (stride-4 padding leak, time padded to 64, checkpoint on each new best, pre-registration hash gate, pause entry, data-folder check), and the owner's D-37 approval let the queue entry `p19-09-gaddy-f1g` run (2026-12-11 21:12-21:48, 0.589 GPU h). (4): `618066d6` adds the adapter `run_step3.py` (`ModelG` loads F1g `best.pt` into the step-2 CPU route) with 20 CPU tests; an independent adapter review gave "fix first", and its fixes (run-once lock, frozen code hashes) are in the same commit. Result of the run: [P19-09](#p19-09-real-end-to-end-path-on-silent-speech-emg).
- **Priority:** high. It blocks the approval of the queue entry `p19-09-gaddy-f1g`.
- **Depends on:** [P19-09](#p19-09-real-end-to-end-path-on-silent-speech-emg); D-37 (approved 2026-12-11). CPU, text and code review.
- **Source:** [stall check](../../experiments/2026-12-11-gaddy-emg-path/stall-check.md) (`2b90b503`); step-2 [results](../../experiments/2026-12-11-gaddy-emg-path/results.md) section 6.
- **Done when:** (1) the guard rule is fixed in the file: never commit at risk 1.0, and commit nothing if the coverage floor needs risk 1.0; (2) the file is frozen and hashed (`preregistration-step3.md.sha256`); (3) an independent review of the GPU code (`gpu_frontend.py`, `launch_gpu.py`, `config-gpu.json`) passes; (4) a pipeline adapter loads F1g `best.pt` into the step-2 CPU route (B0, guard, test decode, audit), with tests.

#### P19-16 Length-matched null in the no-brain audit
- **Gap:** 537 of the [open-gap list](open-gaps.md) (added 2026-12-12 by records). Under P19-07. Follow-up of P19-09 step 3.
- **Status:** `done`. The length-matched null (`lengthswap`, `eecfeeb2`) and stored-output rescore passed review. The descriptive result preserves the failed C3 verdict. 4e875484.
- **Earlier evidence:** (2026-12-12). Independent reviews passed for the output-length null (47 CPU tests) and the descriptive rescore of 99 stored step-3 test items. The length-null share was 0.3275 and the Gaussian-input share was 0.4577. Their difference of 0.1302 is descriptive only. This second use of the test split cannot establish a causal LM contribution. The registered Gaussian-input C3 criterion (<0.25) still fails. [Implementation review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null-review.md) [Rescore review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md)
- **Priority:** high. C3 of P19-09 step 3 cannot say what it measures until this exists.
- **Depends on:** [P19-07](#p19-07-no-brain-audit-tool-and-gaussian-noise-control) (`fidetype audit no-brain`, `src/fidetype/benchmark/no_brain.py`); the P19-09 step-3 outputs. CPU only.
- **Source:** P19-09 step-3 [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md), section 5, next step 1. `noise` and `timeshuffle` keep the recording length; their retrieval is 0.704 and 0.706 and their char-accuracy shares are 0.458 and 0.413. `zeroed` also keeps the length but gives almost only blanks (share 0.178). The audit flags "noise retrieval is above chance: shortcut through the duration or the context".
- **Gap text:** the audit has no condition that matches the output length without any signal. So `lm_share` mixes the length shortcut and the language-model prior.
- **Done when:** the audit has a length-matched null (random text or language-model text with the length of the real output, no signal), with tests; it reports this null next to `lm_share`; a rerun on stored P19-09 step-3 outputs (no new test decode of the front end) separates the length share from the language-model share; the cold review passes.

#### P19-17 Word-level or phrase-level commit on the Gaddy path
- **Gap:** 538 of the [open-gap list](open-gaps.md) (added 2026-12-12 by records). Under P19-09.
- **Status:** `todo`.
- **Priority:** high.
- **Depends on:** P19-09 step 3 (F1g, B0, guard); the streaming commit in `fidetype.trust`; a new pre-registration; a held-out set that is not the used test split (see [P19-20](#p19-20-second-person-or-second-dataset-for-the-emg-path)), or a disclosed second use of the test split.
- **Source:** P19-09 step-3 [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md), section 5, next step 2. The sentence guard committed 16 of 99 test sentences, 0 exact (1 of 40 on dev); committed-word precision 0.5263. At WER 0.67, a sentence is the wrong commit unit.
- **Done when:** a pre-registered run reports word- or phrase-level commit precision with its one-sided 95 % bound and the coverage on the Gaddy path, against the sentence-level guard; or numbers say why not.

#### P19-18 Context-aware guard risk
- **Gap:** 539 of the [open-gap list](open-gaps.md) (added 2026-12-12 by records). Under P19-09.
- **Status:** `todo`.
- **Priority:** medium.
- **Depends on:** P19-09 step 3; the guard risk in `fidetype.trust`; P19-07 (the `contextswap` condition); a pre-registration.
- **Source:** P19-09 step-3 [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md), section 5, next step 3. With the wrong session affine and normalisation (`contextswap`) the output is almost the real one (CER 0.452 against 0.406), and the guard commits 9 test sentences, all wrong. The wrong-commit rate 0.091 is above the audit limit 0.05.
- **Gap text:** the guard risk does not see a wrong session context.
- **Done when:** the guard risk (or an input-path check) reacts to a wrong session context, with tests; a pre-registered audit run shows a `contextswap` wrong-commit rate at or below 0.05 with no loss of real commits beyond a stated margin; or numbers say why not.

#### P19-19 Stronger Gaddy front end under a new pre-registration
- **Gap:** 540 of the [open-gap list](open-gaps.md) (added 2026-12-12 by records). Under P19-09.
- **Status:** `todo`.
- **Priority:** medium.
- **Depends on:** P19-09 step 3; [P19-16](#p19-16-length-matched-null-in-the-no-brain-audit) (so that C3 is interpretable); a new pre-registration; owner GPU approval (D-37 covered about 5 GPU h for F1g only; the larger front end, 36-72 GPU h, is still an open option in the [plan](../../experiments/2026-12-11-gaddy-emg-path/plan.md)); a held-out set that is not the used test split.
- **Source:** P19-09 step-3 [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md), section 5, next step 4. Test PER 0.3639 is the main limit on WER and on exact sentences.
- **Plan:** options from the results: more data, voiced-to-silent transfer, the F2 raw-EMG model.
- **Done when:** a pre-registered run of a stronger front end reports PER, WER, the guard result and the audit on a clean held-out set; or numbers say why not.

#### P19-20 Second person or second dataset for the EMG path
- **Gap:** 541 of the [open-gap list](open-gaps.md) (added 2026-12-12 by records). Under P19-09 and P19-01.
- **Status:** `todo`.
- **Priority:** high. The Gaddy test split is now used, so a new claim needs a new held-out set or a disclosed second use.
- **Depends on:** P19-09 step 3; a data choice (licence check; an owner OK for any new download); a pre-registration.
- **Source:** P19-09 step-3 [results](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md), section 5, next step 5. Every step-3 number is for one speaker; no cross-person claim is possible.
- **Done when:** the same pipeline (front end, B0, guard, audit) runs pre-registered on a second person or a second dataset, and reports PER, WER, the guard result and the audit; or numbers say why not.

#### P19-21 Preprint 1: signal vs language-model share audit across datasets
- **Gap:** 542 of the [open-gap list](open-gaps.md) (added 2026-12-13 by records, D-39). Showcase target 1.
- **Status:** `in_progress` (plan and pilot stage started 2026-12-15). Work order position (b). Done so far: plan `a346cd99`, owner answers [D-40](decision-queue.md#decided) (`cce705db`), literature check `094d7467` (novelty holds in a narrowed form), adapters for T12, emg2qwerty and SpanishBCBL MEG `8094883b`. Next: update the plan with the narrowed claim, re-review the adapters, run a pilot on non-test items, then freeze the pre-registration.
- **Priority:** high.
- **Depends on:** [P19-07](#p19-07-no-brain-audit-tool-and-gaussian-noise-control) (audit tool), [P19-16](#p19-16-length-matched-null-in-the-no-brain-audit) (length-matched null); a pre-registration first; data on disk (T15, T12, Gaddy, `willett-hw`, SpanishBCBL) and the new perceived-speech data ([Podcast ECoG](../entities/podcast-ecog-dataset.md); [MEG-MASC](../entities/meg-masc-dataset.md) only if [P19-23](#p19-23-optional-meg-masc-subset-download) is approved).
- **Source:** [D-39](decision-queue.md#decided); `references/briefings/2026-12-13-landscape-and-error-signals.md`, `references/briefings/2026-12-13-ubm-datasets-for-niche.md`.
- **Plan:** one pre-registered audit protocol. Run the no-brain audit on implant, MEG, EMG, handwriting and perceived-speech decoders. Report the signal share and the language-model-only share, with the length-matched null. Paper writing is the separate paper track and starts when the experiments are done.
- **Done when:** a frozen pre-registration and the audit results on at least four datasets are committed; or numbers say why not.

#### P19-22 Error/surprise signal pilot on Podcast ECoG
- **Gap:** 543 of the [open-gap list](open-gaps.md) (added 2026-12-13 by records, D-39).
- **Status:** `todo`. Work order position (c).
- **Priority:** high.
- **Depends on:** the [Podcast ECoG](../entities/podcast-ecog-dataset.md) download (OpenNeuro ds005574, CC0, 9 participants, 15.5 GB; owner OK; started 2026-12-13); a pre-registration; CPU.
- **Source:** [error-related potentials](../concepts/error-related-potentials.md), [Goldstein 2022](../sources/goldstein-2022-shared-computational-principles.md), [Zada 2025](../sources/zada-2025-podcast-ecog.md), [Hou](../sources/hou-error-encoding.md); `references/briefings/2026-12-13-landscape-and-error-signals.md`.
- **Plan:** fit a word-level surprise or error read-out on the ECoG response after each word. Compare against a shuffled-word control on held-out words or participants.
- **Done when:** a pre-registered CPU pilot reports whether the signal is decodable above the control; or numbers say why not.

#### P19-23 Optional: MEG-MASC subset download
- **Gap:** 544 of the [open-gap list](open-gaps.md) (added 2026-12-13 by records).
- **Status:** `todo`. Owner decision.
- **Priority:** medium.
- **Depends on:** the owner OK. The 11-subject subset on OSF (`ag3kj`) is about 45.6 GB. The full set is over the 50 GB limit.
- **Source:** [MEG-MASC](../entities/meg-masc-dataset.md); `references/briefings/2026-12-13-ubm-datasets-for-niche.md`.
- **Done when:** the owner decides. If yes: the subset is downloaded, verified and listed in `references/README.md`.

#### P19-24 Wiki: research briefings 2026-12-13 ingested
- **Gap:** 545 of the [open-gap list](open-gaps.md) (added and closed 2026-12-13 by records).
- **Status:** `done` (2026-12-13). Briefings: `references/briefings/2026-12-13-landscape-and-error-signals.md` (`11c2df8d`) and `references/briefings/2026-12-13-ubm-datasets-for-niche.md` (`179cfbd8`). Wiki ingest `b6b98c92`: sources [Goldstein 2022](../sources/goldstein-2022-shared-computational-principles.md), [Goldstein 2025](../sources/goldstein-2025-conversation-embedding.md), [Zada 2025](../sources/zada-2025-podcast-ecog.md), [Kunz 2025](../sources/kunz-2025-inner-speech.md), [Hou](../sources/hou-error-encoding.md) (full text); concept [error-related potentials](../concepts/error-related-potentials.md); entities [Podcast ECoG](../entities/podcast-ecog-dataset.md), [MEG-MASC](../entities/meg-masc-dataset.md), [Nieuwland 2018](../entities/nieuwland-2018-dataset.md).
- **Done when:** the briefings are committed and the wiki pages, index and log are updated.

#### P19-25 Did the user mean it? Intended vs unintended output
- **Gap:** 546 of the [open-gap list](open-gaps.md) (added 2026-12-16; owner: "yes lets add that").
- **Status:** `todo`. Starts after the P19-21 experiments.
- **Priority:** high. Depth lane.
- **Depends on:** [P19-21](#p19-21-preprint-1-signal-vs-language-model-share-audit-across-datasets); a check of public data that has both intended and unintended activity (licence, size, owner OK above 50 GB); a pre-registration.
- **Question:** faithful output has two sides. The language model must not invent words, and the decoder must not send words that the user did not mean to send. The audit covers the first side. This item covers the second.
- **Source:** [Kunz 2025](../sources/kunz-2025-inner-speech.md) (some uninstructed inner speech can be decoded; a motor-intent dimension and a keyword unlock control it); [Brosler 2026](../sources/brosler-speech-gesture.md) (gesture attempts decoded as speech).
- **Related:** [P12-09](#p12-09-guard-for-actions) (confirmation for actions) and [P18-06](#p18-06-commands-and-cursor-under-a-no-false-action-guarantee) (parked; wrong-action bound). Those items are about actions. This item is about text.
- **Plan:** first a short data check. Then measure how often the guard commits text on unintended activity. Then test whether an intent score from the signal lowers that rate.
- **Done when:** a pre-registered run on at least one public dataset reports the rate of unintended commits and the loss of intended commits, with intervals and a null control; or the data check says that no public dataset can answer the question.

### Exit criteria
- P19-01 to P19-04 are done.
- P19-05 to P19-11 are done, or each has a pre-registered result that says why not.
- P19-12 to P19-15 are done.
- P19-16 to P19-20 are done, or each has a pre-registered result that says why not.
- P19-21 and P19-22 are done, or each has a pre-registered result that says why not. P19-23 has an owner decision. P19-24 is done. P19-25 is done, or has a result that says why not.

## P20. Beyond text (added 2026-12-15, starts at the D-39 checkpoint)
**Goal:** take the faithful-decoding yardstick past text. Each new output (image, video, music, state) gets a "truth meter": a measure of how much of the output comes from the brain signal and how much comes from the generator or the language model.

**Source:** owner direction (2026-12-14), recorded with [D-42](decision-queue.md#decided). Not the same as [P12](#p12-beyond-text-intent-and-control-added-2026-11-11) (intent and control outputs of the spec) or [P16](#p16-write-side-emotion-and-memory-exploration-added-2026-11-15-later) (write side exploration). P20 items link to those items where they overlap.

**Start:** at the [D-39](decision-queue.md#decided) checkpoint, after the preprint 1 experiments ([P19-21](#p19-21-preprint-1-signal-vs-language-model-share-audit-across-datasets)). No P20 item starts before that.

**Lanes ([D-42](decision-queue.md#decided)):** depth items (the truth meter, the audits) go to Claude. Breadth items (pages, device plumbing) go to Codex.

| Tier | Needs | Items | Status |
|---|---|---|---|
| 1 | Public data and the GPU | P20-01 to P20-03 | `todo` |
| 2 | One consumer EEG or EMG device (owner spending decision) | P20-04 to P20-07 | `externally_blocked` |
| 3 | Partners (lab, clinic, implant team) | P20-08 to P20-10 | `externally_blocked` |

### Deliverables
| ID | Item | Depends on | Status |
|---|---|---|---|
| **P20-01** | Brain-to-image and brain-to-video with a truth meter | D-39 checkpoint, pre-registration, owner GPU approval | todo |
| **P20-02** | Brain-to-music with a signal vs generator share | D-39 checkpoint, dataset and licence check, pre-registration, owner GPU approval | todo |
| **P20-03** | Live replay page for brain-to-text with a per-word guard | D-39 checkpoint | todo |
| **P20-04** | Live control with one consumer EEG or EMG device | device purchase, [P12-09](#p12-09-guard-for-actions) | **externally blocked** |
| **P20-05** | Own-mood display (opt-in) | device purchase, legal check | **externally blocked** |
| **P20-06** | Two-person "share a state" demo | device purchase (two people), P20-05 | **externally blocked** |
| **P20-07** | Live error-signal demo | device purchase, [P19-22](#p19-22-errorsurprise-signal-pilot-on-podcast-ecog) | **externally blocked** |
| **P20-08** | Memory sharing | partners | **externally blocked** |
| **P20-09** | Stimulation (write side) | partners, [P16-05](#p16-05-real-stimulation-work) | **externally blocked** |
| **P20-10** | Implant daily use | partners | **externally blocked** |

#### P20-01 Brain-to-image and brain-to-video with a truth meter
- **Status:** `todo`. Starts at the D-39 checkpoint. Tier 1.
- **Data:** NSD (fMRI) and [THINGS-EEG2](../entities/things-eeg2-dataset.md). Licence check first.
- **Models:** frozen [UBM](../sources/banville2026-universal-brain-model.md) encoder. The [Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md) only if its code or weights become public (none at ingest).
- **Plan:** decode an image (or a short video) from the brain signal with a frozen encoder and a generator. Run the same output with no brain signal and with a shuffled brain signal. The truth meter is the part of the output quality that the real signal adds above these controls.
- **Done when:** a pre-registered run reports image quality with the real signal and with the no-brain and shuffled controls, and the signal share with a confidence interval; or numbers say why not.

#### P20-02 Brain-to-music with a signal vs generator share
- **Status:** `todo`. Starts at the D-39 checkpoint. Tier 1.
- **Plan:** pick a public music-listening dataset (licence check first). Decode music features or a music clip. Report the signal share against a no-brain control, as in P20-01.
- **Done when:** a pre-registered run reports the decoded quality and the signal share against the controls; or numbers say why not.

#### P20-03 Live replay page for brain-to-text with a per-word guard
- **Status:** `todo`. Starts at the D-39 checkpoint. Tier 1, CPU.
- **Plan:** a page that replays a public brain-to-text recording in real time. Each word shows its guard state (commit, offer or abstain) and its signal share. Reuse the typing page and the replay adapters.
- **Done when:** the page runs offline from one command on a public recording, and a fresh reviewer can read the guard state of each word.

#### P20-04 Live control with one consumer EEG or EMG device
- **Status:** `externally_blocked`. Tier 2. Needs one consumer EEG or EMG device (owner spending decision). Devices connect through LSL or BrainFlow ([decisions 2026-11-29](decision-queue.md#decided)).
- **Done when:** a live control task runs under the no-false-action guard ([P12-09](#p12-09-guard-for-actions)), with a recorded session and the guard result.

#### P20-05 Own-mood display (opt-in)
- **Status:** `externally_blocked`. Tier 2. Needs one consumer device.
- **Rules:** opt-in only. The person sees only their own state. The legal and reputational risk that parked [P16-02](#p16-02-read-side-affect-decoding-on-public-datasets) (D-35) still applies: do a legal check first.
- **Done when:** the display runs on the person's own data, shows its uncertainty, and the legal check is recorded.

#### P20-06 Two-person "share a state" demo
- **Status:** `externally_blocked`. Tier 2. Needs devices for two people, both opt-in.
- **Done when:** one person sees a coarse state of the other, with its uncertainty, in a recorded demo with consent from both.

#### P20-07 Live error-signal demo
- **Status:** `externally_blocked`. Tier 2. Needs one consumer device. Builds on the P19-22 pilot.
- **Done when:** a live demo detects an error response and the decoder flags or takes back a word, with a recorded session and the false-alarm rate.

#### P20-08 Memory sharing
- **Status:** `externally_blocked`. Tier 3. Needs partners. Related: [P16](#p16-write-side-emotion-and-memory-exploration-added-2026-11-15-later).
- **Done when:** a partner study design exists with ethics approval.

#### P20-09 Stimulation (write side)
- **Status:** `externally_blocked`. Tier 3. Needs partners. Related: [P16-05](#p16-05-real-stimulation-work).
- **Done when:** a partner study design exists with ethics approval.

#### P20-10 Implant daily use
- **Status:** `externally_blocked`. Tier 3. Needs partners (an implant team). Related: [P17](#p17-daily-use-product-people-and-privacy-added-2026-11-20-after-the-roadmap).
- **Done when:** a partner runs the guard in daily use and reports the result.

### Exit criteria
- P20-01 to P20-03 are done, or each has a pre-registered result that says why not.
- P20-04 to P20-10 are done or stay `externally_blocked` with a dated reason.

## Sequencing
| Window | First (critical path) | In parallel |
|---|---|---|
| 2026-11-16 → 12-31 | P6 leaderboard; P1 proto + semconv registry; P4 replay adapters (B2T '25, KT-sEMG, Willett) | P9 licence + DCO; P11 decoders; P5 conformal risk control |
| 2027-01 → 02 | P2 Python, TS, Rust 1.0-rc; P1 1.0 RC | P3 collector skeleton; P8 quickstarts; P10 step 2 (Paper 1) |
| 2027-03 → 06 | P3 collector + OS exporter; P8 three-device demo; P7 conformance kit | P2 C core (after 1.0), C#, Kotlin; P4 LSL, BrainFlow, MNE, toolkits; P10 steps 3–4 (user) |
| 2027-07 → 12 | P5 product grade; P7 certification list | P10 steps 5–6; P11 papers; 1.0 Stable when outside reviewers exist; P12 intent profiles and P13 benchmark hub (added 2026-11-11, after the text work) |
| 2028 → 2029-06 (added 2026-11-20) | P17-01 daily-use app; P17-06 on-device learning; P18-04 foundation model | P17-03 protocol, P17-08 hub staging, P17-10 regulatory map; P18-01 / P18-02 wristband; P18-05 languages; P18-06 / P18-07 outputs; P18-08 standards package; externally blocked: P17-02, P17-04, P17-05, P17-09, P17-11, P18-03, P18-09 |

Rules:
- **Replay before hardware.** Every adapter has a replay test before anyone buys a device.
- **Schema before SDKs.** No SDK starts before the proto files exist; the SDKs generate code from them.
- **Demo + benchmark before outreach.** The user posts nothing before step 1 of P10 works.
- **One heavy GPU job at a time** (HANDOFF load limits). Spec, SDK and doc work is CPU-light and runs beside it.

## Risks
| Risk | Effect | Mitigation |
|---|---|---|
| **No adoption** | A spec that only we use is not a standard | Make emitting NTS cheap (10-line recipe); bridge LSL, BIDS, EMMA, HID; benchmark draws submissions; measure adopters, not stars |
| **A big company defines its own format** (for example, a device maker or an OS vendor) | We become a rival format | Bridge to it; never fight; offer NTS as the upstream format with confidence ([spec 9](../../spec/neuraltextstream-v0.1.md#9-relation-to-other-standards)) |
| **Licences** (NC data; unlicensed or copyleft code; vendor SDK terms) | Product weights or code get contaminated | Provenance ledger; own code only; process-separated adapters for copyleft; terms recorded before code |
| **Hardware access** | Real-device adapters stay untested | Dataset replay; BrainFlow synthetic board; loans or purchases (user-owned) |
| **Regulation** (neural-data laws; medical-device rules if we claim patient use) | Legal exposure; blocked pilots | Privacy by default; no medical claims; legal review before pilots (**user-owned**) |
| **Review bandwidth** (agents write 10× more code than one person can read) | Hidden bugs | Machine-checkable exit criteria; conformance kit; CI on every SDK; fresh-agent reviews |
| **Scope creep** | Nothing reaches 1.0 | Critical path above; SDKs 4–6 only after Python, TypeScript and Rust pass the kit |
| **Benchmark disputes** | Credibility loss | Exact configs; required controls; invite reruns ([playbook risks](open-source-playbook.md#risks)) |

## What the user owns
These steps need the user or outside people. They are tracked as `externally_blocked` and never count as late:
- Posting in communities; contacting labs, maintainers and companies.
- arXiv endorsement; peer review.
- Registry accounts and publish tokens (PyPI, crates.io, npm, NuGet, Maven, vcpkg/Conan).
- Hardware purchase or loans; vendor developer agreements.
- Ethics approval, volunteers, user studies.
- Legal review (neural-data laws, licences, patents, trademark).
- Foundation application; a second maintainer.

## Related pages
- [Project plan](project-plan.md) (v0.1: M0–M7)
- [Open-source playbook](open-source-playbook.md) (stages 0–5)
- [Architecture](architecture.md)
- [Direction decision](direction-decision.md)
- [Public datasets](public-datasets.md)
- [Neural input landscape 2026](../sources/neural-input-landscape-2026.md)
- [OpenTelemetry case study](../sources/case-study-opentelemetry.md)
- [LangChain case study](../sources/case-study-langchain.md) (the reason for P14: useful first)
- [Spec v0.1](../../spec/neuraltextstream-v0.1.md)
- [North star](north-star.md) (the reason for P15: frontier first)
- [Open gaps](open-gaps.md) (2026-11-16: known gaps registered as items)
- [Progress dashboard](../progress/index.html) (milestones P1–P18)
- [Apple BCI HID](../entities/apple-bci-hid.md)
- [Diagrams](../diagrams/index.html) (diagram 11: long-term roadmap)
