---
title: Ghost layer — next-day recall and search test for the work log (protocol)
type: question
tags: [ghost-layer, protocol, preregistration, memory, recall, work-log, gaze, eeg, null-control, privacy]
sources: [ren-2025-gaze-archive, ghosh-2025-memento]
updated: 2026-12-19
---

# Next-day recall and search test for the brain-indexed work log

**Roadmap:** [P21-14](roadmap-standard.md#p21-14-recall-test-design-for-the-work-log) (this page), used by [P21-20](roadmap-standard.md#p21-20-work-log-v1-with-eeg-and-a-next-day-recall-self-test) and later [P21-21](roadmap-standard.md#p21-21-small-study-with-volunteers). Work card C8 in the [work split](ghost-layer-work-split.md).

**Status:** protocol draft, 2026-12-19. No session has run. No data exist. Before the first session, this text is copied to `experiments/<date>-ghost-recall/preregistration.md` and frozen with a SHA-256 sidecar, as in the other experiment folders. After the freeze, changes go into a dated amendment file only.

**Question:** does a ghost-layer work log help a person remember and find yesterday's important moments better than (a) recording everything with LLM search, (b) gaze-only selection, and a random selection at the same storage budget? In Phase 1: does EEG add to the webcam-only ghost layer?

## Why this design
The closest work measures the wrong thing or leaves out a baseline ([competitors](ghost-layer-competitors.md#what-each-one-really-shows)):

| Work | Gap that this protocol closes |
|---|---|
| [Gaze Archive](../sources/ren-2025-gaze-archive.md) | Its "recall accuracy" is the **system's** QA accuracy, not human memory. The 0.85 vs 0.63 result is 26 records from 3 people, no test. Here the primary outcome is **human** recall |
| [Memento](../sources/ghosh-2025-memento.md) | Has no-aid, all-frames, random and CV baselines, but **no gaze-only arm**, and 5-minute memory only. Here: gaze-only arm, next-day test |
| Both | No null for the **signal**. Here: random selection and a time-shifted (shuffled) ghost score at the same budget |

> **Our take:** Gaze + an explicit trigger is already fast and cheap. A body signal can only add value where the person does **not** press "keep" by hand. So every arm has the same manual "keep" hotkey, and a key secondary outcome counts only the targets that the person did not keep by hand.

## Arms
All selection arms keep the same number of moments per hour (the **budget K**, see [Matched budget](#matched-budget)). The manual hotkey works the same way in every arm. Its moments count against K.

| Arm | Selection rule | Signals | Phase |
|---|---|---|---|
| **(a) Record-everything + LLM search** | Keep every moment. No selection. LLM search over the full log | Screen events, text snapshots, AI actions | 0 |
| **(b) Gaze-only** (Gaze Archive line) | Hotkey moments, then fill the budget with the longest gaze-dwell moments | Webcam gaze, hotkey | 0 |
| **(c) Ghost layer, webcam-only** | Hotkey moments, then fill the budget with the highest ghost scores (`mattered`, `surprise`, `attention`, each with its confidence; abstained events give no score) | Webcam gaze, blink, face; screen and AI-action markers | 0 |
| **(d) Ghost layer + EEG** | As (c), with EEG detectors added to the score | (c) + EEG (Kit C) | 1 (blocked by [P21-15](roadmap-standard.md#p21-15-kit-c-purchase-and-setup) and [P21-18](roadmap-standard.md#p21-18-deciding-experiment-on-own-data)) |
| **(r) Random null** | Hotkey moments, then fill the budget at random (fixed seed per session) | Hotkey | 0 |

The ghost score function of (c) and (d) is frozen before the first session. It is not tuned on any session of this protocol.

## Task: one recorded work session
| Item | Choice |
|---|---|
| Length | 60 minutes, one sitting, fixed |
| Work | A realistic desktop task: read a set of documents, use an AI assistant, write a short report (about 500 words) on a given topic |
| Material sets | At least 8 matched sets (same length, same number of documents, similar difficulty). One set per session. Each set is used once |
| Moments | The log cuts the session into **10-second candidate moments** (360 per session). A kept moment stores derived events plus a short text record: time, app, window title, and a text snippet of the screen |
| Planted targets | **12 per session**, at random times (at least 3 minutes apart): 4 **AI-error** moments (the assistant makes a planted wrong edit), 4 **key-fact** moments (a unique fact in a document, needed later in the report), 4 **incidental** moments (a pop-up note with a unique detail). Each target has a marker with its true time |
| Blind plants | A script places the targets from a seed that the participant does not see. The participant knows that targets exist, but not which ones or when |
| Evening review | 5 minutes, same for every arm, 2–4 h after the session. The person looks at the arm's kept moments. Arm (a) shows an LLM summary of the full log, cut to the same length as the other arms' lists |

## Next-day test
Run 24 h ± 4 h after the session end. Order is fixed: free recall, then cued recall, then search. No log access before the search task.

| Part | What the person does | Score |
|---|---|---|
| **1. Free recall** (5 min) | Writes everything they remember from the session, no aid | Targets recalled with the correct detail / 12, scored with a fixed rubric |
| **2. Cued recall** (primary) | Sees the arm's kept-moment list with **the answer detail hidden** (time, app, title only). For each of the 12 targets, answers one question about a detail from memory | Correct answers / 12. The cue never contains the answer, so this is human memory, not system QA |
| **3. Search task** | Answers 10 questions (6 on targets, 4 on non-target details) with the arm's own search tool. Cap 120 s per question | Correct answers; time to a correct answer |

Rubric scoring uses a fixed LLM judge prompt and the target list. The owner checks a random 20% of the scores by hand. Disagreements are reported.

## Outcomes
| Rank | Outcome | Unit |
|---|---|---|
| **Primary** | **Cued-recall accuracy on targets** (human) | Proportion of 12 per session |
| Key secondary | Cued-recall accuracy on targets **not kept by the hotkey** | Proportion |
| Secondary | Free-recall accuracy on targets (human) | Proportion of 12 |
| Secondary | Search accuracy and median time to a correct answer | Proportion; seconds |
| Secondary | Storage size per hour on disk | MB |
| Secondary | Number of kept moments (must equal K for b, c, d, r) | Count |
| Selection metric (system-level, not memory) | **Target coverage**: share of the 12 targets inside the kept set | Proportion |
| Safety | Calibration error of the ghost events on planted targets; abstain rate | ECE; proportion |

Target coverage is a system measure. It is never reported as "recall". It has one advantage: every selection rule can be **replayed offline** on the derived events of every session, so coverage is paired across arms on the same data.

## Matched budget
- **K = 24 kept moments per hour** (2 × the number of targets; 6.7% of the 360 candidates). Expected random coverage without the hotkey: 24 / 360 ≈ 0.067 per target.
- Arms (b), (c), (d) and (r) keep exactly K. Arm (a) keeps all 360 and is reported with its storage, as the ceiling.
- A sensitivity analysis repeats the coverage replay at K = 12 and K = 48.

## Hypotheses
| ID | Claim | Direction | Test level |
|---|---|---|---|
| **H1 (primary)** | (c) gives higher cued-recall accuracy than (r) at the same K | c > r | Study (confirmatory); pilot (descriptive) |
| H2 | (c) gives higher cued-recall accuracy than (b) | c > b | Study (confirmatory, after H1 in the fixed sequence) |
| H3 | (c) gives higher target coverage than (r) and (b) | c > r, c > b | Pilot (offline replay, paired) |
| H4 | (d) gives higher cued-recall accuracy and coverage than (c) | d > c | Phase 1 only; also needs (d) to beat its artefact-only null |
| H5 | (a) gives the highest search accuracy, with 10× or more the storage of (c) (Gaze Archive real world: lifelogging 1063.65 MB vs 5.36 MB, [source](../sources/ren-2025-gaze-archive.md), 6.6.4) | a ≥ c on accuracy; a > c on storage | Descriptive |
| H6 | Search time differs between (a) and (c) | Two-sided | Descriptive |

> **Our take:** H2 is the hard one. Webcam gaze is part of (c), so (c) vs (b) tests what blink, face and the AI-action markers add to gaze. If H2 fails, the ghost layer is a gaze tool for memory, and that result is reported as it is.

## Null controls
| Null | Purpose | Arm used |
|---|---|---|
| Random selection at K (arm r) | Selection null: does any signal beat chance | All comparisons |
| Time-uniform selection (one moment every 2.5 min) | Selection null: does "spread over time" alone explain coverage | Offline replay only |
| Time-shifted ghost score (circular shift of at least 5 min, 100 shifts) | Signal null: keeps the score distribution, breaks the link to events | Offline replay of (c) and (d) |
| Artefact-only EEG features (EOG, blink, forehead and jaw EMG; from the [self-recording protocol](ghost-self-recording-protocol.md) artefact blocks) | Is "EEG" only eye and muscle activity | Offline replay of (d) |

## Sample size
**Stage 1: owner-only pilot (n = 1, multi-session).**
- Phase 0: 8 sessions, 2 per arm (a, b, c, r), on different days, in a Latin-square order. Material sets are assigned at random to sessions.
- Phase 1 ([P21-20](roadmap-standard.md#p21-20-work-log-v1-with-eeg-and-a-next-day-recall-self-test)): 8 more sessions, 2 per arm (b, c, d, r), with the EEG cap worn in **every** session, so that the cap is not a difference between arms.
- With 2 sessions per arm, the human outcomes have 24 target questions per arm. That is too few for a confirmatory test. The pilot reports human outcomes as descriptive numbers with session-bootstrap intervals. Coverage (H3) is paired over all 8 (or 16) sessions and gives the only pilot test.
- The pilot also measures the spread of the paired difference, for the study's sample size.

**Stage 2: study with other people (externally blocked:** ethics review and volunteers, [P21-21](roadmap-standard.md#p21-21-small-study-with-volunteers)).
- Within-subjects: each person does one session per arm (4 sessions), Latin-square order.
- Planning assumption (replace with pilot numbers before the freeze): difference in cued-recall accuracy c − r of 0.10, SD of the paired difference 0.20 (d = 0.5). One-sided paired test, α = 0.05, power 0.80: n ≈ 27.
- With 10 people (the low end of P21-21), the smallest detectable effect at 80% power is about d = 0.79 (a difference of about 0.16 at SD 0.20).

## Analysis plan
**Pilot (Stage 1)**
1. H3: for each session, replay every selection rule on the stored derived events. Paired difference in coverage, c − r and c − b, over sessions. Exact sign-flip permutation test over sessions, one-sided, α = 0.05; Holm correction for the two comparisons. Report the time-shifted null distribution.
2. Human outcomes: per arm, mean cued-recall, free-recall and search accuracy with session-bootstrap 95% intervals. No p-values.
3. Storage and kept-moment counts per arm.

**Study (Stage 2)**
1. **Primary test (H1):** paired one-sided t-test of per-person cued-recall accuracy, c − r, α = 0.05. If the paired differences are clearly not normal (Shapiro-Wilk p < 0.01), use the Wilcoxon signed-rank test instead. This switch rule is fixed now.
2. **H2** in a fixed sequence: test c − b only if H1 passes, at α = 0.05.
3. Secondary: mixed-effects logistic regression on single target questions (fixed: arm, target type, session order; random: person intercept). Key secondary: the same on targets not kept by the hotkey.
4. H4 (Phase 1 data): (d) − (c), only if (d) also beats the artefact-only null in coverage replay. This links to the [P21-18](roadmap-standard.md#p21-18-deciding-experiment-on-own-data) decision rule.
5. Missing tests (a missed next-day window) are reported. They are not filled in.

## Stop rules
| Rule | Action |
|---|---|
| Discomfort, fatigue or a privacy concern of the participant | Stop the session at once. The session is excluded and may be repeated with a new material set |
| Plant leak: the participant sees the target list or seed before the next-day test | Exclude the session. Repeat with a new set |
| Privacy defect: a raw webcam frame, or screen content from a non-(a) arm, is found on disk | Stop all sessions. Delete the files. Fix and test the code before the next session |
| Timing: next-day test outside 24 h ± 4 h | The session is kept but flagged; it is left out of the primary analysis |
| Futility (pilot): after the 8 Phase 0 sessions, (c) coverage is not above the 95th percentile of the time-shifted null | Report the negative result. Do not start the Phase 1 or study arms for (c) without a new frozen score |
| Cap | At most 12 Phase 0 and 12 Phase 1 pilot sessions, including repeats |
| No success stop | No early stop for a good result. All planned sessions run |

## Threats to validity
| Threat | Effect | What we do |
|---|---|---|
| Owner is also the designer (pilot) | Knows that targets exist; may watch for them | Blind plants from a hidden seed; key secondary on non-hotkey targets; the study (Stage 2) removes this |
| Practice across sessions | Later sessions better | Latin-square order; session order in the model |
| Material sets differ | Arm effect mixed with difficulty | Matched sets; random assignment; set as a factor in the study |
| Planted targets are artificial | May not match what really matters to a person | Three target types; report by type |
| Webcam gaze is coarse | Weakens (b) and (c) equally | Same gaze bridge in both; report gaze quality per session |
| LLM judge errors | Score noise | Fixed prompt; 20% hand check; report agreement |
| EEG cap in Phase 1 | Discomfort changes attention | Cap worn in every Phase 1 arm |
| Arm (a) is not a fair product comparison | It stores screen content, which other arms do not | Reported as a ceiling, not as a competitor arm on privacy |
| n = 1 pilot | Not general | Pilot is descriptive for human outcomes; the claim waits for Stage 2 |

## Privacy
The [P21-03](roadmap-standard.md#p21-03-privacy-defaults-and-data-flow-page) defaults apply ([north star, privacy by design](north-star.md#privacy-by-design)).
- Local only. No cloud, no telemetry. The LLM for search and summaries runs locally, or the owner opts in to a named provider for the pilot.
- Arms (b), (c), (d), (r) store **derived events only** (state events, gaze dwell, markers) plus the short text record of each kept moment. No webcam video is stored in any arm.
- Arm (a) stores screen snapshots, because it is the "record everything" ceiling. This is the explicit "raw on request" case. Pilot only: local, encrypted, deleted after scoring.
- No outputs named "emotion".
- The repo gets aggregate results only (per-arm numbers, coverage tables). Never screen text, recall answers or raw streams.
- Stage 2 needs consent forms and ethics review before any session.

## Open choices for the owner
1. **Hotkey in all arms** (default: yes). "No" would make (b) a pure gaze arm, but then no arm matches Gaze Archive's explicit trigger.
2. **Budget K** (default: 24 per hour).
3. **Task type** (default: read + AI assistant + short report). An alternative is a coding task.
4. **Who makes the plants** (default: a script with a hidden seed). A second person would be more blind.
5. **Arm (a) in the owner pilot**: it stores screen content locally for a short time. Keep it (default) or replace it by a text-only log.
6. **Pilot length** (default: 8 + 8 sessions).
