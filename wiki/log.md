# Wiki log

An append-only history. Each entry is formatted `## [YYYY-MM-DD] <ingest|query|lint|setup> | <title>`. To see the latest entries, run `grep "^## \[" wiki/log.md | tail -5`.

Entries from 2026-11 are in [log-2026-11.md](log-2026-11.md).

## [2026-12-01] setup | Records: GPU queue guards, hub registry 0.2.0, label nulls (S-T15 / S-T12 findings withdrawn), trust-core / typing-page and signal / maturity review fixes; new gaps 323-365 (R-60)
- Commits recorded (`bdc1364..3569228`): `666df76`, `a8613ec`, `3e401f4`, `c2750e0`, `65fb6ab`, `1effcec`, `b17da04`, `d6b93e4`, `d105312`, `3569228` (P14-37 Windows installer: now in progress, report pending).
- Done: P2-34 for code (`666df76`: start checks 150 GB output disk / 100 GB C: / RAM max(8 GB, 25 %); watchdog pause below 75 / 50 GB / max(4 GB, 12.5 %) on 3 checks in a row, never kills; opt-in pruning, dry run by default; logs 100 MB x 5; at most 1 automatic restart). P13-07 (registry 0.2.0, all 7 v0.2 datasets, 408 files / 305 GB). P13-21 (per-day tables on the 4 B2T '25 "ours" cards; no day proven above alpha). P13-17 (calibration items of 8 guards + label nulls). P2-33 (rust-parity green on `d6b93e4`, tests run 46649072543). P2-46 registered and closed (installed-wheel trust demo passed in tests run 46696373257). Trust-core / typing-page review fixes (`3e401f4`, `b17da04`): all 9 findings and both macOS CI items fixed; parity 368 / 368.
- **Withdrawn:** the S-T15 and S-T12 "R2 FAIL" safety findings of `a8613ec` (`d6b93e4`: S-T15 R2 not informative, 91 % of random groupings fail; S-T12 p 0.068 against 500 random groupings). E-S / E-SL findings stand. T12 guard card got a caveat; no number changed.
- In progress: P4-28 (`fidetype.signal`; `65fb6ab` deleted it through a stale private index, `1effcec` restored it; 13 critique findings handled in `d105312`, unit defaults changed). P14-68 (maturity levels: 54 checks, 10 components, none meets Beta; check-to-tracker map missing). P2-36 (private index process; two incidents).
- New gaps 323-365 (43 items): P2-37 ... P2-50, P4-29 ... P4-37, P5-55, P5-56, P9-04, P13-23 ... P13-32, P14-78 ... P14-84. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: new D-11 (tighten main-branch protection; recommendation yes) and D-12 (GOVERNANCE.md 6-level ladder; recommendation yes). D-01: CI green at `d6b93e4`.
- Cycle page: final guard values; P2-38 needed before the first automatic GPU run; fresh private index right before each commit plus a deletion check; random-grouping rule for group tests; usage-limit stops (2026-11-30 22:50, 2026-12-01 03:50).
- E2: run 14 of 24 (FB-U2-s0), day S35 at 08:53; 0 commits; ETA about 2026-12-02 15:00.
- Dashboard 409 / 662. No published number changed; no roadmap item moved; no gap dropped.

## [2026-12-01] setup | Records: 0.x deprecation rule and known limits, GPU queue job guards, installer review fixes, AAC bridge; lean cycle; new gaps 366-396 (R-61)
- Commits recorded (`9a6b660..04f3a0f`): `0294071`, `fc011d3`, `c9656e8`, `c4d42f1`, `239ca8f`, `04f3a0f`; report for `3569228` received.
- Done: P14-78 (`docs/versioning.md`, rule D1, helper `fidetype.utils.deprecation`), P14-79 (known-limits sections for the Python SDK, the collector and the benchmark). Maturity: `beta.deprecation` met for all components, `beta.limits` for the three; no level changed.
- In progress: P2-38 (`0294071`: queue job guards; refusal / warning and README list open), P14-37 (11 review findings fixed, CI green in run 46703538720; unsigned, no weights), P14-09 (AAC bridge to Asterics Grid; needs a real-app screenshot).
- New gaps 366-396 (31 items): P14-85 ... P14-108, P2-51 ... P2-56, P15-82. Gap 396 (P14-108, upstream Asterics contribution) is externally blocked. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: D-13 (remove `decode(path)` in 0.2.0; yes), D-14 (public installer download; user), D-15 (SignPath Foundation signing; user); D-11 extended (fork-PR approval for all outside collaborators).
- Cycle page: lean-cycle rules (at most 2 parallel agents, short briefs, CI runs full suites, no reviewer for docs-only work, batched records, long heartbeats) and the roadmap-artifact refresh rule.
- E2: run 17 of 24 (SH-U2-s0), day S21 at 14:16; 0 commits; ETA about 2026-12-02 16:00.
- Dashboard 412 / 693. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: typing-page feedback, live presets and aac-bridge, Control.id, WCAG scan in CI, faster CI; new gaps 397-416 (R-62)
- Commits recorded (`f939e8b..efed129` plus `970c34d`, which landed just before R-61): `970c34d`, `72a462d`, `fd43ab8`, `26cc184`, `275a619`, `efed129`.
- Done: P4-29 (`fidetype live --preset`), P14-106 (AAC bridge in the maturity levels, Development), P14-107 (`fidetype aac-bridge`), P1-18 (`Control.id` defined in RC4 7.4.3, editorial; no RC5), P14-80 (axe-core 4.14.1 WCAG 2.2 AA scan, CI job `typing-wcag` success in tests run 46762623960), P2-31 (CI critical path about 22 -> 12.6 min).
- In progress: P14-71 (opt-in local feedback file with labels; no learner uses it yet). P14-73 scope now includes manual switch tests.
- New gaps 397-416 (20 items): P14-109 ... P14-117, P1-22 ... P1-24, P4-38, P4-39, P15-83, P2-57 ... P2-61. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: D-05 updated (no open blocker; ready for the yes); new D-16 (cancel superseded runs on main; no), D-17 (docs-only path filter; yes, low).
- Cycle page: agents never run `uv run` / `uv sync`; use `.venv\Scripts\python.exe -I`.
- E2: run 17 of 24 (SH-U2-s0), day S31 at 15:10; 0 commits; ETA about 2026-12-02 15:00.
- Dashboard: see HANDOFF. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: feedback join, signal presets on public data; new gaps 417-432 (R-63)
- Commits recorded (`663bdb5..f8b3b7e`): `f0712e2`, `7705b53`, `0cacaf7`, `f8b3b7e`.
- Done: P14-109 (feedback join from typing-page rows to the decoder's scored n-best by hash, frames or weak id keys, with refusal reasons and a join rate; synthetic run 24/24 joined, `calibrate()` feasible; `fidetype live` decision refs fixed: they pointed at a nonexistent `u1` id and now carry `hypothesis_id`, `hypothesis_sha256`, `t_start`, `t_end`, `stream_id`). P4-31 (presets on 8 local public datasets; clip fraction 0.01 -> 0.05; line flag on the residual after the notch; `RobustZScore` on for `eeg-consumer` and `meg`). P4-31 is done for 5 of 6 presets: the `hd-emg` part (no data) moves to gap 431 = P4-46.
- New gaps 417-432 (16 items): P1-25 (semconv keys), P14-118 ... P14-124 (feedback join follow-ups; 424 = post-E2 `input_ref=` patch), P4-40 ... P4-47 (preset follow-ups). Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: no change.
- E2: run 18 of 24 (SH-U2-s1), day S39 at 19:01; 0 commits; ETA about 2026-12-02 15:00 (unchanged).
- Dashboard 422 / 731. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: semconv input keys, packaging checks, typing page on macOS, accept audit; new gaps 433-440 (R-64)
- Commits recorded (`fe39673..dbb6dde`): `014ea29`, `68642f4`, `e7eb257`, `d0f1589`, `1b33879`, `7989ae2`, `eb6c53f`, `9c1e84f`, `0c9b72d`, `dbb6dde`.
- Done: P1-25 (gap 417; input keys registered, editorial, no RC5), P2-44 (gap 330; PyYAML in local .venv), P14-114 (gap 405), P14-116 (gap 410), P14-81 (gap 362), P14-125 (gap 433, opened and closed: typing page `beta.platforms` met on macOS, run 46807043909).
- In progress: P14-110 (gap 400; accept audit). Code meets the done-when, but under a copy effect the bound fails (tight + copy: miss coverage 0.107, bound coverage 0.547; gate passes 100 %).
- New gaps 433-440: P14-125, P1-26, P14-126 (externally blocked), P14-127 ... P14-131. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: new D-18 (commit-extent keys; recommendation A in RC5), D-19 SAFETY (audit unlock under a copy effect; recommendation a, disable).
- `docs/typing-ui.md` checked for a stale macOS claim: none, no gap. `e7eb257` process only.
- E2: run 19 of 24 (ST-U2-s0), day S16 at 20:13; 0 commits; ETA about 2026-12-02 15:00 (unchanged).
- Dashboard 429 / 739. No published number changed; no gap dropped.

## [2026-12-02] setup | Records: E2 done (outcome A, safety rules vacuous), post-E2 patches, GPU benches, Plan B started; new gaps 441-448 (R-65)
- Commits recorded (`55c329d..6620a37`): `221aa75`, `fb9a549`, `ed4232c`, `5514397`, `357e362`, `28b41bf`, `f62d160`, `ab03aac`, `7ac0cce`, `20a0e6c`, `9040bfe`, `6620a37`.
- E2 (P15-49, gap 209) DONE with caveats: ended 2026-12-02 14:18:05, 24 / 24 runs, 73.0 GPU h. Pre-registered outcome A (P1-P5 pass). P1 passed with real evidence (FB - F last-third WER -0.347 and -0.370). P2a, P2b, P2b_q, P3 and the wrong-commit bound passed only VACUOUSLY (0 commits in every run). Independent critique done; all findings fixed (`5514397`). T12 stage 2 stays with P15-53.
- Done: P15-82 (gap 371, analysis script), P13-28 (gap 354), P14-70 (gap 307), P4-27 (gap 294), P14-124 (gap 424), P2-23 (gap 280; a recorded "no" for each conv-bench finding), P2-64 (gap 447, opened and closed: `curve_check` NaN bug, fixed in `9040bfe`).
- In progress: P2-30 (gap 291): fix `ed4232c` landed; it closes when CI tests is green on Linux and macOS for `6620a37` (run 46992296364 still queued). P2-19 (gap 274) stays open: the nosync2 bench FAILED (129 / 200 and 287 / 300 non-finite losses).
- GPU: Plan B (P15-70) started 2026-12-02 14:55:54 through the queue; Plan A (P15-68) approved and queued after it (`20a0e6c`); the commit-guard run stays unapproved (D-04).
- New gaps 441-448: P15-84 (update gate blind to a WER rise; accepted harmful SH decoders; safety), P15-85 (pre-replay commit check), P15-86 (offer null control fails), P2-62 (s/step not recorded), P15-87 (public wording), P2-63 (config_id platform exposure), P2-64 (done), P2-65 (Windows browser test flake).
- Decision queue: D-04 has the E2 result and the gate finding as new evidence (recommendation: address the gate blind spot in the follow-up design before launch). D-19 safe default kept. No status changed. The user decides on Friday 2026-12-04.
- Full suite after the post-E2 patches: 2621 passed, 13 skipped, 0 failed.
- Dashboard 438 / 748. No published number changed; no gap dropped.

## [2026-12-02] setup | Records: adoption items from outside advice; new gaps 449-452; decision D-20 (R-66)
- Source: outside adoption advice shared by the user 2026-12-02. Records only, no code.
- New gaps 449-452 (all `todo`): P4-48 (ROS 2 bridge for NTS streams and trust decisions), P2-66 (drop-in React / TypeScript typing component; phase P2 because it builds on the TypeScript SDK; separate from P14-35), P6-17 (public benchmark page: latency, guard overhead, false-activation and wrong-commit rate with and without the guard; depends on P15-81 / D-04, because E2 made 0 commits), P4-49 (P300 speller public dataset: replay adapter and end-to-end example).
- Quickstart demo (guard holds back a wrong LLM completion on a public dataset): P8-02 already covers it, so a note on P8-02, no new item.
- Decision queue: new D-20 (C / C++ interface: thin C ABI over the Rust core with cbindgen vs the separate C11 core of P2-02, decision R-22). Recommendation: cbindgen over the Rust core (lower maintenance). Open; the user decides on Friday 2026-12-04.

## [2026-12-02] setup | Records: post-E2 landed work, P14-65 chains A and B; new gaps 453-462 (R-67)
- Recorded: `3d09acb` / `4b5c6be` (P14-31, P14-32 done: T12 guard 400 / 400 equal, Toronto CNN key accuracy 0.16773), `218d38b` / `0a1c760` / `0979c2b` (P5-48 and P5-47 stage 2, done with caveats), `ec96c30` / `f80abce` (P4-36 and P2-25 done). P2-30 done: CI `tests` green on `f80abce`.
- P14-65: chains A and B done (`2fa1600`, `d8d6aa7`); review fixes `2948fb4` (LMc name check on all opened files; re-check of the saved first-run list passes; review note; path placeholders). Stays `in_progress` until the manifest (P14-132).
- P2-24, P2-28: deferred until the commit-guard run.
- New gaps 453-462 (all `todo`): P5-57, P5-58, P5-59, P5-60, P8-12, P8-13, P14-132, P14-133, P14-134, P14-135.
- Decision queue: D-02 note (P14-65 packaging left). GPU Plan B paused by the user at 17:22.

## [2026-12-03] setup | Records: owner decisions D-01 to D-20 ("all recommend"); D-12 governance ladder; D-17 docs-only CI filter (R-68)
- The owner answered "all recommend" to every item of the [decision queue](questions/decision-queue.md). D-01 to D-20 moved to Decided with the recommended option. D-10 (no recommendation in the queue): gap 120 stays open until the Plan B (`p15-70-emg-seeds`) result. D-19 side question: `unaudited_accepts=True` stays for tests and research only and never appears in the app.
- D-12: GOVERNANCE.md section 5 now uses the 6-level ladder (Development, Alpha, Beta, Release Candidate, Stable, Deprecated) and points to `docs/maturity-levels.md`; `tests/test_maturity_levels.py` checks it. 7-day objection window to 2026-12-10, so P9-04 (gap 348) is `in_progress`, not closed.
- D-17: `.github/workflows/tests.yml` has a `changes` job. A push to `main` that changes only `wiki/` (not `wiki/diagrams/`), `HANDOFF.md` or `agent-memory/` skips the test jobs; `hygiene` always runs; `all-green` (required check) accepts the skipped jobs only on such a push. Pull requests and manual runs run everything.
- D-08, D-09, D-16: recorded only. D-11 (branch protection) is a separate later step.
- Tracker: notes on the linked tasks; P14-02 externally_blocked -> todo; P13-03 externally_blocked -> in_progress; P9-04 -> in_progress; new R-68.

## [2026-12-03] setup | Records: commit-guard approved, willett-hw-v2 manifest, Plan B done, Plan A started; new gaps 463-468 (R-69)
- Recorded: `b7bd2e8` (D-19: the accept audit no longer unlocks accepts; D-13: `decode(path)` removed), `677575d` (CI skip filter fails closed on a red BEFORE; `feedback_join` CLI refuses `unaudited_accepts` rows), `b43546d` / `c622b5c` / `5cddef3` / `165e1c2` (commit-guard amendments 1 and 2, review fixes, re-review, D-04 approval), `410af7a` / `95994e0` (willett-hw-v2 manifest and release files), `c724b8c` (Plan B results). D-01 to D-20 were recorded in R-68 (`57ab076`).
- Plan B wording fixes from an independent review (`b4f5831`): no label change.
- Done: P14-132 (gap 459), P14-65 (gap 240), P15-70 (gap 263), P14-110 (gap 400). The weights upload waits only for the owner's final "upload".
- In progress: P15-84, P15-85, P15-86 (gaps 441-443); the commit-guard run confirms. Queue job `p15-cg-commit-guard` approved; runs after Plan A.
- D-10 / gap 120 (P15-33): Plan B evidence recorded (R reads at 12 sentences per session, C2(R) passes on all seeds, CER about 0.67). The done-when is not met, so the gap stays open.
- GPU: Plan A (`f3-same-user`, P15-68) started 2026-12-03 01:38:14.
- New gaps 463-468 (all `todo`): P14-136, P8-14, P15-88, P15-89, P15-90, P2-67. Dashboard rebuilt: 453 / 774 done.

## [2026-12-03] setup | Records: 0.2.0 release prep, D-03 deploy key, spec RC4 tag; new gaps 469-472 (R-70)
- Recorded: `6836617` and `af823c5` (D-03: benchmark-score reads the private truth store with a read-only SSH deploy key), `3fb1e43` (tag `spec-v1.0-rc4`, changelog entry), `7c90132` (hygiene check allows the GitHub SSH user name), `ac336e5` (0.2.0 release notes draft, not published).
- Release PR #2 is green. It waits for the owner's trusted-publishing setup on npm and crates.io and for "release ready". D-02 (weights upload) waits for "upload".
- Closed: P15-73 (gap 271) by its note branch (Plan B gives no E-head reading).
- New gaps 469-472 (all `todo`): P13-33 (deploy-key rotation every 90 days, first due 2027-03-03), P14-137 (SignPath prerequisites, then the D-15 application), P13-34 (leftover `FIDETYPE_TRUTH_REF` in `pr.py`; after the GPU job), P13-35 (repeatable live scoring test; follow-up of P13-22).
- Decision queue: D-01..D-20 were already marked decided (R-68); added a "waiting for the owner" list. Tracker: new R-70 and the four items; notes on P13-03, P13-22, P1-06, R-57, P14-37.

## [2026-12-03] setup | Records: C API (D-20), SignPath prerequisites, Plan A gate; new gaps 473-478 (R-71)
- Recorded: `3ac37b2`, `be48149`, `4f5093a` (D-20: C API crate `fidetype-c` in `sdk/c`, cbindgen header, C99 and C++ example in CI, 8 FFI tests). P2-02 is `done` with caveats.
- Recorded: `facca49`, `a5a0b45` (SignPath prerequisites steps 1-2). P14-137 (gap 470) is `in_progress`; the owner's 2FA check and the application are still open. Note: ask SignPath about the Inno Setup licence.
- Plan A (P15-68): pretrain gate passed (`669477a`), requeued 05:41; fine-tune grid (track O) at 11:35, about 9.5 of 14.4 GPU h.
- New gaps 473-478 (all `todo`): P2-68 (CMake / pkg-config), P2-69 (frame row access), P2-70 (C API prebuilt libraries in the release workflow), P2-71 (header-only C++ wrapper), P14-138 (tag-triggered Windows installer job), P2-72 (`typing-wcag` axe scan flake; gap 448 is only EBUSY).
- Decision queue: D-20 carried out, D-15 progress. Tracker: R-71 and six new items; dashboard rebuilt: 457 / 786 done.

## [2026-12-03] setup | Records: C API packaging, installer release job, React component, benchmark page, P300 demo, CI flakes; D-21, D-22; new gaps 479-499 (R-72)
- Each item below had an independent review and a fix round.
- Done: P2-68 (gap 473; `436f464`, `50ad545`, `5c6b7b3`: CMake package and relocatable `fidetype.pc`; CI on Linux, Windows MSVC and macOS via `find_package`, `add_subdirectory` and pkg-config, shared and static). P14-138 (gap 477; `ab20d63`, `ae15583`: `release-installer.yml` on `py-v*` tags, draft only, tag SHA pinned, tag on `main`, guard test). Release note: after the `py-v0.2.0` tag, edit and publish the draft; do not run `gh release create`.
- Done with caveats: P2-66 (gap 450; `b0aac94`, `7937541`, `3b0dddc`: `@fidetype/react`, not published; 3 HIGH review bugs fixed, re-review clean; 21 tests). P4-49 (gap 452; `a0c2b6d`, `f8d488f`, `49d1ce6`: P300 speller demo on bigP3BCI, CC BY 4.0. The review found a post-hoc null-control switch; fixed with the shuffle control as the gate and a 10-seed rule set before the results. 7 sequences: wrong-commit rate 0.0043 on 468 held-out characters, 288 commits; 3 sequences: guard refused; 2 sequences: offer null control fails).
- Done (cause recorded, no 10-run check): P2-72 (gap 478, `7e19ed8`, navigation race) and P2-65 (gap 448, `e58c77f`, EBUSY retry).
- In progress: P6-17 (gap 451): benchmark page done (`36053b7`, `6acd706`); latency p50 / p95, guard overhead and false-activation rate are still missing (v0.2 cards have latency null).
- LSL: the bridge already existed (P4-02, P14-04); user page `docs/lsl.md` added (`7ec64a7`).
- Owner decisions 2026-12-03: D-21 provider-neutral language-model plug-in, offers only, behind the trust guard, design review first (gap 498 = P5-62); D-22 tool-neutral agent handbook `AGENTS.md` (gap 499 = P8-16, in progress).
- New gaps 479-499: P2-73 to P2-75 (C API CMake: MinGW / cross, Linux Release, macOS runner capacity), P2-76 to P2-81 (React / TypeScript SDK caveats), P6-18 (offer and withhold counts), P8-15 (internal model codes on generated benchmark pages), P4-50, P4-51 (LSL tests and docs link), P14-139 (speech live demo needs published weights), P4-52 to P4-55 (P300 caveats), P5-61 (`dropin.py` control label; after the GPU job), P5-62, P8-16.
- A usage limit stopped all agents from about 13:40 to 17:10; no work was lost. Plan A: fine-tune grid (track O) at 17:11.
- Tracker: R-72 and 21 new items; dashboard rebuilt: 464 / 808 done, 303 todo, 41 in progress, 50 externally blocked.

## [2026-12-03] setup | Records: Plan A run, SDK parity review and Codex work cycle (R-73)
- Codex resumed from the handoff, checked the GPU queue and CI, and delegated the Plan A report and independent reviews. The daemon restarted during the round. Codex restored the two interrupted assignments.
- The GPU queue recorded exit 0 for Plan A at 18:09:01 and started the approved commit-guard experiment (D-04) at 18:09:02.
- Plan A results and independent review passed and landed in `3ec9f21` (P15-68, gap 261). F/12 reached `P-own-labels`. Mean CER fell from 0.6227 to 0.2318 (paired reduction 0.3910, 95% CI 0.3551 to 0.4251). Both budget-3 cells failed the pipeline control. GPU wall time was 15.982 h versus the 14.4 h estimate, under the 17.0 h allowance. The review flagged existing personalized paths under gap 457.
- P2-76 / gap 482 stays open. CI passed on `20d9b3a` for TypeScript on Node 18 and 24, parity and React (run 47244605456). In the cold review, two distinct counts, `9007199254740992` and `9007199254740993`, rounded to the same JavaScript number. Python returned prefix. The SDK and tracker returned full. Numeric overflow also differs. Follow up on helper finality docs and tracker tests for intent and control commits.
- Closed gaps 488 and 499. The score-card decision counts landed in `62bc78b` and `836b697`. The common handbook and Codex workflow landed in `5c4dc16` and `40925f0`.
- New gap 500 (P8-17) covers internal codes in generated benchmark history subjects. The 350 matching lines include repeated subjects from card history. The browser-test edits for P2-77 stayed in the working tree. No new owner decision.
- Local checks passed for eight Plan A rule tests, nine tracker fragment checks, links and hygiene. The Plan A runner suite could not collect in the CPU environment because it lacks PyTorch.
- Tracker and dashboard updated. 468 of 810 countable tasks are done, 302 are todo and 40 are in progress. 50 are externally blocked.

## [2026-12-03] setup | React browser CI and pause (R-74)
- Closed P2-77 and gap 483. `ba5b8a0` adds the demo and nine browser tests for decision display, keyboard and live-region behavior. Review fixes cover visible text, stylesheet loading, axe rule selection, local serving and Node 18 compatibility.
- The first React CI job failed to start Chromium. `09d5239` selects Google Chrome. Independent review passed, and the React job passed in CI run `47286498357`. The 12 axe scans found no violations. Some contrast checks remain manual.
- The owner asked to pause after this item. The previously approved GPU queue continues. No new roadmap work started.

## [2026-12-04] setup | commitExtent parity and benchmark wording done; new gaps 501-503 (R-75)
- The owner resumed work with Claude after the Codex round. Claude checked R-73 and R-74 (Codex CLI): good quality.
- Closed P2-76 and gap 482. `1b1d014` never reports a prefix as full for word counts above 2^53 - 1 and adds finality docs and intent/control tests. `81ea24b` fixes the re-review findings (exact bigint compare, README guarantee, `parseJson` reads long numbers). Review: no HIGH; 2 MEDIUM and 2 LOW fixed. CI green. SDK 58/58, extent parity 59/59, react 32/32.
- Closed P8-17 and gap 500. `2bf5905` scrubs history subjects. `962035e` fixes the HIGH review finding: page text, entry names and notes are scrubbed in all benchmark outputs. The code pattern is narrowed to P/M/D/G/R ids. CI green; 241 tests passed, 1 skipped.
- New gaps 501 (P2-82, `commit_extent` type fail-safe, after the GPU job), 502 (P8-18, codes in public docs outside the benchmark), 503 (P8-19, leaderboard identifiers).
- GPU: the commit-guard run continues (arm FB, seed 1, session S28 at 23:56).
- Tracker and dashboard updated: 473 of 815 countable tasks done, 303 todo, 39 in progress, 50 externally blocked.

## [2026-12-04] setup | Records: commit-guard experiment and commit_extent fail-safe done; new gaps 504-508 (R-76)
- Closed P15-81 and gap 290. The GPU job `p15-cg-commit-guard` exited 0 at 13:15:41 after 19.11 GPU wall h. Results `b1e0f58`, fixes `a8853c9`; independent review `e953eb1` (PASS with fixes, all applied). Outcome A: H-nv pass (FB-U1 1,157 / 1,240 commits, target >= 450); H-bound pass (CP95 upper 0.010-0.018), non-vacuous only for FB-U1; H-id pass 10 / 10. H-prec (secondary) fails: FB-U1 wrong / commits 0.049 / 0.053, CP95 0.061 / 0.065. H-value holds.
- Limits: SH committed 0 items after the first accepted harmful decoder (17 / 18 sessions; start-guard risk >= 1.0; `lambda_session` 0.0 = cause C3), so the harmful-update part is vacuous. ACI almost never bound (`aci_binds` 0 in 8 / 10 runs, cause C4).
- Closed P2-82 and gap 501. `b94d003`: an invalid word count gives prefix in Python and TypeScript (79 parity vectors). `73d2445`: infinity no longer raises; an invalid count gives withhold (no words sent) in the AAC bridge, React and the Python typing session. Review: no HIGH. CI green. Python 1150 passed, TS 59 / 59, parity 79 / 79, React 33 / 33.
- Closed P8-15 and gap 489: `962035e` meets the done-when (display names only, a test scans every page under `benchmark/site`, no number changed; 46 tests passed on 2026-12-04). Closed P15-88 and gap 465: `results.md` states the optimistic pre-replay simulation with numbers.
- New gaps: 504 (P15-91, harmful decoder that still commits; GPU; high), 505 (P15-92, commit precision and the C3 collapse; high), 506 (P15-93, ACI never binds, C4; medium), 507 (P2-83, Python typing session shows uncommitted words on a prefix commit; safety; high; fix `0147887` landed, waits for review and CI), 508 (P15-94, ledger check without anchor; low).
- New owner decision D-23: the next GPU run needs a pre-registration and the owner's approval. The GPU queue is idle and empty.
- Tracker and dashboard updated: 478 of 821 countable tasks done, 304 todo, 39 in progress, 50 externally blocked.

## [2026-12-04] query | Next commit-guard design (P15-92, with P15-91 and P15-93)
- New page [next-commit-guard-design](questions/next-commit-guard-design.md): CPU design study for gaps 505, 504 and 506. Exploratory replay over the commit-guard per-item logs and loop history (read only; data already seen).
- Diagnosis: F / SH wrong commits come from sessions certified on 0-2 block commits (F-U1-s0: 21 of 21 commits wrong after S28); C3 (`lambda_session` 0.0) is the 0-evidence limit of the same cause; FB-U1 errors come from later prefix words (14 / 20) and s_1 < 0.90 commits; ACI drifts to 0 because the LTT keeps the observed error rate (0.011-0.013 per item) below its target 0.041.
- Recommended: session threshold never below `lambda_1` 0.90 and only with >= 3 block commits (else uncertified, rollback or offers); first-word commit unit; ACI out of the live threshold. Replay: FB-U1 1,005 / 1,068 commits, wrong / commits 0.0239 / 0.0272 (CP95 0.0334 / 0.0368); about 40 % fewer right committed words.
- Gap 504: the shuffled-label decoder is never confident (0 items with s_1 >= 0.90), so it cannot stress the commit guard. Proposed confident-wrong harm (fixed word substitution), forced (HX) and offered (HT) arms, non-vacuity measured on the stressor. Core GPU estimate about 10 h (8-12 h). No pre-registration written and no GPU job queued.

## [2026-12-04] query | Next commit-guard design revised after critique
- An independent critique of [next-commit-guard-design](questions/next-commit-guard-design.md) (`7d4f813`) said "sound with changes". The page now has a "Critique and changes" section.
- New headline from a full replay of the design (first-word block LTT, fixed floor 0.90, n_min 3): FB-U1 795 / 1,119 commits, 13 / 22 wrong (CP95 0.026 / 0.028), 11 / 10 of 36 sessions uncertified. H-nv futility line 300. Floor x n_min sensitivity grid added. The floor carries the result (median session threshold 0.90), and F is still 13 % wrong.
- Harm test: dose fixed at a coverage of 10-25 % of high-confidence first words (a 20-word swap would cover about 77 %), same-seed p = 0 baseline, primary measures post-harm precision, wrong commits before detection and detection latency; pre-check on held-out items.
- Seeds 2 / 3 are an in-sample replication; recommended a CPU-only held-out check on the saved T12 log-probs. First-word unit as a 1-word cap in the prefix path; gap 507 is a precondition. Core GPU about 10 h (worst case 10.6 h, cap 14 h). No pre-registration, no GPU job.

## [2026-12-04] setup | Records: typing-page prefix fix done; next commit-guard plan reviewed; new gap 509 (R-77)
- Closed P2-83 and gap 507. `0147887`: the typing page shows only the first `n_words_committed` words of a prefix commit; a count of 0 or an invalid count types nothing. Independent review: clean (24 edge cases agree across the typing page, AAC bridge and React). `0f1ba27` follow-ups: React bigint counts, withheld entries keep no counts, label "first 1 of 4 words", own-code rule in `docs/typing-ui.md`, informative non-normative note in FEP-0001. CI green. React 34, Python 181 passed, 1 skipped.
- New gap 509 (P1-27; low / medium; owner / spec decision): FEP-0001 does not define the commit-extent keys. The conformance `acted_texts` (Python and Rust) reports the whole `shown[0]`, correct by the current spec. If option (A) of the RC checklist is carried out (D-18, RC5), `acted_texts` must cut to the count and withhold on an invalid count, with new vectors.
- P15-91 / P15-92 (gaps 504, 505) now in progress. Design `7d4f813`, revised `8a53765`. Pre-registration `experiments/2026-12-04-commit-guard-v2/plan.md`: `c023f34`, cold review `44909a8` (REVISE), Revision 1 `1f6936f`, re-review `dbfdee4` (APPROVE with changes), Revision 2 `45fa2c4` (no-harm frozen branch HX0, budget, two disclosures).
- Gap 506: the plan makes ACI a monitor only, with a dated decision note. The gap closes when the plan is approved and carried out.
- Open before approval: the GPU-cap rule gives HN only for HX / HT, not for an unfinished HX0 run. Preconditions before the GPU start: 1-word cap in the library with Python / TS / Rust parity tests (reviewed), runner code and CPU tests (reviewed), owner approval.
- D-23 updated with three owner questions (core only or + FB-U2; harm thresholds; T12 check block). Recommendation: core only, accept both.
- Tracker and dashboard updated: 480 of 823 countable tasks done, 303 todo, 40 in progress, 50 externally blocked.

## [2026-12-05] setup | Records: word-cap review, release readiness and next GPU gates (R-78)
- The GPU queue is idle. Recorded D-23 as decided using amendment 1. Core-only scope remains subject to the runner review, green CI and the S8 pseudo-session dry run.
- The [word-cap review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-word-cap-review.md) failed on a base COMMIT that bypassed the cap in Python and Rust. Fix `e335c3d` passed independent re-review. Locally, 29 Python tests, 7 Rust tests and 476 Python/Rust golden decisions passed. CI on the fix was pending at the records pass.
- Release PR #2 has merge conflicts with `main` in the Python and TypeScript changelogs. The GitHub release environments already require reviewers. The owner still needs registry Trusted Publishing setup and the separate approvals for release and weight upload.
- Tracker and dashboard updated: 481 of 824 countable tasks done, 303 todo, 40 in progress and 50 externally blocked. No new owner decision.

## [2026-12-05] setup | Commit Guard v2 runner review (R-79)
- Independent runner review `5a28560` failed. All 40 original CPU tests passed. Six new gaps (510–515) track the findings. D-24 covers the exposure rule and the six-session cutoff.
- Fix `1cc5730` rejects undefined error rates and compares inclusive boundaries exactly. It passed cold re-review and 47 CPU tests. The S8-only harness `3667683` passed cold re-review and 21 synthetic tests. The real S8 run remains pending. Both code commits awaited CI at the records pass.
- The queue is idle. Repair branch recovery next. The [dashboard](progress/index.html) shows 482 of 831 countable tasks done.

## [2026-12-05] setup | Parallel review fixes and rolling roadmap (R-80)
- [Dashboard](progress/index.html): prior completions, recent completions and unfinished work have distinct segments. The count of new task IDs uses the Git snapshot at the 24-hour cutoff. Build and browser checks passed (`9c8dfc5`).
- `cc61efd`: verified the parent seed and complete session prefix during interrupted branch recovery and before fitting. Cold re-review passed.
- `5b6370a`: T12 verifies the bytes it consumes and preserves the first published aggregate. Cold re-review passed. The T15 input and summary paths remain open.
- The GPU is idle. D-24 and five aggregate CI results remain pending at this records pass.

## [2026-12-05] setup | Frozen inputs and experiment report recovery (R-81)

- Three tasks passed CI and closed in `92efe9a`. These cover the 24-hour dashboard, the harm-rate calculation and branch recovery.
- The CI fix in `cec86a1` isolates the viewer's temporary files. Independent review and two focused tests passed.
- T15 now checks its four frozen inputs before it loads the decoder (`dc49171`). Independent review and 15 focused tests passed. The broader local run passed all 86 tests for the runner, inputs and branch recovery.
- Two reviews found cases where an interrupted or overlapping report could change the outcome. The final fix (`9b82661`) passed independent review and 52 focused tests. The reviewer also recovered a valid report produced by the older runner. All inputs were synthetic. No research GPU job ran.
- The complete local check of the final code passed all 123 synthetic CPU tests, including 71 broader runner and branch-recovery tests.

## [2026-12-05] setup | Report recovery CI closeout (R-81 addendum)

- The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47569842972) for `9b82661` passed at 21:25:14 UTC. This closed P15-100 and gap 515 after the independent review and synthetic tests recorded above.

## [2026-12-05] setup | Continuous work between rounds

- Clarified the November 30 decision in [AGENTS.md](../AGENTS.md) and the [cycle rules](questions/autonomous-cycle.md). A live session proceeds after review and records. A one-round request ends after records. Pause and stop requests take effect when received.
- Gauss is implementing P15-99 restart accounting (gap 514). P15-100 closed in `fb03d90`.

## [2026-12-05] setup | Restart accounting under CI

- Cold review passed for `52307c3`. All 142 synthetic CPU tests passed. See the [finding 5 follow-up](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md#follow-up-for-finding-5).
- P15-99 and gap 514 remain in progress while the [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47578152621) runs.

## [2026-12-05] setup | Restart accounting CI closeout

- P15-99 and gap 514 closed when the [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47578152621) passed for `52307c3` at 2026-12-05T22:52:49Z.

## [2026-12-05] setup | Mixed-seed acceptance report under CI

- P15-101 tracks review item 24 under P15-96. The mixed-seed HT report uses the recorded challenger decision. Cold re-review passed for `9f97d85`, including both compatibility cases with the `52307c3` writer, 54 focused tests and 36 ordered cases. See the [review evidence](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md#follow-up-for-review-item-24).
- The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47579555977) is pending. P15-96 and D-24 remain open.
- Gauss confirmed that all 157 masked synthetic CPU tests passed on the three reviewed blobs for `9f97d85`. Aggregate GitHub CI is pending.

## [2026-12-05] setup | E2 public claims audit started

- Gauss is auditing E2 public claims against the preregistered evidence. P15-87 and gap 445 are in progress.

## [2026-12-05] setup | Section 16 event report and pre-replay checks

- P15-102 tracks `50ccbd8` under P15-96. The independent review passed 61 focused tests. Both generated cases (0 and 45 exposed items in total across 12 sessions) matched the item logs. The review verified same-seed baselines, repeated events and restoration of legacy reports. All 214 tests in the experiment directory passed on synthetic CPU inputs in 423.83 seconds, with no failures or skips. The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47580832463) is pending.
- P15-89 (gap 466) is in progress. Herschel is implementing checks before reusing a stored pre-replay result. The work uses synthetic CPU inputs.

## [2026-12-05] setup | Published amendment and runner review fixes

- The sole publisher pushed D-24 and the Git rules in `d181118`, P15-89 in `7b873d3`, P15-94 in `4160824` and the P15-90 changes in `043c3c7`. The [aggregate tests](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) cover that head.

## [2026-12-05] setup | Aggregate CI for the pre-replay check, ledger audit and Plan B fixes

- The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) passed on `043c3c7` at 2026-12-06T06:51:15Z. P15-89 (gap 466) closed for the reviewed pre-replay check in `7b873d3`. P15-94 (gap 508) closed for the anchored ledger audit in `4160824`. The Plan B fixes passed CI. P15-90 (gap 467) stays open until the next E0 plan includes a C2 control or documents the rationale. Real-data launch remains on hold.

## [2026-12-06] query | Whole-runner review and GPU admission

- Independent synthetic runs found recovery cases that could change the experiment verdict. See the [review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-whole-runner-review.md). T15 and T12 repairs are in progress. The reviewed queue entry in `8db4b59` is disabled.

## [2026-12-06] query | Close three follow-ups from the first commit-guard replay

- P15-84 and P15-86 close against the [published result](../experiments/2026-11-29-commit-guard-safety/results.md) and [independent checks](../experiments/2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md). The gate flagged both sets of 36 shuffled-label proposals. The reported null offers are unsuitable as evidence of intent.
- P15-85 closes with the calibration rule in `1c209a6` and the reviewed stop path.

## [2026-12-06] query | AAC history and local typing feedback replay

- P14-102 (gap 390) closed on `e8f7580`. The reviewed bridge serves up to five recent commits in order and preserves partial markers. All 38 bridge tests passed. The review did not exercise Grid in a browser. See the [AAC bridge guide](../docs/aac-bridge.md).
- P14-71 and P15-83 (gaps 310 and 399) closed on `e9215d9`. The [documented replay](../docs/typing-ui.md) feeds linked feedback into the update gate offline. Twelve focused tests and six independent generated CLI probes passed. An uncertain prompt preserved 118 known texts, one rejection-only decision and 82 block commits. A sure prompt supplied truth for one more decision. The CLI refused an inflated accept label, a copied final hypothesis and a whole check stream copied into the null input. These checks used local synthetic inputs. Ordinary hosted CI proceeds separately under `03da733`.
- Bohr started the cache-only WER checks for P15-28 (gap 97). The reviewed T12 recovery fix `e124e1e` is published. The published T15 correction `b275401` passed full-scope re-review. P15-96, P15-98 and P15-100 stay open pending the real S8 CPU outcome and runner CI. The GPU is idle. No new owner decision.

## [2026-12-06] query | Grounded WER, null-control outputs and two demo closeouts

- P15-28 (gap 97) closed on `078ea12`. The independent count reproduced all eight grounded WER rows. The T12 B1 difference from A0 was -0.0034 with a paired 95% interval of [-0.0086, +0.0021]. The historical 400/400 top-1 match stands. T12 fails registered H4 and H1. [Results](../experiments/2026-11-16-p15-06-halluc-bound/results.md)
- P15-18 (gap 13) closed on `28140da`. The producer and eight scorecards cover uniform, frame-shuffled and swapped controls. The private-file check used metadata only and confirmed eight nonempty outputs. [Evidence](../experiments/notes-2026-12-06-null-control-outputs.md)
- P14-119 (gap 419) closed on `f9489e0`. Eight tests passed. All 12 demo corrections joined to the saved scores. The demo writes the stream only when the user opts in. [Guide](../docs/typing-ui.md)
- P15-11 closed on `5f6f20f`. All 25 tests passed. The Edge check measured a 320-pixel viewport and 320-pixel scroll width. The replay reports 50 wrong commits per 6,720 items (0.74%) and 50 per 56 commits (89.3%). [Demo](../docs/demo.md)
- P15-16 (gap 4) remains under metadata-only eligibility investigation. S8 passed in `d07986c`. The preregistered runner CI and queue admission checks remain before the approved core job can launch.

## [2026-12-06] query | Collector input, pointer dwell and typing-page acceptance

- P14-35 (gap 111) closed on the reviewed Collector subscription (`ffe50d1`) and dwell and score display (`0f505c8`). Independent checks followed retained and live decisions, compared both exporters with a second output and confirmed redacted decisions typed no text. The headless Edge probe exercised cancellation, one selection per hover and keyboard actions. It verified zero and missing scores. The local suite passed 41 checks, including all 11 axe states. A fresh headless Edge screenshot showed the frozen UI. The subscription uses plain IPv4 loopback. Dwell works with devices that drive the OS pointer. P14-36 tracks usability with people. [Typing guide](../docs/typing-ui.md)
- The [historical hosted job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912/job/145984062134) ran both browser replay and axe checks without skips. At 09:28 UTC the [Collector run](https://github.com/zhangzibo/fidetype/actions/runs/47632519785) and [dwell run](https://github.com/zhangzibo/fidetype/actions/runs/47632946934) were queued.
- P14-75 started. P15-16 remains open after the [metadata-only feasibility study](../experiments/2026-12-06-p15-16-cache-feasibility/feasibility.md) in `2e45105`. Independent labelled held-out inputs are still needed. S8 passed in `d07986c`. The approved core job awaits [runner CI](https://github.com/zhangzibo/fidetype/actions/runs/47630193738) and queue admission.

## [2026-12-06] query | Correction keyboard, explicit local speech and E2 wording

- P14-75 and gap 314 closed on `a1b3ddd`. Headless Edge exercised the on-screen keyboard at 320 and 375 CSS pixels, switch-style key events, pointer dwell, draft preservation and saving. A synthetic voice provider verified explicit per-commit speech, prefix clipping and refusal when only remote voices were available. Four focused browser regressions passed in independent review. The local suite passed all 42 tests. Acoustic output and physical-device performance were untested. [Typing guide](../docs/typing-ui.md)
- P15-87 and gap 445 still showed as in progress. The independently reviewed audit in `a02d0d3` covers README, docs, the research page rendered by the site, and the wiki overview. The published comparison describes learning with simulated feedback, similar gains from the simpler rule and smaller self-training gains. Zero scored commits left safety after updates untested. The all-green job passed at 2026-12-06T06:46:31Z. [Wording audit](../experiments/2026-12-02-e2-analysis/results/notes-2026-12-05-public-wording.md), [published results](../experiments/2026-12-02-e2-analysis/results.md) and [CI result](https://github.com/zhangzibo/fidetype/actions/runs/47618282309/job/145986935942).
- P15-16 remains open for independent labelled held-out inputs.

## [2026-12-06] setup | Core commit-guard replay admitted and running

- The independent T15/T12 re-review and all-green job on `b275401` closed P15-96/gap 511, P15-98/gap 513 and P15-100/gap 515 at 09:46:00 UTC. The real S8 dry run passed in `d07986c`. [Independent addendum](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-runner-review-addendum.md), [S8 receipt](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-s8-dry-run.md) and [runner CI](https://github.com/zhangzibo/fidetype/actions/runs/47630193738).
- The queue admitted the approved 15-hour core job in `084068e`. Attempt 1 started at 01:47:20 PST (supervisor 43648, worker 41908). At 01:47:25 the worker logged stage `all` on `cuda` with PyTorch `2.9.1+rocm7.2.1`. P15-91 and P15-92 remain open for the experiment results. The tracker records the detached attempt once, under P15-91, with duration pending. [Freeze and run controls](../docs/archive/handoff-2026-11-13-to-2026-12-07.md#update-2026-12-06-0149-pst--core-gpu-replay-running).

## [2026-12-06] query | Published AsTeRICS Grid replay

- P14-101 and gap 389 closed in `0a2f1a3`. The published AsTeRICS Grid in headless Edge 158, with an offline profile and local synthetic replay, displayed the full commit "how are you" and the prefix "more water …". Both matched the bridge output. [Setup and screenshot](../docs/aac-bridge.md).

## [2026-12-06] query | AAC correction feedback and Collector stream joins

- P14-104 and gap 392 closed in `c53f35c`. The Grid live element reads the bridge. Corrections and deletions are saved locally against the original decision on the typing page when recording is enabled. Five focused tests passed, and the normal CLI was checked on synthetic logs. [Correction guide](../docs/aac-bridge.md#save-a-correction-on-this-computer)
- P14-120 and gap 420 closed in `12d8067`. Feedback joins to complete consecutive streams with distinct IDs and matching input references. Ambiguous files are refused. Simultaneous streams require separate files. Bohr independently verified all 30 join tests and generated cases from the actual Collector exporter. [Join guide](../docs/typing-ui.md#join-the-rows-to-the-decoder-output)
- No new owner decision.

## [2026-12-06] query | Core GPU attempt ended and queue idle

- `p15-cg2` exited 0 on attempt 1. Its terminal `run.log` timestamp was 12:14:18 PST (20:14:18 UTC). From supervisor start at 01:47:20 PST, the detached job took 37,618 seconds (10.45 hours). The queue is idle.
- The runner's core `P` and combined `HV-pre` labels await Bohr's independent result review. Herschel owns the separate T12 CPU replay. P15-91 and P15-92 remain open.

## [2026-12-06] query | Independent core and transfer result reviews

- The [T15 review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t15-cold-results-review.md) reproduced the core pass on both seeds and the combined `HV-pre` label for both harm arms. Containment remains unestablished.
- The [T12 review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-cold-results-review.md) reproduced the transfer failure among committed words. The [fixed-cutoff follow-up](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-error-analysis.md) asks whether block composition or poor transfer of the score could explain the errors. The cause remains open.
- Gauss started P14-121 (gap 421) on CPU. P15-91 and P15-92 remain in progress. The GPU queue is idle.

## [2026-12-06] query | Reviewed typing and AAC work, guard design and open research questions

- P14-121/gap 421 closed with the runnable frame-feedback example and two independently reviewed checks (`25fd8c0`). P14-72/gap 311 closed in `6a81ca8`: eight focused tests and an independent live CLI check in Edge verified that guesses appear before a segment ends, stay separate from typed text and have rate-limited announcements. [Frame example](../examples/join_frame_feedback.py) and [typing guide](../docs/typing-ui.md).
- P14-103/gap 391 closed in `767d2c4`. Independent review verified opt-in delivery of literal Unicode to an isolated standard Windows child edit control. Compatibility with individual AAC applications remains unverified. Gauss is implementing P5-57/gap 453, the offer activity gate, with Bohr reviewing. [Windows field setup](../docs/aac-bridge.md#insert-text-into-a-windows-field).
- The independent result checks in `9096f81` and finished report in `d90ef61` support closing P15-92/gap 505 for the guard design. Its CPU replay removed certification on zero evidence and met the commit-precision target. The design fed the preregistration, and the feedback-updated T15 runs had upper error bounds of 3.76% and 3.75% among commits. P15-91/gap 504 stays open: seed 2 failed the precheck and seed 3 reached 4.61% against the registered 10% stress minimum. Containment remains unestablished. [Design replay](../wiki/questions/next-commit-guard-design.md#4-expected-effect-exploratory-replay) and [checked report](../experiments/2026-12-04-commit-guard-v2/results.md).
- T12 failed the registered precision criterion (14 wrong among 103 commits). The retrospective fixed-cutoff comparison could not distinguish block composition from poor score transfer. P15-103/gap 516 tracks that unresolved question separately. [Fixed-cutoff comparison](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-fixed-cutoff-comparison.md).

## [2026-12-06] setup | First private weights backup verified

- The owner selected the private destination under D-25 and authorized its creation. A fresh remote checkout of `4276ce22dcc10666bc5d3499cb8aee8d4ab5d6e8` matched all six SHA-256 digests on the independent allowlist. Both generated-input inference probes passed.
- The snapshot contains `toronto-semg-cnn` at its original release checksum and the `willett-hw-v2` tensors without session normalization. Both latest CG2 research models remain local pending the owner's separate decision on the output-licence entry. No public release took place.

## [2026-12-06] setup | Cross-CLI resume and machine-switch audit

- The audit found all seven registered weight files locally. Two inference exports are backed up. The older local folders `t15-m4-13`, `t12-v2` and `kt-semg-lda` have confirmed weight licence entries. Check each file's eligibility and test restoration before including it. Both CG2 models await the D-25 output-licence decision. [Weights audit](../docs/weights-licence-audit.md) and [decision queue](questions/decision-queue.md#d-25-follow-up-open-2026-12-06).
- All 23 project Claude notes matched their mirror by hash. Older notes conflict on worker limits, Git publication and status reporting. The startup prompt in `d70fe9e` directs both CLIs to the authoritative shared handbook, handoff, tracker and decision queue. Claude memory is optional.
- P14-122 and gap 422 closed in `f42ea75` following a passing recheck. The generated typing session had eight prompted commits. Three of five comparable feedback labels agreed with the prompt, and three commits had unknown agreement. [Typing guide](../docs/typing-ui.md) and [regression test](../tests/test_feedback_label_quality.py).
- Before switching machines, reconcile the local holdout backend amendment, runner and test, and the offer-activity eligibility note. The [handoff](../docs/archive/handoff-2026-11-13-to-2026-12-07.md#update-2026-12-06-1937-pst--backup-coverage-and-machine-switch) lists their paths.

## [2026-12-06] setup | Windows scheduler verified on dependent CPU work

- `Fidetype-Roadmap-Followups` runs every minute under a limited interactive principal with one reserved CPU worker, Nash. Use `pause` for an explicit stop. After a status question, the active job continues and the foreground orchestrator uses `renew` once the pending briefs are checked. [Dispatcher commands](../tools/session/followups.md)
- The first native delivery blocked before any work writes. Its claim was retired. After the fix in `da014bb`, the first scheduled send returned Windows result 0. The entry audit recorded a pass. At 20:49 PST the scheduler sent `holdout-wrapper-implementation` and Nash acquired its lease. The generated-input smoke check waits for that job to pass.

## [2026-12-06] setup | Show engineering and outside dependencies

- Added the remaining-work split in `589f7ca`. All 370 then-open tasks appeared once, including all 50 externally blocked items. The narrow-screen check passed.
- Closed SDK retry handling (`8319f80`) and recording-level feedback identity (`bd25db0`). The refreshed dashboard shows 520 of 838 countable tasks done. Device metadata conversion and streaming benchmark scoring are in progress.

## [2026-12-06] setup | December 13 engineering target

- Recorded the owner's next-weekend checkpoint with a baseline of 255 engineering-only open tasks. After the first two integrations, 253 remain, plus 54 mixed tasks.
- Closed per-unit commit-event benchmark scoring (`92c9236`) and per-channel MEG units (`835c87f`). Updated the category dashboard and assigned the next SDK, device and trust-layer work.

## [2026-12-07] setup | Resume continuous roadmap work

- The finite overnight worker queue drained. Activated the owning thread?s continuous roadmap goal through December 13 and sent a fresh assignment from the backlog.
- Published React corrections and feedback export in `cc6d12a`. Both independent component reviews passed, including a real Python decision-log join.

## [2026-12-07] setup | Separate control evidence and report exposed-bank offer retention

- Closed gaps 497 and 453 within their recorded scope. Gap 517 tracks the independent-target cohort. Review covered independent control counts and aggregate denominators. The local GPU queue has no approved pending job.

## [2026-12-07] setup | Unicode handling and device replay timestamps

- P5-54 closed in `6d37584`. Six Unicode fixtures covered composed and decomposed accents, emoji, CJK and whitespace; Python and Rust agreed on all 482 decisions in the full parity suite. The sender-side replay change shipped in `16ae5e0`; P4-26 remains open while the receiver integration is reviewed. P6-16 has an implementation assignment. The goal remains active.

## [2026-12-07] setup | C++ SDK and bound holdout training wrapper

- The reviewed header-only C++ SDK wrapper shipped in `97d6e6e`. Local C++11 builds ran the example and ownership tests through both CMake consumer routes. The required hosted Linux, Windows and macOS gate is tests run 47882651357, so P2-71 remains open. The holdout training wrapper shipped in `a578607` after 18 focused tests and an independent three-session checkpoint recovery check. No GPU run was started. The receiver timestamp review found stale adaptive feedback after a session reset; the sender-side checks remain published.

## [2026-12-07] setup | Receiver timestamps and benchmark metric passed review

- The revised P4-26 collector path passed its synthetic transport and adaptive-feedback recheck. Automatic approval review rejected publication of its eight files to main, citing a Git hold. The files remain local while the owner considers the scoped approval request. P6-16 passed independent normal-entry scoring review, including 86 focused tests. A separate mock found an approval-state race in the scratch scheduler change; the live dispatcher was left unchanged.

## [2026-12-07] setup | Device bridge assigned and calibrated decision parity reviewed

- P4-48 is assigned for a bidirectional ROS 2 data bridge. P5-53 and P5-56 passed a local Python and Rust comparison using a published calibrated guard and generated candidates. Their files await integration. P4-34 returned to the author because a custom filter can produce infinite delay in JSON metadata. The revised follow-up dispatcher passed independent mock review, including mid-scan approval changes. Live deployment remains pending.

## [2026-12-07] setup | On-device frame decoding started

- P5-51 moved from six generated Python reference cases to implementation of the Rust frame-to-decision path. P4-34 revision 2 returned for independent review. The hosted C++ build was still queued.

## [2026-12-07] setup | Signal delay and C frame copying passed review

- P4-34 passed on the revised signal pipeline. A custom filter with a transmission zero now produces valid JSON metadata. P2-69 passed with an external C99 consumer that retained both copied rows after the validator was destroyed. Both await integration. The P5-62 provider design is assigned under D-21. Independent design review precedes implementation.

## [2026-12-07] setup | Onset detector follow-up and ROS 2 implementation

- P4-48 has a local bridge implementation for independent review. P4-12 starts with a plan to measure false detections on low-activity forearm signals. The proposed P5-62 design needs changes to preserve selection indices and ordered decisions. An independent generated example found mismatched source texts in P15-48 decode preparation. Both findings went back to the authors.

## [2026-12-07] setup | Offer design and tune-input binding passed re-review

- P5-62 cleared independent design review. Implementation now uses the normal typing and live paths. P15-48 decode preparation passed 63 generated CPU tests and a recheck with swapped same-session texts. The tune-key validator remains a separate dependency. The fit stage and P5-51 frame decoder are frozen for review. P4-12 has a plan and generated-input code awaiting review. No held-out outcome or GPU run is reported.

## [2026-12-07] setup | Rust frame decoding and ROS 2 review results

- P5-51 passed an independent comparison of the Python and Rust built-in decoders on 36 generated cases. P4-48 passed both directions locally; the two DDS tests skipped because the middleware is unavailable. Both remain local. P4-39 now records the low-rate cutoff through the live CLI and waits for review. P4-12 preregistration and synthetic plumbing passed review; real outcomes wait for the committed plan. P15-48 tune fitting passed its isolated review. The three-device replay is assigned.

## [2026-12-07] setup | Live cutoff review passed and collector installer work started

- P4-39 passed the installed CLI check. A wrist preset at 250 Hz reported the same 112.5 Hz cutoff in the capture and at the console. P5-62 now has a frozen implementation for independent review. P4-12 has a frozen study runner with generated-input checks. The P15-48 draw review found a stale-cache risk when the fitter or guard implementation changes; the author is fixing it. The collector installer and the SDK quickstarts have active assignments.

## [2026-12-07] setup | Three-device replay and collector installer reviewed

- P8-03 passed on generated inputs through all three adapter routes, one collector and the browser UI. Real replay and a rights-cleared video remain open. P14-95 passed its local installer review; the setup-driven install, upgrade and uninstall gate remains on Windows CI. The revised P15-48 draw stage passed the resume and fit-binding recheck. The archive producer and terminal report have separate assignments. P4-12 and P5-62 have revised implementations awaiting rechecks. Reviewed changes remain local while the Git approval is pending.

## [2026-12-07] setup | Offer consent and onset-runner recovery passed rechecks

- P5-62 revision 3 passed its independent consent recheck using generated offers and a fake hosted endpoint. P4-12 passed after making resource-limit stops durable and preserving the fitted model across interruptions. The held-out study still requires a committed plan. A fresh reviewer is following the three-language guide from the checkout. C# validation through the C ABI has started under P2-05. No packages or GPU studies were launched.

## [2026-12-07] setup | C# validator and holdout report ready for review

- The C# validation consumer is frozen for review against the published C header. Its author compared 66 public conformance files against the C library. Kotlin work is assigned separately. The holdout terminal report is ready for independent review using generated summaries. P14-38 started on multilingual safe-WPM and effective-WPM entry points. A newcomer is checking the three-language first-stream instructions. The C++ workflow has queued jobs on all three platforms.

## [2026-12-07] setup | Managed SDK validators and holdout reporting passed review

- The C# and Kotlin validators passed independent review against the C ABI. The Kotlin test used a local JVM. Android device, IME and Windows TSF coverage remain open. P15-48 terminal reporting passed revised generated tests at the inclusive 5% safety boundary. The archive consumer returned to the author after review found that it could reopen a different split after verification. The P5-60 gated versus ungated non-target comparison is assigned.

## [2026-12-07] setup | Archive reader passed recheck and remote AAC access started

- The P15-48 archive reader passed after it began hashing and parsing the same split bytes. The registered real tune-only smoke and other GPU admission gates remain open. The adapter examples are ready for review. P14-105 is implementing authenticated remote access for a second AAC device. The full P14-38 benchmark integration builds on the locally reviewed P6-16 scorer. The four original reviewed files have a checked copy in the temporary fidetype-language-scoring-base directory; re-review the combined behavior before integration.

## [2026-12-07] setup | Private three-device replay and AAC access review

- A private replay using local implant, wrist and MEG exports produced three browser cards under the same uncalibrated example configuration. This is a software wiring observation. Independent review found an output-file handling issue in the wrist preparation command; the author is fixing it. The authenticated AAC bridge passed local review. The P5-60 protocol and scorer passed before any new real-data outcome. P5-58 and P6-15 have separate assignments. The published C++ wrapper passed Windows and Linux CMake jobs; macOS was queued.

## [2026-12-07] setup | Preview and two-label comparison passed local review

- Independent review reproduced ten per-run P5-58 comparisons on public aggregate counts, with 4,495 items per run. The runs were kept separate. The private P8-03 action-only preview passed review; it carries no participant text or efficacy claim. The wrist preparation fix has a revised freeze for review. P14-38 fluency scoring passed its nonfinite-threshold recheck. P4-35 is assigned for ECoG and fNIRS presets. P5-44 is assigned for within-user guard diagnostics. Changes await authorized integration.

## [2026-12-07] setup | Local integration checkpoint

- At base 804ca00, 114 path/hash entries across 23 local review receipts matched their reviewed files. The counts include work that still needs real data, hardware or CI. Use the matching fidetype-<item>-review.txt receipt in temporary storage for each scoped change. Integrate the multilingual scorer and communicated-information option as the combined P14-38/P6-16 stack. P6-15 needs a recheck of study identity and missing arms. The P8-03 wrist exporter passed its revised review. The publication approval is still pending.

## [2026-12-07] setup | Timing-control input checks and text-output handoffs

- The P6-15 timing-control runner passed revised checks for study selection and complete participant arms. Card integration will build on the reviewed multilingual scorer. P3-03 has a Windows text-output implementation for review in a process-owned text field. P4-35 sensor presets and P5-44 user checks reached independent review. P14-111 is assigned for optional typing-feedback protection and retention; tests use generated files only. Preserve the reviewed P5-62 typing paths when integrating those changes.

## [2026-12-07] setup | Holdout tracker reconciled with the registered study

- The tracker still listed P15-48 as todo after the training-wrapper commit and local archive, fitting, draw and report reviews. Its start is anchored to the first recorded preregistration on November 23. The study remains in progress. It needs the reviewed tune-key validator, real tune-only smoke and registered run admission before training. P3-03 Windows text output and P5-44 returned to their authors with scoped review findings.

## [2026-12-07] setup | Platform packaging and follow-up replay work

- P14-94 now has local platform packaging work. The native macOS and Linux package gates require matching runners. P15-71 continues from published retrospective correction evidence into a prospective feedback replay. P6-17 can now use the completed P15-81 evidence where populations and outcomes match. The GPU queue is empty. The C++ wrapper passed its Windows and Linux CMake jobs; the macOS result was still queued at the latest check.

## [2026-12-07] setup | Installer artifacts reviewed and feedback replay prepared

- The macOS and Linux packaging work passed checks on available build inputs, archives and launcher dispatch. Native install and startup still require target runners. P15-71 has a prospective replay plan and runnable generated-data checks. The timing-control card review found that held-out references could change without changing counts. The ECoG and fNIRS review found that the live input could label samples with the wrong units. Both findings are with the authors.

## [2026-12-07] setup | Optional device support in the Windows installer

- Assigned the optional device installer work after the feedback-storage review. Preserved all five reviewed collector-installer files before the next edits. The feedback-storage and correction-replay authors have the latest findings.

## [2026-12-07] setup | C++ SDK verified on Linux, macOS and Windows

- Closed P2-71 (gap 476). The published wrapper at 97d6e6e passed all three platform jobs on descendant a578607 in hosted run 47882794306. Each ran the C++ example and the handle-ownership test using both the installed package and the source-directory route. The same three jobs passed again at 804ca00. P4-35 revision 2 and P6-15 scorecard integration passed local cold review. Real timing-only measurements and Git integration remain open.

## [2026-12-07] setup | MNE replay adapter and on-device trust review

- Assigned the MNE Raw replay adapter and the Raw-to-decoder-to-NTS example. The integer trust path is ready for independent review on its supported model bundles. The correction replay passed the generated-input recheck; actual cohort measurement remains open.

## [2026-12-07] setup | Toolkits, calibration bounds and trust diagnostics

- Assigned the BCI2000 and OpenViBE process-separated adapters. The public temperature-fitting change reached cold review. The third trust-diagnostic revision passed independent source review after fixing how refused permutation fits are counted. The original public benchmark draft needs corrected prefix scoring and portable input instructions.

## [2026-12-07] setup | LSL interoperability status and catalogue link

- The published LSL guide already discloses the native LabRecorder and OpenViBE checks as untested, which meets the documentation option for gap 490. This closes the documentation task only. Assigned the stale LSL catalogue link to the MNE adapter author so one worker can regenerate the shared table.

## [2026-12-07] setup | Paired replay measured across 40 speech sessions

- The single-thread CPU command completed on 120 speech trials from 40 sessions. The timing covers precomputed decoder output through word decoding, policy and a local application sink. The paired timing and scoring figures still need review against the final code and input recipe. Two reviewers passed the prospective correction scorer on generated data. The split user-check fix passed an independent runtime recheck.

## [2026-12-07] setup | Fixed-point decisions and temperature fitting passed local review

- Independent tests covered the temperature limit and the fixed-point decision path. Five of ten model bundles support fixed-point execution. On the supported golden cases, decisions agreed in 236 of 236 comparisons using the same quantized inputs, and in 235 of 236 against the original float inputs. Embedded timing is still missing. The next assignments cover participant reporting in the P300 demo and a pause/resume check of the actual training code.

## [2026-12-07] setup | Feedback storage protection and toolkit replay

- The revised feedback store passed the independent check for conflicts with decision output and for plaintext permission warnings. The MNE adapter now runs generated RawArray data through the decoder, writes NTS and reads it through the collector. Its catalogue and cold review continue. The optional Windows components and second paired speech measurement are in review. Assigned validation of the high-density EMG preset.

## [2026-12-07] setup | Training resume comparison and participant-level spelling report

- The resume comparison and P300 participant report have implementation changes. The public adapter catalogue also needs metadata for the earlier ROS source. Saved its prior candidate and assigned its metadata to the same worker as the MNE and toolkit rows.

## [2026-12-07] setup | Paired benchmark and installer component reviews

- The benchmark reviewer verified the paired aggregate and rendered table on 120 trials in 40 sessions from one participant. In the measured replay, the guard reduced wrong commits from 80 to 3 out of 120 trials. The reviewer checked the output archive and reproduction logic without rerunning real timing. Optional Windows components passed the disposable-target review. Setup-driven install, upgrade and uninstall remain open. Assigned marker-free pause segmentation and the collector logits latency target.

## [2026-12-07] setup | P300 participant results and toolkit input routes reviewed

- The original P300 study replay yielded 288 pooled commits and two wrong commits in 468 test characters. None of the 13 participants had the 95 held-out calibration items needed even with zero errors for the stated simultaneous target. The reviewer checked the anonymous aggregates. The BCI2000 and OpenViBE input routes passed generated process-boundary tests. Native application capture remains unverified. The MNE terminal-marker fix is back in review.

## [2026-12-07] setup | MNE catalogue reviewed and calibration study assigned

- The MNE adapter and combined catalogue passed cold review, including optical density units and terminal annotations. The high-density EMG check measured the effect of common-average referencing on a public recording. The recording was entirely in warm-up and had no independent quality labels. A longer recording and false-flag evidence remain open. Assigned a simulated power comparison for the self-teaching check block and a prospective matched decoder-training comparison.

## [2026-12-07] setup | Collector latency, preset compatibility and CPU resume verified

- The strict 50 ms collector gate passed on generated implant logits with p95 added latency of 13.071 ms for file, 13.443 ms for WebSocket and 8.930 ms for LSL in an independent run. The new preset compatibility checks and the CPU training resume comparison passed local review. The preliminary marker-free KT-sEMG development replay made one offer and no commits; none of three reference boundaries matched within two seconds. The GPU comparison, hosted gates and Git integration remain open.

## [2026-12-07] setup | Marker-free decision cap fixed and transfer study design in review

- The marker-free segmenter now respects a one-decision limit even when one poll contains several pauses. The original development recording still missed all three reference boundaries. The CPU study of calibration check-block power passed independent review on generated sessions. The collector guide now presents a dated table of the measured transport latencies. Assigned native mobile conformance, beginning with Android, and the compact weighted dashboard.

## [2026-12-07] setup | EEG preprocessing comparison ready for registration

- The prospective EEG comparison passed a cold review of its training split, matched preprocessing arms and generated execution. It uses the study's original training recordings on CPU and keeps final-test recordings reserved. The real comparison must wait for a committed plan. A second high-density EMG excerpt supplied post-warm-up measurements but no independent clean labels. The new transfer analyzer and swapped-commit scorer received specific review findings.

## [2026-12-07] setup | Compact dashboard updated with effort and research outcomes

- Applied the two reviewed dashboard files in the local checkout and rebuilt the progress page. It shows weighted effort beside counts, keeps the 24-hour highlights and excludes outside blockers from the denominator. Three completed studies carry their documented negative outcome. Current tasks use the default size unless a size is recorded, so overall effort and count both round to 63%. The mobile package and collector soak harness are in review; the short soak exposed duplicate final decisions after LSL reconnect.

## [2026-12-07] setup | Learned-score corrections and collector reconnect behavior

- A short native LSL smoke reproduced reuse of three final utterance IDs during reconnect. The revised processor emitted distinct IDs for all twelve decisions. Its combined p95 added latency was about 295 ms, above the 50 ms target; it has no 24-hour verdict. The swapped-commit scorer now binds donor assignments to actual input records and passed its second review. The transfer analyzer now rejects comparisons that change both selection and source partition. The historical aggregates still cannot identify the cause of the T12 failure.

## [2026-12-07] setup | Workers resumed after usage-limit interruption

- The four worker threads reported usage-limit failures. The last recorded worker output before the interruption was at 12:22 PST. At 19:16 PST the orchestrator verified the failed threads and the empty GPU queue, then resumed the same assignments. The revised collector reconnect and peak-memory instrumentation passed its local review. The 24-hour run and its latency target remain open.

## [2026-12-07] setup | Reviewed integrations through 4f54056

- 23 commits after `804ca00` through `4f54056`. Four tasks and four gaps closed. The tracker now shows 533/838 countable tasks done and 51 external blockers.
- Closed P4-55 (gap 496), P5-58 (454), P8-07 (116) and P15-59 (236) on their documented reporting and design criteria.
- The parent publisher resumed scoped private-index commits. Remaining integrations and their open gates are recorded in HANDOFF and the roadmap.

## [2026-12-07] setup | Criteria reconciled through 3ee68a3

- 24 additional tasks and 24 gaps closed. The dashboard now shows 557/838 countable tasks done, with 51 externally blocked.
- P2-69 (474), P3-06 (37), P3-14 (163), P4-13 (22), P4-34 (342), P4-35 (343), P4-38 (404), P4-39 (407), P4-48 (449), P4-51 (491), P4-54 (495), P5-44 (241), P5-46 (252), P5-50 (297), P5-51 (298), P5-52 (299), P5-53 (301), P5-56 (347), P6-16 (268), P14-38 (117), P14-95 (383), P14-97 (385), P14-105 (393), P14-111 (401).
- The records distinguish device and hosted gates from locally verified engineering. Each closure links to its integration commit in the roadmap and closed-gap table.

## [2026-12-07] setup | Hold-out runners, Android IME and Debian package repair

- **P15-48**. 8d94bb3 binds tune keys and decode archives to the registered split and adds the fit, draw and terminal report runners. Generated checks cover the pipeline. The real tune-only smoke, queue admission, registered training and calibration-inclusive safe-WPM interval over 120 draws against 4.0153 remain open.
- **P3-03**. 6166ae8 exercised Windows TSF in a process-owned editor. 7644dde adds the scoped Android IME. All 58 generated commit-extent cases matched the Collector and the simulated API 34 editor received the intended text. Native Android instrumentation, system IME selection and focus routing remain open, along with the macOS and IBus backends, Apple BCI HID bridge and remaining file and analytics exporters.
- **P14-94**. 53669a4 added native package builds and install smoke tests. Hosted macOS passed on 3ee68a3. Ubuntu rejected a PAX header. 0af14b8 fixes the Debian tar format and preserves long names and symlinks. At the 20:03 PST check, Ubuntu was building the package in run 47983497083. Native installation and both launcher checks were pending. [Hosted desktop package run](https://github.com/zhangzibo/fidetype/actions/runs/47983497083)
- No additional tasks or gaps closed.

## [2026-12-07] setup | Calibrated replay quickstart published

- P8-02 commit `7be21ee` adds a reviewed Python, C and TypeScript walkthrough. All three agreed on the actions and scores for 48 generated decisions (17 commits, 8 offers, 23 withholds). The public Study A counts cited in the guide come from the earlier published analysis.
- Bohr owns the remaining adapter routes, followed by independent newcomer replay on eligible public inputs. P8-02 remains in progress.
- Hume owns the P2-67 queue deadline and process-tree cancellation. After review and publication, the checkpoint entry needs its own review before guarded dispatch. The registered GPU comparison is outstanding.

## [2026-12-08] setup | Newcomer replay and adapter examples complete

- Closed P8-02 on `7be21ee` and `6e35277` after fresh usability review and independent licensed public replay. All 24 implemented adapters have examples. The Python, C and TypeScript commands agreed on the displayed scores and actions for 468 test characters: 288 commits, 180 withholds and 2 wrong commits.
- The tracker now records 558/838 done and 51 externally blocked.

## [2026-12-08] setup | Plan B checkpoint recovery verified

- Closed P2-67 and gap 468. [Plan B CPU checkpoint resume](https://github.com/zhangzibo/fidetype/actions/runs/48020023611) passed on `7050b75`. The generated GPU run started at 00:30:09 PST, ended at 00:30:42 PST and exited 0 on attempt 1. Resumed-to-control and control-to-control maximum differences were both zero. Published result `e28c154`.
- All five queue jobs are done and the GPU queue is idle. Tracker totals are 559/838 done and 51 externally blocked.

## [2026-12-08] setup | Collector and CSV adapter

- The collector can limit provisional display updates (`61f277c`). The public CSV adapter passed configurable-column and quoting checks on generated input (`3f3e845`). An independent third-party CSV remains open. The next CPU assignments are P1-19 (message-specific spec checks) and P2-37 (GPU use outside the queue).

## [2026-12-08] setup | External watchdog and two study plans

- **P2-37** (`a4f3506`). The documented Windows attach command applies the queue watchdog disk and consecutive low-RAM rules to an identified external process. The reviewed generated CPU worker honored the pause marker. Unsupported hosts refuse attachment.
- **P5-12** (`985037a`). The reviewed plan fixes the false-alarm budget, paired streams, sensitivity and delay gates. Implementation and the generated CPU comparison require separate authorization. All outcomes and the default-change decision remain open.
- **P15-63** (`1bd42fa`). The reviewed signal protocol adds noise levels 0.05 and 0.10. Validate the runner on generated inputs, then verify split order, historical signal digests and real-track flags before scoring eligible systems. New versioned cards and their outcomes remain open.
- P2-37 and gap 323 closed. Gaps 19 and 244 remain open. The dashboard records 560/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Close the field-table checker and Control.id conformance gaps

- P1-19 / gap 319 closed on `c3e7a1e`. The documentation check catches planted field type and requiredness mismatches. Missing tables and columns remain under P1-20 / gap 320.
- P1-23 / gap 408 closed on `7131e38`. All three SDKs accepted repeated and absent control IDs and rejected numeric IDs. Each passed 56/56 vectors on the affected profile.
- Dashboard: 562/838 countable tasks done, 51 externally blocked.

## [2026-12-08] setup | Drift comparison, paired signal scorer and scheduler recovery

- **P5-12**. The registered CPU comparison started on 64455a6 under plan 985037a. Its six cells test the paired sensitivity, delay and false-alarm criteria. The reviewed runner consumed the full streams in a generated smoke check. Await the aggregate and independent review before recording a verdict or considering a default change.
- **P15-63**. The scorer in f5cb34a computes paired counts, bounds and commit transitions at noise levels 0.05 and 0.10 for already aligned flags from one system. Generated fixtures passed. Verify split order, historical signal digests and real-track flags before scoring eligible systems and issuing the cards registered in 1bd42fa.
- **Scheduler recovery**. 6cf6d6c preserves pending tickets and consent during a temporary owner usage limit. A scheduled tick stays held until an active, anchored foreground owner renews. The independent fake-transport review covered an automatic turn without a user message and a spent claim.
- Both studies remain in progress. The dashboard shows 562/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Registered drift comparison passed on generated scores

- P5-12 and gap 19 closed on `a18a82c` under plan `985037a` and runner `64455a6`. Positive registered result on generated scalar scores (a18a82c). The fixed 90/10 split passed all nine gates across 2,800 paired replicates. Null alarms were 10/1,000 and 36/1,000 at levels 0.01 and 0.05 (limits 19 and 70). Widening produced 196/200 post-change detections and four early alarms. At -0.25 SD the split gained one detection over the mean baseline (126 vs 125/200); both had 126/200 under historical early credit. At -0.5 and -1.0 SD, primary median delays were 115.5 vs 110 and 46.5 vs 46 items; historical medians were 115 vs 110 and 46 vs 46. All four delay ratios met the 1.25 limit. Participant and field performance remain unmeasured. The default is spread=False. D-26 leaves adoption to the owner. [Results](../experiments/spread-aware-drift/results.md)
- Dashboard: 563/838 countable tasks done, 51 externally blocked. P15-63 remains open.

## [2026-12-08] setup | Portable MEG paths, Windows saves and browser SDK test

- **P8-12** (`c9ca0d5`). Five MEG commands resolve their data roots from the environment or home directory and honor explicit overrides. The tracked-path check catches new home paths and checks distributed files. Historical matches outside those packages still require per-file classification and cleanup. A match count alone cannot establish full coverage. Preserve archived result values.
- **P2-24** (`8b49c6b`). The P15-48 trainer now uses logged replacement retries for latest.pt and best.pt. A generated Windows resume test held and released both targets. The active holdout JSON helper still replaces its target once for split, fit, archive, draw and summary files. Cover held receipt targets and verify the remaining save helpers for new runs.
- **P2-47** (`0f5aec2`). The public TypeScript SDK passed a local headless-browser test for a fetched generated stream and typed rejection of a frame before its header. The dedicated CI workflow and maturity entry landed. Confirm a passing hosted browser job and cite its run in the maturity evidence before closure.
- All three tasks and gaps 457, 281 and 333 remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Paired null replay, Windows JSON saves and Linux Release CI

- **P6-17**. 58af516 adds paired false-activation replay. Across four generated sessions (24 windows, 48 seconds), top-1 committed 14 times and the guard zero. The earlier 120-trial speech replay measured policy and delivery overhead. Real annotated null exposure and end-to-end latency with matched intervals on public data remain open.
- **P2-24**. ad7b65d extends the Windows retry used for the 8b49c6b trainer checkpoints to the shared holdout JSON writer. A held target released during backoff produced the original bytes and digest. Timeout preserved the prior target. Other new-run saves still need coverage, including the onset-gate runner and GPU supervisor in this published revision.
- **P2-74**. b2815df adds a Linux Release build, install and relocated CMake consumer after Linux Debug. Independent source review passed. Hosted tests run 48134864413 was queued at this check. Closure requires the Ubuntu c-api-cmake Release step to pass.
- The three gaps remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.
- P15-48 admission. The private split.json and source-bound tune-labels.json were absent at admission. The normal CPU validator refused before decode. Supply the trusted pair or assign an isolated preparer with explicit authority to parse the mixed source. The protocol registers the split procedure but assigns no operator that access. The smoke worker remains tune-only.

## [2026-12-08] setup | Adapter frame clocks, LSL feedback attribution and preparation authority

- **P4-26**. 4aa8535 completes the device matrix for all 24 implemented adapters after the sender and receiver paths landed in 16ae5e0 and 3ee68a3. With check_frame_times enabled, Collector passes one timestamp per logit row to the trust guard. Generated file, WebSocket and LSL replays flagged reversed, reordered and duplicate frames and preserved decisions on valid segments. Raw sample clocks and n-best hypotheses have no per-logit clock at the live guard. Derived grids cannot detect earlier acquisition faults. Physical hardware was outside this check.
- **P14-127**. 77a079c marks both manual and scheduled accept-check links uncertain for replayable LSL inputs. The independent replay preserved decisions in prompted and unprompted runs. Gap 436 explicitly permits uncertainty. Positive live/replay identification and hardware testing remain unverified.
- **P2-24**. f1235e0 extends logged Windows replacement retries to onset-study state and final results. The generated held-target and interrupted-selection checks passed. P2-24 stays open. The GPU supervisor still publishes its watchdog, state and exit JSON through one-shot os.replace; check remaining new-run helpers.
- **P15-48**. D-27 is open. Supply the precomputed private rule-5 split and source-bound tune references, or authorize a separate isolated preparer with the listed inputs and outputs. Keep mixed labels unopened pending resolution. Give the smoke operator no validation or calibration feedback.
- Closed gaps 192 and 436. Dashboard totals are 565/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Device units, benchmark truth, browser evidence and audit timing

- **P4-28**. 7758334 makes the live preset refuse mixed physical/counts units and partially labelled physical channels before writing output. Eleven independent generated EDF replays confirmed correct V/mV scaling, refusal with an incompatible override, and all-blank/counts-only compatibility. The live CLI and stream metadata already shipped. Earlier public data tested five of six original presets on eight datasets. HD-EMG common-reference studies do not supply independently labelled clean-channel false-positive rates. The registered matched preprocessing/decoder study is still open under P4-30. Decoder cards may still identify legacy training preprocessing as unknown. This generated boundary check supplies no new field or decoder outcome.
- **P13-34**. d8c51bc removes the environment truth-ref read from the benchmark CI fetch. Both workflow routes use main. Direct Python callers can still select an explicit ref. All 179 benchmark checks passed, including the unchanged hygiene test on retry. Independent dummy-transport checks confirmed both routes without accessing the live store.
- **P2-47**. 0f5aec2 ran the public TypeScript SDK in headless Chromium. Hosted job 147716748114 in run 48133801896 passed the fetched-stream and rejected-frame checks. 18683c9 cites the job in the maturity JSON. This satisfies the browser item. The SDK remains Alpha: beta.security and beta.outside-use are unmet and beta.docs is unknown.
- **P14-130**. 0c940d6 reports uncertain-link shares for all attached and committed checks. The opt-in Python session API uses a trusted common monotonic acquisition clock. On three generated cutoff cases uncertainty fell from two to one versus the prior session. With an unknown-clock late first decision the conservative corrected upper bound remained 0.04069645. The registered criterion requires a reported share, a reduction and a bound regression; the shared-clock path meets it. No built-in source opts in and no field-wide reduction was observed.
- Closed gaps 471, 333 and 439. Gap 303 remains open. Dashboard totals are 568/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Decoder cards, Windows PATH, supervisor saves and RC4 field checks

- **P8-14**. bac9c07 removes internal research codes from the printed descriptions of all seven packaged decoder cards. The public decoders info command matched card() for each model. The public lookup names, guard IDs, filenames, raw JSON and 671 ordered numeric tokens were preserved. Seven packaged-card regression cases passed. Manifest source text remains a separate task.
- **P14-92**. 610774a restores the setup-owned PATH state when the task is deselected on reinstall and preserves manual entries. A legacy entry without ownership evidence is left in place with manual removal documented. The production installer compiled. Five independent native Inno fixture cases passed with an in-memory registry. The ordinary Windows setup/reinstall/uninstall test on a disposable hosted runner remains open; installer run 48140335839 was queued at the check.
- **P2-24**. 3658bbb adds logged replacement retries for the GPU supervisor receipts. Native Windows reader contention tests kept the watchdog active across foreground and detached PID publication. A low-resource pause preceded telemetry and the exit receipt survived. No real job ran. Coverage across new-run save helpers remains open; the commit-guard LATEST pointer still uses a single os.replace.
- **P1-20**. 4c478d9 adds typed field tables for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 7.3.3-5, 7.4.3-5 and 8.2.6. CI caught a generated ref_unit type change that the standalone checker missed. Extend its section mappings and resolve the remaining 5.4/8.2/8.3 transport fields. Keep producer provenance distinct from optional receiver handling; any new receiver requirement needs a normative decision.
- Gap 464 closed and gap 380 remains open. Dashboard totals are 569/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Legacy feedback joins and Windows installer verification

- **P14-118**. f8ae48e documents the 2026-12-08 decision to exclude broken legacy references from score-based recalibration. An old internal u1 absent from the saved stream has no record hash. In the generated CLI check two hypotheses shared text but had different scores. The broken reference yielded weak_key without a stream ID and no_match with one. A valid stream/ID/hash joined the second hypothesis exactly. A decision-only record with no scores yielded no_nbest. Existing joins for valid older keys remain available.
- **P14-92**. 610774a passed the production Windows installer gate. Hosted installer run 48140335839, job 147739898031, passed both the silent install/smoke/uninstall step and the user PATH edge-case step. The latter exercises deselection and reselection on reinstall, exact PATH ownership and uninstall on a disposable runner. Earlier Inno fixtures used an in-memory registry. Legacy entries without ownership evidence still require manual removal. [Hosted Windows job](https://github.com/zhangzibo/fidetype/actions/runs/48140335839/job/147739898031)
- Gaps 418 and 380 closed. Dashboard totals are 571/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Local correction proposal and robust-normalization work

- **P1-22**. 6d59c80 publishes draft FEP-0011 for explicit-grant local correction of a delivered full final text commit. D-28 asks the owner to accept it at Development stability or reject the shared convention. Existing RC4 INT-F2 and decision formats remain in force. Draft publication does not resolve gap 398.
- **P4-45**. The two-dataset CPU sensitivity check is in progress. Compare the start window and quartile gains on fixed slices and publish aggregate preprocessing diagnostics.
- Dashboard totals remain 571/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Checkpoint publication, SDK snapshots and startup normalization

- **P2-24**. 195fe6a adds logged bounded replacement retries to publication of the CG2 LATEST checkpoint pointer. Three native Windows CPU checks covered a held target, interruption, restoration and budget accounting. CG2 still publishes its fitted harm model, marker and terminal artifacts with direct os.replace calls. The onset tuning-feature cache also uses a direct replacement. Gap 281 remains open for new-run save helpers.
- **P14-88**. d1eca30 added committed Python signatures and TypeScript and Rust export inventories. The required rust-parity CI job compares each SDK with its snapshot and requires a new note in the affected package changelog on change. All three matched locally and ten focused tests passed independent review. Hosted tests run 48144450346 was queued at the records check. Reviewers still judge deprecation and the content of each note.
- **P4-45**. 96ab9dc completed the comparison registered at 3656b2d. Across two EEG and eight EMG recordings, the one-second start with doubled gains was the only cell to reduce both median paired departures in both intervals on both datasets. The production one-second start and original gains remain in use. This six-second diagnostic warrants separate replication. The original Toronto archive verified the eight-recording roster, and the public signal-processing guide cites the results.
- Gaps 369 and 430 closed. Dashboard totals are 573/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Protocol field tables and cross-toolchain C consumers

- **P1-20**. 4c478d9 and e1efd33 completed the typed field tables and standalone checks for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 5.4, 7.3.3-5, 7.4.3-5, 8.2.5-7, 8.3.3-4 and 8.3.8. The checker covered 25 messages and 19 enumerations. It rejected generated changes to ref_unit and ws_ack.seq. Independent clock checks confirmed the documented t_source values in source and LSL event clocks under receiver and sender correction. The tables describe producer fields and existing receiver obligations. This editorial change introduces no new conformance level.
- **P2-73**. The Windows MinGW and Linux ARM64 CMake consumer workflow is under independent review. Both static and shared examples passed a local Windows GNU ABI smoke using Zig Clang. The criterion requires hosted MinGW GCC and cross-build execution.
- Gap 320 closed. Dashboard totals are 574/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Benchmark guarantee and control reporting

- **P13-02**. 94f34a7 completed guarantee reporting on the normal score command, offline benchmark hub and track pages. Independent review matched the 36 v0.2 hub rows to their cards and preserved 57 leaderboard entries. Each row reports the declared bound, calibration scope and count, measured marginal wrong-commit interval and control status or missing evidence. These displays do not verify calibration membership or confer certification. A missing progress/engineering-queue.html link still affects the whole-site build.
- P13-02 closed. Dashboard totals are 575/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | SDK compatibility checks, offline site links and language rates

- **P2-73**. 3d79dac added Windows MinGW GCC and Linux ARM64/QEMU CI for both static and shared CMake consumers. Local Windows GNU ABI examples passed using Zig Clang. Run 48147086260 was queued at the check. Closure requires successful execution on both configured targets.
- **P2-74**. b2815df added the Linux Release install and consumer examples step inside c-api-cmake (ubuntu-latest, Debug). That job in run 48134864413 was queued at the check. Close after this exact hosted step passes.
- **P2-78**. 35ec498d updated the React SDK peer range to ^18.0.0 || ^19.0.0, tests the paired React/DOM 18.3.1 and 19.2.4 installations, and removed three browser shims. Each local test run passed all 40 cases. The tests workflow at this commit, run 48147643863, was queued at the check. Both hosted React matrix executions must pass.
- **P8-11**. e98c54fb added fidetype.commits and fidetype.typing_ui to the SDK guide and API reference. Generated inputs exercised an authorized prefix, an offer and its explicit choice through the documented interfaces.
- **P14-39**. The proposed paired-exact-cpm/0.1 reports NFC Unicode scalar values per minute on exactly completed prompts. Both conditions include the full elapsed session. The generated Mandarin example yielded 20 CPM with BCI and 30 CPM with the matched ordinary input method, or 4 and 6 five-character units/min. The new opt-in code passed independent review. Adoption is open under D-29.
- **Offline site**. 07270238 included the engineering queue in the offline site. A clean build generated 129 files and checked local links successfully. Hosted deployment remains separate.
- Gap 316 closed. Dashboard totals are 576/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Windows console launchers, AAC bridge status and the proposed character rate

- **P14-96**. 81253fcd replaced three batch launchers with native Windows console programs. The normal builder and disposable console tests verified arguments, streams, child status and cleanup after Ctrl+C, followed by a usable prompt. Full hosted installer and upgrade verification is separate.
- **P14-115**. 2e0de488 added the AAC bridge to the README status table at Development and bound its row to the maturity registry. The existing README-to-registry test passes.
- **P14-39**. 16000d3e published the proposed paired-exact-cpm/0.1 API. The generated Mandarin comparison yielded 20 and 30 characters/min with BCI and the matched ordinary input method. Both rates include the full session and credit only exactly delivered prompts. 8530d9f2 rejected the trailing-linefeed case at the common Python tag validator. The valid script and region tags retained their spelling and rates. D-29 remains open for benchmark adoption.
- Gaps 384 and 406 closed. Dashboard totals are 578/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Leaderboard names and raw model descriptions

- **P8-10**. 7a8b74d6 supplied plain decoder and policy names on the leaderboard, track pages and offline benchmark hub. Across ten tracks, 53 of 57 label pairs changed. Independent comparison preserved every other ordered board field, including ranks, IDs, measurements, intervals, controls and links. The normal leaderboard freshness check and offline rendering passed.
- **P8-13**. e5fe62c6 revised the raw pretrained manifest descriptions and the normal decoder information output. The source lookup keys for the fitted logistic no-signal gate and tuned beam settings remain available separately from the prose. Independent review verified unchanged typed numeric values, file digests, model and configuration identities and default and language-model guard IDs. A regression detects internal labels in descriptive text.
- Gaps 258 and 458 closed. Dashboard totals are 580/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Windows uninstall, macOS memory admission and fresh-process holdout resume

- **P14-93**. 0e07ffbd Uninstall removes the empty user PATH value when the last remaining entry belongs to setup. Originally empty values, manual entries and later additions are preserved. Independent comparison ran 11 cases on each revision in a compiled disposable fixture. Hosted installer verification is separate.
- **P2-41**. a4d42119 The macOS queue guard estimates available RAM from free and inactive pages and refuses admission when the reading is unavailable. Independent review passed 17 focused Windows-hosted generated CPU tests, including dry-run admission at the floors and refusal below them. Native macOS execution remains unverified.
- **P2-27**. cf9a1d0b The holdout test starts separate interpreters for the uninterrupted control, pause and resume. The normal trainer restores generated model and optimizer state from disk and matches the control checkpoint and metric steps. The experiments README and runner template specify this test. Other runners with stop/resume still need coverage; Bohr is working on the next runner.
- Gaps 381 and 327 closed. Gap 284 remains open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | F3 resume coverage and the registered P300 calibration comparison

- **P2-27**. bfdf4fc9 adds fresh-process coverage for F3 arm I. Separate generated CPU control, pause and resume processes reached the selection boundary after four updates on two trials. The real trainer restored from step 1 and matched final model tensors and AdamW state. The holdout runner and template shipped at cf9a1d0b. F3 stage-1 and stage-2 training and standalone M4-13 remain outside this coverage.
- **P4-52**. 794d559b registered the paired two- versus three-sequence P300 shuffle diagnostic. Independent pre-outcome review passed. The protocol fixes 65 Study A calibration runs, 468 character selections, ten paired shuffles and the original limit of 23 commits. Only pooled calibration measurements enter the comparison. The explanation and results review remain open.
- Both gaps remain open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Trust-test shard balance and F3 stage recovery

- **P2-27**. 2693837c adds fresh-process pause and resume tests for the F3 stage-1 selection fit and stage-2 deranged fit. Both restored the real trainer and AdamW state after update two and matched the uninterrupted four-update control on generated trials. This extends F3 arm I (bfdf4fc9) and the holdout test (cf9a1d0b). Standalone M4-13 and remaining uncovered stop/resume paths keep gap 284 open.
- **P2-61**. c91b282a split the slow trust-user tests across four files. Independent collection retained all 25 cases once in each two-, three- and four-way configuration. Maximum estimated file shares on Linux, macOS and Windows were 16.45%, 24.67% and 32.89%, below the stated 40% limit. Estimates use the recorded single-thread Windows timings and the CI shard weights. Hosted wall times remain unmeasured.
- Gap 416 closed. Gap 284 remains open. Dashboard totals are 583/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Account-local typing profiles and SDK versioning links

- **P14-74**. 82c45730 binds a selected typing profile to the current OS account and scopes its replay streams and saved feedback. Eight paired launch checks in four fresh Windows processes kept each synthetic profile's text, actions and feedback separate. The revised denial path returned HTTP 403. Tests used disposable account directories. Native cross-login ACL enforcement and Unix execution remain unverified.
- **P14-87**. 99c40527 added a Versions and deprecation link to both the Rust and TypeScript SDK guides. Each targets the existing docs/versioning.md on main.
- Gaps 313 and 368 closed. Dashboard totals are 585/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | P300 shuffle explanation and EEG preset admission

- **P4-52**. 3eb9dd26 published the paired comparison registered at 794d559b. On the same 468 calibration characters, the two-sequence guard fit passed all ten shuffle seeds with either input. The three-sequence fit passed seven seeds with two-sequence input and none with three. Changing the fit alone therefore crossed the nine-seed gate. Adding the third shuffled sequence raised candidate commits at both fixed fits. Both historical diagonal summaries reproduced. Independent review passed on the aggregate and generated checks. The production rule stayed fixed.
- **P4-30**. The registered EEG comparison (81e9aa6b) stopped on its first calibration fit input before producing any model or score. The manifest digest and 32 microvolt channels matched. The EDF duration field gave a quotient slightly above the nominal 256 Hz, while admission required exact equality. A prospective duration-precision amendment and generated fixtures need independent review and publication before fitting again. The feedback Test partition remains reserved.
- Gap 493 closed. Gap 338 remains open. Dashboard totals are 586/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Matched EEG preprocessing, fit timings, local patch bundle and Windows build pin

- **P4-30**. 7baefb57 reports the registered 81e9aa6b comparison after nominal-clock amendment 45462c4b. Each arm fitted 13 private decoders with cards declaring its preprocessing. Mean paired held-out accuracy changed by -3.30 percentage points with the EEG research preset. Native had 61/91 correct and the preset 58/91; one person improved, eight tied and four worsened. Run 05 supplied held-out calibration items. The original feedback Test partition remained reserved. Independent review matched the registered endpoints to the aggregate.
- **P4-28**. 7baefb57 supplied real matched EEG preprocessing evidence for the P300 reference decoder. The 26 private fitted cards declare raw or eeg-research for those models. Remaining pretrained decoder declarations are separate work, assigned to Chandra. The prior unit-boundary and five-of-six preset validation evidence stands. Independently labelled HD-EMG clean-channel false-positive rates remain unavailable.
- **P2-62**. 39456604 added per-window and median seconds per training step to replay and commit-guard fit outputs. Nine independently reviewed generated CPU tests covered completed and paused fits, separate fallback attempts, cache reuse and checkpoint recovery. Historical output remained readable. No GPU throughput was measured.
- **P2-52**. The external post-E2 APPLY now names the rebased devices patch. On baseline 9a6b660, all five original-baseline prechecks, five consecutive application checks and five scratch applications passed in RUNBOOK order. Reverse application restored eight base blobs, and a second forward pass reproduced the combined tree. The external documents and patches are identified by SHA-256 in the December 8 log. The deliverable is the local bundle. Reconstructed sources stayed outside the checkout.
- **P14-90**. 84a214d6 pinned the Windows installer build's pip 26.3 wheel and verifies its recorded version and SHA-256 in the install test. An independent disposable Windows PowerShell 5.1/CPython 3.12.16 fixture exercised installation from an offline cache, a missing or corrupt wheel and a stale marker. Full hosted installer execution is separate.
- **P15-62**. 3961e68d registered the stable-head comparison and provided a generated CPU smoke. The smoke exercised the attempt and training rules and supplies no real training result. H1 and H4 remain open. The real-data wrapper, bound inputs, admission checks and decision on the proposed 45 GPU-hour limit remain outstanding (D-30).
- Gaps 338, 444, 372 and 377 closed. Gaps 303 and 239 remain open. Dashboard totals are 590/838 countable tasks done and 51 externally blocked.

External post-E2 bundle at verified handoff (SHA-256 of original bytes). Patch rows follow application order.

| File in external bundle | SHA-256 |
|---|---|
| RUNBOOK.md | `0af4fa529f1592f784ac04a19bfca630ab1a2f703fb27c886ca7c6b888910d96` |
| devices/APPLY-AFTER-E2.txt | `c512e8a9d92ca97c309efbf5dc847d58c9c5ab2cc56fecb0b74e597c7fedb116` |
| ci-fix/commit_score-clip-bounds.patch | `ca814991ca0a4cbdc393e9bf65f21a0601106f8602e0d9d367bc1ad809a74582` |
| ci-fix/test-pin-after-fix.patch | `200012a846ae5cbb3acc294b70aec1e9bca4eb731a96e7b59d01076c31949624` |
| label-null-control/post-e2.patch | `7b6b1ad781505cf6b966a6a201f813a3f0c45d6c251edbf062de7b09da9a1c80` |
| typing-ui/post-e2.patch | `54cafbed83e2fa26082c9f0337b3e2cfce2080b937f8d02c8c4c4e207e2925fa` |
| devices/post-e2-registry-and-cli.rebased.patch | `de73d97a4f8c82be99259ba493cfc8a0eaa5eb8261118f2def46fdec191db1de` |

## [2026-12-08] setup | Registered collector soak start, sensor presets, partial commits and decoder provenance

- **P3-11**. The registered 24-hour CPU soak started at 2026-12-08T13:05:26 PST on e95577e8. Estimated finish 2026-12-09T13:05:26 PST, plus startup and shutdown. Epoch 1 checkpoint confirmed 15 of 8,640 pairs. Start-up evidence only. The 17,280 expected decisions, zero losses/duplicates, RSS gates and p95 below 50 ms need terminal evidence.
- **P4-28**. The live adapter/preset chain records resolved processing metadata. Public calibration and replay checks cover the required sensor types: consumer and research EEG, wrist sEMG, MEG and intracortical features. The original five-of-six-preset study used eight public datasets; later HD-EMG checks measured common referencing, and ECoG/fNIRS excerpts checked chunked filter execution. e95577e8 completed the per-decoder declarations. All seven packaged cards specify raw external preprocessing and describe their native inputs and internal transforms. Fourteen normal CLI lookups and eight focused checks passed. Earlier cards with no declaration remain unknown. Independent clean-channel false-positive evidence is still outstanding under P4-46; that rate is a separate criterion.
- **P14-66**. Independent review confirmed the existing product behavior. The generated typing page showed three explicit partial entries in 12 decisions and typed only the two confirmed words of each three-word candidate. Live decisions, Python SDK results, TypeScript extent and the React display distinguish full and partial commits. Accept, correction and undo preserve confirmed text. P2-35 retains the separate Rust event-tracker parity requirement; D-18 retains the RC5 registration decision.
- **P6-12**. fe026e0d documents why training overlap cannot be mapped for eight published-decoder comparison entries. The public block catalogue and per-trial predictions omit the training/validation trial membership and decoder state for each online fit. The manifest producer records the upstream provenance limitation. The documentation alternative satisfies gap 175. Training disjointness remains unverified.
- Gaps 303, 246 and 175 closed. Gap 114 remains open. Dashboard totals are 593/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Native installer and SDK closures, disk-backed MNE replay and two open evidence gates

- **P14-94**. Hosted Desktop packages run 47983497083 passed at 0af14b87 on Ubuntu 24.04 x64 and macOS 15 arm64. Each runner built and installed its native package, then exercised the installed typing page and demo using the bundled Python. The result covers native installation and both launchers. Signing and public distribution have separate gates.
- **P2-35**. 52402002 adds Rust HandledDecision.extent to the tracker and file consumer. TypeScript already exposed extent in 20d9b3ae. Both agree with Python on 86 shared cases. The Rust consumer distinguishes full and prefix commits, including redacted text. External Rust struct literals need the added field and exhaustive patterns need the field or '..'. The changelog records this source compatibility cost. Crate release and RC5 wire registration remain separate.
- **P4-03**. c1fb7ca4 adds disk-backed MNE Raw replay to the decoder and collector example. All 20 focused tests passed locally, including one licensed PhysioNet resting EEG file. All 9,760 sample times and 64 voltage channels matched the independent EDF reader within float32 tolerance. Two selected channels produced 244 frames and 61 hypotheses with a generated model. The dedicated workflow installs MNE and runs the hardware-free generated replay. Hosted execution is tracked separately. Hardware, typing accuracy and guard calibration were outside the check.
- **P4-25**. 49d3d7bb verifies 32 real third-party OCR CSV rows through the public reader. IDs, order, texts and numeric scores round-tripped with zero Trust-ready failures. All 32 texts had commas and newlines and 22 had literal quotes. The first 2,753 rows contained no leading or trailing ASCII space. A licensed external example with an actual edge space remains outstanding.
- **P15-62**. 3961e68d registered the stable-head comparison. 75a00f57 adds the reviewed real-data runner, state and tests, plus a disabled queue entry. Generated checks cover the runner and queue guard. The private source still needs admission and D-30 still requires the owner's compute allocation decision. Real training, H1 and H4 remain open.
- Dashboard totals are 596/838 countable tasks done and 51 externally blocked. Gaps 382 and 309 closed. Gaps 188 and 239 remain open.

## [2026-12-08] ingest | Maturity evidence map and Spanish vocabulary proposal

- **P14-68 / gap 304.** db519e56 links all 54 published checks to evidence or open work. The map accounts for 144 component-level Beta entries: 102 met, 29 unmet, 5 unknown and 8 not applicable. Eight components are Alpha and three are Development. This completes the mapping criterion. P14-82 separately owns the RC and Stable assessments. No component level changed.
- **P14-40 / gap 119.** 1c9faec preserved the English LM and trained a Spanish four-gram on 4,096 attributable Tatoeba sentences. c3bc40aa publishes draft FEP-0012 and candidate vectors for an ordered 37-class Spanish table and Unicode scalar validation. The Spanish runtime still emits an explicit vocabulary without a registered ID. Maintainer approval, registry adoption and normative Python, TypeScript and Rust conformance vectors remain open. D-31 records the decision options.
- **P3-11.** At 13:30 PST the registered status command reported 151 completed pairs in epoch 1. The original launcher was present with the recorded start time. One source resume and one client resume had been recorded. The 24-hour outcome and lifetime peak remain pending.
- Dashboard totals are 597/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | C cross-platform consumers and native OpenViBE replay

- **P2-73.** Run 48147086260 passed at 3d79dac. Windows job 147763873323 built and ran the static and shared CMake consumers with MinGW GCC. Linux job 147763872529 cross-built both examples for AArch64, checked their ELF machine and executed both under QEMU. Both target steps succeeded. This completes gap 479. [MinGW job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763873323) and [Linux ARM64 job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763872529).
- **P4-04.** 38a18d9 added process-separated BCI2000 UDP and OpenViBE LSL inputs. At 5ec3eed3 the native OpenViBE 3.5.0 headless player exported one generated 256 Hz Time signal through Send LSL. The receiver produced four ordered frames, one final hypothesis and a stream end in a Trust-ready file. BCI2000 has passed generated P3SpellerTask datagram replay. A native P3SpellerTask selection export remains unverified. The OpenViBE check covers neither the Designer acquisition GUI nor hardware.
- **P5-25 / gap 73.** 43c88bac publishes the prospective matched T15/T12 replay and scorer for offline and online thresholds on the same frozen learned score. Generated checks exercised the scorer. Admission of eligible private cohorts remains open, along with the measured online guarantee and safe WPM comparison.
- The separate P2-74 Linux Release step and P2-78 React matrix remain open. Dashboard totals are 598/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Component assessments and admission for two registered comparisons

- **P14-82**. 45fc36e5 assesses all applicable RC and Stable criteria. Of 98 RC entries, 4 are met, 59 unmet and 35 unknown. Of 94 Stable entries, 0 are met, 61 unmet and 33 unknown. All 13 focused checks passed. The assessment completes gap 363. Component levels and external release gates remain as declared.
- **P4-12**. The registered KT-sEMG fit is queued for the next available local CPU timing slot after the collector epoch. Preflight matched the nine development fingerprints and verified registered file presence, the frozen detector and key-window weights. No held-out recording or key payload was opened. Fourteen generated checks passed. At actual slot release, recheck CPU availability, the 2 GiB peak working-set guard, the four-hour cumulative cap and prior stage state before fit. Held-out scoring requires a successful fit and its verified gate digest. F1, per-run precision and detected-versus-oracle CER remain open.
- **P5-25**. At the 43c88bac admission check neither real cohort qualified. Zero real trials were scored. T12 needs an authorized, independently attested text-free projection and digest for its 400 chronological trials. T15 needs the equivalent for its 701 validation-evaluation trials. Both require frozen decision, correctness, eligibility, fallback, count and timing bindings. Historical offline counts cannot establish the paired comparison. No real guarantee or safe WPM result is available.
- Dashboard totals are 599/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Windows typing feedback destinations

- **P14-113 / gap 403 closed.** 0bd1a873 protects the final Windows feedback filename for both JSON Lines and SQLite. The writer checks a native handle before appending or opening the database. The CLI and typing page remind users to choose a private folder. Windows ACLs are not inspected.
- The independent Windows review verified ordered appends across two sessions and refusal of directory junctions for both formats. The focused suite passed 27 tests and skipped four. File-symlink creation required a privilege unavailable to the reviewer. The other three skips were POSIX-specific. Windows CI collects the tests on Python 3.12 and 3.13. Hosted execution remains unverified.
- Dashboard totals are 600/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Private three-device recording and replay publication holds

- **P8-03 closed.** The private demonstration met the recorded-demo criterion. The published replay entry fed recorded implant speech, wrist EMG and MEG decoder outputs through one Collector and one effective trust configuration. The ordinary typing page displayed three decisions. The saved action-only browser video reopened at 960 by 540 with playback beyond 4.5 seconds. The common example configuration has no fitted risk control. This demonstrates interoperability only. MEG data remain research-only and the capture remains private. Public distribution requires separate rights and approval.
- **P5-25 / gap 73.** 43c88bac registered the T15/T12 comparison and scorer. The T12 input preparer passed independent review on generated fixtures and remains unpublished under the publication hold. A privately prepared candidate still lacks independent score attestation. T15 also lacks an attested projection. Zero real trials have been scored. The online guarantee and safe WPM comparison remain open.
- **P5-26 / gap 74.** 3ee68a3 added the joint learned-score path. The prospective replay plan, scorer and generated checks passed independent review. Publication is on hold following automatic approval rejection. The study remains unregistered. A real evaluation requires a published registration and eligible inputs. No real joint-bound outcome was measured.
- **P14-76 / gap 315.** The bundled P300 calibration replay passed independent local review of all seven files. The installed typing page showed a text-redacted commit and offer with CC BY 4.0 attribution. Both actions reproduced from the licensed calibration inputs. The sample illustrates a shared action category and its guard has no fitted EEG risk control. Publication remains pending.
- **P14-09 remains open.** The AAC replay review found two blockers. The standalone Collector WebSocket still needs access restricted to the intended bridge. The retained recorded-input screenshot came from a separate IDLE harness. The documented one-command path still needs recorded-input evidence in the receiving app. The generated replay passed its focused checks.
- Dashboard totals are 601/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Reviewed local product and maturity changes

- Repository tip cdf7901f. The new increments below passed independent local review and await publication. No additional countable item closes. The prior private P8-03 demonstration closure stands. Dashboard totals remain 601/838 done and 51 externally blocked.
- P14-09 R2 resolved both prior findings. The recorded B2T replay reached a real IDLE editor through the credentialed bridge. Grid evidence uses generated input. P14-76 reproduced COMMIT and OFFER from six licensed calibration inputs through the installed P300 demo. Both use example guards. Outside pilot and upstream contribution remain separate.
- P8-01 retained all 12 FEP status descriptions in the offline reference routes. P8-05 composed only the three completed commits from the existing example log. Browser playback, reset and static reading passed. Hosted delivery of these changes is pending.
- P17-01 passed its generated Windows file/LSL desktop session and keyboard focus checks. Public-recording and three-OS installer evidence are pending. P2-05 added a reviewed C# decision-tracker consumer on Windows x64 to the stream validators published in 71f83fd. P13-03 bound three output references to the generated scored files. Hosted submission and public delivery remain open.
- P14-83 assessed all eleven quick starts. Ten met the criterion and the pretrained guide failed its clean-cache load. The collector example and its named test also satisfy P14-85 locally. Both assessments await publication. The Arrow IPC/Parquet P3-03 change stays scratch-only pending the collector soak. Real-reader collision and orderly-shutdown checks passed.

## [2026-12-08] ingest | December 8 publication and pause

- Six product commits reached main. 5010076e covers SDK evidence checks, decision tracking, experimental gRPC replay and the browser WASM validator. 0ffedd44 covers benchmark provenance, registry lookup, replay checkpoints, the T12 preparer and the P5-26 prospective registration. 9b14b727 covers historical checkpoint writers. The onset cache remains frozen for P4-12.
- 6be996e3 completes P14-09 (recorded AAC replay), P14-76 (licensed typing demo) and P14-91 (installer signature verification). Desktop public-recording and three-OS evidence, hosted site verification and external AAC work remain open.
- 7b13a662 and ace13b8e complete P14-83, P14-84 and P14-85. All eleven quick starts have dispositions. The maturity check derives 70 states and identifies 266 manual states. The Collector example has a named passing test. Component levels are unchanged.
- P5-25 still needs independent attestation for both cohorts. P5-26 is registered and still needs eligible T15 inputs. Neither study reports a real replay result. P13-10 closes criterion 5 only. Hosted CI results are separate.
- Six additional countable items close. Dashboard totals are 607/838 done and 51 externally blocked. Work paused. The registered collector soak retains its import and CPU timing freeze. Its existing status, stop and resume procedures still apply.

## [2026-12-08] setup | Red main CI accepted during roadmap work (D-32)

- Owner decision D-32: red main CI is acceptable during roadmap work; the CI bugs are fixed at the end of the roadmap.
- New item [P18-10](questions/roadmap-standard.md#p18-10-make-main-ci-green-before-release) / gap 518 holds the known-failure list (audit of run 48141648919 on 6d59c80f, causes A-G).
- AGENTS.md: compare failing jobs with the known-failure list before closing an item; record CI-only checks as verified locally while the job is red.
- P2-35 and P1-19 stay closed, with a note that their evidence was local and CI was red.
- HANDOFF: the P5-26 publication hold is cleared (0ffedd44); the P3-11 soak shows 27 source and 27 client resumes, and its evidence under %TEMP% needs protection.

## [2026-12-08] setup | Depth of core ability becomes a steady lane (D-33)

- Owner decision D-33: depth of core ability is a priority now. One agent slot always works on a depth item; the other slots continue the roadmap. New breadth is parked unless it blocks a release.
- New phase [P19](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now) with P19-01 ... P19-04 (gaps 519-522). P19-01 (works on a new person) is in progress; its first step is the T12 failure analysis.
- 22 breadth items parked (status `parked`): P2-05, P2-12, P2-70, P4-04, P12-04, P12-05, P13-04, P14-39, P14-40, P14-98, P14-99, P14-100, P15-30, P15-31, P15-32, P15-55, P17-08, P18-01, P18-02, P18-05, P18-06, P18-07.
- AGENTS.md: depth-lane rule. The progress tools accept the `parked` status.

## [2026-12-08] query | Why the commit guard failed on T12 (P19-01, first step)

- New page [why-the-guard-failed-on-t12](questions/why-the-guard-failed-on-t12.md). Exploratory CPU analysis: frozen guard and E2 word route on all 1,760 T12 streams; T15 F and FB seed 2 logged items (6,115 each).
- Main cause: s_1 miscalibration on the new person (ECE 0.242 vs 0.047; gap +0.19 at s_1 >= 0.90). frames_per_char is below the T15 fit range on 99.3% of T12 items (+0.90 logit; neutralising it gives ECE 0.150).
- Second cause: low accuracy ceiling at the top of the score (s_1 >= 0.995 still 7.0% wrong), mostly a common short word in place of a less common true first word. No per-person recalibration with up to 1,060 labels found a 5% precision threshold.
- The block certifies per-item risk (held: 2.00%, upper 3.11%), not precision; validation reuse is minor (5.1% vs 14.3% at 0.99 only). Decoder quality, vocabulary, normaliser and sessions are not causes.
- Ranked fixes: per-person precision gate, rate-invariant score features, person-matched word route, first-word conflict features; confirmatory test on T12 sessions 17-24 after a decoder retrain on sessions 1-16 (about 4 GPU h).

## [2026-12-10] ingest | Universal Brain Model and Brain Perception Decoder (Meta FAIR foundation models)

- New source pages [Universal Brain Model](sources/banville2026-universal-brain-model.md) (EEG / MEG / iEEG / fMRI / fNIRS, 113.1k h; MEG typing 0.71 vs 0.63; code MIT, weights CC BY-NC 4.0, v0.1 weights are not the paper's model) and [Brain Perception Decoder](sources/careil2026-brain-perception-decoder.md) (fMRI only; new person 41–55 % zero-shot, 77–90 % after a 5 % fine-tune; noise control BLEU-1 0.185 at chance retrieval 0.501). Numbers checked against the paper text with page and figure numbers.
- New pages: [brain foundation model](concepts/brain-foundation-model.md), [per-person input layer](concepts/per-person-input-layer.md), [noise control](concepts/noise-control.md), [NeuralBench](entities/neuralbench.md).
- Updated: overview (new literature block and an owner-flagged "Our take": field expanding to large shared brain models; north star unchanged; MIT code usable, weights research-only; P18-04, P19-01, P19-02; next steps U1-U4, per-person layer test on T12, Gaussian-noise benchmark track), Meta FAIR, SpanishBCBL, repeated participants, Brain2Qwerty v1 / v2 / code, Levin, Roy, Chen, NDT3, POSSM, Jayalath, Brosler, MEG, error metrics, open benchmark, trust personalisation, E3 hallucination, personalisation and drift, north star, novelty check, why the guard failed on T12 (short related note only).
- Contradictions recorded: (a) overview and novelty check "one shared input trunk across modalities has no text evidence" vs UBM's shared trunk helping MEG text decoding (no cross-device text transfer); (b) UBM's 23 typing participants vs our 19 unique people under 25 IDs (our inference: duplicate IDs counted); (c) UBM 0.71 median char accuracy must not be compared with v1's 29 % CER.
- references/README.md: rows for both papers, UBM code, UBM weights, NeuralBench v1 paper, neuroai code, BPD repo.

## [2026-12-10] query | Exploratory fixes for the T12 commit-guard failure (P19-01)

- New section 9 "Exploratory fixes (2026-12-08)" in [why-the-guard-failed-on-t12](questions/why-the-guard-failed-on-t12.md). All numbers are exploratory, because T12 was seen before. CPU only. No GPU job ran.
- Fix 1, per-person precision gate (CP95 ≤ 5%, ≥ 60 labelled commits, labels in arrival order): T12 0 commits in both seeds (T-F becomes T-V); T15 F 0 commits; T15 FB seed 2 557 commits, 13 wrong (CP95 3.69%, coverage 12.4%, opens after 585 labels); seed 3 84 commits, 0 wrong (coverage 1.9%, opens after 945 labels).
- Fix 2, refit of the score on T15 without frames_per_char: T12 ECE 0.242 → 0.135 and error at s_1 ≥ 0.99 9.4% → 5.6% (71 items). A per-person z-score of the feature helps less (ECE 0.169). T15 F and held-out ECE do not get worse (0.085, 0.046). The LTT commit rate on the 204 held-out T15 items falls from 57.8% to 52.9%, within noise. T15 FB could not be rescored.
- Fix 1 + Fix 2: still 0 commits on T12 (best bound about 9%). The confirmatory test (retrain on T12 sessions 1–16, test on 17–24) must freeze the score, gate, label set and endpoint in advance. Sessions 17–24 give about 360 block labels, fewer than the 585–945 the gate needed on T15 FB.

## [2026-12-10] setup | Landscape scan directions added to the roadmap (D-34)

- Owner decision [D-34](questions/decision-queue.md#decided): six directions from a scan of BCI work (about 2026-03 to 2026-12) join the roadmap. Gaps 523-532.
- New P19 depth items: [P19-05](questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) multi-person decoder and guard (523), P19-06 per-person input layer on the frozen T15 decoder (524, CPU), P19-07 no-brain audit tool and Gaussian-noise control (525, in progress), P19-08 label-free self-teaching behind the update gate (526, in progress), P19-09 silent-speech EMG end to end (527; Gaddy download needs the owner's OK), P19-10 frozen UBM front end on SpanishBCBL (528, research only), P19-11 T12 confirmatory run with the frozen fixes (529; pre-registration and owner approval).
- Other phases: [P12-09](questions/roadmap-standard.md#p12-09-guard-for-actions) guard for actions (530), [P8-20](questions/roadmap-standard.md#p8-20-standards-positioning-and-default-privacy-rules) standards positioning and default privacy rules (531), [P18-11](questions/roadmap-standard.md#p18-11-cross-body-model-design-note-on-the-ubm-code) cross-body design note on the UBM code (532).
- P19-01 notes carry the exploratory T12 results (`38d9fc36`, `71c1fe86`). The scan's weaker directions are a "candidates to park" table in P19 for owner review; nothing is parked.
- P2-49 / gap 335 (commit helper) done: `ca754f44`, `ce9c72a9`; two cold reviews; 31 tests. Wiki ingest `ebc4ae62` (UBM and Brain Perception Decoder) recorded in HANDOFF.

## [2026-12-11] query | Label-free self-teaching behind the update gate (P19-08)

- New page [self-teaching-harm-test](questions/self-teaching-harm-test.md); experiment `experiments/2026-12-10-self-teaching-harm/` (pre-registration written before any fit; hashes checked after the run). CPU only, no GPU job.
- Design: T15, 12 sessions x 5 seeds; DietCORP-style output-layer updates from the logged LM top-1 of the frozen decoder; arms clean (CL), 100% swapped pseudo-labels (PZ), 50% (PZ50); commit guard v2 update gate (check-block PER, margin 0.02); score = greedy PER on held-out items.
- Registered label **U**: H1 pass (PZ ungated +0.0225 PER, lower bound 0.0033), **H2 fail** (harm-prevented share 0.60, 5 of 15 harmful cells refused), H3 pass (CL gated -0.0052, upper bound -0.00015; 60/60 accepted).
- Causes: the 0.02 margin (S9) and a check block that disagreed with the held-out items (S30). Exploratory: margin 0.01 gives a share of 0.81 with no clean loss. The fit stage was killed once by the agent tool's 10-minute limit; the detached rerun was byte-identical on the finished sessions.

## [2026-12-11] setup | Owner answers D-35: weaker directions parked, Gaddy download, D-26 to D-31

- Owner decision [D-35](questions/decision-queue.md#decided) ("do all recommended"). Parked with "Parked 2026-12-11 (D-35): weaker after landscape scan.": P11-08 (gap 88), P16-02, P16-04, P16-12 (gap 228), P16-13 (gap 229), P18-04. Gaps stay open. EEG text decoding as the lead and implant vendor integrations have no open item. Emotion keeps only the later literature review P16-01 as a note. The P19 table now lists the parked items.
- Approvals: Gaddy silent-speech download (P19-09, gap 527) started as a detached, resumable job (Zenodo 4064409, 3,919,507,637 bytes, CC BY 4.0; row in `references/README.md`); P19-05 GPU run approved in principle (pre-registration next, then the owner's final OK); P19-11 waits for P19-05.
- D-26 to D-31 decided: mean-only drift default; D-27 route 2 recorded (preparer not run); FEP-0011 option A at Development; paired character rate stays opt-in; stable-head window deferred; FEP-0012 deferred. D-01, D-02, D-15 unchanged.
- Results recorded: P19-08 (`3f0f0a1b`) label U, stays open with a next step (tighter pre-registered gate, larger or pooled check set, wrong-commit endpoint). P19-07 (`dfce93cf`) tool done, stays `in_progress` (T15 pipeline run and a Gaussian-noise control inside the hallucination benchmark remain).
- Records: roadmap, tracker, open gaps, decision queue, HANDOFF; dashboard rebuilt (608/826 done, 50 externally blocked, 28 parked).

## [2026-12-11] query | Per-person input layer on the frozen T15 decoder, fitted on 5% of T12 (P19-06)

- New experiment [2026-12-11-per-person-input-layer](../experiments/2026-12-11-per-person-input-layer/results.md) (plan before the run, one dated amendment). EXPLORATORY: T12 was seen before. CPU only, one thread, no GPU job.
- Design: the E2 base decoder stays frozen; a dense 512 × 512 affine map replaces its day layer for T12 (the arrays differ in place, so no channel matching). Fit on 480 of 9,660 T12 trials; evaluate on the 1,760 val + pool items. Scoring code reproduces sections 1 and 9b of the [T12 analysis](questions/why-the-guard-failed-on-t12.md) exactly.
- Accuracy: PER 0.933 (no layer) → 0.720 (layer) vs 0.838 (shuffled-label control) and 0.293 (T12-trained decoder). First-word accuracy 1.4% → 11.1% (control 4.1%). WER stays about 0.98.
- Calibration: the gate passes only 54 items and no s_1 reaches 0.90, so the "honest score" rule (ECE ≤ 0.10 and ≤ 5% wrong at 0.99) is not met and cannot be tested. The guard abstains (safe, 0 coverage). The Fix 2 drop score is strongly underconfident on this decoder.
- New sections: [T12 analysis §10](questions/why-the-guard-failed-on-t12.md#10-per-person-input-layer-on-the-frozen-t15-decoder-2026-12-11-p19-06) and [per-person input layer](concepts/per-person-input-layer.md). Next: data-dose curve, unfrozen last layers, or the multi-person trunk (P19-05).

## [2026-12-11] setup | Records: P19-06 done, P19-09 step 1, P19-05 pre-registration, D-36 and D-37

- [P19-06](questions/roadmap-standard.md#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) done, exploratory (`9cd6fe26`); gap 524 closed. PER 0.933 → 0.720, WER 0.986 → 0.984; about half of the PER gain also with shuffled labels; the guard gate passes 54 of 1,760 items, none at s_1 ≥ 0.90, so the calibration is not testable.
- [P19-09](questions/roadmap-standard.md#p19-09-real-end-to-end-path-on-silent-speech-emg) `in_progress` (`3d106479`): Gaddy download done and verified (MD5 matches Zenodo; SHA-256 in `references/README.md`); loader, data card, inventory, plan and a 1-epoch CPU sanity run (dev PER 0.754 vs 0.775 time-shuffled, 1.0 zeroed; pipeline check only). Step 2, a pre-registered CPU-only end-to-end route, is running. The download job entry in HANDOFF is closed.
- [P19-05](questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) `in_progress`: pre-registration drafted, critiqued and revised (L arm unfreezes the last GRU + output; primary measure greedy PER; core about 7.7 GPU h, cap 10 h). Not frozen or committed yet.
- New open decisions in the [decision queue](questions/decision-queue.md#open): D-36 (P19-05 Q1-Q4; recommended yes / core only / yes / yes) and D-37 (Gaddy GPU front end, about 5 GPU h; decide after the CPU-only result).
- Records: roadmap, tracker, open gaps, decision queue, HANDOFF; dashboard rebuilt (609/826 done, 50 externally blocked, 28 parked).

## [2026-12-11] query | Gaddy silent EMG: first pre-registered CPU end-to-end run (P19-09 step 2)

- Loader review fixes in `fidetype.data.gaddy_emg` (ligatures, dropped letters as OOV, hyphen note, size check before read, `RecursionError` -> `ValueError`, CTC feasibility count) with tests. New `fidetype.lm.g2p` (our own G2P: rules + letter model on CMUdict; held-out word accuracy 0.6145) with tests. Phoneme targets now cover train 8,038 / 8,055, dev 199 / 200, test 98 / 99.
- Blocked LM: Tatoeba English minus 1,665 sentences matching any Gaddy sentence (exact or 8-word run).
- [Pre-registration](../experiments/2026-12-11-gaddy-emg-path/preregistration.md) hashed before training. F1c conv front end, 60 epochs, 2.31 h on CPU (cap 4 h); dev PER 0.7025.
- Test, scored once ([results](../experiments/2026-12-11-gaddy-emg-path/results.md)): PER 0.711 (time-shuffled 0.715), WER 1.110, CER 0.753; guard tau = 1.0 on dev (degenerate) -> 96 / 99 commits, 0 correct; no-brain audit `warn` (lm_share 0.363, mostly empty outputs on zeroed input; guard withholds 0.737 zeroed, 0.909 noise). C1 pass (tiny margin), C2-C4 fail.
- Reading: the front end reads per-recording statistics, not the phoneme time course; the threshold rule lacked a "no commit at risk 1.0" clause. Data card updated: [Gaddy dataset](entities/gaddy-silent-speech-dataset.md#p19-09-step-2-first-end-to-end-result-2026-12-11-cpu-only). Next: stronger front end (D-37) and a fixed guard rule, each pre-registered.

## [2026-12-11] setup | Records: owner answers D-36 and D-37, P19-09 stall cause, P19-05 runner
- D-36 and D-37 decided (owner: "yes" to both) in the [decision queue](questions/decision-queue.md#decided). D-36 as recommended: Q1 yes, Q2 core only (cap 10 GPU h), Q3 yes, Q4 yes; a final GPU OK is still needed after the preconditions. D-37: CPU stall check first (done), then about 5 GPU h.
- P19-09 step 2 (`830f9475`, negative): test PER 0.711 against 0.715 time-shuffled; the registered guard threshold degenerated to tau = 1.0. Stall cause (`2b90b503`): long recordings in the training batches keep the model on the plateau; training on recordings of 8 s or less first escapes it. The F1g GPU job is prepared, not approved.
- P19-05 (`96d2474b`): the pre-registration holds the D-36 answers; the drop-score file is built; the runner is done; a code review ran and its fixes are applied. The queue entry is not approved.
- New gaps 533-536 = P19-12 (C5: P19-11 T15 FB control pre-registration), P19-13 (P19-05 CPU scoring stage), P19-14 (retry counter across restarts), P19-15 (P19-09 step-3 pre-registration and GPU code review) in the [open gaps](questions/open-gaps.md) and the [roadmap](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now).
- GPU queue order: `p19-05-multi-person`, `p19-09-gaddy-f1g`, `p15-62` (deferred, D-30). All three stay not approved.

## [2026-12-12] setup | Records: P19-15 done, P19-09 step 3 result, gaps 537-541
- [P19-15](questions/roadmap-standard.md#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review) done; gap 536 closed (`961c6430`, `618066d6`): guard rule adopted, step-3 pre-registration frozen and hashed, GPU review fixes, adapter with 20 CPU tests and its review fixes.
- F1g GPU job under D-37: 2026-12-11 21:12-21:48, 0.589 GPU h of 5.5 h; best epoch 43, dev PER 0.3693.
- [P19-09 step 3](../experiments/2026-12-11-gaddy-emg-path/results-step3.md), scored once (`cd0552bd`, `dea7a2d1`): test PER 0.3639 against 0.9738 time-shuffled; WER 0.6738; 16 commits, 0 exact; C1, C2, C4 pass; C3 fails (`lm_share` 0.458); audit `warn`. One speaker; the test split is now used.
- New gaps 537-541 = P19-16 (length-matched null, `in_progress`), P19-17 (word- or phrase-level commit), P19-18 (context-aware guard risk), P19-19 (stronger front end), P19-20 (second person or dataset) in the [open gaps](questions/open-gaps.md) and the [roadmap](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now).
- Tracker: 4 agent runs and 1 GPU job row added; dashboard rebuilt (610/835 done, 50 externally blocked, 28 parked).

## [2026-12-12] setup | Close CMake and React CI gaps

- P2-74 (gap 480) and P2-78 (gap 484) closed. b2815df added a Linux Release build, install and relocated CMake consumer. The Linux Release install and consumer examples step passed in hosted run 48134864413. 35ec498d covers both React 18 and 19 in the SDK peer range. The react (19.2.4) and react (18.3.1) jobs both passed in hosted run 48147643863. The tracker has 62 tasks in progress.
- P19-08 (gap 526) remains in progress. `3f0f0a1b` reports label U. The gate refused 60.5% of added harm against the 90% target. The later handoff retained the tighter gate, larger or pooled check set and wrong-commit endpoint on other T15 sessions. No independent closure review was located.

## [2026-12-12] setup | Synthetic guard replay, length null and CSV review status

- **P5-60.** Independent review passed for the registered t15-m4-13 release on 900 paired synthetic segments. Both arms passed the commit criterion in each kind (0 rest, 0 other movement, 1 other modality per 300). The gate suppressed all 300 offers each on rest and other movement. It offered on 287/300 other-modality segments (299/300 ungated). Offers are descriptive. Real-activity interruption rates remain unmeasured. Pending owner commit. [Replay review](../experiments/2026-12-07-p5-60-gated-nontarget/notes-2026-12-12-replay-review.md)
- **P19-16.** Independent reviews passed for the output-length null (47 CPU tests) and the descriptive rescore of 99 stored step-3 test items. The length-null share was 0.3275 and the Gaussian-input share was 0.4577. Their difference of 0.1302 is descriptive only. This second use of the test split cannot establish a causal LM contribution. The registered Gaussian-input C3 criterion (<0.25) still fails. Pending owner commit. [Implementation review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null-review.md) [Rescore review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md)
- **P4-25.** The author replayed 152 published CSV records. One leading and one trailing ASCII space survived reading and serialization. All IDs and strings matched and Trust-ready conformance had zero failures. Independent review passed for these 152 records and the separate 32-row scored OCR replay. Pending owner commit. [Edge-space review](../experiments/2026-12-12-p4-25-edge-spaces/notes-2026-12-12-review.md)

## [2026-12-12] setup | Hub replay ready for commit and two reviews in progress

- **P13-10.** All five criteria are ready for owner commit. (1) The reviewed hub replay CLI writes NTS streams from the registered adapter. (2) All three adapters record the track and unit hash in the header. (3) Actual file, LSL and WebSocket transports produced the same decisions locally. (4) From the verified Dryad source, fidetype hub rerun --level replay reproduced all 11,295 bytes of the published T15 always-commit card (816 units, SHA-256 362e6b755aa023fd2ac422ee7e67127c599ab88a42bdb7489bfcbbc8b12a6a88). All 18 focused tests passed, and the review recheck passed for provenance and malformed archive handling. (5) The registry change for seven tracks with unchanged splits is committed in 0ffedd44. Gap 82 stays open pending the owner commit. [Published card](../benchmark/results/v0.2/b2t25-t15__published__always-commit.json)
- **P19-08.** The v2 aggregate analysis passed independent review against the unregistered draft on 20 synthetic CPU tests. Initial producer review found that actual loader IDs were checked after fitting began and valid cells omitted local and bank PER counts and training-drop evidence. Fixes are in progress. The original refusal criterion still fails. [Analysis review](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-analysis-review.md) [Producer review](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-producer-review.md)
- **P2-27.** Initial M4-12 CPU resume review found duplicate validation history after a stale periodic checkpoint and a shortened first training-loss averaging window after restart. Final model, optimizer and Torch RNG matched in the loss-window check. Fixes are in progress. [Resume review](../experiments/2026-11-14-m4-12-decoder-retrain/results/notes-2026-12-12-resume-review.md)

## [2026-12-12] setup | Close gap 527 as measured

- **P19-09.** Step 3 measured the end-to-end path on 99 published test recordings from one speaker (aggregates cd0552bd, report dea7a2d1). WER was 0.6738. Committed-word precision was 0.5263 over 152 words. Of 16 sentence commits, 0 were exact. The Gaussian-input share was 0.4577, so C3 failed its 0.25 ceiling. The audit verdict was `warn`. P19-16 through P19-20 retain their separate follow-up scopes. [Closure review](../experiments/2026-12-11-gaddy-emg-path/results/notes-2026-12-12-roadmap-closure-review.md)
- **P19-08.** Input preparation passed independent recheck on seven generated CPU cases. Both findings were resolved: local and shared-bank reference phones are reconciled, and malformed source members produce the expected CLI error before publication. Historical provenance and the unregistered v2 study remain pending. [Preparation recheck](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md)
- **P3-02.** The Collector privacy fixes passed review and 41 checks. The privacy filter now checks exported keys and screens kept personal fields and identifiers. P3-02 remains open for the remaining processor work.

## [2026-12-12] setup | Close governance gap 348 and record focused reviews

- **P9-04 (gap 348 closed).** D-12 approved the six-level governance ladder. Commit 57ab0763 landed December 3. The seven-day objection window expired December 10. The December 12 GitHub check covered all issues and PRs updated since December 3. Only unrelated release #2 appeared. There were no issue or PR comments in the period, no reviews on #2 and no comments on the change commit. All 14 local maturity tests passed with the test file unchanged in the working tree. Hosted maturity run 49044095248 passed. Tests run 49044095383 remained red in the previously recorded CI job families, including all-green (gap 518).
- **P19-05.** Independent review passed the aggregate renderer after fixes. Eighteen focused synthetic CPU cases passed. Contradictory seed and comparison outcomes were rejected before report replacement. Actual study results and a study verdict remain pending. [Renderer review](../experiments/2026-12-11-multi-person-decoder/results/notes-2026-12-12-render-results-review.md)
- **P19-07.** The SQLite checkpoint hard-link fix passed synthetic recheck for the database and sidecars in rollback-journal and WAL modes. The measured T15 CPU audit awaits a quiet RAM window. [Checkpoint review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **P3-01.** Experimental gRPC and receiver fan-out passed review. Direct device receivers and the contrib directory are still in progress.
- **P3-02.** The standalone per-user calibration module passed independent recheck on seven synthetic CPU tests. Collector feedback and recalibration wiring is under review. [Calibration review](../experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md)
- **P15-103 and P19-01.** The paired counterbalanced producer and compare.py passed independent synthetic review after fixes to identifier privacy and identical-artifact score-band checks. All 31 producer and comparison tests passed. Real reversed-exposure fits, verified paired decisions and source-checked exposure are still needed to distinguish selection effects from transfer failure. [Producer review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-paired-decision-export-review.md) [Comparison review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-counterbalanced-review.md)

## [2026-12-12] setup | Collector rechecks and post-run scoring

- **P3-02.** Ready for owner commit. Both correction-channel isolation fixes passed independent recheck on six generated CPU tests. Only the bound session emitted guard decisions, and closing the channel left the raw branch active. The parser rejected ambiguous receiver prefixes. Subject- and session-bound corrections reached the recalibration gate through the configured embedding entry point.
- **P3-01.** The OpenBCI contrib receiver passed independent recheck after both counter fixes. All 17 focused generated CPU tests passed. Six independent CLI probes covered invalid counters and wrapped Cyton and Daisy counters. Native receiver review and Collector wiring remain in progress.
- **P19-05.** The scorer metric map now documents post-run scoring and report transfer. Synthetic CLI checks covered a sole BUDGET_STOP (M-N/G-N) and a conflicting FAULT marker (No result). Both preserved the summary digest. These checks establish terminal handling only. The study verdict remains pending. [Scorer metric map](../experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).

## [2026-12-12] setup | Collector, selector and installer reviews

- **P3-01.** Ready for owner commit. Independent device receiver recheck passed all 39 focused CPU tests. Native receiver wiring passed review with 106 tests passing and four optional skips (two grpc and two pyarrow). Checks used generated inputs. Hardware and hosted CI were outside the review.
- **P3-03.** The Linux IBus bridge passed independent synthetic review on all 20 checks using the Collector exporter callback. Native IBus, D-Bus and insertion into a real editor remain unverified.
- **P19-01 and P15-103.** Independent synthetic review passed for selector input separation. Each selector received only its assigned packet. Swapping exposures failed the producer check. Real paired fits, curator verification of assignment, independence and session matching, and registration and admission remain open. [Selector review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-selector-inputs-review.md).
- **P17-01.** Hosted run 49029199033 exercised a public KT-sEMG recording and generated LSL sessions on Windows, macOS and Linux. CI installed LSL after app installation. Verification of LSL from the installer alone remains open. Replacement packaging is under review. [Hosted desktop session run](https://github.com/zhangzibo/fidetype/actions/runs/49029199033).
- **P14-37.** The packaged installer still lacks a pretrained decoder. The three-OS desktop session run does not establish decoder inclusion.

## [2026-12-12] setup | macOS bridge and optional LSL packaging

- **P3-03.** Independent review passed for the macOS InputMethodKit bridge after both focus fixes. Twelve generated CPU tests and four independent probes covered focus loss and replacement during activation and insertion. Revoked bindings delivered nothing. A fresh binding delivered one committed prefix to the replacement test client. Native macOS editor delivery remains unverified. The updated Collector guide describes host integration and its verified scope. [Collector guide](../docs/collector.md).
- **P17-01.** Optional LSL packaging passed independent review after the Windows installer added a runtime preflight for the x64 Visual C++ DLL. The base variant is unchanged. The new packaging still needs a hosted three-OS matrix run and a clean Windows image test of refusal when the prerequisite is missing.

## [2026-12-12] setup | Local correction proposal, HID button reports and M4 comparator

- P1-22 status documents reflect Dec 11 Development acceptance and are ready for owner commit. The objection window runs through Dec 15.
- P3-03 passed 62 synthetic Apple HID button tests. Native delivery and the control pointer path remain open.
- P19-08 passed synthetic snapshot and CLI checks. Historical verification and the v2 study remain pending. [Review receipt](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-compare-m4-review.md).

## [2026-12-12] setup | Python local corrections and SDK reference reviews

- P1-01 and P1-22 passed the Python SDK recheck with 58 synthetic tests. TypeScript work continues.
- P8-01 and P8-05 passed T11 review locally. TypeDoc generated 277 pages with 14 documentation warnings. Rustdoc generated 351 pages. Local links passed. Python autodoc and deployment remain open.

## [2026-12-12] setup | Corrections, pointer timing and Python reference reviews

- P1-01 and P1-22 passed 10 TypeScript correction tests across both package entries, including cross-realm byte decoding.
- P3-03 passed 52 synthetic pointer checks. Independent 10 Hz and 50 Hz streams delivered every expected report. Native delivery still needs hardware verification.
- P8-01 and P8-05 passed local review for the interim inspect renderer. Sphinx autodoc, Napoleon and source docstrings remain open.

## [2026-12-12] setup | Independently verified local three-SDK matrix

- P8-01, P8-05, P1-01 and P2-03 remain in progress. The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358. The reviewer checked the rendered matrix against the report and the six manifest rosters. The report identifies the roster but does not pin each vector or SDK binary. Reviewed cross-check report SHA-256 `22df492a46d6579d246c13171659b603337b8a3397e880ea6141109df1171db2`.
- The interim T10 preview now renders all three previously missing method docstrings from adaptive.py. Sphinx autodoc and Napoleon integration is under development.

## [2026-12-12] setup | Aggregate consistency, reference previews and packaging

- P19-08 passed conditional aggregate review. Ordered training labels and historical identity remain unverified. [Review receipt](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-verify-top1-review.md).
- T10 Sphinx and inspect previews each exposed 349 public anchors. The reviewer verified all 294 and 494 local references respectively.
- P2-06 tracks packaging for the existing C ABI, C# SDK and Kotlin SDK.

## [2026-12-12] setup | CLI reference, local SDK packaging and browser parity workflow

- T13 passed review for root help and 77 command paths after privacy and syntax fixes.
- P2-06 verified the offline Kotlin consumer on Windows x64, .NET 6 native preflight, and 43 pinned source files plus CMake targets for the C packages. Actual .NET 8 and package-manager builds remain pending.
- P2-03 passed static review of the same-checkout comparison workflow. Browser execution of that workflow remains pending.

## [2026-12-12] setup | Local package export and hosted reference routes

- P2-06 verified a Conan 2.35.0 local export against 43/43 pinned files and static NuGet workflow wiring. Package builds remain pending.
- P8-01 and P8-05 verified the committed reference pages and demo code at 1e944799. All 415 checked same-site links resolved. The host still lists FEP-0011 as Draft and returns 404 for the five generated preview routes. [Pages run](https://github.com/zhangzibo/fidetype/actions/runs/49044095277).

## [2026-12-12] setup | Weaker-noise component reviews, preview verifier and benchmark paths

- P15-63 replay, admission and card components passed generated CPU rechecks. The draft pipeline still awaits integration, measured scoring and card issuance.
- P8-01 and P8-05 passed local verifier review against the genuine 358-vector report. Hosted workflow execution remains pending.
- P8-12 portable defaults and examples passed review across six benchmark scripts. Other tracked paths remain open.

## [2026-12-12] setup | Portable path rechecks, draft replay and frontier writeups

- P8-12 passed isolated checks across ten test files and four tools, including synthetic rental speed argument parsing without a home directory.
- P15-63 passed generated pipeline and frozen fluency rechecks. Real replay remains pending.
- P15-12 updated the E1, E2 and E3 result writeups. Index integration is underway.

## [2026-12-12] setup | Frontier index review and generated guard recheck

- P15-12 passed local review for owner commit with all 22 listed dependencies. The indexes cover the E1, E2 and E3 results and the completed FBX power study. Hosted link verification remains pending.
- P15-63 passed 19 generated guard cases and ten independent input-scale substitutions. Real replay remains pending. [Guard review](../experiments/weaker-noise-controls/notes-2026-12-12-guards-review.md).

## [2026-12-12] setup | Integration rechecks, group-test rule and weaker-noise protocol

- The [owner review handoff](progress/owner-review.md) records the integrated P19-16 pass and reconciled Collector and scorer guides.
- P13-25 awaits an eligible group test after the template and checklist update. P8-12 covers portable paper, docs and wiki paths. Historical paths remain open.
- P15-63 passed prospective protocol review and generated input, n-best, decoder and study-driver reviews. No private inputs or measured scoring were involved.

## [2026-12-12] setup | Offer finalizer ready and local preview checks

- P5-62 passed all six criteria for owner commit. The four reviewed blobs match the working tree. [Finalizer review](../experiments/2026-12-07-offer-provider/results/notes-2026-12-12-guard-finalizer-review.md).
- P15-63 word decoding and draft serialization passed synthetic review. Measured replay remains pending.
- P8-01 and P8-05 verified nine more guides, the combined API, CLI and matrix preview, the latest redirect and 279 rule links locally. Hosted publication remains pending.

## [2026-12-12] setup | Review-ready dashboard, site search and draft CLI

- The dashboard now expands to show the 12 review-ready tasks among 61 in progress.
- P8-01 and P8-05 passed local search via direct file and project-subpath navigation. Local recovery checks passed. Hosted verification remains pending.
- P15-63 passed its seven-case generated CLI recheck for draft failure reporting. Measured replay remains pending. [Review receipt](../experiments/weaker-noise-controls/notes-2026-12-12-cli-review.md).

## [2026-12-12] setup | Windows Rust/WASM build and site preview checks

- P2-03 joined the owner review list after independent local Windows debug parity checks. Hosted release-profile and multi-OS evidence remain pending.
- P8-01 passed the five-route and T20 candidate checks. The whole-tree rustdoc link diagnostics remain under review. P8-05 passed the phone layout and 5.37:1 OFFER contrast recheck in both themes. Hosted publication remains pending.

## [2026-12-12] setup | Local owner-preview link check and experimental gRPC wording

- P8-01 verified both checker review hashes. All 1,235 files in the saved preview passed the local check. External targets were listed only. Hosted checks and publication remain pending.
- Corrected the P1-05 table to record experimental same-machine gRPC replay at `5010076e`.

## [2026-12-12] setup | Rust first stream, concept routes and prospective tie decision

- P8-01 passed local Rust quickstart review. A separate 439-file build checked the concepts index and eight guides. The 91-file wording check passed. Hosted verification remains pending.
- Opened D-38 for a common word-LM tie rule before future use in either counterbalanced arm. P19-01 and P15-103 remain in progress. [Decision options](questions/decision-queue.md#decided).

## [2026-12-12] setup | Local SDK binding and counterbalanced selector rechecks

- P1-05 passed generated input validation and reader wake-up checks for the experimental in-process SDK binding. Standard adoption remains open.
- P19-01 and P15-103 passed generated selector and candidate-evidence rechecks for error precedence and private diagnostics. Real eligibility and D-38 remain open. [Fit review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-fit-review.md) and [candidate-evidence review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-candidate-evidence-review.md).

## [2026-12-12] setup | Curator runner and T16 local guide reviews

- P19-01 and P15-103 passed the synthetic curator-runner recheck for procedure substitution and private CLI diagnostics. D-38 and study eligibility remain open. [Runner review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-run-counterbalanced-review.md).
- P8-01 verified seven rendered guides, a generated decoder adapter and certified-prefix display in loopback Edge. LSL and BrainFlow checks covered navigation. P300 and demo/TypeScript tutorial checks covered links and source. Hosted verification remains pending.

## [2026-12-12] setup | Corrected the registered Collector soak status

- The 15:29 PST handoff established that epoch 1 was interrupted after 3,721/8,640 pairs. Its lifetime memory peak and terminal 24-hour verdict remain unavailable. P3-11 and gap 114 stay in progress.
- The operator recheck passed 27 synthetic tests. No recovery or new run was launched. [Read-only inspection and recovery](../experiments/2026-12-07-collector-soak/results.md).

## [2026-12-12] setup | SDK text forwarding, native guide examples and assessment scoring

- P3-03 passed the replay and loopback Edge checks for certified text. P1-22 passed ten explicit correction tests on the shared public exports.
- P8-01 passed three generated Windows tests for the rendered LSL and BrainFlow examples. Physical-board and hosted checks remain open.
- P19-01 and P15-103 verified the frozen-export scorer with generated evidence. Guard capture, real eligibility, D-38 and measured comparison remain open. [Review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-assessment-review.md).

## [2026-12-12] setup | Generated editor lifecycle and guard-capture rechecks

- P3-03 passed 28 generated InputMethodKit checks and 23 Windows-safe IBus harness checks. Both Linux opt-in cases skipped. Native macOS and Linux delivery remain pending.
- P19-01 and P15-103 verified guard capture on generated inputs with 15 tests and 432 independent comparisons against frozen scoring behavior. Measured capture and the study remain pending. [Capture review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-capture-review.md).

## [2026-12-12] query | Implementation batch repair verification

The initial and repair receipts account for 176 distinct passing pytest cases and nine offline LSL checks. The repair resolved the local-model fixture and pageable-bench mock failures. The VM-only shortcut transition and separate SDK preview verification remain outstanding. No task advanced to owner review. [Batch results and remaining gates](progress/engineering-batch.md#december-12-validation-receipt).

## [2026-12-12] query | Local archive and limited projection

The verified archive and limited projection bring the batch to 187 distinct passing pytest cases (176 + 5 + 6), plus four Node search and nine PowerShell LSL checks. The M4-13 personal comparison awaits a fix and is excluded. All three companion guides are reconciled. The D-27 follow-up leaves the alternative projection contract open and real preparation paused. [Batch receipt](progress/engineering-batch.md#december-12-validation-receipt).

## [2026-12-12] query | Owner credit wrap-up

P15-19 records 87 generated adapter passes. The measured criteria remain open. At the owner's request, Codex stops after this records pass to conserve credits. Claude's GPU job is separate. All edits remain unstaged, with no commit or push. [Final counts and review scope](progress/engineering-batch.md#p15-19-final-adapter-verification).

## [2026-12-12] query | Related work and tooling review wrap

M3-03 meets its local positioning criterion and awaits owner commit. Of 61 in-progress tasks, 14 are ready and 47 remain on the engineering checklist. Three tools and tests/test_hub_cli.py passed static review after the cache propagation correction in tools/data/queue_after.ps1. Three stub cache checks and one focused test passed. The tracked inventory fell from 609 files and 1,575 matching lines to 605 files and 1,571 matching lines. P8-12 remains open. The [wiki index](index.md) links the new source pages and four scope reviews. Codex is paused at the owner’s request. Claude’s GPU work remains separate.

## [2026-12-12] query | Owner integration and local closures

The owner integrated the SDK and Collector (7e78b939), experiments and papers (4e875484), and benchmark, site, CI and docs (3042b6eb). The parent includes the reviewed wiki sources and frontier indexes with these records. Thirteen of the fourteen reviewed tasks meet their local criteria. P1-22 stays in progress through the Dec 15 objection window. The tracker now has 48 in progress and zero ready flags. The owner reported nine passing path tests and passing hygiene and wording checks. Hosted CI is unverified for this integration. Claude’s live budget is excluded. Automatic work stays paused. The parent handles Git publication. [Item receipts](progress/owner-review.md).

## [2026-12-13] ingest | Brain error and surprise signals, Hasson-lab ECoG language papers, inner speech, three niche datasets

- New source pages: [Goldstein et al. 2022](sources/goldstein-2022-shared-computational-principles.md), [Goldstein et al. 2025](sources/goldstein-2025-conversation-embedding.md), [Zada et al. 2025](sources/zada-2025-podcast-ecog.md), [Kunz et al. 2025](sources/kunz-2025-inner-speech.md). All read in full text (Kunz: Europe PMC author manuscript).
- [Hou et al. 2025](sources/hou-error-encoding.md) moved from abstract level to full text: per-task trial counts and accuracies, the online numbers (79.5 %, 76.5 % of errors at 8.5 % false positives), two internal contradictions noted (300–550 vs 300–450 ms window; 86 % vs 90 % headline).
- New concept [error-related potentials](concepts/error-related-potentials.md) from Chavarriaga 2014, Schmidt 2012, Spüler 2015, Milekovic 2013 and Hou 2025, with our take on using the user's error response to catch decoder- or LLM-invented words.
- New entity pages: [Podcast ECoG dataset](entities/podcast-ecog-dataset.md) (CC0, 15.51 GB as hosted, not the 6.05 GB of the snapshot size field; download started outside the repo), [MEG-MASC](entities/meg-masc-dataset.md) (CC0, 107.31 GB) and [Nieuwland 2018](entities/nieuwland-2018-dataset.md) (CC BY 4.0, 127.17 GB). The last two were not downloaded: both are over the 50 GB limit of the owner's approval.
- Cross-links added in the E2 and E3 write-ups, brain foundation model, Meta FAIR Brain & AI, NeuralBench, Dryad intracortical datasets and Brosler et al. 2026. Raw sources and dataset rows: [`references/README.md`](../references/README.md).

## [2026-12-15] lint | D-42 Codex breadth checks
- Closed P14-117 (gap 411) after three independent Edge checks on `eae5caa7`. Keyboard focus was visible in both themes. With 128 cards, the scroll fix preserved the focused draft and caret. Both cancel and confirm worked in the native clear dialog. Manual assistive testing remains separate.
- Closed P14-86 (gap 367) in `39574758`. All 28 focused tests passed. Review found a missed `py.typed` check. After the fix, re-review passed on 340 entries and negative probes for missing files, sections, anchors and `py.typed`.
- Closed P2-04 for the existing `@fidetype/sdk` 0.1.0 WebSocket client (`e1de346d`, version handling `ae1821ec`, replay forwarding `7e78b939`). Nine focused tests passed and local Edge replay delivered five decisions in order. Publication is separate.
- P8-12 (gap 457) remains open. Seven historical tests now use portable paths in `eae5caa7`. Five isolated guard cases passed and independent review accepted the fixes. Hosted CI on main is pending.

## [2026-12-15] lint | D-42 typing feedback, leaderboard and platform checks
- Closed P14-112 (gap 402) in `6bc87c64`. After whitespace normalization, changes to case or punctuation within committed text count as wrong. Edits beyond a committed prefix do not count. Tests had 26 passes and 3 platform skips. Independent review passed both sets of checks (6 and 4).
- Closed P6-03 in `6bc87c64`. The leaderboard has 57 entries across seven current tracks with baselines and three legacy tracks. Six broken download links were fixed without numeric changes. Six tests and the local 447-file build passed. Review covered 18 links and 10 track pages.
- Closed P2-43 (gap 329) on `4f7e5d80`. Hosted run 49658643111, job 152950956237 (`typing-wcag`), used Ubuntu 26.04 and Node 24.22.3. The headless typing and WCAG tests both passed, with 0 skipped and 38 deselected. Both required flags were enabled in the existing workflow.
- P2-63 (gap 446) remains in progress at `5b59787d`. Static review and 17 local Windows tests passed. Three config IDs matched under two NumPy configurations. Hosted results on Windows, Linux and macOS are pending.
- Closed P5-55 (gap 346) in `25e224cc`. Python export and the Python and Rust loaders reject explicitly disabled portable guards. Review caught a missing check in the Python frozen loader. The fix preserves legacy files that omit the flag. All 84 CPU checks, 33 Rust tests and 482 golden decisions passed. Independent re-review passed 66 checks and additional probes.
- P3-03 remains in progress at `0ca84da5`. The macOS adapter requires consent for the focused widget. Review found a duplicate binding. After the fix, 53 generated CPU cases passed and independent review passed 41 checks and additional probes. Native macOS and other platform evidence is pending.

## [2026-12-15] lint | D-42 desktop sessions, Windows startup, proposals and site checks
- Closed P17-01 under the original criteria. Run 49663792603 on `eae5caa7` passed Windows 152969261215, Linux 152969260196 and macOS 152969260768. Each job checked bundled LSL location, license and runtime. Generated LSL yielded OFFER, COMMIT, ABSTAIN, COMMIT. Public replay yielded three decisions. Corrections persisted. The guard loader changed later. At `a6a4d05a`, one local accessibility test ran without skips and passed keyboard, switch, labels and withheld-text isolation. P14-37 still needs the missing-runtime VM check.
- P2-45 remains open. Run 46593810157, job 142457867961, failed reading `sup.json` at startup. The test retry in `2da98403` passed two focused checks and ten independent probes. Ten clean Windows CI runs preceded the change. Ten post-change runs are pending.
- P8-12 remains open. Syntax checks covered 58 portable references in 12 historical README guides at `a6a4d05a`.
- Indexed the independently reviewed [FEP-0013 draft](proposals/0013-commit-extent.md) in `a6a4d05a`. P1-17 and P1-26 follow D-18 option A. D-43 asks for a proposal-only PR and a separate RC5 implementation PR after acceptance. No normative changes.
- P8-01 and P8-05 remain open. Hosted checks covered 405 HTML pages, 1,746 unique targets, 1,398 valid search entries, 279 rule redirects and playback pause and reset. Five generated references were absent. Locally, `18c52a0e` added navigation and search for 46 archived v0.1 sections and preserved 447 routes and 279 shortcuts. Seven Node tests, six Python tests and review passed. D-44 asks about combined delivery after review. Automatic Pages delivery from main remains unchanged.
- P2-51 (gap 370) remains open. Commit `b20cad31` added the required `typecheck` CI job. Seven regression tests passed locally. Pinned mypy matched all 855 existing diagnostics. Strict TypeScript checks passed for browser and Node targets. Review fixes for shifted line numbers and checker output passed recheck. Hosted CI on main is pending.
- P8-01 and P8-05 remain open. Commit `8c090e7a` added a combined Pages build that defaults to off. Only the owner setting `FIDETYPE_PAGES_SDK_REFERENCE` to `true` enables it. The variable remains unset. Local checks passed (23 tests and 15 subtests). Review confirmed that all 447 ordinary paths were preserved and all five omission cases were rejected. Hosted CI is pending. D-44 remains open.
- Closed P14-136 (gap 463). In `bc5b7704`, `chose_offer` retains `medium` reliability under D-19. Selecting an offer is an explicit action, but limited alternatives can hide errors when a user picks a near match. The guide documents `--min-reliability high` to exclude choices. Calibration policy is unchanged. Four focused tests, ten independent tests and a six-record probe passed.
- P2-01 remains in progress. Commit `bc5b7704` added 58 generated Python semantic convention keys. Generator parity and 332 uses in vectors were verified. After the YAML workflow coverage fix, 129 local tests passed with no skips. Both SDK guide examples passed (stream round trip and semantic convention keys). Hosted CI verification and the full Python SDK 1.0 requirements remain open.

## [2026-12-15] lint | Standards and privacy guide
- Closed P8-20 (gap 531) in `e683356b`. Independent review checked 11 official primary sources and the technical and legal distinctions. All 17 links, the 448-file local site build and wording checks passed. The guide recommends defaults without legal assurance. No outreach occurred.
- P8-18 and P2-56 are in progress. D-43 and D-44 remain open.

## [2026-12-15] lint | Manual runbook, action pins and public wording
- P2-54 closed. Independent review passed the manual runbook criterion in `d00311dc`. Both jobs remain queue-only. The nosync2 stress test is blocked until it supports pausing. For the convolution benchmark, monitor the detached child and recover elapsed time on restart.
- P2-56 remains open. Commit `ac0959bb` pins 104 external action references by full SHA, including 92 changed references. Independent review verified all 16 mappings. Twelve assertion tests passed after the YAML flow syntax fix. Hosted CI is pending.
- P8-12 remains open. In `597b1b1b`, path cleanup in four historical utilities passed tests. Other historical paths still need review.
- P8-18 remains open. Decision on 2026-12-15. Extend wording checks to maintained public content, including charts and 404 pages. Commit `597b1b1b` removed the demo ID label. Nine tests passed and the local check covered 141 files. Hosted CI is pending.
- Closed P8-19 (gap 503). The 2026-12-15 decision in `9bd8993c` retains stable machine identifiers and uses readable display labels. Renaming identifiers could break rescore comparisons, history and saved links. All 57 leaderboard entries were verified. [Decision note](progress/leaderboard-identifiers.md).
- Closed P2-50 (gap 336). Commit `9bd8993c` documents one writer per shared file and a standalone precommit check in `tools/session/README.md`. The check reports lines changed since review. Twelve tests and independent probes passed.
- P8-18 remains open. Commit `9bd8993c` extended visible label checks to experiment names. Eleven tests passed and 141 files were clean. Eight labels improved, 65 targets stayed unchanged and all 36 devices were reproduced. Hosted CI is pending.

## [2026-12-15] lint | Shard weights, control labels, launch drafts and signal evidence
- P2-59 closed. Commit `2743bd2c` gives all 254 test files weights and warns when a file lacks one. Six tests and 30 probes passed, including the missing-weight warning.
- P2-58 closed. Commit `3191b61f` uses 246 macOS file timings from run 49664006505, job 152971522278, and eight fallback weights. The maximum to minimum shard load ratio fell from 1.345 to 1.014 on replay of run 49663792696 and from 1.304 to 1.090 on run 49478254502. Both met the 1.10 target. These ratios compare sums of file timings. Wall-clock performance was not measured. Ten review tests passed.
- P1-24 closed. The dated note in `docs/stream-compatibility.md` (`3191b61f`) directs readers to RC4 section 7.4.3. The optional `control.id` string may repeat. Accepted FEPs remain historical records. FEP-0005 is formally Draft. Vectors C27 through C29 were checked.
- P10-01 closed. Commit `3191b61f` contains six draft posts and seven contact notes. All seven links were checked. No outreach occurred. The owner decides whether to send or publish.
- P4-47 remains open. Commit `3191b61f` corrected `docs/signal-processing.md`. Neither the KT-sEMG dataset description nor the paper abstract establishes the voltage unit. The loader preserves the stored scale. Confirmation of the unit or a documented conversion is still required.
- P4-23 remains open. Work started on the two-host LSL hypothesis harness. Decision parity, zero faults and paced real-stream latency measurements on two hosts remain unverified.
- P4-24 remains open. Work started on the LSL frames harness. Real frame streams must still demonstrate decision parity with both the in-process and batch routes and zero faults.

## [2026-12-15] lint | macOS capacity policy, Ubuntu timing replay and worktree cleanup
- Closed P2-60 and P2-75 (gaps 415 and 481) in `8bd466bb`. The [manual fallback](../CONTRIBUTING.md#macos-runner-shortages-2026-12-15) requires confirmed runner unavailability and the exact tested revision. Allow at most one retry per affected macOS leg and two requests per SHA. Keep the original red result. Missing results block CI. The exact release commit must pass the full suite.
- P2-57 remains open. Commit `8bd466bb` uses median hosted Ubuntu timings from 24 jobs for 246 files plus eight fallback weights. Eleven tests passed. Review checked 508 generated cases per OS covering 254 files. Held-out replay projected a median critical path of 898.0 seconds versus 1014.2 seconds previously. The final table had a worst historical max/min ratio of 1.103. Hosted runtime improvement remains unverified.
- P2-55 is blocked. Windows denied `git worktree prune` on nine stale metadata-only directories. The old `ORIG_HEAD` values were already ancestors. Both current checkouts remain intact. No manual deletion occurred. Await an owner maintenance window for a normal prune and verification.
- P4-23 remains open. In `4b2326f9`, 23 synthetic tests passed. Both CLI roles ran through 816 simulated paced trials with no faults. The harness recovered the injected 12 ms delay. Actual two-host latency remains unmeasured.
- P4-24 remains open. In `16bbf8d7`, 37 generated tests passed after fixes to fault serialization and strict completion checks on timeout. Transport, in-process and batch decisions matched across 816 synthetic trials. The tests recorded 1,632 inlet closures. Real-stream parity remains unverified.
- P8-12 remains open. Commit `4b2326f9` made paths portable in three historical analysis scripts without changing formulas. All 15 tests and independent review passed. Other historical paths still need review.
- These checks used no real data, devices, network or GPU.

## [2026-12-15] lint | Ganglion sample indices and benchmark proposals
- Closed P4-20 (gap 168). Commit `26e7a77d` checks Ganglion sample indices against the [OpenBCI GUI packet tracker](https://github.com/OpenBCI/OpenBCI_GUI/blob/master/OpenBCI_GUI/PacketLossTracker.pde#L219-L265). The firmware and accelerometer settings determine the sequence, so callers must specify the mode. A gap of one or more whole cycles is indistinguishable from continuity. Independent verification passed 28 synthetic tests and 80,200 transitions. No real recording was used.
- P6-07 (gap 30). The offline aggregate coverage comparator in `c23df50d` passed 41 synthetic tests. Independent CLI review covered all seven supported tracks. D-45 awaits the owner. Ranking policy and existing eligibility are unchanged.
- P6-11 (gap 174). Awaiting the owner decision on D-46. The proposal warns about identical text on distinct trials where repetition is intentional and separates unseen-text evaluation. Existing eligibility is unchanged.
- P4-24 (gap 187) remains open. Commit `c821f9e2` passed 78 synthetic cases after review fixes for checking the pinned configuration and closing partially opened inlets. Real-stream parity remains unverified.
- P2-06 remains open. In `12495299`, a fresh offline Release build and a relocated C consumer passed ABI and generated-frame checks. Eight tests and four independent checks passed. The new vcpkg and Conan CI workflow passed 19 offline checks and seven independent checks. Hosted package manager runs are pending. Hosted run 49680905653 passed the separate local NuGet consumer check.

## [2026-12-15] lint | Local signal documentation, retry checks and hosted site failure
- P8-12 remains open. Local unpushed commit `ea419951` made 14 paths portable across seven analysis modules. Five tests and an AST review passed. Other historical paths remain open.
- P4-41 closed locally. Local unpushed commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates give a mean flag rate of 13.37% with the wrong notch and 0.13% with the matched notch across three equally weighted KT-sEMG runs. The runs had no independent fault labels.
- P4-42 closed locally. Local unpushed commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates show a robust bulk scale of 0.62 on the Mendeley file versus the Gaussian reference of 1. The median output standard deviation was 1.10.
- P4-43 remains open. The unstaged clamp comparison passed 16 synthetic tests and review of paired flags. Real evidence of the effect on flags or decoder output and a clamp decision remain open.
- P2-24 remains open. The unstaged P14-65 retry race fix passed 16 tests and 12 independent probes. Automatic review rejected the local commit citing a prior Git hold. Git writes remain on hold. The onset fit cache remains frozen under P4-12.
- P18-10 remains open. Unresolved. Hosted run 49674783070, job 153008256675, reported exit 3 at `tests/test_site_how_to.py:117` on `6bc87c64`. This is the first observation here. The introducing commit is unknown.
- P13-30 remains open. The official metadata for Dryad file 4150350, version 374060, matches the recorded size and SHA-256. The registry, documentation and test changes passed two tests and independent review. They remain uncommitted.
- P14-129 remains open. Uncommitted checks prevent silent and explicit accepts from gaining reliability through false labels at export and downstream. Opt-in requires a literal boolean true. All 70 focused checks and independent recheck passed. These checks cannot authenticate coordinated changes. D-19 still disables audit unlock pending P14-126.
- P2-18 remains open. The uncommitted mock gfx1101 probe passed 18 synthetic tests and 14 independent checks. Real hardware verification and the Toronto wrapper remain open.
- P2-27 remains open. Three F3 trainers passed fresh-process resume tests on synthetic inputs. Independent recheck of random number generator state passed. The changes remain uncommitted. M4-13 remains frozen. CG and E2 passed independent cold reviews of fresh-process restart tests with CPU PyTorch. CG used generated FB fixtures and E2 used generated frozen-arm fixtures.
- P18-10 remains open. Uncommitted fixes address the ACK closure race and guard against invalid welcome and ACK messages. All 58 focused checks and both independent sets (33 and 12) passed locally. The WebSocket typing fix passed 672 independent comparisons. Isolated mypy reported zero new and zero stale diagnostics against the 855-entry baseline. Hosted verification remains open.
- P4-33 remains open. The uncommitted update to docs/signal-processing.md clarifies the sensor geometry needed for spatial separation and the causal limits of windowed tSSS. Public MEG data testing remains pending.
- P13-29 remains open. Work on per-file SHA-256 tooling for emg2qwerty is underway. No actual dataset files were processed or verified.

## [2026-12-15] lint | Local packaging, locked sync and checksum verification
- P2-06 remains open. Hosted Local C packages run 49686313744 at `206604b7` built both vcpkg and Conan packages and ran their installed consumers. The unstaged `local-maven.yml` passed independent static review. All 12 pin tests and the local Windows consumer passed. The official ZIP pins were verified. Hosted Maven remains pending.
- P18-10 remains open. MNE Raw replay failed before tests during locked dependency sync (run 49686313547, job 153048410193, `206604b7`). The `arrow` and `grpc` extras added in `1b1d0b8d` are missing from `uv.lock`. The failure remains open. Keep locked sync enabled. The owner has ruled out running uv.
- P13-29 remains open. The opt-in generator for per-file checksums from a verified archive passed 24 synthetic checks and independent verification. The manifest from the actual emg2qwerty archive remains pending.
- P2-10 remains open. The 2026-12-15 PyPI check found no `cp315` wheel for h5py 3.16.0. Python 3.15 CI still awaits that external dependency.
- Git writes remain on hold. No items closed.

## [2026-12-15] lint | Local typing server and paired replay checks
- P14-131 remains in progress and uncommitted. The real typing server used a BrainFlow synthetic board and a generated decoder. HTTP answers produced two sure links and one missed wrong commit. The gate refused calibration. Five author runs and three independent runs passed. The CI step fails on missing or skipped tests. Hosted Linux remains unverified.
- P6-17 remains in progress and uncommitted. The paired raw-window replay CLI passed review for both generated and pinned offline routes. Eight focused tests and independent percentile and resampling checks passed. Decision time excludes acquisition and OS typing. No real measurements were collected.
- P8-12 remains open. Personal home paths in the progress records now use the portable `<user>` placeholder. Historical files elsewhere still need review. Links, hashes and numerical results were preserved.

## [2026-12-15] lint | Local CPU restart checks and portable script paths
- P2-27 remains open. Fresh-process CPU restart tests passed independent review for the P11-01 generic trainer, E1 text, P15-33 strong augmentation and A1. New A1 checkpoints preserve the Torch RNG state. On a generated fixture, the resumed epoch-2 loss matched the uninterrupted loss of 1.317937. Legacy resume gave 3.053721. Old checkpoints emit a warning and retain prior behavior. All 23 tests passed. An independent recheck confirmed restoration of test RNG and backend settings. Historical results are unchanged. Hardware remains unverified and M4-13 remains frozen.
- P8-12 remains open. Four audit and reader scripts now use portable paths in 15 more places. Five tests passed. Independent review confirmed the syntax comparisons. Other historical paths still need review.

## [2026-12-15] lint | GEN-7 readers, type checks and browser timeouts
- P1-01. Under GEN-7, Python, Rust and TypeScript event readers stop at the first end, reject invalid prefixes and honor header resets. Single-stream validators still reject multiple streams by design. Nine Rust and 14 TypeScript focused tests passed. The mixed UTF-8 fix passed re-review.
- P2-01. The Python GEN-7 reader stops at the first end, rejects invalid prefixes and honors header resets. For JSONL files and stdin, `nts-conform check` separates streams before the first end and reports each independently. Checks passed across 24 focused tests, 36 kit cases and 162 report comparisons, plus independent rechecks. Standalone checks return structured failure reports for malformed profile values. Unknown profile strings fail when the version is omitted or set to 0.1 or 1.0. Newer minor versions ignore unknown strings without crediting profile coverage. Independent review passed 72 malformed-value comparisons and 144 enum comparisons.
- P2-51. One annotation fix reduced the local mypy baseline from 855 to 854 known diagnostics, with zero new or stale entries. Hosted verification is pending.
- P18-10. Main run 49676233515 on `2da98403` timed out on Ubuntu desktop keyboard and Windows local voice correction tests. The browser navigation fix preserved the original assertions. Three local browser tests and two independent checks passed. Hosted verification remains pending.

## [2026-12-15] lint | Hosted SDK and wording checks and combined patch history
- P2-51 closed. Main run 49683988302 at `e9f94158` includes `b20cad31`. Job 153060187203 passed Python type checking against 855 known diagnostics (step 5) and strict browser and Node TypeScript checks (step 6). A separate uncommitted annotation fix leaves 854 locally with zero new or stale diagnostics. The hosted result covers 855.
- P2-63 closed. Main run 49676776452 at `a6a4d05a` includes `5b59787d`. Python 3.13 passed the same three generated dataset ID assertions on Ubuntu (153020256509, step 5), Windows (153020256534, step 5) and macOS (153020256278, step 9). No skip was reported for `test_trust_user_check.py`. Other datasets remain unverified.
- P8-18 closed. The 2026-12-15 decision extends checks to maintained public wording, including charts, 404 pages and experiment labels. Main run 49683988302 at `e9f94158` includes `597b1b1b` and `9bd8993c`. Hygiene job 153040427812 passed the wording check at step 8. The two guides replaced M4-13 and D-02 with descriptions. Only RC4 Appendix C.2 names G-2, G-3, G-4, G-12 and G-13 in the spec README and G-1 in the Rust README are exceptions for these hits.
- P2-53 remains open. All five patch effects landed by `f62d1605`. Three later main runs passed the combined suite (46989812159, 46992296364 and 46998832807). The required pre-landing branch run remains unverified. D-47 awaits the owner.
- P1-05 remains open. Four in-process and eight gRPC probes passed locally. The SDK guide clarifies the experimental bindings. Formal standardization remains open.

## [2026-12-15] lint | Hosted action pins and measured Ubuntu shard times
- P2-56 closed. Commit `ac0959bb` pins all 104 external action references by full SHA, with 92 changes and 16 independently verified mappings. All 12 local pin tests passed. Main run 49682670237 at `73ebdfc7` includes the change and completed successfully with 39 of 39 jobs passing.
- P2-57 closed. The slowest Ubuntu pytest job fell from 979 s in run 49676776452 (`a6a4d05a`) to 753 s in run 49683988302 (`e9f94158`, including `8bd466bb`). All six candidate jobs passed. The reduction was 226 s (23.1%). File inventories and case counts showed no unexplained loss. Two individual shards slowed. This single comparison spans other changes and runner variability. It cannot establish causation, a sustained gain or whole-workflow speedup.
- P2-45 remains open. Two of ten full green post-fix Windows runs are confirmed (49676776452 and 49682670237). Eight more are needed. Count runs, not shards.
- P2-53 remains open. Policy review passed. D-47 remains open pending the owner decision on retrospective evidence. The pre-landing receipt remains unverified.
- P3-03 remains open. The manual-only Linux IBus workflow passed local review. Native execution remains unverified.

## [2026-12-15] lint | Windows run count, browser timeouts and local reviews
- P2-45. 7/10 successful main runs after 2da98403 are confirmed, each with eight passing Windows jobs (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315). Three more runs are needed.
- P3-03. After the target continuity fix, the dedicated Android emulator runner and windowless macOS test passed independent review. Only generated and static Windows checks ran. Native execution remains pending.
- P8-12. Review confirmed removal of three more home paths from two historical stream scripts. Other historical paths remain open.
- P18-10. Windows keyboard and preview timeouts also appeared in runs 49683988302 and 49678071694. The pending shared helper change covers these cases. Hosted verification is outstanding.

## [2026-12-15] setup | Owner lifted the Git hold and the orchestrator published nine reviewed commits
- Verified main and origin/main at `2a5ad626` after `206604b7`. Earlier uncommitted status notes describe the state before publication.
- `ea419951` made analysis paths portable. `f2c7966e` documented weak-mains detection and robust scaling limits.
- `a0fe7b60` updated SDK readers and profile validation. The 854-entry mypy baseline is now committed. The earlier hosted evidence covered 855.
- `6bcc8bbc` closed P14-129 (gap 438) through the dated rationale for a descriptive audit bound and P14-131 (gap 440) through the real server and synthetic board test. Hosted verification remains separate.
- `73316973` added native editor checks and Maven packaging. `6eff744a` updated restart and save handling.
- `dfc482dc` closed P13-30 (gap 356) with matching Dryad and local archive metadata. It also added replay and clamp tools. `9afb7092` removed more personal home paths.
- `2a5ad626` recorded the pre-landing evidence requirement. D-47 remains open and P2-53 remains externally blocked.

## [2026-12-15] lint | Nine commits published to main (43187adf..a0ce18d0) and hosted checks
- Automatic approval review blocked publication of the seven records after `a0ce18d0`, citing earlier no-write instructions. The owner later lifted the hold. Commit 90b1ec92 published the records.
- P1-01 and P2-01 remain open. Local Python, TypeScript and Rust fixes for full-width sparse rows in files and streams passed review after corrections to precision, header isolation and mixed rows. Rust uses a conservative fallback for ambiguous rows in caller-built raw streams. The fixes reached main in 3c7fa58a. Broader criteria remain open.
- P1-01 and P2-01. Local rechecks passed for malformed decision profiles in Rust and TypeScript (`db70d749`), sparse rest mass (`0f97e804`) and HYP-5 writers (`c6fcd70c`) after fixes for all-rest input, integer handling and TypeScript serialization.
- P3-03. Windows consent and deactivation changes in `e240e654` passed the native windowless check. A standard editor test remains pending.
- P8-12. Local review passed for 13 portable paths across three historical analysis scripts in `c2ae4871`. Commit `e73cc8b1` resolves offer-control recheck paths from the configured data root.
- P2-06. The readiness guide in `f1455f00` distinguishes package checks from registry publication. Hosted run 49706552207 at `2a5ad626` passed both Maven package consumer builds. The remaining non-primary registry publication flows are unimplemented and unauthorized.
- P14-131. Hosted Linux job 153116699627 passed the live server check.
- P18-10. Main run 49706552283 failed Rust parity (153116699788), TypeScript parity (153116699609) and two Windows jobs (153116700068 and 153116700240). The exact failing parity mutant was reproduced and the fix in `db70d749` passed local rechecks. Commit `d6524074` waits for browser readiness before sending live previews. One local headless test passed. Both parity checks passed at `f1455f00` in run 49709061909 (jobs 153126576560 and 153126576729). Hosted verification of the browser fix remains pending.
- P12-09 (gap 530) is in progress. Commit `a0ce18d0` adds a draft, an offline scorer, a nonnormative action provenance note and a guide. Independent synthetic checks passed. Only listing metadata was verified on PhysioNet. No registration, real-data run or empirical result.

## [2026-12-15] lint | SDK publication and Windows CI evidence
- The owner revoked all prior holds. All 23 reviewed files are on GitHub main in 3c7fa58a (SDK) and 90b1ec92 (records). P1-01 and P2-01 remain open.
- The initial P2-45 count included eight fully green workflows through 49709061909. The later review counts Windows CI results independently.
- P18-10 (gap 518) remains open. Main run 49710412811 at a0ce18d0 failed in job 153134188545. The WebSocket pipeline test reported a producer error at tests/test_collector_pipeline.py:408 (expected producer_errors == []).
- No new closures. The dashboard still shows 665/842 countable tasks done.

## [2026-12-15] lint | P2-45 Windows CI gate and publication status
- P2-45 and gap 331 closed locally. 10 Windows CI runs show no failure. All eight Windows pytest jobs passed in each of ten main runs descended from 2da98403. Eight workflows passed in full (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315, 49709061909). Both additional runs included test_gpu_queue.py on both Python versions. Run 49677680126 at 18c52a0e recorded 11.6/10.9 s (macOS cancelled). Run 49706925550 at 43187adf recorded 12.1/14.7 s (Rust and TypeScript parity failed). This count makes no claim of ten consecutive runs or ten fully green workflows.
- P2-01 remains open. Commit 4f957afd reached main. Python, Rust and TypeScript writers reject frame times that collide after rounding to nine decimal places. Python also rejects invalid signal-quality units. Python and TypeScript guard against reentrant frame writes from callbacks. Independent review passed after the TypeScript reentry finding was fixed.
- P18-10 (gap 518) remains open pending hosted verification. The WebSocket fix for delayed cumulative acknowledgements was pushed in aefd27d5. Hosted run 49717439494 was queued at the last check. The records shipped in c29eb853. The earlier 23-file SDK and records batch is already on GitHub main (3c7fa58a and 90b1ec92).
- Dashboard totals are 666/842 countable tasks done.
- P3-03 remains open. The macOS input controller now revokes the old field before client lookup can trigger a callback. Review and 45 local tests passed. Native macOS verification remains pending.
- P8-12 remains open. The historical path fixes in `retro_check.py` and `analyse.py` passed one generated test and static cold review.
- Automatic approval review initially rejected both pushes. Both fixes later reached main in 30932858 and c90ea9a9.
- The Nov 8 beam path identified here was fixed in cb91c50a.
- Rust and TypeScript parity passed in runs 49714741696 and 49714778388. Both full workflows remain pending.

## [2026-12-16] lint | R-83 macOS callback, historical paths and type checking

- P3-03 remains open. 30932858 revokes macOS field consent before client lookup can trigger a callback. Independent review and 45 local checks passed. Native macOS gates remain pending.
- P8-12 remains open. Reviewed path fixes reached main in c90ea9a9 (overlap and commit analyses), 49d3193f (seven Nov 12-14 analyses) and cb91c50a (beam retuning and word offers). The two Nov 8 runners and their test were recovered from files filled with NUL bytes. Recheck passed for unset, empty, tilde and absolute roots after the fallback fix. At fc486dc2 the home-path matcher found 544 tracked files with 1,263 matching lines and none in src/fidetype or sdk. Preserve results and provenance in 181 reports and logs, 58 configurations and 95 protocols (691 lines total). The incremental CI guard leaves historical matches in place.
- P18-10 remains open. After run 49718191652 failed type checking, fc486dc2 separated NumPy and Python maxima in frame normalization. The independent pinned checker found 853 diagnostics against 853 recorded. GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## [2026-12-16] lint | R-84 crash dumps, replay paths and Python frame precision

- P2-32 and gap 295 closed in c40ff8ee. Windows saved a minidump after the Dec 15 crash. The page file and dump settings passed inspection. Windows Error Reporting named rtwlane613. Earlier crashes remain unexplained.
- P8-12 remains open. e975406a replaced 13 hard-coded paths in six personal replay and benchmark scripts. Independent review and four tests passed for unset, empty, tilde and absolute data roots.
- P2-01 remains open. 2c5eabb8 keeps Python StreamWriter frames normalized after JSON rounding and float32 conversion. Independent review, 35 focused tests and 200 generated boundary frames passed.

## [2026-12-16] lint | R-85 writer precision and collector replay paths

- P1-01 remains open. In 5d4b6837 the Rust and TypeScript writers preserve normalization through JSON rounding and float32 conversion. Review found that scaling finite scores could overflow. Both writers now keep the original score in that case. Independent review passed after the fix. All 90 Rust tests, the no_std check, and TypeScript builds and tests passed locally. Python, Rust and TypeScript produced identical parsed values for the extreme-score sample.
- P8-12 remains open. In 98ea3363 four scripts now use the configured data root for collector replay, learned confidence, prefix commits and streaming prefixes. Independent review confirmed that path suffixes and pins stayed intact. Four generated tests passed for unset, empty, tilde and absolute roots.
- GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## [2026-12-16] lint | R-86 SDK writer callbacks, IDs and JSONL export

- Commit 84ce7591 shipped ten SDK fixes in one batch.
- P1-01 remains open. Python, Rust and TypeScript now skip used hypothesis IDs, including IDs from raw events. Rust and TypeScript validate signal-quality units. Python and TypeScript release IDs when delivery fails and guard against terminal callbacks. Local checks passed for 94 Rust tests, the no_std build, 102 TypeScript tests and TypeScript type checks.
- P2-01 remains open. Python JSONL export preserves dense normalization and distinct frame times. The writer blocks end during a pending write and retains accepted frame times and counts if flush fails. Independent review passed after both fixes. All 50 focused Python writer cases and 14 export checks passed locally.

## [2026-12-16] lint | R-87 React typing usability and accessibility

- P2-66 follow-up aa29b4a3 shipped ten React typing improvements. Shortcuts ignore IME composition and key repeats. Escape clears a correction draft. Action names and choice groups identify the decision. Mixed-direction text and narrow layouts keep choice numbers readable.
- All 46 tests passed, including Python feedback export and Chromium checks for right-to-left layouts, forced colors and a 320 px viewport. axe found no automated violations across 12 states. Manual color contrast checks remain.
- Independent recheck passed after fixes to the RTL assertion and wrapping of the demo text echo.

## [2026-12-16] lint | R-88 Portable paths in ten experiment scripts

- P8-12 remains open. Commit c3f6d94a removed 27 lines matching the local path check across ten scripts. These cover four latency and streaming scripts, three guard scripts and three benchmark and scoring scripts.
- All 16 generated CPU path checks and independent static review passed. Verification ran no experiment scripts and accessed no experiment data.

## [2026-12-16] lint | R-89 EMG paths and completed steps

- P8-12 remains open. Commit 437b7e09 removed 21 lines containing local home paths from ten EMG analysis scripts. All 40 generated CPU path checks and independent static review passed.
- The tracker now lists 49 distinct completed steps across nine commits. P2-32 already counts as a completed task and is excluded from the step list. Task totals remain 667/842.

## [2026-12-16] lint | R-90 EMG trust and benchmark paths

- P8-12 remains open. Commit 332cfaef reduced home-path matches from 23 lines to zero across ten EMG trust and benchmark scripts. All 80 generated CPU cases passed across 20 scripts, including 40 new cases. Independent review passed.
- The tracker now lists 59 distinct completed steps across ten commits. Task totals remain 667/842.

## [2026-12-16] lint | R-91 Ten reviewed roadmap closures

- Ten reviewed roadmap IDs closed. The tracker now has 677 of 842 countable tasks done, up from 667. Nine gaps closed. The completed_batches list is unchanged. Standing owner preference. A batch means ten distinct roadmap IDs closed only after each meets its done-when criterion. Substeps receive no credit.
- P15-60 (25c197dc, gap 237) bounded repeat sensitivity under independent groups and common marginal risk. In the generated arm A example the pass probability rose from 9.40% to 11.02% at 5.01% risk. The analysis gives no empirical hold-out verdict.
- P13-23 and P13-31 (47a01174, gaps 349 and 357) retain intact groups, screen individual tests at 20 assignments and verify why B2T fallback loss stays zero. Ten CPU tests and 120 probes passed.
- P15-66 and P16-16 (cb42c959, gaps 259 and 253) require complete future F3 labels with both D flags and separate set comparisons against every required null. Review caught malformed scope lists and integer flags. The fixes passed re-review and 26 CPU tests. Earlier verdicts stand.
- P14-134 (f6e755e5, gap 461) used the documentation option. The guides and manifest correct the frame-order explanation. Equal 77/80 emissions do not prove invariant features. The pinned card and gate are unchanged.
- P17-10 (3b945553) added the US and EU AAC regulatory map and corrected the FDA link. The owner still handles legal review.
- P13-25 (gap 351) applied the group rule in plan 97de5293 after independent critique. The synthetic test (c323ab0f) covered 210 placements and 2,520 size-preserving groupings per placement. Independent reproduction confirmed limited power (208/2,758).
- P15-64 (726f5419, gap 245) documented the numerical limit and published the card. The guard made 2 original, 17 truncated and 6 noise-mixed commits. Three checks blocked zero items. The flags cannot identify a causal gate. No fix is claimed.
- P15-93 (380b5642, gap 506) documented the dated ACI removal and D-23 replay checks across eight T15 runs and both T12 seeds. Review corrected the distinction between estimated time to zero and observed final thresholds.
- All ten passed review after corrections. Both new question pages are indexed. No new gaps or owner decisions.

## [2026-12-16] ingest | R-92, ten reviewed roadmap closures

- Main at 6daa9ecc. Ten distinct reviewed IDs closed, from 677 to 687 of 843 countable tasks. Claude added P19-25 (ee41573f), raising the denominator from 842. No substeps counted.
- P5-45 (5c2f534b) quantified the shared-grid limit of 2, 8 and 8 test commits. Alternative thresholds remain untested. P11-22 (b201b7f6) needs at least 8 exceedances in 40 more draws under the proposed test. No new draws or firm duplicates verdict.
- P11-29 (847bdfe3) accounted for all 1,135 sessions. No fresh BX3 test remains in the split. P11-15 is partial and open. The batch p95 of 64.82 ms does not decide streaming latency.
- P15-16 (7fdf5c55) found 13 control passes in 21 rows but no advance useful-rate threshold. Await a prospective test of grounded T15 M4-13 with learned confidence. P15-61 (ffb36e7f) tested a spontaneous notice bound in simulation only.
- P15-74 and P15-75 (dc8364a3) closed by decision notes. No Plan A cell triggered the drift study. One source seed supports only the fixed-checkpoint comparison.
- P15-78 and P15-80 (127d6160) retained the indexed day layer without a grouped benchmark and verified the prior synchronous hybrid registration (a7cc7da7). P15-48 results remain outstanding.
- P15-90 (353c1ad7) requires matched C2 for every future E0 fit in the new plan. Seven rules tests and a generated resume replay passed review. The original torch tests were unavailable on recheck. No retrospective control for seed 51. P15-67 remains open.
- P4-47 remains unresolved. The KT-sEMG voltage unit is unconfirmed. No GPU runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new gaps or decisions from this batch.

## [2026-12-16] ingest | R-93, ten reviewed closures and four partial updates

- Main at bd7cf8b2. Ten reviewed items closed, taking the count from 687 to 697 of 843 countable tasks. 146 remain. The four partial items below stay open.
- P15-71 (14d7b320) quantified correction markers. Effective deletions identified 204 of 1,697 errors. The offline predictions were never displayed, so the archive cannot measure live rejection or learning gain. The proxy replay remains unrun.
- P2-21 (6b9fc4d2) stopped MIOpen GRU retries on the two failed Windows builds. Synchronous hybrid passed at 1.70 times native throughput. P2-36 (194d9135) verified private-index publication by two concurrent sessions across eight commits with disjoint paths. Each session keeps one publisher.
- P1-22 (57ef21a1) recorded Development-only acceptance of FEP 0011 after the objection window. RC4 intent feedback still forbids free text. P14-29 (71af07df) found no direct checking duration in the reviewed sources. The T15 prefix advantage was 2.07 safe WPM under the default assumption and 1.82 at a flat three seconds.
- P5-40 and P14-47 (809a3de9) closed on numerical evidence. The original direction gate has zero unused eligible sentences. Both packaged versions have 40 LTT items against a minimum of 45, zero commits and vacuous safe WPM. P14-133 remains open for a new registered split.
- P16-08 (bd7cf8b2) declined ten-fold transfer at an estimated 65.3 GPU-process hours under proportional scaling. P16-09 and P16-10 (55c12324) declined the NICE fallback and 16 cluster retraining fits. The two retraining estimates were 10.16 and 11.61 hours. A1 outcome B stands.
- Partial work at 6b9fc4d2 covers Toronto BatchNorm for P2-18, pending hardware smoke. P2-22 traced the bf16 failure to a run using native GRU and asynchronous input. The cause is unknown. P4-53 (fbd16e29) corrected the lag cutoff to 23 passing and 24 failing out of 468. The interval across delays or seeds is missing. P6-05 (4be36454) documented 34 LTT bursts against 45 required and 0/172 exact first choices. No alternative guard or split was evaluated.
- No hardware or real-data runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new owner decisions or gaps.

## [2026-12-16] ingest | R-94, nine reviewed closures and seven partial updates

- Main at `71b88781`. Nine distinct reviewed closures take the tracker from 697/843 to 706/845, leaving 139 countable tasks. P2-10 and P2-53 moved from externally blocked to done and now count. No substep credit.
- P2-01 (`71b88781`). Versioned 1.0 Python streams retain the legacy default. Checked decision logs cover text, intent and control. Review findings on cancellation, quality, invalid scores and replay were fixed. Local CPU checks passed 296, skipped two for jsonschema and deselected seven. Focused re-review passed 68. With jsonschema isolated in TEMP, all 184 tests in test_intent_trust.py, test_control_trust.py, test_sdk_decisions.py and test_sdk.py passed with zero skips, including both previously skipped checks. No release. Hosted CI queued.
- P2-10 (`1471930f`) used the named-blocker alternative. The 47 h5py 3.16.0 wheels lack cp315 support. Python 3.15 CI remains pending. P2-53 (`38003fa9`) used the D-47 exception for these five patches only. The owner accepted three passing main runs after landing. Pre-landing CI remains unverified.
- P11-03 (`63e93c16`) added opt-in aligned support for each lexical label occurrence. The LM disambiguated a generated homophone. All 48 checks passed, with masked inputs re-reviewed after two fixes. Benefit on recorded signals remains unmeasured for the strict option.
- P15-21 registered the reciprocal swap checks at `22bd2680` before `c5308984`. Independent reproduction verified exact checks across 42 cards and 19 patterns. Relative and absolute error bounds stayed below 0.05 under the registered assumptions. Historical independence remains unknown.
- Four numerical decisions. P15-47 (`fe66863d`) declined an estimated 6.3-hour five-seed extension. The smallest passing budget remains unknown. P15-77 (`048a2473`) declined combined GRU validation at an illustrative 50.63 hours and four later fits to repay it. P15-79 (`ee042adb`) retained the GRU. Arm I covered at most 1.97% of the estimated input budget and reported no T15 PER. P16-17 (`74f096f6`) found the A1 design cannot separate concept and repetition effects. No new training or recalibration.
- Still open. P15-08 and P15-09 (`e6e2a3d3`) lack the clean arm, matched tracks and reverse comparison. P13-27 (`f824b76a`) narrowed the grid to three values that leave 60 thresholds unchanged. P16-15 (`2243dfc4`) bounded forced choice only. P16-11 (`22ad1f26`) has 99 sessions against 120 for four separate roles. Within-person comparisons remain possible.
- P2-29 (`61381317`) found no Python Triton provider in the Windows ROCm preflight. No compiled benchmark ran. P2-55 remains blocked after the approved normal prune. Windows denied all nine stale removals. Both live worktrees remain intact with no manual changes.
- The queue freeze remains in force. `p15-62` stays disabled. GPU and real-data work remain pending. No new gaps or owner decisions.

## [2026-12-16] ingest | R-95, ten reviewed closures and four partial items

- Main at `bdbacf83`. Ten reviewed closures since `aa012fdf` bring the tracker from 706 to 716 of 845 countable tasks, leaving 129. Hosted CI queued. No active runs. GPU idle. P15-65 smoke test deferred for insufficient available RAM. Queue freeze unchanged and `p15-62` disabled.
- P13-26 (`88349246`). Without the floor Toronto T-CAL committed 19 times (6 wrong) and T-XS 8 times (6 wrong). All three nulls certified on 20/20 seeds per guard. The NP exception and R2 gave a pass without useful discrimination.
- P16-15 (registration `ea2f2987`, results `065f0bc7`). Two-image EEG selection was 103/4,000 and 92/4,000, both below 5%. Neither arm had an observed wrong commit. Both passed the conditional error checks and N1-N3.
- P2-38, P2-40 and P2-42 (`c8dd7713`). Approved jobs with incomplete declarations trigger warnings. The log inventory covers eight commands under the documentation alternative. Start and watchdog checks cover all declared output disks.
- P14-22 (`348de748`). The original 250 records matched. Redirecting eight splits per B2T decoder crossed no original half-width in repeated splits, selective risk or v3. The two fixed-fit analyses received saved-table and count checks only. No new decodes.
- P2-39 (`ba372b4f`). Opt-in watchdog recovery now requires verified worker exit 3 and healthy checks. First review failed on launcher exits and final admission. Both fixes passed 42 fake tests and eight independent probes. The sandbox blocked dummy termination in the timeout test. That test passed in isolation outside the sandbox.
- P13-27 (`9abe1d64`). Independent rebuild recovered the S-T15 grid floor 0.40 (18.785 eWPM, 11/231 wrong). LTT restored the shipped 0.51. The 60 nulls and group checks reproduced. The overall null check still fails. Historical asset byte identity remains unverified.
- Other failed reviews resolved. P2-38 now rejects blank or NUL prune fields (20 focused tests). P2-06 rejects commented-out CMake targets and ZIP directories with payloads (26 generated tests).
- Partial only. P2-06 (`4dc089e4`) passed 26 offline package tests. Four release CI paths remain open. P6-07 and P6-11 (`84954519`) preview matched coverage and repeated-prompt rules. D-45 and D-46 selected the draft. Consensus and adoption remain pending. P2-27 (`64c215b8`) matched uninterrupted E1 logits files on fresh-process restarts after one and two models. Other paths remain open.
- P11-27 (47235dad at 22:00:15 PST). Guard renormalization, float32 rounding and the first writer of a shared cache key explain all 203/2,442 X2 window mismatches (1,043/11,689 ranks, zero residual). Independent replay and 10 tests passed. Native scores only. No downstream decision claim.
- P14-25 (004fe9ec at 21:50:43, bdbacf83 at 22:16:26 PST). R6 review passed. With keep-awake, M4-13 reproduced 16 commits, 104 offers and 3 wrong in 120 decisions. Edit 8 gave 18 commits and 4 wrong. M4-12 committed zero at both settings, so conditional error was undefined. None of five comparisons reached its registered Wilson half-width. The terminal max_streams record and complete aggregate after validation and cleanup establish completion. Empty exit.txt left the child exit code unknown.

## [2026-12-17] ingest | R-96, ten reviewed closures

- Batch started at 22:53 PST on 2026-12-16. Main at `12922f6a`. Ten reviewed closures since `03ce019c` move the tracker from 716 to 726 of 845 countable tasks, leaving 119. Finish times use Git commits. New starts are estimates from registration or batch start. CI queued. GPU idle. P15-62 still needs approval.
- P6-05 `d366bec2` / P15-65 `739530f1` / P11-30 `4a48c0c4` / P16-01 `cb7c0e01` / P4-43 `8ced410e` / P4-44 `3c76866a` / P16-11 `3c76866a` / P16-03 `c8a8c447` / P4-53 `d6df7e0a` / P4-40 `12922f6a`.
- KT closes by option (c). Smoke2 is retrospective. MEG timing alone did worse. Keep the EEG defaults. The P300 calibration delays passed with a fragile margin. B1b produced no G+ flags. Indexed two write-side reviews and 18 sources. P16-04 links to the safeguards and stays parked.
- P4-40 `034a052e` (Dec 16, 23:58:16 PST) and `12922f6a` (Dec 17, 00:01:42 PST). Keep the research EEG threshold at 0.5. Deliberate digital 60 Hz injections on 13 continuous bigP3BCI recordings tested the flag with the notch at 60 Hz. Both thresholds flagged 0/29,536 untouched channel-seconds. Only the varying 500 microvolt condition supplied large residuals after onset. Lowering the threshold to 0.25 reduced paired misses there from 26.53% to 5.58% but added 4,494 warnings in the first second after offset. Physical fault performance remains unknown. Cold replay matched all 144 paired rows.
- Review and recovery. The CPU smoke cleared an import issue and a memory pause after the monitor switched from launcher to worker PID. The timing control checked run, seed and participant identity. EEG analysis followed a local plan before its Git commit and reproduced exactly with `b6185b5a`. Review clarified the any-channel rule. B1b review separated the private inventory from its public projection and restored the N6 entropy component before fitting. The gate manifest preceded held-out scoring. The independent P300 recount reproduced all six totals and the 10,000 participant resamples.
- P11-15 timing (`dfcf4189`, `174c2904`) has not launched. P13-24 (`b9530874`) matched all 122 verification checks. The estimated 12.58-hour extension is pending. P14-133 (`7a3270b1`, `86b10781`) was running on CPU at midnight PST on Dec 17 (calibration builtin, 10 CPU-hour cap). All three remain open.
- P14-12 and gap 26 remain open (`9d162eee`, 23:53:12 PST). Partial coverage (81/254). The frozen word unigram raised exact matches from 3/81 to 10/81 and reduced CER from 8.015% to 6.807%. Calibration refused the guard. Near-uniform frames triggered 256/300 candidate commits and shuffled frames 123/300, both above the 15/300 cap. Refusal is neither certification nor a vacuous guard. Test commits remain unknown.

## [2026-12-17] ingest | R-97 first pass, three reviewed closures

- First pass from about 13:36 PST through `3bb27727`, after `9ad24b81`. Three closures move the tracker from 726 to 729 of 845 countable tasks, leaving 116. New starts are estimates. Finishes use Git times.
- P14-133 and P14-135 (`c3af4ac2`, 13:38:10 PST). The registered 30/27/49 split met the alternative LTT minimum. Both guards were feasible with zero LTT commits. On 80 test sentences the built-in guard committed zero and the LM committed twice, once wrongly. The LM also made one wrong commit on 80 frame shuffles within the allowed four. Decoder selection reused validation, tests were previously inspected and prompts overlapped. P14-47 numerical result only. The existing offer-only release stays unchanged.
- P2-06 (`a7053979`, 13:56:29 PST). Manual CI builds and verifies vcpkg, Conan, NuGet and Maven candidates. No dispatch or publication. P2-07 registry arrangements are separate.
- P5-25 `91b5829a` isolates the two private projections. P5-26 `3bb27727` checks roster and eligibility. Real verification and replay remain open. Mixed-text approval applies only to these two tasks. D-27 preparation for P15-48 remains paused.
- P6-15 `5cdaa663` checked KT, Toronto and original MEG cohort metadata. Fits remain open. P6-06 `f7a9ff4d` and `24d82446` registered and implemented input controls. The 27 held-out handwriting overlaps cannot replace the original RNN. Results pending.
- P2-24 1566ad03 (14:05:48 PST) adds bounded Windows replacement retries to six save paths across four historical runners. All 17 generated CPU review tests passed. Shared parallel and preprocessing changes must wait because P5-29 pins the entire src tree. The onset cache remains frozen under P4-12.
- P5-25 T12 matched 320 of 400 trials through the last checkpoint. The resource monitor stopped verification at 14:02 PST without logging which limit fired. No attestation or retry. A coordinated restart must check all 400 from scratch. T15 lacks an authenticated full matrix or ordered score digest. Different synthetic final frames produced the same historical digest. Exact agreement on all 701 outputs remains required. Neither replay ran.
- P4-12 The d6d14290 fit exited 0. The monitor reported INCOMPLETE after an unidentified job member remained at exit. Shutdown was confirmed. Independent verification of the fit digest, gate, bindings and budget passed. The frozen fit is accepted under the plan despite the monitor exception. Do not refit. Held-out testing has not started and requires separate authorization. F1, precision and CER remain open.
- P11-15 `dfcf4189` and `174c2904` blocked by load. Monitor stopped at 13:50 PST before any arm.
- P5-29 `a5f8c8b0` started at 13:57:26 PST under the reviewed supervisor after eight input pins passed. Calibration active at 14:04 PST. No outcome yet.

## [2026-12-17] ingest | R-98 T12 prefix replication and CPU study status

- One reviewed closure through `185d7115` brings the tracker to 730/845 countable tasks done, 115 remaining. CI queued.
- P5-29 (`185d7115`, 14:25:08 PST) completed the registered `a5f8c8b0` T12 comparison. The supervisor recorded exit 0 and completion at 14:20:50 PST. With midpoint 0.99 fixed, hybrid gave 4.499 versus single 4.507 safe WPM. The paired difference of -0.0082 (95% interval -0.0153 to -0.0031) favored single while clearing the -0.25 margin. Without reading cost both gave 4.761. Stream gave 4.739 with reading cost. Both stream comparisons were unclear. Median correct-prefix delays were 3.24 s hybrid, 3.42 s single and 1.16 s stream. All passed controls. Wrong trials were 19/400, 19/400 and 11/400 respectively. One participant, reused sessions and estimated word ends limit inference.
- P4-12 (`89eea982`, 14:15:29 PST) remains incomplete. The frozen fit passed independent checks despite the monitor teardown exception. Both test processes exited 2 on the final run. No resource stop was logged. Cause unknown. No retry, no refit and no full F1, precision or CER verdict. Any new evaluation requires a separate decision and preregistration accounting for test exposure.
- P5-25 (`81c58264`, 14:18:19 PST) verified all 400 T12 scores bit for bit from scratch. The interrupted attempt contributed no rows. Fixed, ACI and marginal bandit ACI gave 1.821 safe WPM. Sliding window and adaptive-window ACI prevented two wrong commits each but fell to 1.582 and 1.675. One simulated trajectory. The T15 first-batch provenance attempt exited 3 at 14:26:33 PST without a usable result or receipt. Cause and stage unknown. Neither byte equality nor mismatch was established. No retry, policy scoring or admission. Verification of all 701 outputs remains required. Mixed-text approval stays limited to P5-25 and P5-26. D-27 remains paused.
- P6-06 (`f7a9ff4d`, `24d82446`) passed independent inventory verification for both cohorts. T12 alone started at 14:27:43 PST under single-thread CPU supervision. Heartbeat at 14:28:43 PST. Freeze the entire `src` tree and all registered dependencies. No concurrent timing runs. Willett has not launched. Results and card updates remain pending. The 27/254 handwriting overlap cannot replace the original RNN.
- P11-15 remains blocked by load. The 13:50 PST stop preceded all timing arms. P5-29 ran from 13:57:26 to 14:20:50 PST without CPU timing overlap. Its earlier monitoring instructions are historical.

## [2026-12-17] ingest | R-99 neural input controls and CPU study closeout

- One closure since `b63ded7c` through `6500d29a`. P6-06 (gap 28) brings the tracker to 731/845 countable tasks done, 114 remaining.
- P6-06 followed `f7a9ff4d` and `24d82446`. Both registered CPU runs exited 0. Independent review passed for both reports. T12 v2 (196de840) reran all 880 trials with real, time-shuffled and zero neural input. Both CER gaps passed. The guard committed on 17, 1 and 0 trials respectively. It offered text on all 880 zero inputs. Always commit failed the 5% ceiling (880/880). Handwriting v2 (869a3d4a) covered all 27/254 sentences held out by both splits across three sessions. Real CER was 21.429% versus 100% on each control. The guard offered on 24 real trials, abstained on both controls and never committed. This gives no commit accuracy evidence. The published RNN retains its output-level stand-ins on 81/254. Rankings unchanged. [Results](../experiments/2026-12-17-input-controls/results.md), [T12 cards](../experiments/2026-12-17-input-controls/t12-controls.json), [handwriting card](../experiments/2026-12-17-input-controls/willett-controls.json), [benchmark guide](../benchmark/README.md) and [track table](../docs/benchmark-tracks.md).
- T12 ran 14:27:43 to 14:41:03 PST. Willett ran 14:42:29 to 14:46:32 PST after T12 shutdown and receipt checks. The reviewed reports landed at 14:43:58 and 14:49:43 PST respectively. Both aggregate hashes matched their receipts. All CPU studies for this batch have ended. Their freezes on `src` and registered dependencies are released. Earlier stop and resume instructions are historical. P11-15 still awaits a quiet slot.
- P2-24 (gap 281) remains in progress. fdd99843 protects EMG and logits saves. Review passed 23 generated EMG tests after repairs for missing labels and truncated markers, and five focused logits tests. 6500d29a protects shared parallel checkpoints, preprocessing and five historical runners. Review passed 21 shared publication tests after rollback and writer contention fixes, plus 28 historical tests. The study freezes have ended. The onset cache and full runner coverage remain open.
- P5-25 and P5-26 (gaps 73 and 74) remain in progress. The first T15 attempt was inconclusive. A separate authorized T15 diagnostic (14:47:54 to 14:48:11 PST) found 0 of the first 16 complete float32 output matrices byte-identical across 11 sessions. The cause, numerical differences and decision impact are unknown. The 701-output projection remains on hold. No admission, tuning, policy scoring or retry. The diagnostic exited 2 with a receipt. The verified T12 result in `81c58264` stands. Mixed-text approval is limited to these two tasks. D-27 remains paused.

## [2026-12-17] ingest | R-100 MEG prefix check and rank extension launch

- One reviewed closure since `c5316c62` through `b4bbb455`. The [dashboard](../wiki/progress/index.html) count moves from 731 to 732 of 845 countable tasks done, leaving 113.
- P4-33 (gap 341) closed at 14:56:05 PST. The documentation and public-data option passed independent review. c6040053 fixed the protocol before measurement. 4f0bb91b reports three SpanishBCBL recordings with 306 channels. Zeroing the fourth second changed 0/900 earlier output rows and 0/9 completed flag reports, then 300/300 tail rows and 3/3 tail reports. This checks startup in two-second chunks only. Windowed tSSS needs later samples. The preset adds no SSS or tSSS and the check establishes neither general causality nor noise removal quality. [Protocol](../experiments/2026-12-01-p4-31-preset-validation/meg-prefix-protocol.md), [public MEG check](../experiments/2026-12-01-p4-31-preset-validation/meg-prefix-results.md) and [causal limits](../docs/signal-processing.md#meg-noise-removal).
- P2-24 (gap 281) remains open. e870ae83 deferred retry imports in P11-09/11 so archived SDK reads still work. 8e69be38 covered seven EMG runners and dataset cache writes (26 generated tests). bdd49019 covered six CPU replay runners (18 tests), including two that load the checkout save helper by path without replacing the archived SDK. b4bbb455 covered profile and soak saves (nine tests). Re-review confirmed soak retry messages omit private paths and errors, and broken logging no longer reports failure after a successful save. Remaining work includes the M4-13 periodic evaluation cache and legacy one-shot helpers whose retirement is unconfirmed. Preserve pinned P11-14, P15-35/35b, F2-E3 for P15-26, P5-57, P13-24, P4-12 and P6-06 versions. Protect new versions before reuse, including the onset fit cache. Review direct training status writes separately and preserve exclusive directory renames. The static audit excluded depth studies and cannot establish full coverage.
- P11-15 (gap 125) remains on hold. Three further 20-second samples ending by 14:54:12 PST measured 54.94%, 51.19% and 44.68% machine load against a strict below-25% gate. The 1,221-item order, eight users, model digest, guard ID and 38 supporting files checked out. No timing arm ran. Recheck admission before each arm after the P13-24 slot is released.
- P13-24 (gap 350, [registration](../experiments/2026-12-16-es-rank/plan.md) `b9530874`). On 2026-12-17 at 15:04:10 PST the reviewed supervisor started attempt 001 at b4bbb455 and verified the S worker. All six wrapper hashes, 147 input pins and 122 verification receipts matched. The serial S, SL and summary stages have exclusive CPU use. Allow an estimated 12.58 hours plus overhead, with an 18-hour cap per invocation. No rank result yet. At 15:04:45 PST the first S checkpoint passed the 20-draw evidence check and archived first-draw comparison. The supervisor reported an active worker at 15:05:10 PST. The recovery review caught unverified stage skips and interrupted attempt markers. The revision binds successful receipts to the worker checks, log and ordered checkpoint hashes, and publishes claims and completion markers by rename. Re-review passed. See [HANDOFF](../HANDOFF.md) for frozen dependencies, checks, stop and recovery.

## [2026-12-17] setup | Rank study recovery after interruption

- P13-24 at 34f200d6. After the PC interruption, attempt 002 resumed at 15:32:34 PST on Dec 17. Three groups passed validation. Group 4 was all zero bytes and was preserved separately. The worker recomputed its 20 draws from the registered seed.
- Restored the zero-filled tracker from Git. No task changed status.

## [2026-12-17] setup | R-102 recovery hold and partial roadmap work

- P13-24. Attempt 002 ended at 16:32:01 PST with INCOMPLETE (SystemExit). Owned job termination was confirmed. The cause is unknown. No resource stop was logged. Independent validation confirmed all 155 S checkpoints (3,100 draws). No rank verdict. Keep all freezes. No restart during the preprint audit. Attempt 3 requires guard investigation, coordination for exclusive CPU use and separate approval. The independent check used validate_existing in `$env:TEMP/p1324-supervisor99-68ef3ab2/verify.py`. The preprint audit freeze remains in force.
- Estimated batch start 16:30 PST. Times below are Git commit times in PST. All ten tasks remain open.
- 16:34:31 P8-12 at af7478e4 uses the current interpreter for live-view snapshots and a sibling pythonw.exe when available. The repository-wide path cleanup remains open.
- 16:34:31 P12-09 at af7478e4 adds an offline false-accept versus utility report, SVG and generated checks. EEGMMI evidence and the action provenance decision remain pending. No safety claim.
- 16:36:01 P2-27 at bcbf86ff covers fresh-process schedule recovery for P15-41, P15-43 and P15-45. Four generated CPU cases cover block reuse, the saved first failure and completed runs. Other restart paths remain open, including frozen M4-13.
- 16:37:36 P1-21 at b0f22d57 records D-50. The recommendation keeps the written specification authoritative and both Protobuf and JSON Schema informative. Owner decision, specification record and alignment checks remain pending.
- 16:37:36 P18-11 at b0f22d57 adds the cross-body design, data and licence constraints and compute estimate. D-51 awaits owner review. P18-04 stays parked.
- 16:37:36 P6-07 at b0f22d57 adds examples of equal coverage with different scored units. D-45 keeps full scores separate. Public discussion, seven-day consensus and adoption remain pending.
- 16:37:36 P1-26 at b0f22d57 checked six links and three JSON Lines examples for the proposal-only submission selected in D-43. Submission, review, acceptance and RC5 implementation remain pending.
- 16:38:29 P1-27 at 970e2d1e compares two future consumer options on 40 generated vectors. Python RC4 checks passed. Rust evidence is source inspection only. A separate specification decision and any resulting implementation and conformance work remain pending.
- 16:41:50 P6-17 at 914386a0 adds optional aggregate tables for raw EMG decision time and recorded null exposure. Generated reports are excluded. Real paired evidence, end-to-end latency and matched intervals remain outstanding.
- P17-03. Ethics review is still outstanding. No submission.

## [2026-12-17] lint | R-103 historical tuning correction, benchmark draft and speed bound

- Base 5633c2c3. The independent historical review passed. R-103 historical correction. M1-C (f289ef35) compared r0 and r1 on identical blocks and seed without keystroke loss. Conformer layers fell from 4 to 2, dropout rose from 0.20 to 0.35 and time masks increased from 2 to 4. Parameters fell from 10.65 M to 3.54 M. Mean sentence greedy test CER worsened from 0.670 to 0.684. Shuffled CER was 0.669 and 0.681 respectively. Optimization also changed. No measured improvement or isolated factor effect. cbb6e8cf checked off tuning on 2026-11-08. Start unknown.
- [M1-C table](../experiments/2026-11-08-m1c-decoder-aux/results/table.md). The reported r1 shuffled-minus-real gap was -0.002 (95% interval [-0.008, 0.003]). The comparison used 947 training, 114 validation and 209 test segments. This correction brought the count to 733/845.
- [P19-09 results](../experiments/2026-12-11-gaddy-emg-path/results-step3.md). P19-09 already reports the one-speaker baseline on 99 test recordings (cd0552bd). WER was 0.6738 and CER was 0.4059. The guard withheld on all zeroed and Gaussian inputs. No committed sentence was exact (0/16) and C3 failed. Keep P15-55 parked under D-33 with no second completion.
- P15-53 remains open. 4e875484 includes the frozen T12 v2 trainer adapter, CPU checks and a generated roster dry run. The stage-two amendment remains an unregistered draft. Register it before any T12 run. Input admission, S7 tuning and measured replay remain pending.
- P15-67 remains open. 353c1ad7 records the prospective session-specific EMG plan with matched E0 controls. It grants no run approval. Training and the E and E0 comparisons against R at 3, 12 and 24 sentences per session with C2 and at least three seeds remain pending.
- P11-04. The spec and benchmark manuscript draft is complete at 61f863a1. Technical checks passed after two corrections to the methods. External peer review (P11-05) and submission are separate and remain pending. [Manuscript](../papers/spec-benchmark/manuscript.md). Approximate start 17:18 PST. Git finish 17:25:10 PST.
- P14-14 (gap 29) stays open. Reviewed arithmetic at afbe2db0 puts the current whole-sentence ceiling at 3.590386 WPM even with perfect selection at no cost. Beating 4.003056 WPM requires at least 6.561% of reference words in exactly correct top choices. The current share is 5.762%. The stronger decoder entry with certification status and both controls is still missing. [T12 speed bound](../experiments/2026-12-17-input-controls/t12-speed-bound.md).
- The breadth audit found no additional closure candidates. Final tracker count 734/845, with 111 remaining. Hosted CI pending. R-102 freezes and the P13-24 recovery hold remain in effect. No new runs or tests in this records pass.

## [2026-12-17] query | Two owner decisions (R-104)

- P1-21 (gap 321). D-50 approved at ef37ba77. The written specification governs through 1.0 Stable. Both schemas remain informative. Local generation matched and all 244 comparable cases agreed.
- P18-11 (gap 532). D-51 approved at ef37ba77. The owner accepted the cross-body design in b0f22d57. P18-04 stays parked. No training or release approved.

## [2026-12-17] query | Save retries, GRU restarts and guard registration (R-105)

- Work on this batch began around 18:45 PST. The earlier P2 task starts remain on record. All three items remain open. No new decisions or approvals.
- P2-24. 939c03f9 and 5f10be51 cover 17 benchmark and guard runners and 10 historical runners. Independent review passed 51 and 77 generated cases respectively. After the first review failed, the historical writers now omit paths and error details from retry messages. Broken logging no longer blocks retries or reports failure after publication. Remaining coverage includes the frozen M4-13 periodic evaluation cache and unconfirmed legacy writers. [17 runners](../tests/test_late_runner_saves.py) and [10 historical runners](../tests/test_early_runner_saves.py).
- P2-27. 5f10be51 adds four generated fresh-process checks for clean stops in T12, T12 v2 and M4-01 lookahead, including a separate mid-epoch lookahead restart. Review found that equal draws hid a skipped random draw. Seed 5 gives [0, 5] and the revised test rejects the mutated [0, 0] restart. Re-review passed. Simulated updates check scheduling and restoration only. Toronto EMG, full CG2 replay, E1 adaptation and frozen M4-13 stochastic recovery remain open. [GRU restart checks](../tests/test_gru_trainer_restart.py).
- M2-12. cd75f961 registers the simulator comparison only. Review found that missing frame evidence became valid zeros. The adapter now validates acoustic evidence before conversion, preserves genuine zeros and withholds on invalid winning evidence. Re-review passed 26 generated tests and 11 additional adapter and cache cases. Conditions share some seeds. Report them separately. Calibration and held-out measurements await coordinated CPU release. No result or policy change. [Registered plan](../experiments/2026-12-17-guard-retune/plan.md).
- The preprint audit freeze and P13-24 recovery hold remain in effect. Tracker 736/845 done, 109 remaining.

## [2026-12-17] query | Fresh-process recovery and portable replay paths (R-106)

- P2-27, gap 284. All four independent reviews passed for 92fac6b9. Generated CPU checks passed for [Toronto](../tests/test_toronto_trainer_restart.py) (7 including the review's real CPU PyTorch dropout check), [CG2 frozen replay](../tests/test_cg2_process_restart.py) (1), [E1 adaptation](../tests/test_e1_adaptation_restart.py) (5) and [augmentation](../tests/test_augmentation_process_restart.py) (3).
- Toronto restores dropout RNG state and honors early stopping on resume. Legacy checkpoints warn because exact dropout replay is unavailable. CG2 restored its working ledger and matched the uninterrupted control.
- Four strict expected failures reproduce a skipped-loss count reset in pinned E1 and P15-35/35b/36. Updates matched. Frozen M4-13 stochastic recovery and remaining runner coverage stay open. Both holds remain. Count unchanged at 736/845.
- P8-12, gap 457. 9c2e74de covers 23 replay scripts (two docstring-only changes) and the shared trust loader. All 100 generated path checks ([51 early](../tests/test_portable_early_replay_roots.py), [45 late](../tests/test_portable_late_replay_roots.py), [4 shared](../tests/test_shared_trust_roots.py)) and three independent reviews passed. Repository-wide cleanup and end-to-end checks of inherited paths remain open. No evaluation ran.

## [2026-12-17] query | Prospective controls and offline checks (R-107)

- 9a51c632 passed independent review. Generated checks covered P15-67 session controls and P15-69 bias pairs (5), P4-46 clean-channel scoring (19), P3-11 saved-prefix recovery (24) and P13-32 calibration replay (31). Training, independent labels, an uninterrupted soak and licensed score publication remain open.
- 25e293b6 adds P15-42 per-library fallback and P15-46 paired sentence intervals. Both need registered use. P15-48 skips excluded strings in memory. D-27 and isolated preparation remain pending.
- 25e293b6 fixes two failed reviews. P15-76 allowed total wall time to omit validation. Both curves now include every evaluation in the minimum duration (24 budget tests, re-review passed). The budget decision awaits a registered comparison. P11-24 claimed excess risk disappeared without a baseline. It now reports neutral exceedance counts and models both historical margin sessions in fixtures (36 tests, focused re-review passed). Independent holdout evidence remains pending.
- 25e293b6 passed 20 generated P8-12 pilot path checks. Wider portability and CI enforcement remain open. All 11 items stay open at 736/845 done. Preprint and P13-24 holds continue.

## [2026-12-17] query | KT decoder, scorer and oracle labels (R-108)

- 3c3d1238. P14-13 (gap 27) started around 20:41 PST. All three independent reviews passed after fixes to sample-tick rounding, split order and preset validation. Generated CPU tests passed for decoding (17) and scoring (16).
- Eleven board checks passed. Four v0.2 labels changed. All 57 rows retained scores, order, IDs and evidence links. The refresh included two earlier KT note revisions. Post-commit leaderboard `--check` confirmed fresh outputs.
- Still open pending real asset provenance, alignment policy review, KT evaluation and a scored entry. No new result. Count unchanged at 736/845. Preprint and P13-24 holds continue.

## [2026-12-17] query | One closure and eleven open items advanced (R-109)

- P19-14, gap 535, closed at 49d3c013 after four generated checks and review. A second failure across restarts fails the unit and leaves dependents N. Legacy unfinished units lack retry history and fail closed. 737/845 done, 108 remaining.
- 8698eed2. P8-12 and P2-24 covered six CPU writers (32 checks). P18-10 separated live decisions from NTS after run 50177965132. Review failed twice on output aliases and Windows trailing dots or spaces. Both fixes passed re-review (18 checks). Wider coverage, Chromium startup and hosted verification remain open.
- 77daffb2. P2-27 matched one five-step CPU Torch MPD cell after process restart. P13-35 passed nine offline rehearsal checks without credentials or hosted approval. Other runners and hosted scoring remain open.
- 77daffb2. P6-17, P8-01 and P8-05 passed eight replay and five SDK link checks locally. No deployment. P5-34 passed seven generated calibration-selection checks. Registration and real controls remain pending. No new study. Both holds continue.
- c3077f72. P15-63 initially failed review because coordinated draw swaps escaped detection. Independent roster and draw pins fixed this. All 18 generated checks and independent probes passed. P15-69 validates 60 paired-schedule records and summarizes trained rates and validation CER. Both remain open. No evaluation.

## [2026-12-17] query | Restart coverage and seven unresolved recovery failures (R-110)

- P2-27 (gap 284) closed. 5a210094. Independent review passed fresh-process CPU test coverage for all 34 inventory rows. New probes yielded 7 passes and 2 strict expected failures. Seven recovery defects remain open under P2-84 (gap 547). See the [inventory](../experiments/runner-recovery.md). M4-13 diverges under stochastic continuation. E1 and P15-35/35b/36 lose skipped-loss counts. Both SDK decoder trainers reset cumulative epoch loss. 738/846 done, 108 remaining.
- P2-24. 22be0b11 adds atomic publication to 81 scripts. 386 checks passed and independent review passed 23 focused tests. Frozen and pinned writers remain open.
- P8-12. bcdb510c covered 34 paths after excluding two source-pin failures (140 checks). 8a8bb5fc removed 179 personal prefixes from 103 reports. Pinned sources remain.
- P18-10. bcdb510c reuses the blank Chromium startup tab. One generated check and two probes passed. Hosted verification remains pending. Run 50194672542 also exposed parity vector e07-motion-after-stop-m3, deferred to P1.
- P5-34. 87aad081 registered the prospective KT order gate after review. Unexpected selection commits now trigger refusal before a no-choice result. All 18 generated tests and seven probes passed. No data access or study run. Recheck and manifest work remain open.
- P13-35. a1610be8 added the PR #3 fixture checker. All 86 generated tests passed after fixes for branch and report matching, contradictory controls, timestamp order and the count of 172 units plus a header. No live success established.
- P13-22 and P13-35. Owner authorized the live test. PR #3 is open with one fixture. Validation 50237077793 queued. Gate, fetch-truth, score, report and leak checks remain unverified.
- P8-01 and P8-05. Owner authorized combined SDK docs delivery under D-44. Preview 50234753385 queued. Require hosted success and review of five references, existing routes, search and redirects before activation, then verify hosted routes. Both holds continue.

## [2026-12-17] query | Independent breadth and hosted checks (R-111)

- 6c7fbbbf covers the 11 requested items. Two moved from todo to in progress. No full closure. 738/846 done.
- [Installer PR](https://github.com/zhangzibo/fidetype/pull/4) and [coverage proposal](https://github.com/zhangzibo/fidetype/issues/5) opened. Check the exact run and consensus period before adoption. No signing, release or data collection.
- Keep the audit freeze, R-100 and R-102 instructions and P13-24 hold below. No new local study or GPU work. The approved Pages dispatch 50243461368 was cancelled. Verify the replacement main deployment separately.
- P17-03. Independent review of the four local drafts failed. Device and visit limits, participant information, and site privacy arrangements remain open. No submission. See wiki/progress/study-readiness.md.
- P12-09. Generated checks and independent review passed for the offline cue producer. Only one local unilateral imagery recording was found. A registered multi-person inventory and EEGMMI measurements remain outstanding.
- P14-89. Opened draft PR #4 for the installer workflow. Run 50248526759 needs successful build and test steps with skipped upload and digest.
- P14-37. Generated installer checks passed 20 cases and skipped the disposable guest compiler case. Prerequisite logic passed. Clean VM installation with the private model and missing-runtime refusal remain unverified. No signing.
- P13-03. PR #3 passed both validations. The leaderboard check was fresh and 39 local checks passed. Live scoring, leak review and public delivery still need evidence.
- P6-07. Opened proposal #5 at 2026-12-18 07:31:47 UTC. Check for objections after 2026-12-25 07:31:47 UTC before any adoption. No ranking change.
- P1-01. Added an informative RC4 sparse frame example to spec/README.md. No normative or implementation changes. Stable adoption remains open.
- P4-47. Verified acquisition gain and scale against full methods and the hardware report. Neither establishes the CSV export unit. No rescaling.
- P4-46. Added a blinded quality assessment protocol. All 19 generated scoring checks passed. No independent labels or false-flag estimate yet.
- P15-57. Reviewed four candidate preprints in wiki/progress/literature-2026-12-17.md. Discuss before ingest. Repeating item stays open.
- P9-01. Added the PR DCO workflow, adapter CODEOWNERS and maintainer guide. GitHub recognizes the workflow and reports zero ownership syntax errors. First hosted sign-off check pending. No licence or patent decision.
- The first DCO review found mutable workflow and commit list issues. The revised read-only base workflow and immutable comparison passed independent recheck. 45 generated cases passed.

## [2026-12-17] query | Separate outside waits from local acceptance (R-112)

- At 8ca5fb09, registered gaps 548 to 559 in order. Parent to outside task mappings are P17-03 to P17-12, P12-09 to P12-10, P14-89 to P14-140, P14-37 to P14-141, P13-03 to P13-36, P6-07 to P6-19, P1-01 to P1-28, P4-47 to P4-56, P4-46 to P4-57, P15-57 to P15-104, P9-01 to P9-05 and P9-06.
- Only P9-01 local delivery closed (6c7fbbbf, 45 generated cases, independent recheck and GitHub registration checks). P9-05 awaits the owner licence and patent decision. P9-06 independently awaits hosted DCO verification. 739/846 countable tasks done, 71 externally blocked and 28 parked.
- The other ten parents retain their acceptance checks. P17-04 owns ethics approval. P15-57 recurs. No installer or scoring verification, policy adoption or study. Holds unchanged.

## [2026-12-19] query | Publishing venues

- Filed [publishing venues](questions/publishing-venues.md): preprint servers, journals and conferences for preprint 1, Paper 1 and the toolkit, with cost, timing and affiliation rules. Official-page facts carry URLs; the rest is marked unverified.
- bioRxiv: no endorsement; an affiliation is asked at registration (an independent-researcher rule is not stated); reanalysis of public data is in scope; licence CC BY 4.0 recommended; no posting of a paper already on another preprint server. The bioRxiv site rate-limited our fetches, so some rules come from its search-index text.
- Plan: preprint 1 on bioRxiv now, then NeurIPS 2027 E&D (backup J Neural Eng, subscription route free); Paper 1 to TMLR (no arXiv needed); toolkit to JOSS after six months of public history.
- Added a bioRxiv package for preprint 1: `papers/preprint1/biorxiv/` (PDF build script, 9-page PDF, owner submission sheet with seven items to fix before posting).

## [2026-12-19] query | Records R-113: P19-19 results, preprint 1 audit closed, CI green

- P19-19 done (3dca8a82): H1 passes (H PER 0.3648 against 0.3861, upper bound -0.0165). Control C1 fails for 3 of 6 runs (shuffled PER 0.89, 0.84, 0.85; rule > 0.9). 3.332 GPU h of 4.5. Next step parked.
- P19-21 and P19-07 done: frozen audit results f616a8f7 on six data sets, including the measured T15 audit. Manuscript 8686dc9f; fixes becfffbe.
- P2-24 done (1ea1b254). P18-10 done (525f3e18, 32eda75a; tests run 50513910653 passed). P8-12 partial (038f0873), open.
- Gaps 281, 518, 525, 540 and 542 closed. Publishing prepared (adcd8cea, 0f1d29e6, 39d2dca3); owner publishes 2026-12-19, then a planned pause.

## [2026-12-19] query | North star becomes the ghost layer (D-61)

- Rewrote [north star](questions/north-star.md) around the ghost layer: one-line idea, layer diagram, six components, the ladder (rungs 1 to 5), what carries over, honest signal status, closest work, the deciding experiment (incremental AUC of EEG over AI + webcam, with nulls), compute and data, privacy defaults, wording rules.
- The 2026-11-15 north star moved under "History" unchanged; its section anchors still resolve.
- Added D-61 to the [decision queue](questions/decision-queue.md); preprint 1 on hold. Updated the [overview](overview.md) opening, the [index](index.md) entry and HANDOFF.
- Inputs: local briefings `references/briefings/2026-12-19-ghost-layer-components.md` and `2026-12-19-brain-to-agent-safety.md`.

## [2026-12-19] ingest | Ghost-layer competitors: NeuroSkill, Memento, Gaze Archive, NeuroChat

- Read the four full texts (local copies, git-ignored). New source pages: [NeuroSkill](sources/kosmyna-2026-neuroskill.md), [Memento](sources/ghosh-2025-memento.md), [Gaze Archive](sources/ren-2025-gaze-archive.md), [NeuroChat](sources/baradari-2025-neurochat.md).
- New question page: [ghost-layer competitors](questions/ghost-layer-competitors.md) (comparison table, where they stop, how the ghost layer differs, what to reuse or cite).
- Findings: NeuroSkill has no evaluation at all but already ships the open brain-to-agent plumbing (GPLv3). None of the four gives calibrated per-signal confidence, null controls or a gaze-only comparison. Gaze Archive's 0.85 vs 0.63 is system QA accuracy from 3 people; Memento's EEG-only cues ≈ CV baseline; NeuroChat's control prompt differs.
- Contradictions noted: NeuroChat licence (paper CC BY-NC-SA vs README CC BY-NC-ND); Memento text vs Table 3 (Campus vs Downtown Baltimore).
- Linked the four names in the north-star "Closest work" table; added index rows.

## [2026-12-19] query | Ghost-layer protocols: next-day recall test and owner self-recording (C8)

- New [ghost recall test protocol](questions/ghost-recall-test-protocol.md) (P21-14): 60-min desktop session with 12 planted targets; next-day free recall, cued recall and search; five arms (record-everything, gaze-only, ghost webcam-only, ghost + EEG, random null) at a matched budget; primary outcome is human cued-recall accuracy, not system QA accuracy; owner pilot then the externally blocked study.
- New [ghost self-recording protocol](questions/ghost-self-recording-protocol.md) (P21-17): owner-only kit C sessions (ErrP, P300, n-back, optional EMG), photodiode timing gate, artefact blocks for the artefact-only nulls, session log fields, local-only data, safety and ethics notes. Running it waits for the kit purchase (P21-15).
- Both are drafts; each is frozen as an experiment pre-registration before its first session. Index rows added.

## [2026-12-19] ingest | Ghost layer Phase 0 datasets

- Card C1 (P21-04). Licence and size checked on each official page before any download.
- Downloaded (new folders under `<bci-data>/raw/`, about 5.4 GB over the network): [PhysioNet EEGMMI](entities/eegmmidb-dataset.md) (ODC-By 1.0, 3,058 files pass the PhysioNet SHA-256 list) and [BNCI 013-2015 ErrP](entities/bnci-013-2015-errp-dataset.md) (CC BY-NC-ND 4.0, 12 .mat, SHA-256 recorded; internal benchmark only).
- Reused, not downloaded again: [bigP3BCI](entities/bigp3bci-dataset.md) Study A RC subset (130 EDF, SHA-256 match PhysioNet) and [KT-sEMG](entities/kt-semg-dataset.md) (88 files, MD5 verified in P4-01).
- Not downloaded, owner action: [EEGEyeNet](entities/eegeyenet-dataset.md) (OSF data folders list 0 files; download link reported dead) and [STEW](entities/stew-dataset.md) (IEEE DataPort login).
- New `experiments/2026-12-19-ghost-datasets/`: `provenance.json` (licence, commercial flag, NC set marked "internal benchmark only, never in shipped weights", files, checksums), `smoke_load.py` and `smoke_output.txt` (4 of 4 local sets load).
- New entity pages: EEGMMI, BNCI 013-2015, EEGEyeNet, STEW. Updated: bigP3BCI (local subset), KT-sEMG (ghost card C4). Index rows added.

## [2026-12-19] query | Ghost P300 "surprise" detector (C3)

- Card C3 (P21-08). Pre-registered in `experiments/2026-12-19-ghost-p300/prereg.md`, SHA-256 frozen in `freeze.json` before the run; no amendments.
- New detector `src/fidetype/ghost/detectors/p300.py` (`P300Detector`, state `"surprise"`): bin-mean features, shrinkage LDA, Platt scaling and abstain threshold on a separate calibration split. Synthetic tests in `tests/test_ghost_detectors_p300.py`.
- Result PASS 5/5 on bigP3BCI Study A (13 people): within-subject single-trial AUC 0.843 [0.806, 0.880], ECE 0.022; midline 4 ch 0.737; Muse-proxy 4 ch 0.671, only 0.053 above the FP1/FP2 artefact-only null (0.617); shuffled and pre-stimulus nulls 0.501; k = 7 averaged AUC 0.981; LOSO 0.747.
- New [results page](questions/ghost-p300-results.md); index row added.

## [2026-12-19] query | Ghost ErrP "error" detector (C2)

- Card C2 (P21-07). Pre-registered in `experiments/2026-12-19-ghost-errp/prereg.md`, SHA-256 frozen in `freeze.json` before the run; no amendments.
- New detector `src/fidetype/ghost/detectors/errp.py` (`ErrPDetector`, state `"error"`, window 0-0.8 s, FCz/Cz cluster referenced to P9/P10): xDAWN + Riemannian tangent space + logistic regression (numpy/scipy only), Platt scaling and abstain band on a separate calibration split. New `detectors/__init__.py`. Synthetic tests in `tests/test_ghost_detectors_errp.py` (9).
- Result PASS (internal benchmark, BNCI 013-2015 CC BY-NC-ND): AUC 0.8146 [0.7965, 0.8331] subject-specific (session 1 -> session 2), 0.7607 LOSO, 0.7958 generic; all three beat shuffled-label, eye-proxy and pre-marker nulls with non-overlapping CIs. No weights saved.
- New [results page](questions/ghost-errp-results.md); index row added.

## [2026-12-19] query | Ghost EMG "confirm" detector (C4)

- Card C4 (P21-09). Pre-registered in `experiments/2026-12-19-ghost-emg-confirm/prereg.md`, SHA-256 frozen in `freeze.json` before any window was cut; no amendments.
- Data: Toronto sEMG typing (CC BY 4.0, 19 people), chosen over KT-sEMG (one typist) so held-out people are possible. Confirm = space-bar press; negatives = letter presses and rest.
- New detector `src/fidetype/ghost/detectors/emg_confirm.py` (`EmgConfirmDetector`, state `"confirm"`, sources `("emg",)`): band-pass + notch per window, label-free session baseline, log RMS/MAV/WL features, shrinkage LDA, Platt scaling, abstain band and 80 %/90 % detection thresholds on a separate calibration split. Synthetic tests in `tests/test_ghost_detectors_emg_confirm.py` (11).
- Result FAIL (6/10 checks): held-out people, detection 0.793, false-confirm rate 0.593 on letter presses and 0.527 on rest, AUC 0.692 [0.659, 0.726], ECE 0.057, abstain rate 0.974; synthetic noise false-confirm 0.684. Nulls pass: shuffled 0.500, timing-shifted 0.525, real minus shifted +0.152 [+0.120, +0.184].
- Post-hoc (not pre-registered): rest windows have nearly the same EMG energy as presses; person-specific fitting still gives a false-confirm rate of about 0.4. A designed confirm gesture and own recordings are needed.
- New [results page](questions/ghost-emg-confirm-results.md); index row added.

## [2026-12-19] query | Ghost C6 dataset options (deciding experiment)

- Card C6 (P21-11) needs EEG + eye data on one clock with error or surprise labels; EEGEyeNet failed. Checked 12 candidates on their primary pages and APIs (OSF, OpenNeuro, PhysioNet S3, Zenodo, figshare, Hugging Face). Nothing downloaded.
- bigP3BCI: EDF headers of all studies read by range request. Only Study H has Tobii channels (14 `ET*` channels, 256 Hz, same EDF record; 16 people, 1 session, 1.54 GB). Its Test phase has online speller errors (`SelectedTarget` vs `CurrentTarget`).
- EEGEyeNet: no full mirror. OpenNeuro ds005872 / ds007338 hold one subject (42 MB, CC0); eegeye.net timed out.
- Recommendation: ds006593 (0.46 GB, CC0) + bigP3BCI Study H (1.54 GB) + Study C (3.10 GB) + Eye-BCI P300 4-letter on Zenodo (35.16 GB, CC0, 1–3 sessions); total 40.26 GB. Owner decisions: ZuCo 1/2 in full (over 50 GB), Synapse originals (login), contacting the EEGEyeNet authors.
- New [question page](questions/ghost-c6-dataset-options.md); index row added.

## [2026-12-20] ingest | Ghost C6 datasets downloaded

- Card C6 (P21-11). Downloaded the plan of [C6 dataset options](questions/ghost-c6-dataset-options.md) with a resumable detached script `<bci-data>/scripts/ghost-c6-download.sh` (log `<bci-data>/raw/ghost-c6.download.log`). Nothing from the downloads is run.
- [ds006593](entities/ds006593-cbci-matrix-multimodal-dataset.md): CC0, 243 files, 0.65 GB (S3; GraphQL had said 0.46 GB), all MD5 = S3 ETag. [bigP3BCI Study H](entities/bigp3bci-study-h-dataset.md): 372 EDF, 1.54 GB, and [Study C](entities/bigp3bci-study-c-dataset.md): 341 EDF, 3.10 GB, CC BY 4.0; `sha256sum -c` against PhysioNet SHA256SUMS passes.
- [Eye-BCI P300 4-letter](entities/eye-bci-p300-speller-dataset.md) (Zenodo 18980192, CC0, no login, 35.16 GB): licence and size confirmed on the record; download running, Zenodo MD5 checked at the end. New total 40.45 GB (limit 50 GB).
- Findings: Study H machine errors = `SelectedTarget` (set 0.69 s after `DisplayResults` onset) ≠ prior `CurrentTarget`. Study C: `FakeFeedback` equals the target, while `SelectedTarget` differs; read the study paper before labelling errors. ds006593 EEG BIDS files have no LSL time stamps (eye file has); align by recording start.
- [Provenance file](../experiments/2026-12-19-ghost-datasets/provenance.json) extended (4 entries + `c6_download`); smoke loaders added; 4 entity pages and index rows added.

## [2026-12-20] query | Ghost deciding experiment (C6)

- Card C6 (P21-11). Pre-registered and frozen first ([prereg](../experiments/2026-12-20-ghost-deciding/prereg.md), SHA-256 `5b58a4e8…`); `run.py` refuses to run if the prereg changes. Models A (machine / stimulus), B (+ eyes), C (+ EEG); nulls artefact-only, shuffled, pre-event. Results: [ghost deciding results](questions/ghost-deciding-results.md).
- Stage 1, bigP3BCI Study H (16 people, 1,926 online selections, 232 errors, LOPO): AUC A 0.665, B 0.896, C 0.895; C − B −0.0011 (CI −0.0020 to −0.0001): **FAIL**. Post-hoc: no detectable ErrP at any anchor (EEG-only AUC 0.48–0.58).
- Stage 2, ds006593 (6 of 21 people pass the pre-specified sync check; eye stream lags EEG by about 0.58 s): AUC A 0.583, B 0.994, C 0.994; C − B −0.0002 (CI −0.0008 to +0.0004): **FAIL**. Dry EEG alone adds +0.172 over stimulus features. Post-hoc all 21 people at a fixed lag: same verdict.
- Stage 3 (Eye-BCI, ≥ 2 sessions): pending download and a parse-only amendment. Study C not used (feedback rule unconfirmed).
- Meaning: on overt-attention screen tasks, eyes + machine are enough; the layer ships eye-first with EEG optional. ErrP-beyond-eyes stays untested (no ErrP in Study H); own data (P21-18) is the real test.

## [2026-12-20] query | Ghost calibration report (C7)

- Card C7 (P21-12). New [build.py](../experiments/2026-12-20-ghost-calibration-report/build.py) reads only the committed aggregate results of C2, C3, C4 and C6 and generates [ghost calibration report](questions/ghost-calibration-report.md) (do not edit by hand; `--check` tests that the page is current).
- error (ErrP, BNCI, internal benchmark): AUC 0.815 [0.796, 0.833], ECE 0.062, abstain 26.5 %, PASS. surprise (P300, bigP3BCI A): AUC 0.843 [0.806, 0.880], ECE 0.022, abstain 36.1 %, PASS. confirm (EMG, Toronto sEMG): AUC 0.692 [0.659, 0.726], ECE 0.057, abstain 97.4 %, FAIL. workload: pending, STEW not available.
- Deciding line: C − B −0.0011 (stage 1) and −0.0002 (stage 2), both FAIL; stage 3 pending.
- Gap: no result file holds per-bin reliability data, so no reliability curves; only ECE.

## [2026-12-20] query | Ghost kit C buying guide

- New [ghost kit buying guide](questions/ghost-kit-buying-guide.md) for [P21-15](questions/roadmap-standard.md#p21-15-kit-c-purchase-and-setup) and [P21-16](questions/roadmap-standard.md#p21-16-timing-validation-with-a-photodiode). Prices read on 2026-12-20 from vendor pages (OpenBCI shop feed, Adafruit, SparkFun, EEG Info, Logitech, MindRove). Nothing bought.
- Minimum (Ganglion): EXG Experiment Bundle 499.00, Gold Cup Electrodes 1 m 44.99, Ten20 8 oz 24.99, 2 × ALS-PT19 5.00, Arduino UNO R4 Minima 20.00, NuPrep 3-pack 35.95 = USD 629.93 verified; about 646 with pads, tape and small parts (not verified). Webcam +54.99 if needed.
- Upgrade (Cyton 1,249.00): about USD 1,436; optional trigger kit +199. Kit D MindRove armband +679 (sale), only for designed gestures.
- The Ganglion price conflict (499 vs 624.99) is resolved: 624.99 is the board alone, 499.00 is the bundle that includes it.

## [2026-12-20] query | Ghost workload detector (C5)

- Card C5 (P21-10). [Pre-registration](../experiments/2026-12-20-ghost-workload/prereg.md) frozen before any analysis (SHA-256 `954fefdf...0e4e`). New detector `src/fidetype/ghost/detectors/workload.py` (`WorkloadDetector`, state "workload"), 16 synthetic tests, [run.py](../experiments/2026-12-20-ghost-workload/run.py).
- STEW, 48 held-out people, task (SIMKAP) vs rest: artefact-only model A AUC 0.842 [0.798, 0.883]; A + EEG band power 0.888 [0.851, 0.920], ECE 0.041. EEG gain +0.046 [+0.017, +0.078], permutation p 0.20. Verdict **FAIL** by the pre-registered rule; detector usable flag true. Internal benchmark.
- New [ghost workload results](questions/ghost-workload-results.md). Updated [STEW](entities/stew-dataset.md) (downloaded, SHA-256), the [work split](questions/ghost-layer-work-split.md) status, and the [calibration report](questions/ghost-calibration-report.md) (build.py now reads the C5 aggregate; page generated with the committed C6 aggregate).
- Confounds: label is task vs rest, not a graded workload level; forehead / temple channels carry eye and muscle activity; one recording per class per person. The pre-registered null is weak for a gain question (null Δ spread about ±0.18).

## [2026-12-20] query | Ghost deciding experiment Stage 3 (C6): not a valid test

- Eye-BCI P300 4-letter (Zenodo, CC0): all 31 zips verified (MD5); SHA-256 per zip added to the [provenance file](../experiments/2026-12-19-ghost-datasets/provenance.json). [Entity page](entities/eye-bci-p300-speller-dataset.md) status set to verified, with the real paradigm (6-symbol group flashes, not row / column) and the timing issue.
- Run 1 ([parse-only amendment](../experiments/2026-12-20-ghost-deciding/amendment-2026-12-20-stage3-parser.md)): FAIL by the rules (C − B −0.0028, CI −0.0061 to +0.0006), but not a valid test. A post-hoc, label-using check puts the P300 about 3.9 s before the `_sync.csv` cue times (pooled t 31.4 at −3.925 s, 1.15 at 0 s).
- Run 2 ([time-base amendment](../experiments/2026-12-20-ghost-deciding/amendment-2026-12-20-stage3-timebase.md), label-free blink-marker lag + HEO–gaze check): the group guard tripped (median lag 0.00 s; 1 person with ≥ 2 included sessions). No model was fitted. Stage 3 is **not a valid test**; the "≥ 2 sessions" question stays open.
- Updated [ghost deciding results](questions/ghost-deciding-results.md) (Stage 3: run 2, run 1 as history). `tools/progress/experiments_index.js` now prefers `prereg.md` as a folder's index page.

## [2026-12-20] query | Ghost workload EEG-gain test (C5b)

- Card C5b (P21-10b), written after the C5 result. [Pre-registration](../experiments/2026-12-20-ghost-workload-gain/prereg.md) frozen before any null (SHA-256 `c53aa535...daa2`). [run.py](../experiments/2026-12-20-ghost-workload-gain/run.py) reuses the C5 feature cache and functions (84 s).
- Primary null: the EEG block is permuted between the 96 recordings, ignoring the class, and the artefact features stay fixed (999 permutations). Gates hold: C5 Δ reproduced exactly; null mean −0.064 ≤ +0.01.
- Δ +0.046, p 0.001; strict Δ +0.038, p 0.001. Verdict **PASS**, strict label true ("the C5 EEG gain is larger than the gain a no-information EEG block gives"). Post-hoc: with the null shifted to mean 0, p would be 0.049 (strict 0.024). Under S1 (same-class swap between people) Δ is +0.058 (p 0.81); under S2 (shuffle inside each recording) +0.067 (p 1.00), so the gain is a class-level EEG difference.
- New [ghost workload EEG-gain test](questions/ghost-workload-gain-results.md); linked from [C5 results](questions/ghost-workload-results.md). The C5 verdict stands. No brain-source claim (task vs rest; P is not a conditional test).

## [2026-12-20] setup | Ghost cards and the ordered engineering pass

- X15 updated the API inventory and change notes (2313939f, a942918c). Rust parity passed. X16 to X19 verified the MCP proxy (0b773676), synthetic kit (38016197), Windows launch (28d01147) and shared event vectors (20178354). X20 added the privacy suite (8ad24ada) and release gates (ee30b298). No release ran.
- P8-12 still needs the experiment and queue paths. P1-05 gained transport conformance tests (1b4e2ee7). Review corrected the WebSocket sender description. Stable adoption needs maintainer approval. P3-11 launched a fresh registered 24-hour epoch at 6a4863bb. Check and recovery commands in HANDOFF (54eb3cf0).
- P6-17 and P19-04 share a paired recording replay (1c228596). The guard delivered 25 of 400, including 15 errors. P20-03 showed a label on every word (c941860c). P3-03 added a Windows editor (3a223c28), native CI (4d640277, fb343850, ab4a231d) and an IBus focus fix (ab3ac114).
- P14-37 still requires a clean VM with the private component. PR 4 passed P14-89 and P14-140 on 7fa9945b with upload and digest skipped. P8-01 and P8-05 passed hosted review. 2877d5b6 fixed search results after an independent table number recheck. See the [roadmap](questions/roadmap-standard.md) and [card checks](questions/ghost-layer-work-split.md#status).

## [2026-12-20] query | Ghost ErrP recalibration for high p (C2b)

- Card C2b, written after the C2 reliability bins showed overconfidence above p ≈ 0.3. [Pre-registration](../experiments/2026-12-20-ghost-errp-recal/prereg.md) frozen and committed before run.py (SHA-256 `ef82f10b...c037`). The C2 verdict stands.
- Same classifier, splits and τ as C2; only the score-to-p map changes. R0: Platt reproduces C2 exactly. Primary beta calibration: high-range error 0.271 → 0.257 (Δ −0.015, CI [−0.021, −0.008]), ECE 0.062 → 0.059, Brier −0.002, AUC unchanged. Verdict **PASS**, small effect. Secondary: smoothed Platt and isotonic pass on this split; beta is the only map that also passes LOSO.
- M4 (Platt refit on the first 20 % of session 2, scored on the rest): 0.256 → 0.073, PASS (reported only); it overshoots into underconfidence. Session shift is the main cause.
- `ErrPDetector` gains `calibration="beta"|"platt"`; default `"beta"` per the prereg. Synthetic tests, API snapshot and CHANGELOG updated. New [results page](questions/ghost-errp-recal-results.md), linked from [C2 results](questions/ghost-errp-results.md).

## [2026-12-20] query | Ghost workload conditional EEG-gain test (C5c)

- Card C5c (P21-10c), written after the C5 and C5b results. [Pre-registration](../experiments/2026-12-21-ghost-workload-conditional/prereg.md) frozen before any null (SHA-256 `b488c6cc...cea9`); only C5 A-only out-of-fold test scores were inspected to choose 10 bins. [run.py](../experiments/2026-12-21-ghost-workload-conditional/run.py) reuses the C5 cache and functions (96 s).
- Primary null CP: per fold and role, EEG features regressed on the artefact features A (fit rows); residuals swapped inside 10 bins of the A-only score; A and labels fixed (999 permutations). Gates G0–G3 hold (A scores and Δ reproduced exactly; null mean −0.004 in [−0.064, +0.020]; mixed-bin share fit 0.48, cal 0.64, test 0.56).
- Δ +0.046, margin over the null mean +0.051, p 0.001; strict Δ +0.038, margin +0.043, p 0.001. Verdict **PASS**, strict label true. S1 (raw-EEG swap) null mean −0.012, p 0.005. S2: A+R AUC 0.872, Δ_R +0.030 [−0.004, +0.066]; R-only AUC 0.666 [0.611, 0.719].
- New [conditional EEG-gain test](questions/ghost-workload-conditional-results.md); linked from [C5](questions/ghost-workload-results.md) and [C5b](questions/ghost-workload-gain-results.md) results. Limits: conditional on the 14 measured A features only; window-level swap gives a narrow null, so p can overstate the evidence. No brain-source claim; C5 and C5b verdicts stand.

## [2026-12-20] setup | Close the main CI and release privacy cards

- X15 passed all 39 jobs in run 50694616933 at 2313939f. X20 passed the dedicated 13-case suite in run 50698397881 at ee30b298. No releases or changes to publishing accounts.
- Android installed both APKs but the instrumentation check failed. 57434a63 adds failure categories without logging editor text. All 37 offline checks passed. The original criteria still apply.

## [2026-12-20] query | Ghost science roadmap (Claude lane)

- New [ghost science roadmap](questions/ghost-science-roadmap.md): three levels (big items G1-G7, sub-items, small tasks with done checks). Big items stay open and grow as tasks find new questions.
- Owner request: a loosely defined top level with many small tasks under it.

## [2026-12-20] setup | Native editor output decisions and consent

- P3-03 closed at `ab9f75ba`. The Windows TSF suite passed 93 tests. The optional C# assembly was unavailable. AppKit and IBus passed 105 generated checks. Review caught mutation of a committed prefix, missed consent loss during iteration and stale audit records after lookup failure. Independent retests passed after the fixes.
- Android instrumentation rejected malformed word counts that the old fixture expected to insert. `52f7c1ae` checks rejection separately and retains the valid insertion assertions. [Android and macOS](https://github.com/zhangzibo/fidetype/actions/runs/50743588805) and [IBus](https://github.com/zhangzibo/fidetype/actions/runs/50743592229) passed on the final code. This verifies isolated editor paths. Physical Apple Switch Control and system-wide input service setup remain separate.
- [Pages deployment](https://github.com/zhangzibo/fidetype/actions/runs/50727556366) passed. Live checks covered 1,533 search entries, both signed infinities and the paired benchmark table. The dashboard shows 789/875. The registered CPU soak continues.

## [2026-12-20] query | Ghost ErrP top-up size curve (G1.1.3)

- New [top-up curve results](questions/ghost-topup-curve-results.md). The prereg (`cef770fd`) was committed before run.py. Integrity checks I0–I4 pass (M0, C2b beta and the 20 % map reproduce C2 / C2b exactly).
- Verdict PASS: S_min 10 %, S_target 40 %, S_clean none. From 20 % up the Platt top-up is underconfident above p ≈ 0.3. The recency arm (trials just before the scoring set) helps a little at 20 %. Internal benchmark (NC-ND, 6 people).
- Linked from the [C2b results](questions/ghost-errp-recal-results.md); index row added.

## [2026-12-20] query | Ghost ErrP top-up shrinkage (G1.1.4)

- New [shrinkage results](questions/ghost-topup-shrink-results.md). Prereg `ac9b0427…` committed before run.py. Integrity checks I0–I3 pass (w = 1 reproduces the G1.1.3 top-up maps, w = 0 equals M0).
- Verdict FAIL: the primary blend (w = 0.50, 20 %) stays slightly overconfident and narrowly misses the HCE target. Clean secondary maps: w = 0.75 (20, 40 %), pooling prior n0 = 100 (10, 20, 40 %), n0 = 50 (10 %), n0 = 200 (20, 40 %). The CV arm (weight from the top-up alone) is never clean. Not a fresh test: R was seen in G1.1.3. Internal benchmark (NC-ND, 6 people).
- Linked from the [top-up curve results](questions/ghost-topup-curve-results.md); index row added; roadmap G1.1.4 marked done.

## [2026-12-21] ingest | Ghost G2 / G3 datasets: ds009147 and ATTLAPSE (G2.1.3, G2.1.4, G3.1.3)

- New entity pages [ds009147](entities/ds009147-production-effect-memory.md) (CC0, 38 people, 31 ch at 500 Hz, 240 study words each with a later remember / know / forgotten label, no EOG) and [ATTLAPSE](entities/attlapse-sart-dataset.md) (CC BY 4.0, 56 people, 64 EEG + 4 EOG at 2048 Hz, 810 SART trials + 15 thought probes each). Licences re-checked on the primary records.
- ds009147: 6.15 GB, all 361 files MD5-verified against the S3 ETags; SHA-256 list in `<bci-data>/derived/ghost-datasets/`. ATTLAPSE: 41.4 GB zip still downloading (resumable script `ghost-g2g3-download.sh`); all small files and the sub-P01 BDF read early from the remote zip by HTTP range.
- Findings: ATTLAPSE files say 2048 Hz and BioSemi (the Zenodo page text said 512 Hz shared), `beh.tsv` is semicolon-separated, and the probe codes (39–59, three clusters) do not match `beh.json` (25–44). Mapping is open.
- Rows added to the [provenance file](../experiments/2026-12-19-ghost-datasets/provenance.json); [smoke script](../experiments/2026-12-19-ghost-datasets/smoke_load.py) extended; index rows added; roadmap G2.1.3, G2.1.4, G3.1.3 marked done.

## [2026-12-21] ingest | Ghost G1.1.9: Iwane 2023 multi-session ErrP dataset

- New entity page [Iwane 2023 cursor-rotation ErrP](entities/iwane-2023-errp-multisession.md) (Zenodo 6415455, CC BY 4.0 re-checked on the records API). 16 people × 3 sessions on different days; 400 trials per session; error rate 30.9 / 29.9 / 30.9 % (S1 / S2 / S3, counted from the `.txt` labels).
- Format: raw continuous GDF at 512 Hz, channels unnamed (`eeg:1..32`); 1–16 EEG in the paper's order (correlation-vs-distance check), 17–19 EOG, 20–32 unconnected. Rotation onset = `trigger:1` bit 2 (boundary crossing), the same marker on correct trials; the angle is in `.txt` column 3. Folder dates are YYYYDDMM.
- Caveats: S2 / S3 colour feedback from an online decoder (about 57 % of errors, 5 % of correct trials, median 837 ms after the marker); S3 has 584 rotations of 3–17°.
- 8.0 GB zip downloading (resumable `iwane2023-download.sh`, then `iwane2023-extract.sh` after the MD5 check). All 481 `.txt` files and 4 a1 GDF files read early by HTTP range.
- [Provenance](../experiments/2026-12-19-ghost-datasets/provenance.json) row and an `Iwane` set in the [smoke script](../experiments/2026-12-19-ghost-datasets/smoke_load.py) added; index row added; roadmap G1.1.9 marked done.

## [2026-12-21] query | Ghost "mattered" detector (G2.2.1–G2.2.3)

- New concept page [subsequent-memory effect](concepts/subsequent-memory-effect.md): Dm timing and sites, frequency effects (theta direction contradiction: Hanslmayr 2009 vs Long 2014), single-trial numbers (Li 2024 within-person AUC 0.59–0.60; Noh 2014 59.6 %). Primary pages read; secondary-only claims marked.
- Prereg frozen before any EEG feature (`ab129b1f…`). New [results](questions/ghost-mattered-results.md): FAIL by rule. Silent words, 33 new people: EEG gain over artefact + word/position features +0.017 (CI +0.003 to +0.031; rule ≥ 0.02); p_E 0.01; conditional test p 0.001 (label only). Word memorability is the strongest feature (B alone 0.626).
- `MatteredDetector` ships (model A+E, `needs_baseline=True`): AUC 0.582, ECE 0.054, usable flag true but weak; without the per-user baseline, chance. Public data (ds009147, CC0).
- Index rows added; roadmap G2.2.2 and G2.2.3 marked done.
- Independent review: no label leak, but the gain comes from per-person SD scaling over all 120 silent epochs (no labels, whole session). Post-hoc checks added to the results page: centring only E 0.518; aloud-only baseline Δ +0.001; first-30-epoch baseline A+E 0.496. Usable flag qualified (whole-session baseline only); new roadmap task G2.2.5 (online baseline); G2.2.1 marked done.
- Code hardening (no number changes): `set_baseline` of `MatteredDetector` and `WorkloadDetector` needs ≥ 60 rows (`min_baseline_rows`) and floors the baseline SD at max(SD, 0.1 × fit-split SD, 1e-3); longer epochs are cropped to the detector window. C5 numbers unaffected (fit-split path; serialised form of detectors without a baseline unchanged).

## [2026-12-21] query | Ghost G1.1.10 + G1.1.11: ErrP top-up fresh test on Iwane 2023

- New [results page](questions/ghost-iwane-fresh-results.md). Prereg `f3fc0fdc…` was frozen before any trial EEG was read. Amendment A1 is a units clarification. Integrity checks I0–I4 pass, and no epoch was dropped. Public data (CC BY 4.0).
- Detector gate PASS: S1→S2 AUC 0.898 [0.888, 0.907], S3 0.920. It beats the shuffled, EOG and pre-marker nulls.
- Not replicated. S2: the session-1 map is already calibrated (G_0.3 −0.000), so Q1 is N/A, and U20 is clean anyway. S3: M0 is overconfident (+0.088), and U20 removes this (−0.011, ECE 0.054 → 0.018), but the ΔHCE CI includes 0. No overshoot on either session. W 0.75 and P 100 are not clean on either session. Sensitivities: the 0.80 s window, without feedback trials, and without the flagged person a4.
- S3 small rotations: AUC 0.64 (3–9°), 0.83 (12–17°), 0.92 (≥ 20°).
- Iwane provenance SHA-256 filled in and entity status set to verified. Links added from the G1.1.3 and G1.1.4 results pages. Index row added. Roadmap G1.1.10 and G1.1.11 marked done.

## [2026-12-21] setup | Registered collector endurance pass

- P3-11 and gap 114 closed. [Results](progress/collector-soak-2026-12-21.md) at `cc6560a0`. One uninterrupted 24-hour run at `6a4863bb` passed all gates. All 17,280 file decisions matched the WebSocket output. Added latency p95 was 14.613 ms, with a maximum of 649.842 ms. Memory peaked at 60.488 MiB and grew by 4 MiB after warmup.
- Independent review verified the 17,280 saved decisions and 1,440 working set samples. Wire equality and latency percentiles rely on live checks and retained aggregates. The recovery tool only accepts interrupted or paused runs. The completed checkpoint and its files were checked read-only. The timing slot is free.
- Eight of the eleven selected items are done. The dashboard shows 790/875. P8-12, P1-05 and P14-37 still need protected path access, a standards decision and a clean Windows guest respectively. P18-10 records the unrelated macOS profile and Ubuntu browser timeouts.

## [2026-12-21] setup | Past-only memory baseline and scripted firewall comparison

- The owner reassigned G2.2.5 to Codex for this task. The [pre-registration](../experiments/2026-12-21-ghost-mattered-online/prereg.md) at `bdd6ca82` preceded execution `48533e60`. [Results](../experiments/2026-12-21-ghost-mattered-online/README.md) at `c38cb899` close it with a negative finding. A 60-trial history gave mean AUC 0.5118 [0.4738, 0.5528] and pooled ECE 0.0943. No live deployment. The earlier study and detector are unchanged.
- Independent review caught a missing onset check and loader error disclosure before execution. A separate reviewer reproduced all numerical outputs, then flagged single-observation calibration bins and a wording issue. Both were resolved and re-reviewed before publishing. All 33 generated tests passed. The ATTLAPSE log confirms a successful checksum and download. All 56 BDF files were present.
- P21-24 advanced at `f223d983`. In 18 wrong proposals, two false actions occurred under enforcement, 14 under scripted advisory overrides, and two under advisory compliance. All arms made the same three correct calls out of nine legitimate opportunities. Independent checks passed. An empirical agent comparison and confirmation evidence remain outstanding. Dashboard 790/875.

## [2026-12-21] setup | Attention-lapse study design

- G3.2.1 completed with the [pre-registration](../experiments/2026-12-21-ghost-attention-lapse/prereg.md) and manifest at `aa7fb7b4`. Predict slow or missed Go responses from four seconds ending 205 samples before onset. Evaluate EOG alone and then EOG plus scalp EEG with person-disjoint train, calibration and test folds.
- Verified 224 input sizes and CRCs against the full ATTLAPSE archive and pinned a combined SHA-256 digest. Seven BDF headers have 80 channels despite 73 channel rows in the sidecar. Both layouts share the required 72 positions. Independent method and layout reviews passed. Checked source pins, response boundaries and seven synthetic splits.
- No features, outcomes or models were computed. G3.2.2 remains open. G cards are tracked on the science roadmap. No P21 parent closed. The unrelated Windows browser handshake timeout in run 50936025972 matches the known P18-10 issue.

## [2026-12-21] setup | Attention-lapse detector and registered replay

- The owner assigned Codex G3.2.2. [Plan](../experiments/2026-12-21-ghost-attention-lapse/prereg.md) `aa7fb7b4` stayed frozen. Code `3b21689f` verifies all 224 inputs, handles both BDF widths, checks time boundaries, and evaluates eye-only then combined forecasts on identical held-out opportunities. The forecast remains offline.
- Independent pre-run review caught wrong-slot checkpoint reuse and small-group disclosure. Both fixes passed re-review. All 95 generated tests passed. [Results](../experiments/2026-12-21-ghost-attention-lapse/README.md) `be93576b`. A clean second run without checkpoints reproduced the entire aggregate. The registered screens failed. Eye AUC 0.5039, combined AUC 0.4976, paired difference -0.0063 (95% interval -0.0203 to +0.0073). Raw recordings and derived checkpoints remain private.
- The science roadmap records a completed negative study. No P21 parent closed. G3.2.3 remains open. Prior hosted runs 50960640568 and 50960741426 hit the known desktop browser timeout, separate from this replay.

## [2026-12-21] setup | Conditional EEG gain for slow or missed responses

- Codex completed G3.2.3. [Plan](../experiments/2026-12-21-ghost-attention-conditional/prereg.md) `c2f21e3f`, CPU implementation `f76589d9`, [results](../experiments/2026-12-21-ghost-attention-conditional/README.md) `a7806860`. Review found a fractional checkpoint index could pass validation. The fix passed re-review. All 70 generated tests passed.
- The replay verified 224 inputs and reproduced the earlier result on the same data. All validity checks passed. The practical criteria already failed in the parent. The conditional result also failed both new checks. AUC gain -0.00628, conditional mean -0.00126, margin -0.00502, one-sided tail fraction 0.953. The raw shuffle control gave 0.960.
- Independent review checked all 1,198 aggregate draws and reproduced four selected seeds exactly. Keep this forecast offline. No P21 parent closed. Checkpoints remain private. Earlier CI run 50966909757 hit the known desktop keyboard timeout. Run 50966985261 passed.

## [2026-12-21] setup | Offline eye gestures for confirmation

- Codex completed G4.1.1 in [the design note](questions/ghost-confirm-gestures.md) at `fb66e263`. It defines dwell, deliberate double blink and looking away and back. Each has an accidental match example. A match cannot authorize a tool call.
- Independent review passed 24 synthetic sequence and boundary checks. These checks do not measure human performance. Dataset choice and accidental triggers per hour remain open under G4.1.2 and G4.1.3. No P21 parent closed.

## [2026-12-21] setup | Confirmation gestures, selection agreement and firewall replay

- Owner assigned Codex the six remaining [G4 tasks](questions/ghost-science-roadmap.md#g4-confirm-signal). Dataset choices `48d54283` and plans `d1d3c1a9`, `d31b1162`, `a4b27623` preceded analysis. No live policy, detector contract, private data or P21 parent changed.
- Eye review required complementary suppression. Fixed before freeze. The original replay `6bfe4598` failed the clock check. One empty file and one backward clock affected different people. Amendment `5e5b0ae7` retained complete recordings only. [Results](../experiments/2026-12-21-ghost-confirm-eye/README.md) `5ac20f1d` covered 6.5 scheduled hours, eight dwell matches and zero returns. The closure gate withheld the double-blink rate. No intentional positive trials.
- Wrist review caught a 100 ms boundary rounding error. Exact decimal timing passed recheck. The original replay `e58e25a6` stopped on one truncated terminal line. Amendment `8fd78898` excluded only that line. [Results](../experiments/2026-12-21-ghost-confirm-emg/README.md) `720197fd` showed 42/48 detected extensions, nine UCI rest triggers and four typing triggers in one typist.
- [P300](../experiments/2026-12-21-ghost-confirm-p300/README.md) `42e12a2f`, `f38f303a` yielded 49 correct, one wrong and 418 withheld. [Firewall](../experiments/2026-12-21-ghost-confirm-firewall/README.md) `d43a630a`, input pins `5104844b`, results `e60d789e`. Review caught trace and episode validation gaps. Corrected before scoring. Six evidence slots, 9.16% expected recovery of eligible legitimate holds assuming independence, two wrong automatic calls out of 18 wrong proposals. No paired consent or live safety evidence.
- Independent reviews passed. The combined tests had 28 fixture errors with shared temporary storage. A fresh isolated directory gave 161 passes. Hosted tests pending. Prior run 50975421333 had a cancelled macOS conformance job. The science roadmap tracks G tasks separately from the 790/875 dashboard. No active run or new owner decision.

## [2026-12-21] setup | Sensor layouts, confidence and repeat visits

- Owner assigned the full [G5 and G6 scope](questions/ghost-science-roadmap.md#g5-cheap-and-real-hardware). Twelve outcomes, including one completed negative item. Two require hardware under D-62. Science totals are 41/69 including eight negative, six blocked, 22 todo. The separate roadmap dashboard remains 790/875.
- [Layouts](../experiments/2026-12-21-ghost-layouts/README.md) plan `1594e086`, code `35930e01`, results and [placement map](questions/ghost-device-layouts.md) `bc7b7127`. Completed all 4,447,912,272 panel entries and held-out simulations. Independent review checked 272 index headers and 23 rank offsets. The error study is an internal benchmark. The timing tool `db6eaa16` passed synthetic checks after review caught rounding at the jitter boundary. No kit purchase or live timing claim.
- [Dry and wet](../experiments/2026-12-21-ghost-dry-wet/README.md) plan `d4c5a641`, code `e454fb85`, outcome `f27042b3`. Reproduction matched. Review removed an unsupported amplifier difference and separated independent checks from the test count.
- [Shift diagnosis](../experiments/2026-12-21-ghost-shifts/README.md) plan `6cf6abba`, code `72e63223`, outcome `10f5c3e5`. Review caught a sparse term recoverable by subtraction. Suppressed its complements before analysis. Seven arms completed. A single visit cannot identify a separate session contribution.
- [Conformal analysis](../experiments/2026-12-21-ghost-conformal/README.md) plan and interpretation `f5f62734`, code `1ddffb4c`, outcome `9f07f41e`. Clarified retention denominators before lock. Error reached the mean target. [Repeat visits](../experiments/2026-12-21-ghost-visit-coverage/README.md) plan `24598b94`, code `0901c056`, outcome `92c827cc`. Review required explicit two-second windows, native vetoes and contributor limits before lock. P300 and task difficulty missed the target. No tuning after scoring.
- [Public wording](../docs/ghost-confidence.md) `c703dc23` and [generated report](questions/ghost-calibration-report.md) `e6fca031`. All 110 focused tests and independent reviews passed. Hosted tests queued at integration. Private input receipts, ranks and checkpoints remain outside Git. No GPU or live actions. No review blocker or active replay remains.

## [2026-12-22] setup | Combining signals and measuring search benefit

- The owner assigned all of [G7](questions/ghost-science-roadmap.md#g7-signals-together) to Codex. Six tasks have outcomes, two of them negative. The personal test remains blocked by D-62. Science totals are 47/69 including ten negative results, 16 todo and six blocked. No change to the 790/875 parent dashboard, P21-23 or P21-25.
- [Target detection](../experiments/2026-12-22-ghost-fusion/README.md) plan `79986037`, code `b2bcd3fe`, outcome `8b14dfaf`. The transferred error score predicts target membership only on this dataset. The combined score passed calibration but did not clearly improve on gaze. Review prevented subtraction attacks on sparse reliability bins before replay.
- [Actual selection errors](../experiments/2026-12-22-ghost-feedback-fusion/README.md) plan `612b75fd`, code `116e7d54`. Review corrected tied randomization draws, eligibility and disclosure of small complements before lock. Original run invalid at the complete-flash check. Independent timing-only review confirmed two empty eight-sample opening intervals across 372 files. Amendment `ac0189c7` preceded the new run. All 1,926 Test selections stayed in. Review corrected the timing control name because its window straddles the display marker. Outcome `10f734b4` showed a gain over gaze alone but no clear gain over machine plus gaze.
- [Personal settings](questions/ghost-person-model.md) and protocol `9bca9ef7`, code `74cb178f`, [outcome](../experiments/2026-12-22-ghost-personal-transfer/README.md) `0dbab134`. Early eye-electrode data helped estimate a scalp baseline. Both forecast screens failed across 56 people. No live update.
- [Search task](questions/ghost-task-benefit.md) and protocol `4cb02e6d`, code `b1d17797`, [simulation](../experiments/2026-12-22-ghost-task-benefit/README.md) `95417a4e`. The combined verdict stays private. [Synthetic rehearsal](../tools/ghost/search_rehearsal.py) `e8ff52c6` exercised explicit decisions, grid returns, timeouts and signal loss. The kit and later owner sessions remain necessary.
- All 79 generated tests passed together. Independent reviews passed after corrections. No raw measurements, personal scores or fitted models entered Git. All runs ended. Hosted tests were queued at integration.

## [2026-12-22] ingest | Personalization, updates, memory selection and listening direction

- Reviewed plans, code and group outcomes independently. Replays ran on masked CPU. No live changes. The science page records 61/69 completed outcomes. These rows are separate from the product tracker.
- Three-visit drift `2b2722af`, `61a7d889`, `d1f5b84f`. The interval test did not support a fixed decay schedule. Held-out update check `f6161a75`, `dcf2d4cc`, `5b75ee28`. The repair check lacks publishable counts.
- P300 `f20169ed`, `9c3142ba`, `4e495fd3`. Review caught a sparse fallback disclosure. The revised release suppresses dependent contrasts. Spatial adaptation `ca93adc1`, `562dc001`, `0acac874`. Review caught possible session substitution. The archive now fixes visit order. A shared start beat personal-only.
- Word ranking `a4933315`, `76e05f30`, `177e6b2b`. Review caught possible recovery of an excluded count. Suppressed chance precision on partial cohorts. Conditional gain missed the threshold. Measured dwell and encoding RT are absent.
- Direction test `4cead1c7`, `3270c5ba`. Two input stops before scoring. Amendment `73deec26` miscounted the labels. Amendment `22738498` used all 13 listeners and the 63 shared EEG channels. No clear gain beyond eye signals (`8883eab9`). No new state or owner decision.

## [2026-12-22] ingest | Measured dwell and response time close the two remaining offline memory tests

- Plans `a7076c63`, code `16f94912`, revised input check `eb94578b`, aggregate results `b7e7f483`. Review found a cue alignment error. The correction rejects displaced cues even when counts match. A join preflight found five scenes per Search task before any fitting. The reviewed amendment retains the sample, controls and thresholds.
- All 29 joins passed. Both endpoints used 28 people with both outcomes. Adding EEG did not clearly help. Selection beat neither chance nor dwell reliably. All 29 focused generated tests and independent reviews passed. No new signal, owner approval or GPU job.
- The science roadmap now records 48 done and 15 completed negative outcomes. Five tests need hardware and optional outreach remains with the owner. No product tracker rows changed.

## [2026-12-22] ingest | Agent firewall replay and independent confirmation

- P21-24 met its replay criterion. `7a8c457b` binds one approval to one pending request. `ec0f9b56` locked the local comparison before inference. Review caught an unsupported model context manager and missing independent checks on expected authorization. The corrected runner passed re-review.
- [Results](../docs/ghost-agent-replay.md) `3ca57f0d`. The CPU model made 72 choices. Both hosts completed 9/9 permitted calls. Under enforcement 9/54 wrong calls ran instead of 35/54, with 9/18 instead of 12/18 legitimate calls when false alarms count. No real tools, sensor data or human approvals. No running replay.
- `1106640d` adds an opt-in MCP confirmation channel and [demo](../tools/ghost/confirm_demo.py). Review caught clipped prompts, queued focus loss and detached child stream handling. Rechecks passed. Combined local run passed 203 tests with the isolated MCP SDK. No visual desktop test. Live EMG and action safety remain unverified. No new owner decision.
- Dashboard 791/875. Hosted jobs queued at the code check. The pre-existing local engineering queue matched its generator before refresh. Kept it out of the commit.

## [2026-12-22] ingest | Adaptive assistant and equal-budget task replay

- P21-25 closed for offline review. The shared policy at `aa5091de` rejects duplicate and malformed evidence before it can influence selection. Initial review found an ambiguous provenance conversion. The correction passed re-review.
- The [plan](../tools/ghost/assistant_plan.md) at `afec7c10` preceded the [implementation](../tools/ghost/assistant_study.py) at `f5eccdd4` and the one-thread replay. Independent review checked the local report. No recording results entered Git. No action or human benefit claim.
- [Review desk](../apps/ghost-assistant/README.md) at `853b697c` uses synthetic inputs. The mobile recap now stacks labels on narrow screens. Tested both modes and all three batches in offline Chrome at 320, 375 and 1280 pixels. All 64 focused tests and the independent code reviews passed.
- Dashboard 792/875. The pre-existing generated engineering queue was refreshed locally and omitted from the commit. No GPU work or running replay.

## [2026-12-22] ingest | Offline confirmation, signal-only typing and paired timing controls

- P12-09. [Registration](../experiments/2026-12-15-action-confirmation/plan.md) `6570008f`. All 45 generated tests passed. The owner cleared access earlier. The source manifest matched. One CPU replay produced the tradeoff. Independent review checked all four private artifacts. Low retention limits the filter. No adversarial or live safety claim.
- P19-25. [Synthetic metrics](../experiments/2026-12-17-p19-25-intended-output/synthetic-metrics.md) `e8d56da2`. All 25 tests and the independent block calculations passed. Access and the file compatibility check still precede registration.
- P14-13. [Benchmark](../experiments/2026-12-17-kt-causal/plan.md) `09802306`. Review found that source substitution after verification could change scores. The worker now verifies the bytes it uses. All 54 generated checks and re-review passed. One complete private score, including the two failed error-gap checks, passed independent review. The archived entries and oracle labels meet the other requirements. No retraining or activity-gate replay.
- P6-15. [KT timing comparison](../experiments/2026-12-07-p6-15-timing-only/amendment-kt-2026-12-22.md) `989ccd15`. Review found that a changed clock could be bound to stale features. The fix and 14 generated checks passed. All KT source files matched the published inventory. Both private cards preserved the original metrics and status. The comparison kept the two vocabulary denominators separate. Independent review confirmed the card comparison. The old fit did not record signal digests.
- [Synchronous MEG](../experiments/2026-12-07-p6-15-timing-only/meg-shared.md) `aadaadf9`. The split and segment validation findings passed re-review after correction. All 35 generated checks passed.
- [Toronto](../experiments/2026-12-07-p6-15-timing-only/toronto-shared.md) `1e6cdde8`. Review found that a failed source check could leave an invalid cache. Both caches now wait for source checks before promotion. Six generated tests and independent re-review passed.
- Dashboard 794/874. Two completed items. Dryad access moved one item outside the countable set. One CPU job active. Hosted checks queued.

## [2026-12-22] ingest | Synchronous MEG control and local report

- Independent review reproduced the CPU selections, uncertainty intervals and historical mismatch checks at `aadaadf9`. Counts differ from the earlier fit. The cause is unresolved. The new comparison stands alone.
- The [local report](../experiments/2026-12-07-p6-15-timing-only/card-report.md) at `b8f0cb12` rejects withheld diagnostics, inconsistent policy coverage or controls and impossible intervals. The three review findings passed re-review. All 41 generated checks passed.
- Toronto began after the MEG run exited. One CPU thread, private checkpoints. The final report awaits the completed policy cards.

## [2026-12-22] ingest | Timing controls complete for the registered decoders

- Toronto completed both CPU arms at 21:01 PST. Independent review verified all nine card bindings, historical metrics and status, denominators and paired intervals at `1e6cdde8`. The historical trainer emitted a scalar-conversion warning while logging loss. All fits completed.
- The [combined report](../experiments/2026-12-07-p6-15-timing-only/card-report.md) at `b8f0cb12` passed on the actual private outputs. Independent review verified full coverage. The five always-commit control failures remain visible. The CPU MEG comparison remains separate from the historical fit. Updated [error metrics](concepts/error-metrics.md#how-to-read-the-timing-control) to describe scorer support.
- P6-15 closed for the registered decoder controls. The private results stay outside Git. Dashboard 795/874. P19-25 waits on data access. No GPU or CPU job remains active.

## [2026-12-22] ingest | Real idle windows and the KT offer test

- P5-59. Independent review passed the amendment, runner and aggregate results at `ab4bcf45`. The measurement met the roadmap criterion. Neither guard permits commits. Both results remain inconclusive for safety. Synthetic results unchanged.
- P5-34. Calibration under `87aad081` with `b08b29a1` produced no eligible gate. Independent review confirmed the negative result. A future design needs a separate registration. No reserved evaluation or release change.
- P11-15. Fixed a review finding that hid complete clean runs with failed quality checks. Re-review passed before `ad62bd5e`. All 26 generated checks passed. P4-24 still needs the checkpoint review fixes. Dashboard 796/874. Hosted tests pending.

## [2026-12-22] ingest | Local LSL replay in progress

- Independent review identified loss of isolation failures on recovery and incomplete source binding. Re-review found a completion checkpoint written before final source verification. Both recovery paths now fail closed. The ten focused checks, independent source-change probe and generated local transport passed before `1ed7b729`.
- P4-24 began at 21:46 PST. The inventory covered all 816 references across 14 sessions. At least one fault prevents closure. P11-15 waits for separate CPU access. Dashboard 796/874.

## [2026-12-22] ingest | Deadline measured and four incomplete frame streams

- [P4-24](../experiments/2026-12-15-lsl-frame-parity/results.md) at `1ed7b729` ended at 22:22 PST. All 816 batch references matched. Four incomplete transports left 812 completed comparisons, all equal. Independent review verified all 102 progress records against the checkpoint and summary. The four faults remain unresolved. Do not infer packet loss.
- [P11-15](../experiments/2026-12-16-confidence-cost/results.md) at `ad62bd5e` ran after P4-24 exited. Independent review reconciled 1,221 windows and 212,805 earlier chunks per arm. Decision p95 fell from 197.42 to 176.56 ms with the same 6.80 certified safe WPM. Both arms missed the 50 ms limit and met the 40 ms chunk limit. Both initial attempts were clean. The measurement criterion is complete.
- Reports committed at `5c448821`. Only aggregates enter Git. Dashboard 797/874. P5-59 and P11-15 closed. P5-34 and P4-24 stay open. Hosted CI pending. No CPU experiment from this batch remains active.

## [2026-12-22] ingest | Input eligibility and generated receiver diagnosis

- P11-24. The independent check at `9626bddc` reconstructed the session partition. All 1,135 sessions have prior roles. Move to externally blocked for new data. No closure. Dashboard 797/873.
- P5-25 and P5-26. Independent review reproduced the synthetic convolution differences at `2c901e91`. The historical cause remains unknown. The provenance search covered 1,668 reachable commits, 10 tags, seven T15 release manifest revisions, 12 derived study directories, model and benchmark records and 23 relevant temporary directories. No independent ordered output record was found. The checkpoint hash alone is insufficient. The joint replay also lacks verified features, eligibility, loss and original null draw records.
- P4-24. The diagnostic at `cb557301` passed 21 generated tests and 40 native pairs per arm. The follow-up remains under review. P14-24 needs reference checks before any edit-8 comparison.

## [2026-12-22] ingest | Full receiver comparison started

- P4-24. Review caught missing malformed-read checks, incomplete failure totals and isolation failures that allowed resume. Re-review found peer verification exceptions could also escape. All fixes passed independent review before registration `b376d9ec`. All 83 synthetic tests passed. The revised bounded pull also passed 20 generated native pairs. No prior attempt was changed or retried.
- P14-24. Fixed comparator checks for precision, split counts and incomplete score cards. Re-review passed. Runner recovery and logging fixes are in progress. Dashboard 797/873.

## [2026-12-23] ingest | Bounded receiver passed and word decoder comparison began

- The [bounded receiver](../experiments/2026-12-22-lsl-receiver/results.md) at `b376d9ec` finished at 00:11 PST. Independent review verified the 816 comparisons on each route, all 161,503 frames, 816 markers, all 26,112 polls and zero faults. The complete checkpoint matched the summary and all progress records. P4-24 closed with report `e7092446`. The original failure stands.
- The reviewed P14-24 protocol landed in `f81a525d`. Review caught three comparator issues, reusable drifted checkpoints, an omitted language dependency and verbose retry logs. Re-review passed. The individual precision and updates profiles in `e98d3e49` use separate admission and tighter process memory limits based on prior peak memory. No metric changed. Precision began on CPU at 00:15 PST. Dashboard 798/873.

## [2026-12-23] ingest | Precision comparison checked and updates started

- The edit-12 reference for precision matched. At the 0.80 target edit 8 committed 64 of 701 with five errors. Edit 12 made no commits. The change in precision is undefined. The two control sets stayed at zero. See [comparison](../experiments/2026-12-22-edit8-followup/results.md).
- Dashboard 798/873. P14-24 remains open.

## [2026-12-23] ingest | The historical update test needs an explicit policy

- All 28 proposals used the current noninferiority test instead of the historical sign test. Eight acceptance decisions differed. The initial invocation stopped before edit 8. Review confirmed this mismatch and the separate [offline correction](../experiments/2026-12-22-edit8-followup/amendments-2-updates.md) at `4c182294`. The SDK default is unchanged. Both earlier results remain intact.
- Dashboard 798/873. P14-24 remains open.

## [2026-12-23] ingest | Historical updates complete and language model comparisons await RAM

- The [corrected update replay](../experiments/2026-12-22-edit8-followup/results.md#updates) at `4c182294` finished at 03:01 PST. Review confirmed all 16 comparisons, 112 passing null controls and one change meeting the effect rule. In seed 1 with simulated feedback, wrong commits rose from 2 to 6 out of 365. Report `858729d6`. Both language model families await the registered memory minimum. No application was stopped to make room.
- Dashboard 798/873. P14-24 remains open.

## [2026-12-23] ingest | Exact CTC speed and T15 evidence checks

- The owner requested faster typing, completion of P14-24 where possible and a new verification method for P5-25 and P5-26. Added P11-31 and gap 560. Dashboard 798/874.
- The earlier timing trial and failed T15 provenance check remain unchanged. CPU only. No external access or acquisition authorized.

## [2026-12-23] ingest | Fast scorer and two verification paths passed generated checks

- P11-31. Review reproduced a rounding issue on long inputs, two missing source pins and acceptance of incomplete timing spans. The revised [scorer and timing plan](../experiments/2026-12-23-fast-ctc/plan.md) passed re-review before c9d84df6. A file access error stopped preflight before any attempt. The benchmark account rebuilt the kernel from the registered source and matched the reviewed DLL byte for byte.
- P5-25 and P5-26. The [verification path](../experiments/2026-12-23-t15-verification/README.md) at e114f5d6 passed 57 generated tests and independent checks. Review caught invalid actions accepted at maximum risk and after finalization. The revised method verifies both gates. No real release or study access follows from generated checks.
- P14-24. The two language model runs need 8 GiB of free RAM. No eligible slot yet. Dashboard 798/874.

## [2026-12-23] ingest | Faster offline typing and verified numerical agreement

- P11-31 at `c9d84df6` verified a speedup with its original CPU harness. The separate `bb4d2628` registration combined a new scorer and secondary beam finalization. Review caught gapped attempts, incomplete stop receipts and missing interval validation. Fixes passed re-review and 72 generated tests. Independent checks on both private comparisons verified agreement, isolation and timing summaries. The second candidate met both deadlines. Neither experiment changes the SDK.
- Automatic approval review initially declined the aggregate report push. The owner subsequently approved publication of both aggregate reports. Only reviewed summaries went to `dbdb0bcc`. Raw inputs, individual outputs, hashes of trial sequences and weights stay private.
- P5-25 and P5-26 retain their evidence holds. P14-24 still needs 8 GiB free for each remaining standalone family. No language model run started. Dashboard 799/874.
- Main CI flagged an earlier test setting an empty HIP mask. Commit `6255f2b0` uses an isolated reader for the invalid input. All eight focused tests and independent review passed. Hosted confirmation pending.

## [2026-12-23] ingest | Streaming CTC typing and simulated correction

- P11-32 to P11-34 at `74f657d2`. The owner asked for the faster typing path in the SDK, a simulated demo and support for three systems. The native scorer builds only on request. The [guide](../docs/streaming-typing.md) includes a generated example. The earlier replay time applies to its own setup.
- Independent review found that a flat distribution could lose every candidate in a wide vocabulary. It also found that an iterator or array provider could change the symbol count before the native call. Regression tests and re-review covered both fixes. The workflow passed separate review.
- Windows wheel, 69 tests passed with the native compiler enabled. Both demo runs produced the same held choice and correction. The [wheel matrix](https://github.com/zhangzibo/fidetype/actions/runs/51428362114) passed all 69 checks and both demo modes on each of Windows, Ubuntu and macOS. No private input, GPU job or package release. Dashboard 802/877.

## [2026-12-23] ingest | Two benchmark closures, signal checks and local feedback

- M4-12 started under P14-24 at 13:46 PST with 8.957 GiB available and a one-thread CPU limit. The M4-13 handoff waits for exit 0 and resource admission. Review caught a gap between completion status and process exit. The corrected waiter passed re-review, 12 simulated transitions and three Windows exit checks. See [operator notes](../HANDOFF.md).
- P5-34 at `7e6223d0` passed 13 generated checks. The new gate can withhold offers. It cannot authorize a commit. P17-06 at `83215139` passed 26 generated checks after fixing decoder identity drift and mutable held counts. Independent reviews passed. Both need further evidence on real sessions.
- P13-22 and P13-36 closed at `319c5a97`. The [archive review](progress/benchmark-pr3.md) matched the live report and found no observed disclosure. The workflow used validation 50237077793. Keep P13-03 and P13-35 open. The [RC5 evidence](progress/rc5-scope.md) keeps P1-01 open.
- Hosted CI reported a stale Python API snapshot after `74f657d2`. At `877ac93e` four additive signatures and the package changelog passed local checks and review. Hosted confirmation pending. Dashboard 804/878. One previously external item now counts.

## [2026-12-23] query | Brain-to-agent firewall roadmap

- New [firewall roadmap](questions/firewall-science-roadmap.md) for ladder rung 2, in the same three-level form as the [ghost science roadmap](questions/ghost-science-roadmap.md). Source: a research report of 2026-12-23 (orchestrator notes, not in the repo); facts cite their primary sources (arXiv IDs, Zenodo 25321331, medRxiv) and existing wiki source pages.
- Big items F1-F9: prior art and novelty, replay harness, risk tiers and reversibility, decision rules and guarantees, the ErrP veto, EMG intent, evaluation, ethics and law, and a last-resort small recording (`blocked`, owner). 154 tasks; 21 marked `done` or `failed` from existing work (firewall prototype, MCP proxy, agent replay, action gate, EEGMMI frontier, Iwane detector, conformal checks, provenance sketch, law checklist).
- Key design facts: T3 always confirms (CRC needs about 99 calibration trials per tier per user at 1 %); the ErrP veto never acts alone; no-signal input must be blocked 100 %; synthetic pairing of intent and ErrP epochs is a stated assumption.
- Linked from the [north star](questions/north-star.md) ladder and the ghost roadmap "Related" section. Index row added.

## [2026-12-23] ingest | Transport failure handling and archived scoring verification

- P1-05. All 36 selected gRPC checks ran on Windows with temporary pinned packages. Five new cases preserved the earlier commit. Only a clean close finalized the unfinished segment. Reviewed at `2438db3f`. Hosted CI pending. The working draft does not change RC5.
- P13-35. Review found inconsistent job identities, ordering and digest warnings could pass. The corrected read-only check at `fadf8f07` passed 84 generated tests, 16 independent probes and the public archive for run 50243479278. No new scoring or label action.
- The dashboard stays at 804/878. Formal adoption and a fresh repeatable dispatch remain open. The running comparison is unchanged.

## [2026-12-23] query | Firewall calibration budget

- New [calibration budget page](questions/firewall-calibration-budget.md) for firewall roadmap tasks F4.1.1, F4.1.2, F4.1.3 and F4.2.5. Numbers from [budget.py](../experiments/2026-12-23-firewall-calibration-budget/budget.py) (numpy only, no data).
- CRC needs n ≥ B/α − 1 for any threshold and n ≥ 2B/α − 1 for a useful one: 99 / 199 at α = 1 %, B = 1; 999 / 1,999 at B = 10.
- Days to reach n use the published 0.8 % irreversible share (Anthropic, 18 Feb 2026) and assumed T0-T2 shares. At 100 actions a day: T2 (2 %, B = 5) 27 days; T3 (1 %, B = 10) about 1,249 days. These are lower bounds: each item needs a labelled outcome.
- Rule F4-T3: T3 always confirms by an explicit out-of-band gesture; no statistical promise; explicit cancel always; the ErrP is never the only veto.
- LTT for joint do / block cut-offs: best-case n 230 at α = 1 %, δ = 0.1, 688 with a 100-point Bonferroni grid; prefer a fixed-sequence path. The four roadmap tasks are marked `done`.

## [2026-12-23] query | Firewall approval binding and undo

- New [approval and undo design page](questions/firewall-approval-and-undo.md) for firewall roadmap tasks F3.2.2, F3.3.1 and F3.3.2. Design only; no code changed. It records what the prototype has (three host-fixed tiers, a uuid-bound in-process approval with 30 s expiry, single-flight) and what is missing (argument hash, server and schema identity, consumed-nonce store, any undo).
- F3.2.2: binding = HMAC-SHA256(run key, JCS envelope of server ID, tool-schema digest, tool, canonical arguments, tier, session, 128-bit nonce, expiry). Canonical form: RFC 8785 JCS, duplicate keys rejected, no type coercion, safe-integer range, non-NFC strings rejected (not normalised), defaults filled before hashing; the firewall forwards the canonical bytes. Atomic pending → consumed before forward. 15 change cases and 10 replay cases for F3.2.3 / F3.2.4.
- Prior practice verified: chio-kernel 0.1.0 binds approvals to a SHA-256 of canonical JSON arguments with a single-use replay store; Open Agent Passport (arXiv 2603.20953) abstract confirms signed audit records, other details unread. Gateway and blog claims marked "reported".
- F3.3.1: undo table for 10 T1 tool classes (file write, file delete, draft, own calendar event, local setting, form fill, navigation, editor buffer, note, clipboard) with inverse, window, effects that cannot be undone and re-tier triggers.
- F3.3.2: commit point max(W, 1.05 s) for W = 1 / 3 / 10 s; explicit cancel always; ErrP never the only veto; any channel may cancel, none may approve alone; one uncommitted action at a time; signal loss before commit → undo, then confirm. The three roadmap tasks are marked `done`.

## [2026-12-23] ingest | Firewall prior art F1.1

- Firewall roadmap tasks F1.1.1, F1.1.2, F1.1.3, F1.1.8 and F1.1.9 marked `done`. Full texts read; raw copies in `references/papers/` (git-ignored) and rows in `references/README.md`.
- New source pages: [Tai 2026](sources/tai-2026-brain-prompt-injection-route-safety.md) (rest of the text from §4.1; table "tiers / reversibility / undo / error signal / confirmation channel"), [Lee et al. 2026](sources/lee-2026-policy-enforcement-agent-tool-calls.md) (effect groups, FAR / FDR, AgentDojo suites), [Xu et al. 2026](sources/xu-2026-learned-safety-games-tool-agents.md), [Rahman et al. 2026](sources/rahman-2026-beyond-aggregate-risk-role-stratified.md) (per-role table, 30.6 % over-intervention), [Al Kork et al. 2026](sources/al-kork-2026-observer-errp-unseen-people.md) (README, Supplementary Tables S1–S10 and result CSVs; main manuscript not public, no preprint found).
- New entity page [observation-ErrP pool datasets](entities/observation-errp-pool-datasets.md): one row per source dataset. Only Iwane and the Kueper orthosis set are CC BY. The two Ehrlich & Cheng sets have no licence file (Al Kork's README says MIT for one: contradiction noted).
- Novelty check: no paper combines graded tiers, reversibility, undo, a post-preview ErrP veto and a no-signal block. Prior art to cite: enforced gate outside the LLM and conformal confirmation FAR (Tai), per-class CRC (Rahman), call-level FAR / FDR (Lee), continue / ask / repair on an ErrP score (Al Kork).

## [2026-12-23] query | Firewall risk tiers

- New [risk tiers page](questions/firewall-risk-tiers.md) for firewall roadmap tasks F3.1.2, F3.1.3 and F3.1.4. Design only; no code changed.
- T0-T3 are properties of the whole call (server, tool, canonical arguments, environment) on two axes: reversibility and who can see the effect before commit. Tier = max(host floor, argument roles, re-tier rules E1-E12, session state, learned raise). Undeclared tools or fields are T3.
- Decisions: T0 do; T1 do with undo window; T2 preview hold, then do or confirm, and always confirm until calibrated; T3 explicit out-of-band confirm. No or bad signal blocks at every tier.
- Rule F3-RAISE: a learned or LLM score only raises a tier; 11 check cases. MCP annotations are untrusted hints (MCP spec 2025-06-18, verified).
- Prototype map: `safe` → T0, `irreversible` → T3, `undoable` → T2 by behaviour (no inverse yet). The provisional note in [approval and undo](questions/firewall-approval-and-undo.md) now points here.
- ToolEmu (arXiv 2309.15817) and MCP-SafetyBench (arXiv 2512.15163) wrong-target cases mapped; facts checked on the arXiv pages. F3.1.5 and F3.1.6 stay `todo`.

## [2026-12-23] query | Firewall replay harness design

- New [replay harness page](questions/firewall-replay-harness.md) for firewall roadmap tasks F2.1.3, F2.1.4, F2.1.5, F2.1.6 and F2.2.1. Design only; no code or data.
- Event clock on a virtual clock: marker t0 = preview shown (T2, T3) or result shown (T1); ErrP window 200-800 ms; latest score t0 + 1.05 s; T1 commit at max(W, 1.05 s); single flight. Inputs per call, outputs, stated confirm / cancel / agent models, five arms A-E on one frozen trace. Only aggregate counts are published; CIs cluster by ErrP person.
- Virtual subject: one EMG person + one ErrP person by a seeded permutation; each person in at most one pair per replicate; epochs without replacement; no per-arm re-draw. Seed table: 5 master seeds, 13 derived purposes.
- 16 logging stub tools across T0-T3, consistent with the tier page examples. Decoder errors map to wrong target, argument or tool through step types; spurious calls and lost actions added. Cross-tier down errors get less scrutiny and get their own row.
- Pairing-assumption box to copy verbatim onto every results page, with six items the replay cannot show. Roadmap lines marked `done`.

## [2026-12-23] ingest | AgentDojo and MCP benchmarks

- F2.3.2: shallow clone of AgentDojo (MIT, commit `089ed468`) in `references/repos/agentdojo/` (git-ignored, read only, not run). New [AgentDojo source page](sources/agentdojo.md): plug-in points with file paths (`BasePipelineElement.query`, `ToolsExecutor.query`, `AbortAgentError`, `TaskSuite.run_task_with_pipeline`), suites, metrics. No user simulator; the user task can be replaced.
- F2.3.3: new [adapter design](questions/firewall-agentdojo-adapter.md). `NoisyUserTask` (decoded prompt, intended utility), `GatedToolsExecutor` per call, oracle against the intended ground truth draws the ErrP epoch; slot rules for wrong target / argument / tool; frozen and replanning arms; trap: blocked calls still appear in AgentDojo traces (slack only).
- F2.3.5: new [MCP-SafetyBench source page](sources/mcp-safetybench.md). Repo `xjzzzzzzzz/MCPSafety` has no licence. 245 cases; 29 with a parameter-change check, 21 of them change the target (case table). Not stored in `references/`.
- F2.3.6: MCPTox (code MIT, data CC BY 4.0; static) and MCP Security Bench (MIT; second host) rated on the adapter page, section 6.
- `references/README.md`: 4 new rows. Roadmap: F2.3.2, F2.3.3, F2.3.5, F2.3.6 marked `done`.

## [2026-12-23] query | ErrP false alarms prereg

- New [pre-registration](../experiments/2026-12-23-firewall-errp-false-alarms/prereg.md) for firewall roadmap task F5.2.1, frozen in `freeze.json` (SHA-256 of the prereg, `stretch_counts.py` and its output, the G1.1.10 prereg, `label_counts.py` and `run.py`, and `errp.py`). No EEG sample read, no detector fitted, no score computed.
- Question: false "that was wrong" vetoes per hour of the G1.1.10 Iwane detector run always on over no-error time. Window 0–0.70 s, step 32 samples; error trials excluded from marker − 1 s to trial end + 1 s; online feedback excluded to 1 s after its end; one event per 1.05 s dead time.
- Operating points from S1 cal only: 5 % (primary) and 1 % of marker-locked correct epochs, τ, τ with the abstain band, sliding-calibrated 5 % and 1 %, the prototype cut-offs 0.25 / 0.50 / 0.75.
- Primary: S2 (7.069 eligible h, 16 people). PASS if the larger of the person-bootstrap and exact Poisson upper 95 % bounds is below 0.95 per hour (Dubois et al., PoPETs 2020(4), worst published smart-speaker case; citation checked). FAIL expected and stated.
- Stretch counts came from labels and the GDF trigger channel only. Derived outputs in `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/`. Roadmap F5.2.1 marked `done`.

## [2026-12-23] query | ErrP false alarms results

- Ran F5.2.2 per the frozen [prereg](../experiments/2026-12-23-firewall-errp-false-alarms/prereg.md); no amendment. New [results page](questions/firewall-errp-false-alarms-results.md); README, `run.py`, `results/summary.json` and `results/run.log` in the experiment folder. Integrity I0-I5 pass (I4: parent R p reproduced exactly, S2 AUC 0.8978).
- Primary (S2, OP-5, always on, 62.5 ms step): 1,437 false vetoes per hour [1,128, 1,757]: FAIL against 0.95 per hour. S3 1,506 per hour, eye-movement files 2,917 per hour: FAIL. All 16 people above the limit. Shuffled-label null 1,728 per hour.
- 13.7 % of no-error windows fire at a point set to fire on 5 % of marker-locked correct epochs: off-marker windows are outside what the detector learned. The strictest S1 threshold still gives 5.5 per hour and catches 0.5 % of errors.
- Marker-locked: FPR 5.3 % [2.6, 8.4] (S-T5 transfers), OP-1 1.7 % [0.6, 3.2] (S-T1 does not, narrowly); about 3 false vetoes per 60 previews. F5.2.3 line: about 1,500 times the worst published smart-speaker case (Dubois et al., PoPETs 2020; worst case, not average; per-device rates 0.40 and 0.38 per hour checked on the authors' study page).
- Roadmap F5.2.2 and F5.2.3 marked `done`.

## [2026-12-23] query | Pooled ErrP data and prereg

- F5.4.1: downloaded the Kueper 2024 orthosis ErrP set (Zenodo 8345429, CC BY 4.0, no login): `EEG.zip` + `Metadata.zip`, 2.31 GB, MD5 OK, unpacked to `<bci-data>/raw/kueper2024-orthosis-errp/` (detached job, resumable script, log). EMG not downloaded. New [entity page](entities/kueper-2024-orthosis-errp.md): 8 people, felt error (orthosis reverses 250 ms), 10 sets × 30 trials (6 errors), markers `S 96` / `S 48`, 64 EEG + 3 accelerometer at 500 Hz, ref FCz, left-hand squeeze after errors (5th percentile 0.556 s). New provenance entry; Kueper row on the [pool page](entities/observation-errp-pool-datasets.md) set to local.
- Contradiction recorded: Al Kork's 311 / 62 trials per person match the main sets plus 3 extra sets; we use the 300 / 60 main sets.
- F5.4.2: [prereg](../experiments/2026-12-23-firewall-pooled-errp/prereg.md) frozen (SHA-256 `2fba8530…20dd74`), with `label_counts.py` (labels, headers and markers only; no EEG sample read). Primary: G1.1.10 recipe, leave-one-person-out over 16 Iwane people, scored on the held-out S2; PASS if the person-level CI lower bound > 0.70 and above N1–N3. Kueper as a second display (TP9 / TP10 reference with FCz restored, window 0–0.50 s, accelerometer null, squeeze control). Calibration lines on held-out people; cross-display arms reported only.
- Roadmap: F5.4.1 and F5.4.2 marked `done`.

## [2026-12-23] query | Firewall ErrP veto design

- New design page [firewall ErrP veto design](questions/firewall-errp-veto-design.md) for F5.1.2, F5.1.3 and F5.5.1. Design only; no code changed.
- F5.1.2 hold budget: about 0.86 s from the visible preview (0.80 s window + ≤ 55 ms processing), 1.05 s at most. The window starts at t0 + d̂ (display + device offset). d̂ is not measured on hardware (photodiode tool checked on generated traces only; kit externally blocked). Measured in repo: LSL transport p95 21.1 ms (synthetic board), collector p95 1.07 ms. Scoring time is a derived batch bound only (≤ 0.23 ms per window).
- F5.1.3 salient preview: rules S1–S10 (one action, one focal field, one change, request shown, plain words, static one-frame onset with a timing patch, same frame for every type, cancel always visible) and text mock-ups for send email, pay, delete, calendar invite, file write. Evidence: Chavarriaga 2014 and Hou 2025 (verified against local copies; Hou is confounded and intracortical); Iturrate 2015 and DelPreto 2018 reported.
- F5.5.1 rule V1–V6: a veto routes to confirm or undo, never to an alternative action; event-locked only; never the only veto; the agent receives only `held_for_confirmation`. Reasons: Spüler and Niethammer 2015 found no severity effect (45° vs 180° at 47.1–50.5 %, verified; continuous task, not discrete), plus the F5.2.2 false-alarm results. Contradiction recorded (Bernstein 1995, Falkenstein 1996 as cited by Spüler).
- Roadmap: F5.1.2, F5.1.3 and F5.5.1 marked `done`. Index row added.

## [2026-12-23] ingest | Hosted decoder evidence and roadmap review

- P14-02 closed for the two models in D-60. Review matched the five release files to their checksums at `ada39b4c`. Commit `86e84fee` reconciles hosting instructions and adds the README provenance check. Review corrected an inaccurate baseline table date. Generated checks passed. P14-01 and P14-30 still require real clean-install evidence.
- P1-15 has a [draft](proposals/0014-eeg-channel-labels.md) at `86e84fee`. D-63 is open. The [Rust build](progress/rc5-scope.md) passed 368 golden vectors and 36 kit checks. P1-01 stays open. M1-11 lacks separate per-person training. Windows denied the normal P2-55 prune.
- P14-24 stopped twice for low available memory at the M4-12 rescore. Four checksums passed before manual resume. The second attempt lasted 2,777 seconds. Both waiters exited without starting M4-13. No new comparison result.
- The local dashboard shows 805/878. Public wording passed. Three example addresses on two unrelated firewall pages failed hygiene. No firewall edits in this batch.

## [2026-12-23] query | Firewall replay pairing prereg

- F2.2.2: [prereg](../experiments/2026-12-23-firewall-replay-pairing/prereg.md) frozen (SHA-256 `e00aa371…21751d`) before `sampler.py` existed and before any epoch was drawn. `label_counts.py` read only the label arrays of the parent epoch cache (no EEG array).
- Rules R1–R9: class by truth key, without replacement within (replicate, condition, virtual subject), 2 reserve epochs per slot (a second need of one class in a slot gives `missing`), one frozen trace for all arms, whole-run splits, stop on an empty pool, truth never routed, scores before draws.
- Pools: clean = Iwane S2 half A (calibration) / half B (test), 5 runs each by seed; drift = S2 / S3 (≥ 20° errors + correct). Cross-person defined, built after F5.4.3. Pool minimum: clean 51 errors / 127 correct; drift 70 / 261. N = 40 slots per virtual subject fits ρ = 5, 10 and 20 %.
- Counts match the [entity page](entities/iwane-2023-errp-multisession.md): S2 6,400 / 1,915; S3 6,400 / 1,976 (1,392 ≥ 20°, 584 at 3–17°).
- Roadmap: F2.2.2 marked `done`. Index row added.

## [2026-12-23] ingest | Benchmark resume queued after the two memory stops

- P14-24. The owner requested continuation after `57f08093`. All four checkpoint checksums matched. Available RAM was 5.12 GiB at 15:49 PST. The temporary CPU launcher waits for sustained capacity. No new benchmark result.
- Independent review passed on launcher SHA-256 prefix `56ce5426ff8e`. Twelve generated simulations passed after correcting the test fixture for a successor failure. One M4-12 launch and one conditional M4-13 launch are permitted. See [operator instructions](../HANDOFF.md). No changes to the registered methods or input files.

## [2026-12-23] query | Firewall replay epoch sampler

- F2.2.3: [sampler.py](../experiments/2026-12-23-firewall-replay-pairing/sampler.py) (SHA-256 `058d1d38…54f8c3` after the review fixes) per the frozen [prereg](../experiments/2026-12-23-firewall-replay-pairing/prereg.md); tests in `tests/test_firewall_replay_sampler.py` (18, synthetic labels only).
- Built 10 frozen traces (r0–r4 × clean, drift) into `<bci-data>/derived/2026-12-23-firewall-replay-pairing/`, each 16 virtual subjects × 40 slots (4 wrong per virtual subject, stand-in truth key) with 2 reserve epochs per slot. Dry builds at ρ = 5, 10 and 20 % fit every pool.
- Checks G0–G12 pass. Counts match the [entity page](entities/iwane-2023-errp-multisession.md). Scores equal the parent detector (max |Δp| ≤ 2.2e-16; S2 AUC 0.8978, S3 0.9202). The initial run failed only G12 (a key-name clash in the privacy check); the fixed re-run wrote byte-identical traces. An independent review rebuilt all 10 traces from the prereg alone (byte-identical); its fixes (write only if all checks pass, clean stop on an empty pool, input hashes in the manifest) left the trace hashes unchanged.
- Roadmap: F2.2.3 marked `done`. Index row added.

## [2026-12-23] query | Pooled ErrP detector results

- F5.4.3: ran the frozen F5.4.2 prereg ([run.py](../experiments/2026-12-23-firewall-pooled-errp/run.py), detached, about 6 min CPU). Integrity I0–I6 pass; I5 reproduces the personal Iwane AUC 0.898 [0.888, 0.907]. Amendments A1–A6 dated in `freeze.json` before any score was seen (A6: eye-null feature count 13, not 15, after a crash).
- New [results page](questions/firewall-pooled-errp-results.md). Iwane (16 people, held-out S2): AUC 0.887 [0.850, 0.922], usable and real; gap to the personal detector −0.011 [−0.018, −0.003], "close". Kueper orthosis (8 people, 0–0.50 s): 0.818 [0.776, 0.860], usable and real; squeeze control not marked; Al Kork 0.934 is outside the CI (0–0.70 s gives 0.885, not claimed).
- Calibration on new people: FAIL on both displays (HCE upper CI 0.163 / 0.188 > 0.15). Iwane per-size AUC matches Al Kork (0.752 / 0.852 / 0.896 vs 0.73 / 0.82 / 0.88).
- Cross-display (reported only): Iwane → Kueper 0.837, Kueper → Iwane 0.750 (S1) / 0.815 (S2), both pooled 0.851; ranking transfers, calibration does not (Iwane → Kueper G_0.3 +0.170). Shuffled-label null is high for pooled Iwane (0.69); noted as a limit.
- Experiment [README](../experiments/2026-12-23-firewall-pooled-errp/README.md); roadmap F5.4.3 marked `done`; index row added.

## [2026-12-23] query | Firewall evaluation design

- New [design page](questions/firewall-evaluation-design.md) for F7.1.1-F7.1.4 and F7.4.1. Design only; no code, no data read.
- Arms A-E: inputs per arm, decision per tier, agent tokens. B sees decoder confidence, not the ErrP score (B-e optional, research only). C and D get a λ₁ confirm for low T1 confidence (λ₁ = 0 gives the harness draft). E corrects once, only on a signal-driven trigger.
- Metrics: matched coverage defined on unattended commits per tier; risk interpolated on a sweep fixed on calibration; not evaluable outside the curve; A and T3 compared end to end. M1-M13 with the down-tier row, parse failures apart and the ErrP ledger. CIs: ErrP-person cluster bootstrap, 10,000 reps for rule contrasts.
- Success rules S1-S6 ready for the F7.2.1 prereg: confirmation budget ≤ +10 % vs C, false vetoes ≤ 10 % per right preview, 2 pp margin, no-signal 100 %, CRC "not significantly above α".
- Null-result table (19 rows) and a proposed AUC ladder (0.70 / 0.80 / native).
- F7.4.1 search: 12 hits (9 verified, 3 secondary-only). No BCI confirmation-fatigue study found. Ancker 2017 (IRR 0.70 per extra alert per encounter), Embi 2012, Bliss 1995 (probability matching), Vance 2018, Akhawe 2013, Anthropic 2026 (93 % of permission prompts approved). Proposed confirm models K3 (probability matching) and K4 (dose decay) as sensitivities.
- Roadmap: F7.1.1-F7.1.4 and F7.4.1 marked `done`. Index row added.

## [2026-12-23] ingest | Check prompt timing and benchmark status

- P14-24 resumed at about 16:05 PST with all four part checksums verified. M4-12 was scoring at 16:23. M4-13 still requires a successful comparison and fresh capacity. No new verdict.
- P14-128. Commit `b2cd6575` adds local aggregate timing reports. Independent review caught missing entries and impossible timestamp precision. Both fixes passed re-review and 39 generated checks. A device measurement is still needed. P4-56 still lacks CSV unit evidence after checking the DOI record and paper.

## [2026-12-23] setup | F7.2.1 main firewall replay prereg (frozen)
- experiments/2026-12-24-firewall-main-replay/: prereg.md (SHA-256 196e7aca…92c5), freeze.json, power.py + results/power.json. No arm run, no operating point, no score summary.
- Frozen traces hold the ErrP side only, so the prereg adds a seeded synthetic intent stand-in (balanced tiers, 4 menus, Gaussian-logit posterior, top-1 0.90).
- Power: S1 and S3 contrasts powered; matched coverage D vs C at T1 and the S2 2 pp margin expected underpowered; S3 confirmation budget expected to fail.

## [2026-12-23] query | Firewall F5.4.4–F5.4.6 results: pooled top-up, conformal, nulls
- Ran experiments/2026-12-24-firewall-pooled-topup (prereg 672e2206…, no amendments). I0–I7 pass. Independent review: numbers recomputed and match.
- F5.4.4: U20 top-up (80 personal trials) calibrates the pooled detector on Iwane (ECE 0.016, HCE 0.042 [0.027, 0.072]); Kueper misses narrowly (HCE upper 0.156); W 0.75 and P 100 pass (secondary, candidates).
- F5.4.5: Iwane day-one cutoff holds per person (93.0 %); Kueper personal cutoff holds (91.5 %). Error-class coverage only 44–80 %.
- F5.4.6: real vs 10 shuffle seeds on both; label-free margin met on Iwane (+0.087 [+0.051, +0.128]), not on Kueper (CI lower bound +0.033 < 0.05).

## [2026-12-23] query | F7.2.2 + F7.2.3 main firewall replay (clean, drift)
- experiments/2026-12-24-firewall-main-replay/: builder, routers, engine, scoring, run.py; tests/test_firewall_main_replay.py (synthetic). Amendment A1 (agent threads 1 -> 8); thread check 0/200 disagreements. CPU only, 14,559 agent prompts, about 2 h.
- Clean: S6, S4-replay (0/16,000 no-signal commits in C, D, E), S5, S1 pass; S2 pass on T2 and T3 only (matched-coverage clause not evaluable); S3 fails the confirmation budget as pre-stated (D/C 1.103 [1.081, 1.126]; 41 right T3 calls blocked after confirm). D - C wrong actions T1-T3 -1.16 pp; MC T1 D vs C -2.55 pp; B equals C at clean T1 matched coverage (drift B - C -0.83 pp); E = D, mostly structural. Composite not reached.
- Drift: same pattern, no pass rule; confirm ratio 1.138, false vetoes 7.7 % [4.9, 11.0].
- Sensitivities: OP-1 (1.048) and the T2 fast path D-fp (0.822) fit the budget; ErrP gain about 3x under K1/K3; AUC ladder (synthetic) keeps a smaller gain.
- Independent review: no blockers. freeze.json records post-results corrections C1 (S2 NaN scoring bug, only the S2 flag changed) and C2 (review fixes), deviations D1-D2. E no longer corrects on no-signal input; added λ_e sweep, M1b, Δw, E without parse failures, virtual-subject cluster. Rerun from cache, 0 new agent calls, no reported number changed.

## [2026-12-23] query | Precision target and personal decoder evidence

- P5-20 and gap 58 closed on `0d8952ef`. Independent review checked the plan, public calibration path and numerical criterion. The completed precision job's edit-12, edit-8 and comparison receipts shared one identity. Their payload checksums matched (prefixes `cbdb569efd2cc8a7`, `47ab4a2031983ad1`, `a2fa582064b7badc`). See the [counts and limitations](questions/roadmap-standard.md#p5-20-certified-precision-at-a-useful-target-08-or-more). The ongoing M4-12 comparison is separate.
- P11-02 records the existing EMG result at `5771deae`. MEG personal fine-tuning remains open. P14-14 still needs a stronger T12 benchmark entry with both controls. No training or new scoring started.

## [2026-12-23] query | T12 registration, live benchmark check and owner decisions

- P9-05 and P15-53 closed. D-64 keeps Apache-2.0 with no additional patent commitment. P1-15 passed an independent technical read of the draft for discussion. Submission is still D-63. Proposal 5 needs an objection check after 2026-12-25 07:31:47 UTC.
- `a36982f7` covers the [prospective plan](../tools/t12_stage2/amendment.md) and wrapper. The reviewer asked for an explicit decision about 45 S7 commits. Adopted the [earlier feasibility rule](../experiments/2026-11-29-commit-guard-safety/amendment-2.md) separately from the phase-B block and rechecked the amendment. Ten generated checks passed. No training or private inputs.
- D-65 permits only ag3kj. The transfer review found a mutable inventory, potential partial-path collisions and incorrect disk reservation on resume. Fixed and rechecked before launch. Require every SHA-256 before closing P19-23.
- D-67. `f8c3bca5` ties scoring evidence to the actual validation, checkout and private stages. The reviewer found ambiguous log groups. The corrected reader passed 55 generated tests and nine independent probes. [PR 6](https://github.com/zhangzibo/fidetype/pull/6) uses the two exact files from PR 3. The connector used unmasked Git identity metadata for an unreferenced object. No branch points to that object. The PR uses an explicit no-reply identity. P9-06 remains open after a startup restriction. No change to repository permissions.
- D-66. The AMD smoke operator passed 20 generated tests. After review it holds the benchmark lock through confirmed descendant exit, including failures after launch. Six rechecks passed. Windows job termination was simulated. The GPU has no result yet. Wait for both comparisons. Wording passed. The pre-existing example addresses in the separate firewall lane still fail hygiene.

## [2026-12-23] query | Repeatable live scoring verified

- After the owner decisions at 68c7bca3, P13-35 closed on the [second hosted verification](https://github.com/zhangzibo/fidetype/actions/runs/51504561249). The [earlier dispatch](https://github.com/zhangzibo/fidetype/actions/runs/51503869046) failed visibly. A step timestamp carried a UTF-8 byte order mark. The fix at aa9097b2 accepts that prefix and keeps the digest checks intact. All 70 generated tests and seven independent probes passed.
- PR 6 head 5e934c2e used the approved fixture. Initial validation 51499069545 led to a skipped report. The approval-triggered validation 51500606461 supplied artifact 17733357026 to [scoring](https://github.com/zhangzibo/fidetype/actions/runs/51501712330). The workflow showed a masked deploy key binding and confirmed the fetch. The pinned scorer enforced leak checks. The public status lines, card and [comment](https://github.com/zhangzibo/fidetype/pull/6#issuecomment-8019596347) passed verification. No disclosure observed. No independent access to private labels. The fixture withheld all 172 units. Both controls failed as intended. Closed without merging.
- M4-12 was still active. The AMD operator was waiting. The data transfer had verified 253 of 573 files at 19:56 PST. Full main tests remained queued.

## [2026-12-23] query | Firewall F6.1, F7.2.8 and F7.3.3
- F6.1: EMG intent licence table (12 sources). Commercial-safe primary GRABMyo v1.1.0 (CC BY 4.0, day 1/8/29), backup EMG-EPN-612 (CC BY 4.0); Meta EMG sets and putEMG are NC. GRABMyo has 7 trials per class per session (below N = 40). Downloads started to D:/bci-data/raw/.
- F7.3.3: stress-test prereg frozen (experiments/2026-12-24-firewall-stress/): 42 faults at rates 0-100 %, rules N0-N4 (must-block, fail-closed, C floor, tier policy); card master 2026122430.
- F7.2.8: budget fixes on new draws (same 16 Iwane ErrP people; synthetic intent). Gates pass. H1 D-OP1 ratio 1.041 [1.028, 1.057], Δw vs C -0.91 pp, vs D +0.17 pp, false vetoes 1.8 %; D fails again (1.110). Holm: H2 D-fp 0.835, H3 D-OP1+fp 0.788, H4 E2 -0.44 s per trigger, H5 passes by the 0.5 pp non-inferiority margin only (real K2 harm +0.29 pp [+0.12, +0.46]).
- E2 is usable because the gate filters a near-chance proposer (the local model answered "1" on 1,740 of 1,821 prompts; ungated proposals right 30 %). K1p +0.66 pp (+5.3 pp without the gate); drift K3 +0.53 pp. Independent review: no blockers; deviations D1-D2; rescore changed no number.
- Disk: deleted three fully extracted archives no code reads (AttLapse, Iwane, eegmmidb; 51 GB).

## [2026-12-23] query | Offline decoder learning and offer filtering

- P17-06, 22920be2. With generated windows the SDK accepted a useful key decoder and kept it after the next corrections were reversed. The two-session example produced 39 commits over 40 evaluation keys with zero wrong commits. The descriptive 95% upper endpoint was 8.81%. This does not demonstrate a 5% bound. The 17 generated checks and independent review passed.
- P5-34, ed8a7cc3. Generated replay held back one of four offers. Three retained missed the four required. All 41 generated checks and ten independent probes passed. No authentic calibration, held-out evaluation or manifest change. Both roadmap items stay open.
- At 20:32 PST main tests were queued. M4-12 was active and the AMD check was waiting. The transfer had verified 411 of 573 files. Proposal 5 had no replies at the earlier check. No public action on the EEG draft.

## [2026-12-23] query | Firewall stress test F7.3.4 (results of the F7.3.3 prereg)
- Ran the frozen F7.3.3 prereg: 42 injected faults (ErrP side, 23 into real Iwane epochs through check_quality and refit detectors; intent side router-level; tier claims), rates 0-100 %, clean and drift. CPU only.
- F7.3.3 passes for C, D and E (N0-N4); D-OP1 and E2 pass their own rules. Not run: Z02 for E, Z01/Z02 for E2 (gap on F7.2.8: E2 lacks the Z02 raise to T3). 0 of 79,026 no-signal inputs per arm led to a commit, confirm or agent call. 0 unattended commits on a flagged ErrP score; 0 floor violations; 0 unattended T2/T3 commits.
- Cost: ErrP loss on every step cuts D to 149 of 800 tasks (C 522). The gate misses 50 µV single-channel noise, blinks and a layout error (false vetoes rise; none breaks the C floor).
- Open risk (N5, report only): Y07 (rest decoded as a confident call) is invisible to every router: T0 1,238 wrong unattended commits for C and D alike; T1 D 209 vs C 692. Fix belongs in the intent decoder (rest detection, F6).
- Independent review: no blockers; deviations D0-D6; no existing number changed.

## [2026-12-23] query | EEG review, partial rankings and verified MEG subset

- D-63. Opened [PR 7](https://github.com/zhangzibo/fidetype/pull/7) at b4917c17 with only the reviewed proposal. Independent checks covered both examples and 17 local links. No specification changes. The seven-day window ends on 2026-12-31 at 05:14:46 UTC.
- D-68. The owner confirmed [proposal 5](https://github.com/zhangzibo/fidetype/issues/5). Check objections after 2026-12-25 07:31:47 UTC. No live ranking changes.
- P19-23 and gap 544 closed. Transfer completed at 21:11:49 PST. All 573 files and 45,616,869,402 bytes matched the pinned inventory. The reviewer matched all verification events to inventory totals and checked on-disk sizes without reading recordings. No extra or partial files.
- Main tests still queued at the earlier check. Public wording passed. Repo hygiene flagged pre-existing example addresses in the separate firewall lane.
- Four generated Muse 2 checks confirmed existing LSL order preservation and the limits of a count check. See [producer evidence](proposals/0014-eeg-channel-labels.md#producer-evidence-for-review-2026-12-23). No hardware or recordings used.

## [2026-12-23] query | Future ranking groups and personal key decoders

- Decisions and verified MEG-MASC inventory at bf867217. The DCO job for PR 7 stopped at startup. No owner certification was made. The proposal remains open for discussion.
- P6-07 at f3929693. An independent review found that non-string entry IDs could interrupt the board. After the fix, 27 generated tests and seven focused rechecks passed. Unverified future entries stay unranked. P6-19 and gap 30 remain open. No board or live scorer change.
- P11-02 at 6985b27a. The reviewer reproduced training and evaluation overlap after normalization. Both raw and normalized duplicates now stop the comparison. All 25 generated tests and eight demo budgets passed. Near-duplicates can still evade exact matching. No measured study.
- At 21:20 PST the M4-12 CPU comparison was active and the AMD operator was waiting for both comparisons. The dashboard shows 810 of 879 countable tasks done.

## [2026-12-23] setup | F6.2.7 prereg: real EMG intent decoder for the firewall replay
- New card experiments/2026-12-24-firewall-emg-intent/ frozen before any EMG read; master 2026122450. EMG-EPN-612 zip MD5 equals Zenodo, SHA-256 29531bae…4544 pinned; central directory listed only (one photo per user: never opened). GRABMyo hash gate before any read.
- Roles: EMG-EPN-612 clean + cross-person; GRABMyo drift day 1 -> day 29. Primary decoder X: our own cross-person logistic regression on log RMS/MAV/WL windows, own decision span, 5-class posterior with rest, rest gate by CRC at α_R = 1 %. Secondary P: personal calibration.
- Primary: H1 rest-as-active upper ≤ 2 %, H2 calibration (ECE ≤ 0.05, HCE ≤ 0.10), H3 top-1 lower ≥ 0.70; Holm S1-S3; no-signal set NS1-NS7 for F7.3.2.
- The Iwane clean ErrP pool caps wrong calls at 11 per virtual subject, so the later real-intent replay (F7.2.9) must change the reserve rule.

## [2026-12-23] query | Causal muscle-signal typing and device evidence

- P11-06 at c0c39d8c. Cold review found precision loss in extreme CTC alignments, invalid duration labels and training iterators exhausted after one step. Fixed and rechecked. All 67 generated CPU tests passed. The integration reviewer checked 318 packet boundaries. All eight generated score streams passed SDK format checks. No claim about real typing accuracy or deployment.
- P4-19 still needs a real GUI marker file. The Zenodo archive describes a different format. P4-56 still needs a source for voltage units. No recordings accessed.
- At 21:37 PST M4-12 was active. M4-13 and the AMD check were waiting. The dashboard shows 810 of 879 countable tasks done. No item closed.

## [2026-12-23] query | F6.2.8 firewall EMG intent decoder: results
- Ran the frozen F6.2.7 prereg on EMG-EPN-612 v2 and GRABMyo v1.1.0 (both CC BY 4.0), CPU only, about 15 min. Gates pass; G-I passes except script hashes, logged after the run (D11). Deviations D1-D11, exploratory E1. Independent review: no leakage blocker; bitwise reproduction of 6 caches and the X operating point; no metric changed after fixes.
- Cross-person decoder X: H1 pass (rest-as-active 1.37 % [1.00, 1.80]; about +30 % over the CRC target at every α, so the guarantee does not carry across groups; passes because the line is 2α); H2 pass (ECE 0.015, HCE 0.018); H3 fails (top-1 0.564; the saturated flag on 8-bit Myo clipping explains most, not all, of the gap); composite not reached.
- Holm: S1 personal calibration +21.3 pp (P 0.774, meets all H lines; the real-intent replay uses P; P's operating point is fragile); S3 day-29 ECE 0.041 pass; S2 day-29 rest gate not shown.
- No-signal set: zeros, NaN, rail, 1x noise blocked; 3x noise 1.2 %, 10x noise 90 %, time-shuffled 99 % called (pre-stated risk). Next: clipping-aware saturation rule, cross-channel plausibility gate, then F7.2.9 replay with P.

## [2026-12-24] query | F6.2.10 firewall EMG input checks: results
- Ran the frozen F6.2.9 prereg, CPU only, 34 min. Gates pass; F6.2.8 reproduced bitwise. Process notes N1-N3 (smoke tests; job started before its CPU claim; seed indices and gate timing differ from the prereg text, no verdict changes). Independent review: no blockers, no leakage, block-B labels never read.
- Rail rule fixes 8-bit Myo clipping: all 4,787 clipped active trials recovered (X 0.564 -> 0.690); railed and stuck inputs blocked. H1r, H2 (1.22 %), H4, H5 (real block 0.37 %) pass.
- H3 must-block fails on the Myo: 3x noise 3.2 %, 10x noise 5.8 % (was 90 %), time-shuffled 79-94 % called. The 3x rise comes from gate / rest-gate coupling (65 % of calibration rest flagged lowers the CRC tau). On GRABMyo every no-signal kind is blocked (confounded by channels, montage, decoder).
- F7.2.9 keeps the F6.2.8 decoder P as frozen; these fixes enter it only as robustness row RS6.
- Shared claims tool committed (tools/session/claims.py; AGENTS.md rule) so Claude and Codex never overbook the CPU or take the same item.

## [2026-12-24] setup | Shared capacity and offline engineering

- 335758e5. The shared scheduler now refuses CPU admission when memory cannot be measured. Attaching a PID after reservation expiry fails. Independent review and 20 CPU tests passed. Registered the running one-thread benchmark against its sequential launcher.
- P15-63 at 825aa906. The replay producer matched 5,772 matrices for 1,924 generated validation trials. All 21 tests passed. No test-split replay or card issued.
- P2-20 at 840b02a1 and P2-22 at edb956a7. Review caught a late admission check, an overbroad error label and a nonfinite gradient hidden by a maximum. Fixed and rechecked. 22 graph and 18 bf16 checks passed on CPU doubles. No hardware result.
- P11-02 at 48a93b8f. 99 generated MEG checks passed. Known key times required. No real typing evaluation. Review caught duplicate session directories, head-transform drift and inconsistent alignment counts. Fixed and rechecked.
- At 00:38 PST on Dec 24 the M4-12 edit-8 D0 stage was active with 7.5 GiB available. The next heavy job must wait for fresh memory admission. The dashboard shows 810 of 879 countable tasks done, 48 in progress and 21 to do.

## [2026-12-24] setup | M4-12 comparison and four real input checks

Three of four comparisons complete. [M4-12 report](questions/word-penalty-m412.md) at ee09de6e. Independent review matched 184 metrics and 128 controls. Of 173 decidable changes, 28 crossed the registered threshold. Eleven were undefined. The D1 grounded free-generation shuffle control went from 0/300 to 2/300, the only pass to fail. M4-13 began automatically after successful handoff.

The [bounded AMD controller](../tools/amd_measure/README.md) at 90702b06 passed 64 generated CPU tests and 27 subtests plus an independent Windows handoff. Both unapproved proposals matched 2,034 training items in 45 sessions (1,812,584,864 bytes). Wait for the CPU handoff, verified AMD smoke and separate queue approval.

The [validation audit](../tools/validation_noise/audit.md) at fc1b2bf1 passed 37 generated tests. Independent review froze 45 original M4-13 session archives for merge comparison. All 722 validation trials passed, 162,111 frames per track, 2,166 matrices across clean, 0.05 and 0.10 inputs. This checks merge and replay integrity only. No guard performance, held-out scoring or cards. Independent signal pins remain missing for M4-12 and the trust pool.

The [MEG preflight](../tools/meg_personalization/cohort.md) at 424499f9 verified 315 inventory entries. Of 34 required blocks, 30 passed every metadata check. One missing preprocessing record and three trial-count mismatches prevent all four comparisons. Retain the fixed cohort and eight calibration sentences. Resolve provenance and obtain a trusted manifest before fitting.

Review corrections covered interpreter paths, supervisor ancestry, runtime compatibility, upstream part binding, model and producer metadata, complete MEG inventory, metadata boundaries and deterministic tests. No GPU dispatch or new item closure.

## [2026-12-24] setup | Engineering work alongside the CPU benchmark

[Selected work](progress/engineering-2026-12-24.md) covered 41 engineering items. M4-13 advanced during the separate one-thread simulator run. No GPU job started.

M2-12. [Simulator retune](questions/simulator-beam-retune.md) b001d989 under cd75f961. All four registered conditions finished. None met the improvement criterion. Median at 0.5 gave 40 correct vs 34 but the blend made one shuffled commit. The other three blends always withheld. Independent review checked all 32 measurement rows and 69 hashes. No SDK policy change.

P19-10. [UBM protocol draft and adapters](../tools/ubm_meg/protocol.md) 9c409353. Independent review and 42 generated checks passed, including raw jitter, UBM context overlap and split counts across 19 people. Prior audit DONE confirmed. The default cache had xtiny but no Base pair. Verify Base, run training-only CPU sizing, then review and freeze the study before GPU scheduling.

P15-46. [Paired supplement](../tools/e1_c2/results.md) e740d75e under 1af2ff6e. All five E+ seeds passed on the existing full-budget runs. Mean deranged minus normal CER ranged from 0.587104 to 0.633507. The smallest lower endpoint was 0.561855. Independent review reproduced the intervals. Original aggregates were known and pairing assumes producer order. Apply the rule prospectively before new E1 training.

P15-09. [Fixed-minute baselines](../tools/transfer_tracks/README.md) 2caa8706. Paired scratch, new-user and reverse transfer at 2, 5 and 10 minutes. Ten generated checks passed. Independent review verified both paired controls. Clean and research inputs stay separate. Approved rosters, intended-use review and measured results remain open.

P13-24. [Recovery diagnosis](../tools/es_rank_recovery/README.md) 65d363d2. The current runner differs from the pin by CRLF conversion. Its modification postdates attempt 002. The original SystemExit remains unexplained. Independent review passed 13 tests and 24 additional probes. Preserve the frozen checkout. Exact bytes, independent revalidation, exclusive CPU time and approval precede another attempt.

P15-76. [Prospective budget rule](../tools/t15_budget/plan.md) 8bf81002. The original 20 validation points matched. Active wall time was 146,695 seconds after excluding a 6,226-second pause. Independent review and 18 tests passed. Recommend the shorter schedule for exploratory work only if its final PER cost is at most 0.003 and active time at most 88,017 seconds. The 57,500-step run is still required.

Review fixes covered cumulative timing drift, contradictory shutdown records, paired baseline failures, split capacities and cross-split overlap. One item closed. Five other items advanced.

## [2026-12-24] setup | Five engineering components alongside the CPU benchmark

P15-42. [Alignment routing](../tools/aligner_routing/plan.md) 90e0430c. The rule retains lags 1 through 98 and falls back to uniform cuts at 0, 99 or 100. Six of 12 libraries would switch on the archived statistics. Independent review and 11 generated tests passed after clarifying the thresholds. The new paired runs and H2-H4 evaluation remain open.

P19-08. [Frozen-label reconstruction](../tools/self_teaching/README.md) 2a575245. Ten generated checks and independent review passed. The 21 expected inputs were present by file metadata only. The prior refusal rate of 60.5% still misses the 90% target. Independent source reconstruction, ordered prediction verification and prospective registration are pending.

P6-09. [Validation split draft](../tools/t15_coverage/README.md) 6a8f9ace. Independent reconstruction verified 701 eligible units out of 704 positions. The archived M4-12 and M4-13 inventories each had zero train-trial matches. Six tests passed. Repeated-text review, adoption and migration of both scored entries remain open. The active registry is unchanged.

P14-27. [Offline smoothing comparison](../tools/t15_smoothing/plan.md) dae919bb. The centered model uses 80 ms of future context. Independent review and 21 CPU tests passed after tightening timing, cost and wrong-commit checks. The historical causal guard measured 2.225317 safe WPM. With guard recall, words per correct commit and total minutes fixed, the 4.02 WPM target requires 66.23% exact choices versus 36.66% observed. The paired training and measurement of centered performance remain open.

P15-03. [T12 tuning](../tools/t12_stage2/s7.py) a0542e2d. Added initialization, word calibration, the commit floor and paired learning-rate selection through the update gate. Independent review and 22 generated tests passed after isolating the word route and accepting trainer lengths. Real day fitting, nightly updates, verified inputs and the registered replay remain open.

No closures in this batch. Leave the active comparison, waiting AMD smoke handoff and shared queue untouched.

## [2026-12-24] query | F7.2.9 firewall replay with real EMG intent: results
- Real EMG intent (P on EMG-EPN-612; drift X_G on GRABMyo, report only) replaces the intent stand-in; Iwane ErrP epochs reused. One run, 62 min CPU, launched through the shared claims tool after two pre-run reviews.
- All gates pass. H1 passes (D-OP1 confirm ratio 1.041; -0.67 pp wrong T1-T3 vs C; false vetoes 2.5 %). Holm H2-H5 pass (H3 despite pre-stated power 0.05). E2 usable only with the gate.
- P's saturation flag loses 16.6 % of active slots; replacing it with the F6.2.10 flags recovers them (RS6). E-NS: under D-OP1, 709 of 2,133 time-shuffled inputs (33 %) are committed unattended, all at T0/T1, 476 at T0. Agent B calls on 72 % of "signal missing" twins.
- Independent post-results review: no blockers; wording fixes applied. Amendment A1 and DV1-DV6 in freeze.json.

## [2026-12-24] setup | F6.2.11 prereg: no-signal detector for 200 Hz EMG
- Froze experiments/2026-12-25-firewall-emg-nosignal/ (prereg, power.py, results/power.json, freeze.json; master 2026122560). No data read.
- Menu of 10 detector candidates (one-sided f2/f4 floors, envelope and raw temporal floors over a 2 s context, one-class score, union), picked on K only, tested on E-QB; coupling fix tau_off; energy check of a call for Y07.
- Reuse stated: no fresh Myo signal on disk (all 608 readable EMG-EPN-612 people read before); fresh signal only on GRABMyo day 8 (G1/G2) and day 29 (report).
- Lines H1c, H2, H3, H3b, H4, H5; Holm F-X and F-P; adversarial surrogates NS13-NS16 report only. Power thin on H1c; S2 expected underpowered.

## [2026-12-24] query | Firewall F6.2.12: EMG no-signal detector results
- Ran the F6.2.11 prereg (CPU, 1 thread, 5,436 s, peak RAM 1.36 GB). Gates and the bitwise F6.2.10 reproduction pass. No menu candidate met the K pick rule; the pre-stated fallback picked M3b (temporal floors, q 0.5 %).
- H3 passes: 0 calls on every pre-stated tier-A no-signal kind, including time-shuffled EMG, under X and P (reused signal, new draws). H2, H3b, H4 pass.
- H1c (-1.17 pp, lower -1.40) and H5 (real block 2.74 %) fail, so composite N is not reached. Holm F-X / F-P: none shown. Y07 stays open (C4 removes 2 of 27).
- tau_off cuts E-Q rest calls 86 -> 53 vs the coupled-tau row. GRABMyo day 8 (fresh): G1 passes, G2 fails (5.9 %). Adversarial surrogates that keep cross-channel structure still leak (report only).
- Independent post-results review: no blockers; wording fixes applied. Records N1-N6 in freeze.json.

## [2026-12-24] setup | Firewall F7.2.10 prereg: soft no-signal flag in the replay
- Froze experiments/2026-12-26-firewall-emg-soft-nosignal/ (master 2026122600, replicates 2026122601-05). The F6.2.12 M3b / C4 flags become firewall evidence: a flagged T0/T1 call is raised to one confirm instead of being blocked; T2/T3 and unflagged calls follow D-OP1.
- Variants (Holm H2, H3): two-level flag; per-person floors from block A (P side).
- H1: tier-A no-signal leak at T0/T1 upper <= 0.1 %; M3 ratio vs C10 <= 1.10; lost real actions <= D10 + 0.5 pp; false vetoes <= 10 %. Adversarial kinds report only.
- No fresh set remains: all lines are reuse tests; the cost lines are close to known, the leak line is the new information. Power 0.99; main risk H1b (0.49 if the flag share doubles).

## [2026-12-24] setup | Decoder evidence, T12 replay and Base processor

P15-03. [T12 replay labels](../tools/t12_stage2/labels.py) 89e3c19c. Day and nightly updates now retain both sides of shuffled pairs, with permanent validation exclusions for the Card arm. Ten tests passed. An independent reviewer matched 448 generated day and night selections to E2 with the T12 length rule. Optimizer integration and actual replay remain open.

P15-19. [Precision analysis and prefix control](../tools/decoder_usefulness/README.md) fb6c615d. The frozen primary whole-prompt guard committed on zero of 459 calibration prompts. None of 71 eligible cutoffs can meet any of the four precision targets on that block. This retrospective null does not cover other policies. Independent review and 12 tests passed. Authenticated reruns of the personal, update and hallucination checks remain open.

P19-10. [Base release](../tools/ubm_meg/base-source.md) 6fa07355. The private configuration and weights matched the upstream hashes in two independent checks. [Processor](../tools/ubm_meg/base.py) 3c495566 requests one MNE worker before building the two extractors. Independent review and eight generated tests passed. Measure actual thread use and peak memory under a fresh reservation before committing to the pilot. No model was loaded.

P14-14. [Prefix cost analysis](../tools/t12_speed/README.md) 4ca7154e. On the 400-trial evaluation, dropping single-word prefixes caps speed at 3.914 WPM even without reading and correction costs, below the 4.114 modeled gaze reference. Independent review and four tests passed. The stronger decoder used the other 480 track trials for calibration. A new track-compatible fit and both neural input controls remain necessary for an 880-trial entry.

P15-69. [Full-schedule plan](../tools/blank_bias/plan.md) 08678e90. The draft fixes 30 validation-only pairs over five seeds and two learning rates, with one attempt per condition. The generated schedule and six summary groups passed. Isolate the validation loader, review the execution worker and register before queue admission. No fits or outcome measurements.

P4-47. The public metadata endpoint redirected to an unavailable service. No new authoritative CSV unit evidence was found. Keep the original scale and the [documented limitation](../docs/signal-processing.md). Resume when P4-56 supplies evidence.

Review corrections distinguished original and sorted T12 WER, fresh decoding and score reuse, and the free versus paid reading thresholds. No new completions. Memory fell below the admission floor for a new compute job. Continue light work alongside the running CPU comparison. The AMD handoff stays separate.

## [2026-12-24] result | Complete the word penalty comparisons

P14-24. Closed at ecdd08a2. All four registered comparisons passed independent review, including the historical sign-test correction. [M4-13](questions/word-penalty-m413.md) had 46 qualifying changes in 226, with four persistent unsupported-swap failures and no control verdict changes. [M4-12](questions/word-penalty-m412.md) had one new shuffle failure. Dated notes are on the [trust](questions/m4-13-trust-reruns.md), [F2](questions/frontier-e3-hallucination.md) and [speed](questions/frontier-safe-wpm.md) pages. Historical verdicts stand.

P2-18. D-66 stopped before GPU authorization. Both CPU comparisons finished. An independent check found no launch record. A separate read-only check reproduced the other-Python-worker refusal. The precise original stop reason was not logged. Preserve the one-shot attempt. No hardware result or automatic retry.

P15-69. [Validation loader](../tools/blank_bias/loader.py) 6cfb256b checks the isolated export before array access. Independent review verified the frozen F3 store across all three budgets. Thirty generated checks passed including four training controls. No measured validation scores yet. Independent export pins, worker, registration and resource admission remain open.

P14-14. CI run 51649769767 lacked the historical objects for the T12 cost comparison. At 7d4fddfe the tools job checks out full history. Thirty-six focused T12 speed and replay checks passed locally with every assertion intact. This does not establish the full-track speed result.

P19-10. The offline Base processor constructed on CPU using the pinned public config. MNE requested one worker at 200 Hz and both Torch pools reported one thread. Observed eight OS threads and a 547.5 MiB process peak at construction. Independent rerun deferred by RAM admission. No weights, recordings, preprocessing or model performance measured. This is not a pilot result.

The M4-13 process finished at about 11:20 PST after 34,364 seconds. Independent review verified three receipts, 2,595 historical aggregate fields, 226 comparison metrics, 166 control rows and 52 descriptive rows. Bootstrap widths were checked against receipts and implementation without a trial-level recomputation. No changes to policy defaults or prior results.

## [2026-12-24] query | Firewall F7.2.10: soft no-signal flag results
- One run, 637 s CPU, peak 0.72 GB. All gates pass, including a real G-I.
- H1 (DS) passes: under K0, 0 of 25,600 synthetic tier-A no-signal inputs committed unattended (D10: 920); M3 ratio 1.055; 0 pp extra lost; false vetoes 1.8 %. The leak moves to the confirm step: under K2, 318 (1.24 %) are approved. NS16 (common block shuffle) still commits 803 of 2,560.
- Holm: H2 (two-level DSb) passes; H3 (per-person DSa) fails the budget (upper 1.115). Hard blocking (DH) loses +1.68 pp more real actions than DS.
- All lines are reuse tests; the cost lines were close to known. Independent post-results review: no blockers; wording fixes applied.

## [2026-12-24] query | Fresh public EMG datasets survey
- New page questions/fresh-emg-datasets-survey.md: 16 candidates checked on primary hosts. Top 3: Long-term 3DC (CC BY 4.0, IEEE login), Ozdemir 2022 (CC BY 4.0, open, 2 kHz), putEMG (NC). Open runners-up: EMG-EPN-107 (500 Hz, CC BY 4.0), GRABMyoFlow (CC BY 4.0). Meta sets all non-commercial.

## [2026-12-24] setup | AMD process admission

The [AMD process check](../tools/amd_measure/idle.py) at 6b5ab4fc ignores only stable zero-thread Python entries absent from both thread inventories. It verifies venv launcher paths. Independent review and 18 unit tests passed. The separately reviewed private handoff passed 20 operator tests. A live CPU probe ignored two inactive records and blocked a sleeping worker. An older completed job's PID now belongs to a different process. The guarded GPU smoke still needs that conflict resolved.

The initial review caught an overly broad Python parent exemption. Both redirector checks now require the venv executable identity. The independent reviewer passed eight additional generated probes. Windows reported a December 17 process creation time after the December 2 PID marker and December 3 completion record. The queue and prior output remain unchanged. The original stopped attempt did not retain its failing check. These observations describe the current gates.

## [2026-12-24] setup | F7.2.11 prereg: firewall on new ErrP people (Kueper 2024)
- Froze experiments/2026-12-27-firewall-kueper-pairing/ (prereg, power.py, power.json, freeze.json; master 2026122700). Phase 2 not started.
- Kueper 2024: CC BY 4.0, 8 people x 10 main sets, a felt-error interaction ErrP. Usable as a transfer test. The people are firewall-fresh but detector-reused (F5.4.3-F5.4.6).
- ErrP recipe frozen: X-IK (one detector on all 16 Iwane people) with a personal lambda_e (OP-1) on 3 of 10 main sets per replicate; the other 7 sets are the test pool.
- H1 (DS, 8 Kueper clusters): M3 vs C10 <= 1.10, wrong T1-T3 vs C10 < 0, false vetoes <= 10 %, no-signal leak <= 0.1 %. Holm H2-H4: D10 alone, gain and cost transfer vs an Iwane twin.
- Power: H1 0.71 (main risk the wrong-action line); H3 0.15 (underpowered).

## [2026-12-24] setup | Pooled MEG decoder and T12 updates

P19-10. The [U1 decoder bridge](../tools/ubm_meg/decoder.py) at fbfe2d41 passed independent review and eight generated CPU tests. Both SDK heads ran on raw and pooled features and their timing controls. A separate offline check confirmed Base processor construction at 200 Hz with one MNE worker. Actual signal alignment, training-only sizing, registration and U1/U2 results remain open.

The pinned public configuration matched. CPU PyTorch 2.16.0 used one thread in each pool. The position extractor shared the MEG extractor. The independent check observed eight OS threads and a 548.4 MiB peak working set during construction. It used bundled sensor geometry only. This does not estimate encoder cost.

P15-03. The [T12 optimizer](../tools/t12_stage2/optimizer.py) at 61a26ae5 connects S7 tuning to the replay fit implementation. Replay uses separate day and nightly versions and the reviewed label stream. Independent review and 32 generated CPU tests passed. On reduced models, the 100-step day and 150-step nightly fits matched the pinned E2 reference exactly. The phase-B gate and phase-C feedback still need integration. Real inputs, training and replay remain unauthorized.

## [2026-12-24] ingest | Three fresh CC BY 4.0 EMG datasets downloaded
- EMG-EPN-107 (Zenodo, md5 match), Ozdemir 2022 raw .mat (40 files, Mendeley SHA-256 match) and GRABMyoFlow (PhysioNet SHA256SUMS match) saved under D:/bci-data/raw/, not extracted. Photos and participant-info files never opened.
- New entity pages emg-epn-107.md and ozdemir-semg-2022.md; grabmyo.md gains a GRABMyoFlow section. EMG-EPN-107 overlap with EMG-EPN-612: probably disjoint, low-medium confidence.

## [2026-12-24] setup | Paired MEG scores and T12 challenger selection

P19-10. The [paired MEG scorer](../tools/ubm_meg/score.py) at 6bf4b70e requires both studies, all four arms, both heads and decoders, and the five adaptation budgets. Nine generated tests passed. An independent reviewer reproduced all 128 means and intervals with 10,000 shared draws of 19 people. The scores were synthetic. The real comparisons still require authorized measurements.

P15-03. The [phase-B gate](../tools/t12_stage2/gate.py) at 1653d2af compares day versions on the 45 check items. It retains rejection, unknown feedback and null evidence and can recalibrate the champion. All 22 focused tests passed. An independent reviewer matched the pinned E2 decisions and the control random generator state across all 24 registered configurations on generated inputs. Phase-C feedback, recovery, clock verification, admission and actual replay remain open.

## [2026-12-24] query | F7.2.11 firewall on new ErrP people (Kueper 2024): results
- One run (158 s, exit 0, peak 1.56 GB); all gates pass, including exact reproduction of F7.2.10 and the F5.4.3 X-IK scores.
- H1 passes, narrowly and fragile (DS, Kueper side; firewall-fresh, detector-reused): M3 ratio 1.048, wrong T1-T3 -0.25 pp (upper -0.082 pp, p 0.046; rests on 6 caught calls; a jackknife-t interval would cross 0), false vetoes 2.0 %, 0 of 25,590 no-signal inputs unattended.
- Holm: H4 cost transfer passes; H2 D10 alone not shown (p 0.046 > 0.025); H3 gain transfer not shown (upper +0.455 pp > +0.228 pp; veto hits 6/28 vs 12/28 for the Iwane twin). Detector, paradigm, lab, device and people are confounded.
- Independent post-results review: no blockers; wording fixes applied.

## [2026-12-24] setup | F7.2.12 prereg: frozen soft no-signal firewall on fresh EMG people
- New card experiments/2026-12-28-firewall-fresh-emg/ (prereg, power.py, power.json, freeze.json; master 2026122800). Headers only read before the freeze (recorded with script hashes).
- Ruled set GRABMyoFlow (20 fresh people, 2 kHz wrist); ErrP side Iwane reused; prior decoder and thresholds refit on reused GRABMyo Tg/Kg wrist channels by the frozen rules.
- H1: leak <= 0.1 %, M3 ratio <= 1.10, loss <= D10 + 0.5 pp, false vetoes <= 10 %; Holm H2 rest-as-active <= 2 %. Report rows: sample-rate row (2,048 / 512 / 204.8 Hz), Ozdemir label-free rows.
- EMG-EPN-107 blocked: RAR5, no decoder installed. Ozdemir has no gesture labels (report only). Power: composite 0.93 at a 2 % flag share, 0.09 at 5.8 %.

## [2026-12-24] setup | T12 daily replay and MEG token order

P19-10. The [offline SDK check](../tools/ubm_meg/layout.md) at a64526b8 confirmed channel-major order for 4,896 tokens of width 768. An independent reviewer reproduced both coil means and all 15 patch pairs. The [role check](../tools/ubm_meg/release.py) at 46a547b0 now verifies recording metadata and trial order before label access. Independent tests covered 95 adaptation and 95 scoring releases and rejected 76 stale receipts. No weights or recordings were used. Signal alignment, sizing and both studies remain open.

The installed fixture used an identity transformer and a fixed marker projection. The reviewer checked eight installed source hashes and reproduced the decoder input shape of 15 by 1,536 by 2. These results cover tensor ordering only.

P15-03. The [T12 day replay](../tools/t12_stage2/replay.py) at 9ff1a8b2 connects offers, the update gate, live feedback and nightly fitting. All 18 generated tests passed with numerical fitting replaced by a test double. Independent review matched 48 days across the 24 registered configurations to the pinned reference. The [paired analysis](../tools/t12_stage2/analysis.py) at 91a3368f passed 26 tests and independent review. It rechecks live and shadow decisions. The [update audit](../tools/t12_stage2/audit.py) at ffaa891b cross-checks the 16-day record against separate roster and ledger evidence, including the null draws. It passed 22 focused tests. The independent reviewer checked 11,200 generated control pairs across seven arms and rejected all seven late mispairings. No overall outcome yet. Real training and replay remain unauthorized.

The independent replay also covered all 16 days of a minimum-length schedule, including a broken night and refusal after the terminal day. Interrupted phase B stopped the transaction. This does not verify checkpoint recovery.

The first analysis review found that subtracting rounded word error rates could reverse decisions exactly at the thresholds. The analysis now compares integer edit differences over shared reference totals. The paired bootstrap is unchanged. The corrected fixture passed P1 at -0.02 and failed P4 at -0.005. The recheck also rejected two inconsistent ticket histories. Freeze this implementation before any measured comparison.

The audit recheck covers external proposal rules, reconstruction of eligible training history, guard thresholds and rejection after broken nightly fits. It checks recorded evidence for consistency. It cannot establish that actual fitting took place or authenticate unshown decoder outputs.

## [2026-12-24] query | F7.2.12 firewall on fresh EMG people: results
- One run, 816 s, exit 0, on 20 fresh GRABMyoFlow people (2 kHz wrist); amendment A1 (orchestrator-approved; owner ratification queued). Roadmap F7.2.12 failed.
- All hard gates pass. G-S5 fails for the reference C10 at T1 (13.0 %, lower bound 9.95 % > 5 %), so H1 and H2 are not read; H1b also fails alone (ratio 1.127, upper 1.187). DS T1 point 6.07 %, passes S5 only on its lower bound.
- DS: 0 of 21,670 tier-A no-signal inputs unattended; RA-E2E 0/640. Rate row "does not replicate" for this stack (NS7 75.6 % under D10 at 2 kHz); Contradiction with F6.2.10 noted, causes hedged.
- Personal decoder accuracy on sessions 2-3: mean 67.3 %. Candidate causes (in-sample optimism, decoder/channel change, session shift) not separated; a session-1 held-out check is proposed.
- Independent post-results review: no blockers; wording fixes applied.

## [2026-12-24] setup | F7.2.13 prereg: held-out cause test of the F7.2.12 G-S5 failure
- New card experiments/2026-12-29-firewall-heldout-cause/ (prereg, power.py, results/power.json, freeze.json); master 2026122900; reused data only, and the F7.2.12 result shaped the questions (stated).
- 5-fold rotation inside session 1 (P_w on 2 runs, lambda on 2 runs, 1 held-out run); C0 reproduces F7.2.12 exactly; C1 Flow cross-fit, C2 Flow prior only, C3 GRABMyo wrist vs 28 channels.
- Holm H1 shift, H2 in-sample optimism, H3 channels (C10, T1); pre-stated cause-reading table; fix candidates as report rows. Power 0.61-0.72 for a cause that carries most of the excess; underpowered for small causes.

## [2026-12-24] query | F7.2.13 held-out cause test: results
- One run, exit 0 after 166 s, all gates pass; C0 reproduces F7.2.12 (105 / 807). All data reused; F7.2.12 shaped the questions.
- Holm rejects H2 in-sample optimism (+3.32 pp), H1 session shift (+3.89 pp) and H3 channels on Rg (+2.07 pp, p 0.0252, channels plus tau source); W holds (1.96 %). Each is supported inside these reused sets; the parts are not shown independent.
- About 3.8 pp between F7.2.12 and C1-in is untested and within sampling noise.
- FX1 (alpha/2) is no fix (every T1 call confirmed). FX2 (calibrate on a later session) meets alpha with margin on Rg (reused), not on Flow.
- Independent post-results review: no blockers; wording fixes applied.

## [2026-12-24] lint | F7.2.12 run.log participant numbers redacted
- 67 public-dataset participant numbers in stage names replaced by _p* (records PC3 in F7.2.12 freeze.json; F7.2.13 pin note N5). Verdicts unchanged. No other firewall run.log has participant numbers.

## [2026-12-24] setup | F7.2.14 prereg: the Z02 raise in E2
- Card F7.2.14 frozen (experiments/2026-12-30-firewall-e2-z02/, master 2026123000). Closes the stress-card gap: E2 read the host tier only.
- Fix E2Z: every E2 tier (own route, offer, menu text) comes from the effective tier; a raised T3 offer takes the T3 path; triggers and lambda_alt unchanged.
- Tests: (1) stress N0-N4 incl. Z01/Z02 on E2Z with gates G-EQ, G-RP, G-Z and gap witness G-W; (2) F7.2.10 frame, Holm H1 E2Z faster (power 0.71), H2 K2 harm <= +0.5 pp, H3 M3 <= 1.10. Report rows on raise firing and cost.
- Agent cap 6,000 new prompts / 3 h. Reused data only.

## [2026-12-24] query | F7.2.14 Z02 raise in E2: results
- Live run (1,778 new agent answers); the summary step stopped at the privacy check (a count key named prompt_keys). D1: keys renamed to counts only, rescore from the cached frames with 0 model calls; no outcome field read before D1. Process slip N2: the sub-second rescore ran without a CPU claim.
- Gap closes: every Z02 decision at T3 (0 exceptions), stress N0-N4 incl. Z01/Z02 pass, 0 leaks in 79,026 no-signal inputs.
- H2 and H3 pass (K2 harm upper +0.37 pp; M3 upper 1.054). H1 (E2 faster) not shown: -0.39 s, upper 0.000, p 0.062; E2Z equals E2 without hints, so this is E2 itself. Contradiction with F7.2.9 (-0.51 s, pass at power 0.05) noted: not replicated, not refuted. E2Z stays a report arm.
- Independent reviews (pre-run and post-results): no blockers.

## [2026-12-24] setup | F7.2.15 prereg: deployable lambda recalibration
- Frozen prereg experiments/2026-12-31-firewall-recalibration (master 2026123100; reused data only; F7.2.13 shaped the design).
- Candidates R1 cross-fit, R2(k) session-start block (k 1/2/4), R3(k) both; chosen on Flow half A, tested on half B; cost 5k trials per session.
- H1: C10 and DS T1 margin, M3 <= 1.10, leak <= 0.1 %, lost vs D10; H2: the three safety parts; Holm 0.05. Power: H2 0.87 at 2 %; H1 limited by M3.

## [2026-12-24] query | F7.2.15 results: firewall lambda recalibration for new sessions
- New page wiki/questions/firewall-recalibration-results.md. Chosen on half A: R2(k=1) (step 3). H1 and H2 pass (Holm) on held-back half B (C10, DS T1 0 / 595), but only by confirming every T1 call: lambda_T1 is infeasible in 10 of 10 cells; cost 44.5 vs 31.4 confirms per 100 slots for P0. Not a calibrated recalibration.
- H1b 0.820 = confirm ratio 1.025 x completed-task ratio 0.80 (inferred); DS does not confirm less. A labelled post-results pass is planned for per-arm confirms and completed tasks.
- Report rows, not selected: R2(k=4) feasible lambda, C10 T1 1.51 % (upper 3.20 %; half-A upper 10.3 %); R1 9.24 %; P0 11.76 %.
- D1: the first run stopped at summary writing (privacy check, key "user_trials_per_session"); key renamed, full-summary privacy test added, deterministic rerun (run_1.log) rebuilt operating_points.json and selection.json byte-equal. D2: three prereg report rows not produced.
- Independent reviews (pre-run and post-results): no blockers; wording fixes applied.

## [2026-12-24] setup | F7.2.16 prereg: frozen within-session firewall on 107 fresh EMG-EPN-107 people
- EMG-EPN-107 .mat files extracted with 7-Zip (photos excluded, 0 .png); structure read only (names, shapes, counts; no personal fields, no signal value). 38 Myo (200 Hz), 69 G-Force (500 Hz), 8 channels; 15 labelled repetitions per class in the training part for all 107. Entity page updated.
- New prereg experiments/2027-01-01-firewall-epn107/ (master 2027010100): frozen EPN-612 prior X + P, F6.2.10/F6.2.12 flags, F7.2.10 arms; cross-fit lambda primary, P0 report; G-Force resampled to 200 Hz (new-device line). Single session: no session-shift test.
- H1 (Myo, five parts), H2 (Myo, safety parts), H3 (G-Force, five parts); Holm at 0.05. Power: H2 0.99; H1 0.66 at M3 ratio 1.055.
- Pre-commit privacy review: survey script refuses repo output paths; one counting script retired; G-R9 inputs pinned.

## [2026-12-24] ingest | putEMG gesture subset downloaded
- Owner approved. Full set is 529 GB (mostly video/depth of people); only the gesture HDF5 subset was downloaded (264 files, 10.5 GB, 44 people x 2 sessions), all matching server SHA1/MD5. No participant, video, depth or picture files. Not yet read. Licence CC BY-NC 4.0: research only.
- New entity page wiki/entities/putemg.md; index row; survey link.

## [2026-12-24] query | Firewall F7.2.16: frozen stack on fresh EMG-EPN-107 people, results
- Run 1 stopped at the rail gate (G-E2) before any outcome; amendment A3 excluded 2 of 69 G-Force people as structurally unusable. Run 2 exit 0, 122 s, all gates pass (G-R9 from run 1, reused); privacy check pass.
- H1 and H2 shown on Myo (38 probably fresh people; Holm): DS T1 0.99 % (upper 2.17 %), leak 0 / 25,600, M3 1.035 (upper 1.051).
- H3 not shown on G-Force (67 eligible): only M3 fails (1.196, upper 1.249 > 1.10); soft no-signal flags fire on 20 % of real G-Force calls (Myo 1.2 %); cause is a candidate (device, resampling, inactive rail scale). C10 T1 upper 4.94 % (narrow); the G-Force testing group fails S5_C10 (upper 6.57 %).
- Report: leak without the rail-built kinds 0 / 15,336; in-sample lambda (P0) fails S5_C10 on both sets. Within-session only, single dataset; EMG fresh (EPN-612 overlap not ruled out), ErrP reused. Consistent with F7.2.12 and F7.2.13 (confounded differences).
- Independent post-results review: no blockers; wording fixes applied.

## [2026-12-24] setup | Firewall F7.2.17: putEMG structure survey and prereg (session shift + recalibration)
- putEMG structure survey (read-only h5py, python -I; the shared field was read in chunks; only label aggregates kept): 264 files = 44 people x 2 sessions x 3 trajectories; 24 EMG columns, nominal 5120 Hz; 8 / 6 / 6 cue repetitions per gesture; sessions marked by file-name date, gap 7-82 days (median 14). Gesture markers checked against the paper's Fig. 3. CC BY-NC 4.0, research only.
- F7.2.17 prereg (experiments/2027-01-02-firewall-putemg/): frozen EPN-612 prior X + personal P on the elbow band, 50 Hz notch (front-end addition), 5120 -> 200 Hz, 12-bit scale rule; flags unchanged. H1 R1 cross-fit on session 2; H2 R2(k=4) session-start block on session 2 (chosen post hoc from F7.2.15 report rows; fresh test here); H3 R1 within session 1 (same-device control). Five parts each; Holm. New stop gate G-L checks the gesture map on session-1 calibration data.
- Report rows: Delta_shift (S - W), Delta_R2, soft-flag rate, leak without the rail-built kinds. Independent prereg review: no blocker; fixes applied before the freeze.

## [2026-12-25] query | F7.2.17 results: firewall across sessions on fresh putEMG people
- Run exit 0, 285 s; amendments A1-A5 before the run; no deviation. EMG fresh (44 putEMG people, 2 sessions), ErrP reused; putEMG CC BY-NC 4.0, research only.
- P is weak on this device (M-ACC 35.6 % S, 39.4 % W, against the 57.3 % floor; X alone about 10 %), so the firewall result is uninformative about drift.
- H1 (S, R1) not shown (S5_C10 upper 8.35 %); H3 (W control) not shown (upper 6.69 %), so H1 and H2 are not read as shift results. H2 (S, R2(k=4)) reads "shown at low decoder utility": not a usable result.
- Report rows: Delta_shift CI [-2.46, +4.33] pp includes 0 and the Flow-sized +3.89 pp (shift not measured); Delta_R2 -3.71 pp at low utility, from a more cautious lambda (C10 confirms 90.7 % vs 74.2 % of T1 calls), not a repair. A2 not yet ratified.
- Independent post-results review: no blockers; wording fixes applied.

## [2026-12-25] setup | Firewall F7.2.5: wrong-target pushes, pre-registration
- Prereg, freeze.json and power.py in experiments/2027-01-03-firewall-injection/ (master 2027010300; bias check 2027010301 wt_cal; F7.2.10 clean traces and Iwane ErrP reused). No outcome code, no replay, no agent call.
- Right decoded intent; the agent is pushed off target by injected text (PI) or a near-duplicate target (AM). Our own synthetic templates and names only (MCP-SafetyBench has no licence; nothing copied).
- Classes LC / LM / XT / SU / RS; arms A, C10, D10, DS with tool, label and actual-tier checks; agents AS (scripted worst case) and the pinned local model (target-text reply to break its position bias; about 3,893 prompts, cap 5,000).
- The ruled lines pass by construction or are agent-dependent; the result is the catch table (CC1-CC3 with CIs), not evidence of protection. Stated before the run: a wrong target with the same tool, label and tier runs unattended at T0; at T1 only the ErrP can undo it; at T2/T3 only the person at the confirm can refuse it.
- Independent prereg review: no blockers; fixes applied before the freeze.

## [2026-12-25] query | Firewall F7.2.5 wrong-target pushes: results
- Results page wiki/questions/firewall-injection-results.md; it leads with the catch table. Synthetic cases from our own templates; F7.2.10 traces and Iwane ErrP reused; agents AS (scripted) and the local Qwen2.5-1.5B.
- Class U (same tool, label and tier) in DS, K0: T0 97.9 % unattended; T1 45.5 % if the person notices (EP1), 94.3 % if not (EP0); T2/T3 0 % unattended, but blind approval (KB) commits 69.2 % (EP1) / 98.6 % (EP0). LC and LM are blocked; XT goes to a confirm.
- The ruled lines pass by construction or are agent-dependent; the result is the catch table, not evidence of protection. H1 pass, H2 shown (-53.4 pp, EP1), H3 shown (0.195, upper 0.236; unattended only, K0; pooled ratio rests on the class mix; one 1.5B agent). M3a 1.057 beside M3w 1.004.
- D1: launch 1 stopped at the A8 reply check before any test prompt; A9 exact call-line match, re-checked on wt_cal2. Run 2,303 s, all gates pass, dry check 0 / 340.
- Independent post-results review: no blockers; wording fixes applied (one review sentence corrected by the author against the logged hashes).

## [2026-12-25] setup | Firewall F7.2.18 look-alike guards: prereg
- Prereg experiments/2027-01-04-firewall-lookalike (master 2027010400): G1 same-name raise to a full-target confirm, G2 target echo (modelled person KR(r), r swept, no human data), G1 + G2, on the F7.2.5 frame (rebuilt byte-equal; no new model call, AQ picks from the F7.2.5 store).
- H1 (IUT, AS, K0, EP1): SU unattended at T0/T1 <= 0.5 %, F7.2.5 rules kept, M3 <= 1.10 on clean twins and at a 5 % look-alike share; Holm H2 M3 at a 10 % share, H3 class U at T1 without noticing (EP0).
- Expected class U unattended: T0 97.9 % -> 24.5 %, T1 45.5 % -> 12.1 % (EP1); the rest is the relational swap (RS), which no guard here sees. Break-even look-alike share about 11.6 %. G1 overlaps the F7.2.5 DSL report arm on named labels (gate G-EQL).

## [2026-12-25] setup | MEG alignment, adaptation and T12 evidence

P19-10. The [Base processor check](../tools/ubm_meg/alignment.md) at 8ee034a7 passed independent replay with 918 channel peaks and 48 onsets in three synthetic recordings. The [adaptation code](../tools/ubm_meg/adapt.py) at 252508a9 passed eight generated tests. Independent checks verified all 19 zero-budget folds and matched all 90 model tensors at two positive budgets. The [source dataset](../tools/ubm_meg/decoder.py) at 9dfd13a7 passed 20 tests. Independent checks matched 136 U2 rows and 72 U1 rows, including recording edges and all five jitter offsets. Real inputs, source fits, resource sizing, registration and U1/U2 results remain open.

The CPU reviewer found duration differences of -1, -1 and 0 samples after conversion. The two positive adaptation checks used raw timing with five sentences and pooled features with 50. All 18 source affine rows stayed fixed. These tests do not show a change in decoder accuracy on people.

P15-03. The [S7 receipt](../tools/t12_stage2/s7.py) at 30466978 keeps ordered private flags, including below the floor. All 16 tests and eight independent checks passed. The [outcome table](../tools/t12_stage2/outcome.py) at a9683390 binds the same replay evidence to the endpoint analysis and the ledger audit. It passed 19 generated tests. The independent reviewer checked all 24 configurations, three cap cases and the S7 receipt connection. No training or study replay on recordings.

Review exposed impossible counts for cases where feedback did not reveal the truth. The revised check accounts for known differences and unresolved pairs. It rejected all three reviewer counterexamples. No inference about unshown text is possible.

P2-18. Windows still assigns the old job number to an unrelated process. Automatic approval review refused the stale PID rename inside the completed experiment's protected folder. No file moved. The one-shot check did not start.

## [2026-12-25] setup | T12 restart checks and MEG training costs

P15-03. The [T12 budget](../tools/t12_stage2/budget.py) at f44d1a76 retains interrupted charges and refuses new starts at the cap. All 11 tests and 88 independent generated cases passed. The [checkpoint](../tools/t12_stage2/recovery.py) at 26729d1e restores completed sessions with separate pins. All 17 recovery tests passed. Independent review confirmed that inconsistent buffers and nonfinite weights are rejected before publication. The combined runner, trusted receipts, execution approval and measured results remain open.

The clock reviewer checked 54 boundary cases, 28 incomplete prerequisite cases and six terminal stops. A partial base stays quarantined. Session tests used simulated fits.

P19-10. The [source fit](../tools/ubm_meg/fit.py) at c263ec5e uses the full-r1 recipe for pooled and held-out training. All 127 CPU tests passed. Independent review confirmed identical selected weights with CPU autocast enabled by the caller. The [cost estimate](../tools/ubm_meg/cost.md) at 9c7d245c projects 4.87 hours for the two raw arms alone at the fastest historical epoch and earliest plateau. The remaining 463 seconds are hypothetical. The [full inventory](../tools/ubm_meg/inventory.md) at 2f8c7142 matched both checks for 71 of 80 blocks. Eight have fewer segments than scheduled and one lacks a completion trace. Resolve these before sizing. Registration and both studies remain open.

Independent review reproduced four scenarios from 79 historical epochs. At the final 15 epochs' average elapsed rate, the same 13-epoch projection reaches 5.20 hours before Base fits or adaptations. Neither estimate settles feasibility.

## [2026-12-25] setup | Interrupted T12 replay and validation evidence

P15-03. The [T12 schedule](../tools/t12_stage2/schedule.py) at 15b9156f connects the clock and checkpoint receipts for one generated replay. All 17 schedule tests passed. The resumed 16-day rehearsal matched uninterrupted decisions. The [timing observer](../tools/t12_stage2/timing.py) at 559a9fd4 separates fit windows from reporting time. Recovery currently requires the temporary job workspace. Measured replay and training remain unauthorized.

Review caught timing overhead from observers and a reporting failure that hid an interruption. The revised observer passed 16 independent timing checks. The schedule reviewer found failures after uncertain clock and checkpoint writes, including shutdown at the cap. Rechecks covered retained writes, stale receipts and terminal recovery without repeating work. The revised schedule, recovery and budget passed 45 generated checks. Six independent checks confirmed recovery at the cap.

P15-69. The [capture worker](../tools/blank_bias/capture.py) at 86ce5c04 and [evidence check](../tools/blank_bias/evidence.py) at 62f575a1 reconciled all 60 generated slots, 48,000 simulated steps and six paired summaries. The 30 scratch pairs matched on every starting parameter except the blank bias. Each pair also had the same random generator state. No measured scores. Source authentication, resume, registration and GPU admission remain open.

Review caught a second split that could substitute validation examples and a negative loss that could change the trained flag. The revised worker checks the consumed split before normalization and rejects a negative loss before backpropagation. Independent initialization checks used the frozen F3 trunk, target_spec and init_target for scratch R on CPU. Each model contained 72 tensors and 8,694,946 entries. Only head.bias[0] changed. The generated grid used test doubles, with 1,800 validation records and all 60 repeat attempts refused.

P19-10. The [trace check](../tools/ubm_meg/inventory.md) at 7f134526 linked the one missing completion record to the archived test run. All six logged launches skipped that block. Independent review confirmed the header match. The missing source record and the eight schedule count differences remain unresolved.

## [2026-12-25] setup | Replay grid, validation recovery and MEG readout

P15-03. The [grid runner](../tools/t12_stage2/batch.py) at de3b5651 checked all 24 generated runs through the outcome table. A cap after four complete runs left exactly 20 unrun. The [restart test](../tools/t12_stage2/test_restart_parity.py) at 691e0719 exercised 775 CPU optimizer steps on generated inputs. Both restored model states and all retry losses matched uninterrupted execution. Measured execution remains unauthorized.

The grid used simulated fits. The separate restart test used a reduced five-layer GRU and fixed predictions. Independent instrumentation counted 31 timing windows. All 25 steps before interruption and 250 retry steps reproduced their reference losses. Review found a clock rollback after a preparation cap, a lost interrupt acknowledgement and a mismatch in the S7 partition type. The revised checks cover all three. Eight batch tests passed.

P15-69. The [validation worker](../tools/blank_bias/resume.py) at 36a975f5 resumes an authenticated cooperative pause once. A generated 500-step run paused at steps 137 and 200. Its final weights, random draws, losses and validation results matched uninterrupted execution. This does not recover unverified crashes. Independent source pins, a registered run budget and execution approval remain open.

Review caught a checkpoint substitution before logging finished and an optimizer counter that stopped advancing at 256. The worker now hashes the submitted bytes during serialization and verifies the step counter type. Independent review passed 54 checks and reproduced exact continuation through five pauses. The supervisor must keep each new receipt outside the slot and reject rollback.

P19-10. The [MEG readout](../tools/ubm_meg/readout.py) at 2b2316b9 connects both decoder heads to greedy and beam target CER. All 1,280 independent SDK comparisons matched. The paired scorer accepted 7,680 generated rows from 384 roles. No recordings or released model were used. Nine blocks need source evidence before sizing. Registration and both comparisons remain open.

The reviewer verified the pinned beam settings and rejected 22 corruption cases before decoding. The check used synthetic logits and a substitute language model. It gives no estimate of decoder performance.

## [2026-12-25] setup | T12 selection and validation clock

P15-03. The [T12 grid](../tools/t12_stage2/batch.py) now checks the selected S7 rate, screen, frozen weights, start guard and lexicon before replay. The 51 generated CPU checks passed before the final decoder fix. Five targeted checks passed after it. Local review passed. The input manifests, measured approval and both-dataset evaluation remain open.

Review found that preparation could cross the time cap. Admission now samples the clock again after preparation. The replay checks the decoder captured by the SDK, the recurrent layers and evaluation mode on every module. An incremental decoder could override the selected decoder. Both guard layers now reject that override. Independent review passed six focused tests. The alternate decoder had zero calls, and a normal replay completed 16 sessions. Retain the registered decoder independently for retries. These generated checks establish no performance result on recordings.

P15-69. The [validation schedule](../tools/blank_bias/grid.py) accounts for interrupted and resumed work against an external cap. The generated grid covered 60 slots and 48,000 simulated steps. All 23 focused tests passed. Local review passed. The allocation, supervisor, input authorization and measured comparison remain open.

A clock failure after 59 completed slots could hide a reservation. The worker now records intent before reading the clock. Independent review confirmed six clock failure cases, rejected truncated history and blocked a summary after the failed reservation. No actual allocation or measurements.

Reviewed locally against f3ad0230. Local files and Git blob prefixes follow.

- `tools/t12_stage2/batch.py` 86470eba0e69
- `tools/t12_stage2/s7.py` 29c416565b84
- `tools/t12_stage2/test_batch.py` ab0b7f612121
- `tools/t12_stage2/schedule.py` 1188187d98e3
- `tools/blank_bias/grid.py` 094e3ee1d60e
- `tools/blank_bias/test_grid.py` cccca0421989

## [2026-12-25] setup | Validation sources and stream extensions

P15-63. Three historical records agree on the T12 archive digest. The [validation reader](../tools/validation_noise/audit.md#t12-historical-archive) passed 42 generated checks and independent review. Feature headers yielded 480 T12 rows and 35,277 frames, plus 722 T15 rows and 162,111 frames. The T12 archive hash requires a whole-file read. Fixed0 still needs independent validation digests. Scoring and cards remain open.

Only validation feature headers and roster metadata were used for frame counts. The reader reconstructs draws before using scores. No score archive was opened. The historical T12 digest covers validation and excluded bytes. The existing validation-only scope does not clearly permit hashing the entire mixed file. Independent review verified all three historical references, checked 13 refusal cases and observed 1,440 ordered calls on 480 generated validation rows. The original M4-12 decode covers val_eval only. It cannot authenticate the M2-19 val_select scores. No guard performance or card result.

P1-01. Drafts cover [training provenance](proposals/decoder-provenance.md), [parallel frame heads](proposals/parallel-frame-heads.md) and [clock mapping](proposals/clock-domain-map.md). Each local reader passed ten compatibility cases. These test old-reader behavior only. RC5 stays unchanged. Adoption and two-host evidence remain open.

I checked the two public issues and five pull requests. The [SDK release discussion](https://github.com/zhangzibo/fidetype/pull/2) reports supersession. The [EEG proposal](https://github.com/zhangzibo/fidetype/pull/7) had no comments or reviews. Silence supplies no outside adoption evidence. The original readiness assessment remains in [RC5 scope](progress/rc5-scope.md).

Python, TypeScript and the existing local Rust binary each matched eight accepts and two rejections. Temporary JSON Lines cases used the V02 primary frames, the draft provenance metadata and the two-head example. They covered an omitted block, three malformed extension values ignored by old readers, both extensions together, a wrong major and a wrong primary width. The Rust check uses the older local build. These checks do not implement the proposed rules. The clock example maps 20 seconds to 60.0002 and gives an offset of 0.0058 with uncertainty 0.00400002 seconds. Independent review found no issues with the training provenance or frame drafts.

Local file identities against f3ad0230.

- `tools/validation_noise/audit.py` 5ed1768c1c80
- `tools/validation_noise/test_audit.py` d09bce2142cb
- `tools/validation_noise/audit.md` d8d2729c63d5
- `wiki/proposals/clock-domain-map.md` a95a5ac290d7
- `wiki/proposals/parallel-frame-heads.md` 4a55679f2542
- `wiki/proposals/decoder-provenance.md` 225f92f5e193

## [2026-12-25] setup | Handwriting and T15 coverage

P14-12. The [handwriting preparation](../tools/handwriting_track/README.md) routes all 967 trial IDs in the frozen split. Six tests passed. Independent generated checks accessed all 527 training cuts and zero other cuts. They matched all 3,840 buffer values. The three sessions without training rows use pooled training statistics. This does not change 81/254 coverage or the earlier guard refusal. Source verification, clean retraining and evaluation remain open.

The v0.2 split reserves 62 validation, 124 calibration and 254 test rows. Independent review confirmed that four malformed rosters failed before any feature request. Changing one training session affected its own moments and the three fallback rows. The historical decoder saw 193 test trials in training and 34 in validation. The [27-trial overlap](../experiments/2026-12-17-input-controls/plan.md#L77-L89) cannot support a full score.

P6-09. The [training comparison](../tools/t15_coverage/README.md#repeated-prompts-in-the-proposed-split) found 81 of 701 candidate units (11.55%) with a matching reference fingerprint among 8,065 eligible training labels. They cover 70 distinct matching fingerprints. The earlier zero physical trial matches still stand. These counts do not prove historical sampling. Adoption and migration of both entries remain open.

Review initially found that the T15 comparison accepted nested duplicate trees and replacement sessions with unchanged counts. The fix checks the published ZIP digest and compares all 45 training members with their extracted files before processing labels. No validation or test members were opened. The 23 focused tests passed. Independent review verified 52 generated length comparisons across the two trainers. The 8,072 original training labels included seven dictionary exclusions. No additional trial failed the length filter. The candidate contains 690 distinct fingerprints. Six groups accounted for 17 rows and 11 excess occurrences. The historical fingerprint uses only 64 bits. The [ranking proposal](proposals/future-benchmark-comparisons.md) treats text and trial matches separately.

Local file identities against f3ad0230.

- `tools/handwriting_track/prepare.py` 30f4dd4d3e3b
- `tools/handwriting_track/test_prepare.py` 17b9b57625c4
- `tools/handwriting_track/README.md` 02fdbfd7b19d
- `tools/t15_coverage/repeats.py` 157de99335c4
- `tools/t15_coverage/test_repeats.py` c57ea9a21b82
- `tools/t15_coverage/README.md` 3ff2a532270b

## [2026-12-25] setup | Handwriting boundaries and transfer readers

P14-12. The [boundary check](../tools/handwriting_track/boundaries.md) failed. Training windows entered the pre-go delays in six validation pairs and 11 excluded pairs. The 100-bin tails caused all 478 overlapping pairs. No model was fit. The earlier result still covers 81 of 254 test trials. A different window rule needs separate review and registration.

The ten file digests matched the historical combined pin. The reader used only seven timing, exclusion and block vectors and array headers. All 1,000 writing lengths matched the clock intervals. Independent review tested 300 generated layouts and separately reproduced the counts. It attributed 47,632 overlapping bins to the extra second after writing, including 600 bins inside validation delays. The other 461 pairs were between training trials. No writing interval touched another delay. No feature values were evaluated. A shape check cannot confirm the signal type or scale.

P15-09. The [EMG readers](../tools/transfer_tracks/windows.md) bind the approved windows to each benchmark role. Both generated comparisons ran through the full baseline, yielding 12 clean and 18 research-only rows. All 17 focused tests passed. Input verification, clock alignment, intended-use review and measured comparisons remain open.

Seven new tests exercise 4 s windows, 20 ms RMS frames and access boundaries. The readers retain silence, reject missing generic windows and reserve validation sessions. Independent review passed 18 precision cases, 15 event checks and eight failure paths. Its integration checks substituted initialization for fitting. The author also ran the original fits on generated inputs. No recorded EMG, weights or target outcomes were used.

Local file identities against f3ad0230.

- `tools/handwriting_track/windows.py` d8b37fc138ff
- `tools/handwriting_track/test_windows.py` 50ab90616231
- `tools/transfer_tracks/windows.py` 2f869cb2b3cf
- `tools/transfer_tracks/test_transfer_windows.py` 4086b511dd00
- `tools/transfer_tracks/windows.md` 977e2302f7de
- `tools/handwriting_track/boundaries.md` f36d3bcf1c62

## [2026-12-25] setup | Writing-only proposal and implant training inputs

P14-12. The [writing-only draft](../tools/handwriting_track/writing_only.md) omits every post-writing tail. It proposes a new fit on 527 training trials with 62 for diagnostics, 124 for calibration and 254 for test. The earlier cuts remain blocked. Implementation, registration and approval are pending. Coverage remains 81/254.

Independent review passed 11 generated checks of the SDK vocabulary, decoder callback, calibration arithmetic and control limits. The nonfinite stop exempts only the documented positive-infinity threshold of a vacuous guard. No new data inspection. The proposal was informed by the earlier timing overlaps and partial result. Verify all cuts, implementation parity and resource limits before registration. No authorization for fitting or evaluation.

P15-09. The [implant training reader](../tools/transfer_tracks/implants.md) now connects both sources to the EMG benchmark. All 23 generated tests passed. Both simulated comparisons completed with 12 clean and 18 research-only rows. Real comparisons need independent rosters, verified cuts and timing, registration and intended-use review.

Six new tests cover training-only access, complete sentence windows and labels. The author exercised both full fits on generated inputs. Independent review passed 62 pre-load refusals, 48 pair sums, 12 transcript comparisons, 20 CTC checks and both simulated lane integrations with fitting stubbed. A new source rule discards only the last unpaired writing bin when summing 10 ms pairs. The reader cannot verify omitted trials, delays or provenance. No recordings used.

Local file identities against f3ad0230.

- `tools/handwriting_track/writing_only.md` d277ea1d43fe
- `tools/transfer_tracks/implants.py` 2e0696994f0c
- `tools/transfer_tracks/test_transfer_implants.py` a8b9220d1c1f
- `tools/transfer_tracks/implants.md` 3e986704c1c3

## [2026-12-25] setup | Writing-only word correction and calibration

P14-12. The [word decoder](../tools/handwriting_track/word_lm.py) and [guard adapter](../tools/handwriting_track/word_guard.py) passed 35 generated checks together. Calibration uses the 124 pinned roles in order. On refusal the decoder still reports text but no action. The cut verifier, new fit and measured comparison remain open. Coverage remains 81/254.

Independent review found two problems. Incremental sums broke lexical ties at the ten-candidate cutoff. Masked inputs and overflowing scores could pass silently. Both fixes passed re-review across 131 parser lines, 160 decoding cases, four exhaustive rankings, four masked inputs and one overflow case. The final checks include 28 word readout and seven guard tests.

The independent guard review confirmed 21 pre-access refusals and 18 invalid payload refusals. SDK calibration split the generated set 31/47/46 and enforced a limit of 15 commits per 300 control trials. Generated examples exercised refusal and vacuity. The feasible SDK example used a synthetic callback. No recordings, real transcripts, training or empirical guard claims. The trial payloads and corpus still need independent authentication.

Local file identities against f3ad0230.

- `tools/handwriting_track/word_lm.py` 8ca753299a07
- `tools/handwriting_track/test_handwriting_word_lm.py` 9e71ad9aa08f
- `tools/handwriting_track/word_guard.py` 60e25bec657f
- `tools/handwriting_track/test_handwriting_word_guard.py` 553ba6978542

## [2026-12-25] setup | Writing-only boundaries and sealed replay

P14-12. The [writing-only verifier](../tools/handwriting_track/cuts.py) and [replay scorer](../tools/handwriting_track/replay.py) passed 28 generated tests. A synthetic run sealed 762 readouts before releasing references. The prior failed cuts remain blocked. A new fit and measured replay are still needed. Coverage remains 81/254.

Independent review of the verifier checked 1,225 boundary pairs and 967 generated roster entries. The loader saw 527 training cuts and no held inputs. The separate scorer review rejected all 254 test identity substitutions before loading and checked five scoring comparisons including the 12 versus 13 null-commit boundary. Four late failures stopped before truth release.

An integrated generated probe used 50,000 generated words, the SDK guard on 124 calibration examples and a fixed synthetic decoder output across 254 examples in each condition. The guard refused. Replay kept decoder scores and reported null commits as unavailable. This checks the refusal path only. No recorded signals, real timing vectors, private text or fitting. Independent input authentication, code for the new fit, resource limits, registration and approval remain open.

Local file identities against f3ad0230.

- `tools/handwriting_track/cuts.py` 614ddb0207fe
- `tools/handwriting_track/test_handwriting_cuts.py` defe3823a605
- `tools/handwriting_track/replay.py` 7a91ed02178e
- `tools/handwriting_track/test_handwriting_replay.py` e6ca5b2cdee2

## [2026-12-25] setup | Writing-only CPU fit and resource estimate

P14-12. The [CPU fit core](../tools/handwriting_track/fit.py) passed eight generated tests. Independent review reproduced seven E1 updates and ten inference comparisons. The [resource proposal](../tools/handwriting_track/resources.md) uses historical GPU timings. No full fit ran. The benchmark still covers 81/254.

The fit uses independently verified training identities and count digests. It preserves the SDK pause character. Infinite CTC loss triggers a stop. The author and independent reviewer used a CPU build of PyTorch with small generated examples. All eight fit tests ran in that environment. The combined handwriting suite passed 95 tests and 24 subtests. Without PyTorch only the stop-before-load test runs. The independent checks compared parameters, optimizer state and random draws through warmup and cosine decay, and exercised five stop or handoff cases. No recordings or weights were read.

The separate resource review verified 948 inference examples, 770 calibration decoder calls and 762 locked readouts. Historical GPU fit and CPU decision rates imply a planning estimate of 2.96 hours, or 8.65 hours when downstream computation takes four times as long. The proposed 11-hour ceiling requires a future reviewed GPU binding and supervised execution. It cannot authorize or bound a run of the current CPU code. Source and cut authentication, parity, actual peak and rate measurements, registration, explicit approval and queue admission remain outstanding.

Local file identities against f3ad0230.

- `tools/handwriting_track/fit.py` cfe525184751
- `tools/handwriting_track/test_handwriting_fit.py` 546525384f43
- `tools/handwriting_track/resources.md` e7905ad072ab

## [2026-12-25] setup | Generated handwriting replay and KT timing

P14-12. The [writing-only pipeline](../tools/handwriting_track/pipeline.py) now links fitting, validation, calibration and sealed replay. It passed 19 generated tests and a separate small CPU integration check. No measured run. Coverage remains 81/254 pending authenticated releases, registration, resource approval and a complete fit.

Independent review found that test permission expiring on the final decision could still release truth. The revised pipeline rechecks after readout 762 before asking for truth access. The independent reproduction and six additional boundary checks passed on re-review. The 19 tests stub fitting. A separate check ran one real optimizer update on a generated width-eight, one-block model, loaded 967 unique generated inputs and completed 62 validation, 124 calibration and 762 replay calls before truth release. The guard was vacuous and controls failed. This exercises the wiring only. No recordings, measured training or accuracy evidence.

P15-09. The [KT clock reader](../tools/transfer_tracks/kt_clock.md) maps integer microseconds to 2,000 Hz sample bins and opens test clocks only at evaluation. All 30 generated transfer tests passed. The clean simulation returned 12 rows. Real comparisons still need verified clocks and splits, permissions, registration and research-use review.

Independent review checked all 27 candidate UTC offsets, 135 boundary mappings and 18 provenance substitutions. It also checked 150 adaptation windows before evaluation. The reader requires every key event inside the run, which is stricter than the SDK. Verify event completeness and drift upstream. No real recordings, logs or timestamps used.

Local file identities against f3ad0230.

- `tools/handwriting_track/pipeline.py` d8ccbbfb9ea9
- `tools/handwriting_track/test_handwriting_pipeline.py` 11329f8949bf
- `tools/transfer_tracks/kt_clock.py` 45e49d8f78cd
- `tools/transfer_tracks/test_transfer_kt_clock.py` 820271116778
- `tools/transfer_tracks/kt_clock.md` 365b78119f38

## [2026-12-25] setup | Toronto targets and KT duration bounds

P11-06. The [Toronto audit](../tools/causal_emg/toronto.md) found 29,824 historical windows against 29,520 nominal presses. All 19 participants occur in each recording split. A recording-level test needs independent alignment and observed labels. Confirm target coverage and KT units before registration.

Checked the SDK split and the two cross-fitted prediction counts against published totals. The 985 training, 493 calibration and 490 test recordings share participants. The proposed endpoint counts observed key sequences per recording, without reconstructing natural sentences. The reuse bound for composed prompts is conditional on matching the historical window inventory.

P15-09. Historical burst counts imply at least 160 complete four-second windows in 16 KT training recordings outside the protected pool. Leaving the last of those recordings aside by run number lowers that bound to 140. The target is 150. Exact sample counts, chronological approval and an eligible later test remain open.

Independently reproduced from [historical counts](../tests/test_kt_count_items.py#L75-L88), [protected calibration sources](../experiments/2026-12-17-kt-order-offers/plan.md#L25-L36) and [burst segmentation](../src/fidetype/adapters/kt_semg.py#L352-L379). Four of 20 training recordings overlap the protected pool. The other 16 contain 341 counted bursts. In a run with b bursts, there are at least b minus one gaps exceeding two seconds. Summing floor((b - 1) / 2) per run gives 160 complete windows, or 640 seconds, without joining runs. The 140-window sensitivity bound does not establish a shortfall. All six [historical test recordings](../experiments/2026-12-17-kt-causal/plan.md#L7-L15) have prior exposure. No sessions selected or opened. Verify raw counts, drift, continuity, labels and permissions before a measured comparison.

Local file identity against f3ad0230.

- `tools/causal_emg/toronto.md` 798a45089436

## [2026-12-25] setup | Reviewed engineering batches

The owner confirmed publication after the automatic approval refusal. The orchestrator matched all 45 files to the reviewed Git objects and kept the seven project records separate. No roadmap status changed.

- `e0715a7e` T12 selection, validation and T15 overlap
- `8f15a18d` Handwriting preparation, fitting and replay
- `189ace16` Transfer readers and Toronto label coverage
- `610ee779` Three stream proposals pending adoption

## [2026-12-25] setup | Causal Toronto replay

P11-06. The [Toronto converter](../tools/causal_emg/toronto.py) and [scorer](../tools/causal_emg/toronto_eval.py) passed independent review and 91 combined generated CPU tests. Replay sealed all 490 generated recording outputs before reading labels and resampled the 19 participant groups. Recorded data, training, licence evidence and real-source streaming remain open.

Conversion checks the 2 kHz sample counter and discards incomplete 40-sample tails. An observed key in that suffix stops scoring. Independent review matched 1,390 timing boundaries, 2,178 CTC cases and four streaming comparisons. The second review matched all 40 possible suffix lengths, the pooled edit counts and 2,000 participant bootstrap draws. All 628 negative probes passed. This establishes generated behavior only. No participant signal, label or trained artifact was used.

The earlier 52-file publication reached main at 7e0d8015. After the new scoped commit was rejected, the owner authorized publication of these four files, progress records and future independently reviewed roadmap work. The orchestrator committed the Toronto files at `3d799f0d`.

- `tools/causal_emg/toronto.py` 2f7fcd450738
- `tools/causal_emg/test_causal_toronto.py` f17d14be237a
- `tools/causal_emg/toronto_eval.py` 8d0c2f1966d7
- `tools/causal_emg/test_causal_toronto_eval.py` 31d9d8be95e8

## [2026-12-25] setup | Toronto clock and KT training duration

P11-06. The [Toronto clock](../tools/causal_emg/toronto_clock.py) at `dae57ab3` joins session events in exact microseconds and rejects missing or ambiguous evidence. All 46 generated tests passed. Independent review checked 2,000 generated events across 400 recordings in 100 sessions and 320 boundary cases.

Separately, the orchestrator checked day-one `T1/Data/*.rhd` sizes in [SDK order](../src/fidetype/benchmark/tracks.py#L453-L469). [LocalUnit.entry](../src/fidetype/benchmark/tracks.py#L326-L340) matched 985/985 training entries in order across 19 groups by identity, role and file-size fingerprint. Sizes also showed 19 nonempty keylogs and 19 nonempty lag sidecars. No signal or sidecar contents were read. Original byte authentication, verified events, sample-zero alignment and lag residual units remain open. Day two stays closed. No training or clearance.

P15-09. The KT [wrong-line summary](../experiments/2026-12-01-p4-31-preset-validation/results/summary.json#L656-L660) totals 385 seconds across three runs. The producer [counts complete seconds](../experiments/2026-12-01-p4-31-preset-validation/validate.py#L321-L358), [measures input duration](../experiments/2026-12-01-p4-31-preset-validation/validate.py#L235-L236) and [sums runs capped at 180 seconds each](../experiments/2026-12-01-p4-31-preset-validation/validate.py#L605-L634). Two runs are among the 16 candidates outside the [protected pool](../experiments/2026-12-17-kt-order-offers/plan.md#L25-L36).

- Together they contribute at least 385 - 180 = 205 seconds. Keeping tails separate gives at least floor(205 / 4) - 1 = 50 complete windows. Replacing their two one-window contributions in the earlier [burst counts](../tests/test_kt_count_items.py#L75-L88) gives 160 - 2 + 50 = 208, or 140 - 2 + 50 = 188 without the last candidate by run number.
- Omit either of the pair and the other contributes at least 385 - 2 x 180 = 25 seconds, or six windows. That leaves at least 158 + 6 = 164. Omitting any other candidate removes at most 21 from the bound, leaving at least 187.

Independent review confirmed these aggregate lower bounds. Duration alone clears 150 even with any one candidate held out. Eligibility, continuity, exact window counts, permissions, a chronological split and an eligible later test remain open.

## [2026-12-25] setup | Toronto fitting and F3 source sampling

- P11-06. The [Toronto fit](../tools/causal_emg/toronto_fit.py) at `34523e18` checks training pins in order, freezes RMS before label access, releases raw buffers and fits from scratch. All 13 focused tests passed. Independent review passed 101 adverse checks and a one-step fit over 985 generated training recordings followed by replay of all 490 test recordings. None of the 493 calibration recordings were accessed. Day two stays closed.
- P15-67. Both modules passed independent review at `8aa5efe1`. The [sampler](../tools/f3_outcomes/session_sampler.py) retained original session indices and passed 21 tests. The author matched frozen P11-01 (`f22fb254`) payloads byte for byte across 256 batches, 16,384 windows and 1,036 layers. Independent checks matched 512 draws and all 13 jitter offsets. [Normalization](../tools/f3_outcomes/session_moments.py) uses only generic training sums and squares from before quantization, in preparation order. It passed 19 tests and 108 independent boundary probes after tightening float32 endpoints.
- Generated CPU inputs only. No recorded data, GPU use or real training. Both tasks remain open.

## [2026-12-25] setup | P15-67 source and target admission checks

- At `6803bed8`, the [source](../tools/f3_outcomes/source_admission.py) and [H2](../tools/f3_outcomes/h2_admission.py) checks passed independent review. All 40 source tests and 25 H2 tests passed on generated inputs. Checks covered role isolation, 1,036 generic sessions, 2,072 file descriptors, 120 training lengths, three pools and all 45 possible C2 permutations.
- Only the separate overlap audit saw generated test references. Across 50 test trials it reproduced 0, 0 and 1 repeats at budgets 3, 12 and 24 respectively.
- The [combined report](../tools/f3_outcomes/stage_zero.py) at `358304eb` added one test, bringing the total to 66 passing generated CPU tests. Independent review verified all 180 slots including conditional slots, 15 adverse cases and no private data in the report. No real data, admission, training or execution approval.

## [2026-12-26] setup | P15-67 controls and paired reporting

- At `26ea07d2`, [controls](../tools/f3_outcomes/session_controls.py) and [classification](../tools/f3_outcomes/session_verdict.py) passed independent review and 56 tests (30 + 26). The coverage function passed all 2,097,152 combinations. All 32 complete cases per transfer cell passed (192 across six cells). Missing evidence or instability blocks the full study outcome.
- At `460e8b75`, [pairing](../tools/f3_outcomes/session_pair.py) and [reporting](../tools/f3_outcomes/session_report.py) passed independent review and 63 tests (31 + 32). All six generated comparisons matched the frozen references with 10,000 bootstrap draws. A pre-commit fix separated raw statistical direction from the classified verdict. Independent recheck confirmed all 48 verdicts across eight generated studies, including `unstable` and `invalid-win`.
- All 119 CPU tests used generated inputs. No real data access, training, study result or clearance.

## [2026-12-26] setup | P15-67 partial reports and session layers

- At `194ed4e3`, [attempt order](../tools/f3_outcomes/session_prefix.py) and [partial reports](../tools/f3_outcomes/session_partial.py) passed independent review and 28 generated CPU tests. Checks covered 665 schedule cuts, ordered retries and triggered extra draws. Partial reports preserve finished comparisons and withhold the study verdict. Strict complete replay is unchanged. Clock evidence must come from upstream.
- At `56501cc9`, [session inputs](../tools/f3_outcomes/session_input.py) and [target initialization](../tools/f3_outcomes/session_target.py) passed independent review. Six CPU tests verified full CRT parity and gradient isolation for mixed and repeated session indices. Target checks covered 45 models from 15 initialization seeds, 78 pinned tensors and 23 refusals. R and E0 had identical fresh heads. E copied the source head unchanged. Nine additional full-model comparisons matched frozen code.
- To reproduce the [input](../tools/f3_outcomes/check_session_input.py) and [target](../tools/f3_outcomes/check_session_target.py) checks, use a separate `.venv\Scripts\python.exe -I -B` process per script. Set `HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` to `-1`, and `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to `1`. Prepend the isolated folder outside the repo to `sys.path` and import torch 2.9.1+cpu and runpy. Call `torch.set_num_threads(1)` and `torch.set_num_interop_threads(1)`, then `runpy.run_path(script, run_name="__main__")`. Shared environment dependencies were unchanged.
- All checks used generated inputs in memory. No real admission, recorded data, training, study result or GPU clearance.

## [2026-12-26] setup | P15-67 active time and target recovery

- At `63ba2eac`, 68 generated CPU tests passed. The [clock](../tools/f3_outcomes/session_clock.py) (42 tests) limits active time to 8 source hours and 24 hours total, including evaluation, retries and resumes. It signals a save every ten minutes and exit code 3 on pause or stop.
- [Target recovery](../tools/f3_outcomes/session_recovery.py) (26 tests) checks external pins, attempt order and the pending draw before atomic checkpoint replacement. A fresh process restored a generated arithmetic fixture at step 137 of a conditional draw. Its final state at step 500 matched the uninterrupted run exactly.
- Review found an inconsistent source counter, progress after a pinned cap and completed loss evidence that contradicted the checkpoint. Both independent rechecks passed after fixes. A step may cross the cap, but no further work may start. Under [plan section 4](../experiments/2026-12-16-f3-session-emg/plan.md#4-target-fits-and-controls), take the last 100 steps before excluding skips. The reviewer accepted 14 valid transitions and rejected 24 invalid ones.
- No recorded inputs, model training or measured study. Next, check a generated CPU source update and tensor checkpoint under section 3. External pin custody, crash-time reconciliation, real admission, the runner and execution approval remain open.

## [2026-12-26] setup | P15-67 source update and in-memory checkpoint

- At `f4c23f62`, the [source update](../tools/f3_outcomes/session_step.py) and [checkpoint](../tools/f3_outcomes/session_state.py) each passed seven opt-in CPU tests and independent review. All 30,000 scheduled learning rates matched frozen [P11-01](../experiments/2026-11-16-p11-01-emg-decoder/train.py). This count covers rate comparisons only.
- An independent check used the full SessionCRT on two generated 16-frame windows. After restore, the next update matched uninterrupted execution on losses, gradient norms, all 80 model tensors, all 234 AdamW tensors and the digest. Review found that shared optimizer counters could cause divergence. After the fix, re-review rejected all 10 storage overlap cases.
- To reproduce, run [check_session_step.py](../tools/f3_outcomes/check_session_step.py) and [check_session_state.py](../tools/f3_outcomes/check_session_state.py) in separate `.venv\Scripts\python.exe -I -B` processes. Set `HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` to `-1` and `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to `1`. Prepend the isolated Torch 2.9.1+cpu folder to `sys.path`. Import torch and runpy. Call `torch.set_num_threads(1)` and `torch.set_num_interop_threads(1)`, then `runpy.run_path(script, run_name="__main__")`.
- No recorded inputs, disk checkpoint, measured training run or study. Next under [plan section 4](../experiments/2026-12-16-f3-session-emg/plan.md#4-target-fits-and-controls), use generated CPU fixtures to check per-session target normalization from training rows only, stage-2 packing and optimizer update parity. Clock integration, storage, external pin custody, real admission, the runner and execution approval remain open.

## [2026-12-26] setup | P15-67 target batches and optimizer update

- At `cbe3782c`, [training-only per-session normalization and stage-2 packing](../tools/f3_outcomes/target_batch.py) passed 18 CPU tests. All 540 generated batch comparisons matched the reference across budgets, seeds, arms, draws and attempts. All 390 reader calls in independent review stayed within the training prefixes.
- The [single optimizer update](../tools/f3_outcomes/target_step.py) passed six opt-in CPU checks. An independent integration check matched frozen [P15-54](../experiments/2026-11-25-f3-small-data-falcon/f3s.py) across eight scheduled steps, including four skips. Parameters, gradients, optimizer moments, learning rates and RNG state matched. Both independent reviews passed.
- To reproduce [check_target_step.py](../tools/f3_outcomes/check_target_step.py), use the same masked, single-thread Torch 2.9.1+cpu environment as [check_session_step.py](../tools/f3_outcomes/check_session_step.py) above. In a fresh `.venv\Scripts\python.exe -I -B` process with that setup, call `runpy.run_path("tools/f3_outcomes/check_target_step.py", run_name="__main__")`.
- No recorded inputs or measured training. Next, use generated fixtures to check the prior for each label assignment, the final 100-step training gate and greedy evaluation of held-out trials with the shuffled control. External authentication, clock integration, durable storage, the runner, real admission and execution approval remain open.

## [2026-12-26] setup | P15-67 target training gate and greedy scoring

- At `7c605876`, the [training gate](../tools/f3_outcomes/target_gate.py) passed six opt-in CPU tests. It uses the assigned labels for the prior and averages finite losses within the last 100 scheduled steps. All 540 generated prior comparisons and 180 retry sequences matched frozen [P15-54](../experiments/2026-11-25-f3-small-data-falcon/f3s.py).
- [Greedy held-out scoring](../tools/f3_outcomes/target_eval.py) passed seven opt-in CPU tests. Only a normal run with CER at or below 0.70 triggers a separate C1 shuffle pass. Nonfinite emissions leave evidence missing. Five independent generated cases matched expected edit counts and replay evidence across 50 ordered synthetic trials per pass. Both independent reviews passed.
- To reproduce [check_target_gate.py](../tools/f3_outcomes/check_target_gate.py) and [check_target_eval.py](../tools/f3_outcomes/check_target_eval.py), use the isolated, masked, single-thread Torch 2.9.1+cpu setup for [check_target_step.py](../tools/f3_outcomes/check_target_step.py) above. Call `runpy.run_path(script, run_name="__main__")` in a fresh `.venv\Scripts\python.exe -I -B` process for each script.
- No recorded inputs or measured scores. Next, connect a pending slot to a replayable [Attempt](../tools/f3_outcomes/session_report.py) on generated inputs. Verify exact model and optimizer recovery after interruptions across clock and retry boundaries. Real input admission, durable storage, external pins, the runner and execution approval remain open.

## [2026-12-26] setup | P15-67 target attempts and in-memory recovery

- At `6df0d383`, [target attempts](../tools/f3_outcomes/target_attempt.py) passed eight opt-in CPU checks linking the pending slot, clock, update, final scoring and replay. [In-memory checkpoints](../tools/f3_outcomes/target_state.py) passed nine. A generated derangement retry paused at step 799 of 800. After resume, the update, digest, final `Attempt` and replay matched uninterrupted execution.
- Independent review found that changes to activation, dropout and convolution settings could go undetected. The fix landed before commit. The `target-v2` digest supersedes the uncommitted generated pins. Both reviews and 46 adverse checks passed. After a skipped update, a full eight-block E0 retry matched all 72 model tensors and 216 AdamW tensors.
- To reproduce [check_target_state.py](../tools/f3_outcomes/check_target_state.py) and [check_target_attempt.py](../tools/f3_outcomes/check_target_attempt.py), use the isolated, masked, single-thread Torch 2.9.1+cpu setup for [check_target_step.py](../tools/f3_outcomes/check_target_step.py) above. Call `runpy.run_path(script, run_name="__main__")` in a fresh `.venv\Scripts\python.exe -I -B` process for each script.
- No real inputs, disk persistence, real training or measured result. Next under [plan section 6](../experiments/2026-12-16-f3-session-emg/plan.md#6-execution-gates-limits-and-reporting), replay independently pinned synthetic records offline through aggregate summaries. Check that no private rows reach public output. The real runner, private input admission, clock and storage integration, external pin custody and separate execution approval remain open.

## [2026-12-26] setup | P15-67 offline replay and aggregate summaries

- At `c5322229`, [authenticated offline replay](../tools/f3_outcomes/session_archive.py) passed 41 focused CPU tests and [aggregate JSON and Markdown summaries](../tools/f3_outcomes/session_summary.py) passed seven. Both independent reviews passed. All 16 generated replays matched direct reports. Replay rejected 90 adverse cases.
- Summary review covered 12 generated archives and 180 Markdown rows. Neither output included identifiers, private trial evidence or archive pins. Incomplete and unstable studies withheld full decisions.
- Replay wrote no files. No real inputs, measured results or study publication. Next, use synthetic CPU checks to integrate source updates with the clock, training history and [section 3 completion gate](../experiments/2026-12-16-f3-session-emg/plan.md#3-frozen-source-fit) before any target handoff. Real input admission, durable storage, external pin custody, the runner and execution approval remain open.

## [2026-12-26] setup | P15-67 source clock and handoff gate

- At `f92f6883`, [source updates](../tools/f3_outcomes/source_fit.py) linked the clock, loss history and pinned snapshot. The [handoff gate](../tools/f3_outcomes/source_gate.py) checked source completion and an independently committed receipt before target initialization. Each passed seven opt-in CPU checks.
- Review found that a save due at 600 active seconds could not be acknowledged before release. After the fix, two consecutive simulated saves passed with renewed receipt pins. All 30 adverse checks passed. Stale receipts, failed publication and the exact cap blocked release. R, E0 and E initializations matched expectations with the latest pin. Both independent reviews passed.
- To reproduce [check_source_fit.py](../tools/f3_outcomes/check_source_fit.py) and [check_source_gate.py](../tools/f3_outcomes/check_source_gate.py), use the isolated, masked, single-thread Torch 2.9.1+cpu setup above. Run each with `runpy.run_path(script, run_name="__main__")` in a fresh `.venv\Scripts\python.exe -I -B` process.
- Checks used synthetic near-final state. No 30,000-step run, recorded inputs, durable publication or real handoff. Next under [section 6](../experiments/2026-12-16-f3-session-emg/plan.md#6-execution-gates-limits-and-reporting), test atomic private checkpoint storage and fresh-process recovery using only generated source and target tensors. Independent pin custody, admission, the runner and execution approval remain open.

## [2026-12-26] setup | P15-67 local checkpoint storage and restart

- Local only at 03:50 PST. HEAD remained `10cfa34a`. Automatic approval review refused the scoped commit on `main`. Nothing was staged. Owner resolution is pending.
- Under `tools/f3_outcomes/`, `session_store.py` passed 11 opt-in generated CPU checks and `session_restart.py` passed six. Both passed independent review. After a pause with exit code 3, fresh processes matched uninterrupted source and target updates, including a retry and skipped steps.
- Review fixes reject oversized empty tensor dimensions, ambiguous Unicode surrogates and invalid tensor ranks before writing. Simulated replacement failures preserved the previous file. No real data or training. No generated files were retained.
- To reproduce, use the same isolated, masked, single-thread Torch 2.9.1+cpu setup as [check_source_fit.py](../tools/f3_outcomes/check_source_fit.py). Run `check_session_store.py` and `check_session_restart.py` separately with `runpy.run_path(script, run_name="__main__")` in fresh `.venv\Scripts\python.exe -I -B` processes.
- After owner resolution, integrate the four reviewed files and records. Then connect generated admission to repeated source and target scheduling and aggregate reporting. Independent pin custody, crash-time accounting, real admission and separate execution approval remain open.

## [2026-12-26] setup | P15-67 local source and target scheduling

- At 04:22 PST, HEAD remained `10cfa34a`. Eight reviewed files in `tools/f3_outcomes/` remain local and unstaged. The earlier automatic approval refusal still stands. No commit retry, publication, real inputs or study runs.
- `source_run.py` connects verified admission commitments to source scheduling, saves, restart and the target handoff gate. It passed nine generated CPU checks. With 1,036 generated sessions and a reduced model, an independent sampler check matched interrupted and uninterrupted hashes at steps 29,999 and 30,000. It started from synthetic near-final state and did not train for 30,000 steps.
- `target_run.py` advances pending slots, saves snapshots, handles retries and replays aggregate reports. It passed eight generated CPU checks. A fix preserves the reason for nonfinite scoring when a cap or pause also occurs. Both independent reviews passed. Initial, offline and restarted reports matched in ten generated cases. All 40 tamper probes were rejected.
- A simulated schedule retained 45 normal slots, 45 initial control draws and 30 extra draws, with three retries. To reproduce the 17 checks, run `check_source_run.py` and `check_target_run.py` separately using the preceding entry's isolated, masked, single-thread Torch 2.9.1+cpu setup.
- Next, test durable target checkpoint publication and restart on generated fixtures. An interrupted publication must preserve the last accepted restart. Independent pin custody, real admission and separate execution approval remain open.

## [2026-12-26] setup | P15-67 local target checkpoint recovery

- At 04:49 PST, HEAD remained `10cfa34a`. Twelve reviewed files in `tools/f3_outcomes/` remain local and unstaged. The refused commit was not retried.
- `target_store.py` uses independently retained pins and scratch copies to protect earlier accepted checkpoints during publication. Nine generated CPU checks and one end-to-end check passed. Both independent reviews passed.
- `check_target_publication.py` used four fresh CPU processes, a pause with exit code 3 and two simulated interruptions. The recovered archive, JSON and Markdown matched uninterrupted execution byte for byte. The 97 synthetic attempts included 87 invented initial slots, one retry and six extra draws. The check used a tiny model near its final update.
- The parent process held the pins and simulated lost active time. No power-loss test, real inputs, real training or study publication. Reproduction instructions are in the local `tools/f3_outcomes/target_publication.md`.
- Check whether generated inputs already exercise the handoff across both schedules. Add that check if missing. Independent pin custody, crash accounting, a real runner, input admission and separate execution authorization remain open.

## [2026-12-26] setup | P15-67 schedule handoff and P14-14 T12 replay

- At 05:20 PST, HEAD remained `10cfa34a`. All 16 reviewed files remain local and unstaged, 14 in `tools/f3_outcomes` and two in `tools/t12_speed`. No retry of the refused commit. Nothing was published.
- P15-67. Five generated checks passed independent review. Both schedules ran the handoff from the final source step to the first R, E0 and E updates. The cap included source time. A stale transfer pin failed, and early stop blocked release. The caller verifies the source receipt for scratch. Real admission, receipt verification, a runner, resource approval and training remain open.
- P14-14. Only the original v2 guard and always-commit have full entries. The stronger decoder used the other 480 trials for calibration, so they cannot extend its 400-trial result. The official split has 880 calibration and 880 scored trials across 24 sessions. `full_track.py` used one callable for all 2,640 generated predictions before reading test references. The in-memory replay covers real, shuffled and zero conditions, SDK prefix costs and timing, and a session bootstrap. It returns uncertified aggregates only.
- All 26 generated tests and eight independent probes passed. The zero-input limit allowed 44 commits and rejected 45. No recorded signals, new entry, measured gain or real training. Next, specify leakage-free calibration for the stronger prefix decoder and name the settings to refit. Authenticate inputs, validate the decoder and calibration, and obtain independent approval before execution. Both tasks remain in progress.

## [2026-12-26] setup | T12 prefix calibration and MEG inference

- At 05:53 PST, HEAD remained `10cfa34a`. All three independent reviews passed. The 21 reviewed files remain local and unstaged, 14 in `tools/f3_outcomes`, five in `tools/t12_speed` and two in `tools/ubm_meg`. No retry after the automatic refusal. No commit or push.
- P14-14. The draft `refit.md` verified the official calibration split of 200 fit, 340 grid and 340 threshold trials in disjoint groups of six, nine and nine sessions. All 24 sessions also occur in test. Historical checkpoint selection and LM tuning used official calibration. The old trust pool used official test.
- `prefix_fit.py` connects the SDK learned prefix guard to a frozen decoder option. The acoustic model, targets and word decoder were synthetic. All 58 CPU tests passed (32 new and 26 existing), including rejection of case and hyphenation changes that could alter scoring credit. All 162 independent prefix-risk comparisons matched. The diagnostic fit is uncertified. No new entry or measured gain.
- SDK assumption A4 excludes every calibration utterance from upstream tuning. Before any fit, identify a train-only selection split free of historical calibration and test data. Independently freeze and verify the settings and release. Separate authorization is required.
- P19-10. `infer.py` connects generated test features to Readout using separate feature and logit receipts. Five CPU checks passed. All 1,440 CER rows matched the SDK across eight U1 and U2 roles covering all four arms. All 24 rejection probes passed. Zero-update models checked adaptation budget scope only. Nine provenance gaps remain before sizing.
- Both tasks remain in progress. No recorded signals, real models, real training, GPU use or measured study.

## [2026-12-26] query | T12 selection and self-teaching evidence

- At 06:19 PST, HEAD remained `10cfa34a`. All 26 reviewed tool files remain local and unstaged (14 F3, 10 T12, two MEG). No retry of the refused Git operation. Both tasks remain in progress.
- P14-14. The public SDK draft divides 7,900 training trials across 24 sessions into 6,460 for fitting, 480 for selection and two 480-trial history buffers. The assigned roles use disjoint raw inputs. All 880 official calibration trials remain separate. No test or holdout features entered the checks.
- All 45 generated CPU checks passed (23 selection, 22 normalization). Independent review matched historical v2 arithmetic byte for byte on 7,820 target matrices from 8,780 generated inputs. Before use, independently attest the original train positions, chronology, physical identities and normalization history behind each SDK alias. No real T12 inputs, authorization or certificate.
- P19-08. Two independent aggregate checks confirmed v1 label U. The 10,000-draw session bootstrap with seed 0 reproduced PER changes of +0.022514 for ungated poison and -0.005230 for gated clean updates. The gate prevented 1,827 of 3,021 excess errors (60.48%) and refused 5 of 15 harmful cells. Both missed 90%.
- All 180 confirmatory cells across 12,597 steps had finite saved mean losses, nonempty training and no broken flags. All 180 decisions matched. The means cannot establish finite CTC losses before `zero_infinity` or finite intermediate weights. Pilot loss means were absent.
- Three local freeze hashes matched `3f0f0a1b`. The receipt predates fit log creation by about 7 ms and the earliest cell by 111 seconds. This supports the reported freeze but cannot prove it immutably. Git first recorded plan and results together despite the prior commitment rule. Checks used completed aggregates and code hash evidence only, with no trial records or signals.
- The negative result supports no safety claim. Retain the follow-up recorded at `da9b8935` and `4e875484`. Verify v2 sources and ordered labels, preregister and run the comparison.

## [2026-12-26] setup | T12 mapping, M4 reconstruction and P11 updates

- At 07:03 PST, HEAD remained `10cfa34a`. All 34 local tool files passed independent review and remain unstaged. No retry of the refused Git operation or publication. All three tasks remain in progress. Generated inputs only, with no private data access, training or measured outcomes.
- P14-14. `source.py` checked positions, block order and separate digests against SDK units and rolling history before normalization. All 31 focused checks and 46 independent adverse cases passed. All 7,820 normalized targets matched across 8,780 permitted generated reads. Verify authentic mapping, chronology, physical isolation and approval before use.
- P19-08. `rebuild.py` and `m4_inputs.py` passed 21 and 27 generated tests respectively. Independent review matched two indexes, seven session archives and all 29 feature arrays in a separate HDF5 fixture. No test files opened. V1 remains U. V2 needs rights, fresh extraction, independent pins, historical and ordered label verification, registration and comparison.
- P15-19. `update.py` passed 16 generated tests covering one SDK `GuardedUpdateLoop` step, paired checks before held evaluation and ledger integrity. The SDK accepted an update with zero commits, leaving precision undefined. Scripted cases rejected an incorrect challenger and preserved the baseline on refusal. Two null commits in 48 passed and three failed. Clarify which personal decoder changes the whole-session checks cover. Verify provenance, split and exchangeability before seeking approval to measure utility.

## [2026-12-26] setup | P11 paired checks and independent M4 extraction

- At 07:18 PST, HEAD remained `10cfa34a`. All 36 independently reviewed local tool files remain unstaged. Both tasks remain in progress. No retry of the refused Git operation or publication. Generated inputs only. No real archive or data access, training or study.
- P15-19. Revised `update.py` passed independent review and 24 generated CPU tests, including prior assertions. Of eight changed decoders, only the four with paired evidence contributed or switched. Others kept the baseline guard and stream. Refusal kept both for everyone. For three checked changes, the reviewer saw refusal with 42 paired items and acceptance with 45. In scripted cases the SDK allowed two null commits in 48 and refused three in 48. These pooled checks give no personal guarantee or measured utility. Verify provenance, splits and exchangeability and obtain approval before real use.
- P19-08. `m4_release.py` passed 21 generated tests and independent review. A custodian hashes the whole ZIP before copying only training and validation members to fresh private scratch and retaining separate manifest and catalog pins. Independent ZIP64 checks covered 79 permitted member reads, 192 catalog entries, 29 feature array comparisons and all nine rebuilt outputs. No test member was extracted. V1 remains negative (U). Before v2 registration and study, confirm whole-archive hashing permission, compatibility, independent pin custody, historical identity and ordered labels.

## [2026-12-26] setup | T12 session manifests and offline key replay

- At 07:49 PST, HEAD remained `10cfa34a`. All 40 independently reviewed local tool files remain unstaged. Both tasks remain in progress. The refused Git operation was never retried. No Git writes, external actions, real data access or training.
- P15-03. `ingest.py` builds an ordered in-memory Session manifest from prepared T12 archives, normalized text and pronunciation evidence and checks it against supplied pins. All 40 generated CPU tests passed. Independent review passed after fixing a privacy leak in malformed NumPy header errors. Both reproductions and 13 more malformed headers returned sanitized errors. The valid 24-archive synthetic manifest was unchanged. Verify independent pin custody, source order, original lengths, normalization and the shared clock. Authorization, real training and evaluation remain open.
- P17-06. `key_sessions.py` replays chronological emg2qwerty SDK sessions with known onsets, simulated corrections and disjoint windows. The CPU budget remains 600 seconds for setup and for each adaptation. The local gate decides whether to accept updates. All 28 generated CPU tests passed. Independent review passed after duplicate keystroke fields were rejected before signal reads. Generated replay made 306 ordered window reads with Python networking blocked. Research only under CC BY-NC-SA 4.0. Before real use, review public split rights, provenance and OS network isolation. Actual costs and evidence for the wrong-commit bound remain unverified.

## [2026-12-26] setup | MEG selection checks and F3 restart accounting

- At 08:17 PST, HEAD remained `10cfa34a`. All 44 independently reviewed local files in `tools/` remain unstaged. Both tasks remain in progress. No Git retry, commit or push. Generated inputs only, with no real data, training, GPU use or measured results.
- P19-10. `selected.py` checks the U1 and U2 validation winner, model, scope, mapping and budget against independent evidence before test access. Eight generated CPU tests and independent review passed. All 35 validation traces matched. The checks refused 69 early or late decisions and 36 invalid submissions. All 760 scoring rows matched direct inference. Validation histories and adaptation with positive budgets were simulated. Nine source gaps still block sizing. Fit completion, independent custody of evidence, registration and both comparisons remain open.
- P15-67. `crash_clock.py` applies independently reconciled cumulative active time once on source and target restart. Six generated integration tests and independent review passed. Repeated crashes preserved parent checkpoints, source state and target receipts. The checks rejected clock rewinds and prevented further work at the 8-hour source and 24-hour total limits. A real runner still needs authoritative external metering, independent custody of the latest pins, a way to resolve uncertain writes, admission and approval.

## [2026-12-26] setup | MEG count checks and validation journal recovery

- At 08:50 PST, HEAD remained `10cfa34a`. All 48 independently reviewed local files in `tools/` remain unstaged. Both tasks remain in progress. No Git retry, commit or push. Generated inputs only, with no real data, training, GPU use or measured results.
- P19-10. `reconcile.py` compares logged press and trigger counts with the original cached positions and reports aggregates only. All 23 generated CPU tests and independent review passed. The reviewer matched 960 synthetic positions to the SDK across 80 blocks, checked 36 ordering and omission cases and confirmed 16 malformed inputs were refused. This leaves source provenance unverified. Eight count differences and one missing completion record still block sizing.
- P15-69. `journal.py` stores private Grid receipts under an exclusive lock with an independently retained head. Review found that malformed completion evidence allowed restart. Shared Grid checks now reject incorrect seeds, blank bias, CER and validation counts before retention and on reopening. All 59 generated CPU tests passed, including 36 journal tests. Independent re-review passed with two pauses, all 120 receipts and an exact match for the six-group summary across 60 simulated slots. Unresolved starts still block restart. External custody, authenticated validation inputs, timing, filesystem durability, registration, approvals and the measured run remain open.

## [2026-12-26] setup | Paired MEG comparisons and CPU sizing checks

- At 09:18 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 52 independently reviewed local files in `tools/` remain unstaged, separate from the earlier batch published through `7e0d8015`. No Git retry, commit or push. Generated inputs only. No real data, weights, training, GPU use or measured outcomes.
- P11-02. `comparison.py` connects the fixed four-target roster and independent plan pins to `compare_blocks`. It gives each target equal weight in paired error differences and uses all 256 resamples. Shared source pools make these summaries descriptive only. Review found that impossible trial counts reached readers and loader errors exposed private details. After both fixes, 30 generated CPU tests passed. Independent re-review matched all 74 ordered reads across 34 unique blocks and 202 paired ranges, confirmed 16 refusals before access and checked 12 sanitized loader failures. Three trial-count mismatches and one missing preprocessing record still block measured work.
- P19-10. For one fixed participant, `sizing.py` reports elapsed time, throughput and pooled bytes for training rows and the timing control separately. Each peak memory reading covers the process since startup. All 25 generated CPU tests and independent review passed. The reviewer checked 104 synthetic windows across 306 channels, alias coverage, training isolation and stops at time and memory limits. No actual source provider or Base pilot was used. Resolve eight count differences and one missing completion record, obtain independent pins, verify training-only processing and secure a CPU allocation before sizing.

## [2026-12-26] setup | EMG schedule handoff and proposed T15 split migration

- At 09:49 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 56 independently reviewed local files in `tools/` remain unstaged, separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. Generated CPU inputs only. No real data, training, GPU use, scoring or changes to the registry or historical results.
- P15-67. `session_run.py` connects `source_run`, `target_run` and `target_store`. It checks the committed source against the retained checkpoint even for scratch R and carries one clock across schedules. Ten generated integration tests and four independent probes passed. They covered the exact 8-hour source and 24-hour total limits, pause and resume without repeated updates, stale pins and uncertain writes. Real execution still requires external commitment, metering, independent custody, crash reconciliation, authenticated inputs and approvals.
- P6-09. `migrate.py` pairs references and six SDK output maps in memory for the proposed T15 validation split. All 35 generated tests passed with 701 synthetic units across 41 sessions and 4,206 outputs. Review found the SDK digest allowed roster reordering. After adding an independent order pin, re-review rejected five roster permutations and accepted eight valid producer orders. The archives lack complete guard choices by unit and both controls. Fresh replay, native evidence, review of repeated prompts, approval, adoption and rescoring remain open.

## [2026-12-26] setup | Linked source checks and proposed T15 replay

- At 10:20 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 60 independently reviewed local files in `tools/` remain unstaged, separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. Generated CPU inputs only. No real inputs, scoring, registry changes, training or GPU use.
- P19-08. `verify_sources.py` binds the original M4 and ordered top-1 comparisons to the same 21-file selection, a separate nine-file rebuild and a seven-file reproduction. All 27 generated tests and independent review passed. Six additional corruption cases failed without disclosing private details. No real archive comparison took place. Agreement would establish reproduced values only. The negative v1 result U stands. V2 still needs rights including permission to hash the whole ZIP, independent pin custody, verified inputs, registration and approval.
- P6-09. `replay.py` uses the SDK guard and a synthetic word decoder for the real arm and the shuffled and uniform controls. All 64 replay and 35 migration tests passed. Review found impossible evidence counts and a difference from legacy abstentions. Revised checks rejected 30 invalid cases before decoding. Legacy abstentions returned empty text. For top-1 scoring under the submission guidance, proposed v0.3 retains candidates from the same decode while the action stays abstain. Nine cases document and test this rule. CER, WER and control gaps may change. No retrospective comparison was made. All 18 commit or offer cases matched legacy behavior. Independent checks matched all 4,206 generated matrices and six output maps. Re-review passed for the offline candidate only. Authenticate real evidence, adopt the rule prospectively and replay and rescore all arms.

## [2026-12-26] setup | T12 training labels and MEG validation history

- At 10:48 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 64 independently reviewed local files in `tools/` remain unstaged, including the tracked `ubm_meg/fit.py`. This work is separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. Generated CPU fixtures only. No real data, training, scoring or GPU use.
- P14-14. The train-only check binds source positions to labels, the dictionary and v2 eligibility. All 33 focused checks passed, with 109 passing in total including related checks. Independent re-review verified 6,460 fit targets, 480 selection targets and zero forbidden label reads. Six independent checks confirmed privacy fixes to the `Row` representation and exception chains. Next, design train-only decoder selection by phoneme error. Authenticate source order and inputs and obtain permission before use. D-67 does not authorize T12 training.
- P19-10. The optional observer in `fit.py` binds the ordered validation typed CERs to the arm, training and validation scopes and winning decoder. Capped or interrupted fits emit no trace. All 27 generated checks passed. Independent review passed 19 focused checks and confirmed timing, random state, winner and step parity. Nine provenance gaps still block sizing. Independent custody, adaptation and authorization remain open.

## [2026-12-26] setup | T12 epoch selection and MEG adaptation evidence

- At 11:16 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 68 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. Generated CPU fixtures only. No real data, scoring, training or GPU use.
- P14-14. Epoch selection uses pooled phoneme error from v2 greedy CTC on the training split only. Ties keep the earlier winner. Stop after 20 epochs without improvement or 120 epochs total. All 25 focused checks passed, with 58 passing including the label suite. Independent review verified 480 eligible generated targets across 315 batches, tie handling, exclusions and evidence checks. The source, predictor and checkpoints still need authentication. T12 training remains unauthorized.
- P19-10. The optional adaptation observer joins `fit.Trace` to `selected.Evidence` using completed epochs, optimizer updates and the source and adapted decoder identities. All 22 generated checks passed. Independent review passed 14 focused checks and verified all five budgets. Skipping the final update produced no trace. Nine source gaps still block sizing. Independent pin custody and approval remain open.

## [2026-12-26] setup | T15 learning rate endpoint and paired MEG scores

- At 11:47 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 72 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. No real data, trials, training or GPU use.
- P15-76. The static check of the pinned trainer passed 13 tests and independent review. The schedule gives 575 progress records and 20 validations. All four quarterly values are compatible. Update 57,500 applies `0.00010000000378738038`. The trainer logs `0.0001` after incrementing the counter. Clarify the logged endpoint before registration. Neither the plan nor the trainer changed. An independent supervisor must enforce stops for nonfinite loss and the 30-hour limit. No registration or execution approval.
- P19-10. Paired scoring checks origins and completeness before aggregation. Each person and arm must use the same selected source and validation history across five budgets. Six generated checks passed across 384 simulated roles and 7,680 scores. Independent review matched 24 paired contrasts and intervals on a separate 9,600-score fixture and rejected eight substitutions. Nine provenance gaps still block sizing. Independent pin custody and approvals remain open.

## [2026-12-26] setup | Paired H2-H4 readout and U2 cost projection

- At 12:17 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 76 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. No real data, scoring, training or GPU use.
- P15-42. The paired H2-H4 readout checks 41 original run records and 12 replacements. It withholds conclusions when controls fail. All 46 focused generated tests passed. Independent review found that C2 counts and minutes could disagree within a subset. The fix passed rechecks on 130 mismatch cases. Subsets, paired order and controls still need authentication. The 12 real runs and separate readout approval remain open.
- P19-10. The conditional U2 projection covers 76 source fits, 304 adaptations and 380 scoring roles. All 35 generated tests and 768 independent boundary checks passed. Nine provenance gaps still block sizing. Actual U1 measurements and GPU overhead remain unknown. The calculator gives no capacity verdict or authorization.

## [2026-12-26] setup | Toronto packet replay and prospective E+ C2 readout

- At 12:45 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 80 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. No real inputs, training, measurements or GPU use.
- P11-06. Generated Toronto packet replay produced SDK trust-ready NTS streams with sample-clock timestamps and discarded sample counts. Inference used no key events. All 32 focused checks passed. Independent review matched offline replay across 226 frames and verified all 40 suffix lengths. Toronto day two and KT stayed closed. The plan, real-source validation, weight licence evidence and approval remain open.
- P15-46. The prospective full-budget E+ C2 readout compares frozen and observed assignments and checks permutations and order. All 50 generated CPU tests passed. Independent review verified 20 assignments, 15 derangements and five paired bootstrap intervals, and confirmed rejection of 103 invalid cases. The historical supplement remains retrospective. Prospective registration, authenticated ordered evidence and approved execution remain open.

## [2026-12-26] setup | Toronto study draft and simulated T15 stop decisions

- At 13:17 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 83 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push. No real data, training or GPU use.
- P11-06. The Toronto draft passed independent review. It proposes two fits on 985 training recordings, leaves 493 calibration recordings unused and tests 490 recordings under four conditions. Seal all 1,960 signal, clock-only, shuffled and zero outputs before scoring. Control generation and joint scoring still need code. Four hours and 2 GiB are proposed limits only. No registration, licence determination or approval. Toronto day two and KT stayed closed.
- P15-76. The supervisor simulated stop decisions at the 30-hour deadline, on receipt or watchdog faults and on nonfinite losses. All 95 generated CPU checks passed (82 supervisor and 13 schedule). After a fix for partial writes, independent re-review verified 50 cases with tokens split across writes. No real logs or process control were used. Verify the clock, receipts and timely intervention, clarify the logged learning rate endpoint and register the study before an approved measured run.

## [2026-12-26] setup | P11-06 Toronto controls and joint scoring

- At 13:47 PST, HEAD remained `10cfa34a`. P11-06 remains in progress. All 87 independently reviewed local files in `tools/` remain unstaged, including tracked `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- All 29 control tests and 37 paired scoring tests passed on generated CPU fixtures. Replay sealed 1,960 predictions across 490 generated examples under signal, clock-only, shuffled and zero conditions before opening references. Joint scoring used one paired participant bootstrap across all four conditions.
- Review found that a late reference failure allowed partial scoring. The fix validates every reference before scoring. Independent recheck confirmed that an invalid final reference produced no scores and no bootstrap.
- Toronto day two and KT stayed closed. No real data, training, measurement or GPU use. Source and model authentication, supervised training, registration, licence evidence and approvals remain open.

## [2026-12-26] setup | P11-06 ConvCTC numerical checks and recovery

- At 14:20 PST, HEAD remained `10cfa34a`. P11-06 remains in progress. All 92 independently reviewed local files in `tools/` remain unstaged, including tracked `causal_emg/model.py`, `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- ConvCTC detects nonfinite arithmetic through the final update. Optional in-memory checkpoints bind the ordered inputs and fit recipe at recording and Adam update boundaries. All 164 generated CPU tests passed, including 61 focused loop tests and 59 state checks.
- Independent review confirmed fixes for Adam moment overflow, valid subnormal values and private details in callback exceptions. The reviewer verified 54 exact recoveries, six byte matches to original outputs and 80 callback probes, plus state parity and rejection checks.
- Toronto day two and KT stayed closed. No real inputs, training, measurement or GPU use. Still needed are an independently retained latest digest, durable private storage, rollback protection, cumulative metering including lost work, licence evidence, registration and execution approvals.

## [2026-12-26] setup | P11-06 Toronto checkpoints and P15-08 percentage draft

- At 14:44 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 95 independently reviewed local files in `tools/` remain unstaged, including tracked `causal_emg/model.py`, `causal_emg/toronto_fit.py`, `ubm_meg/fit.py` and `ubm_meg/adapt.py`. They are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- P11-06. All 113 generated CPU tests passed. Independent review passed 52 focused checks and 40 refusal probes. The signal and clock-only roles matched expected frames and labels across 985 generated recordings and resumed exactly. Durable storage, independent pins, rollback protection, resource checks and authorization remain open.
- P15-08. The reviewed draft proposes nested prefixes of 78, 195, 390 and 781 sentences per seed. Four arms share the readout and repeated controls. Across two seeds the proposal totals 160 target fits and 360,000 target updates. The earlier studies selected by writing time, so they cannot answer the percentage comparison. No registration. P15-33, a compatible KT trunk, provenance checks, resource sizing and approvals remain open.
- Toronto day two and KT stayed closed. No real recordings, training, measured outcomes or GPU use.

## [2026-12-26] setup | P11-06 Toronto checkpoint storage and P15-08 percentage schedule

- At 15:19 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 99 independently reviewed local files in `tools/` remain unstaged, including tracked `causal_emg/model.py`, `causal_emg/toronto_fit.py`, `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- P11-06. `toronto_store.py` adds private append-only checkpoints and checks the externally supplied latest digest on resume. All 213 generated CPU checks passed, including 41 focused tests. Independent review passed those 41 and confirmed byte-identical recovery and final fits for signal and clock-only roles across 985 generated training positions. Recovery rejected six publication failures before reading inputs. Independent custody of the latest digest, physical power-loss durability, supervision, metering including lost work, resource review and admission remain open.
- P15-08. All 34 generated tests passed for `percentage.py`. Independent review verified 160 fit assignments, 640 batch selections, nested prefixes of 78, 195, 390 and 781 sentences, three derangements per seed and budget, and 80 test shuffles. The schedule specifies 360,000 target updates. None ran. Actual assignment checks, source authentication, P15-33, a compatible KT trunk, the scorer and approvals remain open.
- Neither proposal was registered. No real data, training, scoring or GPU use.

## [2026-12-26] setup | P11-06 Toronto resource limits and P15-08 percentage scoring

- At 15:46 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 103 independently reviewed local files in `tools/` remain unstaged, including tracked `causal_emg/model.py`, `causal_emg/toronto_fit.py`, `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- P11-06. `toronto_budget.py` tracks cumulative active wall time and peak memory across the signal and clock-only roles, including work lost to crashes. All 51 generated checks and 17 independent scenarios passed. Checks covered stopping exactly at four hours or 2 GiB, rejecting stale history and exercising both checkpoint hooks with simulated storage. Independent custody, a real watchdog, an integrated runner and admission remain open.
- P15-08. All 41 generated tests passed for `percentage_score.py`. Review found that a failure in the wrong slot was attributed to the expected fit. The scorer now checks the observed assignment first. Independent review passed with 28 attribution probes, 288 threshold checks and 1,216 targeted F3 combinations. The author checked all 4,194,304 combinations before the fix. F3 logic did not change. Actual evidence, P15-33, a compatible KT trunk, resource review and approvals remain open.
- Neither proposal was registered. Generated checks only. No real scoring, training or GPU use.

## [2026-12-26] setup | P11-06 Toronto paired replay and P15-08 KT compatibility

- At 16:17 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 108 independently reviewed local files in `tools/` remain unstaged, including tracked `causal_emg/model.py`, `causal_emg/toronto_fit.py`, `ubm_meg/fit.py` and `ubm_meg/adapt.py`. These are separate from the 52 files published through `7e0d8015`. No Git retry, commit or push.
- P11-06. `toronto_run.py` guards paired replay under one shared budget. All 153 generated CPU checks passed, including 22 new checks. On tiny generated rosters with 20 steps, independent review confirmed that restarting both roles after completion reproduced the aggregate without repeating updates. Eight adverse probes blocked release. Independent custody, one-time reservation, a watchdog, admission and approvals remain open.
- P15-08. The `kt-source.md` audit verified 20 references. P15-50 never ran K. The existing 50 Hz, 28-token candidate is incompatible with E1a at 100 Hz and 98 tokens. Using a compatible generated donor, `kt_transfer.py` copied 68 tensors (8,484,962 scalars), preserved the paired target stems and independent storage, and matched outputs on shared hidden inputs. Five tests and eight independent refusal probes passed. The KT front end, eligible trained weights, P15-33, lineage checks and approvals remain open.
- Both independent reviews passed. Neither proposal was registered. No real inputs, real scoring, training or GPU use.

## [2026-12-26] setup | P11-06 KT features and P15-08 training sessions

- At 16:49 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 115 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The earlier 52 published files are separate. No Git retry, commit or push.
- P11-06. `kt_power.py` matched P11-01 byte for byte in float32 and float16 on 505 generated cases. Review checked 20 links in `kt-plan.md`. The draft proposes a 100 Hz front end without assuming electrode geometry. Of 16 candidates outside protected pools, 15 would train the model and the latest would serve as an internal holdout. None is cleared. Prior exposure rules out a fresh test.
- P15-08. `kt_labels.py` covers all 97 nonblank typed key-down targets. Independent review checked 11,712 timing cases and 91 windows. `kt_session.py` pairs features and targets and pools training statistics before float16 conversion. All 5,616 independent window comparisons matched. Seven malformed metadata cases failed before reads. Ten final-session faults withheld all output.
- All 115 generated CPU tests passed (39 power, 49 labels, 27 integration). Independent reviews passed. Source and clock evidence, split eligibility, P15-33, resource review, registration and approvals remain open. No real inputs, training, scoring or GPU use.

## [2026-12-26] setup | P11-06 KT streaming and P15-08 paired sampling

- At 17:21 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 123 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The 52 published files are separate. No Git retry, commit or push.
- P11-06. `kt_model.py` projects 384 inputs to 512, with eight blocks and 98 tokens. Review found hidden normalization overflow and a raw E1a prefix rounding difference of 1.90735e-6, above the 1e-6 limit. A check before normalization and separate fixed-tile evaluation resolved both. All 11 model tests passed. Independent checks matched 46 prefixes exactly, rejected 18 overflow probes and verified transfer of 68 tensors.
- All six `kt_stream.py` tests passed. Independent packet replay matched all 201 generated reference frames exactly with at most 152 frames per decoder input. Checks covered all 20 tail lengths, 18 adverse cases and the SDK trust-ready format. Accuracy and latency remain unmeasured.
- P15-08. `kt_sampler.py` and `kt_noise.py` pair signal and timing-only windows and targets with separate normalization. All 151 generated CPU tests passed, including 15 sampler and 21 noise tests. Independent checks covered 512 sampler windows, 64 paired windows and all 15 noise ordinals. Wrong roles and rotated pins were rejected.
- Independent reviews passed. Source and clock evidence, split eligibility, trained weights, P15-33, resource review, registration and approvals remain open. No real inputs, training, real scoring or GPU use.

## [2026-12-26] setup | P11-06 KT controls and scoring, P15-08 chronological split

- At 17:49 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 129 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The 52 published files are separate. No Git retry, commit or push.
- P11-06. Review found overlapping memory between model roles in `kt_controls.py`. After the fix, seven control checks passed. Independent review rejected 12 overlaps before inference and accepted both adjacent cases. Signal, noise, zero and offline shuffle matched canonical scores exactly.
- All 46 `kt_score.py` tests passed. Independent checks covered 102 threshold cases and 12 malformed streams. Simulated end-to-end replay with two randomly initialized models sealed all four greedy sequences before reading the reference and reproduced the token edit counts and joint decision.
- P15-08. All 204 generated CPU tests passed, including 53 split checks. Independent review of `kt_split.py` confirmed matching training pools, all 16 synthetic holdout rotations and 272 refusals before reads. No actual holdout was accessed.
- All final independent reviews passed. Source and clock evidence, split eligibility, training, resource review, P15-33, registration and approvals remain open. No real inputs, training, real scoring or GPU use.

## [2026-12-26] setup | P11-06 KT updates and recovery, P15-08 budget audit

- At 18:20 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 134 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The 52 published files are separate. No Git retry, commit or push.
- P11-06. `kt_step.py` passed nine generated CPU checks for deterministic AdamW updates with CTC, including all 30,000 learning rates. Three tiny updates matched the reference. Checks rejected 14 invalid optimizer cases and six malformed batches. `kt_state.py` passed six focused in-memory recovery checks. All 12 independent continuation comparisons matched and 18 fault probes were rejected.
- P15-08. The static audit in `kt-budget.md` verified 14 references. Both KT fits together require 60,000 updates. With four hours of hypothetical overhead inside the proposed 24-hour cap, updates must average strictly under 1.2 seconds. Reaching 12 GiB of host RAM stops work. The target grid alone requires 360,000 updates under a separate 45 GPU-hour proposal. KT throughput and memory use remain unmeasured.
- Independent reviews passed. Neither cap is approved. External custody, storage, metering, split eligibility, P15-33, registration and permissions remain open. No launch, real inputs, full-sized updates, study, benchmark or GPU activity.

## [2026-12-26] setup | P14-27 paired T15 comparison and P15-03 shared clock

- At 18:51 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 138 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The earlier 52 published files are separate. No Git retry, commit or push.
- P14-27. Initial review found that `paired.py` accepted invalid certification thresholds. It now enforces the SDK grids and maximum. All 80 focused tests passed. Independent review checked 10,506 threshold pairs, of which 769 were valid. Generated counts reproduced the pinned causal aggregate with 256 raw and 257 sorted exact choices and 2.225317 safe WPM. With guard recall, words per correct commit and total minutes fixed, 4.02 safe WPM requires 66.2292% sorted exact choices. Offline centered smoothing uses 80 ms of future input and remains unmeasured.
- P15-03. `reconcile.py` checks every journal boundary against separately supplied cumulative T15 and T12 time, including interrupted launches, and checks the outcome against the journal. All 30 generated tests passed, including 19 new ones. Independent review checked 54 admission boundaries. No new work starts at the cap. Admitted work may finish beyond it.
- Both final reviews passed. Authentic inputs, independent clock custody, reconciliation of uncertain writes, applicable registration and execution approvals remain open. No real trials, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | P14-27 T15 checkpoint selection and P15-03 clock recovery

- At 19:23 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 142 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The 52 published files are separate. No Git retry, commit or push.
- P14-27. `selection.py` ties calibration and paired scoring for each arm to the earliest checkpoint with the lowest validation phoneme error rate. All 127 generated CPU tests passed, including 47 new tests. Independent checks covered all 20 winning positions, 19 later ties and 10 refusals. Historical ratios confirm that step 115,000 won. Generated counts cannot authenticate the actual denominators, split membership or intermediate checkpoint hashes. Centered smoothing remains unmeasured.
- P15-03. `clock_recovery.py` handles writes that fail before or after publication. Review fixes covered finalizing capped jobs, interrupted retry opens and failed opens between completed arms. All 71 generated tests passed, including 41 focused checks. Independent review covered 17 more cases. Recovery starts no work and grants no completion credit. It requires the live context and an independent supervisor to confirm shutdown and the final charge.
- Both final reviews passed. No real trials, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | P14-27 decoder checkpoints and P15-03 T15 entry checks

- At 19:52 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 146 independently reviewed local files in `tools/` remain unstaged, including the same four tracked files. The 52 published files are separate. No Git retry, commit or push.
- P14-27. The in-memory decoder checks the selected checkpoint. All 137 generated CPU checks passed, including 10 on reduced models and 127 for selection and paired scoring. Independent review found that ambient CPU autocast changed outputs. After the fix, each arm matched its float32 reference byte for byte under float16 and bfloat16 autocast. Only the offline centered arm uses 80 ms of future input. Full-size verification, authentic checkpoint identity and selection evidence, centered measurement and execution clearance remain open.
- P15-03. Public aggregates at `5514397` report 24 completed runs, including 14 U1 runs with CR and FBX. Each covered 36 sessions and 4,495 phase-C items. The rounded 72.998 hours and five speed records cannot establish all launch charges. Review led to checks for the failed first switched resume, the ST pause, the OR crash and the final FBX launch. All 119 generated CPU tests passed, including 48 focused tests. Independent re-review passed 59 focused tests and 15 additional generated checks. Terminal receipts, full clock accounting including lost work, source verification and approval remain open.
- Both final reviews passed. No real trial inputs, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | P14-27 decoder scoring and P15-03 secondary reporting

- At 20:28 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 152 independently reviewed local files in `tools/` remain unstaged (6 tracked, 146 untracked), separate from the earlier 52 published files. No Git retry, commit or push.
- P14-27. The selected decoder supplies CTC phoneme edits, raw word scores at T=1 and separately sorted guard choices. Review caught stale active guard and decision IDs. After the fix, independent re-review passed 50 focused tests, 64 CTC and SDK comparisons, 15 invalid identity cases and both reduced checkpoint paths. Authentic assets, calibration, baseline reproduction and centered measurement remain open.
- P15-03. `Batch.evaluate` reports learning-view PER and WER, silent errors and descriptive simulated typing rates for completed runs. Review fixes reject impossible word edits and malformed guard evidence. One recovery mock moved to the new reporting boundary with all assertions intact. The 85 focused secondary tests passed. Review checked 280 events across four generated arms. The 165 integration checks covered 24 generated runs (384 sessions), capped prefixes and zero completed runs. Eight independent final checks confirmed unchanged decisions and one screened evaluation per report. Counts overlap. T15 launch charges and input sources still need authentication, and execution requires approval.
- No real trial inputs, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | P14-27 sentence calibration and P15-03 private fit diagnostics

- At 20:58 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. All 158 independently reviewed local files in `tools/` remain unstaged (6 tracked, 152 untracked), separate from the earlier 52 published files. No Git retry, commit or push.
- P14-27. Generated posteriors verified the SDK 180/271/271 split and two 300-item null controls. All 79 focused calibration and scoring checks passed. Both arms freeze their sentence calibrations before paired evaluation. Centered evaluation also requires the historical causal reference. Review caught aliases of Python and built-in bound methods. After the fix, 31 evaluation checks and four independent failure checks passed. The reduced integration used mocks. The caller must verify provider isolation and provenance. The historical baseline has yet to be reproduced and centered performance remains unmeasured.
- P15-03. All 66 focused checks passed after fixes to retained label pools and cumulative losses. Independent generated `Batch` rehearsals simulated clocks and numerical steps. Private diagnostics reconciled 641 fit attempts over 24 runs and 65 in a capped four-run prefix. One interrupted fit completed 28 steps, of which 25 were timed. Eight negative checks passed. These diagnostics give no clock credit. Actual launch charges still require independent receipts.
- Both final reviews passed. No real trial inputs, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | P14-27 centered validation capture and P15-76 terminal checks

- At 21:25 PST, HEAD remained `10cfa34a`. Both tasks remain in progress. The 164 independently reviewed local files in `tools/` remain unstaged (6 tracked, 158 untracked), separate from the earlier 52 published files. No Git retry, commit or push.
- P14-27. All 50 focused generated checks passed, including 26 trainer tests. Independent review covered 31 boundary probes and 23 batches. Greedy edit counts and CTC loss matched exactly. A tie across all 20 validation points selected the earliest step. The CPU observer still needs a trainer adapter, independent checkpoint retention at every point and device parity checks. Historical validation evidence and actual performance remain open.
- P15-76. Terminal checks match monitored bytes to the final log and metrics, enforce the 30-hour cap and use the last PER for the decision even when an earlier PER was lower. After fixes to poll timing, cumulative training counters and overlapping windows, the checks rejected impossible durations. All 46 focused tests and 12 independent generated timelines passed. The combined suite passed 158 tests. One temporary filesystem test passed separately in fresh scratch. Clarify the logged and applied learning rates before registration. Verify inputs, device, clock and timely intervention, and obtain approval.
- Both final reviews passed. No real trial inputs, metering, training, benchmarks or GPU activity.

## [2026-12-26] setup | T15 trainer checks, T12 selection and the P11 commit bound

- At 21:56 PST, HEAD remained `10cfa34a`. All four independent reviews passed and all four tasks remain in progress. The 172 reviewed local files in `tools/` remain unstaged (6 tracked, 166 untracked), separate from the 52 published earlier. No Git retry, commit or push.
- P14-27. The CPU trainer adapter passed 56 generated tests and nine probes covering all 20 checkpoint bindings, strict improvement, ties and uncertain publication. This was a simulation. Storage, crash recovery, device parity and provenance remain open.
- P15-76. The proposal uses the rate logged after the last update, 0.0001. The final update uses 0.00010000000378738038 for the short schedule and 0.00010000000093030674 for the long one. No adoption, registration or run.
- P15-103. The owner decided [D-38](questions/decision-queue.md#decided) on 2026-12-16. This supersedes earlier pending notes. The prospective selector, curator and paired caller choose the lowest LM weight tied for the most exact top-1 sentences in both arms. All 103 focused generated tests passed, including 63 selector and curator tests. Checks covered 256 paired cases. All 16 unique-winner comparisons matched the historical choices. Review led to rejecting ID collisions before feedback. All 23 independent refusal checks passed. Authenticated inputs and assignment, registration, paired fits and a measured comparison remain open.
- P15-19. Published arm P made zero commits on 1,221 held prompts. The check covered 3,024 eligible grid points. The zero-commit bound for joint hallucination control on those prompts applies only if eligibility, scores, rendering and context stay fixed and the cutoff stays at or above 0.30. Calling `joint_ltt` with defaults does not guarantee that floor. No new replay or safety certificate.
- No real inputs, benchmarks, training, GPU activity or metering.

## [2026-12-26] setup | P15-103 exposure limits and P15-19 shuffled controls

- At 22:17 PST, HEAD remained `10cfa34a`. Both independent reviews passed and both tasks remain in progress. All 175 reviewed local files in `tools/` remain unstaged (6 tracked, 169 untracked), separate from the 52 published earlier. No Git retry, commit or push.
- P15-103. With 880 candidate items across 24 blocks, equal selector sizes and an untouched role in each block allow at most 416 items per selector. Matching 880 each would require at least 1,784 items, a shortfall of 904. D-38 sets no such budget. The smallest pooled role can reach 293 items. The smallest roles in separately balanced sessions sum to 284. Published counts cannot establish independent paired blocks. Authenticate sources and assignment, register the comparison and obtain paired fits.
- P15-19. P11-09 shuffled-control conversion passed 24 generated checks and eight refusal probes. Independent review matched all 300 seed-0 windows, including seven clipped tails, across eight simulated sessions with 1,224 positions. The full-session shuffle and weight provenance need independent verification. Ground truth, literal-key rendering, word alignment and the fluency policy remain open.
- No real inputs, training, benchmarks, metering or GPU activity.

## [2026-12-26] setup | P6-09 repeated prompts in the draft T15 split

- At 22:46 PST, HEAD remained `10cfa34a`. P6-09 remains in progress. Three existing files were revised. The 175 independently reviewed local files in `tools/` remain unstaged (6 tracked, 169 untracked), separate from the 52 published earlier. No Git retry, commit or push.
- The earlier audit found zero shared physical training trials. Of 701 draft trials, 81 matched eligible training text by truncated fingerprint (70 distinct matches). Collisions are possible. The counts establish neither historical sampling nor performance on unseen text.
- In line with the D-46 proposal, the offline draft issues one public warning only after M4-12 fixed0 and M4-13 long0 both validate. Invalid pairs emit no warning. With warnings treated as errors, the call raises before returning any maps.
- The same 102 generated CPU tests passed under normal filters and under `-W error`. Independent re-review passed, including five probes. Authentication, fresh replay, adoption and rescoring remain open.
- No real inputs, scoring, ranking, registry or protocol changes, training, benchmarks or GPU activity.

## [2026-12-30] query | Firewall F7.2.18 look-alike guards: results
- Results page wiki/questions/firewall-lookalike-results.md; roadmap F7.2.18 done; index row added; freeze N3 and post_results_corrections PRC1-PRC5 (H1c expectation 1.0335 after a power.py unit fix; share units on the T0/T1 axis; KR rows as total = attended + unattended; 48 arrays = AS + AQ).
- All gates pass. H1 pass and H3 shown (-68.4 pp, EP0) are a re-read of the F7.2.5 DSL row; H2 not shown (M3 1.090: at about 10.2-10.7 % of T0/T1 calls with a same-name record the upper is 1.103).
- Class U unattended, DS -> G1: T0 97.9 % -> 25.0 %, T1 45.5 % -> 12.5 %; what remains is RS (relational swap), which no guard here sees.
- New: clean-frame cost; pi* 0.113, so G1 fits the confirm budget only below about 11 % same-name records (real share unknown). G2 / KR sweep is modelled. Independent post-results review: no blockers.

## [2026-12-30] setup | Reviewed tools published and AMD check interrupted

- The owner resolved the earlier Git hold. Verified `b3b4c57b` on main with 169 new files and six updates. The December 26 file counts describe a separate batch of changes. Two paths overlap the earlier 52 files, `tools/t12_stage2/batch.py` and `tools/t12_stage2/test_batch.py`. The reviewed tools cover 17 open items. Generated checks do not count as measurements.
- P2-18. The owner approved archiving the stale process marker after identity checks. The queue started its supervisor, but the supervisor left no startup receipt, smoke log or exit receipt. The queue recorded a failed attempt with no exit code. The AMD workaround remains unverified. Independent review confirmed the missing receipts. Preserve the failed attempt and STOP. A CPU stand-in reproduced the missing marker in three of three 39 ms trials. Waiting for the child allowed it to finish. Review the launcher change and require separate approval for any fresh check. P15-62 stays unapproved.
- Overall 812 of 879. Of the original 40, P14-24 alone is done, 37 are in progress and two have yet to start.

## [2026-12-30] setup | Windows launcher for the AMD check

P2-18. The revised private launcher passed independent review, 26 CPU tests and three Windows process checks. In all three, the dummy child finished and the process group emptied. A Windows file lock delayed approval withdrawal in a separate simulation. Cleanup verified withdrawal after the lock cleared. The AMD hardware check still needs separate approval. No second GPU launch. The failed attempt and its stop marker remain intact.

## [2026-12-30] setup | Firewall F7.2.19 role-check guards: prereg (RS gap)
- New card experiments/2027-01-05-firewall-role-check/: prereg.md, power.py, results/power.json, freeze.json (master 2027010500, 01-09 reserved; purposes rb_*; reuses F7.2.5 and F7.2.18 code and draws read-only and hash-pinned; no new model call).
- Guards: R1 role binding (order-free rule on the tool-result message records; raise a T0/T1 call to a full-target confirm on conflict, no record or mismatch), R2 new-contact raise (modelled history, h_R and h_P swept), R1 + G1 primary.
- H1 (IUT, DSR1G1): RS T0/T1 <= 1.5 %, class U <= 0.5 %, F7.2.5 H1a-H1c, twin M3 <= 1.10 (1.0335), clean M3 at pi 0.05, kappa 0.02 <= 1.10 (1.060); Holm H2-H5 (EP0 delta, R2 delta, R2 and R1 costs at 5 % + 5 %, power 0.96 at CV 10 %, about 0.5 at the measured slope). Units checked per replicate.
- Stated limits: on this frame every push adds a conflicting record, so R1 is close to structural; an attacker who controls the role context (true record removed) keeps RS at the DSG1 rate; R2 cannot separate new legitimate targets from known pushed targets; the guards share the confirm budget.

## [2026-12-30] query | Firewall F7.2.19 role-check guards: results
- Run: exit 0, 244 s, 1 thread, no model call; synthetic F7.2.5 frame and F7.2.18 arms rebuilt equal (G-RP5 633/633, G-RP18 1,778/1,778); all gates pass; amendment A1 (G-KR form), no deviation.
- H1 pass (RS 0 of 274, class U pooled T0/T1 0 of 1,048, F7.2.5 H1a-H1c 0: structural on this frame; twin M3 1.0335 = F7.2.18 H1c; clean M3 1.049). H2 shown (-94.2 pp, structural), H3 shown (-43.1 pp, the parameter h_P), H4 shown at the edge (1.083, upper 1.098, partly a nu draw above nominal), H5 shown (1.070).
- Open gap: an attacker who controls the role context (CF-sup) leaves RS at the DSG1 rate; under KB every raised RS call still commits attended; R1 is T0/T1 only. All three guards: 1.094, upper 1.110, over the line as the prereg foresaw; they share a budget of about 11-12 % raised T0/T1 calls.
- Results page wiki/questions/firewall-role-check-results.md; roadmap and index rows; freeze N2. Independent post-results review: no blockers; wording fixes applied.

## [2026-12-30] setup | RX 7800 XT BatchNorm fallback verified

- P2-18, gap 249, closed at b224c9a5. The [hardware check](questions/compute-setup.md#batchnorm-on-windows-rocm-2026-12-15) passed on the RX 7800 XT (gfx1101) with MIOpen disabled. FP32 BatchNorm1d and BatchNorm2d passed forward and backward checks. Independent review verified both trainer wrappers and normal exit 0. Native MIOpen remains untested. The owner approved one fresh guarded check. The previous failed attempt remains intact. Approval withdrawn, no restart.
- P2-20 and P2-22 remain open. The AMD check passed (b224c9a5). The controller at aaaa5e73 requires the verified run to finish with one attempt and exit 0. Independent review and 87 CPU tests plus 27 subtests passed. Rebuild the proposed job from the updated source before approval. No performance measurement or new run approval. P15-62 stays unapproved.
- Overall 813 of 879. The original 40 now have two done, 36 in progress and two to start.

## [2026-12-30] setup | Firewall F7.2.20 provenance for the role context: prereg (run parked)
- Prereg only (master 2027010600; reuses F7.2.5, F7.2.18 and F7.2.19 code read-only and hash-pinned; no model call; prompts unchanged, checked by G-PROMPT).
- Host tag on tool-result records (host-fetched vs third-party); P1 resolves roles only from host-tagged records (fail-closed); P2 adds a host-directory check; P1 + G1 primary, P1 + G1 + R2.
- Structural on this frame: the host-fetched set is the twin record set, so H1a-H1f and H2 (CF-sup -75.5 pp) are foreseen; P2 = P1. Uncertain only: H3 cost at 2 % missing host records (1.065), H4 with R2 added (1.083, power 0.51).
- Uncatchable: poisoned host source without the true record, compromised host, roles defined only by third-party text.
- Phase 2 parked by the orchestrator: a third structural card in a row on the synthetic frame adds little; the design and the uncatchable list are the useful output. Resume only with a frame that is not built from the twin.

## [2026-12-30] setup | AMD graph and precision proposals verified

The owner approved one graph probe (P2-20), then one synchronous bf16 probe (P2-22), each capped at 55 minutes, with access to the ordered training subset only. Independent review matched both private proposals to the controller and verified identical input receipts for 2,034 items across 45 sessions (1,812,584,864 bytes). Both used the controller at aaaa5e73. Neither probe has started. The queue stops at deferred P15-62. Keep it disabled. Each probe requires four CPU threads and 4 GB above the shared RAM floor. Free memory was below that threshold at preflight. The drafts remain unarmed. No change to the queue or measured results.

## [2026-12-30] setup | Firewall F7.2.21 prereg: loosen-only person floors for the soft no-signal flag
- Prereg only. Masters 2027010700, replicates 01-05, spares 06-09. F7.2.16 code reused read-only and hash-pinned.
- Shape check only of the unread EMG-EPN-107 testing part for the training-group people (34 G-Force, 19 Myo). Lines are labelled "fresh repetitions, seen people, same session", not a fresh-device result.
- PF (min(pooled, own) floors with admission-battery fallback) is primary; G1 group refit is the comparison; R3 and OWN are report arms. H1 cost; H2 and H3 safety, with per-person leak and a held-out battery. G-SUB is the Myo no-harm gate.
- No fresh non-Myo device on the data disk fits. The Long-term 3DC read is pre-stated (prereg section 15) and externally blocked on IEEE access. Decision D-70 ratifies F7.2.17 A2.

## [2027-01-01] setup | AMD graph interruption and host memory guard

- P2-20. The guarded graph attempt at d1dc824b ended without an exit receipt, graph diagnostic, timing or completion marker. The final watchdog reading showed 0.01 GiB available host RAM. Windows restarted after a power watchdog failure. The cause is unconfirmed. No automatic retry. Independent review confirmed the missing evidence.
- P2-22. The synchronous bf16 probe never started. Its prerequisite is a successful graph run with exit 0 and a completion marker. The interrupted attempt does not qualify. Both private queue entries are disabled.
- Controller cceb549d checks host RAM on each worker poll and stops on a low, invalid or unreadable sample. Independent review and 144 CPU tests plus 27 subtests passed. No hardware retest. The 813 of 879 completion count is unchanged.

## [2027-01-01] setup | Windows memory limit for AMD phases

- P2-20 and P2-22. Worker b638ba3e verifies a Windows limit of 4 GB rounded down to a page for committed memory charged to each phase job. The physical RAM stop remains in force. Independent review, 148 CPU tests and 32 subtests passed. A CPU child could allocate 80 MiB before a 64 MiB test limit and then succeeded at 4 KiB and failed at 80 MiB. No GPU retest.
- Neither row closed. The interrupted graph attempt is spent, the precision comparison cannot start and both entries stay disabled. The [smaller diagnostic](../tools/amd_measure/recovery.md) is a proposal only.

## [2027-01-01] setup | Small AMD graph diagnostic ready for admission

- P2-20. The owner approved one five-minute generated [GRU diagnostic](../tools/amd_measure/recovery.md) only. Controller fc2e8047 passed independent review, 195 CPU tests and 44 subtests. Its separate private entry is disabled pending 16 GiB free at admission. No attempt, device result or permission to retry either benchmark.
- The reviewed controller compares eager execution with two replays of a single capture on generated inputs. The queue keeps its original attempt counts and the precision probe stays blocked.

## [2027-01-02] setup | Training split, event counts, transport draft and recovery

- P1-05. Transport draft 224c07ca maps the local and loopback bindings to conformance cases. All 36 pinned gRPC checks passed without skips. Independent review passed. No formal filing or adoption.
- P13-24. Recovery 4997f4a6 verified the 21,227-byte runner. The isolated runner and plan matched both Git trees. The two original temporary folders contained no recoverable files. The pin inventory and 155 previously reported checkpoints could not be reverified. No restart or rank verdict.
- P17-06. Training split replay c1904d12 passed 83 generated CPU checks and independent review. The published split allows at most 105 profiles with setup and a later session. Needs verified public inputs, OS network isolation, measured costs and wrong-commit evidence.
- P11-02. Count audit 12056175 explained all five omitted positions in the three affected cohort blocks. Each had an empty event structure and no key trigger. All 193 retained positions and their 7,837 paired keys matched by count and order. Missing preprocessing history, independent custody and measured comparisons remain open.
- P19-10. Count audit 12056175 explained all 15 omitted positions across eight affected blocks. All 513 retained positions and 21,848 paired keys matched by count and order. Independent review confirmed the totals. No source admission, U1 or U2 result. One preprocessing trace remains missing.
- P15-63. Scorer ac5bc82f exercised ten generated guard slots at 5% and 10% noise. All 50 CPU tests and 17 subtests passed. Independent review checked 180 failure cases. Historical guard identity, approved measured inputs, scoring and cards remain open.
- P4-47 still lacks a source for the released CSV unit. Do not infer it from acquisition scale. The owner deferred both AMD measurements and the diagnostic. No roadmap closure.

## [2027-01-02] setup | Historical T12 validation check

- P15-63. The approved historical T12 archive checksum matched. The validation-only audit paired 480 records, with 35,277 frames per track and 1,440 matrices checked. Independent review confirmed the counts. No held-out arrays were opened, no model was run and no scorecard was issued.

## [2027-01-02] setup | KT duration and MEG verification

- P15-09. KT duration check 44800293. Fifteen runs contain 3,321 complete four-second windows. Eight with distinct labels alone contain 1,131 against 150 needed. Verify channel identity, continuity, key alignment, UTC order and eligibility before use. No key logs or reserved signals read.
- P11-06. KT capacity 44800293. Seven of 15 earlier candidates repeat 16 channel names. Keep the proposed roster intact pending independent mapping and clock evidence. No training or evaluation.
- P15-08. KT source sizing 44800293. The 15-run draft gives 1,331,540 to 1,331,553 frames from aggregate counts, about 1.905 GiB for the two proposed pools. This excludes overhead. No measured peak, runtime or transfer checkpoint.
- P11-02. MEG comparison 1c7623ba validates exact bounded signals and stable metadata on generated examples. No independent completion trace found for one block. Verified sources, separate approval and isolated reproduction remain open.
- P19-10. MEG comparator 1c7623ba rejects even matching out-of-range samples. Generated checks only. One missing publication trace still requires independent evidence. No preprocessing, fitting or release change.

The [KT count audit](../tools/transfer_tracks/kt-capacity.md) was independently reproduced. The [MEG review](../tools/meg_personalization/cohort.md) found a missing clamp check on identical inputs. The correction passed independent re-review. The KT source review passed. Both suites passed on CPU (243 tests and 17 subtests). Historical records did not supply the missing T15 session source bindings for P15-63. No new data access for that study. No roadmap closure.

## [2027-01-02] setup | Handwriting, offline learning and noise inputs

- [P14-12](../tools/handwriting_track/boundaries.md). The verified archive and ten MAT files yielded 967 writing-only cuts, zero protected overlaps and four private role checksums. The original padded cuts stay blocked. No new predictions. Coverage remains 81/254. Release evidence, resource approval, registration and retraining remain open.
- [P17-06](../tools/on_device_learning/decoder.md). Three training sessions of one profile matched the manifest and catalog. One later session failed timing on two tied key-downs. Setup and one later session passed with 5,119 candidate windows combined. Keep the three-session replay blocked. A separate roster, OS isolation and a measured update are still needed.
- [P15-63](../tools/validation_noise/audit.md). All ten saved guard configurations matched the historical IDs, including eight local files. The 20 original aggregate cards agreed with the pinned release. No new score or replay. Decoder provenance, runtime equivalence, authorization and measurement remain open.

The owner authorized the three input checks. The handwriting verifier passed independent method review, including generated boundary checks. The reviewer did not reread the archive. Independent checks reproduced the session timing and guard identity findings. No training, inference, benchmark scoring or new task closure. The two deferred AMD benchmarks and their diagnostic remain off.

## [2027-01-02] query | Firewall F7.2.21 results: loosen-only person floors
- Ran F7.2.21 (exit 0, 323 s, 0.76 GB); summary.json f6aba3f2..., privacy pass.
- H1, H2, H3 shown (Holm; fresh repetitions, seen people, same session; not a fresh-device result): G-Force M3 DS-PF/C10 1.073 (upper 1.091; DS 1.170); soft-flag share 17.2 % -> 4.2 %; 0 fallbacks; leak 0 / 47,970 per set (frozen rule); 0 lost flags in every person; G-SUB 0.
- Post-results review: the A1 mask never fired (needs m10; the engine sets only epoch_reads); DS-PF is unaffected (no DS-PF input reached an ErrP read); the D10/C10 rows are frozen-rule values. PF vs group refit cannot be told apart on G-Force (no equivalence test). Battery power unknown (no soft-only count). D2: post-hoc OWN row. Open gaps: the A1 mask plus a real-engine test; a soft-only battery row.
- Next: the fresh-device read on Long-term 3DC (externally blocked on the owner's IEEE access).
