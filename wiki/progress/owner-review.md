---
title: Historical — Owner review of fourteen local roadmap items
type: overview
tags: [progress, review]
sources: []
updated: 2026-12-12
---

# Historical — Owner review of fourteen local roadmap items

The owner integrated the SDK and Collector (7e78b939), experiments and papers (4e875484), and benchmark, site, CI and docs (3042b6eb). The parent includes the reviewed wiki sources and frontier indexes with these records. Thirteen of the fourteen reviewed tasks meet their local criteria. P1-22 stays in progress through the Dec 15 objection window. The tracker now has 48 in progress and zero ready flags. The receipts and path lists below describe the pre-integration checkout.

At `1e944799`, 14 of 61 in-progress tasks awaited an owner commit at the time of review. This handoff maps the [tracker](tracker.json) and [session receipts](../../HANDOFF.md) to repository paths. Review findings apply to the versions named in the receipts. Several contributors share this checkout. Compare the working hunks with their review receipts before selecting changes.

## Review order and shared files

- Review **P5-60 and P19-16 before or with P15-12**. The P6-15 timing report and P19-07 Gaussian control also supply dependencies. Include their listed pieces without treating either whole task as ready.
- Coordinate **P14-08 and P15-12** at `wiki/overview.md`. The pretrained anchors and frontier indexes have separate criteria. The P15-12 dependency list and publication links also change `wiki/questions/north-star.md`.
- **P3-01 and P3-02.** The shared-guide recheck reconciled `docs/collector.md` (`7298d030bc1e`) and `spec/feps/0006-collector.md` (`45d254fdf4b9`) with config `4aad0ebed209` and service `ec6f2690bc86`. The examples parse, component names match the schema and local links resolve. The guide includes P3-03 editor-host limits. Coordinate these shared files at commit time.
- **P19-16 and P19-13.** The integrated output-length implementation at 7d7634b8122d passed 22 generated CPU tests and matched the prior reviewed reports in all 16 independent comparisons. The descriptive rescore and failed C3 verdict stand. [Integration review](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-length-integration-review.md). The P19-13 scorer guide (`9ae188685941`) now identifies the paired one-sided bootstrap limits. Its P19-05 post-run instructions passed seven generated handoff checks.
- Shared progress records contain many other sessions. The paths below identify review scope. For each row, **modified** and **new** describe current Git status; **existing** identifies a checked-in dependency. All paths are relative to the repository root.

## M3-03 | Paper 1 related work

