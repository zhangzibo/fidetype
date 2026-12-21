---
title: Ghost layer work split (Claude lane and Codex lane)
type: question
tags: [ghost-layer, roadmap, lanes, codex, claude]
sources: []
updated: 2026-12-19
---

# Ghost layer work split (Claude lane and Codex lane)

Owner request (2026-12-19): split the [P21 ghost layer](roadmap-standard.md#p21-ghost-layer-added-2026-12-19-leads) Phase 0 work into measurable pieces. Each piece has one owner, a clear action, and a done check. A worker can start a piece with no other context and without waiting for the other lane.

## How the split works

```
            Codex lane (engineering)                    Claude lane (science)
  sensors -> bridges -> pipeline -> storage/app     public data -> detectors -> evidence
                         |                                   |
                         +------ contract.py (frozen) -------+
                          Epoch in  ->  Detector.predict  ->  StateEvent out
```

| Rule | What it means |
|---|---|
| One contract | [`src/fidetype/ghost/contract.py`](../../src/fidetype/ghost/contract.py) (contract v1) defines `Epoch`, `Detector`, `StateEvent` and the closed `STATE_NAMES` list. Both lanes import it. **Neither lane edits it.** A change needs a new contract version, agreed by the owner here. |
| No waiting | Codex builds and tests the pipeline with `ConstantDetector` (a stub). Claude builds and tests detectors on offline `Epoch` objects. Real detectors plug in later with no code change, because they follow the `Detector` protocol. |
| Disjoint files | Each lane writes only in its own paths (table below). |
| Shared records | Each lane changes only its own item rows in `wiki/progress/tracker.json` and its own item sections in `roadmap-standard.md`. Commit with `node tools/session/commit.js` (it pulls first). |
| Ground rules | [AGENTS.md](../../AGENTS.md) applies: no raw data, sentence texts, weights, PDFs or secrets in git; CPU runs set `OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1`; never use `uv`; non-commercial data gives "internal benchmark" results only. |

| Lane | May write | Must not write |
|---|---|---|
| **Claude (science)** | `src/fidetype/ghost/detectors/`, `tests/test_ghost_detectors_*.py`, `experiments/2026-12-*-ghost-*/`, `wiki/questions/ghost-*.md` (own results), `wiki/entities/` dataset pages | `src/fidetype/ghost/io/`, `tools/ghost/`, `apps/ghost-*`, spec and SDK files, `contract.py` |
| **Codex (engineering)** | `src/fidetype/ghost/io/`, `tools/ghost/`, `apps/ghost-*/`, `tests/test_ghost_io_*.py`, `spec/` and `semconv` entries for the state event, `sdk/typescript/`, `sdk/rust/` ghost files, `docs/ghost-*.md` | `src/fidetype/ghost/detectors/`, `experiments/`, `contract.py` |

## Work cards

Each card is a full brief. Copy the card into a fresh worker. "Done check" is the measurable finish line.

### Claude lane (science)

| Card | Action | Output | Done check |
|---|---|---|---|
| **C1** (P21-04) Data | Download bigP3BCI, EEGEyeNet, STEW (CC BY), PhysioNet EEGMMI (ODC-By), BNCI 013-2015 ErrP (non-commercial) to the data root (`data/` junction, git-ignored). Ask the owner first if the total is over 50 GB. | One entity page per dataset with licence and a "commercial use: yes / no" line; a provenance file that marks NC sets. | Each set loads in a smoke script; `git status` shows no data files. |
| **C2** (P21-07) Error detector | ErrP while watching a machine act. xDAWN or Riemannian + LDA first, EEGNet-class second. Generic, leave-one-subject-out and subject-specific numbers. | `detectors/errp.py` implementing `Detector` (state `"error"`); results page. | Calibrated `p` + abstain; beats artefact-only and shuffled-label nulls; expected calibration error reported; NC results labelled "internal benchmark". |
| **C3** (P21-08) Surprise detector | P300 on bigP3BCI. Full montage and a 4-channel consumer subset. | `detectors/p300.py` (state `"surprise"`); results page. | Single-trial and averaged AUC, 4-channel loss, both nulls, calibration error. |
| **C4** (P21-09) "Yes" detector | Confirm gesture from wrist sEMG (KT-sEMG CC BY; Meta EMG internal only). | `detectors/emg_confirm.py` (state `"confirm"`). | False-confirm rate at a fixed detection rate on held-out people. |
| **C5** (P21-10) Workload | STEW band power + logistic regression vs blink / EOG / forehead-EMG features alone. | `detectors/workload.py` (state `"workload"`); results page. | EEG gain over the artefact-only model with a confidence interval. A negative result counts as done. |
| **C6** (P21-11) Deciding experiment | Pre-register, then run: A = AI/stimulus confidence, B = A + eye/behaviour, C = B + EEG, on EEGEyeNet and the ErrP set. Nulls: artefact-only, shuffled labels, no-signal epochs. | `experiments/2026-12-*-ghost-deciding/` with prereg, run log, results. | Incremental AUC of C over B with a session-bootstrap interval and all three nulls, or a written reason why public data cannot answer. |
| **C7** (P21-12) Calibration report | One script makes one page for all Phase 0 signals. Needs C2–C5. | `wiki/questions/ghost-calibration-report.md` (generated). | Reliability curve, calibration error, abstain rate and null result per signal. |
| **C8** (P21-14 + P21-17) Protocols | Write the recall-test protocol (vs record-everything + LLM search, vs gaze-only) and the owner-only self-recording protocol. Writing only, no data. | Two protocol pages. | Each has hypotheses, baselines, outcome measures, analysis plan and stop rules. |

Order inside the lane: C1 first (C2–C6 need data), C8 any time. C2, C3, C4 and C5 are independent of each other.

### Codex lane (engineering)

| Card | Action | Output | Done check |
|---|---|---|---|
| **X1** (P21-02) State event in the format | Put `StateEvent` (contract v1) into the spec as a draft section, add the six state names to the semconv registry, add golden conformance vectors, and read/write it in the Python, TypeScript and Rust SDKs. Do not change the fields. | Spec section, registry entries, vectors, SDK code. | Round-trip tests pass in all three SDKs against the same golden vectors; `tests/test_ghost_contract.py` still passes. |
| **X2** (P21-03) Privacy defaults | Local only, no telemetry, opt-in per signal, derived events stored by default (raw buffers only on request), delete-all in one step, encryption at rest, no "emotion" output, notice "not for workplace or school emotion monitoring". | `ghost/io/privacy.py`, data-flow page, law table page (from `references/briefings/2026-12-19-ghost-layer-components.md`). | One test per default; delete-all test leaves no ghost files on disk. |
| **X3** (P21-05) Webcam bridge | MediaPipe (or WebEyeTrack) gaze, blink and face features to an LSL outlet; every AI action, screen change and key press to an LSL marker stream. No raw video stored. | `ghost/io/webcam.py`, one start command. | A test records gaze, blink, face and marker streams on one clock; a test asserts no video frames reach disk. Runs with a recorded or synthetic camera feed in CI. |
| **X4** (P21-06) Replay pipeline | BrainFlow synthetic and playback boards to LSL; epoch around markers using each detector's `window`; call `Detector.predict`; emit `StateEvent` on its own stream; trust guard consumes it. Use `ConstantDetector` until real detectors land. | `ghost/io/pipeline.py`, `tools/ghost/replay.py`. | One command replays a recording end to end; log reports end-to-end delay (target below 100 ms excluding device and screen lag); a test swaps in any object that satisfies `Detector`. |
| **X5** (P21-13) Work log demo v0 | Desktop app: screen events, AI actions, webcam features in; ghost events with confidence; keeps top moments; answers "what did I find important yesterday?". Needs X2, X3, X4. | `apps/ghost-worklog/`. | Starts from one command with X2 defaults on; a fresh reviewer searches one recorded day; a test proves it runs with the stub detector only. |
| **X6** (P21-26) Real detectors end to end | Fit ErrP and P300 on separate training recordings. Replay held-out BNCI 013-2015 (internal benchmark only) and bigP3BCI Study A through the v1 Detector interface. | Replay command and searchable work log. | One command reaches StateEvent, guard and work log with per-event delay. Tests prove abstentions cannot trigger actions. |
| **X7** (P21-27) Gate agent actions in replay | After an AI action marker, use the ErrP window, probability, abstention and risk tier to simulate do, confirm or block. | Aggregate replay report, internal benchmark only. | Report exact wrong-action rates before and after gating, a no-signal control and false blocks on correct actions. |
| **X8** (P21-28) Fail-safe signal quality | Check channels, packet loss and clock drift before detection. On bad quality or abstention require confirmation for undoable actions and block risky actions. | Quality checks and gate replay. | Flat and unplugged EEG each give zero wrong automatic actions in the internal benchmark. Test every fault. |
| **X9** (P21-29) Matched gate comparison | Compare real EEG, shuffled EEG and random holds at equal confirmation budgets. Include AI confidence alone and with EEG where available. | Internal benchmark curves with participant bootstrap intervals. | Tabulate paired gains over shuffled and random holds at each budget. |
| **X10** (P21-30) Live device path | Connect Ganglion, Cyton and Muse through BrainFlow to LSL and the replay pipeline. | Board bridge and photodiode tool. | Synthetic board runs end to end in CI. Recover known square-wave offset and jitter. |
| **X11** (P21-31) Agent action firewall prototype | Route local tool calls by tool risk and error event. | Scripted fake agent and decision log. | Replay planted mistakes. Test every tier and bad quality. |
| **X12** (P21-32) Recall-test tooling | Follow the fixed recall protocol with seeded targets and budgeted selection. | One-hour session, four arms, next-day quiz and scorer. | A simulated day produces scores for all four arms. |
| **X13** (P21-33) Ghost CI and SDK hygiene | Cover ghost and tools tests, repair MNE Raw replay and run npm pkg fix. | CI jobs and TypeScript package metadata. | Hosted checks pass with the new jobs. |
| **X14** (P21-34) Public ghost quickstart | Document installation, three demos, privacy and evidence limits. | Public guide. | Wording passes. A fresh reader runs all three demos. |
| **X15** (P18) Main CI green again | The `tests` workflow on main failed in `rust-parity` (run 50659076980, after bbfbc7bf), so `all-green` failed. Find the cause and fix it. Never weaken an assertion. | Fix commit. | The `tests` workflow passes on main. |
| **X16** (P21-24) Agent firewall as a local MCP proxy | Put the X11 firewall in front of real MCP tool calls: a local proxy that reads ghost events and the tool risk tier, then does, asks or blocks. Replay mode first, no device needed. | Proxy, decision log, tests. | Replays of planted mistakes through a real MCP client give the same decisions as X11. No-signal input never auto-runs a risky tool. |
| **X17** (P21-30) Kit-ready dry run | One command runs BrainFlow synthetic board → LSL → detectors → firewall and reports the end-to-end delay. Write a first-day checklist for when a Ganglion arrives. | Script, delay report, checklist page. | Runs in CI on the synthetic board. Delay budget is reported per stage. |
| **X18** (P21-13) Work log demo: one-step install | Package the work log demo so a new user starts it with one command on Windows. Webcam features only; no video stored. | Installer or launcher, short guide. | A clean machine (CI Windows runner) starts it and passes a smoke test. |
| **X19** (P21-02) Ghost events in every SDK | Read and write `StateEvent` in the Python, TypeScript and Rust SDKs against the golden vectors from X1. | SDK code, conformance tests. | All three SDKs pass the same vectors in CI. |
| **X20** (P21-03) Privacy check suite | Tests that prove the privacy defaults: no network calls, delete-all removes everything, derived events only unless asked, encryption at rest. | Test suite and a one-page result. | All checks pass in CI. Any failure blocks release. |

Order inside the lane: X1 through X4 precede X5. Complete X6 through X9 in order. X10 through X14 can then run in any order. Do X15 first. X16 through X20 can run in any order.

## Hand-over points (the only contact between lanes)

| When | What happens | Who acts |
|---|---|---|
| A Claude detector card is done | Its class is importable from `fidetype.ghost.detectors` and satisfies `Detector`. | Codex may add it to the X4/X5 config. No other change needed. |
| X4 is done | `tools/ghost/replay.py` exists. | Claude may use it for end-to-end checks; not required for any C card. |
| Someone needs a contract change | Write the request in the "Contract change requests" list below and stop that part of the work. | The owner decides; then contract v2 is made in one commit. |

## Contract change requests

### X13 detector type checks for the Claude lane

The pinned package checker reports nine additional diagnostics outside
the engineering lane. Can the detector owner resolve the five in
`emg_confirm.py`, three in `p300.py` and one in `errp.py`? The Codex
lane left the detector files and contract v1 unchanged.

**Resolved (2026-12-20, Claude lane):** all nine fixed in the detector files (scipy import ignores, fitted-state guards, explicit `set_baseline` argument check). The pinned checker reports 0 new, 0 stale.

### X12 recall protocol questions before a real session

These questions concern the [recall protocol](ghost-recall-test-protocol.md).
They do not require changes to the frozen detector contract. The rehearsal
uses generated signals and a simulated judge. Its choices are provisional.

- Which ghost score, confidence weights and calibration labels should we freeze?
- How should the app handle manual keeps above K or above a smaller sensitivity budget?
- Should cued recall have a time limit? How should a missed evening review affect scoring?
- Which judge prompt and summary length should we freeze? Should the 20% manual check round to seven of 34 judgments per session?

## Status

| Card | Owner | Status |
|---|---|---|
| Contract v1 + tests | orchestrator | done (2026-12-19) |
| C1 | Claude | done (2026-12-19): 4 of 6 sets; EEGEyeNet link dead, STEW needs owner login |
| C2 | Claude | done (2026-12-19): PASS, AUC 0.81 (internal benchmark) |
| C3 | Claude | done (2026-12-19): PASS 5/5, AUC 0.84 |
| C4 | Claude | done (2026-12-19): FAIL on held-out people (false-confirm 0.59); reviewed, genuine |
| C5 | Claude | done (2026-12-20): [FAIL](ghost-workload-results.md) by the pre-registered rule. EEG gain over the artefact-only model is +0.046 AUC [+0.017, +0.078], but the permutation p is 0.20. A+E AUC is 0.89 and ECE 0.04, so the detector is usable (internal benchmark) |
| C6 | Claude | Stages 1-2 done (2026-12-20): FAIL, EEG adds nothing over eyes + machine on screen tasks (no error signal in Study H; ceiling in ds006593); reviewed. Stage 3: not a valid test with the public files (event times about 4 s off; time-base rule could not fix it), see [deciding results](ghost-deciding-results.md) |
| C7 | Claude | done (2026-12-20): [calibration report](ghost-calibration-report.md) generated; workload added 2026-12-20 (C5 FAIL); per-bin gap closed 2026-12-20: post-hoc `reliability_bins` in the C2–C5 result files, reliability curves and tables now in the report |
| C8 | Claude | done (2026-12-19) |
| C2b | Claude | done (2026-12-20): [PASS, small](ghost-errp-recal-results.md). Beta calibration is the ErrPDetector default; a new-session top-up fixes most high-p overconfidence. |
| C5b | Claude | done (2026-12-20): [PASS, thin margin](ghost-workload-gain-results.md) (non-conditional null). |
| C5c | Claude | done (2026-12-20): [PASS with margin](ghost-workload-conditional-results.md) (conditional null, margin +0.051). No brain-source claim. |
| X1 | Codex | done (2026-12-19) |
| X2 | Codex | done (2026-12-19) |
| X3 | Codex | done (2026-12-19) |
| X4 | Codex | done (2026-12-19) |
| X5 | Codex | done (2026-12-19) |
| X6 | Codex | done (2026-12-19) |
| X7 | Codex | done (2026-12-19) |
| X8 | Codex | done (2026-12-20) |
| X9 | Codex | done (2026-12-20) |
| X10 | Codex | done (2026-12-20) |
| X11 | Codex | done (2026-12-20) |
| X12 | Codex | done (2026-12-20) |
| X13 | Codex | done (2026-12-20). [All four jobs passed](https://github.com/zhangzibo/fidetype/actions/runs/50655131691), including the default shortcut and custom group transitions. [MNE replay passed](https://github.com/zhangzibo/fidetype/actions/runs/50653652123). |
| X14 | Codex | done (2026-12-20) |
| X15 | Codex | done (2026-12-20). `2313939f` and `a942918c` restore the exported API inventories and change notes. [All 39 main jobs passed](https://github.com/zhangzibo/fidetype/actions/runs/50694616933) at `2313939f`, including Rust parity and the aggregate check. |
| X16 | Codex | done (2026-12-20). `0b773676` matched all nine replay decisions through the local MCP client. No tool ran without a signal. [CI passed](https://github.com/zhangzibo/fidetype/actions/runs/50695438614). |
| X17 | Codex | done (2026-12-20). `38016197` ran the synthetic board through LSL and the firewall in [CI](https://github.com/zhangzibo/fidetype/actions/runs/50695422401). Local delay was 809 to 819 ms including the 800 ms observation window. Two confirms and one block. |
| X18 | Codex | done (2026-12-20). `28d01147` started the locked work log on a [clean Windows runner](https://github.com/zhangzibo/fidetype/actions/runs/50695393937/job/156431884273). |
| X19 | Codex | done (2026-12-20). Shared vectors in `20178354` covered six valid and thirteen invalid cases. Verified [Python and Rust](https://github.com/zhangzibo/fidetype/actions/runs/50659076991) and [TypeScript](https://github.com/zhangzibo/fidetype/actions/runs/50659076980/job/156332760676) at `bbfbc7bf`. |
| X20 | Codex | done (2026-12-20). `8ad24ada` covers startup network, deletion, derived-only storage and encryption. `ee30b298` gates all three SDKs and the installer at the resolved commit. All 13 cases passed in the [dedicated workflow](https://github.com/zhangzibo/fidetype/actions/runs/50698397881) and [all five jobs passed](https://github.com/zhangzibo/fidetype/actions/runs/50698397841). |

**Next (after Phase 0):** the Claude lane continues in the [ghost science roadmap](ghost-science-roadmap.md).
