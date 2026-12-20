---
title: "NeuroChat: a neuroadaptive AI chatbot for customizing learning experiences (Baradari et al., CUI 2025)"
type: source
tags: [ghost-layer, passive-bci, eeg, engagement, muse, llm, tutoring, neuroadaptive, competitor]
sources: [baradari-2025-neurochat]
updated: 2026-12-19
---

# NeuroChat (Baradari et al., CUI 2025)

## Citation and links
- D. Baradari, N. Kosmyna, O. Petrov, R. Kaplun, P. Maes. "NeuroChat: A Neuroadaptive AI Chatbot for Customizing Learning Experiences." In *CUI '25* (7th ACM Conference on Conversational User Interfaces), Waterloo, ON, July 2025. Article 57, 21 pages. https://doi.org/10.1145/3719160.3736623 . arXiv:2503.07599 v2 (16 Feb 2026): https://arxiv.org/abs/2503.07599 . MIT Media Lab, Brown University.
- **Licence:** the paper footer says **CC BY-NC-SA 4.0**.
  > **Contradiction:** [references/README.md](../../references/README.md) records **CC BY-NC-ND 4.0** from the arXiv abs page (checked 2026-12-19). Both licences are non-commercial; summarise only.
- **Code:** no release is named. The system uses the open-source `muse-js` library (ref. 78). MIT ethics protocol no. 21070000428.
- **Local raw path:** `references/papers/baradari-2025-neurochat-neuroadaptive-ai-chatbot-customizing.pdf` + `.txt` (git-ignored).

## TL;DR
- A browser chatbot (GPT-4-turbo) receives a hidden EEG **engagement score** with every user message and adapts its style.
- The score is the classic index β / (α + θ) from a 4-channel Muse 2, averaged over 15 seconds and normalised per person with a 4-minute calibration.
- Within-subjects study, **n = 24 analysed** (30 recruited). EEG engagement was higher with NeuroChat (p = 0.029, only with task order in the model; p = 0.063 without). **Quiz and essay scores did not differ** (61.02 % vs 60.66 %; 18.27 vs 17.69).
- The control chatbot had a **different, shorter system prompt**, and there was no sham-EEG arm. So the engagement effect cannot be assigned to the EEG signal alone.

## Sensors and pipeline
| Part | Detail | Where |
|---|---|---|
| Device | Muse 2, 256 Hz, dry electrodes at AF7, AF8, TP9, TP10, reference Fpz; Web Bluetooth | 3.1, 3.2.1 |
| Pre-processing | 1–30 Hz band-pass, 60 Hz notch, 1-s epochs every 250 ms, FFT band power | 3.2.2 |
| Engagement index | E = β / (α + θ), with β 11–20 Hz, α 7–11 Hz, θ 4–7 Hz (Pope et al. 1995) | 3.2.3, Eq. 1 |
| Smoothing | 15-s sliding window, updated at 1 Hz | 3.1, 3.2.3 |
| Per-person calibration | 2-min relaxation gives E_min; 2-min word-association task gives E_max (10-s window); E_norm = (E − E_min) / (E_max − E_min) | 3.2.3, Eq. 2 |
| Injection | When the user starts typing, the last score is frozen and inserted into the prompt, hidden from the user | 3.1 |
| LLM rule | System prompt with heuristics (length, depth, Socratic questions, analogies); "no fixed rule set" maps score to behaviour | 3.3, 6.2, App. A.1 |
| Privacy | Runs client-side; EEG data kept in the browser (IndexedDB) | 3.4, 6.2 |

## Evaluation design and baselines
- **Participants:** 30 recruited (15 female, 13 male, 2 non-binary or other; mean age 32.4, median 30), USD 50 gift card. 6 removed for missing or poor EEG, 1 for non-compliance: **24 analysed**.
- **Design:** within-subjects; two topics (T. rex, Taiping Rebellion), 20 minutes each; condition and topic order by Latin square; about 2 hours per person. Participants were not told about the adaptation.
- **Control:** a GPT chatbot with a short generic tutor prompt (App. A.2). The NeuroChat prompt (App. A.1) is longer and asks for Socratic questions, analogies and adaptation.
- **Outcomes:** EEG engagement (the same index that drives the adaptation), surprise quiz (fill-in-the-blank + multiple choice), 15-minute essay graded blind by a teacher, interviews (thematic analysis).

## Key facts and numbers
| Item | Value | Where |
|---|---|---|
| Between-subject variability of engagement | ICC = 36.5 %, p < 0.05 | 5.1 |
| LMM, condition only | β = 0.186, p = 0.063 | 5.1 |
| LMM, condition + order | condition β = 0.216, SE 0.099, p = 0.029, 95 % CI [0.022, 0.410]; order β = 0.181, p = 0.068 | 5.1, Table 1 |
| Quiz | NeuroChat 61.02 % vs control 60.66 %, no significant difference | 5.2 |
| Essay | 18.27 vs 17.69 points, "no notable difference" | 5.2 |
| Interviews | 14 of 24 found NeuroChat more lifelike or engaging; 8 preferred the control's structured style; 6 preferred NeuroChat's tone | 5.3.1, 5.3.2 |

## Limitations
**Stated:** learner preferences vary widely; no fixed mapping from score to behaviour; engagement can also mean overload, confusion or frustration; Muse artefacts (blinks, facial tension, head movement); one 20-minute session and n = 24, "not as a conclusive evaluation, but as a proof of concept" (6.2).

**Not stated (our reading):** the control differs in the system prompt as well as in the EEG input, so prompt and signal are confounded. There is no shuffled-EEG or fixed-score arm. The outcome engagement is measured with the same index the system reads. The NeuroChat prompt tells the LLM the score is "cognitive load", while the paper calls it engagement.

> **Our take:** NeuroChat is the cleanest published case of "detection works, engagement goes up, end-task benefit is absent". It does per-person normalisation, which is a weak form of calibration, but it gives the LLM a raw number with no uncertainty. The missing arm is the one the ghost layer requires for every signal: the same system with the brain signal replaced by a null (shuffled or constant score). See [ghost-layer competitors](../questions/ghost-layer-competitors.md).

## Feeds
- [Ghost-layer competitors](../questions/ghost-layer-competitors.md)
- [North star: closest work](../questions/north-star.md#closest-work-and-the-open-position)
- Related source: [NeuroSkill](kosmyna-2026-neuroskill.md) (same lab)