**Modified:** [outline, section 6 and G10](../../papers/paper1/outline.md#6-related-work-map). **New source pages:** [Huang et al. 2025](../sources/huang-co-control-brain-to-text.md), [Kim et al. 2025](../sources/kim-selective-eeg-speech.md), [Cai et al. 2024](../sources/cai-speakfaster-eye-gaze.md), [Ernez et al. 2023](../sources/ernez-conformal-asr.md), [Huang et al., RAS 2026](../sources/huang-ras-asr.md). **Existing dependency:** [Damri and Laufer-Goldshtein](../sources/damri-risk-controlled-asr.md). Guo and Geifman remain background reading gaps. The [original criterion](../questions/project-plan.md) is met locally.

## P1-22 | FEP-0011 status

D-28/D-35 accepted the optional SDK convention at Development stability on Dec 11. Only the status alignment is marked ready. Check objections after Dec 15 before closing gap 398. The host still showed Draft at this revision.

- **Status documents** Modified `spec/feps/` [0011-local-text-corrections.md](../../spec/feps/0011-local-text-corrections.md), [README.md](../../spec/feps/README.md).
- **Related P1-01 SDK implementation, separately reviewed on generated inputs** New [docs/local-corrections.md](../../docs/local-corrections.md), [src/fidetype/local_corrections.py](../../src/fidetype/local_corrections.py), [tests/test_local_corrections.py](../../tests/test_local_corrections.py), [sdk/typescript/src/local-corrections.ts](../../sdk/typescript/src/local-corrections.ts), [sdk/typescript/test/local-corrections.test.mjs](../../sdk/typescript/test/local-corrections.test.mjs). Modified [sdk/typescript/README.md](../../sdk/typescript/README.md), `sdk/typescript/src/` [index.ts](../../sdk/typescript/src/index.ts), [node.ts](../../sdk/typescript/src/node.ts), [json.ts](../../sdk/typescript/src/json.ts), [sdk/typescript/test/core.test.mjs](../../sdk/typescript/test/core.test.mjs).
- **Shared P3-03 exports.** The integration recheck passed with [index.ts](../../sdk/typescript/src/index.ts) at `03d29fc1e13f` and [trust.ts](../../sdk/typescript/src/trust.ts) at `dc95f11b342d`. Both public entries rebuilt and all ten explicit correction tests passed. Coordinate the shared README and entry-point hunks with the [forwarding tests](../../sdk/typescript/test/text-to-forward.test.mjs), [replay example](../../sdk/typescript/examples/replay-decisions.mjs) and [browser example](../../examples/ws-browser/index.html). The ready scope above still covers the status documents.

## P2-03 | Rust SDK and browser WASM build

Ready for owner commit. Windows GNU native Rust and browser WASM both built offline in debug mode. All 33 source and manifest/lock inputs matched the checkout. Independent headless Edge replay passed all six native/browser report comparisons and both file-picker tests. Hosted release-profile WASM and updated full-kit CI on Linux, Windows and macOS remain unverified. The comparison used two public fixtures at core, trust-ready and provenance levels. The read-only Ubuntu parity workflow passed static review.

- **Working changes** [sdk/rust/src/trust_core/words.rs](../../sdk/rust/src/trust_core/words.rs), [sdk/rust/tests/vectors.rs](../../sdk/rust/tests/vectors.rs), [sdk/rust/CHANGELOG.md](../../sdk/rust/CHANGELOG.md), [tools/api_snapshot/rust.json](../../tools/api_snapshot/rust.json), [sdk/wasm/README.md](../../sdk/wasm/README.md), [.github/workflows/wasm-parity.yml](../../.github/workflows/wasm-parity.yml).
- **Existing build and test dependencies** [sdk/rust/Cargo.toml](../../sdk/rust/Cargo.toml), [sdk/rust/Cargo.lock](../../sdk/rust/Cargo.lock), [sdk/wasm/Cargo.toml](../../sdk/wasm/Cargo.toml), [sdk/wasm/Cargo.lock](../../sdk/wasm/Cargo.lock), [sdk/wasm/test-browser.mjs](../../sdk/wasm/test-browser.mjs).
- **Local receipts** `p203-owner-commit-review-64b1b807-c39b-4292-b169-9411fcb88245.md` and `p203-local-1797131771387/receipt.md`.

## P2-28 | Checkpoint intervals

Seven local CPU checks covered fresh-process resume and compatibility with the original stable-head checkpoint. New runs default to ten minutes. Legacy stable-head attempts and the final ten minutes use two. The interval report lists the registered exceptions.

- **Stable-head and interval report** Modified `experiments/2026-12-08-willett-stable-head/` [runner.py](../../experiments/2026-12-08-willett-stable-head/runner.py), [test_runner.py](../../experiments/2026-12-08-willett-stable-head/test_runner.py). New [experiments/2026-11-28-training-speed-bench/checkpoint-intervals.md](../../experiments/2026-11-28-training-speed-bench/checkpoint-intervals.md).
- **Existing library implementation and checks** Existing `src/fidetype/decoders/` [train.py](../../src/fidetype/decoders/train.py), [train_sentence.py](../../src/fidetype/decoders/train_sentence.py), `tests/` [test_decoders.py](../../tests/test_decoders.py), [test_sentence_context_decoder.py](../../tests/test_sentence_context_decoder.py).

## P3-01 | Collector receivers

39 receiver tests passed. Wiring passed 106 tests with four optional skips. The review used generated inputs. Hardware and hosted CI remain unverified. Review the receiver and fan-out portions of the shared Collector files with P3-02.

- **Receivers and CLI** New `src/fidetype/collector/` [device_receiver.py](../../src/fidetype/collector/device_receiver.py), [grpc_receiver.py](../../src/fidetype/collector/grpc_receiver.py). Modified `src/fidetype/collector/` [__main__.py](../../src/fidetype/collector/__main__.py), [config.py](../../src/fidetype/collector/config.py), [service.py](../../src/fidetype/collector/service.py), [__init__.py](../../src/fidetype/collector/__init__.py).
- **Checks** New `tests/` [test_collector_device_receiver.py](../../tests/test_collector_device_receiver.py), [test_collector_device_pipeline.py](../../tests/test_collector_device_pipeline.py), [test_collector_fanout.py](../../tests/test_collector_fanout.py), [test_collector_grpc.py](../../tests/test_collector_grpc.py), [test_collector_grpc_cli.py](../../tests/test_collector_grpc_cli.py), [test_contrib_openbci_receiver.py](../../tests/test_contrib_openbci_receiver.py).
- **Contrib and guidance** New `contrib/` [README.md](../../contrib/README.md), [openbci_packet_receiver.py](../../contrib/openbci_packet_receiver.py), [packet-quality.toml](../../contrib/packet-quality.toml). Modified [sdk/grpc/README.md](../../sdk/grpc/README.md), [docs/collector.md](../../docs/collector.md), [spec/feps/0006-collector.md](../../spec/feps/0006-collector.md).
- **Existing gRPC dependencies** Existing `sdk/grpc/` [replay.proto](../../sdk/grpc/replay.proto), [generate.py](../../sdk/grpc/generate.py).

## P3-02 | Collector processors and corrections

Local reviews cover privacy, provenance, offer ordering and per-user calibration. Six final isolation tests passed. The receipt covers the bound correction channel. Exporter and transport changes share this area.

- **Processor and wiring** Modified `src/fidetype/collector/` [processors.py](../../src/fidetype/collector/processors.py), [__main__.py](../../src/fidetype/collector/__main__.py), [config.py](../../src/fidetype/collector/config.py), [service.py](../../src/fidetype/collector/service.py), [src/fidetype/trust/privacy.py](../../src/fidetype/trust/privacy.py), [docs/collector.md](../../docs/collector.md), [spec/feps/0006-collector.md](../../spec/feps/0006-collector.md), [src/fidetype/collector/__init__.py](../../src/fidetype/collector/__init__.py). New `src/fidetype/collector/` [calibration.py](../../src/fidetype/collector/calibration.py), [lm_rescore.py](../../src/fidetype/collector/lm_rescore.py), [provenance.py](../../src/fidetype/collector/provenance.py).
- **Checks** New `tests/` [test_collector_calibration.py](../../tests/test_collector_calibration.py), [test_collector_lm_rescore.py](../../tests/test_collector_lm_rescore.py), [test_collector_provenance.py](../../tests/test_collector_provenance.py), [test_collector_correction_channel.py](../../tests/test_collector_correction_channel.py). Modified [tests/test_trust_lineage_privacy.py](../../tests/test_trust_lineage_privacy.py).
- **Reviews** New [experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md](../../experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md), [experiments/2026-12-07-offer-provider/results/notes-2026-12-12-collector-lm-rescore-review.md](../../experiments/2026-12-07-offer-provider/results/notes-2026-12-12-collector-lm-rescore-review.md).

## P4-25 | CSV edge spaces

Local review verified the 152-record replay, including one leading and one trailing space, alongside the earlier 32-row scored OCR replay in `49d3d7bb`. The report and verifier are sufficient for review without the source CSV.

- **Evidence** New `experiments/2026-12-12-p4-25-edge-spaces/` [verify.py](../../experiments/2026-12-12-p4-25-edge-spaces/verify.py), [results.md](../../experiments/2026-12-12-p4-25-edge-spaces/results.md), [notes-2026-12-12-review.md](../../experiments/2026-12-12-p4-25-edge-spaces/notes-2026-12-12-review.md).

## P5-60 | Gated non-target replay

Registration `867b9e2` covers this release and 900 paired synthetic segments. The gate retained 287/300 other-modality offers. Real-activity interruption rates remain unmeasured. All four paths are P15-12 dependencies.

- **Registered replay and aggregates** New `experiments/2026-12-07-p5-60-gated-nontarget/` [replay_registered.py](../../experiments/2026-12-07-p5-60-gated-nontarget/replay_registered.py), [results.json](../../experiments/2026-12-07-p5-60-gated-nontarget/results.json), [results.md](../../experiments/2026-12-07-p5-60-gated-nontarget/results.md), [notes-2026-12-12-replay-review.md](../../experiments/2026-12-07-p5-60-gated-nontarget/notes-2026-12-12-replay-review.md).

## P5-62 | Guard-owned offer finalizer

Ready for owner commit. All six criteria passed independent review on the finalizer snapshot. The guard binds each offer to its issuing configuration and checks the proposed display order after ranking. Revocation preserves redaction and the original action. All 20 focused generated CPU checks passed. Provider efficacy in deployment remains unmeasured. The design review preceded implementation (`2b3e254`). The local and hosted adapters are in `81e9aa6`. The review retained the generated Collector CLI evidence from P3-02. [Finalizer review](../../experiments/2026-12-07-offer-provider/results/notes-2026-12-12-guard-finalizer-review.md).

- Modified [src/fidetype/trust/dropin.py](../../src/fidetype/trust/dropin.py), reviewed blob `1672169793f2`.
- Modified [src/fidetype/trust/offer_provider.py](../../src/fidetype/trust/offer_provider.py), reviewed blob `52f8064fd6c6`.
- Modified [tests/test_offer_provider.py](../../tests/test_offer_provider.py), reviewed blob `af27548463e3`.
- Modified [docs/offer-ranking.md](../../docs/offer-ranking.md), reviewed blob `6974d40de423`.

## P13-10 | Hub replay

All five criteria passed locally or were already committed. Eighteen focused tests passed. File, LSL and WebSocket decisions agreed. The replay CLI reproduced the published T15 always-commit card byte for byte (11,295 bytes, 816 units). Registry coverage for seven tracks is in `0ffedd44`.

- **Hub and tests** Modified [src/fidetype/benchmark/hub/cli.py](../../src/fidetype/benchmark/hub/cli.py), [docs/hub-design.md](../../docs/hub-design.md). New `src/fidetype/benchmark/hub/` [replay.py](../../src/fidetype/benchmark/hub/replay.py), [card_replay.py](../../src/fidetype/benchmark/hub/card_replay.py), `tests/` [test_hub_card_replay.py](../../tests/test_hub_card_replay.py), [test_hub_replay.py](../../tests/test_hub_replay.py), [test_hub_transport_parity.py](../../tests/test_hub_transport_parity.py).
- **Published comparison target** Existing [benchmark/results/v0.2/b2t25-t15__published__always-commit.json](../../benchmark/results/v0.2/b2t25-t15__published__always-commit.json).
- **Existing adapter dependencies** `src/fidetype/adapters/` [spanishbcbl_meg.py](../../src/fidetype/adapters/spanishbcbl_meg.py), [toronto_semg.py](../../src/fidetype/adapters/toronto_semg.py), [b2t25.py](../../src/fidetype/adapters/b2t25.py).

## P14-08 | Pretrained result links

The overview has eight verified local anchors. The seven manifests already point to the result sections. Review the pretrained-results hunk of the overview alongside P15-12. Existing result documentation dates to `19ed2b6`.

- **Overview and target** Modified [wiki/overview.md](../../wiki/overview.md). Existing [docs/pretrained-results.md](../../docs/pretrained-results.md).
- **Manifest references** Existing `src/fidetype/pretrained/manifests/` [t15-m4-13.json](../../src/fidetype/pretrained/manifests/t15-m4-13.json), [t12-v2.json](../../src/fidetype/pretrained/manifests/t12-v2.json), [willett-hw.json](../../src/fidetype/pretrained/manifests/willett-hw.json), [willett-hw-v2.json](../../src/fidetype/pretrained/manifests/willett-hw-v2.json), [emg2qwerty-p11-01.json](../../src/fidetype/pretrained/manifests/emg2qwerty-p11-01.json), [kt-semg-lda.json](../../src/fidetype/pretrained/manifests/kt-semg-lda.json), [toronto-semg-cnn.json](../../src/fidetype/pretrained/manifests/toronto-semg-cnn.json).

## P15-12 | Frontier publication indexes

Both local index findings passed recheck. Include the 22 dependencies before or with the two indexes. These comprise four P5-60 files above, six P19-16 implementation/rescore files below, and the twelve files listed here. Hosted publication and link verification remain pending. The completed FBX power study is synthetic planning evidence. The availability of 745 eligible real-session items remains unverified.

- **Indexes** Modified [wiki/overview.md](../../wiki/overview.md), [wiki/questions/north-star.md](../../wiki/questions/north-star.md).
- **Three revised frontier pages** Modified `wiki/questions/` [frontier-decoder-quality.md](../../wiki/questions/frontier-decoder-quality.md), [frontier-e2-self-teaching.md](../../wiki/questions/frontier-e2-self-teaching.md), [frontier-e3-hallucination.md](../../wiki/questions/frontier-e3-hallucination.md).
- **Five timing-study dependencies** New `experiments/2026-12-07-p6-15-timing-only/` [observations-2026-12-12.md](../../experiments/2026-12-07-p6-15-timing-only/observations-2026-12-12.md), [emg2qwerty-timing-2026-12-12.json](../../experiments/2026-12-07-p6-15-timing-only/emg2qwerty-timing-2026-12-12.json), [emg2qwerty-guard-timing-2026-12-12.json](../../experiments/2026-12-07-p6-15-timing-only/emg2qwerty-guard-timing-2026-12-12.json), [bigp3bci-timing-2026-12-12.json](../../experiments/2026-12-07-p6-15-timing-only/bigp3bci-timing-2026-12-12.json), [review-2026-12-12-observations.md](../../experiments/2026-12-07-p6-15-timing-only/review-2026-12-12-observations.md).
- **Four Gaussian-control dependencies** Modified [docs/hallucination-benchmark.md](../../docs/hallucination-benchmark.md), [src/fidetype/benchmark/hallucination.py](../../src/fidetype/benchmark/hallucination.py). New [tests/test_hallucination_gaussian.py](../../tests/test_hallucination_gaussian.py), [experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-gaussian-control-review.md](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-gaussian-control-review.md).
- **Existing FBX link target** Existing [experiments/2026-12-07-p15-59-fbx-power/results.md](../../experiments/2026-12-07-p15-59-fbx-power/results.md).

## P19-13 | CPU scorer

Current scorer and test match reviewed blobs `cda74278` and `ee5ddb3d`. Eighteen independent cases and 39 author tests passed on generated outputs. The reconciled metric map covers the scorer and post-run instructions. The separate results renderer belongs to P19-05. A measured study verdict is pending.

- **Scorer, tests and evidence** New `experiments/2026-12-11-multi-person-decoder/` [score.py](../../experiments/2026-12-11-multi-person-decoder/score.py), [test_score.py](../../experiments/2026-12-11-multi-person-decoder/test_score.py), `experiments/2026-12-11-multi-person-decoder/results/` [notes-2026-12-12-score-cold-review.md](../../experiments/2026-12-11-multi-person-decoder/results/notes-2026-12-12-score-cold-review.md), [scorer-metric-map.md](../../experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).

## P19-16 | Output-length null

47 original implementation checks and the integrated audit recheck passed. The descriptive rescore reused 99 stored test items. Length-null share 0.3275 versus Gaussian-input share 0.4577 gives a difference of 0.1302. C3 still fails. The comparison does not establish causal LM contribution.

- **Six files required by P15-12** Modified [src/fidetype/benchmark/no_brain.py](../../src/fidetype/benchmark/no_brain.py), [docs/no-brain-audit.md](../../docs/no-brain-audit.md). New [tests/test_no_brain_output_length.py](../../tests/test_no_brain_output_length.py), `experiments/2026-12-10-no-brain-audit/` [rescore_step3.py](../../experiments/2026-12-10-no-brain-audit/rescore_step3.py), [step3-rescore.md](../../experiments/2026-12-10-no-brain-audit/step3-rescore.md), [experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md).
- **Additional implementation evidence** New `experiments/2026-12-10-no-brain-audit/results/` [notes-2026-12-12-output-length-null.md](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null.md), [notes-2026-12-12-output-length-null-review.md](../../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null-review.md).
