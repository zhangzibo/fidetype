---
title: Decision queue (key decisions for the user)
type: question
tags: [planning, process, decisions, internal]
sources: []
updated: 2026-12-01
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Decision queue

The [autonomous work cycle](autonomous-cycle.md) puts each key decision here. The work that does not depend on a decision continues. When the user answers, the records pass sets the status to `decided` (with the answer and date) and moves the row to [Decided](#decided).

Status values: `open` (waits for the user), `waiting` (waits for a precondition before the user is asked), `decided`.

## Open
| # | Date | Item | What is asked | Recommendation | Status |
|---|---|---|---|---|---|
| D-01 | 2026-11-30 | Release 0.2.0 (R-57) | Yes to publish 0.2.0 to PyPI, npm and crates.io. | Yes, after (1) the release notes are written and (2) CI is green on the release commit. CI was green at `e2dd193`; the runs for `a375ed0` and `4e38df7` were still in progress on 2026-11-30 23:00. Update 2026-12-01 (R-60): CI green on main at `d6b93e4` (tests run 46649072543, all jobs, macOS included); the run for `d105312` was in progress at the records pass. The release notes must mention that `fidetype.signal` (new since 0.1.0) changed its unit defaults in `d105312` (MEG input in T; fT data needs `unit="fT"`). | `waiting` (release notes) |
| D-02 | 2026-11-30 | Weights release ([P14-02](roadmap-standard.md#p14-02-weight-release-decision-and-hosting)) | Final yes to upload the clean model weights (GitHub release assets). | Yes for the clean models, after P14-65 is finished and the `willett-hw` LM is rebuilt (licence option C). Research-only weights are never hosted. | `waiting` (P14-65) |
| D-03 | 2026-11-30 | Private truth repo for benchmark scoring (P13-03; then [P13-22](roadmap-standard.md#p13-22-benchmark-score-path-with-real-secrets)) | May the cycle create a private repo and the secrets `FIDETYPE_TRUTH_TOKEN` / `FIDETYPE_TRUTH_REPO` on the user's account? | Yes, with a fine-grained token that can only read the truth repo, with a short expiry. Then run the scoring path once (P13-22). | `open` |
| D-04 | 2026-11-30 | Commit-guard safety run `p15-cg` ([P15-81](roadmap-standard.md#p15-81-e2-safety-bound-vacuous-follow-up-with-a-guard-that-commits)) | Set `approved` to true in the GPU queue (now false). Safety-related, so the user decides. | Yes, after E2 ends and after D-07 is decided. | `waiting` (E2, D-07) |
| D-05 | 2026-11-30 | Spec 1.0 RC tag (P1-06) | Yes to create the annotated tag `spec-v1.0-rc4`. | Yes. **Update 2026-12-01 (R-62):** gap 318 is closed by an editorial clarification inside RC4 (`275a619`, 7.4.3; no rule or vector change), so no RC5 is needed. The [RC tag checklist](../../spec/release-1.0-rc-checklist.md) has no open blocker: the open rows of section 4 do not block an RC tag. Ready for the user's yes; then the commands of checklist section 5. Small follow-ups that do not block: gaps 408, 409. | `open` |
| D-06 | 2026-11-30 | Crash diagnostics (gap 295 = [P2-32](roadmap-standard.md#p2-32-pc-stability-crash-dumps-and-suspects)) | Optional: uninstall ASUS Armoury Crate; run a RAM test; set the crash-dump settings. | Set the dump settings now (they apply at the next restart). Do the RAM test and the Armoury Crate removal after E2 ends, because both need a restart. | `open` |
| D-07 | 2026-11-30 | Training labels of the prompted check block (P15-81 amendment 1) | Which labels train the decoder on the prompted block: the drawn offer answer (as now) or the known prompted truth? | Proposed: keep the drawn offer answer for training (same as the E2 base) and use the prompted truth only for the safety check, so the check stays apart from training. Needs the critique step before the run. | `open` |
| D-08 | 2026-11-30 | Labelled endings for prefix commits (gap 317 = [P14-77](roadmap-standard.md#p14-77-product-decision-labelled-endings-for-the-prefix-remainder)) | Should the typing page offer labelled endings for the part of a sentence that a prefix commit did not type? | Later. Decide after user tests of the typing page (P14-73). Low priority. | `open` (low, later) |
| D-09 | 2026-11-28 | B1 raw data (56.8 GB on D:) | Keep or delete. | Keep for now: D: has 961 GB free. | `open` |
| D-10 | 2026-11-28 | Gap 120 ([P15-33](roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms)) | Close gap 120 on the P15-54 evidence (arm R reads the signal at 12 and 24, both pass), although its done-when is worded for the Willett E1a setup? | No new recommendation in this pass. | `open` |
| D-11 | 2026-12-01 | Tighten main-branch protection (gap 334 = [P2-48](roadmap-standard.md#p2-48-tighten-main-branch-protection-remove-admin-bypass-block-force-push-and-deletion)) | Tighten the GitHub ruleset on `main`: remove the admin bypass, block force-push and deletion. A GitHub setting on the user's account. | Yes. It is a shared Beta blocker for every component in [maturity levels](../../docs/maturity-levels.md) (OSPS Baseline). Today pushes to `main` go around the required checks through the admin bypass (the `d105312` push printed "3 of 3 required status checks are expected"). Effect: agents can no longer push straight to `main` before CI passes; the cycle then pushes to a branch and merges after CI (briefs change with it). Added 2026-12-01 (R-61): also change the Actions setting "approval for fork pull request workflows" from `first_time_contributors` to all outside collaborators, so no fork PR runs workflows without a maintainer approval (installer review, `c9656e8`). Recommendation: yes. | `open` |
| D-12 | 2026-12-01 | Align GOVERNANCE.md with the 6-level ladder (gap 348 = [P9-04](roadmap-standard.md#p9-04-align-governancemd-with-the-6-level-maturity-ladder)) | Approve the change of GOVERNANCE.md section 5 ("all parts are at Development", own 4-level ladder Development, Stable, Deprecated, Removed) to the 6-level ladder of the README and the maturity-levels page (Development, Alpha, Beta, Release Candidate, Stable, Deprecated). Section 7: any governance change follows the section 3 process (one maintainer approval plus a 7-day objection window); the user is the only maintainer. | Yes. The two ladders conflict today. After the yes, the change is committed and the 7-day objection window runs. | `open` |
| D-13 | 2026-12-01 | Remove the deprecated `decode(path)` in 0.2.0 ([P14-78](roadmap-standard.md#p14-78-written-0x-deprecation-rule), `fc011d3`) | Remove `fidetype.pretrained.decode(path)` in release 0.2.0, as rule D1 of `docs/versioning.md` allows (it warned for one minor release)? | Yes. It already names 0.2.0 as its earliest removal; the 0.2.0 changelog gets a "Breaking (0.x)" entry. | `open` |
| D-14 | 2026-12-01 | Public installer download ([P14-37](roadmap-standard.md#p14-37-packaged-installer-for-end-users)) | Publish the Windows setup .exe (and its .sha256) as a public download (GitHub release asset), although it is unsigned and has no model weights? | User's decision. If yes: label it a preview and show the SmartScreen warning step in `docs/install-windows.md`. CI is green (run 46703538720). | `open` |
| D-15 | 2026-12-01 | Free code signing ([P14-37](roadmap-standard.md#p14-37-packaged-installer-for-end-users)) | Apply to the SignPath Foundation for free code signing of open-source releases? The application is in the user's name. | User's decision. Signing removes the SmartScreen "unknown publisher" warning for AAC users and carers. | `open` |
| D-16 | 2026-12-01 | Cancel superseded CI runs on `main` (gap 293 = [P2-31](roadmap-standard.md#p2-31-speed-up-the-tests-workflow), `26cc184`) | Extend the CI concurrency group so that a new push to `main` cancels the older running `tests` run (today only pull-request runs are cancelled)? | No, for now. It saves queue time, but intermediate commits on `main` then lose their own run, so a red commit can hide. | `open` |
| D-17 | 2026-12-01 | Docs-only path filter for CI (`26cc184`) | Skip the `tests` workflow for a push that changes only `wiki/` (except `wiki/diagrams/`) and `HANDOFF.md`? A narrow filter: code, `docs/`, `spec/` and workflow changes still run everything. | Yes, low priority. Records passes change only these files and now start a full run each time. | `open` |

## Decided
| # | Date asked | Item | Answer | Date decided |
|---|---|---|---|---|
| — | 2026-11-30 | Automatic non-safety GPU runs | Yes, if pre-registered, passed critique, and under resource guards (gap 306 = P2-34 first) | 2026-11-30 |
| — | 2026-11-28 | Delete the old C: copy of bci-data (R-43) | Yes; deleted 2026-11-30 after a re-verify | 2026-11-30 |

## Related pages
- [Autonomous work cycle](autonomous-cycle.md)
- [Roadmap](roadmap-standard.md)
- [Open gaps](open-gaps.md)
