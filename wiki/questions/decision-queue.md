---
title: Decision queue (key decisions for the user)
type: question
tags: [planning, process, decisions, internal]
sources: []
updated: 2026-12-08
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Decision queue

The [autonomous work cycle](autonomous-cycle.md) puts each key decision here. The work that does not depend on a decision continues. When the user answers, the records pass sets the status to `decided` (with the answer and date) and moves the row to [Decided](#decided).

Status values: `open` (waits for the user), `waiting` (waits for a precondition before the user is asked), `decided`.

**Last decision day:** 2026-12-05. The owner approved the D-24 scoring rules. The D-23 core scope and 15-hour admission cap still apply.

## Open

**D-28. Local text-correction proposal (open, 2026-12-08).** Draft FEP-0011 describes sharing a correction locally for a delivered full final text commit after explicit permission. Option A is to accept the convention at Development stability so that SDK implementation and conformance work may proceed. Option B is to reject a shared event and keep text corrections in application-specific local files. Option A is recommended for SDK interoperability. Both keep the RC4 prohibition on free text in intent feedback and preserve existing decoder and decision formats. The owner decides the disposition. [Draft and privacy rules](../../spec/feps/0011-local-text-corrections.md)

**D-27. P15-48 private split preparation (open, 2026-12-08).** The CPU smoke requires a trusted private rule-5 split and a source-bound tune-only label projection. Both files were absent. Choose one route.

1. Supply an existing trusted pair from the registered source revision in the canonical private study folder. The smoke operator validates both files and reports only tune trial and frame counts. Prefer this route if the pair is available.
2. Explicitly designate a separate isolated CPU preparer to run the registered split writer. Permit read-only access to the canonical source session roster, archive file stamps, train and val_select counts and known-label masks, and programmatic parsing of the mixed text metadata required by that writer. Only known train text and val_select group membership may contribute to rule 5. Forbid use or disclosure of val_eval/test values, neural features, phoneme targets, checkpoint inference, fit or scoring in this role. Permit only private `derived/t15-calho/split.json` (rule, tune/calibration/held key lists) and `tune-labels.json` (tune references and source/split bindings). The smoke operator receives only this pair. Keep split-writer output private and withhold validation/calibration labels, performance, diagnostics and feedback from the smoke operator.

Pending the decision, leave the mixed file unopened. The registered procedure and the earlier label-only crossing audit assign no new access to the smoke operator. [Plan, split and output order](../../experiments/2026-11-23-t15-calibration-holdout/plan.md#order-and-outputs) / [amended split, rule 5](../../experiments/2026-11-23-t15-calibration-holdout/amendment-1.md#the-change) / [local admission](../../experiments/2026-11-23-t15-calibration-holdout/amendment-2.md).

**D-26 ? Score-drift detector default (open, 2026-12-08).** The fixed split allocates 90% of the false-alarm budget to the mean detector and 10% to the spread-aware detector. It passed P5-12 on generated scores. The owner can retain the mean-only default (`spread=False`) or authorize integration of the fixed split as the default with a changelog entry. The existing `spread=True` option uses equal weights. Recommendation: retain the current default for field users while considering the generated comparison and its scope. [Registered results](../../experiments/spread-aware-drift/results.md)

**Decided, but waiting for the owner (update 2026-12-03, records R-70; R-71):**
- D-01 (release 0.2.0): [release PR #2](https://github.com/zhangzibo/fidetype/pull/2) has conflicts with `main` as of 2026-12-05. Resolve the conflicts and rerun CI on the release commit. The owner sets up trusted publishing on npm and crates.io and says "release ready" before the release. All three GitHub release environments exist and require reviewers. For npm, allow direct `npm publish` in the Trusted Publisher settings so the existing workflow can publish.
- D-02 (weights upload): the files are ready (`410af7a`, `95994e0`). The upload waits for the owner's "upload".
- D-03 carried out: read-only SSH deploy key for the private truth store (`6836617`, `af823c5`). Rotation every 90 days, first due 2027-03-03 (gap 469 = [P13-33](roadmap-standard.md#p13-33-rotate-the-truth-store-deploy-key-every-90-days)).
- D-05 carried out: tag `spec-v1.0-rc4` (`3fb1e43`).
- D-15: the prerequisites come first, then the owner sends the application (gap 470 = [P14-137](roadmap-standard.md#p14-137-signpath-prerequisites-and-the-code-signing-application)). Expected answer: "too early" (0 stars).
- D-15 update (R-71): steps 1-2 done (`facca49`, `a5a0b45`: installer version resource, code-signing policy page, README and site home). Still open: the installer as a release asset (gap 477 = [P14-138](roadmap-standard.md#p14-138-tag-triggered-windows-installer-job-in-the-release-workflow)), the owner's 2FA confirmation, then the application. Ask SignPath about the Inno Setup licence.
- D-01 note (R-72): the release-installer job exists (`ab20d63`, `ae15583`). After the `py-v0.2.0` tag, edit and publish the draft release (`gh release edit --draft=false`); do not run `gh release create`.
- D-21 (R-72): gap 498 = [P5-62](roadmap-standard.md#p5-62-provider-neutral-language-model-plug-in-for-offers); the design review comes first.
- D-22 (R-72): gap 499 = [P8-16](roadmap-standard.md#p8-16-tool-neutral-agent-handbook-agentsmd); in progress (another agent writes it).
- D-20 carried out (R-71): C API crate `fidetype-c` in `sdk/c` (`3ac37b2`, `be48149`, `4f5093a`); P2-02 done with caveats. Open: CMake / pkg-config (gap 473), frame-row access (474), prebuilt libraries in the release workflow (475), header-only C++ wrapper (476).

### D-25 follow-up (open, 2026-12-06)

Both latest CG2 research models remain local pending the owner's separate decision on the output-licence entry. The destination decision is recorded below.

1. Start with the local `willett-hw-v2` and `toronto-semg-cnn` exports. Check each model's provenance, licence and required attribution against the [weights audit](../../docs/weights-licence-audit.md). Keep local-only research models and models of unresolved eligibility local.
2. Export only named inference tensors and the nonpersonal configuration required to load them. Inspect the serialized payload against an allowlist of tensor names, shapes, dtypes and config fields. Exclude whole training checkpoints, optimizer and RNG state, replay buffers, logs, participant identifiers, text and examples. The latest replay's `state.pt` bundles training state and needs a separate model-only export.
3. Record the model version, source code revision, file sizes, SHA-256 digests and licence in a manifest. Check the destination's per-file limit and available storage for the retained versions before transfer. Verify private visibility and intended access on the actual remote.
4. Record a backup as verified only after fetching the uploaded files at an immutable revision into an empty directory, matching every checksum, loading the model and reproducing a reference output on generated input. Keep the local copy and record the remote revision and restore result.

## Decided
| # | Date asked | Item | Answer | Date decided |
|---|---|---|---|---|
| D-01 | 2026-11-30 | Release 0.2.0 (R-57) | Yes: publish 0.2.0 after (1) the release notes are written (they must state the `fidetype.signal` unit defaults change: MEG input in T, fT data needs `unit="fT"`) and (2) CI is green on the release commit. Owner: "all recommend". | 2026-12-03 |
| D-02 | 2026-11-30 | Weights release ([P14-02](roadmap-standard.md#p14-02-weight-release-decision-and-hosting)) | Yes for the clean models, after the willett-hw-v2 manifest (gap 459 = P14-132). Research-only weights are never hosted. The release notes must say that the v2 guards offer choices but do not commit text yet. Owner: "all recommend". | 2026-12-03 |
| D-03 | 2026-11-30 | Private truth repo for benchmark scoring (P13-03; then [P13-22](roadmap-standard.md#p13-22-benchmark-score-path-with-real-secrets)) | Yes: create the private truth repo and the secrets `FIDETYPE_TRUTH_TOKEN` / `FIDETYPE_TRUTH_REPO`, with a fine-grained read-only token for that one repo and a short expiry. Then run the scoring path once (P13-22). Owner: "all recommend". | 2026-12-03 |
| D-04 | 2026-11-30 | Commit-guard safety run `p15-cg` ([P15-81](roadmap-standard.md#p15-81-e2-safety-bound-vacuous-follow-up-with-a-guard-that-commits)) | Approve after two fixes: (1) the update gate sees a WER rise when the champion is mostly wrong (gap 441 = P15-84), (2) the pre-replay check that the start guard commits on the calibration session (gap 442 = P15-85); both in amendment 2, with an independent review. `approved` goes to true only after the check passes. The run starts after Plan B and Plan A. Owner: "all recommend". | 2026-12-03 |
| D-05 | 2026-11-30 | Spec 1.0 RC tag (P1-06) | Yes: create the annotated tag `spec-v1.0-rc4` (RC checklist section 5). Gaps 408, 409 stay open; they do not block. Owner: "all recommend". | 2026-12-03 |
| D-06 | 2026-11-30 | Crash diagnostics (gap 295 = [P2-32](roadmap-standard.md#p2-32-pc-stability-crash-dumps-and-suspects)) | Set the crash-dump settings now. Do the RAM test and the ASUS Armoury Crate removal when no GPU job runs (both need a restart). Owner: "all recommend". | 2026-12-03 |
| D-07 | 2026-11-30 | Training labels of the prompted check block (P15-81 amendment 1) | Train on the drawn offer answer (as in E2). The known prompted truth is used only for the safety check. The critique step runs before the run. Owner: "all recommend". | 2026-12-03 |
| D-08 | 2026-11-30 | Labelled endings for prefix commits (gap 317 = [P14-77](roadmap-standard.md#p14-77-product-decision-labelled-endings-for-the-prefix-remainder)) | Later: decide after user tests of the typing page (P14-73). No change now. Owner: "all recommend". | 2026-12-03 |
| D-09 | 2026-11-28 | B1 raw data (56.8 GB on D:) | Keep the B1 raw data for now (D: has 961 GB free). Owner: "all recommend". | 2026-12-03 |
| D-10 | 2026-11-28 | Gap 120 ([P15-33](roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms)) | Keep gap 120 open until the Plan B (`p15-70-emg-seeds`) result. Then decide again. (The queue had no recommendation; the orchestrator gave this one.) Owner: "all recommend". | 2026-12-03 |
| D-11 | 2026-12-01 | Tighten main-branch protection (gap 334 = [P2-48](roadmap-standard.md#p2-48-tighten-main-branch-protection-remove-admin-bypass-block-force-push-and-deletion)) | Yes: remove the admin bypass, block force-push and deletion on `main`, and require approval for fork pull request workflows from all outside collaborators. The setting change is done later, in a separate step. Owner: "all recommend". | 2026-12-03 |
| D-12 | 2026-12-01 | Align GOVERNANCE.md with the 6-level ladder (gap 348 = [P9-04](roadmap-standard.md#p9-04-align-governancemd-with-the-6-level-maturity-ladder)) | Yes: GOVERNANCE.md section 5 uses the 6-level ladder. Changed 2026-12-03; the 7-day objection window runs until 2026-12-10. Owner: "all recommend". | 2026-12-03 |
| D-13 | 2026-12-01 | Remove the deprecated `decode(path)` in 0.2.0 ([P14-78](roadmap-standard.md#p14-78-written-0x-deprecation-rule), `fc011d3`) | Yes: remove `fidetype.pretrained.decode(path)` in 0.2.0, with a "Breaking (0.x)" changelog entry. Owner: "all recommend". | 2026-12-03 |
| D-14 | 2026-12-01 | Public installer download ([P14-37](roadmap-standard.md#p14-37-packaged-installer-for-end-users)) | Yes: publish the Windows setup .exe and its .sha256 as a GitHub release asset, labelled a preview; `docs/install-windows.md` shows the SmartScreen step. Owner: "all recommend". | 2026-12-03 |
| D-15 | 2026-12-01 | Free code signing ([P14-37](roadmap-standard.md#p14-37-packaged-installer-for-end-users)) | Yes: apply to the SignPath Foundation for free code signing (application in the owner's name). Owner: "all recommend". | 2026-12-03 |
| D-16 | 2026-12-01 | Cancel superseded CI runs on `main` (gap 293 = [P2-31](roadmap-standard.md#p2-31-speed-up-the-tests-workflow), `26cc184`) | No, for now: pushes to `main` keep their own full CI run. Owner: "all recommend". | 2026-12-03 |
| D-17 | 2026-12-01 | Docs-only path filter for CI (`26cc184`) | Yes, narrow filter: a push that changes only `wiki/` (not `wiki/diagrams/`), `HANDOFF.md` or `agent-memory/` skips the test jobs; `all-green` still reports success. Code, docs, spec, diagram and workflow changes run everything. Done 2026-12-03. Owner: "all recommend". | 2026-12-03 |
| D-18 | 2026-12-01 | Commit-extent keys on `trust_decision` (gap 434 = [P1-26](roadmap-standard.md#p1-26-register-the-commit-extent-keys-of-trust_decision-complete-n_words_committed-n_words_top1); `68642f4`) | (A): typed optional fields in the 6.1 table, in RC5 after the RC4 tag. Owner: "all recommend". | 2026-12-03 |
| D-19 | 2026-12-01 | **SAFETY:** accept unlock through the audit is not safe under a copy effect (gap 400 = [P14-110](roadmap-standard.md#p14-110-audit-workflow-that-bounds-missed-errors-on-accepted-commits); `7989ae2`, `0c9b72d`) | (a): turn the audit unlock off until the copy effect is measured on real users (gap 435 = P14-126). Only corrections and choices calibrate. Side question: `unaudited_accepts=True` stays for tests and research only and never appears in the app. Owner: "all recommend". | 2026-12-03 |
| D-20 | 2026-12-02 | C / C++ interface: thin C ABI over the Rust core, or the separate C11 core ([P2-02](roadmap-standard.md#p2-reference-sdks); decision R-22 of 2026-11-14: C core after 1.0) | (B): a thin C ABI over the Rust core (cbindgen header) plus a header-only C++ wrapper; (C) later: a small C11 encoder for microcontrollers (nanopb) only if a user asks. Owner: "all recommend". | 2026-12-03 |
| D-21 | 2026-12-03 | Language-model plug-in: one provider or any provider (owner idea: optional LLM re-ranker) | Provider-neutral: Fidetype must not be limited to one model provider. Any provider (OpenAI, Claude, local models) through one interface. Off by default and opt-in, with clear privacy text. It may only re-rank or suggest offers; it never commits by itself; it sits behind the trust guard and must pass the same null controls. A design review comes first. Item: gap 498 = [P5-62](roadmap-standard.md#p5-62-provider-neutral-language-model-plug-in-for-offers). Owner decision. | 2026-12-03 |
| D-22 | 2026-12-03 | Work cycle with other agent CLIs when Claude usage runs out | Yes: write a tool-neutral agent handbook (`AGENTS.md`), so the work cycle can run with other agent CLIs (for example OpenAI Codex CLI). Item: gap 499 = [P8-16](roadmap-standard.md#p8-16-tool-neutral-agent-handbook-agentsmd) (done in R-73). Owner decision. | 2026-12-03 |
| D-23 | 2026-12-04 | Scope of the next commit-guard run (P15-91 and P15-92) | Core only, 15 GPU-hour cap. The owner accepted the registered harm thresholds, T12 check block and HX0 baseline. The [runner amendment](../../experiments/2026-12-04-commit-guard-v2/amendment-1.md) records the decision and settles the unfinished HX0 label. Enable the queue entry only after the required code reviews, green CI and S8 pseudo-session dry run. | 2026-12-04 |
| D-24 | 2026-12-05 | HT exposure, shadow scoring and session 39 | HT exposure starts at the first phase-C item governed by the faulty decoder. An accepted decoder that never governs an item gives HV for zero exposure. A completed HT run with no acceptance gives HR. Use the frozen faulty decoder to check fault strength and the live trajectory to score wrong commits and detection. Count S39 when exposure starts there and all six baseline-certified sessions through S44 qualify. [Amendment 2](../../experiments/2026-12-04-commit-guard-v2/amendment-2.md) preserves the 15-hour core admission cap. | 2026-12-05 22:14 PST |
| D-25 | 2026-12-06 | Private model-weight backup destination | The owner selected a private repository and authorized its creation. A fresh remote checkout of `4276ce22dcc10666bc5d3499cb8aee8d4ab5d6e8` matched all six SHA-256 digests on the independent allowlist. Both generated-input inference probes passed. The Toronto archive retained its original release checksum. The Willett v2 export retained the model tensors and omitted per-session normalization. This was a private backup only. | 2026-12-06 |
| — | 2026-11-30 | Automatic non-safety GPU runs | Yes, if pre-registered, passed critique, and under resource guards (gap 306 = P2-34 first) | 2026-11-30 |
| — | 2026-11-28 | Delete the old C: copy of bci-data (R-43) | Yes; deleted 2026-11-30 after a re-verify | 2026-11-30 |

## Related pages
- [Autonomous work cycle](autonomous-cycle.md)
- [Roadmap](roadmap-standard.md)
- [Open gaps](open-gaps.md)
