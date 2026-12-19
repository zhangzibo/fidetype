# Changelog: `fidetype` (Rust crate)

This file lists the changes of the Rust SDK (crate `fidetype`). The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [Semantic Versioning](https://semver.org/) with the 0.x rules in [docs/RELEASING.md](../../docs/RELEASING.md) and the deprecation rule in [docs/versioning.md](../../docs/versioning.md). Spec changes are in [spec/CHANGELOG.md](../../spec/CHANGELOG.md).

## [Unreleased]

## [0.2.0] - 2026-12-19

Second public release (crates.io). In 0.x, pin the minor version: `fidetype = "0.2"`.

Spec support (matrix in spec section 11.7):
- NeuralTextStream v0.1 streams: read, write, check. The default written `spec_version` stays `"0.1"`.
- NTS 1.0 RC5 (draft for public comment; [nts-1.0-rc5.md](https://github.com/zhangzibo/fidetype/blob/main/spec/nts-1.0-rc5.md)): all RC4 rules, plus the commit extent of text trust decisions (the fields `complete`, `n_words_committed` and `n_words_top1`).
- Profiles: `v0.1`, `fep-0001` … `fep-0005` (`fep-0002`, `fep-0004` structural / sans-IO).

Install: `cargo add fidetype`. MSRV 1.81. `no_std` + `alloc` core with `default-features = false`.

### Added
- NTS 1.0 RC5 commit extent: `profiles::fep0001::committed_text` returns the text that a bridge may type for a final text COMMIT (the first `n_words_committed` words of `shown[0]`), or null. `profiles::fep0001::EXTENT_COUNTS` names the two count fields.
- The `trust` module exposes `CommitExtent`, `commit_extent` and `has_invalid_word_count`.
- `trust_core`: on-device trust decisions (`no_std` + `alloc`). `TrustCore::from_json` loads a bundle exported from a calibrated Python guard (`python -m fidetype.trust.core_export`). `decide` returns commit (the whole text or the longest certified word prefix), offer or withhold for one n-best list. It gives the same decisions as the Python `TrustGuard` on 368 golden vectors. Quantised input is supported (`QuantHypothesis`, `decide_quantized`).
- `TrustCore::with_max_commit_words` and `TrustCore::max_commit_words`: a word cap for prefix commits, the same as the Python `TrustGuard.max_commit_words`. The default is no cap.
- `TrustCore::needs_n_frames`.
- Examples `first_stream` (writes a small NTS stream) and `trust_core_bench` (latency per decision).

### Changed
- **Breaking (0.x):** `trust::HandledDecision` has a new field `extent` (`Full` or `Prefix` for final text commits). Code that builds this struct with a literal, or destructures it exhaustively, must add the field. There was no way to add it without a break.
- The `fep0001` validator refuses a wrong-typed `complete`, `n_words_committed` or `n_words_top1` on a text decision, so `trust::DecisionTracker` marks such a decision invalid. These values were accepted in 0.1.0.
- The `acted` lists of `fep0001::consume` and of the text part of `fep0003` and `fep0005` hold only the committed words. A final text COMMIT without a valid word count gives null.
- The `trust_core` loader is strict. It refuses an unknown key, a value of the wrong type, and a bundle whose commit gate is missing, allows a blank commit, or has no maximum guard risk.
- `TrustCore::decide` returns an error when a bundle with a learned commit score gets the wrong frame-count input. Before, the score changed without a warning.
- The public API snapshot covers commit extents in the default and `no_std` builds.

### Fixed
- Intent, control and segment checks match the Python reference again. Before, some armed offers, irreversible commits without a confirmed offer, undo commits without `undo_of`, and control stop latches passed in Rust but failed in Python. A fuzz parity check found these cases.
- Speeds use `hypot`, so large finite components no longer overflow. `segment_end` compares only with the frames of its own segment.
- The word-offer boundary checks build on Rust 1.81.

## [0.1.0] - 2026-11-21

First public release (crates.io). The 0.1.0 development version (M7-07) was never published; this entry includes it.

Spec support (rule SDK-V1; matrix in spec section 11.7):
- NeuralTextStream v0.1 streams: read, write, check. The default written `spec_version` is `"0.1"`.
- NTS 1.0 RC4 (draft): decision `spec_version` and TD-9 (RC1); header `spec_version` (RC2; reads `"1.<minor>"`); RC3 rules (VER-8, GEN-10, TD-F2 `declaration`); RC4 rules (GEN-11 optional field types, MET-3 planned namespaces, TD-4 check `NTS-TD-INPUT`, MET-12 advisory check `NTS-LICENCE-MATCH`).
- Profiles: `v0.1`, `fep-0001` … `fep-0005` (`fep-0002`, `fep-0004` structural / sans-IO).

Install: `cargo add fidetype` (`fidetype = "0.1"`). MSRV 1.81. `no_std` + `alloc` core with `default-features = false`.

### Base (development version, M7-07)
- `no_std` + `alloc` core: parse, check, write, decide. Feature `std` (default): file and stream I/O, the CLI `fidetype-rs` and the example.
- Readers for JSON Lines and NPZ, the v0.1 checks, `trust_decision` rules of FEP-0001 / 0003 / 0005, `DecisionTracker`, NTS 1.0 RC2 header `spec_version` support.
- Conformance runner for v0.1 and fep-0001 … fep-0005.

### Added
- **MET-12 advisory check `NTS-LICENCE-MATCH` (P5-19, NTS 1.0 RC4 amendment 7)** and `checks::no_commercial_id`: `data.research_only = false` with a Creative Commons `NC` id or `LicenseRef-unknown` is a warning, never a reject (same table and warning as Python and TypeScript; vectors V101-V104; 62 checks).
- **Data licence keys (P5-13, NTS 1.0 RC4 amendment 6, FEP-0010).** `DEFINED_KEYS` has `data.licence` (non-empty string) and `data.research_only` (boolean). Vectors V98 (accept), V99, V100 (reject); test count v0.1 100. Same verdicts as Python and TypeScript.
- **TD-14 (P14-20, NTS 1.0 RC4 amendment 5).** `StreamValidator::push` refuses a `trust_decision` event in an input stream (`TD_INPUT_MESSAGE`); after `end` it is ignored. Same as Python and TypeScript; test on `spec/conformance/streaming/td-input.json`; V97 is refused by `io::validate_file_streaming`.
- **LSL-C7 / LSL-C8 (P3-10, amendment 5).** The `fep-0002` runner counts heartbeats (`heartbeats`) and orders equal times frame first. Vectors L36, L37 (37 in all).
- **MET-11 advisory check `NTS-MODALITY-MATCH` (P1-16)** and `checks::MODALITY_NAMESPACES`: a modality key that does not fit `device.modality` is a warning, never a reject (same as Python and TypeScript; vectors V93 … V96). `check_table()` has 60 checks.
- **Levels (P7-02).** The v0.1 consumer summary has `warnings` (sorted ids of the advisory checks that warn) and `level` (highest stream level). `fidetype-rs consume --level core|trust-ready|provenance` rejects a v0.1 stream below that level (for `nts-conform kit --cmd "... --level {level} ..."`). Tests: v0.1 vectors 96, kit v0.1 entries 19, test `modality_match_warning_and_stream_levels`.
- **Conformance kit (P7-01).** Test `conformance_kit` runs the 31 kit files of `spec/conformance/kit/` per profile; `fidetype-rs conformance --vectors spec/conformance/kit` runs them from the CLI (CI job `rust`). Same verdicts as Python and TypeScript. No crate code change.
- **NTS 1.0 RC4, optional field types (GEN-11, gap G-12, FEP-0008).** The validators refuse a wrongly typed optional field: `segment_end.reason`; `hypothesis.t_start`, `t_end`, `revision_of`, `nbest[].spans`; `signal_quality.channels`; `pointer.absent`, `score`, `score_semantics` (null refused); `decision.score` and `score_range` for every semantics (DEC-6); header `vocab_id`, `vocab_version` (`NTS-VOCAB-ID`, new title); `trust_decision.reason`; intent `vocab_id`, `pending_cleared` (INT-T8); control `level` without `radius` (CTL-T8). The latency fields (TIM-4) are checked on every event of registry 12.1, frames included (`constants::TIMING_KEYS`, `TIMED_TYPES`; new public field `RawStream::timed`). Same behaviour as Python and TypeScript (vectors V69-V82, F63-F66, D24-D26, I25, C25, E25-E27).
- `constants::PLANNED_NAMESPACES`: a custom `meta` key in `emg`, `eeg`, `meg`, `fnirs` or `implant` gets the `NTS-NAMESPACE` warning (MET-3, RC4 SC-2).
- Tests: vector counts 82 / 66 / 35 / 51 / 44 / 52 (330).
- **NTS 1.0 RC3, unknown enumeration values (VER-6 … VER-10, FEP-0007).** New helpers `constants::is_newer_minor`, `json::enum_ok`, `json::is_unknown`, `json::newer_minor`. In data whose governing version is a newer minor version (`"1.1"` …), every validator accepts an unknown enumeration string; 0.1 and 1.0 data still refuse it. Comparison rules skip unknown values. Same behaviour as Python and TypeScript (vectors V66-V68, F57-F59, I24, D22, D23, C24, E22-E24).
- `DecisionKind::Unknown` (name `"unknown"`): a valid decision with an unknown `action` or `profile`; never forwarded. `forward` is false for an intent COMMIT with an unknown `risk_class`, `role` or `confirmed_via`, and for a control COMMIT with an unknown `state` (VER-10).
- `profiles::fep0001::is_text_decision`, `profiles::fep0003::unknown_intent_values`.
- `NtsWriter` accepts `vocab: Some(vec![])` (a hypothesis-only or control-only stream, spec HDR-12). `blank_id` must then be `None` (HDR-6). With an empty vocab the writer refuses every frame: `frame_log_probs`, `frame_probs`, `frame_logits` and `event` with `type = "frame"` return a `Usage` error (HDR-12). Same behaviour and messages as the Python and TypeScript writers.
- Tests: the empty-vocab writer stream (same events and key order as Python and TypeScript) and its refusals. Vectors V62-V65 run in the v0.1 suite (65 vectors).
- Packaging for crates.io (P2): `homepage`, `documentation`, `rust-version`, `include` whitelist, docs.rs settings (all features, `docsrs` cfg), `LICENSE` in the crate.

### Changed
- **New core check `NTS-TD-INPUT` (TD-4; NTS 1.0 RC4 amendment 4, roadmap P14-17).** `validate` and the file reader read a `trust_decision` line in a JSON Lines input stream as an unknown event type and ignored it. Now they reject the stream (a decision log is a separate file). `RawStream::td_lines` lists the lines. Vector V97; same check as the Python and TypeScript SDKs.
- **Breaking (0.x):** `validate_intent_declaration`, `validate_intent_event`, `validate_feedback_event`, `validate_control_declaration`, `validate_control_event` and `validate_enable_event` take a `lenient: bool` argument (VER-8). Pass `false` for the RC2 behaviour.
- **GEN-10 (RC3):** `Value::is_int` is false for a value above 2^53 - 1 in magnitude (`constants::MAX_JSON_INT`). Before, such values were accepted. Vectors F60, F61, W44.
- **TD-F2 (RC3):** a `trust_decision` whose `declaration` is not an object is refused (vector F62).
- **PRF-4 (RC3):** the text "acted" lists and `committed_text` use only decisions with `profile` absent or `"text"`. `moving_ticks` lists only COMMITs with a known moving state; after a control decision with an unknown state the control counts as not engaged (CTL-S7, vector E24).
- Tests: vector counts 68 / 62 / 35 / 47 / 44 / 48 (304). V66 (1.1, unknown `vocab_type`) is refused by the streaming header check, which is the trust-layer check (VER-10 allows a stop).
- `extra_header` must not hold a key that the writer sets itself (`writer::HEADER_KEYS`). Before, it could overwrite them and so skip the checks.
- `SDK_VERSION` comes from `CARGO_PKG_VERSION`, so `Cargo.toml` is the one source of the version.
- `publish = false` is removed. Publishing is still a maintainer decision (see docs/RELEASING.md).
