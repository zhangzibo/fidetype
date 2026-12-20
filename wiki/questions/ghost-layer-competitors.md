---
title: Ghost layer — the four closest competitors, read in full
type: question
tags: [ghost-layer, competitors, passive-bci, memory, gaze, eeg, llm-agent, novelty, north-star]
sources: [kosmyna-2026-neuroskill, ghosh-2025-memento, ren-2025-gaze-archive, baradari-2025-neurochat]
updated: 2026-12-19
---

# Ghost layer: the four closest competitors

**Question (2026-12-19):** the [north star](north-star.md) names four systems as the closest work to the ghost layer. What do they really do, and where does the ghost layer differ? All four full texts were read (local copies, git-ignored). Numbers are quoted exactly from the source pages below.

## Comparison
| System | Signals | Sensors | What it decides | Calibrated confidence? | Null / no-sensor baselines? | User study size | Open code / licence | Overlap with ghost layer |
|---|---|---|---|---|---|---|---|---|
| [NeuroSkill](../sources/kosmyna-2026-neuroskill.md) (MIT, arXiv 2026) | EXG embeddings (ZUNA), band powers, "engagement and relax", PPG, sleep; text labels from the user | Muse, OpenBCI (4 to 256 electrodes in settings) | Which state data an LLM agent reads, and which "protocol" it proposes (for example guided breathing) | **No.** No probability, no abstain. A device "calibration interface" is shown, not described | **None.** No evaluation at all | **0** (no study) | Code GPLv3 (per paper), skill files "AI100" licence; paper CC BY-NC-SA 4.0 | **High** (architecture: sensor → state store → agent skills, local-first, open) |
| [Memento](../sources/ghosh-2025-memento.md) (UMBC, UMAP 2025) | EEG change points + GSR phasic + PPG features | Emotiv Insight (5 ch), Shimmer; webcam gaze as ground truth | Which frames of a short navigation to replay as memory cues | **No.** Change-point detection, no probability | **Partly.** No aid, all frames, random frames, CV memorability (AMNet). **No gaze-only arm** | 15 + 25 (8 arms over 25 people) | Dataset + implementation said to be released (licence not stated); paper CC BY 4.0 | **Medium** (memory app: "body chooses what to keep") |
| [Gaze Archive](../sources/ren-2025-gaze-archive.md) (Beihang, arXiv 2025) | Gaze fixation + explicit ring double-tap | Eye-tracking smart glasses, egocentric camera, Bluetooth ring | Which image region to encode and store; answers memory questions | **No.** LVLM answers; hallucination named as a limit | **Yes for logging:** whole-image encoding, phone camera, chest lifelogging camera. No brain signal at all | 16 lab; 3 real world (26 records) | None named; arXiv non-exclusive licence | **Medium** (memory app; it is the gaze baseline we must beat) |
| [NeuroChat](../sources/baradari-2025-neurochat.md) (MIT, CUI 2025) | EEG engagement index β / (α + θ), 15-s window | Muse 2 (4 ch, dry) | How an LLM tutor shapes each reply (depth, tone, questions) | **No.** Per-person min-max normalisation from a 4-min calibration; a raw score goes to the LLM | **Partly.** Non-adaptive chatbot, but with a different prompt; **no sham or shuffled EEG** | 24 analysed (30 recruited) | None named; paper CC BY-NC-SA 4.0 (README: CC BY-NC-ND 4.0) | **Medium** (brain-aware assistant app) |

## What each one really shows
| System | Strongest result | Where it is weak |
|---|---|---|
| NeuroSkill | A working, installable stack: device → foundation-model embeddings → search → CLI / skills → local LLM agent | No measurement of any kind. Claims "the first system of its kind" |
| Memento | Fused EEG + GSR + PPG change points match gaze fixations 0.726 vs 0.498 for raw EEG; all-signal cues give the best retrace similarity (SSIM 0.85 cue-to-retrace) | EEG-only cues ≈ CV baseline (SSIM 0.843 vs 0.847); desktop virtual task; 5-minute memory; about 3 people per arm |
| Gaze Archive | Gaze + ring logs in 2.38 s vs 7.57 s for a phone, at similar answer accuracy (0.66 vs 0.73, n.s.); storage 5.36 MB vs 1063.65 MB | "Recall accuracy" is system QA accuracy, not human memory; 0.85 vs 0.63 is from 3 people, no test, and mostly a camera-position effect |
| NeuroChat | EEG engagement higher with adaptation (β = 0.216, p = 0.029 with order in the model) | p = 0.063 without order; control prompt differs; no learning gain (quiz 61.02 % vs 60.66 %) |

## Where they stop
1. **No one gives a probability per state.** None of the four outputs a calibrated probability, a confidence interval per event, or an abstain decision. NeuroChat comes closest with per-person normalisation, but it passes a bare number to the LLM.
2. **No one tests the brain against a null.** No shuffled-signal, constant-score or artefact-only arm appears in any of the four. NeuroChat's control changes the prompt too. Memento's "random frames" is a null for *selection*, not for the *signal*.
3. **No one tests the brain against gaze.** Memento recorded webcam gaze but used it only as ground truth. Gaze Archive uses gaze but no brain signal. So the question "does EEG add anything beyond the eyes?" is open in all four.
4. **End-task benefit is small or not measured.** NeuroChat: no learning gain. Gaze Archive: no human memory outcome. Memento: short-term retrace in a virtual scene. NeuroSkill: no outcome.
5. **No one learns the person safely over time.** NeuroSkill "builds the State of Mind over time" and lets the agent edit its own harness code, but has no update gate, no rollback rule and no drift test. NeuroChat recalibrates once per session.
6. **Agent actions have no risk gate.** NeuroSkill's harness "waits for Human to confirm the protocol (or it can insist on it, depending on the severity of the prompt)" (Fig. 9). That is a confirm step chosen by the LLM, not a gate outside it.

