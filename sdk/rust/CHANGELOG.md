# Changelog: `fidetype` (Rust crate)

This file lists the changes of the Rust SDK (crate `fidetype`). The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [Semantic Versioning](https://semver.org/) with the 0.x rules in [docs/RELEASING.md](../../docs/RELEASING.md) and the deprecation rule in [docs/versioning.md](../../docs/versioning.md). Spec changes are in [spec/CHANGELOG.md](../../spec/CHANGELOG.md).

## [Unreleased]

### Added
- NTS 1.0 RC5 commit extent: `profiles::fep0001::committed_text` returns the text a bridge may type for a final text COMMIT (the first `n_words_committed` words of `shown[0]`, or null), and `profiles::fep0001::EXTENT_COUNTS` names the two count fields. The `fep0001` validator refuses a wrong-typed `complete`, `n_words_committed` or `n_words_top1` on a text decision, so `trust::DecisionTracker` marks such a decision invalid. The `acted` lists of `fep0001::consume` and the text part of `fep0003` and `fep0005` follow the new rule: a final text COMMIT without a valid count gives null.
- `trust::HandledDecision::extent` reports `Full` or `Prefix` for final text commits. The `trust` module exposes `CommitExtent`, `commit_extent` and `has_invalid_word_count`. Downstream struct literals and exhaustive destructuring must account for the added field.
- `trust_core`: on-device trust decisions (`no_std` + `alloc`). `TrustCore::from_json` loads a `fidetype.trust-core/0.1` bundle (exported from a calibrated Python guard by `python -m fidetype.trust.core_export`); `decide` returns commit (whole text or longest certified word prefix), offer or withhold for one n-best list, equal to `TrustGuard.decide` on the 368 golden vectors in `tests/trust_core/` (numbers within 1e-12). Quantised input: `QuantHypothesis`, `decide_quantized`, `quantize_score`, `quantize_conf`.
- Example `trust_core_bench` (latency per decision).
- Example `first_stream`: writes a two-frame generated NTS stream with `writer::to_jsonl`.
- `TrustCore::needs_n_frames`.
- `TrustCore::with_max_commit_words(Option<usize>)` and `TrustCore::max_commit_words()`: a word cap for the commits of a prefix bundle (`Some(1)`: the first word only), equal to the Python `TrustGuard.max_commit_words`. Golden vectors `tests/trust_core/*-cap1.json`. Default `None`: no change. `Some(0)` or a bundle without a prefix score is an error.

### Changed
- The public API snapshot now covers commit extents in both the default and `no_std` builds. The word-offer boundary checks use portable absolute values on Rust 1.81.
- `trust_core` loader is strict: it refuses an unknown key at any level (also inside nested objects), a value of the wrong type (for example `"use_guard": "false"`), and a bundle without a commit gate, or with a gate that allows a blank commit (`min_chars` 0) or has no `max_guard_risk`. Before, such a bundle loaded and could commit a blank text at guard risk 1.
- `TrustCore::decide` returns an error when a logits bundle with a learned commit score gets no `n_frames` (or an n-best bundle with a learned score gets one). Before, the score silently changed.
- **Fixed: intent, control and segment checks match the Python reference again.** An armed OFFER (`confirm_required: true`) below its threshold is refused (INT-S3). An irreversible COMMIT must confirm an armed OFFER of the same intent in the unit just before it (INT-S4). An undo COMMIT needs `undo_of` (INT-S5). A 1.x decision has no threshold tolerance, and its feedback COMMIT needs a null `p_top1`. A control stop latch keeps the highest stop engagement across a re-engagement (CTL-S5, CTL-S7). The full-authority speed check (rule 6) also applies when `raw` is zero. Speeds use `hypot`, so large finite components no longer give an overflow error. `segment_end` compares only with the frames of its own segment (SEG-4). Found by the fuzz parity check.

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
