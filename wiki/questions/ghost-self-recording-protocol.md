---
title: Ghost layer — owner-only self-recording protocol with kit C
type: question
tags: [ghost-layer, protocol, preregistration, self-recording, eeg, errp, p300, workload, emg, openbci, photodiode, artefacts, privacy, ethics]
sources: []
updated: 2026-12-19
---

# Owner-only self-recording protocol (kit C)

**Roadmap:** [P21-17](roadmap-standard.md#p21-17-self-recording-protocol-owner-only) (this page). It feeds [P21-16](roadmap-standard.md#p21-16-timing-validation-with-a-photodiode) (timing), [P21-18](roadmap-standard.md#p21-18-deciding-experiment-on-own-data) (deciding experiment on own data), [P21-19](roadmap-standard.md#p21-19-personal-calibration-and-safe-self-teaching) and the Phase 1 arm of the [recall test](ghost-recall-test-protocol.md). Work card C8 in the [work split](ghost-layer-work-split.md).

**Status:** protocol draft, 2026-12-19. **Running it is externally blocked** until the owner buys and sets up kit C ([P21-15](roadmap-standard.md#p21-15-kit-c-purchase-and-setup)). No data exist. Before the first session, the text is copied to `experiments/<date>-ghost-self-recording/preregistration.md` and frozen with a SHA-256 sidecar. Later changes go into dated amendment files.

**Purpose:** record the owner's own EEG, webcam and marker data, with known labels and checked timing, so that the [deciding experiment](north-star.md#the-deciding-experiment) can run on real consumer-kit data. This page fixes the data collection and its quality checks. The decoding test itself is pre-registered in P21-18.

## Kit C
| Part | Detail |
|---|---|
| EEG | OpenBCI Ganglion (4 channels), gold cup electrodes with gel at **Fz, FCz, Cz, Pz** (ErrP peaks at FCz/Cz, P300 at Pz; briefing [M]). Reference and ground on the earlobes or mastoids (open choice 2) |
| Webcam | Gaze, blink and face features only, through the webcam bridge to LSL. No video stored |
| Photodiode | On a small screen patch, for the timing check ([P21-16](roadmap-standard.md#p21-16-timing-validation-with-a-photodiode)) |
| EMG (optional) | Only with an armband (kit D, MindRove). All four Ganglion channels are used for EEG in kit C |
| Software | [BrainFlow](../entities/brainflow.md) to [LSL](../concepts/lsl-input.md); every AI action, stimulus and key press on an LSL marker stream; one clock |

## Hypotheses (data-quality level)
These check that the recordings are fit for P21-18. They are not the P21-18 decision.

| ID | Claim | Direction | Where |
|---|---|---|---|
| H1 | The error − correct difference wave of the ErrP task shows a negative peak at FCz/Cz between 200 and 400 ms and a positive peak between 300 and 600 ms after the AI action | Negative, then positive | Session grand average |
| H2 | The target − standard difference wave of the oddball task is positive at Pz between 250 and 500 ms | Positive | Session grand average |
| H3 | Theta power at Fz rises and alpha power at Pz falls from 0-back to 2-back | Theta up, alpha down | Block averages |
| H4 | For H3, artefact-only features (blink rate, EOG, jaw and forehead EMG) change with load as much as EEG does | Expected (honest prior from the briefing: eye features alone matched EEG + eye for workload) | Block averages |

The ERP shapes follow the [error-related potentials](../concepts/error-related-potentials.md) page and standard ERP knowledge [M]. The windows above are fixed now. They are not moved after a look at the data.

## Baselines and nulls (recorded for P21-18)
| Baseline / null | Needs which block |
|---|---|
| AI confidence only (model A) | The AI's own confidence for each action, logged with its marker |
| AI + webcam (model B) | Webcam features in every block |
| **Artefact-only features** (EOG, blinks, jaw and forehead EMG) | The artefact blocks below, plus the same features from the task blocks |
| Shuffled labels | Labels from the task log |
| No-signal epochs | Rest blocks and epochs far from any marker |

## Session plan
At least **2 sessions per paradigm on different days**. Default: 4 sessions over 2–3 weeks, each with all paradigms. Each session is at most **90 minutes including setup**, with breaks.

| Step | Minutes | Content |
|---|---|---|
| 1. Setup | 15 | Skin prep, gel, electrodes, signal check (line noise, flat or saturated channels) |
| 2. Timing check | 3 | Photodiode block (see [Timing validation](#timing-validation)) |
| 3. Artefact block A | 8 | See [Artefact blocks](#artefact-blocks) |
| 4. ErrP: watch an AI act | 20 | 300 actions in 6 blocks of 50 |
| Break | 3 | |
| 5. Oddball P300 | 8 | 400 stimuli |
| 6. Workload n-back | 15 | 0-, 1-, 2-back |
| 7. EMG confirm (only with armband) | 8 | 100 prompts |
| 8. Artefact block B | 4 | Short repeat of block A (drift check) |
| 9. Close | 5 | Remove electrodes, clean skin, fill the session log |

The order of steps 4–7 rotates between sessions (Latin square), so fatigue is not always on the same paradigm.

## Paradigms
| Paradigm | Design | Label | Epoch |
|---|---|---|---|
| **ErrP: watch an AI act** | The AI assistant acts toward a goal stated at block start (for example: sort a list of items, move an agent on a grid to a goal). **20% of actions are planted as wrong** for the goal (fixed share, random order from a logged seed). Actions 2.0–3.0 s apart (random jitter). The owner only watches during the epoch | A key press "wrong for me" at least 1 s after the action, or an undo. Planted status is the second label. Disagreements are kept and reported | 0–800 ms after the action marker; baseline −200–0 ms |
| **Oddball P300** | Visual: 20% targets, 80% standards, SOA 1.0 s ± 0.2 s. The owner counts targets silently (no key press, so no motor artefact in the epoch) and reports the count at block end | Stimulus type from the marker | −200–800 ms |
| **Workload n-back** | Letters, one per 2 s; 0-, 1- and 2-back blocks of 2 min; 3 repeats of each, in a fixed counterbalanced order; key press for matches | Load level; accuracy and reaction time | Whole blocks, 2-s windows |
| **EMG confirm** (armband only) | A "yes?" prompt; the owner makes a pinch gesture for yes and nothing for no (50/50) | Prompt type and the gesture log | 0–1.5 s after the prompt |

Expected counts per session: 60 error and 240 correct actions; 80 targets and 320 standards. Two sessions give 120 error epochs, before rejection.

## Timing validation
- **Route (preferred):** for the timing block only, one Ganglion channel takes the photodiode signal. Then the check measures the full path: screen → EEG device → Bluetooth → BrainFlow → LSL. A photodiode on a separate input does not see the device and Bluetooth delay (open choice 1).
- **Block:** 100 white flashes of a small patch under the photodiode, 1 flash per 1.5 s (well below 3 Hz). Each flash has a marker.
- **Measure:** delay from marker to photodiode edge; mean (constant offset) and SD (jitter).
- **Rule:** the pipeline corrects the constant offset. A session passes if the jitter SD is **≤ 10 ms**. A failed session is kept, labelled `timing_fail`, and left out of the P21-18 primary analysis.

## Artefact blocks
Needed for the artefact-only nulls. Each action is cued on screen and has its own marker.

| Block A item | Count / time |
|---|---|
| Eyes open, rest, fixation cross | 2 min |
| Eyes closed, rest | 2 min |
| Blinks on cue | 30 |
| Horizontal eye movements (left-right) on cue | 30 |
| Vertical eye movements (up-down) on cue | 30 |
| Jaw clench, 1 s | 20 |
| Eyebrow raise / frown, 1 s | 20 |
| Head turn, small | 10 |

Block B repeats the two rest periods (1 min each) and 10 of each cued item.

## Outcomes
| Outcome | Unit | Used for |
|---|---|---|
| Epochs kept after rejection (peak-to-peak above a fixed threshold, set before session 1) | Proportion per paradigm | Quality gate |
| Line noise and flat or saturated channels | Per channel | Quality gate |
| Photodiode offset and jitter | ms | Timing gate |
| Label agreement (key press vs planted status) | Proportion | ErrP label quality |
| ERP difference waves (H1, H2) | µV, with session-bootstrap intervals | Sanity check |
| Band power by load (H3, H4) | dB | Sanity check |
| Count accuracy (oddball), n-back accuracy and reaction time | Proportion; ms | Engagement check |

## Analysis
1. Quality gates per session (rejection rate, timing, channels). Gate results are written before any ERP is looked at.
2. H1–H4: grand averages per session with session-bootstrap 95% intervals in the fixed windows. Reported per session, not pooled only.
3. **No decoder is trained or scored here.** The P21-18 decoding pipeline is frozen on public data first ([P21-11](roadmap-standard.md#p21-11-deciding-experiment-on-public-data-ai-vs-ai--body-vs-ai--body--eeg)). This page only reads averages, so the own-data decoding test stays clean.

## Stop rules
| Rule | Action |
|---|---|
| Skin irritation, headache, eye strain, dizziness or any discomfort | Stop the session at once. Remove the electrodes. Next session only after it is fully gone |
| Any light sensitivity during flashes | Stop the timing block. Do not repeat flash blocks until a doctor says it is safe |
| ErrP block: more than 30% of epochs rejected | Stop the paradigm, fix the setup (gel, contact, cables), repeat it once in the same session; if it fails again, end the session |
| Timing SD above 10 ms | Keep the data as `timing_fail`; check the setup before the next session |
| A person other than the owner in the webcam view | Stop the recording. Delete that segment's derived webcam features |
| Privacy defect (a video frame or a raw file found in the repo tree) | Stop all sessions. Delete it. Fix and test before the next session |
| Session length | Hard stop at 90 minutes, including setup |
| Count cap | At most 8 sessions under this version of the protocol |
| No outcome stop | No early stop because an ERP looks good or bad |

## Session log fields
One JSON file per session, next to the raw data (local only).

| Group | Fields |
|---|---|
| Identity | session id, date, start and end time, protocol version and hash, software git commit, BrainFlow and LSL versions |
| Person state | hours of sleep, time since waking, caffeine (time, amount), self-rated alertness (1–5), hair washed or hair product |
| Setup | electrode sites, reference and ground sites, gel type, skin prep, signal-check values per channel, room light, screen model and refresh rate, viewing distance |
| Timing | photodiode route, offset (ms), jitter SD (ms), pass / fail |
| Paradigms | order, seed of planted errors, planted error share, trial counts, label agreement, count and n-back accuracy |
| Events | interruptions, breaks, discomfort notes, deviations from protocol, stop-rule triggers |
| Files | file names and SHA-256 hashes of raw and derived files |

## Data handling
- **Raw data stays on the owner's disk only**: under the local data root (for example `<bci-data>/raw/ghost-self/`), encrypted at rest. Raw EEG and the session logs are **never committed** and never uploaded.
- No webcam video is stored. Only derived webcam features (gaze, blink, face) are kept.
- **Derived events** (state events, epoch summaries, ERP averages) are the unit for sharing and analysis outside the data root.
- The repo gets aggregate results and quality numbers only.
- Delete-all removes every raw and derived file of this protocol in one step ([P21-03](roadmap-standard.md#p21-03-privacy-defaults-and-data-flow-page)).
- No output is named "emotion".

## Safety and comfort
- Use the device only as the vendor instructions say. The Ganglion runs on a battery and sends data by Bluetooth. Read the vendor safety notes before the first session.
- Skin: gentle prep only, no recording on broken or irritated skin, test the gel on a small skin area first for allergy. Clean the skin and the electrodes after each session.
- Flashes: small patch, low rate (below 3 Hz). Skip the flash block if there is any history of seizures or light sensitivity.
- Breaks every 20–25 minutes. Sit comfortably; the screen at eye level.
- No session when ill or very tired.

## Ethics
- **The owner records only their own data.** No bystander audio or video. The owner is both the researcher and the only participant.
- A person who records only themselves, for their own use, is usually in a different position from a study with other people. But rules differ by place and by the use of the results (for example a later publication or a public dataset). **Check with an ethics adviser** before any results are published as research, and before any own data are released. This page does not give legal advice.
- **Anyone else** (family, friends, volunteers) needs ethics review and written consent first. That work is [P21-21](roadmap-standard.md#p21-21-small-study-with-volunteers) and [P17-04](roadmap-standard.md#p17-04-ethics-approval-for-our-own-data-collection), both externally blocked.
- Neural data counts as sensitive data in some laws (Colorado, California; briefing [S]). Local-only storage and derived-events-only sharing follow from that.

## Open choices for the owner
1. **Photodiode route**: one Ganglion channel during the timing block (default; measures the full path) or a separate input.
2. **Reference site**: earlobes or mastoids.
3. **EMG**: buy the armband (kit D) to add the confirm paradigm, or skip it.
4. **ErrP task form**: list sorting, grid agent, or a text-editing assistant.
5. **Number of sessions**: default 4 (minimum 2 per paradigm).
6. **Later release of own derived data** in the open dataset ([P21-22](roadmap-standard.md#p21-22-open-consumer-dataset-release)): decide later, after an ethics adviser check.