## How the ghost layer differs
| Ghost-layer component | Already done by a competitor? | Honest status |
|---|---|---|
| Sensor input from consumer EEG | **Yes.** NeuroSkill (Muse, OpenBCI), NeuroChat (Muse 2), Memento (Emotiv) | Not new. Our difference is one clock with AI-action markers (LSL) and webcam + EMG in the same stream |
| State signals for an LLM agent through skills / CLI | **Yes.** NeuroSkill does this today, with an open-source CLI and skill files | **Not new as an idea or as software.** We must not claim "first brain-to-agent layer" |
| Local-first, delete-all, no cloud by default | **Yes.** NeuroSkill (offline-first, local Ollama, delete all data); NeuroChat (client-side) | Not new. Our only difference: derived events stored by default; NeuroSkill "preserves raw data, embeddings, and labels" |
| Brain-indexed memory search | **Partly.** NeuroSkill searches EXG embeddings by text labels ("work", "movie"); Gaze Archive answers questions from gaze-chosen memories; Memento chooses cue frames from physiology | The app exists at prototype level. Not new |
| Per-person learning | **Partly.** NeuroSkill accumulates labels over time; NeuroChat normalises per person | Our difference: a tested update gate with rollback, carried over from the language work ([E2](frontier-e2-self-teaching.md)) |
| **Calibrated probability + abstain per signal** | **No** (none of the four) | Open, to our knowledge at the date of this check |
| **Null controls per signal** (shuffled, artefact-only, no-signal) | **No** | Open. We have the machinery ([noise control](../concepts/noise-control.md)) |
| **Added value over gaze-only and no-sensor baselines** | **No** (Memento has no-sensor baselines but no gaze-only arm; NeuroChat's control is confounded) | Open. This is the [deciding experiment](north-star.md#the-deciding-experiment) |
| **Gate between body signal and agent action, outside the LLM** | **No** in these four (see [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md) for a deterministic gate on P300) | Open for consumer state signals |
| Permissive licence | NeuroSkill is GPLv3 (copyleft); the others name no code | Apache-2.0 is a practical difference for adoption, not a research claim |

> **Our take:** NeuroSkill already occupies the "open, local, brain-to-agent plumbing" position. If the ghost layer is described as plumbing, it is a second NeuroSkill with a different licence. The defensible position is narrower and is the one the [north star](north-star.md#closest-work-and-the-open-position) already names: **a measured layer** where each signal ships with a calibration curve, an abstain rule, a null-control result and its added value over gaze and over the AI's own confidence. None of the four does any of these. The negative result of NeuroChat (engagement up, learning flat) and the weak EEG-only result of Memento (≈ CV baseline) support the plan to make the layer useful without EEG first.

> **Our take:** the memory app is the most crowded. Gaze + an explicit trigger (Gaze Archive) is already fast, cheap and preferred by users. A brain signal can only add value where the user would *not* trigger by hand, so the memory test should measure misses that gaze + trigger leave, not total recall.

## What to reuse or cite
| From | Reuse (ideas only; write our own code) | Cite for |
|---|---|---|
| NeuroSkill | Skill-file / CLI pattern for exposing state to agent CLIs; session compare and label search as an app feature; ZUNA as a candidate embedding (check its licence first) | Prior open brain-to-agent system; "no evaluation" gap; GPLv3, so no code copying into Apache-2.0 |
| Memento | Baseline set for memory cues (no aid, all frames, random, CV memorability); multimodal fusion helps EEG; CPU-only runtime numbers | Prior "body chooses what to remember" study with non-sensor baselines; its dataset (WoM) may serve as a public test set if its licence allows |
| Gaze Archive | Gaze-centred region crop (17°) and compact text memory as the default memory format; retrieval with time and place metadata (top-3 96.40 % at 1000 entries); within-subjects dual-task protocol for effort | The gaze baseline; storage numbers against record-everything |
| NeuroChat | Per-person min / max calibration as a floor baseline; hidden-score injection protocol; Latin-square within-subjects design | The engagement-up / learning-flat result; the need for a sham-EEG arm |

## Corrections for the north-star "Closest work" table
| North-star text | Full text says |
|---|---|
| Gaze Archive: "recall 0.85 vs 0.63 for record-everything [S]" | The number is exact, but it is the system's QA accuracy on **26 records from 3 people**, SD 0.36 vs 0.47, no test, and the authors explain it by the chest camera's viewpoint. It is not human recall |
| Memento (briefing): "load and review time -46%" | 46 % is the top of a 16–46 % reduction in **frames shown** against the CV baseline. Load is reported as lower PAAS / NASA TLX scores, with no percentage |
| NeuroSkill: "No user study or baseline numbers on the abstract page" | Confirmed for the whole 36-page text: there is no evaluation at all. GPLv3 is confirmed by the paper |
| NeuroChat: "Engagement up; learning gain not significant (n=24)" | Confirmed. Add: engagement p = 0.029 only with task order as a covariate (0.063 without); the control used a different prompt |

## Sources
- [NeuroSkill](../sources/kosmyna-2026-neuroskill.md) · [Memento](../sources/ghosh-2025-memento.md) · [Gaze Archive](../sources/ren-2025-gaze-archive.md) · [NeuroChat](../sources/baradari-2025-neurochat.md)
- Context: [north star](north-star.md), [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md), [trust decision](../concepts/trust-decision.md), [noise control](../concepts/noise-control.md)
