> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](README.md).

# HANDOFF: where are we

This page shows the **current state only**. Keep it short (about 150 lines). Replace old text. Do not stack dated updates here. Move old text to [docs/archive/](docs/archive/) when it is no longer current.

Start each CLI session with the [shared handbook](AGENTS.md), this page, the [tracker](wiki/progress/tracker.json) and the [decision queue](wiki/questions/decision-queue.md). These records are authoritative across CLIs. Claude-specific memory is optional.

## Where we are (2027-01-02 01:18 PST, head `a9e7a9a6`)

**Engineering.** Of the 40 rows selected after M2-12, P14-24 and P2-18 are complete, 36 are in progress and two have yet to start. Recount from the tracker on each check. A local Codex follow-up checks hourly. See the [work list](wiki/progress/engineering-2026-12-24.md) and [log](wiki/log.md). Local independent review passed for the [T12 selection](tools/t12_stage2/s7.py) and [validation clock](tools/blank_bias/grid.py). The owner has paused the AMD probes. The earlier 52-file batch was pushed through `7e0d8015`. The owner authorized the orchestrator to commit and push the reviewed Toronto files, progress records and future independently reviewed work on these 40 items to Fidetype main. Workers leave edits unstaged. Keep validation pins separate and do not train on recordings. The [T12 archive reader](tools/validation_noise/audit.md#t12-historical-archive) passed independent review. The owner limited work to validation data. Ask before hashing raw bytes of the mixed container. No extraction of excluded arrays. Fixed0 needs separate evidence. The three NTS drafts remain internal. Preserve the rank runner checkout. P14-14 passed 58 generated guard and replay tests plus 45 selection and normalization checks. Generated checks passed for P14-14 source mapping, P19-08 reconstruction and P15-19 updates. Real inputs remain unverified. The negative v1 result stands. Only changed P11 decoders with paired evidence can switch. The M4 publisher passed generated checks. Verify P11 splits and obtain permission to hash the full M4 archive before real use. P15-03 T12 manifest checks and P17-06 offline key replay passed independent review on generated inputs. Both remain in progress. P14-14 training labels and epoch selection, P19-10 validation history, count checks and adaptation traces, P15-67 crash recovery and the revised P15-69 journal passed independent review on generated inputs. T12 training remains unauthorized. P11-02 paired comparisons and P19-10 CPU sizing passed review on generated inputs only. Source gaps block both. The P15-67 schedule handoff, P19-08 source checks and P6-09 split migration and offline replay passed review on generated inputs only. P19-10 paired scoring and the P15-76 static trainer check passed review. Both remain in progress. The P15-42 paired readout, P19-10 cost calculator, P11-06 four-condition Toronto packet replay and joint scoring, and P15-46 prospective C2 readout passed review on generated inputs only. The P11-06 Toronto draft and P15-76 simulated stop decisions passed review. Neither study is approved. P11-06 Toronto paired replay, numerical checks and checkpoint recovery under one budget passed review on generated inputs. P15-08 percentage scheduling, scoring and transfer from a generated donor passed review. A compatible trained KT source is still missing. The Toronto and percentage proposals remain unregistered. P11-06 and P15-08 KT features, labels, pooled normalization, paired sampling, streaming decoder, split checks and four-arm scoring passed review on generated inputs. Generated KT updates, in-memory recovery and the static budget audit passed review. No candidate run or budget is approved. Independent review passed on generated evidence for P14-27 checkpoint selection, decoder loading, paired scoring and separate calibration before evaluation, and for P15-03 entry checks, shared clock recovery, secondary reporting and private fit diagnostics across retries. Both remain in progress. P14-27 centered validation capture and P15-76 terminal checks passed review on generated evidence only. The simulated P14-27 trainer adapter, the P15-76 proposal, the P15-103 implementation of D-38 and the conditional P15-19 commit bound passed review. All four items remain open. Review also passed for the P15-103 exposure limits and P15-19 simulated shuffle checks. The P6-09 draft warning for repeated prompts passed review. Adoption remains open. The owner cleared publication on December 30. Commit `b3b4c57b` published 175 reviewed tool changes (169 new files and six updates). Two of the updated files also appeared in the earlier batch. These checks used generated inputs. No measured decoder result or training approval follows.

**Coverage.** [Handwriting](tools/handwriting_track/README.md) now has a training-only normalization step. The [boundary check](tools/handwriting_track/boundaries.md) failed on six validation delay overlaps and 11 excluded delay overlaps. Do not fit these cuts or trim them after the fact. The [writing-only pipeline](tools/handwriting_track/pipeline.py) passed a reduced generated CPU check. It still requires authenticated releases, a measured [resource plan](tools/handwriting_track/resources.md), registration and authorization. Full CPU time is unknown. The [KT clock](tools/transfer_tracks/kt_clock.md), [implant reader](tools/transfer_tracks/implants.md) and [EMG readers](tools/transfer_tracks/windows.md) passed generated checks only. The [T15 draft](tools/t15_coverage/README.md#repeated-prompts-in-the-proposed-split) has 81 repeated-text matches among 701 units. Retain the warning and prior ranking until governance and rescoring are complete.

**Shared resources.** Check [CPU and task claims](tools/session/claims.py) before work. No active Codex benchmark or GPU training. Keep the [queue](tools/gpu_queue/README.md) unchanged. Independent verification confirmed offline Base processor construction. The [U1 bridge](tools/ubm_meg/decoder.py) at fbfe2d41 and [paired scorer](tools/ubm_meg/score.py) at 6bf4b70e passed generated checks. The [token layout](tools/ubm_meg/layout.md) at a64526b8 passed the offline SDK check. The [role check](tools/ubm_meg/release.py) at 46a547b0 still requires externally pinned receipts. [Generated alignment](tools/ubm_meg/alignment.md) at 8ee034a7 and [U2 adaptation](tools/ubm_meg/adapt.py) at 252508a9 passed independent review. The [U2 source bridge](tools/ubm_meg/decoder.py) at 9dfd13a7 binds raw training windows including jitter. [Source fitting](tools/ubm_meg/fit.py) at c263ec5e passed generated CPU tests. The [cost estimate](tools/ubm_meg/cost.md) leaves little margin even at the fastest historical rate. The [full inventory](tools/ubm_meg/inventory.md) at 2f8c7142 has eight count gaps and a missing trace. The [scoring readout](tools/ubm_meg/readout.py) at 2b2316b9 passed generated checks. The old test run explains the cache hit. P19-10 inference matched the SDK on 1,440 generated CER rows across all four arms in U1 and U2. All nine still need independent evidence before sizing. No real signals, weights or performance measurement.


**Validation and MEG.** [Validation replay](tools/validation_noise/audit.md) fc1b2bf1 verified 2,166 M4-13 input matrices. No guard verdict. M4-12 and the trust pool lack independent signal pins. [MEG preflight](tools/meg_personalization/cohort.md) 424499f9 found four blocks with unresolved provenance. No fitting.

**Muscle-signal typing.** P11-06 [Toronto replay](tools/causal_emg/toronto_eval.py) at `3d799f0d` passed independent review. All 91 generated CPU tests passed. No recorded signals used. The [Toronto audit](tools/causal_emg/toronto.md) found 304 more retained windows than nominal presses. Verify labels before registration. The [Toronto clock](tools/causal_emg/toronto_clock.py) passed review and 46 generated tests. Day-one metadata matched all 985 training entries. Source bytes and timing remain unverified. Day two stays closed. The [Toronto fit](tools/causal_emg/toronto_fit.py) passed review and 13 generated tests. P15-67 [session sampling](tools/f3_outcomes/session_sampler.py) and [normalization](tools/f3_outcomes/session_moments.py) passed review and 40 generated tests. The combined [stage-zero checks](tools/f3_outcomes/stage_zero.py) passed independent review and 66 generated CPU tests. The controls, paired comparisons and [report](tools/f3_outcomes/session_report.py) passed independent review and 119 generated CPU tests. [Partial reports](tools/f3_outcomes/session_partial.py), [session layers](tools/f3_outcomes/session_input.py) and [target initialization](tools/f3_outcomes/session_target.py) passed independent review on generated inputs. The [clock](tools/f3_outcomes/session_clock.py) and [target recovery](tools/f3_outcomes/session_recovery.py) passed independent review and 68 generated CPU tests. The [source update](tools/f3_outcomes/session_step.py) and [in-memory checkpoint](tools/f3_outcomes/session_state.py) passed review and 14 generated CPU tests. [Target batches](tools/f3_outcomes/target_batch.py) and the [optimizer update](tools/f3_outcomes/target_step.py) passed independent review and 24 generated CPU checks. The [training gate](tools/f3_outcomes/target_gate.py) and [greedy scoring](tools/f3_outcomes/target_eval.py) passed independent review and 13 generated CPU tests. [Target attempts](tools/f3_outcomes/target_attempt.py) and [in-memory recovery](tools/f3_outcomes/target_state.py) passed independent review and 17 generated CPU checks. [Offline replay](tools/f3_outcomes/session_archive.py) and [aggregate summaries](tools/f3_outcomes/session_summary.py) passed independent review and 48 generated CPU tests. [Source updates](tools/f3_outcomes/source_fit.py) and the [handoff gate](tools/f3_outcomes/source_gate.py) at `f92f6883` passed independent review and 14 generated CPU checks. Atomic saves and fresh-process recovery passed independent review on generated inputs. Source and target scheduling passed review on generated inputs. Recovery after interrupted target saves passed review on generated inputs. Five generated checks connected both schedules and passed independent review. They verified R, E0 and E initialization, source time in the cap, rejection of a stale transfer pin and no handoff on early stop. The caller still verifies the source receipt for scratch. A real runner, verified receipt, input admission, resource approval and training remain open. P15-09 KT duration alone clears 150 four-second windows. The lower bound is 208 across 16 candidates, 188 without the last by run number and 164 with any one held out. No later test has been approved for transfer. P4-19 still needs a GUI export with nonzero markers. P4-56 still needs the KT CSV voltage unit.

**Offline work.** P6-07 [future coverage groups](tools/benchmark/partial-ranks.md) at `f3929693` remain disconnected from the live board. Wait for P6-19, check objections and record adoption before integration. PR 7 is under review. Its DCO job failed at startup. No signed certification was made for the owner.

**Local typing replay.** P17-06 at `22920be2` adds [decoder learning](tools/on_device_learning/decoder.md). P5-34 at `ed8a7cc3` adds [offer calibration](tools/kt_offer_evidence/calibration.md). Both passed independent review on generated data. Real evidence remains open for both. Preserve the KT reserved split.

**Owner decisions.** [D-64 to D-67](wiki/questions/decision-queue.md#decided). P9-05 closed. Apache-2.0 remains in place, with no additional patent commitment. P15-53 closed at `a36982f7`. The [T12 plan](tools/t12_stage2/amendment.md) registers the 45-commit S7 feasibility screen before replay. No training approved. D-63. P1-15 [proposal-only PR 7](https://github.com/zhangzibo/fidetype/pull/7) opened at `b4917c17`. Check for objections after Dec 30 at 21:14:46 PST. D-68 confirms the future partial-ranking rule. Check [proposal 5](https://github.com/zhangzibo/fidetype/issues/5) for objections after Dec 24 at 23:31:47 PST before any ranking change.

**MEG-MASC.** P19-23 closed. [Verified inventory](wiki/entities/meg-masc-dataset.md#approved-subset). All 573 files matched their SHA-256 values, 45,616,869,402 bytes in total. Approval covers only the root node. No raw files in git.

**Owner priority.** Work through the 36 other open rows. Defer P2-20, P2-22 and the small diagnostic. Leave all three and P15-62 disabled. Do not close apps. The December 30 attempt is spent and the power watchdog restart has no established cause. Preserve its evidence. Once only the two benchmarks remain, pause for the owner.

**Latest input checks.** [Writing-only cuts](tools/handwriting_track/boundaries.md) have zero overlaps across 967 trials. [Offline learning](tools/on_device_learning/decoder.md) has two of three sessions passing timing. Keep the full roster blocked. [Noise replay](tools/validation_noise/audit.md) matched all ten saved settings. No new predictions or training. Keep private receipts outside Git.

**Latest CPU work.** The [KT audit](tools/transfer_tracks/kt-capacity.md) at 44800293 found 1,131 complete windows in eight runs with distinct labels against 150 needed. Verify channel order and timing before training. Seven more have repeated labels. Keep the proposed split. The [MEG comparison](tools/meg_personalization/cohort.md) at 1c7623ba passed generated checks only. P15-63 passed the [historical T12 validation audit](tools/validation_noise/audit.md) on 480 records. T15 evidence, runtime equivalence and measurement remain open. P11-02 and P19-10 share an [event count audit](tools/ubm_meg/inventory.md). The eight count differences are explained, including three in the smaller cohort. The missing preprocessing trace and release requirements remain open. The P13-24 [recovery](tools/es_rank_recovery/README.md) lacks the original inventory and checkpoints. Preserve both attempts. No restart. See the [transport draft](wiki/proposals/0015-transport-bindings.md), [training split](tools/on_device_learning/decoder.md) and [generated scorer](tools/validation_noise/README.md).

**Scoring.** P13-35 closed. [Manual fixture check](tools/benchmark/live-fixture.md) at `f8c3bca5` and `aa9097b2`. The [hosted verifier](https://github.com/zhangzibo/fidetype/actions/runs/51504561249) passed for [PR 6](https://github.com/zhangzibo/fidetype/pull/6#issuecomment-8019596347). Validation 51500606461 supplied artifact 17733357026. Gate, private fetch, score, leak check, cleanup and report passed in [51501712330](https://github.com/zhangzibo/fidetype/actions/runs/51501712330). The fixed control withheld all 172 units. Both signal controls failed as expected. Closed without merge. Retain the manual label and use a new PR each time. Separate P9-06 DCO check failed to start on the public repository. No policy change.

**Precision result.** P5-20 closed on the [completed precision comparison](experiments/2026-12-22-edit8-followup/results.md#precision) at `0d8952ef`. At target 0.80 the edit-8 guard committed 64/701 sentences and got 59 right. Both null controls passed. See the [scope and calibration overlap](wiki/questions/roadmap-standard.md#p5-20-certified-precision-at-a-useful-target-08-or-more). P11-02 still needs MEG fine-tuning.

**Existing roadmap only.** The owner deferred the brain-to-agent firewall for this lane. Do not include the separate session's edits. P14-02 closed for D-60. The release at `ada39b4c` verified five files for the two hosted models. The README check passed with generated inputs. P14-01 and P14-30 need clean-machine evidence and remaining hosted weights. See the [EEG metadata draft](wiki/proposals/0014-eeg-channel-labels.md) for P1-15 and D-63. The [hosted Rust check](wiki/progress/rc5-scope.md) verified v0.2.0. P1-01 remains open.

**Reviewed batch.** The owner confirmed the push. Commit `86e84fee` updates hosting, the README and the proposed EEG labels. Wording passed. Hygiene flagged three example addresses in two unrelated firewall pages. Those files remain with their author. P2-55 Windows permission denied on ten stale entries. No manual removal.

**Parallel engineering.** P1-05 at `2438db3f` adds [transport rules for discussion](wiki/questions/transport-binding-proposal.md) and exercises gRPC loss at the collector trust boundary. P13-35 at `fadf8f07` adds a [read-only verification command](wiki/progress/benchmark-pr3.md#repeat-the-archive-check). P1-05 remains open. The live P13-35 check is above.

**Benchmark evidence.** P13-22 and P13-36 closed with the [PR 3 archive review](wiki/progress/benchmark-pr3.md) at `319c5a97`. All four steps passed. The test submission failed both signal controls and stays off the board. The newer PR 6 check retains manual approval. The [RC5 review](wiki/progress/rc5-scope.md) at the same commit records the remaining data-model gaps.

**CPU engineering.** [KT signal evidence](tools/kt_offer_evidence/README.md) at `7e6223d0` and [local personalization](tools/on_device_learning/README.md) at `83215139` passed generated checks and independent review. No real-session effectiveness claim. The SDK snapshot fix `877ac93e` passed local checks. Hosted verification is pending. Preserve capacity for the active comparison. Wait for CPU release before the separate M2-12 simulator.

**Streaming typing SDK.** P11-32 and P11-33 closed at `74f657d2`. [Usage and demo](docs/streaming-typing.md). Run `python -m fidetype.demo.typing --no-wait` from an installation of this checkout. The demo uses generated frames and a simulated correction. The installed Windows wheel passed 69 focused tests. P11-34 closed. The [wheel matrix](https://github.com/zhangzibo/fidetype/actions/runs/51428362114) passed all 69 checks and both demo modes on each of Windows, Ubuntu and macOS. No new training or real-device timing. No local job from this batch is active.

**CPU typing.** P11-31 closed. The [second comparison](experiments/2026-12-23-ctc-range/results.md) passed both budgets on the registered replay. The [earlier comparison](experiments/2026-12-23-fast-ctc/results.md) missed the decision budget. Both are offline studies. The SDK still uses its existing default. Reports `dbdb0bcc`. No job from this batch is active.

**Streaming.** P4-24 closed. [New results](experiments/2026-12-22-lsl-receiver/results.md) at `e7092446`. All three routes agreed on every trial and all 816 completed without faults. Earlier failures remain unexplained. The change is limited to the experiment caller.

**Decoder comparison.** P14-24 completed at ecdd08a2. All four comparisons passed independent review. [Precision and updates](experiments/2026-12-22-edit8-followup/results.md) retain the initial failed reference and the registered correction. [M4-12](wiki/questions/word-penalty-m412.md) had a new shuffle failure. [M4-13](wiki/questions/word-penalty-m413.md) had 46 qualifying changes in 226 metrics. No default changed. Preserve receipts. Both launchers exited.

**Typing timing.** P14-128. The [timing report](tools/typing/check_timing.py) counts unique checks, uncertain links and missing leads from complete local JSONL. Commit b2cd6575 passed all 39 generated checks and independent review. Saved lead times cannot establish physical prompt onset or clock offsets. A real device measurement and a justified margin remain open. The 0.5 s rule is unchanged. P4-56 still needs evidence of the KT CSV unit.

**Input holds.** The [T15 verifier](experiments/2026-12-23-t15-verification/README.md) at `e114f5d6` checks independently supplied records and both guards. Neither P5-25 nor P5-26 has authenticated historical inputs. No real replay is authorized by the verifier. The T12 result stands. P11-24 needs unused paired sessions. The [inventory](experiments/2026-12-22-emg-margin-holdout/README.md) at `9626bddc` accounted for every session.

**Idle and shuffled controls.** P5-59 closed at `ab4bcf45`. Both handwriting guards only offer text. The instructed rest sample was too small to establish the target bound. P5-34 remains open at `b08b29a1`. All three KT gates failed on shuffled inputs. Leave the reserved recheck and manifest alone.

**Action confirmation and typing.** P12-09 closed at `6570008f`. The registered EEGMMI replay produced the required tradeoff, with poor retention. It tested benign alternatives. Live commands remain off. P14-13 closed at `09802306`. The KT signal-only benchmark produced a complete entry. Both error-gap controls failed. The zero-input commit check passed. The independent reviewer verified the existing research-only emg2qwerty entries and the four oracle labels. P4-12 was never retried.

**Intent.** P19-25 at `e8d56da2` checks paired rates, intended losses and noise differences using synthetic flags. [Dryad access](wiki/questions/decision-queue.md#p19-25-waiting-note-2026-12-18) is pending. When access opens, check the files against C1 through C4 before freezing the design.

**Timing controls.** P6-15 closed after independent review of the [combined report](experiments/2026-12-07-p6-15-timing-only/card-report.md) at `b8f0cb12`. KT `989ccd15`, MEG `aadaadf9` and Toronto `1e6cdde8` all finished. The historical MEG fit and current CPU rerun differ. Keep the estimates separate. The new private cards, logs and checkpoints stay under `<bci-data>/derived/2026-12-07-p6-15-timing-only/`. No process remains active. The report command reads completed outputs without retraining.

**Adaptive assistant.** P21-25 met the offline criterion. [Review desk](apps/ghost-assistant/README.md) `853b697c` runs locally on fictional examples. The [selection policy](src/fidetype/ghost/io/assistant.py) `aa5091de` also ran in a separate [registered comparison](tools/ghost/assistant_plan.md) `afec7c10` with the [CPU runner](tools/ghost/assistant_study.py) `f5eccdd4`. The report remains in private storage. It measures recorded errors offered for review. Human correction, breaks, reminders and coaching were not tested on people. All 64 focused tests passed. Independent reviews and headless Chrome checks passed. No replay is running.

**Personalization and attention.** The [science roadmap](wiki/questions/ghost-science-roadmap.md) has 63/69 completed outcomes including 15 negative tests. Five rows need hardware and one needs optional owner outreach. No science row remains ready for offline work. No change to live states, detectors, the action gate or the contract.

* A [shared start](experiments/2026-12-22-ghost-spatial-adaptation/README.md) with a personal update beat personal-only by 0.0536 AUROC (`0acac874`). Updating the personal spatial filter did not clearly help. [P300](experiments/2026-12-22-ghost-p300-adaptation/README.md) high-confidence verdicts are withheld (`4e495fd3`). [Three visits](experiments/2026-12-22-ghost-visit-drift/README.md) show no clear day effect (`d1f5b84f`).
* The [update check](experiments/2026-12-22-ghost-update-check/README.md) caught 85/94 harmful updates but rejected 5/28 useful ones. A withheld control prevents approval (`5b75ee28`). [Listening direction](experiments/2026-12-22-ghost-covert-alpha/README.md) stays outside the state set (`8883eab9`).
* [Word selection](experiments/2026-12-22-ghost-memory-ranking/README.md) beat chance but fell behind simple context and artefact features (`177e6b2b`). The [Search replay](experiments/2026-12-22-ghost-search-memory/README.md) used measured dwell and response time (`b7e7f483`). Neither the conditional EEG test nor the ranking test passed. All seven replays ended. CPU only.

The owner resumed [the ghost layer](wiki/questions/north-star.md) and selected roadmap work. See the [card status](wiki/questions/ghost-layer-work-split.md#status) and the [tracker](wiki/progress/tracker.json). Other parked groups still require an owner request.

**Ghost result so far.** Claude cards C1 to C8 are done. The conclusion: **eyes first, EEG as an optional plug-in.** The open question (does EEG add value over the eyes) needs our own recordings.

| Card | Result |
|---|---|
| C2 ErrP | PASS |
| C3 P300 | PASS |
| C4 EMG | FAIL |
| C5 workload | FAIL (`fb3d0280`). C5b EEG-gain test: PASS by the prereg rule, thin margin, re-centred p 0.049 (`6a4863bb`). |
| C6 deciding experiment | Stages 1 and 2 FAIL (`5caafe2a`). Stage 3 is not a valid test: the public Eye-BCI files have a cue-time shift of about 3.9 s, and the label-free amendment guard tripped (`0353033a`). |
| C7 | Calibration report (`1f718e69`). |
| C8 | Recall-test and self-recording protocols, drafts (`20534585`). |

**Codex lane.** [X15 to X20 passed](wiki/questions/ghost-layer-work-split.md#status). The kit typing fix shipped in `38016197`. Release checks now depend on the privacy suite (`ee30b298`). [All 13 privacy checks passed](https://github.com/zhangzibo/fidetype/actions/runs/50698397881). No release was started.

**Science handoff.** Codex completed [G2.2.5](experiments/2026-12-21-ghost-mattered-online/README.md). The past-only baseline failed its registered screen (`bdd6ca82`, `48533e60`, `c38cb899`). Keep the mattered signal offline.

**Attention.** Both [G3.2.2 screens](experiments/2026-12-21-ghost-attention-lapse/README.md) failed (`aa7fb7b4`, `3b21689f`, `be93576b`). Eyes alone scored AUC 0.5039 and adding scalp EEG scored 0.4976. [G3.2.3](experiments/2026-12-21-ghost-attention-conditional/README.md) used the same recordings. Plan `c2f21e3f`, code `f76589d9`, results `a7806860`. The analysis passed all validity checks and failed all four positive criteria. Conditional shuffles matched or exceeded the observed gain in 952 of 999 draws. Independent review passed. Keep this forecast of slow or missed Go responses offline. No replay remains running.

**Confirmation.** All seven [G4 studies and design tasks](wiki/questions/ghost-science-roadmap.md#g4-confirm-signal) have outcomes. Live confirmation stays off. [Eyes](experiments/2026-12-21-ghost-confirm-eye/README.md) `5ac20f1d` measured eight accidental dwells and zero returns over 6.5 scheduled hours. Double blink was unassessable. [Wrist](experiments/2026-12-21-ghost-confirm-emg/README.md) `720197fd` fired during typing. [P300](experiments/2026-12-21-ghost-confirm-p300/README.md) `f38f303a` withheld 418/468 selections. The [combined model](experiments/2026-12-21-ghost-confirm-firewall/README.md) `e60d789e` recovered only 9.16% of eligible correct holds under independent sampling. The eye and wrist reports preserve the invalid original runs and separate amendments. All 161 focused tests and independent reviews passed. No replay remains active.

**Hardware and confidence.** [G5 and G6](wiki/questions/ghost-science-roadmap.md#g5-cheap-and-real-hardware) have 12 of 14 outcomes. [Layouts](wiki/questions/ghost-device-layouts.md) `bc7b7127` and [dry/wet](experiments/2026-12-21-ghost-dry-wet/README.md) `f27042b3` are offline. D-62 blocks the actual timing check and personal repeat. The [tool](docs/ghost-photodiode.md) `db6eaa16` passed synthetic timing only. [Shifts](experiments/2026-12-21-ghost-shifts/README.md) `10f5c3e5` cover six signals. [Coverage](wiki/questions/ghost-calibration-report.md) `e6fca031` reached 91.71% for error on a later visit (`9f07f41e`). P300 with changed electrodes and task difficulty missed 90% (`92c827cc`). Keep [confidence wording](docs/ghost-confidence.md) `c703dc23` conservative. All 110 tests and independent reviews passed. No live change or study process remains.

**Combining signals.** [G7](wiki/questions/ghost-science-roadmap.md#g7-signals-together) has six completed studies or designs and one hardware dependency. [Flash targets](experiments/2026-12-22-ghost-fusion/README.md) `8b14dfaf` passed calibration without a clear gain over gaze. [Feedback](experiments/2026-12-22-ghost-feedback-fusion/README.md) `10f734b4` retained all 1,926 selections under amendment `ac0189c7`. No clear gain from adding feedback EEG to machine plus gaze. [Personal transfer](experiments/2026-12-22-ghost-personal-transfer/README.md) `0dbab134` worsened forecasts. The [search simulation](experiments/2026-12-22-ghost-task-benefit/README.md) `95417a4e` withholds the combined verdict for privacy. The [rehearsal](tools/ghost/search_rehearsal.py) `e8ff52c6` uses generated decisions. D-62 still blocks the personal test. All 79 focused tests and independent reviews passed. No active replay or live change.

**Agent control.** P21-24 met its offline criterion. [Local Qwen comparison](docs/ghost-agent-replay.md) (`ec0f9b56`, `3ca57f0d`) used identical decisions with advice and enforcement. False invocations fell from 35 to 9 of 54. Both completed nine permitted requests. With false alarms included the firewall completed 9/18 legitimate requests versus 12/18 with advice. [Host approval](docs/ghost-firewall.md#try-independent-approval) (`7a8c457b`, `1106640d`) is opt-in. The dedicated Windows console has mock tests only. No human, EMG or live safety evidence. P12-09 and P20-04 remain separate. All 203 focused tests and independent reviews passed. The local CPU replay ended. No GPU request.

**Ordered roadmap pass.** Eight of eleven requested items are done. At that checkpoint the dashboard showed 810/879. P6-17 and P19-04 share `1c228596` (25 of 400 typed, 15 wrong). P20-03 passed the word replay check (`c941860c`). PR 4 verified P14-89 at `7fa9945b`. The live Pages review and search fix `2877d5b6` cover P8-01 and P8-05. P3-03 pairs each committed insertion with its decision (`ab9f75ba`). Windows, [AppKit and Android](https://github.com/zhangzibo/fidetype/actions/runs/50743588805) and [IBus](https://github.com/zhangzibo/fidetype/actions/runs/50743592229) passed isolated editor checks.

**Open items.** P8-12 still needs protected paths and P1-05 needs formal adoption after `1b4e2ee7`. P14-37 needs a clean Windows guest with the private component.

**Decisions and data.** D-62: wait on the EEG kit purchase ([buying guide](wiki/questions/ghost-kit-buying-guide.md)). P12-10 closed (`c224c94b`). STEW is in `D:/bci-data/raw/stew/`. Eye-BCI (35 GB) is downloaded and verified. Its download job is finished.

**Next Claude items.**

1. Per-bin reliability data for the detectors (another agent has it in progress).
2. A conditional permutation test for workload.

**Open owner options (all optional).**

| Option | Why |
|---|---|
| Synapse login, or email the Eye-BCI authors | Fix the Stage 3 timing so C6 Stage 3 becomes a valid test. |
| P2-48 branch protection | Owner decision. |
| Kunz Dryad data | Access opens about 2027-01-08. |
| EEGEyeNet email | Optional. |

| Area | State |
|---|---|
| Release 0.2.0 | Published: PyPI (`fidetype`), npm (`@fidetype/sdk`), crates.io (`fidetype`). GitHub releases `py-v0.2.0`, `ts-v0.2.0`, `rs-v0.2.0` (the Python release has the Windows installer `fidetype-0.2.0-windows-x64-setup.exe` + `.sha256`). All three tags point at `ada39b4c`. |
| Pretrained weights | On [huggingface.co/fidetype](https://huggingface.co/fidetype). `willett-hw-v2` pinned at commit `91f1c74b`. `toronto-semg-cnn` pinned at commit `f958a035`. Manifests: `src/fidetype/pretrained/manifests/`. |
| Preprint 1 | **On hold** (owner decision, 2026-12-19). The owner wants only landmark-level papers. The results stay on GitHub as research records ([papers/README.md](papers/README.md), [experiments/README.md](experiments/README.md)). Do not post to bioRxiv. |
| P19-19 | Done (`3dca8a82`, [results](experiments/2026-12-18-p19-19-front-end/results.md)). H1 passes (H PER 0.3648 against 0.3861). Control C1 fails for 3 of 6 runs. The next step is parked. |
| Main CI | [Tests passed](https://github.com/zhangzibo/fidetype/actions/runs/50767384504) at `2103b9a9`. The [later run](https://github.com/zhangzibo/fidetype/actions/runs/50783119931) at `02f5f82e` hit a browser handshake timeout. See P18-10 for the macOS profile launch timeout as well. |
| GPU | Idle. |
| Long-running jobs | P3-11 ended on Dec 21 at 16:02 PST. The timing controls finished. The later M4-13 comparison completed on Dec 24. [Results and commands](wiki/progress/collector-soak-2026-12-21.md) at `cc6560a0`. |

**Collector endurance check.** Independent review passed. The registered Windows CPU run completed 8,640 pairs in one epoch. All 17,280 decisions matched across both outputs. Added p95 latency was 14.613 ms. Peak working set was 60.488 MiB. Keep the private evidence.

## Direction chosen: the ghost layer (D-61)

The owner chose the new north star on 2026-12-19: **the ghost layer**, an open layer that turns any body sensor into a few calibrated brain-state signals and learns each person over time. See [the north star](wiki/questions/north-star.md) and [D-61](wiki/questions/decision-queue.md#decided). The roadmap update is separate work.

Work split (2026-12-19, Codex cards X15 to X20 added in `7b5df99e`): Claude takes the C cards and Codex the X cards in [the work split](wiki/questions/ghost-layer-work-split.md). Both build against the frozen contract `src/fidetype/ghost/contract.py` (v1).

Other parked groups (owner start only): new GPU studies (P19-10 and the other D-53 runs, the P19-19 next step), stronger-decoder rows, outside-data rows (P19-20 needs the CSL-EMG data), PR and hosted-check rows, the P8-12 remainder, quiet-machine timing tests.

## Map of the repo

| Path | What it holds |
|---|---|
| `src/fidetype/` | The Python package (stream format, trust layer, adapters, decoders, pretrained loader, CLI). |
| `sdk/` | TypeScript, Rust and C SDKs. |
| `spec/` | The stream spec, FEPs and conformance vectors. |
| `tests/` | Python tests (pytest). |
| `benchmark/` | Benchmark results, site and submissions. |
| `docs/` | Public user docs. `docs/archive/` holds old HANDOFF entries. |
| `examples/`, `tutorials/`, `templates/`, `demo/`, `contrib/` | Code examples, tutorials, an adapter template, the offline demo, community helpers. |
| `experiments/` | Research records, one folder per experiment. Index: [experiments/README.md](experiments/README.md). |
| `papers/` | Paper drafts and outreach drafts. Index: [papers/README.md](papers/README.md). |
| `wiki/` | The LLM wiki: sources, concepts, entities, questions, diagrams, progress. Index: [wiki/index.md](wiki/index.md). |
| `references/` | Raw sources. Only `README.md` and articles are committed; `papers/` and `repos/` are git-ignored. |
| `tools/` | Build and check scripts (progress, drawio, session, hygiene, ...). |
| `release/`, `assets/`, `LICENSES/` | Release helpers, images, third-party licence texts. |
| `data/`, `_site/`, `agent-memory/`, `node_modules/` | Local only (git-ignored or placeholder). Never commit data. |

Key entry files:

| File | Use |
|---|---|
| [README.md](README.md) | Public start page. |
| [AGENTS.md](AGENTS.md) | Shared rules for every agent CLI: work cycle, hard rules, commit recipe. |
| [CLAUDE.md](CLAUDE.md) | Claude Code additions (orchestrator + subagents). |
| [wiki/progress/tracker.json](wiki/progress/tracker.json) | Task status. Build the dashboard with `node tools/progress/build.js`. |
| [wiki/questions/decision-queue.md](wiki/questions/decision-queue.md) | Owner decisions: open and decided. |
| [wiki/questions/roadmap-standard.md](wiki/questions/roadmap-standard.md) | The roadmap with every P-item. |
| [experiments/README.md](experiments/README.md) | Index of research records. |
| [papers/README.md](papers/README.md) | Index of paper drafts. |
| [RESEARCH.md](RESEARCH.md) | Plain summary of the results. |
| [docs/RELEASING.md](docs/RELEASING.md) | Release steps. |

## Status counts

From `wiki/progress/tracker.json` (`tasks`, 983 items, 2026-12-30):

| Status | Count |
|---|---|
| done | 813 |
| in_progress | 50 |
| todo | 16 |
| parked | 28 |
| externally_blocked | 76 |

Recount with:

```bash
node -e "const t=require('./wiki/progress/tracker.json');const c={};t.tasks.forEach(x=>c[x.status]=(c[x.status]||0)+1);console.log(t.tasks.length,c)"
```

## Open follow-ups (small)

| Item | State | Action |
|---|---|---|
| Lock file | MNE replay uses pip since `e38aa18a`. | Keep any lock regeneration in CI. Agents never use `uv` on this PC. |
| `package.json` | npm auto-corrected `package.json` at publish. | Run `npm pkg fix` in the TypeScript SDK before the next release. |
| Expired GitHub secrets | `NPM_TOKEN` and `CRATES_IO_TOKEN` are expired. Trusted publishing works without them. | The owner can delete them. |
| Open PRs #3 and #4 | Test PRs (#3 KT scoring, do not merge; #4 installer draft). | Leave them. Close when no longer needed. |

## How to resume

| Step | Command |
|---|---|
| 1. Read the resume summary | `node tools/session/start.js` |
| 2. Check main CI | `gh run list --branch main --limit 5` |
| 3. Check open PRs | `gh pr list` |
| 4. Check the GPU queue | Look at the queue state and logs in `<data root>\derived\gpu-queue\` ([AGENTS.md section 4](AGENTS.md#4-environment)). GPU work runs only through the queue. |
| 5. Rebuild the dashboard after tracker edits | `node tools/progress/build.js` |
| 6. Run the hygiene check | `node tools/hygiene/check.js --ci` |
| 7. Commit | Use the private-index recipe in [AGENTS.md](AGENTS.md#repo-and-git). |

## Hard rules

The hard rules are in [AGENTS.md section 3](AGENTS.md#3-hard-rules) (repo and git, GPU and data, public wording, key decisions). Do not copy them here.

## Archive

Old HANDOFF updates, newest first. Paths, commands and "now" statements in them are stale.

- [docs/archive/handoff-2026-12-08-to-2026-12-19.md](docs/archive/handoff-2026-12-08-to-2026-12-19.md)
- [docs/archive/handoff-2026-11-13-to-2026-12-07.md](docs/archive/handoff-2026-11-13-to-2026-12-07.md)
- [docs/archive/handoff-2026-11-08-to-2026-11-12.md](docs/archive/handoff-2026-11-08-to-2026-11-12.md)
